import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ReviewNavWiringTests(unittest.TestCase):
    def test_module_is_wired_into_workspace(self):
        html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn('<script src="/frontend/nexus-review-nav.js"></script>', html)
        self.assertIn('<link rel="stylesheet" href="/frontend/nexus-review-nav.css">', html)
        self.assertIn("window.NexusReviewNav?.init()", html)
        # it starts after the lip-sync panel module so that panel can be listed as a box
        self.assertLess(html.index("nexus-lipsync-orders.js"), html.index("nexus-review-nav.js"))
        self.assertTrue((ROOT / "frontend" / "nexus-review-nav.js").is_file())

    def test_css_only_touches_the_review_view_and_uses_theme_variables(self):
        css = (ROOT / "frontend" / "nexus-review-nav.css").read_text(encoding="utf-8")
        self.assertIn("#view-review .rv-collapsed { display: none !important; }", css)
        self.assertIn("var(--accent)", css)
        self.assertNotIn("\nbody", css)
        self.assertIn("#view-review .rv-nav { display: contents; }", css)  # keeps the bar sticky across the whole view


if __name__ == "__main__":
    unittest.main()
