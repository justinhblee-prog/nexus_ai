"""Count consistency between the KPI cards and the detail/pipeline panels."""
from __future__ import annotations

import importlib
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def _stubs():
    return {name: types.ModuleType(name) for name in ("video_maker", "yt_uploader", "trend_radar")}


class CountConsistencyFrontendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        cls.css = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")

    def test_detail_summary_uses_the_same_observed_source_count_as_the_kpi(self):
        # The KPI card shows `sources` (display_source_count ?? observed_source_count).
        # The collapsed detail summary must not show the scan feed-record count instead.
        self.assertIn('const detailSummaryMeta = `${countLabel(trends.length, "개 신호")} · ${countLabel(categories.length, "개 카테고리")} · ${countLabel(sources, "개 관측 출처")}`;', self.js)
        self.assertNotIn('countLabel(sourceEntries.length, "개 출처")', self.js)
        # The feed-record panel is labelled as collection feeds, not as observed sources.
        self.assertIn('intelPanel("ngi-intel-sources", "출처 네트워크", "수집 피드 상태", countLabel(sourceEntries.length, "개 수집 피드")', self.js)

    def test_pipeline_header_total_and_recent_rows_never_disagree_silently(self):
        self.assertIn("const recentJobsNote = `${esc(tr(\"최근 작업\"))} ${number(Math.min(4, jobs.length))} / ${esc(tr(\"전체\"))} ${number(totalJobs)}`;", self.js)
        self.assertIn("ngi-pipeline-recent-head", self.js)
        # Duplicate titles stay distinguishable with their creation timestamp.
        self.assertIn("const createdLabel = created && !isNaN(created) ? created.toLocaleString", self.js)
        self.assertIn("<span>${number(Math.min(4, jobs.length))} / ${number(totalJobs)}</span>", self.js)
        self.assertIn(".ngi-pipeline-recent-head{", self.css)

    def test_render_queue_stalled_notice_is_wired_into_the_pipeline(self):
        self.assertIn("const renderQueue = pipeline.renderQueue && typeof pipeline.renderQueue === \"object\" ? pipeline.renderQueue : null;", self.js)
        self.assertIn("data-render-queue-stalled", self.js)
        self.assertIn(".ngi-pipeline-stalled{", self.css)
        html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn("api('/api/hosted/workspaces/'+id+'/render-queue')", html)
        self.assertIn("renderQueue:data.renderQueue", html)
        self.assertIn("렌더 대기열 상태", html)

    def test_new_ui_copy_has_english_and_japanese_translations(self):
        import json
        import re
        i18n = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        for phrase in (
            "개 관측 출처", "개 수집 피드", "수집 피드 상태", "렌더 워커 미가동",
            "가장 오래된 대기", "마지막 렌더 기록", "렌더 기록 없음",
            "렌더 대기열 상태", "대기 없음", "관측 중",
        ):
            self.assertIn(f'dictionaries.en["{phrase}"]', i18n)
            self.assertIn(f'dictionaries.ja["{phrase}"]', i18n)
        # Entries may be attached after the literal with dictionaries.en[...] = ...
        for locale in ("en", "ja"):
            for phrase in ("개 관측 출처", "개 수집 피드", "렌더 워커 미가동"):
                self.assertRegex(i18n, rf'dictionaries\.{locale}\["{re.escape(phrase)}"\]\s*=\s*"[^"]+"')
        match = re.search(r"const dictionaries=(\{.*?\});", i18n, re.S)
        self.assertIsNotNone(match)
        dictionaries = json.loads(match.group(1))
        self.assertEqual(dictionaries["en"].get("관측 출처"), "Observation sources")


class DisplaySourceCountNormalizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env_patch = patch.dict(os.environ, {"NEXUS_HOSTED_AUTH_ENABLED": "false"})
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

    def test_display_source_count_counts_a_named_provider_once_regardless_of_case(self):
        result = {
            "global_summary": {"configured_market_count": 46, "observed_source_count": 1},
            "market_summary": {
                "KR": {"signal_count": 2, "sources": ["Google News KR", " google news kr "]},
                "US": {"signal_count": 1, "sources": ["Google Trends US", "Reddit US"]},
                "JP": {"signal_count": 0, "sources": []},
            },
        }
        self.api._hosted_refresh_display_summary(result)
        summary = result["global_summary"]
        self.assertEqual(summary["display_source_count"], 3)
        self.assertEqual(summary["observed_source_count"], 1)
        self.assertEqual(summary["display_signal_count"], 3)
        self.assertEqual(summary["display_market_count"], 2)


if __name__ == "__main__":
    unittest.main()
