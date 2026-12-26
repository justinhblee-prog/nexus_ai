"""Public key-free SNS/community viral sources (Reddit, Bluesky, Mastodon, Lemmy)."""
from __future__ import annotations

import json
import unittest
from unittest.mock import Mock, patch

import social_viral_sources as svs


class _FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status
        self.content = json.dumps(payload).encode("utf-8") if payload is not None else b""

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


REDDIT_PAYLOAD = {
    "data": {"children": [
        {"data": {"title": "New viral skincare gadget review", "score": 1200, "permalink": "/r/SkincareAddiction/comments/abc/x/",
                  "created_utc": 1766000000, "num_comments": 45, "subreddit_name_prefixed": "r/SkincareAddiction",
                  "stickied": False, "over_18": False}},
        {"data": {"title": "Moderator pinned post", "score": 99, "permalink": "/r/x/comments/pin/", "stickied": True}},
        {"data": {"title": "NSFW post", "score": 99, "permalink": "/r/x/comments/nsfw/", "over_18": True}},
        {"data": {"title": "Gadget deal haul", "score": 800, "permalink": "/r/gadgets/comments/def/y/",
                  "created_utc": 1766000100, "num_comments": 12, "subreddit_name_prefixed": "r/gadgets"}},
    ]}
}


class RedditAdapterTests(unittest.TestCase):
    def test_parse_listing_skips_stickied_and_nsfw_and_keeps_upvotes(self):
        rows = svs.parse_reddit_listing(REDDIT_PAYLOAD, "US", "Reddit US")
        self.assertEqual([row["topic"] for row in rows], [
            "New viral skincare gadget review", "Gadget deal haul",
        ])
        first = rows[0]
        self.assertEqual(first["source_score"], 1200)
        self.assertEqual(first["source_score_label"], "Reddit upvotes")
        self.assertEqual(first["source_url"], "https://www.reddit.com/r/SkincareAddiction/comments/abc/x/")
        self.assertEqual(first["platform"], "reddit")
        self.assertEqual(first["source_category"], svs.SOCIAL_CATEGORY)
        self.assertEqual(first["region"], "US")
        self.assertEqual(rows[1]["source_rank"], 2)

    def test_first_reddit_request_sends_descriptive_user_agent(self):
        session = Mock()
        session.get.return_value = _FakeResponse(REDDIT_PAYLOAD)
        with patch.dict("os.environ", {"NEXUS_REDDIT_VIRAL_ENABLED": "true"}):
            items, sources = svs.fetch_reddit_sources(
                session=session, feeds=(("popular", "GLOBAL", "Reddit r/popular", 10),),
            )
        self.assertEqual(len(items), 2)
        self.assertIn("Reddit r/popular", sources)
        self.assertEqual(sources["Reddit r/popular"]["status"], "success")
        headers = session.get.call_args.kwargs["headers"]
        self.assertIn("NEXUS-STUDIO-PRO", headers["User-Agent"])
        self.assertIn("reddit.com/r/popular", session.get.call_args.args[0])

    def test_blocked_reddit_403_falls_back_without_failing_the_scan(self):
        # 2026-12-26 rework: the skip is explicit in the snapshot/report --
        # every feed is present with status "skipped" instead of sources={}.
        session = Mock()
        session.get.return_value = _FakeResponse({}, status=403)
        with patch.dict("os.environ", {"NEXUS_REDDIT_VIRAL_ENABLED": "true"}):
            items, sources = svs.fetch_reddit_sources(
                session=session,
                feeds=(("popular", "GLOBAL", "Reddit r/popular", 10), ("korea", "KR", "Reddit KR", 6)),
            )
        self.assertEqual(items, [])
        self.assertEqual(set(sources), {"Reddit r/popular", "Reddit KR"})
        for source in sources.values():
            self.assertEqual(source["status"], "skipped")
            self.assertEqual(source["item_count"], 0)
            self.assertIn("HTTP 403", source["error"])
            self.assertIn("skipped", source["error"])
        # The probe failed → remaining subreddit calls are skipped.
        self.assertEqual(session.get.call_count, 1)

    def test_subreddit_failure_is_isolated_after_successful_probe(self):
        def fake_get(url, headers=None, timeout=None):
            if "popular" in url:
                return _FakeResponse(REDDIT_PAYLOAD)
            if "korea" in url:
                return _FakeResponse({"data": {"children": [
                    {"data": {"title": "한국 밈 신상템 후기", "score": 500, "permalink": "/r/korea/comments/k1/",
                              "subreddit_name_prefixed": "r/korea"}},
                ]}})
            return _FakeResponse({}, status=429)

        session = Mock()
        session.get.side_effect = fake_get
        with patch.dict("os.environ", {"NEXUS_REDDIT_VIRAL_ENABLED": "true"}):
            items, sources = svs.fetch_reddit_sources(
                session=session,
                feeds=(
                    ("popular", "GLOBAL", "Reddit r/popular", 10),
                    ("korea", "KR", "Reddit KR", 6),
                    ("gadgets", "US", "Reddit US", 6),
                ),
            )
        self.assertEqual(sources["Reddit KR"]["status"], "success")
        self.assertEqual(sources["Reddit US"]["status"], "failed")
        self.assertEqual(sum(1 for row in items if row["region"] == "KR"), 1)


