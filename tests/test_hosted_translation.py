"""Automatic Korean title translation for live trend feeds.

The dashboard shows Korean labels, but public trend feeds arrive in their market's
language. These checks pin the contract of the additive translation layer:
non-Korean titles get a Korean reading, Korean/numeric text is left alone, the
provider is called once per text thanks to the cache, a slow provider never blocks
the response beyond its budget, and a failed provider is reported as untranslated
instead of inventing content.
"""
from __future__ import annotations

import asyncio
import importlib
import json
import os
import sys
import types
import unittest
from urllib.parse import quote
from unittest.mock import Mock, patch

from fastapi import HTTPException
from starlette.requests import Request

import hosted_translation

USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"

ENGLISH = "House of Lords to be scrapped in Burnham's 10-year plan as Palace seeks assurances on details"
NORWEGIAN = "Fullt nederlag for regjeringen etter skandalen"


class TranslationUnitTests(unittest.TestCase):
    def setUp(self):
        hosted_translation.clear_cache()

    def test_detects_titles_that_need_a_korean_reading(self):
        self.assertTrue(hosted_translation.needs_korean_translation(ENGLISH))
        self.assertTrue(hosted_translation.needs_korean_translation(NORWEGIAN))
        self.assertTrue(hosted_translation.needs_korean_translation("バーンリー10年計画"))
        self.assertFalse(hosted_translation.needs_korean_translation("AI 크리에이터 트렌드"))
        self.assertFalse(hosted_translation.needs_korean_translation("2026-12-18"))
        self.assertFalse(hosted_translation.needs_korean_translation("   "))
        self.assertFalse(hosted_translation.needs_korean_translation(None))

    def test_translate_texts_returns_korean_and_caches_the_result(self):
        calls = []

        def fake_request(text, target, timeout):
            calls.append((text, target))
            return "번역된 제목"

        with patch.object(hosted_translation, "_request_translation", side_effect=fake_request):
            first = hosted_translation.translate_texts([ENGLISH], "ko", budget_seconds=2.0)
            second = hosted_translation.translate_texts([ENGLISH], "ko", budget_seconds=2.0)
        self.assertEqual(first[0]["text"], "번역된 제목")
        self.assertTrue(first[0]["translated"])
        self.assertEqual(second[0]["text"], "번역된 제목")
        self.assertEqual(len(calls), 1, "a cached title must not be translated twice")

    def test_korean_and_blank_titles_are_not_sent_to_the_provider(self):
        with patch.object(hosted_translation, "_request_translation") as provider:
            items = hosted_translation.translate_texts(["AI 크리에이터 트렌드", "   ", "12345"], "ko")
        provider.assert_not_called()
        self.assertTrue(all(item["translated"] is False for item in items))
        self.assertEqual(items[0]["reason"], "already_localized")

    def test_provider_failure_is_reported_without_inventing_text(self):
        with patch.object(hosted_translation, "_request_translation", side_effect=TimeoutError("slow")):
            items = hosted_translation.translate_texts([NORWEGIAN], "ko", budget_seconds=2.0)
        self.assertEqual(items[0]["text"], None)
        self.assertFalse(items[0]["translated"])
        self.assertEqual(items[0]["reason"], "provider_unavailable")

    def test_disabled_provider_leaves_titles_untranslated(self):
        with patch.dict(os.environ, {"NEXUS_TRANSLATION_ENABLED": "false"}), patch.object(
            hosted_translation, "_request_translation"
        ) as provider:
            items = hosted_translation.translate_texts([ENGLISH], "ko", budget_seconds=1.0)
        provider.assert_not_called()
        self.assertFalse(items[0]["translated"])

    def test_enrich_snapshot_fills_title_ko_for_non_korean_trends_only(self):
        snapshot = {
            "trends": [
                {"topic": ENGLISH, "country_code": "GB"},
                {"topic": "AI 크리에이터 트렌드", "country_code": "KR"},
            ],
            "cross_market_topics": [{"topic": ENGLISH, "regions": ["GB", "US"]}],
        }
        with patch.object(hosted_translation, "_request_translation", return_value="상원 폐지 계획"):
            hosted_translation.enrich_snapshot(snapshot, target="ko", budget_seconds=2.0)
        self.assertEqual(snapshot["trends"][0]["title_ko"], "상원 폐지 계획")
        self.assertEqual(snapshot["trends"][0]["topic_ko"], "상원 폐지 계획")
        self.assertNotIn("title_ko", snapshot["trends"][1])
        self.assertEqual(snapshot["cross_market_topics"][0]["topic_ko"], "상원 폐지 계획")
        self.assertEqual(snapshot["translation"]["translated_count"], 1)

    def test_parse_response_joins_provider_segments(self):
        payload = b'[[["\xec\x83\x81\xec\x9b\x90 ", "House of Lords ", null, null, 10], ["\xed\x8f\x90\xec\xa7\x80", "to be scrapped", null, null, 10]], null, "en"]'
        self.assertEqual(hosted_translation._parse_response(payload), "상원 폐지")
        self.assertIsNone(hosted_translation._parse_response(b"not json"))

    def test_large_batch_translates_concurrently_and_keeps_order(self):
        import threading
        import time

        titles = [f"Noticia de prueba numero {index} sobre el senado {index}" for index in range(25)]
        lock = threading.Lock()
        state = {"active": 0, "peak": 0}

        def slow_request(text, target, timeout):
            with lock:
                state["active"] += 1
                state["peak"] = max(state["peak"], state["active"])
            time.sleep(0.05)
            with lock:
                state["active"] -= 1
            return "번역 " + text.rsplit(" ", 1)[-1].strip("s")

        with patch.object(hosted_translation, "_request_translation", side_effect=slow_request):
            started = time.monotonic()
            items = hosted_translation.translate_texts(titles, "ko", budget_seconds=3.0, max_items=25)
            elapsed = time.monotonic() - started
        self.assertEqual(len(items), 25)
        self.assertTrue(all(item["translated"] for item in items))
        self.assertEqual([item["source"] for item in items], titles)
        self.assertEqual(items[0]["text"], "번역 0")
        self.assertEqual(items[24]["text"], "번역 24")
        self.assertGreaterEqual(state["peak"], 2, "a 25-title batch must use parallel provider calls")
        self.assertLess(elapsed, 1.0, "parallel calls finish far faster than 25 sequential 50ms calls")

    def test_batch_larger_than_max_items_is_capped(self):
        titles = [f"Titular extranjero numero {index}" for index in range(30)]
        with patch.object(hosted_translation, "_request_translation", side_effect=lambda text, target, timeout: "번역"):
            items = hosted_translation.translate_texts(titles, "ko", budget_seconds=3.0)
        self.assertEqual(len(items), hosted_translation.MAX_BATCH)
        self.assertEqual(hosted_translation.MAX_BATCH, 25)

    def test_budget_exhausted_items_are_reported_for_retry(self):
        titles = [f"Titular de noticias {index}" for index in range(4)]
        with patch.object(hosted_translation, "_request_translation", side_effect=TimeoutError("slow")):
            items = hosted_translation.translate_texts(titles, "ko", budget_seconds=0.05)
        self.assertEqual(len(items), 4)
        self.assertTrue(all(item["translated"] is False for item in items))
        self.assertTrue(all(item["reason"] in {"budget_exhausted", "provider_unavailable"} for item in items))


