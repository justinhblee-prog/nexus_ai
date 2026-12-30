"""The app version has ONE source (VERSION). The label in the UI and the top CHANGELOG entry must match it."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


class AppVersionTest(unittest.TestCase):
    def setUp(self):
        self.version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()

    def test_version_is_semver(self):
        self.assertRegex(self.version, SEMVER)

    def test_ui_label_matches_version(self):
        html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        build = (ROOT / "BUILD").read_text(encoding="utf-8").strip()
        self.assertRegex(build, r"^[1-9]\d*$")
        labels = re.findall(r"<small>v(\d+\.\d+\.\d+) \(빌드 (\d+)\)</small>", html)
        self.assertEqual(labels, [(self.version, build)])

    def test_changelog_top_entry_matches_version(self):
        text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        first = re.search(r"^## (\d+\.\d+\.\d+) \(\d{4}-\d{2}-\d{2}\)", text, re.M)
        self.assertIsNotNone(first)
        self.assertEqual(first.group(1), self.version)


if __name__ == "__main__":
    unittest.main()
