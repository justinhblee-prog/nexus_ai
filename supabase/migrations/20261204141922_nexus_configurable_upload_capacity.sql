-- Expand the internal YouTube upload worker capacity while retaining the shared,
-- atomic reservation across scheduled/immediate queues. This does not bypass or
-- increase Google's project quota, channel restrictions, or provider rate limits.
-- Existing migration history is immutable; this migration replaces the RPC bodies.
-- Atomically enforce the shared daily YouTube upload cap across scheduled and
-- immediate queues. In-flight upload leases reserve capacity before provider I/O,
-- preventing concurrent workers from oversubscribing the cap.
CREATE OR REPLACE FUNCTION public.claim_next_approved_shorts_job(
  p_worker_id text, p_lease_seconds integer DEFAULT 600,
  p_max_attempts integer DEFAULT 2, p_daily_limit integer DEFAULT 30
)
RETURNS TABLE(
  job_id uuid, workspace_id text, channel_id uuid, connection_id uuid,
  provider_channel_id text, topic text, title text, script text,
  output_storage_key text, attempts integer, lease_token text, provider_video_id text
)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
AS $function$
DECLARE v_job record; v_attempts integer; v_token text; v_daily_used bigint;
BEGIN
  IF COALESCE(auth.jwt()->>'role','') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE='42501';
  END IF;
  IF p_worker_id IS NULL OR length(p_worker_id) NOT BETWEEN 1 AND 80
     OR p_lease_seconds NOT BETWEEN 60 AND 1800
     OR p_max_attempts NOT BETWEEN 1 AND 3
     OR p_daily_limit IS NULL OR p_daily_limit < 1 THEN
    RAISE EXCEPTION 'Upload worker lease request is invalid' USING ERRCODE='22023';
  END IF;
  -- Never fail an expired lease that already has a durable provider video ID.
  -- It must remain recoverable for finalization without another upload. Scheduled
  -- no-ID ambiguity is handled by quarantine_expired_shorts_uploads() before claim.
  UPDATE public.shorts_jobs AS j SET stage='failed',updated_at=now()
  FROM private.shorts_upload_leases AS l
  WHERE l.job_id=j.job_id AND l.workspace_id=j.workspace_id
    AND j.stage='uploading' AND l.lease_until<=now()
    AND l.attempts>=p_max_attempts
    AND l.provider_video_id IS NULL
    AND NOT EXISTS (
      SELECT 1 FROM public.shorts_job_schedules AS s
      WHERE s.workspace_id=j.workspace_id AND s.job_id=j.job_id
    );
  -- Serialize every upload claim across both queues and reserve capacity for
  -- in-flight uploads. Counting only published rows allows concurrent workers
  -- to all pass the cap before any upload is finalized.
  PERFORM pg_advisory_xact_lock(
    hashtext('nexus-youtube-upload-daily-cap'),
    (extract(epoch FROM (date_trunc('day', now() AT TIME ZONE 'America/Los_Angeles')
      AT TIME ZONE 'America/Los_Angeles')) / 86400)::integer
  );
  SELECT
    (SELECT count(*) FROM public.shorts_jobs
      WHERE stage='published'
        AND uploaded_at >= (date_trunc('day',now() AT TIME ZONE 'America/Los_Angeles')
          AT TIME ZONE 'America/Los_Angeles'))
    +
    (SELECT count(*) FROM public.shorts_jobs AS j
      JOIN private.shorts_upload_leases AS l
        ON l.workspace_id=j.workspace_id AND l.job_id=j.job_id
      WHERE (
        (j.stage='uploading' AND (l.lease_until>now() OR l.provider_video_id IS NOT NULL))
        OR (
          j.stage='failed'
          AND l.last_error='upload_outcome_unknown_manual_reconciliation_required'
          AND l.updated_at >= (date_trunc('day',now() AT TIME ZONE 'America/Los_Angeles')
            AT TIME ZONE 'America/Los_Angeles')
        )
      ))
  INTO v_daily_used;
  IF v_daily_used >= p_daily_limit THEN
    RETURN;
  END IF;
  SELECT j.job_id,j.workspace_id,j.channel_id,c.connection_id,c.provider_channel_id,
    j.topic,j.title,j.script,j.output_storage_key,COALESCE(l.attempts,0) AS attempts,l.provider_video_id
  INTO v_job
  FROM public.shorts_jobs AS j
  JOIN public.shorts_channels AS c ON c.workspace_id=j.workspace_id AND c.channel_id=j.channel_id
  JOIN public.youtube_connections AS yc ON yc.workspace_id=c.workspace_id AND yc.connection_id=c.connection_id
  LEFT JOIN private.shorts_upload_leases AS l ON l.workspace_id=j.workspace_id AND l.job_id=j.job_id
  WHERE j.stage IN ('approved','uploading') AND j.approval_status='approved'
    AND j.privacy_status='private' AND j.output_storage_key IS NOT NULL
    AND c.is_active=true AND c.connection_id IS NOT NULL AND yc.status='connected'
    AND (l.lease_until IS NULL OR l.lease_until<=now())
    AND COALESCE(l.attempts,0)<p_max_attempts
    AND NOT EXISTS (
      SELECT 1 FROM public.shorts_job_schedules AS s
      WHERE s.workspace_id=j.workspace_id AND s.job_id=j.job_id
    )
  ORDER BY j.created_at ASC LIMIT 1 FOR UPDATE OF j SKIP LOCKED;
  IF NOT FOUND THEN RETURN; END IF;
  -- A persisted provider ID is finalized without another provider upload attempt.
  v_attempts:=CASE WHEN v_job.provider_video_id IS NOT NULL THEN v_job.attempts ELSE v_job.attempts+1 END;
  v_token:=gen_random_uuid()::text;
  INSERT INTO private.shorts_upload_leases(
    job_id,workspace_id,worker_id,lease_token,lease_until,attempts,
    provider_video_id,verified_channel_id,privacy_status,last_error,updated_at
  ) VALUES (
    v_job.job_id,v_job.workspace_id,p_worker_id,v_token,
    now()+make_interval(secs=>p_lease_seconds),v_attempts,
    v_job.provider_video_id,NULL,NULL,NULL,now()
  )
  ON CONFLICT ON CONSTRAINT shorts_upload_leases_pkey DO UPDATE SET
    worker_id=EXCLUDED.worker_id,lease_token=EXCLUDED.lease_token,
    lease_until=EXCLUDED.lease_until,attempts=EXCLUDED.attempts,
    last_error=NULL,updated_at=now();
  UPDATE public.shorts_jobs SET stage='uploading',updated_at=now()
  WHERE shorts_jobs.job_id=v_job.job_id AND shorts_jobs.workspace_id=v_job.workspace_id;
  RETURN QUERY SELECT v_job.job_id,v_job.workspace_id,v_job.channel_id,
    v_job.connection_id,v_job.provider_channel_id,v_job.topic,v_job.title,
    v_job.script,v_job.output_storage_key,v_attempts,v_token,v_job.provider_video_id;
