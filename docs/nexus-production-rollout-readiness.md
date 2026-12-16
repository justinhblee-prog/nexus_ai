# NEXUS production rollout readiness

Last verified: 2026-12-03. This is an operational checklist, not authorization to change Production.

## Current Production baseline

The connected Production Supabase project was inspected read-only on 2026-12-03.

- Applied migration history currently ends at `20261129050137 nexus_workspace_preferences`.
- `public.public_trend_signals` and `public.public_trend_scans` exist.
- The approval rollout objects are not present: `workspace_approval_policies`, `workspace_approval_delegations`, `workspace_trend_approvals`, `workspace_approval_events`, and `workspace_production_approvals`.
- The trend observation-history table is not present. The collector therefore retains current snapshots and scan health but cannot backfill historical observations.
- The current trend signal and scan tables had no rows when inspected. No collection was triggered.

These observations are a point-in-time snapshot and must be rechecked immediately before any rollout.

## Required migration sequence

The current integration branch contains the following pending migrations after the Production baseline:

1. `20261203030000_nexus_workspace_approval_policy.sql`
   - Adds workspace approval policies, scoped delegations, trend approvals, and append-only approval events.
   - Replaces the workspace-member read policy and installs approval RPCs.
2. `20261203040000_nexus_topic_queue_category.sql`
   - Adds the category field to the saved-topic queue.
3. `20261203050000_nexus_production_start_approval.sql`
   - Adds the worker-blocking `production_approval_pending` stage, the production approval queue, and its atomic review RPC.
   - Depends on the approval policy/event objects from step 1.

Do not skip or reorder these migrations. Do not apply them from a Preview deployment or CI job. Apply only after the owner explicitly approves a Production schema change and the exact branch/commit has been reviewed.

## Preflight: read-only checks

Run `supabase/operations/nexus_production_rollout_preflight.sql` against the intended project before rollout. It is a read-only SQL script that reports migration history, required-table presence, RLS state, trend row counts, and approval RPC grants. The equivalent individual checks are listed below for operators who prefer to run them separately.

```sql
-- Applied migration history
select version, name
from supabase_migrations.schema_migrations
order by version desc
limit 20;

-- Required objects and their presence
select required.table_name,
       (actual.table_name is not null) as present
from (values
  ('public_trend_signals'),
  ('public_trend_scans'),
  ('workspace_approval_policies'),
  ('workspace_approval_delegations'),
  ('workspace_trend_approvals'),
  ('workspace_approval_events'),
  ('workspace_production_approvals')
) as required(table_name)
left join information_schema.tables actual
  on actual.table_schema = 'public'
 and actual.table_name = required.table_name
order by required.table_name;

-- Confirm RLS is enabled for approval and public trend tables that exist
select c.relname as table_name, c.relrowsecurity as rls_enabled
from pg_class c
join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public'
  and c.relname in (
    'public_trend_signals', 'public_trend_scans',
    'workspace_approval_policies', 'workspace_approval_delegations',
    'workspace_trend_approvals', 'workspace_approval_events',
    'workspace_production_approvals'
  )
order by c.relname;
```

Before proceeding, compare the migration history with the exact migration files on the reviewed commit. If Production has drifted, stop and reconcile the drift; do not force-push migration history or manually mark migrations as applied.

## Apply and verify procedure

1. Confirm the target Supabase project reference and current migration history.
2. Take and verify a fresh encrypted database backup; record its checksum and restore-test result.
3. Review the exact SQL diff for all three migrations, including RLS, grants, policies, security-definer functions, constraints, and foreign keys.
4. Apply the migrations in timestamp order using the approved Supabase migration workflow. Do not run them from the app runtime.
5. Re-run the preflight queries and verify all expected objects exist, all exposed tables have RLS enabled, and only intended roles have grants.
6. Verify the RPC signatures and grants for `review_workspace_trend_approval(uuid,text)` and `review_workspace_production_approval(uuid,text)`.
7. Run tenant-isolation, self-approval, expired/revoked delegation, scope mismatch, idempotent replay, and worker-claim tests against an isolated restored database before enabling any live workflow.
8. Confirm YouTube publishing remains private-by-default and auto-publish remains disabled.
9. Only after the schema and isolated tests pass, separately consider the public trend collector. A collector write requires both the repository opt-in variable and a manually dispatched run with `confirm_live_write=true`; scheduled and push-triggered runs must remain read-only skips.

## Rollback and stop conditions

There is no automatic down-migration for this rollout. Do not improvise a destructive rollback. If verification fails, stop traffic to the affected workflow, preserve logs and the backup, and prepare a reviewed forward-fix or a restore plan. Never drop approval tables or rewrite migration history as a quick fix.

Stop immediately if the project reference is ambiguous, the migration history differs from the reviewed baseline, any RLS/grant check fails, a tenant can read another tenant's records, an approval can be self-approved, a delegated reviewer exceeds scope, or a pending production job becomes worker-claimable.

## Go-live boundary

A successful migration does not mean the dashboard has live trend data or that hosted authentication has been end-to-end verified. Those require, separately:

- source collector opt-in and a confirmed collection run;
- non-empty source-backed trend rows with accurate observation timestamps;
- an authenticated hosted workspace session and membership;
- a browser test against the deployed Preview after deployment quota permits it.

Until those checks pass, report the feature as code/CI verified, not Production operational.
