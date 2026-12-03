# NEXUS Studio — Open-source component assessment

Checked: 2026-12-03
Target: self-hosted/free-first NEXUS Studio Pro; no paid API or infrastructure assumptions.
This is a desk-research shortlist, not yet a dependency approval or compatibility test. Re-check each repository's exact LICENSE file, model-weight license, voice/dataset license, transitive dependencies and patent/codec obligations before bundling or deployment.

## Executive decision

Use a **composable stack**, not a wholesale replacement of NEXUS:
- Keep existing NEXUS hosted job APIs, workspace authorization, private assets, render worker, FFmpeg/MoviePy renderer, subtitle layout helpers, review/approval and private-by-default publishing.
- Evaluate a reusable timeline UI component only after an isolated integration spike. The strongest feature-complete candidate found is AGPL-3.0, which creates network-copyleft obligations; the more permissive MIT OpenCut is currently a much smaller editor and is in an architectural rewrite.
- Add ASR and TTS behind adapters so engines can be swapped by language/device without changing project contracts.
- Prefer Apache-2.0 / MIT / BSD components where feature quality permits. Avoid non-commercial model weights and GPL/AGPL code in the proprietary hosted product unless the project explicitly accepts the obligations.

## Candidate matrix

| Area | Candidate | License / evidence | Fit | Decision |
|---|---|---|---|---|
| Browser editor / timeline | OpenCut (opencutvideo/Opencut) | MIT; browser editor, Rust→WASM; import, trim, playback and export | Good technology/UX reference; current public feature set is basic trim/export, not yet the full multi-track NLE required. Main repository says rewrite is underway; classic version is separate | Spike only; do not assume production-ready multi-track editor |
| React multi-track timeline | Ektie react-video-timeline-editor | AGPL-3.0; multi-track clips, trim/split/move, undo/redo, captions, JSON project model; no encoder/backend | Closest functional match for an embedded React timeline; AGPL network-service source disclosure risk | Do not embed in NEXUS unless legal review explicitly accepts AGPL or a clean-room alternative is built |
| Desktop editor reference | Shotcut / MLT | Shotcut GPL-3.0; MLT LGPL-2.1 | Mature editing concepts and rendering framework, but Shotcut is a desktop Qt application, not a drop-in React component | Use as UX/format reference; do not embed Shotcut code |
| Timeline/render UI reference | imrob-dev/OpenCut | Repository describes React timeline, command model, Remotion Player and FFmpeg export | Interesting architecture reference; independently verify project maturity, ownership and every dependency/license before use | Research reference only |
| Existing render backend | FFmpeg + current NEXUS MoviePy/FFmpeg path | FFmpeg LGPL/GPL build-dependent; MoviePy MIT | NEXUS already has a working renderer and worker; replacing it adds risk without solving the missing editable timeline | Keep and extend; verify exact FFmpeg build flags/codecs |
| Programmatic video composition | Remotion | Source-available, **not OSI open source**; free license only for individuals/orgs up to 3 people, otherwise paid company license; $0.01/render and $100/month minimum for Automators | Strong React composition/player, but not compatible with free-only assumption for a larger company | Do not select as production dependency unless eligibility is proven and approved |
| Speech-to-text / alignment | WhisperX | BSD-2-Clause; word timestamps and diarization; based on faster-whisper + alignment | Strong candidate for timestamped editable subtitles; validate KO/EN/JA model alignment and GPU/CPU install matrix | First ASR integration spike |
| Offline speech toolkit | sherpa-onnx | Apache-2.0; offline ASR/TTS/diarization/VAD/source separation, Windows/Linux and multiple runtimes | Useful lightweight/local fallback and device portability | Secondary ASR/TTS adapter candidate |
| TTS | Qwen3-TTS 12Hz 0.6B CustomVoice | Apache-2.0 repository and model card; 10 languages including KO/EN/JA; built-in Sohee/Ryan/Ono_Anna voices; ~2.5 GB model assets | Strong multilingual fit; local GPU/CPU quality and latency still require target-PC measurement | Optional loopback adapter and Studio engine selector implemented; no model weights bundled or downloaded by CI; no voice cloning |
| Lightweight TTS | Kokoro-82M | Apache-2.0 code/weights per current license comparison | Smaller deployment candidate, but verify Korean/Japanese voice coverage and pronunciation quality before adoption | Benchmark alternative |
| TTS fallback | Piper (OHF-Voice/piper1-gpl) | Current maintained codebase GPL-3.0-or-later; each voice has its own dataset license | Offline CPU-friendly option; copyleft and voice-specific terms need review | Optional external/local engine, not bundled by default |
| Integrated dubbing reference | Voxa | Project states MIT; orchestrates Whisper, translators and multiple TTS engines; local CLI/Windows/Docker | Useful workflow and timing design reference. Some default endpoints are unofficial; engine/model licenses vary; not a production-ready NEXUS backend | Inspect algorithms only; build NEXUS-owned adapters |
| Integrated dubbing reference | langswap | AGPL-3.0; ASR→translation→TTS→dub/subtitles, local GPU | Feature-complete reference but AGPL and model-license dependencies | Do not embed |
| Integrated dubbing reference | pyvideotrans | GPL-3.0; local translation/dubbing toolkit; project labels itself free non-commercial | Broad engine coverage, but license and non-commercial project disclaimer conflict with paid SaaS | Do not use in commercial product |
| Integrated dubbing reference | dubbing-tool | MIT application; pipeline uses WhisperX + NLLB-200 + XTTS-v2; Python 3.12 requirement | Useful orchestration example, but NLLB/XTTS model licenses and Python compatibility make its default stack unsuitable as-is | Reuse concepts only; replace restricted models |
| Subtitle editing | Existing NEXUS subtitle layout + WhisperX output + own cue editor | Existing safe-area/layout helpers; WhisperX timestamps | Existing renderer already burns captions, but no independently editable cue model or SRT/VTT lifecycle was found | Implement NEXUS-owned cue model/editor; add SRT/VTT parser/exporter |