class TranslationEndpointTests(unittest.TestCase):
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

    def setUp(self):
        hosted_translation.clear_cache()

    def request(self):
        path = f"/api/hosted/workspaces/{WORKSPACE_ID}/translate"
        return Request({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "GET", "scheme": "https", "path": path,
            "raw_path": path.encode(), "query_string": b"", "headers": [],
            "server": ("testserver", 443), "client": ("127.0.0.1", 12345),
            "state": {
                "hosted_user": {"user_id": USER_ID, "role": "authenticated"},
                "hosted_access_token": "verified.user.jwt",
            },
        })

    def test_translate_endpoint_returns_korean_titles_for_members(self):
        client = Mock()
        with patch.object(self.api, "_hosted_rest_client", return_value=client), patch.object(
            self.api, "_require_workspace_member", return_value="viewer"
        ) as member_check, patch.object(hosted_translation, "_request_translation", return_value="번역된 제목"):
            result = self.api.hosted_workspace_translate(WORKSPACE_ID, self.request(), q=[NORWEGIAN], target="ko")
        member_check.assert_called_once_with(client, WORKSPACE_ID, USER_ID)
        self.assertEqual(result["target"], "ko")
        self.assertEqual(result["items"][0]["text"], "번역된 제목")
        self.assertTrue(result["items"][0]["translated"])
        self.assertFalse(result["persisted"])

    def test_translate_endpoint_rejects_oversized_batches_and_unknown_targets(self):
        with patch.object(self.api, "_hosted_rest_client", return_value=Mock()), patch.object(
            self.api, "_require_workspace_member", return_value="viewer"
        ):
            with self.assertRaises(HTTPException) as too_many:
                self.api.hosted_workspace_translate(WORKSPACE_ID, self.request(), q=["a"] * (hosted_translation.MAX_BATCH + 1))
            with self.assertRaises(HTTPException) as bad_target:
                self.api.hosted_workspace_translate(WORKSPACE_ID, self.request(), q=["a"], target="fr")
            with self.assertRaises(HTTPException) as empty:
                self.api.hosted_workspace_translate(WORKSPACE_ID, self.request(), q=[])
        self.assertEqual(too_many.exception.status_code, 422)
        self.assertEqual(bad_target.exception.status_code, 422)
        self.assertEqual(empty.exception.status_code, 422)

    def test_translate_endpoint_requires_workspace_membership(self):
        with patch.object(self.api, "_hosted_rest_client", return_value=Mock()), patch.object(
            self.api, "_require_workspace_member", side_effect=HTTPException(status_code=403, detail="denied")
        ):
            with self.assertRaises(HTTPException) as denied:
                self.api.hosted_workspace_translate(WORKSPACE_ID, self.request(), q=[ENGLISH])
        self.assertEqual(denied.exception.status_code, 403)

    def test_translate_route_parses_repeated_q_query_parameters_over_http(self):
        """Regression: the FastAPI route must bind repeated ?q= values as query params.

        The dashboard sends batches of 25 titles as repeated `q` query parameters.
        Calling the Python function directly (the tests above) bypasses FastAPI's
        parameter binding, which hid a production failure where `q: list[str] | None`
        without Query() was never filled from the query string and every request
        returned HTTP 422 "at least one q parameter is required".
        """
        titles = [f"Trend title number {index} in Spanish" for index in range(25)]
        query = "&".join(f"q={quote(title)}" for title in titles) + "&target=ko"
        path = f"/api/hosted/workspaces/{WORKSPACE_ID}/translate"
        captured = []

        def fake_translate(texts, target, budget_seconds=2.5, max_items=25):
            captured.append((list(texts), target, budget_seconds, max_items))
            return [{"source": text, "text": "번역된 " + text, "translated": True, "reason": "translated"} for text in texts]

        fake_client = Mock()
        fake_client.rpc.return_value = False
        messages = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            messages.append(message)

        scope = {
            "type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1", "method": "GET", "scheme": "https",
            "path": path, "raw_path": path.encode(), "query_string": query.encode(),
            "headers": [(b"host", b"testserver"), (b"authorization", b"Bearer verified.user.jwt")],
            "server": ("testserver", 443), "client": ("127.0.0.1", 12345), "state": {},
        }
        with patch.object(self.api, "verify_access_token", return_value={"user_id": USER_ID, "role": "authenticated"}), \
                patch.object(self.api, "SupabaseRestClient", return_value=fake_client), \
                patch.object(self.api, "_hosted_rest_client", return_value=fake_client), \
                patch.object(self.api, "_require_workspace_member", return_value="owner"), \
                patch.object(hosted_translation, "translate_texts", side_effect=fake_translate):
            asyncio.run(self.api.app(scope, receive, send))
        status = next(message["status"] for message in messages if message["type"] == "http.response.start")
        body = b"".join(message.get("body", b"") for message in messages if message["type"] == "http.response.body")
        self.assertEqual(status, 200, body[:400])
        payload = json.loads(body)
        self.assertEqual(len(payload["items"]), 25)
        self.assertEqual(captured[0][0], titles)
        self.assertEqual(captured[0][1], "ko")
        self.assertEqual(payload["items"][24]["text"], "번역된 " + titles[24])


