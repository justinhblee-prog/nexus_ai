"""Contract checks for the 2026-12-18 collection inventory, sidebar rail and
confirmed five short-form categories."""
from __future__ import annotations

import unittest
from pathlib import Path

from hosted_intelligence import build_source_inventory
from revenue_taxonomy import REVENUE_CATEGORIES, REVENUE_CATEGORY_KEYS, classify_revenue_topic

ROOT = Path(__file__).resolve().parents[1]
GI_JS = ROOT / "frontend" / "global-intelligence.js"
GI_CSS = ROOT / "frontend" / "global-intelligence.css"
WORKSPACE = ROOT / "workspace.html"
I18N = ROOT / "frontend" / "i18n.js"
API = ROOT / "api_server.py"
INTEL = ROOT / "hosted_intelligence.py"
WORKFLOW = ROOT / ".github" / "workflows" / "nexus-ui-checks.yml"
SIDEBAR_SMOKE = ROOT / "integration_tests" / "nexus_sidebar_collapse_smoke.mjs"


class SourceInventoryTests(unittest.TestCase):
    def test_inventory_lists_every_source_with_honest_zero_or_unconnected(self):
        trends = [
            {"topic": "a", "source": "YouTube mostPopular KR", "source_url": "https://www.youtube.com/feed/trending"},
            {"topic": "b", "source": "TikTok KR", "source_url": "https://www.tiktok.com/discover/x"},
            {"topic": "c", "source": "Google Trends KR · 검색", "kr_search_shopping": True, "source_category": "검색·쇼핑"},
            {"topic": "d", "source": "Google Trends US", "source_url": "https://trends.google.com/trending?geo=US"},
        ]
        inventory = {item["id"]: item for item in build_source_inventory(trends, {"enabled": True}, youtube_connected=False)}
        self.assertEqual(inventory["youtube"]["count"], 1)
        self.assertEqual(inventory["youtube"]["status"], "collected")
        self.assertEqual(inventory["tiktok"]["count"], 1)
        self.assertEqual(inventory["instagram"]["count"], 0)
        self.assertEqual(inventory["instagram"]["status"], "not_connected")
        self.assertIn("미연결", inventory["instagram"]["note"])
        self.assertEqual(inventory["search_shopping"]["count"], 1)
        self.assertEqual(inventory["search_shopping"]["status"], "collected")
        self.assertEqual(inventory["search_news"]["count"], 1)

    def test_empty_payload_marks_unconnected_sources_without_inventing_counts(self):
        inventory = {item["id"]: item for item in build_source_inventory([], {}, youtube_connected=False)}
        self.assertEqual(inventory["youtube"]["status"], "not_connected")
        self.assertIn("키 미설정", inventory["youtube"]["note"])
        self.assertEqual(inventory["tiktok"]["status"], "not_connected")
        self.assertEqual(inventory["instagram"]["status"], "not_connected")
        self.assertEqual(inventory["search_shopping"]["status"], "not_connected")
        self.assertEqual(inventory["search_news"]["status"], "empty")
        self.assertEqual(inventory["search_news"]["connected"], True)
        for item in inventory.values():
            self.assertEqual(item["count"], 0)

    def test_api_exposes_source_inventory(self):
        self.assertIn('snapshot["source_inventory"] = _build_source_inventory(', API.read_text(encoding="utf-8"))
        self.assertIn("def build_source_inventory(", INTEL.read_text(encoding="utf-8"))


