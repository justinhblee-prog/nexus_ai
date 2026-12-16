import { chromium } from "playwright";

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1365, height: 900 } });
const workspaceId = "wsp_22222222-2222-4222-8222-222222222222";
const requests = [];
let trendApprovalItems = [];
let trendApprovalRequestBody = null;
let voicePreviewBody = null;
let createJobBody = null;
let preferencesSaveBody = null;
let studioAssetUploaded = false;
let studioAssetUploadSeen = false;
const trends = [
  { region: "KR", topic: "Korea AI Creator Trend", source_name: "Google Trends KR", source_url: "https://trends.google.com/trending?geo=KR", rank_no: 1, source_rank: 1, source_score: 82, source_score_label: "Approximate traffic", observed_at: "2026-12-02T00:00:00Z", history: [] },
  { region: "US", topic: "US Robotics Trend", source_name: "Google Trends US", source_url: "https://trends.google.com/trending?geo=US", rank_no: 1, source_rank: 1, source_score: 79, history: [] },
  { region: "JP", topic: "Japan Anime Trend", source_name: "Google Trends JP", source_url: "https://trends.google.com/trending?geo=JP", rank_no: 1, source_rank: 1, source_score: 74, history: [] },
  { region: "GB", topic: "UK Climate Trend", source_name: "Google Trends GB", source_url: "https://trends.google.com/trending?geo=GB", rank_no: 1, source_rank: 1, source_score: 70, history: [] }
];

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
    requests.push({ method: request.method(), path });
    const json = value => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(value) });
    if (path === "/api/hosted/auth-config") return json({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" });
    if (path === "/api/hosted/session") return json({ authenticated: true, user: { user_id: "11111111-1111-4111-8111-111111111111" } });
    if (path === "/api/hosted/workspaces") return json({ items: [{ workspace_id: workspaceId, workspace_name: "NEXUS QA", member_role: "owner" }] });
    if (path.endsWith("/overview")) return json({ job_count: 0, queued_count: 0, review_pending_count: 0, published_count: 0, active_channel_count: 1, worker_activation: { render: false, upload: false, trends: false, account_deletion: false }, worker_health: "not_observed" });
    if (path.endsWith("/channels")) return json({ items: [{ channel_id: "33333333-3333-4333-8333-333333333333", platform: "youtube", display_name: "NEXUS QA Channel", is_active: true }] });
    if (path.endsWith("/studio-project") && request.method() === "GET") return json({ project: null });
    if (path.endsWith("/studio-project") && request.method() === "PUT") {
      const body = request.postDataJSON();
      return json({ project: { ...body.project, revision: Number(body.expected_revision || 0) + 1 } });
    }
    if (path.endsWith("/studio-assets") && request.method() === "GET") return json({ assets: studioAssetUploaded ? [{
      asset_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", asset_kind: "source_video",
      media_type: "video/mp4", size_bytes: 44, created_at: "2026-12-15T00:00:00Z"
    }] : [] });
    if (path.endsWith("/studio-assets") && request.method() === "POST") {
      studioAssetUploadSeen = true;
      studioAssetUploaded = true;
      return json({ asset: { asset_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", asset_kind: "source_video", media_type: "video/mp4", size_bytes: 44 } });
    }
    if (path.endsWith("/studio-assets/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/signed-url") && request.method() === "GET") {
      return json({ url: "https://signed.example.test/private/sample.mp4", media_type: "video/mp4" });
    }
    if (path.endsWith("/studio-assets/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa") && request.method() === "DELETE") {
      return route.fulfill({ status: 409, contentType: "application/json", body: JSON.stringify({ detail: "Asset is still referenced by the Studio timeline" }) });
    }
    if (path.endsWith("/jobs") && request.method() === "POST") {
      createJobBody = request.postDataJSON();
      return json({ job: { job_id: "job-trend-context-1", stage: "queued" }, idempotent_replay: false });
    }
    if (path.endsWith("/jobs")) return json({ items: [] });
    if (path.endsWith("/topic-queue")) return json({ items: [] });
    if (path.endsWith("/trend-approvals") && request.method() === "POST") {
      trendApprovalRequestBody = request.postDataJSON();
      const approval = {
        approval_id: "55555555-5555-4555-8555-555555555555",
        status: "approved",
        topic: trendApprovalRequestBody.topic,
        region: trendApprovalRequestBody.region,
        category: trendApprovalRequestBody.category,
        source_name: trendApprovalRequestBody.source_name,
        source_url: trendApprovalRequestBody.source_url
      };
      trendApprovalItems = [approval];
      return json({ approval });
    }
    if (path.endsWith("/trend-approvals")) return json({ items: trendApprovalItems });
    if (path.endsWith("/intelligence")) return json({
      as_of: "2026-12-02T00:00:00Z",
      trends: [
        { country_code: "KR", topic: "Korea AI Creator Trend", category: "technology", source: "Google Trends KR", source_url: "https://trends.google.com/trending?geo=KR", source_rank: 1, source_score: 82, source_score_label: "Approximate traffic", source_status: "success", velocity_pct: 12.5, observed_at: "2026-12-02T00:00:00Z" },
        { country_code: "US", topic: "US Robotics Trend", category: "technology", source: "Google Trends US", source_url: "https://trends.google.com/trending?geo=US", source_rank: 1, source_score: 79, source_score_label: "Approximate traffic", source_status: "success" },
        { country_code: "JP", topic: "Japan Anime Trend", category: "entertainment", source: "Google Trends JP", source_rank: 1, source_score: 74, source_status: "success" },
        { country_code: "GB", topic: "UK Climate Trend", category: "news", source: "Google Trends GB", source_rank: 1, source_score: 70, source_status: "success" }
      ],
      country_coverage: [
        "KR","US","JP","GB","CA","AU","DE","FR","ES","IT","BR","MX","IN","ID","SG","MY",
        "TH","PH","VN","TR","NL","SE","NO","DK","FI","PL","CH","AT","BE","AR","CL","CO",
        "ZA","NG","EG","AE","SA","NZ","IE","PT","IL","HK","TW","PK","BD","KE"
      ].map(region => ({
        region,
        name: ({KR:"대한민국",US:"미국",JP:"일본",GB:"영국",DE:"독일"})[region] || region,
        coverage_status: ["KR","US","JP","GB"].includes(region) ? "observed" : "not_observed",
        signal_count: ["KR","US","JP","GB"].includes(region) ? 1 : 0,
        successful_source_count: ["KR","US","JP","GB"].includes(region) ? 1 : 0,
        configured_source_count: 1
      })),
      global_summary: { configured_market_count: 46, observed_market_count: 4, observed_signal_count: 4, observed_source_count: 4, coverage_pct: 8.7, coverage_note: "설정된 46개 시장 중 실제 데이터가 관측된 4개 시장만 집계합니다." },
      cross_market_topics: [{ topic: "Shared AI Trend", regions: ["KR", "US"], market_count: 2, source_count: 2 }],
      category_summary: [{ category: "Future Leak", regions: ["KR", "US"], signal_count: 2, market_count: 2, source_count: 2 }],
      global_timeseries: [], scan: { status: "success", item_count: 4, completed_at: "2026-12-02T00:00:00Z" },
      fallback_scan: null, fallback_scanned_regions: [], fallback_regions: []
    });
    if (path.endsWith("/trends")) return json({ items: trends, market_summary: {
      KR: { signal_count: 1, source_count: 1, growth_signal_count: 0 },
      US: { signal_count: 1, source_count: 1, growth_signal_count: 0 },
      JP: { signal_count: 1, source_count: 1, growth_signal_count: 0 },
      GB: { signal_count: 1, source_count: 1, growth_signal_count: 0 }
    }, global_summary: {
      configured_market_count: 46, observed_market_count: 4, observed_signal_count: 4,
      observed_source_count: 4, cross_market_topic_count: 1,
      coverage_note: "설정된 46개 시장 중 실제 데이터가 관측된 4개 시장만 집계합니다."
    }, country_coverage: [
      { region: "KR", name: "대한민국", coverage_status: "observed", signal_count: 1, source_count: 1 },
      { region: "US", name: "미국", coverage_status: "observed", signal_count: 1, source_count: 1 },
      { region: "JP", name: "일본", coverage_status: "observed", signal_count: 1, source_count: 1 },
      { region: "GB", name: "영국", coverage_status: "observed", signal_count: 1, source_count: 1 },
      { region: "DE", name: "독일", coverage_status: "not_observed", signal_count: 0, source_count: 0 }
    ], cross_market_topics: [
      { topic: "Shared AI Trend", regions: ["KR", "US"], market_count: 2, source_count: 2 }
    ], category_summary: [
      { category: "Future Leak", regions: ["KR", "US"], signal_count: 2, market_count: 2, source_count: 2 }
    ], scan: { status: "success", item_count: 4, completed_at: "2026-12-02T00:00:00Z" }, observation_store_available: false });
    if (path.endsWith("/preferences") && request.method() === "GET") return json({ configured: true, settings: { locale: "ko", layout: "intelligence", theme: "light", accent: "#e60023", card: "rounded", density: "comfortable", font: "pretendard", chart: "expanded" }, locale_persisted: true });
    if (path.endsWith("/preferences") && request.method() === "PUT") { preferencesSaveBody = request.postDataJSON(); return json({ ok: true, locale_persisted: true }); }
    if (path.endsWith("/analytics")) return json({ status: "not_connected", channels: [] });
    if (path.endsWith("/schedules")) return json({ items: [] });
    if (path.endsWith("/voice-preview") && request.method() === "POST") {
      voicePreviewBody = request.postDataJSON();
      return json({ content_type: "audio/mpeg", audio_base64: "SUQzAwAAAAAA" });
    }
    return json({});
  });

  await page.goto("http://127.0.0.1:4173/workspace.html", { waitUntil: "domcontentloaded" });
  const radar = page.locator("#global-intelligence-root");
  await page.waitForFunction(() => window.NEXUS_I18N?.getLocale() === "ko");
  const englishLocaleSave = page.waitForResponse(response => response.url().includes("/preferences") && response.request().method() === "PUT");
  await page.locator("#header-locale").selectOption("en");
  await page.waitForFunction(() => window.NEXUS_I18N?.getLocale() === "en");
  if (!(await page.locator("#studio-dubbing-panel h4").innerText()).includes("Generate multilingual AI dubbing track")) {
    throw new Error("English UI locale did not translate Studio controls");
  }
  const englishLocaleResponse = await englishLocaleSave;
  if (!englishLocaleResponse.ok() || preferencesSaveBody?.locale !== "en") {
    throw new Error("English UI locale was not persisted to workspace preferences");
  }
  const japaneseLocaleSave = page.waitForResponse(response => response.url().includes("/preferences") && response.request().method() === "PUT");
  await page.locator("#header-locale").selectOption("ja");
  await page.waitForFunction(() => window.NEXUS_I18N?.getLocale() === "ja");
  if (!(await page.locator("#studio-dubbing-panel h4").innerText()).includes("多言語AI吹き替えトラックを生成")) {
    throw new Error("Japanese UI locale did not translate Studio controls");
  }
  await japaneseLocaleSave;
  const koreanLocaleSave = page.waitForResponse(response => response.url().includes("/preferences") && response.request().method() === "PUT");
  await page.locator("#header-locale").selectOption("ko");
  await page.waitForFunction(() => window.NEXUS_I18N?.getLocale() === "ko");
  await koreanLocaleSave;
  await page.waitForFunction(() => document.documentElement.dataset.theme === "nexus");
  const dashboardTheme = await page.evaluate(() => ({
    theme: document.documentElement.dataset.theme,
    background: getComputedStyle(document.documentElement).getPropertyValue("--bg").trim(),
    panel: getComputedStyle(document.documentElement).getPropertyValue("--panel").trim(),
    inset: getComputedStyle(document.documentElement).getPropertyValue("--inset").trim(),
    layoutOptions: [...document.querySelectorAll("#header-layout option")].map(option => option.value)
  }));
  if (dashboardTheme.theme !== "nexus" || dashboardTheme.background.toLowerCase() !== "#050811" ||
      dashboardTheme.panel.toLowerCase() !== "#0b101d" || dashboardTheme.inset.toLowerCase() !== "#060a14" ||
      JSON.stringify(dashboardTheme.layoutOptions) !== JSON.stringify(["intelligence", "creator", "global", "operations"])) {
    throw new Error("NEXUS fixed palette or four workspace modes were not applied: " + JSON.stringify(dashboardTheme));
  }
  await radar.locator(".ngi-shell").waitFor({ state: "visible", timeout: 10000 });
  if (await radar.locator(".ngi-trend").count() !== 4) throw new Error("Global Intelligence did not render all four API trend signals");
  if (!(await radar.locator(".ngi-kpis").innerText()).includes("4")) throw new Error("Observed market and signal KPIs did not render");
  if (await radar.locator(".ngi-map-point").count() !== 46 || await radar.locator(".ngi-country-shape").count() < 170) throw new Error("World map must render country boundaries and all 46 configured markets, including unobserved markets");
  const dashboardBox = await radar.boundingBox();
  const mapBox = await radar.locator(".ngi-market-map").boundingBox();
  const crossMarketBox = await radar.locator('.ngi-cross-market').boundingBox();
  if (!dashboardBox || !mapBox || mapBox.width < dashboardBox.width * 0.9) throw new Error("PC world map must occupy at least 90% of the Global Intelligence canvas width");
  if (!crossMarketBox || crossMarketBox.y < mapBox.y + mapBox.height - 8) throw new Error("Cross-market details must follow the full-width PC world map");
  if (!(await radar.locator('.ngi-cross-market').innerText()).includes("Shared AI Trend")) throw new Error("Cross-market overlap analysis did not render");
  if (!(await radar.locator(".ngi-category-grid").innerText()).includes("Future Leak")) throw new Error("Category intelligence did not render");
  const timelinePanel = radar.locator(".ngi-timeline");
  if (await timelinePanel.count() !== 1 || !(await timelinePanel.innerText()).match(/관측|observation/i)) {
    throw new Error("Observation timeline did not render its measured state");
  }
  const germany = radar.locator('.ngi-country-shape[data-map-country="DE"]');
  if (await germany.count() !== 1 || !(await germany.getAttribute("class")).includes("is-not_observed")) throw new Error("Unobserved Germany market was not represented on the world map");

  await radar.locator("[data-open-operations]").click();
  await page.waitForFunction(() => document.querySelector("#view-operations")?.classList.contains("active"));
  if (await page.locator("#approval-policy-state").count() !== 1 ||
      await page.locator("#approval-delegation-form").count() !== 1) {
    throw new Error("Dashboard approval shortcut did not open approval and delegation controls");
  }
  await page.locator('[data-view="dashboard"]').click();
  await page.waitForFunction(() => document.querySelector("#view-dashboard")?.classList.contains("active"));

  await radar.locator('.ngi-country-shape[data-map-country="KR"]').click();
  if (await radar.locator('[data-filter="country"]').inputValue() !== "KR") throw new Error("Selecting a country on the world map did not filter its trend signals");
  if (await radar.locator(".ngi-trend:visible").count() !== 1) throw new Error("Country selection did not isolate the matching trend");
  await radar.locator('[data-select="0"]').click();
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"));
  if (!trendApprovalRequestBody || trendApprovalRequestBody.topic !== "Korea AI Creator Trend" ||
      trendApprovalRequestBody.region !== "KR" || trendApprovalRequestBody.source_name !== "Google Trends KR") {
    throw new Error("First-stage trend approval request lost its source provenance");
  }
  if (await page.locator("#topic").inputValue() !== "Korea AI Creator Trend" ||
      await page.locator("#studio-title").inputValue() !== "Korea AI Creator Trend") throw new Error("Approved trend was not transferred into the Studio brief");
  const sourceContext = await page.locator("#studio-source-context").innerText();
  if (!sourceContext.includes("KR") || !sourceContext.includes("Google Trends KR") ||
      !sourceContext.includes("Approximate traffic") || !sourceContext.includes("82")) {
    throw new Error("Selected trend provenance was not shown in the Studio brief: " + sourceContext);
  }

  await page.locator("#studio-script").fill("Hook\n첫 문장 미리보기\nBody\n핵심 근거와 설명");
  await page.locator("#studio-scenes").fill("장면 1 · 오프닝\n장면 2 · 근거");
  if (!(await page.locator("#studio-preview-caption").innerText()).includes("첫 문장 미리보기") ||
      !(await page.locator("#studio-scene-timeline").innerText()).includes("장면 1")) throw new Error("Live storyboard did not follow script and scene edits");

  await page.locator("#studio-voice").selectOption("ko-KR-InJoonNeural");
  await page.locator("#studio-voice-rate").fill("8");
  await page.locator("#studio-voice-pitch").fill("-2");
  await page.locator("#voice-preview-generate").click();
  await page.waitForFunction(() => document.querySelector("#voice-preview-status")?.textContent.includes("음성 샘플 생성 완료"));
  if (!voicePreviewBody || voicePreviewBody.voice_profile !== "ko-KR-InJoonNeural" ||
      voicePreviewBody.voice_rate !== 8 || voicePreviewBody.voice_pitch !== -2 ||
      !voicePreviewBody.text.includes("첫 문장 미리보기")) throw new Error("Voice preview did not submit the selected settings and current script");
  if (!(await page.locator("#voice-preview-audio").getAttribute("src")).startsWith("data:audio/mpeg;base64,")) {
    throw new Error("Voice preview audio was not attached to the audio player");
  }
  for (const voice of ["en-US-JennyNeural", "ja-JP-KeitaNeural"]) {
    await page.locator("#studio-voice").selectOption(voice);
    await page.locator("#voice-preview-generate").click();
    await page.waitForFunction(() => document.querySelector("#voice-preview-status")?.textContent.includes("음성 샘플 생성 완료"));
    if (voicePreviewBody?.voice_profile !== voice) throw new Error("Voice preview rejected supported locale profile " + voice);
  }
  await page.locator("#studio-voice").selectOption("ko-KR-InJoonNeural");

  const createResponse = page.waitForResponse(response =>
    response.url().includes("/api/hosted/workspaces/") &&
    new URL(response.url()).pathname.endsWith("/jobs") &&
    response.request().method() === "POST"
  );
  await page.locator('#create-form button[type="submit"]').click();
  await createResponse;
  if (!createJobBody?.studio_settings?.trend_context ||
      createJobBody.studio_settings.trend_context.region !== "KR" ||
      createJobBody.studio_settings.trend_context.source_name !== "Google Trends KR" ||
      createJobBody.studio_settings.trend_context.source_score !== 82 ||
      createJobBody.studio_settings.trend_context.source_rank !== 1) {
    throw new Error("Studio job creation did not persist selected trend provenance: " + JSON.stringify(createJobBody));
  }

  await page.locator("#studio-media-file").setInputFiles({
    name: "sample.mp4", mimeType: "video/mp4",
    buffer: Buffer.from("000000186674797069736f6d", "hex")
  });
  await page.locator("#studio-media-upload").click();
  await page.waitForFunction(() => document.querySelector("#studio-project-status")?.textContent.includes("REV 2 저장 완료"));
  if (!studioAssetUploadSeen || await page.locator(".studio-bin-item").count() !== 1) {
    throw new Error("Private media upload was not saved and listed in the Studio media bin");
  }
  const mediaSearch = page.locator("#studio-media-bin-search");
  await mediaSearch.fill("not-a-real-media-id");
  await page.waitForFunction(() => document.querySelector("#studio-media-bin-items")?.textContent.includes("검색 결과가 없습니다."));
  if (await page.locator(".studio-bin-item").count() !== 0) {
    throw new Error("Studio media-bin search did not filter out non-matching assets");
  }
  await mediaSearch.fill("");
  await page.waitForFunction(() => document.querySelectorAll(".studio-bin-item").length === 1);
  await page.locator("[data-bin-preview]").click();
  await page.locator("#studio-media-preview video").waitFor({ state: "visible" });
  if (!(await page.locator("#studio-media-preview video").getAttribute("src")).startsWith("https://signed.example.test/")) {
    throw new Error("Media bin preview did not use the signed private asset URL");
  }
  await page.locator("[data-bin-delete]").click();
  await page.waitForFunction(() => document.querySelector("#studio-project-status")?.textContent.includes("타임라인에서 사용 중"));
  if (await page.locator(".studio-bin-item").count() !== 1) {
    throw new Error("Studio allowed a timeline-referenced asset to disappear from the private media bin");
  }

  const viewportChecks = [];
  for (const [width, height] of [[344, 882], [360, 800], [374, 832], [390, 844], [412, 915], [673, 841], [768, 1024], [820, 1180], [832, 1112], [1024, 768], [1180, 820], [1365, 900], [1920, 1080]]) {
    await page.setViewportSize({ width, height });
    await page.locator('[data-view="dashboard"]').click();
    const metrics = await page.evaluate(() => ({ width: innerWidth, scrollWidth: document.documentElement.scrollWidth, rootWidth: document.querySelector("#global-intelligence-root")?.getBoundingClientRect().width || 0 }));
    if (metrics.scrollWidth > metrics.width + 2 || metrics.rootWidth > metrics.width + 2) {
      throw new Error("Global Intelligence overflows at " + width + "px: " + JSON.stringify(metrics));
    }
    viewportChecks.push(width);

    await page.locator('[data-view="studio"]').click();
    const studioMetrics = await page.evaluate(() => {
      const form = document.querySelector("#create-form .form");
      const planner = document.querySelector("#production-plan-form");
      const editor = document.querySelector(".studio-editor");
      const rects = [form, planner, editor].filter(Boolean).map(node => {
        const rect = node.getBoundingClientRect();
        return { left: rect.left, right: rect.right, width: rect.width, scrollWidth: node.scrollWidth, clientWidth: node.clientWidth };
      });
      return { width: innerWidth, scrollWidth: document.documentElement.scrollWidth, rects };
    });
    if (studioMetrics.scrollWidth > studioMetrics.width + 2 ||
        studioMetrics.rects.some(rect => rect.left < -1 || rect.right > studioMetrics.width + 2 || rect.scrollWidth > rect.clientWidth + 2)) {
      throw new Error("Studio form/editor overflows at " + width + "px: " + JSON.stringify(studioMetrics));
    }

    for (const view of ["review", "publishing", "analytics", "operations", "settings"]) {
      await page.locator('[data-view="' + view + '"]').click();
      await page.waitForFunction(name => document.querySelector("#view-" + name)?.classList.contains("active"), view);
      const metrics = await page.evaluate(() => ({
        width: innerWidth,
        scrollWidth: document.documentElement.scrollWidth,
        activeWidth: document.querySelector(".view.active")?.getBoundingClientRect().width || 0
      }));
      if (metrics.scrollWidth > metrics.width + 2 || metrics.activeWidth > metrics.width + 2) {
        throw new Error(view + " view overflows at " + width + "px: " + JSON.stringify(metrics));
      }
    }
  }
  if (!requests.some(item => item.path.endsWith("/trends")) || !requests.some(item => item.path.endsWith("/voice-preview"))) {
    throw new Error("Market or voice preview did not call its authenticated backend endpoint");
  }
  process.stdout.write(JSON.stringify({ result: "passed", marketCountries: 4, responsiveViewports: viewportChecks, trendToStudio: "passed", liveStoryboard: "passed", voicePreviewApi: "passed", mobileMarketLayout: "passed" }, null, 2));
} finally {
  await browser.close();
}
