"""Overseas-first radar (해외 3개국+ 확산 · KR 미진입) — reader, endpoint and migration contract."""
from __future__ import annotations

import importlib
import os
import re
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi import HTTPException
from starlette.requests import Request

from hosted_global_first import (
    RPC_NAME,
    clamp_params,
    normalize_cluster_item,
    read_global_first,
)
from supabase_rest import SupabaseRestError

ROOT = Path(__file__).resolve().parents[1]
USER_ID = "11111111-1111-4111-8111-111111111111"
WORKSPACE_ID = "wsp_22222222-2222-4222-8222-222222222222"
MIGRATION = ROOT / "supabase" / "migrations" / "20270103090000_nexus_global_first_radar.sql"


def _stubs():
    return {name: types.ModuleType(name) for name in ("video_maker", "yt_uploader", "trend_radar")}


def _request(path=f"/api/hosted/workspaces/{WORKSPACE_ID}/global-first", hosted=True):
    state = ({"hosted_user": {"user_id": USER_ID, "role": "authenticated"},
              "hosted_access_token": "verified.user.jwt"} if hosted else {})
    raw_headers = [(b"x-nexus-workspace", WORKSPACE_ID.encode())] if hosted else []
    return Request({
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "method": "GET", "scheme": "https", "path": path, "raw_path": path.encode(),
        "query_string": b"", "headers": raw_headers,
        "server": ("testserver", 443), "client": ("127.0.0.1", 12345), "state": state,
    })


def _raw_cluster(**overrides):
    base = {
        "keyword": "jumanji",
        "topic": "@therock asked me for The Final Countdown at Jumanji fan event in Paris!",
        "region": "FR",
        "regions": ["PK", "FR", "us", "FR", "GB", "BD", "IN"],
        "market_count": 6,
        "max_views": 32734401,
        "max_velocity": 1087492.5,
        "first_observed_at": "2026-12-19T05:15:23+00:00",
        "last_observed_at": "2026-12-31T16:13:52+00:00",
        "observation_count": 21,
        "topic_count": 5,
        "is_auto_music_topic": True,
        "auto_music_only": False,
        "source_name": "YouTube shortsSearch FR",
        "source_url": "https://www.youtube.com/watch?v=2rofb0f_-yo",
    }
    base.update(overrides)
    return base


def _rpc_payload(**overrides):
    payload = {
        "available": True,
        "reason": None,
        "generated_at": "2027-01-02T03:47:22.500097+00:00",
        "window_days": 14,
        "min_markets": 3,
        "home_region": "KR",
        "include_auto_music": False,
        "items": [_raw_cluster()],
        "total_qualifying": 666,
    }
    payload.update(overrides)
    return payload


