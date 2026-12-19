import { chromium } from "playwright";
import { mkdir } from "node:fs/promises";

/* NEXUS translation coverage + country Top 10 smoke (2026-12-18)
   - every non-Korean title in the 100-row response is translated (batch queue,
     not only the first few): Spanish / Arabic / German / Japanese / Vietnamese
     titles well past row 30 receive a Korean reading
   - the "확산 중인 트렌드" card (showSpreadFocus) renders Korean-first with the
     original underneath, even when the title was still pending at click time
   - selecting a country loads that market's own signals (Top 10 by default) with
     the full, untruncated title; the "최신 신호" metric card expands the rest
   - Trending Opportunities lists 10 rows
   Screenshots go to NEXUS_SCREENSHOT_DIR (default: screenshots/). */

const SHOT_DIR = process.env.NEXUS_SCREENSHOT_DIR || "screenshots";
await mkdir(SHOT_DIR, { recursive: true });
const workspaceId = "wsp_66666666-6666-4666-8666-666666666666";

const browser = await chromium.launch({ headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 950 } });
const page = await context.newPage();
const errors = [];
page.on("console", message => { if (message.type() === "error" && !/Failed to load resource|net::ERR/.test(message.text())) errors.push(message.text()); });
page.on("pageerror", error => errors.push("PAGE: " + error.message));
const assert = (condition, message) => { if (!condition) throw new Error(message); };

const translateRequests = [];
const KOREAN_TITLES = {
  "aplazamiento de prueba en colombia - el tiempo": "콜롬비아 재판 연기 소식",
  "usa: auch us-senat überstimmt donald trumps veto im fall epstein - die zeit": "미국: 상원, 트럼프 거부권마저 뒤집었다 — 엡스타인 사건",
  "reforma tributaria en vivo: senado debate 16 artículos nuevos - el espectador": "세금 개혁 생중계: 상원, 새 조항 16개 논쟁 중",
  "ترامب يستخدم الفيتو ضد مشروع نشر ملفات إبستين قبل دقائق من انتهاء المهلة - bbc": "트럼프, 기한 몇 분 전 엡스타인 파일 공개 법안에 거부권",
  "オープン戦": "오픈전(시범 경기)",
  "dự báo các tỉnh thành sắp mưa dông từ đêm mai do không khí lạnh mạnh - laodong.vn": "내일 밤부터 강한 한기로 여러 성에 소나기 예보",
  "cá": "물고기",
  "dự báo thời tiết hôm nay": "오늘의 날씨 예보"
};

let releaseTranslations = false;
const heldResolvers = [];
const waitForRelease = () => new Promise(resolve => { if (releaseTranslations) resolve(); else heldResolvers.push(resolve); });
const releaseAllTranslations = () => { releaseTranslations = true; heldResolvers.splice(0).forEach(resolve => resolve()); };

const trend = (overrides) => ({
  category: "technology", source_status: "success", stale: false, source_score: 72,
  observed_at: "2026-12-18T03:00:00Z", velocity_pct: 0, ...overrides
});

/* 60 collected trends: rows 0–11 are Korean; rows 30, 31, 38, 45, 50 are the
   featured German / Spanish / Arabic / Japanese / Vietnamese titles past row 30. */
