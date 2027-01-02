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

## Rejection (반려)

A reviewer can send a finished order back instead of approving it.

- `POST /api/hosted/workspaces/{workspace_id}/lipsync-orders/{request_id}/reject` with `{"reason": "..."}` (1-500 characters, required). Signed-in owner/admin/editor only; API keys cannot call it.
- RPC `lipsync_order_reject` (migration `20261229160000_nexus_lipsync_reject.sql`, additive, new function only): status `review` + order_state `done` -> status `rejected`; the reason is stored in `order_error`. Files stay in storage.
- `lipsync_approved_by_api_key` lists only status `approved`, so a rejected order is never handed to the publishing assistant.
- UI: "반려" button next to "최종 승인" (reason box, required); the row shows "보완 필요" with the reason; "수정해서 다시 주문" copies the old settings into the order form. A corrected order is a new order made from scratch and reviewed again.
- The migration must be applied in a separately approved window; until then the reject button answers with an error and nothing changes.

## Short clips (film · entertainment · comedy)

- Film, entertainment and comedy topics are allowed in automatic production only as short clips. Their
  `order_spec.auto` carries `review_flag: true` and `clip_rules`: a 3–7 second key cut, narration and subtitles as the
  main track, a source credit, and an unlisted YouTube pre-test (Content ID check) before public release.
- The API model `LipsyncAutoFacts` accepts `review_flag` and `clip_rules`, and sets them itself when `category` is
  `영화·애니`, `연예·방송` or `코미디`, or the title names a film · drama · variety · comedy clip. Safety exclusions
  stay: accident · disaster · death · politics · greeting · low-quality and empty titles are still never ordered;
  music, sports, news and public-interest categories stay excluded.
- The approval screen shows a "짧은 클립 검토 필요" box with the rules and repeats the check in the approval
  confirmation. `review_flag` is advice for the person; it never approves or publishes anything by itself.
- Home PC contract (`ai_studio tools/local_musetalk/nexus_agent.py`): the agent must honour `review_flag` /
  `clip_rules` and, because automatic orders send `script: ""` with the measured facts in `auto`, write the narration
  script from those facts (current agent refuses an empty script — a separate ai_studio change is required).

## Fast-spreading topics and songs (2027-01-02)

- `spread_velocity.py` scores every flow-map item by speed, not size: views-per-hour growth against the
  previous interval, countries that first showed it in the last 24 hours, then views per hour. After each
  collection, when automatic production is on, it searches related uploads of the fastest seeds (search.list
  newest first, every length: covers, dance/challenge, live/fancam, reaction, lyrics, Shorts) until this run's
  share of `NEXUS_SPREAD_DAILY_UNITS` (default 3,000 a day, split over `NEXUS_TREND_RUNS_PER_DAY`) is spent.
  `NEXUS_SPREAD_SEARCH_ENABLED=false` switches the searches off.
- A seed becomes a production candidate when it is speeding up (x2) or its related uploads doubled day over day,
  with at least 10 related uploads and at least two countries. `auto_make.choose` then takes it without the
  experts' pick; every other safety rule (age, accidents, greetings, repeats, per-day limit) still applies and a
  person still gives the final approval.
- Songs (category `음악` or music-flagged videos) reach automatic production only this way and only as explainers:
  `order_spec.auto` carries `category: 음악`, `review_flag: true` and `clip_rules` = `SONG_RULES` (no original
  audio or re-upload, narration and subtitles, a 3-7 second cut with source credit, unlisted pre-test for
  Content ID). Compilations and full-audio uploads are never ordered. `LipsyncAutoFacts` adds the same flag and
  rules to any order whose category is `음악`, also one made by hand.
- The wide collector now also reads each country's music chart (`COLLECT_CATEGORIES`, +1 quota unit per country
  per run). The simulation and map screens keep hiding music unless a title search asks for it.
