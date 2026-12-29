import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "supabase" / "migrations" / "20261228130000_nexus_production_requests.sql"


class ProductionRequestsMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8").lower()

    def test_is_a_draft_and_additive_only(self):
        self.assertIn("draft: apply only after explicit production migration approval", self.sql)
        for forbidden in ("drop table public.shorts", "drop column", "delete from", "truncate", "alter column"):
            self.assertNotIn(forbidden, self.sql)

    def test_request_table_has_rls_and_no_delete_grant(self):
        self.assertIn("alter table public.production_requests enable row level security", self.sql)
        self.assertIn("grant select, insert, update on public.production_requests to authenticated", self.sql)
        self.assertNotIn("grant delete", self.sql)

    def test_link_columns_are_nullable_and_set_null_on_delete(self):
        for table in ("shorts_topic_queue", "shorts_jobs", "naver_blog_drafts", "workspace_trend_approvals"):
            self.assertIn(f"alter table public.{table}", self.sql)
        self.assertEqual(self.sql.count("add column if not exists request_id uuid references public.production_requests(request_id) on delete set null"), 4)

    def test_status_vocabulary_and_active_uniqueness(self):
        self.assertIn("'rejected','archived'", self.sql)
        self.assertIn("create unique index if not exists production_requests_active_title_uniq", self.sql)
        self.assertIn("where status <> 'archived'", self.sql)

    def test_job_backfill_reconciles_requests_created_from_topic_queue(self):
        # The topic-queue INSERT runs first and creates status='new'. A matching
        # shorts_jobs row must upgrade that existing active request to the job's
        # derived lifecycle status instead of being discarded by DO NOTHING.
        job_insert = self.sql.split("insert into public.production_requests", 2)[2]
        self.assertIn(
            "on conflict (workspace_id, kind, normalized_title) where status <> 'archived'",
            job_insert,
        )
        self.assertIn("do update set", job_insert)
        self.assertIn("status = excluded.status", job_insert)
        self.assertIn("updated_at = now()", job_insert)
        self.assertIn(
            "where public.production_requests.status is distinct from excluded.status",
            job_insert,
        )
        self.assertNotIn("on conflict do nothing", job_insert)


if __name__ == "__main__":
    unittest.main()
