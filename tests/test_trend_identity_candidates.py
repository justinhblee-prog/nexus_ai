import json
import sqlite3

try:
    from unittest_compat import raises
except ImportError:
    from tests.unittest_compat import raises

from trend_identity_candidates import (
    build_cross_language_candidates,
    extract_entity_anchors,
    list_identity_candidates,
    persist_identity_candidates,
    review_identity_candidate,
)


def test_extracts_explicit_names_and_models_but_not_generic_acronyms():
    assert extract_entity_anchors("AI CEO GDP API US EU") == ()
    assert extract_entity_anchors("Breaking News: OpenAI update") == ("openai",)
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




def test_candidate_queue_migrates_older_local_schema_before_reading():
    connection = sqlite3.connect(":memory:")
    try:
        connection.execute("""CREATE TABLE trend_identity_candidates (
            candidate_id TEXT PRIMARY KEY, candidate_type TEXT NOT NULL,
            candidate_status TEXT NOT NULL, regions_json TEXT NOT NULL,
            languages_json TEXT NOT NULL, evidence_json TEXT NOT NULL,
            interpretation TEXT NOT NULL, created_at TEXT NOT NULL,
            reviewed_at TEXT, reviewer_id TEXT, review_note TEXT
        )""")
        rows = list_identity_candidates(connection, status="all")
        columns = {row[1] for row in connection.execute("PRAGMA table_info(trend_identity_candidates)")}
        assert rows == []
        assert {"period_type", "canonical_topic_id", "canonical_topic_label"}.issubset(columns)
    finally:
        connection.close()


def test_human_approval_stamps_verified_identity_only_on_exact_source_rows():
    items = [
        {"region": "KR", "topic": "OpenAI 발표", "source_name": "KR Feed",
         "source_url": "https://example.kr/story", "matched_channel": "Future Leak"},
        {"region": "JP", "topic": "OpenAI 発表", "source_name": "JP Feed",
         "source_url": "https://example.jp/story", "matched_channel": "Future Leak"},
    ]
    candidates = build_cross_language_candidates(items, {"KR": "ko", "JP": "ja"})
    connection = sqlite3.connect(":memory:")
    try:
        connection.execute("""CREATE TABLE trend_recommendations (
            period_type TEXT, region TEXT, source_name TEXT, topic TEXT,
            canonical_topic_id TEXT, canonical_topic_label TEXT, canonical_topic_language TEXT,
            canonical_topic_match_method TEXT, canonical_topic_evidence TEXT,
            canonical_topic_evidence_url TEXT, source_url TEXT
        )""")
        connection.executemany(
            "INSERT INTO trend_recommendations (period_type,region,source_name,topic,source_url) VALUES (?,?,?,?,?)",
            [("daily", item["region"], item["source_name"], item["topic"], item["source_url"]) for item in items],
        )
        persist_identity_candidates(connection, candidates, "2026-12-09T00:00:00Z")
        result = review_identity_candidate(
            connection, candidates[0]["candidate_id"], "approve", "reviewer-01",
            "원문 출처 두 건의 문맥을 직접 확인했습니다.",
            canonical_topic_id="nexus:openai-announcement",
            canonical_topic_label="OpenAI announcement",
        )
        rows = connection.execute(
            "SELECT canonical_topic_id,canonical_topic_language,canonical_topic_match_method,"
            "canonical_topic_evidence_url FROM trend_recommendations ORDER BY region"
        ).fetchall()
        assert result["candidate_status"] == "approved"
        assert result["updated_signal_count"] == 2
        assert rows == [
            ("nexus:openai-announcement", "ja", "human_verified", "https://example.jp/story"),
            ("nexus:openai-announcement", "ko", "human_verified", "https://example.kr/story"),
        ]
        assert list_identity_candidates(connection, status="approved")[0]["canonical_topic_id"] == "nexus:openai-announcement"
        assert persist_identity_candidates(connection, candidates, "2026-12-09T02:00:00Z") == 0
        assert list_identity_candidates(connection, status="approved")[0]["candidate_status"] == "approved"
    finally:
        connection.close()


