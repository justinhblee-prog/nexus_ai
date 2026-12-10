import pathlib
import unittest


class HostedWorkspaceBootstrapUiTests(unittest.TestCase):
    def test_workspace_bootstrap_binds_server_identity_to_supabase_session(self):
        html = pathlib.Path("workspace.html").read_text(encoding="utf-8")
        self.assertIn("verify.user?.user_id!==session.user.id", html)
        self.assertIn("서버가 확인한 사용자와 로그인 계정이 일치하지 않습니다.", html)

    def test_workspace_switch_invalidates_pending_studio_project_response(self):
        html = pathlib.Path("workspace.html").read_text(encoding="utf-8")
        self.assertIn("studioProjectRequestId++", html)
        self.assertIn("const requestId=++studioProjectRequestId,workspaceId=active.workspace_id", html)
        self.assertIn("requestId!==studioProjectRequestId||workspaceId!==active.workspace_id||activeStudioProjectJobId!==id", html)

    def test_cloudflare_workspace_assets_match_source_bootstrap(self):
        html = pathlib.Path("workspace.html").read_text(encoding="utf-8")
        self.assertEqual(html, pathlib.Path("dist/cloudflare/workspace.html").read_text(encoding="utf-8"))
        self.assertEqual(html, pathlib.Path("dist/cloudflare/index.html").read_text(encoding="utf-8"))

    def test_local_auto_batch_uses_canonical_fastapi_port(self):
        html = pathlib.Path("workspace.html").read_text(encoding="utf-8")
        self.assertIn("http://127.0.0.1:28503", html)
        self.assertIn("http://localhost:28503", html)
        self.assertNotIn("http://127.0.0.1:8503", html)
        self.assertNotIn("http://localhost:8503", html)


if __name__ == "__main__":
    unittest.main()
