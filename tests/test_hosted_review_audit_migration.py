import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "supabase" / "migrations" / "20261128130000_nexus_hosted_review_rejection_audit.sql"


class HostedReviewAuditMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8").lower()

    def test_review_transition_audit_runs_after_approval_status_update(self):
        self.assertIn("after update of approval_status on public.shorts_jobs", self.sql)
        self.assertIn("old.approval_status is distinct from new.approval_status", self.sql)
        self.assertIn("shorts_jobs_review_event_audit", self.sql)

    def test_approval_and_rejection_are_logged_with_actor_and_state(self):
        self.assertIn("'review.approved'", self.sql)
        self.assertIn("'review.rejected'", self.sql)
        self.assertIn("(select auth.uid())", self.sql)
        self.assertIn("'from', old.approval_status", self.sql)
        self.assertIn("'to', new.approval_status", self.sql)
        self.assertIn("'stage', new.stage", self.sql)

    def test_audit_function_is_not_security_definer_or_client_executable(self):
        self.assertIn("language plpgsql", self.sql)
        self.assertNotIn("security definer", self.sql)
        self.assertIn("revoke all on function private.log_shorts_job_review_event()", self.sql)
        self.assertIn("from public, anon, authenticated", self.sql)


if __name__ == "__main__":
    unittest.main()
