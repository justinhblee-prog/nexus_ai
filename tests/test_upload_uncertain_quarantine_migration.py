import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "supabase" / "migrations" / "20261128141816_nexus_upload_uncertain_outcome_quarantine.sql"
ADMIN = ROOT / "supabase_admin.py"


class UploadUncertainOutcomeQuarantineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8").lower()
        cls.admin = ADMIN.read_text(encoding="utf-8")

    def test_only_expired_uploads_without_persisted_video_id_are_quarantined(self):
        self.assertIn("j.stage = 'uploading'", self.sql)
        self.assertIn("l.lease_until <= now()", self.sql)
        self.assertIn("l.provider_video_id is null", self.sql)

    def test_quarantine_marks_job_failed_and_records_audit_event(self):
        self.assertIn("set stage = 'failed'", self.sql)
        self.assertIn("'upload.quarantined'", self.sql)
        self.assertIn("'automatic_retry', false", self.sql)
        self.assertIn("upload_outcome_unknown_manual_reconciliation_required", self.sql)

    def test_quarantine_rpc_is_service_role_only(self):
        self.assertIn("auth.jwt()->>'role'", self.sql)
        self.assertIn("service_role required", self.sql)
        self.assertIn("from public, anon, authenticated", self.sql)
        self.assertIn("to service_role", self.sql)

    def test_upload_worker_quarantines_expired_uncertain_leases_before_claim(self):
        self.assertIn('"quarantine_expired_shorts_uploads"', self.admin)
        method = self.admin.split("def claim_next_approved_shorts_job", 1)[1].split(
            "def heartbeat_shorts_upload_job", 1
        )[0]
        self.assertLess(
            method.index('self.rpc("quarantine_expired_shorts_uploads"'),
            method.index('self.rpc("claim_next_approved_shorts_job"'),
        )


if __name__ == "__main__":
    unittest.main()
