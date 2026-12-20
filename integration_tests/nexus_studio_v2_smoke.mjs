/* Playwright smoke: NEXUS 2단계 스튜디오·수익형 트렌드·제휴 링크 변수 (2026-12-19).
 *
 *  1. 수익형 트렌드: 💰 제휴 적합 / 🎬 쇼츠 적합 배지 + 추천 포맷·한 줄 이유,
 *     "수익형만" 토글, Discovery 화면의 수익형 필터.
 *  2. 매거진 블로그 패키지: 롱테일 제목 3안·다시 뽑기, 3줄 핵심 요약, HTML
 *     스펙/가격 비교표 포함/제외, 톤 전환, 제목 선택, {{LINK_n}} 변수 입력,
 *     URL 있는 상품만 CTA 활성 + 빈 링크 "비교 참고용"(깨진 링크 없음).
 *  3. 쇼츠 제작 보조: 첫 2초 후킹 + 장면별 대본·자막 세트, 후킹만 교체, 톤 조절.
 *  4. AI Studio 시착/화보 슬롯 프리셋과 자산 연결.
 *  5. 승인 · 배포 미리보기: 제휴 변수 편집기(상품별 URL·플랫폼·예약 발행)에서
 *     바꾸면 미리보기 CTA·공정위 고지가 즉시 갱신.
 *  6. 모바일(390×844) 지도 "크게 보기"와 + 확대가 지도를 작게 만들지 않는다.
 *
 * Run from the repository root while a static server serves it on :4173:
 *   python3 -m http.server 4173 &
 *   node integration_tests/nexus_studio_v2_smoke.mjs
 */
import { chromium } from "playwright";
import { mkdirSync } from "node:fs";
import { readFile } from "node:fs/promises";

const SHOT_DIR = process.env.NEXUS_SCREENSHOT_DIR || "screenshots";
mkdirSync(SHOT_DIR, { recursive: true });
const workspaceId = "wsp_77777777-7777-4777-8777-777777777777";
const userId = "11111111-1111-4111-8111-111111111111";
const queueKey = `nexus-blog-approval-queue:${userId}:${workspaceId}`;

const assert = (condition, message) => { if (!condition) throw new Error(message); };
const step = (name) => console.error("STEP: " + name);

const browser = await chromium.launch({ headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 950 }, acceptDownloads: true });
const page = await context.newPage();
page.on("pageerror", (error) => console.error("PAGEERROR: " + error.message));
const result = { result: "failed" };

