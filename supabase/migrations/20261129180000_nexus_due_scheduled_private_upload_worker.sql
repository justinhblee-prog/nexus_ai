-- Safe due-time execution for approved private schedules.
-- Scheduled jobs are isolated from the immediate-upload queue. This migration
-- adds claim/lease integration only; it does not enable or start any worker.

ALTER TABLE public.shorts_job_schedules
  ADD COLUMN IF NOT EXISTS execution_status text NOT NULL DEFAULT 'pending'
    CHECK (execution_status IN ('pending', 'claimed', 'completed', 'failed')),
  ADD COLUMN IF NOT EXISTS execution_started_at timestamptz,
  ADD COLUMN IF NOT EXISTS execution_completed_at timestamptz,
  ADD COLUMN IF NOT EXISTS execution_error text;

DROP INDEX IF EXISTS public.shorts_job_schedules_one_active_per_job;
CREATE UNIQUE INDEX shorts_job_schedules_one_active_per_job
  ON public.shorts_job_schedules(workspace_id, job_id)
  WHERE status = 'scheduled' AND execution_status IN ('pending', 'claimed');

CREATE INDEX IF NOT EXISTS shorts_job_schedules_due_execution
  ON public.shorts_job_schedules(scheduled_at, schedule_id)
  WHERE status = 'scheduled' AND execution_status IN ('pending', 'claimed');

-- Keep execution metadata server-owned.
REVOKE UPDATE ON public.shorts_job_schedules FROM authenticated;
GRANT UPDATE (scheduled_at, status, cancelled_at, updated_at)
  ON public.shorts_job_schedules TO authenticated;

CREATE OR REPLACE FUNCTION private.guard_shorts_job_schedule()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $function$
BEGIN
  IF TG_OP = 'INSERT' THEN
    IF NOT (SELECT private.has_workspace_role(NEW.workspace_id, ARRAY['owner','admin'])) THEN
      RAISE EXCEPTION 'Workspace owner or admin permission required' USING ERRCODE = '42501';
    END IF;
    IF NEW.created_by IS DISTINCT FROM (SELECT auth.uid()) THEN
      RAISE EXCEPTION 'Schedule creator must be the authenticated user' USING ERRCODE = '42501';
    END IF;
    IF NEW.scheduled_at <= now() OR NEW.status <> 'scheduled'
       OR NEW.cancelled_at IS NOT NULL OR NEW.execution_status <> 'pending' THEN
      RAISE EXCEPTION 'New schedules must be in the future and pending' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
  END IF;

  IF NEW.workspace_id IS DISTINCT FROM OLD.workspace_id
     OR NEW.job_id IS DISTINCT FROM OLD.job_id
     OR NEW.created_by IS DISTINCT FROM OLD.created_by
     OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
    RAISE EXCEPTION 'Schedule identity fields are immutable' USING ERRCODE = '23514';
  END IF;

  -- The service-role claim/sync functions may only change execution metadata.
  IF COALESCE(auth.jwt()->>'role', '') = 'service_role' THEN
    IF NEW.status IS DISTINCT FROM OLD.status
       OR NEW.scheduled_at IS DISTINCT FROM OLD.scheduled_at
       OR NEW.cancelled_at IS DISTINCT FROM OLD.cancelled_at THEN
      RAISE EXCEPTION 'Worker cannot change schedule intent' USING ERRCODE = '42501';
    END IF;
    NEW.updated_at := now();
    RETURN NEW;
  END IF;

  IF NOT (SELECT private.has_workspace_role(NEW.workspace_id, ARRAY['owner','admin'])) THEN
    RAISE EXCEPTION 'Workspace owner or admin permission required' USING ERRCODE = '42501';
  END IF;
  IF OLD.status <> 'scheduled' OR OLD.execution_status NOT IN ('pending','failed')
     OR NEW.execution_status IS DISTINCT FROM OLD.execution_status
     OR NEW.execution_started_at IS DISTINCT FROM OLD.execution_started_at
     OR NEW.execution_completed_at IS DISTINCT FROM OLD.execution_completed_at
     OR NEW.execution_error IS DISTINCT FROM OLD.execution_error
     OR NEW.status NOT IN ('scheduled', 'cancelled') THEN
    RAISE EXCEPTION 'Only pending active schedules may be rescheduled or cancelled' USING ERRCODE = '23514';
  END IF;
  IF OLD.execution_status = 'failed' AND NEW.status <> 'cancelled' THEN
    RAISE EXCEPTION 'Failed schedules may only be cancelled before replacement' USING ERRCODE = '23514';
  END IF;
  IF NEW.status = 'scheduled' AND NEW.scheduled_at <= now() THEN
    RAISE EXCEPTION 'Scheduled time must remain in the future' USING ERRCODE = '23514';
  END IF;
  IF NEW.status = 'cancelled' THEN
    IF NEW.cancelled_at IS NULL THEN
      RAISE EXCEPTION 'Cancellation must transition an active schedule' USING ERRCODE = '23514';
    END IF;
  ELSIF NEW.cancelled_at IS NOT NULL THEN
    RAISE EXCEPTION 'Active schedules cannot have a cancellation timestamp' USING ERRCODE = '23514';
  END IF;
  NEW.updated_at := now();
  RETURN NEW;
END;
$function$;

