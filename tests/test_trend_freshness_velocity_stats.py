"""Contract + runtime unit checks for the discovery-list freshness / velocity filters (2026-12-27).

The global trend list gains three client-side controls with no DB migration:

* 게시 시간 (freshness): 전체 / 24시간 이내 / 48시간 이내 / 7일 이내 — measured against ``published_at``.
* 최소 조회수 (min views): 전체 / 5,000+ / 50,000+ / 100,000+ — measured against ``views``.
* 정렬 (sort): adds 초반 폭발 순 (views/hr) beside 기본 순서 and Outlier 높은 순.
  ``viewsPerHour = views / max(1, hoursSincePublished)`` and a small ``v/h`` badge is shown
  on cards that carry both ``views`` and ``published_at``.

A live summary strip under the toolbar reports 표시 N / 전체 M건, 24h 이내 K건,
평균 Outlier X.Xx (filtered eligible rows) and 최고 속도 Y views/hr (filtered rows with
views + published_at). Missing fields are excluded from strict filters and zero-match
states render an em dash instead of a fabricated 0.
"""
import json
import subprocess
import unittest
from pathlib import Path

from tests.js_probe import node_binary

ROOT = Path(__file__).resolve().parents[1]
GI_JS = ROOT / "frontend" / "global-intelligence.js"
GI_CSS = ROOT / "frontend" / "global-intelligence.css"
I18N_JS = ROOT / "frontend" / "i18n.js"

NODE_PROBE = r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const source = fs.readFileSync(process.argv[1], "utf8");
const sandbox = { window: {}, document: { documentElement: { lang: "ko" } }, console };
vm.createContext(sandbox);
vm.runInContext(source, sandbox);
const M = sandbox.window.NEXUS_TREND_FILTER_METRICS;
assert.ok(M, "NEXUS_TREND_FILTER_METRICS must be exported for tests");
assert.deepEqual(Object.keys(M.FRESHNESS_WINDOWS), ["24h", "48h", "7d"]);
assert.deepEqual(Array.from(M.MIN_VIEW_OPTIONS), [5000, 50000, 100000]);

const NOW = Date.parse("2026-12-27T10:00:00Z");
const hoursAgo = (h) => new Date(NOW - h * 3600000).toISOString();

// ---- viewsPerHour = views / max(1, hoursSincePublished) ----
assert.equal(M.trendViewsPerHour({ views: 18000, published_at: hoursAgo(12) }, NOW), 1500);
assert.equal(M.trendViewsPerHour({ views: 1500, published_at: hoursAgo(20) }, NOW), 75);
assert.equal(M.trendViewsPerHour({ views: 300, published_at: hoursAgo(0.5) }, NOW), 300); // 1h floor
assert.equal(M.trendViewsPerHour({ views: 0, published_at: hoursAgo(5) }, NOW), 0);
assert.equal(M.trendViewsPerHour({ views: 5000, published_at: new Date(NOW + 3600000).toISOString() }, NOW), 5000); // future → age 0 → floor 1h
assert.equal(M.trendViewsPerHour({ views: "18000", published_at: hoursAgo(12) }, NOW), 1500); // numeric string
assert.equal(M.trendViewsPerHour({ views: 5000 }, NOW), null); // missing published_at
assert.equal(M.trendViewsPerHour({ published_at: hoursAgo(2) }, NOW), null); // missing views
assert.equal(M.trendViewsPerHour({ views: null, published_at: hoursAgo(2) }, NOW), null);
assert.equal(M.trendViewsPerHour({ views: "bad", published_at: hoursAgo(2) }, NOW), null);
assert.equal(M.trendViewsPerHour({ views: true, published_at: hoursAgo(2) }, NOW), null);
assert.equal(M.trendViewsPerHour({ views: -5, published_at: hoursAgo(2) }, NOW), null);
assert.equal(M.trendViewsPerHour({ views: 100, published_at: "not-a-date" }, NOW), null);
assert.equal(M.trendViewsPerHour({ views: 100, published_at: "" }, NOW), null);
assert.equal(M.trendViewsPerHour(null, NOW), null);

