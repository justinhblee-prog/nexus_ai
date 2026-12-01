from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "supabase/migrations/20261201020000_nexus_review_revision_jobs.sql"


class ReviewRevisionMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8")

    def test_revision_keeps_rejected_parent_and_creates_a_new_job(self):
        self.assertIn("revision_of_job_id uuid", self.sql)
        self.assertIn("REFERENCES public.shorts_jobs(job_id)", self.sql)
        self.assertIn("v_parent.stage <> 'cancelled'", self.sql)
        self.assertIn("v_parent.approval_status <> 'rejected'", self.sql)
        self.assertIn("public.create_hosted_shorts_job(", self.sql)
        self.assertIn("'review.revision_created'", self.sql)

    def test_revision_preserves_platform_targets_and_locales(self):
        self.assertIn("array_agg(variant.platform_id", self.sql)
        self.assertIn("jsonb_object_agg(variant.platform_id, variant.locale)", self.sql)

    def test_revision_is_tenant_and_role_scoped(self):
        self.assertIn("private.has_workspace_role(p_workspace_id, ARRAY['owner','admin','editor'])", self.sql)
        self.assertIn("WHERE workspace_id = p_workspace_id", self.sql)
        self.assertIn("GRANT EXECUTE ON FUNCTION public.create_hosted_shorts_job_revision", self.sql)
        self.assertIn("TO authenticated", self.sql)

    def test_idempotent_replay_cannot_reparent_a_revision(self):
        self.assertIn("v_child.revision_of_job_id <> p_parent_job_id", self.sql)
        self.assertIn("'revision_idempotency_conflict'", self.sql)

    def test_revision_replay_cannot_adopt_an_unrelated_normal_job(self):
        self.assertIn("IF v_replay AND v_child.revision_of_job_id IS NULL THEN", self.sql)
        self.assertIn("Never adopt an unrelated normal job", self.sql)


if __name__ == "__main__":
    unittest.main()
