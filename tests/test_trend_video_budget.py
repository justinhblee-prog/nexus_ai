"""YouTube (video) rows must keep a minimum share of the trend response budget.

2026-12-19 regression: the public fallback snapshot collected 140 YouTube
most-popular videos (KR 7, US 17, JP 8, ...) but the 100-row allocation and its
``(rank_no, topic)`` ordering let Google Trends / Google News rank-1 rows take
every seat, so the dashboard showed 0 YouTube signals.
"""
from __future__ import annotations

import importlib
import os
import sys
import types
import unittest
from unittest.mock import Mock, patch

from starlette.requests import Request

from hosted_intelligence import build_intelligence_snapshot, build_source_inventory
from hosted_trend_store import read_shared_trends
from trend_fallback_limits import (
    allocate_trend_fallback_items,
    trend_fallback_is_video_item,
    trend_fallback_region_limits,
)


def _trend(region: str, rank: int, index: int) -> dict:
    return {
        "region": region,
        "rank_no": rank,
        "source_rank": rank,
        "topic": f"{region} Google Trends topic {index}",
        "source_name": f"Google Trends {region}",
        "source_url": f"https://trends.google.com/trending?geo={region}",
        "source_status": "success",
        "stale": False,
    }


def _news(region: str, rank: int, index: int) -> dict:
    return {
        "region": region,
        "rank_no": rank,
        "source_rank": rank,
        "topic": f"{region} Google News topic {index}",
        "source_name": f"Google News {region}",
        "source_url": f"https://news.google.com/rss/search?q={region}",
        "source_status": "success",
        "stale": False,
    }


def _youtube(region: str, rank: int, index: int) -> dict:
    return {
        "region": region,
        "rank_no": rank,
        "source_rank": rank,
        "topic": f"{region} YouTube short {index}",
        "source_name": "YouTube mostPopular",
        "source_url": f"https://www.youtube.com/watch?v=vid{region}{index:04d}",
        "source_status": "success",
        "stale": False,
        "video_format": "short_duration_candidate",
    }


def _region_rows(region: str, youtube_count: int, trends: int = 30, news: int = 10) -> list[dict]:
    # Google Trends/News rank first: this is what used to crowd YouTube out.
    rows = [_trend(region, rank, rank) for rank in range(1, trends + 1)]
    rows += [_news(region, rank, rank) for rank in range(1, news + 1)]
    rows += [_youtube(region, rank, rank) for rank in range(1, youtube_count + 1)]
    return rows


class VideoBudgetAllocationTests(unittest.TestCase):
    def test_video_source_detection_covers_youtube_only_rows(self):
        self.assertTrue(trend_fallback_is_video_item(_youtube("KR", 1, 1)))
        self.assertFalse(trend_fallback_is_video_item(_trend("KR", 1, 1)))
        self.assertFalse(trend_fallback_is_video_item({"source_name": "Google News KR"}))
        self.assertTrue(trend_fallback_is_video_item({"source_url": "https://youtu.be/abc"}))
        self.assertFalse(trend_fallback_is_video_item(None))

    def test_region_limits_stay_unchanged_for_backwards_compatibility(self):
        self.assertEqual(sum(trend_fallback_region_limits(["KR", "US", "JP", "GB"]).values()), 100)
        self.assertEqual(trend_fallback_region_limits(["KR", "US", "JP", "GB"]), {"GB": 25, "JP": 25, "KR": 25, "US": 25})

    def test_collected_youtube_rows_survive_the_100_row_fallback_slice(self):
        by_region = {
            "KR": _region_rows("KR", 7),
            "US": _region_rows("US", 17),
            "JP": _region_rows("JP", 8),
            "GB": _region_rows("GB", 5),
        }
        selected = allocate_trend_fallback_items(by_region)
        self.assertLessEqual(len(selected), 100)
        self.assertEqual(len(selected), 100)
        videos = [item for item in selected if trend_fallback_is_video_item(item)]
        self.assertGreaterEqual(len(videos), 20)
        self.assertEqual({item["region"] for item in videos}, {"KR", "US", "JP", "GB"})
        # Video rows were NOT the lowest-ranked rows; they are included by reservation.
        # 2026-12-19: the video share rose from 20% to 38%, so the global top-up
        # fills US Shorts up to its 17 collected videos instead of stopping at 5.
        self.assertTrue(all(int(item["rank_no"]) <= 17 for item in videos))
        # Every market still keeps its best-ranked search/news rows (no market dropped).
        self.assertEqual({item["region"] for item in selected}, {"KR", "US", "JP", "GB"})
        for region in ("KR", "US", "JP", "GB"):
            region_items = [item for item in selected if item["region"] == region]
            self.assertEqual(len(region_items), 25)
            self.assertEqual(region_items[0]["rank_no"], 1)
            self.assertTrue(any("Google Trends" in item["source_name"] for item in region_items))

    def test_youtube_keeps_a_global_share_even_when_all_46_markets_fall_back(self):
        by_region = {f"M{i:02d}": _region_rows(f"M{i:02d}", 0, trends=4, news=2) for i in range(36)}
        for region in ("KR", "US", "JP", "GB", "CA", "AU", "DE", "FR", "SG", "IN"):
            by_region[region] = _region_rows(region, 14, trends=4, news=2)
        selected = allocate_trend_fallback_items(by_region)
        self.assertEqual(len(selected), 100)
        videos = [item for item in selected if trend_fallback_is_video_item(item)]
        self.assertGreaterEqual(len(videos), 20)
        per_region_videos = [sum(1 for item in selected if item["region"] == region and trend_fallback_is_video_item(item)) for region in by_region]
        self.assertLessEqual(max(per_region_videos), 3)

    def test_no_video_collected_keeps_the_old_rank_only_allocation(self):
        by_region = {
            "JP": [{"region": "JP", "rank_no": rank, "topic": f"JP fallback {rank}"} for rank in range(1, 31)],
            "GB": [{"region": "GB", "rank_no": 1, "topic": "GB fallback"}],
        }
        selected = allocate_trend_fallback_items(by_region)
        self.assertEqual(len(selected), 26)
        self.assertEqual(sum(1 for item in selected if item["region"] == "JP"), 25)
        self.assertEqual(sum(1 for item in selected if item["region"] == "GB"), 1)