class ParamAndNormalizationTests(unittest.TestCase):
    def test_clamp_bounds_every_parameter(self):
        self.assertEqual(clamp_params(), {
            "days": 14, "min_markets": 3, "limit": 20,
            "include_auto_music": False, "home_region": "KR",
        })
        self.assertEqual(clamp_params(days=99, min_markets=99, limit=999, home_region="kr"), {
            "days": 14, "min_markets": 20, "limit": 50,
            "include_auto_music": False, "home_region": "KR",
        })
        self.assertEqual(clamp_params(days=0, min_markets=0, limit=0)["days"], 1)
        self.assertEqual(clamp_params(days="7", min_markets="5", limit="10")["min_markets"], 5)
        self.assertEqual(clamp_params(days="abc")["days"], 14)
        self.assertEqual(clamp_params(home_region="KOREA")["home_region"], "KR", "invalid home region falls back to KR")

    def test_cluster_item_is_bounded_normalized_and_classified(self):
        item = normalize_cluster_item(_raw_cluster(regions=["PK", "FR", "us", "FR", "GB", "BD", "IN"]))
        self.assertEqual(item["keyword"], "jumanji")
        self.assertEqual(item["regions"], ["BD", "FR", "GB", "IN", "PK", "US"], "sorted, upper-cased, de-duplicated")
        self.assertEqual(item["market_count"], 6)
        self.assertEqual(item["max_views"], 32734401)
        self.assertTrue(item["is_auto_music_topic"])
        self.assertFalse(item["auto_music_only"])
        self.assertEqual(item["first_observed_at"], "2026-12-19T05:15:23+00:00")
        self.assertEqual(item["source_url"], "https://www.youtube.com/watch?v=2rofb0f_-yo")
        # The shared revenue taxonomy is attached so existing Discovery filters work on radar rows.
        self.assertIn("revenue_category", item)
        self.assertIn("shorts_fit", item)

    def test_unusable_or_hostile_values_are_dropped(self):
        self.assertIsNone(normalize_cluster_item(None))
        self.assertIsNone(normalize_cluster_item({"keyword": "", "topic": "x"}))
        self.assertIsNone(normalize_cluster_item({"keyword": "x", "topic": ""}))
        item = normalize_cluster_item(_raw_cluster(
            regions=["fr", "FRANCE", "12", None, "us"],
            market_count="bad",
            max_views="not-a-number",
            max_velocity=float("nan"),
            first_observed_at="not-a-date",
            source_url="javascript:alert(1)",
        ))
        self.assertEqual(item["regions"], ["FR", "US"])
        self.assertEqual(item["market_count"], 2, "invalid market_count falls back to the normalized region list")
        self.assertIsNone(item["max_views"])
        self.assertIsNone(item["max_velocity"])
        self.assertIsNone(item["first_observed_at"])
        self.assertIsNone(item["source_url"], "non-http(s) links are never returned")


class ReadGlobalFirstTests(unittest.TestCase):
    def test_rpc_is_called_with_clamped_arguments_and_items_are_returned(self):
        client = Mock()
        client.rpc.return_value = _rpc_payload()
        result = read_global_first(client, days=7, min_markets=5, limit=10, include_auto_music=True)
        client.rpc.assert_called_once_with(RPC_NAME, {
            "p_days": 7, "p_min_markets": 5, "p_limit": 10,
            "p_include_auto_music": True, "p_home_region": "KR",
        })
        self.assertTrue(result["available"])
        self.assertEqual(result["window_days"], 7, "response echoes the clamped request window")
        self.assertEqual(result["min_markets"], 5)
        self.assertEqual(result["total_qualifying"], 666)
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["keyword"], "jumanji")

    def test_postgrest_list_and_dict_payloads_are_both_accepted(self):
        for payload in (_rpc_payload(), [_rpc_payload()]):
            client = Mock()
            client.rpc.return_value = payload
            result = read_global_first(client)
            self.assertTrue(result["available"])
            self.assertEqual(result["items"][0]["keyword"], "jumanji")

    def test_missing_migration_fails_closed_without_fabricating_data(self):
        for exc in (
            SupabaseRestError(404, "Requested workspace operation was not found",
                              provider_code="PGRST202", table="rpc:get_global_first_topics", operation="POST"),
            SupabaseRestError(400, "Supabase rejected the workspace operation",
                              provider_code="42883", table="rpc:get_global_first_topics", operation="POST"),
            SupabaseRestError(404, "Requested workspace operation was not found"),
        ):
            client = Mock()
            client.rpc.side_effect = exc
            result = read_global_first(client)
            self.assertFalse(result["available"])
            self.assertEqual(result["reason"], "migration_required")
            self.assertEqual(result["items"], [])
            self.assertEqual(result["total_qualifying"], 0)

    def test_other_provider_failures_are_not_hidden(self):
        client = Mock()
        client.rpc.side_effect = SupabaseRestError(502, "Supabase data service is temporarily unavailable")
        with self.assertRaises(SupabaseRestError):
            read_global_first(client)


