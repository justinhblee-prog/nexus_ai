# NEXUS Studio — Embedded Open-Source Integration Blueprint

Checked: 2026-12-03
Target branch: `feat/nexus-editor-subtitles-dubbing-i18n-20261203`
Status: architecture decision / implementation-ready contract proposal; no third-party runtime dependency is approved or installed by this document.

## 1. Decision

**Do not embed a complete third-party video editor application.** Embed narrowly scoped permissive components behind NEXUS-owned contracts, and keep NEXUS in control of project state, authorization, media storage, render jobs, QA, review and publishing.

Recommended composition:

| Layer | Selection | Integration decision |
|---|---|---|
| Product shell | Existing `workspace.html` + `frontend/global-intelligence.js` | Keep the current application shell; no wholesale React rewrite |
| Timeline interaction UI | Prototype `@xzdarcy/react-timeline-editor` (MIT) as an isolated React island; fall back to a NEXUS-owned DOM/canvas timeline if compatibility or accessibility tests fail | Candidate only. It is a timeline component, not a full NLE, media player or renderer |
| Audio waveform | `wavesurfer.js` (BSD-3-Clause) | Optional waveform/region/time-ruler component for audio tracks only; not the source of truth for clip timing |
| Video preview | Native HTML `<video>` with NEXUS-owned transport and frame/time synchronization | Avoid shipping a second playback engine until a measurable gap exists |
| Project model | NEXUS-owned versioned JSON timeline document | Canonical source of truth; never persist the editor library's internal row/action model directly |
| Render | Existing NEXUS MoviePy/FFmpeg worker and QA | Convert the canonical project document to the existing renderer's instruction format; preview and final render must use the same revision |
| ASR | WhisperX (BSD-2-Clause) in a separate optional worker environment | First timestamped transcription spike; do not install into the web/serverless runtime |
| ASR fallback | sherpa-onnx (Apache-2.0) | Adapter fallback after KO/EN/JA accuracy and Windows/GPU/CPU tests |
| TTS/dubbing | Qwen3-TTS (Apache-2.0) isolated worker spike; retain existing voice-preview endpoint during comparison | Local inference only in the free-first phase; persist generated audio as workspace assets |
| Small-footprint speech option | sherpa-onnx TTS; Kokoro only if language/voice coverage is proven | Do not assume model weights or voice datasets share the code license |
| Subtitle editor | NEXUS-owned cue model/editor and SRT/VTT parser/writer | Reuse existing subtitle layout/safe-area renderer helpers |
| Localization | NEXUS-owned `ko`, `en`, `ja` message catalogs | Product UI strings, validation, empty/error states and editor labels must all be localized |

Why this is the best fit:
- The current product frontend is a plain HTML/CSS/JavaScript workspace, not a React application. A whole-shell migration just to embed one timeline is disproportionate.
- The current backend already owns job creation, workspace authorization, assets, render worker, QA, review and publishing. Replacing these creates duplicate state and breaks the current safety gates.
- The React timeline package provides track/clip interaction primitives but not video decoding, project persistence, media management, subtitle transcription or rendering.
- The speech models have large native/runtime dependencies and model weights. They belong in optional worker environments, not the Vercel request process or the main application dependency set.
- A separate local media worker is the only no-new-paid-infrastructure path for GPU-heavy ASR/TTS/rendering until a hosted compute budget is explicitly approved.

## 2. Embedding topology

```text
NEXUS Web Workspace (existing shell)
  ├─ Global Intelligence / Discovery (existing)
  ├─ Studio project shell (NEXUS-owned)
  │    ├─ Media bin + native video preview
  │    ├─ Timeline island (MIT React component spike or NEXUS DOM fallback)
  │    ├─ Subtitle cue editor (NEXUS-owned)
  │    ├─ Voice / dubbing controls (NEXUS-owned)
  │    └─ Project revision + autosave controller (NEXUS-owned)
  │
  └─ Existing hosted API / control plane
       ├─ workspace authorization + existing jobs/events
       ├─ project/revision + asset metadata
       ├─ existing render queue / review / approval
       └─ private asset references
              │
              ▼
       Optional local media worker (Windows/NVIDIA or CPU)
         ├─ WhisperX / sherpa-onnx adapters
         ├─ Qwen3-TTS / sherpa-onnx adapters
         ├─ FFmpeg render adapter (existing NEXUS renderer)
         └─ upload completed artifacts through existing asset path
```

The hosted API remains the control plane. The local worker is an optional compute plane that claims authorized tasks, downloads only authorized private assets, processes them locally, and returns result metadata/artifacts. It must use short-lived scoped credentials, idempotency keys, cancellation, heartbeats and explicit workspace/job ownership. Do not expose a worker port publicly or place service-role credentials in the browser.

On Vercel/serverless, do not load PyTorch, WhisperX, Qwen3-TTS, MoviePy or long-running GPU tasks into request handlers. Keep API handlers lightweight. Do not add a paid GPU/cloud service in this design.

## 3. Canonical project contract (NEXUS-owned)

