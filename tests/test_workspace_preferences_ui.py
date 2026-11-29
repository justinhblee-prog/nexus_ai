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
        self.assertIn("window.scrollTo({top:0,behavior:'smooth'})", self.html)
        self.assertIn("function go(name)", self.html)

    def test_four_layouts_have_distinct_shell_structure_and_color_palettes(self):
        self.assertIn(':root[data-layout="intelligence"]{color-scheme:dark;--bg:#070d1a', self.html)
        self.assertIn(':root[data-layout="creator"]{color-scheme:light;--bg:#f4efe7', self.html)
        self.assertIn(':root[data-layout="global"]{color-scheme:dark;--bg:#061b20', self.html)
        self.assertIn(':root[data-layout="operations"]{color-scheme:dark;--bg:#101214', self.html)
        self.assertIn(':root[data-layout="creator"] .app{grid-template-columns:minmax(0,1fr)}', self.html)
        self.assertIn(':root[data-layout="global"] .app{grid-template-columns:88px minmax(0,1fr)}', self.html)
        self.assertIn(':root[data-layout="operations"] .top{position:sticky', self.html)
        self.assertIn(':root[data-layout="intelligence"] #dashboard-main{grid-template-columns:minmax(0,1.6fr)', self.html)
        self.assertIn('A/B/C/D별 독립 팔레트', self.html)

    def test_preferences_load_and_save_through_authenticated_workspace_api(self):
        self.assertIn("async function loadWorkspaceSettings()", self.html)
        self.assertIn("async function persistWorkspaceSettings()", self.html)
        self.assertIn("/preferences", self.html)
        self.assertIn("method:'PUT'", self.html)
        self.assertIn("workspaceSettingsCacheKey", self.html)
        self.assertIn("verify.user.user_id+':'+active.workspace_id", self.html)
        self.assertIn("다른 기기에서도 복원됩니다.", self.html)
        self.assertIn("서버 저장은 실패했습니다:", self.html)

    def test_switching_workspace_reloads_its_own_preferences(self):
        self.assertIn("active=workspaces.find(w=>w.workspace_id===e.target.value)||active;await loadWorkspaceSettings();await load()", self.html)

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


if __name__ == "__main__":
    unittest.main()
