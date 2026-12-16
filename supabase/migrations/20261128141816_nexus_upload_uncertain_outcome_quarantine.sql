-- An expired upload lease with no recorded provider video ID is ambiguous:
-- the request may have reached YouTube even if the worker crashed or timed out.
-- Quarantine it rather than risk creating a duplicate video on retry.
CREATE OR REPLACE FUNCTION public.quarantine_expired_shorts_uploads()
RETURNS integer
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_job record;
  v_count integer := 0;
BEGIN
  IF COALESCE(auth.jwt()->>'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;

  FOR v_job IN
    SELECT l.job_id, l.workspace_id, l.lease_token, l.attempts
    FROM private.shorts_upload_leases AS l
    JOIN public.shorts_jobs AS j
      ON j.job_id = l.job_id AND j.workspace_id = l.workspace_id
    WHERE j.stage = 'uploading'
      AND l.lease_until <= now()
      AND l.provider_video_id IS NULL
    ORDER BY l.updated_at
    FOR UPDATE OF l, j SKIP LOCKED
  LOOP
    UPDATE public.shorts_jobs
    SET stage = 'failed', updated_at = now()
    WHERE job_id = v_job.job_id
      AND workspace_id = v_job.workspace_id
      AND stage = 'uploading';

    IF FOUND THEN
      UPDATE private.shorts_upload_leases
      SET lease_until = now(),
          last_error = 'upload_outcome_unknown_manual_reconciliation_required',
          updated_at = now()
      WHERE job_id = v_job.job_id
        AND workspace_id = v_job.workspace_id
        AND lease_token = v_job.lease_token;

      INSERT INTO public.shorts_job_events(workspace_id, job_id, event_type, details)
      VALUES (
        v_job.workspace_id,
        v_job.job_id,
        'upload.quarantined',
        jsonb_build_object(
          'attempt', v_job.attempts,
          'reason', 'provider_video_id_missing_after_expired_upload_lease',
          'automatic_retry', false
        )
      );
      v_count := v_count + 1;
    END IF;
  END LOOP;

  RETURN v_count;
END;
$function$;

REVOKE ALL ON FUNCTION public.quarantine_expired_shorts_uploads() FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.quarantine_expired_shorts_uploads() TO service_role;
