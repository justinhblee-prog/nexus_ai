import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

from trend_radar import HN_TOP_STORIES_URL, MARKET_REGIONS, RSS_FEEDS

_SPEC = importlib.util.spec_from_file_location("nexus_feed_connectivity", Path("scripts/check-feed-connectivity.py"))
_FEED_CONNECTIVITY = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_FEED_CONNECTIVITY)


class FeedConnectivityContractTests(unittest.TestCase):
    def test_hacker_news_connectivity_is_reported_as_global_not_us(self):
        class Response:
            def raise_for_status(self):
                return None

            def json(self):
                return list(range(1, 501))

        with patch.object(_FEED_CONNECTIVITY.requests, "get", return_value=Response()):
            result = _FEED_CONNECTIVITY.check_hacker_news()

        self.assertTrue(result["ok"])
        self.assertEqual(result["region"], "GLOBAL")
        self.assertEqual(result["items"], 500)

    def test_configured_sources_cover_registered_markets_and_live_hacker_news(self):
        self.assertEqual({region for region, _, _ in RSS_FEEDS}, {region for region, *_ in MARKET_REGIONS})
        self.assertEqual(len(RSS_FEEDS), len(MARKET_REGIONS) * 2 + 1)
        self.assertTrue(all(url.startswith("https://") for _, _, url in RSS_FEEDS))
        self.assertTrue(HN_TOP_STORIES_URL.startswith("https://"))
        self.assertIn("Google News KR", {label for _, label, _ in RSS_FEEDS})
        self.assertIn("Google News US", {label for _, label, _ in RSS_FEEDS})
        self.assertIn("Google News JP", {label for _, label, _ in RSS_FEEDS})
        self.assertIn("Google News GB", {label for _, label, _ in RSS_FEEDS})
        from urllib.parse import parse_qs, urlsplit

        korea_news_url = next(url for region, label, url in RSS_FEEDS if region == "KR" and label == "Google News KR")
        korea_news_query = parse_qs(urlsplit(korea_news_url).query)
        self.assertEqual(korea_news_query, {"hl": ["ko"], "gl": ["KR"], "ceid": ["KR:ko"]})
        self.assertNotIn("ko-KR", korea_news_url)
        self.assertIn("BBC News", {label for _, label, _ in RSS_FEEDS})
        for region in ("KR", "US", "JP", "GB"):
            self.assertIn("Google Trends " + region, {label for _, label, _ in RSS_FEEDS})


if __name__ == "__main__":
    unittest.main()
