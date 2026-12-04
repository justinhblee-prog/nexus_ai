from pathlib import Path
import unittest


class AtomicStudioJobMigrationTests(unittest.TestCase):
    def test_create_and_studio_settings_share_one_transaction(self):
        migration = Path("supabase/migrations/20261202031100_nexus_atomic_studio_job_create.sql").read_text()
        self.assertIn("public.create_hosted_shorts_job(", migration)
        self.assertIn("public.save_hosted_shorts_job_studio_settings(", migration)
        self.assertIn("FOR UPDATE SKIP LOCKED", migration)
        self.assertIn("v_existing_settings IS DISTINCT FROM p_studio_settings", migration)
        self.assertIn("REVOKE ALL ON FUNCTION public.create_hosted_shorts_job_with_studio_settings", migration)
        self.assertIn("TO authenticated", migration)

    def test_api_uses_single_atomic_rpc_when_studio_settings_are_supplied(self):
        api = Path("api_server.py").read_text()
        start = api.index("def hosted_create_job(")
        end = api.index('@app.post("/api/hosted/workspaces/{workspace_id}/voice-preview")', start)
        handler = api[start:end]
        self.assertIn('"create_hosted_shorts_job_with_studio_settings"', handler)
        self.assertNotIn('"save_hosted_shorts_job_studio_settings"', handler)


if __name__ == "__main__":
    unittest.main()