Persist a project and append-only revisions separately from `shorts_jobs` and the bounded studio-settings JSON. The full schema/storage inventory is still a prerequisite; if an equivalent table already exists, extend it instead of creating a duplicate.

Minimum document:

```json
{
  "schema_version": 1,
  "project_id": "uuid",
  "job_id": "existing-job-uuid-or-null",
  "revision": 1,
  "profile": { "width": 1080, "height": 1920, "fps_num": 30, "fps_den": 1 },
  "duration_ms": 0,
  "tracks": [
    {
      "id": "track-video-1",
      "kind": "video",
      "order": 0,
      "muted": false,
      "clips": [
        {
          "id": "clip-1",
          "asset_id": "workspace-private-asset-id",
          "source_in_ms": 0,
          "source_out_ms": 5000,
          "timeline_start_ms": 0,
          "rate": 1.0,
          "transform": { "x": 0, "y": 0, "scale": 1, "rotation": 0 },
          "effects": []
        }
      ]
    },
    { "id": "track-audio-1", "kind": "audio", "order": 1, "clips": [] },
    { "id": "track-caption-ko", "kind": "caption", "language": "ko", "order": 2, "cues": [] }
  ],
  "language_variants": ["ko", "en", "ja"]
}
```

Contract rules:
- All time values are integer milliseconds; intervals are half-open `[start, end)`. Convert to frames only at render boundaries using the profile rational frame rate.
- Asset references are opaque workspace-scoped IDs, never arbitrary client-supplied filesystem paths or public storage URLs.
- Every save uses `base_revision` and an idempotency key. Reject stale writes with a conflict response; never silently overwrite another editor session.
- Store immutable revisions and an explicit current revision pointer. Autosave is debounced on the client but server writes remain transactional.
- Clip operations are commands (insert, move, trim, split, delete, reorder, transform, set-volume, set-fade, add-transition, edit-cue). The timeline UI emits intent; the NEXUS reducer validates and applies it.
- Keep derived waveform peaks, thumbnails, transcript, rendered previews and final outputs as separate generated assets keyed to the source asset/revision. They are rebuildable caches, not canonical state.
- Do not put a full timeline in the existing 16KB studio-settings payload.

## 4. API and persistence boundary

Reuse existing routes for:
- hosted workspace job create/list/events;
- existing private asset upload/download/reference lifecycle;
- existing render queue/worker job state;
- existing QA, review/approval and private-by-default publishing.

Only add project-specific endpoints after the full schema/storage audit confirms no existing equivalent. Proposed logical operations (names are illustrative, not a mandate to duplicate current routes):
- create/read project attached to an existing workspace/job;
- read revision and conditionally save a new revision;
- create an ASR/TTS/render task against a project revision;
- read task status/events and retrieve resulting private asset references.

Authorization must be enforced server-side for every project, revision, asset and task. A task captures an immutable project revision so a later edit cannot mutate an in-flight render. A render result is marked stale if the current project revision differs from the captured revision.

## 5. Component adapter contracts

### Timeline UI adapter
- Input: normalized NEXUS tracks/clips and selected project revision.
- Output: typed editing commands only.
- NEXUS reducer owns validation, snapping policy, undo/redo history, selection, clipboard and autosave.
- Never persist `TimelineRow`, `TimelineAction`, package-specific IDs or package-specific effect objects as the project format.
- Mount/unmount the React island within the existing Studio view; do not convert the dashboard/global-intelligence shell to React.
- If bundling React/ReactDOM causes unacceptable payload or integration complexity, use the same NEXUS command contract with a native DOM/canvas timeline instead.

### Audio waveform adapter
- Render waveform from a derived peaks asset when possible; do not decode full long audio repeatedly in the browser.
- Regions map to canonical clip/cue times. WaveSurfer events become NEXUS commands.
- WaveSurfer is visual/audio interaction only; FFmpeg remains the authoritative mix/render output.

### ASR adapter
Input: private source asset ID, language hint (or auto), optional diarization flag, requested timestamp granularity.
Output: transcript segments and optional words with `start_ms`, `end_ms`, `text`, `speaker_id`, `confidence`, `language`, engine/model version.
- Store raw ASR output as a derived asset; user edits create a new canonical cue revision.
- KO/EN/JA word alignment must be benchmarked separately. A missing aligner for a language must return a clear segment-level fallback, never fabricated word timings.

### Subtitle cue model
Each cue has stable ID, language, start/end milliseconds, text, speaker, style token references and optional source-word IDs.
- Support split/merge, shift, duration adjustment, overlap checks, safe-area preview, SRT/VTT import/export, and language-specific variants.
- Existing renderer safe-area and line-wrap helpers remain the rendering authority.
- Keep captions as an editable track; burned-in captions are a render option, not the only stored representation.

### TTS/dubbing adapter
Input: text, BCP-47 language, voice/model ID, speaking rate, optional authorized voice reference, target duration and project revision.
Output: private audio asset, duration, sample rate/channels, model/voice provenance, generated-at metadata and warnings.
- Persist one generated audio asset per segment or coherent phrase; align it to the audio track using explicit start/end.
- Keep original speech, dubbed speech, music and SFX as separate tracks. Mixing is performed by the existing render pipeline.
- Voice cloning is disabled unless the speaker has explicitly consented and provenance is recorded. No cloning of public figures or third parties without authorization.
- Preserve the existing voice-preview endpoint during the spike; compare it against local Qwen3-TTS before changing default behavior.

