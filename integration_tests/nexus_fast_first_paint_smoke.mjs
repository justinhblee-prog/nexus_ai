import { chromium } from "playwright";

/* Fast first paint + cache reuse smoke (2026-12-18).
   1. The whole command centre paints before any API answer (slow server).
   2. A never-answering API aborts after the short deadline and keeps the screen.
   3. Switching tabs never re-requests or resets the dashboard.
   4. A reload inside the 5-minute cache window paints from the cached snapshot. */

const workspaceId = "wsp_77777777-7777-4777-8777-777777777777";
const browser = await chromium.launch({ headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 950 } });
const page = await context.newPage();
const requests = [];
const fail = message => { throw new Error(message); };
page.on("pageerror", error => { fail("page error: " + error.message); });

const counts = { overview: 0, intelligence: 0, jobs: 0, trends: 0 };

async function prepare(target, { delayMs = 0, hang = false } = {}) {
  await target.route("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2", route =>
    route.fulfill({ status: 200, contentType: "application/javascript", body: `window.supabase = { createClient: () => ({ auth: { getSession: async () => ({ data: { session: { access_token: "t", user: { id: "11111111-1111-4111-8111-111111111111", email: "o@n.t" } } }, error: null }), signOut: async () => ({ error: null }) } }) };` })
  );
  await target.route("http://127.0.0.1:4173/api/**", async route => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    requests.push({ path, at: Date.now() });
    const json = value => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(value) });
    const slowPaths = /\/(overview|intelligence|jobs|trends)$/;
    if (path.endsWith("/overview")) counts.overview += 1;
    if (path.endsWith("/intelligence")) counts.intelligence += 1;
    if (path.endsWith("/jobs")) counts.jobs += 1;
    if (path.endsWith("/trends")) counts.trends += 1;
    if (hang && slowPaths.test(path)) { await new Promise(() => {}); return; }
    if (delayMs && slowPaths.test(path)) await new Promise(resolve => setTimeout(resolve, delayMs));
    if (path === "/api/hosted/auth-config") return json({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" });
    if (path === "/api/hosted/session") return json({ authenticated: true, user: { user_id: "11111111-1111-4111-8111-111111111111" } });
    if (path === "/api/hosted/workspaces") return json({ items: [{ workspace_id: workspaceId, workspace_name: "Fast Paint QA", member_role: "owner" }] });
    if (path.endsWith("/overview")) { return json({ job_count: 4, queued_count: 1, review_pending_count: 1, published_count: 2, active_channel_count: 1, worker_activation: {}, worker_health: "not_observed" }); }
    if (path.endsWith("/channels")) return json({ items: [{ channel_id: "33333333-3333-4333-8333-333333333333", platform: "youtube", display_name: "Fast Channel", is_active: true }] });
    if (path.endsWith("/jobs")) { return json({ items: [{ job_id: "job-1", title: "AI 크리에이터 트렌드", stage: "review_pending", approval_status: "pending", created_at: "2026-12-18T00:00:00Z" }] }); }
    if (path.endsWith("/topic-queue") || path.endsWith("/trend-approvals") || path.endsWith("/schedules")) return json({ items: [] });
    if (path.endsWith("/trends")) { return json({ items: [], country_coverage: [], cross_market_topics: [], category_summary: [], scan: { status: "success", item_count: 0 } }); }
    if (path.endsWith("/intelligence")) {
      return json({
        as_of: "2026-12-18T00:00:00Z",
        trends: [
          { country_code: "KR", topic: "AI 크리에이터 트렌드", category: "technology", source: "YouTube mostPopular", source_name: "YouTube mostPopular", source_url: "https://www.youtube.com/watch?v=abc", source_rank: 1, source_score: 82, source_status: "success", observed_at: "2026-12-18T00:00:00Z", velocity_pct: 42.5 },
          { country_code: "US", topic: "AI 크리에이터 트렌드", category: "technology", source: "TikTok Creative Center", source_name: "TikTok Creative Center", source_rank: 1, source_score: 79, source_status: "success", observed_at: "2026-12-18T00:00:00Z", velocity_pct: 18.2 },
          { country_code: "JP", topic: "AI 크리에이터 트렌드", category: "technology", source: "Instagram Reels", source_name: "Instagram Reels", source_rank: 2, source_score: 71, source_status: "success", observed_at: "2026-12-18T00:00:00Z", velocity_pct: 9.1 },
          { country_code: "GB", topic: "AI 크리에이터 트렌드", category: "technology", source: "X Trends", source_name: "X Trends", source_rank: 3, source_score: 68, source_status: "success", observed_at: "2026-12-18T00:00:00Z", velocity_pct: 4.4 }
        ],
        country_coverage: ["KR", "US", "JP", "GB"].map(region => ({ region, name: ({ KR: "대한민국", US: "미국", JP: "일본", GB: "영국" })[region], coverage_status: "observed", signal_count: 1, fresh_signal_count: 1, observation_count: 3, successful_source_count: 1, configured_source_count: 1, latest_observed_at: "2026-12-18T00:00:00Z" })),
        global_summary: { configured_market_count: 46, observed_market_count: 4, observed_signal_count: 4, observed_source_count: 4, coverage_pct: 8.7 },
        cross_market_topics: [{ topic: "AI 크리에이터 트렌드", regions: ["GB", "JP", "KR", "US"], market_count: 4, source_count: 4 }],
        category_summary: [{ category: "technology", signal_count: 4, market_count: 4, source_count: 4 }],
        global_timeseries: Array.from({ length: 6 }, (_, index) => ({ date: `2026-12-${String(13 + index).padStart(2, "0")}`, observation_count: 2 + index })),
        market_timeseries: [], scan: { status: "success", item_count: 4 }, fallback_scan: null
      });
    }
    if (path.endsWith("/preferences") && request.method() === "GET") return json({ configured: true, settings: { locale: "ko", layout: "intelligence", theme: "nexus" }, locale_persisted: true });
    if (path.endsWith("/preferences")) return json({ ok: true });
    if (path.endsWith("/analytics")) return json({ status: "not_connected", channels: [] });
    if (path.includes("/social/")) return json({ items: [] });
    return json({});
  });
  await target.route("http://127.0.0.1:8000/**", route => route.abort());
}

