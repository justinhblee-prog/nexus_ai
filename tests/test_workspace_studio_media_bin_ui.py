"""Static contract tests for the private Studio media bin UI."""

from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class StudioMediaBinUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = (ROOT / "workspace.html").read_text(encoding="utf-8")

    def test_media_bin_exposes_upload_search_refresh_and_asset_list(self):
        for marker in (
            'id="studio-media-file"',
            'id="studio-media-upload"',
            'id="studio-media-bin-refresh"',
            'id="studio-media-bin-search"',
            'id="studio-media-bin-items"',
            'aria-label="미디어 보관함"',
        ):
            self.assertIn(marker, self.workspace)

    def test_media_bin_uses_authenticated_workspace_job_api(self):
        self.assertIn("async function loadStudioMediaBin()", self.workspace)
        self.assertIn("'/api/hosted/workspaces/'+encodeURIComponent(active.workspace_id)+'/jobs/'+encodeURIComponent(activeStudioProjectJobId)+'/studio-assets'", self.workspace)
        self.assertIn("studioMediaAssets=Array.isArray(result.assets)?result.assets:[]", self.workspace)

    def test_media_bin_upload_uses_multipart_server_endpoint(self):
        self.assertIn("const form=new FormData();form.append('file',file)", self.workspace)
        self.assertIn("method:'POST',body:form", self.workspace)
        self.assertIn("file.size>50*1024*1024", self.workspace)
        self.assertIn("$('studio-media-upload').disabled=!activeStudioProjectEditable", self.workspace)

    def test_media_bin_preview_uses_short_lived_signed_asset_url(self):
        self.assertIn("async function previewStudioAsset(assetId)", self.workspace)
        self.assertIn("+'/studio-assets/'+encodeURIComponent(assetId)+'/signed-url'", self.workspace)
        self.assertIn("data-bin-preview", self.workspace)

    def test_media_bin_delete_is_editor_gated_and_server_authoritative(self):
        self.assertIn("async function deleteStudioAsset(assetId)", self.workspace)
        self.assertIn("if(!activeStudioProjectEditable||!assetId)return", self.workspace)
        self.assertIn("method:'DELETE'", self.workspace)
        self.assertIn("data-bin-delete", self.workspace)

    def test_project_load_refreshes_media_bin_and_search_is_local(self):
        self.assertIn("await loadStudioMediaBin()", self.workspace)
        self.assertIn("$('studio-media-bin-search').oninput=renderStudioMediaBin", self.workspace)
        self.assertIn("studioMediaAssets.filter", self.workspace)


    def test_media_bin_copy_is_translated_for_english_and_japanese(self):
        i18n = (ROOT / "frontend" / "i18n.js").read_text(encoding="utf-8")
        for marker in (
            '"미디어 보관함"',
            '"미디어 보관함 검색"',
            '"비공개 미디어 목록을 불러오는 중…"',
            '"검색 결과가 없습니다."',
            '"업로드된 미디어가 없습니다."',
            'dictionaries.en[source]=values[0]',
            'dictionaries.ja[source]=values[1]',
            'translate:(value)=>dictionaries[activeLocale]?.[String(value)]||value',
        ):
            self.assertIn(marker, i18n)

    def test_media_bin_size_format_follows_selected_locale(self):
        self.assertIn("window.NEXUS_I18N?.getLocale?.()", self.workspace)
        self.assertIn("{ko:'ko-KR',en:'en-US',ja:'ja-JP'}", self.workspace)


if __name__ == "__main__":
    unittest.main()
