import pathlib
import unittest


class TikTokInboxStatusReadMigrationTests(unittest.TestCase):
    def test_delivery_status_read_is_service_only_and_does_not_expose_table(self):
        sql = (
            pathlib.Path("supabase/migrations/20261130110000_nexus_tiktok_inbox_status_read.sql")
            .read_text(encoding="utf-8")
            .lower()
        )
        self.assertIn("create or replace function public.get_tiktok_inbox_delivery", sql)
        self.assertIn("returns table", sql)
        self.assertIn("where d.delivery_id = p_delivery_id", sql)
        self.assertIn("service_role required", sql)
        self.assertIn("revoke all on function public.get_tiktok_inbox_delivery(uuid)", sql)
        self.assertIn("from public, anon, authenticated", sql)
        self.assertIn("grant execute on function public.get_tiktok_inbox_delivery(uuid)", sql)
        self.assertIn("to service_role", sql)
        self.assertNotIn("grant select", sql)


if __name__ == "__main__":
    unittest.main()
