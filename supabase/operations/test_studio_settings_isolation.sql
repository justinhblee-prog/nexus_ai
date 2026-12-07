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
  (:'job_b',:'workspace_b',:'channel_b',:'user_b','Studio B topic','Studio B','Draft B','queued');

-- Verify append-only Studio revisions, safe undo/redo restore, tenant isolation and editor locks.
BEGIN;
SET LOCAL ROLE authenticated;
SELECT set_config('request.jwt.claims', json_build_object('sub', :'user_a', 'role', 'authenticated')::text, true);
DO $studio_revision$
DECLARE
  v_first jsonb;
  v_second jsonb;
  v_restore jsonb;
  v_history jsonb;
  v_document jsonb;
BEGIN
  v_document := jsonb_build_object(
    'schema_version', 1,
    'project_id', 'studio-revision-fixture',
    'revision', 1,
    'profile', jsonb_build_object('width', 1080, 'height', 1920, 'fps_num', 30, 'fps_den', 1),
    'duration_ms', 10000,
    'language_variants', jsonb_build_array('ko'),
    'tracks', jsonb_build_array(jsonb_build_object(
      'id', 'video-track', 'kind', 'video', 'order', 0, 'clips', '[]'::jsonb
    ))
  );
  v_first := public.save_hosted_studio_project(
    current_setting('nexus.test.workspace_a'),
    current_setting('nexus.test.job_a')::uuid,
    0,
    v_document
  );
  IF v_first->>'revision' <> '1' THEN
    RAISE EXCEPTION 'Initial Studio project revision was not created';
  END IF;

  v_document := jsonb_set(v_document, '{duration_ms}', '20000'::jsonb, true);
  v_second := public.save_hosted_studio_project(
    current_setting('nexus.test.workspace_a'),
    current_setting('nexus.test.job_a')::uuid,
    1,
    v_document
  );
  IF v_second->>'revision' <> '2' THEN
    RAISE EXCEPTION 'Second Studio project revision was not appended';
  END IF;

  v_history := public.list_hosted_studio_project_revisions(
    current_setting('nexus.test.workspace_a'),
    current_setting('nexus.test.job_a')::uuid,
    100
  );
  IF jsonb_array_length(v_history) <> 2 THEN
    RAISE EXCEPTION 'Studio revision history did not list both revisions';
  END IF;

  v_restore := public.restore_hosted_studio_project_revision(
    current_setting('nexus.test.workspace_a'),
    current_setting('nexus.test.job_a')::uuid,
    2,
    1
  );
  IF v_restore->>'revision' <> '3'
     OR v_restore->'project'->>'duration_ms' <> '10000' THEN
    RAISE EXCEPTION 'Historical Studio restore did not append the selected snapshot';
  END IF;

  v_history := public.list_hosted_studio_project_revisions(
    current_setting('nexus.test.workspace_a'),
    current_setting('nexus.test.job_a')::uuid,
    100
  );
  IF jsonb_array_length(v_history) <> 3 THEN
    RAISE EXCEPTION 'Studio restore rewrote history instead of appending a revision';
  END IF;

  IF has_table_privilege('authenticated', 'public.shorts_job_studio_project_revisions', 'SELECT')
     OR has_table_privilege('anon', 'public.shorts_job_studio_project_revisions', 'SELECT')
     OR NOT has_function_privilege('authenticated', 'public.list_hosted_studio_project_revisions(text,uuid,integer)', 'EXECUTE')
     OR NOT has_function_privilege('authenticated', 'public.restore_hosted_studio_project_revision(text,uuid,integer,integer)', 'EXECUTE')
     OR has_function_privilege('anon', 'public.list_hosted_studio_project_revisions(text,uuid,integer)', 'EXECUTE')
     OR has_function_privilege('anon', 'public.restore_hosted_studio_project_revision(text,uuid,integer,integer)', 'EXECUTE') THEN
    RAISE EXCEPTION 'Studio revision navigation ACL is incorrect';
  END IF;

  BEGIN
    PERFORM public.list_hosted_studio_project_revisions(
      current_setting('nexus.test.workspace_b'),
      current_setting('nexus.test.job_b')::uuid,
      100
    );
    RAISE EXCEPTION 'Cross-workspace Studio revision listing unexpectedly succeeded';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;
END;
$studio_revision$;
COMMIT;

BEGIN;
SET LOCAL ROLE authenticated;
SELECT set_config('request.jwt.claims', json_build_object('sub', :'user_a', 'role', 'authenticated')::text, true);
SELECT public.save_hosted_shorts_job_studio_settings(
  :'workspace_a', :'job_a',
  '{"voice_profile":"ko-KR-InJoonNeural","voice_rate":8,"scene_plan":["Opening"]}'::jsonb
);
COMMIT;

BEGIN;
SET LOCAL ROLE authenticated;
SELECT set_config('request.jwt.claims', json_build_object('sub', :'user_a', 'role', 'authenticated')::text, true);
DO $$
BEGIN
  BEGIN
    PERFORM public.save_hosted_shorts_job_studio_settings(current_setting('nexus.test.workspace_b'), current_setting('nexus.test.job_b')::uuid, '{}'::jsonb);
    RAISE EXCEPTION 'foreign workspace settings write unexpectedly succeeded';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;
END;
$$;
COMMIT;

UPDATE public.shorts_jobs SET stage='rendering'
 WHERE workspace_id=:'workspace_a' AND job_id=:'job_a';

BEGIN;
SET LOCAL ROLE authenticated;
SELECT set_config('request.jwt.claims', json_build_object('sub', :'user_a', 'role', 'authenticated')::text, true);
DO $studio_revision_lock$
BEGIN
  BEGIN
    PERFORM public.restore_hosted_studio_project_revision(
      current_setting('nexus.test.workspace_a'),
      current_setting('nexus.test.job_a')::uuid,
      3,
      1
    );
    RAISE EXCEPTION 'Studio revision restore after render handoff unexpectedly succeeded';
  EXCEPTION WHEN object_not_in_prerequisite_state THEN
    NULL;
  END;
END;
$studio_revision_lock$;
COMMIT;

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

\echo Studio settings tenant isolation and public trend history read-only ACL passed.
