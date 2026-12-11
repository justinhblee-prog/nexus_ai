\set ON_ERROR_STOP on
DELETE FROM auth.users WHERE id IN (:'user_a', :'user_b');

INSERT INTO auth.users (id,aud,role,email,encrypted_password,email_confirmed_at,raw_app_meta_data,raw_user_meta_data,created_at,updated_at)
VALUES
  (:'user_a','authenticated','authenticated','studio-a@nexus.invalid','',now(),jsonb_build_object('provider','email','providers',jsonb_build_array('email')),'{}'::jsonb,now(),now()),
  (:'user_b','authenticated','authenticated','studio-b@nexus.invalid','',now(),jsonb_build_object('provider','email','providers',jsonb_build_array('email')),'{}'::jsonb,now(),now());

SELECT workspace_id AS workspace_a FROM public.workspaces WHERE owner_id=:'user_a' ORDER BY created_at DESC LIMIT 1 \gset
SELECT workspace_id AS workspace_b FROM public.workspaces WHERE owner_id=:'user_b' ORDER BY created_at DESC LIMIT 1 \gset

INSERT INTO public.shorts_channels(workspace_id,platform,provider_channel_id,display_name,created_by)
VALUES (:'workspace_a','youtube','studio-a-fixture','Studio A',:'user_a'),
       (:'workspace_b','youtube','studio-b-fixture','Studio B',:'user_b');
SELECT set_config('nexus.test.workspace_a', :'workspace_a', false);
SELECT set_config('nexus.test.workspace_b', :'workspace_b', false);
SELECT set_config('nexus.test.job_a', :'job_a', false);
SELECT set_config('nexus.test.job_b', :'job_b', false);
SELECT set_config('nexus.test.job_c', :'job_c', false);
SELECT set_config('nexus.test.asset_c', :'asset_c', false);
SELECT set_config('nexus.test.observation', :'observation', false);
DO $$ BEGIN
  IF current_setting('nexus.test.workspace_a') = current_setting('nexus.test.workspace_b') THEN
    RAISE EXCEPTION 'Synthetic workspaces must be isolated';
  END IF;
END; $$;

SELECT channel_id AS channel_a FROM public.shorts_channels
 WHERE workspace_id=:'workspace_a' AND platform='youtube' AND provider_channel_id='studio-a-fixture'
\gset
SELECT channel_id AS channel_b FROM public.shorts_channels
 WHERE workspace_id=:'workspace_b' AND platform='youtube' AND provider_channel_id='studio-b-fixture'
\gset

INSERT INTO public.shorts_jobs(job_id,workspace_id,channel_id,created_by,topic,title,script,stage)
VALUES
  (:'job_a',:'workspace_a',:'channel_a',:'user_a','Studio A topic','Studio A','Draft A','queued'),
  (:'job_b',:'workspace_b',:'channel_b',:'user_b','Studio B topic','Studio B','Draft B','queued'),
  (:'job_c',:'workspace_a',:'channel_a',:'user_a','Studio A second job','Studio A second','Draft A2','queued');

INSERT INTO public.shorts_assets(asset_id,workspace_id,created_by,asset_kind,storage_key,media_type,size_bytes,checksum_sha256)
VALUES (:'asset_c',:'workspace_a',:'user_a','image',
        :'workspace_a' || '/' || :'job_c' || '/' || 'be6f7a8b9c0d4e1f2a3b5c6d7e8f9012-source.png',
        'image/png',1,repeat('a',64));
SELECT gen_random_uuid() AS asset_a \gset
SELECT set_config('nexus.test.asset_a', :'asset_a', false);
INSERT INTO public.shorts_assets(asset_id,workspace_id,created_by,asset_kind,storage_key,media_type,size_bytes,checksum_sha256)
VALUES (:'asset_a',:'workspace_a',:'user_a','image',
        :'workspace_a' || '/' || :'job_a' || '/' || 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-source.png',
        'image/png',1,repeat('b',64));

BEGIN;
SET LOCAL ROLE authenticated;
SELECT set_config('request.jwt.claims', json_build_object('sub', :'user_a', 'role', 'authenticated')::text, true);
SELECT public.save_hosted_shorts_job_studio_settings(
  :'workspace_a', :'job_a',
  '{"voice_profile":"ko-KR-InJoonNeural","voice_rate":8,"scene_plan":["Opening"]}'::jsonb
);
COMMIT;

-- The member-scoped trend-context reader must return only jobs in the
-- requested workspace and reject a caller who is not a member of that workspace.
BEGIN;
SET LOCAL ROLE authenticated;
SELECT set_config('request.jwt.claims', json_build_object('sub', :'user_b', 'role', 'authenticated')::text, true);
SELECT public.save_hosted_shorts_job_studio_settings(
  :'workspace_b', :'job_b',
  '{"trend_context":{"region":"US","category":"Technology"}}'::jsonb
);
COMMIT;

