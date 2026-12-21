/*
 * NEXUS 02–05 Console v3 smoke (2026-12-20)
 *
 * Verifies the redesigned Studio / Review / Analytics / Settings consoles at
 * 1920×1080, 1440×900 and 390×844 with mocked workspace APIs:
 *  - 02 Studio: format chooser (blog vs shorts) switches the workbench panels
 *    without overflow; blog package vs NLE timeline visibility.
 *  - 03 Review: queue command bar counts, unified video/blog cards, filter tabs.
 *  - 04 Analytics: channel data-availability matrix (YouTube OAuth real-time +
 *    manual channels publish-history only), publish report and external links.
 *  - 05 Settings: console summary chips, rules card, capability badges, and
 *    platform cards ordered connected → manual → coming soon.
 * Screenshots: artifacts/nexus-console-v3-<viewport>-<menu>.png
 */
import { chromium } from "playwright";
import { mkdirSync } from "node:fs";

const OUT_DIR = process.env.NEXUS_SCREENSHOT_DIR || "artifacts";
mkdirSync(OUT_DIR, { recursive: true });
const PORT = process.env.NEXUS_PORT || "4173";
const BASE = `http://127.0.0.1:${PORT}/workspace.html`;
const assert = (cond, msg) => { if (!cond) throw new Error(msg); };

const workspaceId = "wsp_88888888-8888-4888-8888-888888888888";
const userId = "11111111-1111-4111-8111-111111111111";

const trendRows = [
  { topic: "가습기 추천 TOP3 비교", country_code: "KR", category: "living", source: "YouTube", source_name: "YouTube", source_url: "https://www.youtube.com/watch?v=abc123", source_score: 92, source_rank: 2, source_status: "success", observed_at: "2026-12-19T10:20:00Z", velocity_pct: 48, velocity_verified: true, revenue_category: "living_appliance", revenue_category_label: "리빙·꿀템", revenue_category_emoji: "🏠", affiliate_fit: true, shorts_fit: true, recommended_format: "both", recommended_format_label: "블로그 제휴 + 쇼츠 바이럴", opportunity_reason: "구매 의도(가습기) → 블로그 제휴 비교·추천에 적합 / 숏폼 신호(추천) → 첫 2초 후킹 쇼츠에 적합" },
  { topic: "경량패딩 추천", country_code: "KR", category: "fashion", source: "Google Trends KR", source_url: "https://trends.google.com/trending?geo=KR", source_score: 88, source_rank: 1, source_status: "success", observed_at: "2026-12-19T09:00:00Z", revenue_category: "fashion_beauty", revenue_category_label: "패션·뷰티", revenue_category_emoji: "👗", affiliate_fit: true, shorts_fit: true, kr_search_shopping: true, recommended_format: "both" }
];
const coverage = [
  { region: "KR", name: "대한민국", coverage_status: "observed", signal_count: 2, fresh_signal_count: 2, observation_count: 6, successful_source_count: 2, configured_source_count: 2, latest_observed_at: "2026-12-19T10:20:00Z" }
];
const intelligence = {
  as_of: "2026-12-19T10:20:00Z", trends: trendRows, country_coverage: coverage,
  global_summary: { configured_market_count: 46, observed_market_count: 1, display_market_count: 1, observed_signal_count: 2, display_signal_count: 2, observed_source_count: 2, display_source_count: 2, coverage_pct: 2.2, display_coverage_pct: 2.2, fresh_observed_market_count: 1, stale_only_market_count: 0 },
  cross_market_topics: [], cross_language_topics: [], relationships: [], category_summary: [], global_timeseries: [], market_timeseries: [],
  scan: { status: "success", item_count: 2, completed_at: "2026-12-19T10:20:00Z" }, fallback_scan: null, fallback_scanned_regions: [], fallback_regions: []
};

