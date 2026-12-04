import pathlib
import unittest


class TikTokInboxDeliveryHistoryMigrationTests(unittest.TestCase):
    def test_history_rpc_is_workspace_scoped_and_service_only(self):
        sql = (
            pathlib.Path("supabase/migrations/20261130120000_nexus_tiktok_inbox_delivery_history.sql")
            .read_text(encoding="utf-8")
            .lower()
        )
        self.assertIn("create or replace function public.list_tiktok_inbox_deliveries(p_workspace_id text)", sql)
        self.assertIn("where d.workspace_id = p_workspace_id", sql)
        self.assertIn("order by d.updated_at desc", sql)
        self.assertIn("limit 100", sql)
        self.assertIn("service_role required", sql)
        self.assertIn("revoke all on function public.list_tiktok_inbox_deliveries(text)", sql)
        self.assertIn("from public, anon, authenticated", sql)
        self.assertIn("grant execute on function public.list_tiktok_inbox_deliveries(text)", sql)
        self.assertIn("to service_role", sql)
        self.assertNotIn("grant select", sql)
        self.assertNotIn("publish_id text", sql)


if __name__ == "__main__":
    unittest.main()
