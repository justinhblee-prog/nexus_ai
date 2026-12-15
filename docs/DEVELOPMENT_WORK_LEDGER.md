## Map-first dashboard cleanup — 2026-12-15

- PR #175 keeps the live Global Intelligence map as the dashboard's single primary surface. Retired duplicate hero, market summary, coverage, KPI, and legacy dashboard cards are hidden; the workspace selector and refresh/sample controls remain above the map.
- Added a UI contract regression preventing the old dashboard clutter from returning.
- Exact application/test head: `5bcafc1cfa081824fd46164143be7f5b9ee6e4e3`.
- Exact-head NEXUS validation and NEXUS UI/runtime workflows: SUCCESS. The change-scope filter skipped production MP4 render and Windows encrypted backup/restore because this was an HTML/CSS presentation-only change. No Graphify or isolated Supabase workflow was triggered for this head.
- Related map-country selection behavior remains verified on PR #178 exact head `ecad1092e4499b6c67752150dcdd2a7790d1dfc6`: NEXUS validation, UI/runtime, Graphify, and isolated Supabase workflows all SUCCESS.
- PR #175 remains OPEN / DRAFT / UNMERGED. No merge, live database change, worker activation, provider request/publication, production deployment, paid upgrade, or alternate hosting target.

---

## NEXUS-BROWSER-SMOKE-PREVIEW-READINESS-GUARD-20261214

- **Status: IMPLEMENTED — exact-head CI pending.**
- The browser workflow now probes the static preview server before launching Playwright. It retries for up to 30 seconds and emits the server log if readiness fails.
- This addresses a harness race observed as Chromium `ERR_CONNECTION_REFUSED`, not an application UI defect.
- The Studio browser smoke also includes deterministic shared-asset clip IDs and asserts that the media object remains until the final timeline reference is deleted.
- No production data, storage, deployment, or provider action.

---

## Hosted trend worker persistent-volume path validation — 2026-12-14

- Fixed storage preflight to accept a database directory nested beneath a mounted persistent-volume root, rather than requiring the database's immediate parent directory itself to be a mount point.
- The container root filesystem alone is still rejected; symlink-resolved ancestor paths are checked.
- Added regression tests for nested mounted directories and root-only mount rejection.
- Exact-head CI pending; no local test execution is claimed. Worker remains opt-in and was not started.
- No database writes, provider requests, deployment, or merge.

---

## NEXUS-STUDIO-SHARED-ASSET-REFERENCE-CLEANUP-SMOKE-20261214

- **Status: IMPLEMENTED — exact-head CI pending.**
- Hosted Studio browser smoke now seeds two timeline clips that reference one uploaded private asset.
- Deleting the first reference must leave the asset in the media bin and must not call the private-asset DELETE endpoint.
- Deleting the final reference must call DELETE, remove the asset from the bin, and persist the next project revision.
- This exercises shared-asset lifecycle safety through the actual workspace UI and mocked hosted API.
- No production storage/database mutation or deployment.

---

## NEXUS-INTELLIGENCE-NULL-STALE-FLAG-FALLBACK-20261214

- **Status: IMPLEMENTED — exact-head CI running.**
- JSON `stale: null` is not an explicit fresh signal. Normalization now falls back to the source status, preventing failed/timeout/unknown/partial rows from appearing fresh when a provider serializes an absent flag as null.
- Explicit `false` remains authoritative; explicit `true` remains stale.
- Added focused regression coverage for all non-success statuses with a null stale field.
- No provider request, collector activation, data write, or deployment.

---

## NEXUS-INTELLIGENCE-SOURCE-STATUS-STALE-DEFAULT-20261214

- **Status: IMPLEMENTED — focused Python CI pending.**
- Normalized trend rows now derive a conservative stale default from a non-success source status when the provider omits the explicit stale flag. An explicit provider stale boolean/value continues to take precedence.
- Added regression coverage for failed, timeout, unknown, partial, and explicit override cases.
- This prevents failed/partial provider observations from being displayed as fresh merely because a stale field was omitted.
- No provider request, collector activation, data write, or deployment.

---

## NEXUS-STUDIO-CLIP-CLEANUP-SMOKE-RESPONSE-RACE-FIX-20261214

- **Status: IMPLEMENTED — focused browser CI rerun pending.**
- The smoke test now subscribes to both the timeline command POST and follow-up private-asset DELETE before clicking the clip delete button. This prevents missing the cleanup response if it is emitted immediately after the command response.
- The selector remains scoped to the uploaded asset row; command rejection and cleanup failure remain separately observable.
- No production data or storage was touched.

---

## NEXUS-STUDIO-CLIP-CLEANUP-SMOKE-ORDER-FIX-20261214

- **Status: IMPLEMENTED — focused browser CI rerun pending.**
- The prior browser run reached the uploaded-clip delete click but timed out waiting for the subsequent private-asset DELETE. The smoke now explicitly waits for the timeline command POST to complete before subscribing to the follow-up asset cleanup response, removing a response-listener race from the test.
- The asset-specific row selector remains scoped to the newly uploaded asset.
- If the cleanup request still does not occur, the next failure will distinguish a rejected/missing timeline command from a cleanup behavior defect.
- No production data or storage was touched.

---

## NEXUS-STUDIO-UPLOADED-ASSET-SMOKE-SELECTOR-FIX-20261214

- **Status: IMPLEMENTED — focused browser CI rerun pending.**
- The workspace Studio browser smoke failed at the private-asset cleanup assertion because the test selected the first clip-delete button, which could belong to the pre-existing asset rather than the newly uploaded asset.
- The test now scopes the delete action to the row displaying the uploaded asset ID prefix, so the response assertion observes deletion of the intended private object.
- This is a test-targeting correction; no application deletion semantics were weakened.
- No live storage/database mutation, provider action, worker activation, or deployment.

---

## NEXUS-STUDIO-TIMELINE-STATUS-I18N-FIX-20261214

- **Status: IMPLEMENTED — focused regression CI pending.** PR #175, branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- The timeline command success/error status included dynamic revision/error text, so the complete Korean literal could not match the existing KO/EN/JA dictionary keys at runtime.
- The status now translates the stable message prefix through `tr()` and appends the revision or error detail separately. Added a UI contract regression asserting both code paths and EN/JA dictionary entries.
- No database, migration, worker, provider, or deployment operation.

---

## NEXUS-DELEGATED-APPROVAL-CONTEXT-INITIALIZATION-CI-FIX-20261214

- **Status: IMPLEMENTED — GitHub regression CI SUCCESS at code head `a6fc76e4412f8aad4c01f4364d9c9b75c4f56052`.**
- The prior CI run `49281677898` found an `UnboundLocalError`: the default initialization of `delegated_scope_context_available` had accidentally been swallowed by a comment containing literal escaped newline characters.
- Restored actual source newlines so the flag is initialized for every approval mode, and only becomes true after the membership-checked delegated-context RPC succeeds.
- Follow-up CI run `49283003088`: change-scope SUCCESS; Python regression SUCCESS; render integration and Windows backup/restore SKIPPED because unrelated to the changed API file.
- No local test execution is claimed. No live DB operation, migration, worker activation, provider request/publication, deployment, merge, main write, force-push/history rewrite, or paid upgrade.

---

## NEXUS-APPROVAL-DELEGATED-CONTEXT-STATUS-FIX-20261214

- **Status: IMPLEMENTED; CI rerun exposed a test-source newline escaping error; corrected in the following commit.**
- Fixed the production approval list's `delegated_review_context_available` flag: it now remains false unless delegated review context is actually fetched through the membership-checked RPC. Required-mode and owner/admin access no longer misreport delegated context as loaded.
- Existing regression assertion exposed this semantic mismatch in CI; added an explicit required-mode assertion.
- No database, migration, worker, provider, or deployment operation.

---

## NEXUS-GLOBAL-MAP-RELATIONSHIP-ENDPOINT-EVIDENCE-GUARD-20261214

- **Status: IMPLEMENTED — exact-head CI verified separately after commit.**
- Tightened the global map relationship filter: every displayed relationship must cite immutable evidence IDs that individually map to both endpoint markets. Merely having unrelated KR and US observations on the selected trend no longer allows a relationship supported only by KR evidence IDs to draw a KR→US route.
- Added a UI contract regression test for the two-endpoint evidence requirement.
- No data, database, provider, or deployment operation was performed.

---

## NEXUS-STUDIO-PROJECT-IDENTIFIER-CANONICALIZATION-20261214

- **Status: IMPLEMENTED — regression CI SUCCESS at code/test head `8647497f0092eca9e0a805d54415974fcde21885`.**
- Hardened `studio_project._identifier`: project, track, clip, keyframe, and asset identifiers reject whitespace and ASCII control characters instead of accepting ambiguous padded or embedded-control identifiers.
- Added tests for leading/trailing/internal whitespace, newline, tab, and DEL control characters.
- Commits: implementation `ad82b1e39f5c22c3fa3e92eda0785c9ac551501c`; initial regression fixtures exposed incorrectly escaped test literals; corrected fixtures in `8647497f0092eca9e0a805d54415974fcde21885`.
- CI run `49276431393` exposed four fixture failures (the test data contained literal backslash sequences, not actual whitespace/control characters). Corrected and reran. CI `49276630547`: change-scope SUCCESS; compile SUCCESS; full Python regression SUCCESS; benchmark dry-run SUCCESS; unrelated Windows/render/browser suites skipped.
- No local test execution is claimed. No live database operation, deployment, merge, provider publication, worker activation, main write, force-push/history rewrite, or paid upgrade.

---

## NEXUS-MARKET-RELATIONSHIP-WRITE-SECONDARY-OPT-IN-20261214

- **Status: VERIFIED — exact PR #175 head `0d7c60c4e45abf844f796cac291c748123de50c2`; NEXUS UI/runtime validation SUCCESS.**
- Added a second explicit opt-in to the manual relationship curation writer. `--apply` now also requires `NEXUS_MARKET_RELATIONSHIP_WRITE_ENABLED=true` before reading Supabase credentials or attempting persistence; default dry-run remains network-free.
- Added regression tests proving dry-run never calls persistence even when write settings are present, and `--apply` without the secondary gate exits before network/database access.
- Commits: writer `d1f03a24c2e5e7d1d447514c4dbe3671e444d696`; tests `0d7c60c4e45abf844f796cac291c748123de50c2`.
- CI run `49275802792`: change-scope SUCCESS; Python compile/regression SUCCESS; benchmark dry-run SUCCESS; Windows backup/restore and render integration SKIPPED as unrelated. No local test execution is claimed.
- No live Supabase write, migration, worker activation, provider request/publication, deployment, merge, main write, force-push/history rewrite, or paid upgrade.

---

## NEXUS-STUDIO-PROJECT-SERIALIZED-SIZE-GUARD-20261214

- **Status: IMPLEMENTED — exact-head CI pending.** PR #175, branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- Fixed the hosted Studio project 2 MiB request guard. It previously measured Python's `str(dict)` representation, which can be materially smaller than the actual compact JSON payload when captions contain many double quotes. The API now measures UTF-8 bytes of compact JSON with non-ASCII characters preserved.
- Added a regression test with 600 valid caption cues containing quote-heavy text. Its compact JSON payload is 2,439,029 bytes while the Python representation is 1,243,875 bytes; the API must return HTTP 413 before any Supabase RPC.
- Commits: API fix `c1d6a9699d354fd5a13534ec42dd961a0b624fc3`; regression test `e2b70d6bfd50a77689058ebc38f237baeebe4a5f`.
- No local test execution is claimed. Exact-head GitHub Actions status is pending verification.
- No live Supabase operation, worker activation, provider request/publication, deployment, merge, main write, force-push/history rewrite, or paid upgrade.

---

## NEXUS-MARKET-RELATIONSHIP-CONCURRENT-EVIDENCE-MUTATION-GUARD-20261214

- **Status: IMPLEMENTED — exact-head CI pending.** PR #175 branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- Corrected the relationship-evidence validation lock in `20261213180000_nexus_preserve_relationship_evidence.sql`: `FOR KEY SHARE` protected against deletion/key changes but did not block a concurrent non-key update to `region` or `observed_at`. The trigger now takes `FOR SHARE` on all referenced observations, which conflicts with the row lock used by those updates as well as deletes.
- Updated the migration contract test to require `FOR SHARE` and explicitly reject regression to `FOR KEY SHARE`.
- Commits: migration `429fda50139c85b305d8b18bfb191cc682654f3c`; regression test `b7b04439fee00db0eb8ec29d4b908524942132d1`.
- No local test execution is claimed. Exact-head GitHub Actions must be checked; content-API commits have not reliably produced workflow runs in this branch.
- No live Supabase migration/write, provider request, worker activation, deployment, merge, main write, force-push/history rewrite, or paid upgrade.

---

## NEXUS-GLOBAL-MAP-RELATIONSHIP-EVIDENCE-COUNT-I18N-20261214

- **Status: IMPLEMENTED — exact-head CI pending.** PR #175, branch `fix/nexus-discussed-map-first-dashboard-20261211`, application/test head `f4423cf7b3358a058cd7ae13e49dea76c7c34d8c`.
- Localized both populated evidence-panel counts: total verified relationships and observation evidence records. English and Japanese dictionary entries now accompany the Korean source labels; the map UI uses the translation helper for both counts.
- Added regression assertions for the populated relationship count, observation evidence count, and EN/JA dictionary entries. Re-read the branch files and confirmed all five expected code/test conditions are present at this head.
- GitHub Actions returned no workflow runs for the content-API commits at this check. Exact-head CI remains **NOT VERIFIED**; no local test execution is claimed.
- No live database write/migration, worker activation, provider request/publication, deployment, merge, main write, force-push, history rewrite, or paid upgrade.

---

## NEXUS-GLOBAL-MAP-RELATIONSHIP-COUNT-I18N-20261214

- **Status: IMPLEMENTED — exact-head CI pending.** PR #175, branch `fix/nexus-discussed-map-first-dashboard-20261211`, application/test head `1d9cda525c691fe5ed6c652824754d6de776e5b2`.
- Fixed the populated relationship evidence panel: its count now uses the existing KO/EN/JA translation key instead of hard-coded Korean text. Empty and populated states therefore share the same localized count unit.
- Added a UI contract regression assertion for the populated count expression. Both edits are present on the branch head.
- GitHub Actions returned no workflow runs for either content-API commit at this check; exact-head CI is **NOT VERIFIED**. No local execution is claimed.
- No live database write/migration, worker activation, provider request/publication, deployment, merge, main write, force-push, history rewrite, or paid upgrade.

---

## NEXUS-GLOBAL-MAP-VERIFIED-RELATIONSHIP-EMPTY-STATE-20261214

- **Status: IMPLEMENTED — exact-head CI pending.** PR #175, branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- The selected-trend map now always renders a relationship evidence panel. When no reviewed relationship exists, it explicitly reports zero verified relationships and explains which evidence is required before a route can appear.
- The empty state is localized in Korean, English, and Japanese, uses a status landmark, and states that matching titles or chronological observations alone never create relationships.
- This improves the product's empty-state clarity without fabricating propagation candidates or changing relationship data.
- No live database writes/migrations, provider requests, worker activation, deployment, merge, main write, force-push, history rewrite, or paid upgrade.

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

## NEXUS-PR175-MARKET-EMPTY-STATE-RENDERING-AND-REDUCED-MOTION-20261213

- **Status: VERIFIED — exact-head GitHub Actions successful** for `7fb73399cc48c6a500438f2277ac451ed0c3ed5a`.
- Corrected both selected-market trend rail fallback branches to use template literals; localized empty-market and no-market-selected messages no longer expose literal interpolation placeholders. Added regression assertions. NAVER DataLab busy pulse respects reduced-motion preferences.
- Exact-head checks: NEXUS validation SUCCESS; Graphify SUCCESS; NEXUS UI/runtime SUCCESS (all three jobs); Supabase local migration replay/lint SUCCESS.
- This is isolated CI verification only. No local execution or live deployment/DB operation is claimed. Vercel remains blocked by Free/Hobby daily deployment quota. No provider request, live DB write/migration, worker activation, public publication, production deployment, paid upgrade, merge, main write, force-push, or history rewrite.

---


## NEXUS-PR175-INITIAL-INTELLIGENCE-ERROR-LOCALIZATION-20261213

- **Status: IMPLEMENTED — exact-head CI not verified.** PR #175 branch only.
- Replaced the initial global-intelligence load failure's hard-coded HTML string with DOM-created heading, error message, and retry button. The heading and retry action use the active KO/EN/JA dictionary and the locale application pass.
- Added contract assertions for localization, safe DOM construction, and replacing the initial loading view. The selected-country error path retains the map and existing analysis with a retry action.
- Code/test commits: `0f06ff7e38c37d43a27cba2d0ef55bb80d8c69dd`, `d3ce0cd5bc79aa929e31c33a214b00554360b8c1`.
- GitHub returned no workflow runs for those commits; earlier successful CI does not validate this batch. Vercel remains blocked by the Free/Hobby daily deployment limit.
- No live DB mutation/migration, worker activation, provider publication, production deployment, merge, main-branch write, force-push/history rewrite, or paid upgrade.

---

## NEXUS-PR175-EVIDENCE-OBSERVATION-RETENTION-20261213

- **Status: IMPLEMENTED — exact-head CI pending.** PR #175 branch only.
- Review found a durability gap in the evidence-backed relationship contract: the relationship stored observation UUIDs in an array and validated them at insert/update time, but the referenced observation rows could later be deleted or have their market identity changed. The array cannot use a conventional foreign key.
- Added an additive migration that takes `FOR KEY SHARE` locks while validating relationship evidence, then blocks deletion or changes to the referenced observation UUID/market while any relationship cites it. The relationship must be removed first through the authorized database role.
- Added static regression coverage for row locking, delete/update protection, and revocation from PUBLIC/anon/authenticated.
- No live DB write/migration was executed. Isolated migration replay/lint is required before considering the change verified.


## NEXUS-PR175-RELATIONSHIP-MIGRATION-SYNTAX-REPAIR-20261213

- **Status: VERIFIED — exact commit `cbd91beb4a0f5ea3fdf32a30f4a2458db7483a69`; all four NEXUS-owned GitHub Actions successful.** PR #175, branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- Root cause: a duplicated SQL tail remained after the relationship table definition, leaving a stray closing fragment and repeated columns/constraints. Removed the duplicate tail; retained the simplified HTTPS evidence URL constraint and its matching test.
- Exact-commit CI: Supabase isolated migration replay 49109386009 SUCCESS; NEXUS validation 49109386040 SUCCESS; NEXUS UI/runtime 49109386087 SUCCESS; Graphify 49109386081 SUCCESS.
- Vercel combined status remains FAILURE due to Free/Hobby daily deployment rate limit. No deployment retry or paid upgrade. Current commit has no verified Preview.
- Scope is isolated CI only. No live Supabase migration or records, worker activation, provider publication, production deploy, merge, main write, force-push, or history rewrite.

---

## NEXUS-PR175-STATUS-RECONCILIATION-20261213

- **Verified application/documentation baseline before this documentation-only correction:** `78a7ae1bf3109cf4274098fd8b500979d2c38df8` on `fix/nexus-discussed-map-first-dashboard-20261211`; PR #175 was OPEN / DRAFT / UNMERGED.
- **Baseline exact-head CI:** NEXUS validation run `49102373880`, Graphify `49102373883`, NEXUS UI/runtime `49102373868`, and isolated Supabase migration validation `49102373956` all completed SUCCESS. Subsequent documentation-only commits in this reconciliation are not covered by those runs; check the PR checks for the latest head before treating them as verified.
- Older ledger entries below preserve the implementation commit and verification snapshot recorded when each task was completed. Their historical HEAD labels are not claims about the current branch tip.
- **Preview:** the last READY Preview contains application source SHA `dec6594f8a8da8bf95df2cf4ce7aa0c346f1cef2`; later commits are documentation-only. A new Preview request for the current documentation HEAD was rejected by Vercel HTTP 402 due to the Free daily deployment limit (retry window 24 hours). The current branch tip is not deployed.
- **Current map semantics:** chronological observation replay never creates map routes. Only explicit `source_link` / `documented_association` relationships with `observed_relationship` status and immutable evidence IDs may render a route. The current API does not emit such relationships for ordinary exact-title overlap, so no route is drawn for those groups.
- No live DB mutation, migration application, worker activation, provider publication, merge, main write, Production deployment, paid upgrade, or metered browser automation was performed.

---

## NEXUS-CROSS-MARKET-OBSERVATION-METRICS-20261213

- **Status: VERIFIED — exact PR #175 tip `24e88d1`; all four NEXUS-owned workflows SUCCESS.** PR #175, branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- Added per-market first/last timestamp and timestamped evidence count to normalized exact-title cross-market groups.
- Added earliest-two-market first-observation gap, explicitly labeled `descriptive_only_not_causal`; invalid/missing timestamps are excluded.
- Rendered market timing metrics on cross-market cards with a visible non-causality disclaimer and responsive styling.
- Tests cover KR/US timestamp ordering, counts, gap semantics, and UI rendering contract. API docs updated.
- Commits: store `c588f35`, data tests `8a195d0`, UI `4237240`, docs `821c73f`, UI tests `1cd61bb`, responsive styles `a972802`.
- No synthetic growth score, causal propagation inference, DB mutation, migration, worker activation, provider publication, merge, main write, or deployment.

---

## NEXUS-MARKET-OBSERVATION-VELOCITY-20261213

- **Status: VERIFIED — exact PR #175 tip `24e88d1`; all four NEXUS-owned workflows SUCCESS.** PR #175, branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- Change: per-market daily history now exposes measured `observations_per_day`, prior-calendar-day observation count, day-over-day percentage, and a comparison status.
- Data integrity: percentages are emitted only for adjacent calendar days with an actual prior bucket and a positive baseline. Missing dates and zero baselines remain null; no interpolation or popularity-score claim is made.
- Test: added a KR two-day fixture asserting 1 to 3 observations/day yields +200%, while the first day has no fabricated baseline.
- Documentation: API contract distinguishes observation volume from search demand, reach, or popularity.
- UI: the daily market replay now shows day-over-day observation change only when an adjacent-day baseline exists; missing baselines are explicitly labeled. Added Korean-source labels in English and Japanese dictionaries.
- Commits: backend `0dcc2ec` / import fix `c6a008e`, test `c54da05`, API docs `8592c7f`.
- Safety: PR branch only; no database mutation, migration, worker activation, external publishing, merge, main write, or deployment.

---

## NEXUS-EVIDENCE-TIMELINE-PLAYBACK-20261213

- **Status: VERIFIED — exact PR #175 tip `24e88d1`; all four NEXUS-owned workflows SUCCESS.** PR #175, branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- Change: added explicit play/pause and 1x/2x/4x playback speed controls to the selected-trend evidence timeline. Playback advances through stored evidence records, highlights the active market on the map, pauses on manual scrub/previous/next, and stops at the final record.
- Safety: the UI continues to label this as chronological observation replay, not a propagation path or causal claim. No synthetic observations or map arcs are generated.
- Test: UI contract checks for play, pause, speed, interval cleanup, and accessible pressed state.
- Commits: UI `1ce1246`, UI contract test `3738711`, experience spec `77b5a5b`.
- Safety: branch-only code/docs/tests; no live DB mutation, migrations, worker activation, provider publishing, merge, main write, or deployment.

---

## NEXUS-MULTILINGUAL-EVIDENCE-IDS-20261213

- **Status: VERIFIED — exact PR #175 tip `24e88d1`; all four NEXUS-owned workflows SUCCESS.** PR #175, branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- Change: expose the immutable `observation_id` as optional `evidence_id` for cross-language canonical-identity evidence when the matching persisted observation exists; render it in both multilingual overview cards and the selected-trend evidence panel.
- Test: the multilingual aggregation fixture now supplies three persisted KR/US/JP observations and asserts their exact IDs survive aggregation. The UI contract checks that both cross-market and multilingual evidence cards render IDs.
- Semantics: canonical entity identity is not a propagation relationship. Evidence IDs provide provenance only; no directional arc is created by this change.
- Commits: backend `9cee818`, aggregation test `2388929`, UI `f082aeb`, UI contract `a3e7c7d`, API docs `9bf3ace`.
- Safety: branch-only code/docs/tests; no live DB writes, migrations, worker activation, provider publication, merge, main write, or production deployment.

---

## NEXUS-IMMUTABLE-CROSS-MARKET-EVIDENCE-IDS-20261213

- **Status: VERIFIED — exact PR #175 tip `24e88d1`; all four NEXUS-owned workflows SUCCESS.** PR #175, branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- Finding: cross-market cards retained source links and timestamps but did not expose the immutable observation identifier behind a persisted evidence row. That made a source observation harder to trace back to its stored record during analyst review.
- Change: attach the earliest matching persisted `observation_id` as `evidence_id` on each cross-market evidence entry when available; render it in the evidence card and document its semantics. Fallback signal-record timestamps intentionally have no fabricated observation ID.
- Guardrail: evidence IDs are provenance only. They do not create a directional relationship or authorize a map propagation arc; the existing relationship evidence gate remains unchanged.
- Tests: backend fixture asserts KR/US observation IDs survive aggregation; UI contract asserts the evidence ID is displayed.
- Commits: backend `aedfb4f`, backend test `f9e0aa7`, UI `09247bd`, API docs `c5e5637`, UI contract test `f5e40b9`.
- Safety: branch-only code/docs/tests. No live DB mutation/migration, provider request, worker activation, merge, main write, deployment, publication, or paid service.

---

## NEXUS-EVIDENCE-GATED-MARKET-RELATIONSHIPS-20261213

- **Status: VERIFIED — exact PR #175 HEAD `23631657b554d35ee04128134b11d55315e59097`; all four NEXUS-owned workflows SUCCESS.**
- Finding: the map connected consecutive markets from a timestamp-sorted observation ledger. Although the copy disclaimed causality, drawing directional arrows from chronological order still visually suggested a propagation path without relationship evidence.
- Change: remove timestamp-derived route construction. Draw a directional arc only when an API relationship has distinct supported market coordinates, kind `source_link` or `documented_association`, status `observed_relationship`, and at least one non-empty immutable evidence ID. Inferred/hypothesis relationships, exact-title overlap and timestamps alone are rejected. Evidence count is exposed in the route title.
- Empty state: when no qualifying relationships are present, draw no map route and explain that cross-market relationship evidence is unavailable; retain the separate chronological source-observation timeline.
- Localization: added explicit KO/EN/JA copy for evidence-backed routes and the no-route state.
- Tests: replaced the timestamp-route contract with an evidence-ID/status/kind gate; existing browser smoke continues to cover map DOM preservation, right-rail-only updates, request races, inline loading and locale changes.
- Track/write set: `frontend/global-intelligence.js`, `frontend/i18n.js`, `tests/test_global_intelligence_ui_contract.py`, `docs/global-trend-propagation-experience.md`.
- Commits: `ee6b7aecd4edf1b75f21a9bc47a03df0b9c85068` (experience contract), `a96180a` (renderer), `dd8186f` (contract test), `55f5dd1` (KO/EN/JA strings).
- Safety: feature-branch code/docs/tests only. No provider calls, live DB mutation/migration, worker activation, merge, main write, deployment, publication, paid service, or approval-gate changes.

---

## NEXUS-GLOBAL-INTELLIGENCE-KO-EN-JA-COPY-COVERAGE-20261212

- **Status: VERIFIED — exact PR #175 head `258d160ff9e8cf63df6d43af7ae8323773de0865`; all four NEXUS-owned workflows SUCCESS.**
- Finding: the global intelligence dashboard still contained Korean-only static labels, regional names, loading/replay captions, provenance caveats, and selected-market error copy. English/Japanese users could see mixed-language UI despite the locale dictionaries being otherwise aligned.
- Fix: add matching English and Japanese translations for the remaining 36 global-intelligence labels; expose the shared translator through the existing i18n API; localize selected-market fetch errors; extend the UI contract test to require each added label in both locales.
- Acceptance: English and Japanese dictionaries contain matching 1,030-key sets; all 36 newly covered labels are required by the locale contract test; selected-market error copy resolves through the active locale.
- Track/write sets: `frontend/i18n.js`, `frontend/global-intelligence.js`, `tests/test_global_intelligence_ui_contract.py`.
- Verification: exact-head NEXUS validation, UI/runtime (including production-container MP4 render and browser interaction checks), Graphify, and isolated Supabase migration validation all **SUCCESS** on the exact PR head.
- Safety: frontend translation and tests only; no hosted DB mutation, worker activation, provider request, upload/publishing, paid service, merge, main write, or Production deployment.

---

## NEXUS-MAP-INLINE-LOADING-REGRESSION-20261212

- **Status: VERIFIED — implementation commit `3ec359242007c421f7bc2bc68058bf80bd8424e8`; exact-head acceptance re-confirmed on `258d160ff9e8cf63df6d43af7ae8323773de0865` (all four NEXUS-owned workflows SUCCESS).**
- Finding: existing map selection already keeps the map mounted and refreshes the right-side detail panel, but the browser smoke test waited only for the final content. It did not prove the loading indicator/busy state was visible during a delayed request.
- Change: the KR intelligence fixture now delays its response; the browser test asserts the inline loading indicator and `aria-busy` state appear while the same world-map DOM node remains mounted, then verifies the selected market detail completes without navigation/remount.
- Acceptance: delayed selected-market request shows loading feedback, preserves map identity, exposes busy state, and resolves into the KR-only detail panel.
- Track/write set: UI runtime regression only; `integration_tests/workspace_market_studio_smoke.mjs`.
- Branch: `fix/nexus-discussed-map-first-dashboard-20261211`; implementation/test commit: `3ec359242007c421f7bc2bc68058bf80bd8424e8`.
- Verification: exact-head NEXUS UI/runtime, NEXUS validation, Graphify, and isolated Supabase migration workflows all passed on `258d160ff9e8cf63df6d43af7ae8323773de0865`.
- Safety: test fixture only; no live DB, worker, provider, upload, publishing, merge, main write, deployment, paid service, or credential action.

---

## NEXUS-ARTICLE-HISTORY-SOURCE-URL-ISOLATION-20261209

- **Status: VERIFIED — exact PR #174 HEAD CI passed.**
- Finding: current trend rows preserve distinct same-title article URLs, but historical observations were grouped only by market, source name, and normalized title. Distinct articles from one feed therefore inherited each other's history and could produce misleading per-article comparisons.
- Fix: include the normalized source URL in both historical observation indexing and current-item lookup. Rows without a source URL match only other URL-less rows; no ambiguous fallback to a different article is attempted.
- Track/write sets: backend read model `hosted_trend_store.py`; regression test `tests/test_hosted_trend_store.py`.
- Acceptance: two same-title articles from the same market/feed receive only the historical observations carrying their own URL; exact duplicate current rows remain deduplicated.
- Safety: read-only aggregation and local unit fixtures only; no hosted database writes/migrations, provider calls, worker activation, publishing, merge, Production deployment, or paid services.

---

## NEXUS-MARKET-FRESHNESS-KPI-CLARITY-20261209

- **Status: VERIFIED — exact PR #174 HEAD CI passed.**
- Finding: the map and country cards distinguished fresh signals from historical-only signals, but the top-level observed-market KPI still presented the historical signal footprint without showing the fresh subset. This could make a stale-only market count look current at a glance.
- Fix: retain the historical observed-market total for continuity, and show fresh-observed and stale-only market counts directly beneath it. Missing summary fields remain unknown (`—`) rather than being fabricated as zero.
- Track/write sets: frontend `frontend/global-intelligence.js` and `frontend/global-intelligence.css`; UI contract `tests/test_global_intelligence_ui.py`.
- Safety: presentation and test only; no database writes/migrations, worker activation, provider calls, merge, Production deployment, or paid services.

---

## NEXUS-MAP-STALE-ONLY-SHAPE-STATUS-20261209

- **Status: VERIFIED — exact PR #174 HEAD CI passed.**
- Finding: the map marker used each market's raw coverage status, but the SVG country-shape allowlist omitted `stale_only`; countries with historical-only signals were therefore painted as `not_observed` on the main map while their marker/card showed stale-only.
- Fix: preserve `stale_only` as a first-class country-shape status and add a UI contract assertion so map polygons, markers, and market cards agree.
- Track/write sets: frontend `frontend/global-intelligence.js`; UI contract `tests/test_global_intelligence_ui.py`.
- Safety: presentation and test only; no database writes/migrations, worker activation, provider calls, merge, Production deployment, or paid services.

---

## NEXUS-MARKET-COVERAGE-STALE-ONLY-STATUS-20261209

- **Status: VERIFIED — exact PR #174 HEAD CI passed.**
- Finding: a market with retained signal rows but a failed latest source scan was labeled `observed`, visually implying fresh coverage despite zero fresh signals.
- Fix: market coverage now distinguishes fresh `observed` from `stale_only`; global summary separately reports fresh-observed and stale-only market counts while retaining historical observed counts. The map/detail label explicitly warns that only historical signals remain.
- Track/write sets: backend aggregation `hosted_trend_store.py`; UI label `frontend/global-intelligence.js`; regression test `tests/test_hosted_trend_store.py`.
- Acceptance: failed latest source with retained signal rows yields stale-only, zero fresh count, one stale count, and correct global totals; successful source behavior remains unchanged.
- Safety: read-model and UI only; no database writes/migrations, workers, external requests, merge, Production deployment, or paid services.

---

## NEXUS-IDENTITY-CANDIDATE-PROVENANCE-DEDUP-20261209

- **Status: VERIFIED — exact PR #174 HEAD CI passed.**
- Finding: cross-language candidate mining deduplicated observations by market, language, topic, and source name while omitting source URL. Distinct articles from the same feed could collapse into one arbitrary evidence record, weakening provenance and reviewability.
- Fix: include normalized source URL in the observation identity and deterministic ordering. Exact duplicate rows still collapse; distinct article URLs remain separate review candidates.
- Track/write sets: data-intelligence backend `trend_identity_candidates.py`; regression tests `tests/test_trend_identity_candidates.py`.
- Acceptance: two distinct same-market source URLs produce distinct candidates; an exact repeated URL remains deduplicated; candidate IDs remain deterministic regardless of input ordering.
- Safety: candidate mining/review only; no live DB write, migration, worker activation, external provider request, merge, Production deployment, or paid service.

---

## NEXUS-IDENTITY-REVIEW-SOURCE-URL-FRESHNESS-20261209

- **Status: VERIFIED — exact PR #174 HEAD CI passed.**
- Finding: candidate approval previously matched current local trend rows by period, market, source name, and topic but did not compare the source URL captured in candidate evidence. A source URL could change after candidate creation and still be stamped as human-verified.
- Fix: approval now requires the current source row URL to exactly match the validated HTTPS URL in the candidate evidence. A changed or replaced source link leaves the candidate pending and rolls back every identity stamp.
- Track/write sets: data-intelligence backend `trend_identity_candidates.py`; regression tests `tests/test_trend_identity_candidates.py`.
- Acceptance: unchanged evidence URLs approve; changed evidence URLs reject atomically; missing or stale rows remain pending. Exact-head Python/CI validation required.
- Safety: local review queue only; no live DB write/migration, worker activation, provider request, merge, Production deployment, or paid service.

---

## NEXUS-MARKET-SCOPE-OVERLAP-GUARD-20261209

- **Status: VERIFIED — exact PR #174 HEAD CI passed.**
- Scope: cross-market exact-title overlap and evidence rails must count only the configured country/market allowlist. `GLOBAL`, `UN`, and unrecognized region codes remain source observations but cannot manufacture multi-market spread, market counts, or propagation evidence.
- Track: backend/data intelligence; write sets `hosted_trend_store.py` and `tests/test_hosted_trend_store.py`.
- Implementation commit: `30560da6670a16afae9c1b62f35632e4302d3d7d`; regression test commit: `0f90345c87bce5dbf3eebff12d530d3973e8d9cc`.
- Acceptance: a topic observed in KR and US plus GLOBAL/UN/ZZ is reported as two country markets with only KR/US evidence; non-market scopes alone do not produce cross-market topics.
- Verification: reconcile CI against the final PR head SHA before marking VERIFIED.
- Safety: read-model aggregation and unit-test fixtures only; no hosted DB writes, worker activation, provider requests, paid services, merge, or Production deployment.

---

## NEXUS-MULTILINGUAL-IDENTITY-ATOMIC-REVIEW-20261209

- **Status: VERIFIED — all four exact-head workflows passed on `258d160ff9e8cf63df6d43af7ae8323773de0865`; no live/provider action.**
- Scope: make human approval of a multilingual identity candidate atomic across every matched local trend row and the candidate review record. If any source row is stale/missing, roll back all identity stamps and retain `pending_human_review`.
- Track: backend/data integrity; isolated write set `trend_identity_candidates.py` and `tests/test_trend_identity_candidates.py`.
- Implementation commit: `c50a65876cc952ca800f725b2361b7b6737ff2ca`; regression-test commit / code+test head: `adcac78b559fcdcbd3ce057071f0105290d44a4d`.
- Acceptance: successful approvals stamp all exact evidence rows and approve the candidate; stale evidence stamps none and leaves the candidate pending. Existing identity review and persistence tests remain unchanged.
- Verification: current exact-head NEXUS validation, UI/runtime, Graphify, and isolated Supabase migration workflows all passed on `258d160ff9e8cf63df6d43af7ae8323773de0865`; this supersedes the earlier incomplete run snapshot recorded above.
- Safety: local SQLite test fixtures only; no hosted Supabase schema/data writes, worker activation, provider requests, uploads, paid services, merge, or Production deployment.

---

## NEXUS-GLOBAL-INTELLIGENCE-INTEGRATION-20261204 — superseding exact-HEAD reconciliation

