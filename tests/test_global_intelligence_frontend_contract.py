from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT / "workspace.html"
RADAR_JS = ROOT / "frontend/global-intelligence.js"
RADAR_CSS = ROOT / "frontend/global-intelligence.css"


class GlobalIntelligenceFrontendContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = WORKSPACE.read_text(encoding="utf-8")
        cls.api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        cls.javascript = RADAR_JS.read_text(encoding="utf-8")
        cls.stylesheet = RADAR_CSS.read_text(encoding="utf-8")

    def test_discovery_mounts_radar_assets_and_live_region(self):
        self.assertIn('/frontend/global-intelligence.css', self.workspace)
        self.assertIn('/frontend/global-intelligence.js', self.workspace)
        self.assertIn('id="global-intelligence-root"', self.workspace)
        self.assertIn('aria-live="polite"', self.workspace)
        self.assertIn("async function loadGlobalIntelligence()", self.workspace)
        self.assertIn("await loadGlobalIntelligence()", self.workspace)

    def test_radar_uses_workspace_scoped_authenticated_read_api(self):
        self.assertIn('/api/hosted/workspaces/', self.javascript)
        self.assertIn('/intelligence', self.javascript)
        self.assertIn('Authorization:', self.javascript)
        self.assertIn('Bearer ', self.javascript)
        self.assertIn('credentials: "include"', self.javascript)

    def test_selection_emits_provenance_and_approval_callback_not_publish(self):
        self.assertIn('nexus:trend-selected', self.javascript)
        self.assertIn('if (typeof onSelect === "function") onSelect(trend)', self.javascript)
        self.assertIn('data-select=', self.javascript)
        self.assertIn('/trend-approvals', self.workspace)
        self.assertIn('trend_approval_id:approval.approval_id', self.workspace)
        self.assertNotIn("/jobs", self.javascript)
        self.assertNotIn("/publish", self.javascript)

    def test_four_brand_themes_round_trip_through_preferences_api(self):
        for theme in ("spotify", "pinterest", "runwayml", "apple"):
            self.assertIn('data-visual-theme="' + theme + '"', self.workspace)
        self.assertIn('pattern="^(spotify|pinterest|runwayml|apple|black|charcoal|navy|light)$"', self.api)
        self.assertIn("WORKSPACE_THEME_DB_VALUES", self.api)
        self.assertIn("WORKSPACE_THEME_ACCENTS", self.api)
    def test_missing_metrics_and_unsafe_urls_are_not_fabricated_or_linked(self):
        self.assertIn('value === null || value === undefined || value === "" ? "—"', self.javascript)
        self.assertIn('["https:", "http:"]', self.javascript)
        self.assertIn('source_score_label', self.javascript)
        self.assertIn('source_rank', self.javascript)
        self.assertIn('prefers-reduced-motion', self.stylesheet)
        self.assertIn('focus-visible', self.stylesheet)


if __name__ == "__main__":
    unittest.main()
