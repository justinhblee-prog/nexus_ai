from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class WorkspacePreferencesMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = (ROOT / "supabase/migrations/20261129050137_nexus_workspace_preferences.sql").read_text(
            encoding="utf-8"
        )
        cls.aurora_sql = (ROOT / "supabase/migrations/20261203184500_nexus_workspace_aurora_theme.sql").read_text(
            encoding="utf-8"
        )
        cls.locale_sql = (ROOT / "supabase/migrations/20261203210000_nexus_workspace_ui_locale.sql").read_text(
            encoding="utf-8"
        )

    def test_preferences_are_scoped_to_user_and_workspace(self):
        self.assertIn(
            "workspace_id text NOT NULL REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE", self.sql
        )
        self.assertIn("user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE", self.sql)
        self.assertIn("UNIQUE (workspace_id, user_id)", self.sql)
        self.assertIn("ENABLE ROW LEVEL SECURITY", self.sql)

    def test_only_allowlisted_appearance_values_are_stored(self):
        for allowed in (
            "intelligence",
            "creator",
            "global",
            "operations",
            "charcoal",
            "navy",
            "light",
            "flat",
            "rounded",
            "glass",
            "comfortable",
            "compact",
            "pretendard",
            "malgun",
            "system",
            "expanded",
        ):
            self.assertIn(allowed, self.sql)
        self.assertIn("accent ~ '^#[0-9A-Fa-f]{6}$'", self.sql)

    def test_aurora_theme_is_added_by_forward_migration_without_rewriting_base_schema(self):
        self.assertIn("DROP CONSTRAINT IF EXISTS workspace_preferences_theme_check", self.aurora_sql)
        self.assertIn("CHECK (theme IN ('black', 'charcoal', 'navy', 'light', 'aurora'))", self.aurora_sql)
        self.assertIn("UNIQUE (workspace_id, user_id)", self.sql)

    def test_authenticated_access_is_self_and_membership_scoped(self):
        self.assertIn("REVOKE ALL ON TABLE public.workspace_preferences FROM PUBLIC, anon, authenticated", self.sql)
        self.assertIn("GRANT SELECT, INSERT, UPDATE ON TABLE public.workspace_preferences TO authenticated", self.sql)
        self.assertEqual(self.sql.count("user_id = (SELECT auth.uid())"), 4)
        self.assertEqual(self.sql.count("private.has_workspace_role("), 4)
        self.assertNotIn("service_role", self.sql.lower())

    def test_ui_locale_is_added_by_forward_migration_with_strict_allowlist(self):
        self.assertIn("ADD COLUMN IF NOT EXISTS locale text NOT NULL DEFAULT 'ko'", self.locale_sql)
        self.assertIn("CHECK (locale IN ('ko', 'en', 'ja'))", self.locale_sql)
        self.assertIn("DROP CONSTRAINT IF EXISTS workspace_preferences_locale_check", self.locale_sql)


if __name__ == "__main__":
    unittest.main()