const GLOBAL_TOPICS = [
  { code: "KR", topic: "경량패딩", source: "KR 검색·쇼핑 큐레이션" },
  { code: "KR", topic: "가습기", source: "KR 검색·쇼핑 큐레이션" },
  { code: "KR", topic: "비니", source: "KR 검색·쇼핑 큐레이션" },
  { code: "KR", topic: "AI안경", source: "KR 검색·쇼핑 큐레이션" },
  { code: "KR", topic: "공기청정기", source: "KR 검색·쇼핑 큐레이션" },
  { code: "KR", topic: "로봇청소기", source: "KR 검색·쇼핑 큐레이션" },
  { code: "KR", topic: "에어프라이어", source: "KR 검색·쇼핑 큐레이션" },
  { code: "KR", topic: "어그부츠", source: "KR 검색·쇼핑 큐레이션" },
  { code: "KR", topic: "무드등", source: "KR 검색·쇼핑 큐레이션" },
  { code: "KR", topic: "AI 노트북", source: "KR 검색·쇼핑 큐레이션" },
  { code: "KR", topic: "스마트워치", source: "KR 검색·쇼핑 큐레이션" },
  { code: "KR", topic: "크리스마스 케이크", source: "KR 검색·쇼핑 큐레이션" },
  { code: "CO", topic: "Aplazamiento de prueba en Colombia - El Tiempo", source: "Google News CO" },
  ...Array.from({ length: 17 }, (_, index) => ({
    code: ["US", "GB", "MX", "AR", "CL", "ES"][index % 6],
    topic: `Noticias locales del mercado numero ${index + 1} - Diario ${index + 1}`,
    source: "Google News"
  })),
  { code: "DE", topic: "USA: Auch US-Senat überstimmt Donald Trumps Veto im Fall Epstein - DIE ZEIT", source: "Google News DE" },
  { code: "CO", topic: "Reforma tributaria en vivo: Senado debate 16 artículos nuevos - El Espectador", source: "Google News CO" },
  ...Array.from({ length: 6 }, (_, index) => ({
    code: ["ES", "AR", "MX", "CL"][index % 4],
    topic: `Ultimas noticias economicas de la region numero ${index + 1}`,
    source: "Google News"
  })),
  { code: "EG", topic: "ترامب يستخدم الفيتو ضد مشروع نشر ملفات إبستين قبل دقائق من انتهاء المهلة - BBC", source: "Google News EG" },
  ...Array.from({ length: 6 }, (_, index) => ({
    code: ["DE", "AT", "CH"][index % 3],
    topic: `Lokale Nachrichten aus der Region Nummer ${index + 1}`,
    source: "Google News"
  })),
  { code: "JP", topic: "オープン戦", source: "Google Trends JP" },
  ...Array.from({ length: 4 }, (_, index) => ({
    code: ["ES", "AR", "MX", "CL"][index % 4],
    topic: `Titulares del dia en el senado numero ${index + 1}`,
    source: "Google News"
  })),
  { code: "VN", topic: "Dự báo các tỉnh thành sắp mưa dông từ đêm mai do không khí lạnh mạnh - Laodong.vn", source: "Google News VN" },
  ...Array.from({ length: 7 }, (_, index) => ({
    code: "VN",
    topic: `Tin tức địa phương nổi bật số ${index + 1} hôm nay`,
    source: "Google News VN"
  })),
  { code: "VN", topic: "cá", source: "Google Trends VN" },
  { code: "VN", topic: "Dự báo thời tiết hôm nay", source: "Google Trends VN" },
  /* The workspace-wide snapshot carries the full VN list (12 rows): selecting VN
     renders it locally with zero region-API requests. */
  { code: "VN", topic: "Tin nóng trong nước số 1 chiều nay", source: "Google News VN" },
  { code: "VN", topic: "Tin nóng trong nước số 2 chiều nay", source: "Google News VN" }
];

const VN_REGION_TOPICS = [
  "Dự báo các tỉnh thành sắp mưa dông từ đêm mai do không khí lạnh mạnh - Laodong.vn",
  "cá",
  "Dự báo thời tiết hôm nay",
  ...Array.from({ length: 9 }, (_, index) => `Tin nóng trong nước số ${index + 1} chiều nay`)
];

const coverage = [
  { region: "KR", name: "대한민국", coverage_status: "observed", signal_count: 12, fresh_signal_count: 12, successful_source_count: 1, configured_source_count: 1, observation_count: 20, latest_observed_at: "2026-12-18T03:00:00Z" },
  { region: "CO", name: "콜롬비아", coverage_status: "observed", signal_count: 3, fresh_signal_count: 3, successful_source_count: 2, configured_source_count: 2, observation_count: 9, latest_observed_at: "2026-12-18T03:00:00Z" },
  { region: "DE", name: "독일", coverage_status: "observed", signal_count: 4, fresh_signal_count: 4, successful_source_count: 2, configured_source_count: 2, observation_count: 12, latest_observed_at: "2026-12-18T03:00:00Z" },
  { region: "EG", name: "이집트", coverage_status: "observed", signal_count: 2, fresh_signal_count: 2, successful_source_count: 2, configured_source_count: 2, observation_count: 4, latest_observed_at: "2026-12-18T03:00:00Z" },
  { region: "JP", name: "일본", coverage_status: "observed", signal_count: 2, fresh_signal_count: 2, successful_source_count: 2, configured_source_count: 2, observation_count: 5, latest_observed_at: "2026-12-18T03:00:00Z" },
  { region: "VN", name: "베트남", coverage_status: "observed", signal_count: 12, fresh_signal_count: 12, successful_source_count: 2, configured_source_count: 2, observation_count: 102, latest_observed_at: "2026-12-18T02:26:00Z" }
];

