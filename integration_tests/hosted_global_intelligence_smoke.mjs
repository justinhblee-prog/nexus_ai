import { chromium } from "playwright";

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1365, height: 900 } });
const workspaceId = "wsp_22222222-2222-4222-8222-222222222222";
const approvalRequests = [];
const jobRequests = [];
let intelligenceFetches = 0;
let savedLocale = "ko";
const preferenceWrites = [];
const intelligence = {
  as_of: "2026-12-03T00:00:00Z",
  scope: "mixed_shared_and_on_demand_public_feeds",
  total: 3,
  global_summary: { configured_market_count: 46, observed_market_count: 3 },
  regions: [{ country_code: "KR", trend_count: 1 }, { country_code: "US", trend_count: 1 }, { country_code: "JP", trend_count: 1 }],
  country_coverage: [
    { region: "KR", name: "대한민국", signal_count: 1, source_count: 1, successful_source_count: 1, configured_source_count: 1, coverage_status: "observed" },
    { region: "US", name: "미국", signal_count: 1, source_count: 1, successful_source_count: 1, configured_source_count: 1, coverage_status: "observed" },
    { region: "JP", name: "일본", signal_count: 1, source_count: 1, successful_source_count: 1, configured_source_count: 1, coverage_status: "observed" }
  ],
  category_summary: [{ category: "technology", signal_count: 2, market_count: 1, source_count: 1 }],
  global_timeseries: [],
  fallback_scan: { status: "partial", source_count: 2 },
  cross_market_topics: [{
    topic: "NEXUS Global Radar Signal",
    market_count: 2,
    source_count: 3,
    regions: ["KR", "US"]
  }],
  trends: [
    {
      topic: "NEXUS Global Radar Signal",
      country_code: "KR",
      category: "technology",
      source: "Google Trends KR",
      source_url: "https://trends.google.com/trending?geo=KR",
      source_score: 81,
      source_score_label: "Google Trends index",
      source_rank: 1,
      velocity_pct: null,
      observed_at: "2026-12-03T00:00:00Z"
    },
    {
      topic: "Unsafe source must not become a link",
      country_code: "US",
      category: "finance",
      source: "Untrusted provider",
      source_url: "javascript:alert(1)",
      source_score: null,
      source_score_label: "Provider score",
      source_rank: null,
      velocity_pct: null
    },
    {
      topic: "Credentialed source must not become a link",
      country_code: "JP",
      category: "technology",
      source: "Credentialed provider",
      source_url: "https://user:pass@example.com/story",
      source_score: null,
      source_score_label: "Provider score",
      source_rank: null,
      velocity_pct: null
    }
  ]
};

