from pathlib import Path
import unittest


class CanonicalOriginalVariantMigrationTests(unittest.TestCase):
    def test_first_requested_platform_is_marked_original_and_others_require_adaptation(self):
        sql = Path(
            "supabase/migrations/20261130070000_nexus_canonical_original_platform_variant.sql"
        ).read_text(encoding="utf-8")
        self.assertIn("CREATE OR REPLACE FUNCTION public.create_hosted_shorts_job", sql)
        self.assertIn("WITH ranked_variants AS", sql)
        self.assertIn("row_number() OVER", sql)
        self.assertIn("first_value(v.platform_id)", sql)
        self.assertIn("v_output_role := CASE", sql)
        self.assertIn("WHEN v_platform = v_platform_ids[1] THEN 'original'", sql)
        self.assertIn("ELSE 'adaptation'", sql)
        self.assertIn("'canonical_platform_id', v_platform_ids[1]", sql)
        self.assertIn("'source_channel_platform_id', v_source_platform", sql)
        self.assertIn("'requires_creative_adaptation', v_output_role = 'adaptation'", sql)
        self.assertIn("SECURITY DEFINER", sql)
        self.assertIn("SET search_path = ''", sql)
        self.assertIn("private.has_workspace_role", sql)
        self.assertIn("GRANT EXECUTE ON FUNCTION public.create_hosted_shorts_job", sql)
        self.assertNotIn("GRANT INSERT", sql)
        self.assertNotIn("GRANT UPDATE", sql)


if __name__ == "__main__":
    unittest.main()