BEGIN;
SET LOCAL ROLE authenticated;
SELECT set_config('request.jwt.claims', json_build_object('sub', :'user_a', 'role', 'authenticated')::text, true);
DO $nexus_member_scoped_trend_context$
DECLARE
  v_count integer;
  v_job uuid;
  v_context jsonb;
BEGIN
  SELECT count(*), min(job_id) INTO v_count, v_job
  FROM public.read_hosted_shorts_job_trend_context(
    current_setting('nexus.test.workspace_a'),
    ARRAY[
      current_setting('nexus.test.job_a')::uuid,
      current_setting('nexus.test.job_b')::uuid
    ]
  );
  IF v_count <> 1 OR v_job <> current_setting('nexus.test.job_a')::uuid THEN
    RAISE EXCEPTION 'Trend context reader leaked a foreign workspace job';
  END IF;

  SELECT trend_context INTO v_context
  FROM public.read_hosted_shorts_job_trend_context(
    current_setting('nexus.test.workspace_a'),
    ARRAY[current_setting('nexus.test.job_a')::uuid]
  );
  IF v_context ->> 'region' <> 'KR' OR v_context ->> 'category' <> 'Technology' THEN
    RAISE EXCEPTION 'Trend context reader returned unexpected member-scoped context';
  END IF;
END;
$nexus_member_scoped_trend_context$;
COMMIT;

BEGIN;
SET LOCAL ROLE authenticated;
SELECT set_config('request.jwt.claims', json_build_object('sub', :'user_b', 'role', 'authenticated')::text, true);
DO $nexus_non_member_trend_context$
BEGIN
  BEGIN
    PERFORM public.read_hosted_shorts_job_trend_context(
      current_setting('nexus.test.workspace_a'),
      ARRAY[current_setting('nexus.test.job_a')::uuid]
    );
    RAISE EXCEPTION 'Non-member trend context read unexpectedly succeeded';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;
END;
$nexus_non_member_trend_context$;
COMMIT;

-- A workspace member must not attach media uploaded for a different job in
-- the same workspace. The database guard must reject this even when the
-- workspace-level asset ownership check would otherwise pass.
BEGIN;
SET LOCAL ROLE authenticated;
SELECT set_config('request.jwt.claims', json_build_object('sub', :'user_a', 'role', 'authenticated')::text, true);
DO $nexus_asset_scope$
BEGIN
  BEGIN
    PERFORM public.save_hosted_studio_project(
      current_setting('nexus.test.workspace_a'),
      current_setting('nexus.test.job_a')::uuid,
      0,
      jsonb_build_object(
        'schema_version', 1,
        'project_id', 'cross-job-asset-test',
        'revision', 1,
        'profile', jsonb_build_object('width',360,'height',640,'fps_num',30,'fps_den',1),
        'duration_ms', 1000,
        'language_variants', jsonb_build_array('ko'),
        'tracks', jsonb_build_array(jsonb_build_object(
          'id','image-track','kind','image','order',0,
          'clips',jsonb_build_array(jsonb_build_object(
            'id','cross-job-clip',
            'asset_id',current_setting('nexus.test.asset_c'),
            'source_in_ms',0,'source_out_ms',1000,'timeline_start_ms',0,'rate',1.0
          ))
        ))
      )
    );
    RAISE EXCEPTION 'cross-job Studio asset reference unexpectedly succeeded';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;
END;
$nexus_asset_scope$;
COMMIT;

-- A referenced asset cannot be deleted, and an unreferenced asset can be
-- removed only from the job whose storage-key namespace owns it.
BEGIN;
SET LOCAL ROLE authenticated;
SELECT set_config('request.jwt.claims', json_build_object('sub', :'user_a', 'role', 'authenticated')::text, true);
SELECT public.save_hosted_studio_project(
  :'workspace_a', :'job_a', 0,
  jsonb_build_object(
    'schema_version',1,'project_id','atomic-delete-reference-test','revision',1,
    'profile',jsonb_build_object('width',360,'height',640,'fps_num',30,'fps_den',1),
    'duration_ms',1000,'language_variants',jsonb_build_array('ko'),
    'tracks',jsonb_build_array(jsonb_build_object(
      'id','image-track','kind','image','order',0,
      'clips',jsonb_build_array(jsonb_build_object(
        'id','referenced-asset-clip','asset_id',current_setting('nexus.test.asset_a'),
        'source_in_ms',0,'source_out_ms',1000,'timeline_start_ms',0,'rate',1.0
      ))
    ))
  )
);
DO $nexus_atomic_asset_delete$
BEGIN
  BEGIN
    PERFORM public.delete_hosted_studio_asset(
      current_setting('nexus.test.workspace_a'),
      current_setting('nexus.test.job_a')::uuid,
      current_setting('nexus.test.asset_a')::uuid
    );
    RAISE EXCEPTION 'referenced Studio asset deletion unexpectedly succeeded';
  EXCEPTION WHEN foreign_key_violation THEN
    NULL;
  END;
END;
$nexus_atomic_asset_delete$;
SELECT public.delete_hosted_studio_asset(
  :'workspace_a', :'job_c', :'asset_c'
);
COMMIT;

