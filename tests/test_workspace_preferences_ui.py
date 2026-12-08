from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class WorkspacePreferencesUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        cls.api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        cls.rest = (ROOT / "supabase_rest.py").read_text(encoding="utf-8")
        cls.i18n = (ROOT / "frontend/i18n.js").read_text(encoding="utf-8")

    def test_header_has_immediate_four_layout_switcher(self):
        self.assertIn('id="header-layout"', self.html)
        for layout in ("intelligence", "creator", "global", "operations"):
            self.assertIn('value="' + layout + '"', self.html)
        self.assertIn("$('header-layout').onchange=async()=>", self.html)
        self.assertIn("await persistWorkspaceSettings()", self.html)

    def test_navigation_layout_does_not_apply_legacy_dashboard_presentation_modes(self):
        self.assertIn("presentation_mode:'intelligence'", self.html)
        self.assertNotIn("dataset.presentation=settings.presentation_mode", self.html)
        self.assertIn("presentation_mode:'intelligence',theme:themeStorageMap[snapshot.theme]||'navy'", self.html)
        self.assertIn('id="header-layout"', self.html)
        self.assertNotIn('id="dashboard-presentation"', self.html)
        self.assertNotIn('data-presentation-choice=', self.html)
        migration = (ROOT / "supabase" / "migrations" / "20261206155706_nexus_dashboard_presentation_mode.sql").read_text(encoding="utf-8")
        self.assertIn("presentation_mode text NOT NULL DEFAULT 'intelligence'", migration)
        self.assertIn("'executive'", migration)

    def test_switching_navigation_views_resets_the_page_to_top(self):
        self.assertIn("window.scrollTo({top:0,behavior:'auto'})", self.html)
        self.assertIn("function go(name)", self.html)

    def test_layout_presets_change_navigation_only_and_visual_theme_is_separate(self):
        self.assertIn("탐색 메뉴 위치", self.html)
        self.assertIn(':root[data-layout="creator"] .sidebar{position:sticky', self.html)
        self.assertIn(':root[data-layout="global"] .app{grid-template-columns:76px', self.html)
        self.assertIn(':root[data-layout="operations"] .app{grid-template-columns:minmax(0,1fr) 244px}', self.html)
        self.assertIn(':root[data-layout="operations"] .main{grid-column:1;grid-row:1}', self.html)
        self.assertIn(":root[data-layout] #dashboard-main{grid-template-columns:minmax(0,1.6fr)", self.html)
        self.assertIn(":root[data-layout] .card{background:var(--panel)", self.html)
        self.assertIn("A · 왼쪽 메뉴", self.html)
        self.assertIn("B · 상단 메뉴", self.html)
        self.assertIn("C · 아이콘 메뉴", self.html)
        self.assertIn("D · 오른쪽 메뉴", self.html)

    def test_all_navigation_layouts_preserve_identical_content_hierarchy_and_brand_tokens(self):
        self.assertIn("/* Theme tokens are owned exclusively by data-theme; A/B/C/D only position the navigation dock. */", self.html)
        self.assertNotIn(":root[data-layout]{color-scheme:dark;--bg:#050811", self.html)
        self.assertIn(":root[data-theme=\"spotify\"]", self.html)
        self.assertIn(":root[data-theme=\"pinterest\"]", self.html)
        self.assertIn(":root[data-theme=\"runwayml\"]", self.html)
        self.assertIn(":root[data-theme=\"apple\"]", self.html)
        self.assertIn(":root[data-layout] #metrics{grid-template-columns:repeat(4,minmax(0,1fr))}", self.html)
        self.assertIn(':root[data-layout="creator"] .sidebar{position:sticky', self.html)
        self.assertIn(":root[data-layout] #dashboard-main{grid-template-columns:minmax(0,1.6fr) minmax(270px,.8fr)}", self.html)
        self.assertIn(':root[data-layout="operations"] .main{grid-column:1;grid-row:1}', self.html)
        for theme in ("spotify", "pinterest", "runwayml", "apple"):
            self.assertIn(':root[data-theme="' + theme + '"]', self.html)
        self.assertIn("const defaultSettings={locale:'ko',layout:'intelligence',presentation_mode:'intelligence',theme:'spotify',accent:'#4d8dff'", self.html)

    def test_discovery_selection_carries_market_and_source_provenance_into_persisted_studio_job(self):
        self.assertIn('id="studio-source-context"', self.html)
        self.assertIn("data-start-trend-region=", self.html)
        self.assertIn("data-start-trend-source=", self.html)
        self.assertIn("data-start-trend-score-label=", self.html)
        self.assertIn("selectedTrendContext={trend_approval_id:b.dataset.trendApprovalId", self.html)
        self.assertIn("function renderStudioTrendContext()", self.html)
        self.assertIn("trend_context:selectedTrendContext", self.html)
        self.assertIn("renderStudioTrendContext();go('studio')", self.html)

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
        self.assertIn("const requestId=++settingsSaveRequestId,workspaceId=active.workspace_id,snapshot={...settings,presentation_mode:'intelligence',theme:themeNameFromStored(settings.theme),card:'rounded',density:'comfortable',font:'pretendard',chart:'expanded'}", self.html)
        self.assertIn("encodeURIComponent(workspaceId)+'/preferences'", self.html)
        self.assertIn("body:JSON.stringify({...snapshot,presentation_mode:'intelligence',theme:themeStorageMap[snapshot.theme]||'navy'})", self.html)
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

    def test_frontend_modules_are_served_from_the_workspace_origin(self):
        self.assertIn('FRONTEND_ASSET_DIR = Path(__file__).resolve().parent / "frontend"', self.api)
        self.assertIn('app.mount("/frontend", StaticFiles(directory=str(FRONTEND_ASSET_DIR)), name="frontend")', self.api)

    def test_user_jwt_rest_allowlist_includes_only_public_preferences_table(self):
        self.assertIn('"workspace_preferences"', self.rest)
        self.assertNotIn('"private.workspace_preferences"', self.rest)

    def test_header_locale_switcher_loads_and_persists_ko_en_ja(self):
        self.assertIn('id="header-locale"', self.html)
        for locale in ("ko", "en", "ja"):
            self.assertIn('value="' + locale + '"', self.html)
        self.assertIn('<script src="/frontend/i18n.js"></script>', self.html)
        self.assertIn("locale:'ko'", self.html)
        self.assertIn("locale:localStorage.getItem('nexus-locale')||defaultSettings.locale", self.html)
        self.assertIn("window.NEXUS_I18N.setLocale(settings.locale||'ko')", self.html)
        self.assertIn("$('header-locale').onchange=async()=>", self.html)
        self.assertIn("await persistWorkspaceSettings()", self.html)
        self.assertIn('locale: str = Field(default="ko", pattern="^(ko|en|ja)$")', self.api)

    def test_locale_runtime_has_korean_english_japanese_dictionaries_and_dynamic_node_support(self):
        self.assertIn("const dictionaries=", self.i18n)
        self.assertIn('"en":', self.i18n)
        self.assertIn('"ja":', self.i18n)
        self.assertIn("MutationObserver", self.i18n)
        self.assertIn("record.type==='characterData'", self.i18n)
        self.assertIn("record.type==='attributes'", self.i18n)
        self.assertIn("attributeFilter:['title','placeholder','aria-label']", self.i18n)
        self.assertIn("window.NEXUS_I18N={setLocale,getLocale:()=>activeLocale,apply,localeNames}", self.i18n)
        self.assertIn('"로그아웃":"Sign out"', self.i18n)
        self.assertIn('"AI 콘텐츠 스튜디오":"AI Content Studio"', self.i18n)

    def test_four_visual_themes_and_accent_preference_persist(self):
        self.assertIn('id="header-theme"', self.html)
        self.assertIn("settings.theme=$('header-theme').value", self.html)
        self.assertIn("document.documentElement.dataset.theme=settings.theme", self.html)
        for theme in ("spotify", "pinterest", "runwayml", "apple"):
            self.assertIn('value="' + theme + '"', self.html)
        self.assertIn('id="accent-color"', self.html)
        self.assertIn('id="accent-preset"', self.html)
        self.assertIn("await persistWorkspaceSettings()", self.html)

    def test_four_theme_profiles_map_to_existing_database_enum(self):
        self.assertIn("themeStorageMap={spotify:'navy',pinterest:'light',runwayml:'black',apple:'charcoal'}", self.html)
        self.assertIn("themeNameFromStored=(value)=>", self.html)
        self.assertIn("body:JSON.stringify({...snapshot,presentation_mode:'intelligence',theme:themeStorageMap[snapshot.theme]||'navy'})", self.html)
        self.assertIn("theme:themeNameFromStored(result.settings.theme)", self.html)
        self.assertIn('pattern="^(black|charcoal|navy|light|aurora)$"', self.api)
        self.assertIn("theme IN ('black', 'charcoal', 'navy', 'light', 'aurora')", (ROOT / "supabase/migrations/20261204142025_nexus_workspace_aurora_theme.sql").read_text(encoding="utf-8"))

    def test_visual_themes_preserve_typography_and_user_accent(self):
        self.assertIn("theme:'spotify'", self.html)
        self.assertIn("Pretendard, Malgun Gothic, system-ui, sans-serif", self.html)
        self.assertIn("document.documentElement.style.setProperty('--accent',settings.accent||'#4d8dff')", self.html)
        self.assertIn(":root[data-layout] .card{background:var(--panel)", self.html)
        for token in ("--accent:#1ed760", "--accent:#e60023", "--accent:#c9ccd1", "--accent:#0066cc"):
            self.assertIn(token, self.html)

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
        self.assertIn("class HostedJobRevisionReq(BaseModel)", self.api)
        self.assertIn("def hosted_create_job_revision(", self.api)
        revision_route = self.api.split("def hosted_create_job_revision(", 1)[1]
        self.assertIn("client.rpc(", revision_route)
        self.assertIn('"create_hosted_shorts_job_revision"', revision_route)
        self.assertIn('"p_parent_job_id": str(parent_job_id)', self.api)
        self.assertIn("Only rejected jobs can be revised", self.api)

    def test_dashboard_never_coerces_uncollected_analytics_to_zero(self):
        self.assertIn("const netSubscribers=an.subscribers_gained!=null&&an.subscribers_lost!=null?", self.html)
        self.assertIn("['구독자 순증',fmt(netSubscribers)]", self.html)
        self.assertIn("].map(x=>'<div class=\"statline\"><span>'+x[0]+'</span><b>'+fmt(x[1])+'</b></div>')", self.html)
        self.assertNotIn("Number(x[1]||0).toLocaleString('ko-KR'", self.html)

    def test_appearance_settings_expose_four_theme_selector_and_accent_control(self):
        self.assertIn('id="header-theme"', self.html)
        self.assertIn(":root[data-layout] .appearance-customization>.setting:nth-child(-n+2){display:block!important}", self.html)
        for theme in ("spotify", "pinterest", "runwayml", "apple"):
            self.assertIn('value="' + theme + '"', self.html)
        self.assertIn('id="accent-color"', self.html)
        self.assertIn('id="accent-preset"', self.html)
        for control in ("card-style", "density", "font-family", "chart-style"):
            self.assertNotIn('id="' + control + '"', self.html)
        self.assertNotIn("visual-theme-setting", self.html)
        self.assertNotIn('data-visual-theme=', self.html)
        self.assertIn("theme:'editorial_dark'", self.html)

    def test_live_workspace_states_and_editor_controls_are_localized_in_english_and_japanese(self):
        for source in (
            '"DEMO · 읽기 전용"',
            '"승인 완료"',
            '"업로드 대기"',
            '"비공개 업로드 중"',
            '"게시 완료"',
            '"처리 대기"',
            '"접근 가능한 워크스페이스가 없습니다."',
            '"국가 필터"',
            '"트렌드 키워드 검색"',
            '"장면 순서 타임라인"',
            '"미리 들을 대사 일부를 입력하거나 비워 두면 현재 대본 앞부분을 사용합니다."',
            '"시작(ms)"',
            '"종료(ms)"',
            '"자막 내용"',
            '"승인 권한이 없습니다"',
            '"반려 권한이 없습니다"',
            '"위임 내역을 불러오는 중입니다."',
            '"타임라인 편집"',
            '"영상 미리보기"',
            '"콘텐츠 렌더 워커"',
        ):
            with self.subTest(source=source):
                self.assertIn(source, self.i18n)
        self.assertIn('"DEMO · 읽기 전용":"DEMO · read only"', self.i18n)
        self.assertIn('"DEMO · 읽기 전용":"DEMO · 読み取り専用"', self.i18n)
        self.assertIn('"장면 순서 타임라인":"Scene order timeline"', self.i18n)
        self.assertIn('"장면 순서 타임라인":"シーン順序タイムライン"', self.i18n)
        self.assertIn('"승인 권한이 없습니다":"You do not have approval permission"', self.i18n)
        self.assertIn('"승인 권한이 없습니다":"承認権限がありません"', self.i18n)

    def test_discovery_review_and_timeline_labels_have_english_and_japanese_copy(self):
        for source in (
            '"최종 승인 후 게시 · 비공개 기본값"',
            '"Channel Performance · 최근 28일"',
            '"트랙 / 클립"',
            '"타임라인 시작(ms)"',
            '"소스 시작(ms)"',
            '"소스 종료(ms)"',
            '"항상 비공개"',
            '"차단 · 변경 불가"',
            '"검토 권한 없음"',
            '"제작 승인"',
            '"일일 제작 목표"',
            '"재편집 변형"',
            '"실제 프로세스 상태"',
            '"원본 출처 열기"',
        ):
            with self.subTest(source=source):
                self.assertIn(source, self.i18n)
        self.assertIn('"트랙 / 클립":"Track / clip"', self.i18n)
        self.assertIn('"트랙 / 클립":"トラック／クリップ"', self.i18n)
        self.assertIn('"검토 권한 없음":"No review permission"', self.i18n)
        self.assertIn('"검토 권한 없음":"レビュー権限がありません"', self.i18n)
        self.assertIn('"항상 비공개":"Always private"', self.i18n)
        self.assertIn('"항상 비공개":"常に非公開"', self.i18n)

    def test_dates_times_and_numbers_follow_the_selected_workspace_locale(self):
        self.assertIn("const uiLocaleTag=()=>({ko:'ko-KR',en:'en-US',ja:'ja-JP'}", self.html)
        self.assertIn("formatUiDateTime=value=>", self.html)
        self.assertIn("formatUiTime=value=>", self.html)
        self.assertIn("formatUiNumber=(value,options)=>", self.html)
        self.assertIn("formatUiNumber(v,{maximumFractionDigits:1})", self.html)
        self.assertIn("formatUiDateTime(ctx.observed_at)", self.html)
        self.assertIn("formatUiDateTime(point.observed_at)", self.html)
        self.assertIn("formatUiDateTime(item.updated_at)", self.html)
        for formatter in ("toLocaleString('ko-KR'", "toLocaleDateString('ko-KR'", "toLocaleTimeString('ko-KR'"):
            with self.subTest(formatter=formatter):
                self.assertNotIn(formatter, self.html)

    def test_locale_change_rerenders_locale_sensitive_workspace_panels(self):
        self.assertIn("document.addEventListener('nexus:localechange',()=>{", self.html)
        for renderer in ("render();", "renderTopics();", "renderTrends();", "renderSchedules();"):
            with self.subTest(renderer=renderer):
                self.assertIn(renderer, self.html)


if __name__ == "__main__":
    unittest.main()
