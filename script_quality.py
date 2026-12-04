"""Deterministic editorial diagnostics for Shorts scripts; signals require human review."""

import re


_HOOK_PATTERNS = (
    ("question", re.compile(r"[?？]|왜\s|정말\s|어떻게\s")),
    ("curiosity", re.compile(r"비밀|놀라운|의외|아무도\s모르|숨겨진|진짜\s이유")),
    ("contrast", re.compile(r"하지만|반대로|반면|그런데|반전")),
    ("urgency", re.compile(r"지금\s|오늘\s|주의|반드시")),
)
_CTA_PATTERN = re.compile(r"댓글|구독|저장|공유|확인해|살펴보|기억해|실천해|비교해")


def analyze_script_editorial(title, sentences):
    """Return explainable hook/CTA/conciseness flags; never claims factual or semantic verification."""
    safe_title = title.strip() if isinstance(title, str) else ""
    safe_sentences = [
        re.sub(r"\s+", " ", value).strip()
        for value in (sentences if isinstance(sentences, list) else [])
        if isinstance(value, str) and value.strip()
    ]
    first = safe_sentences[0] if safe_sentences else ""
    last = safe_sentences[-1] if safe_sentences else ""
    hook_types = [name for name, pattern in _HOOK_PATTERNS if pattern.search(first)]
    lengths = [len(value) for value in safe_sentences]
    normalized_sentences = [re.sub(r"[^\w가-힣]", "", value.casefold()) for value in safe_sentences]
    seen_sentences = set()
    repeated_indices = []
    for index, value in enumerate(normalized_sentences, start=1):
        if value and value in seen_sentences:
            repeated_indices.append(index)
        elif value:
            seen_sentences.add(value)
    long_indices = [index + 1 for index, size in enumerate(lengths) if size > 48]
    short_indices = [index + 1 for index, size in enumerate(lengths) if size < 8]
    flags = []
    if not hook_types:
        flags.append("hook_not_detected_review_opening")
    if not _CTA_PATTERN.search(last):
        flags.append("closing_action_not_detected_review_ending")
    if long_indices:
        flags.append("long_sentences_review_pacing")
    if short_indices:
        flags.append("very_short_sentences_review_context")
    if repeated_indices:
        flags.append("repeated_sentences_review_redundancy")
    if not safe_title:
        flags.append("missing_title")
    return {
        "title_characters": len(safe_title),
        "sentence_count": len(safe_sentences),
        "total_characters": sum(lengths),
        "average_sentence_characters": round(sum(lengths) / len(lengths), 1) if lengths else 0,
        "max_sentence_characters": max(lengths, default=0),
        "hook_types_detected": hook_types,
        "closing_action_detected": bool(_CTA_PATTERN.search(last)),
        "long_sentence_indices": long_indices,
        "very_short_sentence_indices": short_indices,
        "repeated_sentence_indices": repeated_indices,
        "review_flags": flags,
        "human_review_required": True,
        "factuality_verified": False,
        "semantic_originality_verified": False,
    }


def compare_script_similarity(records, threshold=0.72):
    """Find high lexical overlap across non-parent scripts; advisory only.

    Character trigrams make the check tolerant of Korean spacing and inflection.
    Direct original/variant parent pairs are excluded because adaptation is expected
    to preserve meaning. This is not semantic similarity or plagiarism detection.
    """
    candidates = []
    for record in records if isinstance(records, list) else []:
        if not isinstance(record, dict) or not record.get("ok"):
            continue
        script = record.get("script_text")
        item_id = record.get("id")
        if not isinstance(script, str) or not script.strip() or not isinstance(item_id, str):
            continue
        compact = re.sub(r"[^\w가-힣]", "", re.sub(r"\s+", "", script.casefold()))
        if len(compact) < 3:
            continue
        grams = {compact[index : index + 3] for index in range(len(compact) - 2)}
        candidates.append({"id": item_id, "parent_id": record.get("parent_id"), "grams": grams})

    comparisons = []
    compared_pairs = 0
    for index, left in enumerate(candidates):
        for right in candidates[index + 1 :]:
            if left["id"] == right["parent_id"] or right["id"] == left["parent_id"]:
                continue
            compared_pairs += 1
            union = left["grams"] | right["grams"]
            score = len(left["grams"] & right["grams"]) / len(union) if union else 0.0
            if score >= threshold:
                comparisons.append(
                    {
                        "left_id": left["id"],
                        "right_id": right["id"],
                        "character_trigram_jaccard": round(score, 4),
                        "review_required": True,
                    }
                )
    comparisons.sort(key=lambda item: (-item["character_trigram_jaccard"], item["left_id"], item["right_id"]))
    return {
        "method": "normalized_character_trigram_jaccard",
        "threshold": threshold,
        "candidate_scripts": len(candidates),
        "compared_pairs": compared_pairs,
        "high_overlap_pairs": comparisons,
        "high_overlap_pair_count": len(comparisons),
        "semantic_similarity_verified": False,
        "human_review_required": True,
    }
