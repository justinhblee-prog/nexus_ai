from pathlib import Path
import json
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class GlobalIntelligenceUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        cls.css = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
        cls.api = (ROOT / "api_server.py").read_text(encoding="utf-8")

    def test_dashboard_renders_real_global_observation_timeline(self):
        self.assertIn("Array.isArray(data.global_timeseries)", self.js)
        self.assertIn("GLOBAL SIGNAL MOMENTUM", self.js)
        self.assertIn("ngi-timeline-svg", self.js)
        self.assertIn("날짜별 전체 시장 관측 건수", self.js)
        self.assertIn("실제 저장된 시장별 관측 건수의 합계", self.js)
        self.assertIn("아직 그래프를 만들 관측 데이터가 없습니다", self.js)
        self.assertIn(".ngi-timeline-line", self.css)
        self.assertIn(".ngi-chart-grid", self.css)

    def test_dashboard_renders_category_distribution_from_source_aggregates(self):
        self.assertIn("Array.isArray(data.category_summary)", self.js)
        self.assertIn("CONTENT LANDSCAPE", self.js)
        self.assertIn("ngi-category-track", self.js)
        self.assertIn(".ngi-category-track i", self.css)

    def test_dashboard_shows_actual_coverage_note_and_cross_market_regions(self):
        self.assertIn("global.coverage_note", self.js)
        self.assertIn("item.regions", self.js)
        self.assertIn("cross_market_topics", self.api)

    def test_category_distribution_is_empty_when_source_aggregate_is_absent(self):
        self.assertIn('${categoryRows ? `<section class="ngi-section" aria-label="Category intelligence">', self.js)

    def test_country_filter_includes_unobserved_markets_and_retry_keeps_pipeline(self):
        self.assertIn("...coverage.map(country => country.region)", self.js)
        self.assertIn("render(root, data, selectTrend, pipeline, region, (nextRegion) => load(nextRegion))", self.js)
        self.assertIn("() => load(region)", self.js)
        self.assertIn("const market = (data.country_coverage || []).find", self.js)

    def test_filter_feedback_reports_zero_matches_and_can_reset(self):
        self.assertIn('class="ngi-filter-summary" aria-live="polite"', self.js)
        self.assertIn('class="ngi-filter-empty" role="status" hidden', self.js)
        self.assertIn('resetFilters.addEventListener("click"', self.js)
        self.assertIn("filterEmpty.hidden = trends.length === 0 || visible > 0", self.js)

    def test_source_kpi_does_not_claim_observed_sources_are_active(self):
        self.assertIn("OBSERVED SOURCES", self.js)
        self.assertNotIn("ACTIVE SOURCES", self.js)

    def test_dashboard_displays_on_demand_scanned_market_scope(self):
        self.assertIn("fallback_scanned_regions", self.js)
        self.assertIn("fallback_regions", self.js)
        self.assertIn("이번 요청에서 검사한 시장", self.js)

    def test_dashboard_renders_source_health_and_failed_feed_details(self):
        self.assertIn('aria-label="Public feed health"', self.js)
        self.assertIn("scan.source_summary", self.js)
        self.assertIn("failedSourceEntries", self.js)
        self.assertIn("COLLECTOR HEALTH", self.js)
        self.assertIn(".ngi-health-failures", self.css)
        self.assertIn(".ngi-health-metrics", self.css)

    def test_dashboard_prefers_on_demand_fallback_scan_health_when_present(self):
        self.assertIn("const scanCandidate = data.fallback_scan || data.scan;", self.js)
        self.assertIn('const scan = scanCandidate && typeof scanCandidate === "object" ? scanCandidate : {};', self.js)

    def test_dashboard_labels_signals_as_collected_not_streaming(self):
        self.assertIn("수집된 트렌드 신호", self.js)
        self.assertNotIn("실시간 트렌드 신호", self.js)

    def test_source_links_reject_credentials_whitespace_and_backslashes(self):
        self.assertIn("value.trim() !== value", self.js)
        self.assertIn("url.username || url.password", self.js)
        self.assertIn(r"/[\s\\]/.test(value)", self.js)
        self.assertIn('url.protocol !== "https:"', self.js)

    def test_each_reference_theme_has_a_distinct_dashboard_composition(self):
        for theme in ("spotify", "pinterest", "runwayml", "apple"):
            self.assertIn(f':root[data-theme="{theme}"] .ngi-shell', self.css)
            self.assertIn(f':root[data-theme="{theme}"] .ngi-grid', self.css)
        self.assertIn(':root[data-theme="spotify"] .ngi-pipeline', self.css)
        self.assertIn(':root[data-theme="pinterest"] .ngi-market-grid', self.css)
        self.assertIn(':root[data-theme="runwayml"] .ngi-kpis', self.css)
        self.assertIn(':root[data-theme="apple"] .ngi-header', self.css)

    def test_studio_exposes_script_storyboard_voice_and_caption_editing_workspace(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        for control in ('id="studio-title"', 'id="studio-script"', 'id="studio-scenes"', 'id="studio-voice"', 'id="studio-caption"', 'id="studio-scene-timeline"'):
            self.assertIn(control, workspace)
        self.assertIn(".studio-editor>aside", self.css)
        self.assertIn(".studio-stage-phone", self.css)
        self.assertIn("콘텐츠 편집 작업 공간", workspace)
        self.assertIn("EDITING WORKSPACE", workspace)

    def test_operations_layout_places_navigation_on_the_right(self):
        self.assertIn(':root[data-layout="operations"] .app{grid-template-columns:minmax(0,1fr) 218px}', self.css)
        self.assertIn(':root[data-layout="operations"] .sidebar{grid-column:2;grid-row:1', self.css)

    def test_dashboard_uses_one_intelligence_surface_without_legacy_duplicates(self):
        for selector in ("#view-dashboard > .nexus-global-banner", "#view-dashboard > .market-hero", "#view-dashboard > .global-analysis-grid", "#view-dashboard > #metrics", "#view-dashboard > #dashboard-main"):
            self.assertIn(selector, self.css)
        self.assertIn("display: none !important", self.css)
        self.assertIn("#global-intelligence-root .ngi-shell", self.css)

    def test_dashboard_mobile_and_fold_widths_prevent_intrinsic_overflow(self):
        self.assertIn("@media (max-width: 980px)", self.css)
        self.assertIn("@media (max-width: 760px)", self.css)
        self.assertIn("@media (max-width: 420px)", self.css)
        self.assertIn("grid-template-columns: minmax(0, 1fr) !important", self.css)
        self.assertIn(".ngi-world-map", self.css)
        self.assertIn("max-width: 100%", self.css)
        self.assertIn("overflow-wrap: anywhere", self.css)

    def test_header_exposes_four_reference_themes_and_persists_selection(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn('id="header-theme"', workspace)
        for theme in ("spotify", "pinterest", "runwayml", "apple"):
            self.assertIn('value="' + theme + '"', workspace)
        self.assertIn("document.documentElement.dataset.theme=settings.theme||'spotify'", workspace)
        self.assertIn("$('header-theme').onchange=async()=>", workspace)
        self.assertIn("await persistWorkspaceSettings()", workspace)
        self.assertIn(':root[data-theme="spotify"]', workspace)
        self.assertIn(':root[data-theme="pinterest"]', workspace)
        self.assertIn(':root[data-theme="runwayml"]', workspace)
        self.assertIn(':root[data-theme="apple"]', workspace)

    def test_world_map_has_visible_landmass_and_status_specific_markers(self):
        self.assertIn(".ngi-landmass path", self.css)
        self.assertIn("fill:#183653", self.css)
        self.assertIn(".ngi-map-point.is-observed .ngi-map-dot", self.css)
        self.assertIn(".ngi-map-point.is-source_failed .ngi-map-dot", self.css)
        self.assertIn(".ngi-map-gridline", self.css)
        self.assertIn(".ngi-map-point:hover text", self.css)
        self.assertIn(".ngi-map-point.is-not_observed .ngi-map-dot", self.css)

    def test_world_map_distinguishes_unconfigured_and_unobserved_markets(self):
        self.assertIn('not_configured: localized("수집 대상 미설정"', self.js)
        self.assertIn('country ? (country.coverage_status || "not_observed") : "not_configured"', self.js)
        self.assertIn('market ? (market.coverage_status || "not_observed") : "not_configured"', self.js)
        self.assertIn(".ngi-country-shape.is-not_configured", self.css)
        self.assertIn(".ngi-map-point.is-not_configured .ngi-map-dot", self.css)
        self.assertIn("is-not-observed", self.js)

    def test_world_map_covers_all_nonstandard_configured_markets(self):
        for code in ("MY", "NO", "DK", "FI", "CH", "AT", "BE", "PT", "IL", "KE"):
            self.assertIn(f"{code}:[", self.js)

    def test_world_map_is_primary_and_country_selection_calls_region_api(self):
        self.assertIn("ngi-map-intelligence", self.js)
        self.assertIn("GLOBAL RISING SIGNALS", self.js)
        self.assertIn("data-cross-topic", self.js)
        self.assertIn("relatedTrend = trends.find", self.js)
        self.assertIn("if (relatedTrend) el.addEventListener", self.js)
        self.assertIn("Global Command Center", self.js)
        self.assertIn('url.searchParams.set("region", region)', self.js)
        self.assertIn("onRegionSelect?.(countryFilter.value)", self.js)
        self.assertIn("selectedRegion", self.js)
        self.assertIn("#global-intelligence-root .ngi-map-intelligence", self.css)
        self.assertIn("#global-intelligence-root .ngi-map-frame{min-height:clamp(330px", self.css)

    def test_pipeline_stages_render_as_readable_status_cards(self):
        self.assertIn(".ngi-pipeline-flow{display:grid", self.css)
        self.assertIn(".ngi-pipeline-stage{", self.css)
        self.assertIn(".ngi-pipeline-recent{", self.css)
        self.assertIn(".ngi-job-state.state-review_pending", self.css)

    def test_dashboard_uses_single_title_and_exposes_sample_preview_control(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn('class="view-head dashboard-toolbar"', workspace)
        self.assertIn("#view-dashboard>.dashboard-toolbar>div:first-child{display:none}", self.css)
        self.assertIn("#view-dashboard #sample-toggle{display:inline-flex!important}", self.css)
        self.assertIn('id="sample-toggle"', workspace)

    def test_dashboard_exposes_direct_navigation_to_approval_and_delegation_controls(self):
        self.assertIn("data-open-operations", self.js)
        self.assertIn('onNavigate?.("operations")', self.js)
        self.assertIn("onNavigate:view=>go(view)", (ROOT / "workspace.html").read_text(encoding="utf-8"))
        self.assertIn(".ngi-approval-link", self.css)

    def test_dashboard_pipeline_receives_live_workspace_jobs_and_approvals(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn("pipeline:{overview:data.overview,jobs:data.jobs,trendApprovals:data.trendApprovals}", workspace)
        self.assertIn("const jobs = Array.isArray(pipeline.jobs) ? pipeline.jobs : [];", self.js)
        self.assertIn("const approvals = Array.isArray(pipeline.trendApprovals) ? pipeline.trendApprovals : [];", self.js)

    def test_world_map_renders_full_natural_earth_country_shapes(self):
        match = re.search(r"const NEXUS_WORLD_COUNTRIES = (\[.*?\]);", self.js, re.S)
        self.assertIsNotNone(match, "Natural Earth country boundary data must be embedded in the map module")
        countries = json.loads(match.group(1))
        self.assertGreaterEqual(len(countries), 170)
        codes = {country["code"] for country in countries}
        self.assertTrue({"US", "KR", "JP", "GB", "BR", "ZA"}.issubset(codes))
        self.assertIn("ngi-country-shape", self.js)
        self.assertIn("data-map-country", self.js)
        self.assertIn("현재 구성된 수집 대상 시장에 포함되지 않았습니다.", self.js)
        self.assertIn(".ngi-country-shape.is-observed", self.css)
        self.assertIn(".ngi-country-shape.is-selected", self.css)

    def test_pc_dashboard_gives_world_map_full_width_and_keeps_country_selection_detail(self):
        self.assertIn("#global-intelligence-root .ngi-map-intelligence {", self.css)
        self.assertIn("grid-template-columns: minmax(0, 1fr) !important;", self.css)
        self.assertIn("aspect-ratio: 2 / 1;", self.css)
        self.assertIn('data-map-detail aria-live="polite"', self.js)
        self.assertIn('url.searchParams.set("region", region)', self.js)
        self.assertIn("const market = (data.country_coverage || []).find", self.js)

    def test_global_map_can_render_explicit_demo_data_without_api_fetch(self):
        self.assertIn("sampleData:samplePreview?demoGlobalIntelligenceSnapshot():null", (ROOT / "workspace.html").read_text(encoding="utf-8"))
        self.assertIn("sampleData = null", self.js)
        self.assertIn('if (sampleData && typeof sampleData === "object")', self.js)
        self.assertIn("DEMO PREVIEW", (ROOT / "workspace.html").read_text(encoding="utf-8"))
        self.assertIn("DEMO 샘플 미리보기입니다. 실제 승인·제작 요청은 전송하지 않습니다.", (ROOT / "workspace.html").read_text(encoding="utf-8"))

    def test_only_four_reference_themes_are_selectable_and_persisted(self):
        html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        for theme in ("spotify", "pinterest", "runwayml", "apple"):
            self.assertIn(f'<option value="{theme}">', html)
            self.assertIn(f':root[data-theme="{theme}"]', html)
        self.assertNotIn('<option value="aurora">', html)
        self.assertNotIn('data-theme="aurora"', html)
        self.assertIn("themeNameFromStored=value=>", html)
        self.assertNotIn("aurora:'aurora'", html)

    def test_hosted_preferences_api_rejects_unapproved_visual_themes(self):
        self.assertIn('theme: str = Field(default="navy", pattern="^(black|charcoal|navy|light)$")', self.api)


    def test_latest_market_request_wins_when_responses_complete_out_of_order(self):
        self.assertIn("let loadSequence = 0;", self.js)
        self.assertIn("const requestId = ++loadSequence;", self.js)
        self.assertIn("// A slower response for an earlier market must never overwrite the latest selection.", self.js)
        self.assertIn("if (requestId !== loadSequence || root.__nexusGlobalIntelligenceMount !== mountId) return null;", self.js)

    def test_stale_market_request_errors_do_not_replace_current_dashboard(self):
        catch = self.js[self.js.index("} catch (error) {", self.js.index("const load = async")):]
        self.assertIn("if (requestId !== loadSequence || root.__nexusGlobalIntelligenceMount !== mountId) return null;", catch.split("};", 1)[0])

    def test_previous_dashboard_mount_cannot_overwrite_new_mount(self):
        self.assertIn("const mountId = (Number(root.__nexusGlobalIntelligenceMount) || 0) + 1;", self.js)
        self.assertIn("root.__nexusGlobalIntelligenceMount = mountId;", self.js)
        self.assertGreaterEqual(self.js.count("root.__nexusGlobalIntelligenceMount !== mountId"), 2)

    def test_all_trend_entry_points_emit_the_same_selection_event(self):
        render = self.js[self.js.index("function render(root"):self.js.index("async function mount")]
        self.assertIn('root.dispatchEvent(new CustomEvent("nexus:trend-selected"', render)
        self.assertIn('root.querySelectorAll("[data-select]").forEach((el) => el.addEventListener("click", () => selectTrend(trends[Number(el.dataset.select)])));', render)
        self.assertIn('if (relatedTrend) el.addEventListener("click", () => selectTrend(relatedTrend));', render)
        self.assertIn('if (typeof onSelect === "function") onSelect(trend);', render)


    def test_global_trend_selection_requests_approval_and_hands_approved_context_to_studio(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        start = workspace.index("onSelect:async trend=>")
        callback = workspace[start:workspace.index("\n   }\n  });", start)]
        for expected in (
            "method:'POST'",
            "'/trend-approvals'",
            "topic:trend.topic",
            "region:trend.country_code||'GLOBAL'",
            "category:trend.category||''",
            "source_name:trend.source||''",
            "source_url:trend.source_url||''",
            "if(approval.status==='approved')",
            "trend_approval_id:approval.approval_id",
            "source_score:trend.source_score??null",
            "source_rank:trend.source_rank??null",
            "renderStudioTrendContext()",
            "go('studio')",
            "$('studio-script').focus()",
        ):
            with self.subTest(expected=expected):
                self.assertIn(expected, callback)

    def test_pending_global_trend_approval_does_not_enter_studio(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        start = workspace.index("onSelect:async trend=>")
        callback = workspace[start:workspace.index("\n   }\n  });", start)]
        pending = callback[callback.index("}else{"):]
        self.assertIn("Operations에서 별도 승인", pending)
        self.assertIn("await loadApprovalGovernance()", pending)
        self.assertIn("await load()", pending)
        self.assertNotIn("go('studio')", pending)


    def test_country_panel_source_links_use_strict_https_url_validation(self):
        self.assertIn("const url = safeUrl(item.source_url);", self.js)
        self.assertNotIn("const url = typeof item.source_url", self.js)

    
    def test_editing_studio_topic_detaches_stale_approved_trend_context(self):
        workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn("selectedTrendTopic=''", workspace)
        self.assertIn("$('topic').addEventListener('input'", workspace)
        self.assertIn("$('topic').value.trim()!==selectedTrendTopic", workspace)
        self.assertIn("selectedTrendContext=null;selectedTrendTopic='';renderStudioTrendContext()", workspace)
        self.assertIn("새 트렌드는 Discovery에서 다시 승인받아야 합니다.", workspace)
        self.assertIn("selectedTrendTopic=trend.topic", workspace)
        self.assertIn("selectedTrendTopic=b.dataset.startTrend", workspace)


if __name__ == "__main__":
    unittest.main()
