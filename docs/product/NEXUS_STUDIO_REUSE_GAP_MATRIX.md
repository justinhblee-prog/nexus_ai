# NEXUS Studio Core — Repository Reuse / Gap Matrix

Audit ref: `feat/nexus-editor-subtitles-dubbing-i18n-20261203`
Audit baseline commit: `ef0828a0184a6afdc5cb1493dab73670e034a0ca`
Audit scope: source and tests inspected through GitHub repository APIs. This is a source-level inventory, not a local runtime test.

## Findings

| Capability | Existing implementation | Evidence inspected | State / decision |
|---|---|---|---|
| Hosted job creation | Workspace-scoped job create endpoint accepts channel, topic, title, script, platform targets/locales, studio settings and idempotency key | `api_server.py` HostedJobCreateReq and `POST /api/hosted/workspaces/{workspace_id}/jobs` | Reuse and extend; do not create a parallel job API |
| Job history / events | Workspace job listing and per-job event read endpoint | `api_server.py` `GET /jobs`, `GET /jobs/{job_id}/events` | Reuse |
| Render queue / worker | Hosted worker claims existing jobs, renders source and platform variants, validates output, stores MP4 assets and records QA | `hosted_worker.py`, `tests/test_hosted_pipeline_e2e.py` | Reuse worker/job lifecycle; extend contract only for editor projects |
| Video render engine | Existing MoviePy/FFmpeg renderer and CPU/NVIDIA encoder selection | `video_maker.py`, `video_encoding.py`, video encoding tests | Reuse as render adapter; current renderer is script/scene driven, not a general timeline compositor |
| Video quality checks | Existing rendered-video validation and QA gates | `video_qa.py`, `tests/test_video_qa.py`, hosted pipeline test | Reuse; add editor-specific output assertions as needed |
| Subtitle visual layout | Pixel-aware line wrapping, contrast and vertical safe-area checks; renderer burns generated script segments into video | `subtitle_layout.py`, `video_maker.py`, `tests/test_subtitle_layout.py` | Reuse layout/render safeguards |
| Subtitle editing and timed tracks | No evidence found in inspected Studio UI/API for independently editable start/end timed subtitle segments, multiple subtitle tracks, or persisted cue edits | `workspace.html` Studio form and HostedJobCreateReq inspected | Missing; implement shared subtitle cue model and UI |
| Subtitle file formats | No SRT/VTT import/export implementation found in inspected source/test search | `subtitle_layout.py`, requirements, relevant tests inspected | Missing; implement parser/writer with timing validation |
| Speech-to-text | No transcription engine or transcript/timestamp API found in inspected source/test search | `requirements.txt`, `api_server.py`, tests list | Missing; audit local/free engine availability before selecting dependency |
| TTS voice preview | Workspace-authorized Edge TTS preview supports three Korean voice profiles, speed and pitch; endpoint returns temporary audio and does not persist it | `api_server.py` HostedVoicePreviewReq and `POST /voice-preview`; `workspace.html` voice panel | Existing preview only; reuse endpoint and add persisted segment generation only after contract design |
| Multilingual dubbing | Platform locale fields and optional Ollama adaptation/translation exist; not evidence of voice dubbing, per-segment timing or multi-audio-track mix | `api_server.py` job request; `hosted_worker.py` platform variant | Partial localization of text; dubbing workflow missing |
| Studio frontend | Script/title/scene-note form, scene-order preview, voice preview and caption-style/language controls exist | `workspace.html` Studio section | Partial; no multi-track editing timeline or clip manipulation |
| Trend discovery | Country/global intelligence and trend-to-Studio context are already present | `frontend/global-intelligence.js`, `workspace.html`, `hosted_intelligence.py` | Reuse; verify live data path separately from DEMO |
| Localization | API supports BCP-47 platform locale values; inspected main Studio labels and subtitle language control are Korean-centric | `api_server.py` job schema; `workspace.html` Studio form | Product-wide ko/en/ja UI localization not established; implement locale resources and coverage tests |
| Human review / publishing privacy | Existing review/approval routes and hosted worker's private, review-gated flow | `api_server.py` approval routes; `hosted_worker.py`; end-to-end pipeline test | Preserve and regression-test; do not bypass |
| Project document persistence | Existing `shorts_jobs` job records, `shorts_job_studio_settings` (version counter + JSON settings), atomic create RPC and `shorts_job_platform_variants` exist; no dedicated versioned editor-project/timeline entity found in inspected migrations | `20261127093911_nexus_hosted_render_worker.sql`, `20261202010000_nexus_studio_settings.sql`, `20261202031100_nexus_atomic_studio_job_create.sql`, `20261130030000_nexus_job_platform_variant_inventory.sql` | Reuse job/settings/variant model for current pipeline. A full timeline document likely needs a separate versioned project/revision contract; do not overload the 16KB studio-settings payload or duplicate job state |

## Required implementation boundaries

1. Extend the existing hosted job, asset, render worker and review lifecycle. Do not add duplicate job/render/approval APIs.
2. Add a versioned editor project document and timeline-specific persistence only after confirming no equivalent table/API exists in the full schema.
3. Keep generated subtitle burn-in distinct from editable timed subtitle tracks. Reuse the existing visual safe-area helpers.
4. Keep temporary voice preview distinct from persisted narration/dubbing assets.
5. Keep translated platform metadata distinct from actual dubbed audio tracks.
6. No paid speech APIs or new paid infrastructure. No live Supabase writes/migrations or worker activation without explicit approval.
7. Existing DEMO data remains read-only and cannot create production jobs.
8. Human approval remains mandatory; YouTube visibility remains private by default.

## Stage 0 audit status

- Source inventory: partially complete; frontend Studio, core API routes, render worker, renderer, subtitle helpers and related tests inspected.
- Schema/storage inventory: pending; inspect migrations and Supabase admin asset/job methods before deciding whether project tables or storage paths are needed.
- Locale inventory: pending; scan all visible UI strings/resources and existing user preference contract.
- Runtime baseline: pending; no repository checkout or test runner was available in this source-level audit.
- Parallel execution: no independently running coding agents are evidenced by this environment. Work lanes are defined, but must not be described as background workers.

## Next gate

Complete the schema/storage and localization inventories, then publish the versioned project/subtitle/audio contract. Only after that contract is agreed should frontend editor and backend persistence implementation proceed in parallel.
