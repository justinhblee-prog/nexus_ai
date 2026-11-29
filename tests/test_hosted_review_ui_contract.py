from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class HostedReviewUiContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ui = (ROOT / "workspace.html").read_text(encoding="utf-8")
        cls.api = (ROOT / "api_server.py").read_text(encoding="utf-8")

    def test_review_cards_expose_reject_action_and_hosted_route(self):
        self.assertIn('data-reject=', self.ui)
        self.assertIn("data-reject", self.ui)
        self.assertIn("/api/hosted/jobs/", self.ui)
        self.assertIn("+'/reject'", self.ui)
        self.assertIn('@app.post("/api/hosted/jobs/{job_id}/reject")', self.api)

    def test_rejection_requires_owner_admin_and_explicit_confirmation(self):
        self.assertIn("반려 처리는 워크스페이스 소유자 또는 관리자만 할 수 있습니다.", self.ui)
        self.assertIn("confirm('이 콘텐츠를 반려하시겠습니까?", self.ui)
        self.assertIn("if(!['owner','admin'].includes(active.member_role))", self.ui)

    def test_rejection_api_uses_workspace_membership_and_conditional_state_transition(self):
        route = self.api.split('def hosted_reject_job', 1)[1].split(
            "# Local filesystem output is used only by the desktop/loopback studio.", 1
        )[0]
        self.assertIn('"workspace_members"', route)
        self.assertIn('{"owner", "admin"}', route)
        self.assertIn('"stage": "eq.review_pending"', route)
        self.assertIn('"approval_status": "eq.pending"', route)
        self.assertIn('"approval_status": "rejected"', route)
        self.assertIn("Job state changed before rejection", route)

    def test_review_action_reports_success_only_after_server_confirmation(self):
        handler = self.ui.split("document.querySelectorAll('[data-reject]')", 1)[1].split(
            "document.querySelectorAll('[data-preview]')", 1
        )[0]
        self.assertIn("await api(", handler)
        self.assertIn("say(result.variant_status_sync", handler)
        self.assertIn("파생본 상태 동기화", handler)
        self.assertIn("catch(e){say(e.message,true);b.disabled=false}", handler)


if __name__ == "__main__":
    unittest.main()
