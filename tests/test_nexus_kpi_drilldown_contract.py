"""KPI drill-down + compact top chrome contract (2026-12-20).

User feedback: "위에 좀 정리하게. 지도가 다 안보여" and "발견 신호 관측 시장 관측 출처
시장 수집 범위에 클릭하면 보여줘야 하잖아".
"""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class KpiDrilldownContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        cls.html = (ROOT / "workspace.html").read_text(encoding="utf-8")

    def test_four_kpi_chips_are_buttons_with_detail_kinds(self):
        for kind in ("signals", "markets", "sources", "coverage"):
            self.assertIn(
                f'<button type="button" class="ngi-kpi-card tone-',
                self.js,
            )
            self.assertIn(f'data-kpi-detail="{kind}" aria-expanded="false" aria-controls="ngi-kpi-panel"', self.js)
        self.assertIn('<div class="ngi-kpis">', self.js)

    def test_kpi_panel_lives_in_the_right_rail(self):
        self.assertIn('<aside class="ngi-kpi-panel" id="ngi-kpi-panel" data-kpi-panel aria-live="polite" hidden></aside>', self.js)
        self.assertIn('root.querySelector("[data-side-top]")?.setAttribute("hidden", "")', self.js)
        self.assertIn('root.querySelector("[data-map-detail]")?.setAttribute("hidden", "")', self.js)
        self.assertIn('#global-intelligence-root .ngi-map-side.has-kpi [data-side-top],', self.html)
        self.assertIn('#global-intelligence-root .ngi-map-side.has-kpi [data-map-detail],', self.html)

    def test_kpi_detail_payloads_cover_requested_breakdowns(self):
        for marker in (
            "채널별 분포",
            "카테고리별 분포",
            "상위 신호 바로가기",
            "수집 대상 시장 목록",
            "소스별 수집 상태",
            "플랫폼별 신호 분포",
            "마지막 수집 시각",
            "수집 주기",
            "스캔 상태",
        ):
            self.assertIn(f'tr("{marker}")', self.js)

    def test_kpi_market_rows_select_the_market_on_the_map(self):
        self.assertIn('class="ngi-kpi-market is-${esc(item.status)}" data-map-country="${esc(item.code)}"', self.js)
        self.assertIn('const kpiMarketRows = mapPoints.map((point) => ({', self.js)

    def test_kpi_click_wiring_and_close_restore(self):
        self.assertIn('const kpiChip = event.target.closest("button.ngi-kpi-card[data-kpi-detail]");', self.js)
        self.assertIn('root.__nexusKpiToggle?.(String(kpiChip.dataset.kpiDetail || ""));', self.js)
        self.assertIn('if (event.target.closest("[data-kpi-close]")) {', self.js)
        self.assertIn("const toggleKpiDetailView = (kind) => {", self.js)
        self.assertIn("const closeKpiDetailView = () => {", self.js)

    def test_kpi_chips_have_pointer_and_interaction_states(self):
        self.assertIn("#global-intelligence-root .ngi-kpis>.ngi-kpi-card{", self.html)
        self.assertIn("cursor:pointer;", self.html)
        self.assertIn("#global-intelligence-root .ngi-kpis>.ngi-kpi-card:hover{", self.html)
        self.assertIn("#global-intelligence-root .ngi-kpis>.ngi-kpi-card.is-kpi-active{", self.html)
        self.assertIn("#global-intelligence-root .ngi-kpis>.ngi-kpi-card:focus-visible{", self.html)


class CompactTopChromeContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        cls.html = (ROOT / "workspace.html").read_text(encoding="utf-8")

    def test_filter_rows_are_wrapped_into_one_compact_bar(self):
        self.assertIn('<div class="ngi-filter-bar">${channelFilterMarkup}${revenueFilterMarkup}</div>', self.js)
        self.assertIn("#global-intelligence-root .ngi-filter-bar{display:flex;align-items:center;flex-wrap:wrap;gap:4px 8px;min-width:0}", self.html)

    def test_topic_chips_use_one_slim_row_on_wide_screens(self):
        self.assertIn("@media(min-width:1500px){", self.html)
        self.assertIn("#global-intelligence-root .ngi-topic-focus{flex-wrap:nowrap!important;overflow:hidden;min-width:0}", self.html)
        self.assertIn("#global-intelligence-root .ngi-topic-focus>.ngi-topic-chip{flex:1 1 0!important;min-width:0!important;max-width:none!important;overflow:hidden;white-space:nowrap}", self.html)

    def test_header_and_kpi_bar_are_compact(self):
        self.assertIn(":root[data-layout] .top-title{display:flex!important;align-items:baseline!important;gap:9px!important;min-width:0;overflow:hidden;white-space:nowrap}", self.html)
        self.assertIn("#global-intelligence-root .ngi-kpis>.ngi-kpi-card{", self.html)
        self.assertIn("height:28px;padding:2px 22px 2px 4px!important;", self.html)


if __name__ == "__main__":
    unittest.main()
