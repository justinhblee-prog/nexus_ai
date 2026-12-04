"""Loopback-only optional Qwen3-TTS HTTP bridge for the NEXUS Studio browser UI."""
from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from studio_tts import (
    DEFAULT_MODEL_ID,
    SUPPORTED_LANGUAGES,
    StudioTTSError,
    qwen_model_loaded,
    synthesize_qwen3_tts,
)
from studio_translation import StudioTranslationError, translate_script_local

DEFAULT_ORIGINS = {
    "http://127.0.0.1:8502",
    "http://localhost:8502",
    "http://127.0.0.1:28502",
    "http://localhost:28502",
}
ALLOWED_ORIGINS = DEFAULT_ORIGINS | {
    item.strip().rstrip("/")
    for item in os.getenv("NEXUS_TTS_ALLOWED_ORIGINS", "").split(",")
    if item.strip().startswith("https://")
}

app = FastAPI(title="NEXUS Local TTS", docs_url=None, redoc_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(ALLOWED_ORIGINS),
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


class SynthesizeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=450)
    language: str = Field(pattern="^(ko|en|ja)$")
    speaker: str | None = Field(default=None, max_length=32)


class TranslateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    source_language: str = Field(pattern="^(ko|en|ja)$")
    target_language: str = Field(pattern="^(ko|en|ja)$")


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
    return {
        "ok": True,
        "service": "nexus-local-tts",
        "engine": "qwen3-tts",
        "model": os.getenv("NEXUS_QWEN_TTS_MODEL", DEFAULT_MODEL_ID),
        "model_loaded": qwen_model_loaded(),
        "languages": list(SUPPORTED_LANGUAGES),
    }


@app.post("/translate")
def translate(req: TranslateRequest):
    try:
        translation = translate_script_local(
            req.text,
            source_language=req.source_language,
            target_language=req.target_language,
        )
    except StudioTranslationError as exc:
        message = str(exc)
        status = 422 if message.startswith(("unsupported_", "translation_text_", "invalid_")) else 503
        raise HTTPException(status_code=status, detail=message) from exc
    return {
        "translation": translation,
        "source_language": req.source_language,
        "target_language": req.target_language,
    }


@app.post("/synthesize")
def synthesize(req: SynthesizeRequest):
    try:
        result = synthesize_qwen3_tts(
            req.text,
            language=req.language,
            speaker=req.speaker,
        )
    except StudioTTSError as exc:
        message = str(exc)
        status = 422 if message.startswith("unsupported_") or message.startswith("tts_text_") else 503
        raise HTTPException(status_code=status, detail=message) from exc
    return Response(
        content=result["audio"],
        media_type=result["content_type"],
        headers={
            "X-Audio-Sample-Rate": str(result["sample_rate"]),
            "X-TTS-Language": result["language"],
            "X-TTS-Speaker": result["speaker"],
        },
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("NEXUS_TTS_PORT", "8766")))
