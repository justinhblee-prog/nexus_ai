"""The nexus-shorts bucket must accept the .srt content type the lip-sync upload sends."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "supabase" / "migrations" / "20261229140000_nexus_lipsync_storage_mime.sql"


class LipsyncStorageMimeMigrationTests(unittest.TestCase):
    def setUp(self):
        self.sql = MIGRATION.read_text(encoding="utf-8")

    def test_adds_only_the_subrip_type_to_the_shorts_bucket(self):
        self.assertIn("application/x-subrip", self.sql)
        self.assertIn("WHERE id = 'nexus-shorts'", self.sql)
        self.assertEqual(len(re.findall(r"(?im)^\s*UPDATE\s+storage\.buckets", self.sql)), 1)

    def test_does_not_change_privacy_size_or_delete_anything(self):
        for forbidden in ("public =", "file_size_limit", "DELETE", "DROP", "TRUNCATE"):
            self.assertNotIn(forbidden, self.sql)

    def test_matches_the_content_type_the_api_uploads(self):
        api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        self.assertIn('"srt": "application/x-subrip"', api)


if __name__ == "__main__":
    unittest.main()