const visibleShell = () => page.evaluate(() => {
  const map = document.querySelector("#global-intelligence-root .ngi-dot-map");
  const canvasRect = map?.getBoundingClientRect();
  const kpis = document.querySelectorAll("#global-intelligence-root .ngi-kpi-card").length;
  const overlay = document.querySelector("#nexus-network-loading");
  const overlayVisible = Boolean(overlay) && !overlay.hidden && getComputedStyle(overlay).display !== "none" && getComputedStyle(overlay).visibility !== "hidden";
  return {
    canvas: canvasRect ? Math.round(canvasRect.width) : 0,
    dots: map?.__nexusMapHandle?.getState?.().dotCount || 0,
    kpis,
    pipeline: document.querySelectorAll("#global-intelligence-root .ngi-pipeline-stage").length,
    overlayVisible,
    badge: document.querySelector("#sync-badge")?.textContent?.trim() || "",
    trendText: document.querySelector("#global-intelligence-root .ngi-skeleton, #global-intelligence-root .ngi-loading") ? "skeleton" : "shell"
  };
});

const result = { result: "failed" };
try {
  /* ---------- 1. slow server: paint first ---------- */
  await prepare(page, { delayMs: 9000 });
  const started = Date.now();
  await page.goto("http://127.0.0.1:4173/workspace.html", { waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root .ngi-dot-map")?.__nexusMapHandle, null, { timeout: 7000 });
  const firstPaintMs = Date.now() - started;
  const paint = await visibleShell();
  if (paint.canvas < 300 || paint.dots < 2500) fail("The dot map was not painted before the API answered: " + JSON.stringify(paint));
  if (paint.kpis !== 4 || paint.pipeline !== 6) fail("KPI/pipeline shell missing on first paint: " + JSON.stringify(paint));
  if (paint.overlayVisible) fail("The full-screen loading overlay blocked the first screen: " + JSON.stringify(paint));
  if (firstPaintMs > 4000) fail("First paint took too long: " + firstPaintMs + "ms");
  result.firstPaintMs = firstPaintMs;
  result.firstPaint = paint;
  console.log("PASS first paint without waiting for the API:", firstPaintMs + "ms", JSON.stringify(paint));

  /* ---------- 2. hung API: short timeout keeps the screen ---------- */
  const hungContext = await browser.newContext({ viewport: { width: 1440, height: 950 } });
  const hung = await hungContext.newPage();
  const hungErrors = [];
  hung.on("pageerror", error => hungErrors.push(error.message));
  await hung.route("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2", route => route.fulfill({ status: 200, contentType: "application/javascript", body: `window.supabase = { createClient: () => ({ auth: { getSession: async () => ({ data: { session: { access_token: "t", user: { id: "11111111-1111-4111-8111-111111111111", email: "o@n.t" } } }, error: null }), signOut: async () => ({ error: null }) } }) };` }));
  await hung.route("http://127.0.0.1:4173/api/**", async route => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith("/auth-config")) return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" }) });
    if (path.endsWith("/session")) return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ authenticated: true, user: { user_id: "11111111-1111-4111-8111-111111111111" } }) });
    if (path.endsWith("/workspaces")) return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ items: [{ workspace_id: workspaceId, workspace_name: "Hung QA", member_role: "owner" }] }) });
    if (path.endsWith("/preferences") && route.request().method() === "GET") return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ configured: true, settings: { locale: "ko", layout: "intelligence", theme: "nexus" } }) });
    return new Promise(() => {}); // never answers
  });
  const hungStart = Date.now();
  await hung.goto("http://127.0.0.1:4173/workspace.html", { waitUntil: "domcontentloaded" });
  await hung.waitForFunction(() => document.querySelector("#global-intelligence-root .ngi-dot-map")?.__nexusMapHandle, null, { timeout: 8000 });
  await hung.waitForTimeout(6000);
  const hungState = await hung.evaluate(() => ({
    canvas: Math.round(document.querySelector("#global-intelligence-root .ngi-dot-map")?.getBoundingClientRect().width || 0),
    dots: document.querySelector("#global-intelligence-root .ngi-dot-map")?.__nexusMapHandle?.getState?.().dotCount || 0,
    kpis: document.querySelectorAll("#global-intelligence-root .ngi-kpi-card").length,
    badge: document.querySelector("#sync-badge")?.textContent?.trim() || "",
    badgeState: document.querySelector("#sync-badge")?.dataset?.state || "",
    errorScreen: Boolean(document.querySelector("#app > .loading.error")),
    notice: document.querySelector("#notice")?.textContent?.trim().slice(0, 60) || ""
  }));
  const hungElapsed = Date.now() - hungStart;
  if (hungState.canvas < 300 || hungState.dots < 2500 || hungState.kpis !== 4) fail("A hung API blanked the dashboard: " + JSON.stringify(hungState));
  if (hungState.errorScreen) fail("A hung API produced the error screen: " + JSON.stringify(hungState));
  result.hungApi = { elapsedMs: hungElapsed, ...hungState };
  console.log("PASS hung API tolerated after", hungElapsed + "ms", JSON.stringify(hungState));
  await hung.close();
  await hungContext.close();

  /* ---------- 3. tab switching reuses the loaded data ---------- */
  /* Fast context: every later check runs against an answering server. */
  const fastContext = await browser.newContext({ viewport: { width: 1440, height: 950 } });
  const fastPage = await fastContext.newPage();
  const fastErrors = [];
  fastPage.on("pageerror", error => fastErrors.push(error.message));
  await prepare(fastPage, { delayMs: 0 });
  await fastPage.goto("http://127.0.0.1:4173/workspace.html", { waitUntil: "domcontentloaded" });
  await fastPage.waitForFunction(() => {
    const value = document.querySelector("#global-intelligence-root .ngi-kpis .ngi-kpi-card strong")?.textContent || "";
    return !/^0$/.test(value.trim());
  }, null, { timeout: 15000 });
  await fastPage.waitForTimeout(600);
  const before = { ...counts };
  const dashboardText = await fastPage.locator("#global-intelligence-root .ngi-kpis").innerText();
  for (const view of ["studio", "review", "dashboard", "analytics", "dashboard", "discovery", "dashboard"]) {
    await fastPage.locator('[data-view="' + view + '"]').click();
    await fastPage.waitForTimeout(120);
  }
  await fastPage.waitForTimeout(400);
  const afterSwitch = { ...counts };
  const afterText = await fastPage.locator("#global-intelligence-root .ngi-kpis").innerText();
  if (JSON.stringify(before) !== JSON.stringify(afterSwitch)) fail("Tab switching re-requested the workspace data: " + JSON.stringify({ before, afterSwitch }));
  if (dashboardText !== afterText) fail("Tab switching reset the dashboard KPIs: " + JSON.stringify({ dashboardText, afterText }));
  const switchOverlay = await fastPage.evaluate(() => { const overlay = document.querySelector("#nexus-network-loading"); return Boolean(overlay) && !overlay.hidden; });
  if (switchOverlay) fail("Tab switching showed the full-screen loading overlay");
  result.tabSwitch = { before, afterSwitch, stable: dashboardText === afterText };
  console.log("PASS tabs reused the loaded data:", JSON.stringify(afterSwitch));

  /* ---------- 4. reload inside the cache window paints from cache ---------- */
  const cacheState = await fastPage.evaluate(() => ({ cached: Object.keys(sessionStorage).some(key => key.startsWith("nexus-workspace-data")), keys: Object.keys(sessionStorage).slice(0, 12) }));
  if (!cacheState.cached) fail("The workspace snapshot was not stored in sessionStorage");
  const countBeforeReload = { ...counts };
  const reloadStart = Date.now();
  await fastPage.reload({ waitUntil: "domcontentloaded" });
  await fastPage.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-dot-map").length > 0, null, { timeout: 6000 });
  const reloadPaintMs = Date.now() - reloadStart;
  const cachedPaint = await visibleShell();
  if (cachedPaint.canvas < 300 || cachedPaint.kpis !== 4) fail("A cached reload did not paint the dashboard: " + JSON.stringify(cachedPaint));
  if (cachedPaint.overlayVisible) fail("A cached reload blocked the screen with the loading overlay");
  if (reloadPaintMs > 4000) fail("Cached reload paint was slow: " + reloadPaintMs + "ms");
  result.cachedReload = { reloadPaintMs, ...cachedPaint, countsBeforeReload: countBeforeReload, countsAfterReload: { ...counts }, errors: fastErrors };
  console.log("PASS cached reload painted in", reloadPaintMs + "ms", JSON.stringify(cachedPaint));

  /* ---------- 5. SNS platform analysis is visible ---------- */
  await fastPage.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-platform-badge").length > 0, null, { timeout: 12000 });
  await fastPage.locator('.ngi-country-shape[data-map-country="KR"]').click({ force: true });
  await fastPage.waitForFunction(() => document.querySelector("#global-intelligence-root .ngi-dot-map").__nexusMapHandle.getState().selectedRegion === "KR", null, { timeout: 12000 });
  await fastPage.waitForTimeout(800);
  const sns = await fastPage.evaluate(() => ({
    legend: [...document.querySelectorAll("#global-intelligence-root .ngi-platform-legend .ngi-platform-badge")].map(node => node.textContent.trim()),
    mix: [...document.querySelectorAll("#global-intelligence-root .ngi-market-platforms .ngi-platform-badge")].map(node => node.textContent.trim()),
    spread: [...document.querySelectorAll("#global-intelligence-root .ngi-market-spread .ngi-spread-target")].map(node => node.textContent.trim()),
    arcPlatforms: document.querySelector("#global-intelligence-root .ngi-dot-map").__nexusMapHandle.getState().ambientArcs.map(arc => arc.platform?.id || "").filter(Boolean)
  }));
  if (!sns.legend.length) fail("The SNS platform legend is missing from the map: " + JSON.stringify(sns));
  if (!sns.mix.length) fail("The selected market has no SNS platform mix: " + JSON.stringify(sns));
  if (!sns.spread.length) fail("The selected market has no spread-target list: " + JSON.stringify(sns));
  if (!sns.arcPlatforms.length) fail("Shared spread arcs carry no SNS platform: " + JSON.stringify(sns));
  result.sns = sns;
  console.log("PASS SNS platform analysis:", JSON.stringify(sns));

  result.result = "passed";
  console.log(JSON.stringify(result, null, 2));
} catch (error) {
  console.error(JSON.stringify({ ...result, result: "failed", error: error.message }, null, 2));
  process.exitCode = 1;
} finally {
  await browser.close();
}
