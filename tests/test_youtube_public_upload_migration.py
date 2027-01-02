"""Contract checks for the YouTube public-upload migration (no live DB)."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SQL = (
    ROOT / "supabase/migrations/20270103160000_nexus_youtube_public_upload.sql"
).read_text(encoding="utf-8")
LOWER = SQL.lower()


class YoutubePublicMigrationTests(unittest.TestCase):
    def test_shorts_jobs_check_allows_explicit_public(self):
        self.assertIn(
            "check (privacy_status in ('private','unlisted','public'))", LOWER)
        # Workspace default policy is not widened to public.
        self.assertNotIn("workspace_approval_policies", LOWER)
        self.assertNotIn("youtube_privacy_status in", LOWER)

    def test_claim_queues_filter_all_three_visibilities(self):
        self.assertEqual(
            LOWER.count("j.privacy_status in ('private','unlisted','public')"), 2)
        self.assertEqual(LOWER.count("recorded_privacy_status text"), 2)
        self.assertIn("nexus-youtube-upload-daily-cap", LOWER)
        self.assertIn("shorts_job_schedules", LOWER)

    def test_record_and_finish_verify_chosen_visibility(self):
        self.assertIn(
            "p_privacy_status is null or p_privacy_status not in "
            "('private','unlisted','public')", LOWER)
        self.assertIn(
            "v_lease.privacy_status not in ('private','unlisted','public')",
            LOWER)
        self.assertIn("privacy_status=v_lease.privacy_status", LOWER)

    def test_schedule_policy_allows_explicit_public_jobs(self):
        self.assertIn(
            "job.privacy_status in ('private','unlisted','public')", LOWER)
        self.assertIn("shorts_job_schedules_admin_insert", LOWER)

    def test_publish_reports_unchanged_published_already_exists(self):
        # Public uploads record as the existing 'published' status; this
        # migration must not redefine publish_reports.
        self.assertNotIn("alter table public.publish_reports", LOWER)
        self.assertNotIn("uploaded_public", LOWER)


if __name__ == "__main__":
    unittest.main()
