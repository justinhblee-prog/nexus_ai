/*
 * Playwright smoke (2026-12-18, updated 2026-12-21): left menu hide / show.
 *
 * - 1440px desktop: the labelled toggle ("« 메뉴 숨기기") hides the whole menu column;
 *   the same button then floats at the screen edge as "☰ 메뉴 펼치기". The menu keeps
 *   its normal look when shown. The central content + map stage widen to fill the space
 *   and the canvas/overlay resize together without clipping.
 * - State is stored in localStorage (`nexus-sidebar-collapsed`) and survives reloads.
 * - Clicking again restores the full sidebar; reload keeps it expanded.
 * - Creator top-nav layout and ≤980px mobile keep the full navigation (toggle hidden).
 */
import { chromium } from "playwright";
import { mkdirSync } from "node:fs";

const OUT_DIR = process.env.NEXUS_SCREENSHOT_DIR || "screenshots";
mkdirSync(OUT_DIR, { recursive: true });
const workspaceId = "wsp_77777777-7777-4777-8777-777777777777";
const BASE = "http://127.0.0.1:4173/workspace.html";
const assert = (cond, msg) => { if (!cond) throw new Error(msg); };

const trend = (o) => ({ category: "retail", source_status: "success", stale: false, observed_at: "2026-12-18T03:00:00Z", revenue_excluded: false, revenue_category: "fashion_beauty", revenue_category_label: "패션·뷰티", revenue_category_emoji: "👗", ...o });
const TRENDS = [
  trend({ topic: "경량패딩 추천", country_code: "KR", source: "Google Trends KR · 검색", source_name: "Google Trends KR · 검색", source_url: "https://trends.google.com/trending?geo=KR", source_rank: 1, source_score: 88, source_score_label: "Google Trends approximate search traffic", velocity_pct: 43.0, kr_search_shopping: true, blog_topic: true, source_category: "검색·쇼핑", platform: "검색·쇼핑" }),
  trend({ topic: "숏폼 댄스 챌린지", country_code: "KR", source: "TikTok KR", source_name: "TikTok KR", source_url: "https://www.tiktok.com/discover/dance-challenge", source_rank: 1, source_score: 85, source_score_label: "TikTok rank", velocity_pct: 22.5, revenue_category: "comedy_meme", revenue_category_label: "코믹·엔터", revenue_category_emoji: "😂" }),
  trend({ topic: "숏폼 댄스 챌린지", country_code: "US", source: "TikTok US", source_name: "TikTok US", source_url: "https://www.tiktok.com/discover/dance-challenge", source_rank: 2, source_score: 80, source_score_label: "TikTok rank", velocity_pct: null, revenue_category: "comedy_meme", revenue_category_label: "코믹·엔터", revenue_category_emoji: "😂" }),
  trend({ topic: "숏폼 댄스 챌린지", country_code: "JP", source: "TikTok JP", source_name: "TikTok JP", source_url: "https://www.tiktok.com/discover/dance-challenge", source_rank: 3, source_score: 75, source_score_label: "TikTok rank", velocity_pct: null, revenue_category: "comedy_meme", revenue_category_label: "코믹·엔터", revenue_category_emoji: "😂" }),
  trend({ topic: "경량패딩 추천", country_code: "US", source: "Google Trends US", source_name: "Google Trends US", source_url: "https://trends.google.com/trending?geo=US", source_rank: 2, source_score: 70, source_score_label: "Google Trends approximate search traffic", velocity_pct: 15.0 })
];
const payload = {
  as_of: "2026-12-18T03:00:00Z", total: TRENDS.length, include_news: false, excluded_news_count: 0, trends: TRENDS,
  revenue_categories: [{ key: "fashion_beauty", label: "패션·뷰티", emoji: "👗" }, { key: "comedy_meme", label: "코믹·엔터", emoji: "😂" }, { key: "living_appliance", label: "리빙·가전", emoji: "🏠" }, { key: "ai_tech", label: "AI·테크", emoji: "🤖" }, { key: "kids_pet", label: "유아·키즈", emoji: "🧸" }, { key: "food_life", label: "푸드·라이프", emoji: "🍽️" }],
  revenue_summary: { fashion_beauty: 3, comedy_meme: 3 },
  country_coverage: [
    { region: "KR", name: "대한민국", coverage_status: "observed", signal_count: 2, fresh_signal_count: 2, successful_source_count: 2, configured_source_count: 2, observation_count: 6, latest_observed_at: "2026-12-18T03:00:00Z" },
    { region: "US", name: "미국", coverage_status: "observed", signal_count: 2, fresh_signal_count: 2, successful_source_count: 2, configured_source_count: 2, observation_count: 4, latest_observed_at: "2026-12-18T03:00:00Z" },
    { region: "JP", name: "일본", coverage_status: "observed", signal_count: 1, fresh_signal_count: 1, successful_source_count: 1, configured_source_count: 1, observation_count: 2, latest_observed_at: "2026-12-18T03:00:00Z" }
  ],
  cross_market_topics: [{ topic: "숏폼 댄스 챌린지", regions: ["KR", "US", "JP"], market_count: 3, source_count: 3 }],
  relationships: [], category_summary: [], global_timeseries: [], market_timeseries: [],
  global_summary: { configured_market_count: 46, observed_market_count: 3, observed_signal_count: 5, observed_source_count: 5, coverage_pct: 6.5 },
  scan: { status: "success", item_count: 5, completed_at: "2026-12-18T03:00:00Z" }, fallback_scan: null, fallback_scanned_regions: [], fallback_regions: []
};

