"""Contract tests for the batch/revision production-start approval migration.

The migration is repository-only (live Supabase is read-only here), so these
tests pin the SQL invariants that make the approval gate unbypassable.
"""
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "supabase/migrations/20261216120000_nexus_batch_revision_production_approval.sql"
SINGLE_JOB_APPROVAL = ROOT / "supabase/migrations/20261203050000_nexus_production_start_approval.sql"


class BatchRevisionProductionApprovalMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8")
        cls.lowered = cls.sql.lower()

    def test_shared_gate_creates_an_approval_request_before_leaving_queued(self):
        self.assertIn("CREATE OR REPLACE FUNCTION private.ensure_production_start_approval(", self.sql)
        self.assertIn("SET stage = 'production_approval_pending'", self.sql)
        self.assertIn("stage = 'queued'", self.sql)
        self.assertIn("INSERT INTO public.workspace_production_approvals(workspace_id, job_id, requested_by)", self.sql)
        # Same lock order as the reviewer: job row first, approval row second.
        self.assertIn("FROM public.shorts_jobs\n  WHERE workspace_id = p_workspace_id AND job_id = p_job_id\n  FOR UPDATE", self.sql)
        self.assertIn("production_approval_required", self.sql)
        # Owners/admins keep creating queued jobs; every other member is gated.
        self.assertIn("IF v_role IN ('owner','admin') THEN", self.sql)
        self.assertIn("RAISE EXCEPTION 'production approval record is missing'", self.sql)
        self.assertIn("REVOKE ALL ON FUNCTION private.ensure_production_start_approval(text, uuid)", self.sql)

    def test_batch_rpc_gates_every_created_job(self):
        self.assertIn("CREATE OR REPLACE FUNCTION public.create_hosted_shorts_job_batch(", self.sql)
        self.assertIn("v_gate := private.ensure_production_start_approval(p_workspace_id, v_job_id);", self.sql)
        self.assertIn("v_approval_required := v_approval_required + 1;", self.sql)
        self.assertIn("'jobs_requiring_approval', v_approval_required", self.sql)
        self.assertIn("'execution_status', v_execution_status", self.sql)
        self.assertIn("v_execution_status := 'production_approval_pending';", self.sql)
        # The stored batch status must stay inside the table's own enum.
        self.assertIn("'status', 'queued_for_render'", self.sql)
        self.assertIn("GRANT EXECUTE ON FUNCTION public.create_hosted_shorts_job_batch(text, text, jsonb, jsonb) TO authenticated;", self.sql)

    def test_batch_replay_reports_approval_state_without_creating_duplicates(self):
        replay_start = self.sql.index("IF cardinality(v_batch.job_ids) > 0 THEN")
        replay_end = self.sql.index("FOR v_item IN SELECT", replay_start)
        replay_block = self.sql[replay_start:replay_end]
        self.assertIn("AND job_id = ANY (v_batch.job_ids)", replay_block)
        self.assertIn("AND stage = 'production_approval_pending'", replay_block)
        self.assertIn("'idempotent_replay', true", replay_block)
        self.assertNotIn("ensure_production_start_approval", replay_block)
        self.assertNotIn("INSERT INTO public.workspace_production_approvals", replay_block)

    def test_revision_rpc_gates_the_new_job_it_creates(self):
        self.assertIn("CREATE OR REPLACE FUNCTION public.create_hosted_shorts_job_revision(", self.sql)
        revision_block = self.sql[self.sql.index("CREATE OR REPLACE FUNCTION public.create_hosted_shorts_job_revision("):]
        self.assertIn("v_parent.stage <> 'cancelled' OR v_parent.approval_status <> 'rejected'", revision_block)
        self.assertIn("v_gate := private.ensure_production_start_approval(p_workspace_id, v_child.job_id);", revision_block)
        self.assertIn("'job', to_jsonb(v_child) || v_gate", revision_block)
        self.assertIn("'review.revision_created'", revision_block)

    def test_low_level_creator_is_no_longer_callable_by_api_roles(self):
        self.assertIn(
            "REVOKE ALL ON FUNCTION public.create_hosted_shorts_job(text,text,uuid,text,text,text,text[],jsonb)\n"
            "  FROM PUBLIC, anon, authenticated;",
            self.sql,
        )
        self.assertIn(
            "GRANT EXECUTE ON FUNCTION public.create_hosted_shorts_job(text,text,uuid,text,text,text,text[],jsonb)\n"
            "  TO service_role;",
            self.sql,
        )
        self.assertNotIn(
            "GRANT EXECUTE ON FUNCTION public.create_hosted_shorts_job(text,text,uuid,text,text,text,text[],jsonb)\n"
            "  TO authenticated;",
            self.sql,
        )

    def test_migration_does_not_touch_historical_migration_files(self):
        single_job = SINGLE_JOB_APPROVAL.read_text(encoding="utf-8")
        self.assertIn("create_hosted_shorts_job_with_studio_settings", single_job)
        # The already-applied migration keeps its inline gate; this one only adds wrappers.
        self.assertNotIn("ensure_production_start_approval", single_job)


if __name__ == "__main__":
    unittest.main()