## 6. Dependency and licensing gates

1. Pin exact package versions and commit hashes; vendor only when required and keep upstream notices.
2. Generate an SBOM for direct and transitive dependencies; verify all model weights, tokenizer assets, voices and datasets independently of the source-code license.
3. Do not embed AGPL/GPL components in the hosted proprietary product without explicit legal acceptance. Keep Ektie, Shotcut, langswap and pyvideotrans as external references only.
4. OpenCut is MIT but its upstream README says the project is being rewritten; do not depend on its future Editor API or assume the rewrite is ready. Classic is a separate codebase and must be audited independently.
5. `@xzdarcy/react-timeline-editor` is a MIT React timeline component. Its API shape and package age/maintenance, dependency tree, React peer compatibility, keyboard accessibility, touch behavior and rendering performance require a spike before adoption.
6. `wavesurfer.js` is BSD-3-Clause; include notices and use only where waveform/regions add value.
7. WhisperX is BSD-2-Clause and its current package metadata allows Python `>=3.10,<3.14`; it is compatible with Python 3.13 at the metadata level, but native PyTorch/CUDA wheels and the exact host still need smoke tests.
8. Qwen3-TTS is Apache-2.0 and package metadata lists Python 3.13, while upstream setup recommends a fresh Python 3.12 environment. Use an isolated environment and prove CUDA/CPU dependencies before adoption.
9. sherpa-onnx is Apache-2.0; each downloaded model/voice still needs its own license and language coverage check.
10. Verify the exact FFmpeg build configuration, enabled codecs, redistribution obligations and relevant patent exposure. Do not bundle unknown codec builds.

## 7. Parallel implementation lanes and gates

| Lane | Deliverable | Can proceed in parallel after |
|---|---|---|
| A — schema/storage | Full migration/API/asset audit; project/revision/cue/audio contracts | Immediate |
| B — frontend | Timeline island spike, native video preview, media bin, NEXUS command adapter, responsive editor | Contract v1 draft |
| C — ASR | WhisperX isolated Windows/GPU/CPU benchmark, KO/EN/JA alignment report | Asset/task contract |
| D — TTS | Qwen3-TTS isolated benchmark; compare existing voice preview; consent/provenance tests | Asset/task contract |
| E — render | Timeline-to-existing-FFmpeg/MoviePy adapter and deterministic render fixtures | Timeline contract |
| F — localization/QA | KO/EN/JA catalogs, UI coverage, Playwright interaction/responsive/accessibility tests | UI surface and contract draft |

Integration gates:
- G0: schema inventory and current route contracts complete; no duplicate API/table.
- G1: contract validation, revision conflict and workspace RLS tests pass.
- G2: frontend edits persist/reopen exactly; undo/redo and stale revision behavior pass.
- G3: ASR outputs editable cues; SRT/VTT round-trip tests pass.
- G4: TTS creates private, correctly attributed audio assets; KO/EN/JA quality thresholds pass.
- G5: one canonical project revision renders to a decodable MP4; preview/render timing and audio sync agree.
- G6: human review required, approval remains mandatory, YouTube private-by-default remains intact.
- G7: desktop/tablet/mobile/foldable acceptance and exact-SHA CI pass; only then request Preview deployment.

## 8. Proof-of-fit acceptance criteria

- No production migration, live write, worker activation, public publish, paid service or Production deployment without explicit approval.
- Windows 11 + Python 3.13 main environment remains unchanged; model workers use isolated venv/container environments.
- Test 9:16, 16:9 and 1:1; 30-minute project; multiple video/audio/caption tracks; 100+ clips; undo/redo; save/reopen; stale concurrent editor; cancel/retry.
- Test desktop keyboard and pointer, tablet touch, mobile and foldable widths/orientations.
- ASR: representative creator speech in Korean, English and Japanese; WER/CER, timestamp drift, proper nouns, numerals and code-switching.
- TTS: naturalness, pronunciation, voice consistency, duration fit, segment regeneration, silence and clipping; model and voice provenance.
- Render: output decodes; exact dimensions/FPS/duration/audio streams; A/V sync; no stale revision; idempotent retry; cancellation and temp-file cleanup.
- Security: cross-workspace asset/project denial, no client filesystem paths, scoped worker credentials, short-lived URLs and audit events.
- Localization: no untranslated user-facing strings in editor, errors, validation, empty states, loading and confirmation dialogs.

## 9. Explicit non-goals

- No wholesale replacement of NEXUS dashboard or hosted job lifecycle.
- No full OpenCut application iframe/white-label embedding.
- No AGPL/GPL code copied into the product.
- No direct browser-side model inference or large FFmpeg.wasm export in the initial release.
- No assumption that a hosted GPU exists for free.
- No claim that any candidate is integrated until the dependency spike, exact-SHA CI and real media acceptance all pass.