const channelRows = [
  { channel_id: "chn-yt-oauth", platform: "youtube", provider_channel_id: "UC_yt", display_name: "JTRENDS", persona: "OAuth", is_active: true, connection_mode: "oauth", manual_registered: false, selectable_for_jobs: true },
  { connection_id: "manual-tiktok", channel_id: "manual-tiktok", platform: "tiktok", provider_channel_id: "@jtrends23", display_name: "JTRENDS", persona: "수동 등록", is_active: true, connection_mode: "manual", manual_registered: true, handle: "jtrends23", profile_url: "https://www.tiktok.com/@jtrends23", status_label: "수동 등록 · 직접 발행", publish_mode: "direct_publish" },
  { connection_id: "manual-yt", channel_id: "manual-yt", platform: "youtube", provider_channel_id: "@jtrends_kr", display_name: "JTRENDS", persona: "수동 등록", is_active: true, connection_mode: "manual", manual_registered: true, handle: "jtrends_kr", profile_url: "https://www.youtube.com/@jtrends_kr", status_label: "수동 등록 · 자동 업로드는 OAuth 연결 필요" },
  { connection_id: "manual-tistory", channel_id: "manual-tistory", platform: "tistory", provider_channel_id: "jtrends", display_name: "JTRENDS", persona: "수동 등록", is_active: true, connection_mode: "manual", manual_registered: true, handle: "jtrends", profile_url: "https://jtrends.tistory.com/", status_label: "수동 등록 · 워처/직접 발행" },
  { connection_id: "manual-naver", channel_id: "manual-naver", platform: "naver_blog", provider_channel_id: "jtrends", display_name: "JTRENDS 라이프 큐레이션", persona: "수동 등록", is_active: true, connection_mode: "manual", manual_registered: true, handle: "jtrends", profile_url: "https://blog.naver.com/jtrends", status_label: "수동 등록 · 워처/직접 발행" },
  { connection_id: "manual-ig", channel_id: "manual-ig", platform: "instagram", provider_channel_id: "@jtrends.g", display_name: "JTRENDS", persona: "수동 등록", is_active: true, connection_mode: "manual", manual_registered: true, handle: "jtrends.g", profile_url: "https://www.instagram.com/jtrends.g/", status_label: "수동 등록 · 직접 발행" }
];
const jobs = [
  { job_id: "job-1", channel_id: "chn-yt-oauth", topic: "가습기 추천", title: "경량패딩 3초 비교", script: "[후킹 · 0~2초]\n화면: 경량패딩 클로즈업\n자막: 지금 이게 난리 났어요\n\n[장면 1 · 3~9초]\n핵심 포인트 3컷", stage: "review_pending", approval_status: "pending", privacy_status: "private", has_preview: true, created_at: "2026-12-20T03:00:00Z", updated_at: "2026-12-20T03:00:00Z" },
  { job_id: "job-2", channel_id: "chn-yt-oauth", topic: "캠핑 난로", title: "겨울 캠핑 난로 비교", script: "3종 비교", stage: "published", approval_status: "approved", privacy_status: "private", created_at: "2026-12-19T05:00:00Z" },
  { job_id: "job-3", channel_id: "chn-yt-oauth", topic: "무신사", title: "무신사 겨울 스타일링", script: "스타일링", stage: "cancelled", approval_status: "rejected", privacy_status: "private", created_at: "2026-12-18T05:00:00Z" }
];
const blogDrafts = [
  { post_id: "post-1", channel: "naver_blog", title: "가습기 추천 TOP3 비교 — 가성비·저소음 완벽 정리", markdown: "## 가습기 고르는 기준\n\n용량과 소음, 물통 크기를 먼저 비교합니다. 무선 가습기 A, 대용량 가습기 B, 초음파 가습기 C를 실제 스펙으로 비교했어요.", status: "pending", created_at: "2026-12-20T02:00:00Z", updated_at: "2026-12-20T02:00:00Z", scheduled_at: "2026-12-20T09:00", affiliate: { platform: "coupang" } }
];
const analytics = {
  status: "connected", period_days: 28, period_start: "2026-11-21", period_end: "2026-12-18",
  views: 0, watch_minutes: 0, engagement_rate: null, likes: 0, comments: 0, shares: 0, subscribers_gained: 0, subscribers_lost: 0, subscriber_count: 0,
  source: "YouTube Analytics API · saved snapshot", updated_at: "2026-12-20T04:10:00Z",
  channels: [{ channel_id: "chn-yt-oauth", display_name: "JTRENDS", status: "connected", views: 0, watch_minutes: 0, subscriber_count: 0 }],
  note: "최근 12시간 이내 저장된 실제 YouTube Analytics API 스냅샷입니다. 새로고침을 누르면 최신 데이터를 다시 조회합니다."
};
const publishReports = {
  items: [
    { report_id: "r1", post_id: "post-old-1", channel: "naver_blog", status: "published", title: "가습기 비교 가이드", editor_url: "https://blog.naver.com/jtrends/223123456789", saved_at: "2026-12-19T01:30:00Z", error: "", created_at: "2026-12-19T01:30:00Z" },
    { report_id: "r2", post_id: "post-old-2", channel: "tistory", status: "draft_saved", title: "겨울 캠핑 난로 3종 비교", editor_url: "https://jtrends.tistory.com/manage/post/123", saved_at: "2026-12-19T02:30:00Z", error: "", created_at: "2026-12-19T02:30:00Z" }
  ], count: 2, history_count: 2, summary: { draft_saved: 1, published: 1, failed: 0, total: 2 }, by_channel: {}
};