BLUESKY_PAYLOAD = {"topics": [
    {"link": "/profile/did:plc:x/feed/1", "description": "Users share viral skincare finds",
     "topic": "Winter skincare finds", "displayName": "Winter skincare finds"},
    {"topic": "", "displayName": ""},
]}

MASTODON_PAYLOAD = [
    {"name": "Caturday", "url": "https://mastodon.social/tags/caturday",
     "history": [{"day": "1", "accounts": "212", "uses": "235"}]},
    {"name": "AIglasses", "url": "https://mastodon.social/tags/aiglasses",
     "history": [{"day": "1", "accounts": "40", "uses": "55"}]},
]

LEMMY_PAYLOAD = {"posts": [
    {"post": {"id": 1, "name": "Best budget robot vacuum test", "url": "https://example.com/review",
              "nsfw": False, "deleted": False, "removed": False},
     "counts": {"score": 88, "comments": 14}},
    {"post": {"id": 2, "name": "NSFW post", "url": "https://example.com/nsfw", "nsfw": True},
     "counts": {"score": 5, "comments": 0}},
]}


class PublicSnsParsersTests(unittest.TestCase):
    def test_bluesky_topics_parser(self):
        rows = svs.parse_bluesky_topics(BLUESKY_PAYLOAD)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["topic"], "Winter skincare finds")
        self.assertEqual(rows[0]["source_url"], "https://bsky.app/profile/did:plc:x/feed/1")
        self.assertEqual(rows[0]["platform"], "bluesky")
        self.assertIn("viral skincare", rows[0]["ai_reason"])

    def test_mastodon_tags_parser_scores_recent_uses(self):
        rows = svs.parse_mastodon_tags(MASTODON_PAYLOAD)
        self.assertEqual([row["topic"] for row in rows], ["#Caturday", "#AIglasses"])
        self.assertEqual(rows[0]["source_score"], 235)
        self.assertEqual(rows[0]["source_score_label"], "Mastodon 최근 사용 수")
        self.assertEqual(rows[0]["platform"], "mastodon")

    def test_lemmy_posts_parser_skips_nsfw(self):
        rows = svs.parse_lemmy_posts(LEMMY_PAYLOAD)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["topic"], "Best budget robot vacuum test")
        self.assertEqual(rows[0]["source_score"], 88)
        self.assertEqual(rows[0]["comments"], 14)
        self.assertEqual(rows[0]["platform"], "lemmy")


