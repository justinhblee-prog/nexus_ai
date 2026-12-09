from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
COLLECTOR = ROOT / ".github" / "workflows" / "nexus-public-trend-collector.yml"
POLICY = ROOT / "docs" / "NEXUS_TREND_SOURCE_COMPLIANCE.md"


class PublicTrendCollectorGovernanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = COLLECTOR.read_text(encoding="utf-8")
        cls.policy = POLICY.read_text(encoding="utf-8")

    def test_scheduled_supabase_writes_require_separate_explicit_approval(self):
        self.assertIn("NEXUS_TREND_COLLECTOR_SCHEDULED_WRITE_APPROVED", self.workflow)
        self.assertIn('GITHUB_EVENT_NAME" == "schedule"', self.workflow)
        self.assertIn('NEXUS_TREND_COLLECTOR_SCHEDULED_WRITE_APPROVED,,}" != "true"', self.workflow)
        self.assertIn("Scheduled Supabase writes are disabled", self.workflow)

    def test_manual_writes_require_one_run_confirmation(self):
        self.assertIn("confirm_live_write:", self.workflow)
        self.assertIn('GITHUB_EVENT_NAME" == "workflow_dispatch"', self.workflow)
        self.assertIn('CONFIRM_LIVE_WRITE,,}" != "true"', self.workflow)

    def test_push_runs_are_explicitly_dry_run_only(self):
        self.assertIn("Dry-run public feed scan without Supabase writes", self.workflow)
        self.assertIn('if: github.event_name == \'push\'', self.workflow)
        self.assertIn("dry_run_no_supabase_writes", self.workflow)
        self.assertIn("live Supabase writes are allowed only for scheduled runs or explicitly confirmed manual runs", self.workflow)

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
