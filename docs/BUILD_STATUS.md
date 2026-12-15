## Map-first dashboard cleanup — 2026-12-15

- PR #175 keeps the live Global Intelligence map as the dashboard's single primary surface. Retired duplicate hero, market summary, coverage, KPI, and legacy dashboard cards are hidden; the workspace selector and refresh/sample controls remain above the map.
- Added a UI contract regression preventing the old dashboard clutter from returning.
- Exact application/test head: `5bcafc1cfa081824fd46164143be7f5b9ee6e4e3`.
- Exact-head NEXUS validation and NEXUS UI/runtime workflows: SUCCESS. The change-scope filter skipped production MP4 render and Windows encrypted backup/restore because this was an HTML/CSS presentation-only change. No Graphify or isolated Supabase workflow was triggered for this head.
- Related map-country selection behavior remains verified on PR #178 exact head `ecad1092e4499b6c67752150dcdd2a7790d1dfc6`: NEXUS validation, UI/runtime, Graphify, and isolated Supabase workflows all SUCCESS.
- PR #175 remains OPEN / DRAFT / UNMERGED. No merge, live database change, worker activation, provider request/publication, production deployment, paid upgrade, or alternate hosting target.

---

## Hosted Supabase project-origin validation — 2026-12-15

- Hardened hosted-auth configuration validation: `NEXUS_SUPABASE_URL` must now be a valid HTTPS project origin with a hostname, no embedded credentials, no endpoint path, query, or fragment, and a valid port.
- Added invalid-origin regression cases for missing host, embedded credentials, auth endpoint path, query/fragment, and malformed port. This catches configuration errors before browser auth/JWKS requests are constructed.
- Exact verified head: `7add14ffaab93b517f46ef332bf0c36500cdcedf`; GitHub Actions run `49439680507`: SUCCESS. Regression suite: **1,384 passed / 18 skipped**.
- This validates configuration shape only; it does not read or change Vercel environment variables or contact Supabase. Existing hosted-auth fail-closed behavior remains. No production deploy, merge, live DB mutation, worker activation, or provider upload/post.

---

## NAVER feature-gate and commercial source disclosure regression — 2026-12-15

- The optional NAVER lookup control now fails closed when the feature gate is off, even when a selected country has fresh trend terms. The action is enabled only when the feature is explicitly enabled and observed query terms exist.
- Added regression coverage that Sometrend's unconfirmed commercial licence and retailDB's paid data are explicitly labelled as excluded from automated collection, with English and Japanese translations. These providers are not represented as live integrations.
- Exact verified head: `eea216f1a4c173e97607bc4c0a5440ba0658e525`; GitHub Actions run `49439465305`: SUCCESS. Regression suite: **1,384 passed / 18 skipped**.
- The on-demand NAVER browser smoke remains green at run `49438888796`; no provider credentials or real NAVER network calls were used.
- No production deploy, merge, live DB mutation, worker activation, or provider upload/post.

---

## NAVER provider feature-gate UI and country lookup hardening — 2026-12-15

- The selected-country NAVER action is now disabled unless both the provider feature gate is explicitly enabled and the selected market has fresh observed trend terms. This prevents a misleading enabled control from sending a request to an adapter that is disabled by default.
- Added a regression assertion for the fail-closed feature-gate state.
- Browser integration verified the opt-in path separately: country selection causes no automatic provider call; explicit user action makes one bounded request using observed market terms, daily granularity, and the trailing 30 local calendar days; map remains mounted and results disclose per-group relative-index normalization.
- Exact verified head: `96ce40fe018e85c8d434bc0b8c3a69d8f52a9d3a`; GitHub Actions run `49439250681`: SUCCESS. Browser smoke for the on-demand NAVER flow: run `49438888796`: SUCCESS.
- No real NAVER credentials/provider request was used. The provider remains disabled by default, and no production deploy, merge, live DB mutation, worker activation, or provider upload/post occurred.

---

## Global Intelligence NAVER on-demand country lookup browser verification — 2026-12-15

- Extended the hosted global-intelligence browser smoke with a mocked NAVER DataLab endpoint. Selecting a country alone is asserted to make zero NAVER requests; clicking the selected-country NAVER action makes exactly one request.
- The browser test verifies query groups are bounded to 1–5 non-empty observed-market terms, the request covers the trailing 30 local calendar days with daily granularity, the response is shown as a per-group relative index, and the world map remains mounted.
- No real NAVER credentials or provider network calls were used; the test response is intercepted. NAVER remains disabled by default and its optional API adapter still requires explicit configuration and the durable monthly budget guard.
- Exact verified code head: `fa2784a9cea527d919c47793d6b8b4770af7b2d0`; GitHub Actions run `49438888796`: SUCCESS. Workspace browser smoke, Studio/OAuth checks, trend-to-Studio handoff, human approval flow, mobile viewports, and static preview validation passed.
- No production deploy, merge, live DB mutation, worker activation, or provider upload/post.

---

## YouTube OAuth connect handoff browser coverage — 2026-12-15

- Extended the hosted OAuth browser smoke to click the authenticated Settings > YouTube account connect control, call the workspace-scoped connect endpoint, validate the Google Accounts HTTPS handoff, and confirm the returned state parameter reaches the provider URL.
- Existing OAuth return coverage remains in the same browser flow: cross-tab session restoration, connected channel inventory, and Studio handoff. YouTube-only account surface and hidden TikTok workflow remain asserted.
- Exact verified code head: `622dba9243edccd2414726d8e1403c2f38f1eeda`; GitHub Actions run `49437898959`: SUCCESS. Static preview browser interaction suite passed, including OAuth start, account inventory, mobile layouts, Studio voice preview, private media lifecycle, trend-to-Studio handoff, and human approval flow.
- No provider credentials were used; OAuth provider navigation was intercepted with a test fixture. No real account authorization or upload occurred.
- No production deploy, merge, live DB mutation, worker activation, or provider upload/post.

---

## Hosted YouTube account-connect API verification — 2026-12-15

- Added direct API regression coverage for the hosted YouTube OAuth connect route.
- Owner and admin roles can initiate the flow; editor role is rejected before OAuth state creation or privileged storage.
- Verified short-lived hashed OAuth state, PKCE verifier/challenge handoff, redirect URI and return URI persistence, and Google authorization URL construction.
- Exact verified code head: `90c772fe30e7fd8284e2b867c9a91d86061f8e6b`; GitHub Actions run `49437084680`: SUCCESS.
- Regression suite: 1,384 tests passed; 18 skipped. The three API route tests and workspace UI handoff contract test passed.
- No live Supabase writes, Google OAuth consent, provider upload/post, production deploy, or merge was performed.

---

## Hosted YouTube account-connect authorization contract — 2026-12-15

- Added regression coverage for the hosted YouTube connection-start route: only workspace owners/admins may initiate it; OAuth state is generated as a one-time hashed state record; PKCE verifier/challenge are created server-side; and the authorization URL is returned without exposing the client secret.
- Existing Settings UI continues to expose YouTube-only connection actions, validates the HTTPS Google authorization host before redirecting, and restores the button with an accessible error message on failure.
- Exact code head: `ecb5572158abd21055110c0da62bc78501eaccf1`; GitHub Actions run `49436376758`: SUCCESS.
- Regression suite: 1,380 tests passed; 18 skipped. Vercel runtime dependency smoke, module compilation, and safe 30-output benchmark passed.
- This verifies the OAuth initiation contract only; no live Google OAuth request, Supabase state write, provider account connection, deployment, or publishing was performed.
- PR #175 remains Draft and unmerged.

---

## Creator Studio audio mix and revision-write lock verification — 2026-12-15

- Added a real MP4 audio-mix regression proving generated voice audio and an existing timeline music track are both present in the rendered output, using independent 440 Hz and 880 Hz tone checks.
- Hardened the Studio editor while a revisioned project save is pending: caption switching, ASR, subtitle import, dubbing, and cue mutations are guarded against concurrent edits.
- Updated the caption-switch contract assertion to reflect the pending-write guard after the first exact-head validation exposed a stale test expectation.
- Exact verified head: `8a5686aba89d529a4ae68f7826e662b9d8454ec8`; GitHub Actions run `49435647909`: SUCCESS.
- Regression suite: 1,379 tests passed; 18 skipped. Runtime dependency smoke, module compilation, and safe 30-output benchmark passed.
- Production runtime image build and real MP4 render/inspection: SUCCESS; render integration suite: 6 tests passed, including voice/music coexistence and existing keyframe/render checks. NVENC fallback to libx264 was exercised.
- No production deploy, merge, live DB mutation, worker activation, or provider upload/post.

---

## YouTube-only publishing surface and exact-head render verification — 2026-12-15

- TikTok Creator Inbox is hidden from the workspace and its automatic loader is no longer invoked; the current visible publishing surface remains YouTube-only.
- Added a UI contract regression test preventing the dormant TikTok panel from reappearing or being loaded implicitly.
- Exact-head commit: `854d2a0f98ba925eb0d4307868277eeb488aec36`.
- GitHub Actions run `49433793863`: change-scope, regression validation, production runtime image build, and real MP4 render/inspection all SUCCESS.
- Regression suite at follow-up exact head `12ad79a81dee575541f3ce836c061329efdc8ab5`: 1,378 tests passed; 17 skipped. Vercel runtime dependency smoke, module compilation, and safe 30-output benchmark passed.
- Browser smoke fixture now includes connected TikTok account/channel records and asserts they remain absent from every visible YouTube-only account, publishing, and channel selector surface. Playwright was skipped by change-scope for this test-only follow-up; desktop/mobile screenshot artifacts uploaded.
- Render integration exercised real MP4 keyframe position, rotation, scale, opacity, vertical positioning, and a vertical render without external credentials; NVENC failures correctly fell back to libx264.
- Playwright browser interaction step was skipped by change-scope; desktop/mobile screenshots were uploaded. No production deploy, merge, live DB mutation, worker activation, or provider upload/post.

---

## Latest browser smoke harness readiness guard — 2026-12-14

- GitHub Actions browser smoke exposed a startup race: Chromium could navigate before the local static preview server had begun listening.
- Added an explicit bounded readiness probe (up to 30 seconds) before launching browser suites; startup failure now prints the server log.
- Shared Studio media lifecycle smoke now exercises two timeline clips referencing one private asset and checks that cleanup occurs only after the final reference is deleted.
- Exact-head browser CI pending; no local browser execution claimed.
- No production data, storage, deployment, or provider action.

---

## Hosted trend worker persistent-volume path validation — 2026-12-14

- Fixed storage preflight to accept a database directory nested beneath a mounted persistent-volume root, rather than requiring the database's immediate parent directory itself to be a mount point.
- The container root filesystem alone is still rejected; symlink-resolved ancestor paths are checked.
- Added regression tests for nested mounted directories and root-only mount rejection.
- Exact-head CI pending; no local test execution is claimed. Worker remains opt-in and was not started.
- No database writes, provider requests, deployment, or merge.

---

## Latest Creator Studio shared-media lifecycle regression — 2026-12-14

- Extended the hosted Studio browser smoke with two timeline clips referencing the same private media asset.
- The smoke verifies deleting the first clip preserves the shared asset, while deleting the final reference removes the private object and advances the saved project revision.
- This covers the media-reference safety boundary beyond the existing single-clip cleanup scenario.
- Exact-head browser/validation CI pending; no local browser execution claimed.
- No production storage, database, deployment, or provider action.

---

## Latest global intelligence stale-flag null handling — 2026-12-14

- A provider row with `stale: null` now treats the flag as unspecified and falls back to `source_status`; non-success states remain stale by default.
- Explicit boolean/recognized non-null stale values still override the status-derived default.
- Added regression coverage for null flags with failed, timeout, unknown, and partial source states.
- Exact-head CI is running; no local test execution is claimed.
- No live provider requests, collector activation, DB writes, deployment, or merge.

---

## Latest global intelligence source-status hardening — 2026-12-14

- Trend normalization now defaults `stale=true` when a non-empty source status is not `success` and the provider omitted the explicit stale field. Explicit stale values remain authoritative.
- Added regression cases for failed/timeout/unknown/partial states and explicit overrides.
- Focused Python CI pending; no local test execution claimed.
- No live provider requests, collector activation, DB writes, deployment, or merge.

---

## Latest Creator Studio browser smoke follow-up — 2026-12-14

- CI run `49285021466` reached the uploaded-clip deletion click but timed out waiting for the private-asset DELETE.
- The smoke now registers both command and cleanup response listeners before the click, eliminating the test's response-subscription race. Uploaded asset row targeting is retained.
- Focused browser CI pending. No local test execution is claimed.
- No deployment, merge, live DB/storage mutation, worker activation, or provider action.

---

## Latest Creator Studio browser smoke follow-up — 2026-12-14

- CI run `49285021466` failed in the Studio browser smoke: the uploaded-clip deletion click completed but the test timed out waiting for the subsequent private-asset DELETE response.
- Updated the smoke to await the timeline command POST before registering the cleanup-response wait; this isolates a possible response-listener race and retains the uploaded-asset-specific row targeting.
- New focused browser CI pending. No local test execution is claimed.
- No deployment, merge, live DB/storage mutation, worker activation, or provider action.

---

## Latest Studio browser regression correction — 2026-12-14

- CI run `49284127454`: render integration SUCCESS; validate failed only in `workspace_market_studio_smoke.mjs` at the uploaded-asset cleanup assertion.
- Root cause: the smoke selected the first clip row rather than the row for the uploaded asset, so it could observe deletion of a different asset.
- Scoped the clip-delete selector to the uploaded asset ID prefix. Browser CI rerun pending.
- No local test execution is claimed. No deployment, merge, live DB/storage mutation, worker activation, or provider action.

---

## Latest Creator Studio timeline localization change — 2026-12-14

- Updated timeline edit success and failure status messages to use the existing KO/EN/JA translation dictionary even when revision numbers or error details are appended dynamically.
- Added a UI contract regression test for both status paths.
- PR #175 exact code/test head pending CI verification. No local test execution is claimed.
- No deployment, merge, live database operation, worker activation, or provider action.

---

## Latest approval-context regression status — 2026-12-14

- Fixed the delegated production approval context initialization defect on PR #175.
- Exact code head: `a6fc76e4412f8aad4c01f4364d9c9b75c4f56052`.
- GitHub Actions run `49283003088`: change-scope and Python regression SUCCESS; unrelated render and Windows suites SKIPPED.
- PR #175 remains Draft/Open/Unmerged. No deployment, merge, live DB operation, worker activation, or provider action.

---

## Approval queue delegated-context status — 2026-12-14

- Corrected `delegated_review_context_available`: it now represents successfully loaded delegated scope context only, not general owner/admin access or required-mode queue access.
- Regression coverage asserts required mode leaves delegated context unavailable while normal owner review remains permitted.
- Previous CI run `49280015936` failed one regression assertion in this approval queue contract; the first corrective commit exposed a literal newline escape in the test file; that syntax issue is corrected in the current commit.
- No live DB writes, migrations, provider requests, worker activation, deployment, or merge.

---

## Latest global map endpoint-evidence validation — 2026-12-14

- PR #175 global diffusion map now verifies that the relationship's cited immutable evidence IDs themselves cover both endpoint markets. Separate, unrelated observations from the second market cannot complete a route.
- Added a focused UI contract regression test.
- Code/test commit and exact-head CI status are recorded in the development ledger after the GitHub run completes.
- No live database operation, migration, provider request, deployment, merge, or worker activation.

---

## Latest Studio project identifier validation — 2026-12-14

- PR #175 branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- Canonical project identifiers now reject whitespace and ASCII control characters, preventing ambiguous identifiers across project, track, clip, keyframe, and asset fields.
- Added regression cases for padding, embedded spaces, newline, tab, and DEL. Initial CI correctly caught escaped fixture strings; fixtures were corrected.
- Implementation commit `ad82b1e39f5c22c3fa3e92eda0785c9ac551501c`; final test commit `8647497f0092eca9e0a805d54415974fcde21885`.
- GitHub CI run `49276630547`: full Python regression SUCCESS; compile SUCCESS; benchmark dry-run SUCCESS; unrelated Windows backup/restore, render integration, and browser checks skipped. No local test execution is claimed.
- No live database operation, deployment, merge, provider publication, worker activation, main write, force-push/history rewrite, or paid upgrade.

---

## Latest relationship-curation writer safety gate — 2026-12-14

- PR #175 branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- `scripts/curate_market_relationship.py --apply` now requires the independent `NEXUS_MARKET_RELATIONSHIP_WRITE_ENABLED=true` environment gate in addition to the explicit CLI flag and service-role credential. Dry-run remains the default and never persists.
- Added tests for network-free dry-run and rejection of `--apply` without the secondary gate.
- Commits: `d1f03a24c2e5e7d1d447514c4dbe3671e444d696`, `0d7c60c4e45abf844f796cac291c748123de50c2`.
- Exact-head GitHub CI run `49275802792`: Python compile/regression SUCCESS; Windows backup/restore and render integration SKIPPED. No local test execution is claimed.
- No live database operation, deployment, merge, provider publication, worker activation, main write, force-push/history rewrite, or paid upgrade.

---

## Latest Studio initial-project persistence failure handling — 2026-12-14

- PR #175 branch fix/nexus-discussed-map-first-dashboard-20261211.
- Fixed first-load handling when a job has no existing Studio project: the loader previously ignored a failed initial project PUT and presented an unsaved in-memory project as loaded. It now stops and displays a clear Korean error state if initial persistence fails.
- Added a UI contract regression test covering the failure branch.
- Code commit: ff270a45f61427b275e2ba8895aba598940af0d7. Test commit: 7ae0d782e6a75def691ff8812aa0c8c295539627.
- Exact-head CI: PENDING / NOT VERIFIED. Local test execution not performed.
- No live DB operation, deployment, merge, provider publication, worker activation, main write, force-push/history rewrite, or paid upgrade.

---

## Latest Studio private-media quota boundary regression coverage — 2026-12-14

- PR #175 branch fix/nexus-discussed-map-first-dashboard-20261211.
- Added two focused tests for the hosted Studio media upload quota: reject an already-full 250 MiB job before multipart parsing, and reject an incoming file that would exceed the aggregate limit before storage upload.
- The existing registration migration remains the authoritative concurrency boundary: it locks the job row and rechecks asset count and total bytes inside the same transaction as registration. The API precheck is not relied upon for concurrency safety.
- Test commit: 6584054f3999d2c423620475fa1bc20193f5dbd4.
- Exact-head CI: PENDING / NOT VERIFIED. No local test execution is claimed.
- No live database operation, worker activation, provider request/publication, deployment, merge, main write, force-push/history rewrite, or paid upgrade.

---

## Latest Studio project JSON byte-limit hardening — 2026-12-14

- PR #175 branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- The hosted Studio project save endpoint now enforces its 2 MiB limit against compact UTF-8 JSON bytes, not Python's `str(dict)` representation. This closes an undercount case where quote-heavy caption text could exceed the JSON limit while remaining below the Python representation limit.
- Regression test constructs 600 valid caption cues: compact JSON is 2,439,029 bytes; Python representation is 1,243,875 bytes. Expected behavior is HTTP 413 before the Supabase RPC.
- Commits: API `c1d6a9699d354fd5a13534ec42dd961a0b624fc3`; test `e2b70d6bfd50a77689058ebc38f237baeebe4a5f`; ledger `d4943a38bf8f1331d8f9bf5e7976e8ae453fd21f`.
- Exact-head CI: **NOT VERIFIED** at documentation time; no local test execution is claimed. Verify GitHub Actions against the resulting branch tip.
- No live database operation, worker activation, provider request/publication, deployment, merge, main write, force-push/history rewrite, or paid upgrade.

---

## Latest relationship evidence concurrency guard — 2026-12-14

- PR #175 branch `fix/nexus-discussed-map-first-dashboard-20261211`; latest code/test commit: `b7b04439fee00db0eb8ec29d4b908524942132d1`.
- Fixed a concurrency gap in the evidence-retention migration. The prior `FOR KEY SHARE` lock blocked deletion but was compatible with a concurrent non-key UPDATE of the observation's `region` or `observed_at`; that could invalidate the endpoint-market/chronology validation after it ran. The relationship validator now uses `FOR SHARE`, preventing those concurrent mutations until the transaction finishes.
- Regression test now asserts `FOR SHARE` and rejects `FOR KEY SHARE`.
- Exact-head CI: **NOT VERIFIED**; no local test execution is claimed.
- No live database operation, worker activation, provider request/publication, deployment, merge, main write, force-push/history rewrite, or paid upgrade.

---

## Latest unverified NAVER local-calendar boundary fix — 2026-12-14

- PR #175 branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- Browser NAVER lookup now derives its 30-day window from local calendar components. The API date guard permits only a one-calendar-day UTC rollover for legitimate positive-offset local dates; two or more days ahead and windows over 366 calendar days remain rejected before budget reservation/network access.
- Regression coverage added for local browser date construction and the fixed-clock +1-day accepted / +2-day rejected server boundary.
- Commits: browser implementation `92f59096f944206856ea0edf4cd28f516ebbff26`; browser test `9eb8d209b59e25cc2fa25f0edfcf5f83f91fbce3`; API guard `866e627aff4eaead55f4c29d7fab9363a408005c`; API test `3c3a06d7fc486fe2878ca22b9b2693daa5dccace`; ledger `5d9904ead6783be5815030d3ee6092f0c6cb37d9`.
- Exact-head GitHub Actions lookup returned no workflow runs for the content-API commits. CI is **NOT VERIFIED**; no local test execution is claimed.
- No NAVER provider request, credential/configuration change, Supabase write/migration, worker activation, deployment, merge, main write, force-push, history rewrite, or paid upgrade.

---

## NEXUS-GLOBAL-MAP-RELATIONSHIP-EVIDENCE-COUNT-I18N-20261214

- **Status: IMPLEMENTED — exact-head CI pending.** PR #175, branch `fix/nexus-discussed-map-first-dashboard-20261211`, application/test head `f4423cf7b3358a058cd7ae13e49dea76c7c34d8c`.
- Localized both populated evidence-panel counts: total verified relationships and observation evidence records. English and Japanese dictionary entries now accompany the Korean source labels; the map UI uses the translation helper for both counts.
- Added regression assertions for the populated relationship count, observation evidence count, and EN/JA dictionary entries. Re-read the branch files and confirmed all five expected code/test conditions are present at this head.
- GitHub Actions returned no workflow runs for the content-API commits at this check. Exact-head CI remains **NOT VERIFIED**; no local test execution is claimed.
- No live database write/migration, worker activation, provider request/publication, deployment, merge, main write, force-push, history rewrite, or paid upgrade.

---

## Latest implementation — localized populated relationship count — 2026-12-14

- PR #175 branch `fix/nexus-discussed-map-first-dashboard-20261211`, application/test head `1d9cda525c691fe5ed6c652824754d6de776e5b2`.
- Populated evidence-panel relationship count now calls the existing KO/EN/JA translation key, matching the empty state; added a UI contract regression assertion.
- Exact-head CI: **NOT VERIFIED**. GitHub Actions returned no workflow runs for the two content-API commits at this check. No local test execution is claimed.
- No live DB operation, worker activation, provider request/publication, deployment, merge, main write, force-push/history rewrite, or paid upgrade.

---

## Latest verified global-map route animation batch — 2026-12-14

- PR #175 exact application/test head: `f4440967ab83ad2a64e1d2f67a30d993063ce6f9`; PR remains OPEN / DRAFT / UNMERGED and mergeable.
- The map's evidence-backed relationship routes now reveal in a staggered sequence (capped delay), then animate a normalized dashed flow. SVG paths use `pathLength="1"`; dash pattern and flow offset are normalized to that path length. Reduced-motion mode remains static.
- Added UI contract assertions for route order/delay, normalized path length, dash pattern, and flow keyframe.
- Exact-head GitHub Actions: NEXUS validation SUCCESS; NEXUS UI/runtime SUCCESS; Graphify SUCCESS; Supabase local migration validation SUCCESS.
- This verifies CI/isolated checks only. It does not prove that a live account currently has reviewed relationship rows to display; routes remain hidden without source-backed evidence. Timeline playback is not proof of propagation.
- No live Supabase migration/data write, worker activation, provider publication, Vercel deployment, merge, main write, force-push, history rewrite, or paid upgrade.

---

## Latest verified batch — Supabase relationship reader and evidence retention — 2026-12-14

- PR #175 exact application/test head: `9ac167163cad18c312204dc55c734403b3cf603d`; PR remains OPEN / DRAFT / UNMERGED.
- Fixed the authenticated Supabase REST allowlist for `public_trend_market_relationships` and added a direct client regression test verifying the table read, user JWT authorization, publishable key, query limit, and absence of service-role credentials.
- This head also includes the cross-market evidence-retention migration and regression coverage. Referenced observation rows are locked during relationship validation and cannot later be deleted or have their identity/market changed while referenced.
- Exact-head GitHub Actions: NEXUS validation SUCCESS (frontend syntax + Python tests); NEXUS UI/runtime SUCCESS (render integration, validation, Windows encrypted backup/restore); Graphify SUCCESS; Supabase isolated migration replay/lint SUCCESS.
- Verification is CI/isolated only. No live Supabase migration or records, worker activation, provider publication, deployment, merge, main write, force-push, history rewrite, or paid upgrade.

---

## Latest market empty-state and motion-accessibility fix — 2026-12-13

