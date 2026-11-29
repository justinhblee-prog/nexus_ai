# NEXUS STUDIO PRO — Build Status

Last reconciled: 2026-11-29 (UTC)
Repository: `justinhblee-prog/nexus_ai`
Active source branch: `feat/nexus-user-onboarding-web-oauth-20261127`
Integration PR: [#11 — Draft / Open / Unmerged](https://github.com/justinhblee-prog/nexus_ai/pull/11)

> This document is the current build/release summary. Detailed feature status, blockers, PR stack and next execution order are maintained in [DEVELOPMENT_WORK_LEDGER.md](DEVELOPMENT_WORK_LEDGER.md). Older status snapshots in historical handover sections are superseded by this document and the ledger.

## Current engineering baseline

- Functional source head audited: `018550247dae5df8791efebc84a84485b9287074`; PR #11 remains Draft/Open/Unmerged on the integration branch.
- [NEXUS UI/runtime CI #46245621336](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46245621336) passed on the exact functional source head:
  - 422 Python regression tests.
  - Python 3.12 runtime dependency smoke for Google Auth and Google API client imports.
  - Docker Compose validation, Python compilation, browser JavaScript syntax.
  - Playwright hosted OAuth/workspace flow with mocked provider/session.
  - Eight workspace view navigation, four layout themes, mobile-width overflow, navigation scroll-to-top, and optional topic-queue failure isolation.
  - Production Docker image build and offline vertical MP4 render/ffprobe inspection.
- [Supabase migration CI #46245621322](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46245621322) passed on the exact functional source head: all 27 migrations replayed from an empty isolated database, privileged ACL assertions and schema lint passed. No live database mutation was performed.
- Runtime alignment: Vercel, CI and Docker now target Python 3.12. The Vercel dependency manifest now declares `google-auth`, `google-auth-oauthlib`, and `google-api-python-client`.

## Preview deployment — not current to source head

- Stable Preview alias: [NEXUS Preview](https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app/).
- Latest observed READY deployment: `dpl_FtR8M9jdMEELmX8aXzuEBaPhhPYk`, commit `d360c3f9d8cb26dc10184e82043062abb2081714`.
- This deployment includes the Google Analytics dependency manifest correction, but does not include the later workspace optional-data failure-isolation change and expanded browser regression test.
- A deployment request for the latest source head returned HTTP 402 `api-deployments-free-per-day`, retry after 24 hours. Do not upgrade or pay to bypass this. No Production deployment was made.
- The stable alias HTML returns HTTP 200 and contains all eight workspace sections and workspace-native account management. This is an HTML response, not a visual screenshot or proof of authenticated live interaction.
- The prior deployment logged `ModuleNotFoundError: No module named 'google'` on the Analytics route. Source and dependency manifest are fixed; post-fix authenticated Analytics refresh remains unverified because the latest source is not deployed and no authorized browser session is available to this audit.

## Live Supabase — read-only snapshot

Project: `lmdhgqfqvfyymfrovaty`, Seoul region, Free plan. No live changes were made during this audit.

| Metric | Result |
|---|---:|
| Migrations | 27 / 27 |
| Auth users / workspaces / memberships | 2 / 2 / 2 |
| Connected YouTube accounts | 1 |
| Active YouTube channels | 1 |
| Encrypted refresh credentials | 1 |
| Shorts jobs | 1 |
| Rendered assets / provider upload IDs | 0 / 0 |
| Saved topics | 0 |
| Trend signals / scans | 0 / 0 |
| Analytics snapshots / job events | 0 / 0 |
| Consumed OAuth states retaining PKCE verifier | 7 |
| Valid unconsumed OAuth states | 0 |
| Workspace preferences | 1 |

- The YouTube connection has `youtube.readonly`, `youtube.upload`, and `yt-analytics.readonly` scopes. The stored access token has expired; an encrypted refresh credential exists. Real refresh/Analytics retrieval is not yet confirmed.
- The one Shorts job remains `queued`, `pending`, `private`; it has no rendered asset or provider video ID. Hosted render/upload/trend workers remain disabled.
- PKCE cleanup remains pending: 7 consumed states retain `code_verifier`. Requires a new CLI-generated migration, atomic single-use/concurrency tests, and separate approval before live application.
- `storage.objects` has 4 direct anon grants and no anon policies. Current default-ACL inspection shows 40 anon privilege entries across public/storage/graphql schemas. Secure DBA access and explicit approval are required for remediation.
- Supabase Auth leaked-password protection remains disabled on the Free plan. Do not upgrade.
- Health advisor had 0 findings in the previous inspection; authenticated SECURITY DEFINER warnings were reviewed as intentional auth-bound application call paths.

## Feature readiness

| Product area | Current status |
|---|---|
| Signup/login and tenant workspace foundation | Implemented; real user/workspace rows exist; full session/recovery acceptance pending |
| YouTube OAuth and channel inventory | One real account/channel/credential persisted; refresh/revoke round-trip pending |
| Dashboard and eight-view UI | Source browser smoke passed; current Preview screenshot/real-data acceptance pending |
| Discovery and topic queue | API/store implemented; no live trend scans/signals or saved topics; worker disabled |
| AI Content Studio | Job creation exists; one job is queued with no rendered asset; render worker disabled |
| Human Review | Approve/reject/audit code and tests exist; live rendered review lifecycle unverified |
| Publishing | Private-only upload code exists; worker disabled; no live upload; scheduled publishing not implemented |
| Analytics | Google dependency fix in source and current READY Preview; real token refresh/metrics not yet verified |
| Operations | UI/API foundations exist; worker health/retry/recovery not proven with live workers |
| Workspace preferences | Server persistence and migration exist; one live preference row |
| TikTok/Meta/LinkedIn | Provider registration/review deferred by user |
| Windows local runtime and recovery | Not verified on user's device |

## Release gates and safety

- PRs remain Draft/Open/Unmerged; no main push, merge, force-push, history rewrite, or Production deployment.
- No live migration/data/ACL/Auth mutation, hosted worker activation, account deletion, or YouTube upload without explicit approval.
- YouTube publishing remains private-only and human-approved.
- No paid APIs, infrastructure, plan upgrades, quota upgrades, or paid restoration.
- Do not equate CI mocks, HTML fetches, or READY Preview status with real provider/browser/device verification.
- See [DEVELOPMENT_OPERATING_PROCESS.md](DEVELOPMENT_OPERATING_PROCESS.md) and [DEVELOPMENT_WORK_LEDGER.md](DEVELOPMENT_WORK_LEDGER.md) for mandatory task intake, dependencies, acceptance criteria, and blockers.
