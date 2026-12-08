from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class GlobalIntelligenceUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        cls.css = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
        cls.api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        cls.store = (ROOT / "hosted_trend_store.py").read_text(encoding="utf-8")
        cls.domain = (ROOT / "hosted_intelligence.py").read_text(encoding="utf-8")
        cls.workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        cls.i18n = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")

    def test_dashboard_is_structured_as_the_five_agreed_analytical_areas(self):
        for label in ("글로벌 트렌드 인텔리전스", "트렌드 성장 분석", "플랫폼 간 트렌드 분석", "콘텐츠 기회 분석", "분석 신뢰도 및 데이터 품질"):
            self.assertIn(label, self.js)
        for number in (">01<", ">02<", ">03<", ">04<", ">05<"):
            self.assertIn(number, self.js)

    def test_dashboard_loading_state_has_accessible_indeterminate_animation(self):
        self.assertIn('class="ngi-loading ngi-loading--dashboard" role="status" aria-live="polite"', self.workspace)
        self.assertIn('class="ngi-loading__spinner" aria-hidden="true"', self.workspace)
        self.assertIn("@keyframes ngi-loading-spin", self.css)
        self.assertIn("@keyframes ngi-loading-sweep", self.css)
        self.assertIn("@media(prefers-reduced-motion:reduce){.ngi-loading__spinner", self.css)

    def test_global_map_updates_same_page_market_detail_and_only_queries_configured_markets(self):
        self.assertIn("ngi-global-layout", self.js)
        self.assertIn('class="ngi-region-panel" data-map-detail aria-live="polite"', self.js)
        self.assertIn("onRegionSelect?.(String(element.dataset.mapCountry", self.js)
        self.assertIn("const interactive = Boolean(NEXUS_MARKET_COORDINATES[country.code])", self.js)
        self.assertIn("latestData = data", self.js)

    def test_youtube_account_connect_button_remains_actionable_for_admin_setup_diagnostics(self):
        self.assertIn("button.disabled=!canManage;", self.workspace)
        self.assertNotIn("button.disabled=!p?.connectable;", self.workspace)
        self.assertIn("startSocialConnect('youtube'", self.workspace)
        self.assertIn("/'+encodeURIComponent(provider)+'/connect", self.workspace)

    def test_market_topic_click_opens_detail_before_separate_creation_action(self):
        self.assertIn("showRegionTrendDetails(selectedTrends[Number(button.dataset.regionTrend)])", self.js)
        self.assertIn("data-region-back", self.js)
        self.assertIn("data-region-create", self.js)
        self.assertIn("panel.querySelector(\"[data-region-create]\")?.addEventListener(\"click\", () => onSelect?.(item))", self.js)
        self.assertIn("safeUrl(item.source_url)", self.js)
        self.assertIn("item.source_rank != null ? item.source_rank : item.rank_no", self.js)
        self.assertIn("원문 제목은 출처에 기록된 그대로 표시합니다.", self.js)

    def test_quality_area_shows_source_mix_from_real_scan_summary(self):
        self.assertIn('"Google News RSS"', self.js)
        self.assertIn('"Google Trends RSS"', self.js)
        self.assertIn('"BBC News RSS"', self.js)
        self.assertIn('"Hacker News API"', self.js)
        self.assertIn("for (const [sourceName, sourceInfo] of sourceRows)", self.js)
        self.assertIn("sourceInfo.status === \"failed\"", self.js)

    def test_additional_research_resources_are_separated_from_connected_feeds(self):
        for resource in ("Google Trends", "Google Trends API", "네이버 데이터랩", "썸트렌드", "유통데이터 서비스 플랫폼", "대학내일20대연구소"):
            self.assertIn(resource, self.js)
        self.assertIn("API access unverified", self.js)
        self.assertIn("not counted as automated data", self.js)
        self.assertIn('target="_blank" rel="noopener noreferrer"', self.js)

    def test_discovery_radar_heading_has_localized_name(self):
        self.assertIn("<h3>공개 트렌드 레이더</h3>", self.workspace)
        self.assertIn('"공개 트렌드 레이더":"Trend Radar · Public Trends"', self.i18n)
        self.assertIn('"공개 트렌드 레이더":"公開トレンドレーダー"', self.i18n)

    def test_growth_values_require_same_source_history_and_missing_data_is_explicit(self):
        self.assertIn('filter((item) => Number.isFinite(Number(item.velocity_pct))', self.js)
        self.assertIn("item.history", self.js)
        self.assertIn("현재와 이전 기간의 동일 출처 지표", self.js)
        self.assertIn("same market, source and metric", self.js)
        self.assertIn('item["growth_pct"] = None', self.store)
        self.assertIn("current_label == previous_label", self.store)
        self.assertIn('"history": [', self.domain)

    def test_platform_comparison_does_not_claim_unavailable_youtube_or_tiktok_trend_metrics(self):
        self.assertIn("트렌드 성과 데이터 없음", self.js)
        self.assertIn("No trend performance data", self.js)
        self.assertIn("Public-feed keywords do not measure YouTube spread.", self.js)
        self.assertIn("No TikTok topic-level performance history", self.js)

    def test_content_candidates_are_grounded_in_cross_market_counts_and_keep_approval_flow(self):
        self.assertIn("cross_market_topics", self.js)
        self.assertIn("market_count", self.js)
        self.assertIn("source_count", self.js)
        self.assertIn("기회 점수 미산출", self.js)
        self.assertIn("경쟁 포화도와 플랫폼 적합도 데이터가 없어 임의 점수는 표시하지 않습니다.", self.js)
        self.assertIn("data-cross-topic", self.js)
        self.assertIn("data-open-operations", self.js)
        self.assertIn('onNavigate?.("operations")', self.js)

    def test_candidate_row_numbers_are_local_ranks_and_source_metrics_follow_locale(self):
        self.assertIn("map((item, rowIndex)", self.js)
        self.assertIn("String(rowIndex + 1).padStart(2", self.js)
        self.assertIn('"Google Trends approximate search traffic": localized("Google Trends 추정 검색량"', self.js)
        self.assertIn("sourceMetricLabel(item.source_score_label)", self.js)

    def test_quality_metrics_are_computed_from_inventory_and_deduplication_definition_is_visible(self):
        self.assertIn('"raw_valid_signal_count": raw_valid_signal_count', self.store)
        self.assertIn('"unique_signal_count": len(all_items)', self.store)
        self.assertIn('"duplicate_signal_count": max(0, raw_valid_signal_count - len(all_items))', self.store)
        self.assertIn('"dedupe_key": "region + source_name + normalized_topic"', self.store)
        self.assertIn('snapshot["data_quality"] = trend_data.get("data_quality") or {}', self.api)
        self.assertIn("중복 기준: 동일 국가 + 동일 출처 + 정규화된 동일 주제", self.js)
        self.assertIn("qualityComparable", self.js)

    def test_ui_explains_observation_volume_is_not_interest_score(self):
        self.assertIn("Map color shows collection state; counts are stored observations, not market-interest scores.", self.js)
        self.assertIn("Daily total observations · not topic popularity.", self.js)
        self.assertIn("inventory_truncated", self.js)

    def test_korean_dashboard_and_navigation_strings_are_localized(self):
        self.assertIn('Object.assign(dictionaries.ko', self.i18n)
        for english, korean in (("Dashboard", "대시보드"), ("Country & Trend Discovery", "국가·트렌드 탐색"), ("AI Content Studio", "AI 콘텐츠 제작 스튜디오"), ("Review & Approval Center", "검토 및 승인 센터"), ("Publishing & Accounts", "게시 및 계정 관리")):
            self.assertIn(f'"{english}":"{korean}"', self.i18n)
        self.assertIn('const translated=dictionaries[activeLocale]?.[core]||core', self.i18n)
        self.assertIn("글로벌 트렌드 분석", self.workspace)

    def test_primary_workspace_actions_have_english_and_japanese_copy(self):
        for source in ("AI 콘텐츠 제작으로 이동", "트렌드 분석으로 이동", "로컬 AI 번역", "전체 과정 따라하기 →", "동의하고 Creator Inbox로 전달"):
            self.assertIn(source, self.i18n)
        for translation in ("Open AI content production", "Translate with local AI", "AIコンテンツ制作へ", "ローカルAIで翻訳"):
            self.assertIn(translation, self.i18n)

    def test_primary_workspace_headings_have_korean_english_and_japanese_copy(self):
        for source in ("Global Trend Intelligence", "Daily Hybrid Production Plan", "Human Review & Approval", "Publishing & Distribution", "TikTok Creator Inbox", "Global Analytics", "Operations Intelligence"):
            self.assertIn(source, self.i18n)
        for translation in ("글로벌 트렌드 인텔리전스", "일일 하이브리드 제작 계획", "人による確認と承認", "公開と配信", "グローバル分析"):
            self.assertIn(translation, self.i18n)

    def test_primary_navigation_matches_the_nine_step_workflow_in_order(self):
        menus = self.workspace[self.workspace.index("const menus="):self.workspace.index(";", self.workspace.index("const menus="))]
        ordered = ["dashboard", "discovery", "planning", "studio", "review", "publishing", "analytics", "operations", "settings"]
        positions = [menus.index("['" + name + "'") for name in ordered]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(menus.count("['"), 9)
        for label in ("글로벌 인텔리전스", "트렌드 분석", "콘텐츠 기획", "AI 콘텐츠 제작", "검토 및 승인", "게시 및 계정 관리", "성과 분석", "운영 및 자동화", "워크스페이스 설정"):
            self.assertIn(label, menus)
        self.assertIn('id="view-planning"', self.workspace)
        self.assertIn('id="topic-form"', self.workspace)
        self.assertIn('data-view="guide"', self.workspace)

    def test_responsive_layout_preserves_map_side_panel_and_compact_analysis_rows(self):
        for selector in (".ngi-global-layout", ".ngi-growth-layout", ".ngi-platform-grid", ".ngi-quality-grid"):
            self.assertIn(selector, self.css)
        self.assertIn("@media(max-width:980px)", self.css)
        self.assertIn("@media(max-width:540px)", self.css)
        self.assertIn("overflow-wrap:anywhere", self.css)

    def test_legacy_four_presentation_selector_is_not_shown_as_the_four_big_data_mockups(self):
        self.assertNotIn('id="dashboard-presentation"', self.workspace)
        self.assertNotIn('class="dashboard-presentation-setting"', self.workspace)
        self.assertIn("data-presentation", self.css)

    def test_selected_global_trend_requires_approval_before_studio_context_is_attached(self):
        handler_start = self.workspace.index("onSelect:async trend=>")
        handler_end = self.workspace.index("\n   }", handler_start)
        handler = self.workspace[handler_start:handler_end]
        self.assertIn("if(samplePreview)", handler)
        self.assertIn("!['owner','admin','editor'].includes(active.member_role)", handler)
        self.assertIn("'/trend-approvals'", handler)
        self.assertIn("method:'POST'", handler)
        self.assertIn("topic:trend.topic", handler)
        self.assertIn("region:trend.country_code||'GLOBAL'", handler)
        self.assertIn("if(approval.status==='approved')", handler)
        self.assertIn("selectedTrendContext={", handler)
        self.assertIn("trend_approval_id:approval.approval_id", handler)
        self.assertIn("go('studio')", handler)
        self.assertIn("Operations에서 별도 승인", handler)
        self.assertNotIn("'/create'", handler)
        self.assertIn("trend_approval_id", self.workspace)
        self.assertIn("trend_approval_id", self.api)
        self.assertIn("member_role not in (\"owner\", \"admin\", \"editor\")", self.api)

    def test_map_geometry_and_source_links_remain_safe(self):
        self.assertIn("const NEXUS_WORLD_COUNTRIES = [", self.js)
        self.assertIn("url.username || url.password", self.js)
        self.assertIn('url.protocol !== "https:"', self.js)


if __name__ == "__main__":
    unittest.main()
