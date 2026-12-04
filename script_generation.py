"""Local Ollama-first script generation for NEXUS Shorts (no API key required)."""

import json
import os
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

from script_templates import normalize_script_payload


def generate_local_script(channel_name, persona, topic, opener=urlopen, strict=False, source_context=None):
    """Generate a structured script through the local Ollama HTTP API."""
    base_url = os.getenv("NEXUS_OLLAMA_BASE_URL", "http://127.0.0.1:11434").strip().rstrip("/")
    model = os.getenv("NEXUS_OLLAMA_MODEL", "qwen2.5-coder:7b").strip()
    try:
        timeout = float(os.getenv("NEXUS_OLLAMA_TIMEOUT_SECONDS", "90"))
    except (TypeError, ValueError):
        timeout = 90.0
    timeout = min(max(timeout, 10.0), 300.0)
    parsed_url = urlsplit(base_url)
    if parsed_url.scheme != "http" or parsed_url.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("NEXUS_OLLAMA_BASE_URL must point to a local HTTP Ollama service")
    if not model or len(model) > 128:
        raise ValueError("NEXUS_OLLAMA_MODEL must contain 1 to 128 characters")

    system_prompt = (
        f"당신은 {channel_name} 채널의 {persona} 페르소나를 담당하는 한국어 쇼츠 작가입니다. "
        "주어진 주제만 사용해 약 30초 분량의 독창적인 대본을 작성하세요. "
        "과장된 사실이나 확인되지 않은 주장을 만들지 말고, 확인이 필요한 내용은 단정하지 마세요. "
        "JSON 객체만 반환하세요. 형식은 title(문자열), image_prompt(문자열), "
        "sentences(4~8개의 짧은 한국어 문장 배열)입니다."
    )
    source_text = ""
    if isinstance(source_context, dict):
        source_text = (
            "\n\n[검토 가능한 원문 자료]\n"
            f"제목: {str(source_context.get('title') or '')[:500]}\n"
            f"URL: {str(source_context.get('url') or '')[:2048]}\n"
            f"발췌: {str(source_context.get('excerpt') or '')[:4000]}\n"
            "작성 규칙: 위 발췌에서 확인할 수 있는 내용만 사실처럼 서술하세요. "
            "발췌로 확인되지 않는 수치·날짜·인과관계는 추가하지 말고 불확실하다고 표현하세요. "
            "원문이 뒷받침하지 않는 문장은 만들지 마세요."
        )
    payload = {
        "model": model,
        "stream": False,
        "format": "json",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": (str(topic or "").strip()[:2000] + source_text)[:8000]},
        ],
        "options": {"temperature": 0.7},
    }
    request = Request(
        f"{base_url}/api/chat",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with opener(request, timeout=timeout) as response:
        result = json.loads(response.read().decode("utf-8"))
    message = result.get("message") or {}
    content = message.get("content")
    data = json.loads(content) if isinstance(content, str) else content
    return normalize_script_payload(data, channel_name, topic, strict=strict)
