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
        self.assertEqual(seen[1][0], "아이돌 챌린지")  # 2027-01-02: challenge query first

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
        for keyword in (
            "직장인 공감", "부부 일상", "AI 활용", "스마트폰 활용",
            "연말 시즌", "화제의 순간", "반려견", "고양이", "힐링",
        ):
            self.assertIn(keyword, kr_viral)
        kr_shopping = " ".join(discovery.VIRAL_SEARCH_QUERIES_BY_TRACK["KR"]["shopping_review"])
        for keyword in ("자취 살림", "리빙 정리", "가성비 살림템"):
            self.assertIn(keyword, kr_shopping)
        kr_all = kr_viral + " " + kr_shopping
        for retired in ("신상품 언박싱", "올리브영", "플래시몹", "라이브 공연", "역주행", "AI 단편영화", "스토리타임", "쇼츠 챌린지"):
            self.assertNotIn(retired, kr_all)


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


class OutlierScoreTests(unittest.TestCase):
    """YouTube Outlier score: views / subscribers + auto-music noise guard."""

    class Response:
        def __init__(self, payload):
            self._payload = payload
            self.raise_for_status_called = False

        def raise_for_status(self):
            self.raise_for_status_called = True

        def json(self):
            return self._payload

    def _video(self, video_id, views, channel_id, channel_title, category_id, published="2026-12-15T09:00:00Z"):
        return {
            "id": video_id,
            "snippet": {
                "title": f"Video {video_id}", "publishedAt": published,
                "channelId": channel_id, "channelTitle": channel_title,
                "categoryId": category_id,
            },
            "contentDetails": {"duration": "PT60S"},
            "statistics": {"viewCount": str(views)},
        }

    def test_channels_list_lookup_maps_subscriber_count_and_outlier_ratio(self):
        video_payload = {"items": [
            self._video("vid00001", 100_000, "UCsmall001", "Tiny Creator", "24"),
            self._video("vid00002", 5_000, "UChidden01", "Hidden Stats", "24"),
            self._video("vid00003", 3_000, "UCzero0001", "Zero Subs", "24"),
        ]}
        channel_payload = {"items": [
            {"id": "UCsmall001", "statistics": {"subscriberCount": "500", "hiddenSubscriberCount": False}},
            {"id": "UChidden01", "statistics": {"subscriberCount": "9999", "hiddenSubscriberCount": True}},
            {"id": "UCzero0001", "statistics": {"subscriberCount": "0"}},
        ]}
        with patch.object(
            discovery.requests, "get",
            side_effect=[self.Response(video_payload), self.Response(channel_payload)],
        ) as get:
            rows, error = discovery.fetch_market_shorts(
                "KR", api_key="test-key",
                now=datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc),
            )
        self.assertIsNone(error)
        by_id = {row["source_url"].rsplit("=", 1)[-1]: row for row in rows}
        # One batched channels.list call (part=statistics) for every channel id on the page.
        self.assertEqual(get.call_count, 2)
        self.assertEqual(get.call_args_list[1].args[0], discovery.CHANNELS_URL)
        self.assertEqual(get.call_args_list[1].kwargs["params"], {
            "part": "statistics",
            "id": "UCsmall001,UChidden01,UCzero0001",
            "key": "test-key",
        })
        small = by_id["vid00001"]
        self.assertEqual(small["subscriber_count"], 500)
        self.assertEqual(small["outlier_ratio"], 200.0)
        self.assertFalse(small["is_auto_music_topic"])
        self.assertTrue(small["outlier_eligible"])
        self.assertEqual(small["channel_id"], "UCsmall001")
        self.assertEqual(small["channel_title"], "Tiny Creator")
        # hiddenSubscriberCount=True and subscriberCount=0 stay None (no invented ratio).
        hidden = by_id["vid00002"]
        self.assertIsNone(hidden["subscriber_count"])
        self.assertIsNone(hidden["outlier_ratio"])
        self.assertFalse(hidden["outlier_eligible"])
        zero = by_id["vid00003"]
        self.assertIsNone(zero["subscriber_count"])
        self.assertIsNone(zero["outlier_ratio"])
        self.assertFalse(zero["outlier_eligible"])

    def test_hidden_or_zero_subscriber_count_is_never_fabricated(self):
        channel_payload = {"items": [
            {"id": "UChidden01", "statistics": {"subscriberCount": "1234", "hiddenSubscriberCount": True}},
            {"id": "UCzero0001", "statistics": {"subscriberCount": "0", "hiddenSubscriberCount": False}},
            {"id": "UConlyid01"},
        ]}
        with patch.object(discovery.requests, "get", return_value=self.Response(channel_payload)) as get:
            counts = discovery.fetch_channel_subscriber_counts(
                ["UChidden01", "UCzero0001", "UConlyid01", "UCmissing1", "UChidden01"],
                api_key="test-key",
            )
        # Duplicate ids collapse into one request; every requested id is present as None.
        self.assertEqual(get.call_count, 1)
        self.assertEqual(get.call_args.kwargs["params"]["id"], "UChidden01,UCzero0001,UConlyid01,UCmissing1")
        self.assertEqual(counts, {
            "UChidden01": None, "UCzero0001": None,
            "UConlyid01": None, "UCmissing1": None,
        })
        self.assertIsNone(discovery.compute_outlier_ratio(100_000, None))
        self.assertIsNone(discovery.compute_outlier_ratio(100_000, 0))
        self.assertIsNone(discovery.compute_outlier_ratio(100_000, -5))
        self.assertIsNone(discovery.compute_outlier_ratio("bad", 500))
        self.assertIsNone(discovery.compute_outlier_ratio(100_000, True))
        self.assertEqual(discovery.compute_outlier_ratio("1200", "300"), 4.0)

    def test_channels_list_failure_falls_back_to_none_without_breaking_collection(self):
        import requests

        video_payload = {"items": [
            self._video("vid00001", 100_000, "UCsmall001", "Tiny Creator", "24"),
            self._video("vid00002", 5_000, "UCsmall002", "Another Creator", "24"),
        ]}
        with patch.object(
            discovery.requests, "get",
            side_effect=[self.Response(video_payload), requests.Timeout("channels down")],
        ):
            rows, error = discovery.fetch_market_shorts(
                "KR", api_key="test-key",
                now=datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc),
            )
        # The videos were still collected; only the outlier enrichment degraded to None.
        self.assertIsNone(error)
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertIsNone(row["subscriber_count"])
            self.assertIsNone(row["outlier_ratio"])
            self.assertFalse(row["outlier_eligible"])
            self.assertIn("is_auto_music_topic", row)

    def test_channels_list_http_error_also_falls_back_to_none(self):
        import requests

        video_payload = {"items": [
            self._video("vid00001", 100_000, "UCsmall001", "Tiny Creator", "24"),
        ]}
        error_response = self.Response({})

        def raise_http_error():
            raise requests.HTTPError("500 Server Error")

        error_response.raise_for_status = raise_http_error
        with patch.object(
            discovery.requests, "get",
            side_effect=[self.Response(video_payload), error_response],
        ):
            rows, error = discovery.fetch_market_shorts(
                "KR", api_key="test-key",
                now=datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc),
            )
        self.assertIsNone(error)
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["subscriber_count"])
        self.assertIsNone(rows[0]["outlier_ratio"])
        self.assertFalse(rows[0]["outlier_eligible"])

    def test_auto_music_topic_channels_are_flagged_with_raw_scores_preserved(self):
        video_payload = {"items": [
            # Auto-generated YouTube Music artist channel ("- Topic" + categoryId 10).
            self._video("vidmusic1", 830_000, "UCtopic001", "MINAMI - Topic", "10"),
            # Regular channel name, but the Music category (categoryId 10).
            self._video("vidmusic2", 20_000, "UCmusic002", "Regular Artist", "10"),
            # Ordinary channel: a real small-channel outlier.
            self._video("vidnorml3", 30_000, "UCsmall001", "Tiny Creator", "24"),
        ]}
        channel_payload = {"items": [
            {"id": "UCtopic001", "statistics": {"subscriberCount": "422", "hiddenSubscriberCount": False}},
            {"id": "UCmusic002", "statistics": {"subscriberCount": "1000", "hiddenSubscriberCount": False}},
            {"id": "UCsmall001", "statistics": {"subscriberCount": "100", "hiddenSubscriberCount": False}},
        ]}
        with patch.object(
            discovery.requests, "get",
            side_effect=[self.Response(video_payload), self.Response(channel_payload)],
        ):
            rows, error = discovery.fetch_market_shorts(
                "KR", api_key="test-key",
                now=datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc),
            )
        self.assertIsNone(error)
        by_id = {row["source_url"].rsplit("=", 1)[-1]: row for row in rows}
        topic = by_id["vidmusic1"]
        # Noise guard: flagged, not eligible for the Outlier ranking...
        self.assertTrue(topic["is_auto_music_topic"])
        self.assertFalse(topic["outlier_eligible"])
        # ...but the raw subscriber_count and outlier_ratio are preserved, not hidden.
        self.assertEqual(topic["subscriber_count"], 422)
        self.assertEqual(topic["outlier_ratio"], round(830_000 / 422, 2))
        category_music = by_id["vidmusic2"]
        self.assertTrue(category_music["is_auto_music_topic"])
        self.assertFalse(category_music["outlier_eligible"])
        self.assertEqual(category_music["outlier_ratio"], 20.0)
        normal = by_id["vidnorml3"]
        self.assertFalse(normal["is_auto_music_topic"])
        self.assertTrue(normal["outlier_eligible"])
        self.assertEqual(normal["subscriber_count"], 100)
        self.assertEqual(normal["outlier_ratio"], 300.0)
        self.assertTrue(discovery.is_auto_music_topic("Joo Woojae - Topic", None))
        self.assertTrue(discovery.is_auto_music_topic("someone", "10"))
        self.assertFalse(discovery.is_auto_music_topic("Tiny Creator", "24"))
        self.assertFalse(discovery.is_auto_music_topic(None, None))

    def test_channel_subscriber_lookup_batches_50_ids_per_call(self):
        ids = [f"UC{i:08d}" for i in range(51)]

        def fake_get(url, params=None, timeout=None):
            if url != discovery.CHANNELS_URL:
                raise AssertionError(url)
            batch = params["id"].split(",")
            return self.Response({"items": [
                {"id": channel_id, "statistics": {"subscriberCount": "100", "hiddenSubscriberCount": False}}
                for channel_id in batch
            ]})

        with patch.object(discovery.requests, "get", side_effect=fake_get) as get:
            counts = discovery.fetch_channel_subscriber_counts(ids, api_key="test-key")
        self.assertEqual(get.call_count, 2)
        self.assertEqual(len(get.call_args_list[0].kwargs["params"]["id"].split(",")), 50)
        self.assertEqual(len(get.call_args_list[1].kwargs["params"]["id"].split(",")), 1)
        self.assertEqual(len(counts), 51)
        self.assertTrue(all(value == 100 for value in counts.values()))

    def test_invalid_channel_ids_are_not_queried(self):
        with patch.object(discovery.requests, "get") as get:
            counts = discovery.fetch_channel_subscriber_counts(
                ["short", "bad id!", "../x", None, ""], api_key="test-key",
            )
        self.assertEqual(counts, {})
        get.assert_not_called()

    def test_viral_search_rows_get_outlier_scores_and_music_flag(self):
        search_payload = {"items": [
            {"id": {"kind": "youtube#video", "videoId": "search01"},
             "snippet": {"title": "Flash mob", "liveBroadcastContent": "none"}},
        ]}
        detail_payload = {"items": [
            {"id": "search01",
             "snippet": {"title": "Flash mob", "publishedAt": "2026-12-15T09:00:00Z",
                         "channelId": "UCsearch1", "channelTitle": "Flash Crew", "categoryId": "23"},
             "contentDetails": {"duration": "PT60S"},
             "statistics": {"viewCount": "48000"}},
        ]}
        channel_payload = {"items": [
            {"id": "UCsearch1", "statistics": {"subscriberCount": "240", "hiddenSubscriberCount": False}},
        ]}
        with patch.object(
            discovery.requests, "get",
            side_effect=[self.Response(search_payload), self.Response(detail_payload), self.Response(channel_payload)],
        ) as get:
            rows, error = discovery.fetch_market_viral_search(
                "KR", rotation=1, api_key="test-key",
                now=datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc),
            )
        self.assertIsNone(error)
        self.assertEqual(get.call_count, 3)
        self.assertEqual(get.call_args_list[2].args[0], discovery.CHANNELS_URL)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["subscriber_count"], 240)
        self.assertEqual(rows[0]["outlier_ratio"], 200.0)
        self.assertFalse(rows[0]["is_auto_music_topic"])
        self.assertTrue(rows[0]["outlier_eligible"])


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
        self.assertEqual(search_params["q"], "아이돌 챌린지")
        self.assertEqual([row["topic"] for row in rows], ["Flash mob fast", "Flash mob slow"])
        self.assertTrue(all(row["search_track"] == "viral_entertainment" for row in rows))
        self.assertTrue(all(row["track"] == "viral_entertainment" for row in rows))
        self.assertEqual(rows[0]["velocity_score"], 10000.0)
        self.assertEqual(rows[0]["format"], "short_duration_candidate")