def test_candidate_approval_requires_human_review_note_and_exact_source_matches():
    items = [
        {"region": "KR", "topic": "OpenAI 발표", "source_name": "KR Feed",
         "source_url": "https://example.kr/story", "matched_channel": "Future Leak"},
        {"region": "JP", "topic": "OpenAI 発表", "source_name": "JP Feed",
         "source_url": "https://example.jp/story", "matched_channel": "Future Leak"},
    ]
    candidates = build_cross_language_candidates(items, {"KR": "ko", "JP": "ja"})
    connection = sqlite3.connect(":memory:")
    try:
        connection.execute("""CREATE TABLE trend_recommendations (
            period_type TEXT, region TEXT, source_name TEXT, topic TEXT,
            canonical_topic_id TEXT, canonical_topic_label TEXT, canonical_topic_language TEXT,
            canonical_topic_match_method TEXT, canonical_topic_evidence TEXT,
            canonical_topic_evidence_url TEXT, source_url TEXT
        )""")
        persist_identity_candidates(connection, candidates, "2026-12-09T00:00:00Z")
        with raises(ValueError):
            review_identity_candidate(
                connection, candidates[0]["candidate_id"], "approve", "reviewer-01",
                "short", "nexus:openai", "OpenAI",
            )
    finally:
        connection.close()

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



def test_candidate_mining_bounds_common_entity_fanout():
    regions = [f"X{i:02d}" for i in range(40)]
    items = [
        {"region": region, "topic": "OpenAI announces a product update", "source_name": f"Feed {region}",
         "source_url": f"https://example.test/{region}", "matched_channel": "Future Leak"}
        for region in regions
    ]
    languages = {region: f"lang-{index}" for index, region in enumerate(regions)}
    candidates = build_cross_language_candidates(items, languages, limit=500)
    assert len(candidates) <= 500
    assert all(len(candidate["evidence"]) == 2 for candidate in candidates)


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


def test_candidate_approval_rolls_back_all_identity_stamps_when_any_evidence_is_stale():
    items = [
        {"region": "KR", "topic": "OpenAI 발표", "source_name": "KR Feed",
         "source_url": "https://example.kr/story", "matched_channel": "Future Leak"},
        {"region": "JP", "topic": "OpenAI 発表", "source_name": "JP Feed",
         "source_url": "https://example.jp/story", "matched_channel": "Future Leak"},
    ]
    candidates = build_cross_language_candidates(items, {"KR": "ko", "JP": "ja"})
    connection = sqlite3.connect(":memory:")
    try:
        connection.execute("""CREATE TABLE trend_recommendations (
            period_type TEXT, region TEXT, source_name TEXT, topic TEXT,
            canonical_topic_id TEXT, canonical_topic_label TEXT, canonical_topic_language TEXT,
            canonical_topic_match_method TEXT, canonical_topic_evidence TEXT,
            canonical_topic_evidence_url TEXT, source_url TEXT
        )""")
        # JP sorts first and matches; KR is deliberately stale/missing.
        connection.execute(
            "INSERT INTO trend_recommendations (period_type,region,source_name,topic,source_url) VALUES (?,?,?,?,?)",
            ("daily", "JP", "JP Feed", "OpenAI 発表", "https://example.jp/story"),
        )
        persist_identity_candidates(connection, candidates, "2026-12-09T00:00:00Z")

        with raises(ValueError, match="every current source observation"):
            review_identity_candidate(
                connection, candidates[0]["candidate_id"], "approve", "reviewer-01",
                "원문 두 건을 확인했으나 최신 근거가 누락되었습니다.",
                canonical_topic_id="nexus:openai-announcement",
                canonical_topic_label="OpenAI announcement",
            )

        stamped = connection.execute(
            "SELECT canonical_topic_id,canonical_topic_match_method FROM trend_recommendations"
        ).fetchone()
        status = connection.execute(
            "SELECT candidate_status,canonical_topic_id FROM trend_identity_candidates"
        ).fetchone()
        assert stamped == (None, None)
        assert status == ("pending_human_review", None)
    finally:
        connection.close()


