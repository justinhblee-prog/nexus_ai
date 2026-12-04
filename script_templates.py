"""Validated Korean scripts and sentence segmentation for Shorts production."""

import re


def split_manual_script(script):
    """Split an explicitly edited script into a bounded set of renderable sentences."""
    if not isinstance(script, str):
        raise ValueError("script must be text")
    cleaned = script.strip()
    if not cleaned or len(cleaned) > 20000:
        raise ValueError("script must contain 1 to 20,000 characters")
    sentences = [part.strip() for part in re.split(r"(?<=[.!?。！？])\s+|\n+", cleaned) if part.strip()]
    if not 4 <= len(sentences) <= 8:
        raise ValueError("edited script must contain between 4 and 8 sentences")
    return sentences


def fallback_script(channel_name, topic):
    subject = (str(topic or "").strip() or "오늘의 핵심 이슈")[:120]
    title = f"{subject} 핵심 정리 #Shorts"
    sentences = [
        f"지금 {subject}이 주목받는 이유를 짧게 정리해 보겠습니다.",
        "먼저 확인해야 할 사실과 배경부터 살펴보겠습니다.",
        "핵심은 서로 다른 정보와 의견을 구분해서 보는 것입니다.",
        "첫째, 확인된 근거가 무엇인지 살펴보세요.",
        "둘째, 아직 확인되지 않은 부분은 단정하지 않는 것이 중요합니다.",
        "새로운 정보가 나오면 내용을 다시 확인하고 업데이트하겠습니다.",
    ]
    return title, sentences, ""


def normalize_script_payload(data, channel_name, topic, strict=False):
    """Accept only bounded, typed, non-repetitive model output; otherwise fail safe."""
    fallback = fallback_script(channel_name, topic)

    def invalid(reason):
        if strict:
            raise ValueError("invalid_ollama_script: " + reason)
        return fallback

    if not isinstance(data, dict):
        return invalid("payload must be a JSON object")
    title = data.get("title")
    sentences = data.get("sentences")
    if not isinstance(title, str) or not title.strip() or not isinstance(sentences, list):
        return invalid("title and sentences are required")
    if not 4 <= len(sentences) <= 8 or any(not isinstance(item, str) for item in sentences):
        return invalid("sentences must contain 4 to 8 strings")
    cleaned = [re.sub(r"\s+", " ", sentence).strip() for sentence in sentences]
    if any(not sentence for sentence in cleaned):
        return invalid("sentences must not be empty")
    # Reject exact or punctuation/spacing-only repeats before rendering.
    fingerprints = [re.sub(r"[^0-9a-z가-힣]", "", sentence.casefold()) for sentence in cleaned]
    if len(set(fingerprints)) != len(fingerprints) or any(not item for item in fingerprints):
        return invalid("sentences must be unique and nonempty")
    # Ensure the renderer can split every generated sentence consistently.
    cleaned = [
        sentence if sentence.endswith((".", "!", "?", "。", "！", "？")) else sentence + "。" for sentence in cleaned
    ]
    image_prompt = data.get("image_prompt", "")
    if not isinstance(image_prompt, str):
        image_prompt = ""
    return title.strip()[:100], cleaned, image_prompt.strip()[:2000]
