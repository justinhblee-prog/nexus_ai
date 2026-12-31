"""Release contract for the 2026-12-17 workspace brief.

Four selectable visual themes, five core menus in work order, the NEXUS ↔ AI
Studio bridge and the Naver Blog SEO package, plus the compatibility promises
that keep the earlier fixed-theme and eight-view contracts working.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT / "workspace.html"
BRIDGE = ROOT / "frontend" / "ai-studio-bridge.js"
NAVER = ROOT / "frontend" / "naver-blog-package.js"


class ReleaseThemeMenuContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = WORKSPACE.read_text(encoding="utf-8")
        cls.bridge = BRIDGE.read_text(encoding="utf-8")
        cls.naver = NAVER.read_text(encoding="utf-8")

    # ---------------------------------------------------------------- themes
    def test_four_themes_with_the_brief_palettes(self):
        for theme in ("modern-dark", "clean-light", "warm-amber", "deep-blue"):
            self.assertIn(f'data-theme-choice="\'+t[0]+\'"', self.html)
            self.assertIn(f':root[data-nexus-theme="{theme}"]', self.html)
        self.assertIn("const themeChoices=[['modern-dark','모던 다크'],['clean-light','클린 라이트'],['warm-amber','웜 앰버'],['deep-blue','딥 블루']];", self.html)
        self.assertIn("--bg:#121417;--panel:#1a1d23", self.html)
        self.assertIn("--bg:#f8fafc;--panel:#ffffff", self.html)
        self.assertIn("--accent:#4f46e5", self.html)
        self.assertIn("--accent:#f0b23f", self.html)

    def test_default_theme_is_clean_light_and_survives_reload(self):
        self.assertIn('var allowed=["modern-dark","clean-light","warm-amber","deep-blue"],theme="clean-light"', self.html)
        self.assertIn("localStorage.setItem(themeStorageKey,next)", self.html)
        self.assertIn("const themeStorageKey='nexus-theme'", self.html)
        self.assertIn("document.documentElement.dataset.nexusTheme=next", self.html)
        # the boot script, the current-theme fallback and the switcher all default to clean-light (UUPM analytics light, chosen 2026-12-20)
        self.assertIn(")?stored:'clean-light'}", self.html)
        self.assertIn("themeChoices.some(choice=>choice[0]===name)?name:'clean-light'", self.html)

    def test_theme_switcher_is_a_click_target_in_the_top_bar(self):
        header = self.html.split('<header class="top">', 1)[1].split("</header>", 1)[0]
        self.assertIn("theme-switcher", header)
        self.assertIn("data-theme-choice", header)
        self.assertIn('aria-pressed="false"', header)
        self.assertNotIn('id="header-theme"', self.html)

    def test_layout_presets_stay_independent_from_the_visual_theme(self):
        self.assertIn("document.documentElement.dataset.layout=layout", self.html)
        self.assertIn("document.documentElement.dataset.theme='nexus'", self.html)
        for layout in ("intelligence", "creator", "global", "operations"):
            self.assertIn(f'data-layout-choice="{layout}"', self.html)

    # ----------------------------------------------------------------- menus
    def test_five_core_menus_in_work_order(self):
        """Sidebar follows the blueprint workflow: 발견 → 제작 → 검토·승인 → 게시 → 성과, with 관리 separate."""
        self.assertIn("const menuGroups=[['intelligence','◎','발견','dashboard'],['studio','✦','제작','studio'],['approve','✓','검토·승인','review'],['publish','↗','게시','publishing'],['insights','◫','성과','analytics']];", self.html)
        self.assertIn("const navSubViews=[['discovery','국가·소스별 탐색','intelligence'],['operations','운영·자동화','setup'],['settings','워크스페이스 설정','setup']];", self.html)
        self.assertIn("const viewGroup={dashboard:'intelligence',discovery:'intelligence',studio:'studio',review:'approve',publishing:'publish',analytics:'insights',operations:'setup',settings:'setup'};", self.html)
        self.assertIn('<span class="nav-flow-label" aria-hidden="true">업무 흐름</span>', self.html)
        self.assertIn('<div class="nav-sub nav-sub-admin" role="group" aria-label="관리 메뉴"><span class="nav-sub-label">관리</span>', self.html)
        self.assertIn("navSubViews.filter(v=>v[2]===g[0])", self.html)
        self.assertNotIn("빠른 이동", self.html)
        for view in ("dashboard", "discovery", "studio", "review", "publishing", "analytics", "operations", "settings"):
            self.assertIn(f'id="view-{view}"', self.html)

    def test_legacy_view_list_and_settings_label_survive(self):
        self.assertIn("['settings','☷','워크스페이스 설정']", self.html)
        self.assertIn("const menus=[['dashboard','▦','글로벌 인텔리전스']", self.html)
        self.assertIn("function go(name){", self.html)
        self.assertIn("document.querySelectorAll('[data-view]').forEach(b=>b.classList.toggle('active',b.dataset.view===name))", self.html)

    def test_sub_screen_tabs_cover_multi_screen_menus(self):
        self.assertIn("const groupTabs={intelligence:[['dashboard','확산 지도'],['discovery','국가별 탐색']],setup:[['settings','워크스페이스 설정'],['operations','운영·자동화']]};", self.html)
        self.assertNotIn("['publishing','게시·등록']],setup:[['settings','워크스페이스 설정'],['operations','운영·자동화']]};", self.html)
        self.assertIn("function renderViewTabs(){", self.html)
        self.assertIn("view-tabs", self.html)

    def test_header_wraps_between_1024_and_1240_pixels(self):
        self.assertIn("@media(min-width:981px) and (max-width:1240px){", self.html)
        self.assertIn(":root[data-layout] .top-modes{order:3;flex:1 1 100%;width:100%;justify-content:flex-start;justify-self:auto}", self.html)
        self.assertIn(":root[data-layout] .top-title{flex:0 1 auto;max-width:210px}", self.html)

    # ------------------------------------------------- release shell (3-layer fix)
    def test_one_line_header_hides_the_duplicated_menu_layers(self):
        """The retired mode row and the per-view tab strip must never render again."""
        self.assertIn(":root[data-layout] .top-modes{display:none!important}", self.html)
        self.assertIn(":root[data-layout] .view-tabs{display:none!important}", self.html)
        self.assertIn(":root[data-layout] .top{flex-wrap:nowrap!important", self.html)
        self.assertIn(":root[data-layout] .top-title{display:grid!important", self.html)

    def test_left_rail_and_right_country_panel_survive_the_unfolded_fold_width(self):
        self.assertIn("@media(min-width:761px){", self.html)
        self.assertIn(':root[data-layout="intelligence"] .app{grid-template-columns:236px minmax(0,1fr)!important', self.html)
        self.assertIn(":root[data-layout=\"intelligence\"] .sidebar{grid-column:1!important;grid-row:1/span 2!important", self.html)
        self.assertIn("#global-intelligence-root .ngi-market-map .ngi-map-layout{grid-template-columns:minmax(0,1fr) minmax(276px,26%)!important", self.html)
        self.assertIn("#global-intelligence-root .ngi-market-map .ngi-map-layout{grid-template-columns:minmax(0,1fr) minmax(232px,30%)!important", self.html)
        # the unfolded Fold7 (~900px) keeps a 248-260px country rail beside the map
        self.assertIn("#global-intelligence-root .ngi-market-map .ngi-map-layout{grid-template-columns:minmax(0,1fr) minmax(248px,260px)!important", self.html)
        self.assertIn("#global-intelligence-root .ngi-market-map .ngi-map-detail{height:auto!important", self.html)
        # the frame matches the 2:1 world map so the drawing fills it edge to edge
        self.assertIn("#global-intelligence-root .ngi-market-map .ngi-map-frame{height:auto!important;min-height:0!important;aspect-ratio:2/1!important", self.html)

    # ------------------------------------------------------ reuse cache + loader
    def test_workspace_snapshot_is_reused_before_it_expires(self):
        for marker in (
            "nexus-workspace-data:v1:",
            "WORKPSACE_CACHE_TTL_MS=5*60*1000",
            "WORKSPACE_CACHE_MAX_CHARS=1500000",
            "readWorkspaceDataCache",
            "writeWorkspaceDataCache(data)",
            "hydrateWorkspaceCache",
            "const bootPaint=await hydrateWorkspaceCache();",
            "async function refreshWorkspaceDataInBackground(){",
            "allowNetworkOverlay(false);",
            "const REQUEST_TIMEOUT_MS=30000;",
            "scheduleLoadRecovery",
            "setTopRefreshBusy",
        ):
            self.assertIn(marker, self.html)
        # every write action still reads the server again
        self.assertIn("$('refresh').onclick=load;", self.html)
        self.assertIn("function go(name){", self.html)

    def test_repeat_visits_do_not_refetch_governance_or_accounts(self):
        self.assertIn("if(!force&&cacheKey===approvalGovernanceCacheKey&&Date.now()-approvalGovernanceCacheAt<60000)return", self.html)
        self.assertIn("if(!force&&workspaceId===socialAccountsCacheKey&&Date.now()-socialAccountsCacheAt<60000", self.html)

    def test_centred_loading_overlay_replaces_the_thin_top_strip(self):
        self.assertIn('id="nexus-network-loading"', self.html)
        self.assertIn('class="nexus-loading-card"', self.html)
        self.assertIn('class="nexus-loading-spinner"', self.html)
        self.assertIn("@keyframes nexus-overlay-spin", self.html)
        self.assertIn("#nexus-network-loading{justify-content:center!important;align-items:center!important;inset:0!important", self.html)
        self.assertIn("@media(prefers-reduced-motion:reduce){#nexus-network-loading .nexus-loading-spinner{animation:none", self.html)

    # ------------------------------------------------------------- AI Studio
    def test_ai_studio_bridge_module_contract(self):
        for marker in (
            "global.NEXUS_AI_STUDIO",
            "var LIVE_BASE_URL = 'https://ai-studio-api-qokk.onrender.com'",
            "var LOCAL_BASE_URL = 'http://127.0.0.1:8000'",
            "var DEFAULT_BASE_URL = LIVE_BASE_URL",
            "RECOMMENDED_BASE_URLS",
            "var HEALTH_PATHS = ['/health', '/api/health']",
            "'/v1/assets'",
            "'/v1/generation-jobs'",
            "'/v1/workspaces'",
            "function buildGenerationJob",
            "function sampleAssets",
            "function checkHealth",
        ):
            self.assertIn(marker, self.bridge)
        self.assertIn('<script src="/frontend/ai-studio-bridge.js"></script>', self.html)

    def test_ai_studio_settings_and_studio_panel(self):
        for element in (
            'id="ai-studio-url"', 'id="ai-studio-token"', 'id="ai-studio-test"',
            'id="ai-studio-save"', 'id="ai-studio-reset"', 'id="ai-studio-health"',
            'id="ai-studio-panel"', 'id="ai-studio-workspace"', 'id="ai-studio-model-url"',
            'id="ai-studio-garment-url"', 'id="ai-studio-generate"', 'id="ai-studio-assets"',
            'id="ai-studio-jobs"', 'id="ai-studio-sample"', 'id="ai-studio-bridge-state"',
            'data-ai-studio-preset="live"', 'data-ai-studio-preset="local"',
        ):
            self.assertIn(element, self.html)
        self.assertIn("async function testAiStudioConnection(", self.html)
        self.assertIn("async function loadAiStudioAssets(", self.html)
        self.assertIn("async function requestAiStudioGeneration(", self.html)

    def test_ai_studio_secrets_and_fallbacks_are_handled(self):
        # the access token stays in this browser session, never in persistent storage
        self.assertIn("sessionStorage", self.bridge)
        self.assertIn("function readConfig(storages)", self.bridge)
        self.assertIn("function clearConfig(storages)", self.bridge)
        self.assertIn("AI Studio 액세스 토큰", self.bridge)
        # unconnected servers keep working through a sample preview
        self.assertIn("function showAiStudioSample(){", self.html)
        self.assertIn("SAMPLE · 실제 자산 아님", self.html)

    # --------------------------------------------------------- Naver package
    def test_naver_blog_package_module_contract(self):
        for marker in (
            "global.NEXUS_NAVER_BLOG",
            "var MAX_TITLE_LENGTH = 32",
            "function build(",
            "function toMarkdown(",
            "function toHtml(",
            "function toPlainText(",
            "hashtags",
            "image_plan",
            "var AFFILIATE_PLATFORMS = {",
            "var COUPANG_DISCLOSURE = '이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.'",
            "var AI_VIRTUAL_PERSON_NOTICE = '광고, 인공지능(AI)을 기반으로 생성된 가상인물이 포함된 게시물입니다.'",
            "var AI_VIRTUAL_PERSON_LABEL = '광고, 가상 인물'",
            "'이 포스팅은 무신사 큐레이터 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.'",
            "function normalizeAffiliate(",
            "function validateAffiliateUrl(",
            "function disclosureFor(",
            "affiliate-disclosure",
            "rel=\"sponsored nofollow noopener\"",
        ):
            self.assertIn(marker, self.naver)
        self.assertIn('<script src="/frontend/naver-blog-package.js"></script>', self.html)

    def test_naver_blog_panel_and_export_surfaces(self):
        for element in (
            'id="naver-blog-panel"', 'id="naver-blog-generate"', 'id="naver-blog-result"',
            'id="naver-blog-copy"', 'id="naver-blog-markdown"', 'id="naver-blog-html"',
            'id="naver-blog-export"', 'id="naver-blog-export-copy"',
            'id="naver-blog-export-markdown"', 'id="naver-blog-export-html"',
            'id="naver-blog-affiliate-platform"', 'id="naver-blog-affiliate-url"',
            'id="naver-blog-affiliate-custom"', 'id="naver-blog-affiliate-custom-field"',
            'id="naver-blog-affiliate-preview"',
            'id="naver-blog-disclosure-copy"', 'id="naver-blog-export-disclosure-copy"',
            '<option value="none">없음</option><option value="coupang">쿠팡 파트너스</option>'
            '<option value="musinsa">무신사 큐레이터</option><option value="custom">직접 입력</option>',
        ):
            self.assertIn(element, self.html)
        self.assertIn("function generateNaverBlogPackage(options){", self.html)
        self.assertIn("function naverAffiliateInput(){", self.html)
        self.assertIn("function refreshNaverAffiliatePreview(){", self.html)
        self.assertIn("async function copyNaverDisclosure(){", self.html)
        self.assertIn("async function copyTextToClipboard(", self.html)
        self.assertIn("function downloadNaverBlogPackage(kind){", self.html)
        # export must stay a download/copy action, never an automatic publish
        self.assertIn("네이버에는 직접 붙여넣기만 하며 자동 게시하지 않습니다", self.html)

    def test_naver_package_uses_selected_trend_and_studio_material(self):
        self.assertIn("function naverBlogSource(){", self.html)
        self.assertIn("selectedTrendContext", self.html)
        self.assertIn("$('studio-script')?.value", self.html)
        self.assertIn("aiStudioState.assets", self.html)
        self.assertIn("affiliate:naverAffiliateInput()", self.html)

    def test_no_workflow_file_reference_was_added(self):
        self.assertFalse(re.search(r"\.github/workflows", self.html))


if __name__ == "__main__":
    unittest.main()
