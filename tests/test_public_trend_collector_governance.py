from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "nexus-public-trend-collector.yml"
POLICY = ROOT / "docs" / "NEXUS_TREND_SOURCE_COMPLIANCE.md"


class PublicTrendCollectorGovernanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")
        cls.policy = POLICY.read_text(encoding="utf-8")

    def test_scheduled_writes_require_a_second_explicit_approval(self):
        self.assertIn("NEXUS_TREND_COLLECTOR_ENABLED", self.workflow)
        self.assertIn("NEXUS_TREND_COLLECTOR_SCHEDULED_WRITE_APPROVED", self.workflow)
        self.assertIn('GITHUB_EVENT_NAME" == "schedule"', self.workflow)
        self.assertIn('NEXUS_TREND_COLLECTOR_SCHEDULED_WRITE_APPROVED,,}" != "true"', self.workflow)
        self.assertIn("Scheduled Supabase writes are disabled", self.workflow)

    def test_manual_writes_require_one_run_confirmation(self):
        self.assertIn("confirm_live_write:", self.workflow)
        self.assertIn('GITHUB_EVENT_NAME" == "workflow_dispatch"', self.workflow)
        self.assertIn('CONFIRM_LIVE_WRITE,,}" != "true"', self.workflow)

    def test_push_events_only_run_a_public_feed_dry_run(self):
        self.assertIn("Dry-run public feed scan without Supabase writes", self.workflow)
        self.assertIn("dry_run_no_supabase_writes", self.workflow)
        self.assertIn("Push events are validation-only; live Supabase writes are disabled.", self.workflow)

    def test_supabase_secrets_are_scoped_to_guard_and_write_steps(self):
        self.assertEqual(
            self.workflow.count("NEXUS_SUPABASE_SECRET_KEY: ${{ secrets.NEXUS_SUPABASE_SECRET_KEY }}"),
            2,
        )
        self.assertEqual(
            self.workflow.count("NEXUS_SUPABASE_URL: ${{ secrets.NEXUS_SUPABASE_URL }}"),
            2,
        )

    def test_provider_policy_preserves_free_only_and_licensing_boundaries(self):
        for phrase in (
            "free access only",
            "limited set of accepted testers",
            "NEXUS_NAVER_DATALAB_ENABLED=true",
            "non-commercial personal purposes",
            "KRW 1,000 per barcode plus VAT",
            "never compare a normalized ratio",
            "No Naver API HUB credentials are assumed to exist",
        ):
            self.assertIn(phrase, self.policy)


if __name__ == "__main__":
    unittest.main()
