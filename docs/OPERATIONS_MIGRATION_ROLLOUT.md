> **Superseding safety note — 2026-12-13:** The candidate PR has advanced to `ee6380a739db1ba332ba637a4ba52a12841fb7ef` (PR #175, still Draft). Since the read-only snapshot referenced below, the repository added `supabase/migrations/20261213160000_nexus_public_trend_market_relationships.sql`. The seven-file inventory below is therefore a historical snapshot, **not a complete current pending-migration list**. Do not execute this runbook or apply any subset based on that old count. A fresh live migration-ledger/schema preflight and exact-head review are mandatory after explicit owner approval. The new relationship migration has passed isolated CI replay only; it has not been applied to live Supabase.

# NEXUS Live Supabase Migration Rollout Runbook

**Status:** Prepared from the 2026-12-11 read-only reconciliation. NOT approved or executed.  
**Project:** Supabase `ai_studio` (`lmdhgqfqvfyymfrovaty`)  
**Candidate:** Draft PR [#175](https://github.com/justinhblee-prog/nexus_ai/pull/175), branch `fix/nexus-discussed-map-first-dashboard-20261211`, exact PR HEAD `fd3cdee8914236d0c0999a96b6a3e59a49b821fe`.

## 1. Latest recorded live state — read-only

The latest recorded read-only reconciliation in `docs/BUILD_STATUS.md` reports:

- 62 repository migration files and 55 live migration-ledger entries.
- All 55 applied ledger entries have a repository SQL file with the matching version prefix, name, and SQL content.
- Zero live-only ledger entries and zero applied version/name mismatches.
- Exactly seven repository migrations remain pending, listed below in timestamp order.
- The live preflight found the required trend/approval tables and RLS enabled on approval tables. The canonical-topic columns and `read_hosted_shorts_job_trend_context` RPC are absent; `shorts_job_studio_settings` remains SELECT-denied to `authenticated` and SELECT-enabled to `service_role`.
- The last recorded successful daily trend scan was 2026-12-10 03:04:59 UTC (1,036 items, 94 successful sources, 0 failed). No 2026-12-11 scan is claimed; the hosted trend worker remains disabled.

This is a recorded read-only snapshot, not a guarantee that the remote project has not changed since the audit. Re-run the preflight immediately before any approved change window. Do not infer permission to mutate production from this runbook or from a generic request to continue development.

## 2. Exact pending migration inventory

Apply only these seven files, in this order, after confirming the live ledger still reports them as pending:

1. `supabase/migrations/20261208140000_nexus_naver_search_trend_budget.sql`
2. `supabase/migrations/20261209010000_nexus_multilingual_topic_identity.sql`
3. `supabase/migrations/20261210100000_nexus_studio_asset_job_isolation.sql`
4. `supabase/migrations/20261210110000_nexus_studio_asset_atomic_delete.sql`
5. `supabase/migrations/20261211120000_nexus_studio_asset_storage_cleanup_retry.sql`
6. `supabase/migrations/20261211130000_nexus_studio_asset_registration_atomic.sql`
7. `supabase/migrations/20261211140000_nexus_member_scoped_studio_trend_context.sql`

Before applying, verify the exact file hashes against the approved PR HEAD and stop if any migration has already been applied, renamed, edited, or reordered since the recorded reconciliation.

## 3. Required owner authorization and preflight

No live migration is authorized by this document. Before execution, the project owner must explicitly approve a named change window and confirm:

- A current provider-managed backup exists and its restore procedure has been verified in an isolated recovery target.
- Concurrent schema changes are frozen for the window.
- The current remote migration ledger still matches the exact seven-file pending set above; stop on any drift.
- The exact candidate commit and SQL file hashes are recorded.
- The four required exact-HEAD checks are green: Python/frontend validation, UI/runtime integration, Graphify, and isolated Supabase migration replay/lint.
- Every affected table, column, index, constraint, policy, function, grant, and revoke has been reviewed against the live schema.
- A named operator is available to monitor the rollout and perform the approved recovery procedure.

Do not rotate credentials, change Auth settings, modify ACLs outside the reviewed migrations, or enable any worker as part of this approval.

## 4. Controlled rollout sequence

1. Re-run the read-only ledger and schema preflight. Confirm exactly seven pending migrations and no new drift.
2. Verify the backup and restore point before the first write.
3. Apply the seven migrations sequentially in the listed timestamp order using the approved Supabase migration procedure. Stop immediately if any statement fails; do not skip forward or rerun blindly.
4. After each migration, verify its ledger entry and the expected schema objects before proceeding.
5. After all seven, verify:
   - canonical-topic identity columns and their constraints;
   - the Naver monthly request-budget objects and service-only access;
   - Studio job-scoped asset constraints, atomic registration/detach, and cleanup retry journal;
   - the member-checked `read_hosted_shorts_job_trend_context` RPC and its exact execution grants;
   - approval-table RLS, workspace membership boundaries, and the settings table's authenticated SELECT denial;
   - no unexpected grant to `anon` or `authenticated`, and no accidental widening of service-role-only access.
6. Run the two-user workspace isolation matrix (owner/member in workspace A, unrelated user in workspace B, plus anon), API health checks, Studio asset lifecycle checks, and the authenticated Global Intelligence read request.
7. Reconcile the remote migration ledger again and save before/after schema and ACL evidence.

The isolated CI migration replay is evidence for a clean isolated database only; it is not evidence that the production migrations have been applied.

## 5. Separate operational approvals

These actions are not part of the schema rollout and require separate explicit authorization:

- **Trend worker:** keep disabled until a supervised staging scan verifies source attribution, timestamps, failure reporting, bounded request volume, and persistence. Enable `NEXUS_TREND_WORKER_ENABLED` only under a separate approved activation plan.
- **Render/upload/scheduled workers:** activate individually after their own acceptance tests; schema presence does not authorize execution.
- **Supabase Auth/security:** leaked-password protection is currently recorded as disabled. Any Auth setting change or SECURITY DEFINER grant/revoke requires a separate reviewed security change, not a blanket ACL action.
- **YouTube:** Google OAuth is already completed. Any end-to-end upload, even private, requires explicit authorization; retain human approval and private-by-default controls.
- **TikTok:** app/creator approval and provider E2E remain separate gates.
- **Vercel:** use Preview only for acceptance. No Production deployment or paid-plan upgrade is authorized.

## 6. Stop and recovery conditions

Stop on migration drift, unexpected row counts, RLS/ACL regression, changed function ownership or grants, lock contention beyond the approved window, API health degradation, failed backup verification, or any unexpected public/provider side effect.

Record the exact migration, SQLSTATE, statement duration, ledger state, and before/after schema/ACL inventory. Prefer a reviewed forward-fix for additive changes. Do not improvise destructive rollback SQL or blindly reverse data-bearing migrations. Restore only to a verified recovery target using the approved provider procedure. Keep all workers disabled until the database is revalidated.

## 7. Explicit non-claims

- No live migration was applied during the recorded reconciliation.
- No trend worker or upload worker was activated.
- The live trend snapshot is historical evidence, not proof of current ingestion.
- CI success proves isolated tests, not live authenticated user acceptance.
- No private YouTube/TikTok upload, Production deployment, paid upgrade, or Cloudflare deployment is authorized by this runbook.
