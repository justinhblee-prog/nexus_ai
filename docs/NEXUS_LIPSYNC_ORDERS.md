# NEXUS lip-sync video orders (stage 1) — DRAFT

Design: project doc `NEXUS_STUDIO_PICKLE_PIPELINE_20261229`. This PR is a **Draft**: the migration is
NOT applied to production, Render is NOT redeployed, nothing is merged.

## Flow

1. Editor creates an order (`POST /api/hosted/workspaces/{ws}/lipsync-orders`) → `production_requests`
   row, `kind='lipsync_video'`, `order_state='queued'`, expires in 24 h.
2. Home-PC AI STUDIO agent (workspace `X-Api-Key`, outbound requests only):
   `GET /api/lipsync/orders` → `POST /claim` → `POST /upload?request_id&role=mp4|srt` (raw body) →
   `POST /result` (needs **both** files) or `POST /fail`. Order becomes `status='review'`.
3. A signed-in editor reviews (`GET .../lipsync-orders/{id}/file?role=`) and gives the **single final
   approval** (`POST .../approve`, bearer session only; the API-key RPCs cannot approve).
4. The publishing assistant (`X-Api-Key`) sees only approved orders: `GET /api/lipsync/approved`,
   `GET /api/lipsync/file?request_id&role` (5-minute signed link, only for approved), then
   `POST /api/lipsync/published` (409 unless approved).

## Safety

- No code path here publishes anything or touches `allow_auto_publish` / the NEXUS YouTube private lock.
  Posting by the assistant's own browser is outside NEXUS's DB lock; the rule "post only items NEXUS
  marks approved" is enforced by what this API returns and by the 409 on `published`.
- Storage keys are fixed by the database (`<ws>/lipsync/<request_id>/video.mp4|subtitles.srt`); callers
  never choose a path. Private bucket `nexus-shorts`; only short-lived signed links are issued.
- Migration is additive (CHECK widened, nullable columns, new RPCs). Existing scopes `publish`/`coupang`
  are reused; no new key scope.

## Not verified (needs a real environment)

- The Render API server must have `NEXUS_SUPABASE_SECRET_KEY` (or service role key) for upload/sign.
  Without it upload/file endpoints return 503; the order/claim/result/approve endpoints do not need it.
- Migration SQL has not been run against any database; it depends on
  `20261228130000_nexus_production_requests.sql` (PR #330 Draft).
- `result` trusts the byte count / sha256 the PC reports (the upload endpoint returns the server-computed
  values); there is no later re-hash.
- No UI yet (order screen, review/approve screen) — stage 2.
