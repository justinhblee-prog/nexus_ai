## Current integration status — 2026-11-30

The repository now includes an owner/admin-triggered hosted Creator Inbox flow in the workspace Publishing UI and FastAPI routes. For each transfer, the user opens a fresh private preview, confirms the exact content/destination snapshot, and explicitly authorizes the transfer. The server validates the approved job and variant, workspace role, connected TikTok destination, `video.upload` grant and snapshot digest; refreshes the encrypted provider-bound credential; creates a short-lived signed URL under the verified media prefix; reserves the durable per-account budget/idempotency ledger; and initializes only `PULL_FROM_URL`. Delivery history and owner/admin-triggered status reconciliation are also wired.

This is a synchronous user action, **not** a hosted render-worker, queue dispatcher, or scheduled publisher. The operator feature flag and verified URL prefix remain fail-closed; the Content Posting API app approval and creator's `video.upload` consent are external requirements. No Direct Post (`video.publish`) or public-post endpoint exists. The creator must finish the post in TikTok. Unknown initialization outcomes are quarantined and must be reconciled; they are never blindly retried.

The older implementation notes below are chronological records of earlier isolated primitives. Statements in those notes that say the API route, consent UI, credential resolver, or durable ledger are “not yet connected” describe the state at that earlier point and are superseded by the current integration summary above. The hosted delivery path still remains disabled until provider approval/configuration and real provider end-to-end validation are completed.

---

# TikTok creator-inbox video upload

This adapter implements TikTok Content Posting API's **Upload Content** path:
`POST /v2/post/publish/inbox/video/init/` followed by chunked media transfer to the returned upload URL.

It deliberately does **not** call Direct Post (`/v2/post/publish/video/init/`) and never makes a video public. The returned state is `uploaded_to_inbox`; the creator must open TikTok's inbox notification, finish editing, and manually complete the post.

## Required external approval

- The NEXUS developer application must have the Content Posting API product and approval for `video.upload`.
- The individual creator must authorize the `video.upload` scope.
- The existing TikTok Login Kit account connection requests only `user.info.basic`; this adapter is not enabled through that existing connection by default.
- Keep the platform catalog's publish readiness disabled until scope authorization, account-token persistence, tenant-scoped job routing, audit records, and end-to-end provider tests are completed.

## Safety behavior

- Requires an explicit `video.upload` grant passed by the caller.
- Accepts MP4 files up to TikTok's documented 4 GB maximum and enforces the 1,000-chunk provider limit.
- Sends files up to 64 MiB in one whole-file request. Larger files use sequential 5–64 MiB chunks, with the trailing remainder merged into the final chunk as required by TikTok.
- Accepts only HTTPS upload URLs returned from `open-upload.tiktokapis.com`.
- Returns `requires_creator_action=true` and `publicly_published=false`.
- TikTok limits each user access token to six inbox-init requests per minute and allows at most five pending inbox shares per user within a 24-hour period; this is a cap on simultaneously pending inbox shares, not a fixed daily upload quota; completing or clearing drafts may allow subsequent uploads.
- Does not persist credentials, schedule posts, retry uncertain transfers, or publish content.

