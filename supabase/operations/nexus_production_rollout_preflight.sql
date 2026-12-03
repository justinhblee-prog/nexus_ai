-- NEXUS Production rollout preflight.
-- READ-ONLY: safe to run in the Supabase SQL editor before a reviewed migration rollout.
BEGIN TRANSACTION READ ONLY;

-- 1) Most recent applied migrations.
SELECT version, name
FROM supabase_migrations.schema_migrations
ORDER BY version DESC
LIMIT 20;

-- 2) Required tables and whether each is present.
WITH required(table_name) AS (
  VALUES
    ('public_trend_signals'),
    ('public_trend_scans'),
    ('workspace_approval_policies'),
    ('workspace_approval_delegations'),
    ('workspace_trend_approvals'),
    ('workspace_approval_events'),
    ('workspace_production_approvals')
)
SELECT required.table_name,
       (actual.table_name IS NOT NULL) AS present
FROM required
LEFT JOIN information_schema.tables AS actual
  ON actual.table_schema = 'public'
 AND actual.table_name = required.table_name
ORDER BY required.table_name;

-- 3) RLS state for the same tables that exist.
SELECT c.relname AS table_name,
       c.relrowsecurity AS rls_enabled,
       c.relforcerowsecurity AS rls_forced
FROM pg_class AS c
JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE n.nspname = 'public'
  AND c.relkind = 'r'
  AND c.relname IN (
    'public_trend_signals',
    'public_trend_scans',
    'workspace_approval_policies',
    'workspace_approval_delegations',
    'workspace_trend_approvals',
    'workspace_approval_events',
    'workspace_production_approvals'
  )
ORDER BY c.relname;

-- 4) Current public trend row counts. Dynamic SQL keeps this preflight usable
-- even when a required table is absent. Zero rows is not evidence that a scan ran.
DO $preflight$
DECLARE
  table_name text;
  row_count bigint;
BEGIN
  FOREACH table_name IN ARRAY ARRAY[
    'public_trend_signals',
    'public_trend_scans'
  ]
  LOOP
    IF to_regclass(format('public.%I', table_name)) IS NULL THEN
      RAISE NOTICE '%: table missing', table_name;
    ELSE
      EXECUTE format('SELECT count(*) FROM public.%I', table_name)
        INTO row_count;
      RAISE NOTICE '%: % rows', table_name, row_count;
    END IF;
  END LOOP;
END
$preflight$;

-- 5) Approval RPC signatures and effective EXECUTE grants.
SELECT p.oid::regprocedure AS function_signature,
       has_function_privilege('anon', p.oid, 'EXECUTE') AS anon_can_execute,
       has_function_privilege('authenticated', p.oid, 'EXECUTE') AS authenticated_can_execute
FROM pg_proc AS p
JOIN pg_namespace AS n ON n.oid = p.pronamespace
WHERE n.nspname = 'public'
  AND p.proname IN (
    'review_workspace_trend_approval',
    'review_workspace_production_approval'
  )
ORDER BY p.proname;

COMMIT;
