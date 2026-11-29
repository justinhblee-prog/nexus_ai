import pathlib
import unittest


class WorkspaceProductionBatchUiTests(unittest.TestCase):
    def test_dashboard_exposes_local_ollama_auto_batch_action(self):
        html = pathlib.Path("workspace.html").read_text(encoding="utf-8")
        self.assertIn('id="production-auto-submit"', html)
        self.assertIn("로컬 AI 자동 배치 생성", html)
        self.assertIn("production-batches/auto", html)
        self.assertIn("http://127.0.0.1:8503", html)
        self.assertIn("http://localhost:8503", html)
        self.assertIn("Authorization:'Bearer '+session.access_token", html)
        self.assertIn("Local Ollama", html)
        self.assertIn("게시 전 최종 승인은 유지됩니다", html)


if __name__ == "__main__":
    unittest.main()
