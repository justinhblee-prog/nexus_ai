from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class GlobalIntelligenceUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        cls.css = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
        cls.api = (ROOT / "api_server.py").read_text(encoding="utf-8")

    def test_dashboard_renders_category_distribution_from_source_aggregates(self):
        self.assertIn('Array.isArray(data.category_summary)', self.js)
        self.assertIn('CONTENT LANDSCAPE', self.js)
        self.assertIn('ngi-category-track', self.js)
        self.assertIn('.ngi-category-track i', self.css)

    def test_dashboard_shows_actual_coverage_note_and_cross_market_regions(self):
        self.assertIn('global.coverage_note', self.js)
        self.assertIn('item.regions', self.js)
        self.assertIn('cross_market_topics', self.api)

    def test_category_distribution_is_empty_when_source_aggregate_is_absent(self):
        self.assertIn('${categoryRows ? `<section class="ngi-section" aria-label="Category intelligence">', self.js)


if __name__ == "__main__":
    unittest.main()
