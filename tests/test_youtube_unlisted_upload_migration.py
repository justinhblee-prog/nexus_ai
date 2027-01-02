"""Contract checks for the YouTube unlisted-upload migration (no live DB)."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SQL = (
    ROOT / "supabase/migrations/20270103150000_nexus_youtube_unlisted_upload.sql"
).read_text(encoding="utf-8")
LOWER = SQL.lower()


class YoutubeUnlistedMigrationTests(unittest.TestCase):
    def test_privacy_checks_allow_private_and_unlisted_only(self):
        self.assertIn("check (privacy_status in ('private','unlisted'))", LOWER)
        self.assertIn(
            "check (youtube_privacy_status in ('private','unlisted'))", LOWER)
        self.assertNotIn("'public'", LOWER.replace("public.", ""))

    def test_claim_queues_return_and_filter_privacy(self):
        self.assertEqual(LOWER.count("j.privacy_status in ('private','unlisted')"), 2)
        self.assertEqual(LOWER.count("recorded_privacy_status text"), 2)
        self.assertIn(
            "drop function if exists public.claim_next_approved_shorts_job"
            "(text,integer,integer,integer)", LOWER)
        self.assertIn(
            "drop function if exists public.claim_next_due_scheduled_shorts_job"
            "(text,integer,integer,integer)", LOWER)
        # Daily-cap reservation and schedule isolation from the latest claim
        # bodies must survive the replacement.
        self.assertIn("nexus-youtube-upload-daily-cap", LOWER)
        self.assertIn("shorts_job_schedules", LOWER)

    def test_record_and_finish_verify_chosen_visibility(self):
        self.assertIn(
            "p_privacy_status is null or p_privacy_status not in "
            "('private','unlisted')", LOWER)
        self.assertIn("privacy_status=v_lease.privacy_status", LOWER)
        self.assertIn("'privacy_status',v_lease.privacy_status", LOWER)

    def test_publish_reports_uploaded_unlisted_status(self):
        self.assertIn("'uploaded_unlisted'", LOWER)
        self.assertIn(
            "status not in ('published','uploaded_private',"
            "'uploaded_unlisted')", LOWER)
        self.assertIn(
            "v_status not in ('draft_saved','published','uploaded_private',"
            "'uploaded_unlisted','inbox_delivered','failed')", LOWER)

    def test_schedule_policy_allows_unlisted_jobs(self):
        self.assertIn("job.privacy_status in ('private','unlisted')", LOWER)
        self.assertIn("shorts_job_schedules_admin_insert", LOWER)


if __name__ == "__main__":
    unittest.main()