class RotationCoverageAndWindowTests(unittest.TestCase):
    """2026-12-29: uncapped rotation reaches every KR query; 3-day window."""

    def test_search_published_window_is_three_days(self):
        self.assertEqual(discovery.SEARCH_PUBLISHED_DAYS, 3)
        search_payload = {"items": [
            {"id": {"kind": "youtube#video", "videoId": "abc12345"},
             "snippet": {"title": "직장인 공감 쇼츠", "liveBroadcastContent": "none"}},
        ]}
        detail_payload = {"items": []}

        class Response:
            def __init__(self, payload): self._payload = payload
            def raise_for_status(self): pass
            def json(self): return self._payload

        with patch.object(
            discovery.requests, "get",
            side_effect=[Response(search_payload), Response(detail_payload)],
        ) as get:
            discovery.fetch_market_viral_search(
                "KR", rotation=1, api_key="test-key",
                now=datetime(2026, 12, 29, 0, 0, tzinfo=timezone.utc),
            )
        params = get.call_args_list[0].kwargs["params"]
        self.assertEqual(params["publishedAfter"], "2026-12-26T00:00:00Z")

    def test_successive_rotation_steps_reach_every_kr_query(self):
        seen = set()
        for step in range(0, 40):
            selected = discovery.viral_search_query_with_track("KR", step)
            self.assertIsNotNone(selected)
            seen.add(selected)
        by_track = discovery.VIRAL_SEARCH_QUERIES_BY_TRACK["KR"]
        expected = {
            (query, track)
            for track in discovery.SEARCH_TRACKS
            for query in by_track[track]
        }
        self.assertEqual(seen, expected)

    def test_http_error_reason_keeps_status_code(self):
        import requests

        response = requests.Response()
        response.status_code = 403
        error = requests.HTTPError("403 Client Error: quotaExceeded", response=response)
        with patch.object(discovery.requests, "get", side_effect=error):
            rows, reason = discovery.fetch_market_viral_search(
                "KR", query="직장인 공감", api_key="test-key",
                now=datetime(2026, 12, 29, 0, 0, tzinfo=timezone.utc),
            )
        self.assertEqual(rows, [])
        self.assertEqual(reason, "HTTPError_403")

    def test_provider_error_reason_without_response_is_plain_name(self):
        import requests

        self.assertEqual(discovery.provider_error_reason(requests.Timeout("t")), "Timeout")