const globalTrends = GLOBAL_TOPICS.map((item, index) => trend({
  country_code: item.code, topic: item.topic, source: item.source, source_name: item.source,
  source_rank: 1, source_score: 100 - index, velocity_pct: index % 5 === 0 ? 12.5 : 0
}));
const vnTrends = VN_REGION_TOPICS.map((topic, index) => trend({
  country_code: "VN", topic, source: index < 2 ? "Google News VN" : "Google News VN", source_name: index < 2 ? "Google News VN" : "Google News VN",
  source_rank: 1, source_score: 100 - index, velocity_pct: 0
}));

const payloadFor = (region) => ({
  as_of: "2026-12-18T03:00:00Z",
  selected_region: region || null,
  trends: region === "VN" ? vnTrends : globalTrends,
  country_coverage: coverage,
  global_summary: { configured_market_count: 46, observed_market_count: 6, observed_signal_count: globalTrends.length, observed_source_count: 9, coverage_pct: 13.0 },
  cross_market_topics: [
    { topic: "Referendum nacional en la region andina", regions: ["CO", "CL", "AR"], market_count: 3, source_count: 3 }
  ],
  relationships: [],
  category_summary: [{ category: "technology", regions: ["KR", "DE"], signal_count: 6, market_count: 2, source_count: 2 }],
  global_timeseries: [
    { date: "2026-12-17", observation_count: 6, market_count: 4, source_count: 4 },
    { date: "2026-12-18", observation_count: 12, market_count: 6, source_count: 6 }
  ],
  market_timeseries: [
    { date: "2026-12-17", region: "VN", observation_count: 20 },
    { date: "2026-12-18", region: "VN", observation_count: 30 }
  ],
  scan: { status: "success", item_count: globalTrends.length, completed_at: "2026-12-18T03:00:00Z" },
  fallback_scan: null, fallback_scanned_regions: [], fallback_regions: []
});