class FiveShortsCategoryTests(unittest.TestCase):
    def test_taxonomy_matches_confirmed_five_categories(self):
        labels = [item["label"] for item in REVENUE_CATEGORIES]
        self.assertEqual(labels, ["패션·뷰티", "리빙·꿀템", "AI·테크", "코미디·밈", "펫·키즈"])
        self.assertEqual(REVENUE_CATEGORY_KEYS, ("fashion_beauty", "living_appliance", "ai_tech", "comedy_meme", "kids_pet"))
        self.assertEqual(classify_revenue_topic("홈카페 디저트")["revenue_category"], "living_appliance")
        self.assertFalse(classify_revenue_topic("홈카페 디저트")["revenue_excluded"])

    def test_frontend_chips_and_collection_summary_use_the_five_categories(self):
        js = GI_JS.read_text(encoding="utf-8")
        for marker in (
            'const REVENUE_CATEGORIES = [',
            '{ key: "ai_tech", label: "AI·테크", emoji: "🤖", description: "신기한 가젯, AI 툴·영상" }',
            '{ key: "comedy_meme", label: "코미디·밈", emoji: "😂", description: "유행 챌린지, 일상 공감" }',
            '{ key: "living_appliance", label: "리빙·꿀템", emoji: "🏠", description: "생활·자취·가전 30초 리뷰" }',
            '{ key: "fashion_beauty", label: "패션·뷰티", emoji: "👗", description: "시즌템, 코디, 하울" }',
            '{ key: "kids_pet", label: "펫·키즈", emoji: "🧸", description: "반려동물·육아·가족 공감" }',
            'const BLOG_CATEGORIES = [',
            'label: "리빙·가전"',
            'label: "꿀템 비교"',
            'data-collected-categories',
            'data-shorts-category-chip="${esc(item.key)}"',
            "CATEGORY_KEY_ALIASES = { food_life: \"living_appliance\" }",
            'data-category-scope="${activeChannelPurpose === "blog" ? "blog" : "shorts"}"',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, js)
        for gone in ('label: "푸드·라이프"', 'label: "코믹·엔터"', 'label: "유아·키즈"'):
            self.assertNotIn(gone, js)
        dictionaries = I18N.read_text(encoding="utf-8")
        for label in ("AI·테크", "코미디·밈", "리빙·꿀템", "패션·뷰티", "펫·키즈", "리빙·가전", "꿀템 비교"):
            self.assertIn(label, dictionaries)

    def test_collected_feed_markup_and_css_exist(self):
        js = GI_JS.read_text(encoding="utf-8")
        css = GI_CSS.read_text(encoding="utf-8")
        for marker in (
            'data-collected-feed aria-label=',
            'data-source-chip="${esc(item.id)}"',
            'data-collected-toggle',
            'data-collected-row',
            'data-collected-body',
            'collectedFeedMarkup}',
            '${esc(tr("취합된 트렌드 전체 보기"))}',
            "실측 API 미연동",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, js)
        for selector in (
            "#global-intelligence-root .ngi-collected{",
            "#global-intelligence-root .ngi-source-chip{",
            "#global-intelligence-root .ngi-source-chip.is-unconnected{",
            "#global-intelligence-root .ngi-collected-list{",
            "#global-intelligence-root .ngi-shorts-cat-chip{",
        ):
            with self.subTest(selector=selector):
                self.assertIn(selector, css)


class SidebarCollapseTests(unittest.TestCase):
    def test_sidebar_toggle_markup_state_and_persistence(self):
        html = WORKSPACE.read_text(encoding="utf-8")
        for marker in (
            'data-sidebar-toggle',
            'class="sidebar-toggle"',
            'class="sidebar-toggle-icon" aria-hidden="true">«</span><span class="sidebar-toggle-text">메뉴 숨기기</span>',
            "const sidebarCollapsedKey='nexus-sidebar-collapsed';",
            "localStorage.getItem(sidebarCollapsedKey)==='1'",
            "localStorage.setItem(sidebarCollapsedKey,sidebarCollapsed?'1':'0')",
            "document.documentElement.dataset.sidebar=collapsed?'collapsed':'expanded'",
            "const sidebarToggle=node.closest('[data-sidebar-toggle]');",
            "setSidebarCollapsed(!sidebarCollapsed)",
            "sidebarToggleCopy=collapsed=>",
            "메뉴 숨기기",
            "메뉴 펼치기",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, html)
        # title tooltips stay on every core menu for the icon rail
        self.assertIn('title="\'+g[2]+\'"', html)
        dictionaries = I18N.read_text(encoding="utf-8")
        self.assertIn("메뉴 숨기기", dictionaries)
        self.assertIn("메뉴 펼치기", dictionaries)
        # hidden state: the whole menu column goes away, the toggle floats on screen
        css = (ROOT / "frontend" / "nexus-design-pro.css").read_text(encoding="utf-8")
        self.assertIn('[data-sidebar="collapsed"]:not([data-layout="creator"]) .sidebar > :not(.sidebar-toggle){display:none!important}', css)
        self.assertIn('[data-sidebar="collapsed"]:not([data-layout="creator"]) .app{grid-template-columns:minmax(0,1fr)!important}', css)

    def test_sidebar_smoke_is_wired_into_ci(self):
        self.assertTrue(SIDEBAR_SMOKE.is_file())
        smoke = SIDEBAR_SMOKE.read_text(encoding="utf-8")
        for marker in ("hide-whole-menu", "show-menu-button-visible", "labelled-toggle",
                       "localstorage-persist-collapsed", "reload-collapsed", "main-and-map-resize",
                       "canvas-svg-match", "creator-layout-hides-toggle", "mobile-no-overflow"):
            with self.subTest(marker=marker):
                self.assertIn(marker, smoke)
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("node integration_tests/nexus_sidebar_collapse_smoke.mjs", workflow)


if __name__ == "__main__":
    unittest.main()