class GlobalFirstEndpointTests(unittest.TestCase):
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
        cls.module_patch = patch.dict(sys.modules, _stubs())
        cls.module_patch.start()
        sys.modules.pop("api_server", None)
        cls.api = importlib.import_module("api_server")

    @classmethod
    def tearDownClass(cls):
        cls.module_patch.stop()
        cls.env_patch.stop()
        sys.modules.pop("api_server", None)

    def setUp(self):
        self.api._GLOBAL_FIRST_CACHE.clear()
        self.client = Mock()

        def select(table, query):
            if table == "workspace_members":
                return [{"role": "owner"}]
            return []

        self.client.select.side_effect = select
        self.client.rpc.return_value = _rpc_payload()
        self.patch = patch.object(self.api, "_hosted_rest_client", return_value=self.client)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.api._GLOBAL_FIRST_CACHE.clear()

    def test_member_gets_clusters_and_auto_music_toggle_is_forwarded(self):
        result = self.api.hosted_workspace_global_first(
            WORKSPACE_ID, _request(), days=14, min_markets=3, limit=20, include_auto_music=False,
        )
        self.assertTrue(result["available"])
        self.assertEqual(result["items"][0]["keyword"], "jumanji")
        self.assertEqual(result["items"][0]["market_count"], 6)
        args = self.client.rpc.call_args[0]
        self.assertEqual(args[0], "get_global_first_topics")
        self.assertFalse(args[1]["p_include_auto_music"])

        self.api.hosted_workspace_global_first(
            WORKSPACE_ID, _request(), days=7, min_markets=5, limit=10, include_auto_music=True,
        )
        args = self.client.rpc.call_args[0]
        self.assertEqual(args[1], {
            "p_days": 7, "p_min_markets": 5, "p_limit": 10,
            "p_include_auto_music": True, "p_home_region": "KR",
        })

    def test_same_parameters_are_cached_and_different_parameters_are_not(self):
        for _ in range(2):
            self.api.hosted_workspace_global_first(
                WORKSPACE_ID, _request(), days=14, min_markets=3, limit=20, include_auto_music=False,
            )
        self.assertEqual(self.client.rpc.call_count, 1)
        self.api.hosted_workspace_global_first(
            WORKSPACE_ID, _request(), days=7, min_markets=3, limit=20, include_auto_music=False,
        )
        self.assertEqual(self.client.rpc.call_count, 2)

    def test_missing_migration_returns_available_false_and_is_not_cached(self):
        self.client.rpc.side_effect = SupabaseRestError(
            404, "Requested workspace operation was not found",
            provider_code="PGRST202", table="rpc:get_global_first_topics", operation="POST",
        )
        for _ in range(2):
            result = self.api.hosted_workspace_global_first(
                WORKSPACE_ID, _request(), days=14, min_markets=3, limit=20, include_auto_music=False,
            )
            self.assertFalse(result["available"])
            self.assertEqual(result["reason"], "migration_required")
            self.assertEqual(result["items"], [])
        self.assertEqual(self.client.rpc.call_count, 2, "a missing migration is retried, never cached")

    def test_non_member_and_invalid_parameters_are_rejected(self):
        self.client.select.side_effect = lambda table, query: [] if table == "workspace_members" else []
        with self.assertRaises(HTTPException) as caught:
            self.api.hosted_workspace_global_first(
                WORKSPACE_ID, _request(), days=14, min_markets=3, limit=20, include_auto_music=False,
            )
        self.assertEqual(caught.exception.status_code, 404)
        self.client.rpc.assert_not_called()

        for kwargs in (
            {"days": 0}, {"days": 15}, {"min_markets": 1}, {"min_markets": 21}, {"limit": 0}, {"limit": 51},
        ):
            params = {"days": 14, "min_markets": 3, "limit": 20, "include_auto_music": False, **kwargs}
            with self.subTest(kwargs=kwargs), self.assertRaises(HTTPException) as caught:
                self.api.hosted_workspace_global_first(WORKSPACE_ID, _request(hosted=False), **params)
            self.assertEqual(caught.exception.status_code, 422)

        with self.assertRaises(HTTPException) as caught:
            self.api.hosted_workspace_global_first(
                "not-a-workspace", _request(), days=14, min_markets=3, limit=20, include_auto_music=False,
            )
        self.assertEqual(caught.exception.status_code, 404)

    def test_provider_failure_maps_to_bad_gateway(self):
        self.client.rpc.side_effect = SupabaseRestError(502, "Supabase data service is temporarily unavailable")
        with self.assertRaises(HTTPException) as caught:
            self.api.hosted_workspace_global_first(
                WORKSPACE_ID, _request(), days=14, min_markets=3, limit=20, include_auto_music=False,
            )
        self.assertEqual(caught.exception.status_code, 502)


class GlobalFirstMigrationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8")
        cls.compact = re.sub(r"\s+", " ", cls.sql)
        cls.rest = (ROOT / "supabase_rest.py").read_text(encoding="utf-8")

    def test_migration_is_additive_and_read_only(self):
        self.assertTrue(MIGRATION.is_file())
        self.assertIn("CREATE OR REPLACE FUNCTION public.get_global_first_topics(", self.sql)
        self.assertIn("CREATE INDEX IF NOT EXISTS idx_public_trend_observations_daily_observed_at", self.sql)
        for forbidden in ("DROP TABLE", "DROP FUNCTION", "DELETE FROM", "TRUNCATE", "ALTER TABLE public.public_trend_signal",
                          "INSERT INTO", "UPDATE public."):
            self.assertNotIn(forbidden, self.sql.upper() if forbidden.isupper() else self.sql)

    def test_function_is_bounded_stable_invoker_and_authenticated_only(self):
        self.assertIn("RETURNS jsonb", self.sql)
        self.assertIn("LANGUAGE sql", self.sql)
        self.assertIn("STABLE", self.sql)
        self.assertIn("SECURITY INVOKER", self.sql)
        self.assertIn("SET search_path = ''", self.sql)
        self.assertIn("REVOKE ALL ON FUNCTION public.get_global_first_topics(integer, integer, integer, boolean, text) FROM PUBLIC, anon;", self.sql)
        self.assertIn("GRANT EXECUTE ON FUNCTION public.get_global_first_topics(integer, integer, integer, boolean, text) TO authenticated, service_role;", self.sql)
        self.assertIn('"get_global_first_topics"', self.rest, "SupabaseRestClient must allow the read-only RPC")

    def test_parameters_are_clamped_inside_sql(self):
        for snippet in (
            "p_days integer DEFAULT 14", "p_min_markets integer DEFAULT 3", "p_limit integer DEFAULT 20",
            "p_include_auto_music boolean DEFAULT false", "p_home_region text DEFAULT 'KR'",
            "LEAST(GREATEST(COALESCE(p_days, 14), 1), 14)",
            "LEAST(GREATEST(COALESCE(p_min_markets, 3), 2), 20)",
            "LEAST(GREATEST(COALESCE(p_limit, 20), 1), 50)",
        ):
            self.assertIn(snippet, self.sql)

    def test_qualification_rules_match_the_radar_definition(self):
        for snippet in (
            "o.period_type = 'daily'",
            "o.observed_at >= now() - make_interval(days => p.days)",
            "upper(btrim(o.region)) ~ '^[A-Z]{2}$'",
            "s.market_count >= p.min_markets",
            "s.home_region_rows = 0",
            "s.topic_count <= 40",
            "s.max_views IS NOT NULL",
            "(p.include_auto_music OR NOT s.auto_music_only)",
        ):
            self.assertIn(snippet, self.sql)

    def test_output_carries_title_country_badges_first_time_views_and_link(self):
        for key in ("'keyword'", "'topic'", "'regions'", "'market_count'", "'max_views'", "'max_velocity'",
                    "'first_observed_at'", "'last_observed_at'", "'observation_count'", "'topic_count'",
                    "'is_auto_music_topic'", "'auto_music_only'", "'source_name'", "'source_url'",
                    "'total_qualifying'"):
            self.assertIn(key, self.sql)

    def test_stopword_list_blocks_generic_words_and_keeps_real_entities(self):
        block = self.sql.split("stopwords(tok) AS (", 1)[1].split(")", 1)[0]
        tokens = set(re.findall(r"'([a-z0-9]+)'", block))
        self.assertGreater(len(tokens), 300)
        for generic in ("countdown", "paris", "christmas", "funny", "trailer", "official", "shorts"):
            self.assertIn(generic, tokens)
        for entity in ("jumanji", "salman", "khan", "roblox", "zelda"):
            self.assertNotIn(entity, tokens)
        for word in tokens:
            self.assertRegex(word, r"^[a-z0-9]{4,40}$")

    def test_duplicate_keyword_clusters_on_the_same_title_are_collapsed(self):
        self.assertIn("SELECT DISTINCT ON (lower(regexp_replace(c.representative_topic", self.compact)
        self.assertIn("ORDER BY d.max_views DESC, d.market_count DESC, d.topic_count ASC, d.tok ASC", self.compact)


class GlobalFirstUiWiringPythonContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        cls.i18n = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        cls.css = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
        cls.js = (ROOT / "frontend" / "nexus-global-first.js").read_text(encoding="utf-8")

    def test_discovery_chip_and_controls_exist(self):
        self.assertIn('id="trend-global-first-chip"', self.workspace)
        self.assertIn("글로벌 선점 (KR 미진입)", self.workspace)
        self.assertIn('id="trend-global-first-bar"', self.workspace)
        self.assertIn('id="trend-global-first-days"', self.workspace)
        self.assertIn('id="trend-global-first-markets"', self.workspace)
        self.assertIn('id="trend-global-first-auto"', self.workspace)
        self.assertIn('<script src="/frontend/nexus-global-first.js"></script>', self.workspace)
        self.assertIn("/global-first?'", self.workspace)

    def test_existing_search_and_multi_filters_feed_the_radar_list(self):
        self.assertIn("function globalFirstFilterState(){return {regions:trendMultiSelected('trend-region-filter'),sources:trendMultiSelected('trend-source-filter'),categories:trendMultiSelected('trend-category-filter'),opportunity:$('trend-opportunity-filter')?.value||'ALL',query:($('trend-search')?.value||'').trim().toLocaleLowerCase()}}", self.workspace)
        self.assertIn("M.filterItems(items,globalFirstFilterState())", self.workspace)

    def test_chip_switch_delegates_render_and_skips_the_normal_trend_fetch(self):
        self.assertIn("function renderTrends(){if(window.NEXUS_GLOBAL_FIRST_MODEL&&globalFirst.active){renderGlobalFirst();return}", self.workspace)
        self.assertIn("async function loadTrendsFromServer(){if(window.NEXUS_GLOBAL_FIRST_MODEL&&globalFirst.active){renderGlobalFirst();return}", self.workspace)
        self.assertIn("setGlobalFirstActive(!globalFirst.active)", self.workspace)
        self.assertIn("else{globalFirstStatus('');renderTrends()}", self.workspace)

    def test_controls_and_states_are_styled_and_localized(self):
        for selector in (".gf-chip", ".gf-chip.is-active", ".gf-bar", ".gf-item", ".gf-country", ".gf-meta", ".gf-origin", ".gf-unavailable"):
            self.assertIn(selector, self.css)
        for source in ("글로벌 선점 (KR 미진입)", "글로벌 선점 필터", "최소 국가", "최근 14일", "최근 7일",
                       "자동 음원(- Topic) 전용 화제 포함", "원본 보기 ↗", "원본 링크 없음"):
            self.assertIn(f'dictionaries.en["{source}"]', self.i18n)
            self.assertIn(f'dictionaries.ja["{source}"]', self.i18n)
        self.assertIn("NEXUS_GLOBAL_FIRST_MODEL", self.js)
        self.assertIn("data-gf-country", self.js)
        self.assertIn("data-gf-origin", self.js)
        self.assertIn("noopener noreferrer", self.js)


if __name__ == "__main__":
    unittest.main()
