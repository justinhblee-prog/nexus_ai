# NEXUS local Qwen3-TTS worker (optional)

## Decision

Use the upstream Qwen3-TTS 12Hz 0.6B CustomVoice checkpoint as the first local TTS quality spike. It supports Korean, English and Japanese with built-in speakers:
- Korean: `Sohee`
- English: `Ryan` or `Aiden`
- Japanese: `Ono_Anna`

The upstream code and selected 0.6B CustomVoice model card declare Apache-2.0. The published checkpoint is about 2.5 GB, so it is downloaded only on first local model load. The 1.7B model is not the default. This worker uses built-in voices only; voice cloning is not exposed.

## Isolated install

Keep Qwen, PyTorch, Transformers and model weights out of the NEXUS hosted/serverless environment. Use a separate environment. Upstream recommends Python 3.12; its package metadata also declares Python 3.13 support, but validate the local CUDA/PyTorch combination before relying on 3.13.

1. Create a dedicated environment:
   ```powershell
   py -3.12 -m venv .venv-tts
   .\.venv-tts\Scripts\Activate.ps1
   ```
2. Install a PyTorch wheel matching the installed NVIDIA driver/CUDA runtime from the official PyTorch selector. For CPU-only use, install the CPU wheel. Do not install a guessed CUDA build.
3. Install the optional TTS requirements:
   ```powershell
   python -m pip install -r requirements-tts.txt
   ```
4. Allow the exact active NEXUS Preview origin (or the local workspace origin) and start the loopback service:
   ```powershell
   $env:NEXUS_TTS_ALLOWED_ORIGINS="https://YOUR-ACTIVE-PREVIEW.vercel.app"
   python studio_tts_server.py
   ```
5. Check `http://127.0.0.1:8766/health`. The first synthesis downloads the model and tokenizer into the local Hugging Face cache. Subsequent requests reuse the in-memory model.

The service listens only on `127.0.0.1`; do not expose port 8766 on a LAN or public interface. Browser requests are restricted to configured NEXUS origins. Set `NEXUS_QWEN_TTS_DEVICE=auto|cuda|cpu` to choose the runtime. CPU mode is a compatibility fallback and may be slow. In `auto` mode, CUDA is selected only when at least 4096 MiB of free VRAM is reported; a failed memory query or lower free memory selects CPU before loading the model. Tune this guard with `NEXUS_QWEN_TTS_MIN_FREE_VRAM_MB` (bounded to 512–32768 MiB). Explicit `cuda` intentionally bypasses the free-memory guard and should be used only when you have checked available VRAM; it can still fail with CUDA out-of-memory.

## Local acceptance benchmark

After the isolated environment is installed and the worker is running, run this explicit benchmark from the repository root in the same local TTS environment:

```powershell
python scripts/smoke_local_tts.py --allow-model-download --device auto
```

The flag explicitly acknowledges that the first uncached run may download the 0.6B checkpoint and tokenizer. The script generates original Korean, English and Japanese samples twice, validates mono 16-bit WAV output, records first-call and warm in-process latency per language (the first uncached call includes model loading), and writes `output/local-tts-smoke/benchmark-report.json` with sample rates, durations, file sizes and available CUDA peak-memory measurements. Keep generated audio and reports local; do not commit model weights or sample files.

Acceptance is not inferred from a successful HTTP health response: all three WAV files must be non-empty and playable, language pronunciation must be reviewed, and GPU/CPU memory and latency must be measured on the target PC. Repeat after the first run to compare warm generation times.

## API contract

- `GET /health`: reports service/model state without loading weights.
- `POST /synthesize`: JSON `{ "text": "...", "language": "ko|en|ja", "speaker": "Sohee|Ryan|Aiden|Ono_Anna" }`; returns mono 16-bit PCM WAV.
- Each segment is limited to 450 characters and generated audio to 60 seconds. The existing Studio flow splits text into bounded segments, then uploads returned WAV files to the existing private workspace asset bucket and stores the clips in the same versioned project timeline.

## Integration boundaries

- Edge TTS remains the default/hosted fallback; Qwen is explicitly selected and runs only on the user's PC.
- No hosted TTS endpoint, new database table, new asset bucket, new job API, or paid service is added.
- The browser uploads generated audio only through the existing authenticated workspace storage path. Source text is sent to localhost, not to a new hosted speech provider.
- Voice cloning is not included. If introduced later, require explicit speaker authorization, provenance and revocation controls.
- Model weights are not committed to Git and are not downloaded by CI.

## Verification status

- Adapter contract and WAV packaging are covered with a fake model in unit tests.
- Real audio quality, GPU memory, latency and pronunciation on the target PC remain hardware acceptance tests; no model download or local inference is performed by CI.
