"""Contract tests for the manual SNS/blog registration UI in workspace.html."""
from __future__ import annotations

import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
WORKSPACE = (ROOT / "workspace.html").read_text(encoding="utf-8")
I18N = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
SMOKE = (ROOT / "integration_tests" / "nexus_manual_social_channels_smoke.mjs").read_text(encoding="utf-8")
WORKFLOW = (ROOT / ".github" / "workflows" / "nexus-ui-checks.yml").read_text(encoding="utf-8")


class ManualSocialChannelsUiContractTests(unittest.TestCase):
    def test_settings_has_manual_registration_form_with_all_required_fields(self):
        for marker in (
            'id="manual-channel-panel"',
            'id="manual-channel-form"',
            'id="manual-channel-platform"',
            'id="manual-channel-name"',
            'id="manual-channel-handle"',
            'id="manual-channel-url"',
            'id="manual-channel-submit"',
            'id="manual-channel-notice"',
            'id="manual-channel-status-hint"',
            "수동 계정 · 블로그 등록",
        ):
            self.assertIn(marker, WORKSPACE)

    def test_manual_platform_catalog_exposes_five_platforms_with_honest_statuses(self):
        for platform in (
            "youtube", "tiktok", "instagram", "naver_blog", "tistory",
            "facebook", "linkedin", "threads", "x", "custom",
        ):
            self.assertIn("id:'" + platform + "'", WORKSPACE)
        for label in (
            "YouTube", "TikTok", "Instagram", "네이버 블로그", "티스토리",
            "Facebook", "LinkedIn", "Threads", "X", "기타 (직접 입력)",
        ):
            self.assertIn("label:'" + label + "'", WORKSPACE)
        self.assertIn("수동 등록 · 워처/직접 발행", WORKSPACE)
        self.assertIn("수동 등록 · 직접 발행", WORKSPACE)
        self.assertIn("수동 등록 · 자동 업로드는 OAuth 연결 필요", WORKSPACE)
        self.assertIn("auto_publish_supported:false", WORKSPACE)

    def test_manual_registration_calls_host_api_and_renders_badge_and_delete(self):
        self.assertIn("'/social/manual-channels'", WORKSPACE)
        self.assertIn("connection_mode==='manual'", WORKSPACE)
        self.assertIn("item.manual_registered===true", WORKSPACE)
        self.assertIn("manualBadge('수동 등록')", WORKSPACE)
        self.assertIn("manualBadge('OAuth 연결','oauth-badge')", WORKSPACE)
        self.assertIn("dataset.manualDelete", WORKSPACE)
        self.assertIn("{method:'DELETE'}", WORKSPACE)
        self.assertIn("dataset.manualDelete=item.connection_id", WORKSPACE)
        self.assertIn("수동 등록 삭제", WORKSPACE)

    def test_blogs_link_to_publishing_watcher_direct_flow(self):
        self.assertIn("gotoPublishReport", WORKSPACE)
        self.assertIn("발행 등록 현황 보기", WORKSPACE)
        self.assertIn("['naver_blog','tistory'].includes(channel.platform)", WORKSPACE)
        self.assertIn("publish-report-panel", WORKSPACE)

    def test_manual_channels_are_excluded_from_job_creation_selectors(self):
        self.assertIn("const jobChannels=channels.filter(c=>c.connection_mode!=='manual'&&c.selectable_for_jobs!==false)", WORKSPACE)
        self.assertIn("$('channel').innerHTML=jobChannels.map(", WORKSPACE)
        self.assertIn("jobChannels.filter(ch=>ch.is_active).forEach", WORKSPACE)
        self.assertIn("channel.platform==='youtube'&&channel.is_active&&channel.connection_mode!=='manual'", WORKSPACE)

    def test_manual_editing_is_owner_admin_only_in_ui(self):
        self.assertIn("수동 채널 등록은 워크스페이스 소유자 또는 관리자만 할 수 있습니다.", WORKSPACE)
        self.assertIn("control.disabled=!canManage", WORKSPACE)
        self.assertIn("소유자·관리자만 등록 가능", WORKSPACE)
        self.assertIn("수동 채널 삭제는 워크스페이스 소유자 또는 관리자만 할 수 있습니다.", WORKSPACE)

    def test_client_side_validation_blocks_unsafe_url_and_handle_before_request(self):
        self.assertIn("function manualSafeUrl(url)", WORKSPACE)
        self.assertIn("parsed.protocol==='https:'||parsed.protocol==='http:'", WORKSPACE)
        self.assertIn("!/^[A-Za-z0-9._-]{1,80}$/.test(handle)", WORKSPACE)
        self.assertIn("http(s)://로 시작하는 올바른 주소를 입력하세요.", WORKSPACE)

    def test_successful_registration_refreshes_workspace_channels_for_publishing_view(self):
        self.assertIn("async function refreshWorkspaceChannels()", WORKSPACE)
        self.assertIn("Promise.all([loadSocialAccounts(true),refreshWorkspaceChannels()])", WORKSPACE)
        self.assertIn("data.channels=result.items||[];", WORKSPACE)

    def test_custom_platform_needs_a_typed_name_before_submit(self):
        self.assertIn('id="manual-channel-platform-custom"', WORKSPACE)
        self.assertIn("const MANUAL_CUSTOM_PLATFORM_ID='custom'", WORKSPACE)
        self.assertIn("customInput.hidden=!custom", WORKSPACE)
        self.assertIn("if(platform===MANUAL_CUSTOM_PLATFORM_ID&&!platform_label)", WORKSPACE)
        self.assertIn("payload.platform_label=platform_label", WORKSPACE)
        self.assertIn("기타 플랫폼 이름을 입력하세요", WORKSPACE.replace("\\", ""))
        self.assertIn("'수동 등록 · 직접 관리'", WORKSPACE)

    def test_manual_registration_can_be_edited_in_place(self):
        self.assertIn('id="manual-channel-cancel"', WORKSPACE)
        self.assertIn("dataset.manualEdit=item.connection_id", WORKSPACE)
        self.assertIn("manualChannelEditingId", WORKSPACE)
        self.assertIn("method:editingId?'PATCH':'POST'", WORKSPACE)
        self.assertIn("function beginManualChannelEdit(item)", WORKSPACE)
        self.assertIn("function resetManualChannelForm()", WORKSPACE)
        self.assertIn("수동 등록 수정", WORKSPACE)
        self.assertIn("'수정 저장'", WORKSPACE)

    def test_setup_required_oauth_buttons_explain_themselves_in_korean(self):
        self.assertIn('id="oauth-setup-hint"', WORKSPACE)
        self.assertIn("oauthSetupMessage", WORKSPACE)
        self.assertIn("운영자 OAuth 키 설정 전에는", WORKSPACE)
        self.assertIn("아래 수동 등록에서 채널을 관리하세요.", WORKSPACE)
        self.assertIn("const needsSetup=!!p&&p.status==='setup_required'", WORKSPACE)
        self.assertIn("button.disabled=needsSetup", WORKSPACE)

    def test_i18n_dictionary_has_en_and_ja_copy_for_new_labels(self):
        for key in (
            "수동 계정 · 블로그 등록", "수동 등록", "수동 등록 · 직접 발행",
            "수동 등록 · 워처/직접 발행", "수동 등록 삭제", "발행 등록 현황 보기",
            "기타 (직접 입력)", "수동 등록 · 직접 관리", "수동 등록 수정",
            "수정 저장", "수정 취소", "수정 중",
        ):
            self.assertIn(f'dictionaries.en["{key}"]', I18N)
            self.assertIn(f'dictionaries.ja["{key}"]', I18N)

    def test_ci_workflow_runs_the_manual_channel_playwright_smoke(self):
        self.assertIn("node integration_tests/nexus_manual_social_channels_smoke.mjs", WORKFLOW)
        for marker in ("POST", "DELETE", "수동 등록", "워처/직접 발행", "viewerReadOnly"):
            self.assertIn(marker, SMOKE)


if __name__ == "__main__":
    unittest.main()
