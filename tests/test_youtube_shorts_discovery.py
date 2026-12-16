import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import youtube_shorts_discovery as discovery


class YouTubeShortsDiscoveryTests(unittest.TestCase):
    def test_duration_parser_accepts_youtube_iso8601_values(self):
        self.assertEqual(discovery.parse_iso8601_duration("PT59S"), 59)
        self.assertEqual(discovery.parse_iso8601_duration("PT1M30S"), 90)
        self.assertEqual(discovery.parse_iso8601_duration("PT3M"), 180)
        self.assertEqual(discovery.parse_iso8601_duration("P1D"), 86400)
        self.assertIsNone(discovery.parse_iso8601_duration("P"))
        self.assertIsNone(discovery.parse_iso8601_duration("PT"))
        self.assertIsNone(discovery.parse_iso8601_duration("P1DT"))
        self.assertIsNone(discovery.parse_iso8601_duration("not-a-duration"))
        self.assertIsNone(discovery.parse_iso8601_duration("PT" + "9" * 5000 + "S"))

    def test_fetch_filters_long_videos_and_emits_real_video_metrics(self):
        payload = {"items": [
            {
                "id": "short123",
                "snippet": {
                    "title": "Funny cat video", "publishedAt": "2026-12-15T08:00:00Z",
                    "liveBroadcastContent": "none",
                },
                "contentDetails": {"duration": "PT59S"},
                "statistics": {"viewCount": "7200", "likeCount": "360", "commentCount": "36"},
            },
            {
                "id": "long123", "snippet": {"title": "Long video"},
                "contentDetails": {"duration": "PT4M"},
                "statistics": {"viewCount": "9000"},
            },
            {
                "id": "live123",
                "snippet": {"title": "Live", "liveBroadcastContent": "live"},
                "contentDetails": {"duration": "PT30S"},
                "statistics": {"viewCount": "1000"},
            },
        ]}
        class Response:
            def raise_for_status(self): pass
            def json(self): return payload

        with patch.object(discovery.requests, "get", return_value=Response()) as get:
            rows, error = discovery.fetch_market_shorts(
                "KR", api_key="test-key",
                now=datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc),
            )
        self.assertIsNone(error)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["topic"], "Funny cat video")
        self.assertEqual(rows[0]["views"], 7200)
        self.assertEqual(rows[0]["views_per_hour_since_publish"], 3600.0)
        self.assertEqual(rows[0]["engagement_rate"], 0.055)
        self.assertEqual(rows[0]["video_format"], "short_duration_candidate")
        self.assertFalse(rows[0]["video_format_verified"])
        self.assertEqual(rows[0]["content_category"], "animals_nature")
        self.assertEqual(rows[0]["shorts_recommendation_status"], "short_form_candidate_format_unverified")
        self.assertFalse(rows[0]["shorts_recommendation_eligible"])
        self.assertEqual(rows[0]["source_url"], "https://www.youtube.com/watch?v=short123")
        self.assertEqual(get.call_args.kwargs["params"]["chart"], "mostPopular")
        self.assertEqual(get.call_args.kwargs["params"]["regionCode"], "KR")

    def test_discovery_classifies_interest_and_excludes_public_interest_from_recommendation(self):
        payload = {"items": [
            {
                "id": "finance1",
                "snippet": {"title": "Personal finance budgeting tips"},
                "contentDetails": {"duration": "PT45S"},
                "statistics": {"viewCount": "1500"},
            },
            {
                "id": "crime123",
                "snippet": {"title": "Murder investigation update"},
                "contentDetails": {"duration": "PT45S"},
                "statistics": {"viewCount": "2500"},
            },
        ]}
        class Response:
            def raise_for_status(self): pass
            def json(self): return payload

        with patch.object(discovery.requests, "get", return_value=Response()):
            rows, error = discovery.fetch_market_shorts("US", api_key="test-key")
        self.assertIsNone(error)
        self.assertEqual([row["content_category"] for row in rows], ["business_finance", "public_interest"])
        self.assertEqual(rows[0]["shorts_recommendation_status"], "short_form_candidate_format_unverified")
        self.assertFalse(rows[0]["shorts_recommendation_eligible"])
        self.assertEqual(rows[1]["shorts_recommendation_status"], "excluded_public_interest")
        self.assertFalse(rows[1]["shorts_recommendation_eligible"])

    def test_source_rank_preserves_original_provider_chart_position(self):
        payload = {"items": [
            {
                "id": "long123", "snippet": {"title": "Long video"},
                "contentDetails": {"duration": "PT4M"},
                "statistics": {"viewCount": "9000"},
            },
            {
                "id": "short123", "snippet": {"title": "Short video"},
                "contentDetails": {"duration": "PT30S"},
                "statistics": {"viewCount": "1200"},
            },
        ]}
        class Response:
            def raise_for_status(self): pass
            def json(self): return payload

        with patch.object(discovery.requests, "get", return_value=Response()):
            rows, error = discovery.fetch_market_shorts("KR", api_key="test-key")
        self.assertIsNone(error)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source_rank"], 2)

    def test_metric_counters_reject_values_that_would_be_coerced_or_truncated(self):
        self.assertEqual(discovery._nonnegative_int("7200"), 7200)
        self.assertEqual(discovery._nonnegative_int(7200), 7200)
        self.assertEqual(discovery._nonnegative_int(str((1 << 64) - 1)), (1 << 64) - 1)
        for malformed in (
            True, False, 12.5, "12.5", "-1", "1e3", "", None,
            1 << 64, str(1 << 64), "9" * 5000,
        ):
            with self.subTest(value=repr(malformed)[:32]):
                self.assertIsNone(discovery._nonnegative_int(malformed))

    def test_invalid_market_and_missing_api_key_fail_closed(self):
        self.assertEqual(discovery.fetch_market_shorts("GLOBAL", api_key="x"), ([], "invalid_region"))
        self.assertEqual(discovery.fetch_market_shorts("KR", api_key=""), ([], "api_key_missing"))

    def test_provider_error_is_reported_without_payload_leak(self):
        import requests
        with patch.object(discovery.requests, "get", side_effect=requests.Timeout("sensitive provider detail")):
            rows, error = discovery.fetch_market_shorts("US", api_key="test-key")
        self.assertEqual(rows, [])
        self.assertEqual(error, "Timeout")


if __name__ == "__main__":
    unittest.main()
