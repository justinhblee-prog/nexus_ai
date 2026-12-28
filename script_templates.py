"""Validated Korean scripts and sentence segmentation for Shorts production."""
import re


_META_LABEL_LINE = re.compile(
    r"^\s*\[[^\]]*(?:후킹|장면|캡션|해시태그|hook|body|payoff|scene|shot|cta|intro|outro|opening|closing)[^\]]*\]\s*",
    re.I,
)
_META_DROP_LINE = re.compile(r"^\s*\[[^\]]*(?:근거|해시태그|evidence|hashtags?)[^\]]*\]", re.I)
_VISUAL_DIRECTION_LINE = re.compile(
    r"^\s*(?:화면|장면\s*메모|컷|비주얼|visual|screen|b-?roll|shot\s*note)\s*[:：]", re.I
)
_CAPTION_LABEL_PREFIX = re.compile(
    r"^\s*(?:자막|대사|나레이션|내레이션|caption|voice\s*over|vo|narration)\s*[:：]\s*", re.I
)
_SECTION_HEADER_ONLY = re.compile(
    r"^(?:hook|body|payoff|intro|outro|cta|opening|closing|제목|도입|본문|마무리|요약|근거|캡션|해시태그)$",
    re.I,
)
_HASHTAG_ONLY_LINE = re.compile(r"^(?:#[^\s#]+\s*)+$")
_SCRIPT_LABEL_PREFIX = re.compile(r"^\s*(?:hook|body|payoff|intro|outro|cta|opening|closing)\s*[:：\-–]?\s*", re.I)
_BRACKET_META = re.compile(r"\[[^\]]*\]")
_SENTENCE_END = (".", "!", "?", "。", "！", "？")


def _clean_narration_line(raw):
    """Keep spoken lines from an auto-drafted shorts-kit script (mirrors studio-nle.js)."""
    line = str(raw or "").strip()
    if not line or _META_DROP_LINE.match(line):
        return ""
    had_label = False
    while _META_LABEL_LINE.match(line):
        line = _META_LABEL_LINE.sub("", line, count=1).strip()
        had_label = True
    if had_label and not line:
        return ""
    line = _BRACKET_META.sub(" ", line)
    line = re.sub(r"\s+", " ", line).strip()
    if not line or _VISUAL_DIRECTION_LINE.match(line):
        return ""
    line = _CAPTION_LABEL_PREFIX.sub("", line, count=1).strip()
    line = line.strip("\"'“”‘’").strip()
    line = _SCRIPT_LABEL_PREFIX.sub("", line, count=1).strip()
    if not line or _SECTION_HEADER_ONLY.match(line) or _HASHTAG_ONLY_LINE.match(line):
        return ""
    return line


def _merge_sentences_to_max(sentences, max_count=8):
    while len(sentences) > max_count:
        index = min(range(len(sentences) - 1), key=lambda i: len(sentences[i]) + len(sentences[i + 1]))
        first = sentences[index].rstrip(".!?。！？").rstrip()
        merged = f"{first}, {sentences[index + 1]}"
        sentences[index:index + 2] = [merged]
    return sentences


def _split_sentences_to_min(sentences, min_count=4):
    sentences = list(sentences)
    while len(sentences) < min_count:
        split_done = False
        for index in sorted(range(len(sentences)), key=lambda i: len(sentences[i]), reverse=True):
            body = sentences[index].rstrip(".!?。！？")
            pieces = [piece.strip() for piece in re.split(r"[,，、]", body) if piece.strip()]
            if len(pieces) >= 2 and len(pieces[0]) >= 6 and len(pieces[-1]) >= 6:
                middle = len(pieces) // 2
                left = ", ".join(pieces[:middle])
                right = ", ".join(pieces[middle:])
                sentences[index:index + 1] = [left + ".", right + "."]
                split_done = True
                break
            words = body.split()
            if len(body) >= 24 and len(words) >= 2:
                middle = len(words) // 2
                left = " ".join(words[:middle])
                right = " ".join(words[middle:])
                sentences[index:index + 1] = [left + ".", right + "."]
                split_done = True
                break
        if not split_done:
            break
    return sentences


