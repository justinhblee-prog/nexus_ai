from pathlib import Path
import unittest


class JobPlatformVariantMigrationTests(unittest.TestCase):
    def test_variant_inventory_is_tenant_scoped_and_privately_written(self):
        sql = Path(
            "supabase/migrations/20261130030000_nexus_job_platform_variant_inventory.sql"
        ).read_text(encoding="utf-8")
        self.assertIn("CREATE TABLE public.shorts_job_platform_variants", sql)
        self.assertIn("FOREIGN KEY (workspace_id, job_id)", sql)
        self.assertIn("FOREIGN KEY (workspace_id, target_channel_id)", sql)
        self.assertIn("ALTER TABLE public.shorts_job_platform_variants ENABLE ROW LEVEL SECURITY", sql)
        self.assertIn("REVOKE ALL ON TABLE public.shorts_job_platform_variants FROM PUBLIC, anon, authenticated", sql)
        self.assertIn("private.has_workspace_role(workspace_id", sql)
        self.assertIn("SECURITY DEFINER", sql)
        self.assertIn("public.create_hosted_shorts_job", sql)
        self.assertIn("p_platform_locales jsonb", sql)
        self.assertIn("not between 2 and 32", sql.lower())
        self.assertIn("!~ '^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*        self.assertIn("locale text CHECK", sql)
        self.assertIn("GRANT EXECUTE ON FUNCTION public.create_hosted_shorts_job", sql)
        self.assertIn("REVOKE ALL ON FUNCTION public.create_hosted_shorts_job", sql)
        self.assertNotIn("GRANT INSERT", sql)
        self.assertNotIn("GRANT UPDATE", sql)

    def test_review_pending_variant_requires_private_asset_reference(self):
        sql = Path(
            "supabase/migrations/20261130030000_nexus_job_platform_variant_inventory.sql"
        ).read_text(encoding="utf-8")
        self.assertIn(
            "(status = 'review_pending' AND asset_id IS NOT NULL AND storage_key IS NOT NULL)",
            sql,
        )
        self.assertIn("exactly one active connected channel is required", sql)


if __name__ == "__main__":
    unittest.main()
", sql)
        self.assertIn("locale text CHECK", sql)
        self.assertIn("GRANT EXECUTE ON FUNCTION public.create_hosted_shorts_job", sql)
        self.assertIn("REVOKE ALL ON FUNCTION public.create_hosted_shorts_job", sql)
        self.assertNotIn("GRANT INSERT", sql)
        self.assertNotIn("GRANT UPDATE", sql)

    def test_review_pending_variant_requires_private_asset_reference(self):
        sql = Path(
            "supabase/migrations/20261130030000_nexus_job_platform_variant_inventory.sql"
        ).read_text(encoding="utf-8")
        self.assertIn(
            "(status = 'review_pending' AND asset_id IS NOT NULL AND storage_key IS NOT NULL)",
            sql,
        )
        self.assertIn("exactly one active connected channel is required", sql)


if __name__ == "__main__":
    unittest.main()
