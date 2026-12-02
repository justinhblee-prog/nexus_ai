# NEXUS Production Migration Rollout Runbook

**Status:** Prepared from a read-only audit; NOT approved or executed.  
**Project:** Supabase `ai_studio` (`lmdhgqfqvfyymfrovaty`, `ap-northeast-2`, PostgreSQL 17)  
**Candidate:** PR #33, `feat/nexus-two-track-reconciled-20261202`  
**Audit date:** 2026-12-02

## 1. Current verified state

- Project status: `ACTIVE_HEALTHY`.
- Remote migration ledger contains 27 applied migrations through `20261129050137_nexus_workspace_preferences`.
- Repository candidate contains 47 migrations; 20 are pending in the current remote ledger.
- Shared trend tables `public_trend_signals` and `public_trend_scans` exist but each currently has zero rows.
- Trend observation history table, Studio per-job settings table, and atomic Studio settings RPC are not present in the live schema.
- Existing live inventory: one YouTube connection, one active destination channel, one Shorts job, four analytics snapshots.
- No remote migration, data write, RLS change, Auth setting change, worker activation, or provider upload was performed during this audit.

## 2. Pending migration inventory

Apply only in repository timestamp order after reviewing the complete SQL diff against the live schema:

1. `20261129140000_nexus_oauth_pkce_verifier_cleanup.sql`
2. `20261129160000_nexus_approved_private_job_schedules.sql`
3. `20261129180000_nexus_due_scheduled_private_upload_worker.sql`
4. `20261130010000_nexus_preserve_recorded_upload_recovery.sql`
5. `20261130020000_nexus_atomic_upload_daily_cap.sql`
6. `20261130030000_nexus_job_platform_variant_inventory.sql`
7. `20261130040000_nexus_atomic_platform_variant_review.sql`
8. `20261130050000_nexus_atomic_production_batch.sql`
9. `20261130060000_nexus_configurable_upload_capacity.sql`
10. `20261130070000_nexus_canonical_original_platform_variant.sql`
11. `20261130080000_nexus_tiktok_inbox_delivery_budget.sql`
12. `20261130090000_nexus_provider_bound_oauth_credentials.sql`
13. `20261130100000_nexus_tiktok_inbox_consent.sql`
14. `20261130110000_nexus_tiktok_inbox_status_read.sql`
15. `20261130120000_nexus_tiktok_inbox_delivery_history.sql`
16. `20261130130000_nexus_retry_failed_platform_variant.sql`
17. `20261201010000_nexus_single_job_idempotency.sql`
18. `20261201020000_nexus_review_revision_jobs.sql`
19. `20261202010000_nexus_studio_settings.sql`
20. `20261202020000_nexus_public_trend_observations.sql`
21. `20261202031100_nexus_atomic_studio_job_create.sql`

> The list above currently enumerates 21 filenames in the repository audit snapshot while the remote-ledger comparison reported 20 pending. Before applying anything, regenerate the exact pending set from the current remote migration ledger and repository directory; do not infer missing/applied status from this static list. Resolve the discrepancy first.

## 3. Safe rollout sequence

### Phase A — preflight (read-only)
- Freeze concurrent schema changes and record the exact PR head and migration file hashes.
- Take a provider-managed database backup and verify its restore procedure in an isolated project.
- Capture current table/column/index/constraint/RLS/policy/function/grant inventory for every object touched by pending SQL.
- Compare remote migration ledger with repository filenames; require a one-to-one exact pending set and stop on any drift.
- Run the isolated Supabase migration replay/lint workflow against the exact candidate head.
- Review every destructive statement, function replacement, grant/revoke, trigger, and data backfill.

### Phase B — core transactional and upload safety
- Apply OAuth cleanup and approved private schedule / due-upload claim migrations.
- Apply upload recovery and daily-cap controls.
- Validate claim idempotency, ambiguous outcome quarantine, daily cap boundaries, and private-only approval gates.
- Keep upload worker disabled during schema rollout.

### Phase C — platform variants and production batching
- Apply platform-variant inventory, review, production-batch, capacity, and canonical-original migrations.
- Validate atomicity, one-original/multiple-derived relationship, review state transitions, idempotency, and rollback behavior.
- Keep render and upload workers disabled until database assertions pass.

### Phase D — TikTok inbox controls
- Apply delivery budget, provider-bound credentials, consent, status read, and delivery history migrations.
- Verify tenant isolation, consent revocation, credential provider binding, budget enforcement, and no accidental public posting.
- Do not enable TikTok delivery without app/creator approval and an explicit private test plan.

### Phase E — job lifecycle and Studio/trend schema
- Apply failed-variant retry, single-job idempotency, and review-revision migrations.
- Apply Studio settings, public trend observations, and atomic Studio job creation migrations.
- Validate Studio settings transactionality and RLS using two authenticated users in separate workspaces.
- Verify trend observation writes are service-role-only and authenticated reads are workspace-independent only where the product explicitly intends public shared trends.

### Phase F — worker activation (separate approval)
- First verify Supabase service-role secret is available only to the hosted worker runtime; never expose it to browser/client bundles.
- Verify the hosted trend worker's persistent SQLite volume is mounted and has a valid radar DB.
- Run one supervised trend scan in a staging project and inspect source success/failure metadata, timestamps, and persisted counts.
- Enable `NEXUS_TREND_WORKER_ENABLED=true` only after migrations and staging verification; monitor first cycle and keep six-hour default polling unless operational evidence justifies change.
- Enable render/upload/scheduled workers separately, one at a time, after dedicated acceptance tests. No worker should be activated merely because its schema exists.

## 4. Acceptance checks after each phase

- Migration ledger records exactly the expected new versions; no duplicate or skipped version.
- API health, Auth/JWKS validation, and workspace membership checks remain healthy.
- RLS matrix passes for owner, member, unrelated authenticated user, and anon.
- Job creation/retry/revision and upload claim tests prove idempotency under concurrent requests.
- Private-upload approval gates remain enforced; no public upload occurs in acceptance.
- Trend signals, scans, and observations show source-attributed values and honest missing/stale status; never synthesize historical observations.
- Backup restore test succeeds before moving to the next phase.

## 5. Rollback and stop conditions

- Prefer forward-fix migrations for additive schema changes; do not blindly reverse data-bearing migrations.
- Stop immediately on migration drift, unexpected row counts, RLS regression, changed function ownership/grants, lock contention beyond the approved window, API health degradation, or failed backup verification.
- Record exact failed migration, SQLSTATE, lock/statement duration, and before/after schema inventory.
- Restore only into a verified recovery target using the approved provider procedure; do not improvise destructive production rollback SQL.
- Keep workers disabled during rollback and until the database is revalidated.

## 6. Owner-controlled gates

The following are not safe to perform autonomously from this session:
- Approving a production migration window and backup/restore point.
- Supplying or rotating OAuth, service-role, encryption, or provider credentials.
- Activating hosted workers or changing production Auth/security settings.
- Authorizing a real YouTube/TikTok upload, even if private.
- Purchasing a higher Vercel/Supabase plan.

No user-facing approval is inferred from a generic “continue” message for these irreversible or externally visible actions.

## 7. Explicit non-claims

CI success proves the isolated migration replay, code tests, and render tests for their tested environments. It does not prove that pending migrations are installed remotely, live trend ingestion is running, a provider account can upload, or a local Ollama device can render successfully.
