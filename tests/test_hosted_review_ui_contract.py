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

    def test_rejection_requires_policy_authorized_reviewer_and_explicit_confirmation(self):
        self.assertIn("approvalCanReview=['owner','admin'].includes(active.member_role)||!!result.can_review_delegated", self.ui)
        self.assertIn("if(!approvalCanReview)", self.ui)
        self.assertIn("if(!armConfirm(b,'정말 반려? 한 번 더 클릭'))return;", self.ui)
        self.assertIn("if(!armConfirm(rejectButton,'정말 반려? 한 번 더 클릭'))return;", self.ui)


    def test_rejection_api_uses_atomic_authenticated_review_rpc(self):
        route = self.api.split('def hosted_reject_job', 1)[1].split(
            '@app.get("/api/hosted/workspaces/{workspace_id}/schedules")', 1
        )[0]
        self.assertIn('client.rpc("review_hosted_shorts_job"', route)
        self.assertIn('"p_decision": "reject"', route)
        self.assertIn('"not_reviewable"', route)
        self.assertNotIn('client.update("shorts_jobs"', route)
        self.assertNotIn("SupabaseAdminRestClient", route)

    def test_failed_platform_variant_exposes_authorized_retry_action(self):
        self.assertIn("data-retry-variant", self.ui)
        self.assertIn("item.status==='failed'", self.ui)
        self.assertIn("['owner','admin','editor'].includes(active.member_role)", self.ui)
        self.assertIn("/variants/'+encodeURIComponent(button.dataset.retryVariantId)+'/retry", self.ui)
        self.assertIn('@app.post("/api/hosted/workspaces/{workspace_id}/jobs/{job_id}/variants/{variant_id}/retry")', self.api)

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
