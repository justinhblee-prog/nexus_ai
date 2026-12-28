import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / "frontend" / "nexus-guide.js").read_text(encoding="utf-8")
PAGE = (ROOT / "workspace.html").read_text(encoding="utf-8")


class GuideContractTests(unittest.TestCase):
    def test_page_loads_guide(self):
        self.assertIn('<script src="/frontend/nexus-guide.js"></script>', PAGE)

    def test_guide_only_navigates_and_never_calls_the_server(self):
        for forbidden in ("fetch(", "XMLHttpRequest", "sendBeacon"):
            self.assertNotIn(forbidden, SCRIPT)
        self.assertIn("data-goto", SCRIPT)

    def test_final_approval_stays_human(self):
        self.assertIn("최종 승인은 사람만", SCRIPT)


if __name__ == "__main__":
    unittest.main()