DO $nexus_asset_deleted_assert$
BEGIN
  IF EXISTS (SELECT 1 FROM public.shorts_assets WHERE asset_id=current_setting('nexus.test.asset_c')::uuid) THEN
    RAISE EXCEPTION 'unreferenced same-job Studio asset was not deleted';
  END IF;
END;
$nexus_asset_deleted_assert$;

BEGIN;
SET LOCAL ROLE authenticated;
SELECT set_config('request.jwt.claims', json_build_object('sub', :'user_a', 'role', 'authenticated')::text, true);
DO $nexus_foreign_workspace_test$
BEGIN
  BEGIN
    PERFORM public.save_hosted_shorts_job_studio_settings(current_setting('nexus.test.workspace_b'), current_setting('nexus.test.job_b')::uuid, '{}'::jsonb);
    RAISE EXCEPTION 'foreign workspace settings write unexpectedly succeeded';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;
END;
$nexus_foreign_workspace_test$;
COMMIT;

UPDATE public.shorts_jobs SET stage='rendering'
 WHERE workspace_id=:'workspace_a' AND job_id=:'job_a';

BEGIN;
SET LOCAL ROLE authenticated;
SELECT set_config('request.jwt.claims', json_build_object('sub', :'user_a', 'role', 'authenticated')::text, true);
DO $$
BEGIN
  BEGIN
    PERFORM public.save_hosted_shorts_job_studio_settings(current_setting('nexus.test.workspace_a'), current_setting('nexus.test.job_a')::uuid, '{}'::jsonb);
    RAISE EXCEPTION 'post-claim settings edit unexpectedly succeeded';
  EXCEPTION WHEN object_not_in_prerequisite_state THEN
    NULL;
  END;
END;
$$;
COMMIT;

DO $$
BEGIN
  IF (SELECT studio_settings_version FROM public.shorts_jobs WHERE workspace_id=current_setting('nexus.test.workspace_a') AND job_id=current_setting('nexus.test.job_a')::uuid) <> 1 THEN
    RAISE EXCEPTION 'Studio settings version was not incremented exactly once';
  END IF;
  IF has_table_privilege('authenticated','public.shorts_job_studio_settings','SELECT')
     OR NOT has_table_privilege('service_role','public.shorts_job_studio_settings','SELECT') THEN
    RAISE EXCEPTION 'Private Studio settings table ACL is incorrect';
  END IF;
  IF NOT has_function_privilege('authenticated',
       'public.delete_hosted_studio_asset(text,uuid,uuid)', 'EXECUTE')
     OR has_function_privilege('anon',
       'public.delete_hosted_studio_asset(text,uuid,uuid)', 'EXECUTE') THEN
    RAISE EXCEPTION 'Atomic Studio asset deletion RPC ACL is incorrect';
  END IF;
  IF NOT has_function_privilege('authenticated',
       'public.read_hosted_shorts_job_trend_context(text,uuid[])', 'EXECUTE')
     OR has_function_privilege('anon',
       'public.read_hosted_shorts_job_trend_context(text,uuid[])', 'EXECUTE')
     OR has_function_privilege('PUBLIC',
       'public.read_hosted_shorts_job_trend_context(text,uuid[])', 'EXECUTE') THEN
    RAISE EXCEPTION 'Member-scoped Studio trend context RPC ACL is incorrect';
  END IF;
  IF NOT has_table_privilege('authenticated','public.public_trend_signal_observations','SELECT')
     OR has_table_privilege('authenticated','public.public_trend_signal_observations','INSERT')
     OR NOT has_table_privilege('service_role','public.public_trend_signal_observations','INSERT') THEN
    RAISE EXCEPTION 'Trend observation table ACL is incorrect';
  END IF;
END;
$$;

BEGIN;
SET LOCAL ROLE service_role;
INSERT INTO public.public_trend_signal_observations(
  observation_id,period_type,region,topic,source_name,source_score,source_score_label,observed_at
) VALUES (
  current_setting('nexus.test.observation')::uuid,'daily','KR','Studio test trend','Google Trends KR',120,
  'Google Trends approximate search traffic',now()
);
COMMIT;

BEGIN;
SET LOCAL ROLE authenticated;
SELECT set_config('request.jwt.claims', json_build_object('sub', :'user_a', 'role', 'authenticated')::text, true);
DO $$
BEGIN
  IF (SELECT count(*) FROM public.public_trend_signal_observations WHERE observation_id=current_setting('nexus.test.observation')::uuid) <> 1 THEN
    RAISE EXCEPTION 'Authenticated read of shared trend observations failed';
  END IF;
  BEGIN
    INSERT INTO public.public_trend_signal_observations(period_type,region,topic,source_name,observed_at)
    VALUES ('daily','KR','No write','No write',now());
    RAISE EXCEPTION 'Authenticated trend history write unexpectedly succeeded';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;
END;
$$;
COMMIT;

\echo Studio settings isolation, member-scoped trend context RPC, same-workspace cross-job asset rejection, and public trend history read-only ACL passed.
