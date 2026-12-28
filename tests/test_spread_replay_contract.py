import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / "frontend" / "nexus-spread-replay.js").read_text(encoding="utf-8")
GI = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
PAGE = (ROOT / "workspace.html").read_text(encoding="utf-8")


class SpreadReplayContractTests(unittest.TestCase):
    def test_page_loads_script(self):
        self.assertIn('<script src="/frontend/nexus-spread-replay.js"></script>', PAGE)

    def test_event_is_emitted_by_global_intelligence(self):
        self.assertIn('"nexus:topic-focus"', GI)
        self.assertIn('"nexus:topic-focus"', SCRIPT)

    def test_unknown_time_is_not_zero_and_not_causal(self):
        self.assertIn("Number.isFinite(m.at)", SCRIPT)
        self.assertIn("시간 미상", SCRIPT)
        self.assertIn("인과가 아닙니다", SCRIPT)

    def test_respects_reduced_motion(self):
        self.assertIn("prefers-reduced-motion", SCRIPT)

    def test_no_network_access(self):
        for forbidden in ("fetch(", "XMLHttpRequest", "WebSocket"):
            self.assertNotIn(forbidden, SCRIPT)


if __name__ == "__main__":
    unittest.main()
