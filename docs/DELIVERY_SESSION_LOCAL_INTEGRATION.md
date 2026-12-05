# Local delivery-session queue integration

## Scope and boundary

This feature is integrated into the canonical NEXUS STUDIO PRO branch through PR #11. It is a **local-runtime-only** delivery planning and queue-visibility feature. It is not a hosted multi-tenant delivery service and does not connect to YouTube, TikTok, Meta, or LinkedIn.

Hosted requests are already restricted by the API middleware to the `/api/hosted/*` surface; the local `/api/delivery-sessions*` routes are not exposed as hosted tenant APIs. Do not use the local SQLite store as a substitute for workspace-scoped hosted persistence.

## Implemented

- `platform_delivery_state.py`: provider-neutral, ordered delivery-state transitions; ambiguous/failed outcomes cannot be automatically retried; transitions never set network/upload/publish authorization flags.
- `platform_delivery_store.py`: SQLite schema, idempotent immutable session identity, compare-and-swap state update, state-filtered keyset pagination, bounded page size (1–100), zero-filled summary counts.
- `platform_delivery_preflight.py`: credential-free platform stage and evidence checklists for Instagram Reels, Facebook Reels, and LinkedIn. A complete checklist is not provider authorization.
- `api_server.py`: schema creation during local app initialization; startup reconciliation invalidates planned sessions if the job or output media disappears or its SHA-256 changes; create/list/summary/read endpoints.
- `index.html`: Publishing workspace panel showing local plan counts and the newest ten sessions with manual refresh. It can create a local plan only for the currently selected review job, with a platform and destination ID. The panel has no state-transition, upload, publish, or provider-call action. Reading the queue uses GET requests; the explicit “로컬 전달 계획 생성” control uses POST only to create a local SQLite plan.

## Local API contract

- `POST /api/delivery-sessions`: accepts `job_id`, `platform`, and `destination_id`; only jobs in `최종컨펌 대기` with an actual media file inside the local `output/` directory are eligible. The Publishing panel exposes this local-plan action after a job is selected in Review. The media is fingerprinted and an idempotent `planned` session is stored.
- `GET /api/delivery-sessions?state=planned&limit=50&cursor=...`: bounded keyset page, optional state filter.
- `GET /api/delivery-sessions/summary`: zero-filled state counts and total.
- `GET /api/delivery-sessions/{idempotency_key}`: read one immutable session identity and current local state.

Every delivery-session API response (create, list, summary, and single-session read) explicitly reports `network_request_performed=false`, `upload_authorized=false`, and `publish_authorized=false`. The queue reader and refresh use GET; the separate plan-creation control uses POST to the local API only and does not contact any provider or authorize upload/publication.

## Verification

Regression coverage is in:
- `tests/test_platform_delivery_state.py`
- `tests/test_platform_delivery_store.py`
- `tests/test_platform_delivery_preflight.py`
- `tests/test_platform_delivery_api_init.py`
- `tests/test_delivery_queue_ui.py`

Exact application/test HEAD `83761e3fe5a820335c4a62713ad2f4e9e8985ddd` passed all four required workflows:
- [NEXUS UI/runtime #46613372581](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46613372581)
- [Shorts runtime #46613372580](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46613372580)
- [Supabase isolated migration/RLS #46613372555](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46613372555)
- [Graphify Windows validation #46613372541](https://github.com/justinhblee-prog/nexus_ai/actions/runs/46613372541)

The NEXUS UI/runtime suite ran **793 tests (791 passed, 2 skipped)**; the production runtime image built and rendered/inspected a real MP4. The isolated Supabase workflow replayed repository migrations from an empty local database and passed PKCE concurrency, cross-workspace RLS, platform-variant RLS, scheduled-upload lifecycle/recovery, privileged ACL, and schema/function lint checks. CI does not prove provider account access, owner consent, media URL reachability, or real upload/publishing.

## Explicitly not implemented

- No provider adapter invocation or credentials access from these routes.
- No upload, publish, public visibility change, background delivery worker, scheduler, or automatic retry.
- No hosted Supabase table, RLS policy, workspace API, or tenant-scoped delivery queue.
- No provider E2E or account-level authorization.

PR #20 remains Draft/Open/Unmerged and must not be merged as-is. This is a focused forward-port of the provider-neutral local planning/store/visibility slice only; the remaining hosted/tenant delivery design is a separate feature requiring a dedicated schema, RLS, owner-bound authorization, and end-to-end validation.