Official provider references:
- [Upload video to creator inbox](https://developers.tiktok.com/docs/en/content-posting-api-reference-upload-video)
- [Upload content guide](https://developers.tiktok.com/docs/en/content-posting-api-get-started-upload-content)
- [Media transfer guide](https://developers.tiktok.com/docs/en/content-posting-api-media-transfer-guide)


## Durable delivery ledger foundation — 2026-11-30

The repository now includes a server-only migration foundation for a durable inbox delivery ledger:

- An inbox initialization reservation requires an approved TikTok platform variant, an approved parent job, a connected TikTok account, and an explicit `video.upload` scope.
- Reservations are serialized per connected TikTok account and use a caller-supplied idempotency key. A variant can have only one active delivery at a time.
- The reservation enforces six initialization requests per rolling minute and no more than five pending inbox shares created within a rolling 24-hour window.
- Status polling has a separate 30-requests-per-minute budget. Provider status and ambiguous initialization outcomes have explicit persistence RPCs.
- Unknown network outcomes remain pending and are not automatically retried. Direct Post is not part of this schema.

The migration is repository-only and has not been applied to live Supabase. The server adapter exposes the RPC methods, but the hosted worker does **not** yet call them and TikTok token refresh/consent, provider reconciliation, verified-domain URL delivery, and end-to-end inbox UX remain unintegrated. Keep the feature disabled until those gates and isolated PostgreSQL concurrency tests pass.


## Delivery orchestration module — 2026-11-30

`tiktok_inbox_delivery.py` now composes the provider adapter with the durable ledger:

- First attempts reserve an approved variant and idempotency key, call only `PULL_FROM_URL`, and persist the returned `publish_id`.
- Replayed reservations never repeat provider initialization. Existing publish IDs are returned for reconciliation; reservations without a known publish ID remain quarantined.
- Provider-init or persistence exceptions are recorded as uncertain outcomes and are not retried automatically.
- Status reconciliation reserves the per-account poll budget before calling TikTok and persists the normalized provider status, including `PROCESSING_DOWNLOAD`.

This is a tested orchestration primitive, **not a live worker integration**. It intentionally does not resolve or refresh OAuth credentials, create signed media URLs, infer creator consent, or claim creator approval. The hosted worker and approval UI remain disconnected until those controls are implemented and reviewed. Do not enable the feature or apply the migration to live Supabase.


## Provider-bound OAuth credential storage

Refresh-token encryption now authenticates the provider identity as AES-GCM associated data. The credential ledger stores that encryption context explicitly and the server-only read RPC returns it with the ciphertext. New TikTok credentials are encrypted and persisted with the `tiktok` context; YouTube remains `youtube`.

For backward compatibility, existing credential rows receive the historical `youtube` context because the previous token-vault implementation used that AAD for all providers. On the next successful TikTok refresh/disconnect or account-deletion rotation, the token is re-encrypted and persisted with the correct `tiktok` context. This avoids making already-connected legacy accounts undecryptable while ensuring newly rotated credentials are provider-bound.

The new credential RPC verifies that the requested provider matches the connection's provider and remains service-role-only. This migration is repository-only pending isolated CI validation; do not apply it to live Supabase without separate approval.


## Hosted credential refresh primitive — 2026-11-30

`tiktok_hosted_credentials.py` adds an isolated credential resolver for the future inbox-delivery route:

- Reads only the credential row for the requested connection and checks its workspace identity.
- Requires the stored `video.upload` grant before contacting TikTok.
- Decrypts with the row's recorded AAD provider; legacy rows retain the historical `youtube` AAD context for their first refresh.
- Refreshes on demand without storing the short-lived access token.
- Persists a rotated (or legacy-context migrated) refresh token under the `tiktok` AAD context before returning the ephemeral access token.
- Persists a scope reduction before failing closed if TikTok no longer grants `video.upload`.
- Sanitizes refresh/persistence errors so provider response bodies and tokens are not exposed.

This is an independently tested security primitive, not yet connected to an API route or worker. The consent UI, per-transfer durable consent evidence, signed-media URL policy, and end-to-end route are still required before hosted delivery can be enabled.


## Explicit per-transfer consent and hosted API

The hosted UI now has a TikTok Creator Inbox review panel for owner/admin members. It lists only approved TikTok variants, then requires the user to open a fresh private preview and confirm a checkbox plus a second confirmation before each transfer.

The preview snapshot includes the exact variant media identity, title, description, hashtags, locale, and destination connection ID. A canonical SHA-256 digest binds the confirmation to those reviewed values. The transfer API re-reads the approved variant and destination, recomputes the digest, rejects stale previews, and records the actor, timestamp, consent version (`tiktok-inbox-v1`), and content digest in the private delivery ledger as part of the atomic reservation.

The previous reservation RPC without consent evidence is revoked. The replacement RPC is service-role-only and independently verifies that the consent actor is a current workspace owner/admin, the parent job and TikTok variant are approved, the destination account is connected, and `video.upload` is granted. Replays must match the original variant, reviewed content digest, consent version, and actor.

Required operator settings before enabling the feature:

- `NEXUS_TIKTOK_INBOX_UPLOAD_ENABLED=true` (the OAuth connect flow then requests `video.upload`)
- `NEXUS_TIKTOK_VERIFIED_MEDIA_URL_PREFIX=https://<project>.supabase.co/storage/v1/object/sign/nexus-shorts/` (must exactly match the Supabase project URL and the verified TikTok URL prefix)

The UI and API remain fail-closed when either setting or the OAuth credentials are missing. The signed media URL is short-lived (maximum 15 minutes). No Direct Post, public publish endpoint, or automatic TikTok-app completion is implemented; the creator must finish in TikTok.


## Status reconciliation API

A workspace owner or admin can reconcile an already initiated transfer through:

`POST /api/hosted/workspaces/{workspace_id}/tiktok/inbox-deliveries/{delivery_id}/reconcile`

The API reads the private delivery ledger through the service-role-only
`get_tiktok_inbox_delivery(uuid)` RPC, verifies the returned workspace matches
the URL workspace, rechecks owner/admin membership and the connected TikTok
`video.upload` grant, resolves a short-lived access token, reserves the provider
status-poll budget, and persists the normalized provider status. It never
publishes publicly. Transfers in `initializing` or `outcome_unknown` remain
quarantined and are not blindly reinitialized; those require operator-side
reconciliation because TikTok may have accepted the original request before a
timeout.

The private ledger table remains inaccessible to authenticated clients. The
new lookup RPC is executable only by `service_role`. The route is covered by
workspace isolation, role authorization, unknown-outcome quarantine, and
status-persistence tests. This does not enable scheduled polling or production
delivery by itself.


## Delivery history

The workspace Publishing view also loads the last 100 transfer states from
`GET /api/hosted/workspaces/{workspace_id}/tiktok/inbox-deliveries`. Only
workspace owners/admins can call the route. The service-only
`list_tiktok_inbox_deliveries(text)` RPC returns state, provider status,
failure code, and timestamps; it deliberately omits `publish_id`. The browser
can refresh active transfer statuses through the reconciliation route after a
page reload. Quarantined `initializing` / `outcome_unknown` rows remain
visible as operator-review items and are never automatically reinitialized.
