"""Contract checks for the 2026-12-18 map-skin and live-translation pass.

1. Theme-linked map skin: every map surface reads `--ngi-map-*` variables, each of
   the four NEXUS visual themes overrides them, and the canvas repaints when the
   theme attribute changes (MutationObserver + `nexus:theme-change`).
2. Readable map badges: the origin/spread pill carries a market pin instead of a
   flag emoji (which duplicated the code as "CO CO"), prints growth only when the
   trend moved and otherwise the observed signal score, and the trend chips carry
   both the original title and its Korean reading.
3. Keyword hygiene: two-letter fragments and blocked proper nouns never reach the
   hashtag pills.
4. Live title translation: the server fills `title_ko`, the dashboard requests the
   rest in the background, and the API exposes the bounded translate endpoint.
"""
from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

from tests.js_probe import node_binary
from tests.test_global_intelligence_ui import parse_locale_dictionaries

ROOT = Path(__file__).resolve().parents[1]
GI_JS = ROOT / "frontend" / "global-intelligence.js"
GI_CSS = ROOT / "frontend" / "global-intelligence.css"
MAP_JS = ROOT / "frontend" / "nexus-command-map.js"
I18N_JS = ROOT / "frontend" / "i18n.js"
WORKSPACE = ROOT / "workspace.html"
API = ROOT / "api_server.py"
TRANSLATION = ROOT / "hosted_translation.py"
SMOKE = ROOT / "integration_tests" / "nexus_map_theme_smoke.mjs"
UI_WORKFLOW = ROOT / ".github" / "workflows" / "nexus-ui-checks.yml"


class MapThemeContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.css = GI_CSS.read_text(encoding="utf-8")
        cls.js = GI_JS.read_text(encoding="utf-8")
        cls.map_js = MAP_JS.read_text(encoding="utf-8")
        cls.i18n = I18N_JS.read_text(encoding="utf-8")

    def test_every_visual_theme_overrides_the_map_palette(self):
        for theme in ("modern-dark", "clean-light", "warm-amber", "deep-blue"):
            with self.subTest(theme=theme):
                self.assertIn(f'#global-intelligence-root .ngi-market-map .ngi-map-frame{{background:var(--ngi-map-frame)', self.css)
        for theme in ("modern-dark", "clean-light", "warm-amber"):
            with self.subTest(theme=theme):
                block = self.css.split(f':root[data-nexus-theme="{theme}"] #global-intelligence-root{{', 1)
                self.assertEqual(len(block), 2, f"{theme} has no map palette block")
                body = block[1].split("}", 1)[0]
                for variable in ("--ngi-map-ocean-1", "--ngi-map-land-1", "--ngi-map-dot", "--ngi-map-arc-focus"):
                    self.assertIn(variable, body, f"{theme} misses {variable}")
        # The deep-blue defaults live on the root block of the map-skin section.
        skin = self.css.split("theme-linked map skin", 1)[1].split(":root[data-nexus-theme=", 1)[0]
        for variable in ("--ngi-map-ocean-1", "--ngi-map-land-1", "--ngi-map-dot", "--ngi-map-star-alpha"):
            self.assertIn(variable, skin)

    def test_light_theme_gets_a_light_map_plate(self):
        light = self.css.split(':root[data-nexus-theme="clean-light"] #global-intelligence-root{', 1)[1].split("}", 1)[0]
        self.assertIn("--ngi-map-ocean-3:#d9e6f4", light)
        self.assertIn("--ngi-map-star-alpha:0", light)
        self.assertIn("--ngi-map-land-alpha:.82", light)
        # Legacy workspace light themes follow the same plate.
        self.assertIn(':root[data-theme="light"] #global-intelligence-root', self.css)

    def test_canvas_paints_continents_and_follows_the_palette(self):
        for marker in (
            '"--ngi-map-ocean-1"',
            "function readPalette(",
            "const loadPalette = () =>",
            "landTint(dot.x, dot.y, palette)",
            "Mint continent silhouettes under the particle field",
            "const landGradient = layer.createLinearGradient(",
            "palette.landAlpha > 0.01",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.map_js)

    def test_canvas_repaints_when_the_theme_attribute_changes(self):
        for marker in (
            "new MutationObserver((records) => {",
            '["data-nexus-theme", "data-theme", "class", "style"]',
            "const refreshPalette = () =>",
            'document.addEventListener("nexus:theme-change", refreshPalette)',
            "refreshTheme() { return refreshPalette(); }",
            "theme: palette.themeId, isLight: palette.isLight",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.map_js)
        # The node unit suite still passes with the palette helpers exported.
        node = node_binary()
        if not node:
            self.skipTest("Node runtime is not available")
        completed = subprocess.run([node, str(ROOT / "tests" / "test_nexus_command_map.js")], capture_output=True, text=True, timeout=180)
        self.assertEqual(completed.returncode, 0, completed.stderr[:2000])

    def test_theme_palette_helpers_are_exported_for_unit_checks(self):
        self.assertIn("THEME_PALETTE_VARS, DEFAULT_PALETTE, readPalette, currentThemeId, landTint", self.map_js)

    def test_market_pins_are_anchored_to_their_country_outline(self):
        for marker in (
            "const outlineAnchorOf = (code) => {",
            "const localProjectionDelta = (code) => {",
            "const coordinateOf = (code) => {",
            "const anchor = outlineAnchor(code) || { x: 20 + (coordinates[0] + 180) / 360 * 960",
            "The medoid (interior sample closest to the average) stays inside even for",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.js)
        # countries without their own outline inherit a measured projection correction
        self.assertIn("outlineDeltaTable", self.js)
        # the map module anchors countries the same way
        self.assertIn("function countryCenters(countries)", self.map_js)
        self.assertIn("bestRing.reduce((sum, point) => sum + point[0], 0) / bestRing.length", self.map_js)
        smoke = SMOKE.read_text(encoding="utf-8") if SMOKE.is_file() else ""
        self.assertIn("market pins outside their country outline", smoke)

    # ------------------------------------------------- readable map badges ----
    def test_origin_spread_pill_has_no_flag_emoji_and_no_zero_growth(self):
        self.assertIn('<span class="ngi-topic-label-pin" aria-hidden="true"></span>', self.js)
        label_block = self.js.split("const topicLabelsMarkupFromLayout = ({ focus, placements }) => {", 1)[1].split("const platformBadge", 1)[0]
        self.assertNotIn("ngi-topic-label-flag", label_block)
        self.assertIn("Math.abs(velocity) >= 0.5", label_block)
        self.assertIn("ngi-topic-signal", self.js)
        self.assertIn("const isMeaningfulGrowth = (value) =>", self.js)

    def test_trend_chip_keeps_original_and_korean_reading(self):
        chip_block = self.js.split("const topicChipsMarkup = (topics, activeKey) => {", 1)[1].split("const coordinateOf", 1)[0]
        self.assertIn("koreanTrendTitle(topic)", chip_block)
        self.assertIn('class="ngi-topic-original"', chip_block)
        self.assertIn("topicGrowthMarkup(topic, \"\")", chip_block)

    def test_hashtag_hygiene_filters_two_letter_and_blocked_terms(self):
        self.assertIn("const isPublishableTerm = (term) =>", self.js)
        self.assertIn("HASHTAG_NOISE", self.js)
        self.assertIn("HASHTAG_BLOCKED_PATTERN", self.js)
        self.assertIn("isPublishableTerm(token)", self.js)
        self.assertIn("const bubbleCandidates = globalWordStats.filter((word) => word.count >= 2);", self.js)

    def test_callouts_skip_markets_that_already_carry_a_pill(self):
        self.assertIn("const focusMarketCodes = new Set();", self.js)
        self.assertIn(".filter((point) => !focusMarketCodes.has(String(point.code || \"\").toUpperCase()))", self.js)
        self.assertIn("if (calloutMarkets.length >= calloutLimit) return;", self.js)

    # ------------------------------------------------- live translation ------
    def test_dashboard_requests_missing_translations_in_the_background(self):
        for marker in (
            "const translationCache = new Map();",
            "const TRANSLATION_BATCH_SIZE = 25;",
            "const TRANSLATION_TIMEOUT_MS = 5000;",
            "const collectPendingTitles = (data, priorityTitles = []) =>",
            "const applyTitleTranslations = (root) =>",
            "const requestTitleTranslations = (root, data, options = {}) =>",
            "const ensureTitleTranslation = (root, trend) =>",
            "try { controller.abort(); } catch (_) {}",
            "5000",
            "requestTitleTranslations(mapRoot || root, data, {",
            "ensureTitleTranslation(root, trend);",
            "data-ko-mode=\"line\"",
            '"/translate"',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.js)
        # All collected trends are queued: the pending-title collector has no slice cap.
        pending_block = self.js[self.js.index("const collectPendingTitles = "):self.js.index("const applyTitleTranslations = ")]
        self.assertNotIn("slice(0, 24)", pending_block)
        self.assertNotIn("slice(0, 8)", pending_block)
        self.assertIn("ngi-title-ko", self.css)

    def test_translation_endpoint_and_enrichment_exist(self):
        api = API.read_text(encoding="utf-8")
        self.assertIn('@app.get("/api/hosted/workspaces/{workspace_id}/translate")', api)
        self.assertIn("from hosted_translation import enrich_snapshot as _enrich_translations", api)
        self.assertIn('target must be one of ko, en, ja', api)
        translation = TRANSLATION.read_text(encoding="utf-8")
        for marker in ("def translate_texts(", "def enrich_snapshot(", "_CACHE_TTL_SECONDS", "NEXUS_TRANSLATION_ENABLED", "MAX_BATCH = 25", "ThreadPoolExecutor"):
            with self.subTest(marker=marker):
                self.assertIn(marker, translation)

    def test_translation_labels_are_localized(self):
        dictionaries = parse_locale_dictionaries(self.i18n)
        for source in ("관측 신호 점수", "관측 신호 점수 · 상승률 비교 이력 없음", "관측 시장 수", "비교 가능한 관측 이력 없음"):
            with self.subTest(source=source):
                self.assertTrue(source in dictionaries["en"], f"missing en label: {source}")
                self.assertTrue(source in dictionaries["ja"], f"missing ja label: {source}")

    # ------------------------------------------------------- browser smoke ---
    def test_theme_smoke_is_wired_into_ci(self):
        self.assertTrue(SMOKE.is_file(), "theme smoke script is missing")
        smoke = SMOKE.read_text(encoding="utf-8")
        for marker in ("map-theme-clean-light.png", "map-theme-deep-blue.png", "theme-repaint", "hashtag-hygiene"):
            with self.subTest(marker=marker):
                self.assertIn(marker, smoke)
        workflow = UI_WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("node integration_tests/nexus_map_theme_smoke.mjs", workflow)
        self.assertIn("node integration_tests/nexus_translation_coverage_smoke.mjs", workflow)

    def test_translation_coverage_smoke_covers_rows_past_thirty_and_market_top10(self):
        smoke_path = SMOKE.parent / "nexus_translation_coverage_smoke.mjs"
        self.assertTrue(smoke_path.is_file(), "translation coverage smoke script is missing")
        smoke = smoke_path.read_text(encoding="utf-8")
        for marker in (
            "Reforma tributaria en vivo",
            "ترامب يستخدم الفيتو",
            "Auch US-Senat",
            "data-spread-focus",
            "data-ko-mode",
            "data-market-signals-btn",
            "data-country-spread-row",
            "ngi-trending-item",
            "translation-coverage-vn-top10.png",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, smoke)


if __name__ == "__main__":
    unittest.main()
