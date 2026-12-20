"""Map frame sizing: normal desktop hero and fullscreen ('크게 보기') expansion.

2026-12-19: the expanded map shrank on wide screens because the normal-mode
viewport offset (392px) also applied to `.is-map-expanded`.
2026-12-20 user feedback: "여전히 지도가 작아. 확산 트렌드 있는 곳까지 키워" — on the
default desktop screen the map was shrunk to fit the viewport height (JS
`--ngi-map-fit-width` + `calc((100vh - …) * 2)`), leaving dark bars on both sides
instead of filling the left map column like the filter / 확산 트렌드 rows.
"""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class MapFullscreenSizingContractTests(unittest.TestCase):
    def test_normal_desktop_map_fills_the_whole_map_column(self):
        html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn(
            "#global-intelligence-root .ngi-market-map .ngi-map-frame{width:100%!important;max-width:100%!important}",
            html,
        )
        self.assertIn(
            "#global-intelligence-root .ngi-market-map .ngi-map-frame{width:100%!important;max-width:100%!important;margin-inline:auto;max-height:none!important;height:auto!important;aspect-ratio:2/1!important}",
            html,
        )
        self.assertNotIn("calc((100vh - 392px) * 2)", html)
        self.assertNotIn("calc((100vh - 480px) * 2)", html)
        self.assertNotIn("calc((100vh - 290px) * 2)", html)
        self.assertNotIn("var(--ngi-map-fit-width", html)

    def test_fit_helper_does_not_shrink_the_map_frame(self):
        script = (ROOT / "frontend" / "global-intelligence.js").read_text(encoding="utf-8")
        self.assertNotIn("setProperty(\"--ngi-map-fit-width\"", script)
        self.assertIn("frame.style.removeProperty(\"--ngi-map-fit-width\")", script)

    def test_expanded_map_overrides_frame_width_for_full_height(self):
        html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        self.assertIn(
            "#global-intelligence-root .ngi-market-map.is-map-expanded .ngi-map-frame{width:min(100%,calc((100vh - 140px) * 2))!important}",
            html,
        )
        normal = html.index("#global-intelligence-root .ngi-market-map .ngi-map-frame{width:100%!important;max-width:100%!important}")
        expanded = html.index("is-map-expanded .ngi-map-frame{width:min(100%,calc((100vh - 140px) * 2))")
        self.assertLess(normal, expanded)

    def test_topic_chip_percent_badge_never_wraps(self):
        css = (ROOT / "frontend" / "global-intelligence.css").read_text(encoding="utf-8")
        self.assertIn(".ngi-topic-growth{font-size:10px;color:#63f0c4;white-space:nowrap", css)
        self.assertIn(".ngi-topic-chip b,", css)
        self.assertIn("flex:0 0 auto;white-space:nowrap}", css)


if __name__ == "__main__":
    unittest.main()
