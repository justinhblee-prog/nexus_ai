import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
PAGE = ROOT / "signup.html"
INDEX = ROOT / "index.html"
WORKSPACE = ROOT / "workspace.html"


class HostedSignupPageContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = PAGE.read_text(encoding="utf-8")

    def test_button_font_declarations_use_valid_css_properties(self):
        workspace = WORKSPACE.read_text(encoding="utf-8")
        for page in (self.html, workspace):
            self.assertNotIn("font:700 14px inherit", page)
            self.assertNotIn("font:600 12px/1.2 inherit", page)
            self.assertNotIn("font:600 12px inherit", page)
        self.assertIn("font-family:inherit;font-size:14px;font-weight:700", self.html)
        self.assertIn("font-family:inherit;font-size:12px;line-height:1.2;font-weight:600", self.html)
        self.assertIn("font-family:inherit;font-size:12px;font-weight:600", workspace)

    def test_supabase_client_is_pinned_and_uses_browser_safe_config_endpoint(self):
        self.assertIn("@supabase/supabase-js@2.119.2", self.html)
        self.assertIn("/api/hosted/auth-config", self.html)
        self.assertIn("config.publishable_key", self.html)
        self.assertNotIn("service_role", self.html.lower())
        self.assertNotIn("sb_secret_", self.html.lower())

    def test_workspace_dashboard_metrics_load_from_tenant_scoped_hosted_overview(self):
        for metric_id in ("metric-channels", "metric-jobs", "metric-review", "metric-published"):
            self.assertIn('id="' + metric_id + '"', self.html)
        self.assertIn("async function loadWorkspaceOverview()", self.html)
        self.assertIn("/overview", self.html)
        self.assertIn('headers: { Authorization: "Bearer " + activeAccessToken }', self.html)
        self.assertIn("await loadWorkspaceOverview()", self.html)

    def test_hosted_workspace_supports_four_layouts_and_custom_accent(self):
        for layout in ("intelligence", "creator", "global", "operations"):
            self.assertIn('value="' + layout + '"', self.html)
        self.assertIn('id="studio-accent"', self.html)
        self.assertIn("function applyStudioAppearance(layout, accent, persist = true)", self.html)
        self.assertIn('const layoutKey = activeWorkspaceId ? "nexus-layout:" + activeWorkspaceId : "nexus-layout"', self.html)
        self.assertIn('const accentKey = activeWorkspaceId ? "nexus-accent:" + activeWorkspaceId : "nexus-accent"', self.html)
        self.assertIn("localStorage.setItem(layoutKey, safeLayout)", self.html)
        self.assertIn("localStorage.setItem(accentKey, safeAccent)", self.html)
        self.assertIn('document.body.dataset.authenticated = "true"', self.html)
        self.assertIn(':root[data-layout="operations"]', self.html)

    def test_hosted_workspace_trend_radar_uses_authenticated_tenant_route(self):
        self.assertIn('id="trend-panel"', self.html)
        self.assertIn("/trends", self.html)
        self.assertIn('id="refresh-trends"', self.html)
        self.assertIn("detail.textContent = region + item.topic", self.html)
        self.assertIn('rel = "noopener noreferrer"', self.html)
        self.assertIn('useTopic.textContent = "큐에 저장"', self.html)
        self.assertIn("loadWorkspaceTrends()", self.html)
        self.assertIn("Promise.allSettled([", self.html)

    def test_dashboard_metrics_load_independently_of_secondary_workspace_panels(self):
        self.assertIn("const panelLoads = await Promise.allSettled([", self.html)
        self.assertIn("void loadWorkspaceOverview();", self.html)
        self.assertIn("loadWorkspaceMembers(),", self.html)
        self.assertIn("loadJobs(),", self.html)
        self.assertIn('const failedPanels = panelLoads.filter(result => result.status === "rejected")', self.html)

    def test_saved_topic_queue_is_scoped_to_user_and_workspace_with_deduplication(self):
        self.assertIn('id="saved-topic-queue"', self.html)
        self.assertIn("function savedTopicQueueKey()", self.html)
        self.assertIn('"nexus-topic-queue:" + currentUserId + ":" + activeWorkspaceId', self.html)
        self.assertIn("async function saveTrendTopic(item)", self.html)
        self.assertIn("이미 제작 주제 큐에 저장된 주제입니다.", self.html)
        self.assertIn("최대 50개까지 저장할 수 있습니다.", self.html)
        self.assertIn('useTopic.textContent = "큐에 저장"', self.html)
        self.assertIn('textContent = "제작 입력"', self.html)
        self.assertIn("renderSavedTopicQueue()", self.html)
        self.assertIn("const remainingQueue = readSavedTopicQueue().filter(item => item.id !== queuedItem.id)", self.html)
        self.assertIn('savedTopicQueueMode === "server"', self.html)
        self.assertIn("topic-queue/", self.html)
        self.assertIn("서버 저장형 주제 큐", self.html)
        self.assertIn("브라우저 임시 저장", self.html)

    def test_hosted_job_cards_show_pipeline_stages_and_inline_private_preview(self):
        self.assertIn('queued: "제작 대기"', self.html)
        self.assertIn('rendering: "영상 렌더링"', self.html)
        self.assertIn('review_pending: "최종 검토 대기"', self.html)
        self.assertIn('new Intl.DateTimeFormat("ko-KR"', self.html)
        self.assertIn('document.createElement("video")', self.html)
        self.assertIn("player.src = previewResult.signed_url", self.html)
        self.assertNotIn("window.location.assign(previewResult.signed_url)", self.html)

    def test_final_approval_refreshes_jobs_and_workspace_metrics(self):
        approval_start = self.html.index('"/api/hosted/jobs/" + encodeURIComponent(item.job_id) + "/approve"')
        approval_end = self.html.index('showMessage("최종 승인되었습니다.', approval_start)
        approval_handler = self.html[approval_start:approval_end]
        self.assertIn("await loadJobs()", approval_handler)
        self.assertIn("await loadWorkspaceOverview()", approval_handler)

    def test_email_registration_login_and_recovery_flows_exist(self):
        self.assertIn("supabase.auth.signUp", self.html)
        self.assertIn("supabase.auth.signInWithPassword", self.html)
        self.assertIn("supabase.auth.resetPasswordForEmail", self.html)
        self.assertIn("supabase.auth.updateUser", self.html)
        self.assertIn("emailRedirectTo", self.html)

    def test_session_is_verified_by_backend_before_workspace_display(self):
        self.assertIn('"/api/hosted/session"', self.html)
        self.assertIn('Authorization: "Bearer " + session.access_token', self.html)
        self.assertIn('"/api/hosted/workspaces"', self.html)
        self.assertNotIn('.from("workspaces")', self.html)
        self.assertIn("verified.user.user_id !== user.id", self.html)

    def test_local_session_storage_and_text_only_status_rendering(self):
        self.assertIn("storage: window.localStorage", self.html)
        self.assertIn("message.textContent = text", self.html)
        self.assertNotIn("innerHTML =", self.html)

    def test_studio_header_links_to_hosted_account_access(self):
        index = INDEX.read_text(encoding="utf-8")
        self.assertIn('href="/signup"', index)
        self.assertIn("회원가입 / 로그인", index)

    def test_multi_workspace_selector_switches_active_tenant_and_refreshes_data(self):
        self.assertIn('id="workspace-select"', self.html)
        self.assertIn('id="workspace-picker"', self.html)
        self.assertIn("workspaceSelect.appendChild(option)", self.html)
        self.assertIn("activeWorkspaceId = workspace.workspace_id", self.html)
        self.assertIn("activeWorkspaceRole = workspace.member_role", self.html)
        self.assertIn("await loadConnections()", self.html)
        self.assertIn("해당 워크스페이스의 채널과 작업만 표시됩니다.", self.html)

    def test_signout_and_auth_expiry_clear_cached_tenant_credentials_and_data(self):
        self.assertIn("function clearHostedSession()", self.html)
        self.assertIn("activeAccessToken = null", self.html)
        self.assertIn("activeWorkspaceId = null", self.html)
        self.assertIn("activeWorkspaceRole = null", self.html)
        self.assertIn('document.getElementById("connections").replaceChildren()', self.html)
        self.assertIn('document.getElementById("jobs").replaceChildren()', self.html)
        for tenant_node in ("trend-items", "workspace-members", "account-deletion-blockers"):
            self.assertIn('document.getElementById("' + tenant_node + '").replaceChildren()', self.html)
        self.assertIn('for (const metricId of ["metric-channels", "metric-jobs", "metric-review", "metric-published"])', self.html)
        self.assertIn('document.getElementById(metricId).textContent = "—"', self.html)
        self.assertIn('document.getElementById("deletion-password").value = ""', self.html)
        self.assertIn("requestedWorkspaceId !== activeWorkspaceId || requestedToken !== activeAccessToken", self.html)
        self.assertIn("if (requestedWorkspaceId !== activeWorkspaceId || requestedToken !== activeAccessToken) return;", self.html)
        self.assertIn("if (requestedToken !== activeAccessToken) return;", self.html)
        self.assertIn("const requestedRole = activeWorkspaceRole", self.html)
        self.assertIn("if (!session) clearHostedSession()", self.html)

    def test_workspace_switch_failure_restores_previous_selection(self):
        self.assertIn("const previousWorkspaceId = activeWorkspaceId", self.html)
        self.assertIn('select.value = activeWorkspaceId || ""', self.html)
        self.assertIn("finally {\n        select.disabled = false;", self.html)

    def test_account_deletion_ui_requires_preflight_password_reauth_and_exact_phrase(self):
        self.assertIn('id="account-deletion-panel"', self.html)
        self.assertIn('"/api/hosted/account/deletion/preflight"', self.html)
        self.assertIn('"/api/hosted/account/deletion/request"', self.html)
        self.assertIn('id="deletion-password"', self.html)
        self.assertIn("supabase.auth.signInWithPassword", self.html)
        self.assertIn("DELETE MY ACCOUNT", self.html)
        self.assertIn('id="workspace-members-panel"', self.html)
        self.assertIn('"/api/hosted/workspaces/" + encodeURIComponent(requestedWorkspaceId) + "/members"', self.html)
        self.assertIn('"/transfer-ownership"', self.html)
        self.assertIn('JSON.stringify({ role: "admin" })', self.html)
        self.assertIn("소유권을 이전했습니다.", self.html)
        self.assertIn('scope: "local"', self.html)
        self.assertIn("showDeletionRetryOnly", self.html)

    def test_settings_is_the_single_home_for_account_connections_and_workspace_appearance(self):
        self.assertIn('data-studio-view="settings">Settings</button>', self.html)
        self.assertIn('data-studio-section="settings"', self.html)
        self.assertIn('id="settings-accounts"', self.html)
        self.assertIn('id="social-account-hub"', self.html)
        self.assertIn('id="connect-youtube"', self.html)
        self.assertIn('data-settings-open="accounts"', self.html)
        self.assertIn('document.querySelectorAll("[data-settings-open]")', self.html)
        self.assertIn('document.getElementById("settings-accounts").scrollIntoView', self.html)
        self.assertIn('data-layout-preset="intelligence"', self.html)
        self.assertIn('data-layout-preset="creator"', self.html)
        self.assertIn('data-layout-preset="global"', self.html)
        self.assertIn('data-layout-preset="operations"', self.html)
        self.assertIn('document.querySelectorAll("[data-layout-preset]")', self.html)
        self.assertIn('data-studio-section="publishing"', self.html)
        self.assertIn("Settings의 계정 및 채널 관리", self.html)

    def test_authenticated_appearance_cache_is_scoped_to_active_workspace(self):
        self.assertIn('activeWorkspaceId ? "nexus-layout:" + activeWorkspaceId : "nexus-layout"', self.html)
        self.assertIn('activeWorkspaceId ? "nexus-accent:" + activeWorkspaceId : "nexus-accent"', self.html)
        self.assertIn('localStorage.setItem("nexus-layout:" + activeWorkspaceId', self.html)

    def test_account_management_appearance_uses_workspace_server_preferences(self):
        self.assertIn("async function loadStudioAppearancePreferences()", self.html)
        self.assertIn("async function persistStudioAppearancePreferences()", self.html)
        self.assertIn('"/api/hosted/workspaces/" + encodeURIComponent(activeWorkspaceId) + "/preferences"', self.html)
        self.assertIn('method: "PUT"', self.html)
        self.assertIn("await loadStudioAppearancePreferences()", self.html)
        self.assertIn("void persistStudioAppearancePreferences()", self.html)
        self.assertIn('localStorage.setItem("nexus-layout:" + activeWorkspaceId', self.html)

    def test_multi_platform_account_hub_lists_providers_and_multiple_connections(self):
        self.assertIn('id="social-account-hub"', self.html)
        self.assertIn('id="social-platforms"', self.html)
        self.assertIn('id="social-channels"', self.html)
        self.assertIn("/social/platforms", self.html)
        self.assertIn("/social/connections", self.html)
        self.assertIn("연결 계정 ", self.html)
        self.assertIn("YouTube 계정 추가", self.html)
        self.assertIn("연동 준비 중", self.html)
        self.assertIn('["youtube", "tiktok"].includes(item.provider)', self.html)
        self.assertIn('item.platform === "youtube"', self.html)

    def test_authenticated_signup_gateway_redirects_to_main_workspace_unless_manage_mode(self):
        self.assertIn('new URLSearchParams(window.location.search).get("manage") !== "1"', self.html)
        self.assertIn('window.location.replace(query ? "/?" + query : "/")', self.html)
        workspace = WORKSPACE.read_text(encoding="utf-8")
        self.assertNotIn('href="/signup?manage=1"', workspace)
        self.assertIn("data-open-account-management", workspace)
        self.assertIn("go('settings')", workspace)

    def test_account_access_uses_refreshed_premium_split_layout(self):
        self.assertIn("NEXUS 2026 account experience", self.html)
        self.assertIn(".intro:before", self.html)
        self.assertIn('.tabs button[aria-selected="true"]', self.html)
        self.assertIn("grid-template-columns:minmax(0,1.18fr)", self.html)

    def test_account_and_workspace_share_layout_preferences(self):
        self.assertIn('activeWorkspaceId ? "nexus-layout:" + activeWorkspaceId : "nexus-layout"', self.html)
        self.assertIn('activeWorkspaceId ? "nexus-accent:" + activeWorkspaceId : "nexus-accent"', self.html)
        self.assertIn('localStorage.getItem("nexus-layout")', self.html)

    def test_main_workspace_settings_exposes_account_and_channel_management(self):
        workspace = WORKSPACE.read_text(encoding="utf-8")
        self.assertIn('id="view-settings"', workspace)
        self.assertIn("['settings','☷','워크스페이스 설정']", workspace)
        self.assertIn("워크스페이스 설정", workspace)
        self.assertIn("계정 및 채널 관리", workspace)
        self.assertNotIn('href="/signup?manage=1"', workspace)
        self.assertIn("data-open-account-management", workspace)
        self.assertIn("Settings에서 계정 관리", workspace)
        self.assertIn('id="social-platforms"', workspace)
        self.assertIn('id="connections"', workspace)
        self.assertIn('id="social-channels"', workspace)
        self.assertIn("async function loadSocialAccounts()", workspace)
        self.assertIn("async function startSocialConnect(provider,button)", workspace)
        self.assertIn("/social/platforms", workspace)
        self.assertIn("/social/connections", workspace)
        self.assertIn("data-open-account-management]", workspace)
        self.assertIn('id="header-theme"', workspace)
        for theme in ("spotify", "pinterest", "runwayml", "apple"):
            self.assertIn('<option value="' + theme + '">', workspace)
        self.assertIn("document.documentElement.dataset.theme=settings.theme", workspace)
        self.assertIn("theme:'spotify',accent:'#4d8dff'", workspace)
        self.assertIn("themeStorageMap={spotify:'navy',pinterest:'light',runwayml:'black',apple:'charcoal'}", workspace)
        self.assertIn('id="accent-color"', workspace)
        self.assertIn('id="accent-preset"', workspace)
        self.assertIn("#050811", workspace)
        self.assertIn("--panel:#0b101d", workspace)
        self.assertIn("--text:#f4f7fb;--muted:#91a0b8;--accent:#4d8dff", workspace)
        for control in ("card-style", "density", "font-family", "chart-style"):
            self.assertNotIn('id="' + control + '"', workspace)

    def test_social_connect_buttons_explain_unconfigured_provider_instead_of_disappearing(self):
        workspace = WORKSPACE.read_text(encoding="utf-8")
        self.assertIn("button.hidden=!canManage;", workspace)
        self.assertIn("button.disabled=!canManage;", workspace)
        self.assertIn("Keep the connect action reachable for admins", workspace)
        self.assertNotIn("button.disabled=!p?.connectable;", workspace)
        self.assertIn("button.title=p?.connectable?'':unavailable;", workspace)
        self.assertIn("connection setup is required.", workspace)
        self.assertIn("の接続設定が必要です.", workspace)
        self.assertNotIn("button.hidden=!canManage||!p?.connectable;", workspace)

    def test_platform_account_descriptions_are_localized_and_include_x_as_future_connector(self):
        workspace = WORKSPACE.read_text(encoding="utf-8")
        for platform in ("youtube", "tiktok", "instagram", "facebook", "linkedin", "x"):
            self.assertIn(platform + ":{ko:", workspace)
            self.assertIn("en:", workspace)
            self.assertIn("ja:", workspace)
        self.assertIn('"id": "x"', (ROOT / "social_platforms.py").read_text(encoding="utf-8"))
        self.assertIn("video publishing API access", workspace)
        self.assertIn("nexus:localechange", workspace)

    def test_workspace_layout_choices_have_visible_previews_and_distinct_compositions(self):
        workspace = WORKSPACE.read_text(encoding="utf-8")
        for layout in ("intelligence", "creator", "global", "operations"):
            self.assertIn('data-layout-choice="' + layout + '"', workspace)
            self.assertIn(':root[data-layout="' + layout + '"]', workspace)
        self.assertIn('id="layout-options"', workspace)
        self.assertIn('id="layout-preview-note"', workspace)
        self.assertIn("document.querySelectorAll('[data-layout-choice]')", workspace)

    def test_main_workspace_has_separate_dashboard_and_shorts_request_views(self):
        workspace = WORKSPACE.read_text(encoding="utf-8")
        self.assertIn('id="view-dashboard"', workspace)
        self.assertIn('id="view-studio"', workspace)
        self.assertIn('id="create-form"', workspace)
        self.assertIn('id="topic"', workspace)
        self.assertIn('id="channel"', workspace)
        self.assertIn('data-goto="studio"', workspace)

    def test_connected_youtube_account_is_clearly_shown_in_workspace_ui(self):
        self.assertIn("const youtubeConnectedCount = Number(youtube?.connected_account_count || 0)", self.html)
        self.assertIn('"연결됨 " + String(connectedCount) + "개"', self.html)
        self.assertIn('"연결 완료 · 계정 " + String(youtubeConnectedCount) + "개 · 활성 채널 " + String(youtubeChannelCount) + "개"', self.html)
        self.assertIn('dashboardConnect.hidden = isYoutubeConnected || !["owner", "admin"].includes(requestedRole)', self.html)
        self.assertIn('id="dashboard-next-step"', self.html)
        self.assertIn('dashboardNext.classList.toggle("hidden", !isYoutubeConnected)', self.html)
        self.assertIn('dashboardTitle.textContent = isYoutubeConnected ? "YouTube 연결 완료" : "소셜 계정 연결"', self.html)
        self.assertIn('dashboard-next-step").addEventListener("click"', self.html)
        self.assertIn("studioButton.click()", self.html)
        self.assertIn('document.getElementById("job-topic")?.focus()', self.html)

    def test_youtube_channel_connect_and_disconnect_controls_use_authenticated_api(self):
        self.assertIn("/social/connections", self.html)
        self.assertIn('encodeURIComponent(provider) + "/connect"', self.html)
        self.assertIn('startSocialConnect("youtube"', self.html)
        self.assertIn('"/disconnect"', self.html)
        self.assertIn("YouTube 계정 추가", self.html)
        self.assertIn("authorization_url", self.html)
        self.assertIn('"/jobs"', self.html)
        self.assertIn('"/preview"', self.html)
        self.assertIn('"/approve"', self.html)
        self.assertIn("Shorts 제작 요청", self.html)
        self.assertIn("최종 승인", self.html)

    def test_youtube_oauth_return_is_forwarded_to_studio_instead_of_lost_at_signup_gateway(self):
        self.assertIn("const callbackQuery = new URLSearchParams(window.location.search)", self.html)
        self.assertIn('destinationQuery.set("youtube", youtubeStatus)', self.html)
        self.assertIn('destinationQuery.set("view", nextView)', self.html)
        self.assertIn('window.location.replace(query ? "/?" + query : "/")', self.html)
        workspace = WORKSPACE.read_text(encoding="utf-8")
        self.assertIn("const requestedView=returnParams.get('view')", workspace)
        self.assertIn("const allowedViews=new Set(['dashboard','discovery','planning','studio','review','publishing','analytics','operations','settings'])", workspace)
        self.assertIn("if(requestedView&&validViews.has(requestedView))go(requestedView)", workspace)
        self.assertIn("if(youtubeReturn==='connected')", workspace)
        self.assertIn("go('studio')", workspace)
        self.assertIn("window.history.replaceState({},'','/')", workspace)

    def test_oauth_return_status_survives_missing_workspace_session(self):
        workspace = WORKSPACE.read_text(encoding="utf-8")
        self.assertIn("const returnParams=new URLSearchParams(window.location.search)", workspace)
        self.assertIn("redirectParams.set('youtube',youtubeReturn)", workspace)
        self.assertIn("redirectParams.set('tiktok',tiktokReturn)", workspace)
        self.assertIn("location.replace(query?'/signup?'+query:'/signup')", workspace)
        self.assertIn('if (youtubeStatus === "connected")', self.html)
        self.assertIn("NEXUS 로그인 세션이 복원되지 않았습니다.", self.html)
        self.assertIn("showMessage(", self.html)

    def test_workspace_settings_exposes_four_visual_themes_independent_from_navigation_layouts(self):
        workspace = WORKSPACE.read_text(encoding="utf-8")
        self.assertIn('id="view-settings"', workspace)
        self.assertIn('id="header-theme"', workspace)
        for theme in ("spotify", "pinterest", "runwayml", "apple"):
            self.assertIn('<option value="' + theme + '">', workspace)
            self.assertIn(':root[data-theme="' + theme + '"]', workspace)
        self.assertIn("document.documentElement.dataset.theme=settings.theme", workspace)
        self.assertIn("theme:'spotify',accent:'#4d8dff'", workspace)
        self.assertIn("Don't change the selected visual theme when navigation placement changes", (ROOT / "DESIGN.md").read_text(encoding="utf-8"))
        for layout in ("intelligence", "creator", "global", "operations"):
            self.assertIn('data-layout-choice="' + layout + '"', workspace)
        self.assertNotIn('class="setting dashboard-presentation-setting"', workspace)


if __name__ == "__main__":
    unittest.main()
