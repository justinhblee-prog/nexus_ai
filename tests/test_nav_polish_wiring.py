import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class NavPolishWiringTests(unittest.TestCase):
    def test_module_is_wired_into_workspace(self):
        html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn('<script src="/frontend/nexus-nav-polish.js"></script>', html)
        self.assertIn('<link rel="stylesheet" href="/frontend/nexus-nav-polish.css">', html)
        self.assertIn("window.NexusNavPolish?.init()", html)

    def test_css_beats_the_collapsed_rail_rule_and_uses_theme_variables(self):
        css = (ROOT / "frontend" / "nexus-nav-polish.css").read_text(encoding="utf-8")
        self.assertIn('[data-sidebar="collapsed"] .sidebar .nav .nav-sub-item[data-view="discovery"] .nx-icon', css)
        self.assertIn("var(--accent)", css)


if __name__ == "__main__":
    unittest.main()
