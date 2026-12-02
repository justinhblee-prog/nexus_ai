from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class WorkspacePreferencesMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = (ROOT / "supabase/migrations/20261129050137_nexus_workspace_preferences.sql").read_text(encoding="utf-8")
        cls.widgets_sql = (ROOT / "supabase/migrations/20261202093000_nexus_dashboard_widget_preferences.sql").read_text(encoding="utf-8")
        cls.widget_sizes_sql = (ROOT / "supabase/migrations/20261202110000_nexus_dashboard_widget_sizes.sql").read_text(encoding="utf-8")

    def test_preferences_are_scoped_to_user_and_workspace(self):
        self.assertIn("workspace_id text NOT NULL REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE", self.sql)
        self.assertIn("user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE", self.sql)
        self.assertIn("UNIQUE (workspace_id, user_id)", self.sql)
        self.assertIn("ENABLE ROW LEVEL SECURITY", self.sql)

    def test_only_allowlisted_appearance_values_are_stored(self):
        for allowed in ("intelligence", "creator", "global", "operations", "charcoal", "navy", "light", "flat", "rounded", "glass", "comfortable", "compact", "pretendard", "malgun", "system", "expanded"):
            self.assertIn(allowed, self.sql)
        self.assertIn("accent ~ '^#[0-9A-Fa-f]{6}$'", self.sql)


    def test_dashboard_widget_preferences_are_json_object_and_default_empty(self):
        self.assertIn("ADD COLUMN IF NOT EXISTS dashboard_widgets jsonb NOT NULL DEFAULT '{}'::jsonb", self.widgets_sql)
        self.assertIn("CHECK (jsonb_typeof(dashboard_widgets) = 'object')", self.widgets_sql)

    def test_dashboard_widget_sizes_are_json_object_and_default_empty(self):
        self.assertIn("ADD COLUMN IF NOT EXISTS dashboard_widget_sizes jsonb NOT NULL DEFAULT '{}'::jsonb", self.widget_sizes_sql)
        self.assertIn("CHECK (jsonb_typeof(dashboard_widget_sizes) = 'object')", self.widget_sizes_sql)

    def test_authenticated_access_is_self_and_membership_scoped(self):
        self.assertIn("REVOKE ALL ON TABLE public.workspace_preferences FROM PUBLIC, anon, authenticated", self.sql)
        self.assertIn("GRANT SELECT, INSERT, UPDATE ON TABLE public.workspace_preferences TO authenticated", self.sql)
        self.assertEqual(self.sql.count("user_id = (SELECT auth.uid())"), 4)
        self.assertEqual(self.sql.count("private.has_workspace_role("), 4)
        self.assertNotIn("service_role", self.sql.lower())


if __name__ == "__main__":
    unittest.main()
