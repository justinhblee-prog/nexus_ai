-- YouTube unlisted (link-only) upload option.
--
-- Private stays the default everywhere; 'unlisted' becomes an explicitly
-- selectable visibility for approved jobs and the workspace approval policy.
-- Public visibility remains impossible through this path: every check below allows
-- only ('private','unlisted'). Existing migration history is immutable; this
-- migration replaces the RPC bodies (claim/record/finish, schedule insert
-- policy, publish-report API-key create) and widens the status constraints.
-- Repository-only until separately approved for live application.

ALTER TABLE public.shorts_jobs
  DROP CONSTRAINT IF EXISTS shorts_jobs_privacy_status_check;
ALTER TABLE public.shorts_jobs
  ADD CONSTRAINT shorts_jobs_privacy_status_check
    CHECK (privacy_status IN ('private','unlisted'));

ALTER TABLE public.workspace_approval_policies
  DROP CONSTRAINT IF EXISTS workspace_approval_policies_youtube_privacy_status_check;
ALTER TABLE public.workspace_approval_policies
  ADD CONSTRAINT workspace_approval_policies_youtube_privacy_status_check
    CHECK (youtube_privacy_status IN ('private','unlisted'));

ALTER TABLE public.publish_reports
  DROP CONSTRAINT IF EXISTS publish_reports_status_check,
  DROP CONSTRAINT IF EXISTS publish_reports_published_url_check;
ALTER TABLE public.publish_reports
  ADD CONSTRAINT publish_reports_status_check
    CHECK (status IN ('draft_saved','published','uploaded_private','uploaded_unlisted','inbox_delivered','failed')),
  ADD CONSTRAINT publish_reports_published_url_check
    CHECK (status NOT IN ('published','uploaded_private','uploaded_unlisted') OR editor_url <> '') NOT VALID;

-- Scheduled uploads: approved private OR unlisted jobs may be scheduled.
DROP POLICY IF EXISTS shorts_job_schedules_admin_insert ON public.shorts_job_schedules;
CREATE POLICY shorts_job_schedules_admin_insert
  ON public.shorts_job_schedules FOR INSERT TO authenticated
  WITH CHECK (
    created_by = (SELECT auth.uid())
    AND (SELECT private.has_workspace_role(workspace_id, ARRAY['owner','admin']))
    AND EXISTS (
      SELECT 1 FROM public.shorts_jobs AS job
      WHERE job.workspace_id = shorts_job_schedules.workspace_id
        AND job.job_id = shorts_job_schedules.job_id
        AND job.stage = 'approved'
        AND job.approval_status = 'approved'
        AND job.privacy_status IN ('private','unlisted')
    )
  );

-- Claim RPCs now return the job's requested privacy_status plus the lease's
-- recorded (provider-verified) privacy for recovery finalization. The return
-- type changes, so the old signatures are dropped first.
DROP FUNCTION IF EXISTS public.claim_next_approved_shorts_job(text,integer,integer,integer);
DROP FUNCTION IF EXISTS public.claim_next_due_scheduled_shorts_job(text,integer,integer,integer);

