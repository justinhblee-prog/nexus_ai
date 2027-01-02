"""Contract checks for the 2027-01-02 collapsed sidebar rail labels.

In the Global layout's collapsed left rail (84px) the five main menus show a small
10.5px label under their icon. The sub-menu items (발견 아래 나침반 = 국가·소스별 탐색,
관리 아래 펄스 = 운영·자동화, 슬라이더 = 워크스페이스 설정) were icon-only. They now
carry the same small label: 탐색 / 운영 / 설정, while the expanded menu keeps the
full screen names.

The release also bumps the touched asset cache busters from ?v=29 to ?v=30
(nexus-simulation.css, nexus-simulation.js, nexus-view-cache.js) and adds ?v=30 to
the modified nexus-design-pro.css so a plain reload receives the new stylesheet.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SidebarRailLabelsContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "workspace.html").read_text(encoding="utf-8")
        cls.css = (ROOT / "frontend" / "nexus-design-pro.css").read_text(encoding="utf-8")

    # ------------------------------------------------------------ markup
    def test_short_labels_are_defined_without_touching_navsubviews(self):
        # navSubViews itself is pinned by test_nexus_release_theme_menu_contract; the short
        # rail labels live in a separate map.
        self.assertIn("const navSubViews=[['discovery','국가·소스별 탐색','intelligence'],['operations','운영·자동화','setup'],['settings','워크스페이스 설정','setup']];", self.html)
        self.assertIn("const navSubShort={discovery:'탐색',operations:'운영',settings:'설정'};", self.html)

    def test_sub_items_carry_full_text_short_label_and_accessible_name(self):
        # both sub-item templates (group step sub-menu + 관리 admin menu)
        self.assertEqual(self.html.count('<span class="nav-sub-text">\'+v[1]+\'</span><span class="nav-sub-short">\'+(navSubShort[v[0]]||v[1])+\'</span></button>'), 2)
        self.assertEqual(self.html.count('title="\'+v[1]+\'" aria-label="\'+v[1]+\'">'), 2)
        # the old raw text node next to the dot is gone
        self.assertNotIn('<span aria-hidden="true">·</span>\'+v[1]+\'</button>', self.html)

    # --------------------------------------------------------------- css
    def test_short_label_is_hidden_outside_the_collapsed_global_rail(self):
        self.assertIn(":root[data-layout] .sidebar .nav .nav-sub-item .nav-sub-short{display:none}", self.css)

    def test_collapsed_global_rail_styles_sub_items_like_the_main_menus(self):
        block = self.css[self.css.index("collapsed Global rail"):self.css.index("/* Selected step: never a dark image")]
        # full name hidden in the rail, short label shown under the icon
        self.assertIn('html:root[data-layout="global"][data-nexus-theme][data-sidebar="collapsed"] .sidebar .nav .nav-sub .nav-sub-item > span.nav-sub-text{display:none!important}', block)
        self.assertIn('html:root[data-layout="global"][data-nexus-theme][data-sidebar="collapsed"] .sidebar .nav .nav-sub .nav-sub-item > span.nav-sub-short{', block)
        self.assertIn("display:block!important", block)
        # same rail box + label typography as .nav > button[data-menu] .nav-label (10.5px, line-height 1.2, -.03em)
        self.assertIn("flex-direction:column!important", block)
        self.assertIn("width:46px!important", block)
        self.assertIn("height:42px!important", block)
        self.assertIn("font-size:10.5px!important", block)
        self.assertIn("line-height:1.2!important", block)
        self.assertIn("letter-spacing:-.03em!important", block)
        # rules stay scoped to the desktop Global rail breakpoint
        self.assertIn("@media (min-width:1051px){", block)

    # ---------------------------------------------------- cache busters
    def test_touched_assets_use_v30_cache_busters(self):
        self.assertIn('<link rel="stylesheet" href="/frontend/nexus-simulation.css?v=30">', self.html)
        self.assertIn('<script src="/frontend/nexus-simulation.js?v=30"></script>', self.html)
        self.assertIn('<script src="/frontend/nexus-view-cache.js?v=30"></script>', self.html)
        self.assertIn('<link rel="stylesheet" href="/frontend/nexus-design-pro.css?v=30">', self.html)
        for name in ("nexus-simulation.css", "nexus-simulation.js", "nexus-view-cache.js", "nexus-design-pro.css"):
            bare = re.findall(r'(?:href|src)="/frontend/' + re.escape(name) + r'(?!\?v=30)"', self.html)
            self.assertEqual(bare, [], f"{name} must be referenced only with ?v=30")
            versioned = re.findall(r'(?:href|src)="/frontend/' + re.escape(name) + r'\?v=30"', self.html)
            self.assertEqual(len(versioned), 1, f"{name} has exactly one ?v=30 tag")
        self.assertNotIn("?v=29", self.html)


if __name__ == "__main__":
    unittest.main()
