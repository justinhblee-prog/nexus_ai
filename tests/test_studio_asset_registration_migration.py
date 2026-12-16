import pathlib
import unittest


class StudioAssetRegistrationMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = pathlib.Path(
            "supabase/migrations/20261211130000_nexus_studio_asset_registration_atomic.sql"
        ).read_text(encoding="utf-8")

    def test_registration_locks_job_and_enforces_editable_stage(self):
        self.assertIn("FOR UPDATE", self.sql)
        self.assertIn("v_stage <> 'queued'", self.sql)
        self.assertIn("ERRCODE = '23503'", self.sql)

    def test_registration_serializes_and_enforces_per_job_quotas(self):
        self.assertIn("count(*)", self.sql)
        self.assertIn("v_count >= 32", self.sql)
        self.assertIn("v_total_bytes + p_size_bytes > 262144000", self.sql)

    def test_registration_is_authenticated_and_tenant_scoped(self):
        self.assertIn("private.has_workspace_role", self.sql)
        self.assertIn("auth.uid()", self.sql)
        self.assertIn("GRANT EXECUTE ON FUNCTION public.register_hosted_studio_asset", self.sql)
        self.assertIn("TO authenticated", self.sql)
        self.assertIn("FROM PUBLIC, anon", self.sql)
