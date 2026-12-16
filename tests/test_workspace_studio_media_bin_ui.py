"""Regression contracts for the current private Studio media-bin UI."""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class StudioMediaBinUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")
        cls.i18n = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")

    def test_media_bin_exposes_upload_search_refresh_and_asset_list(self):
        for marker in (
            'id="studio-media-file"',
            'id="studio-media-upload"',
            'id="studio-media-bin-refresh"',
            'id="studio-media-bin-search"',
            'id="studio-media-bin-items"',
            '<h4>미디어 보관함</h4>',
        ):
            self.assertIn(marker, self.workspace)

    def test_media_bin_uses_authenticated_workspace_job_api(self):
        self.assertIn("async function refreshStudioMediaBin()", self.workspace)
        self.assertIn("'/api/hosted/workspaces/'+encodeURIComponent(workspaceId)+'/jobs/'+encodeURIComponent(jobId)+'/studio-assets'", self.workspace)
        self.assertIn("studioMediaBinRequestId", self.workspace)
        self.assertIn("active.workspace_id!==workspaceId", self.workspace)

    def test_media_bin_upload_uses_private_multipart_endpoint_and_size_limit(self):
        self.assertIn("$('studio-media-upload').onclick=async()=>", self.workspace)
        self.assertIn("const form=new FormData();form.append('file',file)", self.workspace)
        self.assertIn("{method:'POST',body:form}", self.workspace)
        self.assertIn("file.size>50*1024*1024", self.workspace)
        self.assertIn("!activeStudioProjectEditable", self.workspace)

    def test_media_bin_preview_uses_short_lived_signed_asset_url(self):
        self.assertIn("async function previewStudioBinAsset(assetId)", self.workspace)
        self.assertIn("'/studio-assets/'+encodeURIComponent(assetId)+'/signed-url'", self.workspace)
        self.assertIn("data-bin-preview", self.workspace)

    def test_media_bin_delete_is_editor_gated_and_server_authoritative(self):
        self.assertIn("if(e.target.closest('[data-bin-delete]'))", self.workspace)
        self.assertIn("if(!activeStudioProjectEditable||!jobId||!workspaceId)return", self.workspace)
        self.assertIn("{method:'DELETE'}", self.workspace)
        self.assertIn("await refreshStudioMediaBin()", self.workspace)

    def test_project_load_refreshes_media_bin_and_search_is_server_filtered(self):
        self.assertIn("void refreshStudioMediaBin()", self.workspace)
        self.assertIn("$('studio-media-bin-search').oninput=()=>refreshStudioMediaBin()", self.workspace)
        self.assertIn("(search.value||'').trim().toLowerCase()", self.workspace)

    def test_media_bin_file_size_uses_selected_locale(self):
        self.assertIn("const studioMediaSize=bytes=>new Intl.NumberFormat", self.workspace)
        self.assertIn("window.NEXUS_I18N?.getLocale?.()", self.workspace)
        self.assertIn("unit:'megabyte'", self.workspace)
        self.assertIn("studioMediaSize(a.size_bytes)", self.workspace)
        self.assertIn("nexus:localechange", self.workspace)

    def test_media_bin_copy_is_available_in_english_and_japanese(self):
        for marker in (
            'dictionaries.en["미디어 보관함"]',
            'dictionaries.ja["미디어 보관함"]',
            'dictionaries.en["미디어 보관함 검색"]',
            'dictionaries.ja["미디어 보관함 검색"]',
            'dictionaries.en["보관함이 비어 있습니다. 미디어를 업로드해 보세요."]',
            'dictionaries.ja["보관함이 비어 있습니다. 미디어를 업로드해 보세요."]',
            'dictionaries.en["비공개 미디어 목록을 불러오는 중…"]',
            'dictionaries.en["미디어 목록을 불러오지 못했습니다:"]',
            'dictionaries.ja["미디어 목록을 불러오지 못했습니다:"]',
            'dictionaries.ja["비공개 미디어 목록을 불러오는 중…"]',
            'dictionaries.ja["비공개 미디어 미리보기 링크를 생성하고 있습니다…"]',
            'dictionaries.ja["미리보기 실패:"]',
        ):
            self.assertIn(marker, self.i18n)


if __name__ == "__main__":
    unittest.main()
