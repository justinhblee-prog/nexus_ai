-- Create a hosted job and persist its Studio settings in one transaction.
-- The create RPC's INSERT/row lock is retained until this wrapper commits, so
-- claim_next_shorts_job(... FOR UPDATE SKIP LOCKED) cannot claim it mid-save.
CREATE OR REPLACE FUNCTION public.create_hosted_shorts_job_with_studio_settings(
  p_workspace_id text,
  p_idempotency_key text,
  p_channel_id uuid,
  p_topic text,
  p_title text,
  p_script text,
  p_platform_ids text[],
  p_platform_locales jsonb,
  p_studio_settings jsonb
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_job jsonb;
  v_job_id uuid;
  v_existing_settings jsonb;
  v_replay boolean;
BEGIN
  IF (SELECT auth.uid()) IS NULL
     OR NOT (SELECT private.has_workspace_role(
       p_workspace_id, ARRAY['owner','admin','editor']
     )) THEN
    RAISE EXCEPTION 'workspace editor role required' USING ERRCODE = '42501';
  END IF;
  IF jsonb_typeof(p_studio_settings) <> 'object'
     OR pg_column_size(p_studio_settings) > 16384 THEN
    RAISE EXCEPTION 'Studio settings payload is invalid' USING ERRCODE = '22023';
  END IF;

  v_job := public.create_hosted_shorts_job(
    p_workspace_id, p_idempotency_key, p_channel_id, p_topic,
    p_title, p_script, p_platform_ids, p_platform_locales
  );
  IF v_job ->> 'error' = 'idempotency_conflict' THEN
    RETURN v_job;
  END IF;
  v_job_id := (v_job ->> 'job_id')::uuid;
  v_replay := COALESCE((v_job ->> 'idempotent_replay')::boolean, false);

  IF v_replay THEN
    SELECT settings INTO v_existing_settings
    FROM public.shorts_job_studio_settings
    WHERE workspace_id = p_workspace_id AND job_id = v_job_id;
    IF v_existing_settings IS DISTINCT FROM p_studio_settings THEN
      RETURN jsonb_build_object('error', 'idempotency_conflict');
    END IF;
  ELSE
    PERFORM public.save_hosted_shorts_job_studio_settings(
      p_workspace_id, v_job_id, p_studio_settings
    );
  END IF;

  RETURN v_job || jsonb_build_object('studio_settings_saved', true);
END;
$function$;

REVOKE ALL ON FUNCTION public.create_hosted_shorts_job_with_studio_settings(
  text, text, uuid, text, text, text, text[], jsonb, jsonb
) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.create_hosted_shorts_job_with_studio_settings(
  text, text, uuid, text, text, text, text[], jsonb, jsonb
) TO authenticated;