// ---- freshness window ----
assert.equal(M.trendMatchesFreshness({ published_at: hoursAgo(12) }, "24h", NOW), true);
assert.equal(M.trendMatchesFreshness({ published_at: hoursAgo(24) }, "24h", NOW), true); // boundary
assert.equal(M.trendMatchesFreshness({ published_at: hoursAgo(25) }, "24h", NOW), false);
assert.equal(M.trendMatchesFreshness({ published_at: hoursAgo(25) }, "48h", NOW), true);
assert.equal(M.trendMatchesFreshness({ published_at: hoursAgo(47) }, "48h", NOW), true);
assert.equal(M.trendMatchesFreshness({ published_at: hoursAgo(49) }, "48h", NOW), false);
assert.equal(M.trendMatchesFreshness({ published_at: hoursAgo(24 * 7) }, "7d", NOW), true); // boundary
assert.equal(M.trendMatchesFreshness({ published_at: hoursAgo(24 * 7 + 0.1) }, "7d", NOW), false);
assert.equal(M.trendMatchesFreshness({}, "24h", NOW), false); // missing published_at excluded
assert.equal(M.trendMatchesFreshness({ published_at: "nope" }, "7d", NOW), false);
assert.equal(M.trendMatchesFreshness({}, "", NOW), true); // 전체
assert.equal(M.trendMatchesFreshness({}, "unknown", NOW), true);

// ---- minimum views ----
assert.equal(M.trendMatchesMinViews({ views: 1500 }, "5000"), false);
assert.equal(M.trendMatchesMinViews({ views: 5000 }, "5000"), true);
assert.equal(M.trendMatchesMinViews({ views: 49999 }, 50000), false);
assert.equal(M.trendMatchesMinViews({ views: 50000 }, 50000), true);
assert.equal(M.trendMatchesMinViews({ views: 100000 }, 100000), true);
assert.equal(M.trendMatchesMinViews({ views: "60000" }, 50000), true);
assert.equal(M.trendMatchesMinViews({}, 5000), false); // missing views excluded
assert.equal(M.trendMatchesMinViews({ views: null }, 5000), false);
assert.equal(M.trendMatchesMinViews({ views: 10 }, ""), true); // 전체
assert.equal(M.trendMatchesMinViews({}, 0), true);

// ---- outlier score (eligibility gate + null safety) ----
assert.equal(M.trendOutlierScore({ outlier_eligible: true, outlier_ratio: 43.69 }), 43.69);
assert.equal(M.trendOutlierScore({ outlier_eligible: true, outlier_ratio: null }), null); // Number(null) === 0 trap avoided
assert.equal(M.trendOutlierScore({ outlier_eligible: true, outlier_ratio: "" }), null);
assert.equal(M.trendOutlierScore({ outlier_eligible: false, outlier_ratio: 1972.64 }), null); // auto-music noise
assert.equal(M.trendOutlierScore({ outlier_eligible: true, outlier_ratio: "12.5" }), 12.5);
assert.equal(M.trendOutlierScore({ outlier_eligible: true, outlier_ratio: "x" }), null);

// ---- summary stats with mixed real-shaped rows ----
const items = [
  { views: 3000000, published_at: hoursAgo(24 * 90), outlier_eligible: true, outlier_ratio: 45.2 }, // old 3M-view video
  { views: 1500, published_at: hoursAgo(20), outlier_eligible: true, outlier_ratio: 156 }, // tiny 1,500-view 156x video
  { views: 18000, published_at: hoursAgo(12), outlier_eligible: true, outlier_ratio: 10 }, // fresh 12h 18k-view video
  { views: 40000, published_at: hoursAgo(5), outlier_eligible: false, outlier_ratio: 1972.64, is_auto_music_topic: true }, // auto-music - Topic
  { views: 20000 }, // missing published_at
  { published_at: hoursAgo(2), outlier_eligible: true, outlier_ratio: 5 } // missing views
];
const s = M.summarizeTrendMetrics(items, NOW);
assert.equal(s.visible, 6);
assert.equal(s.total, 6);
assert.equal(s.within24h, 4); // 20h, 12h, 5h, 2h
assert.equal(s.outlierEligible, 4); // 45.2, 156, 10, 5 — noise row and null ratio excluded
assert.ok(Math.abs(s.averageOutlier - (45.2 + 156 + 10 + 5) / 4) < 1e-9, String(s.averageOutlier));
assert.equal(s.velocityMeasured, 4); // rows missing views or published_at are not measured
assert.equal(Math.round(s.maxVelocity * 100) / 100, 8000); // 40,000 views / 5h
assert.equal(M.trendViewsPerHour(items[0], NOW), 3000000 / (24 * 90)); // old 3M-view video ≈ 1,389 views/hr
assert.equal(Math.round(M.trendViewsPerHour(items[1], NOW) * 100) / 100, 75);
assert.equal(M.trendViewsPerHour(items[2], NOW), 1500);

