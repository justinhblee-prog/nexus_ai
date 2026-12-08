import { chromium } from "playwright";
import { mkdir, readFile } from "node:fs/promises";

const workspaceHtml = await readFile(new URL("../workspace.html", import.meta.url), "utf8");
await mkdir("artifacts", { recursive: true });
const signupHtml = await readFile(new URL("../signup.html", import.meta.url), "utf8");
const userId = "11111111-1111-4111-8111-111111111111";
const workspaceId = "wsp_22222222-2222-4222-8222-222222222222";
const channelId = "33333333-3333-4333-8333-333333333333";
const session = {
  access_token: "mock-hosted-access-token",
  user: { id: userId, email: "owner@example.test" }
};
const authShim = `
const session = ${JSON.stringify(session)};
const storageKey = "nexus-hosted-auth-session";
function readSession(storage) {
  if (window.__NEXUS_MOCK_NO_SESSION__) return null;
  try { return JSON.parse(storage?.getItem(storageKey) || "null"); } catch (_) { return null; }
}
function createClient(_url, _key, options = {}) {
  const storage = options.auth?.storage;
  window.__NEXUS_MOCK_SHARED_STORAGE__ = storage === window.localStorage;
  if (window.name === "nexus-oauth-initiator") storage?.setItem(storageKey, JSON.stringify(session));
  return { auth: {
    getSession: async () => ({ data: { session: readSession(storage) }, error: null }),
    getUser: async () => ({ data: { user: readSession(storage)?.user || null }, error: null }),
    signOut: async () => ({ error: null }),
    onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } })
  }};
}
export { createClient };
`;
const globalAuthShim = `
const session = ${JSON.stringify(session)};
const storageKey = "nexus-hosted-auth-session";
function readSession(storage) {
  if (window.__NEXUS_MOCK_NO_SESSION__) return null;
  try { return JSON.parse(storage?.getItem(storageKey) || "null"); } catch (_) { return null; }
}
window.supabase = { createClient(_url, _key, options = {}) {
  const storage = options.auth?.storage;
  window.__NEXUS_MOCK_SHARED_STORAGE__ = storage === window.localStorage;
  if (window.name === "nexus-oauth-initiator") storage?.setItem(storageKey, JSON.stringify(session));
  return { auth: {
    getSession: async () => ({ data: { session: readSession(storage) }, error: null }),
    getUser: async () => ({ data: { user: readSession(storage)?.user || null }, error: null }),
    signOut: async () => ({ error: null }),
    onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } })
  }};
}};
`;
const browser = await chromium.launch({ headless: true });
const context = await browser.newContext({ viewport: { width: 1365, height: 900 } });
const page = await context.newPage();
await page.addInitScript(() => { window.name = "nexus-oauth-initiator"; });
const pageErrors = [];
const apiCalls = [];
const apiRequests = [];
let failTopicQueue = false;
let topicQueueItems = [];
let analyticsRefreshCalls = 0;
let failAnalytics = false;
let failSocialConnections = false;
let createdJobCalls = 0;
let createdTopicCalls = 0;
let approvedJobCalls = 0;
let rejectedJobCalls = 0;
let savedPreferences = null;
let preferencesWriteCalls = 0;
let reviewFixturesEnabled = false;
const queuedJobFixture = { job_id: "77777777-7777-4777-8777-777777777777", title: "Queued Shorts fixture", topic: "NEXUS queued topic", stage: "queued", approval_status: "pending", created_at: "2026-11-29T07:59:00Z" };
const reviewJobs = [
  { job_id: "55555555-5555-4555-8555-555555555555", title: "Approval fixture", topic: "Approval fixture", stage: "review_pending", approval_status: "pending", created_at: "2026-11-29T08:00:00Z" },
  { job_id: "66666666-6666-4666-8666-666666666666", title: "Rejection fixture", topic: "Rejection fixture", stage: "review_pending", approval_status: "pending", created_at: "2026-11-29T08:01:00Z" }
];
page.on("pageerror", error => pageErrors.push(error.stack || error.message));
page.on("console", message => { if (message.type() === "error" && /\b(Uncaught|SyntaxError|ReferenceError|TypeError)\b/.test(message.text())) pageErrors.push("console: " + message.text() + " @ " + JSON.stringify(message.location())); });

