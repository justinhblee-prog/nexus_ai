/* Playwright smoke: 2026-12-19 map-first hero, KR click fix and Top 10 drill-down.
 *
 * Run from the repository root while a static server serves it on :4173:
 *   python3 -m http.server 4173 &
 *   node integration_tests/nexus_map_hero_drilldown_smoke.mjs
 */
import { chromium } from "playwright";
import { mkdirSync } from "node:fs";

const SHOT_DIR = process.env.NEXUS_SCREENSHOT_DIR || "screenshots";
mkdirSync(SHOT_DIR, { recursive: true });
const workspaceId = "wsp_88888888-8888-4888-8888-888888888888";
const userId = "11111111-1111-4111-8111-111111111111";
const assert = (condition, message) => { if (!condition) throw new Error(message); };
const step = (name) => console.error("STEP: " + name);

const trendRows = [
  {
    topic: "가습기 추천 TOP3 비교", country_code: "KR", category: "living",
    source: "YouTube", source_name: "YouTube", source_url: "https://www.youtube.com/watch?v=abc123",
    source_score: 92, source_rank: 2, source_status: "success", observed_at: "2026-12-19T10:20:00Z",
    velocity_pct: 48, velocity_verified: true,
    revenue_category: "living_appliance", revenue_category_label: "리빙·꿀템", revenue_category_emoji: "🏠",
    affiliate_fit: true, shorts_fit: true, recommended_format: "both",
    recommended_format_label: "블로그 제휴 + 쇼츠 바이럴",
    opportunity_reason: "구매 의도(가습기) → 블로그 제휴 비교·추천에 적합 / 숏폼 신호(추천) → 첫 2초 후킹 쇼츠에 적합"
  },
  {
    topic: "경량패딩 추천", country_code: "KR", category: "fashion",
    source: "Google Trends KR", source_url: "https://trends.google.com/trending?geo=KR",
    source_score: 88, source_rank: 1, source_status: "success", observed_at: "2026-12-19T09:00:00Z",
    revenue_category: "fashion_beauty", revenue_category_label: "패션·뷰티", revenue_category_emoji: "👗",
    affiliate_fit: true, shorts_fit: true, kr_search_shopping: true, recommended_format: "both"
  },
  {
    topic: "프리미어리그 토트넘 경기 결과", country_code: "KR", category: "sports",
    source: "Google Trends KR", source_url: "https://trends.google.com/trending?geo=KR",
    source_score: 99, source_rank: 1, source_status: "success", observed_at: "2026-12-19T08:00:00Z",
    revenue_category: "other", revenue_category_label: "기타", revenue_category_emoji: "🗂️"
  },
  {
    topic: "가습기 무료 체험 이벤트", country_code: "KR", category: "living",
    source: "Untrusted provider", source_url: "javascript:alert(1)",
    source_score: 50, source_rank: 5, source_status: "success", observed_at: "2026-12-19T07:00:00Z",
    revenue_category: "living_appliance", revenue_category_label: "리빙·꿀템", revenue_category_emoji: "🏠",
    affiliate_fit: true, shorts_fit: false, recommended_format: "blog_affiliate"
  },
  {
    topic: "가습기 추천 TOP3 비교", country_code: "US", category: "living",
    source: "YouTube", source_url: "https://www.youtube.com/watch?v=us999",
    source_score: 85, source_rank: 1, source_status: "success", observed_at: "2026-12-19T09:30:00Z",
    revenue_category: "living_appliance", revenue_category_label: "리빙·꿀템", revenue_category_emoji: "🏠",
    affiliate_fit: true, shorts_fit: true, recommended_format: "both"
  },
  {
    topic: "야구 결승 경기 결과", country_code: "JP", category: "sports",
    source: "Google Trends JP", source_url: "https://trends.google.com/trending?geo=JP",
    source_score: 70, source_rank: 1, source_status: "success", observed_at: "2026-12-19T06:00:00Z",
    revenue_category: "other", revenue_category_label: "기타", revenue_category_emoji: "🗂️"
  }
];
const coverage = [
  { region: "KR", name: "대한민국", coverage_status: "observed", signal_count: 4, fresh_signal_count: 4, observation_count: 12, successful_source_count: 2, configured_source_count: 2, latest_observed_at: "2026-12-19T10:20:00Z" },
  { region: "US", name: "미국", coverage_status: "observed", signal_count: 1, fresh_signal_count: 1, observation_count: 5, successful_source_count: 1, configured_source_count: 1, latest_observed_at: "2026-12-19T09:30:00Z" },
  { region: "JP", name: "일본", coverage_status: "observed", signal_count: 1, fresh_signal_count: 1, observation_count: 3, successful_source_count: 1, configured_source_count: 1, latest_observed_at: "2026-12-19T06:00:00Z" },
  { region: "GB", name: "영국", coverage_status: "not_observed", signal_count: 0, fresh_signal_count: 0, observation_count: 0, successful_source_count: 0, configured_source_count: 1 },
  { region: "DE", name: "독일", coverage_status: "not_observed", signal_count: 0, fresh_signal_count: 0, observation_count: 0, successful_source_count: 0, configured_source_count: 1 }
];
const intelligence = {
  as_of: "2026-12-19T10:20:00Z",
  trends: trendRows,
  country_coverage: coverage,
  global_summary: {
    configured_market_count: 46, observed_market_count: 3, display_market_count: 3,
    observed_signal_count: 6, display_signal_count: 6, observed_source_count: 3, display_source_count: 3,
    coverage_pct: 6.5, display_coverage_pct: 6.5, fresh_observed_market_count: 3, stale_only_market_count: 0
  },
  cross_market_topics: [{ topic: "가습기 추천 TOP3 비교", regions: ["KR", "US"], market_count: 2, source_count: 2 }],
  cross_language_topics: [],
  relationships: [],
  category_summary: [{ category: "living", regions: ["KR", "US"], signal_count: 2, market_count: 2, source_count: 1 }],
  global_timeseries: [
    { date: "2026-12-17", observation_count: 3, market_count: 2, source_count: 2 },
    { date: "2026-12-18", observation_count: 5, market_count: 3, source_count: 3 }
  ],
  market_timeseries: [
    { date: "2026-12-18", region: "KR", observation_count: 4 },
    { date: "2026-12-19", region: "KR", observation_count: 4 }
  ],
  scan: { status: "success", item_count: 6, completed_at: "2026-12-19T10:20:00Z" },
  fallback_scan: null, fallback_scanned_regions: [], fallback_regions: []
};