class SnapshotVideoShareTests(unittest.TestCase):
    def test_snapshot_keeps_video_rows_when_search_and_news_fill_the_limit(self):
        rows = []
        for index in range(1, 101):
            rows.append({
                "topic": f"AI agent news {index}",
                "country_code": "US",
                "source": "Google News US",
                "source_url": f"https://news.google.com/rss/search?q={index}",
                "source_status": "success",
                "stale": False,
                "rank_no": index,
                "observed_at": "2026-12-19T00:00:00Z",
            })
        for index in range(1, 21):
            rows.append({
                "topic": f"Shorts dance challenge {index}",
                "country_code": "KR",
                "source": "YouTube mostPopular",
                "source_url": f"https://www.youtube.com/watch?v=short{index:04d}",
                "source_status": "success",
                "stale": False,
                "video_format": "short_duration_candidate",
                "video_performance_evidence": True,
                "views": 120000,
                "rank_no": index,
                "observed_at": "2026-12-19T00:00:00Z",
            })
        snapshot = build_intelligence_snapshot(rows, limit=100)
        trends = snapshot["trends"]
        self.assertEqual(len(trends), 100)
        youtube = [item for item in trends if "youtube" in str(item.get("source") or "").lower()]
        self.assertGreaterEqual(len(youtube), 20)
        # Order follows the input (best search/news first, then the reserved videos).
        self.assertEqual(trends[0]["topic"], "AI agent news 1")

    def test_snapshot_without_via_video_leaves_small_limits_untouched(self):
        rows = [{"topic": f"topic {i}", "country_code": "KR", "source": "Google Trends KR"} for i in range(10)]
        snapshot = build_intelligence_snapshot(rows, limit=5)
        self.assertEqual([item["topic"] for item in snapshot["trends"]], [f"topic {i}" for i in range(5)])

    def test_source_inventory_reports_youtube_collected_when_videos_survive(self):
        rows = []
        for index in range(1, 31):
            rows.append({"topic": f"Trend {index}", "country_code": "KR", "source": "Google Trends KR"})
        for index in range(1, 9):
            rows.append({"topic": f"Shorts {index}", "country_code": "KR", "source": "YouTube mostPopular",
                         "source_url": f"https://www.youtube.com/watch?v=v{index}"})
        snapshot = build_intelligence_snapshot(rows, limit=20)
        inventory = build_source_inventory(snapshot["trends"], None, True)
        youtube = next(item for item in inventory if item["id"] == "youtube")
        self.assertEqual(youtube["status"], "collected")
        self.assertGreater(youtube["count"], 0)