## Proposed free-first technical stack

1. **Editor UX:** NEXUS-owned React editor shell + versioned timeline document. Prototype OpenCut MIT integration for media import/trim/export; evaluate AGPL React timeline only in a throwaway sandbox, not the product branch.
2. **Timeline model:** NEXUS-owned immutable JSON document with video/image/audio/caption tracks, source in/out, timeline position, z-order, transforms, transitions and per-clip metadata. Persist revisions separately from job settings.
3. **Preview/export:** keep existing FFmpeg/MoviePy renderer and hosted worker; build an adapter that converts the versioned timeline document into render instructions. Preview and final render must consume the same document.
4. **ASR:** WhisperX first; sherpa-onnx fallback for local/offline or constrained deployment. Store word/segment timestamps, language, confidence and speaker IDs where available.
5. **Subtitles:** NEXUS-owned cue editor with SRT/VTT import/export, cue splitting/merging, timing drag, style/safe-area preview, language variants and burn-in via existing layout helpers.
6. **TTS/dubbing:** the optional Qwen3-TTS 0.6B CustomVoice loopback adapter is implemented as a local-only engine; retain Edge TTS as the hosted default. Benchmark Kokoro as a smaller-model alternative only if memory/latency requires it. Keep source dialogue, dubbed speech, music and SFX as separate tracks. Voice cloning is not exposed; any future implementation requires explicit speaker consent and provenance.
7. **Translation:** evaluate existing local Ollama path and a permissively licensed model. Do not assume NLLB-200 is commercially usable; verify model license before use.
8. **No paid services:** do not add hosted speech/translation/render APIs, paid SaaS, Remotion company licensing or new cloud GPU assumptions.

## Required proof-of-fit tests before selecting dependencies

- Windows 11 + Python 3.13 / existing NEXUS Python environment: install/import smoke tests. Some dubbing examples require Python 3.12, so do not downgrade the main app environment without isolation.
- GPU and CPU fallback: VRAM peak, RAM peak, real-time factor, first-run model download size, repeat-run latency.
- Korean, English, Japanese: WER/CER on representative creator speech; word timing drift; names/numbers/code-switching; punctuation and subtitle line breaks.
- TTS: naturalness, pronunciation, speaker consistency, duration fit, segment retry, silence handling, voice consent and model license.
- Editor: 9:16 / 16:9 / 1:1, multi-track sync, trim/split/reorder, undo/redo, autosave/reopen, 30-minute project, large source assets, browser memory pressure, touch/foldable layouts.
- Render: output decodes; dimensions/FPS/duration/audio streams correct; no drift; retry/idempotency; cancellation and cleanup; artifact can be downloaded and re-opened.
- License: preserve notices; inventory transitive licenses; model weights and each voice dataset are separate checks; verify FFmpeg codec build and patent obligations.

## Implementation order

A. Stage 1 contract: versioned timeline/project, asset references, subtitle cue and audio segment schemas.
B. Parallel spikes: frontend timeline candidates; WhisperX ASR; local Qwen3-TTS adapter contract; Kokoro benchmark if required; FFmpeg timeline adapter.
C. Select only components passing license and compatibility gates.
D. Integrate behind existing hosted job/asset/approval APIs; no duplicate job/render APIs.
E. Exact-SHA integration tests and real MP4 evidence before marking complete.

## Source links

- OpenCut MIT: https://github.com/opencutvideo/Opencut
- Ektie React timeline (AGPL-3.0): https://github.com/Ektie/react-video-timeline-editor
- Shotcut (GPL-3.0): https://github.com/mltframework/shotcut
- WhisperX (BSD-2-Clause): https://github.com/m-bain/whisperX
- sherpa-onnx (Apache-2.0): https://github.com/k2-fsa/sherpa-onnx
- Qwen3-TTS (Apache-2.0): https://github.com/QwenLM/Qwen3-TTS
- Voxa (MIT, engine-specific terms apply): https://github.com/akshinmrv/Voxa
- langswap (AGPL-3.0): https://github.com/langswap-app/langswap
- pyvideotrans (GPL-3.0): https://github.com/wtrg/pyvideotrans
- Remotion license: https://www.remotion.dev/docs/license/faq
- FFmpeg legal: https://ffmpeg.org/legal.html
