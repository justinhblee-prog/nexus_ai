"""Map frame sizing: normal desktop hero and fullscreen ('크게 보기') expansion.

2026-12-19 user report: the expanded map shrank on wide screens because the
normal-mode viewport offset (392px) also applied to `.is-map-expanded`.
"""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class MapFullscreenSizingContractTests(unittest.TestCase):
    def test_normal_desktop_map_uses_reduced_top_offset(self):
        html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn(
            "#global-intelligence-root .ngi-market-map .ngi-map-frame{width:min(100%,var(--ngi-map-fit-width,calc((100vh - 290px) * 2)))!important}",
            html,
        )
        self.assertNotIn("calc((100vh - 392px) * 2)", html)

    def test_expanded_map_overrides_frame_width_for_full_height(self):
        html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn(
            "#global-intelligence-root .ngi-market-map.is-map-expanded .ngi-map-frame{width:min(100%,calc((100vh - 140px) * 2))!important}",
            html,
        )
        normal = html.index("calc((100vh - 290px) * 2)")
        expanded = html.index("is-map-expanded .ngi-map-frame{width:min(100%,calc((100vh - 140px) * 2))")
        self.assertLess(normal, expanded)


if __name__ == "__main__":
    unittest.main()