try {
  await page.route("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2", route =>
    route.fulfill({
      status: 200, contentType: "application/javascript",
      body: `window.supabase = { createClient: () => ({ auth: {
        getSession: async () => ({ data: { session: { access_token: "mock-token", user: { id: "11111111-1111-4111-8111-111111111111", email: "owner@nexus.test" } } }, error: null }),
        signOut: async () => ({ error: null })
      } }) };`
    })
  );
  await page.route("http://127.0.0.1:8000/**", async route => {
    const url = new URL(route.request().url());
    const json = (value, status = 200) => route.fulfill({ status, contentType: "application/json", headers: { "access-control-allow-origin": "*" }, body: JSON.stringify(value) });
    if (url.pathname === "/health") return json({ ok: true, version: "0.7.0-mock" });
    if (url.pathname === "/v1/assets") return json({ items: [] });
    if (url.pathname === "/v1/generation-jobs") return json([]);
    return json({ detail: "not found" }, 404);
  });
  await page.route("http://127.0.0.1:4173/api/**", async route => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const json = value => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(value) });
    if (path === "/api/hosted/auth-config") return json({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" });
    if (path === "/api/hosted/session") return json({ authenticated: true, user: { user_id: "11111111-1111-4111-8111-111111111111" } });
    if (path === "/api/hosted/workspaces") return json({ items: [{ workspace_id: workspaceId, workspace_name: "NEXUS Translation QA", member_role: "owner" }] });
    if (path.endsWith("/overview")) return json({ job_count: 0, queued_count: 0, review_pending_count: 0, published_count: 0, active_channel_count: 0, worker_activation: { render: false, upload: false, trends: false }, worker_health: "not_observed" });
    if (path.endsWith("/channels")) return json({ items: [] });
    if (path.endsWith("/studio-project")) return json({ project: null });
    if (path.endsWith("/studio-assets")) return json({ assets: [] });
    if (path.endsWith("/jobs") || path.endsWith("/topic-queue") || path.endsWith("/trend-approvals") || path.endsWith("/schedules")) return json({ items: [] });
    if (path.endsWith("/intelligence")) return json(payloadFor((url.searchParams.get("region") || "").toUpperCase()));
    if (path.endsWith("/translate")) {
      const titles = url.searchParams.getAll("q");
      translateRequests.push(titles);
      await waitForRelease();
      return json({
        target: "ko", provider: "mock_translation", persisted: false,
        items: titles.map(title => ({
          source: title,
          text: KOREAN_TITLES[title.trim().toLowerCase()] || "번역된 제목",
          translated: true, reason: "translated"
        }))
      });
    }
    if (path.endsWith("/trends")) return json({ items: [], country_coverage: [], cross_market_topics: [], category_summary: [], global_timeseries: [], scan: { status: "success", item_count: 0 } });
    if (path.endsWith("/preferences") && request.method() === "GET") return json({ configured: true, settings: { locale: "ko", layout: "intelligence", theme: "nexus", accent: "#4d8dff", card: "rounded", density: "comfortable", font: "pretendard", chart: "expanded" }, locale_persisted: true });
    if (path.endsWith("/preferences") && request.method() === "PUT") return json({ ok: true, locale_persisted: true });
    if (path.endsWith("/analytics")) return json({ status: "not_connected", channels: [] });
    if (path.includes("/social/")) return json({ items: [] });
    return json({});
  });

  await page.goto("http://127.0.0.1:4173/workspace.html", { waitUntil: "domcontentloaded" });
  await page.waitForSelector(".nav [data-menu]", { timeout: 20000 });
  await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-map-point").length > 0, null, { timeout: 20000 });
  await page.waitForTimeout(800);

  /* The dashboard starts the background translation queue for every non-Korean
     title as soon as the snapshot lands (held here until the spread-focus check). */
  await page.waitForFunction(() => true, null, { timeout: 2000 }).catch(() => {});
  const startedAt = Date.now();
  while (!translateRequests.length && Date.now() - startedAt < 8000) await page.waitForTimeout(100);
  assert(translateRequests.length >= 1, "the dashboard never requested missing translations");
  assert(translateRequests[0].length <= 25, "a translate batch exceeded the 25-title limit: " + translateRequests[0].length);

  /* 1) 확산 중인 트렌드 카드: click a country pin while its title is still pending.
        The card must carry data-ko-source and turn Korean-first once the text lands. */
  const coPin = page.locator('#global-intelligence-root .ngi-map-point[data-map-country="CO"]');
  await coPin.click({ force: true });
  await page.waitForSelector("#global-intelligence-root [data-spread-focus]:not([hidden])", { timeout: 5000 });
  const pendingSpread = await page.evaluate(() => {
    const strong = document.querySelector("#global-intelligence-root [data-spread-focus] .ngi-spread-title strong");
    return {
      text: strong?.textContent?.trim() || "",
      koSource: strong?.dataset?.koSource || "",
      koMode: strong?.dataset?.koMode || ""
    };
  });
  assert(pendingSpread.text === "Aplazamiento de prueba en Colombia - El Tiempo",
    "spread card did not show the clicked trend title: " + JSON.stringify(pendingSpread));
  assert(pendingSpread.koSource && pendingSpread.koMode === "line",
    "spread card title is missing data-ko-source/data-ko-mode=line: " + JSON.stringify(pendingSpread));

  releaseAllTranslations();
  await page.waitForFunction(() => {
    const strong = document.querySelector("#global-intelligence-root [data-spread-focus] .ngi-spread-title strong");
    const original = document.querySelector("#global-intelligence-root [data-spread-focus] .ngi-spread-title .ngi-title-ko");
    return strong && strong.textContent.includes("콜롬비아 재판 연기 소식")
      && original && original.textContent.includes("Aplazamiento de prueba");
  }, null, { timeout: 10000 });

  /* 2) Every featured foreign title past row 30 — Spanish, Arabic, German,
        Japanese, Vietnamese — receives its Korean reading. */
  const featuredSnippets = ["미국: 상원, 트럼프 거부권마저 뒤집었다", "세금 개혁 생중계", "트럼프, 기한 몇 분 전", "오픈전", "내일 밤부터 강한 한기"];
  try {
    await page.waitForFunction((snippets) => {
      const text = document.querySelector("#global-intelligence-root")?.textContent || "";
      return snippets.every(snippet => text.includes(snippet));
    }, featuredSnippets, { timeout: 20000 });
  } catch (error) {
    const diag = await page.evaluate((snippets) => {
      const text = document.querySelector("#global-intelligence-root")?.textContent || "";
      return {
        missing: snippets.filter(snippet => !text.includes(snippet)),
        untranslatedNodes: [...document.querySelectorAll("#global-intelligence-root [data-ko-source]")]
          .filter(node => !/[\uac00-\ud7a3]/.test(node.textContent))
          .slice(0, 5).map(node => node.textContent.slice(0, 60)),
        koSourceNodes: document.querySelectorAll("#global-intelligence-root [data-ko-source]").length
      };
    }, featuredSnippets);
    throw new Error("featured titles missing after translation: " + JSON.stringify(diag)
      + " batches=" + JSON.stringify(translateRequests.map(batch => batch.length)));
  }

  const sentTitles = translateRequests.flat();
  assert(translateRequests.length >= 2, "more than 25 foreign titles must span several batches: " + JSON.stringify(translateRequests.map(batch => batch.length)));
  assert(translateRequests.every(batch => batch.length <= 25), "batch over 25 titles: " + JSON.stringify(translateRequests.map(batch => batch.length)));
  assert(sentTitles.some(title => /Reforma tributaria en vivo/i.test(title)), "Spanish row 31 title was never requested");
  assert(sentTitles.some(title => /ترامب/.test(title)), "Arabic row 38 title was never requested");
  assert(sentTitles.some(title => /Auch US-Senat/i.test(title)), "German row 30 title was never requested");
  assert(sentTitles.some(title => /Dự báo các tỉnh thành/i.test(title)), "Vietnamese row 50 title was never requested");
  assert(sentTitles.length >= 45, "the queue did not cover the whole response: " + sentTitles.length);

  const collectedTranslations = await page.evaluate(() => {
    const strongs = [...document.querySelectorAll("#global-intelligence-root [data-ko-source][data-ko-mode='line']")]
      .map(node => node.textContent.trim());
    return strongs.filter(text => /[\uac00-\ud7a3]/.test(text));
  });
  assert(collectedTranslations.some(text => text.includes("세금 개혁 생중계")), "the 100-row list did not show the translated Spanish title");
  assert(collectedTranslations.some(text => text.includes("트럼프, 기한 몇 분 전")), "the 100-row list did not show the translated Arabic title");

  /* 3) Trending Opportunities lists 10 rows, not 4. */
  const trendingCount = await page.locator("#global-intelligence-root .ngi-trending-item").count();
  assert(trendingCount === 10, "Trending Opportunities must list 10 trends: " + trendingCount);

  await page.screenshot({ path: `${SHOT_DIR}/translation-coverage-global-1440.png`, fullPage: false });

  /* 4) Select Vietnam: its own market inventory (12 signals -> Top 10 visible,
        2 overflow) loads with full, untruncated Korean-first titles. */
  await page.evaluate(() => {
    const select = document.querySelector('#global-intelligence-root [data-filter="country"]');
    select.value = "VN";
    select.dispatchEvent(new Event("change", { bubbles: true }));
  });
  await page.waitForFunction(() => {
    const detail = document.querySelector("#global-intelligence-root [data-map-detail]");
    return detail && detail.querySelectorAll("[data-country-spread-row]").length >= 12;
  }, null, { timeout: 15000 });

  await page.waitForFunction(() => {
    const detail = document.querySelector("#global-intelligence-root [data-map-detail]");
    return detail && [...detail.querySelectorAll("[data-country-spread-row] strong")].some(node => node.textContent.includes("오늘의 날씨 예보"));
  }, null, { timeout: 15000 });

  const vnPanel = await page.evaluate(() => {
    const detail = document.querySelector("#global-intelligence-root [data-map-detail]");
    const rows = [...detail.querySelectorAll("[data-country-spread-row]")];
    const visibleRows = rows.filter(row => !row.hidden && row.getClientRects().length > 0);
    const titles = rows.map(row => {
      const strong = row.querySelector(".ngi-market-trend-main strong");
      return {
        text: strong?.textContent?.trim() || "",
        original: row.querySelector(".ngi-title-ko, .ngi-trend-original")?.textContent?.trim() || "",
        whiteSpace: strong ? getComputedStyle(strong).whiteSpace : "",
        textOverflow: strong ? getComputedStyle(strong).textOverflow : "",
        overflow: strong ? getComputedStyle(strong).overflow : ""
      };
    });
    const kpi = detail.querySelector("[data-market-signals-btn]");
    const count = detail.querySelector("[data-market-trends-count]");
    return {
      rows: rows.length,
      visible: visibleRows.length,
      overflow: detail.querySelectorAll("[data-country-spread-row][data-market-row-overflow]").length,
      countText: count?.textContent?.trim() || "",
      kpiText: kpi?.textContent?.replace(/\s+/g, " ").trim() || "",
      kpiExpanded: kpi?.getAttribute("aria-expanded"),
      kpiTag: kpi?.tagName || "",
      titles,
      detailTrendArticles: detail.querySelectorAll('[data-detail-pane="trend"] article').length,
      detailOverflow: detail.querySelectorAll('[data-detail-pane="trend"] [data-market-row-overflow]').length
    };
  });
  assert(vnPanel.rows === 12, "VN market panel should render all 12 region signals: " + JSON.stringify(vnPanel));
  assert(vnPanel.visible === 10, "VN market panel Top 10 must be visible by default: " + JSON.stringify(vnPanel));
  assert(vnPanel.overflow === 2, "rows past Top 10 must be marked as overflow: " + JSON.stringify(vnPanel));
  assert(vnPanel.kpiTag === "BUTTON", "the 최신 신호 metric card must be a button: " + JSON.stringify(vnPanel));
  assert(/최신 신호\s*12/.test(vnPanel.kpiText), "최신 신호 card should show the market fresh count: " + vnPanel.kpiText);
  assert(vnPanel.countText.includes("10") && vnPanel.countText.includes("트렌드"), "market list header should show Top 10: " + vnPanel.countText);
  assert(vnPanel.titles.every(title => !title.text.endsWith("…")), "a market trend title is still truncated: " + JSON.stringify(vnPanel.titles.map(title => title.text)));
  assert(vnPanel.titles.every(title => title.textOverflow === "clip" && title.whiteSpace !== "nowrap"), "market trend titles still clip with ellipsis: " + JSON.stringify(vnPanel.titles[0]));
  const longTitle = vnPanel.titles.find(title => title.text.includes("내일 밤부터 강한 한기"));
  assert(longTitle && longTitle.original.includes("Dự báo các tỉnh thành"), "long VN title must show Korean first with the original underneath: " + JSON.stringify(vnPanel.titles[0]));
  await page.locator("#global-intelligence-root [data-map-detail]").screenshot({ path: `${SHOT_DIR}/translation-coverage-vn-top10.png` });

  /* Clicking the 최신 신호 card expands the remaining rows and the 트렌드 상세 list. */
  await page.locator("#global-intelligence-root [data-market-signals-btn]").click();
  await page.waitForFunction(() => {
    const detail = document.querySelector("#global-intelligence-root [data-map-detail]");
    const kpi = detail.querySelector("[data-market-signals-btn]");
    return kpi?.getAttribute("aria-expanded") === "true";
  }, null, { timeout: 4000 });
  const expandedPanel = await page.evaluate(() => {
    const detail = document.querySelector("#global-intelligence-root [data-map-detail]");
    const rows = [...detail.querySelectorAll("[data-country-spread-row]")];
    const detailArticles = [...detail.querySelectorAll('[data-detail-pane="trend"] article')];
    const count = detail.querySelector("[data-market-trends-count]");
    return {
      visible: rows.filter(row => !row.hidden && row.getClientRects().length > 0).length,
      detailVisible: detailArticles.filter(row => !row.hidden).length,
      detailTitles: detailArticles.map(row => row.querySelector("strong")?.textContent?.trim() || ""),
      countText: count?.textContent?.trim() || ""
    };
  });
  assert(expandedPanel.visible === 12, "최신 신호 click must reveal all 12 market rows: " + JSON.stringify(expandedPanel));
  assert(expandedPanel.detailVisible === 12, "트렌드 상세 must reveal all 12 market signals: " + JSON.stringify(expandedPanel));
  assert(expandedPanel.countText.includes("12"), "the list header count must follow the expanded list: " + expandedPanel.countText);
  assert(expandedPanel.detailTitles.some(text => text.includes("오늘의 날씨 예보")), "트렌드 상세 titles must be Korean-first: " + JSON.stringify(expandedPanel.detailTitles.slice(0, 3)));

  assert(errors.length === 0, "browser console errors: " + errors.join(" | "));
  process.stdout.write(JSON.stringify({ result: "passed", checks: ["batched-translation-all-rows", "spread-focus-korean-first", "trending-top10", "country-top10", "signals-expand"] }));
} finally {
  releaseAllTranslations();
  await browser.close();
}
