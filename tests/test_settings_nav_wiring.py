import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SettingsNavWiringTests(unittest.TestCase):
    def test_module_is_wired_into_workspace(self):
        html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn('<script src="/frontend/nexus-settings-nav.js"></script>', html)
        self.assertIn('<link rel="stylesheet" href="/frontend/nexus-settings-nav.css">', html)
        self.assertIn("window.NexusSettingsNav?.init()", html)
        self.assertTrue((ROOT / "frontend" / "nexus-settings-nav.js").is_file())

    def test_every_listed_box_is_built_by_the_page_or_its_modules(self):
        # the settings screen is rendered by workspace.html and the frontend modules, so look in all of them
        text = (ROOT / "workspace.html").read_text(encoding="utf-8")
        for js in (ROOT / "frontend").glob("*.js"):
            text += js.read_text(encoding="utf-8", errors="replace")
        for marker in ("social-platforms", "manual-channel-panel", "watcher-api-keys",
                       "ai-studio-settings", "settings-layout-section", "settings-command",
                       "settings-accounts-section", "settings-rules-section"):
            self.assertIn(marker, text)

    def test_css_only_touches_the_settings_view_and_uses_theme_variables(self):
        css = (ROOT / "frontend" / "nexus-settings-nav.css").read_text(encoding="utf-8")
        self.assertIn("#view-settings .st-collapsed { display: none !important; }", css)
        self.assertIn("#view-settings .st-nav { display: contents; }", css)
        self.assertIn("var(--accent)", css)
        self.assertNotIn("\nbody", css)


if __name__ == "__main__":
    unittest.main()