try {
  await page.route("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2", route =>
    route.fulfill({
      status: 200,
      contentType: "application/javascript",
      body: `window.supabase = { createClient: () => ({ auth: {
        getSession: async () => ({ data: { session: { access_token: "mock-token", user: { id: "11111111-1111-4111-8111-111111111111", email: "owner@nexus.test" } } }, error: null }),
        signOut: async () => ({ error: null })
      } }) };`
    })
  );
  await page.route("**/api/**", async route => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const json = value => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(value) });
    if (path === "/api/hosted/auth-config") return json({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" });
    if (path === "/api/hosted/session") return json({ authenticated: true, user: { user_id: "11111111-1111-4111-8111-111111111111" } });
    if (path === "/api/hosted/workspaces") return json({ items: [{ workspace_id: workspaceId, workspace_name: "NEXUS QA", member_role: "owner" }] });
    if (path.endsWith("/preferences") && request.method() === "PUT") {
      const payload = request.postDataJSON();
      savedLocale = payload.locale;
      preferenceWrites.push(payload);
      return json({ saved: true, settings: payload, storage: "server" });
    }
    if (path.endsWith("/preferences")) return json({ configured: true, settings: {
      locale: savedLocale, layout: "intelligence", theme: "navy", accent: "#0066cc",
      card: "rounded", density: "comfortable", font: "pretendard", chart: "expanded"
    }, storage: "server" });
    if (path.endsWith("/overview")) return json({ job_count: 0, queued_count: 0, review_pending_count: 0, published_count: 0, active_channel_count: 1, worker_activation: { render: false, upload: false, trends: false, account_deletion: false }, worker_health: "not_observed" });
    if (path.endsWith("/channels")) return json({ items: [{ channel_id: "33333333-3333-4333-8333-333333333333", platform: "youtube", display_name: "NEXUS QA Channel", is_active: true }] });
    if (path.endsWith("/jobs") && request.method() === "POST") {
      jobRequests.push(request.postDataJSON());
      return json({ job: { job_id: "unexpected-job" }, idempotent_replay: false });
    }
    if (path.endsWith("/jobs")) return json({ items: [] });
    if (path.endsWith("/topic-queue")) return json({ items: [] });
    if (path.endsWith("/trends")) return json({ ...intelligence, items: intelligence.trends.map(item => ({ ...item, region: item.country_code, source_name: item.source, growth_pct: item.velocity_pct })), scan: { status: "success", source_summary: [{ source_name: "Google Trends KR", status: "success", item_count: 1 }] } });
    if (path.endsWith("/intelligence/overview") || path.endsWith("/intelligence")) { intelligenceFetches += 1; return json(intelligence); }
    if (path.endsWith("/trend-approvals") && request.method() === "POST") {
      approvalRequests.push(request.postDataJSON());
      return json({ approval: {
        approval_id: "55555555-5555-4555-8555-555555555555",
        status: "approved",
        region: "KR",
        category: "technology",
        source_name: "Google Trends KR",
        source_url: "https://trends.google.com/trending?geo=KR"
      }});
    }
    if (path.endsWith("/trend-approvals")) return json({ items: [] });
    if (path.endsWith("/analytics")) return json({ status: "not_connected", channels: [] });
    if (path.endsWith("/schedules")) return json({ items: [] });
    return json({});
  });

  await page.goto("http://127.0.0.1:4173/workspace.html", { waitUntil: "domcontentloaded" });
  const radar = page.locator("#global-intelligence-root");
  await radar.locator(".ngi-shell").waitFor({ state: "visible", timeout: 15000 });
  if (!(await radar.innerText()).includes("NEXUS Global Radar Signal")) throw new Error("Global Intelligence API signal did not render");
  if (!(await radar.innerText()).includes("81") || !(await radar.innerText()).includes("Google Trends index")) {
    throw new Error("Source-local score and score label were not displayed");
  }
  // Unsafe and credentialed source URLs must remain non-clickable in country details.
  await radar.locator('.ngi-country-shape[data-map-country="US"]').focus();
  await radar.locator('.ngi-country-shape[data-map-country="US"]').press("Enter");
  await page.waitForFunction(() => document.querySelector(".ngi-region-panel")?.textContent.includes("Unsafe source must not become a link"));
  await radar.locator(".ngi-region-topic").first().click();
  if (await radar.locator(".ngi-topic-detail a").count()) throw new Error("Unsafe source URL was rendered as a clickable link");
  await radar.locator('.ngi-country-shape[data-map-country="JP"]').focus();
  await radar.locator('.ngi-country-shape[data-map-country="JP"]').press("Enter");
  await page.waitForFunction(() => document.querySelector(".ngi-region-panel")?.textContent.includes("Credentialed source must not become a link"));
  await radar.locator(".ngi-region-topic").first().click();
  if (await radar.locator(".ngi-topic-detail a").count()) throw new Error("Credentialed source URL was rendered as a clickable link");

  // Selecting a country opens its detail panel; selecting a topic creates an approval, never a job.
  await radar.locator('.ngi-country-shape[data-map-country="KR"]').focus();
  await radar.locator('.ngi-country-shape[data-map-country="KR"]').press("Enter");
  await page.waitForFunction(() => document.querySelector(".ngi-region-panel")?.textContent.includes("NEXUS Global Radar Signal"));
  await radar.locator(".ngi-region-topic").first().click();
  const selectedDetail = await radar.locator(".ngi-topic-detail").innerText();
  if (!selectedDetail.includes("Google Trends KR") || !selectedDetail.includes("81") ||
      !selectedDetail.includes("비교 가능한 이력 없음") && !selectedDetail.includes("Comparable history unavailable")) {
    throw new Error("Country topic detail lost source provenance or fabricated a growth value");
  }
  await radar.locator(".ngi-topic-create").click();
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"));
  if (approvalRequests.length !== 1) throw new Error("Selecting a trend did not create exactly one first-stage approval request");
  if (approvalRequests[0].topic !== "NEXUS Global Radar Signal" || approvalRequests[0].region !== "KR" ||
      approvalRequests[0].source_name !== "Google Trends KR") throw new Error("Approval request lost trend provenance");
  if (jobRequests.length) throw new Error("Trend selection bypassed approval and created a production job");
  if (await page.locator("#topic").inputValue() !== "NEXUS Global Radar Signal") throw new Error("Approved trend topic was not handed to Studio");
  const context = await page.locator("#studio-source-context").innerText();
  if (!context.includes("KR") || !context.includes("Google Trends KR") || !context.includes("81")) {
    throw new Error("Approved trend provenance was not preserved in the Studio brief");
  }

  await page.locator('.nav button[data-view="dashboard"]').click();
  await radar.locator('[data-cross-topic="NEXUS Global Radar Signal"]').click();
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"));
  if (approvalRequests.length !== 2 || approvalRequests[1].topic !== "NEXUS Global Radar Signal") {
    throw new Error("Cross-market topic did not use the first-stage approval handoff");
  }
  if (jobRequests.length) throw new Error("Cross-market trend selection bypassed approval and created a production job");

  await page.locator('.nav button[data-view="dashboard"]').click();
  await page.waitForFunction(() => document.querySelector("#view-dashboard")?.classList.contains("active"));
  await page.locator("#sample-toggle").waitFor({ state: "visible", timeout: 10000 });

  // DEMO preview must render from the local fixture, without API reads or approval actions.
  const liveIntelligenceFetches = intelligenceFetches;
  const approvalsBeforeDemo = approvalRequests.length;
  const jobsBeforeDemo = jobRequests.length;
  await page.locator("#sample-toggle").click();
  await radar.getByText("AI 에이전트 업무 자동화").waitFor({ state: "visible", timeout: 10000 });
  if (!(await radar.innerText()).includes("DEMO")) throw new Error("Demo provenance label was not displayed");
  if (intelligenceFetches !== liveIntelligenceFetches) throw new Error("Demo preview unexpectedly fetched live intelligence");
  const visibleApprovalActions = await radar.locator(".ngi-row-action:not([disabled]), .ngi-topic-create").evaluateAll(nodes =>
    nodes.filter(node => getComputedStyle(node).display !== "none" && node.getClientRects().length > 0).length
  );
  if (visibleApprovalActions) throw new Error("Demo preview exposed visible approval actions");
  if (approvalRequests.length !== approvalsBeforeDemo || jobRequests.length !== jobsBeforeDemo) {
    throw new Error("Demo preview mutated approval or production job state");
  }
  await page.locator('.nav [data-view="settings"]').click();
  if (await page.locator("#header-theme").count() ||
      await page.locator("[data-visual-theme]").count() !== 4 ||
      await page.locator("#accent-preset").count() !== 1 ||
      await page.locator("#accent-color").count() !== 1) {
    throw new Error("The workspace must expose four visual themes and customizable accent controls");
  }
  await page.waitForFunction(() => document.documentElement.dataset.theme === "apple_blue");
  const themeAccents = { spotify_green: "#1ed760", pinterest_red: "#e60023", runway_silver: "#c9ccd1", apple_blue: "#0066cc" };
  for (const [theme, accent] of Object.entries(themeAccents)) {
    await page.locator('[data-visual-theme="' + theme + '"]').click();
    await page.waitForFunction(({ expectedTheme, expectedAccent }) =>
      document.documentElement.dataset.theme === expectedTheme &&
      getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() === expectedAccent,
      { expectedTheme: theme, expectedAccent: accent }
    );
  }
  await page.locator("#accent-preset").selectOption("violet");
  await page.waitForFunction(() => getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() === "#9b87f5");
  await page.locator("#accent-preset").selectOption("blue");
  await page.waitForFunction(() => document.documentElement.dataset.theme === "apple_blue");
  const accentSave = page.waitForResponse(response => response.url().includes("/preferences") && response.request().method() === "PUT");
  await page.locator("#save-settings").click();
  const accentSaveResponse = await accentSave;
  if (!accentSaveResponse.ok() || preferenceWrites.at(-1)?.theme !== "navy" || preferenceWrites.at(-1)?.accent !== "#4d8dff") {
    throw new Error("Four-theme appearance settings were not persisted under the selected theme");
  }
  await page.locator('.nav [data-view="dashboard"]').click();

  // Keep the selected market while switching the workspace language.
  await radar.locator('.ngi-country-shape[data-map-country="KR"]').focus();
  await radar.locator('.ngi-country-shape[data-map-country="KR"]').press("Enter");
  await page.waitForFunction(() => document.querySelector('.ngi-country-shape[data-map-country="KR"]')?.getAttribute("aria-pressed") === "true");
  await page.waitForSelector(".ngi-region-panel .ngi-region-topic");
  const selectedCountryPanel = await page.locator(".ngi-region-panel").innerText();
  if (!selectedCountryPanel.includes("South Korea") && !selectedCountryPanel.includes("대한민국")) {
    throw new Error("Selecting a country on the world map did not reveal its country intelligence panel");
  }
  // Verify Korean/English/Japanese switching and server persistence across a full reload.
  const englishSave = page.waitForResponse(response => response.url().includes("/preferences") && response.request().method() === "PUT");
  await page.locator("#header-locale").selectOption("en");
  await page.waitForFunction(() => document.querySelector("#settings-shortcut")?.textContent === "Settings");
  await englishSave;
  await page.waitForFunction(() => document.querySelector('.ngi-country-shape[data-map-country="KR"] title')?.textContent.includes("South Korea"));
  if (await page.locator('.ngi-country-shape[data-map-country="KR"]').getAttribute("aria-pressed") !== "true") {
    throw new Error("Changing to English reset the selected country on the world map");
  }
  if (!(await page.locator(".ngi-global-footnote").first().innerText()).includes("Map color shows collection state")) {
    throw new Error("World map status legend was not localized to English");
  }
  if (await page.locator("#header-layout").getAttribute("aria-label") !== "Quick layout") {
    throw new Error("English UI did not translate accessible layout labels");
  }
  if (!(await page.locator('label[for="studio-voice-rate"]').textContent()).includes("Voice speed")) {
    throw new Error("English UI did not translate labels with surrounding whitespace");
  }
  const englishRegionOption = await page.locator("#trend-region-filter option").first().textContent();
  const englishVoiceOption = await page.locator("#studio-voice option").first().textContent();
  if (!englishRegionOption.includes("All countries") || !englishVoiceOption.toLowerCase().includes("female")) {
    const localeState = await page.evaluate(() => ({ lang: document.documentElement.lang, locale: window.NEXUS_I18N?.getLocale() }));
    throw new Error("English UI did not translate native select options: " + JSON.stringify({ englishRegionOption, englishVoiceOption, localeState }));
  }
  if (savedLocale !== "en" || !preferenceWrites.some(item => item.locale === "en")) {
    throw new Error("English UI locale was not persisted to workspace preferences");
  }
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.locator("#header-locale").waitFor({ state: "visible" });
  await page.waitForFunction(() => document.querySelector("#header-locale")?.value === "en" &&
    document.querySelector("#settings-shortcut")?.textContent === "Settings");
  const japaneseSave = page.waitForResponse(response => response.url().includes("/preferences") && response.request().method() === "PUT");
  await page.locator("#header-locale").selectOption("ja");
  await page.waitForFunction(() => document.querySelector("#settings-shortcut")?.textContent === "設定");
  await japaneseSave;
  await page.waitForFunction(() => document.querySelector('.ngi-country-shape[data-map-country="US"] title')?.textContent.includes("アメリカ合衆国"));
  if (!(await page.locator(".ngi-global-footnote").first().innerText()).includes("地図の色は収集状態")) {
    throw new Error("World map status legend was not localized to Japanese");
  }
  if (await page.locator("#header-layout").getAttribute("aria-label") !== "レイアウト切替") {
    throw new Error("Japanese UI did not translate accessible layout labels");
  }
  if (!(await page.locator('label[for="studio-voice-rate"]').textContent()).includes("音声速度")) {
    throw new Error("Japanese UI did not translate labels with surrounding whitespace");
  }
  const japaneseRegionOption = await page.locator("#trend-region-filter option").first().textContent();
  const japaneseVoiceOption = await page.locator("#studio-voice option").first().textContent();
  if (!japaneseRegionOption.includes("すべての国") || !japaneseVoiceOption.includes("女性")) {
    const localeState = await page.evaluate(() => ({ lang: document.documentElement.lang, locale: window.NEXUS_I18N?.getLocale() }));
    throw new Error("Japanese UI did not translate native select options: " + JSON.stringify({ japaneseRegionOption, japaneseVoiceOption, localeState }));
  }
  if (savedLocale !== "ja" || !preferenceWrites.some(item => item.locale === "ja")) {
    throw new Error("Japanese UI locale was not persisted to workspace preferences");
  }
  const koreanSave = page.waitForResponse(response => response.url().includes("/preferences") && response.request().method() === "PUT");
  await page.locator("#header-locale").selectOption("ko");
  await page.waitForFunction(() => document.querySelector("#settings-shortcut")?.textContent === "화면 설정");
  await koreanSave;

  await page.setViewportSize({ width: 390, height: 844 });
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
  if (overflow) throw new Error("Global Intelligence workspace overflows the mobile viewport");

  console.log(JSON.stringify({
    result: "passed",
    sourceBackedSignal: "passed",
    unknownMetricHandling: "passed",
    unsafeSourceUrlRejected: "passed",
    firstStageApproval: "passed",
    approvedTrendStudioHandoff: "passed",
    productionNotStarted: "passed",
    demoPreviewReadOnly: "passed",
    fourApprovedThemesSelectable: "passed",
    mobileViewport: "passed"
  }, null, 2));
} finally {
  await browser.close();
}
