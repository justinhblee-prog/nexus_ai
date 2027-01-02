"""Contract checks for the 2026-12-18 revenue-category, KR search/shopping and
publish registration status pass.

1. Revenue filter chips (6 verticals + 전체 + 시사·뉴스 포함 toggle) on the map.
2. Clicking a country shows the "이 나라에서 퍼지는 트렌드 Top" list with a
   revenue category badge, spread countries and a one-click Studio button.
3. KR 검색·쇼핑 source is wired end-to-end (trend_radar -> /intelligence -> UI
   badges + fallback label) and blog-format hand-off reaches the Studio.
4. Naver/Tistory manifest + publish report API exists in local and hosted mode
   and the workspace "승인·배포"/Recent Activity surfaces show channel status.
"""
from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

from tests.js_probe import node_binary
from tests.test_global_intelligence_ui import parse_locale_dictionaries

ROOT = Path(__file__).resolve().parents[1]
GI_JS = ROOT / "frontend" / "global-intelligence.js"
GI_CSS = ROOT / "frontend" / "global-intelligence.css"
I18N_JS = ROOT / "frontend" / "i18n.js"
PUBLISH_JS = ROOT / "frontend" / "publish-status.js"
WORKSPACE = ROOT / "workspace.html"
API = ROOT / "api_server.py"
RADAR = ROOT / "trend_radar.py"
KR_MODULE = ROOT / "kr_search_shopping.py"
TAXONOMY = ROOT / "revenue_taxonomy.py"
INTEL = ROOT / "hosted_intelligence.py"
REST = ROOT / "supabase_rest.py"
MIGRATION = ROOT / "supabase" / "migrations" / "20261218120000_nexus_naver_blog_drafts_publish_reports.sql"


class RevenueCategoryUiContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = GI_JS.read_text(encoding="utf-8")
        cls.css = GI_CSS.read_text(encoding="utf-8")
        cls.html = WORKSPACE.read_text(encoding="utf-8")
        cls.api = API.read_text(encoding="utf-8")
        cls.dictionaries = parse_locale_dictionaries(I18N_JS.read_text(encoding="utf-8"))

    def test_five_shorts_category_chips_and_news_toggle_are_rendered_on_the_map(self):
        for marker in (
            "const REVENUE_CATEGORIES = [",
            "const BLOG_CATEGORIES = [",
            "fashion_beauty", "living_appliance", "ai_tech", "comedy_meme", "kids_pet", "finds_compare",
            'data-revenue-filter data-category-scope=',
            'data-revenue-category=""',
            'data-revenue-category="${esc(item.key)}"',
            'data-revenue-news-toggle aria-pressed',
            "<div class=\"ngi-filter-bar\">${channelFilterMarkup}${revenueFilterMarkup}</div>${topicChipsMarkup(topicFocus, activeTopicKey)}",
            "const revenueFilterMarkup = `",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.js)
        for label in ("AI·테크", "코미디·밈", "리빙·꿀템", "패션·뷰티", "펫·키즈", "시사·뉴스 포함", "리빙·가전", "꿀템 비교"):
            with self.subTest(label=label):
                self.assertIn(f'"{label}"', self.js)
                self.assertIn(label, self.dictionaries["en"])
                self.assertIn(label, self.dictionaries["ja"])
        self.assertNotIn('"푸드·라이프"', self.js)
        self.assertNotIn('"코믹·엔터"', self.js)
        self.assertNotIn('"유아·키즈"', self.js)
        self.assertIn("#global-intelligence-root .ngi-revenue-filter{display:flex", self.css)

    def test_render_filters_by_revenue_category_and_include_news(self):
        for marker in (
            "const includeNews = Boolean(viewOptions.includeNews);",
            "const activeRevenueCategory = String(viewOptions.revenueCategory || \"\");",
            "const newsFilteredTrends = includeNews ? allTrends : allTrends.filter((trend) => !trend.revenue_excluded);",
            "newsFilteredTrends.filter((trend) => categoryKeyOf(trend) === activeRevenueCategory)",
            "root.dataset.ngiRevenueCategory = activeRevenueCategory;",
            "root.dataset.ngiIncludeNews = String(includeNews);",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.js)

    def test_mount_sends_include_news_and_repaints_on_chip_click(self):
        for marker in (
            'if (revenueFilterState.includeNews) url.searchParams.set("include_news", "true");',
            "const revenueFilterState = { revenueCategory: \"\", includeNews: false };",
            "root.__nexusRevenueFilter = (patchState = {}) => {",
            "if (includeNewsChanged) { void load(selectedCode, { skipCache: true, initial: true }); return; }",
            "const cachedSnapshot = forceLiveFetch ? null : readIntelligenceCache(workspaceId);",
            "paint(source, selectedCode);",
            "const source = currentData || sessionGlobalSnapshots.get(workspaceId) || readIntelligenceCache(workspaceId)?.payload || null;",
            "root.__nexusRevenueFilter?.({ category: String(revenueChip.dataset.revenueCategory || \"\") });",
            "const next = root.dataset.ngiIncludeNews !== \"true\";",
            "root.__nexusRevenueFilter?.({ includeNews: next });",
            "render(root, payload, selectTrend, pipeline, region, (nextRegion) => load(nextRegion), fetchNewsEvidence);",
            "render(root, data, selectTrend, pipeline, selection, (nextRegion) => load(nextRegion), fetchEvidence);",
            "root.__nexusViewOptions = {",
            "get revenueCategory() { return revenueFilterState.revenueCategory; }",
            "const viewOptions = (mapRoot && mapRoot.__nexusViewOptions) || root.__nexusViewOptions || {};",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.js)


class CountrySpreadListContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = GI_JS.read_text(encoding="utf-8")
        cls.css = GI_CSS.read_text(encoding="utf-8")

    def test_country_panel_renders_top_spread_list_with_badge_spread_and_studio(self):
        for marker in (
            'data-country-spread-list aria-label="${esc(tr("이 나라에서 퍼지는 트렌드"))}"',
            '${esc(tr("이 나라에서 퍼지는 트렌드 Top"))}',
            "data-country-spread-row",
            "ngi-spread-countries",
            "entry.spreadRegions.add(code)",
            "regions.filter((code) => code !== selectedRegion).forEach((code) => entry.spreadRegions.add(code));",
            'data-revenue-badge="${esc(meta.key)}">${esc(meta.emoji)} ${esc(tr(meta.label))}</span>',
            'data-studio-draft="${esc(row.topic)}"',
            'data-studio-region="${esc(selectedRegion)}"',
            'data-studio-format="blog"',
            '${esc(tr("확산 국가"))}',
            '${esc(tr("확산 관측 없음"))}',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.js)
        # top list appears before the KPI grid in the country pane
        self.assertLess(self.js.index("${selectedTrendStudioMarkup}"), self.js.index("${detailKpiMarkup}"))
        self.assertIn("#global-intelligence-root .ngi-market-trends-sns .ngi-market-trend-row{display:grid", self.css)
        self.assertIn("ol.ngi-market-trend-rows", self.css)
        # the country detail rail widens when a market is selected so the spread list stays readable
        self.assertIn('liveSide.classList.toggle("has-detail", Boolean(normalizedRegion))', self.js)
        self.assertIn("#global-intelligence-root .ngi-market-map .ngi-map-layout:has(.ngi-map-side.has-detail)", self.css)
        self.assertIn("#global-intelligence-root .ngi-market-trends-sns .ngi-market-trend-row{grid-template-columns:18px auto minmax(0,1fr)!important", self.css)
        self.assertTrue((ROOT / "integration_tests" / "nexus_revenue_kr_publish_smoke.mjs").exists())

    def test_studio_handoff_carries_blog_format(self):
        self.assertIn('format: studioDraft.dataset.studioFormat || ""', self.js)
        html = WORKSPACE.read_text(encoding="utf-8")
        self.assertIn("const isBlog=String(detail.format||'').trim()==='blog';", html)
        self.assertIn("네이버·티스토리 블로그 글감으로 스튜디오에 불러왔습니다.", html)


class KrSearchShoppingContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = GI_JS.read_text(encoding="utf-8")
        cls.api = API.read_text(encoding="utf-8")
        cls.radar = RADAR.read_text(encoding="utf-8")
        cls.kr = KR_MODULE.read_text(encoding="utf-8")

    def test_kr_search_shopping_source_module_and_radar_wiring(self):
        for marker in (
            "GOOGLE_TRENDS_KR_URL = \"https://trends.google.com/trending/rss?geo=KR\"",
            "def parse_google_trends_kr_rss(",
            "def fetch_live_google_trends_kr(",
            "CURATED_KEYWORDS",
            "경량패딩", "가습기", "비니", "AI안경",
            "curated_fallback=True",
            "source_category",
            "검색·쇼핑",
            "get_kr_search_shopping_snapshot_nonblocking",
            "reset_kr_search_shopping_cache",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.kr)
        for marker in (
            "def fetch_kr_search_shopping_snapshot(",
            "def get_kr_search_shopping_snapshot_nonblocking(",
            "def _apply_kr_search_shopping(",
            "kr_snapshot = _apply_kr_search_shopping(items, source_summary, period_type, now.isoformat())",
            "_source_counts_as_success",
            '"kr_search_shopping": {',
            "kr_snapshot = fetch_kr_search_shopping_snapshot(period_type) or {}",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.radar)

    def test_intelligence_endpoint_merges_kr_source_and_accepts_filters(self):
        for marker in (
            "def _hosted_kr_search_shopping_snapshot() -> dict:",
            "include_news: bool = False, revenue_category: str = \"\",",
            "revenue_category is not a configured revenue category",
            "kr_snapshot = _hosted_kr_search_shopping_snapshot() if selected_region in (\"\", \"KR\") else {}",
            "rows = kr_rows + rows",
            "snapshot = build_intelligence_snapshot(\n            rows, limit=limit, include_news=include_news, revenue_category=selected_revenue,\n        )",
            "snapshot[\"kr_search_shopping\"] = {",
            "\"fallback_active\": bool(kr_snapshot.get(\"fallback_active\", bool(kr_rows))),",
            "\"collection_policy\": kr_snapshot.get(\"collection_policy\"),",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.api)

    def test_frontend_shows_search_shopping_badges_and_source_status(self):
        for marker in (
            "const SEARCH_SHOPPING_PLATFORM = { id: \"search_shopping\", label: tr(\"검색·쇼핑\"), color: \"#5fd0ff\", short: \"SHOP\" };",
            "trend?.kr_search_shopping === true",
            "ngi-blog-badge",
            "ngi-fallback-badge",
            "data-kr-search-shopping-status",
            "data-kr-search-shopping-note",
            "krShoppingStatusMarkup}",
            "String(trend.source_status || \"\").trim().toLowerCase() === \"fallback\"",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.js)


class PublishStatusApiAndUiContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = API.read_text(encoding="utf-8")
        cls.html = WORKSPACE.read_text(encoding="utf-8")
        cls.publish_js = PUBLISH_JS.read_text(encoding="utf-8")
        cls.js = GI_JS.read_text(encoding="utf-8")
        cls.rest = REST.read_text(encoding="utf-8")
        cls.taxonomy = TAXONOMY.read_text(encoding="utf-8")
        cls.intel = INTEL.read_text(encoding="utf-8")

    def test_manifest_and_report_endpoints_exist_for_local_and_hosted_mode(self):
        for marker in (
            '@app.get("/api/naver-blog/manifest")',
            '@app.post("/api/publish/report")',
            '@app.get("/api/publish/report")',
            '@app.post("/api/hosted/workspaces/{workspace_id}/naver-blog/drafts")',
            '@app.get("/api/hosted/workspaces/{workspace_id}/naver-blog/manifest")',
            '@app.post("/api/hosted/workspaces/{workspace_id}/publish/report")',
            '@app.get("/api/hosted/workspaces/{workspace_id}/publish/report")',
            '@app.post("/api/naver-blog/drafts")',
            "def init_publish_tables(db):",
            'NAVER_WATCHER_API_KEY_PATHS = {"/api/naver-blog/manifest", "/api/publish/report"}',
            'WATCHER_API_KEY_PATHS = COUPANG_API_KEY_PATHS | NAVER_WATCHER_API_KEY_PATHS',
            'hosted_watcher_api = path in NAVER_WATCHER_API_KEY_PATHS',
            "def _resolve_hosted_watcher_workspace(request: Request, workspace_id: str = \"\"):",
            "PUBLISH_REPORT_STATUSES = (\"draft_saved\", \"published\", \"uploaded_private\", \"uploaded_unlisted\", \"inbox_delivered\", \"failed\")",
            "NAVER_BLOG_PENDING_STATUSES = (\"pending\", \"queued\", \"ready\", \"draft\", \"approved\")",
            'x-nexus-workspace',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.api)
        for table in ("naver_blog_drafts", "publish_reports"):
            self.assertIn(f'"{table}"', self.rest)
        migration = MIGRATION.read_text(encoding="utf-8")
        for marker in ("public.naver_blog_drafts", "public.publish_reports", "ENABLE ROW LEVEL SECURITY",
                       "publish_reports_editor_insert", "naver_blog_drafts_editor_insert"):
            with self.subTest(marker=marker):
                self.assertIn(marker, migration)

    def test_revenue_taxonomy_and_intelligence_snapshot_contract(self):
        for marker in (
            '"fashion_beauty"', '"living_appliance"', '"ai_tech"',
            '"comedy_meme"', '"kids_pet"', '"food_life"',
            "def classify_revenue_topic(", "def filter_trend_items(", "def revenue_summary(", "def revenue_category_catalog(",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.taxonomy)
        for marker in (
            "def build_intelligence_snapshot(\n    rows: Iterable[dict[str, Any]],\n    *,\n    limit: int = 100,\n    include_news: bool = False,\n    revenue_category: str = \"\",\n)",
            "excluded_news = [item for item in normalized_trends if item.get(\"revenue_excluded\")]",
            "\"revenue_categories\": revenue_category_catalog(),",
            "\"revenue_summary\": revenue_summary(trends),",
            "\"excluded_news_count\": len(excluded_news),",
            "\"selected_revenue_category\": selected_category or None,",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.intel)

    def test_workspace_publishing_view_and_recent_activity_show_registration_status(self):
        for marker in (
            '<script src="/frontend/publish-status.js"></script>',
            'id="publish-report-panel"',
            'id="publish-report-list"',
            'id="naver-blog-queue-register"',
            'id="naver-blog-export-queue-register"',
            "function renderPublishReports(){",
            "async function refreshPublishReports(){",
            "async function registerNaverBlogDraft(){",
            "window.NexusPublishStatus.renderInto(host,reports,data.publishTotals)",
            "api('/api/hosted/workspaces/'+id+'/publish/report')",
            "node.__nexusPublishReports=data.publishReports||[];",
            "data.publishReports=publishReports;",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.html)
        for marker in (
            "const publishReports = (Array.isArray(pipeline.publishReports) ? pipeline.publishReports : ((mapRoot && Array.isArray(mapRoot.__nexusPublishReports)) ? mapRoot.__nexusPublishReports : (Array.isArray(root.__nexusPublishReports) ? root.__nexusPublishReports : [])))",
            "data-publish-report-status=\"${esc(status)}\"",
            "data-publish-report-summary",
            "publishStatusLabel(status)",
            "publishChannelLabel(report.channel)",
            "${esc(tr(\"에디터 열기\"))} ↗",
            "const activityRows = jobActivityRows + publishActivityRows;",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.js)
        for marker in (
            "global.NexusPublishStatus = api",
            "function buildDraftPayload(pkg, options)",
            "function registerDraft(options)",
            "function renderInto(container, reports, serverTotals)",
            "/api/hosted/workspaces/\" + workspaceId + \"/naver-blog/drafts\"",
            "/api/hosted/workspaces/\" + workspaceId + \"/publish/report?limit=50\"",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.publish_js)

    def test_publish_status_node_unit_suite_passes(self):
        node = node_binary()
        if not node:
            self.skipTest("Node runtime is not available")
        completed = subprocess.run(
            [node, str(ROOT / "tests" / "test_publish_status.js")],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr[:2000])
        self.assertIn("NEXUS_PUBLISH_STATUS: all checks passed", completed.stdout)


if __name__ == "__main__":
    unittest.main()