RSS_PAYLOAD = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>BBC Entertainment</title>
<item><title>Viral flash mob takes over station</title>
<link>https://www.bbc.com/news/articles/example1</link>
<pubDate>Sat, 26 Dec 2026 01:00:00 GMT</pubDate></item>
<item><title>AI short film wins festival prize</title>
<link>https://www.bbc.com/news/articles/example2</link>
<pubDate>Sat, 26 Dec 2026 00:30:00 GMT</pubDate></item>
<item><title>No link item</title></item>
</channel></rss>"""

ATOM_PAYLOAD = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015">
<entry><yt:videoId>abc12345678</yt:videoId><title>Channel viral clip</title>
<link rel="alternate" href="https://www.youtube.com/watch?v=abc12345678"/>
<published>2026-12-26T00:00:00+00:00</published></entry>
</feed>"""


class _FakeRssResponse:
    def __init__(self, content, status=200):
        self.content = content
        self.text = content.decode("utf-8", "ignore") if isinstance(content, bytes) else content
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            raise requests.HTTPError(f"HTTP {self.status_code}")


class RssSourceTests(unittest.TestCase):
    def test_parse_rss_items_keeps_title_url_and_published_at(self):
        rows = svs.parse_rss_items(RSS_PAYLOAD)
        self.assertEqual(
            [row["topic"] for row in rows],
            ["Viral flash mob takes over station", "AI short film wins festival prize"],
        )
        self.assertEqual(rows[0]["source_url"], "https://www.bbc.com/news/articles/example1")
        self.assertEqual(rows[0]["published_at"], "2026-12-26T01:00:00+00:00")
        self.assertEqual(rows[0]["platform"], "rss")
        self.assertEqual(rows[0]["source_name"], svs.RSS_SOURCE)

    def test_parse_atom_feed_for_youtube_channel_rss(self):
        rows = svs.parse_rss_items(ATOM_PAYLOAD, source_name="YouTube 채널 RSS")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source_url"], "https://www.youtube.com/watch?v=abc12345678")
        self.assertEqual(rows[0]["published_at"], "2026-12-26T00:00:00+00:00")

    def test_parse_rss_rejects_garbage_and_doctype(self):
        self.assertEqual(svs.parse_rss_items(b"not xml"), [])
        self.assertEqual(svs.parse_rss_items(b'<!DOCTYPE rss [<!ENTITY x "y">]><rss/>'), [])
        self.assertEqual(svs.parse_rss_items(None), [])

    def test_fetch_rss_source_failure_is_isolated(self):
        session = Mock()
        session.get.return_value = _FakeRssResponse(b"", status=503)
        with patch.dict("os.environ", {"NEXUS_RSS_VIRAL_ENABLED": "true"}):
            items, sources = svs.fetch_rss_source(session=session)
        self.assertEqual(items, [])
        self.assertEqual(sources[svs.RSS_SOURCE]["status"], "failed")
        self.assertIn("HTTP 503", sources[svs.RSS_SOURCE]["error"])

    def test_snapshot_reports_reddit_skipped_and_keeps_other_sources(self):
        def fake_get(url, headers=None, timeout=None):
            if "reddit" in url:
                return _FakeResponse({}, status=403)
            if "rss" in url or "bbci" in url:
                return _FakeRssResponse(RSS_PAYLOAD)
            return _FakeResponse({}, status=404)

        session = Mock()
        session.get.side_effect = fake_get
        with patch.dict("os.environ", {
            "NEXUS_SOCIAL_VIRAL_ENABLED": "true",
            "NEXUS_REDDIT_VIRAL_ENABLED": "true",
            "NEXUS_BLUESKY_TRENDS_ENABLED": "false",
            "NEXUS_MASTODON_TRENDS_ENABLED": "false",
            "NEXUS_LEMMY_HOT_ENABLED": "false",
            "NEXUS_RSS_VIRAL_ENABLED": "true",
        }):
            snapshot = svs.fetch_social_viral_snapshot(session=session)
        self.assertEqual(snapshot["sources"]["Reddit r/popular"]["status"], "skipped")
        self.assertIn("HTTP 403", snapshot["sources"]["Reddit r/popular"]["error"])
        self.assertEqual(snapshot["sources"][svs.RSS_SOURCE]["status"], "success")
        self.assertEqual(len(snapshot["items"]), 2)