async function routeApp(page) {
  await page.route("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2", route => route.fulfill({
    status: 200, contentType: "application/javascript",
    body: `window.supabase = { createClient: () => ({ auth: { getSession: async () => ({ data: { session: { access_token: "mock-token", user: { id: "11111111-1111-4111-8111-111111111111", email: "owner@nexus.test" } } }, error: null }), signOut: async () => ({ error: null }) } }) };`
  }));
  await page.route("**/api/**", async route => {
    const request = route.request(); const url = new URL(request.url()); const path = url.pathname;
    const json = value => route.fulfill({ status: 200, contentType: "application/json", headers: { "access-control-allow-origin": "*" }, body: JSON.stringify(value) });
    if (path === "/api/hosted/auth-config") return json({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" });
    if (path === "/api/hosted/session") return json({ authenticated: true, user: { user_id: "11111111-1111-4111-8111-111111111111" } });
    if (path === "/api/hosted/workspaces") return json({ items: [{ workspace_id: workspaceId, workspace_name: "NEXUS Sidebar QA", member_role: "owner" }] });
    if (path.endsWith("/overview")) return json({ job_count: 0, queued_count: 0, review_pending_count: 0, published_count: 0, active_channel_count: 1, worker_activation: { render: false, upload: false, trends: false, account_deletion: false } });
    if (path.endsWith("/channels")) return json({ items: [{ channel_id: "33333333-3333-4333-8333-333333333333", platform: "youtube", display_name: "NEXUS QA Channel", is_active: true }] });
    if (path.endsWith("/jobs") || path.endsWith("/topic-queue") || path.endsWith("/trend-approvals") || path.endsWith("/schedules")) return json({ items: [] });
    if (path.endsWith("/intelligence")) return json(payload);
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

const snapshot = (page) => page.evaluate(() => {
  const root = document.querySelector("#global-intelligence-root");
  const stage = root?.querySelector(".ngi-map-stage");
  const canvas = root?.querySelector("[data-dot-map]");
  const svg = root?.querySelector(".ngi-world-map");
  const sidebar = document.querySelector(".sidebar");
  const toggle = document.querySelector("[data-sidebar-toggle]");
  const firstBtn = document.querySelector(".sidebar .nav > button[data-menu]");
  const label = firstBtn?.querySelector(".nav-label");
  const icon = firstBtn?.querySelector(".nav-icon");
  const main = document.querySelector(".main");
  const rect = el => { if (!el) return null; const r = el.getBoundingClientRect(); return { x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height) }; };
  const handle = canvas?.__nexusMapHandle;
  const state = handle?.getState?.() || null;
  const btnRect = rect(firstBtn);
  return {
    datasetSidebar: document.documentElement.dataset.sidebar || "",
    datasetLayout: document.documentElement.dataset.layout || "",
    stored: localStorage.getItem("nexus-sidebar-collapsed"),
    sidebar: rect(sidebar),
    appGrid: getComputedStyle(document.querySelector(".app")).gridTemplateColumns,
    appWidth: Math.round(document.querySelector(".app").getBoundingClientRect().width),
    main: rect(main),
    stage: rect(stage),
    svg: rect(svg),
    canvasBackingWidth: canvas?.width || 0,
    mapState: state ? { width: state.width, height: state.height, zoom: state.zoom } : null,
    toggle: toggle ? { visible: getComputedStyle(toggle).display !== "none", text: toggle.textContent.trim(), title: toggle.title, ariaExpanded: toggle.getAttribute("aria-expanded"), ariaLabel: toggle.getAttribute("aria-label"), rect: rect(toggle) } : null,
    firstButton: firstBtn ? { title: firstBtn.title, text: firstBtn.innerText.trim(), rect: btnRect, labelDisplay: label ? getComputedStyle(label).display : null, labelWidth: label ? rect(label)?.w : null, iconDisplay: icon ? getComputedStyle(icon).display : null, iconRect: rect(icon), fontSize: getComputedStyle(firstBtn).fontSize, iconFontSize: icon ? getComputedStyle(icon).fontSize : null } : null,
    navSubVisible: (() => { const el = document.querySelector(".nav-sub"); return el ? el.getClientRects().length > 0 : false; })(),
    sidefootVisible: (() => { const el = document.querySelector(".sidefoot"); return el ? el.getClientRects().length > 0 : false; })(),
    navButtons: [...document.querySelectorAll(".sidebar .nav > button[data-menu]")].map(b => ({ title: b.title, label: b.querySelector(".nav-label")?.textContent || "", icon: b.querySelector(".nav-icon")?.textContent || (b.querySelector("svg") ? "svg" : "") })),
    scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth,
    bodyScrollWidth: document.body.scrollWidth
  };
});

const browser = await chromium.launch({ headless: true });
try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 950 } });
  const page = await context.newPage();
  const errors = [];
  page.on("console", m => { if (m.type() === "error" && !/Failed to load resource|net::ERR/.test(m.text())) errors.push(m.text()); });
  page.on("pageerror", e => errors.push("PAGE: " + e.message));
  await routeApp(page);
  await page.goto(BASE, { waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-map-point").length > 0, null, { timeout: 20000 });
  await page.waitForTimeout(1000);

  /* --- expanded default --------------------------------------------------- */
  let s = await snapshot(page);
  assert(s.datasetLayout === "intelligence", "default layout is not intelligence: " + s.datasetLayout);
  assert(s.datasetSidebar === "expanded", "sidebar should start expanded: " + s.datasetSidebar);
  assert(s.stored !== "1", "fresh profile should not start collapsed: " + s.stored);
  assert(s.sidebar.w >= 230 && s.sidebar.w <= 268, "expanded sidebar width unexpected: " + JSON.stringify({ w: s.sidebar.w, grid: s.appGrid, appW: s.appWidth }));
  assert(s.toggle && s.toggle.visible, "sidebar toggle button missing");
  assert(s.toggle.text.startsWith("«") && s.toggle.text.includes("메뉴 숨기기"), "expanded toggle should read « 메뉴 숨기기, got " + s.toggle.text);
  assert(s.toggle.rect.w >= 120 && s.toggle.rect.h >= 30, "hide button is too small to find: " + JSON.stringify(s.toggle.rect));
  assert(s.toggle.ariaExpanded === "true", "expanded aria-expanded should be true: " + s.toggle.ariaExpanded);
  assert(s.toggle.title.includes("숨기기"), "expanded toggle title should offer hide: " + s.toggle.title);
  assert(s.navButtons.length === 5, "five core menus expected: " + s.navButtons.length);
  for (const b of s.navButtons) assert(b.title && b.label && b.icon, "menu button lost its label/icon/tooltip: " + JSON.stringify(b));
  assert(s.firstButton.labelDisplay !== "none" && s.navSubVisible, "expanded sidebar should show text labels and sub navigation");
  const expanded = s;
  await page.screenshot({ path: `${OUT_DIR}/sidebar-expanded-1440.png` });

  /* --- hide the whole menu ------------------------------------------------ */
  await page.locator("[data-sidebar-toggle]").click();
  await page.waitForFunction(() => document.documentElement.dataset.sidebar === "collapsed");
  await page.waitForTimeout(700); // allow ResizeObserver + map static rebuild
  s = await snapshot(page);
  assert(s.datasetSidebar === "collapsed", "toggle did not set data-sidebar=collapsed");
  assert(s.stored === "1", "collapsed state was not saved to localStorage: " + s.stored);
  assert(s.sidebar.w <= 2, "hidden menu still takes width: " + JSON.stringify({ w: s.sidebar.w, grid: s.appGrid, appW: s.appWidth, ds: s.datasetSidebar }));
  assert(s.toggle.visible && s.toggle.text.startsWith("☰") && s.toggle.text.includes("메뉴 펼치기"), "show-menu button should read ☰ 메뉴 펼치기, got " + s.toggle.text);
  assert(s.toggle.rect.w >= 90 && s.toggle.rect.h >= 30 && s.toggle.rect.x >= 0 && s.toggle.rect.y >= 0, "show-menu button is not on screen: " + JSON.stringify(s.toggle.rect));
  assert(s.toggle.ariaExpanded === "false", "collapsed aria-expanded should be false: " + s.toggle.ariaExpanded);
  assert(s.toggle.title.includes("펼치기"), "collapsed toggle title should offer expand: " + s.toggle.title);
  assert(s.firstButton.rect.w === 0 && s.firstButton.labelWidth === 0, "menu items are still visible after hiding: " + JSON.stringify(s.firstButton));
  assert(s.navSubVisible === false, "sub navigation should hide with the menu");
  assert(s.sidefootVisible === false, "version card should hide with the menu");
  const rail = s;
  /* central content widens by almost exactly the sidebar delta (180px) */
  assert(rail.main.w > expanded.main.w + 200, "main content did not widen when sidebar collapsed: " + JSON.stringify({ expanded: expanded.main.w, rail: rail.main.w }));
  assert(rail.stage.w > expanded.stage.w + 100, "map stage did not widen when sidebar collapsed: " + JSON.stringify({ expanded: expanded.stage.w, rail: rail.stage.w }));
  assert(rail.mapState && Math.abs(rail.mapState.width - rail.stage.w) <= 2, "map handle width did not follow the widened stage: " + JSON.stringify({ state: rail.mapState, stage: rail.stage }));
  assert(rail.svg && Math.abs(rail.svg.w - rail.stage.w) <= 2 && Math.abs(rail.svg.h - rail.stage.h) <= 2, "SVG overlay did not resize with the stage: " + JSON.stringify({ svg: rail.svg, stage: rail.stage }));
  assert(rail.canvasBackingWidth > Math.round((expanded.canvasBackingWidth || 0) * 1.1), "canvas backing store did not grow after collapse: " + JSON.stringify({ before: expanded.canvasBackingWidth, after: rail.canvasBackingWidth }));
  assert(rail.scrollWidth <= rail.innerWidth + 1, "horizontal overflow after collapse: " + JSON.stringify({ scrollWidth: rail.scrollWidth, innerWidth: rail.innerWidth }));
  await page.screenshot({ path: `${OUT_DIR}/sidebar-collapsed-1440.png` });

  /* --- reload keeps the menu hidden --------------------------------------- */
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-map-point").length > 0, null, { timeout: 20000 });
  await page.waitForTimeout(900);
  s = await snapshot(page);
  assert(s.datasetSidebar === "collapsed", "reload lost the collapsed state: " + s.datasetSidebar);
  assert(s.stored === "1", "reload lost localStorage value: " + s.stored);
  assert(s.sidebar.w <= 2, "menu width after reload unexpected: " + s.sidebar.w);
  assert(s.toggle.text.startsWith("☰"), "reload lost the show-menu button: " + s.toggle.text);
  assert(s.firstButton.rect.w === 0, "menu items visible after reload: " + JSON.stringify(s.firstButton));
  assert(s.stage.w > expanded.stage.w + 100 && s.mapState && Math.abs(s.mapState.width - s.stage.w) <= 2, "map did not stay widened after reload: " + JSON.stringify({ stage: s.stage, state: s.mapState }));
  await page.screenshot({ path: `${OUT_DIR}/sidebar-collapsed-reloaded-1440.png` });

  /* --- expand again and confirm persistence ------------------------------- */
  await page.locator("[data-sidebar-toggle]").click();
  await page.waitForFunction(() => document.documentElement.dataset.sidebar === "expanded");
  await page.waitForTimeout(600);
  s = await snapshot(page);
  assert(s.stored === "0", "expanded state was not saved: " + s.stored);
  assert(s.sidebar.w >= 230 && s.sidebar.w <= 268, "sidebar did not restore its width: " + s.sidebar.w);
  assert(s.firstButton.labelDisplay !== "none" && s.toggle.text.startsWith("«") && s.toggle.ariaExpanded === "true", "expanded controls not restored: " + JSON.stringify(s.toggle));
  assert(s.navSubVisible && s.sidefootVisible, "nav sub / footer not restored on expand");
  assert(Math.abs(s.stage.w - expanded.stage.w) <= 3, "map stage width did not return to expanded size: " + JSON.stringify({ before: expanded.stage.w, after: s.stage.w }));
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-map-point").length > 0, null, { timeout: 20000 });
  await page.waitForTimeout(700);
  s = await snapshot(page);
  assert(s.datasetSidebar === "expanded" && s.sidebar.w >= 230 && s.toggle.text.startsWith("«"), "reload did not keep the sidebar expanded: " + JSON.stringify({ ds: s.datasetSidebar, w: s.sidebar.w, toggle: s.toggle }));
  assert(s.scrollWidth <= s.innerWidth + 1, "horizontal overflow after expand: " + JSON.stringify({ scrollWidth: s.scrollWidth, innerWidth: s.innerWidth }));

  /* --- layout switch: creator hides toggle, returning restores collapse --- */
  await page.evaluate(v => { const s = document.getElementById("header-layout"); s.value = v; s.dispatchEvent(new Event("change", { bubbles: true })); }, "creator");
  await page.waitForFunction(() => document.documentElement.dataset.layout === "creator");
  await page.waitForTimeout(500);
  s = await snapshot(page);
  assert(s.toggle.visible === false, "creator top-nav layout should hide the sidebar toggle");
  assert(s.firstButton.labelDisplay !== "none", "creator layout lost its text labels");
  await page.evaluate(v => { const s = document.getElementById("header-layout"); s.value = v; s.dispatchEvent(new Event("change", { bubbles: true })); }, "intelligence");
  await page.waitForFunction(() => document.documentElement.dataset.layout === "intelligence");
  await page.waitForTimeout(500);
  await page.locator("[data-sidebar-toggle]").click();
  await page.waitForFunction(() => document.documentElement.dataset.sidebar === "collapsed");
  await page.evaluate(v => { const s = document.getElementById("header-layout"); s.value = v; s.dispatchEvent(new Event("change", { bubbles: true })); }, "global");
  await page.waitForFunction(() => document.documentElement.dataset.layout === "global");
  await page.waitForTimeout(600);
  s = await snapshot(page);
  assert(s.datasetSidebar === "collapsed" && s.sidebar.w <= 2, "global layout did not hide the menu: " + JSON.stringify({ w: s.sidebar.w }));
  assert(s.toggle.visible && s.toggle.text.startsWith("☰"), "global layout lost the show-menu button: " + JSON.stringify(s.toggle));
  await page.screenshot({ path: `${OUT_DIR}/sidebar-collapsed-global-layout-1440.png` });
  await page.evaluate(v => { const s = document.getElementById("header-layout"); s.value = v; s.dispatchEvent(new Event("change", { bubbles: true })); }, "intelligence");
  await page.waitForTimeout(400);
  await page.locator("[data-sidebar-toggle]").click();
  await page.waitForFunction(() => document.documentElement.dataset.sidebar === "expanded");
  await page.waitForTimeout(400);
  assert(errors.length === 0, "desktop console errors: " + errors.join(" | "));
  await context.close();

  /* --- mobile: no toggle, full labels, no horizontal overflow ------------- */
  const mobileContext = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  const mobile = await mobileContext.newPage();
  const mobileErrors = [];
  mobile.on("pageerror", e => mobileErrors.push("PAGE: " + e.message));
  await routeApp(mobile);
  await mobile.goto(BASE, { waitUntil: "domcontentloaded" });
  await mobile.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-map-point").length > 0, null, { timeout: 20000 });
  await mobile.waitForTimeout(900);
  const m = await snapshot(mobile);
  assert(m.toggle && m.toggle.visible === false, "mobile should hide the sidebar toggle");
  assert(m.firstButton.labelDisplay !== "none", "mobile sidebar labels should stay visible");
  assert(m.scrollWidth <= m.innerWidth + 1, "mobile horizontal overflow: " + JSON.stringify({ scrollWidth: m.scrollWidth, innerWidth: m.innerWidth }));
  await mobile.screenshot({ path: `${OUT_DIR}/sidebar-mobile-390.png` });
  assert(mobileErrors.length === 0, "mobile page errors: " + mobileErrors.join(" | "));
  await mobileContext.close();

  process.stdout.write(JSON.stringify({
    result: "passed",
    checks: ["sidebar-expanded-252", "hide-whole-menu", "show-menu-button-visible", "labelled-toggle", "localstorage-persist-collapsed", "reload-collapsed", "expand-restores-252", "reload-expanded", "main-and-map-resize", "canvas-svg-match", "creator-layout-hides-toggle", "global-layout-hide", "mobile-no-overflow"],
    widths: { expandedSidebar: expanded.sidebar.w, railSidebar: rail.sidebar.w, expandedStage: expanded.stage.w, railStage: rail.stage.w }
  }));
} finally {
  await browser.close();
}
