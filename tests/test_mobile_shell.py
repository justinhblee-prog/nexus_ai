from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class MobileShellTests(unittest.TestCase):
    def test_stylesheet_is_linked_after_nav_polish(self):
        html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        a = html.index("/frontend/nexus-nav-polish.css")
        b = html.index("/frontend/nexus-mobile-shell.css")
        self.assertGreater(b, a)

    def test_phone_menu_is_not_pinned_and_guide_button_moves(self):
        css = (ROOT / "frontend" / "nexus-mobile-shell.css").read_text(encoding="utf-8")
        self.assertIn("@media (max-width: 980px)", css)
        self.assertRegex(css, r"\.sidebar[^{]*\{[^}]*position:\s*static\s*!important")
        self.assertIn("#nx-guide-open", css)
        self.assertRegex(css, r"#nx-guide-open\s*\{[^}]*left:\s*12px")
        self.assertNotRegex(css, r"position:\s*sticky")
        self.assertIn("repeat(5, minmax(0, 1fr))", css)
        self.assertRegex(css, r"\.brand[^{]*\{[^}]*overflow:\s*visible\s*!important")


    def test_phone_version_card_sits_at_bottom_in_one_line(self):
        css = (ROOT / "frontend" / "nexus-mobile-shell.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"\.sidefoot\s*\{[^}]*position:\s*absolute\s*!important")
        self.assertRegex(css, r"\.sidefoot\s*\{[^}]*bottom:\s*56px")
        self.assertIn(".nexus-version-note", css)
        self.assertRegex(css, r"\.main\s*\{[^}]*padding-bottom:\s*150px")


if __name__ == "__main__":
    unittest.main()
