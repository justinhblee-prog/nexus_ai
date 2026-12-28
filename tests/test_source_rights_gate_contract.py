import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / "frontend" / "nexus-source-rights-gate.js").read_text(encoding="utf-8")
PAGE = (ROOT / "workspace.html").read_text(encoding="utf-8")


class SourceRightsGateContractTests(unittest.TestCase):
    def test_page_loads_gate(self):
        self.assertIn('<script src="/frontend/nexus-source-rights-gate.js"></script>', PAGE)

    def test_gate_blocks_video_upload_without_rights_and_source(self):
        self.assertIn("#studio-media-upload", SCRIPT)
        self.assertIn("stopImmediatePropagation", SCRIPT)
        self.assertIn("nx-rights-ok", SCRIPT)
        self.assertIn("nx-rights-source", SCRIPT)

    def test_gate_does_not_send_anything_to_a_server(self):
        for forbidden in ("fetch(", "XMLHttpRequest", "sendBeacon"):
            self.assertNotIn(forbidden, SCRIPT)


if __name__ == "__main__":
    unittest.main()
