import pathlib
import unittest


class StudioAssetCleanupRetryMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = pathlib.Path(
            "supabase/migrations/20261211120000_nexus_studio_asset_storage_cleanup_retry.sql"
        ).read_text(encoding="utf-8")

    def test_asset_detachment_and_cleanup_journal_are_one_transaction(self):
        self.assertIn("private.studio_asset_storage_cleanup", self.sql)
        self.assertIn("CONSTRAINT studio_asset_storage_cleanup_identity UNIQUE", self.sql)
        self.assertIn("INSERT INTO private.studio_asset_storage_cleanup", self.sql)
        self.assertIn("'cleanup_status', 'pending'", self.sql)

    def test_repeated_delete_returns_existing_cleanup_record(self):
        self.assertIn("WHERE workspace_id = p_workspace_id AND job_id = p_job_id AND asset_id = p_asset_id", self.sql)
        self.assertIn("'cleanup_id', v_cleanup_id", self.sql)
        self.assertIn("'cleanup_status', v_cleanup_status", self.sql)

    def test_cleanup_journal_is_private_and_completion_is_role_checked(self):
        self.assertIn("ENABLE ROW LEVEL SECURITY", self.sql)
        self.assertIn("REVOKE ALL ON private.studio_asset_storage_cleanup FROM PUBLIC, anon, authenticated", self.sql)
        self.assertIn("auth.role() <> 'service_role'", self.sql)
        self.assertIn("TO service_role", self.sql)
        self.assertIn("GRANT EXECUTE ON FUNCTION public.finish_hosted_studio_asset_cleanup(uuid, boolean, text) TO service_role", self.sql)
        self.assertIn("REVOKE ALL ON FUNCTION public.finish_hosted_studio_asset_cleanup(uuid, boolean, text) FROM PUBLIC, anon, authenticated", self.sql)
        self.assertIn("finish_hosted_studio_asset_cleanup(uuid, boolean, text)", self.sql)
