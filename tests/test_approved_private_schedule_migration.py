import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "supabase" / "migrations" / "20261129160000_nexus_approved_private_job_schedules.sql"


class ApprovedPrivateScheduleMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8").lower()

    def test_schedule_table_is_tenant_scoped_and_one_active_schedule_per_job(self):
        self.assertIn("create table if not exists public.shorts_job_schedules", self.sql)
        self.assertIn("foreign key (workspace_id, job_id)", self.sql)
        self.assertIn("where status = 'scheduled'", self.sql)
        self.assertIn("shorts_job_schedules_one_active_per_job", self.sql)

    def test_rls_allows_member_read_but_only_owner_admin_mutations(self):
        self.assertIn("enable row level security", self.sql)
        self.assertIn("shorts_job_schedules_member_read", self.sql)
        self.assertIn("array['owner','admin','editor','viewer']", self.sql)
        self.assertIn("shorts_job_schedules_admin_insert", self.sql)
        self.assertIn("shorts_job_schedules_admin_update", self.sql)

    def test_insert_requires_approved_private_job_and_authenticated_creator(self):
        self.assertIn("created_by = (select auth.uid())", self.sql)
        self.assertIn("job.stage = 'approved'", self.sql)
        self.assertIn("job.approval_status = 'approved'", self.sql)
        self.assertIn("job.privacy_status = 'private'", self.sql)
        self.assertIn("only approved private jobs can be scheduled", self.sql)

    def test_schedule_identity_is_immutable_and_only_pending_rows_can_be_cancelled(self):
        self.assertIn("schedule identity fields are immutable", self.sql)
        self.assertIn("only active schedules may be rescheduled or cancelled", self.sql)
        self.assertIn("cancellation must transition an active schedule", self.sql)

    def test_due_worker_is_separate_and_schedule_rows_are_excluded_from_immediate_queue(self):
        worker_migration = (
            (ROOT / "supabase" / "migrations" / "20261129180000_nexus_due_scheduled_private_upload_worker.sql")
            .read_text(encoding="utf-8")
            .lower()
        )
        self.assertIn("claim_next_due_scheduled_shorts_job", worker_migration)
        self.assertIn("s.scheduled_at<=now()", worker_migration)
        self.assertIn("s.status='scheduled'", worker_migration)
        self.assertIn("not exists (", worker_migration)
        self.assertIn("from public.shorts_job_schedules as s", worker_migration)
        self.assertIn("execution_status='claimed'", worker_migration)
        self.assertIn("execution_status in ('pending', 'claimed')", worker_migration)
        self.assertIn("old.execution_status not in ('pending','failed')", worker_migration)
        self.assertIn("new.stage = 'published' then 'completed'", worker_migration)
        self.assertIn("when new.stage = 'published' then 'completed'", worker_migration)
        self.assertIn("when new.stage = 'failed' then 'failed'", worker_migration)

    def test_migration_does_not_activate_or_implement_a_publisher(self):
        self.assertNotIn("pg_cron", self.sql)
        self.assertNotIn("http_post", self.sql)
        self.assertNotIn("net.http", self.sql)
        self.assertNotIn("create extension", self.sql)


if __name__ == "__main__":
    unittest.main()
