import { chromium } from "playwright";

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1365, height: 900 } });
const workspaceId = "wsp_22222222-2222-4222-8222-222222222222";
const requests = [];
let trendApprovalItems = [];
let trendApprovalRequestBody = null;
let voicePreviewBody = null;
let createJobBody = null;
let savedStudioProject = null;
let preferencesSaveBody = null;
const clone = value => JSON.parse(JSON.stringify(value));
const initialStudioProject = {
  schema_version: 1, project_id: "project-smoke-1", revision: 1,
  profile: { width: 1080, height: 1920, fps_num: 30, fps_den: 1 },
  duration_ms: 60000, language_variants: ["ko"],
  tracks: [
    { id: "video-track-1", kind: "video", order: 0, clips: [] },
    { id: "audio-track-1", kind: "audio", order: 1, clips: [] },
    { id: "caption-track-ko", kind: "caption", order: 2, language: "ko",
      cues: [{ id: "cue-existing-1", start_ms: 0, end_ms: 1800, text: "기존 자막" }] }
  ]
};
let currentStudioProject = clone(initialStudioProject);
const studioRevisionDocuments = new Map([[1, clone(initialStudioProject)]]);
const studioRevisionRows = [{ revision: 1, created_at: "2026-12-07T00:00:00Z" }];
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
    if (path.endsWith("/jobs") && request.method() === "POST") {
      createJobBody = request.postDataJSON();
      return json({ job: { job_id: "job-trend-context-1" }, idempotent_replay: false });
    }
    if (path.endsWith("/studio-project/revisions") && request.method() === "GET") {
      return json({ revisions: clone(studioRevisionRows) });
    }
    if (path.endsWith("/studio-project/restore") && request.method() === "POST") {
      const body = request.postDataJSON();
      const historical = studioRevisionDocuments.get(body.target_revision);
      if (!historical || body.expected_revision !== currentStudioProject.revision) {
        return route.fulfill({ status: 409, contentType: "application/json", body: JSON.stringify({ detail: "revision conflict" }) });
      }
      const restored = { ...clone(historical), revision: body.expected_revision + 1 };
      currentStudioProject = clone(restored);
      studioRevisionDocuments.set(restored.revision, clone(restored));
      studioRevisionRows.push({ revision: restored.revision, created_at: "2026-12-07T00:00:00Z" });
      return json({ saved: true, revision: restored.revision, project: restored });
    }
    if (path.endsWith("/studio-project") && request.method() === "GET") {
      return json({ project: clone(currentStudioProject) });
    }
    if (path.endsWith("/studio-project") && request.method() === "PUT") {
      const body = request.postDataJSON();
      savedStudioProject = body.project;
      const saved = { ...clone(body.project), revision: body.expected_revision + 1 };
      currentStudioProject = clone(saved);
      studioRevisionDocuments.set(saved.revision, clone(saved));
      studioRevisionRows.push({ revision: saved.revision, created_at: "2026-12-07T00:00:00Z" });
      return json({ project: saved });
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
    if (path.endsWith("/intelligence/overview") || path.endsWith("/intelligence")) return json({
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
    if (path.endsWith("/preferences") && request.method() === "GET") return json({ configured: true, settings: { layout: "intelligence", theme: "navy", accent: "#0066cc", card: "rounded", density: "comfortable", font: "pretendard", chart: "expanded" } });
    if (path.endsWith("/preferences") && request.method() === "PUT") { preferencesSaveBody = request.postDataJSON(); return json({ ok: true }); }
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
  await page.waitForFunction(() => document.documentElement.dataset.theme === "editorial_dark");
  if (await page.locator("html").getAttribute("data-theme") !== "editorial_dark") throw new Error("Fixed Editorial Dark theme was not restored from workspace preferences");
  await page.locator('.nav [data-view="settings"]').click();
  if (await page.locator("#header-theme").count() || await page.locator("[data-visual-theme]").count() !== 0 ||
      await page.locator("#accent-preset").count() !== 1 || await page.locator("#accent-color").count() !== 1) {
    throw new Error("Fixed Editorial Dark theme and customizable accent controls are not available");
  }
  const accentPresets = { blue: "#4d8dff", violet: "#9b87f5", teal: "#39d6a0", coral: "#ff7f73", amber: "#f4c16b" };
  for (const [preset, accent] of Object.entries(accentPresets)) {
    await page.locator("#accent-preset").selectOption(preset);
    await page.waitForFunction(expectedAccent =>
      getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() === expectedAccent,
      accent
    );
  }
  await page.locator("#accent-preset").selectOption("violet");
  await page.waitForFunction(() => getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() === "#9b87f5");
  const accentSaveResponse = page.waitForResponse(response => response.url().includes("/preferences") && response.request().method() === "PUT");
  await page.locator("#save-settings").click();
  const savedAccentResponse = await accentSaveResponse;
  if (!savedAccentResponse.ok()) throw new Error("Accent preference save returned " + savedAccentResponse.status());
  if (preferencesSaveBody?.theme !== "navy" || preferencesSaveBody?.accent !== "#9b87f5") throw new Error("Selected visual theme and accent were not persisted: " + JSON.stringify(preferencesSaveBody));
  await page.locator('.nav [data-view="dashboard"]').click();
  await radar.locator(".ngi-shell").waitFor({ state: "visible", timeout: 10000 });
  if (await radar.locator(".ngi-map-point").count() !== 46 || await radar.locator(".ngi-country-shape").count() < 170) throw new Error("World map must render country boundaries and all 46 configured markets, including unobserved markets");
  const dashboardBox = await radar.boundingBox();
  const layoutBox = await radar.locator(".ngi-global-layout").boundingBox();
  const mapBox = await radar.locator(".ngi-map-frame").boundingBox();
  const regionPanelBox = await radar.locator(".ngi-region-panel").boundingBox();
  const crossMarketBox = await radar.locator(".ngi-shared-trends").boundingBox();
  if (!dashboardBox || !layoutBox || layoutBox.width < dashboardBox.width * 0.9 ||
      !mapBox || mapBox.width < layoutBox.width * 0.55 ||
      !regionPanelBox || regionPanelBox.width < layoutBox.width * 0.18) {
    throw new Error("PC map and persistent country detail panel must share the full intelligence canvas");
  }
  if (!(await radar.locator(".ngi-global-area .ngi-area-heading b").innerText()).includes("4 / 46")) throw new Error("Observed market coverage KPI did not render");
  if (!crossMarketBox || crossMarketBox.y < mapBox.y + mapBox.height - 8) throw new Error("Cross-market analysis must follow the map and country detail panel");
  if (!(await radar.locator(".ngi-shared-trends").innerText()).includes("Shared AI Trend")) throw new Error("Cross-market overlap analysis did not render");
  if (!(await radar.locator(".ngi-category-intelligence").innerText()).includes("Future Leak")) throw new Error("Category intelligence did not render from the category summary");
  if (!(await radar.locator(".ngi-growth-chart").innerText()).includes("저장된 날짜별 관측 이력이 없습니다.")) throw new Error("Empty observation history was not presented honestly");
  if (!(await radar.locator(".ngi-coverage-details").textContent()).includes("독일")) throw new Error("Unobserved market coverage did not render");

  await radar.locator("[data-open-operations]").click();
  await page.waitForFunction(() => document.querySelector("#view-operations")?.classList.contains("active"));
  if (await page.locator("#approval-policy-state").count() !== 1 ||
      await page.locator("#approval-delegation-form").count() !== 1) {
    throw new Error("Dashboard approval shortcut did not open approval and delegation controls");
  }
  await page.locator('.nav [data-view="dashboard"]').click();
  await page.waitForFunction(() => document.querySelector("#view-dashboard")?.classList.contains("active"));

  await radar.locator('.ngi-country-shape[data-map-country="KR"]').click();
  await page.waitForFunction(() => document.querySelector(".ngi-region-panel")?.textContent.includes("Korea AI Creator Trend"));
  if (await radar.locator(".ngi-region-topic").count() !== 1) throw new Error("Country selection did not populate the persistent country detail panel");
  await radar.locator(".ngi-region-topic").first().click();
  const selectedTrendDetail = await radar.locator(".ngi-topic-detail").innerText();
  if (!selectedTrendDetail.includes("Google Trends KR") || !selectedTrendDetail.includes("82")) throw new Error("Selected country topic detail lost source metric provenance");
  await radar.locator(".ngi-topic-create").click();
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

  // Exercise the persisted editor project, not just the storyboard form.
  await page.waitForFunction(() => document.querySelector("#studio-project-revision")?.textContent === "REV 1");
  if (await page.locator("#studio-cue-rows tr[data-cue-id]").count() !== 1 ||
      await page.locator("#studio-cue-add").isDisabled()) {
    throw new Error("Editable timed subtitle project did not load from the project API");
  }
  await page.locator("#studio-cue-add").click();
  const newCue = page.locator("#studio-cue-rows tr[data-cue-id]").last();
  await newCue.locator("[data-start]").fill("1800");
  await newCue.locator("[data-end]").fill("3600");
  await newCue.locator("[data-text]").fill("저장된 타임라인 자막");
  const projectSaveResponse = page.waitForResponse(response =>
    response.url().includes("/studio-project") && response.request().method() === "PUT"
  );
  await page.locator("#studio-project-save").click();
  const savedProjectResponse = await projectSaveResponse;
  if (!savedProjectResponse.ok() ||
      savedStudioProject?.tracks.find(track => track.kind === "caption" && track.language === "ko")?.cues?.length !== 2 ||
      !savedStudioProject.tracks.find(track => track.kind === "caption" && track.language === "ko").cues.some(cue => cue.text === "저장된 타임라인 자막")) {
    throw new Error("Edited timed subtitle cues were not persisted through the versioned Studio project API");
  }
  await page.waitForFunction(() => document.querySelector("#studio-project-revision")?.textContent === "REV 2");

  // Verify server-backed undo, redo and historical restore create new immutable revisions.
  const undoResponse = page.waitForResponse(response => response.url().endsWith("/studio-project/restore") && response.request().method() === "POST");
  await page.locator("#studio-project-undo").click();
  const undone = await undoResponse;
  const undoBody = undone.request().postDataJSON();
  if (!undone.ok() || undoBody.expected_revision !== 2 || undoBody.target_revision !== 1) {
    throw new Error("Undo did not request the previous immutable revision: " + JSON.stringify(undoBody));
  }
  await page.waitForFunction(() => document.querySelector("#studio-project-revision")?.textContent === "REV 3");
  if (await page.locator("#studio-cue-rows tr[data-cue-id]").count() !== 1 || !(await page.locator("#studio-project-redo").isEnabled())) {
    throw new Error("Undo did not restore the previous subtitle document or enable redo");
  }

  const redoResponse = page.waitForResponse(response => response.url().endsWith("/studio-project/restore") && response.request().method() === "POST");
  await page.locator("#studio-project-redo").click();
  const redone = await redoResponse;
  const redoBody = redone.request().postDataJSON();
  if (!redone.ok() || redoBody.expected_revision !== 3 || redoBody.target_revision !== 2) {
    throw new Error("Redo did not restore the saved post-edit revision: " + JSON.stringify(redoBody));
  }
  await page.waitForFunction(() => document.querySelector("#studio-project-revision")?.textContent === "REV 4");
  if (await page.locator("#studio-cue-rows tr[data-cue-id]").count() !== 2) {
    throw new Error("Redo did not restore the edited subtitle document");
  }

  await page.locator("#studio-project-history-select").selectOption("1");
  const historyRestoreResponse = page.waitForResponse(response => response.url().endsWith("/studio-project/restore") && response.request().method() === "POST");
  await page.locator("#studio-project-history-restore").click();
  const historyRestore = await historyRestoreResponse;
  const historyRestoreBody = historyRestore.request().postDataJSON();
  if (!historyRestore.ok() || historyRestoreBody.expected_revision !== 4 || historyRestoreBody.target_revision !== 1) {
    throw new Error("Historical restore did not use the selected immutable revision: " + JSON.stringify(historyRestoreBody));
  }
  await page.waitForFunction(() => document.querySelector("#studio-project-revision")?.textContent === "REV 5");
  if (await page.locator("#studio-cue-rows tr[data-cue-id]").count() !== 1 || studioRevisionRows.length !== 5) {
    throw new Error("Historical restore did not append a new revision without rewriting history");
  }
  if (studioRevisionRows.map(row => row.revision).join(",") !== "1,2,3,4,5") {
    throw new Error("Studio revision history is not append-only: " + JSON.stringify(studioRevisionRows));
  }
  // Verify the four navigation docks are independently selectable while the approved visual theme and accent remain fixed.
  const layoutChecks = [];
  for (const layout of ["intelligence", "creator", "global", "operations"]) {
    const saveResponse = page.waitForResponse(response =>
      response.url().includes("/preferences") && response.request().method() === "PUT"
    );
    await page.locator("#header-layout").selectOption(layout);
    const response = await saveResponse;
    if (!response.ok()) throw new Error("Navigation layout preference failed to persist: " + layout);
    const state = await page.evaluate(() => ({
      layout: document.documentElement.dataset.layout,
      theme: document.documentElement.dataset.theme,
      accent: getComputedStyle(document.documentElement).getPropertyValue("--accent").trim(),
      navDestinations: [...document.querySelectorAll(".nav [data-view]")].map(node => node.dataset.view)
    }));
    const expectedViews = ["dashboard", "discovery", "planning", "studio", "review", "publishing", "analytics", "operations", "settings"];
    if (state.layout !== layout || state.theme !== "editorial_dark" || state.accent !== "#9b87f5" ||
        expectedViews.some(view => !state.navDestinations.includes(view))) {
      throw new Error("Navigation layout changed theme/accent or hid a workspace: " + layout + " " + JSON.stringify(state));
    }
    layoutChecks.push(layout);
  }
  // Restore the default layout before the responsive workspace sweep.
  const restoreLayout = page.waitForResponse(response =>
    response.url().includes("/preferences") && response.request().method() === "PUT"
  );
  await page.locator("#header-layout").selectOption("intelligence");
  await restoreLayout;

  // Check the user-visible publication and analytics guardrails, not just their layout.
  await page.locator('.nav [data-view="publishing"]').click();
  await page.waitForFunction(() => document.querySelector("#view-publishing")?.classList.contains("active"));
  const publishingCopy = await page.locator("#view-publishing").innerText();
  if (!publishingCopy.includes("최종 승인") || !publishingCopy.includes("비공개") ||
      !publishingCopy.includes("비활성") || !publishingCopy.includes("자동 게시가 실행되지 않습니다")) {
    throw new Error("Publishing UI must clearly disclose final approval, private default, and disabled automatic upload");
  }
  await page.locator('.nav [data-view="analytics"]').click();
  await page.waitForFunction(() => document.querySelector("#view-analytics")?.classList.contains("active"));
  const analyticsCopy = await page.locator("#view-analytics").innerText();
  if (!analyticsCopy.includes("실제 분석 지표") || !analyticsCopy.includes("국가별 시청자 데이터 연결이 완료되지 않았습니다")) {
    throw new Error("Analytics UI must disclose unavailable provider metrics rather than imply fabricated data");
  }
  await page.locator('.nav [data-view="operations"]').click();
  await page.waitForFunction(() => document.querySelector("#view-operations")?.classList.contains("active"));
  const operationsCopy = await page.locator("#view-operations").innerText();
  if (!operationsCopy.includes("사람의 최종 승인") || !operationsCopy.includes("무단 공개 게시") ||
      !operationsCopy.includes("관측 불가")) {
    throw new Error("Operations UI must disclose approval, publishing safety, and unobserved worker health");
  }

  const viewportChecks = [];
  for (const [width, height] of [[320, 740], [344, 882], [360, 800], [374, 832], [390, 844], [412, 915], [673, 841], [768, 1024], [820, 1180], [832, 1112], [1024, 768], [1180, 820], [1365, 900], [1920, 1080]]) {
    await page.setViewportSize({ width, height });
    await page.locator('.nav [data-view="dashboard"]').click();
    const metrics = await page.evaluate(() => ({ width: innerWidth, scrollWidth: document.documentElement.scrollWidth, rootWidth: document.querySelector("#global-intelligence-root")?.getBoundingClientRect().width || 0 }));
    if (metrics.scrollWidth > metrics.width + 2 || metrics.rootWidth > metrics.width + 2) {
      throw new Error("Global Intelligence overflows at " + width + "px: " + JSON.stringify(metrics));
    }
    viewportChecks.push(width);

    await page.locator('.nav [data-view="studio"]').click();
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
      await page.locator('.nav [data-view="' + view + '"]').click();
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
  process.stdout.write(JSON.stringify({ result: "passed", marketCountries: 4, responsiveViewports: viewportChecks, navigationLayouts: layoutChecks, trendToStudio: "passed", liveStoryboard: "passed", versionedStudioProjectSubtitleSave: "passed", studioUndoRedo: "passed", historicalRevisionRestore: "passed", voicePreviewApi: "passed", mobileMarketLayout: "passed" }, null, 2));
} finally {
  await browser.close();
}
