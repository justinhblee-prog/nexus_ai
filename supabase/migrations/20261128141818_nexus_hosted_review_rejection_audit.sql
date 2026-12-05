-- Keep hosted review transitions auditable and atomic with the job state change.
-- The existing BEFORE trigger validates owner/admin authority and sets the final stage.
CREATE OR REPLACE FUNCTION private.log_shorts_job_review_event()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $function$
BEGIN
  IF OLD.approval_status IS DISTINCT FROM NEW.approval_status
     AND NEW.approval_status IN ('approved', 'rejected') THEN
    INSERT INTO public.shorts_job_events (
      workspace_id,
      job_id,
      actor_id,
      event_type,
      details
    )
    VALUES (
      NEW.workspace_id,
      NEW.job_id,
      (SELECT auth.uid()),
      CASE
        WHEN NEW.approval_status = 'approved' THEN 'review.approved'
        ELSE 'review.rejected'
      END,
      jsonb_build_object(
        'from', OLD.approval_status,
        'to', NEW.approval_status,
        'stage', NEW.stage
      )
    );
  END IF;
  RETURN NEW;
END;
$function$;

REVOKE ALL ON FUNCTION private.log_shorts_job_review_event() FROM PUBLIC, anon, authenticated;

DROP TRIGGER IF EXISTS shorts_jobs_review_event_audit ON public.shorts_jobs;
CREATE TRIGGER shorts_jobs_review_event_audit
AFTER UPDATE OF approval_status ON public.shorts_jobs
FOR EACH ROW
WHEN (OLD.approval_status IS DISTINCT FROM NEW.approval_status)
EXECUTE FUNCTION private.log_shorts_job_review_event();