END;
$function$;

CREATE OR REPLACE FUNCTION public.claim_next_due_scheduled_shorts_job(
  p_worker_id text, p_lease_seconds integer DEFAULT 600,
  p_max_attempts integer DEFAULT 2, p_daily_limit integer DEFAULT 30
)
RETURNS TABLE(
  job_id uuid, workspace_id text, channel_id uuid, connection_id uuid,
  provider_channel_id text, topic text, title text, script text,
  output_storage_key text, attempts integer, lease_token text, provider_video_id text
)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
AS $function$
DECLARE v_job record; v_attempts integer; v_token text; v_daily_used bigint;
BEGIN
  IF COALESCE(auth.jwt()->>'role','') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE='42501';
  END IF;
  IF p_worker_id IS NULL OR length(p_worker_id) NOT BETWEEN 1 AND 80
     OR p_lease_seconds NOT BETWEEN 60 AND 1800
     OR p_max_attempts NOT BETWEEN 1 AND 3
     OR p_daily_limit IS NULL OR p_daily_limit < 1 THEN
    RAISE EXCEPTION 'Scheduled upload worker lease request is invalid' USING ERRCODE='22023';
  END IF;
  -- Serialize every upload claim across both queues and reserve capacity for
  -- in-flight uploads. Counting only published rows allows concurrent workers
  -- to all pass the cap before any upload is finalized.
  PERFORM pg_advisory_xact_lock(
    hashtext('nexus-youtube-upload-daily-cap'),
    (extract(epoch FROM (date_trunc('day', now() AT TIME ZONE 'America/Los_Angeles')
      AT TIME ZONE 'America/Los_Angeles')) / 86400)::integer
  );
  SELECT
    (SELECT count(*) FROM public.shorts_jobs
      WHERE stage='published'
        AND uploaded_at >= (date_trunc('day',now() AT TIME ZONE 'America/Los_Angeles')
          AT TIME ZONE 'America/Los_Angeles'))
    +
    (SELECT count(*) FROM public.shorts_jobs AS j
      JOIN private.shorts_upload_leases AS l
        ON l.workspace_id=j.workspace_id AND l.job_id=j.job_id
      WHERE (
        (j.stage='uploading' AND (l.lease_until>now() OR l.provider_video_id IS NOT NULL))
        OR (
          j.stage='failed'
          AND l.last_error='upload_outcome_unknown_manual_reconciliation_required'
          AND l.updated_at >= (date_trunc('day',now() AT TIME ZONE 'America/Los_Angeles')
            AT TIME ZONE 'America/Los_Angeles')
        )
      ))
  INTO v_daily_used;
  IF v_daily_used >= p_daily_limit THEN
    RETURN;
  END IF;
  SELECT j.job_id,j.workspace_id,j.channel_id,c.connection_id,c.provider_channel_id,
    j.topic,j.title,j.script,j.output_storage_key,COALESCE(l.attempts,0) AS attempts,l.provider_video_id,s.schedule_id
  INTO v_job
  FROM public.shorts_job_schedules AS s
  JOIN public.shorts_jobs AS j ON j.workspace_id=s.workspace_id AND j.job_id=s.job_id
  JOIN public.shorts_channels AS c ON c.workspace_id=j.workspace_id AND c.channel_id=j.channel_id
  JOIN public.youtube_connections AS yc ON yc.workspace_id=c.workspace_id AND yc.connection_id=c.connection_id
  LEFT JOIN private.shorts_upload_leases AS l ON l.workspace_id=j.workspace_id AND l.job_id=j.job_id
  WHERE s.status='scheduled' AND s.execution_status IN ('pending','claimed')
    AND s.scheduled_at<=now()
    AND j.stage IN ('approved','uploading') AND j.approval_status='approved'
    AND j.privacy_status='private' AND j.output_storage_key IS NOT NULL
    AND c.is_active=true AND c.connection_id IS NOT NULL AND yc.status='connected'
    AND (l.lease_until IS NULL OR l.lease_until<=now())
    AND (COALESCE(l.attempts,0)<p_max_attempts OR l.provider_video_id IS NOT NULL)
  ORDER BY s.scheduled_at ASC,s.schedule_id ASC
  LIMIT 1 FOR UPDATE OF s,j SKIP LOCKED;
  IF NOT FOUND THEN RETURN; END IF;
  v_attempts:=CASE WHEN v_job.provider_video_id IS NOT NULL THEN v_job.attempts ELSE v_job.attempts+1 END;
  v_token:=gen_random_uuid()::text;
  INSERT INTO private.shorts_upload_leases(
    job_id,workspace_id,worker_id,lease_token,lease_until,attempts,
    provider_video_id,verified_channel_id,privacy_status,last_error,updated_at
  ) VALUES (
    v_job.job_id,v_job.workspace_id,p_worker_id,v_token,
    now()+make_interval(secs=>p_lease_seconds),v_attempts,
    v_job.provider_video_id,NULL,NULL,NULL,now()
  )
  ON CONFLICT ON CONSTRAINT shorts_upload_leases_pkey DO UPDATE SET
    worker_id=EXCLUDED.worker_id,lease_token=EXCLUDED.lease_token,
    lease_until=EXCLUDED.lease_until,attempts=EXCLUDED.attempts,
    last_error=NULL,updated_at=now();
  UPDATE public.shorts_job_schedules
  SET execution_status='claimed',execution_started_at=COALESCE(execution_started_at,now()),
      execution_error=NULL,updated_at=now()
  WHERE schedule_id=v_job.schedule_id AND status='scheduled';
  UPDATE public.shorts_jobs SET stage='uploading',updated_at=now()
  WHERE shorts_jobs.job_id=v_job.job_id AND shorts_jobs.workspace_id=v_job.workspace_id;
  RETURN QUERY SELECT v_job.job_id,v_job.workspace_id,v_job.channel_id,
    v_job.connection_id,v_job.provider_channel_id,v_job.topic,v_job.title,
    v_job.script,v_job.output_storage_key,v_attempts,v_token,v_job.provider_video_id;
END;
$function$;
