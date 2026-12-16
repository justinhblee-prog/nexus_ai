"""Static contract tests for the authenticated private Studio media bin UI."""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class StudioMediaBinUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        cls.i18n = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        cls.api = (ROOT / "api_server.py").read_text(encoding="utf-8")

    def test_media_bin_panel_exposes_search_refresh_and_live_asset_list(self):
        for marker in (
            'class="section studio-media-bin"',
            'id="studio-media-bin-refresh"',
            'id="studio-media-bin-search"',
            'id="studio-media-bin-items"',
            'aria-live="polite"',
        ):
            self.assertIn(marker, self.workspace)

    def test_refresh_is_scoped_to_active_workspace_and_job(self):
        self.assertIn("async function refreshStudioMediaBin()", self.workspace)
        self.assertIn("activeStudioProjectJobId", self.workspace)
        self.assertIn("active.workspace_id", self.workspace)
        self.assertIn("'/api/hosted/workspaces/'+encodeURIComponent(workspaceId)+'/jobs/'+encodeURIComponent(jobId)+'/studio-assets'", self.workspace)
        self.assertIn("requestId!==studioMediaBinRequestId", self.workspace)

    def test_preview_uses_short_lived_signed_asset_url(self):
        self.assertIn("async function previewStudioBinAsset(assetId)", self.workspace)
        self.assertIn("+'/studio-assets/'+encodeURIComponent(assetId)+'/signed-url'", self.workspace)
        self.assertIn("signed.url", self.workspace)
        self.assertIn("data-bin-preview", self.workspace)

    def test_asset_insert_and_delete_are_editor_gated(self):
        self.assertIn("data-bin-insert", self.workspace)
        self.assertIn("data-bin-delete", self.workspace)
        self.assertIn("if(!activeStudioProjectEditable||!project||!jobId||!workspaceId)return", self.workspace)
        self.assertIn("method:'DELETE'", self.workspace)
        self.assertIn("activeStudioProjectEditable?'':'disabled'", self.workspace)

    def test_server_routes_keep_asset_operations_workspace_job_scoped(self):
        self.assertIn('def hosted_studio_asset_list(', self.api)
        self.assertIn('def hosted_studio_asset_signed_url(', self.api)
        self.assertIn('def hosted_studio_asset_delete(', self.api)
        self.assertIn('_require_workspace_member(client, workspace_id, request.state.hosted_user["user_id"])', self.api)
        self.assertIn('"storage_key": f"like.{workspace_id}/{job_id}/%"', self.api)

    def test_project_load_and_upload_refresh_the_media_bin(self):
        self.assertIn("void refreshStudioMediaBin()", self.workspace)
        self.assertIn("await refreshStudioMediaBin()", self.workspace)
        self.assertIn("studio-media-upload').onclick", self.workspace)

    def test_media_bin_copy_has_localized_dictionary_entries(self):
        for key in (
            "미디어 보관함",
            "미디어 유형 또는 ID 검색",
            "비공개 미디어 목록을 불러오는 중…",
            "검색 결과가 없습니다.",
            "보관함이 비어 있습니다. 미디어를 업로드해 보세요.",
            "미리보기 실패: ",
            "타임라인 삽입",
            "삭제할 수 없습니다: 타임라인에서 사용 중이거나 권한이 없습니다. ",
        ):
            self.assertIn('"' + key + '"', self.i18n)


if __name__ == "__main__":
    unittest.main()
