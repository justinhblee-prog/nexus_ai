-- Keep each atomic production batch status synchronized with its actual job stages.
-- Repository-only migration; do not apply to live Supabase without explicit approval.

CREATE INDEX IF NOT EXISTS shorts_production_batches_job_ids_gin_idx
  ON public.shorts_production_batches USING gin(job_ids);

CREATE OR REPLACE FUNCTION private.sync_shorts_production_batch_status()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
BEGIN
  WITH batch_states AS (
    SELECT
      b.batch_id,
      COALESCE(bool_or(j.stage IN ('queued', 'drafting', 'rendering', 'quality_review')), false) AS has_active_jobs,
      COALESCE(bool_or(j.stage IN ('drafting', 'rendering', 'quality_review')), false) AS has_rendering_jobs,
      COALESCE(bool_or(j.stage IN ('failed', 'cancelled')), false) AS has_failed_jobs,
      COALESCE(bool_and(j.stage IN ('approved', 'uploading', 'published')), false) AS all_published_or_approved
    FROM public.shorts_production_batches AS b
    JOIN public.shorts_jobs AS j
      ON j.workspace_id = b.workspace_id
     AND j.job_id = ANY(b.job_ids)
    WHERE b.workspace_id = NEW.workspace_id
      AND NEW.job_id = ANY(b.job_ids)
    GROUP BY b.batch_id
  )
  UPDATE public.shorts_production_batches AS b
  SET status = CASE
    WHEN state.has_active_jobs AND state.has_rendering_jobs THEN 'rendering'
    WHEN state.has_active_jobs THEN 'queued_for_render'
    WHEN state.has_failed_jobs THEN 'failed'
    WHEN state.all_published_or_approved THEN 'completed'
    ELSE 'review_pending'
  END
  FROM batch_states AS state
  WHERE b.batch_id = state.batch_id
    AND b.workspace_id = NEW.workspace_id;

  RETURN NEW;
END;
$function$;

REVOKE ALL ON FUNCTION private.sync_shorts_production_batch_status() FROM PUBLIC, anon, authenticated;

DROP TRIGGER IF EXISTS shorts_jobs_sync_production_batch_status ON public.shorts_jobs;
CREATE TRIGGER shorts_jobs_sync_production_batch_status
AFTER UPDATE OF stage ON public.shorts_jobs
FOR EACH ROW
WHEN (OLD.stage IS DISTINCT FROM NEW.stage)
EXECUTE FUNCTION private.sync_shorts_production_batch_status();

-- Batch status values are deliberately limited to render/review lifecycle states.
ALTER TABLE public.shorts_production_batches
  DROP CONSTRAINT IF EXISTS shorts_production_batches_status_check;

ALTER TABLE public.shorts_production_batches
  ADD CONSTRAINT shorts_production_batches_status_check
  CHECK (status IN ('queued_for_render', 'rendering', 'review_pending', 'failed', 'completed'));
