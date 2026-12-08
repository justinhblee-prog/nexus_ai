# NEXUS Studio timeline editor guide

## Open a project

Open a queued job in the workspace job list and choose **타임라인 편집**. The editor creates a versioned project for that job. Once rendering has been handed off, the project is read-only; source assets and prior revisions are retained.

## Media tracks

- Upload MP4 video, PNG/JPEG images, MP3/WAV audio. Each file is limited to 100 MB.
- Files are stored in the existing private workspace bucket. The browser receives only short-lived signed preview URLs.
- The timeline shows video, image, and audio clips. Drag a clip to move it; set timeline start and source in/out values to move or trim precisely; split at a source timestamp or delete a clip.
- Individual source clips can be previewed without making the bucket public.
- The render worker accepts up to 32 unique referenced assets / 500 MB combined per job.

## Subtitle tracks

- KO, EN, and JA subtitle tracks are independent. Subtitle imports are limited to 2 MB and 3,000 cues per project; invalid timestamp ranges and cues beyond the project duration are rejected before replacing the active track. Select a language track, add or edit cue text and millisecond start/end times, or import an SRT/WebVTT file.
- Empty or whitespace-only cue text is rejected by the canonical project validator; remove the cue or enter text before saving.
- Export the selected track as SRT or WebVTT.
- A local WhisperX service can generate timed cues from a local audio/video file. See [NEXUS local ASR worker](NEXUS_LOCAL_ASR_WORKER.md). The source file is sent to the loopback service, not to the hosted API.

## Save and render

- Project saves use optimistic revisions; stale writes return a conflict rather than overwriting newer edits.
- **실행 취소 / 다시 실행** controls restore the prior/current editor-session snapshot through the revision-safe API. Every restore is appended as a new immutable revision; stale concurrent edits return a conflict. The session undo/redo stack resets when a project is reopened.
- **Saved version history** lists the latest 100 immutable revisions, including timestamps. Select any earlier revision and restore it; the restore is appended as a new revision, and the current version is placed on the session undo stack so the restore itself can be undone.
- Editing is limited to queued jobs. The render worker loads the saved project revision and its workspace-owned assets, then composes the timeline into MP4 using the existing FFmpeg/MoviePy pipeline.
- Background music and source-video audio remain mixed with narration. An explicitly language-tagged dub track suppresses the default script narration for that locale, preventing double voices.
- Enter a reviewed KO / EN / JA translation in **다국어 AI 더빙 트랙 생성**. Choose the existing Edge TTS server voice or the optional **로컬 Qwen3-TTS** engine. Qwen runs only through the user's loopback service at 127.0.0.1:8766; it uses built-in language-specific voices and returns WAV. The editor splits the script into bounded sentence segments, saves each segment as a private workspace audio asset, and places the segments sequentially on the same language-tagged audio track. Setup is documented in [NEXUS local TTS worker](NEXUS_LOCAL_TTS_WORKER.md).
- Each generated voice segment also creates a timed subtitle cue aligned to its audio segment. The selected dub locale is stored in the versioned project. Rendering uses only that locale's dub track and subtitle track; other language dubs remain in the project for later exports. This does not automatically translate the script: provide a reviewed translation for each language.
- The selected subtitle language is rendered as timed overlays. Review and correct cues before saving.
- The saved project `render_language` selects the matching localized audio and caption tracks when no per-render override is supplied. Regional tags such as `ja-JP` and `en-US` resolve to the supported base language. If multiple localized audio tracks exist without a selected render language, rendering is rejected instead of mixing languages.

## Current limits

- 12 tracks, 128 media clips, 3,000 subtitle cues, 10-minute timeline duration.
- Maximum frame size 7680×4320 and frame rate 120 FPS.
- Advanced waveform editing, transitions/keyframes, and full workspace-wide KO/EN/JA UI translation are not yet included.