CREATE OR REPLACE FUNCTION private.sync_shorts_job_schedule_execution()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
BEGIN
  IF NEW.stage IS NOT DISTINCT FROM OLD.stage THEN
    RETURN NEW;
  END IF;
  UPDATE public.shorts_job_schedules
  SET execution_status = CASE
        WHEN NEW.stage = 'published' THEN 'completed'
        WHEN NEW.stage = 'failed' THEN 'failed'
        WHEN NEW.stage = 'approved' AND OLD.stage = 'uploading' THEN 'pending'
        WHEN NEW.stage = 'uploading' THEN 'claimed'
        ELSE execution_status
      END,
      execution_started_at = CASE
        WHEN NEW.stage = 'uploading' THEN COALESCE(execution_started_at, now())
        ELSE execution_started_at
      END,
      execution_completed_at = CASE
        WHEN NEW.stage IN ('published', 'failed') THEN now()
        WHEN NEW.stage = 'approved' AND OLD.stage = 'uploading' THEN NULL
        ELSE execution_completed_at
      END,
      execution_error = CASE
        WHEN NEW.stage IN ('published', 'approved') THEN NULL
        WHEN NEW.stage = 'failed' THEN 'upload_failed_or_outcome_quarantined'
        ELSE execution_error
      END,
      updated_at = now()
  WHERE workspace_id = NEW.workspace_id AND job_id = NEW.job_id
    AND status = 'scheduled';
  RETURN NEW;
END;
$function$;

REVOKE ALL ON FUNCTION private.sync_shorts_job_schedule_execution() FROM PUBLIC, anon, authenticated;
DROP TRIGGER IF EXISTS shorts_job_schedule_execution_sync ON public.shorts_jobs;
CREATE TRIGGER shorts_job_schedule_execution_sync
AFTER UPDATE OF stage ON public.shorts_jobs
FOR EACH ROW EXECUTE FUNCTION private.sync_shorts_job_schedule_execution();

-- Existing immediate/manual approvals must never consume a job that has ever
-- been scheduled, including a cancelled schedule. Such jobs use the due queue.
CREATE OR REPLACE FUNCTION public.claim_next_approved_shorts_job(
  p_worker_id text, p_lease_seconds integer DEFAULT 600,
  p_max_attempts integer DEFAULT 2, p_daily_limit integer DEFAULT 3
)
RETURNS TABLE(
  job_id uuid, workspace_id text, channel_id uuid, connection_id uuid,
  provider_channel_id text, topic text, title text, script text,
  output_storage_key text, attempts integer, lease_token text, provider_video_id text
)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
AS $function$
DECLARE v_job record; v_attempts integer; v_token text;
BEGIN
  IF COALESCE(auth.jwt()->>'role','') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE='42501';
  END IF;
  IF p_worker_id IS NULL OR length(p_worker_id) NOT BETWEEN 1 AND 80
     OR p_lease_seconds NOT BETWEEN 60 AND 1800
     OR p_max_attempts NOT BETWEEN 1 AND 3
     OR p_daily_limit NOT BETWEEN 1 AND 3 THEN
    RAISE EXCEPTION 'Upload worker lease request is invalid' USING ERRCODE='22023';
  END IF;
  UPDATE public.shorts_jobs AS j SET stage='failed',updated_at=now()
  FROM private.shorts_upload_leases AS l
  WHERE l.job_id=j.job_id AND l.workspace_id=j.workspace_id
    AND j.stage='uploading' AND l.lease_until<=now() AND l.attempts>=p_max_attempts;
  IF (SELECT count(*) FROM public.shorts_jobs WHERE stage='published'
      AND uploaded_at >= (date_trunc('day',now() AT TIME ZONE 'America/Los_Angeles') AT TIME ZONE 'America/Los_Angeles')) >= p_daily_limit THEN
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
  p_max_attempts integer DEFAULT 2, p_daily_limit integer DEFAULT 3
)
RETURNS TABLE(
  job_id uuid, workspace_id text, channel_id uuid, connection_id uuid,
  provider_channel_id text, topic text, title text, script text,
  output_storage_key text, attempts integer, lease_token text, provider_video_id text
)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = ''
AS $function$
DECLARE v_job record; v_attempts integer; v_token text;
BEGIN
  IF COALESCE(auth.jwt()->>'role','') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE='42501';
  END IF;
  IF p_worker_id IS NULL OR length(p_worker_id) NOT BETWEEN 1 AND 80
     OR p_lease_seconds NOT BETWEEN 60 AND 1800
     OR p_max_attempts NOT BETWEEN 1 AND 3
     OR p_daily_limit NOT BETWEEN 1 AND 3 THEN
    RAISE EXCEPTION 'Scheduled upload worker lease request is invalid' USING ERRCODE='22023';
  END IF;
  IF (SELECT count(*) FROM public.shorts_jobs WHERE stage='published'
      AND uploaded_at >= (date_trunc('day',now() AT TIME ZONE 'America/Los_Angeles') AT TIME ZONE 'America/Los_Angeles')) >= p_daily_limit THEN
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

REVOKE ALL ON FUNCTION public.claim_next_due_scheduled_shorts_job(text,integer,integer,integer) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.claim_next_due_scheduled_shorts_job(text,integer,integer,integer) TO service_role;
REVOKE ALL ON FUNCTION public.claim_next_approved_shorts_job(text,integer,integer,integer) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.claim_next_approved_shorts_job(text,integer,integer,integer) TO service_role;