class TrendEndpointVideoIntegrationTests(unittest.TestCase):
    USER_ID = "11111111-1111-4111-8111-111111111111"
    WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"

    @classmethod
    def setUpClass(cls):
        cls.env_patch = patch.dict(os.environ, {
            "NEXUS_API_PASSWORD": "unit-test-password-12",
            "NEXUS_SESSION_SECRET": "s" * 48,
            "NEXUS_HOSTED_AUTH_ENABLED": "true",
            "NEXUS_SUPABASE_URL": "https://example-project.supabase.co",
            "NEXUS_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_test_key",
        })
        cls.env_patch.start()
        cls.stubs = {
            "video_maker": types.ModuleType("video_maker"),
            "yt_uploader": types.ModuleType("yt_uploader"),
            "trend_radar": types.ModuleType("trend_radar"),
        }
        cls.stubs["trend_radar"].MARKET_REGIONS = tuple((code,) for code in ("KR", "US", "JP", "GB"))
        cls.module_patch = patch.dict(sys.modules, cls.stubs)
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        cls.env_patch.stop()
        sys.modules.pop("api_server", None)

    def request(self):
        path = f"/api/hosted/workspaces/{self.WORKSPACE_ID}/trends"
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "GET", "scheme": "https", "path": path,
            "raw_path": path.encode(), "query_string": b"",
            "headers": [], "server": ("testserver", 443),
            "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": self.USER_ID, "role": "authenticated"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def test_trend_endpoint_returns_youtube_rows_from_the_fallback_snapshot(self):
        snapshot = {
            "items": _region_rows("KR", 7) + _region_rows("US", 17),
            "market_summary": {
                "KR": {"signal_count": 43, "source_count": 2},
                "US": {"signal_count": 53, "source_count": 2},
            },
            "scan": {"status": "success"},
        }
        shared = {
            "items": [],
            "market_summary": {
                "KR": {"signal_count": 0, "stale_signal_count": 0, "fresh_signal_count": 0},
                "US": {"signal_count": 0, "stale_signal_count": 0, "fresh_signal_count": 0},
            },
            "country_coverage": [
                {"region": "KR", "name": "대한민국", "coverage_status": "not_observed", "signal_count": 0},
                {"region": "US", "name": "미국", "coverage_status": "not_observed", "signal_count": 0},
            ],
            "scan": {"status": "success"},
            "scope": "shared_public_signals",
        }
        client = Mock()
        with patch.dict(os.environ, {"NEXUS_TREND_ON_DEMAND_ENABLED": "true"}), \
             patch.object(self.api, "_hosted_rest_client", return_value=client), \
             patch.object(self.api, "trend_radar", create=True) as radar, \
             patch.object(self.api, "read_shared_trends", return_value=shared):
            radar.fetch_public_trend_snapshot.return_value = snapshot
            result = self.api.hosted_workspace_trends(self.WORKSPACE_ID, self.request(), period="daily")
        # Two missing markets → two 25-row shares (50 rows), with a 5-row video
        # reservation inside each market budget (20% of 50 = 10 videos total).
        self.assertEqual(len(result["items"]), 50)
        youtube = [item for item in result["items"] if trend_fallback_is_video_item(item)]
        self.assertGreaterEqual(len(youtube), 10)
        self.assertEqual({item["region"] for item in youtube}, {"KR", "US"})
        for region in ("KR", "US"):
            self.assertGreaterEqual(sum(1 for item in youtube if item["region"] == region), 5)
        self.assertEqual(result["fallback_regions"], ["KR", "US"])
        # The intelligence snapshot built from the same rows keeps the YouTube rows, so
        # the "🎬 영상(유튜브·틱톡)" tab and the source inventory report YouTube > 0.
        rows = [{
            **item,
            "country_code": item.get("region"),
            "category": item.get("category") or "",
        } for item in result["items"]]
        intelligence = build_intelligence_snapshot(rows, limit=100)
        self.assertGreaterEqual(sum(1 for item in intelligence["trends"] if "youtube" in str(item.get("source") or "").lower()), 10)
        inventory = build_source_inventory(intelligence["trends"], None, True)
        youtube_chip = next(item for item in inventory if item["id"] == "youtube")
        self.assertEqual(youtube_chip["status"], "collected")
        self.assertGreater(youtube_chip["count"], 0)


class SharedStoreVideoShareTests(unittest.TestCase):
    """The shared public_trend_signals slice must not drop collected video rows.

    2026-12-19 production: the daily shared store fed ``read_shared_trends`` which
    returned ``all_items[:100]`` in ``rank_no asc`` order, so rank-1 Google
    Trends/News rows of 46 markets filled the slice before any YouTube row could
    reach ``build_intelligence_snapshot`` (video tab = 0).
    """

    def _rows(self):
        rows = [_trend(region, 1, index) for index, region in enumerate(["US", "GB", "JP", "DE"] * 30, start=1)]
        rows += [_youtube(region, rank, rank) for region in ("US", "GB", "JP", "DE") for rank in range(1, 11)]
        return rows

    def test_shared_store_slice_keeps_the_video_minimum_share(self):
        rows = self._rows()
        self.assertGreater(len(rows), 100)
        client = Mock()
        client.select.side_effect = [rows, [{"status": "success", "source_summary": {}}], []]
        result = read_shared_trends(client, limit=100)
        items = result["items"]
        self.assertEqual(len(items), 100)
        youtube = [item for item in items if trend_fallback_is_video_item(item)]
        self.assertGreaterEqual(len(youtube), 20)
        # Provider order is preserved for what stays: the slice still starts with a search row.
        self.assertFalse(trend_fallback_is_video_item(items[0]))
        # The query is deep enough to reach YouTube ranks beyond rank 1..4.
        self.assertEqual(client.select.call_args_list[0].args[1]["limit"], "1000")

    def test_shared_store_slice_without_video_rows_is_unchanged(self):
        rows = [_trend("US", 1, index) for index in range(1, 131)]
        client = Mock()
        client.select.side_effect = [rows, [{"status": "success", "source_summary": {}}], []]
        result = read_shared_trends(client, limit=100)
        self.assertEqual([item["topic"] for item in result["items"]], [row["topic"] for row in rows[:100]])


if __name__ == "__main__":
    unittest.main()