- **Status: APPLICATION + TESTS + UI/RUNTIME VERIFIED IN ISOLATED CI; live operations and device/provider acceptance remain gated.**
- Canonical integration candidate: [Draft PR #62](https://github.com/justinhblee-prog/nexus_ai/pull/62), branch `feat/nexus-demo-preview-safe-20261204`, base `integration/nexus-global-intelligence-safe-rebase-20261203`. PR remains **OPEN / DRAFT / UNMERGED**, mergeable; no merge or deployment was performed.
- Application/test source commit: `bc6ccb3ada64f94e6633389fb3e16eaa4613c369`. The latest full CI evidence listed below is from documentation-only PR HEAD `6ebec2ff5c595cd12abc4946153afe4872635d86`, with the application/test tree unchanged. A later ledger-only commit now advances the PR branch tip; no workflow run was returned for that documentation-only tip at reconciliation time, so do not describe that tip itself as CI-verified.
- Frontend: PC-first full-width Natural Earth world map with 178 country/territory boundaries and markers for all 46 configured collection markets. Countries outside configured scope are distinguished from configured-but-unobserved markets. Singapore, Hong Kong and Taiwan remain represented by market markers where the simplified boundary dataset has no separate polygon.
- DEMO: browser-memory-only sample data; read-only in Global Intelligence and Discovery. No live intelligence fetch, approval/job creation, topic queue mutation or topic-save submission. The four approved themes remain exactly Spotify, Pinterest, RunwayML and Apple; no Aurora theme was added.
- Backend: Hacker News is attributed to `GLOBAL`, not US. The Global Intelligence API accepts `GLOBAL` as a Discovery source scope without counting it as a country market. Regression coverage verifies this scope and rejects unknown regions.
- Latest exact-PR-HEAD NEXUS validation [#47262358439](https://github.com/justinhblee-prog/nexus_ai/actions/runs/47262358439) **SUCCESS**: 992 Python tests passed; frontend syntax job passed.
- Latest exact-PR-HEAD UI/runtime validation [#47262358430](https://github.com/justinhblee-prog/nexus_ai/actions/runs/47262358430) **SUCCESS**: production-container render integration (3 tests), browser interaction checks, 8 desktop screenshots, mobile dashboard/operations/no-overflow checks, trend-to-Studio and approval handoff, DEMO read-only checks, and navigation scroll-to-top passed.
- Latest exact-PR-HEAD Windows encrypted backup/isolated restore job passed (8 backup/restore tests); the Windows job is part of run [#47262358430](https://github.com/justinhblee-prog/nexus_ai/actions/runs/47262358430). Screenshot artifact: [nexus-workspace-ui-screenshots, artifact 15807341857](https://github.com/justinhblee-prog/nexus_ai/actions/runs/47262358430).
- Configured collection markets = **46**. A regression test asserts every configured market has a corresponding map marker.
- Live Supabase remains unmodified; no migrations, trend-ingestion worker activation, provider upload/publication, credential/OAuth changes, paid upgrade, Production deployment or PR merge. Persistent live trend ingestion, current Preview acceptance, and local Windows/Ollama/GPU sampling remain separate gates.
- CI success is not evidence that the user's PC GPU/Ollama executed or that hosted live ingestion is active. Keep human approval required and YouTube private-by-default.

---

## NEXUS-FINAL-APP-ACCEPTANCE-20261202 — latest integrated app/test head

- **Status: APPLICATION + ISOLATED CI VERIFIED; operational acceptance remains owner/device/provider gated.**
- Canonical PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`, exact application/test HEAD `5b3fffae629fee7e5633dac985a4909c89a8c9db`; Draft/Open/Unmerged/mergeable.
- Exact-head workflows all SUCCESS: NEXUS UI/runtime [46826883683](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883683), Shorts runtime [46826883651](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883651), isolated Supabase [46826883624](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883624), Graphify Windows [46826883622](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883622). Python suite: 894 passed, 2 skipped. UI browser and screenshot artifacts uploaded; render integration and Windows encrypted backup/isolated restore passed.
- Additional correctness fixes verified: 46-market observation SQL/collector parity; discovery provenance is shown in Studio and persisted with the job; source URL and region validation fail closed; A/B/C/D share the approved Editorial Dark content hierarchy and mobile displays all 8 navigation destinations plus Operations worker state.
- Live Supabase audit remains 27/48 applied/present, 21 pending. Live migrations, worker activation, ACL/Auth/credential changes, and provider uploads were not performed.
- Vercel Preview is still blocked by Free daily deployment quota. No workaround via paid upgrade or Production deploy.
- External gates remain: owner-approved migration window + backup/rollback; real trend ingestion; hosted two-user RLS; user's Windows/Ollama artifact acceptance; explicitly authorized private YouTube E2E; TikTok app/creator/provider approval; fresh Preview after quota reset. See handover and rollout runbook for full stop/rollback conditions.

---

## NEXUS-OPS-ACCEPTANCE-20261202 — latest exact-head CI reconciliation

- **Status: CODE/CI VERIFIED; operational acceptance still gated by owner-controlled rollout, device, and provider checks.**
- Canonical candidate PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`, latest exact HEAD `216210da61fe0a79238d36e0dcdc02e0bfa8bdab`; PR #33 and source PRs #29–#32 remain Draft/Open/Unmerged.
- Exact-HEAD CI all **SUCCESS** and every job completed: NEXUS UI/runtime [46819354750](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46819354750), Shorts runtime [46819354658](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46819354658), isolated Supabase [46819354733](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46819354733), Graphify Windows [46819354775](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46819354775). Jobs include browser/UI validation, production render integration, Windows encrypted backup/isolated restore, Python checks, PostgreSQL migration replay/lint, and code-only graph privacy/integrity.
- Live Supabase read-only inventory remains **27 applied / 48 repository migrations / 21 pending**. Live trend signal/scan tables remain empty; Studio settings and trend-observation schema are not live-applied. No live schema/data/ACL/Auth changes.
- Remaining owner/device/provider gates and safety boundaries are detailed below; no automatic production rollout, worker activation, provider upload, public publishing, merge, main write, force-push, or history rewrite.

---

## NEXUS-OPS-ACCEPTANCE-20261202 — exact-head + live read-only reconciliation

- **Status: CODE/CI VERIFIED; live operational acceptance remains BLOCKED by owner-controlled rollout and provider/device gates.**
- Canonical candidate: PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`, exact application/test HEAD `f4daa9f6f8e26b82608af88f01bc3c1ca1a1e1a7`, base `integration/nexus-parallel-stack-reconcile-20261202`. PR #33 and source PRs #29–#32 remain Draft/Open/Unmerged.
- Exact HEAD workflows all **SUCCESS**, every job completed:
  - NEXUS UI/runtime [46816306923](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46816306923): validate, production render integration, Windows encrypted backup/isolated restore.
  - Shorts runtime [46816306888](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46816306888): Python checks and production render integration.
  - Isolated Supabase [46816306793](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46816306793): migration replay/lint.
  - Graphify Windows [46816306896](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46816306896): code-only graph build/integrity/privacy checks.
- Live Supabase read-only audit (project `ai_studio`, `lmdhgqfqvfyymfrovaty`, ACTIVE_HEALTHY, PostgreSQL 17.11): **27 applied / 48 repository migrations; 21 pending**. Live `public_trend_signals` and `public_trend_scans` each contain 0 rows; `public_trend_signal_observations`, `shorts_job_studio_settings`, and the Studio settings RPC are absent. Existing counts include one YouTube connection, one destination channel, one Shorts job, and four analytics snapshots. No live schema/data/ACL/Auth setting was changed.
- Pending migrations were source-reviewed by functional group: OAuth PKCE cleanup; approved scheduled-job schema and service-only due-upload claims; upload recovery/daily-cap controls; platform-variant inventory/review and atomic production batches; TikTok inbox budget/consent/status/history; failed-variant retry and job idempotency/revision; Studio settings/trend observations/atomic Studio job creation. These change production DB functions, permissions, worker behavior, and data structures; require an owner-approved maintenance window, backup, and rollback plan before application.
- Security advisor warnings: leaked-password protection disabled; two authenticated-executable SECURITY DEFINER functions. Read-only live ACL query confirms both functions deny `anon` execution and allow `authenticated`; source review confirms empty search_path and per-caller `auth.uid()` authorization (workspace-owner check for ownership transfer; self-only tombstone lookup). Treat these two as reviewed intentional RPC surfaces, not unexamined privilege leaks. No Auth setting or ACL changes were made.
- Trend ingestion worker remains disabled by default. Live ingestion/persistence cannot be claimed until the owner-approved migrations and separately configured/authorized worker are active. On-demand public-feed fallback is code-tested but is not persisted shared trend history.
- Remaining gates: owner approval for live migration window/rollback; authenticated two-user hosted RLS E2E; configured live trend ingestion; user-device Windows/Ollama batch and local MP4 artifact verification; owner-authorized private YouTube upload; TikTok app/creator approval and provider E2E; fresh Preview for this candidate (Vercel Free daily build-rate limit currently blocks new deployment). Do not repeat Google OAuth consent unless provider evidence explicitly requires reauthorization.
- Safety preserved: no live DB writes/migrations, worker activation, credentials/ACL/Auth changes, provider upload/publication, paid upgrade, Production deployment, merge, main write, force-push, or history rewrite.

---

## API-ALLOWLIST-001 — hosted schedule REST table allowlist correction — 2026-12-01 (KST)

- **Status: VERIFIED (code and CI); live schedule activation remains gated separately.**
- Runtime evidence: Vercel recorded `ValueError: Unsupported Supabase table` from the hosted schedules read route on the earlier canonical Preview deployment `dpl_JCj4WrYqfKKLoED9EVfweDw23Say` (source `e891fc43a5175c0caa4b7ff45bf5d15bc27d3e34`). Current branch review confirmed `api_server.py` calls `select`, `insert`, and `update` on `shorts_job_schedules`, but `supabase_rest.py` omitted that public table from its explicit user-JWT allowlist.
- **Fix:** added only `shorts_job_schedules` to `_ALLOWED_TABLES`. Added `test_private_schedule_table_supports_user_jwt_scoped_reads_and_writes`, which exercises SELECT/POST/PATCH with workspace filters and asserts the verified user JWT + publishable key are used (no service-role credential). Existing private-table fail-closed tests remain unchanged.
- PR #11 exact code/test head: `dbaffb50d99f0dd183b1f82dbaddedf4fc21ac8c`; only `supabase_rest.py` and `tests/test_supabase_rest.py` changed in the two-commit fix.
- Exact-head CI — all **SUCCESS**:
  - NEXUS UI/runtime: [46657800845](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46657800845) — validate + production render integration.
  - Shorts runtime: [46657800563](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46657800563) — **798 tests passed**, including the new schedule REST allowlist test; production render integration passed.
  - Isolated Supabase: [46657800623](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46657800623) — full migration replay, PKCE concurrency, two-user RLS, platform-variant RPC/RLS, scheduled upload lifecycle/recovery, privileged ACL, DB lint, and isolated stack shutdown passed.
  - Graphify Windows: [46657800596](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46657800596) — graph build/integrity/privacy checks passed.
- Latest Vercel Preview deployment `dpl_ZCrwyMFtqoLJm6EstyZGhqRSN2Rd` is **READY** from this code/test head; branch Preview alias is `https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/`. The deployment-specific error/fatal log query returned no entries in the checked 50-minute window. This does not establish authenticated schedule API success.
- **Separate live gate:** the schedule schema migration `20261129160000_nexus_approved_private_job_schedules.sql` remains among the unapplied live Supabase migrations (live ledger last verified 27/43). Therefore the REST allowlist defect is fixed, but actual schedule persistence remains unavailable until the owner-approved live migration window. No live migration or data mutation was performed.
- No PR merge/close, main write, force-push/rewrite, Production deployment, worker activation, provider upload/publication, paid service, or OAuth re-consent.

---

## Authoritative exact-head reconciliation — 2026-12-01 (KST)

- Canonical PR #11: [NEXUS STUDIO PRO](https://github.com/justinhblee-prog/nexus_ai/pull/11), `feat/nexus-user-onboarding-web-oauth-20261127` → `integration/nexus-full-stack-20261127`.
- Exact PR source HEAD verified: `da41c9a02f49fcde2aa5e4881121e1cae5150802`. All four PR-triggered workflows on this exact HEAD completed **SUCCESS**:
  - NEXUS UI/runtime [#46631656231](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656231): `validate` and `render-integration` both succeeded.
  - Shorts runtime [#46631656339](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656339): `python-checks` and `render-integration` both succeeded.
  - Supabase isolated migration validation [#46631656299](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656299): fresh isolated PostgreSQL migration replay, concurrent one-time PKCE consume/clear, two-user workspace RLS isolation, atomic tenant-scoped platform variant RPC/RLS, scheduled-upload due-time/cancellation/recovery, privileged admin ACL, DB lint, and isolated-stack shutdown all succeeded. No live Supabase database was modified.
  - Graphify Windows [#46631656470](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656470): Windows code-only graph build, integrity, and privacy-exclusion checks succeeded.
- PR state independently rechecked after CI: **Draft / Open / Unmerged**; head SHA remains `da41c9a02f49fcde2aa5e4881121e1cae5150802`; base remains `integration/nexus-full-stack-20261127`.
- The latest commits after the previously validated application/test head are documentation-only. This reconciliation updates status records; it does not change application code, migrations, or runtime behavior. Exact-head CI will rerun for these documentation commits; do not mark a newer documentation HEAD validated until those reruns finish.
- External acceptance gates remain: Windows/OneDrive backup restore and ACL acceptance; signed-in hosted two-user API/RLS E2E; owner-authorized YouTube private test upload; TikTok app/creator approval and provider E2E; owner decision and backup/rollback window for pending live migrations and Auth password-protection settings; deferred Meta/LinkedIn adapters if retained in scope.
- No live database mutation, worker activation, provider upload/public post, paid upgrade, Production deployment, merge, main-branch write, force-push, or history rewrite. No routine user action is required for CI or documentation reconciliation.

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
- Vercel latest branch deployment remains subject to Hobby build-rate quota; do not upgrade. No live DB mutation, worker activation, provider upload/public post, paid upgrade, Production deployment, merge, main write, force-push, or history rewrite occurred.

---

## Authoritative status correction — 2026-12-01 (exact PR head and final CI log audit)

This entry supersedes any older HEAD, workflow, or pending-status statements below. Historical records are retained for audit.

- Canonical repository/PR: `justinhblee-prog/nexus_ai`, PR [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11), branch `feat/nexus-user-onboarding-web-oauth-20261127`, base `integration/nexus-full-stack-20261127`.
- Exact PR HEAD at this reconciliation: `f1fee5b5a18f6f4b796f9f26159035d7331d3944`. PR #11 is Draft / Open / Unmerged.
- All four PR-triggered workflows on this exact HEAD completed successfully:
  - [NEXUS UI/runtime #46620354809](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46620354809): both `validate` and `render-integration` jobs succeeded. The Python suite ran 793 tests in 5.827 seconds, with 2 optional media tests skipped because imageio-ffmpeg/Pillow were unavailable in the lightweight test environment; all executed tests passed. Browser interaction checks, PC/mobile screenshots, production Docker image build, and real MP4 render/inspection passed.
  - [Shorts runtime #46620354836](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46620354836): Python checks, Compose validation, Windows PowerShell parsing, and production Docker/MP4 integration passed.
  - [Supabase isolated migration validation #46620354839](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46620354839): all 43 repository migrations replayed from an empty isolated PostgreSQL database; two-user workspace RLS isolation, PKCE concurrency, platform-variant/production-batch RPCs, scheduled-upload lifecycle/recovery, privileged ACL checks, and DB lint passed. This did not mutate live Supabase.
  - [Graphify Windows validation #46620354830](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46620354830): graph build, integrity, and privacy-exclusion validation passed.
- Non-failing warnings remain: Pydantic class-based Config deprecation and Node.js `url.parse()` deprecation. The two optional media tests were skipped in the lightweight suite; real MP4 rendering was independently exercised in the Docker integration jobs.
- Additional source review at this exact HEAD covered hosted-auth middleware/token validation, YouTube private-only upload worker, TikTok workspace/role/approved-parent/destination checks, per-transfer consent digest, provider-bound credential refresh, verified media URL prefix, idempotent inbox delivery, and status reconciliation. No confirmed bypass or must-fix defect was established in this review. This is source review, not a live provider E2E.
- Live Supabase remains read-only at 27 applied / 43 repository migrations; 16 migrations remain unapplied and require an approved migration window plus backup/rollback plan. Leaked-password protection remains an owner-approved Auth setting gate.
- Existing Vercel Preview remains Preview-only and SSO-protected; a fresh deployment is constrained by the Hobby build-rate quota. No upgrade, public exposure, or Production deployment.
- Outstanding acceptance gates: actual Windows backup/restore and ACL check; signed-in two-user hosted API/RLS E2E; owner-authorized private YouTube test upload; TikTok app/creator `video.upload` approval and verified-media provider E2E; approved live migration plan; Instagram/Facebook/LinkedIn adapters and provider approvals.
- No live DB mutation, worker activation, provider upload/public post, paid upgrade, Production deployment, merge, main write, force-push, or history rewrite occurred. No routine user action is required now.

---

## Authoritative reconciliation — 2026-12-01 (latest CI, Preview and live Supabase security audit)

### Follow-up verification — hosted Preview and migration backlog
- On the stable branch Preview URL, `/` returned HTTP 200 and served the Korean NEXUS workspace HTML (99,028 bytes; no replacement-character or common UTF-8 mojibake markers). `/api/hosted/auth-config` returned HTTP 200 with the expected Supabase project URL and browser publishable key. No secret values were requested or read.
- Unauthenticated requests to `/api/hosted/session`, `/api/hosted/workspaces`, and `/api/hosted/account/deletion/preflight` each returned HTTP 401 with `Valid Supabase bearer token required`. This confirms unauthenticated rejection, not signed-in tenant isolation.
- The Preview page contains four separate visual theme choices (Spotify, Pinterest, RunwayML, Apple), four layout choices (A–D), theme persistence via workspace preferences, and separate accent/card/density/font/chart controls. This is source/served-HTML verification; signed-in interaction persistence has not yet been exercised with real accounts.
- Vercel runtime error/fatal log query for this Preview over the last 30 minutes returned no records. This is not a substitute for a longer production observation window.
- The latest documentation reconciliation commit `324af9ae11f234bb8841d7441663fd652f2c40f3` has all six GitHub check-runs **SUCCESS**: validate, both render-integration jobs, Windows code-only graph build, local Supabase migration replay/lint, and python-checks. PR #11 remains Draft/Open/Unmerged. Vercel's GitHub status for this docs-only commit reports deployment rate-limited (retry after 24 hours); the prior exact app commit `fcb30fc...` remains deployed READY as Preview. No upgrade or Production deploy.
- Live Supabase migration ledger currently shows 27 applied migrations; the branch contains 43. The 16 unapplied migrations are:
  - `20261129140000_nexus_oauth_pkce_verifier_cleanup`
  - `20261129160000_nexus_approved_private_job_schedules`
  - `20261129180000_nexus_due_scheduled_private_upload_worker`
  - `20261130010000_nexus_preserve_recorded_upload_recovery`
  - `20261130020000_nexus_atomic_upload_daily_cap`
  - `20261130030000_nexus_job_platform_variant_inventory`
  - `20261130040000_nexus_atomic_platform_variant_review`
  - `20261130050000_nexus_atomic_production_batch`
  - `20261130060000_nexus_configurable_upload_capacity`
  - `20261130070000_nexus_canonical_original_platform_variant`
  - `20261130080000_nexus_tiktok_inbox_delivery_budget`
  - `20261130090000_nexus_provider_bound_oauth_credentials`
  - `20261130100000_nexus_tiktok_inbox_consent`
  - `20261130110000_nexus_tiktok_inbox_status_read`
  - `20261130120000_nexus_tiktok_inbox_delivery_history`
  - `20261130130000_nexus_retry_failed_platform_variant`
- Those migrations have passed isolated replay/lint in GitHub CI but have **not** been applied to the live Supabase project. Do not apply them automatically: they introduce production schema/function/worker behavior and require an explicit owner-approved migration window and backup/rollback plan. Hosted signed-in two-user API/RLS E2E remains unverified without separate real test-user sessions.



This section supersedes the earlier 2026-12-01 snapshots below. Historical entries remain for audit.

### Canonical PR and CI
- Repository: `justinhblee-prog/nexus_ai`; integration PR [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11), branch `feat/nexus-user-onboarding-web-oauth-20261127` → `integration/nexus-full-stack-20261127`.
- PR #11 HEAD at the start of this reconciliation: `fcb30fcac2d7c73ec4c8c3e0e7f12983322c86b0`; PR remains **Draft / Open / Unmerged**.
- All four workflows on this exact HEAD completed **SUCCESS**:
  - [NEXUS UI/runtime #46618688965](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46618688965)
  - [Shorts runtime #46618688854](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46618688854)
  - [Supabase local migration validation #46618688948](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46618688948)
  - [Graphify Windows validation #46618688817](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46618688817)
- This exact commit also has a Vercel Preview deployment in **READY** state: deployment `dpl_8G2LL5RhvpQMvkNDPkofgiyWBYXX`, alias `neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app`. Deployment target is Preview (target=null), project `live=false`, and Vercel SSO protection remains enabled for non-custom deployment URLs. No Production deployment or protection weakening occurred.
- Preview URL fetch through the unauthenticated web viewer was denied; the deployment itself is READY, but unauthenticated browser reachability is not claimed. Do not create a public share link or alter SSO protection without explicit request.

### Live Supabase security advisor — read-only review
- Project `ai_studio` / `lmdhgqfqvfyymfrovaty` is `ACTIVE_HEALTHY`, PostgreSQL 17.11. The audit used SELECT-only SQL and the security advisor; no live data/schema/config was changed.
- Advisor INFO: 11 `private.*` tables have RLS enabled and no policies. Direct privilege checks confirmed representative sensitive tables (`account_deletion_requests`, `account_deletion_tombstones`, `youtube_oauth_credentials`) have RLS enabled and neither `anon` nor `authenticated` has SELECT. `anon` also has no USAGE on the `private` schema. These are intentional service-only private tables; do not add client policies just to silence the informational lint.
- Advisor WARN: `public.is_account_deletion_tombstoned()` and `public.transfer_workspace_ownership(text,uuid)` are SECURITY DEFINER and executable by `authenticated`, not `anon`. Source inspection confirms the first requires `auth.uid()` and checks only that caller's own tombstone; the second requires the authenticated caller to be the current workspace owner and the new owner to already be an admin. These are intentional authenticated application RPCs; do not revoke them without redesigning their callers. Keep their tests and ownership/self-scope checks.
- Advisor WARN: Supabase Auth leaked-password protection is disabled. This is a project Auth setting, not a migration. It was not changed because enabling it alters password acceptance for real sign-ins/sign-ups and requires the account owner's explicit approval. Record as an outstanding production security configuration gate.
- No live Supabase migration, SQL mutation, Auth setting change, or worker activation was performed.

### Remaining acceptance gates
- Actual Windows host backup restore against preserved data and tokens.
- Hosted signed-in two-user API/RLS E2E.
- Owner-authorized private YouTube upload and TikTok app/creator approval plus provider E2E.
- Owner approval to enable leaked-password protection in Supabase Auth.
- Preview SSO currently protects non-custom deployment URLs; use the owner's Vercel login for preview access. Do not weaken deployment protection.
- Previously verified local Docker/GPU/Ollama/NVENC, 30-output batch, and Google OAuth consent/refresh are not to be repeated absent regression evidence. No routine user action is currently required.

---

## Authoritative reconciliation — 2026-12-01 (delivery API safety and backup ACL documentation)

This section supersedes the earlier 2026-12-01 snapshots below. Historical sections are retained for audit; their SHAs and workflow statuses are not the current state.

### Canonical repository and PR state
- Canonical repository: `justinhblee-prog/nexus_ai`.
- Integration PR [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11), branch `feat/nexus-user-onboarding-web-oauth-20261127` → `integration/nexus-full-stack-20261127`.
- Latest verified PR HEAD before this ledger reconciliation: `3da0ee0bb7317db668500836a3c09decf7a416e1`; changes since the application/test HEAD below are documentation-only.
- Application/test HEAD: `2e06a6afa2f9eb2a6ad1c6905b7e89e61549cd04`. Its four required workflows all completed **SUCCESS**:
  - [NEXUS UI/runtime #46617720503](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46617720503) — **793 tests ran, 2 skipped; suite OK**, browser interactions and PC/mobile screenshots passed, production runtime image built and real MP4 rendered/inspected.
  - [Shorts runtime #46617720522](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46617720522) — Python checks and production render integration passed.
  - [Supabase isolated migration/RLS #46617720628](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46617720628) — empty-database migration replay, PKCE concurrency, two-user workspace RLS, platform variant RLS, scheduled upload lifecycle/recovery, privileged ACL, and schema/function lint passed.
  - [Graphify Windows validation #46617720659](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46617720659) — success.
- Latest documentation-only HEAD `3da0ee0...` also has UI/runtime, Shorts runtime, and Graphify workflows successful; its Supabase workflow was still running when this record was prepared. The same application/test tree at `2e06a6...` passed all four workflows.
- PR #11 remains **Draft / Open / Unmerged**. No merge, main write, force-push, history rewrite, Production deployment, paid upgrade, live DB mutation, worker activation, provider upload, or public post has been performed.

### Delivery-session local API safety refinement
- Focused forward-port from PR #20 remains local-runtime-only; PR #20 stays Draft/Open/Unmerged and must not be merged as-is.
- Local Publishing queue reads use GET; the separate local-plan creation control uses POST to the local API and SQLite only. No provider request, upload, publication, state transition, or background delivery worker is enabled.
- The single-session GET response now explicitly includes `network_request_performed=false`, `upload_authorized=false`, and `publish_authorized=false`, matching create/list/summary responses. A regression assertion was added.
- Updated `docs/DELIVERY_SESSION_LOCAL_INTEGRATION.md` to accurately distinguish read-only GET requests from local-only plan creation POST. Hosted mode still rejects non-`/api/hosted/*` application routes.

### Local backup/restore documentation
- Restore implementation still uses AES-256-GCM/PBKDF2, authenticated archive validation, path confinement, symlink rejection, and non-overwriting extraction.
- POSIX restored files/directories are restricted to 0600/0700. Windows restore inherits the parent directory ACL; the runbook now instructs operators to choose a restricted parent and inspect the resulting ACL with `icacls`. The utility does not claim to rewrite Windows ACL entries.
- Automated round-trip and POSIX permission assertions passed in the application/test suite. No actual Windows host restore has been performed; existing live data and tokens were not replaced.

### OAuth follow-up
- PR #11 already implements and tests the OAuth callback handoff to the requested workspace view, including recovery when the workspace session is missing. The two regression tests passed.
- PR #12's divergent snapshot lacks that handoff and changes `localStorage` to `sessionStorage`; it remains Draft/Open/Unmerged and was not ported because it would regress current behavior and alter session lifetime semantics.

### Remaining external acceptance gates
- Actual Windows host backup/restore against preserved data.
- Hosted signed-in multi-user tenant/RLS E2E using real authenticated sessions.
- Owner-authorized private YouTube test upload.
- TikTok app/creator approval, media URL configuration, and provider E2E.
- Vercel build-rate quota recovery for a new Preview deployment.
- Previously verified Windows/Docker/Ollama/NVENC, 30-output batch, and Google OAuth consent/refresh must not be repeated without regression evidence. The user has no routine action to take; only genuine owner-controlled approval gates may require them.

---

## Authoritative reconciliation — 2026-12-01 (latest verified integration and recovery hardening)

This section supersedes all earlier 2026-12-01 snapshots below. Preserve historical records for audit; do not repeat verified host, OAuth, content-batch, or application-test work without new regression evidence.

### Canonical repository, PR, and exact-head verification
- Canonical repository: `justinhblee-prog/nexus_ai`.
- Integration PR [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11), branch `feat/nexus-user-onboarding-web-oauth-20261127` → `integration/nexus-full-stack-20261127`.
- Latest PR HEAD verified: `4abeea34beda9c5565aec678a1d1e8ddfc7827a3`. Latest application/test changes are in `f31ce8330e0d7b4c10ae178c458c700cb672dcc8`; later commits in this exact tree are documentation/CLI-help-only.
- All four required workflows completed **SUCCESS on exact PR HEAD `4abeea34...`**:
  - [NEXUS UI and runtime validation #46614734388](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46614734388) — **793 tests ran, 2 skipped; suite OK**, browser interactions and desktop/mobile screenshot step passed, production runtime image built and real MP4 rendered/inspected.
  - [Shorts runtime checks #46614734446](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46614734446) — Python checks and production render integration passed.
  - [Supabase local migration validation #46614735636](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46614735636) — isolated empty-database migration replay, PKCE concurrency, two-user workspace RLS, platform-variant RLS, scheduled-upload lifecycle/recovery, privileged ACL, and schema/function lint passed.
  - [Graphify Windows validation #46614734602](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46614734602) — success.
- PR #11 remains **Draft / Open / Unmerged**. No main write, merge, force-push, history rewrite, Production deployment, paid upgrade, live DB mutation, worker activation, provider upload, or public post has been performed.

### PR #20 delivery-session feature — focused forward-port completed
- PR [#20](https://github.com/justinhblee-prog/nexus_ai/pull/20) remains Draft/Open/Unmerged on a divergent engine base; do not merge it as-is.
- Forward-ported provider-neutral local modules: `platform_delivery_state.py`, `platform_delivery_store.py`, `platform_delivery_preflight.py`, and state/store/preflight/API/UI regression tests.
- Integrated local SQLite schema initialization, immutable media SHA-256 binding, idempotent plan creation, bounded keyset pagination, state summary, single-session read, and startup reconciliation that invalidates a planned session if its job/output file is missing or its media digest changes.
- Added Publishing workspace queue visibility, manual refresh, and local plan creation for the selected Review job after platform and destination ID are supplied. Only jobs in `최종컨펌 대기` with a real file inside local `output/` are eligible.
- Hosted mode continues to reject non-`/api/hosted/*` application routes. This local SQLite queue is not a hosted tenant API and does not expose local data to hosted workspaces.
- No provider credentials, network requests, uploads, publication, automatic retry, background delivery worker, or hosted Supabase delivery table/RLS was added. The API/UI maintain `network_request_performed=false`, `upload_authorized=false`, and `publish_authorized=false`.
- Implementation boundary and feature details: `docs/DELIVERY_SESSION_LOCAL_INTEGRATION.md`.

### Local backup/restore security hardening
- Reviewed `scripts/nexus_backup.py` and `docs/LOCAL_BACKUP_RECOVERY.md`. Existing AES-256-GCM/PBKDF2 encryption, authenticated archive validation, SQLite online snapshot, path confinement, symlink rejection, and non-overwriting restore behavior remain in place.
- Hardened restore output permissions: POSIX restored files are set to 0600 and directories/root to 0700, preventing OAuth tokens, client secrets, and the SQLite database from inheriting world-readable defaults. On Windows, restored data inherits the destination parent directory's Windows ACL; the code does not claim to configure Windows ACLs.
- Added POSIX permission assertions to `tests/test_nexus_backup.py`; the encrypted backup/restore round-trip test still passes. CLI help now accurately states that restore requires a new, non-existent destination.
- This remains synthetic automated verification only. No real Windows host backup or restore was performed; preserve existing host data and tokens until a separately controlled restore review is authorized.

### PR #12 OAuth follow-up — held out because it regresses the current handoff
- PR #12 remains Draft/Open/Unmerged and is not merged or ported.
- Canonical PR #11 already implements and tests the complete OAuth return handoff: the authenticated signup gateway forwards validated YouTube/TikTok status plus an allowlisted destination view to `/`; the workspace consumes the return status, navigates to Studio/Publishing, and removes callback query parameters. If the workspace session is missing, the workspace returns the allowlisted status/view to signup, where explicit recovery messages are shown.
- The PR #11 contract tests `test_youtube_oauth_return_is_forwarded_to_studio_instead_of_lost_at_signup_gateway` and `test_oauth_return_status_survives_missing_workspace_session` both passed in the exact-head CI run above.
- PR #12's `signup.html` snapshot lacks the callback-forwarding block and locally consumes/clears the OAuth status instead; its test file also omits the existing callback-handoff regression coverage. Porting it would regress the current behavior. Its proposed `localStorage` → `sessionStorage` change also alters browser-session lifetime and requires a separate security/product decision.
- No OAuth callback implementation is currently required on PR #11. Keep PR #12 separate and do not blindly cherry-pick or merge its divergent branch.

### Remaining external acceptance gates and user effort
- Previously verified Windows/Docker/Ollama/NVENC, 30-output batch, and Google OAuth consent/refresh remain complete; do not ask the user to repeat them.
- Still external/unverified: private YouTube test upload owner consent; TikTok app/creator approval and provider E2E; actual Windows host backup/restore against preserved data; hosted signed-in multi-user tenant/RLS E2E; Vercel deployment build-rate quota.
- No live Supabase migration, real account upload, public post, worker activation, paid upgrade, or Production deployment is authorized.
- The user has no routine action to take. Request owner-controlled approval only when an actual external acceptance gate is reached.

---

## Authoritative reconciliation — 2026-12-01 (latest PR #20 forward-port)

This section supersedes the earlier 2026-12-01 status snapshots below. Preserve historical records for audit; do not repeat verified host, OAuth, content-batch, or application-test work without new regression evidence.

### Canonical repository, PR, and exact application/test verification
- Canonical repository: `justinhblee-prog/nexus_ai`.
- Integration PR [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11), branch `feat/nexus-user-onboarding-web-oauth-20261127` → `integration/nexus-full-stack-20261127`.
- Exact application/test HEAD: `83761e3fe5a820335c4a62713ad2f4e9e8985ddd`. This SHA includes the local delivery-session API, Publishing UI controls, and regression tests.
- All four required workflows completed **SUCCESS on this exact application/test HEAD**:
  - [NEXUS UI and runtime validation #46613372581](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46613372581) — **793 tests ran, 2 skipped; suite OK**, production runtime image built and real MP4 rendered/inspected.
  - [Shorts runtime checks #46613372580](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46613372580) — Python checks and production render integration passed.
  - [Supabase local migration validation #46613372555](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46613372555) — isolated empty-database migration replay, PKCE concurrency, two-user workspace RLS, platform-variant RLS, scheduled-upload lifecycle/recovery, privileged ACL, and schema/function lint passed.
  - [Graphify Windows validation #46613372541](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46613372541) — success.
- The subsequent commits update only delivery integration documentation and this work ledger; do not mislabel those documentation-only commits as new application/test changes. The exact validated application/test HEAD remains `83761e3...`.
- PR #11 must remain **Draft / Open / Unmerged**. No main write, merge, force-push, history rewrite, Production deployment, paid upgrade, live DB mutation, worker activation, provider upload, or public post has been performed.

### PR #20 local delivery-session feature — focused forward-port completed
- PR [#20](https://github.com/justinhblee-prog/nexus_ai/pull/20) remains Draft/Open/Unmerged on its divergent engine base; do not merge it as-is.
- Forward-ported the provider-neutral local slice into PR #11: `platform_delivery_state.py`, `platform_delivery_store.py`, `platform_delivery_preflight.py`, and associated state/store/preflight/API tests.
- Integrated local SQLite schema initialization, immutable media SHA-256 binding, idempotent plan creation, bounded keyset pagination, state summary, single-session read, and startup reconciliation that invalidates a planned session if its job/output file is missing or its media digest changes.
- Added Publishing workspace queue visibility and manual refresh. The UI can create a **local plan only** for the selected Review job, after a platform and destination ID are supplied. The API accepts only jobs in `최종컨펌 대기` with a real media file inside local `output/`.
- The local delivery endpoints are not hosted tenant APIs. Hosted mode continues to reject non-`/api/hosted/*` application routes; no SQLite delivery data is exposed to hosted workspaces.
- This integration is strictly plan/read-only state management. No provider credentials, network requests, uploads, publication, automatic retry, background delivery worker, or hosted Supabase delivery table/RLS was added. API/UI responses preserve `network_request_performed=false`, `upload_authorized=false`, and `publish_authorized=false`.
- Detail and verified acceptance evidence: `docs/DELIVERY_SESSION_LOCAL_INTEGRATION.md`.

### PR #12 OAuth follow-up — held out pending correction
- PR #12 remains Draft/Open/Unmerged and is not merged or ported.
- Its test expectations for forwarding OAuth callback state to the workspace do not match the branch's current `signup.html` implementation, which consumes the callback status locally and clears the query. Its proposed `localStorage` → `sessionStorage` change also alters browser-session lifetime and requires an explicit security/product decision.
- Implement a complete OAuth callback handoff on PR #11 with regression tests before reconsidering this follow-up; do not blindly cherry-pick or merge its divergent branch.

### Remaining external acceptance gates and user effort
- Previously verified Windows/Docker/Ollama/NVENC, 30-output batch, and Google OAuth consent/refresh remain complete; do not ask the user to repeat them.
- Still external/unverified: private YouTube test upload owner consent; TikTok app/creator approval and provider E2E; actual Windows host backup/restore against preserved data; hosted signed-in multi-user tenant/RLS E2E; Vercel deployment quota limitation.
- No live Supabase migration, real account upload, public post, worker activation, paid upgrade, or Production deployment is authorized.
- The user has no routine action to take. Request owner-controlled approval only when an actual external acceptance gate is reached.

---

## Authoritative reconciliation — 2026-12-01 (KST, follow-up review)

This newest section supersedes the earlier 2026-12-01 reconciliation below. Historical records remain for audit; do not repeat verified host/engine/OAuth/content-batch work without new regression evidence.

### Canonical PR and latest exact-head CI
- Canonical repository: `justinhblee-prog/nexus_ai`; integration PR [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11), branch `feat/nexus-user-onboarding-web-oauth-20261127` → `integration/nexus-full-stack-20261127`.
- PR #11 verified **Draft / Open / Unmerged**, HEAD `ea0f21a488fecdb6b82a968623869f5b73d0cdd1`. Latest commit updates only this ledger; no app/runtime files changed in that commit.
- All four workflows completed **SUCCESS on this exact HEAD**:
  - [NEXUS UI and runtime validation #46609456940](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46609456940)
  - [Shorts runtime checks #46609456900](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46609456900)
  - [Supabase local migration validation #46609457107](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46609457107)
  - [Graphify Local Knowledge Graph Validation #46609456938](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46609456938)
- No merge, main write, force-push, history rewrite, Production deployment, paid upgrade, live DB mutation, worker activation, provider upload, or public post was performed.

### PR #12 signup/OAuth follow-up — reviewed, not ported
- PR [#12](https://github.com/justinhblee-prog/nexus_ai/pull/12) remains Draft / Open / Unmerged at HEAD `c3ccd04ccd22dcdc3c414e1669703e3ef7357282`; it is three commits ahead and 916 commits behind PR #11's branch (diverged).
- Its only changed files are `signup.html` and `tests/test_signup_page.py`.
- The test-only OAuth-return expectations assert callback-query forwarding from signup to workspace, but the corresponding callback-forwarding implementation is absent from PR #12's `signup.html` (the page currently consumes `youtube` / `tiktok` status locally and clears the query). Therefore the branch's added tests and implementation are not aligned; do not merge or blindly port it.
- PR #12 also changes Supabase browser auth persistence from `localStorage` to `sessionStorage`. This is a meaningful session-lifetime/security behavior change, not an automatic bug fix; keep PR #11's current behavior until a deliberate product/security decision and end-to-end regression coverage justify changing it.
- Decision: no PR #12 code was ported. Required follow-up is to implement and test a complete OAuth callback handoff (including missing-session return and valid workspace navigation) on the current PR #11 base, while explicitly deciding the intended browser session persistence policy.

### PR #20 delivery-session track — current source reconciliation
- PR [#20](https://github.com/justinhblee-prog/nexus_ai/pull/20) remains Draft / Open / Unmerged on a divergent feature base. Current comparison against PR #11 shows 428 commits ahead and 1,733 behind; do not merge it wholesale or rewrite either branch.
- The older statement that delivery-session files and API routes were absent from PR #11 is superseded. Current PR #11 source contains `platform_delivery_state.py`, `platform_delivery_store.py`, `platform_delivery_preflight.py`, API plan creation/read/list/summary endpoints, startup reconciliation of planned sessions against job and media SHA-256 integrity, and associated tests.
- Current PR #11 source also contains MoviePy-bundled FFmpeg detection, NVENC/CPU selection and fallback, the 30-output harness/benchmark, subtitle layout, visual/media QA, and regression tests. The owner-verified Windows 30/30 run remains closed and was not repeated.
- Exact PR #11 source-head CI at `bac53b9bf2320720a418149bafcca8ee768cc615` passed NEXUS UI/runtime `46642520678`, Shorts runtime `46642520768`, isolated Supabase `46642520774`, and Graphify Windows `46642520701`.
- Decision: scoped ENG-001 functionality is VERIFIED in PR #11. Keep PR #20 Draft/Open/Unmerged; only reopen for a demonstrably new, non-duplicated feature or regression. No wholesale cherry-pick is needed.

### Current acceptance boundary
- Local Windows/Docker/Ollama/NVENC and 30-output batch results, Google OAuth consent/refresh, and prior application test coverage remain verified as recorded below; do not ask the user to repeat them.
- Remaining external gates are unchanged: private YouTube test upload consent, TikTok app/creator approval and provider E2E, real host backup/restore against preserved data, and hosted signed-in multi-user tenant/RLS E2E. No live Supabase migration or production-side mutation is authorized by this ledger.
- The user has no routine manual task at this point. Ask only if a genuine owner-controlled external approval is reached.

---

## Authoritative reconciliation — 2026-12-01 (KST)

This section supersedes all older snapshots below. Preserve historical records for audit; never reopen a VERIFIED item without new regression evidence.

### Canonical source and exact-head verification
- Repository: `justinhblee-prog/nexus_ai`.
- Integration PR: [#11](https://github.com/justinhblee-prog/nexus_ai/pull/11), branch `feat/nexus-user-onboarding-web-oauth-20261127` → `integration/nexus-full-stack-20261127`.
- PR #11 is **Draft / Open / Unmerged**. Current PR HEAD: `a983978efb83294c0c1d5efc443e766327404c96`; latest application/test HEAD: `be11102a71380391bb702ff7c05a6037a28d3d19`. The PR HEAD after that application/test SHA changes only `docs/PROJECT_HANDOVER_CURRENT.md`.
- Exact application/test HEAD passed all four required workflows: [NEXUS UI/runtime #46607186517](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186517), [Shorts runtime #46607186521](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186521), [isolated Supabase #46607186536](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186536), [Graphify Windows validation #46607186538](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46607186538).
- All four PR-triggered workflows also completed **SUCCESS on the current documentation-only PR HEAD** `a983978...`: Graphify #46607853452, NEXUS UI/runtime #46607853514, Supabase #46607853406, Shorts runtime #46607853420. No application/test change occurred after the validated application/test HEAD.
- PR #11 currently reports 221 changed files. No merge, main write, force-push, history rewrite, Production deployment, paid upgrade, live DB mutation, worker activation, provider upload, or public post has been performed.

### Windows host and engine acceptance — VERIFIED; do not repeat
- Windows 11; Docker Desktop 29.9.3 / Compose 5.7.0; RTX 3070; NVIDIA driver 621.40 / CUDA 13.5; FFmpeg 9.1 with `h264_nvenc`; Ollama 0.40.17 / `qwen2.5-coder:7b`.
- Real Ollama inference returned `NEXUS_LOCAL_INFERENCE_OK`; real NVENC H.264 1280×720 / 30fps / 3s encode passed (1,052,246 bytes); relevant NEXUS Docker containers were observed running/healthy.
- Full local 13-master + 17-platform-adaptation content batch: **30 successful / 0 failed in 397.609 seconds (~271.6 outputs/hour)**. Report: `output\\content-batch-30\\content-batch-report.json`. Strict Ollama output validation, sentence normalization, bounded regeneration and duplicate checks were applied before the successful run. This run used `--allow-cloud-tts`; Edge TTS/gTTS transmitted script text to external TTS services. No provider upload or public post occurred.
- Separate synthetic FFmpeg/NVENC benchmark: **30/30 clips passed in 14.275 seconds** (~7,565.91 clips/hour); this is encoder-only and not full content-production throughput.
- The local batch runner, script-quality/factuality pipeline, platform metadata, enhanced QA, safe subtitle layout, visual review and tests are ported into PR #11 and exact-head CI verified. Do not ask for another batch, inference, Docker, or NVENC run absent a new reproducible regression.
- Google OAuth consent and account authentication are complete. Real Windows refresh succeeded on 2026-12-01 with the required upload/read-only scopes. Do not request reauthentication absent a provider-confirmed invalidation.

### Integrated product and supporting tracks
- PR #11 includes the SaaS onboarding/workspace, hosted auth, analytics snapshots, trends/topic queue, content creation, review/approval, scheduling, platform variants, TikTok Creator Inbox foundation, local engine, backup implementation, four visual themes (Spotify/Pinterest/RunwayML/Apple), and independent A/B/C/D layouts.
- Graphify local knowledge-graph implementation is ported into PR #11 and validated by Windows workflow #46607186538; sanitized visualization/report artifact retained 7 days. PR #21 remains Draft/Open/Unmerged and is functionally superseded; do not merge it separately.
- Engine PR [#20](https://github.com/justinhblee-prog/nexus_ai/pull/20) remains Draft/Open/Unmerged on a divergent base. Its scoped rendering/throughput and local delivery-session API/store/queue-visibility functionality is present in PR #11, read-only/plan-only, and does not authorize provider requests or uploads. A 56-path delta review found no missing runtime feature in the reviewed scope; unique branch-only workflow/test/docs artifacts are stale or inconsistent with current app code and must not be ported blindly. Do not merge #20 as-is.
- PR #12 contains a signup-page follow-up and remains Draft/Open/Unmerged; do not merge it separately without checking whether its two-file change is already present in PR #11.

### Hosted Preview and live Supabase — last verified state
- Canonical Vercel Preview: [NEXUS STUDIO PRO Preview](https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/), deployment `dpl_GvsfEYpqMbJ2yEV1nbVqzj6vkXUy`, READY. Root/signup/auth-config returned 200; protected APIs returned 401 without a bearer token as expected. This Preview predates the latest docs-only changes; no newer deployment was produced because the Vercel Hobby build-rate quota was reached. No paid upgrade or Production deployment.
- Live Supabase project `ai_studio` / `lmdhgqfqvfyymfrovaty`, PostgreSQL 17.11: read-only inventory last confirmed 27 applied migrations through `20261129050137`, 43 repository migrations total, 16 unapplied live. Inventory: 2 Auth users, 2 workspaces / memberships, 1 connected YouTube channel, 1 queued/pending/private job without provider video ID, 1 persisted workspace preference, 4 Analytics snapshots. No live migration/data/ACL/auth mutation.
- CI replay of all repository migrations and RLS/security/lifecycle tests is isolated; it does not apply pending migrations to the live project.

### Remaining acceptance — genuinely not verified / externally gated
| Work item | Status | Boundary / evidence required |
|---|---|---|
| Hosted signed-in two-user API/RLS E2E | BLOCKED | Existing live users/workspaces and isolated CI RLS pass; hosted authenticated two-user browser/API proof not yet captured. |
| Real encrypted Windows/OneDrive backup and isolated restore | BLOCKED | Backup code and synthetic round-trip tests pass; actual host data/token restore has not been run. Must preserve source DB and OAuth tokens. |
| YouTube private test upload | BLOCKED | OAuth refresh is valid; no actual provider upload or video ID/privacy confirmation. Requires explicit owner approval and private-only safeguards. |
| TikTok Creator Inbox provider E2E | BLOCKED | Requires TikTok app approval, creator `video.upload` consent, verified media URL configuration and provider-side E2E. Direct Post/`video.publish` remains disabled. |
| Instagram/Facebook/LinkedIn publishing | NOT IMPLEMENTED / DEFERRED | Provider adapters, app reviews, permissions and account-level E2E are not complete. |
| 16 live Supabase migrations | DEFERRED / APPROVAL-GATED | Do not apply without explicit approval; isolated CI is not live authorization. |
| PR #20 full 56-path delta review | VERIFIED | Scoped runtime/store/API/tests are already present in PR #11. The branch-only engine workflow references a missing stale Streamlit test; the branch-only runbook uses older manual backup instructions superseded by `docs/LOCAL_BACKUP_RECOVERY.md`. Do not port stale artifacts or merge #20 wholesale. |

### Mandatory non-repeat and safety rules
- Do not repeat verified Windows Docker/Ollama/NVENC/30-output batch/OAuth/CI/Graphify tasks without new regression evidence.
- Keep all PRs Draft/Open/Unmerged. Never write to main, merge, force-push, rewrite history, or deploy Production.
- No live Supabase migration/data/ACL mutation, hosted worker activation, account deletion, provider upload/public post, paid service/plan/quota, or external SNS registration without explicit authorization.
- Human approval remains required before any content delivery. Keep TTS cloud-transmission disclosure visible when using `--allow-cloud-tts`.
- User should not be asked to rerun completed setup, repeat authentication, copy routine commands, or provide continuation tokens. Ask only for an indispensable external authorization that cannot safely be inferred.

Last reconciled: 2026-12-01 KST. Evidence: exact PR/commit metadata, four exact-head workflows, current project handover, Windows owner-supplied execution report, and read-only live inventory.

---
---

## Historical records — superseded snapshots retained for audit


# NEXUS STUDIO PRO — Development Work Ledger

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
- Read-only live Supabase check confirms PostgreSQL 17.11 and **27 applied migration versions**. Three existing applied migrations now have repository filenames aligned to the exact live versions. Five newer repository migrations remain unapplied and approval-gated; no live history or schema was changed.
- Fresh read-only live inventory: 2 workspaces / 2 memberships; 1 active YouTube channel; 1 Shorts job; 2 Analytics snapshots; 0 Shorts output assets; 0 topic-queue rows; 0 public trend signals/scans. The single job remains `queued / pending / private`, with no output storage key or provider video ID. Do not retry, delete, approve, or upload it automatically.
- Seven consumed legacy YouTube OAuth state rows still retain `code_verifier`. The cleanup migration is already isolated-CI verified, but live cleanup remains approval-gated. Account owner Google OAuth consent and connection remain complete; do not request repeat consent.
- The two Analytics snapshots still match the active YouTube channel; latest provider fetch is `2026-11-29 17:13:24.27117+00 UTC`, with actual values (including 3 subscribers) retained. No replacement/sample metrics were written.
- Supabase security advisor currently reports private-schema RLS-enabled tables without policies, two authenticated SECURITY DEFINER functions previously reviewed as intentional, and leaked-password protection disabled on the Free plan. No ACL/Auth changes or paid upgrade were attempted.
- Validated application/test source head remains `1010b53381e2e6c68ca02b2b1a3c82dd56cda649`; UI/runtime #46292839934 and isolated Supabase #46292839965 are **SUCCESS** on that exact code/test head (467 regression tests; browser/desktop/mobile; production runtime image and MP4 render; PostgreSQL 17.11 migration replay, PKCE two-session consume/clear, tenant RLS, scheduled-upload lifecycle/recovery, ACL assertions and DB lint). The later documentation-only PR head `3a91d0b348ed4ae9ff3dca9760a12d466662b572` also had successful UI/runtime #46293360583 and isolated Supabase #46293360548 runs. The subsequent branch updates are documentation-only; no application, test, or migration files changed after the validated code/test head.
- PR #11 remains Draft/Open/Unmerged. The malformed duplicated text in its description was corrected; the description now explicitly records the migration timestamp drift. Vercel Free deployment quota remains the Preview-refresh blocker until the 24-hour quota window resets; do not upgrade or use Production deployment.
- Remaining hosted acceptance is unchanged: authenticated browser cached-Analytics render, real workspace preference persistence, live trend ingestion, render → QA → human review, private upload and worker health/recovery. Workers remain disabled. Windows Docker/FFmpeg and backup/restore require the user's Windows host. SNS provider registration remains deferred by user.

Last reconciled: 2026-11-30 — live-state and migration-history reconciliation
Repository: `justinhblee-prog/nexus_ai`
Active implementation branch: `feat/nexus-user-onboarding-web-oauth-20261127`
Latest fully validated application/test head: `1010b53381e2e6c68ca02b2b1a3c82dd56cda649`; UI/runtime #46292839934 and isolated Supabase #46292839965 passed. The current PR head contains docs-only reconciliation after this validated application/test head.

## Latest update — 2026-11-30 (security review closure and TikTok account-deletion safeguard)

- Exact validated application/test head: `1010b53381e2e6c68ca02b2b1a3c82dd56cda649`.
- UI/runtime workflow [#46292839934](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46292839934): **SUCCESS** — 467 Python regression tests, browser JavaScript validation, Playwright desktop/mobile checks (four visual themes and independent A/B/C/D layouts), Docker production runtime image, and real MP4 render/inspection.
- Isolated Supabase workflow [#46292839965](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46292839965): **SUCCESS** — full empty-database migration replay; PostgreSQL 17.11 assertion (`server_version_num=170011`); two-session PKCE consumption (exactly one caller receives the verifier and persisted value is cleared); two-user tenant RLS; scheduled-upload due-time/concurrency/cancellation/quarantine/provider-ID recovery; privileged ACL assertions; and DB lint.
- Closed the outstanding PR #11 PKCE verifier-retention review thread after confirming the row-lock/consume/clear transaction and the exact PostgreSQL 17.11 concurrency test. Seven legacy consumed PKCE rows remain in live Supabase because the cleanup migration has not been applied there.
- Fixed a separate account-deletion security defect: TikTok refresh-token `invalid_grant` no longer counts as confirmed grant revocation. The worker retains encrypted credentials, blocks the deletion request, and does not proceed to Storage/workspace/Auth deletion. Helper-level and full-worker regression tests are included in the 467 passing tests.
- Live Supabase remains **27/32** migrations. The PKCE cleanup and four schedule/upload migrations are code/isolated-CI verified but not applied live. Hosted workers remain disabled.
- Vercel Preview remains on an older deployment because the Free API deployment quota is exhausted; the four new visual themes are CI-verified but not yet served by the Preview alias. No upgrade or Production deploy.
- PR #11 remains Draft/Open/Unmerged. No live DB mutation, account deletion, worker activation, provider credential change, YouTube upload, paid service, Production deployment, merge, or OAuth re-consent.

## Previous update — 2026-11-30 (PKCE review closure and PostgreSQL 17 assertion)

- Current PR head at this reconciliation: `4576be83528fa51425a7f76362cdaf654b688ac9`. Application/browser-test baseline `123a593e6a9bf5de810e38d856b2ce65d2289d0a` passed UI/runtime workflow [#46291109023](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46291109023) (465 regression tests, desktop/mobile Playwright including four visual themes, Docker runtime image, real MP4 render) and isolated Supabase workflow [#46291108963](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46291108963) (full migration replay, PKCE concurrency, tenant RLS, schedule recovery, ACL checks, DB lint).
- Resolved the outstanding PR #11 review thread on `consume_youtube_oauth_state`: migration `20261129140000_nexus_oauth_pkce_verifier_cleanup.sql` locks the eligible state row, copies the one-time verifier locally, clears the persisted verifier and marks the state consumed in the same transaction, and returns the verifier once. The isolated two-session integration test confirmed exactly one caller receives the verifier and the stored value is NULL.
- Strengthened `supabase/operations/test_oauth_pkce_concurrent_consume.sh` with a PostgreSQL 17 version assertion because the review specifically cited PG17. This latest test-only change is awaiting its new exact-head CI run; do not call the new guard verified until that run passes.
- Current PR #11 remains Draft/Open/Unmerged. Vercel Preview refresh remains blocked by the Free API deployment quota; the current browser alias still serves an older source than the four-theme changes. No upgrade, Production deploy, live DB migration, worker activation, upload, or OAuth re-consent.
- Live Supabase remains 27/32 migrations. The PKCE cleanup migration is code/isolated-CI verified but is still not applied live; seven legacy consumed rows remain a separately approved live cleanup task.

Base: `integration/nexus-full-stack-20261127` (`be7c1c5913c74e0412dd1392bcd0c050cc10ccd4`)

> This ledger supersedes earlier status snapshots. Do not infer current status from historical entries in older handover documents. Follow `DEVELOPMENT_OPERATING_PROCESS.md` before changing code, data, deployments, or task status.

## 1. Product status at a glance

**The SaaS shell and major backend foundations exist, but the end-to-end Shorts product is not complete or release-ready.**

- Google OAuth consent and account authentication were completed by the account owner. One real YouTube connection, one active channel, and one encrypted refresh credential are persisted in live Supabase; do not request repeat consent. Provider token refresh/revocation and Analytics data retrieval remain separate verification items.
- One live Shorts job remains `queued`; it has no rendered asset, provider upload ID, or job event. Hosted render/upload/trend workers remain disabled.
- Live trend signals/scans, saved topics, and Analytics snapshots remain empty.
- The source UI has eight workspace views and four selectable layouts. Exact-head Playwright covers all views, account inventory partial-failure isolation, preferences, job/topic creation, review approve/reject, Analytics refresh/failure recovery, scroll-to-top, desktop/mobile widths, and layout picker rendering.
- Eight desktop view screenshots plus a 390px mobile Dashboard screenshot were captured in exact-head CI artifact #15306459353 and visually inspected. The screenshots use mocked workspace/provider data and a local static test server; they are not the user's hosted Preview or live browser.
- Analytics now persists real provider metrics per workspace channel using the server-only Supabase admin client, checks exact provider channel identity, and reuses a channel-scoped snapshot for 12 hours unless explicit refresh is requested. This is verified at code/test level; no live provider refresh has been performed.
- Stable Preview alias remains behind the latest source because Vercel's Free daily deployment quota returned HTTP 402. No upgrade or Production deployment was attempted.

## 2. Exact source, CI, and deployment evidence

- PR #11 remains Draft / Open / Unmerged. Current source head: `a2beedcc7f2d2abe7d443b5cc661458e2e0bb5ab`; base remains `integration/nexus-full-stack-20261127`.
- Exact-head UI/runtime workflow [#46255679291](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46255679291): **success**.
  - 428 Python regression tests passed.
  - Python 3.12 runtime imports, Python compilation, browser JS syntax, Docker Compose validation, and development governance passed.
  - Playwright passed all eight workspace views, all four layout themes, top-of-view navigation, account inventory partial-failure handling, workspace preferences, Shorts job creation, Discovery topic persistence, approve/reject, explicit Analytics refresh/failure recovery, and honest worker-status display.
  - Mobile checks passed across all eight workspace views at 390px: no horizontal overflow, mobile Operations panels stack correctly, and short pages no longer leave a stretched blank gap below navigation.
  - Artifact [#15307542657](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46255679291/artifacts/15307542657) contains 8 desktop and 8 mobile workspace screenshots; desktop and mobile pages were visually inspected.
  - Production Docker image built; offline vertical MP4 render/inspection passed.
- Exact-head Supabase migration workflow [#46255679313](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46255679313): **success**. All 27 repository migrations replayed from an empty isolated database; privileged ACL assertions and schema lint passed. No live Supabase migration was applied.
- Stable Preview alias [NEXUS Preview](https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/) is READY at deployment `dpl_A2prSCASGHm4MLZCTsDDYFbqVJcj`, commit `3c61019d2f0eef6c40e03066be95c93bdc277bd5`. Preview root and public auth-config returned HTTP 200; root HTML contains all eight workspace views and the Analytics refresh control, with no obsolete `/signup?manage=1` route.
- Current source head `a2beedc` is newer than the deployed Preview. Vercel reports `build-rate-limit` for the current head; wait for the Free quota reset. Do not upgrade or deploy to Production.
- The previous `ModuleNotFoundError: No module named 'google'` belongs to an older deployment. The current READY deployment had no runtime logs in the inspected 30-minute window; real authenticated Analytics refresh remains unverified.
- Live Supabase RLS policies already require `private.has_workspace_role` for authenticated access to channels, jobs, topic queue, preferences, and YouTube connections. The API membership checks are defense-in-depth; no evidence of current cross-tenant data exposure was found.
- Worker UI distinguishes configured enablement from process health: current UI displays disabled workers and `관측 불가` until a real heartbeat exists. It does not claim a worker is healthy merely because an enable flag is set.

## 3. Live Supabase snapshot — read-only

Project: `lmdhgqfqvfyymfrovaty` (Seoul, Free plan). No live mutation was performed during this audit.

| Measure | Current result |
|---|---:|
| Applied migrations | 27 / 27 |
| Auth users / workspaces / memberships | 2 / 2 / 2 |
| Active YouTube connections | 1 |
| Active YouTube channels | 1 |
| Encrypted YouTube refresh credentials | 1 |
| Shorts jobs | 1 |
| Jobs with rendered asset | 0 |
| Jobs with provider upload ID | 0 |
| Saved topics | 0 |
| Shared trend signals / scans | 0 / 0 |
| Analytics snapshots | 0 |
| Job events | 0 |
| Consumed OAuth states still retaining PKCE verifier | 7 |
| Valid unconsumed OAuth states | 0 |
| Workspace preference rows | 1 |

- The existing YouTube connection includes `youtube.readonly`, `youtube.upload`, and `yt-analytics.readonly` scopes. Its stored access-token expiry is in the past; an encrypted refresh credential is present. Analytics code refreshes credentials on demand, but a successful real provider refresh has not yet been observed.
- The one Shorts job is still `queued`, `approval_status=pending`, `privacy_status=private`; it has no output asset and no provider video ID. Do not delete or automatically retry it during this audit.
- OAuth retention: 7 consumed states still have non-null `code_verifier`; 0 valid unconsumed states remain. Remediation needs a new CLI-generated migration and atomic single-use/concurrency tests. Do not edit historical migrations or mutate live state without approval.
- Storage ACL: `anon` has 4 direct grants on `storage.objects`; no anon Storage policies were found. Read-only default-ACL inspection returned 40 anon privilege entries across `public`, `storage`, and `graphql` schemas (owners include `postgres` and `supabase_admin`). These are defense-in-depth findings, not proof of anonymous object access. Secure DBA access and explicit approval are required before changes.
- Supabase Auth leaked-password protection remains disabled. Do not upgrade the Free plan or claim the warning is remediated.
- Health advisor previously reported 0 findings. Two authenticated SECURITY DEFINER warnings were reviewed as intentional, auth-bound application call paths; do not revoke their execution grants without replacing those call paths.

## 4. Work items and acceptance status

Every work item must retain these evidence fields: **acceptance criteria**, **dependencies**, **exact branch + commit SHA**, **exact GitHub Actions run IDs**, and **blocker and next safe action**. Do not mark a task VERIFIED without evidence for its stated acceptance criteria on the exact relevant commit/environment.

Statuses use only: `NOT_STARTED`, `READY`, `IN_PROGRESS`, `BLOCKED`, `IMPLEMENTED_UNVERIFIED`, `VERIFIED`, `DEFERRED_BY_USER`.

| ID | Area | Status | Evidence / acceptance still required |
|---|---|---|---|
| GOV-001 | Development guardrails and PR safety | VERIFIED | Governance guard passed on exact head; keep all PRs Draft/Open/Unmerged |
| GOV-002 | Persistent completion state and anti-repeat controls | VERIFIED | Completion-lock/status-transition rules are in `AGENTS.md` and `docs/DEVELOPMENT_OPERATING_PROCESS.md`; OAUTH-003 is separated as VERIFIED and PR/ledger explicitly prohibit repeat consent. Exact-head UI/runtime run #46262468193 and isolated Supabase run #46262468171 both passed on `0c13cc6f201e66a0caf9c62fe0e6f91f9c1a41b1` (governance check included) |
| CI-001 | Python, browser, Docker and MP4 CI | VERIFIED | Exact-head UI/runtime run #46252062379 and migration run #46252062326 both passed on validated code head |
| AUTH-001 | Signup/login/session/workspace bootstrap | IMPLEMENTED_UNVERIFIED | Hosted auth code and real user/workspace rows exist; full user-visible session and recovery path needs Preview acceptance |
| OAUTH-001 | OAuth provider token refresh/revocation and Analytics provider round-trip | IMPLEMENTED_UNVERIFIED | One connected YouTube account, active channel and encrypted refresh credential exist. Two real Analytics snapshots are saved for that channel; latest provider fetch `2026-11-29 17:13:24.27117+00 UTC`, with returned subscriber count 3. Workspace/channel identity and persistence are verified from read-only live inventory. Reauth-after-revocation and current-Preview visual acceptance remain unverified; no repeat OAuth consent is required |
| OAUTH-003 | Owner-completed Google OAuth consent and YouTube connection persistence | VERIFIED | Account owner completed Google consent/authentication; live state has 1 connection, 1 active channel, 1 encrypted refresh credential. Supabase request logs: OAuth state create HTTP 204 (2026-11-29 01:34:52 UTC), consume HTTP 200 (01:35:05), encrypted credential store HTTP 204 (01:35:08), credential read HTTP 200 (08:30:08). No repeat consent required unless a new provider error explicitly demands it |
| OAUTH-004 | Google refresh-token error classification and persistent connection state | VERIFIED | api_server.py classifies invalid_grant as reauth_required, persists youtube_connections.status=reauth_required, includes that state on later reads, bypasses cached connected metrics after revocation, and avoids logging token material. Exact-head 431-test regression suite and UI/runtime CI passed; workspace-scoped PATCH and snapshot-write adapter tests passed. Live Google refresh was not invoked and consent was not repeated |
| OAUTH-002 | PKCE verifier retention cleanup | VERIFIED | Migration 20261129140000 locks the OAuth state row, returns the verifier once from a local variable, clears the persisted copy in the same transaction, and clears previously consumed/expired legacy rows. Exact-head isolated Supabase CI #46266820637 passed empty-database replay, a real two-session concurrent consume test (exactly one caller received the verifier), ACL checks and DB lint. Static regression test also passed in UI/runtime CI #46266820619. Live database cleanup/application remains intentionally unapplied and requires separate approval |
| TENANT-001 | Multi-user tenant isolation | VERIFIED | Added isolated Supabase test with two synthetic auth users and two workspaces. Exact-head Supabase CI #46266820637 confirmed each user sees only its own workspace_members row and shorts_channels row; both foreign-workspace queries return zero rows. This validates RLS policies without reading or changing the two existing live users/workspaces |
| TENANT-002 | API-layer workspace membership defense-in-depth | VERIFIED | Exact source head `59d199c6eb3a8703a38bcf19f67521365b4c0ad1`; regression test step in UI/runtime run #46253762435 passed; 11 workspace-scoped read/write/preview routes reject non-members before resource access or signed URL issuance |
| OPS-002 | Worker activation and health visibility | VERIFIED | Exact-head #46255679291 verifies render/upload/trend/account-deletion flags are displayed separately from process health; unknown heartbeat state is shown as `관측 불가`, never falsely `정상` |
| MOBILE-001 | All-view mobile layout and short-page navigation spacing | VERIFIED | Exact-head #46255679291 checks all 8 views at 390px; Operations/global theme grids stack, all views avoid horizontal overflow, and short Review page has no stretched blank gap |
| CI-002 | Latest source-head full validation | VERIFIED | Historical CI snapshot; superseded by CI-003 exact application/test head validation below |
| CI-003 | Exact PR #11 application/test validation | VERIFIED | Application/test head `eaf013a17c004f5611f968b0d7dbb0a2bc959010`; NEXUS UI/runtime #46373617679 (657 regression tests, Playwright, screenshots, Docker, 3 MP4 integrations), Shorts runtime #46373617765, and isolated Supabase #46373618299 (43 migrations, RLS, retry integration, scheduled upload recovery, ACL, DB lint) all succeeded |
| VAR-001 | Failed platform-variant retry and recovery | VERIFIED | Same exact application/test head; API/UI regression tests and isolated PostgreSQL test verify editor-only retry, atomic failed→queued transition, parent requeue, attempt-window reset, audit event, successful sibling preservation, and rejection of non-retryable/approved states |
| UI-001 | Eight-view workspace source UI and responsive layouts | VERIFIED | Exact-head #46255679291: all eight views, four themes, 8 desktop + 8 mobile screenshots, mobile no-overflow and scroll-to-top assertions passed; screenshots are fixture-driven |
| UI-002 | Workspace-native social account management | IMPLEMENTED_UNVERIFIED | Exact-head #46252062379 verifies platform/connection/channel requests and partial-failure resilience with fixtures; real hosted display still needs Preview verification |
| UI-RESP-001 | Layout picker and mobile navigation visual defects | VERIFIED | Exact-head #46252062379 captured and passed 2-column desktop / 1-column mobile layout picker, single-line mobile brand and no-overflow assertions |
| TEST-001 | Playwright hosted-flow fixture correctness | VERIFIED | Exact-head #46252062379 passes API request-method, preferences, create/topic, and approve/reject response assertions after correcting Playwright method/context misuse |
| PREF-001 | Workspace appearance preferences | IMPLEMENTED_UNVERIFIED | Preference API/migration and tests pass; one live preference row exists; cross-device user acceptance not observed |
| DISC-001 | Trend discovery and saved-topic queue | IMPLEMENTED_UNVERIFIED | API/store/worker code exists; live signals, scans and saved topics are all 0; trend worker is disabled |
| PIPE-001 | Create → render → QA pipeline | IMPLEMENTED_UNVERIFIED | Mocked worker lifecycle E2E passes in #46252062379; one live job is still queued without an asset and hosted render worker is disabled |
| PIPE-E2E-001 | Render → human approval → private upload worker lifecycle | VERIFIED | Exact-head #46252062379 passes mocked stateful lifecycle; upload worker is not eligible before explicit approval and final visibility remains private |
| REV-001 | Human review/approve/reject/audit | IMPLEMENTED_UNVERIFIED | UI approve/reject and worker lifecycle are fixture-tested in #46252062379; no live rendered review item or job event exists |
| PUB-001 | Approved private YouTube upload | IMPLEMENTED_UNVERIFIED | Mocked end-to-end private upload and ambiguity quarantine tests pass in #46252062379; worker disabled, no provider video ID or live upload |
| PUB-002 | Scheduled publishing and due-time worker integration | IMPLEMENTED_UNVERIFIED | Schedule API/UI and SQL due-time claim/lease integration are implemented. Immediate queue excludes all schedule history; due queue enforces approval/private/channel/connection and not-before checks. Isolated PostgreSQL tests for not-before timing, overlapping concurrent claim, cancellation exclusion, ambiguous-outcome quarantine and persisted provider-ID recovery passed on exact head #46277734265. Worker remains disabled and live provider execution is not accepted |
| ANA-001 | Real YouTube Analytics provider refresh | IMPLEMENTED_UNVERIFIED | Two real snapshots exist for the active YouTube channel, latest fetched `2026-11-29 17:13:24.27117+00 UTC`; actual provider values include subscriber count 3. A new refresh on the current source/Preview and sustained refresh-error recovery remain unverified because Vercel Free build-rate limit blocks a current Preview |
| ANA-002 | Analytics snapshot persistence and 12-hour workspace cache | VERIFIED | Exact-head UI/runtime #46373617679: tenant/channel validation, service-role snapshot persistence, non-member denial, cached response, provider-channel identity, and explicit refresh UI flow are covered by regression/Playwright tests. Read-only live inventory confirms two real saved snapshots for the active channel; no live data was modified during this validation |
| ANA-003 | Analytics subscriber KPI correctness | VERIFIED | Exact validated application/test head `eaf013a17c004f5611f968b0d7dbb0a2bc959010`; NEXUS UI/runtime #46373617679 passed 657 regression tests and Playwright. Total subscriber count and net change are distinct; regression requires exactly one total-count card. No schema/API/live data change. |
| OPS-001 | Worker health, retries, observability and recovery | IMPLEMENTED_UNVERIFIED | Operational UI/API foundations exist; live workers are disabled and runtime end-to-end behavior is not verified |
| DB-ACL-001 | Live anonymous/default ACL hardening | BLOCKED | 4 anon Storage grants and 40 default-ACL anon entries; requires secure DBA session and explicit approval |
| AUTH-SEC-001 | Leaked-password protection | BLOCKED | Disabled on current Free plan; no paid upgrade without approval |
| SEC-ADV-001 | Supabase advisor SECURITY DEFINER warnings | REVIEWED_ACCEPTED | Read-only verification: anon cannot execute either public helper; authenticated execution is intentional and both functions check auth.uid(). transfer_workspace_ownership additionally locks workspace and membership rows, verifies caller is current owner, and requires new owner already be admin. 11 private tables have zero anon/authenticated table privileges; RLS-without-policy findings are expected for private tables. No live change required |
| DEPLOY-001 | Latest source Preview deployment | BLOCKED | Exact validated app/test head `eaf013a17c004f5611f968b0d7dbb0a2bc959010` has Vercel `build-rate-limit`; Free-plan quota blocks a current Preview refresh. Do not upgrade or use Production deployment |
| UI-SCREEN-001 | Actual hosted Preview and user-browser visual inspection | BLOCKED | 8 desktop + 8 mobile fixture screenshots were visually inspected and Preview HTML smoke passed; no screenshot of the user's authenticated browser is available, and current source is not yet deployed |
| LOCAL-001 | Windows Docker/FFmpeg/restart/backup/restore | BLOCKED | Requires user's Windows host; do not claim local verification |
| SNS-001 | TikTok/Meta/LinkedIn provider registration and review | DEFERRED_BY_USER | User requested to batch provider registrations and app reviews for a later session |

### Latest verified work — Operations worker-status visibility and mobile layout

- **Tasks:** OPS-002 — expose worker configuration without implying process health; MOBILE-001 — validate all workspace views on mobile.
- **Status:** VERIFIED at source/UI test level; live worker heartbeat/retry/recovery remains tracked separately as OPS-001.
- **Branch / code SHA:** `feat/nexus-user-onboarding-web-oauth-20261127` / `a2beedcc7f2d2abe7d443b5cc661458e2e0bb5ab`.
- **Changed paths:** `workspace.html`, `integration_tests/hosted_oauth_return_smoke.mjs`.
- **Acceptance:** Operations shows render/upload/trend/account-deletion enable flags separately from actual process health; unknown health is labeled `관측 불가`. All eight workspace views render at 390px without horizontal overflow; Operations/global two-column panels stack; short views do not leave a stretched blank gap below navigation.
- **Verification:** exact-head UI/runtime run #46255679291 passed 428 Python tests, Playwright, 8 desktop + 8 mobile screenshots, Docker image build and offline MP4 render/inspection. Screenshot artifact #15307542657 was inspected.
- **Limit:** screenshot/API fixtures do not prove live worker processes are running; current workers remain disabled and no heartbeat was observed.

### Latest verified work — API-layer workspace membership defense-in-depth

- **Task:** TENANT-002 — require verified workspace membership before workspace-scoped API resource access.
- **Status:** VERIFIED at API code/test level; live two-user authenticated E2E remains a separate blocked gate (TENANT-001).
- **Branch / code SHA:** `feat/nexus-user-onboarding-web-oauth-20261127` / `59d199c6eb3a8703a38bcf19f67521365b4c0ad1`.
- **Changed paths:** `api_server.py`, `tests/test_api_sessions.py`, `tests/test_hosted_topic_queue_api.py`, `tests/test_hosted_workspace_preferences_api.py`.
- **Acceptance:** explicit membership check runs before channel/job lists, topic queue reads/writes, preferences reads/writes, overview counts, job creation, YouTube connection inventory, and service-role signed preview URL issuance. Non-members receive 404 before protected resource access.
- **Verification:** regression test step passed in exact-head UI/runtime run #46253762435; isolated 27-migration workflow #46253762439 passed; Docker/MP4 render integration in #46253762435 passed. Browser automation install remains pending.
- **Live RLS review:** Supabase already enforces membership through `private.has_workspace_role` policies on these tables. This change adds an application-level second gate; no live database changes were made.

### Latest verified work — Analytics snapshot lifecycle

- **Task:** ANA-002 — persist real provider metrics per workspace channel and serve a recent cache until explicit refresh.
- **Status:** VERIFIED at code/test level; real provider execution is tracked separately as ANA-001.
- **Branch / code SHA:** `feat/nexus-user-onboarding-web-oauth-20261127` / `410db6b16a43a0fdc84b43634c6d80437af3b7b7`.
- **Changed paths:** `api_server.py`, `supabase_admin.py`, `tests/test_api_sessions.py`, `tests/test_supabase_admin.py`.
- **Acceptance:** workspace membership is checked before connection/snapshot reads; metrics are associated only with the exact connected provider channel ID; snapshots are written through the server-only Supabase admin client; a workspace/channel-scoped snapshot younger than 12 hours is reused for ordinary reads; explicit `refresh=true` bypasses the cache; mismatched provider-channel IDs invalidate cache reuse.
- **Verification:** UI/runtime run #46252062379 (427 Python tests; Playwright smoke; production container build and offline MP4 integration) and migration run #46252062326 both succeeded on this exact code SHA.
- **Live state:** no real Analytics refresh was triggered by this audit; live `shorts_analytics_snapshots` remains 0 rows, one queued job remains queued, and no render/upload side effect occurred.
- **Next:** when the latest code is available in Preview, use the already-connected Google account to perform one explicit Analytics refresh, verify snapshot creation and a subsequent cache read. Do not ask for another OAuth consent unless Google explicitly returns reauthorization-required.

## 5. Pull-request and branch organization

All listed PRs remain Draft/Open/Unmerged. Do not close, merge, rebase, or rewrite them without explicit direction.

- PR #1: `fix/shorts-runtime-security-bootstrap` → `main` (foundation).
- PR #6: `feat/backend-followup-orchestration` → PR #1 branch.
- PR #7: `fix/nexus-passwordless-local-default` → PR #1 branch.
- PR #5: `feat/nexus-workspace-ui-four-layouts` → PR #6 branch.
- PR #8: `integration/nexus-ui-backend-20261127` → PR #6 branch.
- PR #9: `integration/nexus-local-access-policy-20261127` → PR #6 branch.
- PR #10: `integration/nexus-full-stack-20261127` → PR #6 branch.
- PR #11: `feat/nexus-user-onboarding-web-oauth-20261127` → PR #10 branch; current active implementation branch.
- PR #12: `fix/youtube-connected-next-step-20261129` → PR #11 branch. Its recorded base SHA is older than current PR #11 head. **Leave PR #12 untouched** per user instruction; assess/rebase only in a separately authorized task.

Several stacked PRs intentionally touch common paths (`api_server.py`, `index.html`, `docker-compose.yml`, `tests/test_api_sessions.py`). Treat them as a dependency chain, not independent merge candidates. Use PR #11 as the current hosted SaaS integration branch; do not duplicate features on PR #5/#8/#9/#10.

## 6. Execution order

1. **Deploy/verify gate:** wait for the Free Preview deployment quota reset; deploy exact source head to Preview only; inspect actual desktop/mobile screen and run authenticated read-only API checks. No Production deployment.
2. **Runtime dependency and dashboard resilience:** keep the Google dependency smoke test and optional-data failure isolation; verify Analytics refresh and topic-queue requests on the updated Preview.
3. **Core product pipeline:** diagnose why the existing queued job has not rendered; only after an authorized Preview worker test environment is safe, verify job claim → render → QA → private asset → review_pending. Do not activate live workers automatically.
4. **Review and private publishing:** exercise owner/admin approval/rejection and audit trail; private upload only after explicit approval and designated test channel.
5. **Discovery/Analytics/Operations:** verify fresh trend ingestion, saved-topic persistence, real YouTube Analytics refresh, worker health/retry/recovery.
6. **Security:** prepare CLI-generated PKCE retention migration and DBA ACL hardening plan; no live DDL/ACL/Auth changes without explicit approval.
7. **Release acceptance:** tenant isolation, Windows runtime/recovery, and actual screenshot-based visual review; keep SNS registrations deferred.

## 7. Non-negotiable safety boundaries

- PRs remain Draft/Open/Unmerged; no main push, merge, force-push, history rewrite, or Production deployment.
- No live DB migration/data mutation, Auth/ACL change, worker activation, account deletion, or upload without explicit approval.
- YouTube upload remains private-only and human-approved.
- No paid API, infrastructure, plan, quota upgrade, or paid restoration.
- Do not ask the user to repeat a completed Google setup or consent unless the UI explicitly requests reauthorization.
- Never report CI mocks, static HTML, or a READY deployment as proof of real provider/browser/device behavior.


## Superseding state reconciliation — 2026-11-29 12:20 UTC

This section is authoritative over older narrative entries in this ledger and PR description when they conflict.

### Current source and validation baseline before this governance-only change
- Repository: `justinhblee-prog/nexus_ai`; active branch: `feat/nexus-user-onboarding-web-oauth-20261127`; PR #11 was Draft/Open/Unmerged.
- Exact pre-change PR head: `b255beef1a0269f1104b0e3615c67cf36be7029b`.
- UI/runtime Actions [#46260668650](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46260668650) and isolated Supabase migration Actions [#46260668647](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46260668647) both completed successfully on that exact head.
- Preview deployment `dpl_44ttT9rPYkmfKzrECvQp2yUkisQ5` was READY on the exact pre-change head. Production was not touched.
- PR #11 remains the only active integration branch for this work. Keep it Draft/Open/Unmerged.

### Google OAuth completion — CLOSED / VERIFIED
- The account owner already completed Google OAuth consent and account authentication. This is a completed user action, not a pending request.
- Live Supabase contains one YouTube connection, one active channel, and one encrypted refresh credential.
- Provider request logs show OAuth state creation (HTTP 204), one-time state consumption (HTTP 200), encrypted credential persistence (HTTP 204), and later credential read (HTTP 200), with timestamps recorded in OAUTH-003 above.
- Therefore interactive consent, callback state consumption, and connection/credential persistence are closed as completed. Do not ask the user to repeat Google consent or account authentication.
- Separate unfinished work remains: actual refresh-token rotation/revocation and a real YouTube Analytics refresh/snapshot. These are provider-runtime tasks, not OAuth consent tasks.
- Seven consumed/expired OAuth rows retaining PKCE verifiers remain a distinct data-minimization task (OAUTH-002). No live cleanup has been applied.

### Completion-lock implementation
- Added persistent rules to `AGENTS.md` and `docs/DEVELOPMENT_OPERATING_PROCESS.md`: verified tasks cannot be reopened without concrete regression/invalidated evidence/changed acceptance; empty recent logs and new conversations do not qualify.
- Split the OAuth outcome into OAUTH-003 (consent + connection persistence, VERIFIED) and OAUTH-001 (provider refresh/revocation/Analytics, still unverified), preventing a broad incomplete task from making completed consent appear pending.
- GOV-002 remains IN_PROGRESS until the governance checks pass on the resulting exact PR head. Do not mark it complete from documentation presence alone.

### Next safe work
1. Validate this documentation/governance change on the resulting exact PR head.
2. Continue with the highest-priority unfinished safe work; do not repeat OAuth consent.
3. Keep live Supabase read-only unless a separately specified maintenance action is explicitly approved. Do not perform privileged ACL/DB/Auth changes, worker activation, account deletion, or uploads.


### GOV-002 verification — 2026-11-29
- **Status:** VERIFIED.
- **Validated governance head:** `0c13cc6f201e66a0caf9c62fe0e6f91f9c1a41b1`.
- **UI/runtime:** [run #46262468193](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46262468193) — success; includes the repository development-governance check, regression/browser validation, production image build, and real offline MP4 render/inspection.
- **Supabase migration validation:** [run #46262468171](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46262468171) — success; isolated local stack, migration replay, privileged ACL assertions, and schema lint.
- PR #11 remained Draft/Open/Unmerged. No live Supabase mutation or Production deployment occurred.


### OAUTH-004 implementation note — 2026-11-29
- A code-path review found that Google's google.auth.exceptions.RefreshError was caught by the generic Analytics exception handler. Consequently, a revoked/expired refresh token returning invalid_grant could be shown as a generic provider error rather than a clear reauthorization requirement.
- Updated api_server.py to classify invalid_grant (and explicit expired/revoked refresh-token messages) as reauth_required; other refresh errors remain error. No token or exception payload is logged.
- Added a regression contract in tests/test_hosted_analytics_api.py.
- This is a code-path fix only. Live token refresh was not executed; the user's already-completed Google consent is unchanged and must not be repeated unless Google explicitly requires it.


### Live read-only security and Analytics reconciliation — 2026-11-29
- Live YouTube state: 1 connected account, 1 active channel, 1 encrypted refresh credential, both required read-only scopes present, 0 saved Analytics snapshots, and 7 consumed OAuth states still retaining PKCE verifier.
- Analytics route already fetches the provider report, validates provider channel identity against the workspace channel, persists snapshots, and serves 12-hour cached snapshots. The current absence of snapshots means no successful end-to-end Analytics refresh/persistence has yet been demonstrated.
- Supabase security advisor reports 2 authenticated SECURITY DEFINER warnings. Read-only ACL checks confirm anon EXECUTE=false for both functions; authenticated EXECUTE is intentional. `is_account_deletion_tombstoned()` scopes to `auth.uid()`. `transfer_workspace_ownership()` verifies authenticated current owner, row-locks workspace and membership records, and only allows transfer to an existing admin member.
- All 11 private-schema tables checked have zero anon and authenticated table privileges. RLS-enabled/no-policy notices on those private tables are intentional lockdown, not missing public policies.
- No production database mutation was performed.


### OAUTH-004 exact-head verification — 2026-11-29
- Source head: `22a4235c2e3e60030bb3e0cffbc0e338b039ffc9`.
- UI/runtime run [#46263975396](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46263975396) passed: 431 Python tests, browser checks, all view/theme screenshots (artifact [#15311327330](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46263975396/artifacts/15311327330)), production runtime image, and offline MP4 render/inspection.
- Isolated Supabase migration validation [#46263975472](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46263975472) passed. This replayed repository migrations in an isolated local stack; it did not mutate live Supabase.
- One earlier exact-head run failed only because a source-contract test still asserted the old connected-only filter. Updated the assertion to the new connected/reauth_required filter; the latest exact-head suite passed. No runtime failure remained.
- The live connected account remains `connected`; the invalid_grant path was not forced against the user's real credential. The already-completed Google consent remains valid and untouched.


### PKCE verifier retention remediation implementation — 2026-11-29
- Added `20261129140000_nexus_oauth_pkce_verifier_cleanup.sql`. `consume_youtube_oauth_state` now locks the eligible state row (`FOR UPDATE`), copies callback data into a local record, marks the row consumed and clears the persisted verifier before returning the one-time verifier. A concurrent second consume sees no eligible row after the lock is released.
- The same migration clears verifier values from already-consumed and expired legacy rows, including the 7 previously observed consumed rows.
- RPC remains `SECURITY DEFINER`, empty search path, and `service_role`-only; anon/authenticated/PUBLIC execution is revoked.
- Added `tests/test_oauth_pkce_verifier_cleanup_migration.py` to assert the atomic one-time return, row lock, cleanup, and ACL contract.
- Status is implementation-only until isolated Supabase migration replay and exact-head CI pass. Live Supabase has not been changed; separate approval is required for any production migration.


### Analytics channel isolation guard and PKCE migration CI — 2026-11-29
- Fixed a real Analytics isolation edge case: if Google returns a channel but the workspace has no active channel row matching both the verified provider channel ID and the same connection ID, the API now returns `channel_mismatch` and does not count, expose, or persist those metrics. Previously an empty workspace-channel mapping could still produce a `connected` response with no linked channel ID.
- Added regression test `test_analytics_never_reports_metrics_without_workspace_channel_match`.
- Exact PR-head `9618eb6b0b0a34d879994531c9c5cf42514a8760`: UI/runtime workflow [#46265080761](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46265080761) passed 434 Python tests, browser checks, 20 screenshot captures, production runtime image build and MP4 render/inspection. Supabase workflow [#46265080724](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46265080724) passed full migration replay from empty database, privileged ACL checks, and DB lint.
- PKCE implementation is CI-verified but remains unverified for a concurrent double-consume runtime race. No live migration was applied; 7 old consumed verifier values remain in live DB pending separate approval.
- Analytics live provider refresh/snapshot persistence remains unverified: live DB still has zero Analytics snapshots. No OAuth consent replay was requested or performed.


### Concurrent PKCE consumption verification — 2026-11-29
- Added `supabase/operations/test_oauth_pkce_concurrent_consume.sh` and wired it into `.github/workflows/supabase-local-migrations.yml` immediately after replaying all migrations.
- The isolated test creates a disposable auth user/workspace and fake OAuth state, opens transaction A and consumes the state while holding its row lock, then starts transaction B before A commits. It asserts A alone receives the fixture verifier, B receives no row, and the persisted row is consumed with `code_verifier IS NULL`. Cleanup removes the fixture user and cascaded rows.
- Exact source head `032520e9d5a04f9f9b30f79a86a55a1455caca55`: UI/runtime [#46265843905](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46265843905) passed 434 Python tests, browser validation, screenshots and production-image MP4 render. Supabase [#46265843950](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46265843950) passed the full empty-database migration replay, the two-session concurrency test, privileged ACL checks and database lint.
- OAUTH-002 implementation is now VERIFIED in isolated CI. No live Supabase mutation was made; the 7 legacy consumed verifier values remain until a separately approved production migration.
- OAUTH-001 remains IMPLEMENTED_UNVERIFIED: actual authenticated Preview refresh and Analytics snapshot persistence still require a reachable current Preview deployment and an authenticated request. Existing Google consent is complete; no repeat consent is required.


### Analytics token rotation, snapshot visibility, and tenant RLS verification — 2026-11-29
- After Google `Credentials.refresh`, if Google returns a different refresh token, the server now re-encrypts it using the current token-vault key version and persists it through the service-role credential RPC before further Analytics API calls. Token values are never logged.
- Snapshot persistence errors are no longer silently reported as a fully connected Analytics result: each channel returns `snapshot_persisted`, top-level persistence is `saved`/`partial`, and the overall Analytics status becomes `partial` when persistence fails. Workspace UI distinguishes saved versus failed snapshot state.
- Added `supabase/operations/test_workspace_rls_isolation.sh`: two disposable auth users receive separate workspaces and channels; under each user's authenticated JWT claims, the test asserts one own membership/channel row and zero rows from the other workspace. The script deletes both synthetic users on exit.
- Exact source head `dd35ee76834ba854cf995bc50083d6003eecb4b7`: UI/runtime [#46266820619](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46266820619) passed 436 Python tests, browser verification, screenshot capture, production runtime image and MP4 render. Supabase [#46266820637](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46266820637) passed empty-database migration replay, two-session PKCE consume race, two-user cross-workspace RLS test, privileged ACL assertions and DB lint.
- TENANT-001 is now verified for database RLS using synthetic isolated identities. Existing live user/workspace data was not touched. OAUTH-001 remains unverified only for the actual authenticated Google provider refresh and saved-snapshot round-trip; current Preview is on an older source head and Vercel Free build-rate limit prevents a new deployment.


### Documentation reconciliation and exact-head CI — 2026-11-29 20:00 KST

- PR #11 current source head before this ledger note: `f07d63f1f5c85ca30fbb6cb41f111e467f3b8b03`; branch remains `feat/nexus-user-onboarding-web-oauth-20261127`, Draft/Open/Unmerged.
- Reconciled `docs/BUILD_STATUS.md` to remove contradictory historical status snapshots and make the latest validated implementation head and remaining live-environment blockers explicit.
- Exact-head UI/runtime workflow [#46267529226](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46267529226) completed successfully. The validate job and production-image render integration both passed; the workflow included governance, dependency smoke test, Python regression tests, browser interactions/screenshots, production runtime image, and offline MP4 render/inspection.
- Exact-head isolated Supabase workflow [#46267529228](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46267529228) completed successfully. All repository migrations replayed from an empty local database; concurrent PKCE single-consume, two-user cross-workspace RLS, privileged ACL assertions, and schema lint passed. The local Supabase stack was stopped after validation.
- These are documentation-only changes after the fully validated application/test head `dd35ee76834ba854cf995bc50083d6003eecb4b7`; no application runtime code changed.
- No live Supabase migration, data/ACL/Auth change, worker activation, upload, merge, or Production deployment occurred.
- Remaining release gates are not repository-only tasks: current-source Preview deployment is blocked by Vercel Free build-rate limiting; actual Google Analytics refresh/snapshot round-trip needs the current Preview and existing authenticated account; live PKCE legacy cleanup and ACL remediation need separate explicit approval; Windows runtime/recovery needs the user's Windows host; SNS provider registrations remain deferred by user.


## Exact PR-head reconciliation — 2026-11-29 20:35 KST

This entry supersedes older workflow-status statements above. The current PR head is a documentation-only follow-up after the validated application/test head recorded here; do not describe the documentation commits as independently CI-verified.

- Canonical repository: `justinhblee-prog/nexus_ai`; active branch: `feat/nexus-user-onboarding-web-oauth-20261127`.
- PR #11 current head: `06528e3508d7b4e74ad891a64ed5bcf353e41b54`; base: `integration/nexus-full-stack-20261127`. PR remains Draft/Open/Unmerged.
- Exact-head UI/runtime workflow [#46267912945](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46267912945) completed SUCCESS. The runtime image build, offline MP4 render/inspection, regression validation, browser JS validation, Playwright browser interactions, and screenshot steps all completed successfully.
- Exact-head isolated Supabase workflow [#46267912958](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46267912958) completed SUCCESS. Empty-database migration replay, two-session PKCE concurrent consumption, two-user workspace/channel RLS isolation, privileged ACL assertions, and schema lint all completed successfully.
- These runs are associated with the exact application/test head recorded above. Subsequent commits only update documentation; the latest documentation-only commit has no new Actions run, and its Vercel status is blocked by the Free-plan build-rate limit. The previous entries citing earlier PR heads and runs remain historical only.
- Scheduled publishing remains `NOT_STARTED`: no scheduling API, durable schedule queue, cancellation/reschedule lifecycle, or provider execution path is implemented. Any future implementation must preserve explicit human approval and private-only upload; provider execution remains separately gated.
- Current hosted Preview is not assumed to contain this source head. Do not upgrade Vercel or deploy Production to overcome free-plan quota limits.
- No live Supabase migration/data/ACL/Auth mutation, worker activation, upload, merge, main-branch write, force-push, paid service, or Production deployment was performed.


## Exact-head CI reconciliation — 2026-11-29 22:47 KST

- Re-read live PR #11 and confirmed it targets `integration/nexus-full-stack-20261127`, remains Draft/Open/Unmerged, and uses the canonical repository `justinhblee-prog/nexus_ai`.
- Exact PR head before this documentation-only reconciliation: `06528e3508d7b4e74ad891a64ed5bcf353e41b54`.
- UI/runtime workflow [#46268541982](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46268541982): SUCCESS; both `validate` and `render-integration` jobs completed successfully.
- Isolated Supabase workflow [#46268542018](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46268542018): SUCCESS; the migration replay/lint job completed successfully.
- The previous build-status record referenced an older source head and older workflow IDs. `docs/BUILD_STATUS.md` was reconciled to the exact current validation evidence. This follow-up changes documentation only; it does not change application code, migrations, runtime configuration, live database state, or deployment state.
- Scheduled publishing remains `NOT_STARTED`. Current implementation has no scheduling API, durable schedule queue, cancellation/reschedule lifecycle, or due-time execution path. Do not describe it as implemented. Any future implementation must bind execution to a previously approved job, retain private-only visibility, and require a separate operational enablement gate.
- No live Supabase mutation, worker activation, upload, merge, main-branch write, force-push, paid service, or Production deployment occurred.


## Approval-gated private scheduling control plane — 2026-11-29 23:20 KST

- Added migration `20261129160000_nexus_approved_private_job_schedules.sql` with tenant-scoped `shorts_job_schedules`, a composite workspace/job foreign key, one-active-schedule-per-job unique partial index, due-time lookup index, RLS, and owner/admin mutation policies.
- Database trigger rejects schedule creation unless the job is already `stage=approved`, `approval_status=approved`, and `privacy_status=private`; schedule identity fields are immutable; only active schedules can be moved or cancelled; cancelled records retain audit history.
- Added hosted API routes: list schedules, schedule an approved job, reschedule an active schedule, and cancel an active schedule. Requests require timezone-aware future timestamps within 365 days; only workspace owners/admins may mutate schedules. All responses explicitly return `execution_enabled: false`.
- Added eight API tests covering approval/private-only gating, timezone requirement, owner/admin authorization, reschedule/cancel lifecycle, and stale/cancelled conflict handling. Added migration contract tests for RLS, uniqueness, trigger guards, and no publisher activation.
- Latest application/test head: `211242271bd449de1d84e5bf18e2f2168204e8c0`. UI/runtime workflow [#46269988418](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46269988418) completed SUCCESS; both `validate` and `render-integration` jobs passed, including Python regression tests, browser checks, production image build, and MP4 render/inspection.
- Supabase isolated migration workflow [#46269936456](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46269936456) completed SUCCESS on migration-bearing head `9b6dc14c9217705102e301d86b850cf512b1c510`; the only subsequent application/test commit `21124227` corrected a Python test fixture and did not change migration SQL. Exact-head Supabase workflow [#46269988336](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46269988336) subsequently completed SUCCESS on the same application/test head; the migration replay/lint job passed.
- This is schedule management, not scheduled publishing execution. No due-time worker, lease/claim/retry/idempotency pipeline, provider call, or schedule UI is enabled or implemented. Do not mark the end-to-end scheduled publishing feature complete.
- No live Supabase mutation, worker activation, YouTube upload, merge, main-branch write, force-push, paid service, or Production deployment occurred.


## Publishing schedule UI and exact-head CI — 2026-11-29 23:45 KST

- Added Publishing view controls for scheduling an already-approved private job, listing stored schedules, changing an active schedule time, and cancelling an active schedule. The UI exposes only approved/private jobs, hides schedule creation for non-admin roles, converts local date/time inputs to timezone-aware UTC timestamps, and clearly states that automatic upload remains disabled.
- Publishing metrics now show the count of stored active schedules instead of the obsolete “API not implemented” placeholder.
- Added `tests/test_hosted_schedule_ui_contract.py` for create/list controls, approved/private filtering, owner/admin UI gating, reschedule/cancel API calls, and explicit disclosure that schedule execution is disabled.
- Latest fully validated application/test head: `aa5bd9302c0eb67db281df28fde9a6c77e92ad31`.
- Exact-head UI/runtime workflow [#46270561754](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46270561754): SUCCESS. Both `validate` and `render-integration` jobs passed; regression tests (including the schedule UI contract), browser interactions/screenshots, production runtime image build, and real MP4 render/inspection passed.
- Exact-head isolated Supabase workflow [#46270561730](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46270561730): SUCCESS. Empty-database migration replay and schema lint passed, including the approved/private schedule migration.
- Schedule management UI and API are now implemented and CI-verified. Due-time publisher/worker execution, lease/claim, retry/idempotency, provider upload, and live hosted acceptance remain unimplemented or unverified. No automatic upload is enabled.
- No live Supabase mutation, worker activation, YouTube upload, merge, main-branch write, force-push, paid service, or Production deployment occurred.


### Scheduled upload worker integration tests — 2026-11-30 15:00 KST

- Previously validated source head: `f4f4d0ba418d5713eb91e04b8aa9839baf3cf96a`; UI/runtime [#46271736062](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46271736062) and isolated Supabase [#46271736124](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46271736124) passed on that source.
- Added `supabase/operations/test_due_scheduled_upload_claims.sh`, then wired it into `.github/workflows/supabase-local-migrations.yml`. Validated test head: `f476016ab9f762102c45654052219f8d872756ac`; exact-head Supabase CI [#46277734265](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46277734265) passed.
- The isolated PostgreSQL test creates one synthetic user/workspace and four synthetic approved/private jobs. It asserts not-before timing, one concurrent claimant under an overlapping row lock, cancellation exclusion from both due and immediate queues, quarantine of expired leases without a provider ID, and recovery of an expired lease with a persisted provider ID without a second provider upload.
- The DB schedule execution status follows job transitions through the existing trigger. Ambiguous outcomes without a durable provider video ID become terminal failed/quarantined; a durable provider ID is reclaimed only to finalize the same video.
- These tests do not activate a worker or call YouTube. All test identities are synthetic and cascade-cleaned. Live Supabase remains read-only; PR #11 remains Draft/Open/Unmerged; no merge, main write, force push, Production deployment, paid plan, or provider upload occurred.
- Status: isolated due-time claim/lease/cancellation/quarantine/provider-ID recovery semantics are VERIFIED. Overall `PUB-002` remains `IMPLEMENTED_UNVERIFIED` until hosted provider execution and operational recovery are separately accepted. Live authenticated provider execution and operational activation remain separate approval gates.


### Scheduled upload SQL integration acceptance — 2026-11-30

- Exact validated head: `f476016ab9f762102c45654052219f8d872756ac`.
- UI/runtime workflow [#46277734309](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46277734309): SUCCESS. Regression tests, browser interactions/screenshots, production runtime image and offline MP4 render/inspection passed.
- Isolated Supabase workflow [#46277734265](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46277734265): SUCCESS. Empty-database migration replay, concurrent PKCE consumption, tenant RLS isolation, scheduled-upload SQL integration, privileged ACL assertions and DB lint passed.
- The scheduled-upload SQL test confirms: early jobs are not claimed; overlapping workers yield exactly one claimant; cancelled schedules are excluded from both scheduled and immediate claim paths; an expired lease without a durable provider video ID is quarantined and not automatically retried; an expired lease with a persisted provider video ID can be reclaimed only to finalize that same video.
- CI emitted: `Scheduled upload claims: not-before, single concurrent claim, cancelled exclusion, ambiguous-outcome quarantine, and recorded-provider-ID recovery all passed.`
- Only disposable synthetic user/workspace/job fixtures were used and cleaned up. No live Supabase mutation, worker activation, YouTube upload, Production deployment, merge, main write, force-push, or paid service occurred.
- `PUB-002` remains `IMPLEMENTED_UNVERIFIED` for the complete hosted publishing workflow: live hosted worker health, actual authenticated provider upload, and operational recovery are still separate acceptance gates. No OAuth re-consent is needed or requested.


### Durable provider-video-ID recovery guard — 2026-11-30

- A deeper review found that the immediate-upload claim function's expired-lease sweep could mark a job failed when its attempt count reached the limit, even if YouTube's provider video ID had already been durably recorded. This included scheduled jobs that the immediate queue must otherwise exclude. If the due queue returned no job (for example, because its daily cap or channel eligibility gate blocked it), the immediate-queue fallback could destroy the scheduled job's recovery path.
- Added migration `20261130010000_nexus_preserve_recorded_upload_recovery.sql`. The immediate-queue expiry sweep now only handles expired, unscheduled leases without a provider video ID. Durable provider IDs remain recoverable for finalization; expired ambiguous uploads without a provider ID continue through the explicit quarantine RPC.
- Extended `supabase/operations/test_due_scheduled_upload_claims.sh`: after recording a provider video ID and expiring its lease, the test invokes the immediate-queue fallback, asserts it claims no job and leaves the scheduled job in `uploading` with the same provider ID, then verifies the due queue reclaims and finalizes that exact video without a second provider upload.
- Exact source/test head: `a4081a8a37e087a20a746ff6d0c99cc6a0621d2a`. UI/runtime [#46281188801](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46281188801) **SUCCESS** (regression tests, browser interactions, production runtime image, MP4 render/inspection). Isolated Supabase [#46281188885](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46281188885) **SUCCESS** (empty-database migration replay, PKCE concurrency, tenant RLS, scheduled-upload due-time/retry/quarantine/provider-ID recovery test, privileged ACL checks, DB lint).
- All database tests used the disposable local Supabase stack and synthetic fixtures. No live Supabase mutation, worker activation, YouTube upload, Production deployment, merge, main-branch write, paid service, or OAuth re-consent occurred.
- `PUB-002` remains `IMPLEMENTED_UNVERIFIED` for hosted provider execution and operational recovery. The isolated SQL recovery semantics are verified; live hosted worker health and actual authenticated provider upload remain separate approval-gated acceptance items.


### Atomic daily YouTube upload quota reservation — 2026-11-30

- A concurrency review found that both upload-claim RPCs checked only already-published rows. Two or more workers could therefore claim jobs before any upload finalized and collectively exceed the configured daily cap.
- Added migration `20261130020000_nexus_atomic_upload_daily_cap.sql`. Both scheduled and immediate claim RPCs now acquire the same transaction-scoped advisory lock keyed by the America/Los_Angeles upload day, then count published uploads plus in-flight upload leases before reserving another job.
- Durable provider-video-ID recoveries continue to reserve capacity. Same-day quarantined outcomes with no provider ID also reserve a slot because YouTube may have accepted the request before the response was lost. Their reservation naturally expires from the daily count on the next LA-local day; the quarantined job remains blocked for manual reconciliation.
- Extended `supabase/operations/test_due_scheduled_upload_claims.sh` to verify (1) an ambiguous quarantined outcome blocks another claim at a full cap, (2) concurrent scheduled and immediate queues can win at most one remaining slot, and (3) the previously added recorded-provider-ID recovery still finalizes without re-upload.
- Exact source/test head: `0270608bb0cbd505543b6ef3c4b7e6586447c7c6`. UI/runtime [#46284596451](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46284596451) **SUCCESS** (governance, compile, regression, browser interactions, production runtime image, MP4 render/inspection). Isolated Supabase [#46284596486](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46284596486) **SUCCESS** (empty-database migration replay, PKCE concurrency, tenant RLS, scheduled upload lifecycle/recovery, ambiguous quota reservation, cross-queue daily-cap race, privileged ACL checks, DB lint).
- The initial test attempt exposed a fixture issue: dynamic JWT claims must be applied with `set_config`, not `SET LOCAL ... = expression`; the fixture was corrected and the exact-head rerun passed. The final CI output confirms `Ambiguous daily-cap assertion returned: [0]` and the cross-queue cap test passed.
- All database tests ran against disposable local Supabase and synthetic identities. No live DB mutation, worker activation, YouTube upload, Production deployment, merge, main write, paid service, or OAuth re-consent occurred. PR #11 remains Draft/Open/Unmerged.


### Live YouTube Analytics refresh and snapshot round-trip — 2026-11-30

- The account owner confirmed the authenticated Preview action “실제 Analytics 새로고침” was performed. Subsequent read-only Supabase verification found 2 rows in `public.shorts_analytics_snapshots` for the existing active workspace/channel; latest `fetched_at` is `2026-11-29 17:13:24.27117+00` UTC.
- Both snapshots map to the active channel row and the verified Google provider channel ID `UCMDhwzbarQ0rFyjtfFelLJA`; workspace and connection association match. This is durable evidence that the authenticated provider refresh reached the persistence step.
- Latest saved metrics: views 0, likes 0, comments 0, shares 0, watch minutes 0, subscriber count 3, average view duration 0. Preserve provider values; do not substitute fixtures or infer missing performance.
- `GET /api/hosted/workspaces/{workspace_id}/analytics` without `refresh=true` is implemented to serve workspace/channel-matched snapshots fetched within the last 12 hours, with provider-channel identity and common-period checks. The browser's authenticated non-refresh cache-read/render acceptance remains outstanding because the protected Preview session cannot be driven through the available tools.
- Exact current PR state rechecked: PR #11 remains Draft/Open/Unmerged on `f4454387a16dc2545d662e525afb4b5a3a7a38b8`. Exact-head UI/runtime workflow [#46284895128](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46284895128) and isolated Supabase workflow [#46284895129](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46284895129) both completed SUCCESS.
- Only documentation was reconciled in this entry. The user-triggered Analytics endpoint wrote the expected snapshot rows; no schema migration, manual credential mutation, worker activation, YouTube upload, Production deployment, merge, main-branch write, paid service, or OAuth re-consent occurred.


### Exact PR-head Analytics cache-read coverage and full CI — 2026-11-30

- Current exact PR head before this documentation reconciliation: `8e163d560b42b5f3c939cc1bebb42712c48812ee`. The only change after application-source head `0270608bb0cbd505543b6ef3c4b7e6586447c7c6` was test coverage in `tests/test_hosted_analytics_api.py`; no application source or SQL migration changed.
- Added regression assertions that the non-refresh Analytics GET selects only same-workspace, active-channel, monthly snapshots fetched within 12 hours, verifies the Google provider-channel identity and common period across channels, and returns saved-snapshot source/update metadata. Added UI assertions that initial workspace load calls the non-refresh Analytics GET and renders returned metrics/status/channel details.
- Exact-head UI/runtime workflow [#46289278795](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46289278795) completed SUCCESS: 460 Python regression tests, browser JS validation, Playwright interactions, desktop/mobile screenshots, Docker runtime image build, and real MP4 render/inspection all passed.
- Exact-head isolated Supabase workflow [#46289278824](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46289278824) completed SUCCESS: full empty-database migration replay, PKCE two-session concurrency, two-user tenant RLS isolation, scheduled upload lifecycle/cancellation/quarantine/provider-ID recovery and atomic cross-queue daily-cap reservation, privileged ACL assertions, and DB lint all passed.
- Vercel branch alias currently resolves to READY deployment `dpl_6QTpx6ZRXSeXGwjfqjcEUNz1ke6n`, source commit `ef413b8a5957bcad3e939cc1bebb42712c48812ee`. The later `8e163d56` change is test-only; deployed application source is unchanged.
- Live Supabase remains read-only at 27/32 repository migrations. Five later migrations are not applied live and require separate explicit approval. Analytics table readback still shows 2 real workspace/channel-matched snapshots; latest `fetched_at` is `2026-11-29 17:13:24.27117+00` UTC with provider channel ID match. Browser rendering of the cached response is not independently confirmed; the code path and regression coverage are verified.
- PR #11 remains Draft/Open/Unmerged. No live schema/data/ACL/Auth mutation, worker activation, YouTube upload, Production deployment, merge, main write, force-push, paid service, or OAuth re-consent occurred.

## Discovery trend-to-topic save contract fix — 2026-11-30

- Review found that the Workspace Discovery UI sent `source: "trend-radar"` while the authenticated topic-queue API and database constraint accept only `manual` or `trend_radar`. The visible “주제 저장” action therefore failed validation for discovered trends.
- Corrected the browser payload to `source: "trend_radar"` and added a regression test that checks the exact UI/API enum contract.
- Exact application/test head: `9425590cdf60751ec4b2e32ae4713d18a8fa1d97`.
- UI/runtime workflow [#46289980220](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46289980220): **SUCCESS** — 461 Python regression tests, JS validation, Playwright workspace/browser checks, desktop/mobile screenshots, Docker production runtime image build, and real MP4 render/inspection.
- Isolated Supabase workflow [#46289980237](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46289980237): **SUCCESS** — full migration replay from empty DB, PKCE concurrent consumption, two-user workspace RLS isolation, scheduled upload lifecycle/recovery, privileged ACL checks, and DB lint.
- Discovery persistence, trend feed, topic queue, and workspace preferences were reviewed against their API contracts and RLS migrations. The source enum mismatch was the concrete defect found; user/workspace scoping and viewer/editor role boundaries remain enforced by the API plus database RLS.
- No live migration, data/ACL/Auth mutation, worker activation, YouTube upload, Production deployment, merge, main-branch write, force-push, OAuth re-consent, or paid service was performed. PR #11 remains Draft/Open/Unmerged.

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


## Hybrid content production capacity and platform variant foundation — 2026-11-30

- User confirmed the 30/day target is a hybrid: independently original content plus platform-specific re-edited derivatives. Do not interpret this as 30 fully unique master videos or 30 copies of one master.
- Added a pure daily planner with configurable original share, default 30/day, minimum 5 per selected platform, balanced distribution, and automatic expansion when the platform minimum exceeds 30.
- Added a workspace-member-verified plan API and Dashboard control. This endpoint is intentionally read-only with respect to jobs and publishing.
- Added a local FFmpeg derivative module with per-platform output profiles, metadata envelope, and isolated batch failures. Unit tests cover profile selection, overwrite protection, unavailable FFmpeg, and failure isolation.
- Exact tested source head: \`60156268157b99e57161117473cc164075e98d01\`. UI/runtime CI [46301954330](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46301954330) passed 484 Python tests, browser validation, Docker build, and existing MP4 render integration. Isolated Supabase CI [46301954301](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46301954301) passed migration replay, PKCE race, RLS, scheduled-upload lifecycle, privileged ACL, and DB lint.
- Not yet complete: platform variants are not wired into the hosted worker's job execution or review preview inventory; real FFmpeg derivative MP4 integration test is pending; platform-specific editorial/localization transformations need implementation; no 30/day benchmark has been run on the Windows GPU host. Do not claim production throughput.
- No new live migration was applied. Hosted workers remain disabled, final approval remains mandatory, and no upload or Production deployment occurred. PR #11 stays Draft/Open/Unmerged.


## Platform variant inventory and hosted worker integration — 2026-11-30

- Work item: `NEXUS-PLATFORM-VARIANTS-001`
- Status: `IMPLEMENTED_UNVERIFIED`
- Source/test head: `2c754eb7dcdd214b8bc8357bc1fda9448518defb` (subsequent commits in this task update only the two status documents).
- Implemented:
  - migration `20261130030000_nexus_job_platform_variant_inventory.sql`;
  - tenant-scoped variant table with workspace/job/channel foreign keys and RLS;
  - atomic authenticated `create_hosted_shorts_job` RPC and optional `platform_ids` request contract;
  - worker-side derivative render, QA, private upload, asset creation, per-platform metadata and failure isolation;
  - authorized variant inventory endpoint with short-lived signed previews;
  - Studio target-platform controls and Review derivative previews;
  - worker/API/UI/migration tests, real FFmpeg integration test, and isolated PostgreSQL variant-RPC/RLS test script wired into the Supabase workflow.
- Exact acceptance still required: GitHub Actions UI/runtime and isolated Supabase workflows on the exact current source/test head; real FFmpeg integration result; Preview verification when free deployment quota permits.
- Limits: current connected-channel schema supports YouTube/TikTok only; Instagram/Facebook/LinkedIn remain planning-only. A non-source target platform must have exactly one active channel; the explicitly selected source channel resolves multiple accounts on that source platform. Parent job approval is not yet an atomic per-variant approval/publishing workflow. Editorial localization and 30/day Windows GPU throughput are pending.
- Safety: migration not applied to live Supabase; workers remain disabled; no upload, publish, Production deploy, paid service, OAuth re-consent, merge, main write, force-push, or history rewrite. PR #11 remains Draft/Open/Unmerged.


### Follow-up: CI remediation and platform-aware QA — 2026-11-30

- CI run `46303355004` on earlier source head `2c754eb7dcdd214b8bc8357bc1fda9448518defb` passed compile/browser-JS checks and the Docker real-master-render job, but regression tests exposed three compatibility failures. Updated the old hosted-job API test for the atomic RPC contract, added empty variant inventories to legacy worker mocks, and updated the in-memory end-to-end admin fixture.
- Fixed LinkedIn derivative QA to accept its intended 1080×1350 profile while preserving H.264/AAC/duration checks. The FFmpeg integration test now exercises this profile-aware QA against a real output file.
- Added post-human-decision synchronization for derivative inventory states. Parent job approval/rejection updates matching review-pending variants to approved/rejected; an unavailable admin sync is surfaced as pending in the API/UI.
- Added an isolated PostgreSQL RPC/RLS integration script and wired it into Supabase migration validation.
- Latest source/test head: `d6335bf7a7742b4dbfc7e2fbda8685d9317679c9`. Exact-head CI has not completed; previous Supabase run `46303354984` was cancelled. Status remains `IMPLEMENTED_UNVERIFIED`.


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



## 2026-11-30 — Atomic platform review

- Replaced the two-step parent-job approval/rejection plus service-role variant status sync with authenticated RPC `review_hosted_shorts_job`.
- The SQL function locks the job row, checks workspace owner/admin membership, rejects stale/invalid decisions, and updates the parent and all pending platform variants in one transaction.
- API routes use the verified user JWT and a strict RPC allowlist. Added API, allowlist, migration-contract, and isolated PostgreSQL integration coverage.
- Code/test head: `0224f17d25813f46e777dfe7b00a9bf4e2bb5a01`. UI/runtime [#46307364304](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46307364304) and isolated Supabase [#46307364300](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46307364300) both **SUCCESS**. 512 Python regression tests, browser interactions, Docker/MP4 render integration, full migration replay, RLS, atomic platform review, scheduled upload recovery, ACL checks, and DB lint passed.
- Safety unchanged: no live DB migration, worker activation, public upload/publishing, production deploy, paid service, merge, or main-branch write. PR #11 stays Draft/Open/Unmerged.



## 2026-11-30 — Queue lease test determinism and final CI

- Fixed a flaky one-second lease assumption in `tests/test_topic_queue.py`: use a 60-second lease for retry attempts and continue forcing the first lease expired explicitly. This preserves the stale-token and retry-limit assertions while removing wall-clock scheduling dependence.
- Latest code/test head: `1425d88448f4ac4d56f057e6b3e747db4ed84870`.
- UI/runtime [#46307900077](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46307900077) **SUCCESS** — 512 regression tests, browser interactions, Docker build, and real MP4 integration passed.
- Supabase [#46307899994](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46307899994) **SUCCESS** — all migrations, tenant RLS, atomic platform review, scheduled upload lifecycle, ACL checks, and DB lint passed.
- No live DB changes, worker activation, public uploads, publishing, Production deployment, paid services, merge, or main-branch writes. PR #11 remains Draft/Open/Unmerged.


## 2026-11-30 — Atomic hybrid production batch queue

- Added authenticated API `POST /api/hosted/workspaces/{workspace_id}/production-batches` and strict user-JWT RPC allowlist entry `create_hosted_shorts_job_batch`.
- Added `shorts_production_batches` inventory and a SECURITY DEFINER batch RPC with `search_path = ''`, workspace editor authorization, validated plan/payload totals, exact site target reconciliation, idempotency key + payload fingerprint, and atomic calls to `create_hosted_shorts_job`. Batch retries are idempotent; key reuse with a different payload is rejected; any later item failure rolls back the whole transaction.
- The API validates one master job per planned original item, total variant count, per-platform allocation, unique topics, active source channel binding, adapter readiness, and BCP-47 locale mapping. It reports `queued_for_render` and `requires_human_approval`; it does not render, approve, or publish.
- Added API and isolated PostgreSQL coverage. The API test exercises 15 master jobs / 30 platform variants. The database integration test uses a small 2-job / 4-variant fixture to verify atomic insertion, idempotent replay, changed-payload rejection, cross-tenant denial, and rollback after a later job fails.
- Exact code/test head `cd6454032512a0f76a3b9599b940090ec0ab546d`: UI/runtime [#46310440796](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46310440796) **SUCCESS** (519 Python tests, Playwright, Docker, FFmpeg); isolated Supabase [#46310440838](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46310440838) **SUCCESS** (full migration replay, batch and variant RPC integration, RLS, recovery, ACL, DB lint).
- Remaining: dashboard action wiring; automatic trend-seed to original topic/title/script generation; optional local Ollama generation path (currently translation-only); connected target-channel availability; Windows/GPU throughput benchmark. The batch endpoint currently requires the caller to supply the prepared jobs and does not activate workers.
- No live migration, worker activation, rendering, uploads, publishing, paid services, Production deployment, PR merge, main write, force-push, or history rewrite. PR #11 remains Draft/Open/Unmerged.


## 2026-11-30 — Local trend-to-script auto-batch and dashboard wiring

- Added local-only `generate_short_content_batch` in `local_ollama.py`. It uses the private Ollama endpoint, configurable local model/timeouts, JSON-only response format, exact output count, unique topic and length gates, untrusted trend-seed instructions, and recent-topic exclusion. No paid provider is used; generation fails closed when local Ollama is missing or output fails validation.
- Added deterministic `allocate_platform_targets` in `production_plan.py`; it assigns exact planned platform counts across master jobs, rejects infeasible site/job distributions, and prevents duplicate platform targets within a single job.
- Added authenticated `/production-batches/auto`: idempotent replay lookup, shared daily trend seed retrieval, saved-topic and curated-evergreen fallback, recent workspace topic exclusion, local Ollama generation, platform allocation, source-channel selection, and invocation of the atomic batch API.
- The batch API now validates each non-source target platform has exactly one active channel; a selected source channel can be explicitly bound even if multiple active accounts exist on that same source platform. Multi-account selection for non-source target platforms remains unsupported by the current underlying create RPC.
- Updated workspace UI with a local AI auto-batch action. It calls the local API on port 8503 with the authenticated user's access token. CORS includes the configured `NEXUS_HOSTED_APP_URL`; preview deployments with a different origin must be listed exactly in `NEXUS_CORS_ALLOWED_ORIGINS`.
- Exact head `03ec90cf531b811aeb1c33f5ff3ca381b46f90ab`: UI/runtime #46312455694 **SUCCESS** (533 Python tests, compile, JS syntax, Playwright, Docker, MP4 render); Supabase #46312455700 **SUCCESS** (full migration replay, batch/variant RPC integration, idempotency, rollback, RLS, recovery, ACL, DB lint).
- Not yet verified on the user's PC: local API port reachability, exact Vercel preview CORS origin, Ollama model availability, generation quality/latency, real worker render, and Windows/GPU daily throughput. Live migration remains unapplied; worker remains disabled; no upload, publish, paid service, or Production deploy occurred.


## 2026-11-30 — Daily batch floor and local Ollama runtime wiring

- Tightened API request bounds and the database batch RPC so a submitted hybrid batch cannot fall below 30 platform outputs or 5 outputs for any selected platform. The transaction still verifies exact platform allocations and matching master/variant counts.
- Fixed the local auto-batch runtime configuration: the generation endpoint runs inside the `shorts-center` API container, so Ollama base URL, model, and timeout are now passed to that container (not only the separate render worker).
- Added a regression test that guards all three API-container environment variables.
- Exact code/test head `89c97d179f28c58c6213c24a5098a69b62fad16b`: UI/runtime [#46313264710](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46313264710) and isolated Supabase [#46313264719](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46313264719) both **SUCCESS**. Validation covered Python regression tests, browser interactions, Docker Compose, production image/real MP4 render, full migration replay, PKCE, RLS, batch atomicity, scheduled-upload recovery, privileged ACLs, and DB lint.
- Not yet verified on the user's Windows host: API port reachability, Ollama model availability, local generation latency/quality, actual render-worker throughput, or the 30-output daily benchmark. No live migration, worker activation, upload/publish, Production deployment, or paid service was performed. Keep PR #11 Draft/Open/Unmerged.


## 2026-11-30 — Parallel production, creative adaptation, platform readiness, and exact-head validation

- Parallel workstreams updated the production capacity contract, content lineage/adaptation, visual rendering fallback, platform capability display, and operational status.
- Upload capacity: removed the legacy internal three-upload ceiling. Worker and example defaults are 30/day; capacity is configurable and the SQL RPCs reject null/non-positive values without introducing an arbitrary maximum beyond PostgreSQL integer bounds. The existing migration was not rewritten; `20261130060000_nexus_configurable_upload_capacity.sql` replaces both immediate and scheduled claim functions while retaining atomic shared reservations, in-flight/uncertain outcome accounting, service-role access, approved/private-only checks, leases, and recovery.
- Production planning: removed the fixed 50:50 original/adaptation default. The planner derives master/original work from configured destination count, enforces 30 total outputs and at least 5 per selected destination, and records a canonical first target for each master. Additional target platforms are marked as adaptations, not counted as duplicate originals.
- Creative adaptation: added local-only Ollama platform rewriting with a distinct hook/script, platform-specific pacing/structure guidance, locale handling, near-duplicate quality gate, source-script SHA-256 lineage, transformation metadata, and mandatory human review. The worker renders a new video from the adapted script; simple crop/metadata-only variants do not pass as creative adaptations. Missing/invalid output-role metadata or failed adaptation fails closed.
- Canonical variant migration: `20261130070000_nexus_canonical_original_platform_variant.sql` backfills existing variant roles and marks the first requested target as original for new jobs. The isolated SQL integration test asserts original/adaptation role counts.
- Visual rendering: added deterministic, topic-specific procedural scene backgrounds so local-only videos do not reuse one static gradient for every scene. Paid OpenAI script/image generation is disabled unless `NEXUS_ALLOW_PAID_AI=true`; the committed example default is false. No paid API was invoked.
- Platform catalog/UI: account connection readiness is now separate from publish-adapter readiness. YouTube private upload is the only implemented publishing adapter. TikTok account connection can be configured, but `video.publish` scope and a publisher remain required. Instagram, Facebook, and LinkedIn remain future connectors pending their platform-specific permissions, app reviews, and adapters.
- Batch UI now labels original masters, adaptations, and total platform outputs as **planned** counts, and shows account-connect and publishing readiness separately.
- Exact code/test head: `3008c3b2d336a2d6df209a7870dda9919e3c1715`.
  - UI/runtime [#46318678911](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46318678911) **SUCCESS**: 551 Python regression tests, compile, Docker Compose validation, browser JavaScript syntax, Playwright browser interactions, desktop/mobile screenshot capture, production image build, and real MP4 render/inspection.
  - Isolated Supabase [#46318678914](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46318678914) **SUCCESS**: all 37 repository migrations replayed from an empty database; PKCE concurrent one-time consumption; two-user workspace RLS; atomic platform-variant role creation/RLS; scheduled upload due-time, cancellation, retry and recovery; privileged admin ACL; and database lint.
- Vercel Preview for the exact head is **READY** and returned HTTP 200. Preview URL: https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/
- Live Supabase inventory remains 27 applied / 37 repository migrations; 10 migrations are still unapplied: `20261129140000`, `20261129160000`, `20261129180000`, `20261130010000`, `20261130020000`, `20261130030000`, `20261130040000`, `20261130050000`, `20261130060000`, and `20261130070000`. This includes PKCE verifier cleanup, private scheduling/upload recovery, atomic capacity, platform variant/review/batch, configurable capacity, and canonical original-role metadata.
- Remaining operational acceptance: apply pending live migrations only after explicit approval; validate real Windows Docker/Ollama/GPU operation; benchmark sustained 30+ distinct eligible outputs/day; validate actual provider account scopes/app approvals and private uploads; and verify end-to-end live worker/queue telemetry. CI/isolated DB success is not proof of Windows throughput or public publishing.
- No live database migration, worker activation, actual upload, public publishing, paid service, Production deployment, PR merge, main-branch write, force-push, or history rewrite. PR #11 remains Draft/Open/Unmerged.


## 2026-11-30 — follow-up verification and outstanding acceptance inventory

- Rechecked the integrated code/test head `926e31b2c405c88376d80e468fb28d9ad98b216e`: UI/runtime workflow [#46323728347](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46323728347) completed successfully. Both `validate` and `render-integration` jobs passed, including the production runtime image build and real MP4 render/inspection.
- Rechecked isolated Supabase workflow [#46323728390](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46323728390): completed successfully. Full repository migration replay, PKCE concurrency, workspace RLS, platform-variant creation, scheduled upload lifecycle/recovery, privileged ACL, and DB lint steps all passed.
- The currently surfaced Vercel Preview deployment is READY for UI commit `8977acbfbf193b16b8506d019ed2ec7ca2ff0cf7`, not the integrated head `926e31b`. A new Preview for the latest integrated head is not verified; the Free build-rate limit was previously reported.
- PR inventory remains open: #11 onboarding/workspace integration, #12 YouTube-connected next-step fix, #13/#14/#15 NVENC-related drafts, #16 TikTok creator-inbox adapter, and #17 audit credential redaction. NVENC PRs #13–#15 are overlapping work items and must be compared by exact head/file diff before choosing a canonical PR; do not close or merge any of them until that comparison is complete. PR #16 remains unavailable for product use until worker/token/scope integration and provider approval are complete.
- Windows host Ollama connectivity, NVIDIA/NVENC hardware acceptance, sustained 30-output daily throughput, real provider-account uploads, and live worker/queue telemetry remain unverified. CI and isolated database success are not substitutes for these operational checks.
- Live Supabase remains at 27/37 migrations applied (10 pending per the latest recorded inventory). No live migration, worker activation, real upload/public post, Production deployment, paid service, PR merge, main write, force-push, or history rewrite was performed.


## 2026-11-30 — PR overlap audit and exact-head CI reconciliation

- Re-read PR metadata, complete changed-file inventories, and per-file patches for PRs #11–#17 in `justinhblee-prog/nexus_ai`. All seven are currently **Open / Draft / Unmerged**. No PR was closed, merged, retargeted, or force-updated.
- PR #11 current head is `8cd79b75dfb9a47237dcea39bf6b16026b88b7a5`. Exact-head UI/runtime workflow [#46334030627](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46334030627) and isolated Supabase workflow [#46334030689](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46334030689) both completed **SUCCESS**. This supersedes the earlier statement that CI for the documentation-ledger commit was unknown.
- PR #12 is a two-file UI-only change (`signup.html`, `tests/test_signup_page.py`) that replaces the already-connected dashboard CTA with “Shorts 제작 시작” and routes it to Studio/topic focus. Its current head is `5d2e412a44687c7f1e6d20df2a48a1a6b0685a57`; no PR-triggered workflow run was returned for this exact head. This is a post-OAuth next-step UI fix, not an OAuth callback/authentication repair; do not request repeat Google consent from the account owner.
- NVENC overlap was verified from exact patches:
  - PR #14 (`2e942a00c8e3a8dce1d06912194ff063851ed5cf`) is the smallest/earlier encoder-only implementation: `video_encoding.py`, `video_maker.py`, Docker studio env, and 7 encoder tests. It probes PATH FFmpeg only; it does not probe MoviePy's bundled `imageio_ffmpeg` binary.
  - PR #15 (`2d693408b7d33d431cfaca04eb3530c6035f8cb1`) repeats the same core encoder integration, adds MoviePy bundled-FFmpeg discovery, an eighth test for that path, and a Compose test that checks local Ollama/paid-AI env propagation. Exact-head UI/runtime [#46321100734](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46321100734) and Shorts runtime [#46321100761](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46321100761) both completed **SUCCESS**.
  - PR #13 (`b8f8be2e9541a0ea1baa7206ff96543d60f93f37`) includes the same newer MoviePy FFmpeg probe and encoder tests, plus studio+hosted-worker env wiring, an explicit workflow branch trigger, and a distinct dry-run-first 30-output benchmark planner/runner with tests and documentation. No PR-triggered workflow run was returned for this exact head.
  - Therefore #14 is functionally superseded in encoder behavior by the newer #13/#15 implementation, but #13 and #15 are not interchangeable: #13 uniquely carries the 30-output benchmark and hosted-worker encoder wiring; #15 has the extra Compose configuration regression test and successful exact-head CI. Their base branches differ, so no safe canonical PR can be selected without a deliberate rebase/integration plan and revalidation. Keep all three open until that plan is completed.
- PR #16 TikTok inbox adapter exact head `188d34573b52c20c4977b1cb5f900c38b0aa88c2`: UI/runtime [#46321838225](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46321838225) and Shorts runtime [#46321838271](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46321838271) both **SUCCESS**. The implementation is inbox-only and mock-tested; it is not wired to tenant token retrieval, the hosted upload worker, or a consent flow granting `video.upload`. Do not expose it as an available publishing adapter or make real provider calls until those gates and provider approval are satisfied.
- PR #17 audit-redaction exact head `3ee017476c24c98bbd0e178f9a831819806252c6`: UI/runtime [#46320760186](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46320760186) and Shorts runtime [#46320760240](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46320760240) both **SUCCESS**. The patch recursively redacts normalized sensitive keys in dictionaries/lists and tests nested credentials plus raw SQLite persistence. This validates the current test suite, not a complete security proof for every possible secret-bearing field or custom object serialization path.
- Operational acceptance remains separate from CI: no Windows/NVIDIA NVENC hardware test, sustained 30-output/day benchmark execution, real TikTok account/scope test, live worker activation, or provider upload was performed. PR #13's benchmark default is dry-run; its actual local Ollama/FFmpeg execution remains unmeasured.
- Safety state unchanged: no live migration, worker activation, upload/publish, paid service, Production deployment, main write, merge, force-push, or history rewrite. Keep all PRs Draft/Open/Unmerged.


## 2026-11-30 — PR #11 validation complete; PR #12 stale-branch reconciliation

- PR #11 head `a7164195e59232605e5cc680b91e120b05cc9f3c` completed both workflows successfully:
  - UI/runtime run [#46334474632](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46334474632): both `validate` and `render-integration` jobs succeeded. This includes the regression suite, Playwright browser interactions, the 30-output benchmark **dry run**, Docker production image build, and real MP4 render/inspection.
  - Isolated Supabase run [#46334474659](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46334474659): complete replay from an empty isolated database, PKCE concurrency, workspace RLS, platform variants, scheduled-upload lifecycle/recovery, privileged ACL verification, and DB lint all succeeded.
- PR #12 was compared against the **current** PR #11 base branch, not only its creation-time base. Its branch `fix/youtube-connected-next-step-20261129` is a three-commit child of old base `94dfc3027bd6f266208524f6caf4d98ffa928732`; current PR #11 base head is `a7164195e59232605e5cc680b91e120b05cc9f3c`. GitHub reports the PR branch merge state as `dirty`, and the current base has moved 639 commits relative to the PR head's merge base. The PR changes only `signup.html` and `tests/test_signup_page.py`; the connected-state CTA and Studio navigation are already present in the current base's `signup.html` and current base tests.
- To preserve the only assertion absent from the current base, added `document.getElementById("job-topic")?.focus()` to the current base's `test_connected_youtube_account_is_clearly_shown_in_workspace_ui` test. Commit: `e457282a290e028cb879fb5bd618d37d0588e41e`. This avoids attempting to merge or rebase a stale, redundant PR branch. PR #12 remains Draft/Open/Unmerged; no history rewrite or PR close was performed.
- Exact-head CI for new PR #11 commit `e457282a290e028cb879fb5bd618d37d0588e41e` is pending verification. The preceding head `a7164195...` has fully successful UI/runtime and isolated Supabase runs as listed above.
- No live migration, worker activation, real upload/publish, paid service, Production deployment, main write, merge, force-push, or history rewrite was performed.


## 2026-11-30 — Cross-PR implementation reconciliation

- Compared the current PR #11 base tree against PRs #12–#17, including file contents rather than titles alone.
- PR #12's connected-YouTube CTA implementation is already present in current `signup.html`; the current base test now also asserts topic-input focus. PR #12 remains a stale three-commit branch based on old `94dfc302...`, GitHub reports `mergeable_state=dirty`, and the current base is 639 commits ahead of its merge base. No merge/rebase/close performed.
- PR #13's benchmark, production-plan, NVENC integration, and tests are already present in the current PR #11 base. The current base's benchmark documentation/script is more developed: isolated `local-benchmark` profile, no API/worker startup, dry-run default, local-only execution. PR #13's head is based on old `3807ccaa...` and GitHub reports `mergeable_state=dirty`; it is not safe to merge as-is.
- PRs #14 and #15 are alternate NVENC implementations. Current PR #11 base already contains `video_encoding.py`, MoviePy-bundled FFmpeg probing, CPU fallback, runtime tests, encoder Compose/.env propagation, and a local benchmark Compose profile. Current base also contains the Compose regression test that PR #15 adds. PR #15's exact-head CI had previously succeeded; PR #14 has no recorded PR-triggered run because its target base branch's UI workflow filter did not include `integration/nexus-full-stack-20261127`. Neither alternate PR adds a required capability missing from the current base.
- PR #16's `tiktok_inbox_upload.py` and `tests/test_tiktok_inbox_upload.py` are byte-for-byte identical to current PR #11 base. Current base documentation also corrects PR #16's statement that five pending inbox shares are a fixed daily cap: it describes a pending-share concurrency cap rather than a fixed daily upload quota. Provider scope, tenant-token persistence, worker routing, and approval remain hard gates; no actual provider upload is enabled.
- PR #17's basic recursive payload redaction already existed in current PR #11 base. Ported its stronger normalized-key detection into current base `audit_log.py` and expanded `tests/test_audit_log.py` for `x-api-key`, `bearer_token`, `session_cookie`, `private_key_pem`, `session_id`, and `oauth_refresh_token`, while asserting benign `safe_token_count` remains intact. Latest current-base code/test commit is `9a912ba1c2dc0f76d8295b961a5e9c6a2fe5a74e`; its exact-head CI is running. PR #17's own latest head `bba89c86fc01c66e4562ec0422eed8a9b5582c25` has its Python validation job successful and runtime-image integration still running.
- Current PR #11 code test commit `e457282a290e028cb879fb5bd618d37d0588e41e` passed UI validation and isolated Supabase validation. Its subsequent docs-only head `fd30265f...` also had both workflows successful. New credential-redaction commits `aee22608...` and `9a912ba1...` are under exact-head CI; do not claim these newest changes passed until the runs complete.
- All PRs #11–#17 remain Draft/Open/Unmerged. No main write, merge, force-push, history rewrite, live migration, worker activation, real provider upload, public post, paid service, or Production deployment.


## 2026-11-30 — Consolidated completion report (supersedes earlier in-progress notes)

- Current integrated PR #11 head: `a03efc4899b2834304112af2df32380fce1174cb`.
- Exact-head UI/runtime workflow [#46335781671](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46335781671): **success**. `validate` and `render-integration` both passed, including Python regression tests, module compilation, Docker Compose validation, browser JavaScript syntax, safe 30-output production-plan dry run, Playwright browser interactions, desktop/mobile screenshot capture, production runtime Docker image build, and real MP4 render/inspection.
- Exact-head isolated Supabase workflow [#46335781722](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46335781722): **success**. Local isolated stack startup, full migration replay from empty database, concurrent one-time PKCE consumption, cross-workspace RLS isolation, atomic platform-variant creation/review, scheduled-upload lifecycle/recovery, privileged admin ACL validation, DB function/schema lint, and isolated stack shutdown all passed.
- PR #17 exact head `bba89c86fc01c66e4562ec0422eed8a9b5582c25`: UI/runtime workflow [#46335228244](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46335228244) and runtime workflow [#46335228268](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46335228268) both **success**.
- PR #11 remains Draft/Open/Unmerged. PRs #12–#17 also remain Draft/Open/Unmerged; no PR was merged or closed.
- Consolidated status: repository-level code, automated regression, browser, Docker MP4, and isolated-database validation for current integrated head are complete. This does **not** certify a Windows/NVIDIA host run, sustained 30 distinct real renders/day, a connected Ollama model on the user's machine, external TikTok/Meta/LinkedIn provider approval or real account upload, or Production deployment. Those require the user's host hardware or third-party credentials/approvals and were not simulated or claimed as complete.
- The 30-output workflow check is a safe **plan/dry-run**, not a 30-video throughput benchmark. No real account upload, public post, live database migration, worker activation, paid service, or Production deployment was performed.
- Earlier ledger entries describing the `a03efc...` CI runs as pending/running are superseded by the successful exact-head results above.


## 2026-11-30 — Latest integrated PR #11 exact-head verification

- Current integrated PR #11 head at verification: `7caf16c1b29d683c8f606c5a4848b1a2d26a571f`; PR remains **Draft / Open / Unmerged**, targeting `integration/nexus-full-stack-20261127`.
- Exact-head NEXUS UI/runtime workflow [#46357292086](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46357292086): **SUCCESS**. Both `validate` and `render-integration` jobs passed. The regression suite ran **647 tests**; Docker Compose validation, module compilation, browser JavaScript syntax, safe 30-output plan dry-run, Playwright browser interactions, desktop/mobile screenshot capture, production runtime image build, and real MP4 render/inspection also passed.
- Exact-head isolated Supabase workflow [#46357291987](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46357291987): **SUCCESS**. All repository migrations replayed from an empty isolated database; concurrent one-time PKCE consumption, two-user workspace RLS isolation, tenant-scoped platform-variant creation/RLS, scheduled-upload due-time/cancellation/recovery, privileged ACL validation, DB function/schema lint, and isolated stack shutdown passed.
- Exact-head Shorts runtime workflow [#46357291986](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46357291986): **SUCCESS**. Python checks and production Docker/MP4 integration both passed.
- Vercel check remains **BLOCKED/FAILED** by the Free deployment build-rate quota. No paid upgrade or Production deployment was attempted; the available Preview is not asserted to represent this exact head.
- The 30-output test is a safe planning/dry-run, **not** a sustained 30-video/day hardware benchmark. Windows Ollama/NVIDIA execution and sustained 30 distinct outputs/day remain unverified. Instagram/Facebook/LinkedIn provider adapters and external approval are incomplete; TikTok creator-inbox upload remains isolated/disabled pending its provider, consent, hosted-media, reconciliation and end-to-end gates.
- Live Supabase inventory remains 27 applied of 37 repository migrations (10 pending); no live migration was applied. Render/trend/upload workers remain disabled. No real provider upload, public post, paid service, Production deployment, main write, merge, force-push, or history rewrite occurred.
- This entry supersedes earlier PR #11 notes that described these exact-head checks as running or pending.


## 2026-11-30 — PR #11 latest exact-head verification (credential redaction + Supabase completion)

- Exact integrated head: `c8b1b0da6d930c50cbb2f4bff6f6d4afea0ffd4c`. PR #11 remains **Draft / Open / Unmerged**.
- Added inline credential redaction for free-form audit strings, including Bearer/Basic authorization values and common token/API-key/password assignments, with regression coverage for persisted database bytes.
- Exact-head NEXUS UI/runtime workflow [#46359151782](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46359151782): **SUCCESS** (validate + production Docker/MP4 render integration). Regression suite: **648 tests passed**.
- Exact-head Shorts runtime workflow [#46359151707](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46359151707): **SUCCESS** (Python checks + production Docker/MP4 render integration).
- Exact-head isolated Supabase workflow [#46359151695](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46359151695): **SUCCESS**. Fresh local stack startup; replay of all repository migrations from an empty DB; concurrent single-use PKCE; two-user workspace RLS isolation; tenant-scoped platform-variant creation/RLS; scheduled-upload due-time claim/cancel/recovery; privileged admin ACL; DB function/schema lint; and clean stack shutdown all passed.
- Vercel status remains blocked by the Free build-rate quota; no paid upgrade or Production deployment.
- The 30-output test remains a safe plan/dry-run, not a sustained 30-video/day host benchmark. Windows/NVIDIA/Ollama host execution and sustained throughput remain unverified. External platform approvals and provider end-to-end uploads remain gated.
- No live Supabase migration, real provider upload, public post, paid service, Production deployment, main write, PR merge, force-push, or history rewrite was performed.
- PR #12 was confirmed Draft / Open / Unmerged as well; all tracked open PRs retain Draft/Open review state.


## 2026-11-30 — TikTok Creator Inbox documentation/code-state reconciliation

- Re-inspected `api_server.py`, `tiktok_inbox_delivery.py`, `tiktok_hosted_credentials.py`, `social_platforms.py`, and the associated delivery tests at source head `6b14bb5aedd5896467daca4013fdf7dbc174f85b`.
- Confirmed that a synchronous owner/admin-triggered Creator Inbox API flow exists. It revalidates the approved variant and destination, binds consent to the reviewed content digest, refreshes the provider-bound encrypted credential, creates a short-lived signed media URL under the configured prefix, reserves an idempotent durable delivery record, calls the inbox-only `PULL_FROM_URL` path, persists provider IDs, and supports user-triggered status reconciliation/history.
- Corrected the platform integration guide and TikTok upload guide so the present UI/API integration is distinguished from the still-unimplemented background worker/scheduled dispatcher. Also made clear that the local `FILE_UPLOAD` adapter is not the hosted media path.
- Commit sequence: `08e11265061350f75d6152a2cb1080ca539ba56f` (social integration guide), `ef56622b703e29fde56859c5d20f3f61208f99bf` (TikTok guide current-state preamble), `75826c3327834170e249387956c452baa72fbe37` (build status reconciliation), followed by this ledger entry.
- Remaining gates: TikTok Content Posting API `video.upload` app approval, creator scope consent, exact Preview environment/verified media URL configuration, real provider end-to-end validation, and a separately designed/validated worker or scheduler if automation is desired. Direct Post/`video.publish` remains disabled. Instagram, Facebook, and LinkedIn adapters/app approvals remain incomplete.
- No code or SQL migration changed in this documentation pass; no live database mutation, worker activation, provider call, upload, public post, paid service, Production deployment, merge, main write, force-push, or history rewrite occurred. No new CI run is claimed for these documentation-only commits.


## 2026-11-30 — Exact PR-head status and handover reconciliation

- Re-fetched PR #11 metadata and the exact-head workflow runs for `b750e1d13f0d93441645185a9d06ae59384f94c7`. PR #11 is Draft/Open/Unmerged. UI/runtime `46361758124`, Shorts runtime `46361758096`, and isolated Supabase `46361758115` are all completed/success.
- Confirmed 648 regression tests, desktop/mobile browser checks, Docker runtime build and actual MP4 render/inspection, isolated migration replay, PKCE concurrency, tenant RLS, scheduled-upload recovery, privileged ACL validation and DB lint in the exact-head validation record.
- Reconciled the top-level authoritative sections of `docs/BUILD_STATUS.md` and `docs/PROJECT_HANDOVER_CURRENT.md` to this exact PR head, including the current TikTok inbox-only boundary, provider readiness, Preview limitation, 30-output measurement caveat and external acceptance gates. Older snapshots remain below as historical records.
- Open PR inventory: 16 PRs (#1 and #5–#19), all Draft/Open/Unmerged. No PR was merged, closed or marked ready.
- Documentation-only commits in this pass: `faf52ec91084484ef79a850fe2a08e9fb0a61bdb` (build status) and `fd5376d5c1fda66b46388cd5cd048da58bd839d1` (handover). No app source, test, migration or runtime configuration changed. No live DB mutation, worker activation, provider call/upload, paid service, Production deployment, main write, merge, force-push or history rewrite occurred.
- These documentation-only commits have not yet received a new exact-head CI run; the last validated application/test head remains `b750e1d13f0d93441645185a9d06ae59384f94c7` with the three successful workflow runs above. Do not claim the documentation commits themselves were CI-tested.


## 2026-11-30 — Final documentation-head and check-state correction

- The latest PR #11 head is now `93b2bffa89ea713f0adbb0c0cbd63ab7c81c8e5c`; it contains only documentation updates after application/test head `b750e1d13f0d93441645185a9d06ae59384f94c7`.
- Updated the authoritative top sections of `docs/BUILD_STATUS.md` and `docs/PROJECT_HANDOVER_CURRENT.md` again to distinguish the latest documentation PR head from the last application/test head. This avoids incorrectly labeling the earlier code-validation SHA as the current PR head.
- Combined status for the preceding docs head `daaf3cc1398bc8c9bdadccefec279266d5e6acdc` reports Vercel failure with the `build-rate-limit` upgrade URL. No upgrade or Production deployment was attempted. No new GitHub Actions workflow run was returned for the docs-only commits; the three successful workflows remain attached to application/test head `b750e1d...` only.
- Rechecked PR #11: Open/Draft/Unmerged, base `integration/nexus-full-stack-20261127`. Rechecked open PR inventory: 16 entries (#1 and #5–#19), all Draft/Open/Unmerged. The PKCE review thread remains resolved.
- Documentation-only commits in this correction: `579baa995f109786f8caafc5e5be7b4570caf7eb` (build status) and `93b2bffa89ea713f0adbb0c0cbd63ab7c81c8e5c` (handover), followed by this ledger entry. No app source, test, migration or runtime configuration changed. No live DB mutation, worker activation, provider call/upload, paid service, Production deployment, merge, main write, force-push or history rewrite occurred.


---

## Authoritative execution-flow intake — 2026-12-01 (KST)

- Added [`docs/NEXUS_EXECUTION_FLOW.md`](NEXUS_EXECUTION_FLOW.md) on the canonical integration branch. This is the active dependency-ordered queue; it does not claim that external acceptance gates are complete.
- Intake baseline PR #11 HEAD: `da41c9a02f49fcde2aa5e4881121e1cae5150802`; exact-head CI succeeded for NEXUS UI/runtime [46631656231](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656231), Shorts runtime [46631656339](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656339), isolated Supabase [46631656299](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656299), and Graphify Windows [46631656470](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46631656470).
- New flow document commit: `8bf2fce85cb068fdcd8d6ca947fa68254bae1415`. This is documentation-only and is not yet marked verified until all required PR workflows report success on the final PR HEAD.
- Work items created:
  - `FLOW-001` — execution queue established; IMPLEMENTED_UNVERIFIED pending exact-head CI.
  - `FLOW-002` — exact-head CI integrity; READY.
  - `HOST-001` — signed-in two-user hosted API/RLS E2E; BLOCKED pending independently authenticated sessions.
  - `WIN-001` — isolated Windows backup restore and ACL proof; BLOCKED pending isolated restore target/backup evidence.
  - `YT-001` — owner-authorized YouTube private test upload; BLOCKED pending explicit authorization for that test action. Existing OAuth remains VERIFIED; no re-consent requested.
  - `TT-001` — TikTok provider E2E; BLOCKED pending app approval and creator `video.upload` consent.
  - `DB-001` — live migration/Auth security rollout; BLOCKED pending owner-approved migration window, backup/rollback plan, and explicit authorization. Live Supabase remains read-only.
  - `SCOPE-001` — Meta/Instagram/Facebook/LinkedIn launch scope; DEFERRED_BY_USER pending scope decision.
  - `PREVIEW-001` — latest Preview refresh; BLOCKED by Vercel Hobby build-rate quota; no upgrade attempted.
- Existing verified Windows Docker/GPU/Ollama/NVENC and 30/30 local content batch evidence remains closed; these are not re-requested or repeated.
- Safety unchanged: PR Draft/Open/Unmerged; no main write, merge, force-push, history rewrite, Production deployment, live DB mutation, worker activation, provider upload, or public post.


---

## Execution-flow reconciliation — 2026-12-01 (KST)

- Expanded `docs/NEXUS_EXECUTION_FLOW.md` to reconcile the parallel Draft PR tracks and distinguish already-integrated work from unintegrated branches. Latest flow-document commit: `ecdb1f0166385a9d332dd69a288ca04d20f58529`.
- The immediately preceding exact PR #11 head `b8a6faf22bda905bc509e47f2d17085cd85585ad` passed all four required workflows:
  - NEXUS UI/runtime [46639295952](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46639295952) — validate + production render integration SUCCESS.
  - Shorts runtime [46639295949](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46639295949) — Python checks + production render integration SUCCESS.
  - Isolated Supabase [46639295982](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46639295982) — empty-database migration replay, PKCE concurrency, two-user RLS, platform-variant RPC/RLS, scheduled-upload lifecycle/recovery, privileged ACL and DB lint SUCCESS.
  - Graphify Windows [46639296045](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46639296045) — Windows graph build/integrity/privacy checks SUCCESS.
- Parallel-track reconciliation:
  - PR #12 (connected-YouTube next-step UI) is Draft/Open/Unmerged but based on an older PR #11 SHA; its relevant UI and regression assertions already exist on PR #11, so no forward-port is needed.
  - PR #19's TikTok `video.upload` versus Direct Post `video.publish` wording and allowlisted checkout/base-advance governance validation are already integrated and exact-head tested on PR #11.
  - PR #20 remains Draft/Open/Unmerged on `feat/nexus-nvenc-ci-20261130`; its scoped runtime features are already present on PR #11. A full 56-path delta review is closed as ENG-002 VERIFIED; its branch-only engine workflow/test and some docs are stale relative to current code. No further forward-port is required for the reviewed runtime scope.
  - PR #16's older TikTok inbox adapter is superseded by the more complete implementation on PR #11 (verified-media URL validation and provider-status reconciliation are present in the current branch); keep #16 unmerged.
  - PR #21 Graphify is functionally superseded by the integrated PR #11 implementation and its successful Windows validation; keep #21 unmerged.
- Current external blockers remain: signed-in two-user hosted API/RLS sessions; isolated Windows backup restore/ACL evidence; explicit authorization for a private YouTube test upload; TikTok app approval and creator `video.upload` consent; owner-approved live migration/Auth-security window with backup/rollback plan; Meta/Instagram/Facebook/LinkedIn scope decision; Vercel Hobby build-rate limit for a fresh Preview.
- The flow-document reconciliation is documentation-only. Latest code/test head `a185443451ab8ca82ae0e90a2a63b6b5e920273f` passed all four required workflows; subsequent docs-only commits were excluded by workflow path filters, so no exact latest-doc-head CI is claimed.
- All PRs remain Draft/Open/Unmerged. No main write, merge, force-push, history rewrite, Production deployment, live Supabase mutation, worker activation, provider upload, or public post.


---

## Exact-head execution-flow verification — 2026-12-01 (KST)

- Current execution-flow document: [`docs/NEXUS_EXECUTION_FLOW.md`](NEXUS_EXECUTION_FLOW.md), latest flow update commit `24c6bfe5f5edf9ded6a6e687bd335ff56405a1af`.
- Exact PR #11 head `89e6e85261eafed138a93e25ae5916011659ae6b` completed all four required workflows with SUCCESS:
  - NEXUS UI/runtime [46640257615](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46640257615): governance, Compose, compile, browser JavaScript, regression tests, safe 30-output dry-run, Playwright browser interactions, desktop/mobile screenshot artifacts, production Docker image and real MP4 render/inspection.
  - Shorts runtime [46640257605](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46640257605): Python checks and production runtime image/real MP4 render integration.
  - Isolated Supabase [46640257694](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46640257694): full migration replay from an empty isolated database, PKCE one-time concurrency, two-user workspace RLS, platform-variant RPC/RLS, scheduled-upload due-time/cancel/recovery, privileged ACL, DB lint, and isolated stack shutdown.
  - Graphify Windows [46640257735](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46640257735): Windows graph build, integrity, and privacy-exclusion checks.
- Verified integration/supersession findings:
  - PR #12's connected-YouTube next-step UI and tests already exist on PR #11; no forward-port is needed.
  - PR #17/#18 credential-redaction logic and regression tests are already present in PR #11; do not duplicate.
  - PR #19's TikTok scope wording and checkout/governance hardening are already integrated and tested.
  - PR #16's older TikTok adapter and PR #21's Graphify track are superseded by the newer PR #11 implementation.
  - PR #20's scoped runtime integration is VERIFIED on PR #11; ENG-002 full 56-path delta review is complete. Keep the divergent branch open and do not port stale workflow/test/docs.
- FLOW-001 and FLOW-002 are VERIFIED on code/test head `a185443451ab8ca82ae0e90a2a63b6b5e920273f` (all four required workflows SUCCESS). Later docs-only changes are excluded by workflow path filters; exact latest-doc-head CI is not claimed.
- External acceptance blockers remain explicitly tracked in the execution flow; none is silently marked complete: hosted signed-in two-user E2E, isolated Windows backup restore/ACL, owner-authorized private YouTube test upload, TikTok app/creator approval, owner-authorized live migration/Auth setting window, Meta/LinkedIn scope decision, and Vercel free Preview quota.
- PR #11 remains Draft/Open/Unmerged. No main write, merge, force-push, history rewrite, Production deployment, live DB mutation, worker activation, external provider upload, or public post.


---

## Governance-flow hardening and exact-head verification — 2026-12-01 (KST)

- Forward-ported the safe governance portion of PR #19 onto the canonical PR #11 branch:
  - `scripts/check-development-governance.py` now permits only the integration base or the explicit onboarding stack base, and accepts a refreshed merge base only when the original event base is its ancestor and the exact PR head remains the second parent.
  - `tests/test_development_governance.py` now covers the approved onboarding stack base and rejects an arbitrary feature base; stale-head assertion updated to the new precise error.
  - `docs/DEVELOPMENT_OPERATING_PROCESS.md` documents the explicit stacked-PR base exception.
  - The existing PR checkout behavior is retained; the governance guard supports both exact-head checkout and GitHub's two-parent merge checkout.
- Exact PR #11 HEAD `3ce16690fa86b493338b7fa523e4b868f5fa39ae` passed all four required workflows:
  - NEXUS UI/runtime [46641725124](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46641725124) — governance checks, Compose, compile, browser JS, regression suite, safe 30-output dry run, Playwright desktop/mobile interactions, screenshots, production Docker build and real MP4 render all SUCCESS.
  - Shorts runtime [46641725196](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46641725196) — Python checks and production render integration SUCCESS.
  - Isolated Supabase [46641725181](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46641725181) — empty-database migration replay, PKCE concurrency, two-user RLS, platform variant RPC/RLS, scheduled upload lifecycle/recovery, privileged ACL and DB lint SUCCESS.
  - Graphify Windows [46641725111](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46641725111) — graph build, integrity and privacy-exclusion checks SUCCESS.
- `GOV-001` is now VERIFIED on the exact-head NEXUS UI/runtime workflow. TikTok capability wording was already integrated; no duplicate adapter/copy was added.
- Existing verified integration findings remain: PR #12 UI and PR #17/#18 credential redaction are already present in PR #11; PR #16's older TikTok adapter and PR #21 Graphify are superseded. PR #20's scoped engine/rendering/delivery-plan functionality is also present and verified in PR #11; do not merge the divergent branch wholesale.
- Current external blockers remain unchanged: signed-in hosted two-user API/RLS E2E; isolated Windows backup restore/ACL evidence; explicit authorization for a private YouTube test upload; TikTok app/creator approval; owner-approved live migration/Auth-setting window and rollback plan; Meta/LinkedIn scope decision; Vercel Hobby build-rate quota.
- The latest flow document update is `942b2283b260166d558c28a94eb551b8543bd1f3`; its exact final PR head will be validated by the workflows triggered from the resulting ledger commit.
- All PRs remain Draft/Open/Unmerged. No main write, merge, force-push, history rewrite, Production deployment, live DB mutation, worker activation, provider upload, or public post.


### Authoritative engine-track reconciliation — 2026-12-01 (KST)

- Verified current PR #11 source branch head `bac53b9bf2320720a418149bafcca8ee768cc615` against the actual files and exact-head GitHub Actions runs.
- Engine/render integration is present: MoviePy-bundled FFmpeg resolution, NVENC auto-selection with CPU fallback, strict explicit-NVENC failure, render integration, and encoder regression tests.
- Throughput/content tooling is present: 30-output dry-run and execution harness, benchmark contract tests, platform adaptation path, subtitle geometry/contrast checks, visual review artifacts, and media QA.
- Local delivery-plan integration is present: immutable media fingerprint, idempotent SQLite plan store, bounded paginated API, state summary/read endpoints, startup integrity reconciliation, and regression tests for modified media and pagination. All responses remain non-networking and explicitly unauthorized for upload/publish.
- Exact source-head CI: NEXUS UI/runtime `46642520678` SUCCESS; Shorts runtime `46642520768` SUCCESS; isolated Supabase `46642520774` SUCCESS; Graphify Windows `46642520701` SUCCESS.
- Status: ENG-001 VERIFIED. PR #20 remains Draft/Open/Unmerged as a divergent development branch; its scoped work is not an outstanding forward-port. No user-verified Windows batch was repeated, and no provider upload, public post, worker activation, live DB mutation, paid service, Production deployment, merge, main write, force-push, or history rewrite occurred.
- Companion records: `docs/NEXUS_EXECUTION_FLOW.md` commit `54aa2a904b86344fb0fce76f5c807a1bf4cc0fa5`; `docs/BUILD_STATUS.md` commit `189262969a1652c18ec7777cd0c2f74bd7044591`.


## 2026-12-01 — ENG-002 full PR #20 delta review closed

- Reviewed all 56 changed paths in PR #20 against PR #11. The scoped renderer/encoder, local Ollama batch/benchmark, script generation/quality, factuality evidence, platform metadata, subtitle/media QA, visual review, delivery-plan store/state/preflight/API, bounded queue visibility, startup integrity reconciliation, and relevant regression tests are present in PR #11.
- The remaining branch-only `.github/workflows/engine-validation.yml` invokes `tests/test_streamlit_upload_reconciliation_ui.py`, which is absent from PR #11; its asserted Streamlit UI strings and code path are absent from current `app.py`. It is stale and was not ported.
- Branch-only `docs/LOCAL_OPERATIONS_RUNBOOK.md` contains a manual SQLite backup/restore sequence; the current encrypted backup utility and procedure in `scripts/nexus_backup.py` / `docs/LOCAL_BACKUP_RECOVERY.md` supersede it. `docs/ENGINE_DEVELOPMENT_TRACK.md` includes historical claims that conflict with the current integrated delivery API; `docs/DELIVERY_QUEUE_API_STATUS_2026-12-01.md` is specific to the divergent branch. None was copied into the canonical branch.
- ENG-002 status: VERIFIED. No additional runtime feature was found that warrants merging PR #20 wholesale. PR #20 remains Draft/Open/Unmerged.

## NEXUS-TWO-TRACK-VERIFY-20261202 — per-market fallback and exact-head verification

- **Status: VERIFIED (code + exact-head CI); operational acceptance remains separately gated.**
- Canonical candidate: PR [#33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`, tested code head `b43ad4f7c23c2d373512a167f253ebb72588416e`.
- Trend endpoint now checks freshness independently for KR/US/JP/GB, preserves healthy shared inventory, and supplements only markets missing fresh signals from the optional read-only public feed. Provenance and fallback region metadata are explicit. Regression test `test_trend_endpoint_fills_only_missing_markets_from_on_demand_public_feeds` verifies KR preservation/no duplicate and US/JP fill.
- Exact-head CI: NEXUS UI/runtime [#46784217999](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46784217999) SUCCESS (876 tests, 2 optional skips, render integration, Windows encrypted backup/isolated restore); Shorts runtime [#46784218003](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46784218003) SUCCESS (Python checks, MP4 render, public feed connectivity 10/10); isolated Supabase [#46784218071](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46784218071) SUCCESS (migration replay/lint, studio settings tenant isolation, scheduled upload claim safety, privileged ACL assertions).
- Documentation reconciliation commits: contract `08a9727`, build status `79204fe`, handover `0cef5d9`. Latest PR #33 HEAD is `0cef5d9a2b523dc0f6243b6896db5659dab960bd`. These commits are documentation-only. The workflow-run lookup returned no PR-triggered runs for the docs-only head; the Vercel status is failure due to the Free build-rate limit. Do not claim exact-doc-head CI or a current Preview deployment.
- PR #33 and source PRs #29–#32 rechecked Draft/Open/Unmerged; PR #33 mergeable. No main write, merge, force-push, production deploy, worker activation, or public upload.
- Remaining independent operational gates: real live Supabase ingestion/persistence; local Windows/Ollama generation and artifact render; provider-authorized private upload E2E; current Preview blocked by Free build-rate quota. Do not repeat already completed OAuth consent absent provider evidence of invalidation. No routine user action is requested.

## NEXUS-TREND-INVENTORY-20261202 — source-local dedupe and fallback page visibility

- **Status: IMPLEMENTED_UNVERIFIED pending exact-head CI.**
- Review found two edge cases after the prior per-market fallback patch: (1) dedupe by only region/topic collapsed same-topic signals from distinct sources, corrupting source counts and source-local history; (2) fallback eligibility based only on returned page rows could misclassify a healthy market when its records were beyond the first 100, and appending fallback after 100 stored rows could hide every fallback item.
- Fix: dedupe by region + case-folded source name + normalized topic; determine fresh-market presence from full market summary counts; reserve up to 25 ranked fallback rows per missing market within the 100-row response budget.
- Regression tests added: `test_reader_preserves_same_topic_from_distinct_sources_in_one_market` and `test_trend_fallback_uses_full_market_summary_not_visible_page`.
- Code commits: `08a9c23` (API fallback), `74c03b3` (source-local dedupe). Test commits: `7fc24e1`, `6fc384f`, `9e83dd3`. Current candidate head at ledger update: `9e83dd39f9fec05a2da92871a6755200c155b39c`.
- Required next evidence: exact-head NEXUS UI/runtime and Shorts runtime CI; do not mark verified before both complete.

### Freshness evidence refinement

- Added `fresh_signal_count` to each market aggregate. Only rows whose source is explicitly marked `success` count as fresh; unknown health is not assumed healthy.
- API fallback selection now uses the full market summary's confirmed fresh count, with a compatibility fallback for older summary shapes.
- Added assertions for successful and failed source health. Exact-head CI is still required; the GitHub workflow lookup has not returned a run for the current head yet, so these changes remain **IMPLEMENTED_UNVERIFIED**.

### Exact-head correction — trend freshness and regression fixtures (2026-12-02)

- Latest code/test head: `b357cf53b3e652fcfb87ec434dc8bebc07d0b3c6`.
- Market summaries now expose `fresh_signal_count`, counting only rows whose source is explicitly `success`; API fallback uses this confirmed count. Legacy summary fixtures without the field retain `signal_count - stale_signal_count` behavior.
- Regression fixtures cover a market whose fresh records are outside the visible 100-row page, fallback capacity reservation, and correct per-market output. Corrected the existing missing-market fixture after reviewing the exact assertions.
- Workflow runs [Shorts #46785968236](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46785968236), [NEXUS UI #46785968590](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46785968590), and [Supabase #46785968264](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46785968264) were observed queued/pending against preceding commit `57068b395fd32fc2c0316d64ceacfd8790d8e092`; they do **not** include the later test-fixture correction at `b357cf5`. Latest-head CI is therefore **not yet verified**.
- Current status: **IMPLEMENTED_UNVERIFIED** pending a workflow run on the exact latest head. PR #33 remains Draft/Open/Unmerged; no production deployment, live database mutation, worker activation, or public upload.

### On-demand response consistency

- Added `fresh_signal_count` to on-demand snapshot market summaries as well; all included signals originate from sources that completed successfully. Added assertions in `tests/test_trend_radar.py`.
- Latest code/test commit: `121b4b7384d900eb4d8557394e5c29252f7698b6`; subsequent documentation commit: `5fe3815790bb4ebad1d8daf75143498dec762a6e`. Exact-head CI remains pending; the previously queued run IDs refer to an earlier head and do not validate this change.

### CI feedback correction — fallback page-cap fixture

- Exact-head run set for `8a5c0fac3ea17d2af83107574ef2339eb9eaa886` exposed one assertion mismatch in `test_trend_fallback_uses_full_market_summary_not_visible_page`: the implementation intentionally caps each missing market at 25 fallback rows, so 30 JP rows plus 1 GB row produce 26 fallback rows (not 31), leaving 74 shared rows in the 100-row page. This was a test expectation defect, not an API failure.
- Corrected the fixture assertions to 26 on-demand + 74 shared. Code behavior and the per-market cap remain unchanged.
- Test correction commit: `fc12aa969df67de30d56678f4de978b25cc83d10`. The next Actions run must validate this new exact head; earlier run #46786124667 / #46786124675 do not validate it.
- Current item remains **IMPLEMENTED_UNVERIFIED** until latest-head NEXUS UI and Shorts runtime workflows complete successfully. Supabase isolated migration validation succeeded on prior code-equivalent head; this test-only correction does not change migrations.

### Mixed-feed dashboard provenance correction

- Review of the live dashboard renderer found that the freshness pill labeled a mixed shared + on-demand response as only a stored scan, hiding the fallback scan's partial/success state. This contradicted the backend's explicit `mixed_shared_and_on_demand_public_feeds` scope.
- Updated the market-first dashboard to label mixed responses as `저장 + 실시간 공개 피드` and append the fallback scan status. Added `test_market_freshness_identifies_mixed_shared_and_fallback_feeds`.
- UI commit: `3adc79fbae4e430b983e51b87732291c551eb815`; regression test commit: `eff9b94b5a57ebb2e635ba04bc6341bafafd1f9c`.
- Exact-head CI is required for this UI change and the preceding fallback fixture correction. Status remains **IMPLEMENTED_UNVERIFIED** until latest PR-head UI/runtime, Shorts runtime, and isolated Supabase workflows finish. All PRs remain Draft/Open/Unmerged; no deployment or publication.

### Unknown trend-source health fail-closed correction

- Further backend review found that missing/unknown source health was counted as not-fresh but the individual trend row still appeared non-stale and could retain a computed growth percentage. That contradicted the confirmed-source freshness contract.
- Shared trend rows are now considered fresh only when source health is explicitly `success`; failed, running, and unknown states are stale and do not receive a current growth calculation. The UI distinguishes a known source failure from unconfirmed source health.
- Added backend regression `test_unknown_source_health_is_stale_and_never_reports_growth` and UI assertions for the distinct unknown-health label.
- Code commits: `76b891e` (store), `8f368ba` (UI); tests: `78c4b46`, `4d21d21`.
- Live Supabase read-only check against active project `ai_studio` / `lmdhgqfqvfyymfrovaty` confirms `public_trend_signals` and `public_trend_scans` currently each contain **0 rows**. The trend-store migration is applied, but no live ingestion has populated it. No database write, migration, worker activation, or credential change was performed. Isolated CI success must not be described as live ingestion.
- Exact-head UI/runtime, Shorts runtime, and isolated Supabase workflows are required for the latest code/test head. Status: **IMPLEMENTED_UNVERIFIED** pending these runs. PR #33 remains Draft/Open/Unmerged.

### On-demand source-local deduplication parity

- Review found the same cross-source deduplication defect in the read-only on-demand snapshot path: it keyed by only region/topic, so identical topics from Google News and Google Trends in the same country could be collapsed before reaching the shared store.
- Changed the on-demand dedupe key to `(region, source_name, normalized_topic)`, matching the shared-store source-local identity rule. Added `test_on_demand_snapshot_keeps_same_topic_from_distinct_sources`.
- Code commit: `8e243588f3b53cde0296f7adc79dbea658b126e9`; test commit: `ac407d6f22e387f10b81da772f5a3594f758b7af`.
- Prior exact code/test head `4d21d21e520a7afc00382eacedc10fe1e24a1fd8` passed 880 tests (2 optional skips), Playwright desktop/mobile interaction smoke, browser JS syntax, safe 30-output dry run, and Windows encrypted backup/restore. MP4 runtime and latest-head CI were still running at that point. This new on-demand dedupe fix requires a fresh exact-head CI run.
- Current overall status remains **IMPLEMENTED_UNVERIFIED** pending latest-head NEXUS UI/runtime, Shorts runtime, and isolated Supabase workflows. Live Supabase remains read-only and unmodified.

### On-demand dedupe test-fixture correction

- The first CI attempt for the new on-demand cross-source dedupe regression failed during test-module import because a PowerShell/GitHub Contents API escaping layer doubled Python line-continuation backslashes. The failure was isolated to test syntax; the implementation change itself compiled.
- Rewrote both on-demand snapshot test context managers as nested `with` blocks and restored the original snapshot/caching assertions. Confirmed the corrected source at commit `c5f915200378d7d8d84d83932707b746b0361a34` contains no malformed line continuations in the new test.
- This is a test-only correction. New exact-head CI is required before marking the on-demand source-local dedupe fix verified.

## NEXUS-TWO-TRACK-VERIFIED-20261202 — latest integration acceptance and live-state audit

- **Status: VERIFIED (repository code + exact-head CI); live operational acceptance remains BLOCKED by unapplied migrations and unconfigured ingestion.**
- Latest PR #33 HEAD: `4f7b6c48dc4fc926ce91faf21d45fdcf7cc330cc`; application/test head: `c5f915200378d7d8d84d83932707b746b0361a34`. PR #33 Draft/Open/Unmerged/mergeable; PRs #29–#32 Draft/Open/Unmerged.
- Exact latest-head workflows all **SUCCESS**: NEXUS UI/runtime [#46787904665](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46787904665), Shorts runtime [#46787904528](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46787904528), isolated Supabase [#46787904671](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46787904671).
- 881 tests passed with 2 optional skips. UI JavaScript syntax, Docker Compose, safe 30-output dry-run, Playwright desktop/mobile interactions/screenshots, production runtime image, real MP4 render/inspection, Windows encrypted backup/restore passed. Shorts Python checks, Windows script parsing, and MP4 render passed. Isolated Supabase replay and PKCE, two-user RLS, platform variants, Studio settings/trend history, scheduled upload lifecycle/recovery, ACL and DB lint passed.
- Final code fixes in this pass: per-market fallback capacity and freshness based on confirmed successful source counts; source-local deduplication in both shared and on-demand paths; unknown/failed source health marked stale with no growth calculation; dashboard provenance label distinguishes shared + on-demand feed and displays fallback scan state. Regression tests cover all cases.
- Live Supabase read-only audit: active `ai_studio` / `lmdhgqfqvfyymfrovaty`, PostgreSQL 17.11; 27 applied migrations vs 48 repository SQL migrations (21 pending); live `public_trend_signals` and `public_trend_scans` each have 0 rows; `public_trend_signal_observations`, `shorts_job_studio_settings`, and Studio settings RPC are absent. No live schema/data/ACL/Auth changes or worker activation were performed.
- Latest Vercel Preview absent due Free daily deployment cap (`api-deployments-free-per-day`, >100/day); no paid upgrade.
- Remaining owner-only gates: approve a live migration window, authorize/configure actual trend worker ingestion, validate user's local Windows/Ollama and local MP4 artifact, and authorize provider-private YouTube/TikTok E2E. Keep human approval required; no public upload.
- No main write, PR merge, force-push, Production deployment, live database mutation, credential change, worker activation, public publishing, paid upgrade, Claude, or Codex use.


## Superseding reconciliation — 2026-12-02 (current PR #33 candidate)

This section supersedes older status entries above when they identify a different current PR head, application/test head, test count, or Preview status. Historical entries remain for audit only.

- Canonical repository: `justinhblee-prog/nexus_ai`; current integrated candidate: [PR #33](https://github.com/justinhblee-prog/nexus_ai/pull/33), branch `feat/nexus-two-track-reconciled-20261202`, base `integration/nexus-parallel-stack-reconcile-20261202`.
- Current PR head is documentation-only SHA `2cdebf4231ffb34d9a9b5921bbf61224ddcf1173`. The exact application/test SHA verified by the latest four workflows is `5b3fffae629fee7e5633dac985a4909c89a8c9db`; do not claim that the later documentation-only head itself received a fresh runtime CI run.
- Exact application/test-head workflows: NEXUS UI/runtime [46826883683](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883683), Shorts runtime [46826883651](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883651), isolated Supabase migration replay [46826883624](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883624), Graphify Windows [46826883622](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46826883622) — all **SUCCESS**. Python suite: 894 passed, 2 skipped. Browser PC/mobile and Discovery→Studio provenance flow, storyboard/voice preview, Windows encrypted backup/isolated restore, production MP4 render, isolated full migration replay and DB lint passed.
- PR #33 and source PRs #29–#32 are Draft/Open/Unmerged; mergeable. No merge, main write, force-push, history rewrite, Production deploy, live database mutation, worker activation, credential/ACL/Auth change, upload/publication, or paid upgrade.
- Latest READY Vercel Preview that could be verified is deployment `dpl_HkATzRXtkW1Vao47EtFNuMBxXJi1`, source SHA `9d9c970621b09e3bef82c455ed0a288ed90ad34a`; it is stale and is **not** evidence for application/test SHA `5b3fffae`. A newer deployment attempt was blocked by the Vercel Free daily deployment quota. No current-head Preview exists.
- Live Supabase remains read-only: 27 applied / 48 repository migrations / 21 pending; no live migration or data mutation. Live trend tables remain unpopulated; hosted trend worker remains disabled. The 46-market migration was validated in isolated CI only.
- Remaining owner-controlled acceptance: approved maintenance window + backup/rollback for 21 migrations; live trend ingestion and persistence; hosted two-user RLS E2E; user's Windows/Ollama and local MP4 verification; explicitly authorized private YouTube E2E; TikTok app/creator approval and provider E2E; fresh Preview after quota permits. Human approval remains mandatory before uploads.



## Superseding reconciliation — 2026-12-03 (PC-first world-map dashboard, Draft PR #52)

This entry supersedes older dashboard Preview and integration-candidate status above for the specific world-map presentation work. The broader live-data and owner-approval gates remain unchanged.

- Canonical repository: `justinhblee-prog/nexus_ai`. Feature branch: `feat/nexus-global-world-map-wide-20261203`; exact application/test head: `f872a7a3bcc8ba83fa193d42c3e4f08b6530ee14`. Stacked base: `integration/nexus-global-intelligence-safe-rebase-20261203` (base head observed during this pass: `2cfa804f78f2960d117c3b26f69b0fbd9610ea7d`). Draft PR [#52](https://github.com/justinhblee-prog/nexus_ai/pull/52) is **OPEN / DRAFT / UNMERGED**, mergeable.
- Frontend change: on PC widths above 1050px, the existing 178-country Natural Earth map now occupies the full Global Intelligence canvas; cross-market details flow below it. Existing configured-market markers, selected-country detail, region-query refresh, and country-filtered trend results are preserved. No new backend endpoint was added; the existing Global Intelligence API and workspace pipeline handoff are reused.
- Exact-head NEXUS validation [#47075144878](https://github.com/justinhblee-prog/nexus_ai/actions/runs/47074484171) **SUCCESS**: 986 Python tests, backend compilation, and frontend JavaScript syntax checks passed.
- Exact-head NEXUS UI/runtime validation [#47075144740](https://github.com/justinhblee-prog/nexus_ai/actions/runs/47074484165) **SUCCESS**: Playwright dashboard, country selection/filter, trend-to-Studio handoff, approval flow, mobile layout, 13 responsive viewport widths (344–1920px), desktop full-width map assertion, 20 screenshot artifacts, Windows encrypted backup/restore, production Docker image build, and 3 production-container integration tests including real MP4 rendering passed.
- Screenshot artifact: [nexus-workspace-ui-screenshots](https://github.com/justinhblee-prog/nexus_ai/actions/runs/47075144740/artifacts/15702349249), 20 PNGs, retained until 2026-12-10.
- Regression stabilization: the hosted Global Intelligence browser smoke now waits for the asynchronous region API response after clearing the country/category filters before asserting that all trend cards return. This removes the prior timing race; it does not change production filtering behavior.
- Vercel Preview is **READY** at [neural-network-fmr784g39-justinhblee-9540.vercel.app](https://neural-network-fmr784g39-justinhblee-9540.vercel.app), deployment `dpl_CRGQ7Jo2GbN1nyCNu7Yx1yxNYWbB`, built from app-source commit `4ff5020fdb85a3d45055ade78497d4f5c46c60a8`. The exact test head `f872a7a3...` adds a browser assertion and waits for the asynchronous global-region refresh after filter reset; no application source changed after the Preview source commit.
- Backend/live-data boundary: existing hosted Global Intelligence API is reused. Live Supabase remains read-only; no live migrations, data writes, worker activation, or public publishing were performed. The persisted public trend tables remain unpopulated and live collector activation remains owner-gated; do not claim persistent live ingestion is complete.
- No merge, main write, force-push, Production deployment, live Supabase mutation, worker activation, public upload, paid upgrade, or credential change.

## NEXUS-POSTGREST-IDENTITY-FALLBACK-20261211 — narrow schema-compatibility fallback

- **Status: VERIFIED.** PR #174 integrated branch; code commit `a5bcf25e9a4afe37ba689539f7b0dce2884c5d54`; regression-test commit `a7248073b0ac02cb96c4b9004da189520a3f36d4`; exact-head NEXUS validation #48677958456, UI/runtime #48677958497, and isolated Supabase migration validation #48677958484 all **SUCCESS** on `b7919da26f2e410639cd1d307abdd5bc67e60b71`.
- Review found both optional canonical-identity projection fallbacks treated every PostgREST HTTP 400 as evidence that optional columns were absent. This could hide malformed filters or unrelated query defects by issuing a second, legacy-shaped request.
- Both fallback paths now retry only for stable missing-column provider codes `42703` (PostgreSQL undefined_column) or `PGRST204` (PostgREST schema-cache column missing). Other 400 errors propagate unchanged.
- Updated the legacy-migration regression fixture to use `PGRST204`; added separate regressions proving unrelated `PGRST100` errors propagate without a retry for both the current-signal projection and observation-history projection.
- Changed paths: `hosted_trend_store.py`, `tests/test_hosted_trend_store.py`.
- Exact-head acceptance: **VERIFIED** on `b7919da26f2e410639cd1d307abdd5bc67e60b71`; all three required workflows passed. NEXUS Python suite reported 1,111 tests; UI/runtime verified hosted API, all eight workspace views, mobile layout, trend-to-Studio approval handoff, storyboard, voice preview, and a production-image MP4 render; isolated Supabase migration replay, tenant isolation, Studio asset isolation, scheduled-upload safety, and schema lint passed.
- Safety: read-only application code only; no live Supabase writes/migrations, worker activation, publishing, credential changes, merge, or deployment.

## NEXUS-STUDIO-CREATE-HANDOFF-20261211 — open the editor after hosted job creation

- **Status: VERIFIED.** PR #174 branch `integration/nexus-combined-runtime-studio-20261210`; implementation commit `9b06e388a0c928c95bcfe45eb3d45488eb32e7e9`; regression test commit `8db04149628612f689521191442dabbe0b020c62`; governance reconciliation commit `e17d1f3bb625770838d22fd65d1f52e97cfbd448`; exact-head acceptance on `97048792bda0cd86d3c6c048885db291f71c4f9e` passed.
- Review of the exact deployed HTML found two competing submit-handler assignments for the Studio create form. The final active handler created the hosted job but did not open its Studio project; the earlier, overwritten handler contained a duplicated project-load call. The topic-queue handler was also assigned twice.
- Removed the obsolete duplicate assignments and made the single authoritative create handler call `loadStudioProject(job_id, stage)` exactly once after a confirmed job response, before refreshing workspace data.
- Added a regression contract asserting one create-form handler and exactly one post-create project handoff.
- Updated `AGENTS.md` active branch/PR pointers from stale PR #11 to the observed current PR #174 and its explicit stack base.
- Changed paths: `workspace.html`, `tests/test_global_intelligence_ui.py`, `AGENTS.md`, `docs/DEVELOPMENT_WORK_LEDGER.md`.
- Exact-head acceptance: **VERIFIED** on `97048792bda0cd86d3c6c048885db291f71c4f9e`. NEXUS validation #48679512341 passed with 1,112 Python tests, including the create-handoff regression; UI/runtime #48679512204 passed (desktop/mobile workspace views, Studio and trend approval browser flows, Windows backup/restore, production-image MP4 render); isolated Supabase migration validation #48679512245 passed (empty-database migration replay, PKCE concurrency, two-user RLS, Studio asset isolation, scheduled upload safety, admin ACL and schema lint); Graphify #48679512218 passed. The exact-head Vercel Preview `dpl_UFYK9wc87pUryKPeYUvJVEEuYGvg` is READY; `/healthz` and `/` returned HTTP 200; served HTML contains exactly one create handler and one project handoff. Runtime log query returned no records.
- Safety: no authenticated job was created, no live data was changed, and no worker, upload, or deployment action was activated. PR remains Draft/Open/Unmerged.
- Final reconciliation on `97048792bda0cd86d3c6c048885db291f71c4f9e`: PR #174 exact-head NEXUS, UI/runtime, isolated Supabase, and Graphify workflows all succeeded; 1,112 Python tests executed. Exact-head Vercel Preview is READY and public liveness/page smoke returned HTTP 200. `docs/BUILD_STATUS.md` and `docs/PROJECT_HANDOVER_CURRENT.md` now carry the same superseding status.

## NEXUS-STUDIO-HANDLER-DEDUP-20261211 — remove overwritten voice controls

- **Status: VERIFIED.** PR #174 branch `integration/nexus-combined-runtime-studio-20261210`; UI cleanup commits `ceef176a71959e73b55bdeeef8f357e52dd34322` and `1408eb61749523cada4ffdf1b7c3faf8756f10ca`; regression-test commits `65189f7d90d3cd8f9f1f5292d8ccb9ee2764f7f9` and `f024c5dba8589090a4bdbf37ebb01d6c8b009516`; exact-head acceptance on `1877e50fd08d4d7584d802f738fd1b71ecc04dcf` passed.
- A full workspace DOM event-assignment audit found the voice-preview button and voice rate/pitch controls were assigned twice. The later assignments silently overwrote identical earlier handlers, so behavior was currently duplicated in source but only one copy ran.
- Removed the overwritten copies and added a regression test that scans all simple workspace DOM event assignments and fails on duplicate element/event pairs. The previous Studio-create handoff fix remains intact.
- Changed paths: `workspace.html`, `tests/test_global_intelligence_ui.py`, `docs/DEVELOPMENT_WORK_LEDGER.md`.
- A direct source audit finds no duplicate `on*` assignments across the 49 audited workspace element/event pairs. Exact-head acceptance: **VERIFIED** on `1877e50fd08d4d7584d802f738fd1b71ecc04dcf`: NEXUS validation #48681415888 (1,113 Python tests), UI/runtime #48681415923, isolated Supabase #48681415912, and Graphify #48681415894 all **SUCCESS** with matching `head_sha`. Vercel Preview `dpl_EAuz25XTJ3WSWBGzdC9Y8dHyZuoq` is READY; `/healthz` and `/` returned HTTP 200; served HTML contains one assignment each for Studio create, voice preview, voice rate, and voice pitch; no runtime logs were returned.
- Safety: no authenticated job creation, live data mutation, worker activation, upload, merge, or deployment action.
- Final reconciliation: `1877e50fd08d4d7584d802f738fd1b71ecc04dcf` is the latest code/test head with all four required exact-head workflows successful; the subsequent documentation-only reconciliation is recorded in the current PR history. Cloudflare Worker build remains a separate blocked/not-deployed integration; Vercel Preview is healthy.


## NEXUS-PR174-EXACT-HEAD-RECONCILIATION-20261211 — latest integrated candidate

- **Status: VERIFIED (repository code, regression suite, UI/runtime, isolated database validation, Graphify, and Vercel Preview); real-user/provider/live-database acceptance remains separately gated.**
- Canonical repository: `justinhblee-prog/nexus_ai`; [Draft PR #174](https://github.com/justinhblee-prog/nexus_ai/pull/174), branch `integration/nexus-combined-runtime-studio-20261210`, base `feat/nexus-global-intelligence-command-center-20261208`.
- Exact application/test HEAD validated: `5d2e3acf84a3f5e1f84809dbb0c59cca064eb9d7`. This ledger reconciliation is documentation-only and does not change the validated application/test tree. PR remains **OPEN / DRAFT / UNMERGED / mergeable**.
- All four required PR-triggered workflows completed **SUCCESS** on this exact application/test SHA (verified through each run's `head_sha`):
  - NEXUS validation [#48682131409](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48682131409).
  - UI/runtime [#48682131363](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48682131363).
  - Isolated Supabase migration/RLS validation [#48682131437](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48682131437).
  - Graphify code-only validation [#48682131377](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48682131377).
- The exact-SHA Vercel Preview is **READY**: deployment `dpl_9xix1kszHdKPAQSSUxez2jCr46iF`, [Preview URL](https://neural-network-77nya58x7-justinhblee-9540.vercel.app). Deployment metadata confirms the same branch and commit. The separate Vercel free daily build-quota failure comment does not invalidate this already-READY deployment; no upgrade or quota workaround was used.
- The seven active implementation entries at the top of this ledger (article-history source URL isolation, market freshness KPI clarity, stale-only map shape status, stale-only market coverage, candidate provenance deduplication, source-URL freshness on identity approval, and market-scope overlap guard) are now **VERIFIED** against the exact validated application/test SHA. The atomic multilingual identity review entry is likewise included in the Python regression suite and NEXUS validation on the exact application/test SHA.
- The four workflows collectively cover backend compilation/Python regression, frontend syntax and browser/runtime interactions, desktop/mobile UI, Windows encrypted backup/isolated restore, production runtime image/MP4 rendering, empty-database migration replay, synthetic two-user RLS and Studio asset/scheduled-upload isolation, ACL/schema lint, and code-only graph/privacy checks. Do not reinterpret isolated two-user RLS fixtures as authenticated hosted-user E2E.
- Remaining gates are distinct and unchanged: authenticated hosted Studio save/reload + private-media lifecycle; reproduction of the previously reported signed-in Global Intelligence HTTP 400 with sanitized request evidence; owner-approved live Supabase migrations and separately authorized trend-worker activation; user-device local Windows/Ollama/TTS acceptance; explicitly authorized private-only YouTube E2E; TikTok app/creator approval and provider E2E. Existing Google OAuth remains completed; do not request re-consent without provider evidence.
- Vercel runtime-log connector access previously returned 403; this is a tooling permission limitation, not evidence of Preview failure. Do not infer the cause of the authenticated HTTP 400 without a real authenticated request and provider error code.
- Safety: no merge, main write, force-push, history rewrite, Production deployment, live Supabase mutation, hosted worker activation, credential change, public provider upload/publishing, paid upgrade, or Cloudflare work.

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


## NEXUS-PR175-DASHBOARD-400-AND-LIVE-AUDIT-20261211

- **Status: CODE + EXACT-HEAD CI VERIFIED; LIVE AUTHENTICATED ACCEPTANCE STILL OWNER/SESSION-GATED.**
- Exact PR: [#175](https://github.com/justinhblee-prog/nexus_ai/pull/175), branch `fix/nexus-discussed-map-first-dashboard-20261211`; application/test head before documentation reconciliation: `59e2ff28caa902f8ad12eb1370ea90dec2f3c35b`; base: `3b77131c1333a0b50e3ef2f614f0bfac46faa7f0`.
- Dashboard work: world map promoted to the dominant full-width dashboard surface; country detail remains adjacent; comparison panels follow; selected-trend propagation panel now mounted; EN/JA translations added without removing KO.
- Global Intelligence HTTP 400 investigation: Supabase Postgres logs show SQLSTATE `42703` for missing `canonical_topic_id` on `public_trend_signals` and `public_trend_signal_observations`. Live migration `nexus_multilingual_topic_identity` is pending. Existing backend fallback recognizes `42703` and `PGRST204`; added regression tests at the REST client and hosted trend store layers. The logged 400s occurred before exact-head Preview deployment; no authenticated request against the new Preview was available.
- Live Supabase read-only audit: ACTIVE_HEALTHY / PostgreSQL 17.11; 55 applied ledger entries, 59 repository migration files, 6 repository migrations pending, 2 live-only ledger entries needing source reconciliation. Trend tables contain 1,100 current signals and 10,000 observations; last successful daily scan 1,036 items, 94 successful sources, 0 failed, 2026-12-10 03:04:59 UTC.
- Exact-head workflows: NEXUS validation `48779148611` SUCCESS (1,160 tests); Graphify `48779148582` SUCCESS (3,530 nodes, 7,990 edges, 298 source files); UI/runtime `48779148663` SUCCESS (browser desktop/mobile, encrypted backup/restore, real MP4 render).
- Exact-head Vercel Preview READY: `https://neural-network-119x9wkin-justinhblee-9540.vercel.app`; root/static assets/healthz return 200. Unauthenticated intelligence route returns expected 401; authenticated request not yet verified.
- Supabase advisor findings: leaked-password protection disabled; 14 authenticated-executable SECURITY DEFINER functions flagged. Review function-by-function; do not blanket revoke RPC grants used by the hosted app. Auth setting/grant changes require owner approval.
- Remaining acceptance: authenticated Studio project/media lifecycle, authenticated post-deploy Global Intelligence request, user-device Windows/Ollama/WhisperX/Qwen3-TTS, explicitly approved private-only YouTube E2E, TikTok app/creator approval and provider E2E. Six pending migrations require an approved rollout window, backup, and rollback plan; trend worker stays disabled pending separate approval.
- Safety: no live database writes/migrations, Auth/ACL/credential changes, worker activation, provider upload/publication, merge, main write, Production deployment, paid upgrade, or Cloudflare work.


## NEXUS-PR175-RLS-403-MEMBER-RPC-AND-ACCEPTANCE-20261211

- Latest code HEAD: `928a0ecc4b40aae5769c55428ab20883ad4b5fb9`; Draft PR #175 remains OPEN / UNMERGED.
- Live Supabase logs exposed two independent API compatibility issues:
  1. Trend identity columns absent in live schema: Postgres SQLSTATE `42703` for `canonical_topic_id` on both signal tables. Existing fallback is retained and now has 42703 extraction + legacy projection regression coverage.
  2. Production approval queue queried `shorts_job_studio_settings` directly using the end-user JWT, while live grants intentionally allow SELECT only to service_role and no authenticated SELECT policy exists. Replaced direct read with `read_hosted_shorts_job_trend_context`, a member-checked SECURITY DEFINER RPC returning only trend_context. If RPC migration is not deployed, editor delegated review fails closed; owner/admin queue is still accessible. No service-role token is exposed to browser code.
- New migration: `20261211140000_nexus_member_scoped_studio_trend_context.sql`. Local isolated migration replay and lint passed; NOT applied to live Supabase.
- Latest NEXUS validation `48781158966` passed 1,160 tests. Graphify `48781054484` passed (3,530 nodes / 7,990 edges / 298 source files). Supabase local migration validation `48780763470` passed fresh replay, PKCE concurrency, workspace RLS isolation, Studio isolation, scheduled claim, ACL hardening, and DB lint. MP4 render and Windows encrypted backup/restore passed.
- Vercel Preview last READY at code commit `59e2ff28`; subsequent latest code commits are blocked by Vercel's 24-hour deployment rate limit. Do not retry or upgrade. No Production deployment.
- Live Supabase read-only audit: 55 applied migration records; 60 repo migration files; 7 pending migrations including the new member-scoped context RPC; 2 live-only migration records need source reconciliation. Trend data: 1,100 current signals, 10,000 observations, 46 markets; last successful daily scan 1,036 items / 94 successful sources / 0 failed at 2026-12-10 03:04:59 UTC.
- Owner/device/provider acceptance remains: authenticated Studio save/reopen/private media lifecycle; authenticated post-deploy Global Intelligence request; user-PC WhisperX/Qwen3-TTS/Ollama; explicit private-only YouTube E2E; TikTok app/creator approval. Live migrations, Auth settings, grants, worker activation, and provider uploads remain approval-gated.
- Safety: no live DB writes/migrations, Auth/ACL/credential changes, worker activation, provider upload/publication, merge, main write, Production deployment, paid upgrade, or Cloudflare work.


## NEXUS-PR175-MEMBER-SCOPED-RPC-TESTS-AND-LIVE-MIGRATION-HISTORY-RECONCILIATION-20261211

- Current branch HEAD at time of entry: `6fd93e45710d1bf50f0c6b1c42bfb6b000292cff`; PR #175 remains OPEN / DRAFT / UNMERGED.
- Added PostgreSQL integration coverage to `supabase/operations/test_studio_settings_isolation.sql`: owner/member context read returns only same-workspace jobs; non-member receives insufficient_privilege; ACL confirms authenticated can execute and anon cannot. Isolated Supabase workflow replay and lint passed.
- Corrected stale production-approval queue test fixture to model the new RPC rather than a direct SELECT from `shorts_job_studio_settings`; added missing-RPC 404 fail-closed test. Latest NEXUS validation passed 1,161 tests.
- Latest CI all passed on exact HEAD: UI/runtime including Playwright, desktop/mobile, 30-output dry run, MP4 render and Windows encrypted backup/restore; Graphify 3,538 nodes / 8,012 edges / 300 files; isolated Supabase migration replay, RLS, PKCE, Studio RPC isolation, scheduled claims, ACL and DB lint.
- Latest READY Preview: https://neural-network-dv1a7bkjm-justinhblee-9540.vercel.app, app code SHA `6d94a8c3`; later commits were test/SQL test changes only.
- Live migration history read-only reconciliation by name: 60 repo migration files / 55 live ledger rows; 7 repo migrations pending by name; 2 live-only ledger entries `nexus_workspace_aurora_theme` and `nexus_approval_rls_initplan_fix`; 26 shared migration names have mismatched version prefixes (repo old timestamp vs live 20261204 timestamp). Supabase CLI tracks migration versions, so raw `supabase migration up` could replay 26 already-applied DDL migrations. Do not apply live migrations until version mappings are reconciled, two live-only SQL sources are recovered, and schema/backup diff is reviewed. No live migration applied.
- Pending-by-name: nexus_naver_search_trend_budget, nexus_multilingual_topic_identity, nexus_studio_asset_job_isolation, nexus_studio_asset_atomic_delete, nexus_studio_asset_storage_cleanup_retry, nexus_studio_asset_registration_atomic, nexus_member_scoped_studio_trend_context.
- Live trend snapshot: 1,100 signals, 10,000 observations, 46 markets; last successful daily scan 2026-12-10 03:04:59 UTC (1,036 items, 94 successful sources, zero failures). Worker remains disabled.
- Supabase advisor: leaked-password protection disabled; 14 authenticated-executable SECURITY DEFINER warnings and existing private-RLS/performance notices. Do not blanket revoke RPCs; Auth/ACL changes remain approval-gated.
- Remaining acceptance: authenticated Studio save/reopen/private asset lifecycle; authenticated Global Intelligence request on Preview; user-device Windows/Ollama/WhisperX/Qwen3-TTS; explicitly authorized private-only YouTube E2E; TikTok app/creator approval and provider E2E.
- Safety unchanged: no live DB mutation, migration application, Auth/ACL/credential change, worker activation, provider publication, merge, main write, force-push, Production deployment, paid upgrade or Cloudflare work.


## NEXUS-PR175-LIVE-MIGRATION-HISTORY-RECONCILED-20261211

- Latest validated code HEAD: `578f3a70646b743b08e109665e0acb40d397c739`; PR #175 remains OPEN / DRAFT / UNMERGED.
- Reconciled migration history against live Supabase read-only ledger. Repo has 62 migration files; live ledger has 55 entries. All 55 applied migrations now have exact matching version prefix + name and identical SQL blob contents in the repository. Recovered Aurora theme and approval RLS initplan migration source from historical branches; aligned 26 version-mismatched filenames to live versions and updated 18 test files' hard-coded migration paths. Zero live-only entries and zero applied version/name mismatches.
- Seven migrations remain pending: nexus_naver_search_trend_budget, nexus_multilingual_topic_identity, nexus_studio_asset_job_isolation, nexus_studio_asset_atomic_delete, nexus_studio_asset_storage_cleanup_retry, nexus_studio_asset_registration_atomic, nexus_member_scoped_studio_trend_context. No live migration applied. Current production preflight confirms all required trend/approval tables exist, approval RLS enabled, `canonical_topic_id` absent, new member-scoped trend-context RPC absent, and service_role-only Studio settings SELECT ACL intact.
- Latest exact-code CI all success: NEXUS 1,161 Python tests; UI/Playwright locale persistence, desktop/mobile, benchmark dry run, real MP4 and Windows encrypted backup/restore; Graphify 3,540 nodes / 8,012 edges / 302 files; isolated Supabase fresh replay, PKCE, RLS, Studio context RPC isolation, asset isolation, scheduled claims, ACL hardening and DB lint.
- Preview READY at https://neural-network-dv1a7bkjm-justinhblee-9540.vercel.app, app code SHA `6d94a8c3`; later commits changed migration filenames/tests/docs only.
- Live rollout still requires verified restorable backup and approved change window; run read-only preflight, apply only seven pending migrations in chronological order, verify schema/RLS/ACLs, then perform authenticated Studio/Global Intelligence E2E. Trend worker remains disabled.
- Remaining device/provider acceptance: Windows/Ollama/WhisperX/Qwen3-TTS, explicitly approved private-only YouTube E2E, TikTok app/creator approval. Auth settings and ACL changes remain separately approval-gated.
- Safety unchanged: no live DB mutation, Auth/ACL/credential changes, worker activation, provider publication, merge, main write, force-push, Production deployment, paid upgrade or Cloudflare work.


---

## NEXUS-PR175-EXACT-TIP-PREVIEW-AND-TRACK-RECONCILIATION-20261211

- Current integrated candidate: PR #175, branch `fix/nexus-discussed-map-first-dashboard-20261211`, exact branch tip `85881e6edacd07717d209b458b0d3f0a232430e7`; base integration branch at `3b77131c1333a0b50e3ef2f614f0bfac46faa7f0`. Compare confirms 42 commits ahead / 0 behind. PR remains OPEN / DRAFT / UNMERGED.
- Exact-tip Vercel Preview is READY at https://neural-network-cntf5f5mz-justinhblee-9540.vercel.app (deployment `dpl_FqBgJNiMeyADKLUYzMFAXAUC33nV`, source SHA exactly equals branch tip).
- Exact-tip workflows all SUCCESS: NEXUS validation `48791542547`, UI/runtime `48791542883`, Graphify `48791542557`, isolated Supabase `48791542718`. Job-level validation passed for Python/frontend syntax, browser interactions, desktop/mobile, real MP4 render/inspection, Windows encrypted backup/isolated restore, Graphify integrity/privacy, fresh isolated migration replay, RLS/ACL and DB lint.
- Issue #54 was reconciled with current implementation: Studio is integrated in the Vercel-first candidate via PR #174/#175; remaining waveform/keyframe and full responsive polish, speech/device quality, product-wide localization, authenticated real-user workflow and live/provider acceptance remain open.
- Issue #24 was updated with current integration baseline and parallel execution rule; historical PR #22–#33 notes remain historical.
- Live Supabase remains read-only: 55 applied entries match exact repository SQL; seven pending migrations; no live migration or worker activation. Auth/ACL changes remain owner-approved only.
- Safety unchanged: no merge/main write, force-push/history rewrite, Production deployment, live DB mutation, Auth/ACL/credential changes, worker activation, provider upload/publication, paid upgrade or Cloudflare deployment.


## Exact-tip Vercel Preview verification — 2026-12-12

- Application-code commit deployed to Preview: `483bff361f16fc319826e3b791c95390600cf56b`; subsequent branch commits in this documentation section update handover/status records only.
- Exact-tip Vercel Preview is READY: https://neural-network-bt52om913-justinhblee-9540.vercel.app (deployment `dpl_9qct8P9fXqWbTgxg3awX6oYiT6A1`). Source SHA verified exactly; Vercel Preview-only environment values were set for Supabase URL, publishable key, and hosted auth enablement. Production and other branches were not changed.
- Live HTTP smoke: app root 200; `/api/hosted/auth-config` 200; unauthenticated `/api/hosted/me` and `/api/hosted/workspaces` return 401 with `Valid Supabase bearer token required`. This proves the hosted configuration endpoint and unauthenticated denial only; it does not prove a real signed-in user journey.
- Exact-tip CI: 1,183 Python tests; frontend syntax; UI/runtime browser tests and real MP4 rendering; Windows encrypted backup/restore; Graphify 3,582 nodes / 8,101 edges / 305 source files; isolated Supabase migration replay and DB lint all passed.
- PR #175 remains Draft/Open/Unmerged. Seven live migrations remain pending and were not applied. Live Auth/ACL settings, worker activation, YouTube private E2E, TikTok approval, Production deployment, and merge remain separately gated. No Cloudflare deployment.
- Next acceptance work: signed-in Preview session through trend → project → private media → timeline/keyframes → subtitles/dubbing → render/download → policy/review; Windows local speech stack/device acceptance; final product-wide dynamic KO/EN/JA accessibility/copy audit. Do not label these complete from CI or anonymous HTTP checks.

## Superseding localization and map-loading verification — 2026-12-12

- Exact application/test HEAD: `391c96fd221dbea66ccc97c4b5bf64664c78fbfc`; PR #175 remains OPEN / DRAFT / UNMERGED.
- Extended Global Intelligence KO/EN/JA static-copy coverage. English and Japanese dictionaries each contain 1,086 matching keys. The required-copy contract now checks 175 labels; all required entries exist in both locales and differ from the Korean source. A source scan of the Global Intelligence UI found zero remaining Korean static-literal candidates without EN/JA coverage.
- Map behavior remains covered by the delayed-request browser regression: selected-country loading state is visible, `aria-busy` is exposed, the same world-map DOM node remains mounted, and the right-side country panel resolves without navigation/remount.
- All four NEXUS-owned workflows completed SUCCESS on exact application/test HEAD `391c96f`: NEXUS validation [48903215652](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48903215652), UI/runtime [48903215615](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48903215615), Graphify [48903215672](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48903215672), and isolated Supabase migration validation [48903215823](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48903215823).
- No live Supabase migration, worker activation, provider upload/publication, merge, main write, Production deployment, paid upgrade, or Cloudflare deployment was performed. Authenticated user/device and provider acceptance gates remain as previously documented.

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

## Superseding exact-HEAD verification — 2026-12-12, dynamic Global Intelligence action labels

- Verified application/test HEAD: `95067fdfac65a4aae90d9a53b76719814b300e4d`. PR #175 remains OPEN / DRAFT / UNMERGED.
- Added EN/JA dynamic formatters for the interpolated accessibility/action labels used by trend cards and evidence controls: first-stage approval request, open source observation, select shared observed trend, and select verified multilingual topic. Values such as source names and trend titles are preserved while the action phrase is localized.
- Added Python contract assertions and real browser locale assertions for all four dynamic labels in both English and Japanese.
- All four NEXUS-owned CI workflows completed SUCCESS on the exact application/test HEAD:
  - NEXUS validation [48906761905](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48906761905): **1,200 Python tests**, frontend syntax passed.
  - UI/runtime [48906761895](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48906761895): browser interaction and responsive viewport checks passed; production-image MP4 integration **6/6**; Windows encrypted backup and isolated restore passed.
  - Graphify [48906762017](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48906762017): **3,617 nodes / 8,146 edges / 305 source files**, validation and privacy exclusions passed.
  - Isolated Supabase [48906761919](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48906761919): fresh migration replay, PKCE concurrency, workspace RLS isolation, platform-variant isolation, Studio settings/trend history, scheduled upload claim/cancel/recovery, privileged ACL checks, and DB lint passed; **No schema errors found**.
- The open browser preview alias `neural-network-git-fix-nexus-discussed-a9dfb5-justinhblee-9540.vercel.app` currently resolves to READY deployment `dpl_499PAMgw5bRJSGoupt3BdED9shi9`, source commit `b72ae130f5eccf4dd74ec8f45a2c456c95dd9b4e`; it predates this dynamic-label code/test HEAD. No manual deployment was forced; keep the integrated Vercel preview refresh for the final grouped change set.
- No live database mutation/migration, worker activation, provider publication, merge, main write, force-push/history rewrite, Production deployment, paid upgrade, or Cloudflare deployment was performed.

## Superseding exact-HEAD verification — 2026-12-12, media accessibility and keyframe localization

- Application/test HEAD: `1bbde7fad3d3ba09dcf1a9c435836e796c830da9`; PR #175 remains OPEN / DRAFT / UNMERGED.
- Fixed an accessibility localization gap: the shared KO/EN/JA translation layer now translates image `alt` attributes as well as `title`, `placeholder`, and `aria-label`. This covers both private media preview and project image preview descriptions.
- Added EN/JA translations for the production planner's automatic value and Studio keyframe property, clip-relative keyframe time, and keyframe value labels.
- Added Python contract coverage and browser-level EN/JA assertions for the translated media alternative text and keyframe labels.
- Exact-HEAD CI completed SUCCESS across all four NEXUS-owned workflows:
  - NEXUS validation [48907996204](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48907996204): **1,201 Python tests** and frontend syntax passed.
  - UI/runtime [48907996073](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48907996073): **1,201 regression tests** (8 skipped), real browser interaction/locale/responsive checks passed, production-image MP4 integration **6/6**, Windows encrypted backup and isolated restore passed.
  - Graphify [48907996079](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48907996079): **3,618 nodes / 8,147 edges / 305 source files**, integrity and privacy-exclusion validation passed.
  - Isolated Supabase [48907996083](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48907996083): fresh migration replay, PKCE concurrency, two-user RLS isolation, platform variant isolation, Studio settings/trend history, scheduled upload claim/cancel/recovery, privileged ACL checks and database lint passed; **No schema errors found**.
- Vercel Preview alias `neural-network-git-fix-nexus-discussed-a9dfb5-justinhblee-9540.vercel.app` now resolves to READY deployment `dpl_39Qdbr9bPre27LdXo8HY6ZYzg958`, built from this exact application/test HEAD. This is Preview only; no Production deployment.
- No live Supabase mutation/migration, worker activation, public provider upload/post, PR merge, main write, force-push/history rewrite, paid upgrade or Cloudflare deployment was performed.

## Superseding exact-HEAD verification — 2026-12-12, shared network loading coverage

- Application/test HEAD: `c41803c3fb838780d49c77e16fa65487a831e20f`; PR #175 remains OPEN / DRAFT / UNMERGED.
- Expanded the shared network activity indicator beyond same-origin `/api/*` requests. It now also tracks Supabase Auth/REST/Storage/Functions v1 calls and local NEXUS API, WhisperX/ASR, Qwen3-TTS, and Ollama loopback service requests (ports 8503, 8765, 8766, 11434).
- The shared top progress animation remains delayed to avoid flicker, reference-counted across concurrent requests, and accessible via `role=status` / `aria-live`; EN/JA loading copy is already localized.
- Added browser regression coverage proving EN and JA loading messages, visibility/accessibility state, concurrent request reference counting, and Supabase signed-media request tracking.
- Exact-HEAD CI completed SUCCESS across all four NEXUS-owned workflows:
  - NEXUS validation [48908656940](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48908656940): **1,201 Python tests** and frontend syntax passed.
  - UI/runtime [48908656959](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48908656959): **1,201 regression tests** (8 skipped), browser interaction/locale/loading/responsive checks passed, production-image MP4 integration **6/6**, Windows encrypted backup and isolated restore passed.
  - Graphify [48908656945](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48908656945): **3,619 nodes / 8,148 edges / 305 source files**, integrity and privacy-exclusion validation passed.
  - Isolated Supabase [48908656999](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48908656999): fresh migration replay, PKCE concurrency, two-user RLS isolation, platform variant isolation, Studio settings/trend history, scheduled upload claim/cancel/recovery, privileged ACL checks and DB lint passed; **No schema errors found**.
- Vercel Preview alias `neural-network-git-fix-nexus-discussed-a9dfb5-justinhblee-9540.vercel.app` remains READY on deployment `dpl_39Qdbr9bPre27LdXo8HY6ZYzg958`, source SHA `1bbde7fad3d3ba09dcf1a9c435836e796c830da9`. It does **not yet include** this latest network-tracking change. No separate deployment was forced; preserve the grouped Preview update approach.
- No live Supabase mutation/migration, worker activation, public provider upload/post, PR merge, main write, force-push/history rewrite, Production deployment, paid upgrade or Cloudflare deployment was performed.

## Dashboard overview: map-first multilingual trend word cloud — 2026-12-12

This overview mode is distinct from the selected-trend propagation analysis below.

- The **Global Trend Spread Map** is now the first and dominant dashboard surface. Operational KPIs are compact and placed below the map; cross-market, cross-language, source-health, and workflow panels follow beneath it.
- A global word cloud is rendered directly over the world map from the returned observed trend records. The cloud displays up to 24 leading tokens; the right-side detail rail displays up to 8 leading words for the current scope.
- Tokenization uses `Intl.Segmenter` at word granularity, with per-record token deduplication. A token's count is the number of observed trend records containing it; font size is log-scaled from that record count only. Color classes represent the number of distinct observed markets (one, two-to-three, or four-plus). Provider scores, views, searches, mentions, and sales are not mixed into the word weight.
- Each word is positioned near the weighted geographic centroid of the markets where it was observed, with deterministic collision spacing. The word cloud is a visual layer that does not intercept map clicks.
- With no country selected, the right rail shows global top words. Selecting a country keeps the existing world-map SVG mounted, highlights words observed in that market, and refreshes only the right-side market detail and its country-specific word chips. Selecting a right-rail word shows its related trend titles and observed markets.
- The word cloud uses observed records only. Missing countries or tokens are not inferred as zero. The map's selected-trend route layer remains a separate evidence view: dashed animated paths represent chronological source-observation order only when source-observed timestamps are available, and the UI explicitly states that this does **not** establish causal transmission or an origin.
- New overview labels, word-chip states, map accessibility labels, and the interaction guidance are localized in Korean, English, and Japanese.

### Exact application/test verification

- Verified application/test HEAD: `8f9ec977c89d81a17a5f48e6e7c9ebea942f2fbc`.
- NEXUS validation [48912299947](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48912299947): **1,201 Python tests** and frontend syntax passed.
- NEXUS UI/runtime [48912299969](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48912299969): browser word-cloud selection, country selection without map remount, responsive desktop/mobile, existing Studio/OAuth flows, production-image MP4 integration **6/6**, and Windows encrypted backup/isolated restore passed.
- Graphify [48912299944](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48912299944): code graph integrity and privacy validation passed.
- Isolated Supabase [48912300024](https://github.com/justinhblee-prog/nexus_ai/actions/runs/48912300024): fresh migration replay, PKCE concurrency, workspace RLS, platform variant isolation, Studio settings/trend history, scheduled upload recovery, privileged ACL checks, and database lint passed.
- PR #175 remains OPEN / DRAFT / UNMERGED. No Production deployment, live database mutation, worker activation, or provider publication was performed.

### Preview visibility limitation

The current branch code is verified, but the existing Preview alias still resolves to deployment `dpl_GoZ9ioEZTpg6iMPknt6sj9U9iRn1` at source SHA `cf2e7b1609762e22cd995f9a4d6ace9e58ac291b`, not this word-cloud implementation. A new Preview deployment request was rejected by Vercel with HTTP 402, `api-deployments-free-per-day` (retry window 24 hours). No alias was reassigned and no Production deployment was attempted. The current Preview URL therefore does not yet show the new word-cloud layer.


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


## Global map dated-observation playback — 2026-12-13

- Connected the existing persisted `market_timeseries` replay to a visible map overlay: selected date, recorded observation total, and number of observed markets are shown directly over the world map.
- Added play/pause and 1x/2x/4x controls. Playback advances only across dates present in stored data; it does not interpolate missing dates or infer zero activity. Markets with observations on the active date are highlighted on the map, while the adjacent country panel remains independently selectable.
- Added reduced-motion-safe active-market styling and KO/EN/JA labels. UI contract tests cover the replay controls, map overlay, active-market state, and locale dictionaries.
- This is a dated observation playback, not a causal propagation animation. Directional routes remain limited to explicit source-backed relationships with evidence IDs.
- Validation is pending on the exact new branch HEAD. No live DB changes, provider publishing, deploy, merge, or production action.


## Global map replay overlay mounting fix — 2026-12-13

- Fixed a missing DOM mount: the replay controller already updated `[data-map-replay-overlay]`, but the map frame did not render that element. The selected date and observation summary therefore had no visible target.
- Added a persistent overlay inside the world-map frame with a localized idle state. On date selection or playback it displays the date, persisted observation total, and number of markets with observations; existing map markers continue to highlight the matching markets.
- Strengthened the UI contract test to inspect the actual `mapMarkup` template and assert the overlay is mounted adjacent to the SVG, preventing a selector-only false positive.
- Updated the API/dashboard documentation. Exact-HEAD CI is running; no local test run is claimed.
- No deployment, live database mutation, worker activation, provider publication, merge, or production action.


## Global map replay lifecycle on country selection — 2026-12-13

- Fixed a playback lifecycle edge case: selecting a different country while dated-observation playback was active left the old timer running during the country detail refresh.
- Added a map-root selection event that stops the active replay before the selected-market request begins. The map and current replay date remain mounted; only the playback timer is paused and the right-side market detail refreshes independently.
- Added a UI contract regression test for the event binding and ordering before the market state changes. No local test run is claimed; exact-HEAD CI is required.
- No deployment, live database mutation, worker activation, provider publication, merge, or production action.


## Cross-market evidence timestamp test alignment — 2026-12-13

- Reconciled a stale regression assertion with the current evidence-card template: source links and the no-link fallback each render timestamp provenance and immutable evidence IDs in their own markup branch.
- The prior exact-HEAD validation and UI regression jobs exposed this assertion mismatch (1,263 tests, one failure); production browser/render and Windows backup/restore jobs passed. Updated the assertion to cover both actual branches rather than the removed intermediate `sourceMarkup` variable.
- The newly added replay lifecycle test and this assertion correction require fresh exact-HEAD CI. No local test run is claimed.


- Extended the same stop behavior to countries without a configured collection market. Those map clicks update the side panel locally instead of calling the API, so they now emit the selection event before changing the selected region as well.


## Cross-market timestamp test alignment — 2026-12-13

- Updated the legacy global-intelligence UI test to assert the current timestamp provenance conditional (`source_observed_at` versus recorded-time fallback) rather than a removed intermediate variable.
- Runtime behavior is unchanged; the test now protects the current renderer contract. Earlier exact-HEAD CI had one stale assertion failure; new exact-HEAD CI is required to confirm the fix.


## Unconfigured country selection replay guard — 2026-12-13

- Extended the replay lifecycle guard to countries that have a map boundary but are not configured collection markets. Selecting one now stops active dated-observation playback before the empty-state country detail is rendered.
- Strengthened the UI contract test to cover both the normal market-load path and the unconfigured-country path. No observations or routes are fabricated.


- Follow-up edge-case hardening: the selection event now fires for every configured-country click, including reselecting the currently active country, so playback cannot keep advancing while the country detail panel is being refreshed. The unconfigured-country branch emits the same event once before updating the selected region.


## Unconfigured-country detail localization — 2026-12-13

- Localized the non-configured country branch in the map's right-side detail panel: summary, latest-signal/history/source metric labels, and empty trend/analysis states now use the active locale and carry `data-i18n` keys for locale changes.
- Preserved the evidence boundary: countries outside configured collection markets still show no fabricated signal counts or sources.
- Added a UI contract test requiring English and Japanese dictionary entries for each rendered label/message.


## NEXUS-PR175-EVIDENCE-UUID-CANONICALIZATION-20261213

- **Status: IMPLEMENTED — exact-head CI pending.** PR #175 branch only; no merge or deployment.
- Parallel review of the relationship curation writer and migration contract found a normalization mismatch: PostgreSQL UUID values are case-insensitive, but the dry-run writer compared raw UUID strings case-sensitively. A candidate containing the same observation UUID in uppercase and lowercase could therefore pass local duplicate validation and fail only at database insertion.
- Fixed `scripts/curate_market_relationship.py` to lowercase UUIDs before duplicate detection and persistence. Added regression coverage in `tests/test_market_relationship_writer.py` for case-variant duplicates and canonical lowercase output.
- Implementation commit: `608f2320ecc8d1f3274a91faa421d2753ff4758a`; regression test commit: `98714675bded05846b9273e6cdb86d1143267b3e`.
- Exact-head GitHub Actions runs: NEXUS validation `49115303249`, UI/runtime `49115303231`, Graphify `49115303240`, isolated Supabase `49115303242`. These were in progress when recorded; do not claim verification until all complete successfully.
- No Supabase request or write was made. No live migration, worker activation, provider publication, production deployment, merge, main-branch write, force-push, or paid upgrade.


## NEXUS-PR175-WORKSPACE-ROLE-CHANGE-OWNER-BOUNDARY-20261214

- **Status: VERIFIED — exact-head GitHub Actions successful.** PR #175 branch only; verified application/test HEAD `330259c270db1a33a8b23f2d916749db53fc9f8d`.
- Tightened `hosted_update_workspace_member_role`: only the workspace owner may change a non-owner member's role; the target membership is read with its role and an existing owner membership is rejected. Ownership transfer remains isolated to the dedicated ownership-transfer RPC.
- Added regression coverage proving admin callers are rejected, owner targets cannot be changed through the ordinary role endpoint, and the API retains the ownership-transfer boundary.
- Reviewed the underlying membership RLS policy in `20261127110000_nexus_account_deletion_safety.sql`: authenticated direct role updates are owner-scoped, exclude the caller's own row, and constrain target roles to admin/editor/viewer. The dedicated SECURITY DEFINER transfer RPC locks the workspace and both memberships, updates workspace owner_id and the two roles atomically. No additional migration change was justified.
- Exact-head checks: NEXUS validation SUCCESS (87 tests, 77 subtests); frontend syntax SUCCESS; UI/runtime SUCCESS (render integration 6/6; browser validation; Windows encrypted backup/isolated restore); Graphify SUCCESS; isolated Supabase migration replay and DB lint SUCCESS (no schema errors).
- Vercel check remains blocked by the Free/Hobby daily build limit. No retry or paid upgrade. No live DB mutation/migration, worker activation, provider request/publication, production deploy, merge, main write, force-push, or history rewrite.


## 2026-12-14 — B/C implementation and exact-head verification

- Verified application/test commit `56f3292f4762c71a806c04b4b6c3969d365c1585` before recording this documentation-only follow-up.
- C: changed the hosted trend snapshot cache key from period-only to `(workspace_id, period)`; expired entries are pruned on access and cached results remain deep-copied. The endpoint's workspace membership check precedes cache access. Added regression coverage for cross-workspace isolation and expiry.
- B: localized the evidence timeline's replay/pause, previous/next, map-focus, speed, accessible labels, status/count, heading, and chronological-order disclaimer for KO/EN/JA. The UI explicitly distinguishes chronological playback from propagation.
- Exact application/test HEAD passed all four GitHub Actions workflows: Python/frontend validation, UI/runtime and browser/responsive checks plus MP4 render integration and Windows encrypted backup/restore, Graphify, and isolated Supabase migration/RLS/ACL/lint.
- YouTube resumable-upload authority validation was reviewed in this batch; no new YouTube code was changed. No live provider request, live DB mutation, worker activation, public publishing, production deploy, merge, or paid upgrade.
- This entry is documentation-only; do not attribute its commit as a new application/test change.

## NEXUS-NAVER-BOUNDED-DATE-WINDOW-20261214

- **Status: IMPLEMENTED_UNVERIFIED.** PR #175 continuation branch only.
- **Finding:** the authenticated NAVER DataLab adapter accepted future end dates and arbitrarily long historical windows. Such requests could consume the workspace's durable monthly request budget before the provider response was rejected by the response-point cap.
- **Change:** reject future end dates and windows longer than 366 calendar days (date difference at most 365 days) before budget reservation or network access. Added regression coverage for both invalid cases, asserting that neither the budget guard nor HTTP client is called.
- **Commits:** implementation `7b678064a96faa9006425663c9cead2acf84a349`; regression tests `94125fb11514229a85a9953bf2db61791c7ddd65`.
- **Validation:** focused/exact-head CI not yet observed at ledger update time. Do not mark VERIFIED until the required exact-head workflows finish successfully.
- **Safety:** no NAVER request, credential/configuration change, Supabase write, worker activation, deployment, merge, or publishing.

## NEXUS-PR175-LOCAL-CALENDAR-NAVER-WINDOW-20261214

- **Status: IMPLEMENTED_UNVERIFIED.** PR #175 continuation branch only.
- **Finding:** the Global Intelligence NAVER DataLab button derived its 30-day request window with UTC ISO date strings. Around local midnight boundaries, this could shift the requested start/end calendar dates relative to the user's browser locale.
- **Change:** build the end date and 29-day-earlier start date from local calendar components; this avoids UTC date rollover and elapsed-millisecond/DST boundary drift.
- **Regression coverage:** added a UI contract test requiring local year/month/day construction and rejecting the previous toISOString() date path.
- **Commits:** implementation 92f59096f944206856ea0edf4cd28f516ebbff26; test 9eb8d209b59e25cc2fa25f0edfcf5f83f91fbce3.
- **Validation:** exact-HEAD workflow lookup has not yet returned runs for the test commit. Keep status UNVERIFIED until exact-HEAD CI passes.
- **Safety:** no NAVER request, credential/configuration change, Supabase write/migration, worker activation, deployment, merge, or publishing.

## NEXUS-PR175-NAVER-LOCAL-DATE-UTC-ROLLOVER-20261214

- **Status: IMPLEMENTED_UNVERIFIED.** PR #175 continuation branch only.
- **Finding:** after the browser date range was corrected to use local calendar days, the server's strict UTC `end <= today` check could reject a legitimate local date one day ahead of UTC (for example, shortly after midnight in UTC+14). This would make the local-calendar fix fail at the API boundary.
- **Change:** permit at most one calendar-day UTC rollover while retaining rejection of dates two or more days ahead and historical windows longer than 366 calendar days. Validation still occurs before durable budget reservation and before provider network access.
- **Regression coverage:** fixed-clock test verifies the +1-day rollover is accepted and +2 days is rejected before budget reservation/network access.
- **Commits:** implementation 866e627aff4eaead55f4c29d7fab9363a408005c; tests 3c3a06d7fc486fe2878ca22b9b2693daa5dccace.
- **Validation:** exact-HEAD CI has not been observed; keep status UNVERIFIED until the required workflows pass.
- **Safety:** no NAVER request, credential/configuration change, Supabase write/migration, worker activation, deployment, merge, or publishing.


## NEXUS-PR175-STUDIO-MEDIA-QUOTA-BOUNDARY-TESTS-20261214

- Status: TEST COVERAGE ADDED — exact-head CI pending. PR #175 branch only.
- Audited the hosted Studio upload path and its registration migration. The API's early checks are a user-facing fast rejection; the SQL register_hosted_studio_asset RPC locks the job row and is the authoritative serialized 32-asset / 250 MiB quota boundary. Concurrent uploads cannot bypass the database cap.
- Added two API regression tests: an already-full job rejects before multipart parsing/storage initialization, and an upload that would cross the aggregate 250 MiB limit rejects before storage upload and closes the incoming file.
- Test commit: 6584054f3999d2c423620475fa1bc20193f5dbd4.
- Exact-head CI has not yet been verified. No local test execution is claimed.
- No live Supabase request/write/migration, worker activation, provider request/publication, deployment, merge, main-branch write, force-push/history rewrite, or paid upgrade.


## NEXUS-PR175-STUDIO-INITIAL-PROJECT-PERSISTENCE-FAILURE-20261214

- Status: FIX AND REGRESSION CONTRACT ADDED — exact-head CI pending.
- Found a Studio first-load defect: when a job had no saved project, the editor created an in-memory starter project and awaited its initial PUT, but ignored a failed save result. The UI then proceeded as though the project was loaded, allowing edits that could be lost on refresh.
- The loader now stops on an unsuccessful initial save and leaves a clear Korean error status; stale project-switch responses still return without mutating the new view.
- Added a UI contract regression test for the failed-initial-persistence branch.
- Code commit: ff270a45f61427b275e2ba8895aba598940af0d7. Test commit: 7ae0d782e6a75def691ff8812aa0c8c295539627.
- Tests have not been executed locally. Exact-head CI pending; do not infer a pass from static source inspection.
- No live DB operation, deployment, merge, provider publication, worker activation, main write, force-push/history rewrite, or paid upgrade.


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
- **Finding:** the dry-run/manual relationship curator validated HTTPS, credentials, whitespace, and backslashes, but did not enforce the same URL size/control-character policy as the authenticated map API. Its privileged Supabase destination validator also accepted control characters and had no input length bound.
- **Change:** curator evidence URLs now cap at 2,048 characters and reject C0 controls/DEL; the privileged Supabase origin input caps at 512 characters and rejects C0 controls/DEL before URL parsing. Existing HTTPS/host/credential/path restrictions remain.
- **Regression coverage:** added literal NUL and DEL evidence URL cases, oversized evidence URL, NUL in the Supabase origin, and oversized origin.
- **Commits:** curator `539917fe42a6ba73ff762dc1b5375f7e31d16188`; tests `cf9ea0c807c009a49efae0b4260c6b2d26a71458`, `db4c4fabd8fef94993893289701b1ad58b0f91d4`.
- **Validation:** no local test run claimed; exact-HEAD GitHub Actions pending.
- **Safety:** no curator --apply invocation, no live database mutation, no provider publication, worker activation, deployment, merge, main write, force-push, history rewrite, or paid upgrade.

## NEXUS-PR175-EVIDENCE-REPLAY-AND-NAVER-REDIRECT-GUARD-20261214

- **Status: IMPLEMENTED; exact-HEAD CI pending.**
- **Evidence replay UI:** changing the selected trend stops the previous evidence replay timer. The teardown resets the timer handle and play control state. Regression coverage checks timer cleanup and accessible button reset; an assertion-order issue in the first test revision was corrected.
- **NAVER DataLab transport:** API requests now set `allow_redirects=False` because the API key is sent in custom request headers. Any 3xx response is rejected before a redirect can forward credentials to another host.
- **Regression coverage:** a mocked 302 response with an external Location header must be rejected; the test asserts redirects are disabled and no follow-up request is issued.
- **Commits:** replay fix `98cfab4703e24f54fd25d78dccd36dee5d3304c9`; replay test `e64062fee1b8e50314c317506a72174965077f90`, `701da920c4bf0a3a150ce836def2b817f287c59f`, assertion correction `abbe56f5b93c8950d55c780c47c865ab63c0b4b6`; NAVER fix `f1c9302d29a68bad4f84c68f9b058fefee2c9d06`; NAVER test `cc5263b201df81eac297b5a8cb659f93567a561b`.
- **Validation:** prior replay test commit `e64062...` passed exact-HEAD CI; subsequent replay assertion correction was pushed. NAVER test commit CI run `49207209990` is in progress; Windows encrypted backup/restore passed, Python/browser validation and production MP4 render integration remain in progress. No local test execution claimed.
- **Safety:** no live NAVER API request, Supabase write, collector activation, provider publication, deployment, merge, main write, force-push, history rewrite, or paid upgrade.


## NEXUS-PR175-SELECTED-MARKET-RELATIONSHIP-FILTER-20261214

- **Status: IMPLEMENTED; exact-HEAD CI pending.**
- **Finding:** the intelligence endpoint filtered trend observations by selected market but returned every globally stored market relationship. Selecting a country could therefore leave unrelated map routes visible in its detail context.
- **Change:** when a market is selected, relationship output is limited to relationships incident to that market (either endpoint). The filter is applied in PostgREST before the newest-100 row cap, preventing unrelated recent markets from hiding older relationships relevant to the selected country. Global view remains unchanged.
- **Regression coverage:** endpoint test includes one relationship touching the selected market and one unrelated relationship, and asserts the server-side `or` filter is applied before the cap.
- **Commits:** initial API/test `c9276446f05e186a507659efa13c05ef96189e92`, `6873278d3b0c8395c95fb372500084e34bb7f391`; server-side cap-safe filter API/test `bd3e8d93f746428f586fd1afe78ce940faa160d5`, `ec9efca22ffcfb4c6ca5111c70a56fd4a0697833`.
- **Validation:** preceding NAVER redirect + evidence replay exact-head CI run `49207209990` passed all three jobs, including MP4 render integration. Latest cap-safe filter exact-head CI run `49207692409` is in progress; no local test execution claimed.
- **Safety:** read-only API filter and regression test only. No database mutation, live provider request, worker activation, publishing, deployment, merge, main write, force-push, history rewrite, or paid upgrade.


## NEXUS-OBSERVATION-TIMESTAMP-BASIS-20261214

- **Status: IMPLEMENTED; exact-HEAD CI passed.**
- **Finding:** hosted trend persistence used the collector's `completed_at` value as the observation row's `observed_at`, while the read model inferred that any non-null observation timestamp was `source_observed_at`. This incorrectly presented NEXUS scan time as provider-observed chronology and could mislabel market lead/lag.
- **Change:** collector rows now explicitly write `timestamp_basis=signal_record_created_at`. The read model trusts only an explicit `source_observed_at` marker; absent/legacy basis is conservatively classified as NEXUS record time. Cross-market timing retains the matching-basis guard.
- **Migration:** `20261214190000_nexus_observation_timestamp_basis.sql` adds a constrained basis column and backfills existing rows to `signal_record_created_at`.
- **Regression coverage:** writer asserts the record-time basis; reader proves legacy rows cannot be labeled source-observed; source-observation fixtures must explicitly declare that basis; migration contract test added.
- **Commits:** worker `0fab7ece6c03cd5bf23a53c1939da93313730681`; reader `003e9468bf6880924dc3b15c3d8286ccd9aeb541`; tests `c588035a954291d9ad5f56d15d4218c4d6ad7d0a`, `899f22d486c8f126777881d55734a9c11c5c2b37`, `d5bba6aec0b8dc97e81d58bd5c4d2d9390f9c37d`, `c92cad8fa09602fa53cf5c88ee0014ddd6e7c36c`, `0fc70a28eba51a7d20e0676a91983c6a6af69fc6`; migration `b084570b6fd030204d86d7e2131e68e4f2adb002`.
- **Validation:** exact application/test HEAD `0fc70a28eba51a7d20e0676a91983c6a6af69fc6`, GitHub Actions run `49210680325`: validate SUCCESS, render-integration SUCCESS, Windows encrypted backup/isolated restore SUCCESS.
- **Safety:** no live migration, DB mutation, collector activation, provider request, publication, deployment, merge, main write, force-push, history rewrite, or paid upgrade.


## NEXUS-TIMESERIES-TIMESTAMP-BASIS-GUARD-20261214

- **Status: IMPLEMENTED; exact-head CI in progress.**
- **Finding:** daily market time-series aggregated `source_observed_at` and `signal_record_created_at` observations into the same date/market bucket and calculated day-over-day change across those clocks. The newly explicit timestamp basis therefore needed to apply to trend velocity as well as cross-market lead/lag.
- **Change:** each market/day bucket tracks its timestamp bases. Raw observation counts remain visible, but day-over-day percentage and previous-day count are only emitted when adjacent days each have one identical recognized basis. Mixed same-day clocks and differing adjacent-day clocks receive explicit unavailable statuses. API rows expose the basis and the map replay displays it in Korean/English/Japanese.
- **Regression coverage:** existing velocity fixture now uses one consistent source-observation basis; added different-day and same-day mixed-clock tests; added localized UI contract coverage.
- **Commits:** store `54f7be75c6454085a19d4185965e727fee857108`; backend tests `2bd2ffa7c72dbeb72b46d1d7cecff5f2b640fb25`; i18n `90c2229ecc52bf243053ab292f38852119b41054`; UI `0f4ecb63fad90c736fa2fb315b9cb2d831deeb2c`.
- **Validation:** exact app/test head CI run `49211516635` is in progress; no local execution is claimed.
- **Safety:** no live migration, database write, collector activation, provider request, publishing, deployment, merge, main write, force-push, history rewrite, or paid upgrade.


## NEXUS-GROWTH-METRIC-TIMESTAMP-BASIS-GUARD-20261214

- **Status: IMPLEMENTED; exact-head CI pending.**
- **Finding:** per-signal growth compared the current hosted scan (NEXUS record-time clock) with the latest historical score regardless of whether that history row carried a provider-observation clock. This could produce a growth percentage from incomparable temporal samples.
- **Change:** growth calculations now select prior history only when its timestamp basis is `signal_record_created_at`, matching the current hosted scan's clock. History entries expose their basis explicitly. Provider-observed history remains visible but is not used to calculate growth against NEXUS scan time.
- **Regression coverage:** mixed source-observed history produces no growth percentage; matching NEXUS record-time history retains expected growth calculation. Existing exact-source URL history tests were updated to assert basis disclosure.
- **Commits:** store `508744c3a0265eb881b3ff9b5c76cddb2375910a`; tests `bbad8beb365a9b3df1e045b697a432e8336a1346`.
- **Validation:** latest exact-head CI pending; no local test result claimed.
- **Safety:** no live database mutation/migration, collector activation, provider request, publishing, deployment, merge, main write, force-push, history rewrite, or paid upgrade.


## NEXUS-GROWTH-LATEST-COMPARABLE-SAMPLE-20261214

- **Status: IMPLEMENTED; exact-head CI pending.**
- **Finding:** history is fetched from PostgREST in descending timestamp order. The new timestamp-basis filter retained that order, then reversed it while selecting the previous score; this could select the oldest comparable sample rather than the latest one and inflate/understate growth.
- **Change:** matching `signal_record_created_at` history is now sorted chronologically before selecting the latest prior sample. Provider-observed rows remain excluded from comparisons against NEXUS scan time.
- **Regression coverage:** fixture mirrors production descending query order, includes a newer source-observed row and two NEXUS record-time rows, and asserts growth uses the latest comparable score (20%, not 50%).
- **Commits:** store `32c5d2d9974625de440e5e5d26817bc14ad26843`; test `e8d9065a1467f2f5e66fc601d77c87f9177b7483`.
- **Validation:** exact-head CI pending; no local test result claimed.
- **Safety:** no live DB migration/write, collector activation, provider request/publication, deployment, merge, main write, force-push, history rewrite, or paid upgrade.


## 2026-12-14 — Exact-head CI verification: growth history ordering

- Verified PR #175 head `f3dd041c19f467330ee87c338ca015b04f63d4b3` with workflow run `49212585489`.
- All three required jobs completed SUCCESS: `validate`, `render-integration`, and `Windows encrypted backup and isolated restore`.
- The growth-history ordering regression is now CI-verified at the exact current PR head. This validates the automated checks only; it does not authorize live database changes, collector activation, provider requests/publication, deployment, or merge.
- PR #175 remains OPEN / DRAFT / UNMERGED. No main write, force-push, history rewrite, or paid upgrade.

## HOSTED-PRODUCTION-APPROVAL-REGRESSION-DISCOVERY-20261214

- **Status: IMPLEMENTED — CI verification pending.**
- Restored three production-approval regression tests to the unittest class in `tests/test_hosted_approval_api.py`; they had been placed after the `unittest.main()` guard and therefore were not discovered by normal test discovery.
- Coverage restored for required-mode access without service-role-only settings, fail-closed delegated review when the member-scoped context RPC is unavailable, and delegated review using the minimal member-scoped context RPC.
- Code commit: `0102c36c7f20ceb9287169867ebb1bed2d38563b`. No database, provider, or deployment action was performed.


## NEXUS-CROSS-MARKET-UNIFORM-CLOCK-GUARD-20261214

- **Status: IMPLEMENTED — exact-head CI not yet available.** PR #175, branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- Hardened cross-market observation-gap reporting: the global first-observation comparison is now withheld unless every included market uses the same recognized timestamp basis. Previously, the comparison checked only the two earliest markets and could overlook a third market whose timestamp came from an incomparable clock.
- Added focused regression coverage for mixed clocks, unknown/malformed clock metadata, and the valid all-markets-same-clock case.
- Code/test commit: `b2167c1177d6fbbd46315e574df522ca9d77031f`. GitHub Actions returned no workflow runs for this content-API commit at the time of recording; exact-head CI remains **NOT VERIFIED**. No local test execution is claimed.
- No live database read/write beyond existing CI mocks, migration, worker activation, provider request/publication, deployment, merge, main write, force-push/history rewrite, or paid upgrade.


## HOSTED-ATOMIC-REVIEW-RESPONSE-CONFIRMATION-20261214

- **Status: IMPLEMENTED — exact-head CI pending.**
- Hardened both hosted final-review endpoints (`approve` and `reject`): an RPC response must now contain a job object before the API returns success. Previously, a dictionary-shaped RPC response with a missing/null job could be returned as HTTP 200 despite the state transition not being confirmed.
- Added regression tests for null and omitted job results; both expect HTTP 502 and fail closed.
- Code/test commit: `c26ed77464dab54e3db38e396c60741e23917095`. No local execution is claimed; GitHub Actions for this exact content-API commit had not appeared at documentation time.
- No live database mutation, worker activation, provider action, deployment, merge, main write, or force-push.


## YOUTUBE-ONLY-ACCOUNT-CONNECTION-UI-20261214

- **Status: IMPLEMENTED; browser-mock verification SUCCESS.** PR #175, branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- Account Settings now exposes only the YouTube connect action while TikTok provider approval remains outstanding. The final provider-catalogue visibility pass also suppresses TikTok even when its OAuth adapter/configuration reports connectable; this prevents an earlier UI visibility assignment from re-enabling the button.
- Extended `integration_tests/workspace_market_studio_smoke.mjs` to mock a connectable YouTube/TikTok catalogue, assert TikTok stays hidden, click YouTube connect, verify the authenticated `POST /youtube/connect` request, and follow the allow-listed Google OAuth authorization URL.
- Application commit: `d03692a83192de9ff1d5b32337a2212244a6aac0`; browser regression commit / current exact head: `4984f437b9fa3b4ad2e13962911dae8297bcf3b8`.
- Exact-head GitHub Actions run `49335553794`: `change-scope` SUCCESS and `validate` SUCCESS, including real Playwright static-preview browser interactions and screenshot upload. Render integration and Windows backup/restore were skipped by change-scope; unrelated regression suites were not run. The test uses mocked OAuth; real Google consent and signed-in account acceptance remain external E2E gates.
- PR #175 remains OPEN / DRAFT / UNMERGED. No live Supabase change, worker activation, real provider request/publication, Vercel deployment, merge, main write, force-push, history rewrite, or paid upgrade.


## GLOBAL-MAP-FRESH-SIGNAL-ONLY-20261215

- **Status: IMPLEMENTED; exact-head validation SUCCESS.** PR #175, branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- The global word cloud, selected-market momentum/category/source summaries, word-selection evidence drilldown, and NAVER DataLab query eligibility now exclude rows explicitly marked stale. Historical/stale rows remain visible in the underlying trend evidence list with their stale disclosure.
- Map point counts and the selected-market “latest signals” metric now use `fresh_signal_count`, never the all-history `signal_count` fallback.
- Added focused UI contract coverage and updated the existing dashboard/market tests to assert fresh-only behavior.
- Exact PR head: `417caf6f63a407ba427c69aa54aae605a07f49b6`; GitHub Actions run `49339506579`: `change-scope` SUCCESS and `validate` SUCCESS (regression suite: 1,367 tests; exact-head run passed). Render integration and Windows backup/restore were skipped by change-scope because this was a frontend-only change.
- Previous exact-head run `49339154752` failed only because five pre-existing source-contract assertions still expected stale-inclusive counts; those assertions were updated to match the new fresh-only behavior. No product behavior test failure remained in the successful exact-head run.
- No live database mutation, worker activation, provider request/publication, Vercel deployment, merge, main write, force-push, history rewrite, or paid upgrade. PR #175 remains OPEN / DRAFT / UNMERGED.


## GLOBAL-MAP-FRESH-SIGNAL-STATUS-ALIGNMENT-20261215

- Follow-up to `GLOBAL-MAP-FRESH-SIGNAL-ONLY-20261215`: tightened the frontend freshness predicate to require both `stale !== true` and `source_status === success`, matching the backend's `fresh_signal_count` definition. Rows with unknown/failed source health are no longer eligible for current momentum, word-cloud, or NAVER comparison metrics.
- Expanded `docs/global-intelligence-api.md` with the market-coverage contract: total vs fresh vs stale row counts, source-health counts, coverage states, and the requirement to use fresh counts for current map metrics.
- Exact-head commit before this ledger entry: `16add54ec0d64e19497e5c48837946dae3b4c19a`; workflow run `49339939989`: `change-scope` and `validate` SUCCESS. This run covered the latest freshness predicate, updated contract tests, and API documentation.
- PR #175 remains OPEN / DRAFT / UNMERGED. No live DB writes, collector activation, provider request/publication, Vercel deployment, merge, main write, force-push, history rewrite, or paid upgrade.


## NAVER-RESPONSE-GROUP-BOUND-20261215

- **Status: IMPLEMENTED; exact-head validation SUCCESS.** PR #175 branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- Re-applied the NAVER Search Trend response-shape guard on this PR branch: provider `results` may not contain more groups than the request supplied (bounded by both `NAVER_MAX_RESPONSE_RESULTS` and `len(keyword_groups)`). This prevents an otherwise valid but unexpected extra provider group from being silently accepted and shown as an unrelated comparison series.
- Added a regression test using one requested group and a two-group provider response; it must fail closed with a sanitized invalid-results error.
- Exact head: `ee6848b84b3a0da6ed07c2b9371cf3953f13d681`; GitHub Actions run `49341422623`: `change-scope` SUCCESS and `validate` SUCCESS. Render integration and Windows backup/restore were skipped by change-scope because the change is limited to the NAVER adapter and its tests.
- The prior exact-head run for `729bd688397626320f2ef78f7696e6da0549ed91` also passed `change-scope` and `validate` (run `49340085455`).
- PR #175 remains OPEN / DRAFT / UNMERGED. No real NAVER provider request, budget reservation, live DB write, worker activation, Vercel deployment, merge, main write, force-push, history rewrite, or paid upgrade.


## MARKET-SCOPED-COLLECTOR-SOURCE-HEALTH-20261215

- Fixed a cross-market data integrity defect in hosted trend persistence: stale-signal cleanup previously filtered by period and source display name only, so a successful same-named feed in one market could delete records belonging to another market. Cleanup now additionally requires the exact region.
- Source health is now attributed by the explicit `(region, source_name)` pair from the local scan summary. A success for one region cannot authorize observation history writes or stale cleanup for another region with the same display name. Legacy/malformed summaries without region metadata fail closed.
- Added regression coverage for shared source names across KR/US, region-filtered PostgREST cleanup, unsupported region input, and region-matched observation persistence. Updated worker capacity and URL-sanitization fixtures to include explicit market health.
- Exact test run `49342453606` — `validate` SUCCESS; full regression suite: 1,369 tests, no failures (16 skipped). The earlier run `49342181851` exposed three fixtures that lacked explicit region metadata; fixtures were corrected to the real source-health contract and the exact-head run passed.
- PR #175 remains OPEN / DRAFT / UNMERGED. No live database write, worker activation, provider request/publication, Vercel deployment, merge, main write, force-push, history rewrite, or paid upgrade.


## GLOBAL-INTELLIGENCE-SMOKE-FRESH-SOURCE-FIX-20261215

- **Status: IMPLEMENTED_UNVERIFIED.** Repaired the current exact-head browser smoke failure after the dashboard's fresh-signal-only contract became stricter: the deterministic KR success fixture now explicitly declares `source_status: "success"` and `stale: false`. The UI correctly excludes unknown/failed source-health rows; the fixture had incorrectly relied on the former permissive behavior.
- Failure evidence: PR #175 exact-head UI/runtime run [49351339828](https://github.com/justinhblee-prog/nexus_ai/actions/runs/49351339828), job log showed `hosted_global_intelligence_smoke.mjs:146` failing because the word cloud had no eligible fresh trend. The same run's preceding three browser flows passed.
- Changed path: `integration_tests/hosted_global_intelligence_smoke.mjs`. No production code, provider configuration, live data, or approval gate changed.
- Next: verify this fixture repair with the browser smoke and exact-head CI; keep the run's unrelated Cloudflare build failure separate from the Vercel target.
- PR #175 remains OPEN / DRAFT / UNMERGED. No merge, main write, deployment, live DB mutation, worker activation, provider request/publication, paid upgrade, force-push, or history rewrite.


## GLOBAL-MAP-FRESH-SOURCE-EXCLUSION-BROWSER-REGRESSION-20261215

- **Status: IMPLEMENTED_UNVERIFIED — exact-head browser CI pending.** PR #175, branch `fix/nexus-discussed-map-first-dashboard-20261211`.
- Extended `integration_tests/hosted_global_intelligence_smoke.mjs` with uniquely identifiable unknown-health, failed-health, and stale-success trend rows. The browser smoke asserts that none of those rows can leak into the live map word cloud; the valid KR success row remains eligible.
- This directly exercises the frontend's current predicate (`stale !== true` and `source_status === "success"`) against adversarial fixture data, rather than relying only on source-text contract assertions.
- Application/test commit: `914486fcf2f04a633ffef0bc8c18856c16a93d31`. Exact-head UI/runtime workflow run: [49422420370](https://github.com/justinhblee-prog/nexus_ai/actions/runs/49422420370), observed queued/in progress; browser interaction step not yet observed complete. JavaScript syntax check passed; Playwright installation was in progress at last observation.
- No production code, provider configuration, live data, migration, worker activation, approval gate, deployment, or publishing behavior changed.
- PR #175 remains OPEN / DRAFT / UNMERGED. No merge, main write, force-push, history rewrite, paid upgrade, or Production deployment.

## NEXUS-STUDIO-ASSET-CLEANUP-MIGRATION-CONTRACT-REGRESSION-20261215

- **Status: SUPERSEDED by the retry-order regression below; retain as implementation history.**
- Extended `tests/test_studio_project_migration_contract.py` to validate the private Studio asset cleanup migration contract: job-row serialization and second idempotency lookup, project-reference rejection before metadata detachment, workspace/job storage-key scoping, durable unique cleanup journal, retry/completed-state semantics, and editor-vs-service-role RPC grants.
- Code/test commit: `6449fce6c34336ef7c35a8902c60fff26f042c25`.
- GitHub Actions run lookup for this exact SHA returned no workflow run; Vercel commit status is pending and is not treated as a test result. No local execution is claimed.
- This is contract regression coverage only; no live Supabase migration, data mutation, Storage operation, worker activation, provider request, or deployment.

## NEXUS-STUDIO-ASSET-CLEANUP-RETRY-ORDER-REGRESSION-20261215

- **Status: VERIFIED — Python regression CI SUCCESS at code/test head `19e06fa05b64060d20e6864b64a02ad1466b91b0`.**
- Extended the migration contract regression to assert that a previously journaled cleanup retry is looked up before the job edit-stage guard, and that concurrent first-time deletes serialize on the job row, recheck the journal, then check project references before detaching the asset.
- Exact-head NEXUS UI/runtime workflow `49423122749`: change-scope SUCCESS; dependency setup SUCCESS; application compile SUCCESS; regression tests SUCCESS; safe 30-output benchmark dry run SUCCESS. Render integration and Windows backup/restore were SKIPPED because this commit only changes the Python migration-contract test and ledger.
- The current PR tip `30ced59a9418e9c8b4e5e72f30a5edebe00940b3` is documentation-only after the tested code head; no application/test source changed after `19e06fa05b64060d20e6864b64a02ad1466b91b0`.
- No live Supabase migration, data/storage mutation, worker activation, provider request, deployment, or merge.
- No live Supabase migration, data/storage mutation, worker activation, provider request, deployment, or merge.


## GLOBAL-MAP-RELATIONSHIP-SMOKE-DIAGNOSTICS-20261215

- **Status: IMPLEMENTED_UNVERIFIED.** Exact-head browser run `49422420370` completed with `validate` FAILURE at `integration_tests/hosted_global_intelligence_smoke.mjs:196`: expected two evidence-backed routes after selecting a market word, but the route count differed. Earlier UI, OAuth-return, and Studio workspace browser flows in the same job passed; the fresh/failed/stale word-cloud exclusion assertions also passed before the route assertion.
- The failure is isolated to the map relationship-selection assertion, not Playwright installation. The assertion now includes selected word, actual route count, and propagation panel text to expose why the selected trend does not resolve the two fixture relationships.
- Diagnostic test commit: `ab87aaea6e79f6f07fb213c61236a86d80a30039`. Awaiting exact-head browser rerun; do not mark map relationship browser acceptance VERIFIED until the diagnostic run and route assertions pass.
- No production behavior, live provider/data, Supabase, worker activation, deployment, or publishing changed. PR #175 remains OPEN / DRAFT / UNMERGED.


## GLOBAL-MAP-WORD-CLOUD-FRESHNESS-ROOT-CAUSE-20261215

- **Status: IMPLEMENTED_UNVERIFIED — exact-head browser CI pending.** Follow-up run `49425417494` confirmed that the earlier route-count failure was caused by the lower market keyword cloud selecting a generic `current` token from a non-fresh row; that selection had no matching fresh trend, so the evidence panel correctly rendered no routes. This was not a relationship-evidence renderer defect.
- Production fix: `frontend/global-intelligence.js` now builds the lower market word cloud from `freshTrends` / `selectedMarketFreshTrends`, matching the freshness gate already used by the primary global map. Previously it used raw `trends` / `selectedMarketTrends`, allowing unknown, failed, and stale rows into the secondary word cloud.
- Regression extension: `integration_tests/hosted_global_intelligence_smoke.mjs` now checks that the unknown/failed/stale adversarial tokens are absent from BOTH the primary map word cloud and the lower market word cloud. The existing selected-word route assertions remain in place to prove that a selected fresh keyword resolves the two explicitly evidenced relationships.
- Production fix commit: `97939207ea0b0829f37280d98e019080cdb02016`; browser regression commit: `b62e83731b3e920731bf539d9146c7445c91dce6`. Latest exact-head run lookup returned no workflow run at the time of this ledger update; do not mark verified until the new browser CI is observed.
- The diagnostic run `49425417494` completed with failure only in `hosted_global_intelligence_smoke.mjs:196`; UI, OAuth return, Studio workspace and responsive flows earlier in that same job passed. Root-cause log showed selected word `current`, route count 0, and the empty evidence panel.
- No live provider, Supabase, worker, publishing, deployment, merge, or paid-plan operation occurred. PR #175 remains OPEN / DRAFT / UNMERGED.


## GLOBAL-MAP-WORD-CLOUD-FRESHNESS-AND-EVIDENCE-REGRESSION-20261215

- **Status: VERIFIED — exact-head browser validation SUCCESS at `980b87dde7206841c73733cd1c6ed5806328c85e`.**
- Root cause was the secondary market keyword cloud reading unfiltered trend rows. It now derives words only from fresh, successful signals, matching the primary map's eligibility gate.
- Browser regression covers unknown-health, failed-health, and stale-success rows in both word clouds; also verifies a valid fresh market token remains visible and that selecting it resolves the evidence-backed propagation relationships.
- The browser smoke exposed and corrected two test-fixture issues: a token normalized to a generic word rather than the intended trend, and filter-reset expectations that had not accounted for the additional adversarial fixture rows.
- Exact-head GitHub Actions run `49427141232`: `change-scope` SUCCESS; `validate` SUCCESS (real browser interaction smoke included); render integration and Windows backup/restore SKIPPED by change-scope. No live provider, database, worker, publishing, deployment, merge, or paid upgrade.
- PR #175 remains OPEN / DRAFT / UNMERGED. The later timeline-renderer locale fix is a separate track and does not invalidate this map-specific verification.


## STUDIO-TIMELINE-REGIONAL-LOCALE-FONT-SELECTION-20261215

- **Status: VERIFIED — exact-head validation and render integration SUCCESS at `ce2e183c819ab92a0d6c1cab6792434efe9db2d1`.**
- Fixed subtitle font selection to normalize both hyphenated and underscore locale tags before choosing language-specific font families. For example, `ja_JP` now selects the Japanese/CJK font search path rather than falling through to the Korean/default path.
- Added regression coverage that exercises `_font("ja_JP", 24)` and verifies the Japanese/CJK font candidate path is used.
- Exact-head GitHub Actions run `49427481729`: `change-scope` SUCCESS, Python regression `validate` SUCCESS, and `render-integration` SUCCESS. Windows backup/restore was skipped by change-scope; it was unrelated and not rerun.
- A transient malformed test context-manager was caught by CI, corrected in `ce2e183`, and the corrected exact-head run passed. No local GPU/TTS sample, live media provider, publishing, database write, deployment, merge, or paid service was used.
- PR #175 remains OPEN / DRAFT / UNMERGED.


## TREND-APPROVAL-DELEGATION-AUTHORITY-AND-SELF-APPROVAL-20261215

- **Status: VERIFIED — exact-head regression validation SUCCESS at `deeb27dffd0e1dfddff57f3e596c0e4c7603a97f`.**
- Delegated trend-review eligibility now revalidates that each delegator is still an active workspace owner/admin; a delegation record alone no longer grants review authority after the delegator loses that role.
- Trend approval queue controls now respect the workspace `prevent_self_approval` policy and expose review controls only for pending requests. The default remains self-approval prevention when the policy row/field is absent.
- Added regression coverage for revoked delegator authority, valid country/category-scoped delegation, and self-approval prevention. Updated the approval-policy source contract to assert the new guards.
- Exact-head GitHub Actions run `49428108962`: `change-scope` SUCCESS; application compile SUCCESS; regression tests SUCCESS; safe 30-output benchmark dry run SUCCESS. No live Supabase changes or worker activation.
- PR #175 remains OPEN / DRAFT / UNMERGED; no merge, main write, deployment, paid upgrade, or publishing.

## HOSTED-TREND-WORKER-EMPTY-SUCCESSFUL-SOURCE-CLEANUP-20261215

- **Status: VERIFIED — exact-head Python regression validation SUCCESS at `8396c758b6831f35b22df553c683f5fa82869a28`.**
- Fixed stale-signal cleanup to run for every source/market explicitly reported successful by the completed scan, even when that source legitimately returns zero current rows. Previously the cleanup set was derived from the current payload, so an empty successful source could leave older signals visible indefinitely.
- Added regression coverage for a successful KR source with zero recommendation rows; verifies that persistence still invokes scoped stale-signal cleanup using the scan's start timestamp.
- Code commit: `b0a406d293766e9ee97cb64503609206f920456b`; regression commit: `6a4573f41599c0748bacf02cb66d4921d46b091e`.
- Exact-head GitHub Actions run `49430298818`: change-scope SUCCESS; application compile SUCCESS; **1,376 regression tests SUCCESS** (17 skipped); safe 30-output benchmark dry run SUCCESS. Render integration and Windows backup/restore were skipped by change-scope because this batch only changes the collector persistence logic and tests; neither unrelated suite was rerun.
- No collector activation, live Supabase writes, provider collection, migration, publishing, deployment, merge, or paid infrastructure.
- PR #175 remains OPEN / DRAFT / UNMERGED.


## WORKSPACE-FIXED-NEXUS-THEME-AND-FOUR-NAVIGATION-PLACEMENTS-20261215

- **Status: VERIFIED — Python regression validation and real browser validation SUCCESS.**
- Removed the unapproved Spotify/Pinterest/RunwayML/Apple palette selector and retired palette CSS. The workspace now always enforces the approved Editorial Dark Intelligence visual system (`#050811` background, `#0B101D` cards, `#060A14` inset, Pretendard, `#4D8DFF` accent); legacy saved appearance preferences are normalized to the fixed tokens.
- Kept four navigation-only placements while retaining the NEXUS mode names: Intelligence / left sidebar, Creator / top navigation, Global Analytics / compact icon rail, Executive / right sidebar. Switching placements preserves dashboard content hierarchy, component spacing, typography, colors, and card treatment.
- Added Korean, English, and Japanese translations for all four placement labels and descriptions. Dynamic descriptions use an accessible `role=status` / `aria-live=polite` region.
- Added static contract tests and browser assertions for fixed theme tokens, removed appearance controls, desktop four-position geometry, unchanged content grids/component styles, locale-specific labels, and mobile overflow.
- Exact-head Python regression run `49433093139` at `93003b5f3971b999a7c8757ac5d454ef699c0189`: `change-scope` SUCCESS; `validate` SUCCESS.
- Exact-code browser run `49433047262` at `aa07ef` ancestor: browser interactions SUCCESS, including four menu positions, fixed appearance persistence, all eight workspace views, KO/EN/JA layout labels, and mobile no-overflow; desktop/mobile screenshots uploaded as artifact `16829637342`.
- PR #175 remains OPEN / DRAFT / UNMERGED. No merge, main write, production deployment, live DB mutation, worker activation, provider upload, publishing, or paid upgrade.


## GLOBAL-INTELLIGENCE-TIMESTAMP-BASIS-AND-GROWTH-COMPARABILITY-20261215

- **Status: VERIFIED — full Python regression suite SUCCESS at code/test HEAD `93003b5f3971b999a7c8757ac5d454ef699c0189`.**
- Cross-market first-observation gaps are withheld unless every included market has one identical recognized timestamp basis; mixed, unknown, malformed, or incomplete bases produce an explicit unavailable status rather than a partial comparison.
- Per-signal growth uses only comparable NEXUS record-time history, sorts descending provider results chronologically before selecting the latest prior sample, and supports the single prior sample needed for a current-vs-prior comparison. Source-observed history remains visible and labeled but is not mixed into NEXUS record-time growth.
- Source-local history identity, timestamp-basis migration contracts, relationship evidence retention, selected-market filtering, and timestamp-basis UI states are included in the regression suite.
- Exact-head GitHub Actions run `49433093139`: `change-scope` SUCCESS; `validate` SUCCESS; **1,376 tests passed**. Browser run `49433047262` also passed selected-trend evidence and mobile market-layout interactions. These are repository/browser-fixture validations only; no live migration was applied.
- Live Supabase migration history and schema remain unchanged. Seven pending migrations still require source/version reconciliation, a restorable backup, and an approved rollout window. Trend worker remains disabled; no provider calls or publication.


## YOUTUBE-ONLY-WORKSPACE-PUBLISHING-SURFACE-20261215

- **Status: VERIFIED — static contracts, full Python regression, and real browser preview SUCCESS.**
- The current workspace now exposes only YouTube account/platform/channel choices. API-returned TikTok platform rows, connections, channels, publishing targets, and platform variants are filtered from visible UI lists; production channel dropdown and platform target choices are YouTube-only.
- TikTok Creator Inbox and account-connect control remain hidden and are not loaded. UI-originated social connection flow accepts YouTube only. Backend/provider integration code remains dormant and unchanged; no TikTok provider approval or external action was performed.
- Browser fixtures deliberately return both YouTube and TikTok platforms, connections, and channels. The smoke test verifies that only YouTube is visible in settings, Studio, publishing, channel selection, and platform target lists.
- Exact browser run `49434429493`: browser JavaScript validation SUCCESS; real browser interactions SUCCESS; desktop/mobile screenshots uploaded.
- Exact Python regression run `49434610612` at `12ad79a81dee575541f3ce836c061329efdc8ab5`: module compilation SUCCESS; full regression suite SUCCESS; safe 30-output benchmark dry run SUCCESS (`publishing_performed=false`).
- No real account connection, provider OAuth, upload, publication, production deployment, or paid service was invoked. PR #175 remains OPEN / DRAFT / UNMERGED.


## 2026-12-15 — Global map word-cloud freshness guard

- Code/test commit: `24d56b14a2024fd97370400dee71e9fc905861f3`.
- Added a focused static regression guard requiring both the global word cloud and selected-market word cloud to consume freshness-filtered, successful signals. It also rejects direct use of the unfiltered global or selected-market trend arrays.
- Exact-commit GitHub Actions push run `49447063901`: `validate` SUCCESS; **1,385 tests passed** (18 skipped by suite policy). Module compilation and safe 30-output benchmark dry-run also succeeded; publishing was not performed.
- The change-scope job succeeded. Browser/render integration and Windows backup/restore jobs were skipped by path filtering, so this increment does not claim a fresh browser run or a fresh render/backup result. Existing browser smoke already covers selected-country word-cloud refresh, stale-response races, retry behavior, and KO/EN/JA labels, but those checks were not re-executed by this run.
- No live provider request, live Supabase write/migration, worker activation, provider publication, Vercel deployment, merge, main-branch write, force-push, or history rewrite. PR #175 remains OPEN / DRAFT / UNMERGED.


## 2026-12-15 — Studio clip timestamp overflow guard

- Code/test commits: `30e4756fa4188a26f9f8e29f3690a6e0857fc3cd` and `c92f41f619d979994bcb8ed844f11084b6b90cd4`.
- Studio project validation now bounds the timeline start and source span before converting clip duration to floating-point arithmetic. Extremely large attacker-controlled JSON integers are rejected as `clip_exceeds_project_duration` rather than escaping as `OverflowError`.
- Added regression cases for a 1,000-digit source-out timestamp and a 1,000-digit timeline start.
- Exact-head push run `49448759664`: validate SUCCESS; **1,387 tests passed** (18 skipped by suite policy); module compilation, declared Vercel runtime dependency smoke test, and safe 30-output benchmark dry run SUCCESS (`publishing_performed=false`).
- Browser, render integration, and Windows backup/restore jobs were skipped by path filtering; this change does not claim fresh browser or render verification.
- No live DB change, migration, worker activation, provider call/publication, Vercel deployment, merge, main-branch write, force-push, or history rewrite. PR #175 remains OPEN / DRAFT / UNMERGED.

## 2026-12-15 — Studio direct private resumable media upload

- **Status: IMPLEMENTED — automated validation pending.**
- Replaced the hosted Studio browser upload path with a short-lived server-authorized Supabase Storage upload token and direct browser-to-private-Storage TUS transfer. Media bytes no longer pass through the Vercel Function request body, avoiding its default 4.5 MB payload ceiling.
- Added a server-issued upload ticket scoped to workspace membership, editor role, queued job stage, allowed media type, per-file 50 MB ceiling, and current job asset-count/storage quota.
- Added completion verification using trusted Storage object metadata, exact uploaded byte count, MIME type, and a bounded file-signature read before registering the asset through the existing workspace-scoped RPC. Failed verification attempts clean up the exact pending Storage object.
- Browser upload now uses 6 MiB TUS chunks, retry delays, progress reporting, a signed upload token, and the existing project-save/cleanup flow. The same direct-upload helper now handles generated dubbing audio as well as manually selected media; the only remaining multipart upload is local WhisperX traffic to loopback. The service-role key remains server-only.
- Regression tests added for editor authorization, job quota, successful MP4 verification/registration, and rejection/cleanup of mismatched media signatures.
- Code commits: a0f2f93428f22d43d2387154b215328b61af9382, c5e8c556e4aaa3fc88b4a17bfc648752bc118837, e20da9c93c2451741220bf317bd59adc088b7812, 16c8c7d83762511b3a597cd61346404dc7dff569, e67e9c67b47fdb5f270cae29d98e075c428cacdf, 33f50ad4bc207efbbf30f4a83da9ed993ba6c61e, c468884dfbdbe502a38fbdeb64e5bddbc21556bf, e2fb89ddbf9f0609efe7a53321b5372c8cf29267, f10a187f03869a4d96d9f173677365d7cc766cd1, 326d57eb9a6ab471527fe6c609781605c56bdf39, dd9e990fcb996785a3c80e6bbda61c1a9bd6ffa9, 88caead466d9f40a6bdfa46e38a8df74421eb9e7, and 17ee9a588efba1d857238bbcc9a2d8d1ee3eced8.
- Exact-head GitHub Actions workflow-run lookup returned no run. Combined commit status currently shows only a Vercel check failure with build-rate-limit; no Python test or browser result is claimed for this increment.
- No Vercel deployment, live Supabase migration/write, merge, main-branch write, worker activation, provider upload/publication, or paid upgrade. PR #175 remains OPEN / DRAFT / UNMERGED.

- Follow-up: extracted a shared `uploadStudioAssetDirect` helper and routed generated dubbing audio through the same signed TUS path; only local WhisperX ASR continues to use multipart form data, and it posts to loopback rather than Vercel. Added a static UI contract guarding the TUS route, 6 MiB chunking, signed header, retry policy, and dubbing integration.
- Follow-up commits: 17ee9a588efba1d857238bbcc9a2d8d1ee3eced8, be126839ababb854e1685da7741e429f5fbeb651, and a2741029289b9c1a0db149aa23718112ccb3f8ef.


## 2026-12-15 — Studio TUS upload verification cleanup

- Follow-up code commit: `297442a8881df3019fdc725d84ada454a9b80163`; regression test commit: `de2628af95881aab7e923ba2977b584fa8d06a52`.
- If trusted Storage metadata lookup or bounded object-signature verification fails after a TUS transfer, the completion endpoint now attempts to delete only the exact ticket-scoped Storage object before returning HTTP 502. Cleanup failure is logged without exposing the storage key.
- Added regression coverage for transient metadata lookup and signature-read failures; both assert that the exact pending object is cleaned and asset registration RPC is not called.
- Exact-head GitHub Actions push run `49450774068`: change-scope SUCCESS; validate SUCCESS; **1,393 tests passed** (18 skipped by suite policy); module compilation, declared Vercel runtime dependency smoke test, and safe 30-output benchmark dry run SUCCESS (`publishing_performed=false`).
- Playwright/browser automation, render integration, and Windows encrypted backup/restore were skipped by path filtering. No real Supabase Storage transfer, live DB mutation, or account-level browser E2E is claimed.
- No Vercel deployment, merge, main-branch write, worker activation, provider upload/publication, force-push, or history rewrite. PR #175 remains OPEN / DRAFT / UNMERGED.


- Follow-up ledger verification: the Studio TUS cleanup regression is included in the current PR #175 head and the exact-head run `49450774068` completed successfully. The validate job ran **1,393 tests, all passing (18 skipped)**. Browser automation, render integration, and Windows backup/restore remained skipped by path filters.


## 2026-12-15 — Studio direct-upload server-side checksum verification

- **Status: IMPLEMENTED — exact-head Python regression CI SUCCESS.**
- The hosted Studio upload-completion endpoint previously accepted the browser-provided SHA-256 value as registration metadata without comparing it to the stored object bytes.
- Completion now reads the bounded private Storage object after validating trusted metadata size/type, checks exact byte count, computes SHA-256 server-side, and compares it with the submitted digest using constant-time comparison before checking media signature and registering the asset.
- A mismatch returns HTTP 422, does not call the registration RPC, and attempts cleanup of only the ticket-scoped object.
- Added regression coverage for valid digest registration, mismatched digest rejection/cleanup, invalid signature cleanup, and transient object-read cleanup.
- Exact code/test HEAD: `145847d17c0d2e4fdbf88fda3d6f4e81225df2b8`; GitHub Actions run `49452082389`: **validate SUCCESS; 1,394 tests passed, 18 skipped; module compilation and safe 30-output benchmark dry run SUCCESS.**
- Browser/Playwright, render integration, and Windows backup/restore were skipped by path filtering; no fresh browser or MP4 render result is claimed for this increment. Vercel check remains failed due to the existing build-rate-limit/upgrade gate, not a Python test failure.
- The checksum verification downloads the already size-capped object for server-side hashing; no client media bytes pass through the Vercel request body.
- No live Supabase mutation/migration, worker activation, provider request/publication, Vercel deployment, merge, main-branch write, force-push, history rewrite, or paid upgrade.


## 2026-12-15 — Studio signed TUS upload browser integration

- **Status: VERIFIED — static-preview browser integration SUCCESS.**
- Updated `workspace_market_studio_smoke.mjs` to mock the signed TUS client and server ticket/completion contract instead of exercising the retired multipart upload route.
- Browser smoke now verifies the signed upload endpoint/header, workspace/job-scoped Storage object key, 6 MiB TUS chunk size, exact browser-computed SHA-256 digest, uploaded byte count, private asset registration, and timeline attachment.
- Exact browser test HEAD: `2daccf531482ddc5df6de622425f78439710f156`; GitHub Actions run `49452406646`: browser JavaScript syntax SUCCESS; Playwright static-preview interactions SUCCESS, including `privateMediaUpload`, private-media lifecycle, trend-to-Studio approval handoff, voice preview, YouTube OAuth start, TikTok-hidden surface, and mobile market layout.
- Python regression remains separately verified at preceding code/test HEAD `145847d17c0d2e4fdbf88fda3d6f4e81225df2b8`, run `49452082389`: 1,394 passed / 18 skipped.
- Render integration and Windows backup/restore were skipped by path filtering for the browser-only increment. Vercel remains blocked by the existing build-rate-limit/upgrade check. No deployment, live Supabase mutation/migration, worker activation, provider upload/publication, or merge.