try {
  await context.route("https://esm.sh/@supabase/supabase-js@2.119.2", route =>
    route.fulfill({ status: 200, contentType: "application/javascript", body: authShim })
  );
  await context.route("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2", route =>
    route.fulfill({ status: 200, contentType: "application/javascript", body: globalAuthShim })
  );
  await context.route("http://127.0.0.1:4173/**", async route => {
    const url = new URL(route.request().url());
    if (url.pathname === "/" && url.searchParams.get("youtube") === "connected") {
      return route.fulfill({
        status: 200,
        contentType: "text/html; charset=utf-8",
        body: workspaceHtml
      });
    }
    if (url.pathname === "/signup" && url.searchParams.get("youtube") === "connected") {
      return route.fulfill({
        status: 200,
        contentType: "text/html; charset=utf-8",
        body: signupHtml
      });
    }
    return route.continue();
  });
  await context.route("**/api/**", async route => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    apiCalls.push(path);
    apiRequests.push({ method: request.method(), path });
    const json = value => route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(value)
    });

    const configuredRegions = [
      "KR","US","JP","GB","CA","AU","DE","FR","ES","IT","BR","MX","IN","ID","SG","MY",
      "TH","PH","VN","TR","NL","SE","NO","DK","FI","PL","CH","AT","BE","AR","CL","CO",
      "ZA","NG","EG","AE","SA","NZ","IE","PT","IL","HK","TW","PK","BD","KE"
    ];
    const configuredCoverage = configuredRegions.map(region => ({
      region,
      name: ({KR:"대한민국",US:"미국",JP:"일본",GB:"영국",DE:"독일"})[region] || region,
      coverage_status: ["KR","US","JP","GB"].includes(region) ? "observed" : "not_observed",
      signal_count: ["KR","US","JP","GB"].includes(region) ? 1 : 0,
      successful_source_count: ["KR","US","JP","GB"].includes(region) ? 1 : 0,
      configured_source_count: 1
    }));

    if (path === "/api/hosted/auth-config") {
      return json({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" });
    }
    if (path === "/api/hosted/session") {
      return json({ authenticated: true, user: { user_id: userId } });
    }
    if (path === "/api/hosted/workspaces") {
      return json({ items: [{
        workspace_id: workspaceId,
        workspace_name: "NEXUS Test Workspace",
        member_role: "owner"
      }] });
    }
    if (path.endsWith("/preferences")) {
      if (request.method() === "PUT") {
        preferencesWriteCalls += 1;
        savedPreferences = request.postDataJSON();
        return json({ configured: true, settings: savedPreferences });
      }
      return json({ configured: false, settings: null });
    }
    if (path.endsWith("/overview")) return json({
      job_count: 1, queued_count: 1, review_pending_count: 0,
      published_count: 0, active_channel_count: 1,
      worker_activation: { render: false, upload: false, trends: false, account_deletion: false },
      worker_health: "not_observed"
    });
    if (path.endsWith("/social/platforms")) return json({ items: [
      { id: "youtube", label: "YouTube", status: "ready", connected_account_count: 1, connectable: true },
      { id: "tiktok", label: "TikTok", status: "coming_soon", connected_account_count: 0, connectable: false }
    ] });
    if (path.endsWith("/social/connections")) {
      if (failSocialConnections) {
        return route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ detail: "connections unavailable" }) });
      }
      return json({ items: [{
        provider: "youtube", connection_id: "44444444-4444-4444-8444-444444444444",
        display_name: "NEXUS Test Account", status: "connected"
      }] });
    }
    if (path.endsWith("/channels")) return json({ items: [{
      channel_id: channelId,
      platform: "youtube",
      display_name: "NEXUS Test Channel",
      is_active: true
    }] });
    if (path.endsWith("/jobs") && request.method() === "POST") {
      createdJobCalls += 1;
      return json({ job_id: "77777777-7777-4777-8777-777777777777", stage: "queued" });
    }
    if (path.endsWith("/jobs")) return json({ items: reviewFixturesEnabled ? reviewJobs : [queuedJobFixture] });
    if (path.endsWith("/approve") && request.method() === "POST") {
      approvedJobCalls += 1;
      const job = reviewJobs.find(item => path.includes(item.job_id));
      if (job) { job.stage = "approved"; job.approval_status = "approved"; }
      return json({ approved: true });
    }
    if (path.endsWith("/reject") && request.method() === "POST") {
      rejectedJobCalls += 1;
      const job = reviewJobs.find(item => path.includes(item.job_id));
      if (job) { job.stage = "rejected"; job.approval_status = "rejected"; }
      return json({ rejected: true });
    }
    if (path.endsWith("/topic-queue") && failTopicQueue) {
      return route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ detail: "topic queue unavailable" }) });
    }
    if (path.endsWith("/topic-queue") && request.method() === "POST") {
      createdTopicCalls += 1;
      const item = { topic_id: "88888888-8888-4888-8888-888888888888", topic: request.postDataJSON().topic };
      topicQueueItems.push(item);
      return json({ item });
    }
    if (path.endsWith("/topic-queue")) return json({ items: topicQueueItems });
    if (path.endsWith("/analytics")) {
      if (url.searchParams.get("refresh") === "true") {
        analyticsRefreshCalls += 1;
        if (failAnalytics) {
          return route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ detail: "analytics unavailable" }) });
        }
      }
      return json({
        status: "not_connected",
        note: "Mocked Analytics is not connected.",
        channels: []
      });
    }
    if (path.endsWith("/intelligence/overview") || path.endsWith("/intelligence")) return json({
      as_of: "2026-12-03T00:00:00Z",
      total: 3,
      regions: [{ country_code: "KR", trend_count: 1 }, { country_code: "US", trend_count: 1 }, { country_code: "JP", trend_count: 1 }],
      trends: [
        { topic: "Korea AI Creator Trend", country_code: "KR", category: "technology", source: "QA fixture · Google Trends KR", source_url: "https://trends.google.com/trending?geo=KR", source_score: 82, source_score_label: "Provider index · QA fixture", source_rank: 1, velocity_pct: null, observed_at: "2026-12-03T00:00:00Z" },
        { topic: "US Robotics Trend", country_code: "US", category: "technology", source: "QA fixture · Google Trends US", source_url: "https://trends.google.com/trending?geo=US", source_score: 79, source_score_label: "Provider index · QA fixture", source_rank: 1, velocity_pct: null, observed_at: "2026-12-03T00:00:00Z" },
        { topic: "Japan Anime Trend", country_code: "JP", category: "entertainment", source: "QA fixture · Google Trends JP", source_url: "https://trends.google.com/trending?geo=JP", source_score: 74, source_score_label: "Provider index · QA fixture", source_rank: 1, velocity_pct: null, observed_at: "2026-12-03T00:00:00Z" }
      ],
      global_summary: {
        configured_market_count: 46, observed_market_count: 3, observed_signal_count: 3,
        observed_source_count: 3, coverage_pct: 6.5,
        coverage_note: "QA fixture: 3 of 46 configured markets are represented."
      },
      country_coverage: configuredCoverage,
      cross_market_topics: [{ topic: "Shared AI Trend", regions: ["KR", "US"], market_count: 2, source_count: 2 }],
      category_summary: [{ category: "Technology", regions: ["KR", "US"], signal_count: 2, market_count: 2, source_count: 2 }],
      scan: { status: "success", item_count: 3, completed_at: "2026-12-03T00:00:00Z" }
    });
    if (path.endsWith("/trend-approvals")) return json({ items: [] });
    if (path.endsWith("/trends")) return json({
      items: [
        { region: "KR", topic: "Korea AI Creator Trend", source_name: "QA fixture · Google Trends KR", source_url: "https://trends.google.com/trending?geo=KR", rank_no: 1, source_rank: 1, source_score: 82, source_score_label: "Provider index · QA fixture", growth_pct: null, history: [] },
        { region: "US", topic: "US Robotics Trend", source_name: "QA fixture · Google Trends US", source_url: "https://trends.google.com/trending?geo=US", rank_no: 1, source_rank: 1, source_score: 79, source_score_label: "Provider index · QA fixture", growth_pct: null, history: [] },
        { region: "JP", topic: "Japan Anime Trend", source_name: "QA fixture · Google Trends JP", source_url: "https://trends.google.com/trending?geo=JP", rank_no: 1, source_rank: 1, source_score: 74, source_score_label: "Provider index · QA fixture", growth_pct: null, history: [] },
        { region: "GB", topic: "UK Climate Trend", source_name: "QA fixture · Google Trends GB", source_url: "https://trends.google.com/trending?geo=GB", rank_no: 1, source_rank: 1, source_score: 70, source_score_label: "Provider index · QA fixture", growth_pct: null, history: [] }
      ],
      market_summary: {
        KR: { signal_count: 1, source_count: 1, growth_signal_count: 0 },
        US: { signal_count: 1, source_count: 1, growth_signal_count: 0 },
        JP: { signal_count: 1, source_count: 1, growth_signal_count: 0 },
        GB: { signal_count: 1, source_count: 1, growth_signal_count: 0 }
      },
      global_summary: {
        configured_market_count: 46, observed_market_count: 4, observed_signal_count: 4,
        observed_source_count: 4, cross_market_topic_count: 1,
        coverage_note: "QA fixture: 4 of 46 configured markets are represented."
      },
      country_coverage: configuredCoverage,
      cross_market_topics: [{ topic: "Shared AI Trend", regions: ["KR", "US"], market_count: 2, source_count: 2 }],
      category_summary: [{ category: "Technology", regions: ["KR", "US"], signal_count: 2, market_count: 2, source_count: 2 }],
      scan: { status: "success", item_count: 4, completed_at: "2026-12-03T00:00:00Z" },
      observation_store_available: false
    });
    return json({});
  });

  await page.goto("http://127.0.0.1:4173/signup.html?youtube=connected", {
    waitUntil: "domcontentloaded"
  });
  await page.waitForSelector("#view-studio.active", { timeout: 10000 });
  await page.waitForFunction(() =>
    document.querySelector("#heading")?.textContent === "AI 콘텐츠 제작"
  );
  const channelOptions = await page.locator("#channel option").allTextContents();
  if (!channelOptions.some(value => value.includes("NEXUS Test Channel"))) {
    throw new Error("The connected YouTube channel was not loaded into the Shorts Studio channel selector");
  }
  if (!page.url().includes("youtube=connected") && !page.url().endsWith("/")) {
    throw new Error("The OAuth return URL was not normalized after the workspace transition");
  }
  if (!apiCalls.includes("/api/hosted/session") ||
      !apiCalls.includes("/api/hosted/workspaces") ||
      !apiCalls.some(path => path.endsWith("/channels"))) {
    throw new Error("The OAuth return did not restore and verify the authenticated workspace session");
  }

  // Account management must remain inside the authenticated workspace. The
  // Settings/Publishing entry points must never expose the legacy signup page.
  if (await page.locator('a[href="/signup?manage=1"]').count()) {
    throw new Error("A legacy account-management link still routes into signup?manage=1");
  }
  await page.locator('.nav [data-view="publishing"]').click();
  await page.locator('[data-open-account-management]').click();
  await page.waitForFunction(() => document.querySelector("#heading")?.textContent === "워크스페이스 설정");
  await page.waitForFunction(() => document.querySelector("#account-notice")?.textContent.includes("동기화 완료"));
  if (new URL(page.url()).pathname !== "/") {
    throw new Error("Account management left the authenticated NEXUS workspace");
  }
  if (!apiCalls.some(path => path.endsWith("/social/platforms")) ||
      !apiCalls.some(path => path.endsWith("/social/connections"))) {
    throw new Error("Workspace Settings did not load the authenticated social account inventory");
  }
  failSocialConnections = true;
  await page.locator("#refresh-accounts").click();
  await page.waitForFunction(() => document.querySelector("#account-notice")?.textContent.includes("연결 계정 조회 실패"));
  if (!(await page.locator("#social-platforms").innerText()).includes("YouTube") ||
      !(await page.locator("#social-channels").innerText()).includes("NEXUS Test Channel")) {
    throw new Error("A failed connection-list request hid healthy platform and channel inventory");
  }
  failSocialConnections = false;
  await page.locator("#refresh-accounts").click();
  await page.waitForFunction(() => document.querySelector("#account-notice")?.textContent.includes("동기화 완료"));
  // Four independently selectable visual themes; A/B/C/D changes navigation placement only.
  const themePicker = page.locator("#header-theme");
  if (await themePicker.count() !== 1 ||
      await page.locator("[data-visual-theme]").count() !== 0 ||
      await page.locator("#accent-preset").count() !== 1 ||
      await page.locator("#accent-color").count() !== 1) {
    throw new Error("Workspace must expose four selectable visual themes and customizable accent controls");
  }
  const themeProfiles = ["spotify", "pinterest", "runwayml", "apple"];
  for (const theme of themeProfiles) {
    const themeResponsePromise = page.waitForResponse(response =>
      response.url().includes("/preferences") && response.request().method() === "PUT"
    );
    await themePicker.selectOption(theme);
    await page.waitForFunction(expected => document.documentElement.dataset.theme === expected, theme);
    const themeResponse = await themeResponsePromise;
    if (!themeResponse.ok()) throw new Error("Theme preference API returned " + themeResponse.status());
  }
  const layoutResponsePromise = page.waitForResponse(response =>
    response.url().includes("/preferences") && response.request().method() === "PUT"
  );
  await page.locator("#header-layout").selectOption("creator");
  const layoutResponse = await layoutResponsePromise;
  if (!layoutResponse.ok()) throw new Error("Navigation layout preference API returned " + layoutResponse.status());
  if (await page.evaluate(() => document.documentElement.dataset.theme) !== "apple") {
    throw new Error("Changing navigation placement overwrote the selected visual theme");
  }
  const restoreThemeResponsePromise = page.waitForResponse(response =>
    response.url().includes("/preferences") && response.request().method() === "PUT"
  );
  await themePicker.selectOption("spotify");
  const restoreThemeResponse = await restoreThemeResponsePromise;
  if (!restoreThemeResponse.ok()) throw new Error("Restoring Spotify theme failed");
  await page.locator("#header-layout").selectOption("intelligence");
  await page.waitForFunction(() => document.documentElement.dataset.theme === "spotify");
  const themeAccents = {
    blue: "#4d8dff",
    violet: "#9b87f5",
    teal: "#39d6a0",
    coral: "#ff7f73",
    amber: "#f4c16b"
  };
  const accentPicker = page.locator("#accent-preset");
  for (const [preset, accent] of Object.entries(themeAccents)) {
    await accentPicker.selectOption(preset);
    await page.waitForFunction(expectedAccent =>
      getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() === expectedAccent,
      accent
    );
  }
  await accentPicker.selectOption("blue");
  await page.waitForFunction(() => getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() === "#4d8dff");
  const settingsSaveState = await page.evaluate(() => ({
    active: document.querySelector("#view-settings")?.classList.contains("active"),
    hasHandler: typeof document.querySelector("#save-settings")?.onclick === "function",
    buttonText: document.querySelector("#save-settings")?.textContent,
    disabled: document.querySelector("#save-settings")?.disabled,
    handler: String(document.querySelector("#save-settings")?.onclick || "")
  }));
  if (!settingsSaveState.active || !settingsSaveState.hasHandler || !(await page.locator("#save-settings").isVisible())) {
    throw new Error("Workspace settings save control is not active: " + JSON.stringify(settingsSaveState));
  }
  const preferenceResponsePromise = page.waitForResponse(response =>
    response.url().includes("/preferences") && response.request().method() === "PUT"
  );
  await page.locator("#save-settings").click();
  const preferenceResponse = await preferenceResponsePromise;
  if (!preferenceResponse.ok()) throw new Error("Workspace preferences API returned " + preferenceResponse.status());
  const expectedPreferences = {
    theme: "spotify", accent: "#4d8dff", density: "comfortable",
    card: "rounded", font: "pretendard", chart: "expanded"
  };
  const activeTheme = await page.evaluate(() => document.documentElement.dataset.theme);
  if (preferencesWriteCalls < 1 || activeTheme !== expectedPreferences.theme ||
      savedPreferences?.theme !== "navy" || savedPreferences?.accent?.toLowerCase() !== expectedPreferences.accent ||
      savedPreferences?.density !== expectedPreferences.density || savedPreferences?.card !== expectedPreferences.card ||
      savedPreferences?.font !== expectedPreferences.font || savedPreferences?.chart !== expectedPreferences.chart) {
    throw new Error("Workspace preferences did not persist as selected: " + JSON.stringify({ preferencesWriteCalls, savedPreferences, expectedPreferences, apiRequests: apiRequests.slice(-12), pageErrors, notice: await page.locator("#notice").textContent() }));
  }

  // Create a Shorts job and a saved topic through the real UI forms (mocked API).
  await page.locator('.nav [data-view="studio"]').click();
  if (!(await page.locator("#studio-jobs").innerText()).includes("제작 대기")) {
    throw new Error("A queued job was incorrectly labeled as awaiting human approval");
  }
  await page.locator("#topic").fill("NEXUS browser smoke topic");
  await page.locator("#studio-title").fill("NEXUS live storyboard title");
  await page.locator("#studio-script").fill("Hook\n첫 문장 실시간 미리보기\nBody\n핵심 정보와 근거");
  if ((await page.locator("#studio-preview-title").innerText()) !== "NEXUS live storyboard title" ||
      (await page.locator("#studio-preview-caption").innerText()) !== "첫 문장 실시간 미리보기") {
    throw new Error("Live storyboard preview did not reflect the current title and script");
  }
  if ((await page.locator("#voice-preview-generate").getAttribute("type")) !== "button") {
    throw new Error("Voice preview control must not submit the production form");
  }
  await page.locator("#create-form button[type=\"submit\"]").click();
  await page.waitForFunction(() => document.querySelector("#topic")?.value === "");
  if (createdJobCalls !== 1) throw new Error("AI Content Studio did not submit a Shorts job request");
  await page.locator('.nav [data-view="planning"]').click();
  await page.locator("#saved-topic").fill("NEXUS saved topic smoke");
  const topicSaveResponsePromise = page.waitForResponse(response => response.url().endsWith("/topic-queue") && response.request().method() === "POST");
  await page.locator("#topic-form button").click();
  const topicSaveResponse = await topicSaveResponsePromise;
  if (!topicSaveResponse.ok()) throw new Error("Content Planning topic save returned " + topicSaveResponse.status());
  if (createdTopicCalls !== 1) throw new Error("Content Planning POST did not reach the workspace topic-queue API");
  await page.locator('.nav [data-view="dashboard"]').click();
  const topicQueueRefresh = page.waitForResponse(response => response.url().endsWith("/topic-queue") && response.request().method() === "GET");
  await page.locator("#refresh").click();
  await topicQueueRefresh;
  await page.locator('.nav [data-view="planning"]').click();
  await page.waitForFunction(() => document.querySelector("#topic-list")?.textContent.includes("NEXUS saved topic smoke"));

  // Human review must require the owner/admin confirmation and send approve/reject actions.
  reviewFixturesEnabled = true;
  await page.locator('.nav [data-view="dashboard"]').click();
  const dashboardRefresh = page.waitForResponse(response =>
    response.url().includes("/overview") && response.request().method() === "GET"
  );
  await page.locator("#refresh").click();
  const dashboardRefreshResponse = await dashboardRefresh;
  if (!dashboardRefreshResponse.ok()) throw new Error("Dashboard overview refresh returned " + dashboardRefreshResponse.status());
  await page.waitForFunction(() => {
    const notice = document.querySelector("#notice")?.textContent || "";
    return notice.includes("데이터 동기화 완료") ||
      notice.includes("기본 데이터는 갱신됐고") ||
      notice.includes("핵심 워크스페이스 데이터를 갱신하지 못했습니다");
  }, null, { timeout: 10000 }).catch(async () => {
    const state = await page.evaluate(() => ({
      notice: document.querySelector("#notice")?.textContent || "",
      activeView: document.querySelector(".view.active")?.id || "",
      locale: document.documentElement.lang
    }));
    throw new Error("Dashboard refresh did not settle: " + JSON.stringify({ state, apiRequests: apiRequests.slice(-20), pageErrors }));
  });
  const dashboardNotice = await page.locator("#notice").textContent();
  if (!dashboardNotice.includes("데이터 동기화 완료")) {
    throw new Error("Dashboard refresh completed with partial or failed data: " + dashboardNotice);
  }
  await page.locator('.nav [data-view="studio"]').click();
  if (!(await page.locator("#studio-jobs").innerText()).includes("승인 대기")) {
    throw new Error("A rendered review_pending job was not labeled as awaiting human approval");
  }
  await page.locator('.nav [data-view="review"]').click();
  const approvalResponsePromise = page.waitForResponse(response =>
    response.url().endsWith("/approve") && response.request().method() === "POST"
  );
  page.once("dialog", dialog => dialog.accept());
  await page.locator('[data-approve="55555555-5555-4555-8555-555555555555"]').click();
  const approvalResponse = await approvalResponsePromise;
  if (!approvalResponse.ok() || approvedJobCalls !== 1) {
    throw new Error("Human review approval did not reach the workspace API");
  }
  const rejectionResponsePromise = page.waitForResponse(response =>
    response.url().endsWith("/reject") && response.request().method() === "POST"
  );
  page.once("dialog", dialog => dialog.accept());
  await page.locator('[data-reject="66666666-6666-4666-8666-666666666666"]').click();
  const rejectionResponse = await rejectionResponsePromise;
  if (!rejectionResponse.ok() || rejectedJobCalls !== 1) {
    throw new Error("Human review rejection did not reach the workspace API");
  }
    // A failing optional topic queue must not blank the core dashboard.
  failTopicQueue = true;
  await page.locator('.nav [data-view="dashboard"]').click();
  await page.locator("#refresh").click();
  await page.waitForFunction(() => document.querySelector("#metrics")?.children.length === 4);
  if (!(await page.locator("#view-dashboard").evaluate(node => node.classList.contains("active")))) {
    throw new Error("The dashboard did not remain available when the optional topic queue failed");
  }
  await page.waitForFunction(() => document.querySelector("#notice")?.textContent.includes("주제 큐 조회 실패"));
  if (!(await page.locator("#topic-list").innerText()).includes("NEXUS saved topic smoke")) {
    throw new Error("A failed topic queue did not preserve the last successful topic snapshot");
  }
  failTopicQueue = false;
  reviewFixturesEnabled = false;
  await page.locator("#refresh").click();
  await page.waitForFunction(() => document.querySelector("#notice")?.textContent.includes("데이터 동기화 완료"));

  // Exercise every SaaS workspace section and the required top-of-view navigation.
  const workspaceViews = ["dashboard", "discovery", "planning", "studio", "review", "publishing", "analytics", "operations", "settings"];
  for (const view of workspaceViews) {
    await page.locator('.nav [data-view="' + view + '"]').click();
    if (!(await page.locator("#view-" + view).evaluate(node => node.classList.contains("active")))) {
      throw new Error("NEXUS workspace navigation failed: " + view);
    }
    const activeNavigation = await page.locator(".nav [data-view].active").getAttribute("data-view");
    if (activeNavigation !== view) {
      throw new Error("Workspace heading and active navigation are inconsistent: expected " + view + ", received " + activeNavigation);
    }
    await page.evaluate(() => window.getSelection()?.removeAllRanges());
    if (view === "dashboard") {
      const dashboardCheck = await page.evaluate(() => ({
        mapMarkets: document.querySelectorAll("#global-intelligence-root .ngi-map-point").length,
        countryShapes: document.querySelectorAll("#global-intelligence-root .ngi-country-shape").length,
        landmassFill: getComputedStyle(document.querySelector("#global-intelligence-root .ngi-country-shape")).fill,
        pipelineStages: document.querySelectorAll("#global-intelligence-root .ngi-production-status > b").length,
        duplicateTitleHidden: getComputedStyle(document.querySelector("#view-dashboard>.dashboard-toolbar>div:first-child").parentElement.firstElementChild).display === "none",
        sampleControlVisible: getComputedStyle(document.querySelector("#sample-toggle")).display !== "none"
      }));
      if (dashboardCheck.mapMarkets !== 46 || dashboardCheck.countryShapes < 170 || dashboardCheck.pipelineStages !== 4 ||
          dashboardCheck.landmassFill === "rgb(0, 0, 0)" || !dashboardCheck.duplicateTitleHidden ||
          !dashboardCheck.sampleControlVisible) {
        throw new Error("Global Intelligence dashboard visual contract failed: " + JSON.stringify(dashboardCheck));
      }
    }
    await page.screenshot({ path: "artifacts/nexus-" + view + "-desktop.png", fullPage: true });
    if (view === "operations") {
      const workerStatus = await page.locator("#worker-status").innerText();
      if (!workerStatus.includes("콘텐츠 렌더 워커") ||
          !workerStatus.includes("비활성") ||
          !workerStatus.includes("관측 불가") ||
          workerStatus.includes("정상")) {
        throw new Error("Operations must distinguish disabled workers from unobserved process health: " + workerStatus);
      }
    }
    if (view === "settings") {
      const picker = await page.locator("#layout-options").evaluate(node => ({
        choices: [...node.querySelectorAll(".layout-choice")].map(button => {
          const style = getComputedStyle(button);
          return {
            width: button.getBoundingClientRect().width,
            borderWidth: style.borderTopWidth,
            background: style.backgroundColor,
            wireframeVisible: !!button.querySelector(".wireframe") && getComputedStyle(button.querySelector(".wireframe")).display !== "none"
          };
        }),
        columns: getComputedStyle(node).gridTemplateColumns.split(" ").length
      }));
      if (picker.choices.length !== 4 || picker.columns !== 2 ||
          picker.choices.some(choice => choice.width < 250 || choice.borderWidth === "0px" || !choice.wireframeVisible)) {
        throw new Error("Desktop layout picker cards are not visually distinct and readable: " + JSON.stringify(picker));
      }
    }
  }
  // All four presets retain the same NEXUS theme and content grid; only the navigation dock moves.
  const desktopThemeSnapshots = new Map();
  for (const layout of ["intelligence", "creator", "global", "operations"]) {
    await page.locator("#header-layout").selectOption(layout);
    await page.waitForFunction(value => document.documentElement.dataset.layout === value, layout);
    await page.locator('.nav [data-view="dashboard"]').click({ force: true });
    const visualProfile = await page.evaluate(() => ({
      background: getComputedStyle(document.body).backgroundColor,
      panel: getComputedStyle(document.querySelector(".card")).backgroundColor,
      shellColumns: getComputedStyle(document.querySelector(".app")).gridTemplateColumns,
      contentColumns: (() => { const values=getComputedStyle(document.querySelector("#dashboard-main")).gridTemplateColumns.split(" ").map(parseFloat); const total=values.reduce((sum,value)=>sum+value,0)||1; return values.map(value=>Math.round(value/total*1000)); })(),
      metricsColumns: (() => { const values=getComputedStyle(document.querySelector("#metrics")).gridTemplateColumns.split(" ").map(parseFloat); const total=values.reduce((sum,value)=>sum+value,0)||1; return values.map(value=>Math.round(value/total*1000)); })(),
      headingFont: getComputedStyle(document.querySelector(".card h3")).fontFamily,
      headingSize: getComputedStyle(document.querySelector(".card h3")).fontSize,
      bodyFont: getComputedStyle(document.body).fontFamily,
      sidebarRect: (() => { const r=document.querySelector(".sidebar").getBoundingClientRect(); return [Math.round(r.x),Math.round(r.y),Math.round(r.width),Math.round(r.height)]; })()
    }));
    if (!visualProfile.background || !visualProfile.shellColumns || visualProfile.shellColumns === "none") {
      throw new Error("Navigation position did not apply: " + layout);
    }
    desktopThemeSnapshots.set(layout, visualProfile);
    await page.screenshot({ path: "artifacts/nexus-menu-" + layout + "-desktop.png", fullPage: true });
  }
  const snapshots = [...desktopThemeSnapshots.values()];
  if (new Set(snapshots.map(value => value.background)).size !== 1 ||
      new Set(snapshots.map(value => value.panel)).size !== 1 ||
      new Set(snapshots.map(value => JSON.stringify(value.contentColumns))).size !== 1 ||
      new Set(snapshots.map(value => JSON.stringify(value.metricsColumns))).size !== 1 ||
      new Set(snapshots.map(value => value.headingFont)).size !== 1 ||
      new Set(snapshots.map(value => value.headingSize)).size !== 1 ||
      new Set(snapshots.map(value => value.bodyFont)).size !== 1 ||
      new Set(snapshots.map(value => JSON.stringify(value.sidebarRect))).size !== 4 ||
      new Set(snapshots.map(value => value.shellColumns)).size !== 4) {
    throw new Error("NEXUS layouts must keep the same theme/content grid and only change navigation position: " +
      JSON.stringify(Object.fromEntries(desktopThemeSnapshots)));
  }

  await page.locator('.nav [data-view="settings"]').click();
  const visualThemeState = await page.evaluate(() => ({
    theme: document.documentElement.dataset.theme,
    visualThemeCount: document.querySelectorAll(".visual-theme-setting").length,
    themeCount: document.querySelectorAll(".visual-theme-choice").length,
    headerThemeCount: document.querySelectorAll("#header-theme").length,
    headerThemeOptions: [...document.querySelectorAll("#header-theme option")].map(option => option.value),
    accentControlsVisible: ["#accent-preset", "#accent-color"].every(selector => {
      const control = document.querySelector(selector);
      return control && getComputedStyle(control.closest(".setting")).display !== "none";
    }),
    legacyAppearanceControlsAbsent: ["#card-style", "#density", "#font-family", "#chart-style"].every(selector => !document.querySelector(selector))
  }));
  if (visualThemeState.theme !== "spotify" || visualThemeState.visualThemeCount !== 0 ||
      visualThemeState.themeCount !== 0 || visualThemeState.headerThemeCount !== 1 ||
      JSON.stringify(visualThemeState.headerThemeOptions) !== JSON.stringify(["spotify", "pinterest", "runwayml", "apple"]) ||
      !visualThemeState.accentControlsVisible || !visualThemeState.legacyAppearanceControlsAbsent) {
    throw new Error("NEXUS must expose the four approved visual themes independently from navigation layout: " + JSON.stringify(visualThemeState));
  }

  await page.evaluate(() => {
    window.scrollTo(0, 500);
    const main = document.querySelector(".main");
    if (main) main.scrollTop = 500;
  });
  await page.locator('.nav [data-view="discovery"]').click();
  const scrollState = await page.evaluate(() => ({
    windowY: window.scrollY,
    mainY: document.querySelector(".main")?.scrollTop || 0
  }));
  if (scrollState.windowY > 2 || scrollState.mainY > 2) {
    throw new Error("Left navigation did not return the workspace content to the top");
  }

  // Check all four navigation positions at a narrow mobile viewport.
  await page.setViewportSize({ width: 390, height: 844 });
  for (const layout of ["intelligence", "creator", "global", "operations"]) {
    await page.locator("#header-layout").selectOption(layout);
    await page.waitForFunction(value => document.documentElement.dataset.layout === value, layout);
    const mobileNavigation = await page.locator(".nav").evaluate(node => {
      const buttons = [...node.querySelectorAll("[data-view]")];
      return {
        count: buttons.length,
        columns: getComputedStyle(node).gridTemplateColumns.split(" ").length,
        allVisible: buttons.every(button => {
          const rect = button.getBoundingClientRect();
          return rect.width > 0 && rect.left >= 0 && rect.right <= window.innerWidth;
        })
      };
    });
    if (mobileNavigation.count !== 9 || mobileNavigation.columns !== 4 || !mobileNavigation.allVisible) {
      throw new Error("All nine workspace navigation items must remain visible on mobile for layout " + layout + ": " + JSON.stringify(mobileNavigation));
    }
  }
  const mobileWidth = await page.evaluate(() => ({
    viewport: window.innerWidth,
    document: document.documentElement.scrollWidth,
    brandHeight: document.querySelector(".brand")?.getBoundingClientRect().height,
    layoutPickerColumns: getComputedStyle(document.querySelector("#layout-options")).gridTemplateColumns.split(" ").length
  }));
  if (mobileWidth.document > mobileWidth.viewport + 2) {
    throw new Error("NEXUS mobile workspace has horizontal page overflow: " + JSON.stringify(mobileWidth));
  }
  if (mobileWidth.brandHeight > 26 || mobileWidth.layoutPickerColumns !== 1) {
    throw new Error("NEXUS mobile navigation or layout picker is not compact and readable: " + JSON.stringify(mobileWidth));
  }
  await page.locator('.nav [data-view="settings"]').click();
  const mobileFixedTheme = await page.evaluate(() => ({
    theme: document.documentElement.dataset.theme,
    visualThemeCount: document.querySelectorAll(".visual-theme-setting").length,
    themeCount: document.querySelectorAll(".visual-theme-choice").length,
    headerThemeCount: document.querySelectorAll("#header-theme").length,
    headerThemeOptions: [...document.querySelectorAll("#header-theme option")].map(option => option.value),
    accentControlsVisible: ["#accent-preset", "#accent-color"].every(selector => {
      const control = document.querySelector(selector);
      return control && getComputedStyle(control.closest(".setting")).display !== "none";
    }),
    legacyAppearanceControlsAbsent: ["#card-style", "#density", "#font-family", "#chart-style"].every(selector => !document.querySelector(selector)),
    width: document.documentElement.scrollWidth,
    viewport: window.innerWidth
  }));
  if (mobileFixedTheme.theme !== "spotify" || mobileFixedTheme.visualThemeCount !== 0 ||
      mobileFixedTheme.themeCount !== 0 || mobileFixedTheme.headerThemeCount !== 1 ||
      JSON.stringify(mobileFixedTheme.headerThemeOptions) !== JSON.stringify(["spotify", "pinterest", "runwayml", "apple"]) ||
      !mobileFixedTheme.accentControlsVisible || !mobileFixedTheme.legacyAppearanceControlsAbsent ||
      mobileFixedTheme.width > mobileFixedTheme.viewport + 2) {
    throw new Error("NEXUS mobile release must preserve the four selectable visual themes and accent controls without overflow: " + JSON.stringify(mobileFixedTheme));
  }
  await page.locator('.nav [data-view="operations"]').click();
  const mobileOperations = await page.evaluate(() => ({
    viewport: window.innerWidth,
    document: document.documentElement.scrollWidth,
    columns: getComputedStyle(document.querySelector("#view-operations .two")).gridTemplateColumns.split(" ").length,
    workerStatusWidth: document.querySelector("#worker-status")?.getBoundingClientRect().width || 0,
    verticalGap: document.querySelector(".main").getBoundingClientRect().top - document.querySelector(".sidebar").getBoundingClientRect().bottom
  }));
  if (mobileOperations.document > mobileOperations.viewport + 2 ||
      mobileOperations.columns !== 1 || mobileOperations.workerStatusWidth <= 0 ||
      mobileOperations.verticalGap > 40) {
    throw new Error("Operations worker status does not fit the mobile workspace: " + JSON.stringify(mobileOperations));
  }
  await page.screenshot({ path: "artifacts/nexus-operations-mobile.png", fullPage: true });
  await page.locator("#header-layout").selectOption("intelligence");
  await page.waitForFunction(() => document.documentElement.dataset.layout === "intelligence");
  for (const view of ["dashboard", "discovery", "studio", "review", "publishing", "analytics", "settings"]) {
    await page.locator('.nav [data-view="' + view + '"]').click();
    const mobileView = await page.evaluate(() => ({
      viewport: window.innerWidth,
      document: document.documentElement.scrollWidth,
      content: document.querySelector(".main")?.scrollWidth || 0,
      verticalGap: document.querySelector(".main").getBoundingClientRect().top - document.querySelector(".sidebar").getBoundingClientRect().bottom
    }));
    if (mobileView.document > mobileView.viewport + 2 || mobileView.content > mobileView.viewport + 2 || mobileView.verticalGap > 40) {
      throw new Error("NEXUS " + view + " view has horizontal overflow on mobile: " + JSON.stringify(mobileView));
    }
    await page.screenshot({ path: "artifacts/nexus-" + view + "-mobile.png", fullPage: true });
  }
  // Verify cover-screen, Fold inner-screen, and tablet widths without horizontal overflow.
  const responsiveWidths = [360, 673, 820, 1024];
  const responsiveWidthResults = [];
  for (const width of responsiveWidths) {
    await page.setViewportSize({ width, height: 900 });
    await page.locator('.nav [data-view="dashboard"]').click();
    const metrics = await page.evaluate(() => {
      const main = document.querySelector(".main");
      const map = document.querySelector("#global-intelligence-root .ngi-map-frame");
      const locale = document.querySelector("#header-locale");
      return {
        viewport: window.innerWidth,
        document: document.documentElement.scrollWidth,
        body: document.body.scrollWidth,
        main: main?.getBoundingClientRect().width || 0,
        map: map?.getBoundingClientRect().width || 0,
        localeRight: locale?.getBoundingClientRect().right || 0
      };
    });
    responsiveWidthResults.push({ width, ...metrics });
    if (metrics.document > metrics.viewport + 2 || metrics.body > metrics.viewport + 2 ||
        metrics.map > metrics.main + 2 || metrics.localeRight > metrics.viewport + 2) {
      throw new Error("NEXUS foldable/tablet layout overflow at " + width + "px: " + JSON.stringify(responsiveWidthResults));
    }
  }
  await page.setViewportSize({ width: 1365, height: 900 });
  await page.locator("#header-layout").selectOption("intelligence");
  await page.locator('.nav [data-view="analytics"]').click();
  await page.locator("#refresh-analytics").click();
  await page.waitForFunction(() => document.querySelector("#notice")?.textContent.includes("실제 데이터를 새로 조회했습니다"));
  if (analyticsRefreshCalls !== 1) {
    throw new Error("The Analytics refresh control did not call the authenticated refresh endpoint");
  }
  failAnalytics = true;
  await page.locator("#refresh-analytics").click();
  await page.waitForFunction(() => document.querySelector("#notice")?.textContent.includes("analytics unavailable"));
  if (!(await page.locator("#analytics-status").innerText()).includes("Mocked Analytics is not connected.")) {
    throw new Error("A failed Analytics refresh overwrote the last successful snapshot");
  }
  if (await page.locator("#refresh-analytics").isDisabled()) {
    throw new Error("The Analytics refresh control remained disabled after a failed request");
  }

  // A provider may resume the app in a separate same-origin tab. The
  // initiating user session must be shared and the connected channel loaded.
  const returnPage = await context.newPage();
  returnPage.on("pageerror", error => pageErrors.push(error.stack || error.message));
  await returnPage.addInitScript(() => { window.name = "nexus-oauth-return"; });
  await returnPage.goto("http://127.0.0.1:4173/signup?youtube=connected", { waitUntil: "domcontentloaded" });
  await returnPage.waitForSelector("#view-studio.active", { timeout: 10000 });
  await returnPage.waitForFunction(() => document.querySelector("#heading")?.textContent === "AI 콘텐츠 제작");
  const returnedChannelOptions = await returnPage.locator("#channel option").allTextContents();
  if (!returnedChannelOptions.some(value => value.includes("NEXUS Test Channel"))) {
    throw new Error("The cross-tab OAuth return did not load the connected YouTube channel");
  }
  if (await returnPage.evaluate(() => window.__NEXUS_MOCK_SHARED_STORAGE__) !== true) {
    throw new Error("Hosted auth did not use cross-tab shared localStorage");
  }

  // A genuinely missing session must still preserve OAuth status and offer sign-in recovery.
  const missingPage = await context.newPage();
  missingPage.on("pageerror", error => pageErrors.push(error.stack || error.message));
  await missingPage.addInitScript(() => { window.name = "nexus-oauth-missing-session"; window.__NEXUS_MOCK_NO_SESSION__ = true; });
  await missingPage.goto("http://127.0.0.1:4173/?youtube=connected&view=studio", { waitUntil: "domcontentloaded" });
  await missingPage.waitForFunction(() => window.location.pathname === "/signup" && window.location.search.includes("youtube=connected") && window.location.search.includes("view=studio"));
  await missingPage.waitForFunction(() => document.getElementById("message")?.textContent.includes("NEXUS 로그인 세션이 복원되지 않았습니다."));
  if (!missingPage.url().includes("youtube=connected") || !missingPage.url().includes("view=studio")) {
    throw new Error("The OAuth result was discarded when the workspace session was genuinely missing");
  }
  if (pageErrors.length) throw new Error("Hosted OAuth return browser errors: " + pageErrors.join(" | "));

  process.stdout.write(JSON.stringify({
    result: "passed",
    flow: "signup OAuth return -> authenticated root workspace -> YouTube channel inventory -> AI Content Studio",
    workspaceSessionRestored: true,
    activeYouTubeChannelLoaded: true,
    shortsStudioSelected: true,
    allEightWorkspaceViews: "passed",
    optionalTopicQueueFailureIsolation: "passed",
    partialSocialAccountInventory: "passed",
    workspacePreferencesPersistence: "passed",
    studioJobCreation: "passed",
    discoveryTopicPersistence: "passed",
    humanReviewApproveReject: "passed",
    workerStatusHonestUnknown: "passed",
    desktopViewScreenshots: 8,
    mobileDashboardScreenshot: "captured",
    mobileOperationsWorkerStatus: "passed",
    mobileAllViewsNoOverflow: "passed",
    navigationScrollToTop: "passed",
    fourMenuPositionsAndMobileWidth: "passed",
    explicitAnalyticsRefresh: "passed",
    analyticsRefreshFailureRecovery: "passed",
    crossTabSessionRestored: true,
    missingSessionFallbackPreserved: true,
    providerConsent: "mocked; real Google consent remains an external E2E gate"
  }, null, 2));
} finally {
  await browser.close();
}
