"""Command-centre contract for the 2026-12-17 second workspace pass.

The approved brief for this pass:
1. the default visual theme was the navy ``deep-blue`` sketch tone (since 2026-12-20 the default is ``clean-light``),
2. the first screen keeps the map, the country rail, the propagation chart, the
   keyword trends, the pipeline and the quick actions, while the long expert
   panels stay in a collapsed "인텔리전스 상세 분석" drawer with their data intact,
3. sections that measured nothing collapse to a single status line,
4. unobserved country boundaries keep one step more contrast than before,
5. the full-width sync status line becomes a compact header badge plus a
   transient toast,
6. the unfolded Fold7 (~900px) keeps a 248-260px country rail beside the map.
"""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT / "workspace.html"
MODULE = ROOT / "frontend" / "global-intelligence.js"
STYLES = ROOT / "frontend" / "global-intelligence.css"


class CommandCentreContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = WORKSPACE.read_text(encoding="utf-8")
        cls.js = MODULE.read_text(encoding="utf-8")
        cls.css = STYLES.read_text(encoding="utf-8")

    # ------------------------------------------------------------ 1. theme
    def test_default_visual_theme_is_clean_light_and_deep_blue_stays_selectable(self):
        self.assertIn('var allowed=["modern-dark","clean-light","warm-amber","deep-blue"],theme="clean-light"', self.html)
        self.assertIn(")?stored:'clean-light'}", self.html)
        self.assertIn("themeChoices.some(choice=>choice[0]===name)?name:'clean-light'", self.html)
        # the four selectable themes and their palettes stay untouched
        for theme in ("modern-dark", "clean-light", "warm-amber", "deep-blue"):
            self.assertIn(f'data-theme-choice="{theme}"', self.html)
        self.assertIn("--bg:#050811;--panel:#0b101d;--inset:#060a14", self.html)

    # ------------------------------------------------- 2. collapsed drawer
    def test_expert_panels_live_in_a_collapsed_detail_drawer(self):
        self.assertIn('<details class="ngi-intel-drawer" data-intel-drawer>', self.js)
        self.assertIn('<summary class="ngi-intel-summary" data-intel-toggle>', self.js)
        self.assertIn("인텔리전스 상세 분석 펼치기", self.js)
        for group in ("keywords", "markets", "signals", "trend-monitoring"):
            self.assertIn(f'data-intel-group="{group}"', self.js)
        # a native <details> starts collapsed, so the first screen keeps the map
        self.assertNotIn('<details class="ngi-intel-drawer" data-intel-drawer open', self.js)

    def test_drawer_holds_every_legacy_panel_without_dropping_data(self):
        drawer_start = self.js.index('<details class="ngi-intel-drawer" data-intel-drawer>')
        drawer_end = self.js.index("</details>", drawer_start)
        drawer = self.js[drawer_start:drawer_end]
        for marker in (
            "${wordAnalyticsMarkup}",
            "${crossMarketMarkup}${crossLanguageMarkup}${identityCandidateMarkup}",
            "${trendPropagationPanel}${intelligencePanels}${sourceHealthPanel}",
            "${categorySection}",
            "${trendListSection}",
        ):
            self.assertIn(marker, drawer)
        # each panel is still built exactly once from the API response
        for variable in ("wordAnalyticsMarkup", "crossMarketMarkup", "crossLanguageMarkup",
                         "trendPropagationPanel", "intelligencePanels", "sourceHealthPanel",
                         "categorySection", "trendListSection"):
            self.assertEqual(self.js.count(f"${{{variable}}}"), 1, variable)

    def test_first_screen_keeps_kpi_tiles_map_pipeline_and_quick_actions(self):
        shell_start = self.js.index('<section class="ngi-shell"')
        drawer_start = self.js.index('<details class="ngi-intel-drawer" data-intel-drawer>')
        first_screen = self.js[shell_start:drawer_start]
        drawer = self.js[drawer_start:]
        for marker in (
            '${designHeaderMarkup}',
            '<div class="ngi-map-intelligence">${mapMarkupWithPipeline}</div>',
            "${kpiMarkup}",
            "${pipelineMarkup}",
            "${quickActionMarkup}",
        ):
            self.assertIn(marker, first_screen)
        # The 2026-12-18 pass: KPI tiles first, map right below them, then the pipeline.
        # 2026-12-20: the 4 KPI chips are clickable buttons built in kpiMarkup.
        self.assertIn('<div class="ngi-kpis">', self.js)
        self.assertLess(first_screen.index("${designHeaderMarkup}"), first_screen.index("${kpiMarkup}"))
        self.assertLess(first_screen.index("${kpiMarkup}"), first_screen.index("${mapMarkupWithPipeline}"))
        self.assertLess(first_screen.index("${mapMarkupWithPipeline}"), first_screen.index("${pipelineMarkup}"))
        self.assertIn('<div class="ngi-ops-row">', first_screen)
        # The heavy observation timeline and keyword trend chart moved into the drawer
        # so they cannot push the map + market panel off the first screen.
        self.assertNotIn('class="ngi-section ngi-timeline"', first_screen)
        self.assertIn('data-intel-group="trend-monitoring"', drawer)
        self.assertIn('class="ngi-section ngi-timeline"', drawer)
        self.assertIn("${keywordTrendMarkup}", drawer)

    def test_quick_actions_route_into_the_workspace_views(self):
        self.assertIn('<section class="ngi-section ngi-quick" aria-label="${esc(tr("빠른 실행"))}">', self.js)
        for view in ("studio", "review", "discovery", "analytics"):
            self.assertIn(f'data-quick-view="{view}"', self.js)
        self.assertIn('data-quick-detail', self.js)
        self.assertIn('root.querySelectorAll("[data-quick-view]").forEach((button) => button.addEventListener("click"', self.js)
        self.assertIn('onNavigate?.(button.dataset.quickView)', self.js)
        self.assertIn('drawer.open = true;', self.js)
        self.assertIn(".ngi-quick-action", self.css)

    # ------------------------------------------- 3. zero-data compact lines
    def test_zero_data_sections_collapse_to_one_status_line(self):
        self.assertIn("const compactStateLine = (label, text) =>", self.js)
        self.assertIn('data-compact-state', self.js)
        # source health, categories, cross-market, cross-language and the trend grid
        self.assertIn('compactStateLine("공개 피드 수집 상태", "이번 수집 기록에 등록된 소스 상태가 없습니다")', self.js)
        self.assertIn('compactStateLine("카테고리별 신호 분포", "집계된 카테고리 신호가 없습니다")', self.js)
        self.assertIn('compactStateLine("국가 간 공통 관측 트렌드", "여러 국가에서 공통으로 관측된 트렌드가 아직 없습니다.")', self.js)
        self.assertIn('compactStateLine("다국어 동일 주제 분석"', self.js)
        self.assertIn('compactStateLine("수집된 트렌드 신호", "표시할 트렌드 데이터가 없습니다.', self.js)
        # a panel with no rows renders as a compact line, not a large empty card
        self.assertIn('const intelPanel = (cls, kicker, heading, countText, rows, emptyText) =>', self.js)
        self.assertIn('`<p class="ngi-panel-empty is-compact">${esc(tr(emptyText))}</p>`', self.js)
        self.assertIn(".ngi-state-line{display:flex;flex-wrap:wrap", self.css)
        self.assertIn(".ngi-intel-panel.is-compact{", self.css)

    # ----------------------------------------------------- 4. map contrast
    def test_unobserved_boundaries_gain_contrast_while_observed_stay_brightest(self):
        # the newest rules live at the end of the stylesheet so they win the cascade
        tail = self.css[self.css.index("2026-12-17 command-centre pass"):]
        self.assertIn("#global-intelligence-root .ngi-country-shape{fill:#1b4468;stroke:#5f9dc7;stroke-opacity:.62}", tail)
        self.assertIn("#global-intelligence-root .ngi-country-shape.is-not_observed{fill:#183a5a;stroke:#5689b0;stroke-opacity:.55}", tail)
        self.assertIn("#global-intelligence-root .ngi-country-shape.is-not_configured{fill:#102639;stroke:#3e6281;stroke-opacity:.42", tail)
        self.assertIn("#global-intelligence-root .ngi-country-shape.is-observed{fill:#176367;stroke:#6ff0dd;stroke-opacity:.9;stroke-width:1.1}", tail)

    # ------------------------------------------------ 5. sync status surface
    def test_sync_status_line_is_a_badge_and_a_transient_toast(self):
        self.assertIn('id="sync-badge"', self.html)
        self.assertIn('class="top-sync" id="sync-badge" data-state="idle"', self.html)
        self.assertIn("const setSyncBadge=(text,state='ok')=>", self.html)
        self.assertIn("setSyncBadge(lastSuccessfulLoadAt?", self.html)
        self.assertIn("setSyncBadge('실패','error')", self.html)
        # the notice element no longer reserves a row: it is a fixed toast that fades out
        self.assertIn("#notice{position:fixed;", self.html)
        self.assertIn("#notice.is-visible{opacity:1;visibility:visible;transform:none}", self.html)
        self.assertIn("noticeTimer=setTimeout(()=>node.classList.remove('is-visible')", self.html)
        # the base .notice class still serves the inline status lines on other screens
        self.assertIn(".notice{min-height:18px;margin:8px 0 12px;color:var(--muted);font-size:12px}", self.html)

    # --------------------------------------------------- 6. Fold7 geometry
    def test_unfolded_fold_keeps_a_248_to_260_pixel_country_rail(self):
        self.assertIn("grid-template-columns:minmax(0,1fr) minmax(248px,260px)!important", self.html)
        self.assertIn("max-height:min(320px,42vh)!important", self.html)
        # the rail scrolls inside the map row instead of stretching the map down the page
        self.assertIn("#global-intelligence-root .ngi-market-map .ngi-map-detail{align-self:start;max-height:min(460px,48vh);overflow:auto}", self.css)
        self.assertIn("#global-intelligence-root .ngi-ops-row > .ngi-pipeline{grid-column:auto}", self.css)

    def test_every_new_surface_follows_the_active_theme(self):
        for surface in ("ngi-intel-drawer", "ngi-intel-summary", "ngi-quick-action", "ngi-state-line"):
            self.assertIn(f":root[data-nexus-theme] #global-intelligence-root .{surface}", self.html)


if __name__ == "__main__":
    unittest.main()
