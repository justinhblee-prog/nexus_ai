from pathlib import Path
import unittest


MIGRATION = (
    Path(__file__).resolve().parents[1]
    / "supabase"
    / "migrations"
    / "20261210061127_nexus_production_batch_approved_trend_gate.sql"
)


class ProductionBatchApprovalMigrationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8")

    def test_replaces_the_authenticated_batch_rpc_with_a_hardened_definer(self):
        self.assertIn(
            "CREATE OR REPLACE FUNCTION public.create_hosted_shorts_job_batch(",
            self.sql,
        )
        self.assertIn("SECURITY DEFINER", self.sql)
        self.assertIn("SET search_path TO ''", self.sql)
        self.assertIn("auth.uid() IS NULL", self.sql)
        self.assertIn("private.has_workspace_role", self.sql)

    def test_requires_a_bounded_unique_uuid_approval_list(self):
        self.assertIn("p_plan -> 'trend_approval_ids'", self.sql)
        self.assertIn("jsonb_array_length(p_plan -> 'trend_approval_ids') NOT BETWEEN 1 AND 60", self.sql)
        self.assertIn("trend approval IDs must be unique", self.sql)
        self.assertIn("selected.value::uuid", self.sql)

    def test_approval_rows_must_be_approved_and_belong_to_the_workspace(self):
        self.assertIn("approval.workspace_id = p_workspace_id", self.sql)
        self.assertIn("approval.approval_id = ANY(v_trend_approval_ids)", self.sql)
        self.assertIn("approval.status = 'approved'", self.sql)
        self.assertIn("every production batch trend must be approved in this workspace", self.sql)

    def test_approval_rows_are_locked_and_canonical_provenance_is_persisted(self):
        self.assertIn("FOR SHARE", self.sql)
        self.assertIn("GET DIAGNOSTICS v_approved_count = ROW_COUNT", self.sql)
        self.assertIn("p_plan := p_plan || jsonb_build_object('trend_sources', v_trend_sources)", self.sql)
        self.assertIn("'source_name', COALESCE(approval.source_name, '')", self.sql)
        self.assertIn("v_fingerprint := pg_catalog.md5(p_jobs::text || '|' || p_plan::text)", self.sql)

    def test_editor_jobs_use_atomic_final_approval_wrapper_and_no_public_low_level_rpc(self):
        self.assertIn("CREATE OR REPLACE FUNCTION public.create_hosted_shorts_job_with_studio_settings(", self.sql)
        self.assertIn("public.create_hosted_shorts_job_with_studio_settings(", self.sql)
        self.assertIn("trend_context", self.sql)
        self.assertIn("production_approval_mode", self.sql)
        self.assertIn("REVOKE EXECUTE ON FUNCTION public.create_hosted_shorts_job(text,text,uuid,text,text,text,text[],jsonb)", self.sql)
        self.assertIn("'production_approval_status', CASE", self.sql)
        self.assertIn("'trend_approval_id')::uuid", self.sql)


if __name__ == "__main__":
    unittest.main()
