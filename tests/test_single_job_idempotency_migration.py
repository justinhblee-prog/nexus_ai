from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class SingleHostedJobIdempotencyMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.migration = (ROOT / "supabase/migrations/20261201010000_nexus_single_job_idempotency.sql").read_text(
            encoding="utf-8"
        )
        cls.api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        cls.ui = (ROOT / "workspace.html").read_text(encoding="utf-8")

    def test_request_key_is_scoped_to_workspace_and_creator(self):
        self.assertIn("shorts_jobs_user_idempotency_key_uidx", self.migration)
        self.assertIn("(workspace_id, created_by, idempotency_key)", self.migration)
        self.assertIn("WHERE idempotency_key IS NOT NULL", self.migration)
        self.assertIn("idempotency_payload jsonb", self.migration)

    def test_database_integration_script_exercises_single_job_replay_and_conflict(self):
        script = (ROOT / "supabase/operations/test_job_platform_variants.sh").read_text(encoding="utf-8")
        self.assertIn('test "$replayed_job_id" = "$job_id"', script)
        self.assertIn('test "$single_job_count" = "1"', script)
        self.assertIn('test "$single_job_conflict" = "idempotency_conflict"', script)

    def test_same_payload_replays_existing_job_and_different_payload_conflicts(self):
        self.assertIn("ON CONFLICT (workspace_id, created_by, idempotency_key)", self.migration)
        self.assertIn("v_job.idempotency_payload IS DISTINCT FROM v_request_payload", self.migration)
        self.assertIn("jsonb_build_object('error', 'idempotency_conflict')", self.migration)
        self.assertIn("jsonb_build_object('idempotent_replay', true)", self.migration)
        self.assertIn("jsonb_build_object('idempotent_replay', false)", self.migration)

    def test_legacy_batch_child_signature_remains_available(self):
        self.assertIn("p_workspace_id text,\n  p_channel_id uuid", self.migration)
        self.assertIn("'batch-child-' || gen_random_uuid()::text", self.migration)
        self.assertIn("FUNCTION public.create_hosted_shorts_job(text,uuid,text,text,text,text[],jsonb)", self.migration)
        self.assertIn("FROM PUBLIC, anon, authenticated;", self.migration)
        self.assertIn("TO service_role;", self.migration)

    def test_new_jobs_preserve_canonical_original_and_adaptation_metadata(self):
        self.assertIn("v_output_role := CASE", self.migration)
        self.assertIn("'canonical_platform_id', v_platform_ids[1]", self.migration)
        self.assertIn("'source_channel_platform_id', v_source_platform", self.migration)
        self.assertIn("'requires_creative_adaptation', v_output_role = 'adaptation'", self.migration)

    def test_replay_exits_before_platform_variants_are_inserted(self):
        replay = self.migration.index("jsonb_build_object('idempotent_replay', true)")
        variants = self.migration.index("INSERT INTO public.shorts_job_platform_variants")
        self.assertLess(replay, variants)

    def test_api_requires_key_and_handles_payload_conflict(self):
        self.assertIn("idempotency_key: str = Field(min_length=16, max_length=128", self.api)
        self.assertIn('"p_idempotency_key": req.idempotency_key', self.api)
        self.assertIn('job.get("error") == "idempotency_conflict"', self.api)
        self.assertIn("HTTPException(status_code=409", self.api)

    def test_ui_reuses_key_after_uncertain_failure_and_rotates_after_payload_edit(self):
        self.assertIn("pendingCreateRequestKey=null,pendingCreateFingerprint=null", self.ui)
        self.assertIn("pendingCreateFingerprint!==fingerprint", self.ui)
        self.assertIn("idempotency_key:pendingCreateRequestKey", self.ui)
        self.assertIn("pendingCreateRequestKey=null;pendingCreateFingerprint=null", self.ui)


if __name__ == "__main__":
    unittest.main()