def normalize_studio_script_for_render(script):
    """Turn an auto-drafted shorts-kit script into 4-8 renderable spoken sentences.

    The 02 제작 shorts kit stores bracketed scene labels ([장면 1 · 0~3초]),
    screen directions (화면:) and hashtag blocks alongside the narration. The
    renderer needs 4-8 plain sentences, so labels and directions are dropped and
    the remaining narration is merged or split to fit that bound. Returns an
    empty string when no renderable narration can be derived.
    """
    sentences = []
    for raw in str(script or "").splitlines():
        line = _clean_narration_line(raw)
        if not line:
            continue
        parts = [part.strip() for part in re.split(r"(?<=[.!?。！？])\s+", line) if part.strip()]
        for part in (parts or [line]):
            part = re.sub(r"\s+", " ", part).strip()
            if not part:
                continue
            if not part.endswith(_SENTENCE_END):
                part += "."
            sentences.append(part)
    if not sentences:
        return ""
    sentences = _merge_sentences_to_max(sentences, 8)
    sentences = _split_sentences_to_min(sentences, 4)
    if not 4 <= len(sentences) <= 8:
        return ""
    joined = "\n".join(sentences)
    try:
        if len(split_manual_script(joined)) != len(sentences):
            return ""
    except ValueError:
        return ""
    return joined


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



def trend_grounded_script(topic, trend_context):
    """Facts-only Shorts script built from what the trend card actually shows.

    Uses only the original title, its Korean reading, the market, the category,
    the rank and the source name. It never invents a plot, cast or outcome: an
    unreadable or title-only item gets a short "trending in <market>" intro and
    points the viewer to the source. Returns None when there is nothing to ground on.
    """
    ctx = trend_context if isinstance(trend_context, dict) else {}
    original = str(ctx.get("title_original") or topic or "").strip()
    korean = str(ctx.get("title_ko") or "").strip()
    if not original:
        return None
    market_names = {
        "KR": "한국", "JP": "일본", "US": "미국", "GB": "영국", "CN": "중국", "TW": "대만",
        "HK": "홍콩", "SG": "싱가포르", "TH": "태국", "VN": "베트남", "ID": "인도네시아",
        "IN": "인도", "FR": "프랑스", "DE": "독일", "BR": "브라질", "MX": "멕시코",
        "AU": "호주", "CA": "캐나다", "GLOBAL": "전 세계",
    }
    region = str(ctx.get("region") or "").strip().upper()
    market = market_names.get(region) or (region if region else "")
    category = str(ctx.get("category") or "").strip()
    source = str(ctx.get("source_name") or "").strip()
    rank = ctx.get("source_rank")
    summary = str(ctx.get("summary") or "").strip()
    if len(original) > 80:
        original = original[:80].rstrip()
    show_ko = korean and korean.casefold() != original.casefold()
    subject = korean if show_ko else original
    place = f"{market}에서" if market else "지금"
    sentences = []
    if isinstance(rank, int) and not isinstance(rank, bool) and rank >= 1 and market:
        sentences.append(f"{market} 화제 순위 {rank}위, {subject}입니다.")
    else:
        sentences.append(f"{place} 화제가 되고 있는 {subject}입니다.")
    if show_ko:
        sentences.append(f"원래 제목은 {original}입니다.")
    if category and category.casefold() not in {"unclassified", "uncategorized", "unknown", "none", "n/a", "미분류", "기타"}:
        sentences.append(f"분류는 {category}로 확인됩니다.")
    if source:
        sentences.append(f"이 소식은 {source}에서 확인된 내용입니다.")
    if summary:
        for piece in re.split(r"(?<=[.!?。！？])\s+", summary)[:2]:
            piece = piece.strip()
            if piece:
                sentences.append(piece if piece.endswith(_SENTENCE_END) else piece + ".")
    sentences.append("줄거리나 결과는 아직 확인된 내용만 말씀드립니다.")
    sentences.append("자세한 내용은 원문 출처에서 직접 확인해 주세요.")
    sentences = _merge_sentences_to_max(sentences, 8)
    sentences = _split_sentences_to_min(sentences, 4)
    if not 4 <= len(sentences) <= 8:
        return None
    return "\n".join(sentences)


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
    cleaned = [sentence if sentence.endswith((".", "!", "?", "。", "！", "？")) else sentence + "。" for sentence in cleaned]
    image_prompt = data.get("image_prompt", "")
    if not isinstance(image_prompt, str):
        image_prompt = ""
    return title.strip()[:100], cleaned, image_prompt.strip()[:2000]
