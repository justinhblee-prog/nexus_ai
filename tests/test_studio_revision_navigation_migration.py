import pathlib
import unittest


class StudioRevisionNavigationMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = pathlib.Path(
            "supabase/migrations/20261207100000_nexus_studio_revision_navigation.sql"
        ).read_text(encoding="utf-8")

    def test_revision_list_is_membership_scoped_and_bounded(self):
        for marker in (
            "SECURITY DEFINER SET search_path = ''",
            "private.has_workspace_role",
            "ARRAY['owner','admin','editor','viewer']",
            "LIMIT LEAST(GREATEST(COALESCE(p_limit, 100), 1), 100)",
            "shorts_job_studio_project_revisions",
            "REVOKE ALL ON FUNCTION public.list_hosted_studio_project_revisions",
            "TO authenticated",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.sql)

    def test_restore_is_editor_scoped_revision_guarded_and_queued_only(self):
        for marker in (
            "ARRAY['owner','admin','editor']",
            "p_expected_revision",
            "p_target_revision >= p_expected_revision",
            "FOR UPDATE",
            "Studio project revision conflict",
            "IF v_stage <> 'queued' THEN",
            "Studio project revision not found",
            "public.save_hosted_studio_project(",
            "REVOKE ALL ON FUNCTION public.restore_hosted_studio_project_revision",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.sql)

    def test_restore_appends_through_canonical_writer_without_mutating_history(self):
        restore_body = self.sql.split(
            "CREATE OR REPLACE FUNCTION public.restore_hosted_studio_project_revision",
            1,
        )[1]
        self.assertIn("RETURN public.save_hosted_studio_project(", restore_body)
        self.assertNotIn("UPDATE public.shorts_job_studio_project_revisions", restore_body)
        self.assertNotIn("DELETE FROM public.shorts_job_studio_project_revisions", restore_body)


if __name__ == "__main__":
    unittest.main()
