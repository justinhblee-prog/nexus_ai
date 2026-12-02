from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class WorkspacePreferencesUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        cls.api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        cls.rest = (ROOT / "supabase_rest.py").read_text(encoding="utf-8")

    def test_header_has_immediate_four_layout_switcher(self):
        self.assertIn('id="header-layout"', self.html)
        for layout in ("intelligence", "creator", "global", "operations"):
            self.assertIn('value="' + layout + '"', self.html)
        self.assertIn("$('header-layout').onchange=async()=>", self.html)
        self.assertIn("await persistWorkspaceSettings()", self.html)

    def test_switching_navigation_views_resets_the_page_to_top(self):
        self.assertIn("window.scrollTo({top:0,left:0,behavior:'instant'})", self.html)
        self.assertIn("document.scrollingElement.scrollTo({top:0,left:0,behavior:'instant'})", self.html)
        self.assertIn("function resetWorkspaceScroll()", self.html)
        self.assertIn("requestAnimationFrame(()=>{reset();requestAnimationFrame(reset)})", self.html)
        self.assertIn("overflow-anchor:none", self.html)
        self.assertIn("document.querySelectorAll('.view, .main, [data-scroll-container]')", self.html)
        self.assertIn("function go(name)", self.html)

    def test_layout_presets_select_named_themes_and_keep_distinct_shells(self):
        self.assertIn("A · Spotify", self.html)
        self.assertIn("B · Pinterest", self.html)
        self.assertIn("C · RunwayML", self.html)
        self.assertIn("D · Apple", self.html)
        self.assertIn(':root[data-layout="creator"] .sidebar{position:sticky', self.html)
        self.assertIn(':root[data-layout="global"] .app{grid-template-columns:76px', self.html)
        self.assertIn(':root[data-layout="operations"] .app{grid-template-columns:minmax(0,1fr) 218px}', self.html)
        self.assertIn("Spotify · 짙은 스트리밍 다크 UI", self.html)
        self.assertIn("Pinterest · 밝은 탐색 캔버스", self.html)
        self.assertIn("RunwayML · 블랙 크리에이티브 스튜디오", self.html)
        self.assertIn("Apple · 화이트 스페이스", self.html)

    def test_four_design_systems_change_visual_tokens_and_content_hierarchy(self):
        for theme in ("spotify", "pinterest", "runwayml", "apple"):
            self.assertIn(':root[data-layout][data-theme="' + theme + '"] #view-dashboard.active{display:grid;', self.html)
        for theme in ("spotify", "pinterest", "runwayml", "apple"):
            self.assertIn(':root[data-layout][data-theme="' + theme + '"]', self.html)
        self.assertIn(':root[data-layout][data-theme="spotify"] .card{background:linear-gradient', self.html)
        self.assertIn(':root[data-layout][data-theme="pinterest"] #trends{display:block;columns:2', self.html)
        self.assertIn(':root[data-layout][data-theme="runwayml"] .global-analysis-grid{grid-template-columns:repeat(3', self.html)
        self.assertIn(':root[data-layout][data-theme="apple"] .global-analysis-grid{grid-template-columns:repeat(2', self.html)
        self.assertIn("layoutThemeMap={intelligence:'spotify',creator:'pinterest',global:'runwayml',operations:'apple'}", self.html)
        self.assertIn("document.documentElement.dataset.theme=settings.theme", self.html)

    def test_discovery_selection_carries_market_and_source_provenance_into_persisted_studio_job(self):
        self.assertIn('id="studio-source-context"', self.html)
        self.assertIn('data-start-trend-region=', self.html)
        self.assertIn('data-start-trend-source=', self.html)
        self.assertIn('data-start-trend-score-label=', self.html)
        self.assertIn('function openStudioForTrend(trend)', self.html)
        self.assertIn('openStudioForTrend({topic:b.dataset.startTrend', self.html)
        self.assertIn('selectedTrendContext={', self.html)
        self.assertIn('function renderStudioTrendContext()', self.html)
        self.assertIn('trend_context:selectedTrendContext', self.html)
        self.assertIn('renderStudioTrendContext();go(\'studio\')', self.html)

    def test_preferences_load_and_save_through_authenticated_workspace_api(self):
        self.assertIn("async function loadWorkspaceSettings()", self.html)
        self.assertIn("async function persistWorkspaceSettings()", self.html)
        self.assertIn("/preferences", self.html)
        self.assertIn("method:'PUT'", self.html)
        self.assertIn("workspaceSettingsCacheKey", self.html)
        self.assertIn("verify.user.user_id+':'+active.workspace_id", self.html)
        self.assertIn("다른 기기에서도 복원됩니다.", self.html)
        self.assertIn("서버 저장은 실패했습니다:", self.html)

    def test_settings_save_response_cannot_cross_workspace_boundary(self):
        self.assertIn("const requestId=++settingsSaveRequestId,workspaceId=active.workspace_id,snapshot={...settings}", self.html)
        self.assertIn("encodeURIComponent(workspaceId)+'/preferences'", self.html)
        self.assertIn("body:JSON.stringify({...snapshot,theme:themeStorageMap[snapshot.theme]||'navy'})", self.html)
        self.assertGreaterEqual(self.html.count("requestId!==settingsSaveRequestId||workspaceId!==active.workspace_id"), 2)
        self.assertIn("settingsSaveRequestId++;", self.html)

    def test_switching_workspace_reloads_its_own_preferences(self):
        self.assertIn("active=next;loadRequestId++;workspaceSettingsRequestId++;socialAccountsRequestId++;analyticsRefreshRequestId++;tiktokInboxRequestId++;", self.html)
        self.assertIn("await loadWorkspaceSettings()", self.html)
        self.assertIn("await load()", self.html)

    def test_api_has_allowlisted_read_and_write_routes(self):
        self.assertIn('@app.get("/api/hosted/workspaces/{workspace_id}/preferences")', self.api)
        self.assertIn('@app.put("/api/hosted/workspaces/{workspace_id}/preferences")', self.api)
        self.assertIn("class HostedWorkspacePreferencesReq(BaseModel)", self.api)
        self.assertIn('user_id = request.state.hosted_user["user_id"]', self.api)
        self.assertIn('client.update("workspace_preferences"', self.api)
        self.assertIn('client.insert("workspace_preferences"', self.api)

    def test_user_jwt_rest_allowlist_includes_only_public_preferences_table(self):
        self.assertIn('"workspace_preferences"', self.rest)
        self.assertNotIn('"private.workspace_preferences"', self.rest)


    def test_four_visual_theme_palettes_are_not_locked_to_single_nexus_dark_theme(self):
        self.assertIn(':root[data-layout][data-theme="spotify"]{color-scheme:dark', self.html)
        self.assertIn(':root[data-layout][data-theme="pinterest"]{color-scheme:light', self.html)
        self.assertIn(':root[data-layout][data-theme="runwayml"]{color-scheme:dark', self.html)
        self.assertIn(':root[data-layout][data-theme="apple"]{color-scheme:light', self.html)
        self.assertNotIn("document.documentElement.dataset.theme='nexus'", self.html)

    def test_visual_theme_persistence_is_backward_compatible_with_existing_db_enum(self):
        self.assertIn("themeStorageMap={spotify:'navy',pinterest:'light',runwayml:'black',apple:'charcoal'}", self.html)
        self.assertIn("themeNameFromStored", self.html)
        self.assertIn("body:JSON.stringify({...snapshot,theme:themeStorageMap[snapshot.theme]||'navy'})", self.html)
        self.assertIn('theme:themeNameFromStored(result.settings.theme)', self.html)
        self.assertIn('pattern="^(black|charcoal|navy|light)$"', self.api)

    def test_theme_palette_and_typography_are_applied_from_selected_layout(self):
        self.assertIn("document.documentElement.style.setProperty('--accent',settings.accent)", self.html)
        self.assertIn("Pretendard,Malgun Gothic,system-ui,sans-serif", self.html)
        self.assertIn("const selectedTheme=layoutThemeMap[layout]||'spotify'", self.html)
        self.assertIn("accent:settings.accent||themeAccentMap[selectedTheme]", self.html)
        self.assertIn("accent:$('accent-color').value", self.html)
        self.assertIn("const selectLayout=next=>", self.html)

    def test_workspace_refresh_ignores_out_of_order_responses(self):
        self.assertIn("loadRequestId=0", self.html)
        self.assertIn("const requestId=++loadRequestId,workspaceId=active.workspace_id", self.html)
        self.assertIn("if(requestId!==loadRequestId||workspaceId!==active.workspace_id)return", self.html)

    def test_workspace_switch_clears_previous_tenant_snapshot_before_fetch(self):
        self.assertIn("workspaceSettingsRequestId=0", self.html)
        self.assertIn("loadRequestId++;workspaceSettingsRequestId++;socialAccountsRequestId++;analyticsRefreshRequestId++;tiktokInboxRequestId++;", self.html)
        self.assertIn("lastSuccessfulLoadAt=null;data={overview:{},channels:[],jobs:[],schedules:null,topics:null,trends:null,analytics:null}", self.html)
        self.assertIn("이전 워크스페이스 데이터는 표시하지 않습니다.", self.html)

    def test_workspace_preferences_discard_out_of_order_responses(self):
        self.assertIn("const requestId=++workspaceSettingsRequestId,workspaceId=active.workspace_id", self.html)
        self.assertGreaterEqual(self.html.count("requestId!==workspaceSettingsRequestId||workspaceId!==active.workspace_id"), 3)
        self.assertIn("if(active.workspace_id===next.workspace_id)", self.html)

    def test_account_and_manual_analytics_requests_are_tenant_scoped(self):
        self.assertIn("const requestId=++socialAccountsRequestId,workspaceId=active.workspace_id", self.html)
        self.assertIn("requestId!==socialAccountsRequestId||workspaceId!==active.workspace_id", self.html)
        self.assertIn("const requestId=++analyticsRefreshRequestId,workspaceId=active.workspace_id", self.html)
        self.assertIn("requestId!==analyticsRefreshRequestId||workspaceId!==active.workspace_id", self.html)
        self.assertIn("socialAccountsRequestId++;analyticsRefreshRequestId++;", self.html)
        self.assertIn("await loadSocialAccounts();await load()", self.html)

    def test_tiktok_inbox_responses_are_discarded_after_workspace_switch(self):
        self.assertIn("tiktokInboxRequestId=0", self.html)
        self.assertIn("const requestId=++tiktokInboxRequestId,workspaceId=active.workspace_id", self.html)
        self.assertGreaterEqual(self.html.count("requestId!==tiktokInboxRequestId||workspaceId!==active.workspace_id"), 2)
        self.assertIn("analyticsRefreshRequestId++;tiktokInboxRequestId++;", self.html)

    def test_failed_refresh_preserves_last_successful_data_and_reports_freshness(self):
        self.assertIn("lastSuccessfulLoadAt=new Date()", self.html)
        self.assertIn("데이터가 유지됩니다.", self.html)
        self.assertIn("마지막 전체 정상 동기화", self.html)
        self.assertIn("if(requestId!==loadRequestId||workspaceId!==active.workspace_id)return", self.html)

    def test_topic_queue_is_unavailable_not_empty_before_first_successful_fetch(self):
        self.assertIn("topics:null", self.html)
        self.assertIn("topics===null?empty('서버 주제 큐를 불러오지 못했습니다.", self.html)
        self.assertIn("topicResult.status==='fulfilled'?(topicResult.value.items||[]):data.topics", self.html)

    def test_unqueried_trends_and_schedules_are_not_rendered_as_confirmed_empty(self):
        self.assertIn("trends:null", self.html)
        self.assertIn("unavailable?'공개 트렌드 데이터를 불러오지 못했습니다.':'필터에 맞는 트렌드 신호가 없습니다.'", self.html)
        self.assertIn("schedules:null", self.html)
        self.assertIn("data.schedules===null?'예약 목록을 불러오지 못했습니다.':'저장된 예약이 없습니다.'", self.html)

    def test_partial_refresh_preserves_each_failed_optional_workspace_panel(self):
        self.assertIn("topicResult.status==='fulfilled'?(topicResult.value.items||[]):data.topics", self.html)
        self.assertIn("trendResult.status==='fulfilled'?trendResult.value:data.trends", self.html)
        self.assertIn("analyticsResult.status==='fulfilled'?analyticsResult.value:data.analytics", self.html)
        self.assertIn("scheduleResult.status==='fulfilled'?(scheduleResult.value.items||[]):data.schedules", self.html)
        self.assertIn("if(!errors.length)lastSuccessfulLoadAt=new Date()", self.html)
        self.assertIn("실패한 보조 영역은 마지막 정상 데이터를 유지했습니다.", self.html)

    def test_manual_analytics_refresh_failure_keeps_last_successful_snapshot(self):
        self.assertIn("Analytics 새로고침 실패:", self.html)
        self.assertIn("기존에 확인된 분석 데이터는 유지됩니다.", self.html)
        self.assertNotIn("data.analytics={status:'error',note:error.message||'Analytics 조회 실패',channels:[]}", self.html)

    def test_refresh_discards_stale_workspace_success_and_failure_responses(self):
        start = self.html.index("async function load(){")
        end = self.html.index("$('production-plan-form').onsubmit", start)
        load = self.html[start:end]
        guard = "if(requestId!==loadRequestId||workspaceId!==active.workspace_id)return"
        self.assertGreaterEqual(load.count(guard), 2)

    def test_rejected_jobs_offer_revision_without_reopening_approval(self):
        self.assertIn("const rejected=jobs.filter(j=>j.approval_status==='rejected'&&j.stage==='cancelled')", self.html)
        self.assertIn("data-revision-topic=", self.html)
        self.assertIn("data-revision-title=", self.html)
        self.assertIn("data-revision-script=", self.html)
        self.assertIn("data-revise-job=", self.html)
        self.assertIn("/revision", self.html)
        self.assertIn("원본 반려 기록은 보존됩니다.", self.html)

    def test_revision_api_creates_new_job_through_review_revision_rpc(self):
        self.assertIn('class HostedJobRevisionReq(BaseModel)', self.api)
        self.assertIn('def hosted_create_job_revision(', self.api)
        self.assertIn('client.rpc("create_hosted_shorts_job_revision"', self.api)
        self.assertIn('"p_parent_job_id": str(parent_job_id)', self.api)
        self.assertIn('Only rejected jobs can be revised', self.api)

    def test_dashboard_never_coerces_uncollected_analytics_to_zero(self):
        self.assertIn("const netSubscribers=an.subscribers_gained!=null&&an.subscribers_lost!=null?", self.html)
        self.assertIn("['구독자 순증',fmt(netSubscribers)]", self.html)
        self.assertIn("].map(x=>'<div class=\"statline\"><span>'+x[0]+'</span><b>'+fmt(x[1])+'</b></div>')", self.html)
        self.assertNotIn("Number(x[1]||0).toLocaleString('ko-KR'", self.html)


    def test_dashboard_widgets_are_theme_specific_and_user_configurable(self):
        self.assertIn("defaultDashboardWidgetsByTheme", self.html)
        self.assertIn("spotify:['market','signals','metrics','queue','analytics','ops']", self.html)
        self.assertIn("pinterest:['market','crossmarket','category','signals','queue']", self.html)
        self.assertIn("runwayml:['market','coverage','timeline','comparison','signals','analytics']", self.html)
        self.assertIn("apple:['market','signals','metrics','analytics','ops','queue']", self.html)
        self.assertIn('id="dashboard-widget-options"', self.html)
        self.assertIn("data-dashboard-widget-toggle", self.html)
        self.assertIn("function applyDashboardWidgets()", self.html)
        self.assertIn("function renderDashboardWidgetControls()", self.html)
        for widget in ("market", "signals", "coverage", "crossmarket", "category", "timeline", "comparison", "metrics", "queue", "analytics", "ops"):
            self.assertIn('data-dashboard-widget="'+widget+'"', self.html)
        self.assertIn("dashboard_widgets:normalizeDashboardWidgets(result.settings.dashboard_widgets)", self.html)
        self.assertIn("dashboard_widgets", self.api)
        self.assertIn("dashboard_widgets jsonb", (ROOT / "supabase/migrations/20261202093000_nexus_dashboard_widget_preferences.sql").read_text(encoding="utf-8"))


    def test_dashboard_widget_sizes_are_theme_scoped_and_persisted(self):
        self.assertIn("normalizeDashboardWidgetSizes", self.html)
        self.assertIn("dashboard_widget_sizes:normalizeDashboardWidgetSizes(result.settings.dashboard_widget_sizes)", self.html)
        self.assertIn("data-widget-size=", self.html)
        self.assertIn("node.dataset.widgetSize=", self.html)
        self.assertIn("data-widget-size", self.html)
        self.assertIn("dashboard_widget_sizes={...settings.dashboard_widget_sizes,[settings.theme]:sizes}", self.html)
        self.assertIn('value="wide"', self.html)
        self.assertIn('value="compact"', self.html)
        self.assertIn('id="reset-theme-widgets"', self.html)
        self.assertIn("dashboard_widget_sizes", self.api)
        self.assertIn("dashboard_widget_sizes jsonb", (ROOT / "supabase/migrations/20261202110000_nexus_dashboard_widget_sizes.sql").read_text(encoding="utf-8"))

    def test_dashboard_widget_order_is_preserved_when_preferences_reload(self):
        self.assertIn("const normalizeDashboardWidgets=value=>", self.html)
        self.assertIn("value[theme].filter(id=>allowed.has(id)&&!seen.has(id)&&seen.add(id))", self.html)
        self.assertIn("current.includes(widgetId)?current:[...current,widgetId]", self.html)

    def test_dashboard_widget_preferences_can_restore_current_theme_defaults(self):
        self.assertIn('id="reset-theme-widgets"', self.html)
        self.assertIn("function renderDashboardWidgetControls()", self.html)
        self.assertIn("defaultDashboardWidgetsByTheme[settings.theme].slice()", self.html)
        self.assertIn("현재 테마 위젯 기본값 복원", self.html)

    def test_production_progress_is_refreshed_automatically_after_enqueue(self):
        self.assertIn("function refreshProductionProgress(host)", self.html)
        self.assertIn("function startProductionProgressPolling(host)", self.html)
        self.assertIn("setInterval(tick,5000)", self.html)
        self.assertIn("startProductionProgressPolling($('production-progress'))", self.html)
        self.assertIn("chunks_pending", self.html)
        self.assertIn("chunks_failed", self.html)

    def test_dashboard_widget_order_is_user_editable_and_theme_scoped(self):
        self.assertIn("function moveDashboardWidget(widgetId,direction)", self.html)
        self.assertIn("data-widget-move=", self.html)
        self.assertIn("data-direction=", self.html)
        self.assertIn("parent.appendChild(node)", self.html)
        self.assertIn("settings.dashboard_widgets={...settings.dashboard_widgets,[settings.theme]:current}", self.html)
        self.assertIn("위로", self.html)
        self.assertIn("아래로", self.html)
        self.assertIn(".widget-order-controls", self.html)




    def test_theme_switch_refreshes_the_theme_specific_widget_editor(self):
        start=self.html.index("function applySettings(){")
        end=self.html.index("function applyDashboardWidgets()",start)
        self.assertIn("applyDashboardWidgets();renderDashboardWidgetControls()",self.html[start:end])

    def test_dashboard_widget_order_moves_sections_across_the_full_dashboard(self):
        for section in ("market", "analysis", "metrics", "queue", "analytics", "ops"):
            self.assertIn('data-dashboard-section="'+section+'"', self.html)
        self.assertIn("#view-dashboard.active{display:flex}", self.html)
        self.assertIn("section.style.order=", self.html)
        self.assertIn("section.hidden=visible.length===0", self.html)

    def test_studio_exposes_requested_volume_and_chunk_progress(self):
        self.assertIn('id="production-total-target"', self.html)
        self.assertIn('id="production-minimum-platform"', self.html)
        self.assertIn('min="2" step="1" value="30"', self.html)
        self.assertIn("total_target:Math.max(2,Math.floor(Number($('production-total-target').value)||30))", self.html)
        self.assertIn("minimum_per_platform:Math.max(1,Math.floor(Number($('production-minimum-platform').value)||5))", self.html)
        self.assertNotIn('max="100"', self.html)
        self.assertIn("minimumPerPlatform:Math.max(1,Math.floor(Number($('production-minimum-platform').value)||5))", self.html)
        self.assertIn("minimumPerPlatform:Math.max(1,Math.floor(Number($('production-minimum-platform').value)||5))", self.html)
        self.assertIn("/production-batches/requests/", self.html)
        self.assertIn("p.chunks_expected", self.html)
        self.assertIn("p.chunks_pending", self.html)
        self.assertIn("p.chunks_completed", self.html)
        self.assertIn("p.variants_expected", self.html)


    def test_partial_production_request_can_resume_with_same_idempotency_key(self):
        self.assertIn("let pendingProductionRequest=null", self.html)
        self.assertIn("const request=pendingProductionRequest||", self.html)
        self.assertIn("idempotency_key:request.key", self.html)
        self.assertIn("pendingProductionRequest?'부분 실패 요청 재개'", self.html)
        self.assertIn("pendingProductionRequest.workspaceId!==active.workspace_id", self.html)

    def test_partial_production_request_survives_browser_reload(self):
        self.assertIn("const pendingProductionStorageKey=()", self.html)
        self.assertIn("function loadPendingProductionRequest()", self.html)
        self.assertIn("function savePendingProductionRequest(value)", self.html)
        self.assertIn("localStorage.setItem(pendingProductionStorageKey(),JSON.stringify(value))", self.html)
        self.assertIn("pendingProductionRequest=pendingProductionRequest||loadPendingProductionRequest()", self.html)
        self.assertIn("savePendingProductionRequest(null)", self.html)

    def test_legacy_manual_appearance_overrides_are_hidden(self):
        self.assertIn(".appearance-customization{display:none!important}", self.html)
        self.assertIn("디자인 레이아웃 · 4가지 테마", self.html)

if __name__ == "__main__":
    unittest.main()
