import pathlib
import unittest


class StudioProjectMigrationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = pathlib.Path(
            "supabase/migrations/20261204142028_nexus_versioned_studio_projects.sql"
        ).read_text(encoding="utf-8")
        cls.job_scope_sql = pathlib.Path(
            "supabase/migrations/20261210100000_nexus_studio_asset_job_isolation.sql"
        ).read_text(encoding="utf-8")

    def test_project_tables_are_workspace_scoped_and_not_browser_granted(self):
        self.assertIn("ENABLE ROW LEVEL SECURITY", self.sql)
        self.assertIn("FROM PUBLIC, anon, authenticated", self.sql)
        self.assertIn("GRANT SELECT, INSERT", self.sql)
        self.assertIn("ON public.shorts_job_studio_project_revisions TO service_role", self.sql)
        self.assertNotIn("GRANT SELECT, INSERT, UPDATE, DELETE ON public.shorts_job_studio_project_revisions", self.sql)

    def test_save_rpc_enforces_revision_identity_and_job_edit_lock(self):
        for marker in (
            "p_expected_revision",
            "Studio project revision conflict",
            "Studio project identity cannot change",
            "IF v_stage <> 'queued' THEN",
            "shorts_job_studio_project_revisions",
            "Studio project exceeds timeline complexity limits",
            "v_width > 7680",
            "v_duration > 600000",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.sql)

    def test_sql_rpc_validates_audio_and_render_language(self):
        self.assertIn("Studio project render language is invalid", self.sql)
        self.assertIn("Studio audio track language is invalid", self.sql)
        self.assertIn("NOT IN ('ko','en','ja')", self.sql)

    def test_media_assets_must_be_active_and_owned_by_same_workspace(self):
        self.assertIn("v_asset::uuid", self.sql)
        self.assertIn("asset_id = v_asset::uuid", self.sql)
        self.assertIn("workspace_id = p_workspace_id", self.sql)
        self.assertIn("deleted_at IS NULL", self.sql)

    def test_media_assets_must_also_belong_to_the_same_job(self):
        self.assertIn("enforce_studio_project_asset_job_scope", self.job_scope_sql)
        self.assertIn("shorts_job_studio_projects", self.job_scope_sql)
        self.assertIn("NEW.workspace_id", self.job_scope_sql)
        self.assertIn("NEW.job_id", self.job_scope_sql)
        self.assertIn("left(COALESCE(a.storage_key, ''), length(v_prefix)) = v_prefix", self.job_scope_sql)
        self.assertIn("BEFORE INSERT OR UPDATE OF document, workspace_id, job_id", self.job_scope_sql)


if __name__ == "__main__":
    unittest.main()
