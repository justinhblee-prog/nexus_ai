# NEXUS local ASR worker (optional)

This is a local-only transcription path. It does not add WhisperX, PyTorch, model weights, or a GPU dependency to the hosted Python API or Cloudflare Worker runtime.

## Install in an isolated environment

1. Create a separate virtual environment for ASR so the hosted API and render worker remain lightweight.
2. Install the PyTorch build that matches the local NVIDIA driver/CUDA runtime (or use CPU-only PyTorch).
3. Install `requirements-asr.txt`.
4. Keep model caches on a local disk with enough free space. No model is downloaded until the first transcription.

Example:

```powershell
py -3.13 -m venv .venv-asr
.\.venv-asr\Scripts\Activate.ps1
# Install the matching PyTorch CUDA/CPU wheel using the official PyTorch selector.
python -m pip install -r requirements-asr.txt
$env:NEXUS_ASR_ALLOWED_ORIGINS="https://YOUR-CLOUDFLARE-APP-ORIGIN"
python studio_asr_server.py
# Or use the standalone CLI:
python studio_asr_cli.py --input .\media\source.mp4 --language ko --model base --device cuda --format vtt
```

Use `--device cpu` when CUDA is unavailable. `--model tiny|base|small|medium|large-v3` trades latency, memory, and recognition quality. Start with `base` and benchmark Korean, English, and Japanese samples before selecting a production default.

## Studio handoff

The loopback server listens only on `127.0.0.1:8765`. Set the exact active Cloudflare Preview or Production app origin in `NEXUS_ASR_ALLOWED_ORIGINS` before starting the service. Use only the origin (scheme + host), with no path or trailing slash; do not use a Vercel origin or wildcard. The browser may ask permission to access localhost/private-network resources; allow it only when you intend to use this local ASR bridge. In Studio, choose a local source file, select the subtitle language and model, then use **로컬 WhisperX 자동 자막**. The browser sends the file to localhost only; the service returns timed cues and Studio saves them as a new project revision. If the local service is not running, use the CLI to write SRT/WebVTT and import it with **SRT/VTT 가져오기**. Review and correct the transcript before rendering.

WhisperX alignment is attempted when a compatible alignment model exists. If a language/model pair has no compatible aligner, the adapter preserves Whisper segment-level timestamps and marks `alignment_used=false`. Japanese alignment quality must be verified against real samples before relying on word-level timing.

## Security and licensing

- This adapter is opt-in and runs only where the user starts the local CLI. It does not send source media to an NEXUS hosted endpoint.
- Speaker diarization is deliberately not enabled; no pyannote token or speaker identity data is required.
- WhisperX's code license does not automatically cover every ASR/alignment model, tokenizer, dataset, or downloaded weight. Verify each model's license and commercial-use terms independently before shipping.
- No paid API or paid infrastructure is required. Keep model caches local and do not commit model weights or source media.
