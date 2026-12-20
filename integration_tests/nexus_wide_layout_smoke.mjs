/*
 * Playwright smoke (2026-12-19): wide-screen (1920×1080) and laptop (1440×900)
 * Global Intelligence layout, readability and map-bubble clearance.
 *
 * - KPI tiles fill the full row width as a 4-column grid (they used to sit at
 *   content width on the left ~55% because an older display:flex rule won).
 * - Empty Pipeline Overview collapses to a compact accordion bar (no empty wide column).
 * - The wide right panel holds Top Markets (10-row accordion) or the selected
 *   market detail; clicking a country renders it from the snapshot with 0 API calls.
 * - The 2:1 map canvas never overflows its frame and the map card fits inside
 *   the first viewport at 1920×1080 (expanded + collapsed sidebar) and 1440×900.
 * - Floating pills and callout cards never cover a market pin (dot + code label)
 *   or each other, including their own market.
 * - Readability pass: UI text is raised to a 12–14px class (micro labels ≥ 10px).
 */
import { chromium } from "playwright";
import { mkdirSync } from "node:fs";

const OUT_DIR = process.env.NEXUS_SCREENSHOT_DIR || "screenshots";
mkdirSync(OUT_DIR, { recursive: true });
const PORT = process.env.NEXUS_PORT || "4173";
const BASE = `http://127.0.0.1:${PORT}/workspace.html`;
const workspaceId = "wsp_77777777-7777-4777-8777-777777777777";
const assert = (cond, msg) => { if (!cond) throw new Error(msg); };

const markets = [
  ["US", "미국", 2], ["GB", "영국", 2], ["DE", "독일", 2], ["FR", "프랑스", 2], ["IT", "이탈리아", 2], ["ES", "스페인", 1],
  ["NL", "네덜란드", 1], ["PL", "폴란드", 1], ["SE", "스웨덴", 1], ["NO", "노르웨이", 1], ["DK", "덴마크", 1], ["CH", "스위스", 1],
  ["AT", "오스트리아", 1], ["BE", "벨기에", 1], ["PT", "포르투갈", 1], ["IE", "아일랜드", 1], ["CZ", "체코", 1], ["KR", "대한민국", 2],
  ["JP", "일본", 2], ["CN", "중국", 1], ["TW", "대만", 1], ["HK", "홍콩", 1], ["SG", "싱가포르", 1], ["MY", "말레이시아", 1],
  ["ID", "인도네시아", 1], ["TH", "태국", 1], ["VN", "베트남", 1], ["PH", "필리핀", 1], ["IN", "인도", 1], ["PK", "파키스탄", 1],
  ["BD", "방글라데시", 1], ["AU", "호주", 1], ["NZ", "뉴질랜드", 1], ["CA", "캐나다", 1], ["MX", "멕시코", 1], ["BR", "브라질", 1],
  ["AR", "아르헨티나", 1], ["CO", "콜롬비아", 1], ["CL", "칠레", 1], ["PE", "페루", 1], ["ZA", "남아프리카공화국", 1], ["NG", "나이지리아", 1],
  ["KE", "케냐", 1], ["EG", "이집트", 1], ["SA", "사우디아라비아", 1], ["AE", "아랍에미리트", 1], ["TR", "튀르키예", 1], ["IL", "이스라엘", 1]
];
const country_coverage = markets.map(([region, name, n], i) => ({
  region, name, coverage_status: "observed", signal_count: n + (i % 3), fresh_signal_count: n, successful_source_count: n,
  configured_source_count: n, observation_count: 4 + i, latest_observed_at: "2026-12-19T00:00:00Z"
}));
const topics = [
  ["AI 에이전트 확산", ["US", "KR", "JP", "DE"]],
  ["숏폼 댄스 챌린지", ["GB", "AU", "CA"]],
  ["가습기 추천", ["DK", "CH", "DE"]],
  ["michael olise", ["FR", "GB", "DE"]],
  ["bayern munich", ["DE", "AT", "CH"]],
  ["bremen", ["DE", "NL"]],
  ["연말 결산", ["US", "GB", "FR"]]
];
const trends = [];
let trendId = 0;
topics.push(["뉴질랜드 여행 콘텐츠", ["NZ"]]);
topics.forEach(([topic, regions], ti) => {
  regions.forEach((cc, ri) => {
    trends.push({
      trend_id: `t-${trendId++}`, topic, country_code: cc, category: "technology",
      source: ti % 2 ? "TikTok" : "Google Trends", source_name: `${ti % 2 ? "TikTok" : "Google Trends"} ${cc}`,
      source_url: `https://example.test/${cc}/${trendId}`, source_score: 88 - ri * 3, source_score_label: "score",
      source_rank: ri + 1, source_status: "success", stale: false, velocity_pct: ti === 0 ? 32.5 : null,
      observed_at: "2026-12-19T00:05:00Z", revenue_category: ti % 2 ? "comedy_meme" : "ai_tech",
      revenue_category_label: ti % 2 ? "코믹·엔터" : "AI·테크", revenue_category_emoji: ti % 2 ? "😂" : "🤖",
      revenue_excluded: false, content_category: "dance", platform: ti % 2 ? "숏폼" : "검색·쇼핑"
    });
  });
});
const cross_market_topics = topics.map(([topic, regions]) => ({
  topic, regions, market_count: regions.length, source_count: regions.length,
  market_evidence: regions.map((r) => ({ evidence_id: `e-${r}`, region: r, recorded_at: "2026-12-19T00:00:00Z", timestamp_basis: "source_observed_at", source_name: `Google Trends ${r}`, source_url: "https://example.test" })),
  relationships: regions.slice(1).map((r) => ({ from_market: regions[0], to_market: r, kind: "source_link", status: "observed_relationship", evidence_ids: ["e"], evidence_url: "https://example.test" }))
}));
const payload = {
  as_of: "2026-12-19T00:05:00Z", total: trends.length, include_news: false, excluded_news_count: 0,
  trends, country_coverage, cross_market_topics, relationships: [], category_summary: [], global_timeseries: [], market_timeseries: [],
  revenue_categories: [{ key: "ai_tech", label: "AI·테크", emoji: "🤖" }, { key: "comedy_meme", label: "코믹·엔터", emoji: "😂" }],
  revenue_summary: { ai_tech: 10, comedy_meme: 10 },
  global_summary: { configured_market_count: 46, observed_market_count: 46, observed_signal_count: trends.length, observed_source_count: 94, coverage_pct: 100 },
  scan: { status: "success", item_count: trends.length, completed_at: "2026-12-19T00:05:00Z" }, fallback_scan: null, fallback_scanned_regions: [], fallback_regions: [],
  source_inventory: [{ id: "youtube", label: "YouTube", purpose: "video", count: 20, connected: true, status: "collected", note: "YouTube Data API · 공개 영상 지표" }]
};
const jobs = [];