CREATE OR REPLACE FUNCTION public.claim_next_approved_shorts_job(
  p_worker_id text, p_lease_seconds integer DEFAULT 600,
  p_max_attempts integer DEFAULT 2, p_daily_limit integer DEFAULT 30
)
RETURNS TABLE(
  job_id uuid, workspace_id text, channel_id uuid, connection_id uuid,
  provider_channel_id text, topic text, title text, script text,
  output_storage_key text, attempts integer, lease_token text, provider_video_id text,
  privacy_status text, recorded_privacy_status text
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
    j.topic,j.title,j.script,j.output_storage_key,COALESCE(l.attempts,0) AS attempts,l.provider_video_id,
    j.privacy_status,l.privacy_status AS recorded_privacy_status
  INTO v_job
  FROM public.shorts_jobs AS j
  JOIN public.shorts_channels AS c ON c.workspace_id=j.workspace_id AND c.channel_id=j.channel_id
  JOIN public.youtube_connections AS yc ON yc.workspace_id=c.workspace_id AND yc.connection_id=c.connection_id
  LEFT JOIN private.shorts_upload_leases AS l ON l.workspace_id=j.workspace_id AND l.job_id=j.job_id
  WHERE j.stage IN ('approved','uploading') AND j.approval_status='approved'
    AND j.privacy_status IN ('private','unlisted') AND j.output_storage_key IS NOT NULL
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
    v_job.script,v_job.output_storage_key,v_attempts,v_token,v_job.provider_video_id,
    v_job.privacy_status,v_job.recorded_privacy_status;
END;
$function$;

CREATE OR REPLACE FUNCTION public.claim_next_due_scheduled_shorts_job(
  p_worker_id text, p_lease_seconds integer DEFAULT 600,
  p_max_attempts integer DEFAULT 2, p_daily_limit integer DEFAULT 30
)
RETURNS TABLE(
  job_id uuid, workspace_id text, channel_id uuid, connection_id uuid,
  provider_channel_id text, topic text, title text, script text,
  output_storage_key text, attempts integer, lease_token text, provider_video_id text,
  privacy_status text, recorded_privacy_status text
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
    j.topic,j.title,j.script,j.output_storage_key,COALESCE(l.attempts,0) AS attempts,l.provider_video_id,s.schedule_id,
    j.privacy_status,l.privacy_status AS recorded_privacy_status
  INTO v_job
  FROM public.shorts_job_schedules AS s
  JOIN public.shorts_jobs AS j ON j.workspace_id=s.workspace_id AND j.job_id=s.job_id
  JOIN public.shorts_channels AS c ON c.workspace_id=j.workspace_id AND c.channel_id=j.channel_id
  JOIN public.youtube_connections AS yc ON yc.workspace_id=c.workspace_id AND yc.connection_id=c.connection_id
  LEFT JOIN private.shorts_upload_leases AS l ON l.workspace_id=j.workspace_id AND l.job_id=j.job_id
  WHERE s.status='scheduled' AND s.execution_status IN ('pending','claimed')
    AND s.scheduled_at<=now()
    AND j.stage IN ('approved','uploading') AND j.approval_status='approved'
    AND j.privacy_status IN ('private','unlisted') AND j.output_storage_key IS NOT NULL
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
    v_job.script,v_job.output_storage_key,v_attempts,v_token,v_job.provider_video_id,
    v_job.privacy_status,v_job.recorded_privacy_status;
END;
$function$;

REVOKE ALL ON FUNCTION public.claim_next_approved_shorts_job(text,integer,integer,integer) FROM PUBLIC,anon,authenticated;
REVOKE ALL ON FUNCTION public.claim_next_due_scheduled_shorts_job(text,integer,integer,integer) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.claim_next_approved_shorts_job(text,integer,integer,integer) TO service_role;
GRANT EXECUTE ON FUNCTION public.claim_next_due_scheduled_shorts_job(text,integer,integer,integer) TO service_role;

CREATE OR REPLACE FUNCTION public.record_shorts_upload_video_id(p_job_id uuid,p_lease_token text,p_provider_video_id text,p_verified_channel_id text,p_privacy_status text)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
AS $function$
DECLARE v_rows integer;
BEGIN
 IF COALESCE(auth.jwt()->>'role','') <> 'service_role' THEN RAISE EXCEPTION 'service_role required' USING ERRCODE='42501'; END IF;
 IF p_provider_video_id IS NULL OR p_provider_video_id='' OR p_privacy_status IS NULL OR p_privacy_status NOT IN ('private','unlisted') THEN RAISE EXCEPTION 'YouTube upload must be verified private or unlisted' USING ERRCODE='22023'; END IF;
 UPDATE private.shorts_upload_leases AS l SET provider_video_id=p_provider_video_id,verified_channel_id=p_verified_channel_id,privacy_status=p_privacy_status,updated_at=now()
 FROM public.shorts_jobs AS j JOIN public.shorts_channels AS c ON c.workspace_id=j.workspace_id AND c.channel_id=j.channel_id
 WHERE l.job_id=p_job_id AND l.lease_token=p_lease_token AND l.lease_until>now()
 AND j.job_id=l.job_id AND j.workspace_id=l.workspace_id AND c.provider_channel_id=p_verified_channel_id;
 GET DIAGNOSTICS v_rows=ROW_COUNT; RETURN v_rows=1;
END;
$function$;

CREATE OR REPLACE FUNCTION public.finish_shorts_upload(p_job_id uuid,p_lease_token text,p_success boolean,p_provider_video_id text DEFAULT NULL,p_error text DEFAULT NULL,p_max_attempts integer DEFAULT 2)
RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
AS $function$
DECLARE v_lease private.shorts_upload_leases%ROWTYPE; v_next_stage text; v_rows integer;
BEGIN
 IF COALESCE(auth.jwt()->>'role','') <> 'service_role' THEN RAISE EXCEPTION 'service_role required' USING ERRCODE='42501'; END IF;
 IF p_max_attempts NOT BETWEEN 1 AND 3 THEN RAISE EXCEPTION 'Upload retry limit is invalid' USING ERRCODE='22023'; END IF;
 SELECT * INTO v_lease FROM private.shorts_upload_leases WHERE job_id=p_job_id AND lease_token=p_lease_token AND lease_until>now() FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'Upload lease is missing, expired, or no longer owned' USING ERRCODE='42501'; END IF;
 IF p_success THEN
  IF p_provider_video_id IS NULL OR v_lease.provider_video_id IS DISTINCT FROM p_provider_video_id OR v_lease.privacy_status IS NULL OR v_lease.privacy_status NOT IN ('private','unlisted') THEN
   RAISE EXCEPTION 'Upload must have a verified private or unlisted provider video id' USING ERRCODE='22023';
  END IF;
  UPDATE public.shorts_jobs SET stage='published',provider_video_id=p_provider_video_id,uploaded_at=now(),privacy_status=v_lease.privacy_status,updated_at=now()
  WHERE job_id=p_job_id AND workspace_id=v_lease.workspace_id AND approval_status='approved' AND stage='uploading';
  GET DIAGNOSTICS v_rows=ROW_COUNT; IF v_rows<>1 THEN RAISE EXCEPTION 'Approved uploading job was not found' USING ERRCODE='42501'; END IF;
  INSERT INTO public.shorts_job_events(workspace_id,job_id,event_type,details)
  VALUES(v_lease.workspace_id,p_job_id,'upload.completed',jsonb_build_object('attempt',v_lease.attempts,'privacy_status',v_lease.privacy_status));
  UPDATE private.shorts_upload_leases SET lease_until=now(),last_error=NULL,updated_at=now() WHERE job_id=p_job_id AND lease_token=p_lease_token;
  RETURN 'published';
 END IF;
 v_next_stage:=CASE WHEN v_lease.attempts<p_max_attempts THEN 'approved' ELSE 'failed' END;
 UPDATE public.shorts_jobs SET stage=v_next_stage,updated_at=now() WHERE job_id=p_job_id AND workspace_id=v_lease.workspace_id AND stage='uploading';
 GET DIAGNOSTICS v_rows=ROW_COUNT; IF v_rows<>1 THEN RAISE EXCEPTION 'Uploading job state changed unexpectedly' USING ERRCODE='42501'; END IF;
 INSERT INTO public.shorts_job_events(workspace_id,job_id,event_type,details)
 VALUES(v_lease.workspace_id,p_job_id,'upload.failed',jsonb_build_object('attempt',v_lease.attempts,'stage',v_next_stage,'error_type',left(COALESCE(p_error,'upload_failed'),80)));
 UPDATE private.shorts_upload_leases SET lease_until=now(),last_error=left(COALESCE(p_error,'upload_failed'),250),updated_at=now() WHERE job_id=p_job_id AND lease_token=p_lease_token;
 RETURN v_next_stage;
END;
$function$;

CREATE OR REPLACE FUNCTION public.publish_report_create_by_api_key(
  p_key text,
  p_post_id text,
  p_channel text DEFAULT 'naver_blog',
  p_status text DEFAULT 'draft_saved',
  p_title text DEFAULT '',
  p_editor_url text DEFAULT '',
  p_saved_at timestamptz DEFAULT now(),
  p_error text DEFAULT '',
  p_category text DEFAULT '',
  p_coupang_links jsonb DEFAULT '[]'::jsonb,
  p_published_at timestamptz DEFAULT NULL
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_workspace_id text;
  v_user_id uuid;
  v_channel text := lower(btrim(coalesce(p_channel, '')));
  v_status text := lower(btrim(coalesce(p_status, '')));
  v_post_id text := btrim(coalesce(p_post_id, ''));
  v_title text := left(btrim(coalesce(p_title, '')), 300);
  v_editor_url text := btrim(coalesce(p_editor_url, ''));
  v_error text := left(btrim(coalesce(p_error, '')), 1000);
  v_saved_at timestamptz := coalesce(p_saved_at, now());
  v_category text := left(btrim(coalesce(p_category, '')), 120);
  v_links jsonb := coalesce(p_coupang_links, '[]'::jsonb);
  v_published_at timestamptz := coalesce(p_published_at, v_saved_at);
  v_report public.publish_reports%ROWTYPE;
BEGIN
  IF v_channel = '' THEN v_channel := 'naver_blog'; END IF;
  IF v_channel NOT IN ('tistory','naver_blog','youtube','tiktok','instagram','threads') THEN
    RAISE EXCEPTION 'channel is invalid' USING ERRCODE = '22023';
  END IF;
  IF v_status NOT IN ('draft_saved','published','uploaded_private','uploaded_unlisted','inbox_delivered','failed') THEN
    RAISE EXCEPTION 'publish report status is invalid' USING ERRCODE = '22023';
  END IF;
  IF char_length(v_post_id) NOT BETWEEN 1 AND 200 THEN
    RAISE EXCEPTION 'post_id is invalid' USING ERRCODE = '22023';
  END IF;
  IF v_editor_url <> '' AND (
      char_length(v_editor_url) > 2048
      OR v_editor_url ~ '[[:space:]]'
      OR position(chr(92) in v_editor_url) > 0
      OR v_editor_url !~ '^https?://'
  ) THEN
    RAISE EXCEPTION 'editor_url must be an http(s) URL' USING ERRCODE = '22023';
  END IF;
  IF v_status IN ('published','uploaded_private','uploaded_unlisted') AND v_editor_url = '' THEN
    RAISE EXCEPTION 'url is required for published reports' USING ERRCODE = '22023';
  END IF;
  IF jsonb_typeof(v_links) <> 'array' OR jsonb_array_length(v_links) > 50 THEN
    RAISE EXCEPTION 'coupang_links is invalid' USING ERRCODE = '22023';
  END IF;
  IF v_saved_at > now() + interval '1 day' OR v_published_at > now() + interval '1 day' THEN
    RAISE EXCEPTION 'saved_at is invalid' USING ERRCODE = '22023';
  END IF;

  SELECT c.workspace_id, c.user_id INTO v_workspace_id, v_user_id
  FROM private.resolve_workspace_api_key_context(p_key, ARRAY['publish','coupang']) AS c;

  IF jsonb_array_length(v_links) = 0 THEN
    SELECT coalesce(jsonb_agg(r.short_url ORDER BY r.slot_index), '[]'::jsonb)
      INTO v_links
      FROM public.coupang_link_requests AS r
     WHERE r.workspace_id = v_workspace_id
       AND r.status = 'done'
       AND r.short_url <> ''
       AND r.draft_id IN (v_post_id, split_part(v_post_id, ':', 1));
  END IF;

  INSERT INTO public.publish_reports (
    workspace_id, user_id, post_id, channel, status, title, editor_url, saved_at, error,
    category, coupang_links, published_at
  ) VALUES (
    v_workspace_id, v_user_id, v_post_id, v_channel, v_status, v_title, v_editor_url,
    v_saved_at, v_error, v_category, v_links, v_published_at
  )
  RETURNING * INTO v_report;

  UPDATE public.naver_blog_drafts
     SET status = v_status, updated_at = now()
   WHERE workspace_id = v_workspace_id AND post_id = v_post_id AND channel = v_channel
     AND v_status IN ('draft_saved','published','failed');

  RETURN jsonb_build_object(
    'workspace_id', v_workspace_id,
    'item', jsonb_build_object(
      'report_id', v_report.report_id, 'post_id', v_report.post_id,
      'channel', v_report.channel, 'platform', v_report.channel,
      'status', v_report.status, 'title', v_report.title,
      'editor_url', v_report.editor_url, 'url', v_report.editor_url,
      'saved_at', v_report.saved_at, 'published_at', v_report.published_at,
      'category', v_report.category, 'coupang_links', v_report.coupang_links,
      'error', v_report.error, 'created_at', v_report.created_at
    )
  );
END;
$function$;

REVOKE ALL ON FUNCTION public.publish_report_create_by_api_key(text, text, text, text, text, text, timestamptz, text, text, jsonb, timestamptz) FROM PUBLIC, authenticated;
GRANT EXECUTE ON FUNCTION public.publish_report_create_by_api_key(text, text, text, text, text, text, timestamptz, text, text, jsonb, timestamptz) TO anon;