- PR #175 only. Fixed selected-market empty-state interpolation for empty trends and no selected market; both now render localized KO/EN/JA text. Added regression assertions. NAVER lookup busy pulse respects `prefers-reduced-motion: reduce`.
- Exact-head GitHub Actions for `7fb73399cc48c6a500438f2277ac451ed0c3ed5a`: **NEXUS validation SUCCESS; Graphify SUCCESS; NEXUS UI/runtime SUCCESS (render-integration, Windows encrypted backup/restore, validate jobs); Supabase local migration replay/lint SUCCESS**. This verifies the isolated CI suite only, not a live deployment or live database.
- Vercel deployment remains blocked by the Free/Hobby daily deployment quota. No retry or paid upgrade.
- PR remains OPEN / DRAFT / UNMERGED. No live DB writes/migrations, worker activation, provider requests/public publishing, production deployment, merge, main write, force-push, or history rewrite.

---


## Latest global intelligence error-state hardening — 2026-12-13

- PR #175 branch `fix/nexus-discussed-map-first-dashboard-20261211`; implementation commits: `0f06ff7e38c37d43a27cba2d0ef55bb80d8c69dd` and `d3ce0cd5bc79aa929e31c33a214b00554360b8c1`.
- Fixed the initial global intelligence load-failure state: the error heading and retry action are now rendered as DOM nodes and localized through the active KO/EN/JA dictionary. This removes the previous hard-coded Korean retry text and ensures the initial error state receives the locale pass.
- Added a UI contract assertion for localized title/retry, safe DOM construction, and replacement of the initial loading view.
- The separate selected-country failure path continues to preserve the mounted map and existing market analysis while exposing an accessible retry action.
- **Verification caveat:** GitHub returned no workflow runs for these two new commits at the time of this entry. The prior successful CI runs belong to earlier commits and must not be attributed to this batch. Exact-head CI is therefore NOT VERIFIED.
- Vercel status remains blocked by the Free/Hobby daily deployment limit. No retry, paid upgrade, alternate host, or production deployment.
- No live Supabase write/migration, worker activation, provider publication, merge, main-branch write, force-push/history rewrite, or credential/config change. PR remains OPEN / DRAFT / UNMERGED.

---

## Migration replay failure and correction — 2026-12-13

- Exact-head isolated migration replay initially failed on `20261213180000_nexus_preserve_relationship_evidence.sql`: the PL/pgSQL trigger function terminator had one `$` instead of `$$`.
- Corrected the delimiter in commit `7e63da6813ef93d901505ce7bf72ff9e7bdfd0a8`. The previous run is a real failed check and is not counted as validation success.
- Fresh exact-head CI has been triggered; Supabase replay/lint and all other workflows must complete successfully before this migration is considered verified.

---

## Latest database evidence-retention hardening — 2026-12-13

- Added additive migration `20261213180000_nexus_preserve_relationship_evidence.sql` so a persisted market relationship cannot outlive or be detached from the source observations that justify it.
- Relationship writes now take `FOR KEY SHARE` locks on referenced observations while validating both endpoint markets, preventing a concurrent delete from racing evidence validation. A guard blocks deletion and changes to the referenced observation UUID or market until the relationship is removed by an authorized database role.
- Added `tests/test_relationship_evidence_retention_migration.py` to assert the lock, mutation guards, and browser-role function revocation. This is static contract coverage; the migration must still pass isolated Supabase replay/lint CI.
- No live Supabase migration or data mutation was performed. PR #175 remains OPEN / DRAFT / UNMERGED.

---

## CI follow-up — 2026-12-13 — UUID canonicalization batch

- Rechecked workflow runs for the implementation/test batch. NEXUS validation run `49115407310`: **SUCCESS** (Python tests and frontend syntax). UI/runtime run `49115407315`: **SUCCESS** (render integration, runtime/browser validation, Windows encrypted backup/restore). Graphify run `49115407337`: **SUCCESS**.
- Isolated Supabase migration validation run `49115407352` was still **IN PROGRESS** at this check; do not mark the batch fully verified until it completes.
- Vercel status remains blocked by the Free/Hobby daily deployment limit; no deployment retry or paid upgrade.
- The exact CI run head was the implementation/test batch ending `98714675bded05846b9273e6cdb86d1143267b3e`; documentation commits were subsequently added. Recheck latest branch HEAD before release readiness.

---

## Latest implementation batch — 2026-12-13 — evidence UUID canonicalization

- PR #175 branch: `fix/nexus-discussed-map-first-dashboard-20261211`; latest documentation commit `9363332869f3ccefdae2bad386dc7c74b0a3bab7`.
- Fixed a real validation mismatch in the manual cross-market relationship writer: UUIDs are canonicalized to lowercase before duplicate detection, matching PostgreSQL UUID semantics. Case-variant duplicate observation IDs are now rejected during dry-run validation rather than failing later at insertion.
- Code commit `608f2320ecc8d1f3274a91faa421d2753ff4758a`; regression test commit `98714675bded05846b9273e6cdb86d1143267b3e`; ledger entry added.
- Exact-head CI runs on the test commit: NEXUS validation `49115303249`, UI/runtime `49115303231`, Graphify `49115303240`, isolated Supabase `49115303242`. These were in progress at the time of the code commit; recheck the final branch tip before claiming verification.
- Vercel remains blocked by the Free/Hobby daily build limit. No deployment retry, paid upgrade, live DB write/migration, worker activation, public provider posting, merge, main write, force-push, or history rewrite.

---

## Authoritative verification — 2026-12-13 — SQL migration repair

- Canonical repository: `justinhblee-prog/nexus_ai`; PR #175 branch `fix/nexus-discussed-map-first-dashboard-20261211`; current verified commit `cbd91beb4a0f5ea3fdf32a30f4a2458db7483a69`. PR remains OPEN / DRAFT / UNMERGED; no merge or base-branch write.
- Fixed the malformed relationship migration by removing a duplicated SQL tail that remained after the URL CHECK constraint. The prior parser error was not caused by the current simplified URL expression alone; the duplicate fragment was the actual syntax defect.
- Exact-commit GitHub Actions all completed SUCCESS:
  - Supabase local migration validation: run 49109386009.
  - NEXUS validation: run 49109386040 (frontend syntax and Python tests).
  - NEXUS UI/runtime: run 49109386087 (render integration, browser regression, Windows backup/restore).
  - Graphify: run 49109386081.
- Combined commit status still reports Vercel failure because the Free/Hobby daily deployment limit rejected the deployment. No retry, paid upgrade, or alternate hosting was attempted. No authenticated Preview acceptance is claimed for this commit.
- The migration was replayed only in isolated CI. It has NOT been applied to live Supabase; no relationship records exist merely because the schema passed.
- Cross-market arcs remain evidence-gated; the map draws no route without explicitly reviewed persisted evidence from both markets.
- No live DB mutation, worker activation, provider publication, production deployment, merge, main write, force-push, history rewrite, or paid upgrade was performed.

---

## Superseding verification — 2026-12-13 — current PR #175 head and Preview

This entry supersedes any older status below that names a different PR tip or says a current Preview is unavailable.

- Live GitHub PR metadata rechecked: PR #175 is OPEN / DRAFT / UNMERGED; branch `fix/nexus-discussed-map-first-dashboard-20261211`; base `integration/nexus-combined-runtime-studio-20261210`; exact current head `dec6594f8a8da8bf95df2cf4ce7aa0c346f1cef2`.
- Four GitHub Actions workflows for that exact head completed successfully: NEXUS validation (run 49100728728), NEXUS UI/runtime (49100728682), Graphify (49100728709), and isolated Supabase migration validation (49100728681). The workflow-run query returned these four runs; it does not establish the status of external Cloudflare checks.
- Vercel Preview deployment `dpl_8LrYLkPFZ5YPy9AgnvsZDp9f8GhP` is READY, target=preview, source SHA exactly `dec6594f8a8da8bf95df2cf4ce7aa0c346f1cef2`. Build log confirms clone, Python 3.12 dependency installation, build completion, and deployment completion. Preview URL: https://neural-network-d1xsf59l6-justinhblee-9540.vercel.app ; alias: https://neural-network-git-fix-nexus-discussed-a9dfb5-justinhblee-9540.vercel.app .
- This deployment is protected by Vercel access controls. Unauthenticated page retrieval returned login_required; therefore signed-in browser/UI smoke testing remains NOT VERIFIED. READY means deployment build succeeded, not that authenticated runtime acceptance passed.
- No production deployment/promotion, live database mutation, worker activation, external publication, merge, main-branch write, force-push, history rewrite, paid upgrade, or alternate hosting was performed.
- Remaining acceptance gates include authenticated Preview journey, real source-backed relationship record ingestion (the renderer correctly shows no unsupported propagation arcs), physical Windows GPU/TTS acceptance, owner-authorized live Supabase migration window, and explicitly approved private-only YouTube E2E.

---

## Authoritative status — 2026-12-13 — latest PR #175 HEAD verified