class SocialSnapshotTests(unittest.TestCase):
    def test_snapshot_combines_all_sources_and_isolates_failures(self):
        def fake_get(url, headers=None, timeout=None):
            if "reddit" in url:
                return _FakeResponse(REDDIT_PAYLOAD)
            if "bsky" in url:
                return _FakeResponse(BLUESKY_PAYLOAD)
            if "mastodon" in url:
                return _FakeResponse(MASTODON_PAYLOAD)
            if "lemmy" in url:
                return _FakeResponse({}, status=500)
            if "rss" in url or "bbci" in url:
                return _FakeRssResponse(RSS_PAYLOAD)
            return _FakeResponse({}, status=404)

        session = Mock()
        session.get.side_effect = fake_get
        with patch.dict("os.environ", {
            "NEXUS_SOCIAL_VIRAL_ENABLED": "true",
            "NEXUS_REDDIT_VIRAL_ENABLED": "true",
            "NEXUS_BLUESKY_TRENDS_ENABLED": "true",
            "NEXUS_MASTODON_TRENDS_ENABLED": "true",
            "NEXUS_LEMMY_HOT_ENABLED": "true",
            "NEXUS_RSS_VIRAL_ENABLED": "true",
        }), patch.object(svs, "REDDIT_FEEDS", (("popular", "GLOBAL", "Reddit r/popular", 10),)):
            snapshot = svs.fetch_social_viral_snapshot(session=session)
        topics = [item["topic"] for item in snapshot["items"]]
        self.assertIn("New viral skincare gadget review", topics)
        self.assertIn("Winter skincare finds", topics)
        self.assertIn("#Caturday", topics)
        self.assertIn("Viral flash mob takes over station", topics)
        self.assertEqual(snapshot["sources"]["Bluesky 트렌드"]["status"], "success")
        self.assertEqual(snapshot["sources"]["Lemmy 인기글"]["status"], "failed")
        self.assertEqual(snapshot["sources"][svs.RSS_SOURCE]["status"], "success")
        # Per-region rank numbers are contiguous.
        global_ranks = [item["rank_no"] for item in snapshot["items"] if item["region"] == "GLOBAL"]
        self.assertEqual(global_ranks, list(range(1, len(global_ranks) + 1)))

    def test_disabled_flag_returns_empty(self):
        with patch.dict("os.environ", {"NEXUS_SOCIAL_VIRAL_ENABLED": "false"}):
            snapshot = svs.fetch_social_viral_snapshot(session=Mock())
        self.assertEqual(snapshot["items"], [])
        self.assertFalse(snapshot["enabled"])


class YozmFeedTests(unittest.TestCase):
    def test_keeps_meme_entries_with_title_link_and_date_only(self):
        from social_viral_sources import YOZM_SOURCE, fetch_yozm_source
        feed = (
            '<rss version="2.0"><channel>'
            '<item><title>월간 총정리</title><link>https://yozm.zip/month/2026-12</link></item>'
            '<item><title>[밈] 테스트 챌린지</title><link>https://yozm.zip/meme/abc</link>'
            '<description>본문</description></item></channel></rss>'
        ).encode("utf-8")

        class Response:
            content = feed

            def raise_for_status(self):
                return None

        class Session:
            def get(self, *args, **kwargs):
                return Response()

        rows, sources = fetch_yozm_source(session=Session())
        self.assertEqual([row["topic"] for row in rows], ["테스트 챌린지"])
        self.assertEqual((rows[0]["region"], rows[0]["rank_no"]), ("KR", 1))
        self.assertNotIn("본문", str(rows[0]))
        self.assertEqual(sources[YOZM_SOURCE]["item_count"], 1)


if __name__ == "__main__":
    unittest.main()
