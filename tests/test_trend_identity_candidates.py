import json
import sqlite3

from trend_identity_candidates import (
    build_cross_language_candidates,
    extract_entity_anchors,
    list_identity_candidates,
    persist_identity_candidates,
)


def test_extracts_explicit_names_and_models_but_not_generic_acronyms():
    assert extract_entity_anchors("AI CEO GDP API US EU") == ()
    anchors = extract_entity_anchors("OpenAI ChatGPT GPT-5 iPhone17")
    assert {"openai", "chatgpt", "gpt-5", "iphone17"}.issubset(set(anchors))


def test_builds_cross_language_candidates_without_claiming_verified_identity():
    items = [
        {
            "region": "KR", "topic": "OpenAI 신형 모델 발표",
            "source_name": "Google News KR", "source_url": "https://news.example.kr/a",
            "matched_channel": "Future Leak",
        },
        {
            "region": "JP", "topic": "OpenAI が新モデルを発表",
            "source_name": "Google News JP", "source_url": "https://news.example.jp/b",
            "matched_channel": "Future Leak",
        },
        {
            "region": "US", "topic": "OpenAI announces a new model",
            "source_name": "Google News US", "source_url": "https://news.example.com/c",
            "matched_channel": "Money Glitch",
        },
        {
            "region": "FR", "topic": "OpenAI annonce un nouveau modèle",
            "source_name": "Google News FR", "source_url": "http://insecure.example.fr/d",
            "matched_channel": "Future Leak",
        },
    ]
    result = build_cross_language_candidates(items, {"KR": "ko", "JP": "ja", "US": "en", "FR": "fr"})
    assert len(result) == 1
    candidate = result[0]
    assert candidate["regions"] == ["JP", "KR"]
    assert candidate["languages"] == ["ja", "ko"]
    assert candidate["shared_entity_anchors"] == ["openai"]
    assert candidate["candidate_status"] == "pending_human_review"
    assert candidate["canonical_topic_id"] is None
    assert candidate["canonical_topic_match_method"] is None
    assert len(candidate["evidence"]) == 2
    assert "전파가 입증되지는 않습니다" in candidate["interpretation"]


def test_candidate_identity_is_stable_and_deduplicates_multiple_shared_entities():
    items = [
        {"region": "KR", "topic": "OpenAI ChatGPT GPT-5 출시", "source_name": "KR Feed",
         "source_url": "https://example.kr/story", "matched_channel": "Future Leak"},
        {"region": "JP", "topic": "OpenAI ChatGPT GPT-5 発表", "source_name": "JP Feed",
         "source_url": "https://example.jp/story", "matched_channel": "Future Leak"},
    ]
    languages = {"KR": "ko", "JP": "ja"}
    first = build_cross_language_candidates(items, languages)
    second = build_cross_language_candidates(list(reversed(items)), languages)
    assert len(first) == 1
    assert first[0]["candidate_id"] == second[0]["candidate_id"]
    assert first[0]["shared_entity_anchors"] == ["chatgpt", "gpt-5", "openai"]


def test_candidate_queue_is_idempotent_and_does_not_assign_canonical_identity():
    items = [
        {"region": "KR", "topic": "OpenAI 발표", "source_name": "KR Feed",
         "source_url": "https://example.kr/story", "matched_channel": "Future Leak"},
        {"region": "JP", "topic": "OpenAI 発表", "source_name": "JP Feed",
         "source_url": "https://example.jp/story", "matched_channel": "Future Leak"},
    ]
    candidates = build_cross_language_candidates(items, {"KR": "ko", "JP": "ja"})
    connection = sqlite3.connect(":memory:")
    try:
        assert persist_identity_candidates(connection, candidates, "2026-12-09T00:00:00Z") == 1
        assert persist_identity_candidates(connection, candidates, "2026-12-09T01:00:00Z") == 0
        pending = list_identity_candidates(connection)
        assert len(pending) == 1
        assert pending[0]["candidate_status"] == "pending_human_review"
        assert len(pending[0]["evidence"]) == 2
        assert list_identity_candidates(connection, status="all")[0]["reviewer_id"] is None
    finally:
        connection.close()
