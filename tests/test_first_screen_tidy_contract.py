"""Contract checks for the 2026-12-21 first-screen tidy and bug fixes.

1. 01 발견 first screen is compressed to the map + Top Markets rail:
   - secondary header controls (theme, layout, language, sample preview) fold into
     the ⚙ header popover
   - the duplicate STEP 01/05 eyebrow and dashboard flow strip are removed
   - KPI chips lose the delta % noise and stay on one slim line
   - the full feed, monetisation cards and job/activity panels live in sub tabs
   - trend rows/cards keep only platform + category + one monetisation icon
   - Recent Activity titles are deduplicated
2. Blog editor document keys stay on the original topic id after a queued draft is
   merged as item.blogId; legacy keys migrate and the server doc path is unchanged.
3. API requests read the live session access token at request time (no stale header).
4. Approval preview renders block-editor {{image:img_n}} placeholders as images at
   their own position instead of printing the raw token.
"""
from __future__ import annotations

import json
import re
import subprocess
import unittest
from pathlib import Path

from tests.js_probe import node_binary

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT / "workspace.html"
GI_JS = ROOT / "frontend" / "global-intelligence.js"
SHELL_JS = ROOT / "frontend" / "nexus-shell.js"
BLOG_BLOCKS_JS = ROOT / "frontend" / "nexus-blog-blocks.js"
PREVIEW_JS = ROOT / "frontend" / "approval-preview.js"
CLICK_FEEDBACK_JS = ROOT / "frontend" / "nexus-click-feedback.js"
I18N_JS = ROOT / "frontend" / "i18n.js"


class FirstScreenTidyContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = WORKSPACE.read_text(encoding="utf-8")
        cls.js = GI_JS.read_text(encoding="utf-8")
        cls.shell = SHELL_JS.read_text(encoding="utf-8")
        cls.i18n = I18N_JS.read_text(encoding="utf-8")

    def test_secondary_header_controls_fold_into_the_gear_popover(self):
        header = self.html.split('<header class="top">', 1)[1].split("</header>", 1)[0]
        for marker in ('id="header-more"', 'id="header-tools"', 'data-header-tools-close', 'id="header-layout"', 'id="header-locale"', 'id="sample-toggle"', 'theme-switcher'):
            self.assertIn(marker, header)
        self.assertIn("function setHeaderToolsOpen(open)", self.html)
        self.assertIn("class=\"header-tools\" id=\"header-tools\" role=\"group\" aria-label=\"화면 도구\" hidden", header)
        self.assertIn("node.closest('#header-more')", self.html)
        self.assertIn("$('settings-shortcut').onclick=()=>{setHeaderToolsOpen(false);go('settings')};", self.html)

    def test_step_duplication_and_dashboard_flow_strip_are_removed(self):
        self.assertIn("if (eyebrow) eyebrow.textContent = t[2];", self.shell)
        self.assertNotIn("'STEP ' + t[0] + ' / 05'", self.shell)
        self.assertIn("if(view==='dashboard'){node.hidden=true;node.innerHTML='';return}", self.html)

    def test_kpi_chips_drop_delta_noise_and_stay_compact(self):
        for series in ("signals", "markets", "sources", "coverage"):
            self.assertNotIn(f"kpiDeltaMarkup(kpiSparkSeries.{series})", self.js)
        self.assertIn("#global-intelligence-root .ngi-kpi-card .ngi-kpi-delta{display:none!important}", self.html)
        self.assertIn("height:26px!important", self.html)
        self.assertIn("flex:0 0 auto!important;width:auto!important;height:26px!important", self.html)
        # "body " matches dashboard-v4 specificity so the compact flex row wins
        self.assertIn("body #global-intelligence-root .ngi-kpis{display:flex!important", self.html)

    def test_sub_tabs_hold_feed_monetisation_and_ops_below_the_map(self):
        for marker in (
            'class="ngi-subtabs${ngiMoreOpen ? " is-more-open" : ""}" role="tablist"',
            'data-ngi-more',
            'ngiTabAttrs("map")',
            'ngiTabAttrs("feed")',
            'ngiTabAttrs("trending")',
            'ngiTabAttrs("ops")',
            'const ngiTabAttrs = (key) => `data-ngi-tab="${key}"',
            'ngiPaneAttrs("map")',
            'ngiPaneAttrs("feed")',
            'ngiPaneAttrs("trending")',
            'ngiPaneAttrs("ops")',
            "root.__nexusSetTab = (tab) => {",
            "const ngiTabButton = event.target.closest(\"button[data-ngi-tab]\");",
        ):
            self.assertIn(marker, self.js)
        self.assertIn("#global-intelligence-root [data-ngi-pane][hidden]{display:none!important}", self.html)
        self.assertIn("body #global-intelligence-root .ngi-ops-row{display:block!important}", self.html)
        self.assertIn("root.__nexusSetTab?.(\"trending\");", self.js)
        # pipeline overview bar is off the 01 map rail; the full pipeline sits in 작업·활동
        self.assertIn("#global-intelligence-root .ngi-market-map .ngi-map-side>[data-pipeline-overview]{display:none!important}", self.html)

    def test_trend_rows_use_compact_chips_and_activity_dedupes_titles(self):
        self.assertIn("const compactTrendChipsMarkup = (trend, platform) => {", self.js)
        self.assertIn("${compactTrendChipsMarkup(trend, platform)}", self.js)
        self.assertNotIn("isMonetizableTrend(trend) ? `<p class=\"ngi-trending-opportunity\">", self.js)
        self.assertIn('class="ngi-trend-chip is-category"', self.js)
        self.assertIn('class="ngi-trend-chip is-fit"', self.js)
        self.assertIn("const seenActivityTitles = new Set();", self.js)
        self.assertIn("const activityIsUnique = (value) => {", self.js)
        self.assertEqual(self.js.count("activityIsUnique("), 3)

    def test_new_tab_labels_have_english_and_japanese_translations(self):
        match = re.search(r"const dictionaries=(\{.*?\});", self.i18n, re.S)
        dictionaries = json.loads(match.group(1))
        for locale, raw_key, raw_value in re.findall(r'dictionaries\.(en|ja)\[("(?:[^"\\]|\\.)*")\]\s*=\s*("(?:[^"\\]|\\.)*")\s*;', self.i18n):
            dictionaries[locale][json.loads(raw_key)] = json.loads(raw_value)
        for key in ("지도 보기", "전체 목록", "작업·활동", "01 발견 보기 전환"):
            self.assertIn(key, dictionaries["en"])
            self.assertIn(key, dictionaries["ja"])
        self.assertEqual(set(dictionaries["en"]), set(dictionaries["ja"]))


class EditorAndAuthFixContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = WORKSPACE.read_text(encoding="utf-8")
        cls.blog = BLOG_BLOCKS_JS.read_text(encoding="utf-8")
        cls.preview = PREVIEW_JS.read_text(encoding="utf-8")
        cls.feedback = CLICK_FEEDBACK_JS.read_text(encoding="utf-8")

    def test_blog_editor_keeps_one_canonical_topic_document_key(self):
        for marker in (
            'function stripChannelSuffix(value) { return String(value || "").replace(/:(naver_blog|tistory)$/i, ""); }',
            "function baseDocId(item)",
            "if (fromId.indexOf(\"t:\") === 0) return fromId;",
            "function storeKey(item) { return \"nexus-blog-blocks:\" + baseDocId(item); }",
            "function legacyStoreKeys(item)",
            "function readSavedDoc(key)",
            "function docKey(item) { return String(baseDocId(item) || \"blog\")",
        ):
            self.assertIn(marker, self.blog)
        # legacy migration + server pull both resolve through the canonical key
        self.assertIn("window.localStorage.setItem(key, JSON.stringify(saved))", self.blog)
        self.assertIn("if (!info.dirty && (Date.parse(d.updated_at) || 0) > (Date.parse(doc.saved_at) || 0))", self.blog)

    def test_api_reads_the_live_session_token_each_request(self):
        self.assertIn("let headers={get Authorization(){return 'Bearer '+((session&&session.access_token)||'')}};", self.html)
        self.assertNotIn("let headers={Authorization:'Bearer '+session.access_token};", self.html)
        self.assertIn("headers:{...headers,...(requestOptions.headers||{})}", self.html)
        # out-of-click background failures no longer pop an unasked generic toast
        self.assertIn("Date.now() - lastClick.at < 4000", self.feedback)

    def test_approval_preview_renders_image_placeholders_in_place(self):
        for marker in (
            "function renderBodyLines(bodyLines, renderPlaceholder)",
            "var placeholderOnly = /^\\{\\{\\s*image:([A-Za-z0-9_]+)\\s*\\}\\}$/i;",
            "function placeholderFigure(image)",
            "function placeholderImageMarkup(placeholder)",
            "var remainingImages = images.filter(function (image) { return usedImages.indexOf(image) < 0; });",
            "placeholder: clean(image.placeholder || '')",
        ):
            self.assertIn(marker, self.preview)

    def test_node_editor_regression_suites_pass(self):
        node = node_binary()
        if not node:
            self.skipTest("Node runtime is not available")
        for script in ("tests/test_approval_preview.js", "tests/test_blog_blocks.js", "tests/test_production_board.js"):
            with self.subTest(script=script):
                completed = subprocess.run([node, str(ROOT / script)], capture_output=True, text=True, timeout=120)
                self.assertEqual(completed.returncode, 0, completed.stderr[:2000])


if __name__ == "__main__":
    unittest.main()