// ---- zero-match / all-missing states stay honest (null → em dash in the UI) ----
const zero = M.summarizeTrendMetrics([], NOW);
assert.equal(zero.visible, 0);
assert.equal(zero.total, 0);
assert.equal(zero.within24h, 0);
assert.equal(zero.outlierEligible, 0);
assert.equal(zero.averageOutlier, null);
assert.equal(zero.maxVelocity, null);
assert.equal(zero.velocityMeasured, 0);

const sparse = M.summarizeTrendMetrics([{}, { views: null, published_at: "bad" }, null, 5], NOW);
assert.equal(sparse.visible, 2); // non-object rows ignored
assert.equal(sparse.within24h, 0);
assert.equal(sparse.averageOutlier, null);
assert.equal(sparse.maxVelocity, null);

const velocityOnly = M.summarizeTrendMetrics([{ views: 100, published_at: hoursAgo(1) }], NOW);
assert.equal(velocityOnly.averageOutlier, null);
assert.equal(velocityOnly.maxVelocity, 100);
assert.equal(velocityOnly.within24h, 1);

console.log("NEXUS_TREND_FILTER_METRICS: all checks passed");
"""


class TrendFreshnessVelocityContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = GI_JS.read_text(encoding="utf-8")
        cls.css = GI_CSS.read_text(encoding="utf-8")
        cls.i18n = I18N_JS.read_text(encoding="utf-8")

    def test_toolbar_adds_freshness_min_views_and_velocity_sort_while_keeping_existing_controls(self):
        js = self.js
        # CHANGE: freshness select (24h / 48h / 7d)
        self.assertIn('data-filter="freshness"', js)
        self.assertIn('<option value="24h">${esc(tr("24시간 이내"))}</option>', js)
        self.assertIn('<option value="48h">${esc(tr("48시간 이내"))}</option>', js)
        self.assertIn('<option value="7d">${esc(tr("7일 이내"))}</option>', js)
        # CHANGE: min views select (5,000+ / 50,000+ / 100,000+)
        self.assertIn('data-filter="min-views"', js)
        for option in ('<option value="5000">5,000+</option>',
                       '<option value="50000">50,000+</option>',
                       '<option value="100000">100,000+</option>'):
            self.assertIn(option, js)
        # CHANGE: velocity sort option is added beside the two existing choices
        self.assertIn('<select data-sort="outlier">', js)
        self.assertIn('<option value="">${esc(tr("기본 순서"))}</option>', js)
        self.assertIn('<option value="outlier">${esc(tr("Outlier 높은 순"))}</option>', js)
        self.assertIn('<option value="velocity">${esc(tr("초반 폭발 순 (views/hr)"))}</option>', js)
        # KEEP: existing - Topic checkbox, Outlier badge and card layout are untouched
        self.assertIn('<input type="checkbox" data-filter="no-topic">', js)
        self.assertIn('data-outlier-badge', js)
        self.assertIn('class="ngi-trend${monetizable ? " is-monetizable" : ""}"', js)
        # CHANGE: summary stats strip sits directly under the toolbar
        self.assertIn('data-filter-stats aria-live="polite"', js)
        toolbar_pos = js.index("class=\"ngi-toolbar\"")
        stats_pos = js.index("class=\"ngi-trend-stats\" data-filter-stats")
        grid_pos = js.index("class=\"ngi-grid\"", stats_pos)
        self.assertLess(toolbar_pos, stats_pos)
        self.assertLess(stats_pos, grid_pos)

    def test_filter_sort_and_reset_are_wired_to_the_new_controls(self):
        js = self.js
        self.assertIn("freshnessFilter?.addEventListener(\"change\", applyFilters);", js)
        self.assertIn("minViewsFilter?.addEventListener(\"change\", applyFilters);", js)
        self.assertIn('outlierSort.addEventListener("change", () => { applySort(); applyFilters(); });', js)
        self.assertIn("|| (freshness && !trendMatchesFreshness(item, freshness, nowMs))", js)
        self.assertIn("|| (minViews && !trendMatchesMinViews(item, minViews)));", js)
        self.assertIn('if (outlierSort.value === "velocity") {', js)
        self.assertIn("const velocity = trendViewsPerHour(item);", js)
        self.assertIn("paintTrendStats(visibleItems);", js)
        self.assertIn('if (freshnessFilter) freshnessFilter.value = "";', js)
        self.assertIn('if (minViewsFilter) minViewsFilter.value = "";', js)
        self.assertIn('outlierSort.value = "";', js)
        # The existing filter-summary contract string is preserved (smoke test reads "0개 표시").
        self.assertIn('countLabel(visible, "개 표시")', js)
        self.assertIn("root.__nexusApplyTrendFilters = applyFilters", js)

    def test_summary_strip_renders_all_four_metrics_with_em_dash_zero_states(self):
        js = self.js
        for label in ('tr("표시")', 'tr("전체")', 'tr("24h 이내")', 'tr("평균 Outlier")', 'tr("최고 속도")'):
            self.assertIn(label, js)
        self.assertIn('data-stat="visible"', js)
        self.assertIn('data-stat="freshness"', js)
        self.assertIn('data-stat="outlier"', js)
        self.assertIn('data-stat="velocity"', js)
        self.assertIn('const outlierText = summary.averageOutlier === null ? "—"', js)
        self.assertIn('const velocityText = summary.maxVelocity === null ? "—"', js)
        self.assertIn("views/hr", js)
        self.assertIn('data-velocity-badge data-velocity-value="${velocityRounded}"', js)
        self.assertIn(" v/h</span>", js)
        # CSS for the strip and the velocity badge
        self.assertIn(".ngi-trend-stats{", self.css)
        self.assertIn('.ngi-trend-stats [data-stat="velocity"] b', self.css)
        self.assertIn("#global-intelligence-root .ngi-fact-tag.is-velocity{", self.css)

    def test_new_ui_labels_have_english_and_japanese_translations(self):
        for source, en, ja in (
            ("게시 시간", "Published", "投稿時間"),
            ("24시간 이내", "Within 24h", "24時間以内"),
            ("48시간 이내", "Within 48h", "48時間以内"),
            ("7일 이내", "Within 7 days", "7日以内"),
            ("최소 조회수", "Min views", "最小再生数"),
            ("초반 폭발 순 (views/hr)", "Early surge (views/hr)", "初期急増順 (views/hr)"),
            ("표시", "Showing", "表示"),
            ("24h 이내", "Within 24h", "24h以内"),
            ("평균 Outlier", "Avg Outlier", "平均Outlier"),
            ("최고 속도", "Top speed", "最高速度"),
            ("조회수 ÷ 게시 후 경과 시간(최소 1시간)", "Views ÷ hours since publish (minimum 1h)", "再生数 ÷ 投稿からの経過時間(最低1時間)"),
        ):
            with self.subTest(source=source):
                self.assertIn(f'dictionaries.en[{json.dumps(source, ensure_ascii=False)}] = {json.dumps(en, ensure_ascii=False)};', self.i18n)
                self.assertIn(f'dictionaries.ja[{json.dumps(source, ensure_ascii=False)}] = {json.dumps(ja, ensure_ascii=False)};', self.i18n)

    def test_api_contract_fields_are_unchanged_and_still_mapped(self):
        # Zero DB migration: the client only reads fields the intelligence mapper
        # already returns (published_at, views, outlier_ratio, outlier_eligible).
        mapper = (ROOT / "hosted_intelligence.py").read_text(encoding="utf-8")
        self.assertIn('"published_at": _provider_timestamp(row.get("published_at")),', mapper)
        self.assertIn('"views": _number(row.get("views") if row.get("views") is not None else row.get("view_count")),', mapper)
        self.assertIn('"outlier_ratio": _number(row.get("outlier_ratio")),', mapper)
        self.assertIn('"outlier_eligible": row.get("outlier_eligible") is True,', mapper)

    def test_views_per_hour_freshness_min_views_and_summary_stats_runtime(self):
        node = node_binary()
        if not node:
            self.skipTest("Node runtime is not available")
        completed = subprocess.run(
            [node, "-e", NODE_PROBE, str(GI_JS)],
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr[:4000])
        self.assertIn("NEXUS_TREND_FILTER_METRICS: all checks passed", completed.stdout)


if __name__ == "__main__":
    unittest.main()
