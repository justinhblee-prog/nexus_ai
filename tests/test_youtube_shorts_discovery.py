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
        # 2026-12-26 rework: 181-600s mostPopular rows are kept as
        # viral_clip instead of dropped; only >600s (and live) are filtered.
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
                "id": "clip1234", "snippet": {"title": "Live performance clip"},
                "contentDetails": {"duration": "PT4M"},
                "statistics": {"viewCount": "9000"},
            },
            {
                "id": "long123", "snippet": {"title": "Long video"},
                "contentDetails": {"duration": "PT11M"},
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
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["topic"], "Funny cat video")
        self.assertEqual(rows[0]["views"], 7200)
        self.assertEqual(rows[0]["views_per_hour_since_publish"], 3600.0)
        self.assertEqual(rows[0]["velocity_score"], 3600.0)
        self.assertEqual(rows[0]["engagement_rate"], 0.055)
        self.assertEqual(rows[0]["video_format"], "short_duration_candidate")
        self.assertEqual(rows[0]["format"], "short_duration_candidate")
        self.assertEqual(rows[1]["topic"], "Live performance clip")
        self.assertEqual(rows[1]["format"], "viral_clip")
        self.assertEqual(rows[1]["video_format"], "viral_clip")
        self.assertEqual(rows[1]["track"], "viral_entertainment")
        self.assertEqual(rows[1]["shorts_recommendation_status"], "viral_clip_not_shorts")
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
        # >600s so it is still filtered out (181-600s would be a viral_clip).
        payload = {"items": [
            {
                "id": "long123", "snippet": {"title": "Long video"},
                "contentDetails": {"duration": "PT11M"},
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


class TrackRotationTests(unittest.TestCase):
    def test_rotation_alternates_tracks_without_extra_calls(self):
        seen = [discovery.viral_search_query_with_track("KR", rotation) for rotation in range(6)]
        self.assertEqual(
            [track for _query, track in seen],
            ["shopping_review", "viral_entertainment"] * 3,
        )
        # Queries advance within each track instead of repeating one query.
        self.assertEqual(len({query for query, _track in seen}), 6)
        self.assertEqual(seen[1][0], "플래시몹")

    def test_explicit_track_and_backward_compatible_signature(self):
        self.assertEqual(
            discovery.viral_search_query("US", 0, track="viral_entertainment"),
            "flash mob",
        )
        self.assertEqual(discovery.viral_search_query("US"), "viral gadgets review")
        self.assertEqual(discovery.viral_search_query("US", 1), "flash mob")
        self.assertIsNone(discovery.viral_search_query("XX", 0))
        self.assertIsNone(discovery.viral_search_query("KR", 0, track="bogus"))

    def test_every_market_has_viral_query_and_core_markets_have_both_tracks(self):
        for market, by_track in discovery.VIRAL_SEARCH_QUERIES_BY_TRACK.items():
            with self.subTest(market=market):
                self.assertGreaterEqual(len(by_track["viral_entertainment"]), 1)
                # Flat backward-compatible view contains every tracked query.
                self.assertEqual(
                    set(discovery.VIRAL_SEARCH_QUERIES[market]),
                    set(by_track["shopping_review"]) | set(by_track["viral_entertainment"]),
                )
        for market in ("KR", "US", "GB", "JP"):
            by_track = discovery.VIRAL_SEARCH_QUERIES_BY_TRACK[market]
            self.assertTrue(by_track["shopping_review"])
            self.assertTrue(by_track["viral_entertainment"])
        kr_viral = " ".join(discovery.VIRAL_SEARCH_QUERIES_BY_TRACK["KR"]["viral_entertainment"])
        for keyword in ("플래시몹", "라이브 공연", "역주행 예능", "역주행 드라마", "AI 단편영화", "스토리타임"):
            self.assertIn(keyword, kr_viral)


class VelocityAndViralClipTests(unittest.TestCase):
    def test_velocity_score_floors_age_at_one_hour(self):
        self.assertEqual(discovery.compute_velocity_score(7200, 2.0), 3600.0)
        self.assertEqual(discovery.compute_velocity_score(100, 0.1), 100.0)
        self.assertIsNone(discovery.compute_velocity_score(100, None))
        self.assertIsNone(discovery.compute_velocity_score(None, 2.0))
        self.assertIsNone(discovery.compute_velocity_score(100, -1))

    def test_most_popular_duration_boundaries_and_velocity_sort(self):
        def item(video_id, duration, views, published):
            return {
                "id": video_id,
                "snippet": {"title": f"Video {video_id}", "publishedAt": published},
                "contentDetails": {"duration": duration},
                "statistics": {"viewCount": str(views)},
            }

        payload = {"items": [
            item("oldbig1", "PT3M", 100000, "2026-12-05T10:00:00Z"),   # 180s, slow
            item("clip181", "PT3M1S", 5000, "2026-12-15T09:00:00Z"),   # 181s viral_clip
            item("clip600", "PT10M", 6000, "2026-12-15T09:00:00Z"),    # 600s viral_clip
            item("toolong", "PT10M1S", 999999, "2026-12-15T09:00:00Z"),  # 601s dropped
            item("newfast", "PT30S", 20000, "2026-12-15T09:00:00Z"),   # fastest
        ]}

        class Response:
            def raise_for_status(self): pass
            def json(self): return payload

        with patch.object(discovery.requests, "get", return_value=Response()):
            rows, error = discovery.fetch_market_shorts(
                "KR", api_key="test-key",
                now=datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc),
            )
        self.assertIsNone(error)
        self.assertEqual(
            [row["source_url"].rsplit("=", 1)[-1] for row in rows],
            ["newfast", "clip600", "clip181", "oldbig1"],
        )
        by_id = {row["source_url"].rsplit("=", 1)[-1]: row for row in rows}
        self.assertEqual(by_id["oldbig1"]["format"], "short_duration_candidate")
        self.assertEqual(by_id["clip181"]["format"], "viral_clip")
        self.assertEqual(by_id["clip600"]["format"], "viral_clip")
        self.assertEqual(by_id["newfast"]["velocity_score"], 20000.0)
        # source_rank still records the original chart position.
        self.assertEqual(by_id["newfast"]["source_rank"], 5)


class ViralSearchFetchTests(unittest.TestCase):
    def test_search_rows_carry_track_and_velocity_sort(self):
        search_payload = {"items": [
            {"id": {"kind": "youtube#video", "videoId": "slow1234"},
             "snippet": {"title": "Flash mob slow", "liveBroadcastContent": "none"}},
            {"id": {"kind": "youtube#video", "videoId": "fast1234"},
             "snippet": {"title": "Flash mob fast", "liveBroadcastContent": "none"}},
        ]}
        detail_payload = {"items": [
            {"id": "slow1234",
             "snippet": {"title": "Flash mob slow", "publishedAt": "2026-12-13T10:00:00Z"},
             "contentDetails": {"duration": "PT60S"},
             "statistics": {"viewCount": "48000"}},
            {"id": "fast1234",
             "snippet": {"title": "Flash mob fast", "publishedAt": "2026-12-15T09:00:00Z"},
             "contentDetails": {"duration": "PT60S"},
             "statistics": {"viewCount": "10000"}},
        ]}

        class Response:
            def __init__(self, payload): self._payload = payload
            def raise_for_status(self): pass
            def json(self): return self._payload

        with patch.object(
            discovery.requests, "get",
            side_effect=[Response(search_payload), Response(detail_payload)],
        ) as get:
            rows, error = discovery.fetch_market_viral_search(
                "KR", rotation=1, api_key="test-key",
                now=datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc),
            )
        self.assertIsNone(error)
        # One search.list call, still videoDuration=short, viral-track query.
        search_params = get.call_args_list[0].kwargs["params"]
        self.assertEqual(search_params["videoDuration"], "short")
        self.assertEqual(search_params["q"], "플래시몹")
        self.assertEqual([row["topic"] for row in rows], ["Flash mob fast", "Flash mob slow"])
        self.assertTrue(all(row["search_track"] == "viral_entertainment" for row in rows))
        self.assertTrue(all(row["track"] == "viral_entertainment" for row in rows))
        self.assertEqual(rows[0]["velocity_score"], 10000.0)
        self.assertEqual(rows[0]["format"], "short_duration_candidate")


if __name__ == "__main__":
    unittest.main()