class KRCategoryChartTests(unittest.TestCase):
    def test_verified_kr_categories_only(self):
        self.assertEqual(
            discovery.KR_CHART_CATEGORIES,
            {"23": "Comedy", "24": "Entertainment", "28": "Science & Technology",
             "15": "Pets & Animals", "26": "Howto & Style"},
        )
        for skipped in ("20", "22", "25"):
            self.assertNotIn(skipped, discovery.KR_CHART_CATEGORIES)
        self.assertEqual(discovery.fetch_market_category_chart("KR", "20", api_key="k"), ([], "invalid_category"))

    def test_category_chart_passes_video_category_id_and_names_source(self):
        video_payload = {"items": [
            {"id": "comedy0001",
             "snippet": {"title": "직장인 공감 쇼츠", "publishedAt": "2026-12-28T09:00:00Z",
                         "channelId": "UCcomedy01", "channelTitle": "Office Humor", "categoryId": "23"},
             "contentDetails": {"duration": "PT40S"},
             "statistics": {"viewCount": "1200000"}},
        ]}
        channel_payload = {"items": [
            {"id": "UCcomedy01", "statistics": {"subscriberCount": "40000", "hiddenSubscriberCount": False}},
        ]}

        class Response:
            def __init__(self, payload): self._payload = payload
            def raise_for_status(self): pass
            def json(self): return self._payload

        discovery.quota_reset()
        with patch.object(
            discovery.requests, "get",
            side_effect=[Response(video_payload), Response(channel_payload)],
        ) as get:
            rows, error = discovery.fetch_market_category_chart(
                "KR", "23", api_key="test-key",
                now=datetime(2026, 12, 29, 0, 0, tzinfo=timezone.utc),
            )
        self.assertIsNone(error)
        params = get.call_args_list[0].kwargs["params"]
        self.assertEqual(params["chart"], "mostPopular")
        self.assertEqual(params["regionCode"], "KR")
        self.assertEqual(params["videoCategoryId"], "23")
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["source_name"], "YouTube KR차트 Comedy")
        self.assertEqual(row["chart_scope"], "category_chart")
        self.assertEqual(row["chart_category_id"], "23")
        self.assertEqual(row["region"], "KR")
        self.assertTrue(row["outlier_eligible"])
        self.assertFalse(row["is_auto_music_topic"])
        # videos.list (1) + channels.list (1) = 2 units for the category chart.
        self.assertEqual(discovery.quota_report({})["units_this_run"], 2)


if __name__ == "__main__":
    unittest.main()