try {
  await page.route("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2", (route) =>
    route.fulfill({ status: 200, contentType: "application/javascript", body: `window.supabase = { createClient: () => ({ auth: {
      getSession: async () => ({ data: { session: { access_token: "mock-token", user: { id: "${userId}", email: "owner@nexus.test" } } }, error: null }),
      signOut: async () => ({ error: null })
    } }) };` })
  );

  /* AI Studio mock (connected): 2 real image assets for the slot. */
  await page.route(/^https?:\/\/(127\.0\.0\.1:8000|ai-studio-api-qokk\.onrender\.com)\//, async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const json = (value, status = 200) => route.fulfill({ status, contentType: "application/json", headers: { "access-control-allow-origin": "*" }, body: JSON.stringify(value) });
    if (url.pathname === "/health") return json({ ok: true, version: "0.7.0-mock" });
    if (url.pathname === "/v1/assets") {
      if ((url.searchParams.get("workspace_id") || "") !== "nexus-studio") return json({ detail: "workspace not found" }, 404);
      return json({ items: [
        { asset_id: "asset-v2-1111", asset_kind: "image", media_type: "image/png", size_bytes: 204800, filename: "가습기 화보" },
        { asset_id: "asset-v2-2222", asset_kind: "image", media_type: "image/jpeg", size_bytes: 512000, filename: "무선 가습기 A" }
      ] });
    }
    if (url.pathname === "/v1/generation-jobs" && request.method() === "POST") return json({ job_id: "job-v2-0001", status: "queued" }, 202);
    if (url.pathname === "/v1/generation-jobs") return json([]);
    return json({ detail: "not found" }, 404);
  });

  const trendRows = [
    { country_code: "KR", topic: "경량패딩 추천", category: "fashion", source: "Google Trends KR", source_url: "https://trends.google.com/trending?geo=KR", source_rank: 1, source_score: 88, source_status: "success", observed_at: "2026-12-19T00:00:00Z", revenue_category: "fashion_beauty", revenue_category_label: "패션·뷰티", revenue_category_emoji: "👗", revenue_excluded: false },
    { country_code: "KR", topic: "가습기 비교", category: "living", source: "Google Trends KR", source_url: "https://trends.google.com/trending?geo=KR", source_rank: 2, source_score: 84, source_status: "success", observed_at: "2026-12-19T00:00:00Z", revenue_category: "living_appliance", revenue_category_label: "리빙·꿀템", revenue_category_emoji: "🏠", revenue_excluded: false },
    { country_code: "US", topic: "대통령 탄핵 시위", category: "news", source: "Google Trends US", source_rank: 1, source_score: 90, source_status: "success", observed_at: "2026-12-19T00:00:00Z", revenue_category: "news", revenue_category_label: "시사·뉴스", revenue_category_emoji: "📰", revenue_excluded: true },
    { country_code: "JP", topic: "프리미어리그 토트넘 경기 결과", category: "sports", source: "Google Trends JP", source_rank: 1, source_score: 72, source_status: "success", observed_at: "2026-12-19T00:00:00Z", revenue_category: "other", revenue_category_label: "기타", revenue_category_emoji: "🗂️", revenue_excluded: false },
    { country_code: "KR", topic: "고양이 반전 챌린지", category: "entertainment", source: "Google Trends KR", source_rank: 3, source_score: 80, source_status: "success", observed_at: "2026-12-19T00:00:00Z", revenue_category: "kids_pet", revenue_category_label: "펫·키즈", revenue_category_emoji: "🧸", revenue_excluded: false }
  ];
  const discoveryItems = trendRows.map((row, index) => ({
    topic: row.topic, region: row.country_code, category: row.category, source_name: row.source, source_url: row.source_url,
    rank_no: index + 1, source_rank: row.source_rank, source_score: row.source_score, source_score_label: "Approximate traffic",
    source_status: "success", growth_pct: 18, velocity: 18, observed_at: row.observed_at,
    revenue_category: row.revenue_category, revenue_category_label: row.revenue_category_label, revenue_category_emoji: row.revenue_category_emoji,
    revenue_excluded: row.revenue_excluded
  }));

  await page.route("http://127.0.0.1:4173/api/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const json = (value, status = 200) => route.fulfill({ status, contentType: "application/json", body: JSON.stringify(value) });
    if (path === "/api/hosted/auth-config") return json({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" });
    if (path === "/api/hosted/session") return json({ authenticated: true, user: { user_id: userId } });
    if (path === "/api/hosted/workspaces") return json({ items: [{ workspace_id: workspaceId, workspace_name: "NEXUS Studio v2 QA", member_role: "owner" }] });
    if (path.endsWith("/overview")) return json({ job_count: 1, queued_count: 0, review_pending_count: 0, published_count: 0, active_channel_count: 0, worker_activation: { render: false, upload: false, trends: false, account_deletion: false }, worker_health: "not_observed" });
    if (path.endsWith("/channels")) return json({ items: [] });
    if (path.endsWith("/studio-project")) return json({ project: null });
    if (path.endsWith("/studio-assets")) return json({ assets: [] });
    if (path.endsWith("/jobs") && request.method() === "POST") return json({ job: { job_id: "job-1", stage: "queued" }, idempotent_replay: false });
    if (path.endsWith("/jobs")) return json({ items: [] });
    if (path.endsWith("/topic-queue")) return json({ items: [] });
    if (path.endsWith("/trend-approvals")) return json({ items: [] });
    if (path.endsWith("/schedules")) return json({ items: [] });
    if (path.endsWith("/analytics")) return json({ status: "not_connected", channels: [] });
    if (path.endsWith("/publish/report")) return json({ items: [] });
    if (path.includes("/naver-blog/drafts") && request.method() === "POST") return json({ detail: "offline test store" }, 503);
    if (path.includes("/naver-blog/drafts")) return json({ items: [] });
    if (path.endsWith("/preferences") && request.method() === "GET") return json({ configured: true, settings: { locale: "ko", layout: "intelligence", theme: "nexus", accent: "#4d8dff", card: "rounded", density: "comfortable", font: "pretendard", chart: "expanded" }, locale_persisted: true });
    if (path.endsWith("/preferences")) return json({ ok: true, locale_persisted: true });
    if (path.endsWith("/intelligence")) return json({
      as_of: "2026-12-19T00:00:00Z", trends: trendRows,
      country_coverage: ["KR", "US", "JP", "GB", "CA", "DE"].map((region) => ({
        region, name: ({ KR: "대한민국", US: "미국", JP: "일본", GB: "영국", CA: "캐나다", DE: "독일" })[region] || region,
        coverage_status: ["KR", "US", "JP"].includes(region) ? "observed" : "not_observed",
        signal_count: region === "KR" ? 3 : region === "US" || region === "JP" ? 1 : 0,
        successful_source_count: region === "KR" ? 1 : region === "US" || region === "JP" ? 1 : 0, configured_source_count: 1
      })),
      global_summary: { configured_market_count: 46, observed_market_count: 3, observed_signal_count: 5, observed_source_count: 3, coverage_pct: 6.5, coverage_note: "테스트 스냅샷" },
      cross_market_topics: [{ topic: "가습기 비교", regions: ["KR", "US"], market_count: 2, source_count: 2 }],
      relationships: [],
      category_summary: [{ category: "living", regions: ["KR"], signal_count: 1, market_count: 1, source_count: 1 }],
      global_timeseries: [{ date: "2026-12-17", observation_count: 3, market_count: 2, source_count: 2 }, { date: "2026-12-18", observation_count: 5, market_count: 3, source_count: 3 }],
      scan: { status: "success", item_count: 5, completed_at: "2026-12-19T00:00:00Z" },
      fallback_scan: null, fallback_scanned_regions: [], fallback_regions: []
    });
    if (path.endsWith("/trends")) return json({ items: discoveryItems, market_summary: {}, global_summary: { configured_market_count: 46, observed_market_count: 3, observed_signal_count: 5, observed_source_count: 3 }, country_coverage: [], cross_market_topics: [], category_summary: [], scan: { status: "success", item_count: 5 }, observation_store_available: false });
    return json({});
  });

  await page.goto("http://127.0.0.1:4173/workspace.html", { waitUntil: "domcontentloaded" });
  await page.waitForSelector(".nav [data-menu]", { timeout: 15000 });
  await page.waitForFunction(() => document.documentElement.dataset.theme === "nexus");

  /* 1) 수익형 트렌드 배지 + 수익형만 필터 (Dashboard) */
  step("opportunity badges and filter");
  await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-trend").length >= 4, null, { timeout: 15000 });
  const oppBefore = await page.evaluate(() => {
    const root = document.querySelector("#global-intelligence-root");
    return {
      toggle: Boolean(root.querySelector("[data-revenue-opportunity-toggle]")),
      cards: root.querySelectorAll(".ngi-trend").length,
      general: root.querySelectorAll('.ngi-trend[data-opportunity="general"]').length,
      affiliateBadges: root.querySelectorAll('[data-opportunity-badge="affiliate"]').length,
      shortsBadges: root.querySelectorAll('[data-opportunity-badge="shorts"]').length,
      reasons: [...root.querySelectorAll(".ngi-trend .ngi-opportunity-reason")].map((node) => node.textContent.trim()),
      formats: [...root.querySelectorAll(".ngi-trend [data-opportunity-format-label]")].map((node) => node.textContent.trim()),
      newsCard: [...root.querySelectorAll(".ngi-trend")].some((card) => card.textContent.includes("대통령 탄핵")),
      sportsGeneral: [...root.querySelectorAll('.ngi-trend[data-opportunity="general"]')].some((card) => card.textContent.includes("프리미어리그"))
    };
  });
  assert(oppBefore.toggle, "수익형만 toggle missing");
  assert(oppBefore.affiliateBadges > 0 && oppBefore.shortsBadges > 0, "제휴/쇼츠 badges missing: " + JSON.stringify(oppBefore));
  assert(oppBefore.general >= 1 && oppBefore.sportsGeneral, "plain sports headline should stay badge-less general card");
  assert(!oppBefore.newsCard, "excluded news must not render in trend cards by default");
  assert(oppBefore.reasons.length > 0 && oppBefore.reasons.some((line) => line.includes("적합")), "one-line opportunity reason missing: " + JSON.stringify(oppBefore.reasons));
  assert(oppBefore.formats.some((line) => line.includes("추천 포맷")), "recommended format label missing: " + JSON.stringify(oppBefore.formats));
  await page.screenshot({ path: `${SHOT_DIR}/studio-v2-opportunity-dashboard.png`, fullPage: false });

  await page.locator("[data-revenue-opportunity-toggle]").click();
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root")?.dataset.ngiOpportunityOnly === "true", null, { timeout: 5000 });
  const oppAfter = await page.evaluate(() => {
    const root = document.querySelector("#global-intelligence-root");
    return {
      pressed: root.querySelector("[data-revenue-opportunity-toggle]")?.getAttribute("aria-pressed"),
      cards: root.querySelectorAll(".ngi-trend").length,
      general: root.querySelectorAll('.ngi-trend[data-opportunity="general"]').length,
      text: root.querySelector(".ngi-trend")?.textContent || ""
    };
  });
  assert(oppAfter.pressed === "true", "opportunity toggle aria-pressed not updated");
  assert(oppAfter.general === 0 && oppAfter.cards >= 2 && oppAfter.cards < oppBefore.cards, "opportunity-only filter did not narrow to monetizable cards: " + JSON.stringify({ oppBefore, oppAfter }));
  await page.screenshot({ path: `${SHOT_DIR}/studio-v2-opportunity-filtered.png`, fullPage: false });
  await page.locator("[data-revenue-opportunity-toggle]").click();
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root")?.dataset.ngiOpportunityOnly === "false", null, { timeout: 5000 });

  /* Discovery 화면의 수익형 필터 */
  step("discovery opportunity filter");
  await page.locator('.nav .nav-sub [data-view="discovery"]').click();
  await page.waitForFunction(() => document.querySelector("#view-discovery")?.classList.contains("active"), null, { timeout: 5000 });
  await page.waitForFunction(() => document.querySelectorAll("#trends .item.trend").length >= 4, null, { timeout: 10000 });
  const discoveryBefore = await page.locator("#trends .item.trend").count();
  await page.selectOption("#trend-opportunity-filter", "monetizable");
  await page.waitForFunction((before) => document.querySelectorAll("#trends .item.trend").length < before, discoveryBefore, { timeout: 5000 });
  const discoveryState = await page.evaluate(() => ({
    cards: document.querySelectorAll("#trends .item.trend").length,
    withOpportunity: document.querySelectorAll("#trends .item.trend .trend-opportunity").length,
    text: document.querySelector("#trends")?.textContent || ""
  }));
  assert(discoveryState.cards >= 2 && discoveryState.withOpportunity === discoveryState.cards, "discovery opportunity filter kept non-monetizable rows: " + JSON.stringify(discoveryState));
  assert(!discoveryState.text.includes("프리미어리그") && !discoveryState.text.includes("대통령 탄핵"), "discovery opportunity filter kept news/sports rows");
  await page.selectOption("#trend-opportunity-filter", "ALL");

  /* 2) Studio magazine blog package */
  step("studio magazine blog package");
  await page.locator('.nav [data-menu="studio"]').click();
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"), null, { timeout: 5000 });
  await page.fill("#topic", "가습기 추천");
  await page.fill("#studio-title", "가습기 추천");
  await page.fill("#studio-script", "가습기 고를 때 용량과 소음을 먼저 보세요. 가성비 모델은 비교표를 확인하세요.\n\n| 제품 | 용량 | 가격 | 한 줄평 |\n| --- | --- | --- | --- |\n| 무선 가습기 A | 1.2L | 4만원 | 저소음 |\n| 대용량 가습기 B | 3L | 6만원 | 밤새 사용 |\n\n자세한 링크는 {{LINK_1}} 와 {{LINK_2}} 에서 확인하세요.");
  await page.fill("#studio-scenes", "장면 1 · 오프닝 / 안개 자욱한 방\n장면 2 · 핵심 설명 / 비교표\n장면 3 · 마무리 / CTA");
  await page.waitForFunction(() => document.querySelectorAll("#naver-blog-link-vars-rows [data-naver-link-var]").length === 2, null, { timeout: 5000 });
  await page.fill('[data-naver-link-var="LINK_1"] [data-naver-link-label]', "무선 가습기 A");
  await page.fill('[data-naver-link-var="LINK_1"] [data-naver-link-url]', "https://link.coupang.com/a/v2one");
  await page.locator('[data-naver-link-var="LINK_1"] [data-naver-link-url]').dispatchEvent("change");
  await page.selectOption("#naver-blog-affiliate-platform", "coupang");
  await page.fill("#naver-blog-schedule", "2026-12-20T09:00");
  await page.locator("#naver-blog-schedule").dispatchEvent("change");
  await page.locator("#naver-blog-generate").click();
  await page.waitForFunction(() => document.querySelectorAll("#naver-blog-result .naver-title").length >= 3, null, { timeout: 5000 });

  const magazineState = await page.evaluate(() => {
    const root = document.querySelector("#naver-blog-result");
    const titles = [...root.querySelectorAll(".naver-title b")].map((node) => node.textContent.trim());
    const active = root.querySelector(".naver-cta-block [data-naver-cta-variable='LINK_1']");
    const compare = root.querySelector(".naver-cta-block [data-naver-cta-variable='LINK_2']");
    return {
      titles,
      maxTitle: Math.max(...titles.map((title) => Array.from(title).length)),
      selected: root.querySelector(".naver-title.is-selected")?.dataset.naverTitleSelect,
      summary: [...root.querySelectorAll("[data-naver-key-summary] li")].map((node) => node.textContent.trim()),
      tableRows: root.querySelectorAll("[data-naver-comparison-table] .naver-compare-table tbody tr").length,
      tableHeaders: [...root.querySelectorAll("[data-naver-comparison-table] th")].map((node) => node.textContent.trim()),
      activeState: active?.dataset.ctaState,
      activeText: active?.textContent || "",
      compareState: compare?.dataset.ctaState,
      compareText: compare?.textContent || "",
      bodyText: root.querySelector(".naver-section")?.parentElement?.textContent || "",
      rawAnchorEmpty: /href=""/.test(root.innerHTML),
      schedule: root.querySelector("[data-naver-schedule]")?.textContent || "",
      tone: root.querySelector("[data-naver-tone]")?.textContent || "",
      disclosure: root.querySelector(".naver-affiliate-line")?.textContent || ""
    };
  });
  assert(magazineState.titles.length === 3 && magazineState.maxTitle <= 32, "magazine titles should be 3 within 32 chars: " + JSON.stringify(magazineState.titles));
  assert(magazineState.selected === "0", "first title should be selected by default");
  assert(magazineState.summary.length === 3, "3-line key summary missing");
  assert(magazineState.tableRows === 2 && magazineState.tableHeaders.join(",").includes("가격"), "comparison table missing: " + JSON.stringify(magazineState.tableHeaders));
  assert(magazineState.activeState === "active" && magazineState.activeText.includes("최저가 확인"), "LINK_1 CTA should be active: " + JSON.stringify(magazineState));
  assert(magazineState.compareState === "compare_only" && magazineState.compareText.includes("비교 참고용"), "LINK_2 empty link should be compare-only: " + JSON.stringify(magazineState));
  assert(!magazineState.rawAnchorEmpty, "empty link must not produce href=\"\"");
  assert(magazineState.disclosure.includes("쿠팡 파트너스 활동의 일환으로"), "coupang disclosure missing: " + magazineState.disclosure);
  assert(magazineState.schedule.includes("2026-12-20"), "scheduled publish time not shown: " + magazineState.schedule);
  assert(magazineState.tone.includes("담백한 리뷰"), "default tone label missing: " + magazineState.tone);
  await page.screenshot({ path: `${SHOT_DIR}/studio-v2-magazine-blog.png`, fullPage: true });

  /* 부분 재생성: 제목 3안 다시 뽑기 */
  const oldFirstTitle = magazineState.titles[0];
  await page.locator("#naver-blog-reroll-titles").click();
  await page.waitForFunction((oldTitle) => {
    const node = document.querySelector("#naver-blog-result .naver-title b");
    return node && node.textContent.trim() !== oldTitle;
  }, oldFirstTitle, { timeout: 5000 });
  const rerolledTitles = await page.evaluate(() => [...document.querySelectorAll("#naver-blog-result .naver-title b")].map((node) => node.textContent.trim()));
  assert(rerolledTitles.length === 3 && Math.max(...rerolledTitles.map((title) => Array.from(title).length)) <= 32, "rerolled titles invalid: " + JSON.stringify(rerolledTitles));
  assert(rerolledTitles[0].startsWith("가습기 추천"), "rerolled title should lead with topic: " + rerolledTitles[0]);

  /* 부분 재생성: 톤 전환 · 비교표 토글 · 제목 선택 */
  await page.locator("#naver-blog-tone-toggle").click();
  await page.waitForFunction(() => document.querySelector("#naver-blog-result [data-naver-tone]")?.textContent.includes("후킹 강조"), null, { timeout: 5000 });
  const hookingHeading = await page.evaluate(() => document.querySelector("#naver-blog-result .naver-section b")?.textContent || "");
  assert(hookingHeading.includes("3초 만에 핵심부터"), "hooking tone should change intro heading: " + hookingHeading);
  const toneButton = await page.locator("#naver-blog-tone-toggle").innerText();
  assert(toneButton.includes("후킹 강조"), "tone toggle button text not updated: " + toneButton);
  await page.locator("#naver-blog-table-toggle").click();
  await page.waitForFunction(() => document.querySelectorAll("#naver-blog-result [data-naver-comparison-table]").length === 0, null, { timeout: 5000 });
  await page.locator("#naver-blog-table-toggle").click();
  await page.waitForFunction(() => document.querySelectorAll("#naver-blog-result [data-naver-comparison-table]").length === 1, null, { timeout: 5000 });
  await page.locator('#naver-blog-result [data-naver-title-select="1"]').click();
  await page.waitForFunction(() => document.querySelector('#naver-blog-result .naver-title.is-selected')?.dataset.naverTitleSelect === "1", null, { timeout: 5000 });

  /* HTML 내보내기: CTA 활성/비교 참고용, 깨진 링크 없음 */
  const htmlDownload = page.waitForEvent("download", { timeout: 10000 });
  await page.locator("#naver-blog-html").click();
  const htmlFile = await htmlDownload;
  const exportedHtml = await readFile(await htmlFile.path(), "utf8");
  assert(exportedHtml.includes('class="naver-cta-button') && exportedHtml.includes('href="https://link.coupang.com/a/v2one"'), "HTML export lost the active LINK_1 CTA");
  assert(exportedHtml.includes('data-cta-state="compare_only"') && !/href=""/.test(exportedHtml), "HTML export broken/empty link handling failed");
  assert(exportedHtml.includes("data-comparison-table") && exportedHtml.includes("naver-key-summary"), "HTML export missing comparison table or key summary");

  /* 발행 대기열 등록 (로컬 큐) → 승인 미리보기에서 제휴 변수 편집 */
  step("register blog draft and approval preview editor");
  await page.locator("#naver-blog-queue-register").click();
  await page.waitForFunction((key) => { try { return JSON.parse(localStorage.getItem(key) || "[]").length === 1; } catch (_) { return false; } }, queueKey, { timeout: 5000 });
  const queued = await page.evaluate((key) => JSON.parse(localStorage.getItem(key) || "[]")[0], queueKey);
  assert(queued && queued.post_id && queued.package, "registered local blog item missing package");
  assert(queued.scheduled_at && queued.scheduled_at.includes("2026-12-20"), "scheduled time not persisted to queue item: " + queued.scheduled_at);

  /* 3) AI Studio 시착/화보 슬롯 */
  step("ai studio lookbook/tryon slot");
  await page.fill("#ai-studio-workspace", "nexus-studio");
  await page.locator("#ai-studio-load").click();
  await page.waitForFunction(() => document.querySelectorAll("#ai-studio-assets .ai-studio-card").length === 2, null, { timeout: 10000 });
  await page.locator('[data-ai-studio-slot-apply="tryon"]').click();
  await page.waitForFunction(() => document.querySelector("#ai-studio-prompt")?.value.includes("시착"), null, { timeout: 5000 });
  const slotState = await page.evaluate(() => ({
    active: document.querySelector("#ai-studio-slot-active")?.textContent || "",
    prompt: document.querySelector("#ai-studio-prompt")?.value || "",
    category: document.querySelector("#ai-studio-category")?.value || ""
  }));
  assert(slotState.active.includes("시착"), "try-on slot active label missing: " + JSON.stringify(slotState));
  assert(slotState.prompt.includes("가습기 추천"), "slot prompt should use studio topic: " + slotState.prompt);
  await page.locator('[data-ai-studio-slot-link="asset-v2-1111"]').click();
  await page.waitForFunction(() => (document.querySelector("#ai-studio-slot-linked")?.textContent || "").includes("가습기 화보"), null, { timeout: 5000 });
  const linkedSlot = await page.evaluate(() => document.querySelector("#ai-studio-slot-linked")?.textContent || "");
  assert(linkedSlot.includes("시착"), "linked slot should show try-on label: " + linkedSlot);
  await page.waitForFunction(() => [...document.querySelectorAll("#naver-blog-result .naver-package-block .item .meta")].some((node) => node.textContent.includes("시착 이미지")), null, { timeout: 5000 });

  /* 4) 쇼츠 제작 보조 (첫 2초 후킹 + 장면별 대본·자막 + 후킹만 교체 + 톤) */
  step("shorts production kit");
  await page.locator('[data-studio-format-choice="shorts"]').click();
  await page.waitForFunction(() => document.querySelector("#view-studio")?.dataset.studioMode === "shorts", null, { timeout: 5000 });
  await page.fill("#studio-script", "가습기 고를 때 용량과 소음을 먼저 보세요. 가성비 모델은 비교표를 확인하세요. 밤새 사용할 분들은 물통 크기도 보세요.");
  await page.fill("#studio-scenes", "장면 1 · 오프닝 / 안개 자욱한 방\n장면 2 · 핵심 설명 / 비교표\n장면 3 · 마무리 / CTA");
  await page.locator("#nle-shorts-build").click();
  await page.waitForFunction(() => document.querySelectorAll("#nle-shorts-scenes li[data-nle-shorts-scene]").length >= 2, null, { timeout: 5000 });
  const kitBefore = await page.evaluate(() => ({
    hook: document.querySelector("#nle-shorts-hook")?.textContent || "",
    meta: document.querySelector("#nle-shorts-hook-meta")?.textContent || "",
    scenes: [...document.querySelectorAll("#nle-shorts-scenes li[data-nle-shorts-scene]")].map((li) => ({
      hook: li.classList.contains("is-hook"), label: li.querySelector("b")?.textContent || "",
      caption: li.querySelector(".nle-shorts-caption")?.textContent || "", script: li.querySelector("small")?.textContent || ""
    })),
    applyDisabled: document.querySelector("#nle-shorts-apply")?.disabled
  }));
  assert(kitBefore.hook && kitBefore.hook.length > 2, "shorts hook missing: " + JSON.stringify(kitBefore));
  assert(kitBefore.scenes[0].hook && kitBefore.scenes[0].label.includes("0~2초"), "first 2-second hook scene missing");
  assert(kitBefore.scenes.slice(1).every((scene) => scene.caption.includes("자막") && scene.script), "scene captions/scripts missing");
  assert(kitBefore.applyDisabled === false, "shorts apply button should be enabled after building kit");
  await page.locator("#nle-shorts-reroll").click();
  await page.waitForFunction((oldHook) => (document.querySelector("#nle-shorts-hook")?.textContent || "") !== oldHook, kitBefore.hook, { timeout: 5000 });
  const kitAfter = await page.evaluate(() => ({
    hook: document.querySelector("#nle-shorts-hook")?.textContent || "",
    bodyScripts: [...document.querySelectorAll("#nle-shorts-scenes li[data-nle-shorts-scene]:not(.is-hook) small")].map((node) => node.textContent)
  }));
  assert(kitAfter.hook !== kitBefore.hook, "reroll did not change the hook");
  assert(JSON.stringify(kitAfter.bodyScripts) === JSON.stringify(kitBefore.scenes.slice(1).map((scene) => scene.script)), "reroll must keep scene scripts unchanged");
  await page.selectOption("#nle-shorts-tone", "review");
  await page.waitForFunction(() => (document.querySelector("#nle-shorts-hook-meta")?.textContent || "").includes("담백 리뷰"), null, { timeout: 5000 });
  await page.screenshot({ path: `${SHOT_DIR}/studio-v2-shorts-kit.png`, fullPage: false });
  await page.locator("#nle-shorts-apply").click();
  await page.waitForFunction(() => (document.querySelector("#studio-script")?.value || "").startsWith("Hook"), null, { timeout: 5000 });
  const nleApplied = await page.evaluate(() => ({ ratio: window.__nexusNle?.getState?.().ratio, script: document.querySelector("#studio-script")?.value || "" }));
  assert(nleApplied.ratio === "9:16" && nleApplied.script.includes("Hook"), "shorts kit apply did not update NLE/9:16: " + JSON.stringify(nleApplied));

  /* 5) 승인 · 배포 미리보기: 제휴 링크 변수 편집기 + 자동 고지 + 예약 발행 */
  step("approval preview affiliate editor");
  await page.locator('.nav [data-menu="approve"]').click();
  await page.waitForFunction(() => document.querySelector("#view-review")?.classList.contains("active"), null, { timeout: 5000 });
  await page.waitForFunction(() => document.querySelectorAll("#review-blog-queue [data-review-blog-item]").length >= 1, null, { timeout: 10000 });
  await page.locator("#review-blog-queue [data-review-blog-item] [data-blog-preview]").first().click();
  await page.waitForSelector("[data-ap-blog-preview]", { timeout: 5000 });
  await page.waitForSelector("[data-ap-affiliate-editor]", { timeout: 5000 });
  const editorState = await page.evaluate(() => {
    const root = document.querySelector("#approval-preview-root");
    const editor = root.querySelector("[data-ap-affiliate-editor]");
    const preview = root.querySelector("[data-ap-blog-preview-host]");
    return {
      rows: editor.querySelectorAll("[data-ap-affiliate-var]").length,
      link1Value: editor.querySelector('[data-ap-affiliate-var="LINK_1"] [data-ap-var-url]')?.value || "",
      link2Value: editor.querySelector('[data-ap-affiliate-var="LINK_2"] [data-ap-var-url]')?.value || "",
      schedule: editor.querySelector("[data-ap-editor-schedule]")?.value || "",
      platform: editor.querySelector("[data-ap-editor-platform]")?.value || "",
      previewActive: preview.querySelectorAll(".ap-cta-button").length,
      previewCompare: preview.querySelectorAll(".ap-cta-compare").length,
      previewDisclosure: preview.querySelector("[data-ap-affiliate-disclosure]")?.textContent || "",
      previewSchedule: preview.querySelector("[data-ap-schedule]")?.textContent || "",
      previewBodyHasTokenCta: Boolean(preview.querySelector(".ap-cta-button[data-ap-cta-variable='LINK_1']") && preview.querySelector("[data-ap-blog-body] .ap-cta-button")),
      emptyHref: /href=""/.test(preview.innerHTML)
    };
  });
  assert(editorState.rows === 2, "editor should show 2 variable rows: " + JSON.stringify(editorState));
  assert(editorState.link1Value.includes("link.coupang.com/a/v2one") && editorState.link2Value === "", "editor URL prefill wrong: " + JSON.stringify(editorState));
  assert(editorState.platform === "coupang" && editorState.schedule.startsWith("2026-12-20T09:00"), "editor platform/schedule prefill wrong: " + JSON.stringify(editorState));
  assert(editorState.previewActive === 3 && editorState.previewCompare === 3 && !editorState.emptyHref, "preview CTA state wrong: " + JSON.stringify(editorState));
  assert(editorState.previewBodyHasTokenCta, "preview body inline CTA token not resolved: " + JSON.stringify(editorState));
  assert(editorState.previewDisclosure.includes("쿠팡 파트너스 활동의 일환으로"), "preview coupang disclosure missing");
  assert(editorState.previewSchedule.includes("예약 발행") && /2026[^0-9]*12[^0-9]*20/.test(editorState.previewSchedule), "preview scheduled badge missing: " + editorState.previewSchedule);
  await page.screenshot({ path: `${SHOT_DIR}/studio-v2-approval-affiliate-editor.png`, fullPage: false });

  /* 편집: 빈 LINK_2에 URL 입력 → CTA 활성, 플랫폼 무신사로 변경 → 고지 자동 치환, 예약 시간 변경 */
  await page.fill('[data-ap-affiliate-var="LINK_2"] [data-ap-var-url]', "https://curator.musinsa.com/link/v2two");
  await page.locator('[data-ap-affiliate-var="LINK_2"] [data-ap-var-url]').dispatchEvent("change");
  await page.waitForFunction(() => document.querySelectorAll("#approval-preview-root [data-ap-blog-preview-host] .ap-cta-button").length === 6, null, { timeout: 5000 });
  const afterLink2 = await page.evaluate(() => ({
    compare: document.querySelectorAll("#approval-preview-root [data-ap-blog-preview-host] .ap-cta-compare").length,
    active: document.querySelectorAll("#approval-preview-root [data-ap-blog-preview-host] .ap-cta-button").length,
    href: document.querySelector('#approval-preview-root [data-ap-blog-preview-host] [data-ap-cta-variable="LINK_2"]')?.getAttribute("href") || ""
  }));
  assert(afterLink2.compare === 0 && afterLink2.active === 6 && afterLink2.href.includes("curator.musinsa.com"), "adding LINK_2 URL did not activate CTA: " + JSON.stringify(afterLink2));

  await page.selectOption("[data-ap-editor-platform]", "musinsa");
  await page.locator("[data-ap-editor-platform]").dispatchEvent("change");
  await page.waitForFunction(() => (document.querySelector("#approval-preview-root [data-ap-affiliate-disclosure]")?.textContent || "").includes("무신사 큐레이터 활동"), null, { timeout: 5000 });
  const musinsaDisclosure = await page.evaluate(() => document.querySelector("#approval-preview-root [data-ap-affiliate-disclosure]")?.textContent || "");
  assert(musinsaDisclosure.includes("무신사 큐레이터 활동의 일환으로") && !musinsaDisclosure.includes("쿠팡 파트너스 활동"), "platform change did not swap disclosure: " + musinsaDisclosure);
  await page.fill("[data-ap-editor-schedule]", "2026-12-21T10:30");
  await page.locator("[data-ap-editor-schedule]").dispatchEvent("change");
  await page.waitForFunction(() => /2026[^0-9]*12[^0-9]*21/.test(document.querySelector("#approval-preview-root [data-ap-schedule]")?.textContent || ""), null, { timeout: 5000 });
  await page.screenshot({ path: `${SHOT_DIR}/studio-v2-approval-affiliate-updated.png`, fullPage: false });
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => !document.querySelector("#approval-preview-root")?.innerHTML, null, { timeout: 5000 });

  /* 6) 모바일 390×844 지도 크게 보기 + 확대 */
  step("mobile map expand and zoom");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.locator('.nav [data-menu="intelligence"]').click();
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root .ngi-map-point"), null, { timeout: 15000 });
  await page.waitForTimeout(400);
  const beforeExpand = await page.evaluate(() => {
    const rect = document.querySelector(".ngi-map-frame")?.getBoundingClientRect();
    return { width: Math.round(rect?.width || 0), height: Math.round(rect?.height || 0) };
  });
  await page.locator("[data-map-expand]").click();
  await page.waitForFunction(() => document.querySelector(".ngi-market-map")?.classList.contains("is-map-expanded"), null, { timeout: 5000 });
  await page.waitForTimeout(500);
  const afterExpand = await page.evaluate(() => {
    const frame = document.querySelector(".ngi-map-frame")?.getBoundingClientRect();
    const canvas = document.querySelector("[data-dot-map]");
    const state = canvas?.__nexusMapHandle?.getState?.() || {};
    return { frame: { width: Math.round(frame?.width || 0), height: Math.round(frame?.height || 0) }, zoom: state.zoom, canvasHeight: canvas?.height || 0 };
  });
  assert(afterExpand.frame.height >= 240, "expanded mobile map collapsed: " + JSON.stringify(afterExpand));
  assert(afterExpand.frame.height > beforeExpand.height, "expanded mobile map is not larger than before expand: " + JSON.stringify({ beforeExpand, afterExpand }));
  assert(afterExpand.zoom === 1 && afterExpand.canvasHeight >= 240, "expanded mobile map canvas not painted: " + JSON.stringify(afterExpand));
  await page.locator('[data-map-zoom="in"]').click();
  await page.waitForFunction(() => (document.querySelector("[data-dot-map]")?.__nexusMapHandle?.getState?.()?.zoom || 1) > 1.1, null, { timeout: 5000 });
  await page.waitForTimeout(500);
  const afterZoom = await page.evaluate(() => {
    const frame = document.querySelector(".ngi-map-frame")?.getBoundingClientRect();
    const world = document.querySelector(".ngi-world-map")?.getBoundingClientRect();
    const state = document.querySelector("[data-dot-map]")?.__nexusMapHandle?.getState?.() || {};
    return { frameHeight: Math.round(frame?.height || 0), worldWidth: Math.round(world?.width || 0), zoom: state.zoom };
  });
  assert(afterZoom.frameHeight === afterExpand.frame.height, "zooming changed the map frame size: " + JSON.stringify({ afterExpand, afterZoom }));
  assert(afterZoom.zoom > 1.3 && afterZoom.worldWidth > afterExpand.frame.width, "zoom-in did not enlarge the map: " + JSON.stringify({ afterExpand, afterZoom }));
  await page.screenshot({ path: `${SHOT_DIR}/studio-v2-mobile-map-expanded.png`, fullPage: false });
  await page.locator("[data-map-collapse], [data-map-expand]").first().click();
  await page.waitForTimeout(300);
  const afterCollapse = await page.evaluate(() => ({ expanded: document.querySelector(".ngi-market-map")?.classList.contains("is-map-expanded"), frameHeight: Math.round(document.querySelector(".ngi-map-frame")?.getBoundingClientRect().height || 0) }));
  assert(afterCollapse.expanded === false && afterCollapse.frameHeight > 100, "collapsing the mobile map did not restore its size: " + JSON.stringify(afterCollapse));

  Object.assign(result, {
    result: "passed",
    opportunity: { before: oppBefore, after: oppAfter, discovery: discoveryState },
    magazine: { titles: magazineState.titles, rerolledTitles, summary: magazineState.summary.length, tableRows: magazineState.tableRows, activeState: magazineState.activeState, compareState: magazineState.compareState },
    shortsKit: { hookBefore: kitBefore.hook, hookAfter: kitAfter.hook, scenes: kitBefore.scenes.length },
    approvalEditor: { rows: editorState.rows, afterLink2, musinsaDisclosure, schedule: "2026-12-21T10:30" },
    mobileMap: { beforeExpand, afterExpand, afterZoom, afterCollapse },
    screenshots: [
      "studio-v2-opportunity-dashboard.png", "studio-v2-opportunity-filtered.png", "studio-v2-magazine-blog.png",
      "studio-v2-shorts-kit.png", "studio-v2-approval-affiliate-editor.png", "studio-v2-approval-affiliate-updated.png", "studio-v2-mobile-map-expanded.png"
    ]
  });
  console.log(JSON.stringify(result, null, 2));
} catch (error) {
  console.error("FAILED: " + error.message);
  console.error(error.stack);
  process.exitCode = 1;
} finally {
  await browser.close();
}
