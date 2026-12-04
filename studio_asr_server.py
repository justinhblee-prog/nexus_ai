"""Loopback-only optional WhisperX HTTP bridge for the NEXUS Studio browser UI."""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from studio_asr import StudioASRError, transcribe_with_whisperx

MAX_UPLOAD_BYTES = 100 * 1024 * 1024
MAX_WAVEFORM_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_WAVEFORM_DURATION_SECONDS = 600
WAVEFORM_WIDTH = 1200
WAVEFORM_HEIGHT = 80
AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".aac", ".flac"}
ALLOWED_EXTENSIONS = {".mp4", ".mov", ".m4v", ".webm", ".mp3", ".wav", ".m4a", ".aac", ".flac"}
DEFAULT_ORIGINS = {"http://127.0.0.1:8502", "http://localhost:8502", "http://127.0.0.1:28502", "http://localhost:28502"}
ALLOWED_ORIGINS = DEFAULT_ORIGINS | {item.strip().rstrip("/") for item in os.getenv("NEXUS_ASR_ALLOWED_ORIGINS", "").split(",") if item.strip().startswith("https://")}

app = FastAPI(title="NEXUS Local ASR", docs_url=None, redoc_url=None)
app.add_middleware(CORSMiddleware, allow_origins=sorted(ALLOWED_ORIGINS), allow_methods=["GET", "POST", "OPTIONS"], allow_headers=["Content-Type"])


@app.middleware("http")
async def loopback_origin_guard(request, call_next):
    host = (request.url.hostname or "").lower()
    if host not in {"127.0.0.1", "localhost", "::1"}:
        return JSONResponse(status_code=403, content={"detail": "Loopback host only"})
    origin = request.headers.get("origin")
    if request.method not in {"GET", "HEAD", "OPTIONS"} and origin and origin not in ALLOWED_ORIGINS:
        return JSONResponse(status_code=403, content={"detail": "Origin not allowed"})
    response = await call_next(request)
    if origin in ALLOWED_ORIGINS and request.headers.get("access-control-request-private-network") == "true":
        response.headers["Access-Control-Allow-Private-Network"] = "true"
    return response


@app.get("/health")
def health():
    return {"ok": True, "service": "nexus-local-asr", "languages": ["ko", "en", "ja"]}


@app.post("/waveform")
async def waveform(file: UploadFile = File(...)):
    """Create a small waveform preview with bounded local FFmpeg processing."""
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in AUDIO_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Waveform preview supports audio files only")
    content = await file.read(MAX_WAVEFORM_UPLOAD_BYTES + 1)
    if not content or len(content) > MAX_WAVEFORM_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Waveform upload must be between 1 byte and 25 MB")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise HTTPException(status_code=503, detail="Local FFmpeg is unavailable")
    try:
        with tempfile.TemporaryDirectory(prefix="nexus-waveform-") as folder:
            source = Path(folder) / f"source{suffix}"
            output = Path(folder) / "waveform.png"
            source.write_bytes(content)
            result = subprocess.run(
                [
                    ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-threads", "2", "-filter_complex_threads", "2",
                    "-t", str(MAX_WAVEFORM_DURATION_SECONDS), "-i", str(source),
                    "-filter_complex",
                    f"showwavespic=s={WAVEFORM_WIDTH}x{WAVEFORM_HEIGHT}:colors=0x5D9CFF",
                    "-frames:v", "1", str(output),
                ],
                capture_output=True,
                timeout=45,
                check=False,
            )
            if result.returncode != 0 or not output.is_file():
                raise HTTPException(status_code=422, detail="Unable to decode audio for waveform preview")
            image_bytes = output.read_bytes()
            if not image_bytes or len(image_bytes) > 1024 * 1024:
                raise HTTPException(status_code=422, detail="Waveform preview output is invalid")
            return {
                "waveform_png_base64": base64.b64encode(image_bytes).decode("ascii"),
                "width": WAVEFORM_WIDTH,
                "height": WAVEFORM_HEIGHT,
                "duration_limit_seconds": MAX_WAVEFORM_DURATION_SECONDS,
            }
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(status_code=503, detail="Waveform processing exceeded its 45 second limit") from exc
    except OSError as exc:
        raise HTTPException(status_code=503, detail="Local waveform processing is unavailable") from exc


@app.post("/transcribe")
async def transcribe(file: UploadFile = File(...), language: str = Form("ko"), model_size: str = Form("base"), device: str = Form("auto")):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Unsupported audio/video file extension")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if not content or len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="ASR upload must be between 1 byte and 100 MB")
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(prefix="nexus-asr-", suffix=suffix, delete=False) as handle:
            handle.write(content)
            temp_path = handle.name
        return transcribe_with_whisperx(temp_path, language=language, model_size=model_size, device=device)
    except StudioASRError as exc:
        message = str(exc)
        status = 422 if message.startswith("unsupported_") else 503
        raise HTTPException(status_code=status, detail=message) from exc
    finally:
        if temp_path and os.path.isfile(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("NEXUS_ASR_PORT", "8765")))