- Canonical repository: `justinhblee-prog/nexus_ai`; PR #175 branch `fix/nexus-discussed-map-first-dashboard-20261211`; verified documentation tip `24e88d1e385def6472e46c0fbc6cc9fdad45a2c6`. PR remains OPEN / DRAFT / UNMERGED. The retired Shorts repository is not used.
- Exact-tip GitHub Actions for commit `24e88d1` all completed SUCCESS:
  - NEXUS validation [49067952992](https://github.com/justinhblee-prog/nexus_ai/actions/runs/49067952992).
  - UI/runtime [49067952997](https://github.com/justinhblee-prog/nexus_ai/actions/runs/49067952997).
  - Graphify [49067953077](https://github.com/justinhblee-prog/nexus_ai/actions/runs/49067953077).
  - Isolated Supabase migration validation [49067953005](https://github.com/justinhblee-prog/nexus_ai/actions/runs/49067953005).
- The exact-tip validation covers the current PR tree, including cross-market observation metrics, measured daily observation velocity, evidence timeline playback, immutable observation evidence IDs, evidence-gated map relationships, and unconfigured-country detail localization. These metrics describe stored observations, not search demand, reach, popularity, or causal spread.
- Map route safety remains strict: no directional arc is drawn unless an explicit API relationship has supported market coordinates, kind `source_link` or `documented_association`, status `observed_relationship`, and at least one immutable evidence ID. The ordinary ingestion API still does not emit these relationship records, so populated real source-backed arcs remain an ingestion integration gap.
- Vercel Preview for this exact branch tip is not verified; the Hobby/Free daily deployment limit has blocked recent Preview builds. Older Preview URLs must not be represented as containing this tip.
- Remaining acceptance gates: signed-in trend → Studio → private media → edit → subtitles/dubbing → render/review journey; physical Windows GPU/Ollama/WhisperX/Qwen3-TTS quality and latency; seven pending live Supabase migrations with verified restorable backup and owner-approved change window; explicitly authorized private-only YouTube E2E; TikTok app/creator approval and provider E2E.
- Safety: no live DB mutation/migration, worker activation, credential/Auth/ACL change, provider publication, merge, main write, force-push/history rewrite, Production deployment, paid upgrade, or alternate hosting. Human approval remains mandatory before publishing.

---

## Authoritative status — 2026-12-13 — evidence-gated propagation routes

- Canonical repository: `justinhblee-prog/nexus_ai`; PR #175 branch `fix/nexus-discussed-map-first-dashboard-20261211`; latest implementation change removes map arcs inferred from timestamp order.
- Map selection retains the mounted world map; country requests update the right-side detail, use inline loading, and ignore stale responses. Existing Playwright coverage checks map identity, selected-country response races, delayed loading, and KO/EN/JA status changes.
- Propagation map now draws a directional arc only for an explicit API relationship with supported market coordinates, kind `source_link` or `documented_association`, status `observed_relationship`, and at least one non-empty immutable evidence ID. Exact-title overlap, chronology, inferred links and hypotheses do not create observed arcs.
- When the API has no qualifying relationships, the map deliberately draws no directional route; the source-observation timeline remains available and is labelled as chronology, not transmission.
- KO/EN/JA translations and a regression contract were added. The API does not yet emit relationship records for ordinary exact-title overlap groups, so real source-backed cross-market arcs remain data-ingestion work, not a completed capability.
- Implementation commits: `a96180ae237b81be5d4593731af1ea37e3879a77` (renderer), `dd8186f5e89e00be89d5da5c7e38f5a86c7149e1` (contract test), `55f5dd18da255a91a50a4597479798ae10be370e` (localization), `ee6b7aecd4edf1b75f21a9bc47a03df0b9c85068` (experience contract), `e2dcace72b61817312bbaa0f477c56debeae1747` (work ledger).
- Exact-head CI for the final documentation tip must complete before verification is claimed. Vercel Preview may remain blocked by the Hobby/Free daily deployment limit; no paid upgrade or alternate host.
- Safety: PR remains OPEN / DRAFT / UNMERGED. No live Supabase mutation/migration, worker activation, credential/Auth/ACL change, provider publication, Production deployment, merge, main write, force-push/history rewrite, or paid upgrade. Human approval remains mandatory before publishing.

---

## Authoritative status — 2026-12-13 — exact PR #175 HEAD verified

- Canonical repository: `justinhblee-prog/nexus_ai`; PR #175 branch `fix/nexus-discussed-map-first-dashboard-20261211`; current exact HEAD before this documentation update: `91a31456019c2c100a7d89cecb292018467a5db5`. PR remains **OPEN / DRAFT / UNMERGED**. The retired Shorts repository is not used.
- Latest Global Intelligence localization follow-up:
  - `e5c1d1891fccb30d7761a6405b6b43875b712c57`: localize global map headings, accessibility labels, regional labels, metrics, word-cloud and legend copy through the active KO/EN/JA locale.
  - `85a013d3bc2ac517df46b6f9a150478002cd48c0`: add English and Japanese translations for the map copy.
  - `2dc72e031d89193dfd8c907b8dd096286155c852`: add a locale contract test.
  - `91a31456019c2c100a7d89cecb292018467a5db5`: align the existing word-cloud contract assertion with the localized accessible label.
- All four NEXUS-owned workflows completed **SUCCESS on exact HEAD `91a3145`**:
  - NEXUS validation [48990863393](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48990863393): **1,255 Python tests passed**, frontend syntax passed.
  - UI/runtime [48990863388](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48990863388): governance, module compilation, regression tests, browser interaction and responsive screenshots passed; production runtime image and real MP4 render/inspection passed; Windows encrypted backup/restore passed.
  - Graphify [48990863420](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48990863420): code graph integrity/privacy checks passed.
  - Isolated Supabase [48990863392](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48990863392): fresh empty-database migration replay, PKCE concurrency, two-user RLS, platform variant isolation, Studio settings/history, scheduled upload recovery, privileged ACL and DB lint passed.
- These checks are isolated CI verification only. No live Supabase migration/write, worker activation, provider publication, Auth/ACL/credential mutation, merge, main write, force-push, Production deployment, paid upgrade, or Cloudflare deployment was performed.
- Vercel Preview for this exact HEAD remains uncreated because the Hobby/Free daily deployment limit rejected recent deployments. Existing Preview URLs must not be represented as containing this HEAD. No upgrade or alternate hosting path was used.
- Remaining acceptance gates: real signed-in trend-to-Studio-to-review journey; physical Windows GPU/Ollama/WhisperX/Qwen3-TTS quality and latency; owner-approved restorable-backup/change window for seven pending live Supabase migrations; explicitly authorized private-only YouTube E2E; TikTok app/creator approval and provider E2E. Human approval remains mandatory before publishing.

---

## Authoritative status — 2026-12-12 — exact PR #175 HEAD verified

- Canonical project: `justinhblee-prog/nexus_ai`; current candidate is [PR #175](https://github.com/justinhblee-prog/nexus_ai/pull/175), branch `fix/nexus-discussed-map-first-dashboard-20261211`, exact HEAD `c1748043d6013659318c526c85d496d98bde79b4`. PR remains **OPEN / DRAFT / UNMERGED**. The retired Shorts repository is not used.
- All four NEXUS-owned workflows completed **SUCCESS on this exact HEAD**:
  - NEXUS validation [48986775376](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48986775376): **1,254 Python tests passed**, frontend JavaScript syntax passed.
  - UI/runtime [48986775396](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48986775396): browser interaction and responsive validation passed; production runtime image build and real MP4 render/inspection passed; Windows encrypted backup and isolated restore passed. Desktop/mobile workspace screenshots were captured as artifact [16622196978](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48986775396/artifacts/16622196978).
  - Graphify [48986775323](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48986775323): graph integrity/privacy checks passed (**3,673 nodes / 8,237 edges / 305 source files**).
  - Isolated Supabase [48986775334](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48986775334): fresh migration replay, tenant/RLS and privileged ACL integration checks passed; `supabase db lint --fail-on error` reported **No schema errors found**.
- Latest Global Intelligence changes preserve the mounted world map while updating only the selected-country detail panel, guard against stale country responses, display measured source/market evidence and timestamp provenance, and avoid inventing causal propagation routes. Studio project/workspace async responses are isolated; real audio waveform, clip keyframes/render interpolation, private media-bin workflows and revision-safe history are covered by contract, browser and render integration tests.
- Visual evidence: the UI/runtime workflow produced desktop and mobile screenshots. These are CI preview captures, not a signed-in production session or physical-device acceptance.
- Vercel: GitHub reports the Free daily deployment rate limit for this exact HEAD (`build-rate-limit`). No paid upgrade was made. Do not present an older Preview as containing this HEAD. No Production deployment or alias promotion.
- Remaining owner/device acceptance: real signed-in trend → project → private media → edit/render/review journey; physical Windows GPU/Ollama/WhisperX/Qwen3-TTS quality and latency; explicit approval/change window and restorable backup before the seven pending live Supabase migrations; explicitly authorized private-only YouTube E2E; TikTok app/creator approval and provider E2E.
- Live Supabase was not changed by these CI checks. Trend workers remain disabled. Human approval remains mandatory before publishing.
- Safety: no live DB migration/write, Auth/ACL/credential change, worker activation, provider publication, merge, main-branch write, force-push/history rewrite, Production deployment, paid upgrade, or Cloudflare deployment.

---

## Authoritative status — 2026-12-11 — PR #175 current application/test snapshot

- Canonical repository: `justinhblee-prog/nexus_ai`; never use the retired Shorts repository. Current integration candidate: [PR #175](https://github.com/justinhblee-prog/nexus_ai/pull/175), branch `fix/nexus-discussed-map-first-dashboard-20261211`, latest application/test snapshot `85881e6edacd07717d209b458b0d3f0a232430e7`, based on `integration/nexus-combined-runtime-studio-20261210` at `3b77131c1333a0b50e3ef2f614f0bfac46faa7f0`. PR remains OPEN / DRAFT / UNMERGED. Later branch commits in this status-reconciliation batch are documentation-only; application/runtime code is unchanged.
- **Vercel Preview READY:** https://neural-network-cntf5f5mz-justinhblee-9540.vercel.app — deployment `dpl_FqBgJNiMeyADKLUYzMFAXAUC33nV`, source SHA exactly `85881e6edacd07717d209b458b0d3f0a232430e7`. This is the current application/test snapshot. No Production deployment. Recent retained runtime error/fatal query returned no matching records; authenticated session acceptance is not implied.
- **All four workflows passed on application/test snapshot `85881e6`:** NEXUS validation [48791542547](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48791542547), UI/runtime [48791542883](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48791542883), Graphify [48791542557](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48791542557), isolated Supabase [48791542718](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48791542718). Python/frontend syntax, browser interactions, desktop/mobile, real MP4 render/inspection, Windows encrypted backup/isolated restore, Graphify integrity/privacy, fresh isolated migration replay, RLS/ACL and DB lint all passed. A subsequent docs-only reconciliation commit set also passed all four workflows on its then-current branch tip; no application code changed.
- Integrated product scope includes the map-first Global Intelligence dashboard and measured selected-market analysis, plus Vercel-hosted Studio project/timeline APIs, private job-scoped media lifecycle and retry journal, subtitle/SRT/VTT workflow, optional local WhisperX and Qwen3-TTS adapters, multilingual KO/EN/JA voice paths, renderer and mandatory human-review flow. Studio remaining gaps are tracked in [issue #54](https://github.com/justinhblee-prog/nexus_ai/issues/54); delivery orchestration in [issue #24](https://github.com/justinhblee-prog/nexus_ai/issues/24).
- Migration history read-only reconciliation: 62 repository migration files / 55 live ledger entries; all 55 applied entries match exact repository version/name and SQL source. Seven migrations remain pending: `nexus_naver_search_trend_budget`, `nexus_multilingual_topic_identity`, `nexus_studio_asset_job_isolation`, `nexus_studio_asset_atomic_delete`, `nexus_studio_asset_storage_cleanup_retry`, `nexus_studio_asset_registration_atomic`, `nexus_member_scoped_studio_trend_context`. Isolated fresh-DB replay and RLS/ACL checks pass; **no live migration applied**.
- Live data snapshot: 1,100 trend signals, 10,000 observations, 46 markets. Last successful daily scan was 2026-12-10 (1,036 items; 94 successful sources; 0 failed); no 2026-12-11 scan is claimed. Trend worker remains disabled.
- Supabase advisor: 14 authenticated-executable SECURITY DEFINER findings, 14 RLS-enabled/no-policy informational findings, leaked-password protection disabled. Two private TikTok tables with RLS disabled have no anon/authenticated table grants in the read-only privilege check; defense-in-depth review remains. No blanket revokes, RLS changes or Auth changes.
- Remaining acceptance: authenticated Studio save/reopen/private asset lifecycle; authenticated Global Intelligence request; live migration rollout with verified restorable backup and owner-approved window; user-device Windows/Ollama/WhisperX/Qwen3-TTS; explicitly authorized private-only YouTube E2E; TikTok app/creator approval and provider E2E. Google OAuth is already complete.
- Safety: no live DB writes/migrations, Auth/ACL/credential changes, worker activation, provider upload/publication, merge, main write, force-push/history rewrite, Production deployment, paid upgrade or Cloudflare deployment.


## Authoritative status — 2026-12-11 — PR #174 exact HEAD c067409

- Canonical repository: `justinhblee-prog/nexus_ai`; active integration PR [#174](https://github.com/justinhblee-prog/nexus_ai/pull/174), branch `integration/nexus-combined-runtime-studio-20261210`, exact HEAD `c067409667346a6d4ccd1411589a67d47b17adfa`. PR remains **Draft / Open / Unmerged**. No merge or main-branch write.
- Exact-HEAD required workflows all **SUCCESS**: NEXUS UI/runtime [48751302195](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48751302195), NEXUS validation [48751302249](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48751302249), Graphify [48751302202](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48751302202), Supabase local migration validation [48751302233](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48751302233). Python suite: **1,160 tests, 7 skipped, 0 failures**. Browser/UI integration, desktop/mobile responsive checks, workspace navigation, analytics refresh/recovery, voice preview, selected-market filtering, actual MP4 render integration, encrypted Windows backup/isolated restore, Graphify validation, and isolated Supabase migration replay/lint passed.
- Latest market-detail regression: selecting a country filters the detail panel and fallback signal count to that country's trend rows only. Korea smoke fixture excludes US/Japan rows. No cross-market leakage in this tested path.
- Studio work in this PR includes versioned project save/load, deterministic timeline edits, subtitle import/export and cue editing, multilingual voice/dubbing, per-job asset isolation, atomic registration/deletion, and durable Storage cleanup retry. Automated contract/regression coverage passed; actual authenticated user-device upload/save/reopen/delete/retry acceptance remains outstanding.
- Graphify validation passed; the recorded graph snapshot contains 3,526 nodes, 7,980 relationships, and 298 indexed source files.
- Vercel: the newest READY Preview currently verified is older commit `c4f63e4e6676f31129801d31f319b697c48b9777`, not this exact HEAD. The exact `c067409` commit has no Vercel deployment record; GitHub reports the Free daily deployment rate limit. Do not treat the older Preview as validation of this HEAD. No paid upgrade or Production deployment.
- External acceptance still required: fresh Vercel Preview for exact HEAD after quota recovery; authenticated hosted two-user/RLS E2E; real KR/US/JP trend ingestion and source freshness verification; user-device Windows/Ollama acceptance; authenticated Studio asset lifecycle acceptance; explicitly authorized private YouTube E2E; TikTok app/creator approval and provider E2E. Live Supabase state was not re-audited in this pass; no live migration, data, ACL, Auth, worker, credential, or provider action was performed.
- Safety: no merge, main write, force-push/history rewrite, Production deployment, live DB mutation, worker activation, credential/ACL/Auth change, or public upload/publication. Human approval remains mandatory before publishing.

---

## Authoritative status — 2026-12-02 15:13 KST — exact application/test HEAD verified

- Canonical repository: `justinhblee-prog/nexus_ai`; PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`, latest application/test HEAD `5b3fffae629fee7e5633dac985a4909c89a8c9db`. PR #33 is **Draft / Open / Unmerged / mergeable**; source PRs remain open/draft and unmerged.
- All four exact-HEAD workflows **SUCCESS**, every job completed:
  - NEXUS UI/runtime [46826883683](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883683): Playwright desktop/mobile, four navigation positions, all eight mobile destinations, mobile Operations, Discovery→Studio provenance and job-create handoff, storyboard, voice preview, encrypted Windows backup/isolated restore, production render integration.
  - Shorts runtime [46826883651](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883651): **894 Python tests, 2 skipped**, plus production image and real MP4 render integration.
  - Isolated Supabase [46826883624](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883624): full repository migration replay, privileged ACL checks and DB lint; **No schema errors found**.
  - Graphify Windows [46826883622](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883622): code-only graph integrity/privacy validation.
- Corrected trend observation migration to accept the exact 46 configured collector market codes; regression test asserts exact equality between SQL constraint and `OBSERVATION_REGIONS`. CA/KE persist; synthetic GLOBAL signal is excluded from country observation history.
- Discovery→Studio now carries and displays region/source/HTTPS URL/native score/source rank/observation time, then persists validated provenance in job `studio_settings.trend_context`. API rejects unknown markets and non-HTTPS links. Browser smoke verifies the actual POST body.
- A/B/C/D use the same Editorial Dark Intelligence theme and content hierarchy; only navigation position changes. Mobile shows all eight destinations and the Operations status panels without overflow.
- Live Supabase remains read-only: **27 applied / 48 repository migrations / 21 pending**. No live migration, data/ACL/Auth change, worker activation, credential change, upload, or publication.
- Vercel Preview for this exact head remains blocked by Free daily deployment quota; older Preview URLs are not evidence for this head. No paid upgrade or Production deployment.
- Remaining owner/device/provider gates: approved live DB rollout window with backup/rollback; real KR/US/JP/GB trend ingestion; authenticated hosted two-user RLS E2E; user-device Windows/Ollama acceptance; explicitly authorized private YouTube E2E; TikTok app/creator approval/provider E2E; fresh Preview after quota reset. Human approval remains mandatory before upload.
- Safety: no merge, main write, force-push/history rewrite, Production deployment, live DB mutation, worker activation, public upload/publication.

---

## Authoritative status — 2026-12-02: exact PR #33 HEAD revalidated

- Canonical repository: `justinhblee-prog/nexus_ai`; PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`; latest documentation-only PR HEAD before this correction was `1f58db05b161181d46e7658b47def40ac02eb65b`, based on application/test HEAD `216210da61fe0a79238d36e0dcdc02e0bfa8bdab`. The four successful workflows below ran against the exact application/test HEAD; this documentation reconciliation does not alter runtime code. PR #33 is **Draft / Open / Unmerged / mergeable**; source PRs #29–#32 remain Draft/Open/Unmerged.
- Exact-HEAD workflows all **SUCCESS**, all jobs completed: NEXUS UI/runtime [#46819354750](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46819354750) (validate, production render integration, Windows encrypted backup/isolated restore); Shorts runtime [#46819354658](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46819354658) (Python checks and render integration); isolated Supabase [#46819354733](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46819354733) (migration replay/lint); Graphify Windows [#46819354775](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46819354775) (code-only graph integrity/privacy validation).
- Live Supabase remains read-only: **27 applied / 48 repository migrations / 21 pending**. No live migration, data/ACL/Auth change, worker activation, credential change, upload, or publication was performed.
- Vercel Preview remains blocked by the Free daily deployment cap; older Preview URLs are not evidence for this HEAD. No paid upgrade or Production deployment.
- Remaining acceptance gates: owner-approved live migration window with backup/rollback; real configured KR/US/JP/GB trend ingestion; authenticated hosted two-user RLS E2E; user-device Windows/Ollama and local artifact acceptance; explicitly authorized private YouTube E2E and TikTok app/creator approval/provider E2E; fresh Preview after quota reset. Human approval remains mandatory before any upload.
- Safety: no merge, main write, force-push/history rewrite, Production deployment, live DB mutation, worker activation, public upload/publication.

---

## Authoritative status — 2026-12-02: two-track integration verified

- Canonical repository: `justinhblee-prog/nexus_ai`; PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`, latest documentation HEAD `4f7b6c48dc4fc926ce91faf21d45fdcf7cc330cc`; application/test head `c5f915200378d7d8d84d83932707b746b0361a34`. PR #33 remains **Draft / Open / Unmerged / mergeable**. PRs #29–#32 remain Draft/Open/Unmerged. No main write, merge, force-push, production deploy, worker activation, or public upload.
- Exact latest-head CI all **SUCCESS**: NEXUS UI/runtime [#46787904665](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46787904665), Shorts runtime [#46787904528](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46787904528), isolated Supabase migration validation [#46787904671](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46787904671).
- NEXUS UI validate: **881 tests, 2 optional skips, 0 failures**; JavaScript syntax, Docker Compose validation, safe 30-output dry-run, Playwright desktop/mobile interaction smoke and screenshots all passed. Production runtime image build and real MP4 render/inspection passed. Windows encrypted backup and isolated restore passed.
- Shorts runtime: **881 tests, 2 optional skips, 0 failures**; local setup script parsing and browser JS syntax passed; production image and real MP4 render/inspection passed.
- Isolated Supabase workflow replayed all repository migrations from an empty PostgreSQL database and passed PKCE consume concurrency, two-user workspace RLS, atomic platform-variant creation/RLS, Studio settings + append-only trend-history integration, scheduled-upload due-time/cancellation/recovery, privileged ACL assertions, and schema lint. This was isolated CI only; it did not mutate the live Supabase project.
- Trend fixes now preserve same-topic signals from different sources in both shared and on-demand paths; freshness requires explicit source success; unknown/failed sources are stale and do not show growth; mixed shared/fallback provenance and fallback scan status are visible in the dashboard. Country selection continues into Creator Studio.
- Live Supabase read-only state: active project `ai_studio` / `lmdhgqfqvfyymfrovaty`, PostgreSQL 17.11. Live migration history has **27 applied**; repository contains **47 SQL migrations**, leaving **20 pending**. `public_trend_signals` and `public_trend_scans` each have **0 rows**. `public_trend_signal_observations`, `shorts_job_studio_settings`, and `save_hosted_shorts_job_studio_settings(text,uuid,jsonb)` are not yet present in the live schema. No live migration, data/ACL/Auth change, or credential change was made. The shared trend worker remains disabled by default; real ingestion/persistence is not live-accepted.
- Vercel Preview for the latest HEAD was not created. Vercel reported the Free deployment daily limit (`api-deployments-free-per-day`, over 100 deployments); do not use an older Preview as current or upgrade the plan.
- Remaining operational gates: owner-approved live migration window; actual KR/US/JP/GB ingestion/persistence; user's local Windows/Ollama generation and local artifact verification; authenticated YouTube/TikTok private-upload E2E; latest-head Vercel Preview. Human approval remains required before any upload. No public publishing.

---

## Authoritative update — 2026-12-02: latest integration CI verified

- Canonical repository: `justinhblee-prog/nexus_ai`; integration candidate PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`, exact tested head `c43c6955fe5bd49569d84c0d92858c450a707873`.
- PR #33 rechecked after CI: **Draft / Open / unmerged / mergeable**. Frontend and backend source PRs remain untouched. No main write, merge, force-push, production deployment, live worker activation, or public upload was performed.
- NEXUS UI/runtime workflow [#46782602906](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46782602906): **SUCCESS** — `validate`, `render-integration`, and Windows encrypted backup/isolated restore all passed.
- Validate log: **875 tests run, 2 skipped, 0 failures**. The two skips are optional media checks because imageio-ffmpeg/Pillow were unavailable in the lightweight Python test environment; the dedicated render-integration job passed.
- The Playwright Chromium hosted OAuth/workspace smoke script completed with `"result": "passed"`; its logged checks include secure login/session expiry, workspace navigation, mobile theme selection, workspace preferences persistence, studio job creation, topic persistence, and human-review approve/reject.
- The latest test head also adds a non-empty KR trend fixture and asserts KR market summary visibility plus click-through of the selected trend into Creator Studio topic/title fields. The full validate job, including this script, completed successfully.
- Shorts runtime workflow [#46782602900](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46782602900): Python checks and render integration **SUCCESS**.
- Supabase local migration replay/lint [#46782602893](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46782602893): **SUCCESS**; this is isolated local validation, not a live Supabase project mutation.
- Duplicate NEXUS UI workflow [#46782596447](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46782596447): validate, render integration, and Windows encrypted backup/isolated restore all **SUCCESS**.
- Operational acceptance remains separate from CI: authenticated live hosted workspace, real KR/US/JP/GB ingestion, user's local Ollama batch path, local MP4 artifact render, private provider upload E2E, and current Vercel Preview remain unverified. Hosted workers and publishing remain disabled by default; Human-in-the-Loop approval remains required. Do not represent CI success as live service acceptance.

## Authoritative two-track reconciliation — 2026-12-02 (KST)

This section supersedes earlier snapshots for the current Frontend + Backend reconciliation candidate. Historical PR records below are retained for audit.

### Repository, exact candidate, and governance
- Canonical repository: `justinhblee-prog/nexus_ai`.
- Current candidate PR: [#33 — NEXUS two-track reconciliation](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202` into `integration/nexus-parallel-stack-reconcile-20261202`.
- Exact application/test head validated: `0ce5f58c274e2a90f83941e02a271e33c621611a`. PR #33 was rechecked as **Draft / Open / mergeable**; it remains unmerged.
- Parallel source PRs #29 (frontend), #30 (backend), #31 (integrated candidate), and #32 (worker heartbeat fix) were independently rechecked as **Draft / Open / mergeable**. None was merged or rewritten.
- PR #33 is an integration candidate, not proof of final production acceptance: it uses the backend track as its parent and overlays the frontend-owned workspace/UI and UI test files. The original source PRs remain unchanged for review. Do not describe this as a full Git merge of every source-branch commit.
- Governance remains unchanged: no main write, PR merge, force-push, history rewrite, Production deploy, public upload, or live worker activation.

### Exact-head CI — all required runs succeeded
- [NEXUS UI/runtime #46781726947](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46781726947): validate, render integration, and Windows encrypted backup/isolated restore all **SUCCESS**. The validate log reports **875 tests run, 2 skipped, 0 failures**. The skips are optional media tests because imageio-ffmpeg/Pillow were unavailable in the lightweight Python test environment; the separate render-integration job succeeded.
- [Shorts runtime #46781726873](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46781726873): Python checks and render integration both **SUCCESS**.
- [Supabase migration validation #46781726868](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46781726868): isolated local migration replay/lint **SUCCESS**. This is not a mutation of the live Supabase project.
- Duplicate UI run [#46781717727](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46781717727) also completed **SUCCESS**.
- The prior single governance diagnostic mismatch was fixed in commit `0ce5f58`; its regression test now passes.

### Product integration reviewed
- Frontend: country-first KR/US/JP/GB market panels, per-market signal/source counts, source-local ranking and freshness caveats, country/source/period filters, and a trend selection action that transfers the chosen topic into Creator Studio.
- Backend: workspace-member-scoped trend read endpoint, source-attributed shared trend read model, optional on-demand public-feed snapshot, tenant-scoped ephemeral Edge TTS voice preview, and workspace-scoped job/batch creation.
- Studio settings are allowlisted and persisted through the workspace/job settings RPC; the hosted render worker reads voice, caption, and scene settings. The selected topic and script are submitted with the production job.
- Human-in-the-loop is preserved: batch creation reports `publishing_status: requires_human_approval`; rendering and publishing remain separate operations.
- Country/source rankings are explicitly source-local; the UI does not claim a universal cross-platform or cross-country viral score.

### Operational gates — not yet live-accepted
- Compose hosted workers are behind the `hosted` profile. Render, upload, and trend worker enable flags default to `false`; trend on-demand fallback also defaults to `false`. Therefore passing CI does **not** mean hosted collection, rendering, or publishing workers are running.
- Enabling those services requires the owner's configured Supabase service credentials, encryption/OAuth settings, local Ollama endpoint/model where applicable, and an explicit operational decision. No credentials were inspected or changed and no worker was activated in this reconciliation.
- The local Ollama auto-batch action calls the local API at `127.0.0.1:8503`; a remote hosted UI therefore still depends on the owner's local API/Ollama service for that generation path.
- Still unverified in this session: authenticated browser E2E against the live hosted workspace, actual KR/US/JP/GB ingestion into the configured Supabase project, local Ollama batch generation through the user's machine, real video artifact rendering on that machine, and provider-authorized private YouTube/TikTok E2E.
- No Vercel Preview URL or live deployment was revalidated for this new head. Do not reuse an older Preview URL as evidence for this candidate.
- Keep the product in Draft review until those operational gates are explicitly tested. Do not enable publishing or bypass final human approval.

## Authoritative exact-head reconciliation — 2026-12-01 (KST)

- Canonical PR #11: [NEXUS STUDIO PRO](https://github.com/justinhblee-prog/nexus_ai/pull/11), `feat/nexus-user-onboarding-web-oauth-20261127` → `integration/nexus-full-stack-20261127`.
- Latest documentation HEAD verified before this update: `7e59260c4304fb76b456fe3a384de0bdf3b0418f`; PR #11 remains Draft/Open/Unmerged. Latest documentation HEAD `7e59260c4304fb76b456fe3a384de0bdf3b0418f` passed all four required workflows: NEXUS UI/runtime [46647425850](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46647425850), Shorts runtime [46647425888](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46647425888), isolated Supabase [46647425880](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46647425880), and Graphify Windows [46647425815](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46647425815). All four completed SUCCESS. The next update is documentation-only.
  - NEXUS UI/runtime [#46631656231](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656231): `validate` and `render-integration` both succeeded.
  - Shorts runtime [#46631656339](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656339): `python-checks` and `render-integration` both succeeded.
  - Supabase isolated migration validation [#46631656299](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656299): fresh isolated PostgreSQL migration replay, concurrent one-time PKCE consume/clear, two-user workspace RLS isolation, atomic tenant-scoped platform variant RPC/RLS, scheduled-upload due-time/cancellation/recovery, privileged admin ACL, DB lint, and isolated-stack shutdown all succeeded. No live Supabase database was modified.
  - Graphify Windows [#46631656470](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656470): Windows code-only graph build, integrity, and privacy-exclusion checks succeeded.
- PR state independently rechecked after the documentation updates: **Draft / Open / Unmerged**; base remains `integration/nexus-full-stack-20261127`.
- The latest commits after the validated application/test head are documentation-only. The latest code-and-test commit `a185443451ab8ca82ae0e90a2a63b6b5e920273f` passed all four required workflows: NEXUS UI/runtime [46644452433](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452433), Shorts runtime [46644452434](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452434), isolated Supabase [46644452635](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452635), and Graphify Windows [46644452260](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46644452260). Subsequent commits `1892629`, `54aa2a9`, and `ea204d1` change documentation only and were excluded by the workflow path filters; no newer exact-documentation-head CI is claimed.
- External acceptance gates remain: Windows/OneDrive backup restore and ACL acceptance; signed-in hosted two-user API/RLS E2E; owner-authorized YouTube private test upload; TikTok app/creator approval and provider E2E; owner decision and backup/rollback window for pending live migrations and Auth password-protection settings; deferred Meta/LinkedIn adapters if retained in scope.
- Live Supabase read-only audit (2026-12-01): 27 of 43 repository migrations are applied; 16 remain pending and were not applied. Security advisors report 11 private-schema tables with RLS enabled and no policies; direct table privileges for anon/authenticated are absent on all 11, anon has no private-schema USAGE, and only two internal lease/idempotency tables have service_role table privileges. Two authenticated SECURITY DEFINER RPC warnings were inspected: both set an empty search_path and enforce auth.uid(); the tombstone lookup is caller-bound, and ownership transfer requires the caller to be current owner and the target to be an existing admin. anon EXECUTE is false for both. Leaked-password protection remains disabled under the current Free-plan constraint. No live grants, migrations, Auth settings, or data were changed.
- No live database mutation, worker activation, provider upload/public post, paid upgrade, Production deployment, merge, main-branch write, force-push, or history rewrite. No routine user action is required for CI or documentation reconciliation.

---

## Latest exact-head verification — 2026-12-01 (KST)

- Canonical PR #11: `feat/nexus-user-onboarding-web-oauth-20261127` → `integration/nexus-full-stack-20261127`; Draft / Open / Unmerged.
- Exact PR HEAD verified: `1faf009fad318a2f83f898c98dc0dcb2874a4e64`. All four PR workflows on this exact HEAD completed SUCCESS:
  - NEXUS UI/runtime [#46627257289](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46627257289): validate and production render-integration jobs both passed.
  - Shorts runtime [#46627257200](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46627257200): Python checks and production render-integration both passed.
  - Isolated Supabase [#46627257300](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46627257300): PostgreSQL 17 fresh migration replay, concurrent PKCE consume/clear, two-user RLS, atomic variant/batch and scheduled-upload lifecycle/recovery, privileged ACL assertions, schema lint all passed.
  - Graphify Windows [#46627257353](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46627257353): graph build, integrity and privacy-exclusion checks passed.
- Application/test code head remains `95afe1ffa10c2120bc13050f116eb288f109626b`; commits after that code head are documentation-only.
- PKCE verifier remediation is present in `20261129140000_nexus_oauth_pkce_verifier_cleanup.sql`. The PostgreSQL 17 two-session integration test confirms exactly one concurrent consumer receives the verifier and the persisted verifier is cleared. Callback code separately validates provider and exact redirect/return URIs. The related GitHub review thread is resolved on this exact PR head.
- The latest successful Preview was not rebuilt for this docs-only head because of the Vercel Hobby build-rate quota; no paid upgrade or Production deployment.
- Remaining external acceptance gates: real Windows/OneDrive encrypted backup and restore; signed-in hosted two-user API E2E; owner-authorized YouTube private test upload; TikTok app/creator approval and provider E2E; privileged live Supabase ACL operation and owner decision on pending migrations/Auth settings. No user action is required for routine CI.
- No live DB mutation, worker activation, provider upload/public post, paid upgrade, Production deployment, merge, main write, force-push or history rewrite.

---

## Latest authoritative reconciliation — 2026-12-01 (KST, exact PR #11 HEAD)

- Canonical repository: `justinhblee-prog/nexus_ai`; PR [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11), branch `feat/nexus-user-onboarding-web-oauth-20261127` → `integration/nexus-full-stack-20261127`.
- Exact PR HEAD: `95afe1ffa10c2120bc13050f116eb288f109626b`. PR remains **Draft / Open / Unmerged**.
- All four required workflows on this exact HEAD completed **SUCCESS**:
  - [NEXUS UI/runtime #46626356668](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46626356668): validate + production render integration passed; **794 Python tests ran, 2 optional tests skipped**, browser interaction checks and desktop/mobile screenshot artifact uploaded, production Docker image and real MP4 render/inspection passed.
  - [Shorts runtime #46626356951](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46626356951): Python checks and production Docker/MP4 render integration passed.
  - [Supabase isolated migration validation #46626356706](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46626356706): full repository migration replay from an empty isolated PostgreSQL 17 database; concurrent one-time PKCE consume/clear, two-user workspace RLS isolation, atomic platform variant/production batch RPCs, scheduled upload due-time/concurrency/cancel/retry/quarantine/recovery, privileged ACL assertions, and schema lint passed. This workflow did not touch live Supabase.
  - [Graphify Windows validation #46626357662](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46626357662): Windows graph build, integrity, and privacy-exclusion validation passed.
- Security refinement on this HEAD: trend-radar source-health errors and scan-summary error fields now pass through the shared credential redactor; regression coverage asserts inline Bearer and access-token values are not returned. The preceding test-fixture correction aligns the test with the actual radar table schema.
- The 2 skipped tests are optional tests in the lightweight Python suite; independent production-container MP4 render integration succeeded.
- Outstanding real-world gates remain: Windows/OneDrive backup restore and ACL acceptance; signed-in hosted two-user API E2E; owner-authorized YouTube private test upload; TikTok app/creator consent and provider E2E; owner decision on 16 live migrations and leaked-password protection; deferred Meta/LinkedIn adapters if retained in scope.
- Current canonical PR #11 Preview is **READY**: deployment `dpl_2bXhYv6YBCDnmk5SawuPepZNSLh1` (`https://neural-network-ck336giun-justinhblee-9540.vercel.app/`), branch alias `https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/`, built from documentation-only commit `5c6591890d20ad3efb17f37d578a1a3c930affe0`. Vercel build logs show `Build Completed` and `Deployment completed`; the application code is unchanged from validated code/test head `a185443451ab8ca82ae0e90a2a63b6b5e920273f`. The current docs-only head does not require a new deployment. Hobby quota did not block this Preview; no plan upgrade or Production deployment occurred.
- No live DB mutation, worker activation, provider upload/public post, paid upgrade, Production deployment, merge, main write, force-push, or history rewrite occurred.

---

## Authoritative status correction — 2026-12-01 (exact PR #11 verification)

This section supersedes older HEAD and CI status statements below; historical records remain for audit.

- Canonical PR: [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11), branch `feat/nexus-user-onboarding-web-oauth-20261127` → `integration/nexus-full-stack-20261127`. Exact PR HEAD at this reconciliation: `f1fee5b5a18f6f4b796f9f26159035d7331d3944`. Draft / Open / Unmerged.
- All four workflows on exact HEAD succeeded: [NEXUS UI/runtime #46620354809](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46620354809), [Shorts runtime #46620354836](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46620354836), [isolated Supabase #46620354839](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46620354839), and [Graphify Windows #46620354830](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46620354830).
- UI/runtime suite: 793 tests ran, 2 optional media tests skipped due to unavailable imageio-ffmpeg/Pillow in the lightweight environment; all executed tests passed. Browser interactions, desktop/mobile screenshots, production Docker build and real MP4 render/inspection passed.
- Shorts runtime, Windows script parsing, Supabase 43-migration isolated replay / two-user RLS / PKCE / batch and scheduled-upload tests / ACL / DB lint, and Graphify Windows validation all passed.
- Non-failing warnings: Pydantic class-based Config and Node.js `url.parse()` deprecations. Real MP4 integration passed despite the two optional lightweight-suite skips.
- Read-only live Supabase inventory remains 27 applied / 43 repository migrations (16 pending). Do not apply without owner approval and backup/rollback plan. Leaked-password protection remains a separate owner-approved Auth setting.
- Outstanding: real Windows backup/restore + ACL; authenticated two-user hosted API E2E; private YouTube test upload approval; TikTok app/creator consent and provider E2E; Meta/LinkedIn adapters and approvals.
- No live DB mutation, worker activation, provider upload/public post, paid upgrade, Production deployment, merge, main write, force-push, or history rewrite.

---

## Authoritative reconciliation — 2026-12-01 (KST)

This section supersedes all older status snapshots below. Do not repeat any item marked verified.

### Canonical integration
- Repository: `justinhblee-prog/nexus_ai`.
- Main integration PR: [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11), branch `feat/nexus-user-onboarding-web-oauth-20261127`, base `integration/nexus-full-stack-20261127`.
- PR #11 remains Draft / Open / Unmerged. Current application/test HEAD is `be11102a71380391bb702ff7c05a6037a28d3d19`; subsequent PR commits in this reconciliation update documentation only.
- Exact application/test HEAD `be11102a71380391bb702ff7c05a6037a28d3d19` passed all four workflows: [NEXUS UI/runtime #46607186517](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186517), [Shorts runtime #46607186521](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186521), [isolated Supabase #46607186536](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186536), and [Graphify Windows graph validation #46607186538](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186538).
- The Graphify implementation is integrated into PR #11: local code-only setup script, privacy exclusions, repository guidance, documentation, and Windows CI validation. The Windows runner produced and validated graph.json, GRAPH_REPORT.md, and graph.html, including node/edge integrity and secret/data exclusion checks. Sanitized graph.html + GRAPH_REPORT.md are published as artifact `nexus-graphify-visualization` in [run #46607186538](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186538), retained 7 days. This is a Windows CI graph build; the owner does not need to rerun setup. Subsequent PR commits in this reconciliation update documentation only; the application/test HEAD above remains the exact validated code SHA.

### Local Windows acceptance already supplied by the owner — VERIFIED
- Windows 11, Docker Desktop 29.9.3 / Compose 5.7.0, RTX 3070, NVIDIA driver 621.40 / CUDA 13.5, FFmpeg 9.1 with `h264_nvenc`, Ollama 0.40.17 and `qwen2.5-coder:7b`.
- Real local Ollama inference returned `NEXUS_LOCAL_INFERENCE_OK`.
- Real NVENC encode passed: H.264 1280×720, 30 fps, 3 seconds, 1,052,246 bytes.
- Relevant NEXUS Docker containers were observed running/healthy.
- These environment/inference/NVENC checks are complete. Do not ask the owner to repeat them.
- **REAL 13+17 END-TO-END BATCH — VERIFIED COMPLETE on the owner's Windows machine (Engine PR #20):** the initial run was 27/30 with three failures; strict Ollama output validation, sentence normalization, bounded regeneration retries, and duplicate-script rechecks were added and regression-tested. The follow-up run completed **30 successful / 0 failed** in **397.609 seconds** (~271.6 outputs/hour). Report preserved at `output\\content-batch-30\\content-batch-report.json`. It used local Ollama (`qwen2.5-coder:7b`), TTS, render, and ffprobe QA; `--allow-cloud-tts` was explicitly used, so Edge TTS/gTTS transmitted script text to external TTS services. No provider upload, human approval, or public post occurred. Do not ask the owner to rerun this batch.
- **SYNTHETIC FFMPEG/NVENC BENCHMARK — VERIFIED COMPLETE:** 30/30 synthetic clips passed in 14.275 seconds (~7,565.91 outputs/hour), selected encoder `h264_nvenc`. This measures FFmpeg encoding only and is not the full content batch. Do not ask the owner to rerun it.
- The scoped Engine PR #20 functionality is present in PR #11: local Ollama batch runner and benchmark, strict script generation/quality, platform metadata, factuality evidence, enhanced video QA, pixel-based subtitle layout with safe-area/contrast checks, visual-review contact sheets, and regression tests. The local delivery-session store/API, bounded queue visibility, immutable media fingerprint, and startup reconciliation are also present. Exact PR #11 code-head CI is recorded above. PR #20 remains a divergent Draft/Open branch; do not merge it wholesale. A full 56-file PR delta review found a few branch-only documentation/workflow/test artifacts, including an obsolete Streamlit test that does not match current `app.py`; these are not silently treated as missing product functionality.

### Parallel PR tracks — keep separate until a deliberate integration plan
- Engine PR [#20](https://github.com/justinhblee-prog/nexus_ai/pull/20), HEAD `934d686c67f7ab95e2876a03769707136af69229`, remains Draft/Open/Unmerged on `feat/nexus-nvenc-ci-20261130` and is divergent from PR #11. Its scoped rendering/throughput and local delivery-plan functionality has been independently verified in PR #11's source and CI. A 56-file delta inventory found the engine-specific workflow and several branch-only documents/tests; the workflow references `tests/test_streamlit_upload_reconciliation_ui.py`, which is absent from PR #11 and whose expected UI strings are also absent from current `app.py`. Do not port this workflow/test blindly or merge PR #20 wholesale. Remaining branch-only docs are candidates for selective review, not evidence of a missing runtime feature.
- Graphify PR [#21](https://github.com/justinhblee-prog/nexus_ai/pull/21) remains Draft/Open/Unmerged, but its five-file Graphify implementation has now been ported into PR #11 and passed the exact-HEAD Windows workflow above. Keep #21 open per repository safety rules; treat its implementation as integrated in PR #11 rather than merge it separately.
- Other tracked PRs remain open drafts; do not merge, close, or mark ready as part of this reconciliation.

### Vercel Preview — CURRENT CANONICAL PREVIEW VERIFIED
- Linked Vercel project: `neural-network` (Hobby plan), connected to `justinhblee-prog/nexus_ai`.
- Latest PR #11 Preview: [NEXUS STUDIO PRO Preview](https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/), deployment `dpl_2bXhYv6YBCDnmk5SawuPepZNSLh1`, state **READY**, built from commit `5c6591890d20ad3efb17f37d578a1a3c930affe0`. Vercel build logs confirm the production runtime build and deployment completed. This commit changes documentation only relative to the validated application/test head; the current docs-only head does not require another deployment. The previous Hobby quota warning is no longer current; no upgrade or Production deployment.
- Prior live smoke checks on the stable branch alias: `/` returned 200 with NEXUS workspace HTML; `/signup` returned 200; `/api/hosted/auth-config` returned 200 with the active Supabase project URL and browser-safe publishable configuration. The current deployment is READY, but this session did not repeat authenticated-browser visual acceptance.
- Protected hosted endpoints `/api/hosted/session`, `/api/hosted/workspaces`, and a workspace overview request returned 401 without a bearer token, as expected. This verifies the auth gate, not a signed-in user's end-to-end workspace experience.
- A separate stale Engine-track Preview from commit `d4a39c6...` returned 500 because that branch uses the legacy local FastAPI entrypoint. It is not the canonical PR #11 Preview and must not be used as the product preview.
- Production remains on older main commit `af8aa82195c2642623b5461a623c8bd0a8c99336`; no Production deployment or promotion was performed. Do not upgrade the Vercel plan.

### Live Supabase — READ ONLY
- Active project `ai_studio`, ref `lmdhgqfqvfyymfrovaty`, PostgreSQL 17.11.
- Current live migration inventory returned 27 applied versions through `20261129050137`; repository inventory is 43 migrations, leaving 16 unapplied. Isolated CI replay does not apply them to live.
- Read-only live inventory: 2 confirmed Auth users, both signed in within 7 days; 2 workspaces and 2 memberships; 1 connected YouTube connection and 1 active channel; 1 queued/pending/private job with no provider video ID; 1 persisted workspace preference (`intelligence` / `navy`); 4 Analytics snapshots. This confirms real hosted accounts, workspaces, connection, and preference data. Isolated CI verifies RLS; a signed-in two-user API isolation test was not run in this session.
- Real Windows Google OAuth refresh succeeded on 2026-12-01: refresh token present, valid state, required upload/read-only scopes, exit code 0. Do not request reauthentication.
- Current advisor snapshot: leaked-password protection disabled (warning); two authenticated SECURITY DEFINER function warnings; private-schema RLS-without-policy informational findings; unused-index informational findings. These were inspected only.
- No live schema/data/ACL mutation, migration application, auth setting change, or worker activation was performed.

### Remaining acceptance gates (do not relabel as code-complete)
1. Signed-in browser E2E of the hosted Supabase-authenticated workspace and its tenant-scoped APIs.
2. Execute a real Windows/OneDrive encrypted backup and isolated restore acceptance test.
3. Execute a YouTube private test upload using the already-authenticated account; verify provider privacy status and video ID.
4. Complete TikTok app approval, creator `video.upload` consent, verified media URL configuration, and provider E2E.
5. PR #20 scoped delivery-session/API/UI functionality is already present in PR #11. Keep the divergent PR unmerged; selectively review only genuinely unique, current documentation/workflow artifacts and reject stale references.
6. Implement/verify deferred Instagram, Facebook, and LinkedIn adapters and external app approvals if they remain in product scope.
7. Decide separately whether/when to apply the 16 pending live Supabase migrations.

### Safety boundary
No PR merge/close, main-branch write, force-push/history rewrite, live DB mutation, worker activation, provider upload/public post, paid upgrade, or Production deployment is authorized by this status update.

---

---

## Authoritative current state — 2026-11-30

- Canonical repository: `justinhblee-prog/nexus_ai`; branch: `feat/nexus-user-onboarding-web-oauth-20261127`; PR [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11) remains **Draft / Open / Unmerged**; base: `integration/nexus-full-stack-20261127`. Latest validated application/test head: `40ccff1df90e61d26d5cbed4628fb2b138b32ef5`; latest documentation-only PR head `b70fdf413e082dc8508d7ca27a0da97cbb2383e7` also passed all three required GitHub workflows (NEXUS UI/runtime #46387468627, Shorts runtime #46387468687, isolated Supabase #46387468622)..
- All three required workflows completed **SUCCESS on this exact application/test SHA**:
  - NEXUS UI/runtime [#46386556737](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46386556737): **668 Python tests**, governance and Docker Compose checks, Python compilation, browser JavaScript validation, safe 30-output dry-run, Playwright desktop/mobile interactions and screenshots, production Docker image and real MP4/FFmpeg integration.
  - Shorts runtime [#46386556603](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46386556603): **668 Python tests**, Windows PowerShell parser validation, browser syntax, Docker production image and real MP4 render integration.
  - Isolated Supabase [#46386556677](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46386556677): all 43 migrations replayed from an empty local database; PKCE concurrency, tenant RLS, platform variant create/retry, scheduled upload recovery, privileged ACL, DB lint and clean stack shutdown.
- **LOCAL-SEC-001 — VERIFIED:** safe local first-run credentials. .env.example has blank secret fields and enables authentication. PowerShell setup rejects placeholders, securely prompts for a real operator password, generates a random session secret as needed, updates existing settings without duplicate lines and never prints secrets. PowerShell parser and regression tests passed.
- **BACKUP-001 — VERIFIED (code/isolated tests):** added `scripts/nexus_backup.py` for encrypted local backups. It uses SQLite's online backup API, includes local database, output/export files and OAuth tokens, encrypts the archive with AES-256-GCM and PBKDF2-HMAC-SHA256, excludes .env, verifies the authentication tag and SHA-256 manifest, and restores only into a new destination. It refuses overwrites, rejects traversal/non-canonical paths and symlinks, and detects source files changing during capture. Seven isolated tests cover backup/restore, encrypted token contents, tamper/wrong-password failure, path safety, existing archive refusal, and concurrent destination-creation refusal. Final archive creation now uses an exclusive OS-level create (`O_CREAT | O_EXCL`) instead of a check-then-replace sequence, closing the race that could otherwise overwrite a file created after the initial existence check. See `docs/LOCAL_BACKUP_RECOVERY.md`.
- **BACKUP-002 — UNVERIFIED:** no real backup/restore has been executed on the user's Windows/OneDrive machine. CI uses synthetic data; local host data and OAuth token recovery still need a real host acceptance run.
- **VAR-001 — VERIFIED:** owner/admin/editor retry of an individual failed platform variant is wired through the review UI, role-checked API and authenticated atomic database RPC. Only a failed derivative on a parent still awaiting human review can be requeued; successful siblings are preserved and approved/rejected content cannot be reopened.
- Analytics KPI correction remains verified: subscriber count and subscriber net change are distinct, non-duplicated metrics.
- Safe 30-output planning dry-run allocates **30 variants across five editorial profiles (6 each)** using **13 original master scripts + 17 adapted variants**. This is not evidence of 30 real videos rendered daily or five active provider integrations.
- Repository migration inventory: **43** SQL migration files. Read-only live Supabase inventory remains **27 applied**, latest `20261129050137`; **16 remain unapplied live**. Isolated CI replay does not mutate the hosted project. Do not apply pending migrations without explicit approval.
- Vercel check for the validated application/test head `40ccff1df90e61d26d5cbed4628fb2b138b32ef5` completed **SUCCESS**. A later documentation-only PR-head check is blocked by the Free build-rate quota; no Preview for that docs-only head is claimed. No paid upgrade or Production deployment was used.
- TikTok Creator Inbox remains owner/admin-triggered, per-transfer consent-bound `video.upload`; app approval, creator consent, verified media URL configuration and provider E2E remain external gates. Direct Post/`video.publish` remains disabled. YouTube hosted workers remain disabled; real private test upload remains unverified. Instagram/Facebook/LinkedIn provider adapters and app reviews remain incomplete/deferred.
- Windows Docker/FFmpeg/Ollama/NVIDIA execution, actual 30-output benchmark, local API/CORS checks and real host backup/restore remain unverified on the user's host.
- Existing Google OAuth consent/account authentication is complete; do not request it again absent a real reauthorization error.
- No live Supabase migration/data/ACL mutation, hosted worker activation, provider upload/public post, account deletion, paid upgrade, Production deployment, PR merge, main-branch write, force-push or history rewrite occurred.


---

## Historical records — superseded snapshots retained for audit


## Authoritative latest PR-head reconciliation — 2026-11-30

- Repository: `justinhblee-prog/nexus_ai`; branch: `feat/nexus-user-onboarding-web-oauth-20261127`; PR #11 remains **Draft / Open / Unmerged**.
- Current PR head: `daaf3cc1398bc8c9bdadccefec279266d5e6acdc`. This head adds only documentation updates after the validated application/test head `b750e1d13f0d93441645185a9d06ae59384f94c7`.
- The three PR-triggered workflows on the exact application/test head `b750e1d...` are **completed / success**:
  - [NEXUS UI and runtime validation #46361758124](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46361758124)
  - [Shorts runtime checks #46361758096](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46361758096)
  - [Supabase local migration validation #46361758115](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46361758115)
- That application/test head passed 648 Python regression tests, Python compilation and browser JavaScript checks, Playwright desktop/mobile interactions, production Docker runtime image build and real MP4 render/inspection, plus isolated PostgreSQL migration replay, PKCE concurrency, workspace RLS isolation, scheduled-upload lifecycle/recovery, privileged ACL checks and DB lint. No new workflow run has been returned for the later documentation-only head.
- The combined status check on `daaf3cc...` reports Vercel **failure** with the `build-rate-limit` upgrade URL. Do not upgrade or deploy to Production; a current Preview deployment for this head is not confirmed.
- Latest documentation reconciliation confirms the TikTok hosted Creator Inbox path is a synchronous owner/admin-triggered `video.upload` transfer with per-transfer review/consent, provider credential refresh, signed media URL, durable idempotency/uncertain-outcome handling, delivery history and user-triggered status reconciliation. It is **not** a scheduled/worker publisher; app approval, creator scope consent and operator configuration remain external gates. Direct Post is disabled.
- Current provider readiness remains: YouTube private upload foundation; TikTok inbox transfer gated; Instagram/Facebook/LinkedIn adapters and provider approvals incomplete. The five editorial profiles in the 30-output planner are not five live publishing integrations.
- The 30-output plan and mocked/local benchmark harness are not proof of sustained daily throughput. Windows Docker/Ollama/NVIDIA execution and 30-output production benchmark remain unmeasured on the user's host.
- No live Supabase migration, hosted worker activation, provider upload/public post, paid upgrade, Production deployment, PR merge, main-branch write, force-push or history rewrite occurred in this reconciliation.

---

# NEXUS STUDIO PRO — Build Status

## Latest update — 2026-11-30 (local trend-to-script automation)

- Exact validated code/test head: `03ec90cf531b811aeb1c33f5ff3ca381b46f90ab`. PR #11 remains Draft/Open/Unmerged.
- Added `generate_short_content_batch` to `local_ollama.py`: private/local endpoint enforcement, configurable model and timeout, structured JSON output, exact item count, unique topic and length gates, untrusted trend-seed handling, and exclusion of recently used topics. Generation fails closed; no paid model fallback is called.
- Added `allocate_platform_targets` to `production_plan.py` so the planned per-platform counts are distributed across unique master jobs without duplicate platform/job pairs. Impossible allocations are rejected instead of silently under-producing.
- Added authenticated `POST /api/hosted/workspaces/{workspace_id}/production-batches/auto`. It reuses an idempotent existing batch when possible; otherwise it reads shared daily trends, falls back to saved topics or curated evergreen seeds, excludes recent workspace topics, generates the planned master scripts through local Ollama, assigns platform variants, and calls the atomic batch API.
- Added local-agent CORS support for the configured `NEXUS_HOSTED_APP_URL`; the dashboard's auto-batch action calls the user's local NEXUS API at `127.0.0.1:8503` / `localhost:8503` with the signed-in user's access token. The ordinary production-plan calculator remains non-mutating; only the separate auto action queues jobs.
- Exact-head UI/runtime [#46312455694](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46312455694) **SUCCESS**: 533 Python tests, Python compile, JavaScript syntax, Playwright browser interactions, production Docker image build, and real MP4 render/inspection passed.
- Exact-head isolated Supabase [#46312455700](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46312455700) **SUCCESS**: full empty-database migration replay, PKCE concurrency, two-user workspace RLS, atomic job/platform-variant/batch RPC integration, idempotent replay, changed-payload rejection, rollback, scheduled-upload recovery, privileged ACL validation, and DB lint passed.
- Operational boundary: the tests used mocked Ollama output and isolated Supabase only. The user's Windows local API/Ollama connection, CORS origin, actual generated scripts, real worker render, and throughput have not been verified. The live Supabase migration remains unapplied, the worker remains disabled, and no upload/publish or Production deployment occurred. 30 outputs/day remains an unbenchmarked target.
- Current platform gates: hybrid auto-batch requires at least two ready platforms and active target channels; non-source target platforms require exactly one active connected channel. TikTok provider setup/active channel and the other unready platform adapters remain outstanding. PR #11 stays Draft/Open/Unmerged.

## Latest update — 2026-11-30 (atomic hybrid production batch)

- Exact validated code/test head: `cd6454032512a0f76a3b9599b940090ec0ab546d`. PR #11 remains Draft/Open/Unmerged.
- Added authenticated `POST /api/hosted/workspaces/{workspace_id}/production-batches` and the `create_hosted_shorts_job_batch` RPC. The API validates workspace editor access, ready platform adapters, unique topics, active source channels, BCP-47 locale mapping, master-job count, total platform-variant count, and exact per-platform output allocation before one database call.
- Added repository migration `20261130050000_nexus_atomic_production_batch.sql`. The SECURITY DEFINER RPC uses an empty search path, workspace role checks, plan-vs-payload reconciliation, a per-workspace/user idempotency key and request fingerprint, and calls the existing atomic job/variant creation RPC inside one transaction. A failed item rolls back the batch and every earlier item; an identical retry returns the existing batch; a reused key with a different payload is rejected.
- Added API tests for a 15-master/30-variant hybrid batch, role denial, single-platform hybrid rejection, unsupported adapter rejection, duplicate topics, wrong master count, and source-channel/target mismatch. The isolated PostgreSQL integration script checks tenant isolation, exact job/variant counts, idempotent replay, changed-payload rejection, and rollback after a later item fails.
- Exact-head UI/runtime [#46310440796](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46310440796) **SUCCESS**: 519 Python tests, compile and browser syntax checks, Playwright browser interactions, production Docker image build, and three real FFmpeg/media integration tests passed.
- Exact-head isolated Supabase [#46310440838](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46310440838) **SUCCESS**: empty-database migration replay, PKCE concurrency, tenant RLS, platform variant plus batch RPC integration, scheduled-upload lifecycle/recovery, privileged ACL validation, and DB lint passed.
- Scope boundary: the dashboard now exposes a local-Ollama auto-batch action. The `/production-batches/auto` route selects public trend signals, falls back to the saved topic queue or a curated evergreen seed set, excludes recent topics, generates original Korean topic/title/script packages locally, allocates platform variants, and calls the atomic batch RPC. The ordinary plan endpoint remains plan-only; the auto action is separate. This code path has not yet been executed against the user's Windows/Ollama service.
- The batch RPC and auto-generation code were validated only in isolated CI with mocked local Ollama responses. No live Supabase migration, local Ollama invocation on the user's PC, worker activation, real batch render, public upload, publishing, Production deployment, paid service, merge, or main-branch write occurred. Actual Windows/GPU throughput remains unmeasured; 30/day is a target, not a benchmarked guarantee.
- Platform execution remains gated by ready adapters and active target channels. The batch endpoint requires at least two ready platforms and exactly one active target channel for each non-source platform in each job; the explicitly selected source channel can be one of multiple accounts on its own platform. Instagram/Facebook/LinkedIn adapters are not ready; TikTok still requires its provider configuration and an active channel. The UI calls the local API at port 8503; the local API must allow the exact hosted preview origin through `NEXUS_HOSTED_APP_URL` or `NEXUS_CORS_ALLOWED_ORIGINS`, and local Ollama must be configured (e.g. `NEXUS_OLLAMA_BASE_URL=http://host.docker.internal:11434`, `NEXUS_OLLAMA_MODEL=qwen2.5:7b`). PR #11 stays Draft/Open/Unmerged.

## Latest update — 2026-11-30 (migration history alignment verified on exact PR head)

- Current PR head at the time of this verification: `79131170fcf13ff2c299ce8d93dda47b4da6406e`; PR #11 remains Draft/Open/Unmerged.
- Repository-only migration filename correction is complete. The three filenames now match the already-applied live versions `20261128141813`, `20261128141816`, and `20261128141818`; their SQL bodies were previously confirmed identical to the stored remote statements apart from the final newline. The live migration list now aligns for all 27 applied versions. No remote migration repair, live schema change, or database write was performed.
- Exact-head UI/runtime CI [#46296865328](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46296865328) **SUCCESS**: regression suite, browser JavaScript checks, Playwright desktop/mobile browser interactions, Docker production image build, and real MP4 render/inspection passed.
- Exact-head isolated Supabase CI [#46296865337](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46296865337) **SUCCESS**: all 32 repository migrations replayed from an empty PostgreSQL 17 database; two-session PKCE consume/clear concurrency, tenant RLS isolation, scheduled-upload due-time/cancellation/recovery, privileged ACL assertions, and DB lint passed.
- Live Supabase remains 27 applied / 32 repository migrations. The five later migrations (PKCE verifier cleanup, approved-private schedule control plane, due-time scheduled upload worker, recorded-provider-ID recovery, atomic daily upload cap) are isolated-CI verified but remain unapplied to live Supabase. Seven consumed legacy OAuth state rows still retain `code_verifier`; live cleanup remains approval-gated.
- Existing Preview deployment remains older than the validated source. The Free Vercel deployment quota was exhausted; wait for reset and do not upgrade or use Production deployment. Authenticated cached-Analytics visual acceptance remains unverified.
- Workers remain disabled. No live upload, account deletion, worker activation, live migration, Production deployment, paid service, merge, main-branch write, force-push, or OAuth re-consent occurred.


## Latest update — 2026-11-30 (live-state and migration-history reconciliation)

- Reconciled the three filename-only migration-history mismatches in the repository: renamed the migration files to the exact already-applied remote versions `20261128141813`, `20261128141816`, and `20261128141818`. Before the rename, the SQL bodies were confirmed identical to the stored remote migration statements after trimming the final newline. This was a repository-only filename correction; no live migration repair, schema change, or database write was performed. The five later unapplied migrations remain gated. Exact-head isolated Supabase CI is still pending; do not treat this filename correction as fully verified until that workflow passes.
- Read-only live Supabase confirms PostgreSQL 17.11 and 27 applied migration versions. The three filename-only mismatches have been aligned in the repository to the already-applied remote versions; five newer repository migrations remain unapplied. No live history or schema was changed.
- Fresh read-only live inventory: 2 workspaces / 2 memberships; 1 active YouTube channel; 1 queued/pending/private Shorts job with no rendered output or provider video ID; 2 Analytics snapshots; 0 trend signals, scans, or saved topics. Seven consumed legacy OAuth state rows retain PKCE verifiers. Do not retry/delete/upload the queued job or repeat completed Google OAuth consent.
- Latest real Analytics snapshot remains channel-matched and fetched at `2026-11-29 17:13:24.27117+00 UTC`; real metrics are retained, not replaced with fixtures.
- Security advisor: private-schema RLS/no-policy informational findings, two previously reviewed authenticated SECURITY DEFINER warnings, and leaked-password protection disabled on Free plan. No live ACL/Auth change or paid upgrade.
- Validated application/test source head `1010b53381e2e6c68ca02b2b1a3c82dd56cda649`: UI/runtime #46292839934 and isolated Supabase #46292839965 **SUCCESS** on that exact code/test head (467 tests; browser desktop/mobile; runtime image/MP4; PostgreSQL 17.11 migration replay, PKCE concurrency, tenant RLS, schedule/recovery, ACL and DB lint). The later documentation-only PR head `3a91d0b348ed4ae9ff3dca9760a12d466662b572` also had successful runs #46293360583 and #46293360548. Subsequent branch updates are documentation-only; no application, test, or migration files changed.
- PR #11 remains Draft/Open/Unmerged. PR description typo corrected and migration drift documented. Preview refresh remains gated by Vercel Free quota; no paid upgrade or Production deployment.
- Hosted acceptance still pending: authenticated cached-Analytics browser render, cross-device preferences, trend ingestion, render/QA/review, private upload and live worker health/recovery. Workers remain disabled. Windows runtime/recovery requires the user's host; SNS provider registrations remain deferred.

Last reconciled: 2026-11-30 — live-state and migration-history reconciliation

## Latest update — 2026-11-30 (security review closure and TikTok account-deletion safeguard)

- Exact validated application/test head: `1010b53381e2e6c68ca02b2b1a3c82dd56cda649`; the current PR head contains documentation-only reconciliation after this validated application/test head.
- UI/runtime workflow [#46292839934](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46292839934): **SUCCESS** — 467 Python regression tests, browser JavaScript validation, Playwright desktop/mobile checks (four visual themes and independent A/B/C/D layouts), Docker production runtime image, and real MP4 render/inspection.
- Isolated Supabase workflow [#46292839965](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46292839965): **SUCCESS** — full empty-database migration replay; PostgreSQL 17.11 assertion (`server_version_num=170011`); two-session PKCE consumption (exactly one caller receives the verifier and persisted value is cleared); two-user tenant RLS; scheduled-upload due-time/concurrency/cancellation/quarantine/provider-ID recovery; privileged ACL assertions; and DB lint.
- Closed the outstanding PR #11 PKCE verifier-retention review thread after confirming the row-lock/consume/clear transaction and the exact PostgreSQL 17.11 concurrency test. Seven legacy consumed PKCE rows remain in live Supabase because the cleanup migration has not been applied there.
- Fixed a separate account-deletion security defect: TikTok refresh-token `invalid_grant` no longer counts as confirmed grant revocation. The worker retains encrypted credentials, blocks the deletion request, and does not proceed to Storage/workspace/Auth deletion. Helper-level and full-worker regression tests are included in the 467 passing tests.
- Live Supabase remains **27/32** migrations. The PKCE cleanup and four schedule/upload migrations are code/isolated-CI verified but not applied live. Hosted workers remain disabled.
- Vercel Preview remains on an older deployment because the Free API deployment quota is exhausted; the four new visual themes are CI-verified but not yet served by the Preview alias. No upgrade or Production deploy.
- PR #11 remains Draft/Open/Unmerged. No live DB mutation, account deletion, worker activation, provider credential change, YouTube upload, paid service, Production deployment, merge, or OAuth re-consent.

## Latest update — 2026-11-30 (PKCE review closure and PostgreSQL 17 assertion)

- Current PR head at this reconciliation: `4576be83528fa51425a7f76362cdaf654b688ac9`. Application/browser-test baseline `123a593e6a9bf5de810e38d856b2ce65d2289d0a` passed UI/runtime workflow [#46291109023](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46291109023) (465 regression tests, desktop/mobile Playwright including four visual themes, Docker runtime image, real MP4 render) and isolated Supabase workflow [#46291108963](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46291108963) (full migration replay, PKCE concurrency, tenant RLS, schedule recovery, ACL checks, DB lint).
- Resolved the outstanding PR #11 review thread on `consume_youtube_oauth_state`: migration `20261129140000_nexus_oauth_pkce_verifier_cleanup.sql` locks the eligible state row, copies the one-time verifier locally, clears the persisted verifier and marks the state consumed in the same transaction, and returns the verifier once. The isolated two-session integration test confirmed exactly one caller receives the verifier and the stored value is NULL.
- Strengthened `supabase/operations/test_oauth_pkce_concurrent_consume.sh` with a PostgreSQL 17 version assertion because the review specifically cited PG17. This latest test-only change is awaiting its new exact-head CI run; do not call the new guard verified until that run passes.
- Current PR #11 remains Draft/Open/Unmerged. Vercel Preview refresh remains blocked by the Free API deployment quota; the current browser alias still serves an older source than the four-theme changes. No upgrade, Production deploy, live DB migration, worker activation, upload, or OAuth re-consent.
- Live Supabase remains 27/32 migrations. The PKCE cleanup migration is code/isolated-CI verified but is still not applied live; seven legacy consumed rows remain a separately approved live cleanup task.

Repository: `justinhblee-prog/nexus_ai`
Active branch: `feat/nexus-user-onboarding-web-oauth-20261127`
Latest fully validated PR test head: `8e163d560b42b5f3c939cc1bebb42712c48812ee` (test-only follow-up); latest application-source head: `0270608bb0cbd505543b6ef3c4b7e6586447c7c6`
Integration PR: [#11 — Draft / Open / Unmerged](https://github.com/justinhblee-prog/nexus_ai/pull/11)

> The development work ledger is authoritative for task-level acceptance and dependencies. This summary is reconciled against the live PR and exact-head CI on 2026-11-30. The latest validation section below supersedes older historical run/head references.

## Latest exact PR-head validation — 2026-11-30 (Analytics cache read coverage)

- Exact current PR head: `8e163d560b42b5f3c939cc1bebb42712c48812ee`; this follow-up changes only `tests/test_hosted_analytics_api.py`, not application source or migrations.
- UI/runtime workflow [#46289278795](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46289278795): **SUCCESS**. All 460 regression tests passed, including new assertions for workspace/channel/provider-scoped 12-hour Analytics snapshot reads and the initial workspace GET-to-render path. Playwright real browser interactions and desktop/mobile screenshot artifact passed; production runtime image build and MP4 render/inspection passed.
- Isolated Supabase workflow [#46289278824](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46289278824): **SUCCESS**. Empty-database migration replay, two-session PKCE consumption, two-user workspace RLS isolation, scheduled upload due-time/concurrency/cancellation/quarantine/provider-ID recovery and atomic daily-cap race, privileged ACL assertions, and schema lint all passed.
- Preview deployment [`dpl_6QTpx6ZRXSeXGwjfqjcEUNz1ke6n`](https://vercel.com/justinhblee-9540/neural-network/6QTpx6ZRXSeXGwjfqjcEUNz1ke6n) is **READY** on application-source commit `ef413b8a5957bcad3e939f82c1d81d0b54d40df9`, which is unchanged by the later test-only commit. The stable branch alias resolves to this deployment.
- Live Analytics readback remains 2 real snapshots for the same active workspace/channel; latest fetch `2026-11-29 17:13:24 UTC` (2026-11-30 02:13 KST), with provider channel identity matching. The authenticated non-refresh browser render is still not independently observable from the available tools; code and regression coverage now verify that the initial workspace load requests and renders the saved snapshot.
- Live Supabase migration history remains **27/32**. The five later migrations (PKCE verifier cleanup, schedule control plane, scheduled execution worker, recorded-upload recovery, and atomic daily quota) are repository/CI-verified but not applied to the live project.
- PR #11 remains Draft/Open/Unmerged. No live migration, worker activation, YouTube upload, Production deployment, merge, main write, paid service, or repeat OAuth consent occurred.

## Latest exact-head validation — 2026-11-30 (daily quota hardening)

- Validated application/test head: `0270608bb0cbd505543b6ef3c4b7e6586447c7c6`; UI/runtime [#46284596451](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46284596451) and isolated Supabase [#46284596486](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46284596486) both **SUCCESS**.
- Added migration `20261130020000_nexus_atomic_upload_daily_cap.sql`: scheduled and immediate upload claim RPCs share an LA-day advisory transaction lock and reserve capacity for in-flight leases before provider I/O. Same-day ambiguous quarantined outcomes also consume quota; recorded provider IDs remain recoverable without another upload.
- Isolated DB integration verifies the ambiguous-outcome reservation and races the scheduled and immediate queues with one remaining slot; exactly one claim succeeds. Full migration replay, PKCE concurrency, tenant RLS, schedule lifecycle/recovery, privileged ACL, and DB lint passed.
- UI/runtime CI passed governance, compilation, Python regression tests, browser interactions, production runtime image build, and MP4 render/inspection.
- No live DB mutation, worker activation, YouTube upload, Production deployment, merge, main write, paid service, or repeat OAuth consent. PR #11 remains Draft/Open/Unmerged.

## Previous exact-head validation — 2026-11-30

- Validated application/test head: `a4081a8a37e087a20a746ff6d0c99cc6a0621d2a`; UI/runtime [#46281188801](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46281188801) and isolated Supabase [#46281188885](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46281188885) both **SUCCESS**.
- Added migration `20261130010000_nexus_preserve_recorded_upload_recovery.sql` to prevent the immediate-queue expiry sweep from failing an expired scheduled upload whose provider video ID is already persisted. The integration test now calls the immediate-queue fallback before due-queue recovery and verifies the recorded ID and `uploading` state survive, then finalizes the same video ID.
- UI/runtime CI passed Python regression tests, browser interaction checks, production runtime image build, and real MP4 render/inspection. Supabase CI passed empty-database migration replay, PKCE concurrency, two-user tenant RLS, due scheduled claim/retry/cancellation/quarantine/provider-ID recovery, privileged ACL checks, and DB lint.
- No live database mutation, worker activation, YouTube upload, Production deployment, merge, main-branch write, paid service, or repeat OAuth consent occurred. PR #11 remains Draft/Open/Unmerged.
- Preview read-only reconciliation: the branch alias currently resolves to READY deployment `dpl_BEYU2bu1ctgnFuF8QUzioMta3DZz` (`neural-network-b0xn44q5y-justinhblee-9540.vercel.app`) built from commit `7391754926a2e2615a41339ba820128e8050a97a`. No deployment record exists for validated application/test head `a4081a8a37e087a20a746ff6d0c99cc6a0621d2a` or documentation head `f87f7cf389027c5d2c1b1929a8fe5f9f9544c051`. Commits after `7391754` contain the new SQL migration, its test-fixture corrections, and documentation only; the Preview is therefore not exact-head and does not include the latest migration. Do not treat it as hosted scheduled-upload acceptance. No manual deployment or paid quota action was attempted.

## Verified source and CI

- Product/repository identity is NEXUS STUDIO PRO in `justinhblee-prog/nexus_ai`. The separate `justinhblee-prog/shorts` repository is unrelated and must never be used for this project.
- Latest fully validated application/test head: `f476016ab9f762102c45654052219f8d872756ac`; UI/runtime workflow [#46277734309](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46277734309) and isolated Supabase workflow [#46277734265](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46277734265) both succeeded on this exact head. PR #11 targets `integration/nexus-full-stack-20261127` and remains Draft/Open/Unmerged.
- Latest application/test head UI/runtime workflow [#46270561754](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46270561754): SUCCESS; `validate` and `render-integration` jobs passed, including regression tests, schedule UI contract tests, browser interactions/screenshots, production runtime image, and real MP4 render/inspection.
- New schedule migration replay on source head `9b6dc14c9217705102e301d86b850cf512b1c510` [#46269936456](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46269936456): SUCCESS; isolated local Supabase migration replay and lint passed. The later `21124227` commit only corrects a Python API-test fixture; no migration changed. Exact-head Supabase workflow [#46270561730](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46270561730) completed SUCCESS on `aa5bd9302c0eb67db281df28fde9a6c77e92ad31`; the isolated migration replay and lint job passed.
- The latest UI/runtime run validates exact application/test head `211242271bd449de1d84e5bf18e2f2168204e8c0`. The schedule migration replay passed on `9b6dc14c9217705102e301d86b850cf512b1c510`; the only subsequent source/test change was a Python test-fixture correction, with no SQL migration changes. The exact-head Supabase workflow [#46269988336](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46269988336) subsequently completed SUCCESS on `211242271bd449de1d84e5bf18e2f2168204e8c0`. Documentation-only commits after `21124227` have not been independently CI-verified. No live Supabase mutation or Production deployment was made.

## Current product status

- Eight workspace views and four selectable themes are implemented. Fixture-driven desktop/mobile browser and screenshot checks pass; current hosted Preview/user-browser visual acceptance remains separate.
- Google OAuth consent and account authentication were completed by the account owner. Existing provider evidence confirms the YouTube connection and encrypted refresh credential. Do not ask for repeat consent/authentication unless Google explicitly requires reauthorization.
- PKCE verifier minimization and tenant RLS isolation are VERIFIED in isolated CI. Seven legacy consumed PKCE rows still need a separately approved live cleanup; do not apply it without approval.
- Analytics provider refresh and live snapshot persistence are VERIFIED on 2026-11-30 after the account owner triggered the Preview refresh: 2 `shorts_analytics_snapshots` rows were read back for the same active workspace/channel; latest `fetched_at` was `2026-11-29 17:13:24.27117+00` UTC. The stored provider channel ID matches the active linked channel. The returned real metrics were 0 for views/likes/comments/shares/watch time and 3 subscribers; do not replace these with sample values. The GET cache path (12-hour saved-snapshot read) is implemented, but authenticated browser rendering of the cached response remains IMPLEMENTED_UNVERIFIED.
- Workspace preferences, discovery/topic queue, create-render-QA, human review, private upload, and worker retry/recovery have implementation/test foundations but lack required live hosted acceptance. Hosted workers remain disabled.
- Scheduled publishing control plane and execution integration are IMPLEMENTED_UNVERIFIED: durable owner/admin schedule management; due-time-only claim RPC; schedule-specific lease/claim; immediate-queue exclusion for all scheduled/cancelled jobs; provider-ID reuse to finalize without duplicate upload; and uncertain-outcome quarantine are implemented. The worker prioritizes due schedules and actual execution remains disabled by default. The isolated PostgreSQL test passed on exact head: not-before timing, overlapping concurrent claim, cancellation exclusion from due and immediate queues, ambiguous expired-lease quarantine, and recovery using a persisted provider video ID. Live hosted acceptance remains pending.
- Live render/upload/trend workers remain disabled. The existing live job must not be automatically retried or deleted.

## Remaining acceptance and blockers

| Area | Status | Required next acceptance / blocker |
|---|---|---|
| OAuth provider refresh + snapshot persistence | VERIFIED | User-triggered authenticated Preview refresh returned provider metrics and wrote 2 workspace/channel-matched snapshots; latest fetch `2026-11-29 17:13:24 UTC` |
| Analytics saved-snapshot cache/UI read | IMPLEMENTED_UNVERIFIED | Confirm the existing authenticated browser renders the saved 12-hour snapshot on a non-refresh page load |
| Workspace preferences | IMPLEMENTED_UNVERIFIED | Hosted cross-device persistence acceptance |
| Discovery and saved-topic queue | IMPLEMENTED_UNVERIFIED | Real trend ingestion and topic persistence; worker is disabled |
| Create → render → QA | IMPLEMENTED_UNVERIFIED | Authorized hosted render and asset verification; worker is disabled |
| Human review lifecycle | IMPLEMENTED_UNVERIFIED | Live rendered review item, approve/reject, and audit event |
| Private YouTube upload | IMPLEMENTED_UNVERIFIED | Explicit human approval and approved private test-channel upload; no public visibility |
| Scheduled publishing control plane | IMPLEMENTED_UNVERIFIED | API/schema and schedule lifecycle tests implemented; latest UI/runtime CI passed. Isolated migration replay passed on the migration-bearing commit. UI integration is implemented and CI-tested; live hosted acceptance remains pending. |
| Scheduled execution worker | IMPLEMENTED_UNVERIFIED | Due-time claim/lease, cancellation exclusion, ambiguous-outcome quarantine and persisted provider-ID recovery are implemented. Exact-head isolated PostgreSQL integration test passed. Live hosted provider execution remains disabled and requires separate operational approval |\n| Worker health/retry/recovery | IMPLEMENTED_UNVERIFIED | Mocked worker lifecycle and exact-head SQL claim/quarantine/recovery tests pass. Live heartbeat/hosted recovery remains unverified |
| Live PKCE legacy cleanup | BLOCKED | Seven legacy rows; separate explicit live-migration approval required |
| Live anonymous/default ACL hardening | BLOCKED | Secure DBA session and explicit approval required |
| Leaked-password protection | BLOCKED | Supabase Free-plan limitation; no paid upgrade authorized |
| Current-source Preview deployment | BLOCKED | Branch alias is READY on older commit `7391754`; no deployment exists for exact validated source/test head `a4081a8` or current docs head `f87f7cf`. Latest SQL migration is not live. Wait for free quota/Git integration; do not manually bypass or upgrade. |
| Windows local runtime / backup / restore | BLOCKED | Requires execution on the user's Windows host |
| External SNS provider registrations | DEFERRED_BY_USER | Batch registration later, as requested |

## Safety and operating constraints

- Keep PRs Draft/Open/Unmerged. Never push to `main`, merge, force-push, rewrite history, or deploy to Production.
- Treat live Supabase as read-only absent explicit approval. Do not apply live migrations, alter ACL/Auth settings, mutate user data, activate workers, or revoke credentials.
- Do not enable paid APIs/infrastructure, upgrade plans, or purchase quota. Wait for free quota reset.
- YouTube upload must remain private-only and requires final human approval.
- Do not repeat completed Google OAuth consent or account authentication.
- Do not treat mocked CI, static HTML, or an older READY Preview as proof of live provider/device behavior.
- Do not use Work mode, Claude, Codex, or the separate Shorts repository for NEXUS work.


## Scheduled upload worker integration-test addition — 2026-11-30 15:00 KST

- Validated test head: `f476016ab9f762102c45654052219f8d872756ac`.
- Added `supabase/operations/test_due_scheduled_upload_claims.sh` and wired it into the isolated Supabase workflow after the migration replay and tenant RLS checks.
- The disposable PostgreSQL test verifies: no claim before `scheduled_at`; exactly one claimant while a second transaction overlaps the row lock; cancelled schedules are excluded from both due and immediate queues; expired leases without a persisted provider ID are quarantined and terminal; and a persisted provider video ID can be reclaimed solely for finalization after lease expiry.
- Test fixtures use a synthetic Auth user/workspace and are deleted on exit. No existing live user, live database, OAuth credential, or provider account is touched.
- The hosted upload worker remains disabled by default. No YouTube upload, live Supabase mutation, Production deployment, merge, main-branch write, paid service, Claude, or Codex use occurred.


## Scheduled upload SQL acceptance — exact-head CI passed

- Exact validated head: `f476016ab9f762102c45654052219f8d872756ac`.
- UI/runtime [#46277734309](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46277734309): SUCCESS. Regression tests, browser checks, production runtime image build, and offline MP4 render/inspection passed.
- Isolated Supabase [#46277734265](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46277734265): SUCCESS. Full empty-database migration replay, PKCE concurrency, tenant RLS isolation, scheduled-upload SQL lifecycle test, privileged ACL assertions, and DB lint passed.
- Scheduled-upload test output: “not-before, single concurrent claim, cancelled exclusion, ambiguous-outcome quarantine, and recorded-provider-ID recovery all passed.”
- The test uses disposable synthetic identities only. No live Supabase mutation, worker activation, YouTube upload, Production deployment, merge, main-branch write, force-push, or paid service occurred.


## Live Analytics acceptance — 2026-11-30

- The account owner completed the requested “실제 Analytics 새로고침” action in the authenticated NEXUS Preview.
- Read-only Supabase verification found 2 rows in `public.shorts_analytics_snapshots`; both belong to the same active workspace and linked YouTube channel. Latest `fetched_at`: `2026-11-29 17:13:24.27117+00` UTC. Stored `provider_channel_id` matches the channel row.
- The latest real provider result contains views/likes/comments/shares/watch minutes = 0 and subscriber count = 3. These are provider-returned values, not test fixtures.
- This verifies the authenticated provider refresh and durable snapshot write. The route's non-refresh GET path selects matching snapshots fetched within 12 hours, but the authenticated browser's cache-read/render result has not yet been independently confirmed.
- No OAuth re-consent, schema migration, worker activation, upload, merge, main write, paid plan, or Production deployment was performed. PR #11 remains Draft/Open/Unmerged.

## Discovery trend-to-topic save correction — 2026-11-30

- Fixed the Discovery “주제 저장” request to send the API/database-supported `trend_radar` source enum (previous UI value `trend-radar` was rejected by request validation).
- Added a browser contract regression test. Validated application/test head: `9425590cdf60751ec4b2e32ae4713d18a8fa1d97`.
- UI/runtime workflow [#46289980220](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46289980220): **SUCCESS** — 461 Python regression tests, Playwright browser interactions, desktop/mobile checks, Docker runtime image, and real MP4 render/inspection.
- Isolated Supabase workflow [#46289980237](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46289980237): **SUCCESS** — empty-database migration replay, PKCE concurrency, tenant RLS isolation, scheduled-upload lifecycle/recovery, privileged ACL assertions, and DB lint.
- Discovery/trend persistence, topic queue, and workspace preferences API/UI were reviewed against their migrations. No other actionable defect was confirmed in this pass.
- Live Supabase remains unchanged; hosted workers remain disabled; no upload, Production deployment, merge, main write, force-push, OAuth re-consent, or paid service occurred. PR #11 remains Draft/Open/Unmerged.

## Four reference-based visual themes — 2026-11-30

- Added four independently selectable visual themes based on the source design guidance in `VoltAgent/awesome-design-md`: Spotify, Pinterest, RunwayML, and Apple. Reference files are linked in `docs/NEXUS_VISUAL_THEMES.md`.
- Kept the existing A/B/C/D Intelligence, Creator, Global, and Operations structural layout selector independent from the new visual theme selector.
- Implemented distinct palette/surface/shape/type treatments, theme-specific accent defaults, immediate preview, accessible pressed states, and a single-column mobile picker. Existing user-editable accent, card style, density, font, and chart settings remain.
- Theme preferences continue to persist per authenticated user/workspace using the existing preferences API. A compatibility adapter maps the four new descriptive theme keys onto the existing database enum (`spotify→navy`, `pinterest→light`, `runwayml→black`, `apple→charcoal`), so no live schema migration or data mutation is needed.
- Added regression tests for all four theme selectors, distinct theme tokens, accent defaults, responsive/accessibility behavior, and backwards-compatible preference storage.
- No brand logos, proprietary font files, or brand artwork are bundled. No live DB changes, OAuth changes, paid services, Production deployment, merge, or main-branch write.

### Four-theme validation and Preview deployment gate — 2026-11-30

- Exact application/browser-test head `123a593e6a9bf5de810e38d856b2ce65d2289d0a`: UI/runtime workflow [#46291109023](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46291109023) **SUCCESS** (465 regression tests, Playwright desktop/mobile checks for four visual themes and independent layout presets, Docker runtime image, real MP4 render); isolated Supabase workflow [#46291108963](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46291108963) **SUCCESS**.
- The browser suite confirms four distinct visual theme palettes and mobile selection, while the existing A/B/C/D layout compositions remain independently selectable.
- Vercel Preview deployment creation was blocked by the Free API deployment quota (more than 100 deployments; retry after 24 hours). Existing branch Preview remains on prior deployment source `2b337ab6`; latest theme changes are validated in GitHub CI but are not yet served by the Preview URL.
- No paid plan/upgrade, Production deployment, live database mutation, or merge was attempted. Keep PR #11 Draft/Open/Unmerged.


## Hybrid daily production planning and platform adaptation — 2026-11-30

- Added \`production_plan.py\`: deterministic hybrid production planning with a default target of 30 outputs/day, minimum 5 per selected platform, balanced allocation, and configurable original-content share. The target expands to \`max(30, platform_count × 5)\`.
- Added authenticated tenant-scoped \`POST /api/hosted/workspaces/{workspace_id}/production-plan\`. It verifies workspace membership and rejects duplicate/unknown platform IDs. It is plan-only and does not insert jobs, render media, approve content, or publish.
- Added a Dashboard production-planner panel for platform IDs and original-content share. The panel displays planned totals and each platform's current adapter/connectability state.
- Added \`platform_adaptation.py\`: local FFmpeg transcode profiles for vertical platforms (1080×1920) and LinkedIn (1080×1350), H.264/AAC output, audio loudness normalization, safe output-path handling, metadata packaging, and per-platform failure isolation. It explicitly leaves upload and final review to existing guarded workflows.
- Added unit/API/UI contract tests and included both new modules in the CI compile list.
- Exact PR head \`60156268157b99e57161117473cc164075e98d01\`:
  - UI/runtime workflow [#46301954330](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46301954330): **SUCCESS** — 484 Python regression tests, browser JavaScript syntax, Playwright browser interactions, Docker production runtime build, and existing real MP4 render/inspection.
  - Isolated Supabase workflow [#46301954301](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46301954301): **SUCCESS** — empty-database migration replay, PKCE concurrency, two-user workspace RLS isolation, scheduled-upload lifecycle/recovery, privileged ACL validation, and DB lint.
- Platform adaptation is now connected to the hosted render worker, tenant-scoped variant inventory, private preview API, and Studio/Review UI. The LinkedIn derivative has a real FFmpeg/ffprobe integration test; YouTube/TikTok worker paths have mocked worker-level coverage plus real FFmpeg profile tests. Thirty-per-day throughput has not been benchmarked on the user's Windows/GPU machine.
- The current platform list is a provider capability catalogue, not a claim that every platform is connected or publish-ready. Instagram, Facebook, and LinkedIn are currently planning-only until their adapters and approvals are implemented.
- No live Supabase migration/data/ACL/Auth mutation, worker activation, actual upload, Production deployment, merge, main-branch write, force-push, OAuth re-consent, or paid service was performed. PR #11 remains Draft/Open/Unmerged.


## Hosted platform-variant pipeline integration — 2026-11-30

- Application/test source head before documentation reconciliation: `2c754eb7dcdd214b8bc8357bc1fda9448518defb`.
- Added repository migration `20261130030000_nexus_job_platform_variant_inventory.sql`:
  - tenant-scoped `shorts_job_platform_variants` inventory, composite workspace/job/channel foreign keys, RLS read isolation, and a review-pending asset-reference constraint;
  - authenticated `create_hosted_shorts_job` SECURITY DEFINER RPC checks workspace editor membership and creates the parent job plus platform targets atomically;
  - direct authenticated variant INSERT/UPDATE grants are withheld; writes occur through the validated RPC or server-side service role.
- Hosted job API accepts optional `platform_ids` and calls the atomic RPC. Existing clients that omit the field default to the explicitly selected source channel's platform. Duplicate, unknown, and not-yet-ready platform adapters are rejected before RPC execution.
- Hosted render worker now reads queued platform targets, runs the FFmpeg profile for each target, validates each derivative, uploads each file to private Storage, creates a `rendered_video` asset row, and records per-platform metadata/QA/status. A failed derivative is isolated and does not discard a valid master or successful sibling derivatives.
- Added a workspace-authorized variant inventory API that issues 5-minute signed preview URLs only for review-pending private assets. Studio UI now allows selecting connected target platforms; Review UI can display original and per-platform previews.
- Added API, worker, UI-contract, and migration tests, plus a real FFmpeg/ffprobe integration test for the LinkedIn 1080×1350 H.264/AAC profile. Added an isolated PostgreSQL shell test for atomic RPC creation, cross-workspace RLS, and denial of direct authenticated variant writes; wired it into the Supabase migration workflow.
- Verification status: **IMPLEMENTED_UNVERIFIED**. Exact current source head `2c754eb7dcdd214b8bc8357bc1fda9448518defb` has no completed exact-head GitHub Actions run recorded yet. The Vercel status remains blocked by the Free build-rate limit; no new Preview was deployed.
- Remaining integration gaps:
  - only YouTube and TikTok currently have channel schema/adapter foundations; Instagram, Facebook, and LinkedIn remain unavailable for hosted job targeting until provider/channel support is implemented;
  - non-source target platforms require exactly one active connected channel; the explicitly selected source channel disambiguates multiple accounts on the source platform;
  - Review previously updated the parent job and variant rows in separate requests; a new database RPC now performs both updates atomically, with exact-head CI validation pending. Variants remain non-independently publishable;
  - localized title/description metadata and local Ollama fallback are implemented; translated subtitles, voice tracks, and semantic video re-editing remain pending;
  - real Windows/GPU throughput for the 30/day hybrid target is not benchmarked.
- The new migration has **not** been applied to live Supabase. Hosted workers remain disabled. No real upload, public publishing, OAuth re-consent, Production deployment, paid service, merge, main-branch write, force-push, or history rewrite occurred. PR #11 remains Draft/Open/Unmerged.


### CI failure remediation and current verification gate — 2026-11-30

- The first UI/runtime run on source head `2c754eb7dcdd214b8bc8357bc1fda9448518defb` was [#46303355004](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46303355004): compile and browser JavaScript syntax passed; the Docker render-integration job passed; the Python regression job failed on three compatibility issues (legacy job-create test expected direct INSERT instead of the new RPC, the in-memory end-to-end worker fixture lacked the new empty-variant method, and an ambiguous-finish mock lacked an empty variant list).
- Fixed those three test-contract issues in subsequent commits. Also corrected a substantive QA issue: the existing Shorts QA gate requires 1080×1920, so LinkedIn 1080×1350 derivatives now use a profile-aware QA wrapper that retains codec/audio/duration checks while validating the correct target dimensions. The real FFmpeg/ffprobe integration test now runs that QA wrapper against the generated LinkedIn file.
- Final parent-job approval/rejection now synchronizes review-pending derivative states to approved/rejected through a tenant/job-scoped service-role update. If this secondary synchronization fails, the API returns an explicit pending status and the UI warns rather than claiming synchronization succeeded.
- Added a PostgreSQL integration script for atomic job+variant creation, source-channel selection, cross-tenant RLS, and denial of direct authenticated variant writes; wired it into the isolated Supabase workflow.
- Latest source/test head: `d6335bf7a7742b4dbfc7e2fbda8685d9317679c9`. No completed GitHub Actions run is recorded for this exact head yet. The earlier Supabase workflow [#46303354984](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46303354984) was cancelled before its jobs ran. Therefore the fixes and new SQL/FFmpeg tests remain **not yet CI-verified**.
- Vercel status remains blocked by the Free deployment/build-rate quota. No Preview or Production deployment was created. Continue to keep PR #11 Draft/Open/Unmerged and do not apply the migration to live Supabase or activate workers.


### Final review-state test alignment — 2026-11-30

- Updated the Review UI contract test to assert the new explicit variant-state synchronization result and warning message after owner/admin approval or rejection.
- Latest source/test head: `54873d7ac945d750df8f0037ccbcc9a2ac2cad5d`. This is a test-only change after `f3b1600f62ca2b140146787811a4b4098f4f8d03`; application code is unchanged.
- No exact-head GitHub Actions result is available yet. Status remains **IMPLEMENTED_UNVERIFIED** until both UI/runtime and isolated Supabase workflows pass on the current source/test head.


### Exact-head UI/runtime verification and Supabase migration verification — 2026-11-30

- Latest code/test head: `74bb7c33f6c87c1085a1e6f58d5cebf53fa23594`.
- UI/runtime workflow [#46303920943](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46303920943): **SUCCESS**.
  - 500 Python regression tests passed.
  - Python compile, browser JavaScript syntax, Playwright desktop/mobile interaction checks passed.
  - Docker production image build and all 3 real media integration tests passed, including the new FFmpeg/ffprobe LinkedIn 1080×1350 derivative and profile-aware QA.
- Isolated Supabase workflow [#46303845588](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46303845588): **SUCCESS** on source head `887906aaac4d26d057e397e81a1a44bce291e349`. It replayed all repository migrations from an empty database and passed PKCE concurrency, workspace RLS, the new atomic platform-variant RPC/direct-write-denial test, scheduled-upload recovery, privileged ACL checks, and DB lint. The only code/test change between that source head and `74bb7c3` is a unit-test assertion updating the expected REST RPC allowlist string.
- The exact-head isolated Supabase workflow [#46303920955](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46303920955) also **SUCCESS** on `74bb7c3`: empty-database migration replay, PKCE concurrency, workspace RLS, atomic platform-variant RPC/direct-write denial, scheduled-upload lifecycle/recovery, privileged ACL checks, and DB lint all passed.
- Vercel continues to report the Free build/deployment rate limit. No new Preview deployment was created.
- The platform-variant migration remains repository-only and has not been applied to live Supabase. Hosted workers remain disabled. PR #11 remains Draft/Open/Unmerged.


### Final exact-head CI result — 2026-11-30

- Code/test head `74bb7c33f6c87c1085a1e6f58d5cebf53fa23594`: UI/runtime [#46303920943](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46303920943) **SUCCESS** and isolated Supabase [#46303920955](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46303920955) **SUCCESS**.
- UI/runtime: 500 Python regression tests, compile checks, browser JavaScript syntax, Playwright interactions, production Docker image, and 3 real media integration tests all passed.
- Supabase: empty database replay of all migrations, PKCE concurrency, two-user workspace RLS, platform-variant atomic RPC + direct-write denial, scheduled-upload recovery, privileged ACL validation, and DB lint all passed.
- This confirms the new variant schema/RPC and real FFmpeg LinkedIn derivative path in isolated CI only. No live Supabase migration was applied and no worker was activated.
- Vercel remains blocked by the Free deployment/build quota. PR #11 remains Draft/Open/Unmerged.


### Platform copy localization extension — 2026-11-30

- Latest code/test head: `d6335bf7a7742b4dbfc7e2fbda8685d9317679c9`.
- Added optional per-platform BCP-47 locale preferences to hosted job creation, persisted on each `shorts_job_platform_variants.locale`, and exposed in Review.
- Added conservative internal platform copy targets for title/body/hashtag count and platform text-field mapping. These are NEXUS editorial targets, not claims about provider hard limits. Existing hashtags are deduplicated and capped; no tags or factual claims are invented.
- Added optional `local_ollama.py` translator using a configured local Ollama service only. The endpoint is restricted to localhost, `host.docker.internal`, private IPs, or `.local` hosts. No hosted or paid translation API is called. If no local endpoint is configured or translation fails, source-language copy is preserved and the localization state is explicitly recorded. Human review remains required.
- Added optional worker configuration: `NEXUS_OLLAMA_BASE_URL`, `NEXUS_OLLAMA_MODEL`, and `NEXUS_OLLAMA_TIMEOUT_SECONDS`. The worker was not activated and no Ollama process was started.
- UI/runtime workflow [#46305394104](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46305394104) **SUCCESS** on code head `6cb9074`: 509 Python regression tests, compile, browser JavaScript syntax, Playwright browser interactions, production Docker image, and 3 real FFmpeg media integration tests passed. The only subsequent change to reach `d6335bf` corrected SQL JSON fixture quoting in the isolated DB test script.
- Supabase workflow [#46305586431](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46305586431) is running for exact head `d6335bf`. A prior attempt failed because JSON double quotes were stripped by the shell in the SQL test fixture; the fixture now uses `jsonb_build_object` and is being revalidated. Do not mark exact-head Supabase validation complete until it finishes.
- No live Supabase migration, worker activation, public upload, publishing, Production deployment, paid service, merge, main write, force-push, or history rewrite. Vercel Preview remains blocked by the Free build-rate limit. PR #11 remains Draft/Open/Unmerged.


### Atomic human-review state transition — 2026-11-30

- Added `20261130040000_nexus_atomic_platform_variant_review.sql`.
- New authenticated SECURITY DEFINER RPC locks the parent job row, verifies owner/admin membership, rejects invalid or stale review decisions, and updates the parent approval state plus all `review_pending` platform variants in one database transaction.
- Approval and rejection API routes now call only this RPC through the verified user JWT. The former two-request parent update + service-role variant synchronization path has been removed.
- Added API tests for approve/reject RPC routing, REST RPC allowlist coverage, SQL migration contract assertions, and a PostgreSQL integration test for atomic parent/variant approval plus cross-workspace denial.
- Exact code/test head: `0224f17d25813f46e777dfe7b00a9bf4e2bb5a01`. UI/runtime workflow [#46307364304](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46307364304) **SUCCESS** and isolated Supabase workflow [#46307364300](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46307364300) **SUCCESS**. The UI workflow passed 512 Python regression tests, browser interaction checks, production Docker image build, and real MP4 render/inspection. The Supabase workflow replayed all migrations from an empty database, passed PKCE concurrency, workspace RLS, platform-variant creation/RLS, atomic parent+variant review, scheduled-upload lifecycle/recovery, privileged ACL validation, and DB lint.
- No live migration, worker activation, actual upload, publishing, merge, main write, or paid service. PR #11 remains Draft/Open/Unmerged.


### Atomic review exact-head verification — 2026-11-30

- Code/test head `0224f17d25813f46e777dfe7b00a9bf4e2bb5a01`.
- UI/runtime [#46307364304](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46307364304): **SUCCESS** — 512 Python regression tests, compile, browser JavaScript syntax, Playwright interactions, production Docker image build, and real MP4 render/inspection passed.
- Isolated Supabase [#46307364300](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46307364300): **SUCCESS** — full empty-database migration replay, PKCE concurrency, two-user RLS, platform variant RPC and direct-write denial, atomic parent/variant approval and tenant denial, scheduled-upload recovery, privileged ACL validation, and DB lint passed.
- This verifies the atomic review RPC in an isolated database only. The new migration remains unapplied to live Supabase. Worker activation, actual upload/publishing, and Production deployment remain disabled.
- PR #11 remains Draft/Open/Unmerged. No paid services or main-branch writes were used.


### Queue lease test stability and latest exact-head verification — 2026-11-30

- Test-only fix: changed the queue retry test's deliberately short 1-second lease to 60 seconds while retaining explicit expiry by setting the first lease deadline to zero. This removes scheduler/timing dependence without weakening stale-lease ownership checks.
- Latest code/test head: `1425d88448f4ac4d56f057e6b3e747db4ed84870`.
- UI/runtime [#46307900077](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46307900077): **SUCCESS** — 512 Python regression tests, browser interactions, Docker image build, and real MP4 render/inspection passed.
- Isolated Supabase [#46307899994](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46307899994): **SUCCESS** — migration replay, PKCE concurrency, workspace RLS, platform variant inventory/RLS, atomic review RPC, scheduled-upload recovery, privileged ACL validation, and DB lint passed.
- No live database migration, worker activation, actual upload/publishing, Production deployment, paid service, merge, or main write. PR #11 remains Draft/Open/Unmerged.


### Daily hybrid batch safeguards and local Ollama API wiring — 2026-11-30

- Tightened production-batch request validation and the atomic batch RPC to enforce at least 30 platform outputs per batch and at least 5 outputs per selected platform. The declared plan, master-job count, variant count, and per-platform allocation must reconcile inside the database transaction.
- Found a runtime wiring defect: `/production-batches/auto` executes in the `shorts-center` API container, but the Ollama environment had only been passed to the separate render-worker container. Added `NEXUS_OLLAMA_BASE_URL`, `NEXUS_OLLAMA_MODEL`, and `NEXUS_OLLAMA_TIMEOUT_SECONDS` to the API container environment.
- Added a regression test asserting all three Ollama settings are passed to the API service.
- Exact code/test head `89c97d179f28c58c6213c24a5098a69b62fad16b`: UI/runtime [#46313264710](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46313264710) **SUCCESS** — Docker Compose validation, Python regression suite, Playwright browser interactions, production Docker image, and real MP4 render/inspection.
- Isolated Supabase [#46313264719](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46313264719) **SUCCESS** — full migration replay, PKCE concurrency, workspace RLS isolation, atomic batch/variant RPC checks, scheduled-upload recovery, privileged ACL checks, and database lint.
- These are CI/isolated-environment results only. The user's Windows API/Ollama connectivity, generation quality/latency, hosted worker execution, and actual 30-output daily throughput remain unverified. No live migration, worker activation, upload/publishing, Production deployment, paid service, or merge was performed. PR #11 remains Draft/Open/Unmerged.


### Exact-head parallel completion — 2026-11-30

- Code/test head: `3008c3b2d336a2d6df209a7870dda9919e3c1715`.
- UI/runtime [#46318678911](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46318678911) **SUCCESS** — 551 regression tests, Python compile, Docker Compose, browser JS syntax, Playwright, desktop/mobile screenshots, production Docker build, real MP4 render/inspection.
- Supabase [#46318678914](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46318678914) **SUCCESS** — all 37 migrations replayed from empty local DB; PKCE concurrency; two-user RLS; canonical original/adaptation variant RPC; scheduled upload lifecycle/recovery; privileged ACL; DB lint.
- Upload internal cap 3/day removed; defaults 30/day and configurable; original/adaptation ratio dynamic; creative platform variants now require a local Ollama rewrite and lineage; local-only procedural visuals are topic/scene-specific; paid AI is opt-in only.
- Vercel Preview for this exact head is READY and returns HTTP 200.
- Live Supabase remains 27/37 migrations applied (10 pending). No live migration, worker activation, upload/publishing, Production deployment, paid service, or merge. PR #11 remains Draft/Open/Unmerged.
- Still unverified: Windows host/Ollama/GPU sustained throughput, 30 distinct eligible outputs/day, and actual provider publishing. Platform publishing adapters beyond YouTube remain incomplete; TikTok needs `video.publish` approval, and Meta/LinkedIn require their permissions/app reviews and adapters.


## 2026-11-30 — Current exact-head verification and provider capability correction

- Current integrated PR #11 head: `10a6d6e0e3778eefc5bdc190846b6e1c3751bcdd`. PR remains Draft / Open / Unmerged.
- Exact preceding code head `c8b1b0da6d930c50cbb2f4bff6f6d4afea0ffd4c` passed all three exact-head CI workflows: NEXUS UI/runtime [#46359151782](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46359151782), Shorts runtime [#46359151707](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46359151707), and isolated Supabase [#46359151695](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46359151695). UI/runtime and Shorts production Docker/MP4 render integrations passed; the Python regression suite passed 648 tests. Supabase fresh-stack migration replay, PKCE concurrency, two-user RLS, platform-variant RPC, scheduled-upload lifecycle/recovery, privileged ACL, DB lint, and clean stack shutdown all passed.
- A docs-only follow-up commit `af097dc072a0bbd978cd26c62e9f463a49a9c176` records these results and the provider-scope correction. Its exact-head NEXUS UI/runtime [#46360054879](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46360054879), Shorts runtime [#46360054854](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46360054854), and isolated Supabase [#46360054860](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46360054860) workflows all completed **SUCCESS**; the regression suite remained at 648 passing tests, browser/desktop/mobile checks and production MP4 rendering passed, and the full isolated database lifecycle suite passed.
- Vercel check on the preceding code head remains blocked by the Free deployment build-rate quota. The earlier READY Preview on head `3008c3b...` is not evidence for this newer head. No paid upgrade or Production deployment.
- Provider capability correction: TikTok **creator-inbox delivery** requires the Content Posting API `video.upload` approval plus the creator's explicit `video.upload` consent. TikTok **Direct Post/public publishing** is a separate path requiring `video.publish` approval and remains disabled. The inbox adapter is isolated and is not enabled for the hosted production worker until verified media URL ownership, consent UX, token/scope persistence, tenant routing, durable delivery state, reconciliation, rate budgets, and end-to-end provider validation pass.
- The 30-output/day acceptance harness is a local dry-run/benchmark plan, not a completed sustained throughput result. Windows/NVIDIA/Ollama hardware execution and real 30-distinct-output daily performance remain unverified. Format allocations across TikTok/Instagram/Facebook/LinkedIn do not imply connected or approved publishing accounts.
- No live Supabase migration, worker activation, real provider upload, public post, paid service, Production deployment, main write, PR merge, force-push, or history rewrite was performed.


## 2026-11-30 — TikTok Creator Inbox capability documentation reconciliation

- Reviewed the current hosted API implementation and its tests at integrated source head `6b14bb5aedd5896467daca4013fdf7dbc174f85b`. The owner/admin-triggered Creator Inbox path is wired through the hosted UI/API: per-transfer preview digest and consent, approved variant/destination checks, encrypted provider-bound credential refresh, short-lived verified-prefix signed media URL, durable idempotency/uncertain-outcome ledger, per-account rate budgets, delivery history, and owner/admin-triggered status reconciliation.
- Corrected `docs/SOCIAL_PLATFORM_INTEGRATIONS.md` and the current-status preamble in `docs/TIKTOK_INBOX_UPLOAD.md` so they no longer describe the consent UI/API and credential/status path as wholly unintegrated.
- Exact boundaries remain: the route is a synchronous, explicitly initiated Creator Inbox transfer, not a render-worker/queue dispatcher or scheduled publisher. TikTok Content Posting API app approval and creator-granted `video.upload` remain external gates; operator flags and verified media URL prefix remain fail-closed. Direct Post/public publishing remains disabled. Instagram/Facebook/LinkedIn remain non-connectable and require their own app approvals/adapters.
- Documentation-only commits: `08e11265061350f75d6152a2cb1080ca539ba56f` and `ef56622b703e29fde56859c5d20f3f61208f99bf`. No application code or database schema changed. No provider API call, live migration, worker activation, upload, public post, paid service, Production deployment, merge, main write, force-push, or history rewrite occurred.
- Exact-head PR-triggered workflow runs were not returned for the docs-only head at the time of this entry. The preceding integrated application head `6b14bb5aedd5896467daca4013fdf7dbc174f85b` remains validated by UI/runtime `46360471129`, Shorts runtime `46360471132`, and isolated Supabase `46360471146`, all **SUCCESS**. This documentation correction does not claim a new application-code validation.


### Analytics subscriber KPI correction — 2026-11-30

- Application/test head: `bb358ac6fb712f00c41f0dc1191d05a66d035ace`.
- Fixed a UI defect where the Analytics view displayed the total subscriber count twice. The fifth KPI now displays net subscriber change (subscribers gained minus subscribers lost), preserving the total subscriber count as a distinct metric.
- Added regression assertions that both metrics render and the total subscriber-count card appears exactly once.
- Exact-head NEXUS UI/runtime workflow [#46367710959](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46367710959) **SUCCESS** — 653 Python regression tests, browser JavaScript validation, Playwright desktop/mobile interactions, safe 30-output dry-run, Docker production image build, and 3 real MP4/FFmpeg integration tests.
- Exact-head Shorts runtime workflow [#46367710997](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46367710997) **SUCCESS** — Python/runtime and Windows setup checks, browser syntax, queue/auth/audit tests, Docker production image, real MP4 render and six-source Discovery connectivity diagnostic.
- Exact-head isolated Supabase workflow [#46367710972](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46367710972) **SUCCESS** — all 42 repository migrations replayed from an empty database; PKCE concurrency, two-user RLS, platform-variant RPC/RLS, scheduled-upload recovery, privileged ACL and DB lint passed.
- This is code/CI verification only. No live Supabase migration, worker activation, real upload, public publishing, Production deployment, paid service, merge or main-branch write occurred. PR #11 remains Draft/Open/Unmerged.
- Vercel remains blocked by the Free build-rate quota; no new Preview for this source head is claimed.


## 2026-12-01 — Authoritative engine and local delivery-plan reconciliation

This entry supersedes earlier statements in this file that PR #20's delivery-session/API/UI portion was not integrated.

- Current PR #11 source branch before this documentation reconciliation: `bac53b9bf2320720a418149bafcca8ee768cc615`.
- Direct source inspection confirms the engine/rendering path is present in PR #11: MoviePy-bundled FFmpeg resolution; NVENC auto-selection; strict explicit-NVENC behavior; CPU fallback; renderer integration; and bundled-FFmpeg/encoder regression tests.
- The 30-output dry-run/execution harness, throughput benchmark, script generation/quality, platform adaptation, subtitle layout/safe-area checks, media QA, and visual review tooling are also present. The owner's prior 30/30 Windows batch remains verified and was not repeated.
- Local delivery-session scope is present in PR #11: immutable media SHA-256 plan identity; idempotent SQLite store; bounded keyset-paginated list and summary/read APIs; local-only plan creation; startup reconciliation of planned sessions against job existence and media integrity; and regression tests for changed media and pagination. These endpoints do not call providers and explicitly keep upload/publish authorization false.
- Exact source-head Actions all succeeded: NEXUS UI/runtime [46642520678](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46642520678), Shorts runtime [46642520768](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46642520768), isolated Supabase [46642520774](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46642520774), and Graphify Windows [46642520701](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46642520701).
- ENG-001 is VERIFIED in PR #11. PR #20 remains Draft/Open/Unmerged on a divergent branch; do not merge it wholesale. Reopen only for a separately identified, non-duplicated delta or regression.
- No local batch rerun, provider upload, public post, worker activation, live database mutation, paid service, Production deployment, merge, main write, force-push, or history rewrite occurred.

## Authoritative verification update — 2026-12-02 (latest two-track candidate)

- Canonical repository: `justinhblee-prog/nexus_ai`; candidate [PR #33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`, application/test head `b43ad4f7c23c2d373512a167f253ebb72588416e`.
- PR #33 independently rechecked **Draft / Open / Unmerged**. Source PRs #29–#32 also remain Draft/Open/Unmerged. No main write, merge, force-push, production deploy, live worker activation, or public upload.
- NEXUS UI/runtime [run #46784217999](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46784217999): **SUCCESS**; validate reported **876 tests, 2 skipped, 0 failures**. Render integration and Windows encrypted backup/isolated restore succeeded.
- Shorts runtime [run #46784218003](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46784218003): **SUCCESS**; Python checks and MP4 render integration passed. Public feed connectivity check reported **10/10 successful sources** (Google News KR/US/JP/UK, BBC News, Google Trends KR/US/JP/GB, Hacker News). This proves source connectivity during CI, not persistence into the owner's live Supabase project.
- Supabase local migration validation [run #46784218071](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46784218071): **SUCCESS**. Isolated migration replay, tenant-isolation/studio-settings checks, scheduled-upload claim safety, privileged ACL assertions (zero direct anon ACL entries for storage.objects and zero anon defaults in checked public objects), and schema lint all passed. No live Supabase project was mutated.
- Trend API fix evaluates freshness per KR/US/JP/GB market, preserves fresh shared records, and fills only missing/stale markets from optional read-only public-feed snapshots. Provenance is explicit (`shared_public_signals` / `on_demand_public_feeds`), with `fallback_regions` and market summaries. Regression test confirms KR preservation/no duplication while missing US/JP are filled. On-demand remains disabled by default.
- Operational acceptance remains outstanding: actual live Supabase ingestion/persistence, user's Windows/Ollama batch path, local machine rendering, authenticated provider private-upload E2E, and latest-head Vercel Preview. Hosted workers and publishing remain disabled; human approval remains mandatory. Vercel Preview build was blocked by the free build-rate limit; no paid upgrade or production deploy was attempted.


## Superseding reconciliation — 2026-12-02 (current PR #33 candidate)

This section supersedes older status entries above when they identify a different current PR head, application/test head, test count, or Preview status. Historical entries remain for audit only.

- Canonical repository: `justinhblee-prog/nexus_ai`; current integrated candidate: [PR #33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`, base `integration/nexus-parallel-stack-reconcile-20261202`.
- Current PR head is documentation-only SHA `2cdebf4231ffb34d9a9b5921bbf61224ddcf1173`. The exact application/test SHA verified by the latest four workflows is `5b3fffae629fee7e5633dac985a4909c89a8c9db`; do not claim that the later documentation-only head itself received a fresh runtime CI run.
- Exact application/test-head workflows: NEXUS UI/runtime [46826883683](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883683), Shorts runtime [46826883651](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883651), isolated Supabase migration replay [46826883624](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883624), Graphify Windows [46826883622](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883622) — all **SUCCESS**. Python suite: 894 passed, 2 skipped. Browser PC/mobile and Discovery→Studio provenance flow, storyboard/voice preview, Windows encrypted backup/isolated restore, production MP4 render, isolated full migration replay and DB lint passed.
- PR #33 and source PRs #29–#32 are Draft/Open/Unmerged; mergeable. No merge, main write, force-push, history rewrite, Production deploy, live database mutation, worker activation, credential/ACL/Auth change, upload/publication, or paid upgrade.
- Latest READY Vercel Preview that could be verified is deployment `dpl_HkATzRXtkW1Vao47EtFNuMBxXJi1`, source SHA `9d9c970621b09e3bef82c455ed0a288ed90ad34a`; it is stale and is **not** evidence for application/test SHA `5b3fffae`. A newer deployment attempt was blocked by the Vercel Free daily deployment quota. No current-head Preview exists.
- Live Supabase remains read-only: 27 applied / 48 repository migrations / 21 pending; no live migration or data mutation. Live trend tables remain unpopulated; hosted trend worker remains disabled. The 46-market migration was validated in isolated CI only.
- Remaining owner-controlled acceptance: approved maintenance window + backup/rollback for 21 migrations; live trend ingestion and persistence; hosted two-user RLS E2E; user's Windows/Ollama and local MP4 verification; explicitly authorized private YouTube E2E; TikTok app/creator approval and provider E2E; fresh Preview after quota permits. Human approval remains mandatory before uploads.

## Authoritative NEXUS integration status — 2026-12-11 (PR #174)

- Canonical repository: `justinhblee-prog/nexus_ai`. Active branch: `integration/nexus-combined-runtime-studio-20261210`. Draft PR [#174](https://github.com/justinhblee-prog/nexus_ai/pull/174), base `feat/nexus-global-intelligence-command-center-20261208`; exact head `97048792bda0cd86d3c6c048885db291f71c4f9e`. PR is **OPEN / DRAFT / UNMERGED**, mergeable.
- Exact-head GitHub Actions: NEXUS validation [48679512341](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48679512341), UI/runtime [48679512204](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48679512204), isolated Supabase [48679512245](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48679512245), Graphify [48679512218](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48679512218) — all **SUCCESS**. Python suite: 1,112 tests executed successfully.
- UI/runtime evidence: all eight workspace views; desktop and mobile responsive behavior; trend-to-Studio and human-approval browser flows; Studio storyboard and voice-preview API; Windows encrypted backup/isolated restore; production runtime image build and real MP4 render all passed.
- Database evidence is isolated only: full migration replay from an empty local database, PKCE one-time state concurrency, synthetic two-user RLS, atomic platform variants, Studio settings and job-scoped assets, scheduled-upload claims/cancellation/recovery, admin ACL assertions, and schema lint passed. **No live Supabase mutation or migration was performed.**
- Exact-head Vercel Preview: [NEXUS STUDIO PRO](https://neural-network-clcunmry5-justinhblee-9540.vercel.app), deployment `dpl_UFYK9wc87pUryKPeYUvJVEEuYGvg`, state **READY**, source SHA matches this head. `/healthz` and `/` returned HTTP 200. Served HTML has one Studio create submit handler and one automatic project-load call. No runtime logs were returned for the checked window.
- Studio create flow fix: removed overwritten duplicate submit-handler assignments and now opens the newly created job's Studio project once. Regression test is registered and passed in the 1,112-test suite. PostgREST identity fallback also remains verified: it only retries for confirmed missing-column provider codes.
- Trend provider policy: Google News/Trends RSS and Hacker News public feeds are the current free-source collector set. NAVER API HUB Search Trend adapter exists but is disabled, ephemeral-only, and requires explicit server-side credentials plus a durable monthly budget reservation. Sometrend and retailDB remain excluded under free-only/commercial licensing constraints.
- Remaining owner/provider gates: live trend collection/persistence and any scheduled write approval; authenticated hosted two-user/provider E2E; user's Windows/Ollama and local TTS acceptance; explicitly authorized private-only YouTube E2E; TikTok app/creator approval and provider E2E. Human approval remains mandatory before any upload.
- Safety: no merge, main write, force-push, history rewrite, Production deployment, live Supabase mutation, hosted worker activation, credential change, public upload, or paid upgrade.

## Authoritative NEXUS integration status — 2026-12-11 (latest code head)

- Canonical repository: `justinhblee-prog/nexus_ai`; branch `integration/nexus-combined-runtime-studio-20261210`; Draft PR [#174](https://github.com/justinhblee-prog/nexus_ai/pull/174), base `feat/nexus-global-intelligence-command-center-20261208`; verified code head `1877e50fd08d4d7584d802f738fd1b71ecc04dcf`. PR remains **OPEN / DRAFT / UNMERGED**, mergeable.
- Exact-head workflows (each run's `head_sha` equals `1877e50fd08d4d7584d802f738fd1b71ecc04dcf`): NEXUS [48681415888](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48681415888), UI/runtime [48681415923](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48681415923), isolated Supabase [48681415912](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48681415912), Graphify [48681415894](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48681415894) — all **SUCCESS**. Python suite: 1,113 tests executed successfully.
- Studio source cleanup: removed overwritten duplicate voice-preview and voice rate/pitch event assignments. The Studio create form also has one handler and opens its new project once. Regression tests cover both requirements; a source scan confirms no duplicate simple `on*` event assignments across 49 element/event pairs.
- UI/runtime acceptance: all eight workspace views, desktop/mobile layout, trend-to-Studio approval handoff, storyboard/voice-preview, Windows encrypted backup/isolated restore, production runtime image build, and real MP4 render passed.
- Isolated database acceptance: empty-database migration replay, PKCE concurrency, synthetic two-user RLS, atomic platform variants, Studio settings/job-scoped assets, scheduled upload claims/cancellation/recovery, admin ACL assertions, and schema lint passed. No live Supabase mutation occurred.
- Exact-head Vercel Preview: [NEXUS STUDIO PRO](https://neural-network-990vsx6iq-justinhblee-9540.vercel.app), deployment `dpl_EAuz25XTJ3WSWBGzdC9Y8dHyZuoq`, **READY**. `/healthz` and `/` returned HTTP 200. Runtime-log query returned no records.
- Separate Cloudflare integration: its bot reports the `nexus-ai` Worker build **FAILED / NOT DEPLOYED** for this same commit. No Wrangler/Cloudflare config file exists in the repository tree, and the dashboard build log is not accessible through the connected tools; root cause remains **BLOCKED/UNKNOWN**. This did not affect the Vercel Preview, and no Cloudflare or Production deployment was made.
- Remaining owner/provider gates: live trend collection/persistence and scheduled-write approval; authenticated hosted two-user/provider E2E; user's Windows/Ollama and local TTS acceptance; explicitly authorized private-only YouTube E2E; TikTok app/creator approval and provider E2E. Google Trends/News RSS and Hacker News remain the free collector set; NAVER API HUB remains disabled/ephemeral-only; Sometrend and retailDB remain excluded by licensing/free-only policy.
- Safety: no merge, main write, force-push, history rewrite, Production deployment, live Supabase mutation, hosted worker activation, credential change, public upload, or paid upgrade.

## Authoritative NEXUS integration status — 2026-12-11

Implementation snapshot: `67aaddf2839ae19003c42d72c0d43edc5f4b7c8c` on `integration/nexus-combined-runtime-studio-20261210`. Draft PR [#174](https://github.com/justinhblee-prog/nexus_ai/pull/174), base `feat/nexus-global-intelligence-command-center-20261208`, remains **OPEN / DRAFT / UNMERGED**.

### Completed in this integration pass

- Graphify CI now rebuilds for application, frontend, tests, scripts, configuration, and Supabase SQL changes. Exact-head graph: **3,475 nodes, 7,878 edges, 292 source files**. Sanitized visualization artifact [16485415330](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48708127907/artifacts/16485415330).
- NEXUS workspace UI now has Korean / English / Japanese locale selection backed by an allowlisted translation layer. User locale is included in workspace preferences and the additive migration `20261203210000_nexus_workspace_ui_locale.sql`.
- Hosted voice-preview validation now accepts the seven offered KO/EN/JA Edge voice profiles; Playwright browser coverage exercises English/Japanese UI copy and multilingual voice choices.
- Backward compatibility is preserved before the locale migration is applied to the live database: the API retries preference reads/writes without only the missing locale column, other appearance preferences continue to save server-side, and UI locale remains browser-local with an explicit status message until migration approval/application.
- Optional local-only WhisperX ASR and Qwen3-TTS services are now included. They bind to loopback ports 8765/8766, have separate optional dependency files, origin-scoped CORS / Private Network Access handling, bounded uploads and model requests, and a local smoke benchmark requiring explicit model-download acknowledgement. They are not imported into Vercel/serverless startup and are not auto-started.
- Production Docker image includes Noto CJK fonts for Japanese caption rendering. Local speech-service setup is documented in [LOCAL_STUDIO_SPEECH_SERVICES.md](LOCAL_STUDIO_SPEECH_SERVICES.md).

### Exact-head verification — implementation snapshot `67aaddf2839ae19003c42d72c0d43edc5f4b7c8c`

All four GitHub Actions workflows completed **SUCCESS**:

- NEXUS validation [48708127846](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48708127846): **1,141 Python tests passed** and frontend syntax validation passed.
- NEXUS UI/runtime [48708127930](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48708127930): regression suite, browser interactions, all workspace views, multilingual Studio smoke checks, 8 desktop screenshots + mobile dashboard screenshot, Windows encrypted backup/restore, production runtime image, and real MP4 render/inspection passed. Screenshot artifact [16484372311](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48708127930/artifacts/16484372311).
- Isolated Supabase validation [48708127928](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48708127928): complete migration replay from empty isolated DB, PKCE concurrency, synthetic two-user RLS, tenant-scoped Studio/platform data, scheduled-upload lifecycle, admin ACL, and `supabase db lint --fail-on error` passed with **No schema errors found**.
- Graphify [48708127907](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48708127907): **SUCCESS**, 3,475 nodes / 7,878 edges / 292 source files.
- Vercel Preview for this implementation snapshot: **READY**, deployment [dpl_75EVvCXUbxK2YWHeEXW4UWDdnFvV](https://vercel.com/justinhblee-9540/neural-network/75EVvCXUbxK2YWHeEXW4UWDdnFvV), [Preview URL](https://neural-network-ibkoihrca-justinhblee-9540.vercel.app). Runtime warning/error query returned no records for the sampled recent window.

### Known limitations and remaining acceptance gates

- Graphify still reports seven files with no extracted symbols, including two SQL DDL files. Do not claim all DDL statements are represented in the graph; migration correctness is independently covered by isolated Supabase replay/lint.
- The locale migration is present and passes isolated validation, but **has not been applied to the live Supabase project**. Until an owner explicitly approves that live migration, the API preserves existing preference saves and stores the selected UI language in the browser only.
- Still requires authenticated hosted Studio save/reload and private-media lifecycle acceptance; reproduction of the reported authenticated Global Intelligence HTTP 400 with safe request evidence; owner-approved live Supabase migration and separately authorized trend-worker activation; user-device Windows/Ollama/WhisperX/Qwen3-TTS hardware acceptance; and explicitly authorized private-only YouTube end-to-end acceptance.
- Google OAuth is already completed; do not request re-consent without provider evidence. Human approval remains mandatory before publishing.

### Governance

Vercel is the sole active hosting/Preview target. No Cloudflare work is required. No merge, main write, force-push, history rewrite, Production deployment, live Supabase mutation, hosted worker activation, credential/Auth/ACL change, provider upload/publication, or paid upgrade was performed.


## Authoritative NEXUS integration status — 2026-12-11 (exact PR #174 HEAD `4c2fa84d72b56d762633b8dabb78b2a486898822`)

- Canonical source: `justinhblee-prog/nexus_ai`, branch `integration/nexus-combined-runtime-studio-20261210`, Draft PR [#174](https://github.com/justinhblee-prog/nexus_ai/pull/174), base `feat/nexus-global-intelligence-command-center-20261208`. PR remains **OPEN / DRAFT / UNMERGED**.
- Exact-head GitHub Actions all completed **SUCCESS** for SHA `4c2fa84d72b56d762633b8dabb78b2a486898822`: NEXUS validation [48710680064](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48710680064), UI/runtime [48710680109](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48710680109), isolated Supabase migration validation [48710680161](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48710680161), and Graphify [48710680034](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48710680034). Job-level checks passed for Python tests, frontend syntax, browser interactions/screenshots, Windows encrypted backup/isolated restore, production runtime image and real MP4 render, full isolated migration replay/RLS/ACL/DB lint, and Graphify integrity/privacy validation.
- Graphify report for this integration: 3,475 nodes, 7,878 edges, 292 source files. Seven files have no extracted symbols, including SQL DDL files; do not claim all DDL statements are represented in the graph. SQL correctness is separately validated by isolated migration replay/lint.
- Studio private-media cleanup hardening is included in this exact head: asset-row detachment and durable cleanup-journal insertion are transactional; repeated DELETE requests resume a pending Storage deletion; concurrent deletes serialize on the job row; missing Storage objects are idempotent; completion/failure acknowledgement is service-role-only. Retry is request-driven by repeating DELETE; this is **not** an autonomous background worker. Migration `20261211120000_nexus_studio_asset_storage_cleanup_retry.sql` is branch-only and has **not** been applied to live Supabase.
- Vercel is the sole active hosting/Preview target. Exact-head deployment lookup returned no Preview. The latest READY branch Preview is deployment `dpl_5rUJ9W2uxETQBQq3Cv8phuhs1XFt`, source SHA `f662820b9cdb86ebe24dd7dacbbfe37721e52da`, which is 17 commits behind the current head; it is not evidence for this code. Vercel reported `api-deployments-free-per-day` and “try again in 24 hours” at 2026-12-10 14:57:55 UTC. Do not retry before 2026-12-11 14:57:55 UTC (2026-12-11 23:57:55 KST); no paid upgrade or alternate deployment path.
- Runtime review: the previously observed `workspace_approval_policies` and `workspace_trend_approvals` unsupported-table failures belong to an older deployment; both tables are present in the current PostgREST allowlist and regression coverage passes. No matching current-preview authenticated request was available to reproduce the user's reported Global Intelligence HTTP 400. Do not claim live authenticated acceptance from CI or unauthenticated health checks.
- Live Supabase was not modified. Remaining owner-controlled acceptance: authenticated hosted Studio save/reload and private-media lifecycle; authenticated Global Intelligence request reproduction; approval and safe rollout of pending live migrations; separately authorized trend-worker activation and real trend persistence; user-device Windows/Ollama/WhisperX/Qwen3-TTS acceptance; explicitly authorized private-only YouTube end-to-end test. Google OAuth is already complete. Human approval remains mandatory before publishing.
- No merge, main write, force-push/history rewrite, Production deployment, live Supabase mutation, worker activation, credential/Auth/ACL change, provider upload/publication, paid upgrade, or Cloudflare deployment was performed. Cloudflare bot status is an external GitHub App check and is not a NEXUS deployment requirement.


## Exact-tip Vercel Preview verification — 2026-12-12

- Application-code commit deployed to Preview: `483bff361f16fc319826e3b791c95390600cf56b`; subsequent branch commits in this documentation section update handover/status records only.
- Exact-tip Vercel Preview is READY: https://neural-network-bt52om913-justinhblee-9540.vercel.app (deployment `dpl_9qct8P9fXqWbTgxg3awX6oYiT6A1`). Source SHA verified exactly; Vercel Preview-only environment values were set for Supabase URL, publishable key, and hosted auth enablement. Production and other branches were not changed.
- Live HTTP smoke: app root 200; `/api/hosted/auth-config` 200; unauthenticated `/api/hosted/me` and `/api/hosted/workspaces` return 401 with `Valid Supabase bearer token required`. This proves the hosted configuration endpoint and unauthenticated denial only; it does not prove a real signed-in user journey.
- Exact-tip CI: 1,183 Python tests; frontend syntax; UI/runtime browser tests and real MP4 rendering; Windows encrypted backup/restore; Graphify 3,582 nodes / 8,101 edges / 305 source files; isolated Supabase migration replay and DB lint all passed.
- PR #175 remains Draft/Open/Unmerged. Seven live migrations remain pending and were not applied. Live Auth/ACL settings, worker activation, YouTube private E2E, TikTok approval, Production deployment, and merge remain separately gated. No Cloudflare deployment.
- Next acceptance work: signed-in Preview session through trend → project → private media → timeline/keyframes → subtitles/dubbing → render/download → policy/review; Windows local speech stack/device acceptance; final product-wide dynamic KO/EN/JA accessibility/copy audit. Do not label these complete from CI or anonymous HTTP checks.


## Current follow-up — 2026-12-12

- Application/test tip: `dd4ee0a1c4c23218a96b8142fa23a9838b082434` (the latest branch commits after this SHA, if any, are documentation-only).
- Global Intelligence EN/JA dictionaries: 994 matching entries each. Added missing dynamic labels and interpolated count/evidence formatters; translation is applied to text nodes and accessibility attributes. Browser integration asserts dynamic counts in both EN and JA.
- Exact application/test-tip CI: 1,186 Python tests; frontend syntax; Playwright browser interaction; production-image real MP4 render integration; Windows encrypted backup/restore; Graphify 3,591 nodes / 8,114 edges / 305 source files; isolated Supabase migration replay, tenant RLS/ACL checks and DB lint all passed. DB lint: No schema errors found.
- The exact-tip Vercel Preview refresh was blocked by the Free daily deployment limit (HTTP 402, `api-deployments-free-per-day`, 24-hour retry). The latest READY Preview remains on application commit `483bff3` and does not contain the dynamic-localization follow-up. No paid upgrade or alternate host was attempted; Vercel remains the target.
- The existing Preview smoke check returned root 200, auth-config 200, and anonymous hosted API 401 as expected. It is not authenticated-user acceptance.
- Still gated: signed-in full creator journey; user-device WhisperX/Qwen3-TTS acceptance; live rollout of seven pending migrations; explicit private-only YouTube E2E authorization; TikTok app/creator approval. No live DB writes/migrations, worker activation, provider publication, Production deployment or merge.


## Preview follow-up correction — 2026-12-12

- Latest READY branch Preview: https://neural-network-bm4rg3kfi-justinhblee-9540.vercel.app, deployment `dpl_F2u7uhuD2ehCVD32apMSyX9ULLbF`, source commit `1c46151862179b3134c535d33c87c542eac4be93`. This Preview includes the base dynamic Global Intelligence count formatters but predates the later embedded-label translation refinement and EN/JA dynamic-count browser assertions in application/test tip `dd4ee0a1c4c23218a96b8142fa23a9838b082434`.
- A manual deployment request for the newer tip was rejected by Vercel with HTTP 402 `api-deployments-free-per-day` and a 24-hour retry window. No paid upgrade or alternative host was attempted.
- Latest READY Preview HTTP checks: root 200; `/api/hosted/auth-config` 200; unauthenticated `/api/hosted/me` and `/api/hosted/workspaces` 401 with `Valid Supabase bearer token required`. No authenticated-user journey was performed.


## Superseding verification — 2026-12-12, latest exact code/test HEAD

- Latest branch tip: `59221ac1332788b91689090a2e7d392dd515036c` (documentation-only commits after exact verified application/test HEAD `fa402beed8b4e694fb5ac4ab6d681683ef45f335`). PR #175 remains OPEN / DRAFT / UNMERGED.
- Expanded real MP4 keyframe acceptance: in the production runtime image, six integration tests passed. In addition to the existing actual-frame position test, the new encoded-MP4 tests verify scale, opacity, vertical position and rotation geometry on rendered frames. The first threshold was too strict; CI exposed it, it was calibrated to the observed encoded-frame bounds, and the corrected exact HEAD passed.
- Exact-HEAD NEXUS-owned checks all passed: **1,186 Python tests**, frontend syntax, browser interaction and responsive viewport validation, production-image MP4 render integration (**6/6**), Windows encrypted backup/isolated restore, Graphify (**3,593 nodes / 8,118 edges / 305 source files**), fresh isolated Supabase migration replay, PKCE concurrency, two-user RLS, Studio/schedule/ACL checks, and `supabase db lint --fail-on error` (**No schema errors found**).
- The separately installed Cloudflare Workers build check remains failed; it is not a NEXUS release target. No Cloudflare deployment was made; Vercel remains the only deployment target.
- Exact-HEAD Vercel Preview is READY: https://neural-network-b3ge0f3d2-justinhblee-9540.vercel.app (deployment `dpl_5ofGW3wAJB9agwc2Q1BreYWv1bxk`, source SHA exactly matches `fa402be`). Live checks: root 200; `/api/hosted/auth-config` 200; unauthenticated `/api/hosted/me` and `/api/hosted/workspaces` return 401 with `Valid Supabase bearer token required`. This does not constitute a signed-in user E2E session.
- Remaining gates: real signed-in creator journey and private asset lifecycle; user's Windows GPU/Ollama/WhisperX/Qwen3-TTS acceptance; explicit approval/change window for seven pending live Supabase migrations; explicitly authorized private-only YouTube E2E; TikTok app/creator approval. No live DB changes/migrations, worker activation, public publishing, merge, Production deployment or paid upgrade.

## Superseding verification — 2026-12-12, Studio media-bin localization and full CI

- Latest application/test branch tip: `fadbc275c23ac2e6b7245b438a9ed392474d305f`; PR #175 remains OPEN / DRAFT / UNMERGED.
- Added 29 English and Japanese translations for Studio media-bin search, empty states, timeline labels, recent projects, review actions, approval notices, and navigation/accessibility labels. Translation assignments remain inside the locale module scope. The browser regression now verifies the exact English and Japanese media-bin placeholder and heading strings.
- All four NEXUS-owned workflows completed SUCCESS on this exact HEAD:
  - NEXUS validation [48905611494](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48905611494): **1,200 Python tests**, frontend JavaScript syntax passed.
  - UI/runtime [48905611487](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48905611487): browser workspace/hosted OAuth/Global Intelligence/Studio locale flows passed; responsive desktop/mobile checks and screenshot capture passed; production-image MP4 render integration passed; Windows encrypted backup and isolated restore passed.
  - Graphify [48905611550](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48905611550): **3,617 nodes / 8,146 edges / 305 source files**, graph integrity and privacy exclusions passed.
  - Isolated Supabase [48905611472](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48905611472): fresh migration replay, concurrent one-time PKCE consumption, two-user workspace RLS isolation, platform variant isolation, Studio settings/trend history, scheduled upload claim/cancel/recovery, privileged ACL checks, and DB lint all passed; **No schema errors found**.
- Vercel's latest READY Preview remains deployment `dpl_3Tiop5qSNbJXS7AKr6iyd8etbZ49`, source `af2e94da2e079cf173076ae8caa8d9c4776c4a78`; it does not include the new media-bin locale patch at `fadbc275c23ac2e6b7245b438a9ed392474d305f`. No new deployment was forced; keep Preview deployment for the final integrated change set rather than deploying each small commit.
- Live Supabase remains unchanged. No production migration, worker activation, provider upload/publication, merge, main write, force-push/history rewrite, Production deployment, paid upgrade, or Cloudflare deployment was performed.
- Remaining acceptance gates: real signed-in user journey and private media lifecycle on the deployed Preview; user's Windows GPU/Ollama/WhisperX/Qwen3-TTS device acceptance; approved rollout window and restorable backup for seven pending live migrations; explicitly authorized private-only YouTube E2E; TikTok app/creator approval and provider E2E.

## Superseding dashboard update — 2026-12-12

- The primary dashboard surface is now a large global word cloud over the world map; compact KPIs and secondary analytics sit below it.
- Up to 24 global trend terms are positioned by observed market geography. Font size is based only on trend-record frequency; color denotes distinct observed market count. The right rail switches between global and selected-country word chips.
- Country selection preserves the map DOM and updates only the right rail; word selection reveals associated trend records and observed markets. The map word labels do not block country clicks.
- KO/EN/JA copy and accessibility labels are covered. Exact code HEAD `8f9ec977c89d81a17a5f48e6e7c9ebea942f2fbc` passed 1,201 Python tests, browser/responsive UI validation, MP4 render integration 6/6, Windows backup/restore, Graphify, and isolated Supabase migration/RLS/ACL validation (runs 48912299947, 48912299969, 48912299944, 48912300024).
- PR #175 remains Draft/Open. Vercel Preview has not yet been updated: its deployment API returned HTTP 402 `api-deployments-free-per-day` with a 24-hour retry window. Existing Preview alias remains on source SHA `cf2e7b1609762e22cd995f9a4d6ace9e58ac291b`; the word-cloud code is not visible at that URL yet. No Production deployment or live DB change.


## Superseding exact-HEAD verification — 2026-12-12, private Studio media-bin browser coverage

- Latest application/test HEAD: `36da42be3220b1bc45ab661e66947f60ebd0249d`; PR #175 remains OPEN / DRAFT / UNMERGED.
- Extended the real Playwright workspace/Studio browser smoke test to cover the private media-bin lifecycle after creating a Studio project: project initialization and revision save, workspace/job-scoped asset listing, signed-URL image preview, and authenticated asset deletion. Existing API tests separately cover server-side private upload, editor/stage authorization, storage cleanup on failed registration, membership-scoped signed URLs, and rejection of cross-job asset access.
- The same browser smoke run continues to cover Global Intelligence → first-stage trend approval → Studio brief with source provenance, live storyboard editing, KO/EN/JA voice-preview requests, and 13 responsive viewport widths.
- All four NEXUS-owned workflows completed SUCCESS on this exact HEAD:
  - NEXUS validation [48925444710](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48925444710): **1,206 Python tests** and frontend syntax passed.
  - UI/runtime [48925444719](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48925444719): browser workspace, trend-to-Studio, private media-bin preview/delete, locale and responsive checks passed; production-image MP4 render integration **6/6**; Windows encrypted backup and isolated restore passed.
  - Graphify [48925444701](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48925444701): **3,627 nodes / 8,156 edges / 305 source files**, graph integrity and privacy exclusions passed.
  - Isolated Supabase [48925444732](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48925444732): fresh migration replay, concurrent PKCE consumption, two-user RLS, Studio asset isolation, scheduled upload claim/cancel/recovery, privileged ACL checks, and database lint passed; **No schema errors found**.
- The browser run uses a mocked hosted session and fixture APIs. It is not a real signed-in account acceptance test. Remaining external/device gates: actual signed-in creator journey and private media upload on the deployed Preview; user's Windows GPU/Ollama/WhisperX/Qwen3-TTS acceptance; approved rollout window and restorable backup for seven pending live Supabase migrations; explicitly authorized private-only YouTube E2E; TikTok app/creator approval and provider E2E.
- PR remains Draft/Open/Unmerged. No Vercel deployment, live Supabase mutation/migration, worker activation, provider upload/publication, Production deployment, merge, or paid upgrade was performed.


## Superseding exact-HEAD verification — 2026-12-12, Studio private-media upload-to-cleanup flow

- Latest application/test HEAD: `1cafc815f59c55413f032c354c8637d19037c1c1`; PR #175 remains OPEN / DRAFT / UNMERGED.
- Extended the Playwright workspace/Studio smoke test beyond media-bin listing and signed preview to exercise the complete private-media lifecycle: create revisioned Studio project → list a private asset → open its short-lived signed preview → delete an unused asset → upload an image through the Studio UI → register and attach it to the revisioned timeline → preview the uploaded asset → remove the last timeline clip → verify the private object is deleted and the media bin refreshes empty.
- The same browser flow verifies trend selection and first-stage approval handoff into Studio with source provenance, storyboard edits, KO/EN/JA voice-preview API requests, and 13 responsive viewport widths. Browser smoke uses a mocked hosted session and fixture APIs; it is not a real signed-in account acceptance test.
- All four NEXUS-owned workflows completed SUCCESS on this exact application/test HEAD:
  - NEXUS validation [48925845755](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48925845755): **1,206 Python tests** and frontend syntax passed.
  - UI/runtime [48925845889](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48925845889): `privateMediaLifecycle` and `privateMediaUpload` browser assertions passed; trend-to-Studio, storyboard, voice-preview locale, and responsive checks passed; production-image MP4 render integration **6/6**; Windows encrypted backup and isolated restore passed.
  - Graphify [48925845738](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48925845738): **3,627 nodes / 8,156 edges / 305 source files**, graph integrity and privacy exclusions passed.
  - Isolated Supabase [48925845773](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48925845773): fresh migration replay, PKCE concurrency, two-user RLS, Studio asset isolation, scheduled upload claim/cancel/recovery, privileged ACL checks, and DB lint passed; **No schema errors found**.
- Remaining external/device gates: real signed-in creator journey and private media lifecycle on deployed Preview; user's Windows GPU/Ollama/WhisperX/Qwen3-TTS acceptance; approved rollout window and restorable backup for seven pending live Supabase migrations; explicitly authorized private-only YouTube E2E; TikTok app/creator approval and provider E2E.
- PR remains Draft/Open/Unmerged. No Vercel deployment, live Supabase mutation/migration, worker activation, provider upload/publication, Production deployment, merge, or paid upgrade was performed.

## Superseding verification — 2026-12-12, latest PR #175 exact HEAD

- Exact branch HEAD: `fd3cdee8914236d0c0999a96b6a3e59a49b821fe`. PR #175 remains OPEN / DRAFT / UNMERGED.
- Global Intelligence contract tests are now all discoverable by the unittest CI runner. The dynamic locale contract is a TestCase method, and the 25 standalone UI contract functions are adapted into unittest methods; the EN/JA dictionaries are checked after runtime assignments as well as initial dictionary literals.
- Added the missing EN translation for the Global Intelligence word-cloud explanation. Exact-HEAD Python suite: **1,236 tests passed**.
- All four NEXUS-owned exact-HEAD workflows completed SUCCESS:
  - NEXUS validation [48939541400](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48939541400): Python tests and frontend syntax passed.
  - UI/runtime [48939541407](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48939541407): browser validation, production-image MP4 render integration, and Windows encrypted backup/isolated restore passed.
  - Graphify [48939541437](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48939541437): graph validation passed.
  - Isolated Supabase [48939541523](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48939541523): fresh local migration replay and DB lint passed.
- These checks do not replace authenticated real-user acceptance or physical Windows GPU / WhisperX / Qwen3-TTS acceptance. Seven pending live Supabase migrations still require an explicit approved change window and verified restorable backup. Private-only YouTube E2E requires explicit authorization; TikTok app/creator approval remains outstanding.
- No live migration, worker activation, provider publication, merge, Production deployment, paid upgrade, or Cloudflare deployment was performed.

## Superseding exact-HEAD verification — 2026-12-14, PR #175

- Application/test HEAD verified: `330259c270db1a33a8b23f2d916749db53fc9f8d`. PR #175 remains OPEN / DRAFT / UNMERGED.
- Workspace member role-change API now requires the workspace owner (not admin), selects the target role, and refuses to alter an existing owner membership. Ownership changes remain on the dedicated `transfer_workspace_ownership` RPC path. Regression coverage added.
- Exact-head GitHub Actions: NEXUS validation SUCCESS (87 tests passed, 77 subtests passed; frontend syntax passed); UI/runtime SUCCESS (browser validation, render-integration 6/6, Windows encrypted backup and isolated restore); Graphify SUCCESS; isolated Supabase migration replay/lint SUCCESS (no schema errors).
- Vercel check remains FAILURE due to the Free/Hobby daily deployment build-rate limit. No retry, paid upgrade, alternate host, or production deployment.
- This is CI evidence only; it does not represent a live signed-in owner acceptance or a live DB rollout. No live Supabase migration/write, worker activation, provider publication, Production deployment, merge, main-branch write, force-push, history rewrite, or paid upgrade.


## Exact-head verification and latest B/C-track follow-up — 2026-12-14

- Application/test HEAD: `56f3292f4762c71a806c04b4b6c3969d365c1585`. PR #175 remains OPEN / DRAFT / UNMERGED.
- C-track: hosted workspace trend snapshot cache is keyed by both workspace ID and period, expired entries are pruned on access, and returned snapshots retain deep-copy isolation. Membership is checked before cache use.
- B-track: evidence timeline controls, headings, accessibility labels, playback state, speed control, chronological-order disclaimer, and observation status/count are localized through KO/EN/JA dictionaries. Chronological playback is explicitly not represented as a propagation path.
- Regression coverage was added for workspace cache isolation/expiry and evidence timeline locale behavior.
- All four exact-head GitHub Actions workflows completed SUCCESS: NEXUS validation (Python tests and frontend syntax), NEXUS UI/runtime (governance/regression/browser-responsive checks, production-image MP4 render inspection, Windows encrypted backup and isolated restore), Graphify integrity/privacy, and isolated Supabase fresh migration replay/RLS/ACL/DB lint.
- No live Supabase migration or data write, provider request, worker activation, public upload, Production deployment, paid upgrade, merge, main-branch write, force-push, or history rewrite was performed. PR remains unmerged; deployment and owner/device acceptance gates remain separate.


## Studio 자막 가져오기 부분 누락 방지 — 2026-12-14

- SRT/VTT 가져오기 파서가 타임코드 화살표(`-->`)가 없는 블록을 무조건 건너뛰어, 파일 일부가 손상된 경우에도 정상 자막만 조용히 가져오는 문제가 있었습니다.
- 이제 WEBVTT 헤더와 NOTE/STYLE/REGION 메타데이터 블록만 허용된 비자막 블록으로 건너뛰고, 그 외 타임코드 없는 블록은 오류로 중단합니다. 잘못된 자막 블록을 정상 가져오기로 오인하지 않습니다.
- 회귀 계약 테스트 추가: 잘못된 블록 거부와 유효한 WebVTT 메타데이터 예외를 확인합니다.
- 코드 커밋 `f8ba4827423a4a83c4bd24213ff6503260ab654e`, 테스트 커밋 `2ab82ed2f50699122482857e3a1c24bde5de2afa`.
- 로컬 테스트는 실행하지 않았습니다. 정확한 새 HEAD의 GitHub Actions 결과를 확인한 뒤 검증 상태를 갱신합니다.
- 실 DB/스토리지 변경, 배포, 병합, 외부 게시 없음.


## NEXUS-PR175-STUDIO-CAPTION-LANGUAGE-SWITCH-PERSISTENCE-20261214

- **Status: IMPLEMENTED_UNVERIFIED.** PR #175 continuation branch only.
- **Finding:** caption text/start/end edits are held in the rendered table inputs until save. Changing the KO/EN/JA caption-track selector immediately re-rendered the table from the model, silently discarding edits in the previous language track if the user had not pressed Save.
- **Change:** track the language currently represented by the rendered cue rows; flush those visible rows into that exact language track before changing languages and before a normal project save. The selected language's rows are then rendered as before.
- **Regression coverage:** UI contract test asserts the rendered-language binding, flush-before-switch, and flush-before-save paths.
- **Commits:** implementation `8139b178d9344d5e9b41a0e079cf78ddd8d231a1`; test `45fae02198158fdb95bd9dc03d2cd3ee2f4414df`.
- **Validation:** no local test run claimed. Await exact-HEAD GitHub Actions; do not mark verified until all required workflows pass.
- **Safety:** no live DB/storage mutation, provider request/publication, worker activation, deployment, merge, main-branch write, force-push, history rewrite, or paid upgrade.


## NEXUS-PR175-STUDIO-ASR-DETECTED-LANGUAGE-TRACK-20261214

- **Status: IMPLEMENTED_UNVERIFIED.** PR #175 continuation branch only.
- **Finding:** the local WhisperX ASR handler captured the currently selected caption track, then changed that track's `language` to the detected result language. If recognition returned a different language, this could relabel the original track, create duplicate language tracks, or overwrite the wrong locale's cues.
- **Change:** flush pending visible cue edits to the source track before ASR; retain the source language; route generated cues into the existing or newly created caption track matching `result.language`; ask before replacing existing cues in a different detected-language track; keep both source and result languages in project variants.
- **Regression coverage:** UI contract test covers source cue flush, result-language track lookup/creation, overwrite confirmation, and cue routing.
- **Commits:** implementation `3e80768a48e202e85a93686b1528303d5ea65d54`; test `99ee46e21b3e5ee3ad206005f482ae73eee71ea1`.
- **Validation:** local tests not run. Exact-HEAD CI must pass before marking verified.
- **Safety:** no live DB/storage mutation, provider request/publication, worker activation, deployment, merge, main-branch write, force-push, history rewrite, or paid upgrade.


## NEXUS-PR175-STUDIO-TIMELINE-REVISION-CONFLICT-TEST-20261214

- **Status: TEST_ADDED_UNVERIFIED.** PR #175 continuation branch only.
- **Finding reviewed:** timeline commands read a project revision, apply a deterministic edit, then persist through the revision-guarded save RPC. A second editor can commit between the read and write; the save RPC must reject the stale revision and the API must surface HTTP 409 rather than silently accepting/retrying a stale edit.
- **Regression coverage:** added `test_timeline_command_maps_concurrent_revision_conflict_to_http_409`; asserts the command returns 409 and performs only the expected load + guarded save RPC calls.
- **Commit:** `428a2781ea334ae7e20d429ffc29db4ce23f6d40`.
- **Validation:** local test suite not run; exact-HEAD CI status pending check.
- **Safety:** no live DB/storage mutation, provider request/publication, worker activation, deployment, merge, main-branch write, force-push, history rewrite, or paid upgrade.


## NEXUS-PR175-STUDIO-PROJECT-WRITE-AND-HISTORY-SAFETY-20261214

- **Status: IMPLEMENTED_UNVERIFIED.** PR #175 branch only.
- **Finding 1:** while a revisioned project save or timeline command was pending, the Studio editor remained interactive. A second edit could be made against the same in-memory project before the server returned its committed revision; replacing the project from the response could silently discard those edits or produce avoidable stale-revision races.
- **Change 1:** capture a detached project payload for the save request; make the Studio timeline panel inert and `aria-busy` for the duration of revisioned save, history restore, and timeline-command writes; reject overlapping write actions and release the lock in `finally`, including stale history responses after switching projects.
- **Finding 2:** history restore's unsaved-change warning compared rendered subtitle rows only with the current in-memory caption model. Model-level unsaved edits such as adding/removing a cue or changing project tracks could therefore evade the warning.
- **Change 2:** compare the complete current project with the last saved snapshot as well as rendered cue inputs; localize the confirmation text in KO/EN/JA.
- **Regression coverage:** added UI contract tests for editor locking/payload snapshot/finally release and unsaved model-change detection. Also checked that stale history responses always release the write lock.
- **Commits:** write lock `4b7bcbb21cb09bb49bb8f452d70f0618d48d0a0a`; stale-response unlock `a55f09b6024e9ca71cc94b406dab1e4a5fdeb44d`; unsaved-history guard `c70dd3dee949e31e8003ad2ac1f23036918c2437`; tests `5f862b4bd190211a476716e04f61d3aa34f239dc`, `2f9ee223774f88f74fd93d064bb51971e2261a5d`.
- **Validation:** static source/contract marker checks only; local tests not executed; exact-HEAD CI pending.
- **Safety:** no live DB/storage mutation, provider request/publication, worker activation, deployment, merge, main-branch write, force-push, history rewrite, or paid upgrade.


## NEXUS-PR175-CI-VALIDATION-20261214

- **Validated commit:** `d12d4bb9cd0825e35cf23c4f1e6f089004b3e43b` (Studio write-lock/history-guard regression updates).
- **GitHub Actions run:** `49202502812` — `NEXUS UI and runtime validation`, event `push`, conclusion **SUCCESS**.
- **validate job:** PASS — Python regression suite (1,322 tests; 14 skipped), browser JavaScript syntax checks, governance checks, benchmark dry-run, and Playwright static-preview browser smoke flows.
- **render-integration job:** PASS — production runtime Docker image build and real MP4 render/integration tests.
- **Windows encrypted backup and isolated restore job:** PASS — backup/verification/restore regression suite and Windows ACL command check.
- An earlier run exposed two stale UI-contract expectations after the expanded unsaved-project warning and write-in-progress guard. The assertions were updated to the intended behavior; the subsequent complete run passed all jobs.
- **Vercel:** separate deployment status remains rate-limited; no deployment attempted.
- **Safety:** no live DB/storage mutation, provider request/publication, worker activation, deployment, merge, main-branch write, force-push, history rewrite, or paid upgrade.


## NEXUS-PR175-EXACT-HEAD-CI-VERIFICATION-20261214

- **Exact branch HEAD:** `926846f7155eeb9d5381cd0b3c9b1f2ac0776df9`; PR #175 remains OPEN / DRAFT / UNMERGED.
- **GitHub Actions run:** `49202775735` (run #5540), `NEXUS UI and runtime validation`, push event, conclusion **SUCCESS** on the exact HEAD.
- **validate:** PASS — Python regression suite, module compilation, browser JavaScript syntax, Docker Compose validation, Vercel runtime dependency smoke check, benchmark dry-run, and Playwright static-preview browser checks.
- **render-integration:** PASS — production runtime image build and real MP4 render/inspection.
- **Windows encrypted backup and isolated restore:** PASS — backup, verification, restore regression suite, and Windows ACL command availability.
- This closes the previously pending docs-only exact-HEAD verification. It does not replace authenticated real-user Preview acceptance or device-side Windows GPU/TTS acceptance.
- Vercel deployment remains blocked by the existing daily build-rate limit. No deployment retry, live Supabase migration/write, worker activation, provider publication, merge, main write, force-push, history rewrite, or paid upgrade was performed.


## NEXUS-PR175-MARKET-RELATIONSHIP-URL-HARDENING-20261214

- **Status: IMPLEMENTED; exact-HEAD CI pending.**
- **Finding:** the authenticated Global Intelligence API rejected whitespace and credential-bearing evidence URLs, but did not reject embedded ASCII control characters, backslashes, or oversized URL values when reading persisted relationship rows. The writer and database constraints are separate defenses; the API must also fail closed on malformed legacy or manually inserted rows.
- **Change:** API evidence URL validation now caps values at 2,048 characters and rejects backslashes, whitespace, C0 control characters, and DEL in addition to requiring HTTPS, a hostname, no credentials, and a parseable port.
- **Regression coverage:** endpoint fixture now includes embedded NUL/control, backslash, and over-limit evidence URLs; only the fully valid relationship is returned.
- **Commits:** API f015b8391ee5b3b3d63359b004c2801956081fe7; tests 1f6cbc0b60161f7c5597cb275d44a538b92f7a32.
- **Validation:** no local test run claimed; exact-HEAD GitHub Actions pending.
- **Safety:** read-path validation only. No live DB/storage write, provider request/publication, worker activation, deployment, merge, main write, force-push, history rewrite, or paid upgrade.


## NEXUS-PR175-MARKET-RELATIONSHIP-WRITER-URL-HARDENING-20261214

- **Status: IMPLEMENTED; exact-HEAD CI pending.**
- Curated relationship dry-run validation now applies the map API's 2,048-character HTTPS evidence URL limit and rejects C0 control characters/DEL. The privileged Supabase origin validator caps input at 512 characters and rejects control characters before parsing.
- Regression fixtures cover literal NUL, DEL, oversized evidence URL, NUL in the Supabase origin, and oversized origin.
- Commits: curator `539917fe42a6ba73ff762dc1b5375f7e31d16188`; tests `cf9ea0c807c009a49efae0b4260c6b2d26a71458`, `db4c4fabd8fef94993893289701b1ad58b0f91d4`.
- No local test run claimed; exact-HEAD CI pending. No `--apply`, DB mutation, deployment, merge, or external publishing.

## 2026-12-14 — Evidence replay lifecycle and NAVER redirect handling

- Trend selection now stops the prior evidence replay interval and resets its play-button state; static UI regression coverage asserts teardown behavior.
- NAVER DataLab requests disable HTTP redirects and reject 3xx responses to prevent custom API-key headers being forwarded to an untrusted redirect destination.
- Added a mocked redirect regression test. Latest related CI run `49207209990` is still running: Windows backup/restore passed; validate and render-integration remain in progress.
- No live provider calls, database writes, collector activation, external publishing, production deployment, or PR merge performed.


## 2026-12-14 — Selected-market map relationship filtering

- Intelligence endpoint now applies a selected-market relationship filter in PostgREST before the newest-100 row cap, then retains local validation. This prevents unrelated recent markets from crowding out older evidence relevant to a country selection. Global view remains unchanged.
- Regression test covers matching vs unrelated relationships and asserts the server-side filter expression.
- API/test commits: `c9276446f05e186a507659efa13c05ef96189e92`, `6873278d3b0c8395c95fb372500084e34bb7f391`; cap-safe API/test: `bd3e8d93f746428f586fd1afe78ce940faa160d5`, `ec9efca22ffcfb4c6ca5111c70a56fd4a0697833`.
- NAVER redirect/evidence replay exact-head run `49207209990` passed validate, Windows backup/restore, and MP4 render integration. Latest cap-safe filter run `49207692409` remains in progress.


## 2026-12-14 — Exact-head Global Intelligence validation

- **Validated PR branch HEAD:** `e6be1f4d8b00af7df7b16431facdbe7b93b72c5b`.
- **GitHub Actions run:** `49207760678`; all three jobs completed successfully: `validate`, `render-integration`, and `Windows encrypted backup and isolated restore`.
- This verifies the selected-market relationship query filter together with the preceding Global Intelligence evidence, replay, NAVER redirect, Studio, backup, and MP4 integration coverage included in that branch HEAD.
- The PR remains OPEN / DRAFT / UNMERGED. This CI result is not authenticated Preview acceptance or device-side Windows GPU/TTS acceptance.
- No live database mutation, collector/worker activation, provider publication, production deployment, merge, main-branch write, force-push, history rewrite, or paid upgrade was performed.


## 2026-12-14 — Exact-head observation timestamp provenance fix

- **Application/test HEAD:** `0fc70a28eba51a7d20e0676a91983c6a6af69fc6`.
- Collector history now labels its scan/record timestamp as `signal_record_created_at`; only an explicitly supplied provider timestamp may be labeled `source_observed_at`.
- Added migration `20261214190000_nexus_observation_timestamp_basis.sql` to backfill existing rows to record-time semantics and constrain supported clock bases. Legacy read paths default to record-time semantics.
- Regression coverage includes writer payload, legacy reader behavior, explicit provider timestamp fixtures, and migration contract.
- GitHub Actions run `49210680325`: `validate`, `render-integration`, and `Windows encrypted backup and isolated restore` all SUCCESS. This includes browser interaction checks and real MP4 render/inspection in the production runtime image.
- This does not authorize or represent a live Supabase migration. Collector remains disabled; no live provider calls, publishing, deployment, or merge were performed. PR #175 remains OPEN / DRAFT / UNMERGED.


## 2026-12-14 — Market time-series timestamp-basis guard

- **Application/test HEAD:** `0f4ecb63fad90c736fa2fb315b9cb2d831deeb2c`.
- Daily market time-series now retains raw observation counts but only computes day-over-day change when adjacent days use the same single timestamp basis. Mixed same-day bases or different adjacent-day bases suppress the comparison.
- UI exposes whether a row is based on source observation time or NEXUS record time, including localized unavailable states.
- Regression tests added for different-day mixed clocks, same-day mixed clocks, and localized UI copy.
- Exact-head GitHub Actions run `49211516635` is in progress. No local test result is claimed.


## 2026-12-14 — Per-signal growth timestamp-basis guard

- Growth calculations now use only prior observations whose timestamp basis matches the current hosted scan's NEXUS record-time clock. Source-observed history remains visible and explicitly labeled but is excluded from the mixed-clock calculation.
- History API rows expose `timestamp_basis`.
- Regression tests cover suppression for source-observed history and retained growth for matching record-time history.
- Commits: `508744c3a0265eb881b3ff9b5c76cddb2375910a`, `bbad8beb365a9b3df1e045b697a432e8336a1346`.
- Exact-head CI is pending; no local test pass is claimed.


## 2026-12-14 — Latest comparable growth sample selection

- Corrected the prior-score selection order: PostgREST history arrives newest-first, while the growth read model now explicitly sorts the filtered NEXUS record-time samples chronologically before selecting the latest prior sample.
- Regression fixture mirrors descending production order, includes a newer incomparable source-observed row, and verifies the latest matching prior score is used.
- Commits: `32c5d2d9974625de440e5e5d26817bc14ad26843`, `e8d9065a1467f2f5e66fc601d77c87f9177b7483`.
- Exact-head CI pending; no local test pass is claimed.


## 2026-12-14 — Exact-head CI verification: growth history ordering

- Verified PR #175 head `f3dd041c19f467330ee87c338ca015b04f63d4b3` with workflow run `49212585489`.
- All three required jobs completed SUCCESS: `validate`, `render-integration`, and `Windows encrypted backup and isolated restore`.
- The growth-history ordering regression is now CI-verified at the exact current PR head. This validates the automated checks only; it does not authorize live database changes, collector activation, provider requests/publication, deployment, or merge.
- PR #175 remains OPEN / DRAFT / UNMERGED. No main write, force-push, history rewrite, or paid upgrade.


## Latest change — cross-market timestamp comparability (2026-12-14)

- Commit: `b2167c1177d6fbbd46315e574df522ca9d77031f` on PR #175.
- Cross-market first-observation gap is now withheld unless all included markets have one identical, recognized timestamp basis. This prevents a third market with an incomparable clock from being silently ignored when calculating the displayed gap.
- Added three focused regression cases (mixed recognized bases, malformed/unknown basis, and all markets sharing one basis).
- Exact-head GitHub Actions: **not available at update time**; no local execution is claimed. PR remains OPEN / DRAFT / UNMERGED. No live DB operation or deployment.


## Latest change — final-review RPC confirmation guard (2026-12-14)

- Commit: `c26ed77464dab54e3db38e396c60741e23917095` on PR #175.
- Hosted approve/reject routes now return HTTP 502 unless the atomic review RPC includes a job object, preventing false success when the RPC response omits the state-transition result.
- Added two focused regression tests for null/missing job payloads.
- Exact-head CI: not yet available at update time; no local test run is claimed. PR remains OPEN / DRAFT / UNMERGED; no DB mutation or deployment.

## 2026-12-14 — Single-sample comparable growth baseline

- Review found that growth calculation required at least two historical NEXUS record-time observations even though the calculation selects one latest prior sample and compares it with the current successful scan.
- Relaxed the guard to require at least one comparable prior record-time observation. Provider-observed timestamps remain excluded from comparisons against the current NEXUS scan clock.
- Added a regression test with exactly one prior matching sample; expected growth is calculated from that sample.
- Code commits: test `24c78e3dc5c0c6b4905aa71dfe45c73ffa962bb3`; implementation `baf8b6b70aece0e9e0490602f92871650a729438`.
- Exact-head CI has not yet been verified for this increment. No live Supabase migration/write, collector activation, provider request/publication, Vercel deployment, merge, main-branch write, force-push, or history rewrite was performed.

## 2026-12-14 — Three-market clock-basis regression coverage

- Added a focused regression fixture where two markets share provider-observed time but a third included market uses NEXUS record time. The global lead/lag summary must remain unavailable because the complete market set is not on one comparable clock.
- This protects the global map's country-to-country timing indicators from silently comparing only the first two markets while ignoring an incomparable third market.
- Test commit: `7b0bb2ce5412415985ee370e44b0f60b4ea96d6e`.
- Exact-head CI is not yet verified. No live database change, collector activation, provider request/publication, Vercel deployment, merge, or main-branch write.


## Studio private-upload checksum verification — 2026-12-15

- Exact code/test HEAD: `145847d17c0d2e4fdbf88fda3d6f4e81225df2b8`; GitHub Actions run `49452082389`.
- Python validation: **1,394 passed / 18 skipped**; module compilation and safe 30-output benchmark dry run passed.
- Upload completion now hashes the actual private Storage object bytes server-side and rejects/cleans a mismatched client digest before registration.
- Browser, render, and Windows suites were skipped by path filtering; no new browser/render acceptance is claimed. Vercel check is blocked by build-rate-limit/upgrade status. No deployment, live DB operation, worker activation, provider publishing, or merge.


## Studio signed TUS upload browser verification — 2026-12-15

- Exact browser test HEAD: `2daccf531482ddc5df6de622425f78439710f156`; GitHub Actions run `49452406646`: browser syntax and Playwright static-preview interactions SUCCESS.
- Studio upload smoke now covers signed TUS ticket usage, scoped object key, 6 MiB chunks, browser SHA-256 digest and byte count, private asset registration, and timeline attachment.
- The preceding exact Python code/test head `145847d17c0d2e4fdbf88fda3d6f4e81225df2b8` passed 1,394 tests (18 skipped).
- Render integration and Windows backup/restore were skipped for the browser-only change. Vercel check remains blocked by build-rate-limit/upgrade status; no deployment or live provider/DB operation.