def test_human_approval_rejects_changed_source_url_even_when_topic_row_still_exists():
    items = [
        {"region": "KR", "topic": "OpenAI 발표", "source_name": "KR Feed",
         "source_url": "https://example.kr/story", "matched_channel": "Future Leak"},
        {"region": "JP", "topic": "OpenAI 発表", "source_name": "JP Feed",
         "source_url": "https://example.jp/story", "matched_channel": "Future Leak"},
    ]
    candidates = build_cross_language_candidates(items, {"KR": "ko", "JP": "ja"})
    connection = sqlite3.connect(":memory:")
    try:
        connection.execute("""CREATE TABLE trend_recommendations (
            period_type TEXT, region TEXT, source_name TEXT, topic TEXT, source_url TEXT,
            canonical_topic_id TEXT, canonical_topic_label TEXT, canonical_topic_language TEXT,
            canonical_topic_match_method TEXT, canonical_topic_evidence TEXT,
            canonical_topic_evidence_url TEXT
        )""")
        connection.executemany(
            "INSERT INTO trend_recommendations (period_type,region,source_name,topic,source_url) VALUES (?,?,?,?,?)",
            [("daily", item["region"], item["source_name"], item["topic"], item["source_url"]) for item in items],
        )
        connection.execute(
            "UPDATE trend_recommendations SET source_url=? WHERE region='JP'",
            ("https://example.jp/revised-story",),
        )
        persist_identity_candidates(connection, candidates, "2026-12-09T00:00:00Z")
        with raises(ValueError, match="every current source observation"):
            review_identity_candidate(
                connection, candidates[0]["candidate_id"], "approve", "reviewer-01",
                "원문 링크가 후보 생성 이후 변경되어 재검증이 필요합니다.",
                canonical_topic_id="nexus:openai-announcement",
                canonical_topic_label="OpenAI announcement",
            )
        rows = connection.execute(
            "SELECT canonical_topic_id,canonical_topic_match_method FROM trend_recommendations"
        ).fetchall()
        status = connection.execute(
            "SELECT candidate_status,canonical_topic_id FROM trend_identity_candidates"
        ).fetchone()
        assert rows == [(None, None), (None, None)]
        assert status == ("pending_human_review", None)
    finally:
        connection.close()


def test_candidate_mining_preserves_distinct_source_urls_for_same_market_observation():
    items = [
        {"region": "KR", "topic": "OpenAI 발표", "source_name": "KR Feed",
         "source_url": "https://example.kr/story-a", "matched_channel": "Future Leak"},
        {"region": "KR", "topic": "OpenAI 발표", "source_name": "KR Feed",
         "source_url": "https://example.kr/story-b", "matched_channel": "Future Leak"},
        {"region": "JP", "topic": "OpenAI 発表", "source_name": "JP Feed",
         "source_url": "https://example.jp/story", "matched_channel": "Future Leak"},
        # Exact duplicate observations remain deduplicated.
        {"region": "KR", "topic": "OpenAI 발표", "source_name": "KR Feed",
         "source_url": "https://example.kr/story-a", "matched_channel": "Future Leak"},
    ]
    candidates = build_cross_language_candidates(items, {"KR": "ko", "JP": "ja"})
    assert len(candidates) == 2
    korean_urls = {
        candidate["evidence"][0]["source_url"]
        if candidate["evidence"][0]["region"] == "KR"
        else candidate["evidence"][1]["source_url"]
        for candidate in candidates
    }
    assert korean_urls == {
        "https://example.kr/story-a",
        "https://example.kr/story-b",
    }
    assert len({candidate["candidate_id"] for candidate in candidates}) == 2

try:
    from unittest_compat import load_tests_for
except ImportError:  # imported as tests.<module> from the repository root
    from tests.unittest_compat import load_tests_for
load_tests = load_tests_for(globals())
