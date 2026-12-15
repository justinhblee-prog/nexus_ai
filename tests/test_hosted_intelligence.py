import unittest
from hosted_intelligence import build_intelligence_snapshot, normalize_trend


class HostedIntelligenceTests(unittest.TestCase):
    def test_normalizes_provider_rows_without_fabricating_metrics(self):
        item = normalize_trend({"title": "AI search", "views": None, "velocity_pct": "bad"})
        self.assertEqual(item["topic"], "AI search")
        self.assertIsNone(item["reach_estimate"])
        self.assertIsNone(item["velocity_pct"])

    def test_rejects_rows_without_topic_and_unsafe_urls(self):
        self.assertIsNone(normalize_trend({"views": 100}))
        item = normalize_trend({"topic": "Topic", "url": "javascript:alert(1)"})
        self.assertEqual(item["source_url"], "")

    def test_source_urls_reject_credentials_whitespace_backslashes_and_malformed_ports(self):
        unsafe_urls = (
            "https://user:pass@example.com/story",
            "https://example.com\\@attacker.test/story",
            "https://example.com/story ",
            "https://example.com/story\x00hidden",
            "https://example.com/story\x7fhidden",
            "https://example.com:99999/story",
            "https://[invalid-ipv6/story",
        )
        for url in unsafe_urls:
            with self.subTest(url=url):
                item = normalize_trend({"topic": "Topic", "source_url": url})
                self.assertEqual(item["source_url"], "")

    def test_normalize_trend_retains_only_validated_canonical_identity(self):
        item = normalize_trend({
            "topic": "AI 에이전트",
            "canonical_topic_id": "nexus:ai-agent",
            "canonical_topic_label": "AI agent",
            "canonical_topic_language": "ko",
            "canonical_topic_match_method": "curated_alias_registry",
            "canonical_topic_evidence": "Curated alias entry",
        })
        self.assertEqual(item["canonical_topic_id"], "nexus:ai-agent")
        self.assertEqual(item["canonical_topic_language"], "ko")
        rejected = normalize_trend({
            "topic": "AI agent",
            "canonical_topic_id": "nexus:ai-agent",
            "canonical_topic_label": "AI agent",
            "canonical_topic_language": "en",
            "canonical_topic_match_method": "semantic_guess",
            "canonical_topic_evidence": "Unverified similarity",
        })
        self.assertNotIn("canonical_topic_id", rejected)

    def test_source_urls_accept_http_and_https_without_credentials(self):
        for url in ("https://example.com/story", "http://example.com/story"):
            with self.subTest(url=url):
                item = normalize_trend({"topic": "Topic", "source_url": url})
                self.assertEqual(item["source_url"], url)

    def test_snapshot_groups_countries_and_caps_limit(self):
        rows = [
            {"topic": "A", "country_code": "kr", "reach_estimate": 1200},
            {"topic": "B", "country_code": "US", "reach_estimate": 900},
            {"topic": "C", "country_code": "KR", "reach_estimate": 500},
        ]
        result = build_intelligence_snapshot(rows, limit=2)
        self.assertEqual(result["total"], 2)
        self.assertEqual(result["regions"], [
            {"country_code": "KR", "trend_count": 1},
            {"country_code": "US", "trend_count": 1},
        ])

    def test_non_finite_and_negative_metrics_are_omitted(self):
        item = normalize_trend({"topic": "A", "reach_estimate": float("inf"), "views": -10})
        self.assertIsNone(item["reach_estimate"])

    def test_extremely_large_integer_metrics_and_velocity_are_omitted(self):
        item = normalize_trend({"topic": "A", "reach_estimate": 10**1000, "velocity_pct": 10**1000})
        self.assertIsNone(item["reach_estimate"])
        self.assertIsNone(item["velocity_pct"])

    def test_boolean_velocity_is_not_coerced_to_numeric_change(self):
        for value in (True, False):
            with self.subTest(value=value):
                item = normalize_trend({"topic": "A", "velocity_pct": value})
                self.assertIsNone(item["velocity_pct"])

    def test_negative_velocity_is_a_valid_directional_change(self):
        item = normalize_trend({"topic": "A", "velocity_pct": -12.5})
        self.assertEqual(item["velocity_pct"], -12.5)

    def test_zero_metrics_and_source_local_metadata_are_preserved(self):
        item = normalize_trend({
            "topic": "A", "reach_estimate": 0, "source_score": 0,
            "source_score_label": "Google Trends index", "source_rank": 3,
            "rank_scope": "same_region_and_source", "source_status": "success",
            "stale": True,
        })
        self.assertEqual(item["reach_estimate"], 0)
        self.assertEqual(item["source_score"], 0)
        self.assertEqual(item["source_score_label"], "Google Trends index")
        self.assertEqual(item["source_rank"], 3)
        self.assertEqual(item["rank_scope"], "same_region_and_source")
        self.assertEqual(item["source_status"], "success")
        self.assertTrue(item["stale"])

    def test_failed_source_status_defaults_to_stale_when_flag_is_absent(self):
        for status in ("failed", "timeout", "unknown", "partial"):
            with self.subTest(status=status):
                item = normalize_trend({"topic": "Source status", "source_status": status})
                self.assertTrue(item["stale"])

    def test_null_stale_flag_falls_back_to_source_status(self):
        for status in ("failed", "timeout", "unknown", "partial"):
            with self.subTest(status=status):
                item = normalize_trend({
                    "topic": "Null stale flag", "source_status": status, "stale": None,
                })
                self.assertTrue(item["stale"])

    def test_explicit_stale_flag_overrides_source_status_default(self):
        self.assertFalse(normalize_trend({
            "topic": "Explicit fresh override", "source_status": "failed", "stale": False,
        })["stale"])
        self.assertTrue(normalize_trend({
            "topic": "Explicit stale override", "source_status": "success", "stale": True,
        })["stale"])

    def test_stale_flag_parses_explicit_false_values_without_truthiness_coercion(self):
        for value in (False, None, 0, "false", "FALSE", "0", "no", ""):
            with self.subTest(value=value):
                self.assertFalse(normalize_trend({"topic": "Fresh", "stale": value})["stale"])
        for value in (True, 1, "true", "TRUE", "yes", "unexpected"):
            with self.subTest(value=value):
                self.assertTrue(normalize_trend({"topic": "Possibly stale", "stale": value})["stale"])

    def test_empty_snapshot_does_not_claim_a_fresh_observation_time(self):
        result = build_intelligence_snapshot([])
        self.assertEqual(result["total"], 0)
        self.assertEqual(result["regions"], [])
        self.assertIsNone(result["as_of"])

    def test_snapshot_timestamp_comes_only_from_observed_source_data(self):
        result = build_intelligence_snapshot([
            {"topic": "A", "observed_at": "2026-12-02T10:00:00Z"},
            {"topic": "B", "observed_at": "2026-12-03T09:00:00Z"},
        ])
        self.assertEqual(result["as_of"], "2026-12-03T09:00:00Z")

    def test_normalize_trend_does_not_treat_storage_creation_as_observation_time(self):
        item = normalize_trend({
            "topic": "Stored row",
            "created_at": "2026-12-03T10:00:00Z",
        })
        self.assertEqual(item["observed_at"], "")

    def test_normalize_trend_preserves_explicit_provider_observation_time(self):
        timestamp = "2026-12-03T09:30:00Z"
        item = normalize_trend({
            "topic": "Provider observed row",
            "created_at": "2026-12-03T10:00:00Z",
            "observed_at": timestamp,
        })
        self.assertEqual(item["observed_at"], timestamp)

    def test_normalize_trend_rejects_malformed_provider_observation_time(self):
        for timestamp in ("not-a-timestamp", "2026-02-30T12:00:00Z", " 2026-12-03T09:30:00Z"):
            with self.subTest(timestamp=timestamp):
                item = normalize_trend({"topic": "Invalid provider time", "observed_at": timestamp})
                self.assertEqual(item["observed_at"], "")

    def test_naive_provider_observation_timestamps_are_rejected(self):
        for timestamp in ("2026-12-03T09:30:00", "2026-12-03 09:30:00"):
            with self.subTest(timestamp=timestamp):
                item = normalize_trend({"topic": "Ambiguous local time", "observed_at": timestamp})
                self.assertEqual(item["observed_at"], "")

    def test_snapshot_as_of_compares_timezone_offsets_as_instants(self):
        result = build_intelligence_snapshot([
            {"topic": "Later local clock", "observed_at": "2026-12-03T10:00:00+09:00"},
            {"topic": "Later instant", "observed_at": "2026-12-03T02:00:00Z"},
        ])
        self.assertEqual(result["as_of"], "2026-12-03T02:00:00Z")

    def test_snapshot_as_of_ignores_malformed_provider_timestamps(self):
        result = build_intelligence_snapshot([
            {"topic": "Invalid timestamp", "observed_at": "zzzz"},
        ])
        self.assertIsNone(result["as_of"])
        self.assertEqual(result["trends"][0]["observed_at"], "")

    def test_snapshot_as_of_uses_all_input_rows_not_only_display_limit(self):
        result = build_intelligence_snapshot([
            {"topic": "Displayed row", "observed_at": "2026-12-03T01:00:00Z"},
            {"topic": "Beyond display limit", "observed_at": "2026-12-03T02:00:00Z"},
        ], limit=1)
        self.assertEqual([item["topic"] for item in result["trends"]], ["Displayed row"])
        self.assertEqual(result["as_of"], "2026-12-03T02:00:00Z")

    def test_zero_source_rank_is_preserved_instead_of_falling_back(self):
        item = normalize_trend({"topic": "A", "source_rank": 0, "rank_no": 7})
        self.assertEqual(item["source_rank"], 0)

    def test_rank_no_is_used_when_source_rank_is_missing(self):
        item = normalize_trend({"topic": "A", "source_rank": None, "rank_no": 7})
        self.assertEqual(item["source_rank"], 7)


    def test_normalized_trends_expose_shorts_category_without_fabricating_popularity(self):
        item = normalize_trend({"topic": "Funny cat videos", "views": None})
        self.assertEqual(item["content_category"], "animals_nature")
        self.assertEqual(item["shorts_recommendation_status"], "candidate_requires_video_evidence")
        self.assertFalse(item["shorts_recommendation_eligible"])
        self.assertFalse(item["video_performance_evidence"])

    def test_normalized_public_interest_topics_are_not_shorts_recommendations(self):
        item = normalize_trend({"topic": "살인 사건 속보"})
        self.assertEqual(item["content_category"], "public_interest")
        self.assertEqual(item["shorts_recommendation_status"], "excluded_public_interest")
        self.assertFalse(item["shorts_recommendation_eligible"])

    def test_video_performance_flag_requires_actual_metric(self):
        without_metric = normalize_trend({
            "topic": "K-pop dance challenge", "video_performance_evidence": True,
        })
        with_metric_unverified = normalize_trend({
            "topic": "K-pop dance challenge", "video_performance_evidence": True,
            "views": 120000, "video_format": "short_duration_candidate",
        })
        with_verified_metric = normalize_trend({
            "topic": "K-pop dance challenge", "video_performance_evidence": True,
            "video_format_verified": True, "views": 120000,
        })
        self.assertFalse(without_metric["shorts_recommendation_eligible"])
        self.assertFalse(with_metric_unverified["shorts_recommendation_eligible"])
        self.assertEqual(with_metric_unverified["shorts_recommendation_status"], "short_form_candidate_format_unverified")
        self.assertTrue(with_verified_metric["shorts_recommendation_eligible"])
        self.assertEqual(with_verified_metric["views"], 120000)
        self.assertEqual(with_verified_metric["video_format_verified"], True)


    def test_short_form_performance_is_preserved_but_unverified_format_is_not_recommended(self):
        item = normalize_trend({
            "topic": "Funny cat video", "views": 120000, "likes": 6000,
            "comments": 300, "duration_seconds": 42,
            "video_performance_evidence": True,
            "video_format": "short_duration_candidate",
            "video_format_verified": False,
        })
        self.assertEqual(item["views"], 120000)
        self.assertEqual(item["duration_seconds"], 42)
        self.assertEqual(item["content_category"], "animals_nature")
        self.assertEqual(item["shorts_recommendation_status"], "short_form_candidate_format_unverified")
        self.assertFalse(item["shorts_recommendation_eligible"])

    def test_crime_topics_are_not_eligible_for_ordinary_shorts_recommendations(self):
        item = normalize_trend({"topic": "Murder investigation", "source_name": "Google News"})
        self.assertEqual(item["content_category"], "public_interest")
        self.assertEqual(item["shorts_recommendation_status"], "excluded_public_interest")
        self.assertFalse(item["shorts_recommendation_eligible"])


    def test_malformed_video_metrics_cannot_open_the_shorts_evidence_gate(self):
        for metric in ("unknown", True, -1, float("nan"), float("inf")):
            with self.subTest(metric=metric):
                item = normalize_trend({
                    "topic": "K-pop dance challenge",
                    "video_performance_evidence": True,
                    "video_format_verified": True,
                    "views": metric,
                })
                self.assertFalse(item["video_performance_evidence"])
                self.assertFalse(item["shorts_recommendation_eligible"])



if __name__ == "__main__":
    unittest.main()