const browser = await chromium.launch({ headless: true });
const result = { result: "failed" };

async function routeApp(page) {
  await page.route("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2", (route) =>
    route.fulfill({ status: 200, contentType: "application/javascript", body: `window.supabase = { createClient: () => ({ auth: {
      getSession: async () => ({ data: { session: { access_token: "mock-token", user: { id: "${userId}", email: "owner@nexus.test" } } }, error: null }),
      signOut: async () => ({ error: null })
    } }) };` })
  );
  await page.route("**/api/**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const json = (value, status = 200) => route.fulfill({ status, contentType: "application/json", body: JSON.stringify(value) });
    if (path === "/api/hosted/auth-config") return json({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" });
    if (path === "/api/hosted/session") return json({ authenticated: true, user: { user_id: userId } });
    if (path === "/api/hosted/workspaces") return json({ items: [{ workspace_id: workspaceId, workspace_name: "NEXUS Hero QA", member_role: "owner" }] });
    if (path.endsWith("/overview")) return json({ job_count: 0, queued_count: 0, review_pending_count: 0, published_count: 0, active_channel_count: 0, worker_activation: { render: false, upload: false, trends: false, account_deletion: false }, worker_health: "not_observed" });
    if (path.endsWith("/channels")) return json({ items: [] });
    if (path.endsWith("/studio-project")) return json({ project: null });
    if (path.endsWith("/studio-assets")) return json({ assets: [] });
    if (path.endsWith("/jobs")) return json({ items: [] });
    if (path.endsWith("/topic-queue")) return json({ items: [] });
    if (path.endsWith("/trend-approvals")) return json({ items: [] });
    if (path.endsWith("/schedules")) return json({ items: [] });
    if (path.endsWith("/analytics")) return json({ status: "not_connected", channels: [] });
    if (path.endsWith("/publish/report")) return json({ items: [] });
    if (path.includes("/naver-blog/drafts")) return json({ items: [] });
    if (path.endsWith("/preferences") && request.method() === "GET") return json({ configured: true, settings: { locale: "ko", layout: "intelligence", theme: "nexus", accent: "#4d8dff", card: "rounded", density: "comfortable", font: "pretendard", chart: "expanded" }, locale_persisted: true });
    if (path.endsWith("/preferences")) return json({ ok: true, locale_persisted: true });
    if (path.endsWith("/intelligence")) return json(intelligence);
    if (path.endsWith("/trends")) return json({ items: [], market_summary: {}, global_summary: intelligence.global_summary, country_coverage: coverage, cross_market_topics: [], category_summary: [], scan: { status: "success", item_count: 0 } });
    if (path.includes("/social/")) return json({ items: [] });
    return json({});
  });
}

try {
  /* ---------- 1. Desktop 1440: hero hierarchy + KR click + drill-down ---------- */
  step("desktop 1440 hero hierarchy");
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  const pageErrors = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  await routeApp(page);
  await page.goto("http://127.0.0.1:4173/workspace.html", { waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-map-point").length === 46, null, { timeout: 20000 });
  await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-kpi-card strong").length === 4, null, { timeout: 15000 });
  await page.waitForTimeout(500);

  const hero = await page.evaluate(() => {
    const root = document.querySelector("#global-intelligence-root");
    const box = (sel) => { const el = root.querySelector(sel); if (!el) return null; const r = el.getBoundingClientRect(); return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), bottom: Math.round(r.bottom) }; };
    const kpiCards = [...root.querySelectorAll(".ngi-kpis > .ngi-kpi-card")].map((el) => { const r = el.getBoundingClientRect(); return { y: Math.round(r.y), h: Math.round(r.height) }; });
    return {
      kpis: box(".ngi-kpis"), kpiCards, pipeline: box(".ngi-pipeline-overview"), map: box(".ngi-market-map"), frame: box(".ngi-map-frame"),
      viewport: { w: innerWidth, h: innerHeight }, scrollWidth: document.documentElement.scrollWidth,
      pipelineBodyHidden: root.querySelector(".ngi-pipeline-body")?.hidden === true
    };
  });
  assert(hero.kpis && hero.kpis.h <= 44, "KPI area is not the compact one-line chip bar: " + JSON.stringify(hero.kpis));
  assert(hero.kpiCards.length === 4 && hero.kpiCards.every((k) => k.h <= 38), "KPI chips are not compact: " + JSON.stringify(hero.kpiCards));
  assert(Math.abs(hero.kpiCards[0].y - hero.kpiCards[3].y) <= 2, "KPI chips wrapped onto multiple lines: " + JSON.stringify(hero.kpiCards));
  assert(hero.pipeline && hero.pipeline.h <= 70 && hero.pipelineBodyHidden, "Pipeline Overview is not folded to a compact bar: " + JSON.stringify({ pipeline: hero.pipeline, hidden: hero.pipelineBodyHidden }));
  assert(hero.frame && hero.frame.h >= 300 && hero.frame.h > hero.kpis.h * 5, "World map is not the first-screen hero: " + JSON.stringify(hero.frame));
  assert(hero.map.bottom <= hero.viewport.h + 1, "Map card extends below the first viewport: " + JSON.stringify({ map: hero.map, viewport: hero.viewport }));
  assert(hero.scrollWidth <= hero.viewport.w + 1, "Horizontal overflow: " + hero.scrollWidth);

  step("KR topic label click opens the right panel with KR Top 10");
  const krLabel = page.locator('#global-intelligence-root .ngi-topic-label[data-map-country="KR"]').first();
  await krLabel.waitFor({ state: "visible", timeout: 10000 });
  const krLabelPointer = await krLabel.evaluate((node) => getComputedStyle(node).pointerEvents);
  assert(krLabelPointer !== "none", "KR topic label still ignores pointer events: " + krLabelPointer);
  await krLabel.click();
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root .ngi-map-detail-head strong")?.textContent.includes("대한민국"), null, { timeout: 5000 });
  const krDetail = await page.evaluate(() => {
    const root = document.querySelector("#global-intelligence-root");
    const detail = root.querySelector("[data-map-detail]");
    const brief = detail.querySelector("[data-market-brief]");
    const rows = [...detail.querySelectorAll(".ngi-market-trend-row")].filter((row) => !row.hidden);
    return {
      heading: detail.querySelector(".ngi-map-detail-head strong")?.textContent.trim(),
      briefText: brief ? brief.innerText.replace(/\s+/g, " ").trim() : "",
      rows: rows.map((row) => ({
        text: row.textContent.replace(/\s+/g, " ").trim(),
        topic: row.querySelector("[data-trend-select]")?.dataset.trendTopic || "",
        source: row.querySelector("[data-trend-select]")?.dataset.trendSource || ""
      }))
    };
  });
  assert(krDetail.heading === "대한민국", "KR selection did not open 대한민국: " + krDetail.heading);
  assert(krDetail.briefText.includes("관측 신호") && krDetail.briefText.includes("최신성") && krDetail.briefText.includes("수익 기회"), "Market brief is missing: " + krDetail.briefText);
  assert(krDetail.rows.length >= 3, "KR Top 10 rows did not render: " + JSON.stringify(krDetail.rows));
  const topics = krDetail.rows.map((row) => row.topic);
  assert(topics[0] === "가습기 추천 TOP3 비교", "Creator-first ranking did not put the YouTube monetisable row first: " + JSON.stringify(topics));
  assert(topics.indexOf("경량패딩 추천") < topics.indexOf("프리미어리그 토트넘 경기 결과"), "Sports headline outranked the viral blog keyword: " + JSON.stringify(topics));
  await page.screenshot({ path: `${SHOT_DIR}/nexus-hero-kr-detail.png`, fullPage: false });

  step("Top 10 drill-down accordion");
  const ytRow = page.locator('#global-intelligence-root .ngi-market-trend-row').filter({ hasText: "가습기 추천 TOP3 비교" }).first();
  assert((await ytRow.locator("[data-drill-panel]").isHidden()), "Drill panel should start collapsed");
  await ytRow.locator("[data-drill-toggle]").click();
  await page.waitForFunction(() => {
    const row = [...document.querySelectorAll("#global-intelligence-root .ngi-market-trend-row")].find((node) => node.textContent.includes("가습기 추천 TOP3 비교"));
    const panel = row?.querySelector("[data-drill-panel]");
    return panel && !panel.hidden;
  }, null, { timeout: 5000 });
  const drill = await ytRow.evaluate((row) => {
    const panel = row.querySelector("[data-drill-panel]");
    const source = panel.querySelector("[data-drill-source]");
    const ctaBlog = panel.querySelector("[data-drill-cta].is-blog, .ngi-drill-cta.is-blog");
    const ctaVideo = panel.querySelector(".ngi-drill-cta.is-video");
    return {
      text: panel.innerText.replace(/\s+/g, " ").trim(),
      sourceHref: source?.getAttribute("href") || "",
      sourceTarget: source?.getAttribute("target") || "",
      sourceRel: source?.getAttribute("rel") || "",
      spread: [...panel.querySelectorAll(".ngi-drill-spread-chip")].map((node) => node.textContent.trim()),
      blogText: ctaBlog?.textContent.trim() || "",
      videoText: ctaVideo?.textContent.trim() || "",
      blocks: panel.querySelectorAll(".ngi-drill-block").length
    };
  });
  assert(drill.blocks === 4, "Drill panel should show 4 context blocks + actions: " + drill.blocks);
  assert(drill.sourceHref === "https://www.youtube.com/watch?v=abc123" && drill.sourceTarget === "_blank" && drill.sourceRel.includes("noopener") && drill.sourceRel.includes("noreferrer"), "Original link is not a safe new-tab anchor: " + JSON.stringify(drill));
  assert(/YouTube 신호/.test(drill.text) && /가습기|리빙/.test(drill.text), "Korean summary/context is missing: " + drill.text.slice(0, 300));
  assert(drill.spread.some((label) => label.includes("미국")) && /함께 뜨는 나라/.test(drill.text), "Co-observed market list is missing: " + JSON.stringify(drill.spread));
  assert(/제휴/.test(drill.text) && /쇼츠/.test(drill.text) && /수익/.test(drill.text), "Monetisation reason block is missing: " + drill.text.slice(0, 500));
  assert(drill.blogText.includes("블로그 매거진 제작") && drill.videoText.includes("쇼츠 제작"), "One-click blog/Shorts buttons are missing: " + JSON.stringify(drill));
  await page.screenshot({ path: `${SHOT_DIR}/nexus-hero-kr-drilldown.png`, fullPage: false });

  step("unsafe URL stays out of the drill link");
  const unsafeRow = page.locator('#global-intelligence-root .ngi-market-trend-row').filter({ hasText: "가습기 무료 체험 이벤트" }).first();
  await unsafeRow.locator("[data-drill-toggle]").click();
  const unsafeState = await unsafeRow.evaluate((row) => ({
    anchors: [...row.querySelectorAll("[data-drill-panel] a")].map((a) => a.getAttribute("href") || ""),
    text: row.querySelector("[data-drill-panel]").innerText.replace(/\s+/g, " ").trim()
  }));
  assert(!unsafeState.anchors.some((href) => /^javascript:/i.test(href)), "Unsafe javascript URL became a link: " + JSON.stringify(unsafeState.anchors));
  assert(unsafeState.text.includes("원문 링크가 제공되지 않았습니다"), "Missing-link notice is absent: " + unsafeState.text.slice(0, 200));

  step("one-click blog magazine CTA hands the trend to Studio");
  await ytRow.locator(".ngi-drill-cta.is-blog").click();
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"), null, { timeout: 8000 });
  const studioHandoff = await page.evaluate(() => ({
    topic: document.querySelector("#topic")?.value || "",
    badge: document.querySelector("[data-studio-format-badge]")?.textContent.trim() || "",
    badgeFormat: document.querySelector("[data-studio-format-badge]")?.dataset.format || "",
    viewFormat: document.querySelector("#view-studio")?.dataset.studioFormat || ""
  }));
  assert(studioHandoff.topic === "가습기 추천 TOP3 비교" && studioHandoff.badgeFormat === "blog", "Blog CTA did not load the Studio magazine draft: " + JSON.stringify(studioHandoff));
  await page.locator('.nav [data-menu="intelligence"]').click();
  await page.waitForFunction(() => document.querySelector("#view-dashboard")?.classList.contains("active"), null, { timeout: 5000 });

  step("KR pin pointer tap selects the market (hub clue path)");
  const krHit = page.locator('#global-intelligence-root .ngi-map-point[data-map-country="KR"] .ngi-map-hit');
  assert(await krHit.count() === 1, "KR pin has no enlarged hit circle");
  const hitBox = await krHit.evaluate((node) => { const r = node.getBoundingClientRect(); return { w: r.width, h: r.height }; });
  assert(hitBox.w >= 16 && hitBox.h >= 16, "KR pin hit target is too small: " + JSON.stringify(hitBox));
  // Select another market first, then tap the KR hub so the selection has to change.
  await page.locator('#global-intelligence-root .ngi-country-shape[data-map-country="US"]').dispatchEvent("click");
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root .ngi-map-detail-head strong")?.textContent.includes("미국"), null, { timeout: 5000 });
  await krHit.click({ force: true });
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root .ngi-map-detail-head strong")?.textContent.includes("대한민국"), null, { timeout: 5000 });
  const krSelected = await page.evaluate(() => ({
    shape: document.querySelector('#global-intelligence-root .ngi-country-shape[data-map-country="KR"]')?.classList.contains("is-selected") === true,
    point: document.querySelector('#global-intelligence-root .ngi-map-point[data-map-country="KR"]')?.classList.contains("is-selected") === true,
    rows: [...document.querySelectorAll("#global-intelligence-root .ngi-market-trend-row")].filter((row) => !row.hidden && row.textContent.includes("가습기")).length
  }));
  assert(krSelected.shape && krSelected.point && krSelected.rows > 0, "KR hub tap did not select KR with its trends: " + JSON.stringify(krSelected));
  assert(pageErrors.length === 0, "Page errors on desktop: " + JSON.stringify(pageErrors));
  await context.close();

  /* ---------- 2. Mobile 390×844: expanded map has no 0% ring overlap ---------- */
  step("mobile 390 expanded map and KR drill-down");
  const mobileContext = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 });
  const mobile = await mobileContext.newPage();
  const mobileErrors = [];
  mobile.on("pageerror", (error) => mobileErrors.push(error.message));
  await routeApp(mobile);
  await mobile.goto("http://127.0.0.1:4173/workspace.html", { waitUntil: "domcontentloaded" });
  await mobile.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-map-point").length === 46, null, { timeout: 20000 });
  const mobileHero = await mobile.evaluate(() => {
    const root = document.querySelector("#global-intelligence-root");
    const kpis = root.querySelector(".ngi-kpis")?.getBoundingClientRect();
    return { kpiHeight: Math.round(kpis?.height || 0), scrollWidth: document.documentElement.scrollWidth, innerWidth };
  });
  assert(mobileHero.kpiHeight <= 96, "Mobile KPI chip bar is too tall: " + JSON.stringify(mobileHero));
  assert(mobileHero.scrollWidth <= mobileHero.innerWidth + 1, "Mobile horizontal overflow: " + JSON.stringify(mobileHero));
  await mobile.locator("[data-map-expand]").click();
  await mobile.waitForFunction(() => document.querySelector("#global-intelligence-root .ngi-market-map.is-map-expanded"));
  await mobile.waitForTimeout(300);
  const expanded = await mobile.evaluate(() => {
    const root = document.querySelector("#global-intelligence-root");
    const map = root.querySelector(".ngi-market-map.is-map-expanded");
    const pipeline = root.querySelector(".ngi-pipeline-overview");
    const gauge = root.querySelector(".ngi-gauge");
    const visible = (el) => { if (!el) return false; const s = getComputedStyle(el); const r = el.getBoundingClientRect(); return s.display !== "none" && s.visibility !== "hidden" && r.width > 0 && r.height > 0; };
    const top = root.querySelector(".ngi-top-markets")?.getBoundingClientRect();
    const g = gauge?.getBoundingClientRect();
    return {
      pipelineVisible: visible(pipeline), gaugeVisible: visible(gauge),
      overlapsTopMarkets: Boolean(top && g && g.left < top.right && g.right > top.left && g.top < top.bottom && g.bottom > top.top),
      topMarketsVisible: visible(root.querySelector(".ngi-top-markets")),
      frameHeight: Math.round(map.querySelector(".ngi-map-frame").getBoundingClientRect().height),
      scrollWidth: document.documentElement.scrollWidth, innerWidth
    };
  });
  assert(!expanded.pipelineVisible && !expanded.gaugeVisible && !expanded.overlapsTopMarkets, "0% pipeline ring is still visible/overlapping in the mobile expanded map: " + JSON.stringify(expanded));
  assert(expanded.topMarketsVisible && expanded.frameHeight >= 240, "Expanded mobile map/Top Markets is not visible: " + JSON.stringify(expanded));
  assert(expanded.scrollWidth <= expanded.innerWidth + 1, "Mobile expanded map overflows horizontally: " + JSON.stringify(expanded));
  await mobile.screenshot({ path: `${SHOT_DIR}/nexus-hero-mobile-expanded.png`, fullPage: false });

  const krMobileLabel = mobile.locator('#global-intelligence-root .ngi-topic-label[data-map-country="KR"]').first();
  if (await krMobileLabel.count()) {
    await krMobileLabel.click();
  } else {
    await mobile.locator('#global-intelligence-root .ngi-map-point[data-map-country="KR"] .ngi-map-hit').click({ force: true });
  }
  await mobile.waitForFunction(() => document.querySelector("#global-intelligence-root .ngi-map-detail-head strong")?.textContent.includes("대한민국"), null, { timeout: 5000 }).catch(async (error) => {
    const state = await mobile.evaluate(() => {
      const root = document.querySelector("#global-intelligence-root");
      return {
        heading: root.querySelector(".ngi-map-detail-head strong")?.textContent || "",
        selected: root.querySelector(".ngi-country-shape.is-selected")?.dataset.mapCountry || "",
        detailIdle: root.querySelector("[data-map-detail]")?.classList.contains("is-idle"),
        labelBox: (() => { const el = root.querySelector('.ngi-topic-label[data-map-country="KR"]'); if (!el) return null; const r = el.getBoundingClientRect(); return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), pe: getComputedStyle(el).pointerEvents }; })()
      };
    });
    throw new Error(error.message + " state=" + JSON.stringify(state));
  });
  const mobileKr = mobile.locator("#global-intelligence-root .ngi-market-trend-row").first();
  await mobileKr.locator("[data-drill-toggle]").click();
  await mobile.waitForFunction(() => {
    const row = document.querySelector("#global-intelligence-root .ngi-market-trend-row");
    const panel = row?.querySelector("[data-drill-panel]");
    return panel && !panel.hidden;
  }, null, { timeout: 5000 });
  const mobileDrill = await mobileKr.evaluate((row) => {
    const r = row.querySelector("[data-drill-panel]").getBoundingClientRect();
    return { width: Math.round(r.width), text: row.querySelector("[data-drill-panel]").innerText.replace(/\s+/g, " ").slice(0, 160), scrollWidth: document.documentElement.scrollWidth, innerWidth };
  });
  assert(mobileDrill.width > 180 && mobileDrill.text.includes("원문"), "Mobile drill panel did not render: " + JSON.stringify(mobileDrill));
  assert(mobileDrill.scrollWidth <= mobileDrill.innerWidth + 1, "Mobile drill panel overflows horizontally: " + JSON.stringify(mobileDrill));
  await mobile.screenshot({ path: `${SHOT_DIR}/nexus-hero-mobile-kr-drilldown.png`, fullPage: false });
  assert(mobileErrors.length === 0, "Page errors on mobile: " + JSON.stringify(mobileErrors));
  await mobileContext.close();

  result.result = "passed";
  result.checks = [
    "desktop-1440-compact-kpi-chip-bar",
    "pipeline-folded-map-hero",
    "kr-topic-label-click",
    "kr-market-brief",
    "creator-first-top10-ranking",
    "drilldown-5-elements",
    "safe-external-link",
    "one-click-blog-studio-handoff",
    "kr-pin-hit-target-17",
    "mobile-expanded-no-gauge-overlap",
    "mobile-kr-drilldown"
  ];
  result.screenshots = ["nexus-hero-kr-detail.png", "nexus-hero-kr-drilldown.png", "nexus-hero-mobile-expanded.png", "nexus-hero-mobile-kr-drilldown.png"];
  process.stdout.write(JSON.stringify(result, null, 2) + "\n");
  await browser.close();
  process.exit(0);
} catch (error) {
  result.error = error.message;
  process.stdout.write(JSON.stringify(result, null, 2) + "\n");
  await browser.close();
  process.exit(1);
}