async function routeApp(page, customPayload = null) {
  await page.route("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2", route => route.fulfill({
    status: 200, contentType: "application/javascript",
    body: `window.supabase = { createClient: () => ({ auth: { getSession: async () => ({ data: { session: { access_token: "mock-token", user: { id: "11111111-1111-4111-8111-111111111111", email: "owner@nexus.test" } } }, error: null }), signOut: async () => ({ error: null }) } }) };`
  }));
  await page.route("**/api/**", async route => {
    const request = route.request(); const url = new URL(request.url()); const path = url.pathname;
    const json = value => route.fulfill({ status: 200, contentType: "application/json", headers: { "access-control-allow-origin": "*" }, body: JSON.stringify(value) });
    if (path === "/api/hosted/auth-config") return json({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" });
    if (path === "/api/hosted/session") return json({ authenticated: true, user: { user_id: "11111111-1111-4111-8111-111111111111" } });
    if (path === "/api/hosted/workspaces") return json({ items: [{ workspace_id: workspaceId, workspace_name: "NEXUS Wide QA", member_role: "owner" }] });
    if (path.endsWith("/overview")) return json({ job_count: jobs.length, queued_count: 0, review_pending_count: 0, published_count: 0, active_channel_count: 1, worker_activation: { render: false, upload: false, trends: false, account_deletion: false } });
    if (path.endsWith("/channels")) return json({ items: [{ channel_id: "33333333-3333-4333-8333-333333333333", platform: "youtube", display_name: "JTRENDS", is_active: true }] });
    if (path.endsWith("/jobs")) return json({ items: jobs });
    if (path.endsWith("/trend-approvals")) return json({ items: [] });
    if (path.endsWith("/topic-queue") || path.endsWith("/schedules")) return json({ items: [] });
    if (path.endsWith("/intelligence")) return json(customPayload || payload);
    if (path.endsWith("/translate")) return json({ target: "ko", items: [] });
    if (path.endsWith("/trends")) return json({ items: [], country_coverage: [], cross_market_topics: [], category_summary: [], global_timeseries: [], scan: { status: "success", item_count: 0 } });
    if (path.endsWith("/preferences") && request.method() === "GET") return json({ configured: true, settings: { locale: "ko", layout: "intelligence", theme: "nexus", accent: "#4d8dff", card: "rounded", density: "comfortable", font: "pretendard", chart: "expanded" }, locale_persisted: true });
    if (path.endsWith("/preferences") && request.method() === "PUT") return json({ ok: true });
    if (path.endsWith("/analytics")) return json({ status: "not_connected", channels: [] });
    if (path.includes("/social/")) return json({ items: [] });
    if (path.endsWith("/publish/report")) return json({ items: [], count: 0, history_count: 0, summary: {}, by_channel: {} });
    if (path.endsWith("/naver-blog/manifest")) return json({ items: [], count: 0, pending_statuses: [] });
    return json({});
  });
}

const measure = (page) => page.evaluate(() => {
  const root = document.querySelector("#global-intelligence-root");
  const q = (sel) => root.querySelector(sel);
  const box = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return { x: Math.round(b.left), y: Math.round(b.top), w: Math.round(b.width), h: Math.round(b.height), right: Math.round(b.right), bottom: Math.round(b.bottom) }; };
  const kpiWrap = box(q(".ngi-kpis"));
  const kpis = [...root.querySelectorAll(".ngi-kpis > .ngi-kpi-card")].map(box);
  const map = box(q(".ngi-market-map"));
  const pipeline = box(q(".ngi-pipeline-overview"));
  const pipelineBody = q(".ngi-pipeline-body");
  const side = box(q(".ngi-map-side"));
  const sideTop = box(q(".ngi-side-top"));
  const topMarkets = box(q(".ngi-top-markets"));
  const detail = box(q(".ngi-map-detail:not(.is-idle)"));
  const column = box(q(".ngi-map-column"));
  const topicFocus = box(q(".ngi-topic-focus"));
  const frame = box(q(".ngi-map-frame"));
  const world = box(q(".ngi-world-map"));
  const stage = q(".ngi-map-stage");
  const stageRect = stage.getBoundingClientRect();
  const rel = (node) => { const b = node.getBoundingClientRect(); return { x: b.left - stageRect.left, y: b.top - stageRect.top, w: b.width, h: b.height }; };
  // Measure the dot + code text only; the decorative pulse circle animates its radius.
  const points = [...root.querySelectorAll(".ngi-map-point")].map((node) => {
    const parts = [node.querySelector(".ngi-map-dot"), node.querySelector("text")].filter(Boolean).map(rel);
    if (!parts.length) return { code: node.dataset.mapCountry || "", ...rel(node) };
    const x = Math.min(...parts.map((part) => part.x)), y = Math.min(...parts.map((part) => part.y));
    const right = Math.max(...parts.map((part) => part.x + part.w)), bottom = Math.max(...parts.map((part) => part.y + part.h));
    return { code: node.dataset.mapCountry || "", x, y, w: right - x, h: bottom - y };
  });
  const pills = [...root.querySelectorAll(".ngi-topic-label")].map((node) => ({ code: node.dataset.topicMarket || "", compact: node.classList.contains("is-compact"), text: node.innerText.replace(/\s+/g, " ").trim(), ...rel(node) }));
  const cards = [...root.querySelectorAll(".ngi-map-callout")]
    .filter((node) => node.style.display !== "none")
    .map((node) => ({ code: node.dataset.mapCountry || "", ...rel(node.querySelector("rect") || node) }));
  const hit = (a, b) => a.x + 1 < b.x + b.w && a.x + a.w - 1 > b.x && a.y + 1 < b.y + b.h && a.y + a.h - 1 > b.y;
  const clashes = [];
  const surfaces = [...pills.map((p) => ({ kind: "pill:" + p.code, ...p })), ...cards.map((c) => ({ kind: "card:" + c.code, ...c }))];
  surfaces.forEach((surface, index) => {
    surfaces.slice(index + 1).forEach((other) => { if (hit(surface, other)) clashes.push(surface.kind + " x " + other.kind); });
    points.forEach((pin) => { if (hit(surface, pin)) clashes.push(surface.kind + `(${Math.round(surface.x)},${Math.round(surface.y)},${Math.round(surface.w)}x${Math.round(surface.h)}) covers pin:${pin.code}(${Math.round(pin.x)},${Math.round(pin.y)},${Math.round(pin.w)}x${Math.round(pin.h)})`); });
  });
  const fontSize = (sel, scope = root) => { const el = scope.querySelector(sel) || document.querySelector(sel); return el ? parseFloat(getComputedStyle(el).fontSize) : null; };
  const fonts = {
    sidebarNav: fontSize(".sidebar .nav button", document),
    sidebarSub: fontSize(".sidebar .nav-sub .nav-sub-item", document),
    sidebarIcon: fontSize(".sidebar .nav .nav-icon", document),
    kpiLabel: fontSize(".ngi-kpi-card small"),
    channelChip: fontSize(".ngi-channel-chip"),
    revenueChip: fontSize(".ngi-revenue-chip"),
    topicChip: fontSize(".ngi-topic-chip"),
    topName: fontSize(".ngi-top-name"),
    topTopic: fontSize(".ngi-top-topic"),
    topValues: fontSize(".ngi-top-values b"),
    railNote: fontSize(".ngi-rail-note"),
    gaugeStage: fontSize(".ngi-gauge-stages li"),
    gaugePct: fontSize(".ngi-gauge-stages b"),
    statLabel: fontSize(".ngi-rail-stats small"),
    nextItem: fontSize(".ngi-rail-next-item strong"),
    mapPointText: parseFloat(getComputedStyle(root.querySelector(".ngi-map-point text") || document.body).fontSize),
    mapHonesty: fontSize(".ngi-map-honesty"),
    calloutName: parseFloat(getComputedStyle(root.querySelector(".ngi-map-callout .ngi-callout-name") || document.body).fontSize),
    pill: parseFloat(getComputedStyle(root.querySelector(".ngi-topic-label") || document.body).fontSize)
  };
  const clipped = [];
  root.querySelectorAll(".ngi-channel-chip, .ngi-revenue-chip, .ngi-topic-chip, .ngi-rail-head strong, .ngi-rail-next-item strong, .ngi-rail-stats small, .ngi-rail-foot-link, .ngi-map-expand, .ngi-rail-link, .ngi-top-markets-toggle, .ngi-detail-back, .ngi-pipeline-summary").forEach((node) => {
    if (node.scrollWidth > node.clientWidth + 1) clipped.push({ cls: node.className, text: node.textContent.trim().slice(0, 30), sw: node.scrollWidth, cw: node.clientWidth });
  });
  const visibleTopRows = [...root.querySelectorAll(".ngi-top-market-list > li")].filter((li) => !li.hidden).length;
  return {
    viewport: { w: innerWidth, h: innerHeight }, scrollWidth: document.documentElement.scrollWidth,
    sidebar: document.documentElement.dataset.sidebar,
    kpiDisplay: getComputedStyle(q(".ngi-kpis")).display,
    kpiWrap, kpis, map, pipeline, column, topicFocus, frame, world, side, sideTop, topMarkets, detail,
    pipelineBodyHidden: pipelineBody ? pipelineBody.hidden : null,
    pipelineSummary: q(".ngi-pipeline-summary")?.textContent.trim() || "",
    pipelineToggleExpanded: q("[data-pipeline-toggle]")?.getAttribute("aria-expanded") || "",
    frameBottomInsideCard: frame.bottom <= map.bottom + 1,
    worldInsideFrame: world.h <= frame.h + 2 && world.w <= frame.w + 2,
    topRowCount: root.querySelectorAll(".ngi-top-market-list > li").length,
    visibleTopRows,
    topToggleText: q("[data-top-markets-toggle]")?.innerText.replace(/\s+/g, " ").trim() || "",
    topToggleExpanded: q("[data-top-markets-toggle]")?.getAttribute("aria-expanded") || "",
    detailHidden: !detail,
    detailHeading: q(".ngi-map-detail-head strong")?.textContent.trim() || "",
    backVisible: Boolean(q("[data-market-back]") && q("[data-market-back]").offsetParent),
    clashes, pills, cards, fonts, clipped
  };
});

const CAPTURE = (name) => `${OUT_DIR}/nexus-wide-${name}.png`;

async function assertWide(m, label, { collapsed = false } = {}) {
  /* 2026-12-19 map-first pass: the 4 KPI tiles are one compact chip row, so the map
     and market panel own the first screen. */
  assert(m.kpiDisplay === "flex", `${label}: KPI row is not the compact flex chip bar (${m.kpiDisplay})`);
  assert(m.kpis.length === 4, `${label}: expected 4 KPI chips, got ${m.kpis.length}`);
  assert(m.kpiWrap.h <= 44, `${label}: KPI chip bar is too tall (${m.kpiWrap.h}px)`);
  assert(m.kpis.every((k) => k.h <= 38), `${label}: KPI chip is too tall: ${JSON.stringify(m.kpis)}`);
  assert(Math.abs(m.kpis[0].y - m.kpis[3].y) <= 2, `${label}: KPI chips wrapped onto more than one line: ${JSON.stringify(m.kpis)}`);
  assert(m.kpis[3].right <= m.kpiWrap.right + 2, `${label}: KPI chips overflow the row`);

  // Unified map card + wide right panel; no separate empty pipeline column.
  assert(m.side && Math.abs(m.side.right - m.map.right) <= 26, `${label}: right panel is not inside the map card: ${JSON.stringify({ side: m.side, map: m.map })}`);
  assert(m.side.w >= 340 && m.side.w <= 580, `${label}: wide right panel width out of range: ${m.side.w}`);
  assert(m.side.w > m.frame.w * 0.30, `${label}: right panel is not the wide main area: ${JSON.stringify({ side: m.side.w, frame: m.frame.w })}`);
  assert(m.pipeline.x >= m.side.x - 1 && m.pipeline.right <= m.side.right + 1, `${label}: Pipeline bar is not inside the right panel`);
  // Pipeline 0 jobs → compact accordion bar only.
  assert(m.pipeline.h <= 70, `${label}: empty Pipeline Overview is not compact (${m.pipeline.h}px)`);
  assert(m.pipelineBodyHidden === true, `${label}: empty Pipeline Overview body should start folded`);
  assert(m.pipelineToggleExpanded === "false", `${label}: empty Pipeline Overview toggle aria-expanded should be false`);
  assert(m.pipelineSummary.includes("진행 중 작업 없음"), `${label}: empty pipeline summary missing: ${m.pipelineSummary}`);

  // Default view: Top Markets accordion (5 of 10 visible) inside the right panel.
  assert(m.topRowCount === 10, `${label}: Top Markets should render Top 10 rows, got ${m.topRowCount}`);
  assert(m.visibleTopRows === 5, `${label}: Top Markets should show 5 rows by default, got ${m.visibleTopRows}`);
  assert(m.topToggleText.includes("Top 10 전체 펼치기"), `${label}: Top 10 expand toggle missing: ${m.topToggleText}`);
  assert(m.topMarkets && m.topMarkets.x >= m.side.x - 1 && m.topMarkets.right <= m.side.right + 1, `${label}: Top Markets panel is not inside the wide right panel`);
  assert(m.sideTop && m.sideTop.h > 200, `${label}: Top Markets view is collapsed`);

  // 2026-12-20: the map frame must span the whole left map column (the same width
  // as the filter / 확산 트렌드 rows) and keep its 2:1 canvas — never shrunk to
  // fit the viewport height with dark bars on both sides.
  assert(m.column && m.frame.w >= m.column.w - 1, `${label}: map frame does not fill the map column: ${JSON.stringify({ frame: m.frame, column: m.column })}`);
  assert(m.topicFocus && Math.abs(m.frame.w - m.topicFocus.w) <= 1, `${label}: map frame width differs from the 확산 트렌드 row: ${JSON.stringify({ frame: m.frame, topicFocus: m.topicFocus })}`);
  assert(Math.abs(m.frame.h - m.frame.w / 2) <= 2, `${label}: map frame is not 2:1: ${JSON.stringify(m.frame)}`);
  assert(m.worldInsideFrame, `${label}: map canvas overflows its frame`);
  assert(m.frameBottomInsideCard, `${label}: map frame overflows the map card`);
  assert(m.map.bottom <= m.viewport.h + 1, `${label}: map + right panel row extends below the first viewport: ${m.map.bottom} > ${m.viewport.h}`);
  assert(m.scrollWidth <= m.viewport.w + 1, `${label}: horizontal overflow ${m.scrollWidth} > ${m.viewport.w}`);
  assert(m.clashes.length === 0, `${label}: map pills/cards overlap pins or each other: ${JSON.stringify(m.clashes)}`);
  assert(m.pills.length > 0, `${label}: no map pills were drawn`);
  assert(m.cards.length > 0, `${label}: no callout cards were drawn`);
  assert(m.clipped.length === 0, `${label}: text clipped in chips/labels: ${JSON.stringify(m.clipped)}`);

  const f = m.fonts;
  if (!collapsed) {
    assert(f.sidebarNav >= 13, `${label}: sidebar nav font too small: ${f.sidebarNav}`);
    assert(f.sidebarSub >= 12, `${label}: sidebar sub-nav font too small: ${f.sidebarSub}`);
  } else {
    assert(f.sidebarIcon >= 18, `${label}: collapsed rail icon too small: ${f.sidebarIcon}`);
  }
  assert(f.kpiLabel >= 11, `${label}: KPI label font too small: ${f.kpiLabel}`);
  assert(f.channelChip >= 12 && f.revenueChip >= 12 && f.topicChip >= 11, `${label}: filter chip font too small`);
  assert(f.topName >= 12.5 && f.topTopic >= 10 && f.topValues >= 12, `${label}: Top Markets font too small`);
  assert(f.mapPointText >= 10.5, `${label}: map pin label font too small: ${f.mapPointText}`);
  assert(f.mapHonesty >= 10.5, `${label}: map disclaimer font too small: ${f.mapHonesty}`);
  assert(f.calloutName >= 11.5, `${label}: map callout font too small: ${f.calloutName}`);
  assert(f.pill >= 10.5, `${label}: map pill font too small: ${f.pill}`);
  if (collapsed) assert(m.sidebar === "collapsed", `${label}: sidebar did not collapse`);
}

const browser = await chromium.launch({ headless: true });
try {
  const errors = [];
  const summary = {};

  for (const [name, viewport, collapse] of [["1920-expanded", { width: 1920, height: 1080 }, false], ["1920-collapsed", { width: 1920, height: 1080 }, true], ["1440-expanded", { width: 1440, height: 900 }, false]]) {
    const context = await browser.newContext({ viewport });
    const page = await context.newPage();
    const intelRequests = [];
    page.on("request", (r) => { if (new URL(r.url()).pathname.endsWith("/intelligence")) intelRequests.push(r.url()); });
    page.on("console", (m) => { if (m.type() === "error" && !/Failed to load resource|net::ERR/.test(m.text())) errors.push(`${name}: ${m.text()}`); });
    page.on("pageerror", (e) => errors.push(`${name}: PAGE ${e.message}`));
    await routeApp(page);
    await page.goto(BASE, { waitUntil: "domcontentloaded" });
    await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-map-point").length > 0, null, { timeout: 20000 });
    await page.waitForTimeout(1100);
    if (collapse) {
      await page.locator("[data-sidebar-toggle]").click();
      await page.waitForFunction(() => document.documentElement.dataset.sidebar === "collapsed");
      await page.waitForTimeout(900);
    }
    await page.screenshot({ path: CAPTURE(name) });
    const m = await measure(page);
    await assertWide(m, name, { collapsed: collapse });

    // 1) Top 10 accordion expands to 10 rows and folds back.
    await page.locator("[data-top-markets-toggle]").click();
    const expanded = await page.evaluate(() => ({
      visible: [...document.querySelectorAll("#global-intelligence-root .ngi-top-market-list > li")].filter((li) => !li.hidden).length,
      text: document.querySelector("#global-intelligence-root [data-top-markets-toggle]").innerText.replace(/\s+/g, " ").trim(),
      aria: document.querySelector("#global-intelligence-root [data-top-markets-toggle]").getAttribute("aria-expanded")
    }));
    assert(expanded.visible === 10 && expanded.aria === "true" && expanded.text.includes("Top 5만 보기"), `${name}: Top 10 accordion did not expand: ${JSON.stringify(expanded)}`);
    await page.screenshot({ path: CAPTURE(`${name}-top10`) });
    // Rows past 5 keep their accordion attribute while open, so folding back hides them.
    await page.locator("[data-top-markets-toggle]").click();
    const folded = await page.evaluate(() => ({
      visible: [...document.querySelectorAll("#global-intelligence-root .ngi-top-market-list > li")].filter((li) => !li.hidden).length,
      extras: document.querySelectorAll("#global-intelligence-root .ngi-top-market-list > li[data-top-market-extra]").length,
      aria: document.querySelector("#global-intelligence-root [data-top-markets-toggle]").getAttribute("aria-expanded")
    }));
    assert(folded.visible === 5 && folded.extras === 5 && folded.aria === "false", `${name}: Top 10 accordion did not fold back: ${JSON.stringify(folded)}`);
    await page.locator("[data-top-markets-toggle]").click();

    // 2) Empty pipeline bar opens on click (accordion) and folds back to compact.
    await page.locator("[data-pipeline-toggle]").click();
    const pipeOpen = await page.evaluate(() => {
      const root = document.querySelector("#global-intelligence-root");
      const body = root.querySelector(".ngi-pipeline-body");
      return { hidden: body.hidden, aria: root.querySelector("[data-pipeline-toggle]").getAttribute("aria-expanded"), h: Math.round(root.querySelector(".ngi-pipeline-overview").getBoundingClientRect().height) };
    });
    assert(pipeOpen.hidden === false && pipeOpen.aria === "true" && pipeOpen.h > 150, `${name}: Pipeline accordion did not open: ${JSON.stringify(pipeOpen)}`);
    await page.locator("[data-pipeline-toggle]").click();
    const pipeClosed = await page.evaluate(() => {
      const root = document.querySelector("#global-intelligence-root");
      return { hidden: root.querySelector(".ngi-pipeline-body").hidden, h: Math.round(root.querySelector(".ngi-pipeline-overview").getBoundingClientRect().height) };
    });
    assert(pipeClosed.hidden === true && pipeClosed.h <= 70, `${name}: Pipeline accordion did not fold back: ${JSON.stringify(pipeClosed)}`);

    // 3) Country click (NZ): the detail renders immediately from the snapshot,
    //    with no API request and no loading box; the map stays mounted.
    await page.evaluate(() => { window.__ngiMapBeforeCountry = document.querySelector("#global-intelligence-root .ngi-market-map"); });
    const beforeClicks = intelRequests.length;
    await page.locator('#global-intelligence-root .ngi-country-shape[data-map-country="NZ"]').dispatchEvent("click");
    const immediate = await page.evaluate(() => {
      const root = document.querySelector("#global-intelligence-root");
      const detail = root.querySelector("[data-map-detail]");
      return {
        heading: root.querySelector(".ngi-map-detail-head strong")?.textContent.trim() || "",
        busy: detail?.getAttribute("aria-busy"),
        loading: Boolean(root.querySelector(".ngi-detail-loading")),
        sideTopHidden: Boolean(root.querySelector("[data-side-top]")?.hidden),
        detailVisible: Boolean(detail && !detail.classList.contains("is-idle")),
        back: root.querySelector("[data-market-back]")?.innerText.replace(/\s+/g, " ").trim() || "",
        tabs: [...root.querySelectorAll("[data-detail-tab]")].map((b) => b.innerText.trim()),
        rows: root.querySelectorAll(".ngi-market-trend-row").length,
        detailW: Math.round(detail?.getBoundingClientRect().width || 0),
        sideW: Math.round(root.querySelector(".ngi-map-side")?.getBoundingClientRect().width || 0),
        mapKept: root.querySelector(".ngi-market-map") === window.__ngiMapBeforeCountry,
        selected: document.querySelectorAll('.ngi-country-shape.is-selected[data-map-country="NZ"]').length
      };
    });
    assert(immediate.heading.includes("뉴질랜드"), `${name}: NZ detail heading missing: ${JSON.stringify(immediate)}`);
    assert(immediate.busy === null && immediate.loading === false, `${name}: country click showed a loading state: ${JSON.stringify(immediate)}`);
    assert(immediate.sideTopHidden === true && immediate.detailVisible === true, `${name}: Top Markets was not swapped for the wide detail: ${JSON.stringify(immediate)}`);
    assert(immediate.back.includes("Top Markets로 돌아가기"), `${name}: back-to-Top-Markets control missing`);
    assert(immediate.tabs.join("|") === "국가 분석|트렌드 상세|시장 인사이트", `${name}: detail tabs missing: ${JSON.stringify(immediate.tabs)}`);
    assert(immediate.rows >= 1, `${name}: NZ signal rows did not render: ${JSON.stringify(immediate)}`);
    assert(immediate.detailW >= immediate.sideW - 4, `${name}: detail does not fill the wide right panel: ${JSON.stringify(immediate)}`);
    assert(immediate.mapKept && immediate.selected === 1, `${name}: map was replaced or NZ not selected: ${JSON.stringify(immediate)}`);
    await page.waitForTimeout(350);
    const afterClicks = intelRequests.length;
    assert(afterClicks === beforeClicks, `${name}: country click made ${afterClicks - beforeClicks} /intelligence request(s)`);
    await page.screenshot({ path: CAPTURE(`${name}-nz-detail`) });
    const detailOverflow = await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1);
    assert(detailOverflow, `${name}: horizontal overflow after opening NZ detail`);

    // 4) "← Top Markets로 돌아가기" restores Top Markets locally (no request).
    await page.locator("[data-market-back]").click();
    const backState = await page.evaluate(() => {
      const root = document.querySelector("#global-intelligence-root");
      return { sideTopHidden: Boolean(root.querySelector("[data-side-top]")?.hidden), idle: root.querySelector("[data-map-detail]")?.classList.contains("is-idle"), selected: document.querySelectorAll(".ngi-country-shape.is-selected").length };
    });
    assert(backState.sideTopHidden === false && backState.idle === true && backState.selected === 0, `${name}: back to Top Markets did not restore the list: ${JSON.stringify(backState)}`);
    assert(intelRequests.length === afterClicks, `${name}: returning to Top Markets made an API request`);
    const reopened = await page.evaluate(() => [...document.querySelectorAll("#global-intelligence-root .ngi-top-market-list > li")].filter((li) => !li.hidden).length);
    assert(reopened === 10, `${name}: expanded Top 10 state was not preserved after returning: ${reopened}`);
    await page.locator("[data-top-markets-toggle]").click();
    const foldedAfterBack = await page.evaluate(() => ({
      visible: [...document.querySelectorAll("#global-intelligence-root .ngi-top-market-list > li")].filter((li) => !li.hidden).length,
      extras: document.querySelectorAll("#global-intelligence-root .ngi-top-market-list > li[data-top-market-extra]").length
    }));
    assert(foldedAfterBack.visible === 5 && foldedAfterBack.extras === 5, `${name}: Top 10 accordion could not fold after the detail round-trip: ${JSON.stringify(foldedAfterBack)}`);

    // 5) KPI chips are buttons that open their own drill-down in the right rail
    //    (2026-12-20): signals breakdown, 46-market list, source status, coverage.
    if (name === "1920-expanded") {
      for (const [kind, expectText] of [["signals", "채널별 분포"], ["markets", "수집 대상 시장 목록"], ["sources", "소스별 수집 상태"], ["coverage", "마지막 수집 시각"]]) {
        const chip = page.locator(`#global-intelligence-root [data-kpi-detail="${kind}"]`);
        assert(await chip.evaluate((el) => el.tagName === "BUTTON"), `KPI chip ${kind} is not a <button>`);
        await chip.click();
        await page.waitForTimeout(200);
        const state = await page.evaluate((k) => {
          const root = document.querySelector("#global-intelligence-root");
          const panel = root.querySelector("[data-kpi-panel]");
          const side = root.querySelector(".ngi-map-side");
          const sideTop = root.querySelector("[data-side-top]");
          const detail = root.querySelector("[data-map-detail]");
          const active = root.querySelector(`[data-kpi-detail="${k}"]`);
          return {
            hidden: panel?.hidden, text: panel?.innerText.replace(/\s+/g, " ").slice(0, 400) || "",
            sideTopHidden: Boolean(sideTop?.hidden), detailHidden: Boolean(detail?.hidden),
            aria: active?.getAttribute("aria-expanded"), activeClass: active?.classList.contains("is-kpi-active"),
            sideClass: side?.className || "", kind: panel?.dataset.kpiKind || ""
          };
        }, kind);
        assert(!state.hidden && state.kind === kind, `KPI panel ${kind} did not open: ${JSON.stringify(state)}`);
        assert(state.text.includes(expectText), `KPI panel ${kind} missing "${expectText}": ${state.text}`);
        assert(state.sideTopHidden && state.detailHidden, `KPI panel ${kind} did not take over the rail: ${JSON.stringify(state)}`);
        assert(state.aria === "true" && state.activeClass, `KPI chip ${kind} is not marked active`);
        assert(state.sideClass.includes("has-kpi"), `rail missing has-kpi class: ${state.sideClass}`);
        if (kind === "markets") {
          const marketCount = await page.evaluate(() => document.querySelectorAll("#global-intelligence-root .ngi-kpi-market[data-map-country]").length);
          assert(marketCount === 46, `KPI market list should list all 46 configured markets, got ${marketCount}`);
        }
        await page.screenshot({ path: CAPTURE(`1920-expanded-kpi-${kind}`) });
        // close via the panel's back button
        await page.locator("#global-intelligence-root [data-kpi-close]").click();
        await page.waitForTimeout(150);
        const closed = await page.evaluate(() => {
          const root = document.querySelector("#global-intelligence-root");
          const panel = root.querySelector("[data-kpi-panel]");
          return { hidden: panel?.hidden, sideTopHidden: Boolean(root.querySelector("[data-side-top]")?.hidden), detailHidden: Boolean(root.querySelector("[data-map-detail]")?.hidden) };
        });
        assert(closed.hidden && !closed.sideTopHidden && !closed.detailHidden, `KPI panel ${kind} did not restore Top Markets: ${JSON.stringify(closed)}`);
      }
      // Clicking a market row in the KPI panel selects that market on the map.
      await page.locator('#global-intelligence-root [data-kpi-detail="markets"]').click();
      await page.waitForTimeout(150);
      await page.locator('#global-intelligence-root .ngi-kpi-market[data-map-country="KR"]').click();
      await page.waitForFunction(() => document.querySelector("#global-intelligence-root .ngi-map-detail-head strong")?.textContent.includes("대한민국"), null, { timeout: 5000 });
      const kpiMarketSelect = await page.evaluate(() => {
        const root = document.querySelector("#global-intelligence-root");
        const panel = root.querySelector("[data-kpi-panel]");
        return {
          panelHidden: Boolean(panel?.hidden), sideTopHidden: Boolean(root.querySelector("[data-side-top]")?.hidden),
          selected: document.querySelectorAll('.ngi-map-point.is-selected[data-map-country="KR"]').length,
          chipAria: root.querySelector('[data-kpi-detail="markets"]')?.getAttribute("aria-expanded")
        };
      });
      assert(kpiMarketSelect.panelHidden && kpiMarketSelect.sideTopHidden && kpiMarketSelect.selected === 1 && kpiMarketSelect.chipAria === "false", `KPI market click did not select KR on the map: ${JSON.stringify(kpiMarketSelect)}`);
      await page.locator("[data-market-back]").click();
      await page.waitForTimeout(200);
    }

    summary[name] = {
      sideWidth: m.side.w, mapBottom: m.map.bottom, pipelineHeight: m.pipeline.h, frame: [m.frame.w, m.frame.h],
      pills: m.pills.length, cards: m.cards.length, topRows: [m.visibleTopRows, expanded.visible],
      detailRows: immediate.rows, intelRequests: intelRequests.length
    };
    await context.close();
  }
  /* ---------- 4. Live-height 1920×945 + long topic titles (2026-12-20) ----------
     The live screen is ~1920×945 (browser chrome excluded) and carries long Korean
     topic titles with a growth % badge. Before this fix the JS shrank the 2:1 frame
     to ~974px (or less) to keep the card inside the first screen, leaving dark bars
     on both sides of the map; the growth badge also wrapped ("11" / "%"). */
  const longTopics = [
    ["Mous-K - Gandhi (feat. Lagui) (공식 뮤직 비디오)", ["FR", "US", "KR"]],
    ["Cyril Kamer - Megan Foxxx (비디오 공식)", ["FR", "BE"]],
    ["LACAZETTE + JUJU - 그녀 (공식 뮤직 비디오)", ["FR", "KR"]],
    ["라카제트 + 주주 - 그녀", ["KR"]]
  ];
  const longTrends = [];
  let longId = 0;
  longTopics.forEach(([topic, regions], ti) => {
    regions.forEach((cc, ri) => {
      longTrends.push({
        trend_id: `lt-${longId++}`, topic, country_code: cc, category: "entertainment",
        source: ti % 2 ? "YouTube" : "Google Trends", source_name: `YouTube ${cc}`,
        source_url: `https://example.test/long/${cc}/${longId}`, source_score: 90 - ri * 3, source_score_label: "score",
        source_rank: ri + 1, source_status: "success", stale: false, velocity_pct: ti < 2 ? 11 + ti * 5 : null, velocity_verified: ti < 2,
        observed_at: "2026-12-20T04:00:00Z", revenue_category: "comedy_meme",
        revenue_category_label: "코미디·밈", revenue_category_emoji: "😂",
        revenue_excluded: false, content_category: "music", platform: ti % 2 ? "YouTube" : "검색·쇼핑"
      });
    });
  });
  const longPayload = {
    ...payload,
    as_of: "2026-12-20T04:00:00Z",
    total: longTrends.length,
    trends: longTrends,
    cross_market_topics: longTopics.map(([topic, regions]) => ({
      topic, regions, market_count: regions.length, source_count: regions.length,
      market_evidence: regions.map((r) => ({ evidence_id: `le-${r}`, region: r, recorded_at: "2026-12-20T04:00:00Z", timestamp_basis: "source_observed_at", source_name: `YouTube ${r}`, source_url: "https://example.test/long" })),
      relationships: regions.slice(1).map((r) => ({ from_market: regions[0], to_market: r, kind: "source_link", status: "observed_relationship", evidence_ids: ["e"], evidence_url: "https://example.test/long" }))
    })),
    global_summary: { ...payload.global_summary, observed_signal_count: longTrends.length }
  };
  for (const [stressName, collapseSidebar] of [["1920x945-live-expanded", false], ["1920x945-live-collapsed", true]]) {
    const context = await browser.newContext({ viewport: { width: 1920, height: 945 } });
    const page = await context.newPage();
    page.on("console", (m) => { if (m.type() === "error" && !/Failed to load resource|net::ERR/.test(m.text())) errors.push(`${stressName}: ${m.text()}`); });
    page.on("pageerror", (e) => errors.push(`${stressName}: PAGE ${e.message}`));
    await routeApp(page, longPayload);
    await page.goto(BASE, { waitUntil: "domcontentloaded" });
    await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-map-point").length > 0, null, { timeout: 20000 });
    await page.waitForTimeout(1100);
    if (collapseSidebar) {
      await page.locator("[data-sidebar-toggle]").click();
      await page.waitForFunction(() => document.documentElement.dataset.sidebar === "collapsed");
      await page.waitForTimeout(900);
    }
    await page.screenshot({ path: CAPTURE(stressName) });
    const stress = await page.evaluate(() => {
      const root = document.querySelector("#global-intelligence-root");
      const box = (el) => { if (!el) return null; const r = el.getBoundingClientRect(); return { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), bottom: Math.round(r.bottom) }; };
      const frame = root.querySelector(".ngi-map-frame");
      const chips = [...root.querySelectorAll(".ngi-topic-chip")].map((chip) => {
        const growth = chip.querySelector(".ngi-topic-growth");
        const r = chip.getBoundingClientRect();
        return { text: chip.innerText.replace(/\s+/g, " ").trim().slice(0, 48), w: Math.round(r.width), h: Math.round(r.height), growthH: growth ? Math.round(growth.getBoundingClientRect().height) : null, growthText: growth ? growth.innerText.trim() : "" };
      });
      return {
        column: box(root.querySelector(".ngi-map-column")), topicFocus: box(root.querySelector(".ngi-topic-focus")), frame: box(frame), card: box(root.querySelector(".ngi-market-map")),
        fitWidth: frame.style.getPropertyValue("--ngi-map-fit-width"), scrollWidth: document.documentElement.scrollWidth, innerWidth, chips
      };
    });
    assert(stress.frame.w >= stress.column.w - 1, `${stressName}: map frame does not fill the map column (${stress.frame.w} of ${stress.column.w})`);
    assert(Math.abs(stress.frame.w - stress.topicFocus.w) <= 1, `${stressName}: map frame width differs from the 확산 트렌드 row (${stress.frame.w} vs ${stress.topicFocus.w})`);
    assert(Math.abs(stress.frame.h - stress.frame.w / 2) <= 2, `${stressName}: map frame is not 2:1: ${JSON.stringify(stress.frame)}`);
    assert(stress.fitWidth === "", `${stressName}: --ngi-map-fit-width cap is still applied: ${stress.fitWidth}`);
    assert(stress.scrollWidth <= stress.innerWidth + 1, `${stressName}: horizontal overflow ${stress.scrollWidth} > ${stress.innerWidth}`);
    const growthChips = stress.chips.filter((chip) => chip.growthH !== null);
    assert(growthChips.length > 0, `${stressName}: no growth % chips rendered`);
    growthChips.forEach((chip) => {
      assert(chip.growthH <= 20, `${stressName}: percent badge wrapped onto two lines: ${JSON.stringify(chip)}`);
      assert(chip.h <= 30, `${stressName}: topic chip grew to two lines: ${JSON.stringify(chip)}`);
    });
    summary[stressName] = { column: stress.column.w, topicFocus: stress.topicFocus.w, frame: [stress.frame.w, stress.frame.h], mapBottom: stress.card.bottom, chips: stress.chips };
    await context.close();
  }
  assert(errors.length === 0, "console/page errors: " + errors.join(" | "));
  process.stdout.write(JSON.stringify({ result: "passed", screenshots: [CAPTURE("1920-expanded"), CAPTURE("1920-expanded-top10"), CAPTURE("1920-expanded-nz-detail"), CAPTURE("1920-collapsed"), CAPTURE("1440-expanded"), CAPTURE("1440-expanded-nz-detail"), CAPTURE("1920x945-live-expanded"), CAPTURE("1920x945-live-collapsed")], summary }));
} finally {
  await browser.close();
}
