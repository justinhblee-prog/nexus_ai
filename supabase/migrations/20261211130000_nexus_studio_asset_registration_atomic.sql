-- Serialize Studio media registration with job approval, edits, and deletion.
-- Storage upload happens before this RPC; this transaction is the authoritative
-- stage/quota check and metadata registration boundary.
CREATE OR REPLACE FUNCTION public.register_hosted_studio_asset(
  p_workspace_id text,
  p_job_id uuid,
  p_asset_kind text,
  p_storage_key text,
  p_media_type text,
  p_size_bytes bigint,
  p_checksum_sha256 text
) RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_user_id uuid := auth.uid();
  v_stage text;
  v_count bigint;
  v_total_bytes bigint;
  v_asset_id uuid;
  v_prefix text := p_workspace_id || '/' || p_job_id::text || '/';
BEGIN
  IF v_user_id IS NULL OR NOT private.has_workspace_role(
    p_workspace_id, ARRAY['owner','admin','editor']
  ) THEN
    RAISE EXCEPTION 'Workspace editor role required' USING ERRCODE = '42501';
  END IF;

  IF p_workspace_id IS NULL
     OR p_workspace_id !~ '^wsp_[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
     OR p_job_id IS NULL
     OR p_asset_kind IS NULL OR p_asset_kind NOT IN ('source_video','image','audio')
     OR p_media_type IS NULL
     OR p_size_bytes IS NULL OR p_size_bytes < 1 OR p_size_bytes > 52428800
     OR p_checksum_sha256 IS NULL OR p_checksum_sha256 !~ '^[0-9a-f]{64}$'
     OR p_storage_key IS NULL
     OR left(p_storage_key, length(v_prefix)) <> v_prefix
     OR p_storage_key !~ '^wsp_[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/[0-9a-f]{32}-source\.(mp4|png|jpg|mp3|wav)$'
     OR NOT (
       (p_asset_kind = 'source_video' AND p_media_type = 'video/mp4' AND p_storage_key LIKE '%.mp4')
       OR (p_asset_kind = 'image' AND p_media_type = 'image/png' AND p_storage_key LIKE '%.png')
       OR (p_asset_kind = 'image' AND p_media_type = 'image/jpeg' AND p_storage_key LIKE '%.jpg')
       OR (p_asset_kind = 'audio' AND p_media_type = 'audio/mpeg' AND p_storage_key LIKE '%.mp3')
       OR (p_asset_kind = 'audio' AND p_media_type IN ('audio/wav','audio/x-wav') AND p_storage_key LIKE '%.wav')
     ) THEN
    RAISE EXCEPTION 'Studio asset registration payload is invalid' USING ERRCODE = '22023';
  END IF;

  -- This row lock is shared with approval/render handoff and asset deletion.
  -- It also serializes concurrent uploads so per-job quotas cannot be exceeded.
  SELECT stage INTO v_stage
  FROM public.shorts_jobs
  WHERE workspace_id = p_workspace_id AND job_id = p_job_id
  FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Workspace job not found' USING ERRCODE = 'P0002';
  END IF;
  IF v_stage <> 'queued' THEN
    RAISE EXCEPTION 'Studio assets are locked after approval or render handoff'
      USING ERRCODE = '23503';
  END IF;

  SELECT count(*), COALESCE(sum(size_bytes), 0)
    INTO v_count, v_total_bytes
  FROM public.shorts_assets
  WHERE workspace_id = p_workspace_id
    AND deleted_at IS NULL
    AND left(COALESCE(storage_key, ''), length(v_prefix)) = v_prefix;
  IF v_count >= 32 THEN
    RAISE EXCEPTION 'Studio job asset count limit exceeded' USING ERRCODE = '22023';
  END IF;
  IF v_total_bytes + p_size_bytes > 262144000 THEN
    RAISE EXCEPTION 'Studio job asset storage limit exceeded' USING ERRCODE = '22023';
  END IF;

  INSERT INTO public.shorts_assets (
    workspace_id, created_by, asset_kind, storage_key, media_type,
    size_bytes, checksum_sha256
  ) VALUES (
    p_workspace_id, v_user_id, p_asset_kind, p_storage_key, p_media_type,
    p_size_bytes, p_checksum_sha256
  ) RETURNING asset_id INTO v_asset_id;

  RETURN jsonb_build_object(
    'asset_id', v_asset_id,
    'asset_kind', p_asset_kind,
    'media_type', p_media_type,
    'size_bytes', p_size_bytes
  );
END;
$function$;

REVOKE ALL ON FUNCTION public.register_hosted_studio_asset(
  text, uuid, text, text, text, bigint, text
) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.register_hosted_studio_asset(
  text, uuid, text, text, text, bigint, text
) TO authenticated;
