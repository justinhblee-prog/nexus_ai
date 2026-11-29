"""Optional local Ollama translation adapter for platform-specific copy.

No hosted or paid model is called. The adapter is inert unless the operator
explicitly configures NEXUS_OLLAMA_BASE_URL for a reachable local Ollama service.
"""
from __future__ import annotations

import ipaddress
import json
import os
from typing import Mapping
from urllib.parse import urlparse

import requests


def translate_with_ollama(
    *,
    title: str,
    description: str,
    target_locale: str,
    platform_id: str,
    env: Mapping[str, str] | None = None,
    http_request=None,
) -> dict:
    values = os.environ if env is None else env
    base_url = str(values.get("NEXUS_OLLAMA_BASE_URL", "")).strip().rstrip("/")
    parsed = urlparse(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise RuntimeError("local_ollama_not_configured")
    host = parsed.hostname.casefold()
    is_private_ip = False
    try:
        is_private_ip = ipaddress.ip_address(host).is_private
    except ValueError:
        pass
    if host not in {"localhost", "host.docker.internal"} and not is_private_ip and not host.endswith(".local"):
        raise RuntimeError("local_ollama_endpoint_must_be_private")
    model = str(values.get("NEXUS_OLLAMA_MODEL", "qwen2.5:7b")).strip()
    if not model:
        raise RuntimeError("local_ollama_model_not_configured")
    try:
        timeout = max(10, min(int(values.get("NEXUS_OLLAMA_TIMEOUT_SECONDS", "120")), 300))
    except (TypeError, ValueError):
        timeout = 120

    system_prompt = (
        "Translate the supplied creator copy into the requested locale. "
        "Preserve every factual claim, number, named entity, warning, and uncertainty. "
        "Do not add facts, calls to action, hashtags, or marketing claims. "
        "Return only a JSON object with string keys title and description."
    )
    user_payload = {
        "target_locale": target_locale,
        "platform_id": platform_id,
        "title": title,
        "description": description,
    }
    request = http_request or requests.post
    try:
        response = request(
            f"{base_url}/api/chat",
            json={
                "model": model,
                "stream": False,
                "format": "json",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
                ],
            },
            timeout=timeout,
        )
        response.raise_for_status()
        body = response.json()
        content = body.get("message", {}).get("content")
        translated = json.loads(content) if isinstance(content, str) else None
    except Exception as exc:
        raise RuntimeError("local_ollama_translation_failed") from exc

    if not isinstance(translated, dict):
        raise RuntimeError("local_ollama_translation_invalid")
    translated_title = translated.get("title")
    translated_description = translated.get("description", "")
    if not isinstance(translated_title, str) or not translated_title.strip():
        raise RuntimeError("local_ollama_translation_title_missing")
    if not isinstance(translated_description, str):
        raise RuntimeError("local_ollama_translation_description_invalid")
    return {
        "title": translated_title.strip(),
        "description": translated_description.strip(),
    }