if __name__ == "__main__":
    unittest.main()


def test_long_pipe_title_is_translated_piece_by_piece_when_whole_is_unchanged(monkeypatch):
    import hosted_translation as ht

    ht.clear_cache()
    source = "KING: Tu Mil Jaaye (Lyrical)|Shah Rukh Khan,Deepika"

    def fake(text, target, timeout):
        if text == source:
            return source  # provider detected the wrong language and changed nothing
        return {"Tu Mil Jaaye": "\ub108\ub97c \ub9cc\ub098\uba74", "Lyrical": "\uc11c\uc815"}.get(text, text)

    monkeypatch.setattr(ht, "_request_translation", fake)
    items = ht.translate_texts([source], "ko", budget_seconds=2.0)
    assert items[0]["translated"] is True
    assert "\ub108\ub97c \ub9cc\ub098\uba74" in items[0]["text"] and "\uc11c\uc815" in items[0]["text"]
    assert items[0]["text"].startswith("KING:") and "Shah Rukh Khan,Deepika" in items[0]["text"]
    ht.clear_cache()


def test_title_without_separators_is_left_as_the_provider_returned_it(monkeypatch):
    import hosted_translation as ht

    ht.clear_cache()
    monkeypatch.setattr(ht, "_request_translation", lambda text, target, timeout: text)
    items = ht.translate_texts(["Taylor Swift"], "ko", budget_seconds=1.0)
    assert items[0]["text"] == "Taylor Swift"
    ht.clear_cache()