const platforms = [
  { id: "youtube", label: "YouTube", status: "ready", connected_account_count: 1, manual_account_count: 1, detail: "Google 계정을 여러 개 연결하고 각 계정의 YouTube 채널을 관리할 수 있습니다.", connectable: true },
  { id: "tiktok", label: "TikTok", status: "setup_required", connected_account_count: 0, manual_account_count: 1, detail: "크리에이터 받은편지함 업로드에는 video.upload 권한과 Content Posting API 앱 승인이 필요합니다.", connectable: false },
  { id: "instagram", label: "Instagram", status: "coming_soon", connected_account_count: 0, manual_account_count: 1, detail: "Meta 계정 권한과 Instagram Reels 게시 API 검증을 준비하고 있습니다.", connectable: false },
  { id: "facebook", label: "Facebook", status: "coming_soon", connected_account_count: 0, manual_account_count: 0, detail: "Meta 페이지 연결 및 Reels 게시 권한 검증을 준비하고 있습니다.", connectable: false },
  { id: "linkedin", label: "LinkedIn", status: "coming_soon", connected_account_count: 0, manual_account_count: 0, detail: "조직·개인 계정 권한과 게시 API 승인을 검증한 뒤 연결을 제공합니다.", connectable: false },
  { id: "naver_blog", label: "네이버 블로그", status: "ready", connected_account_count: 0, manual_account_count: 1, detail: "등록 후 NEXUS 발행 대기열과 집 PC 네이버 워처(임시저장), 직접 발행 흐름에 연결됩니다.", connectable: false },
  { id: "tistory", label: "티스토리", status: "ready", connected_account_count: 0, manual_account_count: 1, detail: "등록 후 발행 대기열·발행 등록 현황과 연결되며, 티스토리에는 직접 발행합니다.", connectable: false }
];
const connections = [
  { connection_id: "yt-conn-1", provider: "youtube", display_name: "jtrends-3046376425962133723@pages.plusgoogle.com", status: "connected", connection_mode: "oauth" },
  ...channelRows.filter((c) => c.connection_mode === "manual").map((c) => ({ connection_id: c.connection_id, provider: c.platform, platform: c.platform, display_name: c.display_name, handle: c.handle, profile_url: c.profile_url, status_label: c.status_label, connection_mode: "manual", manual_registered: true }))
];

const results = {};

