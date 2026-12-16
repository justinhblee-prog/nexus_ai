-- Durable schedule records for explicitly approved, private-only jobs.
-- This migration does not create or activate a publisher/worker.
CREATE TABLE IF NOT EXISTS public.shorts_job_schedules (
  schedule_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  workspace_id text NOT NULL,
  job_id uuid NOT NULL,
  scheduled_at timestamptz NOT NULL,
  status text NOT NULL DEFAULT 'scheduled'
    CHECK (status IN ('scheduled', 'cancelled')),
  created_by uuid NOT NULL REFERENCES auth.users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  cancelled_at timestamptz,
  FOREIGN KEY (workspace_id, job_id)
    REFERENCES public.shorts_jobs(workspace_id, job_id)
    ON DELETE CASCADE,
  CHECK (
    (status = 'scheduled' AND cancelled_at IS NULL)
    OR (status = 'cancelled' AND cancelled_at IS NOT NULL)
  )
);

CREATE UNIQUE INDEX IF NOT EXISTS shorts_job_schedules_one_active_per_job
  ON public.shorts_job_schedules(workspace_id, job_id)
  WHERE status = 'scheduled';

CREATE INDEX IF NOT EXISTS shorts_job_schedules_due_lookup
  ON public.shorts_job_schedules(scheduled_at, schedule_id)
  WHERE status = 'scheduled';

ALTER TABLE public.shorts_job_schedules ENABLE ROW LEVEL SECURITY;

GRANT SELECT ON public.shorts_job_schedules TO authenticated;
GRANT INSERT (workspace_id, job_id, scheduled_at, created_by)
  ON public.shorts_job_schedules TO authenticated;
GRANT UPDATE (scheduled_at, status, cancelled_at, updated_at)
  ON public.shorts_job_schedules TO authenticated;

CREATE POLICY shorts_job_schedules_member_read
  ON public.shorts_job_schedules FOR SELECT TO authenticated
  USING (
    (SELECT private.has_workspace_role(
      workspace_id, ARRAY['owner','admin','editor','viewer']
    ))
  );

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
        AND job.privacy_status = 'private'
    )
  );

CREATE POLICY shorts_job_schedules_admin_update
  ON public.shorts_job_schedules FOR UPDATE TO authenticated
  USING (
    (SELECT private.has_workspace_role(workspace_id, ARRAY['owner','admin']))
  )
  WITH CHECK (
    (SELECT private.has_workspace_role(workspace_id, ARRAY['owner','admin']))
  );

CREATE OR REPLACE FUNCTION private.guard_shorts_job_schedule()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $function$
DECLARE
  v_job public.shorts_jobs%ROWTYPE;
BEGIN
  IF NOT (SELECT private.has_workspace_role(NEW.workspace_id, ARRAY['owner','admin'])) THEN
    RAISE EXCEPTION 'Workspace owner or admin permission required'
      USING ERRCODE = '42501';
  END IF;

  IF TG_OP = 'INSERT' THEN
    IF NEW.created_by IS DISTINCT FROM (SELECT auth.uid()) THEN
      RAISE EXCEPTION 'Schedule creator must be the authenticated user'
        USING ERRCODE = '42501';
    END IF;
    SELECT * INTO v_job
    FROM public.shorts_jobs AS job
    WHERE job.workspace_id = NEW.workspace_id AND job.job_id = NEW.job_id
    FOR UPDATE;
    IF NOT FOUND OR v_job.stage <> 'approved'
       OR v_job.approval_status <> 'approved'
       OR v_job.privacy_status <> 'private' THEN
      RAISE EXCEPTION 'Only approved private jobs can be scheduled'
        USING ERRCODE = '23514';
    END IF;
    IF NEW.scheduled_at <= now() OR NEW.status <> 'scheduled'
       OR NEW.cancelled_at IS NOT NULL THEN
      RAISE EXCEPTION 'New schedules must be in the future and active'
        USING ERRCODE = '23514';
    END IF;
  ELSE
    IF NEW.workspace_id IS DISTINCT FROM OLD.workspace_id
       OR NEW.job_id IS DISTINCT FROM OLD.job_id
       OR NEW.created_by IS DISTINCT FROM OLD.created_by
       OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
      RAISE EXCEPTION 'Schedule identity fields are immutable'
        USING ERRCODE = '23514';
    END IF;
    IF OLD.status <> 'scheduled' OR NEW.status NOT IN ('scheduled', 'cancelled') THEN
      RAISE EXCEPTION 'Only active schedules may be rescheduled or cancelled'
        USING ERRCODE = '23514';
    END IF;
    IF NEW.status = 'scheduled' AND NEW.scheduled_at <= now() THEN
      RAISE EXCEPTION 'Scheduled time must remain in the future'
        USING ERRCODE = '23514';
    END IF;
    IF NEW.status = 'cancelled' THEN
      IF OLD.status <> 'scheduled' OR NEW.cancelled_at IS NULL THEN
        RAISE EXCEPTION 'Cancellation must transition an active schedule'
          USING ERRCODE = '23514';
      END IF;
    ELSIF NEW.cancelled_at IS NOT NULL THEN
      RAISE EXCEPTION 'Active schedules cannot have a cancellation timestamp'
        USING ERRCODE = '23514';
    END IF;
  END IF;

  NEW.updated_at := now();
  RETURN NEW;
END;
$function$;

REVOKE ALL ON FUNCTION private.guard_shorts_job_schedule() FROM PUBLIC, anon, authenticated;

DROP TRIGGER IF EXISTS shorts_job_schedule_guard ON public.shorts_job_schedules;
CREATE TRIGGER shorts_job_schedule_guard
BEFORE INSERT OR UPDATE ON public.shorts_job_schedules
FOR EACH ROW EXECUTE FUNCTION private.guard_shorts_job_schedule();
