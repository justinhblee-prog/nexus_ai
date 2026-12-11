# NEXUS Studio local speech services (optional)

These helpers run only on the user's PC. They are **not** imported by the Vercel/serverless runtime and do not activate hosted workers.

## Services

| Service | Local address | Purpose |
|---|---|---|
| WhisperX ASR | `http://127.0.0.1:8765` | Local speech recognition and timestamped KO/EN/JA subtitle cues |
| Qwen3-TTS | `http://127.0.0.1:8766` | Local multilingual speech generation for the Studio dubbing track |

Both bind to `127.0.0.1` only. The browser UI uses these loopback endpoints when the corresponding local engine is selected. Source media is uploaded to the local ASR process for transcription; the ASR server bounds uploads to 100 MB and removes its temporary file. Qwen3-TTS loads its model only when synthesis is requested; the health endpoint does not download model weights.

## Install optional dependencies

Run from the repository root. Use separate Python environments if WhisperX and Qwen3-TTS require different PyTorch builds.

```powershell
# In the Python environment chosen for WhisperX:
python -m pip install -r requirements-asr.txt

# In the Python environment chosen for Qwen3-TTS:
# Install a PyTorch wheel compatible with the local CPU/CUDA driver first.
python -m pip install -r requirements-tts.txt
```

The optional dependency files are deliberately separate from `requirements.txt`; do not install either into the hosted Vercel build.

## Start the services

Open one PowerShell window per service, from the repository root:

```powershell
python studio_asr_server.py
```

```powershell
python studio_tts_server.py
```

The default ports are 8765 (ASR) and 8766 (TTS). Override them with `NEXUS_ASR_PORT` or `NEXUS_TTS_PORT`.

Check readiness:

```powershell
Invoke-RestMethod http://127.0.0.1:8765/health
Invoke-RestMethod http://127.0.0.1:8766/health
```

For local NEXUS at `http://127.0.0.1:28502`, the default CORS allowlist already includes the local origin. When using the Vercel branch Preview, explicitly allow that exact origin in both processes before starting them:

```powershell
$env:NEXUS_ASR_ALLOWED_ORIGINS = "https://neural-network-git-integration-nexus-co-e5b632-justinhblee-9540.vercel.app"
$env:NEXUS_TTS_ALLOWED_ORIGINS = "https://neural-network-git-integration-nexus-co-e5b632-justinhblee-9540.vercel.app"
```

Do not use a wildcard origin. The servers reject non-loopback Host values and unapproved browser origins, and handle the browser's Private Network Access preflight only for allowlisted origins.

## Studio usage

- In AI Content Studio, choose **로컬 WhisperX 자동 자막** to transcribe a local audio/video file. Supported languages are Korean, English, and Japanese; model sizes are Base, Small, and Medium in the current UI.
- Choose **로컬 Qwen3-TTS · 내 PC** in the dubbing engine selector to generate a KO/EN/JA audio track. The built-in voices are Sohee, Ryan/Aiden, and Ono_Anna.
- Generated audio is uploaded to the authenticated workspace/job's private Studio asset endpoint and saved into the revisioned project timeline. It is not published.
- The renderer includes Noto CJK fonts so Japanese captions can be rendered in the production image.

## Local model acceptance

The optional smoke benchmark generates short KO/EN/JA WAV samples and a JSON report. It requires an explicit acknowledgement because the first call may download model weights:

```powershell
python scripts/smoke_local_tts.py --allow-model-download --device auto
```

If model weights are already cached, the flag is still an explicit acknowledgement for running the benchmark. No model is downloaded by server startup or the health endpoint.

## Safety and operating boundary

- No paid API is used by these local services.
- No hosted worker, collector, database migration, or provider publishing is started by them.
- Local ASR/TTS processes are opt-in and must be started manually.
- YouTube remains private-first and requires the separate human approval workflow.