async function runViewport(browser, label, viewport) {
  const context = await browser.newContext({
    viewport, isMobile: label === "390", hasTouch: label === "390", deviceScaleFactor: label === "390" ? 2 : 1
  });
  const page = await context.newPage();
  const pageErrors = [];
  page.on("pageerror", (e) => pageErrors.push(e.message));
  await page.route("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2", (route) => route.fulfill({
    status: 200, contentType: "application/javascript",
    body: `window.supabase = { createClient: () => ({ auth: { getSession: async () => ({ data: { session: { access_token: "mock-token", user: { id: "${userId}", email: "justinhb.lee@gmail.com" } } }, error: null }), signOut: async () => ({ error: null }) } }) };`
  }));
  await page.route(/^https?:\/\/(127\.0\.0\.1:8000|localhost:8000|ai-studio-api-qokk\.onrender\.com)\//, (route) => {
    const url = new URL(route.request().url());
    const json = (v) => route.fulfill({ status: 200, contentType: "application/json", headers: { "access-control-allow-origin": "*" }, body: JSON.stringify(v) });
    if (url.pathname === "/health") return json({ ok: true, version: "0.7.0-mock" });
    if (url.pathname === "/v1/assets") return json({ items: [] });
    return json({ items: [] });
  });
  await page.route("**/api/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const json = (value, status = 200) => route.fulfill({ status, contentType: "application/json", body: JSON.stringify(value) });
    if (path === "/api/hosted/auth-config") return json({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" });
    if (path === "/api/hosted/session") return json({ authenticated: true, user: { user_id: userId } });
    if (path === "/api/hosted/workspaces") return json({ items: [{ workspace_id: workspaceId, workspace_name: "My Workspace", member_role: "owner" }] });
    if (path.endsWith("/overview")) return json({ job_count: 3, queued_count: 0, review_pending_count: 1, published_count: 1, active_channel_count: 6, worker_activation: { render: false, upload: false, trends: false, account_deletion: false }, worker_health: "not_observed" });
    if (path.endsWith("/channels")) return json({ items: channelRows });
    if (path.endsWith("/jobs") && request.method() === "POST") return json({ job: { job_id: "job-new", stage: "queued" }, idempotent_replay: false });
    if (path.endsWith("/jobs")) return json({ items: jobs });
    if (path.endsWith("/topic-queue")) return json({ items: [] });
    if (path.endsWith("/trend-approvals")) return json({ items: [] });
    if (path.endsWith("/production-approvals")) return json({ items: [] });
    if (path.endsWith("/approval-events")) return json({ items: [] });
    if (path.endsWith("/approval-policy")) return json({ configured: true, policy: {}, can_review_delegated: false });
    if (path.endsWith("/approval-delegations") || path.endsWith("/delegations")) return json({ items: [] });
    if (path.endsWith("/schedules")) return json({ items: [] });
    if (path.endsWith("/analytics")) return json(analytics);
    if (path.endsWith("/publish/report")) return json(publishReports);
    if (path.includes("/naver-blog/drafts")) return json({ items: blogDrafts, count: 1 });
    if (path.includes("/naver-blog/manifest")) return json({ items: [], count: 0 });
    if (path.endsWith("/preferences") && request.method() === "GET") return json({ configured: true, settings: { locale: "ko", layout: "intelligence", theme: "nexus", accent: "#4d8dff", card: "rounded", density: "comfortable", font: "pretendard", chart: "expanded" }, locale_persisted: true });
    if (path.endsWith("/preferences")) return json({ ok: true, locale_persisted: true });
    if (path.endsWith("/intelligence")) return json(intelligence);
    if (path.endsWith("/trends")) return json({ items: [], market_summary: {}, global_summary: intelligence.global_summary, country_coverage: coverage, cross_market_topics: [], category_summary: [], scan: { status: "success", item_count: 0 } });
    if (path.endsWith("/social/platforms")) return json({ items: platforms, manual_platforms: [] });
    if (path.endsWith("/social/connections")) return json({ items: connections });
    if (path.endsWith("/social/manual-channels")) return json({ items: connections.filter((c) => c.connection_mode === "manual") });
    if (path.includes("/studio-project")) return json({ project: null });
    if (path.includes("/studio-assets")) return json({ assets: [] });
    return json({ items: [] });
  });

  await page.goto(BASE, { waitUntil: "domcontentloaded" });
  await page.waitForSelector(".nav [data-menu]", { timeout: 20000 });
  await page.waitForTimeout(900);

  const noOverflow = async (menu) => {
    const m = await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth }));
    assert(m.scrollWidth <= m.innerWidth + 1, `${label} ${menu}: horizontal overflow ${JSON.stringify(m)}`);
  };

  /* 02 Studio ---------------------------------------------------------- */
  await page.locator('.nav [data-menu="studio"]').click();
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"), null, { timeout: 5000 });
  await page.waitForSelector("#studio-command .v3-format-card", { timeout: 5000 });
  const studioBlog = await page.evaluate(() => ({
    mode: document.querySelector("#view-studio")?.dataset.studioMode,
    cards: document.querySelectorAll("#studio-command [data-studio-format-choice]").length,
    seoVisible: document.querySelector("#naver-blog-panel")?.getClientRects().length > 0,
    shortsVisible: document.querySelector("#studio-nle-editor")?.getClientRects().length > 0,
    topicVisible: document.querySelector(".studio-workspace-card")?.getClientRects().length > 0,
    activeTab: document.querySelector("#studio-workbench-tabs .sw-tab.is-active")?.dataset.swTab || "",
    twoColumns: (() => {
      const layout = document.querySelector("#view-studio .sw-layout");
      const side = document.querySelector("#view-studio .sw-side");
      const main = document.querySelector("#view-studio .sw-main");
      if (!layout || !side || !main) return false;
      return main.getBoundingClientRect().left > side.getBoundingClientRect().right - 4 && side.getBoundingClientRect().width > 240;
    })(),
    steps: document.querySelectorAll("#studio-command .v3-steps li").length,
    heading: document.querySelector("#view-studio .studio-workspace-heading h3")?.textContent || ""
  }));
  assert(studioBlog.cards === 2 && studioBlog.steps === 4, `${label} studio command bar incomplete: ${JSON.stringify(studioBlog)}`);
  assert(studioBlog.mode === "blog" && studioBlog.activeTab === "topic" && studioBlog.topicVisible && !studioBlog.shortsVisible && !studioBlog.seoVisible, `${label} studio default blog workbench wrong: ${JSON.stringify(studioBlog)}`);
  assert(studioBlog.heading.includes("주제와 원고"), `${label} studio step-1 heading missing: ${studioBlog.heading}`);
  if (label !== "390") assert(studioBlog.twoColumns, `${label} studio must be a two-column request list → workbench layout: ${JSON.stringify(studioBlog)}`);
  await page.screenshot({ path: `${OUT_DIR}/nexus-console-v3-${label}-02-studio-blog.png` });
  await noOverflow("studio-blog");

  await page.locator('#studio-command [data-studio-format-choice="shorts"]').click();
  await page.waitForFunction(() => document.querySelector("#view-studio")?.dataset.studioMode === "shorts", null, { timeout: 5000 });
  const studioShorts = await page.evaluate(() => ({
    mode: document.querySelector("#view-studio")?.dataset.studioMode,
    pressed: document.querySelector('#studio-command [data-studio-format-choice="shorts"]')?.getAttribute("aria-pressed"),
    seoVisible: document.querySelector("#naver-blog-panel")?.getClientRects().length > 0,
    shortsVisible: document.querySelector("#studio-nle-editor")?.getClientRects().length > 0,
    activeTab: document.querySelector("#studio-workbench-tabs .sw-tab.is-active")?.dataset.swTab || ""
  }));
  assert(studioShorts.mode === "shorts" && studioShorts.pressed === "true", `${label} shorts format did not switch: ${JSON.stringify(studioShorts)}`);
  assert(studioShorts.activeTab === "nle" && studioShorts.shortsVisible && !studioShorts.seoVisible, `${label} shorts workbench visibility wrong: ${JSON.stringify(studioShorts)}`);
  await page.screenshot({ path: `${OUT_DIR}/nexus-console-v3-${label}-02-studio-shorts.png` });
  await noOverflow("studio-shorts");

  /* 03 Review ----------------------------------------------------------- */
  await page.locator('.nav [data-menu="approve"]').click();
  await page.waitForFunction(() => document.querySelector("#view-review")?.classList.contains("active"), null, { timeout: 5000 });
  await page.waitForSelector("#review-command .v3-tab", { timeout: 5000 });
  await page.waitForFunction(() => document.querySelectorAll("#review-blog-queue [data-review-blog-item]").length >= 1, null, { timeout: 8000 });
  const reviewAll = await page.evaluate(() => ({
    tabs: [...document.querySelectorAll("#review-command .v3-tab")].map((b) => b.textContent.trim()),
    videoCards: document.querySelectorAll("#review-list [data-queue-kind='video']").length,
    blogCards: document.querySelectorAll("#review-blog-queue [data-review-blog-item][data-queue-kind='blog']").length,
    videoRoute: document.querySelector("#review-list [data-queue-kind='video'] .v3-q-route")?.textContent || "",
    blogRoute: document.querySelector("#review-blog-queue .v3-q-route")?.textContent || "",
    kindBadges: document.querySelectorAll("#view-review .v3-q-kind").length
  }));
  assert(reviewAll.videoCards >= 1 && reviewAll.blogCards >= 1, `${label} review queue should list both video and blog cards: ${JSON.stringify(reviewAll)}`);
  assert(reviewAll.tabs.some((t) => t.includes("영상")) && reviewAll.tabs.some((t) => t.includes("블로그")), `${label} review filter tabs missing: ${JSON.stringify(reviewAll.tabs)}`);
  assert(reviewAll.videoRoute.includes("YouTube 비공개 업로드") && reviewAll.blogRoute.includes("워처"), `${label} review route hints missing: ${JSON.stringify(reviewAll)}`);
  await page.screenshot({ path: `${OUT_DIR}/nexus-console-v3-${label}-03-review.png` });
  await noOverflow("review");

  await page.locator('#review-command [data-review-filter="blog"]').click();
  await page.waitForFunction(() => document.querySelector("#view-review")?.dataset.reviewFilter === "blog", null, { timeout: 5000 });
  const onlyBlog = await page.evaluate(() => ({
    videoCardVisible: [...document.querySelectorAll("#review-list [data-queue-kind='video']")].some((n) => !n.hidden && n.getClientRects().length),
    blogListVisible: document.querySelector("#review-list")?.getClientRects().length > 0,
    blogSectionVisible: document.querySelector("#review-blog-section")?.getClientRects().length > 0,
    blogVisible: [...document.querySelectorAll("#review-blog-queue [data-review-blog-item]")].some((n) => !n.hidden && n.getClientRects().length > 0)
  }));
  assert(!onlyBlog.videoCardVisible && !onlyBlog.blogListVisible && onlyBlog.blogSectionVisible && onlyBlog.blogVisible, `${label} blog filter wrong: ${JSON.stringify(onlyBlog)}`);
  await page.locator('#review-command [data-review-filter="video"]').click();
  await page.waitForFunction(() => document.querySelector("#view-review")?.dataset.reviewFilter === "video", null, { timeout: 5000 });
  const onlyVideo = await page.evaluate(() => ({
    blogSectionVisible: document.querySelector("#review-blog-section")?.getClientRects().length > 0,
    videoVisible: [...document.querySelectorAll("#review-list [data-queue-kind='video']")].some((n) => !n.hidden && n.getClientRects().length > 0)
  }));
  assert(!onlyVideo.blogSectionVisible && onlyVideo.videoVisible, `${label} video filter wrong: ${JSON.stringify(onlyVideo)}`);
  await page.locator('#review-command [data-review-filter="all"]').click();
  await page.waitForFunction(() => document.querySelector("#view-review")?.dataset.reviewFilter === "all", null, { timeout: 5000 });

  /* 04 Analytics --------------------------------------------------------- */
  await page.locator('.nav [data-menu="insights"]').click();
  await page.waitForFunction(() => document.querySelector("#view-analytics")?.classList.contains("active"), null, { timeout: 5000 });
  await page.waitForFunction(() => document.querySelectorAll("#analytics-channel-matrix .v3-matrix-row").length >= 6, null, { timeout: 8000 });
  const analyticsState = await page.evaluate(() => {
    const rows = [...document.querySelectorAll("#analytics-channel-matrix .v3-matrix-row")];
    const links = [...document.querySelectorAll("#analytics-channel-matrix a[target='_blank']")].map((a) => a.getAttribute("href"));
    return {
      rows: rows.length,
      oauthRow: rows.find((r) => r.textContent.includes("OAuth 연결"))?.textContent || "",
      manualRows: rows.filter((r) => r.querySelector(".v3-badge")?.textContent.includes("수동 등록")).length,
      manualHistory: rows.filter((r) => r.textContent.includes("발행 이력만 추적") && !r.textContent.includes("YouTube Analytics API")).length,
      links,
      note: document.querySelector("#analytics-kpi-note")?.textContent || "",
      pill: document.querySelector("#analytics-channel-pill")?.textContent || "",
      reportText: document.querySelector("#analytics-publish-report")?.textContent || "",
      externalLinks: document.querySelectorAll("#analytics-publish-report a[target='_blank']").length
    };
  });
  assert(analyticsState.rows === 6 && analyticsState.manualRows === 5, `${label} analytics channel matrix wrong: ${JSON.stringify(analyticsState)}`);
  assert(analyticsState.oauthRow.includes("YouTube Analytics API") && analyticsState.oauthRow.includes("2일 지연"), `${label} YouTube OAuth row missing data-availability note`);
  assert(analyticsState.manualHistory === 5, `${label} manual channels must be labelled publish-history only: ${JSON.stringify(analyticsState)}`);
  assert(analyticsState.links.length >= 5 && analyticsState.links.every((href) => /^https:\/\//.test(href)), `${label} analytics external channel links missing: ${JSON.stringify(analyticsState.links)}`);
  assert(analyticsState.note.includes("2일 지연"), `${label} analytics zero explanation note missing: ${analyticsState.note}`);
  assert(analyticsState.pill.includes("실시간 1") && analyticsState.pill.includes("수동 등록 5"), `${label} analytics channel pill wrong: ${analyticsState.pill}`);
  assert(analyticsState.reportText.includes("발행 완료") && analyticsState.reportText.includes("1") && analyticsState.externalLinks >= 2, `${label} analytics publish report incomplete: ${analyticsState.reportText.slice(0, 200)}`);
  await page.screenshot({ path: `${OUT_DIR}/nexus-console-v3-${label}-04-analytics.png` });
  await noOverflow("analytics");

  /* 05 Settings ---------------------------------------------------------- */
  await page.locator('.nav [data-menu="setup"]').click();
  await page.waitForFunction(() => document.querySelector("#view-settings")?.classList.contains("active"), null, { timeout: 5000 });
  await page.waitForFunction(() => document.querySelector("#account-notice")?.textContent.includes("동기화 완료"), null, { timeout: 8000 });
  await page.waitForFunction(() => document.querySelectorAll("#connections .v3-cap-badges").length >= 1, null, { timeout: 5000 });
  const settingsState = await page.evaluate(() => ({
    chips: [...document.querySelectorAll("#settings-command .v3-stat")].map((n) => n.textContent.trim()),
    jumps: document.querySelectorAll("#settings-command [data-v3-jump]").length,
    rules: document.querySelectorAll("#settings-rules-section .v3-rule").length,
    capBadges: document.querySelectorAll("#connections .v3-cap-badges, #social-channels .v3-cap-badges").length,
    platformOrder: [...document.querySelectorAll("#social-platforms .card")].map((c) => getComputedStyle(c).order + ":" + c.className.replace("card", "").trim()),
    platformCount: document.querySelectorAll("#social-platforms .card").length
  }));
  assert(settingsState.chips.some((c) => c.includes("OAuth 연결")) && settingsState.chips.some((c) => c.includes("수동 등록")), `${label} settings summary chips missing: ${JSON.stringify(settingsState.chips)}`);
  assert(settingsState.rules === 6 && settingsState.jumps >= 5, `${label} settings rules/jump nav missing: ${JSON.stringify(settingsState)}`);
  assert(settingsState.capBadges >= 6 && settingsState.platformCount === 7, `${label} settings capability badges missing: ${JSON.stringify(settingsState)}`);
  assert(settingsState.platformOrder[0].includes("v3-platform-connected"), `${label} connected platform should be listed first: ${JSON.stringify(settingsState.platformOrder)}`);
  await page.screenshot({ path: `${OUT_DIR}/nexus-console-v3-${label}-05-settings.png` });
  await noOverflow("settings");

  assert(pageErrors.length === 0, `${label} page errors: ${JSON.stringify(pageErrors)}`);
  results[label] = {
    studioBlog: studioBlog.mode, studioShorts: studioShorts.mode, review: { videoCards: reviewAll.videoCards, blogCards: reviewAll.blogCards },
    analyticsRows: analyticsState.rows, analyticsLinks: analyticsState.links.length, settingsRules: settingsState.rules
  };
  await context.close();
}

const browser = await chromium.launch({ headless: true });
try {
  await runViewport(browser, "1920", { width: 1920, height: 1080 });
  await runViewport(browser, "1440", { width: 1440, height: 900 });
  await runViewport(browser, "390", { width: 390, height: 844 });
  console.log(JSON.stringify({ result: "passed", viewports: results }, null, 2));
} catch (error) {
  console.error("FAILED: " + error.message);
  console.error(error.stack);
  process.exitCode = 1;
} finally {
  await browser.close();
}
