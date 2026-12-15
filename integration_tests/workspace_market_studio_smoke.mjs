import { chromium } from "playwright";
import { createHash } from "node:crypto";

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1365, height: 900 } });
const workspaceId = "wsp_22222222-2222-4222-8222-222222222222";
const requests = [];
let trendApprovalItems = [];
let trendApprovalRequestBody = null;
let voicePreviewBody = null;
let createJobBody = null;
let preferencesSaveBody = null;
const studioAssetId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
const uploadedStudioAssetId = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
const uploadedPngBytes = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/9XcAAAAASUVORK5CYII=", "base64");
let studioAssetUploadCount = 0;
let studioUploadCompletionBody = null;
let studioAssets = [{
  asset_id: studioAssetId, asset_kind: "image", media_type: "image/png", size_bytes: 68
}];
let studioProjectSaved = null;
let studioAssetDeleteCount = 0;
let holdNextStudioProjectSave = false;
let releaseStudioProjectSave = null;
let studioProjectSaveStartedResolve = null;
const studioProjectSaveStarted = new Promise(resolve => { studioProjectSaveStartedResolve = resolve; });
let youtubeConnectRequestCount = 0;
const trends = [
  { region: "KR", topic: "Korea AI Creator Trend", source_name: "Google Trends KR", source_url: "https://trends.google.com/trending?geo=KR", rank_no: 1, source_rank: 1, source_score: 82, source_score_label: "Approximate traffic", observed_at: "2026-12-02T00:00:00Z", history: [] },
  { region: "US", topic: "US Robotics Trend", source_name: "Google Trends US", source_url: "https://trends.google.com/trending?geo=US", rank_no: 1, source_rank: 1, source_score: 79, history: [] },
  { region: "JP", topic: "Japan Anime Trend", source_name: "Google Trends JP", source_url: "https://trends.google.com/trending?geo=JP", rank_no: 1, source_rank: 1, source_score: 74, history: [] },
  { region: "GB", topic: "UK Climate Trend", source_name: "Google Trends GB", source_url: "https://trends.google.com/trending?geo=GB", rank_no: 1, source_rank: 1, source_score: 70, history: [] }
];

try {
  await page.route("https://cdn.jsdelivr.net/npm/tus-js-client@4/dist/tus.min.js", route =>
    route.fulfill({
      status: 200,
      contentType: "application/javascript",
      body: `window.tus = { Upload: class {
        constructor(file, options) {
          this.file = file; this.options = options;
          window.__nexusTusProbe = {
            endpoint: options.endpoint, headers: options.headers, metadata: options.metadata,
            chunkSize: options.chunkSize, retryDelays: options.retryDelays
          };
        }
        start() {
          this.options.onProgress?.(this.file.size, this.file.size);
          this.options.onSuccess?.();
        }
      } };`
    })
  );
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
  await page.route("https://example.supabase.co/storage/v1/**", async route => {
    const url = new URL(route.request().url());
    await new Promise(resolve => setTimeout(resolve, Number(url.searchParams.get("delay")) || 400));
    return route.fulfill({
      status: 200,
      contentType: "application/json",
      headers: { "access-control-allow-origin": "*" },
      body: JSON.stringify({ signedURL: "https://example.supabase.co/private-media" })
    });
  });
  await page.route("https://example.supabase.co/private-media", route => route.fulfill({
    status: 200,
    contentType: "image/png",
    body: Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/9XcAAAAASUVORK5CYII=", "base64")
  }));
  await page.route("https://accounts.google.com/**", route => route.fulfill({ status: 200, contentType: "text/html", body: "<title>Google OAuth Mock</title>" }));
  await page.route("**/api/**", async route => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    requests.push({ method: request.method(), path });
    const json = value => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(value) });
    if (path === "/api/__test-loading") {
      await new Promise(resolve => setTimeout(resolve, Number(url.searchParams.get("delay")) || 400));
      return json({ ok: true });
    }
    if (path === "/api/hosted/auth-config") return json({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" });
    if (path.endsWith("/youtube/connect") && request.method() === "POST") {
      youtubeConnectRequestCount += 1;
      return json({ authorization_url: "https://accounts.google.com/o/oauth2/v2/auth?client_id=mock&response_type=code" });
    }
    if (path === "/api/hosted/session") return json({ authenticated: true, user: { user_id: "11111111-1111-4111-8111-111111111111" } });
    if (path === "/api/hosted/workspaces") return json({ items: [{ workspace_id: workspaceId, workspace_name: "NEXUS QA", member_role: "owner" }] });
    if (path.endsWith("/overview")) return json({ job_count: 0, queued_count: 0, review_pending_count: 0, published_count: 0, active_channel_count: 1, worker_activation: { render: false, upload: false, trends: false, account_deletion: false }, worker_health: "not_observed" });
    if (path.endsWith("/channels")) return json({ items: [
      { channel_id: "33333333-3333-4333-8333-333333333333", platform: "youtube", display_name: "NEXUS QA Channel", is_active: true },
      { channel_id: "44444444-4444-4444-8444-444444444444", platform: "tiktok", display_name: "Dormant TikTok Channel", is_active: true }
    ] });
    if (path.endsWith("/social/platforms")) return json({ items: [
      { id: "youtube", label: "YouTube", status: "ready", connectable: true, connected_account_count: 1 },
      { id: "tiktok", label: "TikTok", status: "ready", connectable: true, connected_account_count: 1 }
    ] });
    if (path.endsWith("/social/connections")) return json({ items: [
      { connection_id: "youtube-connection", provider: "youtube", status: "connected", display_name: "NEXUS QA Channel" },
      { connection_id: "tiktok-connection", provider: "tiktok", status: "connected", display_name: "Dormant TikTok Account" }
    ] });
    if (path.endsWith("/jobs") && request.method() === "POST") {
      createJobBody = request.postDataJSON();
      return json({ job: { job_id: "job-trend-context-1", stage: "queued" }, idempotent_replay: false });
    }
    if (path.endsWith("/studio-project") && request.method() === "GET") return json({ project: studioProjectSaved ? structuredClone(studioProjectSaved) : null });
    if (path.endsWith("/studio-project") && request.method() === "PUT") {
      const body = request.postDataJSON();
      if (holdNextStudioProjectSave) {
        holdNextStudioProjectSave = false;
        studioProjectSaveStartedResolve?.();
        await new Promise(resolve => { releaseStudioProjectSave = resolve; });
      }
      studioProjectSaved = { ...body.project, revision: Number(body.expected_revision || 0) + 1 };
      return json({ saved: true, revision: studioProjectSaved.revision, project: studioProjectSaved });
    }
    if (path.endsWith("/studio-project/commands") && request.method() === "POST") {
      const body = request.postDataJSON();
      const project = structuredClone(studioProjectSaved);
      if (body.command?.type === "delete") {
        const track = project.tracks.find(item => item.id === body.command.track_id);
        if (track) track.clips = (track.clips || []).filter(clip => clip.id !== body.command.clip_id);
      }
      studioProjectSaved = { ...project, revision: Number(body.expected_revision) + 1 };
      return json({ project: studioProjectSaved });
    }
    if (path.endsWith("/studio-assets") && request.method() === "GET") return json({ assets: studioAssets });
    if (path.endsWith("/studio-assets/upload-ticket") && request.method() === "POST") {
      return json({
        asset_id: uploadedStudioAssetId,
        storage_key: workspaceId + "/job-trend-context-1/bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb-source.png",
        bucket: "nexus-shorts",
        token: "mock-signed-upload-token",
        upload_endpoint: "https://example-project.storage.supabase.co/storage/v1/upload/resumable",
        expires_in_seconds: 7200,
        asset_kind: "image"
      });
    }
    if (path.endsWith("/studio-assets/" + uploadedStudioAssetId + "/complete") && request.method() === "POST") {
      studioUploadCompletionBody = request.postDataJSON();
      studioAssetUploadCount += 1;
      const asset = {
        asset_id: uploadedStudioAssetId, asset_kind: "image",
        media_type: "image/png", size_bytes: studioUploadCompletionBody.size_bytes
      };
      studioAssets.push(asset);
      return json({ asset });
    }
    if (path.endsWith("/signed-url")) return json({
      url: "https://example.supabase.co/private-media", media_type: "image/png", expires_in: 300
    });
    if (path.includes("/studio-assets/") && request.method() === "DELETE") {
      const assetId = path.split("/").at(-1);
      const stillReferenced = (studioProjectSaved?.tracks || []).some(track =>
        (track.clips || []).some(clip => clip.asset_id === assetId)
      );
      if (stillReferenced) return json({ detail: "Studio media is referenced" }, 409);
      studioAssetDeleteCount += 1;
      studioAssets = studioAssets.filter(asset => asset.asset_id !== assetId);
      return json({ deleted: true });
    }
    if (path.endsWith("/jobs")) return json({ items: studioProjectSaved ? [{ job_id: "job-trend-context-1", title: "Korea AI Creator Trend", topic: "Korea AI Creator Trend", stage: "queued", approval_status: "pending", created_at: "2026-12-12T00:00:00Z" }] : [] });
    if (path.endsWith("/topic-queue")) return json({ items: [] });
    if (path.endsWith("/trend-approvals") && request.method() === "POST") {
      trendApprovalRequestBody = request.postDataJSON();
      if (!trendApprovalItems.length) {
        trendApprovalItems = [{
          approval_id: "55555555-5555-4555-8555-555555555555",
          status: "pending",
          ...trendApprovalRequestBody
        }];
      }
      return json({ created: trendApprovalItems[0].status === "pending", approval: trendApprovalItems[0] });
    }
    if (path.includes("/trend-approvals/") && path.endsWith("/review") && request.method() === "POST") {
      const approval = trendApprovalItems.find(item => path.includes(item.approval_id));
      if (!approval || approval.status !== "pending") return route.fulfill({ status: 409, contentType: "application/json", body: JSON.stringify({ detail: "not reviewable" }) });
      approval.status = request.postDataJSON().decision === "approve" ? "approved" : "rejected";
      approval.reviewed_by = "11111111-1111-4111-8111-111111111111";
      return json({ reviewed: true, approval });
    }
    if (path.endsWith("/trend-approvals")) return json({ items: trendApprovalItems });
    if (path.endsWith("/intelligence")) {
      if (url.searchParams.get("region") === "KR") await new Promise(resolve => setTimeout(resolve, 350));
      return json({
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
        name: ({
          KR:"대한민국",US:"미국",JP:"일본",GB:"영국",CA:"캐나다",AU:"호주",DE:"독일",
          FR:"프랑스",ES:"스페인",IT:"이탈리아",BR:"브라질",MX:"멕시코",IN:"인도",
          ID:"인도네시아",SG:"싱가포르",MY:"말레이시아",TH:"태국",PH:"필리핀",VN:"베트남",
          TR:"튀르키예",NL:"네덜란드",SE:"스웨덴",NO:"노르웨이",DK:"덴마크",FI:"핀란드",
          PL:"폴란드",CH:"스위스",AT:"오스트리아",BE:"벨기에",AR:"아르헨티나",CL:"칠레",
          CO:"콜롬비아",ZA:"남아프리카공화국",NG:"나이지리아",EG:"이집트",AE:"아랍에미리트",
          SA:"사우디아라비아",NZ:"뉴질랜드",IE:"아일랜드",PT:"포르투갈",IL:"이스라엘",
          HK:"홍콩",TW:"대만",PK:"파키스탄",BD:"방글라데시",KE:"케냐"
        })[region] || region,
        coverage_status: ["KR","US","JP","GB"].includes(region) ? "observed" : "not_observed",
        signal_count: ["KR","US","JP","GB"].includes(region) ? 1 : 0,
        successful_source_count: ["KR","US","JP","GB"].includes(region) ? 1 : 0,
        configured_source_count: 1
      })),
      global_summary: { configured_market_count: 46, observed_market_count: 4, observed_signal_count: 4, observed_source_count: 4, coverage_pct: 8.7, coverage_note: "설정된 46개 시장 중 실제 데이터가 관측된 4개 시장만 집계합니다." },
      cross_market_topics: [{
        topic: "Korea AI Creator Trend", regions: ["KR", "US"], market_count: 2, source_count: 2,
        market_evidence: [
          { evidence_id: "11111111-1111-4111-8111-111111111111", region: "KR", source_name: "Google Trends KR", source_url: "https://trends.google.com/trending?geo=KR", recorded_at: "2026-12-02T00:00:00Z", timestamp_basis: "source_observed_at" },
          { evidence_id: "22222222-2222-4222-8222-222222222222", region: "US", source_name: "Google Trends US", source_url: "https://trends.google.com/trending?geo=US", recorded_at: "2026-12-02T01:00:00Z", timestamp_basis: "source_observed_at" }
        ]
      }, {
        topic: "Shared AI Trend", regions: ["KR", "US"], market_count: 2, source_count: 2
      }],
      relationships: [{
        from_market: "KR", to_market: "US", kind: "source_link", status: "observed_relationship",
        evidence_ids: ["11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"],
        evidence_url: "https://example.com/documented-market-link"
      }],
      category_summary: [{ category: "Future Leak", regions: ["KR", "US"], signal_count: 2, market_count: 2, source_count: 2 }],
      global_timeseries: [], scan: { status: "success", item_count: 4, completed_at: "2026-12-02T00:00:00Z" },
      fallback_scan: null, fallback_scanned_regions: [], fallback_regions: []
      });
    }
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
      { region: "DE", name: "독일", coverage_status: "not_observed", signal_count: 0, source_count: 0 },
      { region: "CA", name: "캐나다", coverage_status: "not_observed", signal_count: 0, source_count: 0 }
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
  // Establish the canonical desktop baseline explicitly; persisted user layout
  // preferences must not make the initial grid assertion depend on test order.
  // Force a real layout transition so the change handler reapplies all layout CSS,
  // even when the saved preference already equals the requested baseline.
  await page.locator("#header-layout").selectOption("creator");
  await page.waitForFunction(() => document.documentElement.dataset.layout === "creator");
  await page.locator("#header-layout").selectOption("intelligence");
  await page.waitForFunction(() => document.documentElement.dataset.layout === "intelligence");
  await page.waitForFunction(() => {
    const metrics = document.querySelector("#metrics");
    return metrics && getComputedStyle(metrics).gridTemplateColumns !== "none";
  });
  const fixedThemeBaseline = await page.evaluate(() => {
    // Computed grid tracks may contain spaces inside minmax()/fit-content(); count
    // only top-level whitespace-separated tracks instead of splitting every space.
    const countGridTracks = value => {
      const repeat = value.trim().match(/^repeat\(\s*(\d+)\s*,/);
      if (repeat) return Number(repeat[1]);
      let depth = 0;
      let tracks = 0;
      let inTrack = false;
      for (const character of value.trim()) {
        if (/\s/.test(character) && depth === 0) {
          if (inTrack) tracks += 1;
          inTrack = false;
          continue;
        }
        if (character === "(") depth += 1;
        else if (character === ")") depth = Math.max(0, depth - 1);
        inTrack = true;
      }
      return tracks + (inTrack ? 1 : 0);
    };
    return {
      theme: document.documentElement.dataset.theme,
      background: getComputedStyle(document.documentElement).getPropertyValue("--bg").trim(),
      panel: getComputedStyle(document.documentElement).getPropertyValue("--panel").trim(),
      accent: getComputedStyle(document.documentElement).getPropertyValue("--accent").trim(),
      metricColumns: countGridTracks(getComputedStyle(document.querySelector("#metrics")).gridTemplateColumns),
      dashboardColumns: countGridTracks(getComputedStyle(document.querySelector("#dashboard-main")).gridTemplateColumns),
      eyebrowColor: getComputedStyle(document.querySelector(".top .eyebrow")).color,
      eyebrowFont: getComputedStyle(document.querySelector(".top .eyebrow")).fontFamily
    };
  });
  if (fixedThemeBaseline.theme !== "nexus" || fixedThemeBaseline.background !== "#050811" ||
      fixedThemeBaseline.panel !== "#0b101d" || fixedThemeBaseline.accent !== "#4d8dff" ||
      fixedThemeBaseline.metricColumns !== 4 || fixedThemeBaseline.dashboardColumns !== 2) {
    throw new Error("Workspace did not enforce the approved NEXUS theme and dashboard hierarchy: " + JSON.stringify(fixedThemeBaseline));
  }
  if (await page.locator("#header-theme").count() || await page.locator(".appearance-customization").isVisible()) {
    throw new Error("Unapproved visual palette or appearance controls are still exposed");
  }
  for (const [layout, expected] of [
    ["creator", "top"], ["global", "rail"], ["operations", "right"], ["intelligence", "left"]
  ]) {
    await page.locator("#header-layout").selectOption(layout);
    const state = await page.evaluate(() => {
      const sidebar = document.querySelector(".sidebar").getBoundingClientRect();
      const main = document.querySelector(".main").getBoundingClientRect();
      const countGridTracks = value => {
        const repeat = value.trim().match(/^repeat\(\s*(\d+)\s*,/);
        if (repeat) return Number(repeat[1]);
        let depth = 0, tracks = 0, inTrack = false;
        for (const character of value.trim()) {
          if (/\s/.test(character) && depth === 0) {
            if (inTrack) tracks += 1;
            inTrack = false;
            continue;
          }
          if (character === "(") depth += 1;
          else if (character === ")") depth = Math.max(0, depth - 1);
          inTrack = true;
        }
        return tracks + (inTrack ? 1 : 0);
      };
      return {
        theme: document.documentElement.dataset.theme,
        background: getComputedStyle(document.documentElement).getPropertyValue("--bg").trim(),
        panel: getComputedStyle(document.documentElement).getPropertyValue("--panel").trim(),
        accent: getComputedStyle(document.documentElement).getPropertyValue("--accent").trim(),
        metricColumns: countGridTracks(getComputedStyle(document.querySelector("#metrics")).gridTemplateColumns),
        dashboardColumns: countGridTracks(getComputedStyle(document.querySelector("#dashboard-main")).gridTemplateColumns),
        eyebrowColor: getComputedStyle(document.querySelector(".top .eyebrow")).color,
        eyebrowFont: getComputedStyle(document.querySelector(".top .eyebrow")).fontFamily,
        sidebar: { x: sidebar.x, y: sidebar.y, width: sidebar.width, height: sidebar.height },
        main: { x: main.x, y: main.y }
      };
    });
    if (state.theme !== "nexus" || state.background !== "#050811" || state.panel !== "#0b101d" ||
        state.accent !== "#4d8dff" || state.metricColumns !== 4 || state.dashboardColumns !== 2 ||
        state.eyebrowColor !== fixedThemeBaseline.eyebrowColor ||
        state.eyebrowFont !== fixedThemeBaseline.eyebrowFont) {
      throw new Error("Navigation placement changed the approved theme or content hierarchy (" + layout + "): " + JSON.stringify(state));
    }
    if (expected === "top" && !(state.sidebar.y <= 1 && state.main.y > state.sidebar.y + 40)) {
      throw new Error("Top navigation placement did not move the menu above the workspace: " + JSON.stringify(state));
    }
    if (expected === "rail" && !(state.sidebar.width < 110 && state.main.x >= state.sidebar.x + state.sidebar.width)) {
      throw new Error("Compact icon rail placement was not applied: " + JSON.stringify(state));
    }
    if (expected === "right" && !(state.sidebar.x > state.main.x && state.sidebar.x + state.sidebar.width >= 1360)) {
      throw new Error("Right sidebar placement was not applied: " + JSON.stringify(state));
    }
    if (expected === "left" && !(state.sidebar.x <= 1 && state.main.x >= state.sidebar.x + state.sidebar.width)) {
      throw new Error("Left sidebar placement was not applied: " + JSON.stringify(state));
    }
  }
  await radar.locator('[data-map-country="CA"] title').first().waitFor({ state: "attached" });
  await page.locator("#header-layout").selectOption("intelligence");
  const englishLocaleSave = page.waitForResponse(response => response.url().includes("/preferences") && response.request().method() === "PUT");
  await page.locator("#header-locale").selectOption("en");
  await page.waitForFunction(() => window.NEXUS_I18N?.getLocale() === "en");
  const englishLayoutLabels = await page.locator("#header-layout option").allTextContents();
  if (englishLayoutLabels.join("|") !== "A · Intelligence · Left sidebar|B · Creator · Top navigation|C · Global Analytics · Compact icon rail|D · Executive · Right sidebar" ||
      !(await page.locator("#layout-preview-note").innerText()).includes("Full menu in a vertical sidebar")) {
    throw new Error("English locale did not translate navigation placement controls: " + englishLayoutLabels.join("|"));
  }
  await page.evaluate(() => {
    window.__nexusLoadingProbe = Promise.all([
      fetch("/api/__test-loading?delay=280"),
      fetch("/api/__test-loading?delay=720"),
      fetch("https://example.supabase.co/storage/v1/object/sign/mock?delay=560")
    ]);
  });
  const networkLoading = page.locator("#nexus-network-loading");
  await networkLoading.waitFor({ state: "visible" });
  if (!(await networkLoading.innerText()).includes("Loading data…") ||
      (await networkLoading.getAttribute("aria-hidden")) !== "false") {
    throw new Error("English shared network loading indicator did not show translated live status");
  }
  await page.waitForTimeout(360);
  if (!(await networkLoading.isVisible())) {
    throw new Error("Shared network loading indicator disappeared while a concurrent API request was still active");
  }
  await page.evaluate(() => window.__nexusLoadingProbe);
  await networkLoading.waitFor({ state: "hidden" });
  if (!(await page.locator("#studio-dubbing-panel h4").innerText()).includes("Generate multilingual AI dubbing track")) {
    throw new Error("English UI locale did not translate Studio controls");
  }
  if ((await page.locator("#studio-media-bin-search").getAttribute("placeholder")) !== "Search media type or ID" ||
      (await page.locator(".studio-media-bin h4").innerText()) !== "Media bin") {
    throw new Error("English UI locale did not translate media bin controls");
  }
  const canadaMapLabel = await radar.locator('[data-map-country="CA"] title').first().textContent();
  const germanyMapLabel = await radar.locator('[data-map-country="DE"] title').first().textContent();
  if (canadaMapLabel !== "Canada" || germanyMapLabel !== "Germany") {
    throw new Error("English UI locale did not translate map country tooltips");
  }
  const englishIntelligenceText = await radar.innerText();
  if (!englishIntelligenceText.includes("178 country outlines · 46 configured markets")) {
    throw new Error("English UI locale did not translate interpolated map coverage counts");
  }
  if (!englishIntelligenceText.includes("2 markets · 2 sources") || !englishIntelligenceText.includes("0 jobs")) {
    throw new Error("English UI locale did not translate interpolated cross-market and workflow counts");
  }
  const englishPreviewAlt = await page.evaluate(() => {
    const image = document.createElement("img");
    image.alt = "비공개 미디어 미리보기";
    document.body.append(image);
    window.NEXUS_I18N.apply(image);
    const result = image.alt;
    image.remove();
    return result;
  });
  if (englishPreviewAlt !== "Private media preview") throw new Error("English locale did not translate private-media preview alternative text");
  const englishKeyframeLabels = await page.evaluate(() => [
    window.NEXUS_I18N.translate("자동"),
    window.NEXUS_I18N.translate("키프레임 속성"),
    window.NEXUS_I18N.translate("클립 시작 기준 키프레임 시간(ms)"),
    window.NEXUS_I18N.translate("키프레임 값"),
  ]);
  if (englishKeyframeLabels.join("|") !== "Auto|Keyframe property|Keyframe time from clip start (ms)|Keyframe value") {
    throw new Error("English locale did not translate keyframe controls: " + englishKeyframeLabels);
  }
  const englishDynamicLabels = await page.evaluate(() => [
    window.NEXUS_I18N.translate("1차 승인 요청: Future Leak"),
    window.NEXUS_I18N.translate("관측 출처 열기: Google Trends"),
    window.NEXUS_I18N.translate("공통 관측 트렌드 선택: Shared AI Trend"),
    window.NEXUS_I18N.translate("검증된 다국어 주제 선택: Future Leak"),
  ]);
  if (englishDynamicLabels.join("|") !== "Request first-stage approval: Future Leak|Open source observation: Google Trends|Select shared observed trend: Shared AI Trend|Select verified multilingual topic: Future Leak") {
    throw new Error("English UI locale did not translate dynamic trend action labels and accessibility names: " + englishDynamicLabels.join("|"));
  }
  await page.locator("#studio-project-status").evaluate(el => { el.textContent = "작업 준비"; });
  await page.waitForFunction(() => document.querySelector("#studio-project-status")?.textContent === "Preparing job");
  await page.locator("#studio-project-status").evaluate(el => { el.textContent = "예약 시간을 변경했습니다."; });
  await page.waitForFunction(() => document.querySelector("#studio-project-status")?.textContent === "Scheduled time updated.");
  const englishLocaleResponse = await englishLocaleSave;
  if (!englishLocaleResponse.ok() || preferencesSaveBody?.locale !== "en") {
    throw new Error("English UI locale was not persisted to workspace preferences");
  }
  const japaneseLocaleSave = page.waitForResponse(response => response.url().includes("/preferences") && response.request().method() === "PUT");
  await page.locator("#header-locale").selectOption("ja");
  await page.waitForFunction(() => window.NEXUS_I18N?.getLocale() === "ja");
  const japaneseLayoutLabels = await page.locator("#header-layout option").allTextContents();
  if (japaneseLayoutLabels.join("|") !== "A · インテリジェンス · 左サイドバー|B · クリエイター · 上部ナビゲーション|C · グローバル分析 · コンパクトアイコンレール|D · エグゼクティブ · 右サイドバー" ||
      !(await page.locator("#layout-preview-note").innerText()).includes("メニューを縦に表示")) {
    throw new Error("Japanese locale did not translate navigation placement controls: " + japaneseLayoutLabels.join("|"));
  }
  await page.evaluate(() => {
    window.__nexusLoadingProbe = fetch("/api/__test-loading?delay=480");
  });
  const japaneseNetworkLoading = page.locator("#nexus-network-loading");
  await japaneseNetworkLoading.waitFor({ state: "visible" });
  if (!(await japaneseNetworkLoading.innerText()).includes("データを読み込み中…") ||
      (await japaneseNetworkLoading.getAttribute("aria-hidden")) !== "false") {
    throw new Error("Japanese shared network loading indicator did not show translated live status");
  }
  await page.evaluate(() => window.__nexusLoadingProbe);
  await japaneseNetworkLoading.waitFor({ state: "hidden" });
  if (!(await page.locator("#studio-dubbing-panel h4").innerText()).includes("多言語AI吹き替えトラックを生成")) {
    throw new Error("Japanese UI locale did not translate Studio controls");
  }
  if ((await page.locator("#studio-media-bin-search").getAttribute("placeholder")) !== "メディアの種類またはIDを検索" ||
      (await page.locator(".studio-media-bin h4").innerText()) !== "メディアライブラリ") {
    throw new Error("Japanese UI locale did not translate media bin controls");
  }
  const japaneseCanadaLabel = await radar.locator('[data-map-country="CA"] title').first().textContent();
  const japaneseGermanyLabel = await radar.locator('[data-map-country="DE"] title').first().textContent();
  if (japaneseCanadaLabel !== "カナダ" || japaneseGermanyLabel !== "ドイツ") {
    throw new Error("Japanese UI locale did not translate map country tooltips");
  }
  const japaneseIntelligenceText = await radar.innerText();
  if (!japaneseIntelligenceText.includes("178か国の国境 · 収集対象市場 46件")) {
    throw new Error("Japanese UI locale did not translate interpolated map coverage counts");
  }
  if (!japaneseIntelligenceText.includes("2市場 · 2情報源") || !japaneseIntelligenceText.includes("0件のジョブ")) {
    throw new Error("Japanese UI locale did not translate interpolated cross-market and workflow counts");
  }
  const japanesePreviewAlt = await page.evaluate(() => {
    const image = document.createElement("img");
    image.alt = "비공개 미디어 미리보기";
    document.body.append(image);
    window.NEXUS_I18N.apply(image);
    const result = image.alt;
    image.remove();
    return result;
  });
  if (japanesePreviewAlt !== "非公開メディアのプレビュー") throw new Error("Japanese locale did not translate private-media preview alternative text");
  const japaneseKeyframeLabels = await page.evaluate(() => [
    window.NEXUS_I18N.translate("자동"),
    window.NEXUS_I18N.translate("키프레임 속성"),
    window.NEXUS_I18N.translate("클립 시작 기준 키프레임 시간(ms)"),
    window.NEXUS_I18N.translate("키프레임 값"),
  ]);
  if (japaneseKeyframeLabels.join("|") !== "自動|キーフレーム属性|クリップ開始からのキーフレーム時間 (ms)|キーフレーム値") {
    throw new Error("Japanese locale did not translate keyframe controls: " + japaneseKeyframeLabels);
  }
  const japaneseDynamicLabels = await page.evaluate(() => [
    window.NEXUS_I18N.translate("1차 승인 요청: Future Leak"),
    window.NEXUS_I18N.translate("관측 출처 열기: Google Trends"),
    window.NEXUS_I18N.translate("공통 관측 트렌드 선택: Shared AI Trend"),
    window.NEXUS_I18N.translate("검증된 다국어 주제 선택: Future Leak"),
  ]);
  if (japaneseDynamicLabels.join("|") !== "一次承認を申請: Future Leak|出典の観測を開く: Google Trends|共通観測トレンドを選択: Shared AI Trend|検証済み多言語トピックを選択: Future Leak") {
    throw new Error("Japanese UI locale did not translate dynamic trend action labels and accessibility names: " + japaneseDynamicLabels.join("|"));
  }
  await page.locator("#studio-project-status").evaluate(el => { el.textContent = "영상 생성"; });
  await page.waitForFunction(() => document.querySelector("#studio-project-status")?.textContent === "動画生成中");
  await page.locator("#studio-project-status").evaluate(el => { el.textContent = "예약을 취소했습니다."; });
  await page.waitForFunction(() => document.querySelector("#studio-project-status")?.textContent === "スケジュールをキャンセルしました。");
  await japaneseLocaleSave;
  const koreanLocaleSave = page.waitForResponse(response => response.url().includes("/preferences") && response.request().method() === "PUT");
  await page.locator("#header-locale").selectOption("ko");
  await page.waitForFunction(() => window.NEXUS_I18N?.getLocale() === "ko");
  await koreanLocaleSave;
  await page.waitForFunction(() => document.documentElement.dataset.theme === "nexus");
  if (await page.locator("html").getAttribute("data-theme") !== "nexus") {
    throw new Error("Legacy workspace palette preferences were not normalized to the approved NEXUS theme");
  }
  if (preferencesSaveBody?.theme !== "navy" || preferencesSaveBody?.accent !== "#4d8dff" ||
      preferencesSaveBody?.card !== "rounded" || preferencesSaveBody?.density !== "comfortable" ||
      preferencesSaveBody?.font !== "pretendard") {
    throw new Error("Workspace preference persistence did not retain the approved visual tokens: " + JSON.stringify(preferencesSaveBody));
  }
  const finalLayoutLabels = await page.locator("#header-layout option").allTextContents();
  if (finalLayoutLabels.join("|") !== "A · Intelligence · 왼쪽 사이드바|B · Creator · 상단 내비게이션|C · Global Analytics · 컴팩트 아이콘 레일|D · Executive · 오른쪽 사이드바") {
    throw new Error("Korean navigation placement labels were not restored after locale changes: " + finalLayoutLabels.join("|"));
  }
  await radar.locator(".ngi-shell").waitFor({ state: "visible", timeout: 10000 });
  if (await radar.locator(".ngi-trend").count() !== 4) throw new Error("Global Intelligence did not render all four API trend signals");
  if (!(await radar.locator(".ngi-kpis").innerText()).includes("4")) throw new Error("Observed market and signal KPIs did not render");
  if (await radar.locator(".ngi-map-point").count() !== 46 || await radar.locator(".ngi-country-shape").count() < 170) throw new Error("World map must render country boundaries and all 46 configured markets, including unobserved markets");
  const dashboardBox = await radar.boundingBox();
  const mapBox = await radar.locator(".ngi-market-map").boundingBox();
  const crossMarketBox = await radar.locator('[aria-label="국가 간 공통 관측 트렌드"]').boundingBox();
  if (!dashboardBox || !mapBox || mapBox.width < dashboardBox.width * 0.9) throw new Error("PC world map must occupy at least 90% of the Global Intelligence canvas width");
  if (!crossMarketBox || crossMarketBox.y < mapBox.y + mapBox.height - 8) throw new Error("Cross-market details must follow the full-width PC world map");
  if (!(await radar.locator('[aria-label="국가 간 공통 관측 트렌드"]').innerText()).includes("Shared AI Trend")) throw new Error("Cross-market overlap analysis did not render");
  if (!(await radar.locator('[aria-label="카테고리별 신호 분포"]').innerText()).includes("Future Leak")) throw new Error("Category intelligence did not render");
  const observationTimeline = radar.locator(".ngi-timeline");
  if (await observationTimeline.count() !== 1 ||
      !(await observationTimeline.getAttribute("aria-label"))?.includes("날짜별 전체 시장 관측 건수") ||
      !(await observationTimeline.innerText()).includes("실제 관측 이력이 쌓이면")) {
    throw new Error("Localized observation timeline or honest empty-history state did not render");
  }
  if ((await radar.locator('[data-map-country="DE"] title').first().textContent()) !== "독일") throw new Error("Korean UI locale did not translate map country tooltips");

  await radar.locator("[data-open-operations]").click();
  await page.waitForFunction(() => document.querySelector("#view-operations")?.classList.contains("active"));
  if (await page.locator("#approval-policy-state").count() !== 1 ||
      await page.locator("#approval-delegation-form").count() !== 1) {
    throw new Error("Dashboard approval shortcut did not open approval and delegation controls");
  }
  await page.locator('[data-view="dashboard"]').click();
  await page.waitForFunction(() => document.querySelector("#view-dashboard")?.classList.contains("active"));

  await radar.locator(".ngi-market-map").evaluate(el => { window.__nexusMapBeforeCountrySelect = el; });
  await radar.locator('.ngi-country-shape[data-map-country="KR"]').click();
  await radar.locator(".ngi-detail-loading").waitFor({ state: "visible" });
  const marketLoadingText = await radar.locator(".ngi-detail-loading").innerText();
  if (!marketLoadingText.includes("선택 국가 데이터를 불러오는 중")) throw new Error("Selected-market loading feedback did not explain which data is being fetched");
  const mapStayedMountedWhileLoading = await radar.locator(".ngi-market-map").evaluate(el => el === window.__nexusMapBeforeCountrySelect);
  if (!mapStayedMountedWhileLoading) throw new Error("The world map must remain mounted while selected-market data is loading");
  if (!(await radar.locator("[data-map-detail]").getAttribute("aria-busy"))) throw new Error("Selected-market detail must expose its busy state while loading");
  await page.waitForFunction(() => document.querySelector(".ngi-map-detail")?.textContent.includes("Korea AI Creator Trend"));
  const mapStayedMounted = await radar.locator(".ngi-market-map").evaluate(el => el === window.__nexusMapBeforeCountrySelect);
  if (!mapStayedMounted) throw new Error("Selecting a country remounted or navigated away from the world map");
  const selectedCountryDetail = await radar.locator(".ngi-map-detail").innerText();
  if (!selectedCountryDetail.includes("대한민국") || !selectedCountryDetail.includes("Korea AI Creator Trend")) {
    throw new Error("Country selection did not update the right-side market detail panel");
  }
  await radar.locator('[data-cross-topic="Korea AI Creator Trend"]').click();
  await radar.locator('[data-map-propagation-routes] .ngi-propagation-route').waitFor({ state: "attached" });
  const routeEvidenceCount = await radar.locator('[data-map-propagation-routes] .ngi-propagation-route').getAttribute("data-evidence-count");
  if (routeEvidenceCount !== "2") throw new Error("Map did not render the explicit two-evidence KR → US relationship for the selected trend");
  await radar.locator('[data-select="0"]').click();
  await page.waitForFunction(() => document.querySelector("#view-dashboard")?.classList.contains("active"));
  if (!trendApprovalRequestBody || trendApprovalRequestBody.topic !== "Korea AI Creator Trend" ||
      trendApprovalRequestBody.region !== "KR" || trendApprovalRequestBody.source_name !== "Google Trends KR") {
    throw new Error("First-stage trend approval request lost its source provenance");
  }
  if (trendApprovalItems[0]?.status !== "pending" || createJobBody !== null) {
    throw new Error("A pending first-stage trend approval must not enter Studio or create a production job");
  }
  await page.locator('[data-view="operations"]').click();
  await page.waitForFunction(() => document.querySelector("#view-operations")?.classList.contains("active"));
  const firstStageApprove = page.locator('[data-review-trend="55555555-5555-4555-8555-555555555555"][data-decision="approve"]');
  await firstStageApprove.waitFor({ state: "visible" });
  const reviewResponse = page.waitForResponse(response =>
    response.url().includes("/trend-approvals/55555555-5555-4555-8555-555555555555/review") &&
    response.request().method() === "POST"
  );
  await firstStageApprove.click();
  const reviewed = await reviewResponse;
  if (!reviewed.ok() || trendApprovalItems[0]?.status !== "approved") {
    throw new Error("Operations did not complete the separate first-stage trend approval");
  }
  await page.locator('[data-view="dashboard"]').click();
  await page.waitForFunction(() => document.querySelector("#view-dashboard")?.classList.contains("active"));
  await radar.locator('[data-select="0"]').click();
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"));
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
  await page.locator("#studio-media-bin-items [data-bin-asset]").waitFor({ state: "visible", timeout: 10000 });
  if (!studioProjectSaved || studioProjectSaved.revision !== 1) {
    throw new Error("New Studio job did not initialize and persist its revisioned project");
  }
  const privateAssetRow = page.locator("#studio-media-bin-items [data-bin-asset]");
  if (await privateAssetRow.getAttribute("data-bin-asset") !== studioAssetId) {
    throw new Error("Private Studio media bin did not render the workspace-scoped asset");
  }
  await privateAssetRow.locator("[data-bin-preview]").click();
  const privatePreview = page.locator("#studio-media-preview img");
  await privatePreview.waitFor({ state: "visible", timeout: 10000 });
  if (await privatePreview.getAttribute("src") !== "https://example.supabase.co/private-media" ||
      await privatePreview.getAttribute("alt") !== "비공개 미디어 미리보기") {
    throw new Error("Studio media preview did not use its short-lived signed private URL");
  }
  await privateAssetRow.locator("[data-bin-delete]").click();
  await page.waitForFunction(() => document.querySelectorAll("#studio-media-bin-items [data-bin-asset]").length === 0);
  if (studioAssetDeleteCount !== 1 || studioAssets.length !== 0) {
    throw new Error("Studio media-bin deletion did not remove the private asset through the authenticated API");
  }

  await page.locator("#studio-media-file").setInputFiles({
    name: "nexus-private-source.png",
    mimeType: "image/png",
    buffer: uploadedPngBytes
  });
  await page.locator("#studio-media-upload").click();
  const uploadedAssetRow = page.locator("#studio-media-bin-items [data-bin-asset='" + uploadedStudioAssetId + "']");
  await uploadedAssetRow.waitFor({ state: "visible", timeout: 10000 });
  if (studioAssetUploadCount !== 1 || studioProjectSaved?.revision !== 2 ||
      !studioProjectSaved.tracks.some(track => (track.clips || []).some(clip => clip.asset_id === uploadedStudioAssetId))) {
    throw new Error("Studio private upload did not register the asset and persist its timeline clip");
  }
  const tusProbe = await page.evaluate(() => window.__nexusTusProbe);
  const expectedChecksum = createHash("sha256").update(uploadedPngBytes).digest("hex");
  if (studioUploadCompletionBody?.checksum_sha256 !== expectedChecksum ||
      studioUploadCompletionBody?.size_bytes !== uploadedPngBytes.length ||
      tusProbe?.chunkSize !== 6 * 1024 * 1024 ||
      tusProbe?.headers?.["x-signature"] !== "mock-signed-upload-token" ||
      tusProbe?.metadata?.objectName !== workspaceId + "/job-trend-context-1/bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb-source.png") {
    throw new Error("Studio direct TUS upload did not submit the exact file SHA-256, signed ticket, scoped object key, and 6 MiB chunks");
  }

  // Seed a second timeline reference to the same private asset. Removing one
  // clip must not delete the shared object while another clip still uses it.
  const uploadedClip = studioProjectSaved.tracks.flatMap(track => track.clips || [])
    .find(clip => clip.asset_id === uploadedStudioAssetId);
  if (!uploadedClip) throw new Error("Uploaded timeline clip was not available for shared-asset fixture");
  const sharedClipId = "cccccccc-cccc-4ccc-8ccc-cccccccccccc";
  studioProjectSaved.tracks.find(track => (track.clips || []).includes(uploadedClip)).clips.push({
    ...structuredClone(uploadedClip), id: sharedClipId, timeline_start_ms: 1000
  });
  studioProjectSaved.revision += 1;

  // Re-open through Recent Projects and verify both references were restored.
  const reopenButton = page.locator('#studio-jobs [data-studio-project="job-trend-context-1"]');
  await reopenButton.waitFor({ state: "visible", timeout: 10000 });
  await reopenButton.click();
  await page.waitForFunction(() => document.querySelector("#studio-project-status")?.textContent.includes("프로젝트를 불러왔습니다"));
  if (studioProjectSaved?.revision !== 3 ||
      await page.locator("#studio-media-track-rows tr[data-track-id] [data-clip-delete]").count() !== 2) {
    throw new Error("Reopening the Studio project did not restore both references to the shared private asset");
  }
  await uploadedAssetRow.locator("[data-bin-preview]").click();
  await page.locator("#studio-media-preview img").waitFor({ state: "visible", timeout: 10000 });
  const originalClipDelete = page.locator("#studio-media-track-rows tr[data-clip-id='" + uploadedClip.id + "'] [data-clip-delete]");
  const clipCommandResponse = page.waitForResponse(response =>
    response.url().endsWith("/studio-project/commands") &&
    response.request().method() === "POST"
  );
  await originalClipDelete.click();
  const firstClipCommand = await clipCommandResponse;
  if (!firstClipCommand.ok()) throw new Error("First shared timeline clip deletion command was rejected");
  if (studioAssetDeleteCount !== 1 || studioAssets.length !== 1 ||
      studioProjectSaved?.revision !== 4 ||
      studioProjectSaved.tracks.reduce((count, track) => count + (track.clips || []).filter(clip => clip.asset_id === uploadedStudioAssetId).length, 0) !== 1) {
    throw new Error("Deleting one of two timeline references incorrectly removed their shared private asset");
  }
  if (await page.locator("#studio-media-track-rows tr[data-clip-id] [data-clip-delete]").count() < 1 ||
      await page.locator("#studio-media-track-rows tr[data-clip-id='" + sharedClipId + "']").count() !== 1) {
    throw new Error("The remaining shared timeline reference was not retained in the editor");
  }

  const lastClipCommandResponse = page.waitForResponse(response =>
    response.url().endsWith("/studio-project/commands") &&
    response.request().method() === "POST"
  );
  const clipCleanupResponse = page.waitForResponse(response =>
    response.url().includes("/studio-assets/" + uploadedStudioAssetId) &&
    response.request().method() === "DELETE"
  ).catch(() => null);
  await page.locator("#studio-media-track-rows tr[data-clip-id='" + sharedClipId + "'] [data-clip-delete]").click();
  const lastClipCommand = await lastClipCommandResponse;
  if (!lastClipCommand.ok()) throw new Error("Last shared timeline clip deletion command was rejected");
  const remainingSharedReferences = studioProjectSaved.tracks.reduce(
    (count, track) => count + (track.clips || []).filter(clip => clip.asset_id === uploadedStudioAssetId).length, 0
  );
  if (remainingSharedReferences !== 0) {
    throw new Error("Last clip command left unexpected shared asset references: " + remainingSharedReferences);
  }
  const cleanupDeadline = Date.now() + 8000;
  while (studioAssetDeleteCount !== 2 && Date.now() < cleanupDeadline) await page.waitForTimeout(50);
  if (studioAssetDeleteCount !== 2) {
    throw new Error("Final timeline reference was removed but private asset cleanup was not requested: " +
      JSON.stringify(requests.filter(item => item.path.includes("/studio-assets/"))) +
      " | revision=" + studioProjectSaved?.revision + " | deleteCount=" + studioAssetDeleteCount);
  }
  const clipCleanup = await clipCleanupResponse;
  if (!clipCleanup?.ok()) throw new Error("Deleting the last timeline reference did not complete its private media cleanup request");
  await page.locator("#studio-media-bin-refresh").click();
  await page.waitForFunction(() => document.querySelectorAll("#studio-media-bin-items [data-bin-asset]").length === 0);
  if (studioAssetDeleteCount !== 2 || studioAssets.length !== 0 ||
      studioProjectSaved?.revision !== 5 ||
      studioProjectSaved.tracks.some(track => (track.clips || []).some(clip => clip.asset_id === uploadedStudioAssetId))) {
    throw new Error("Deleting the last timeline clip did not clean up its private media object and revisioned project");
  }

  // A pending revisioned save must make the editor inert and reject any second edit
  // until the server returns the committed revision.
  await page.locator("#studio-cue-add").click();
  const cuesBeforePendingSave = await page.locator("#studio-cue-rows tr[data-cue-id]").count();
  holdNextStudioProjectSave = true;
  const pendingProjectSaveResponse = page.waitForResponse(response =>
    response.url().endsWith("/studio-project") && response.request().method() === "PUT"
  );
  await page.locator("#studio-project-save").click();
  await studioProjectSaveStarted;
  const pendingWriteState = await page.locator("#studio-timeline-panel").evaluate(panel => ({
    inert: panel.inert,
    busy: panel.getAttribute("aria-busy")
  }));
  if (!pendingWriteState.inert || pendingWriteState.busy !== "true") {
    throw new Error("Studio editor remained interactive while a revisioned project save was pending: " + JSON.stringify(pendingWriteState));
  }
  await page.evaluate(() => document.querySelector("#studio-cue-add")?.dispatchEvent(new MouseEvent("click", { bubbles: true })));
  const cuesDuringPendingSave = await page.locator("#studio-cue-rows tr[data-cue-id]").count();
  if (cuesDuringPendingSave !== cuesBeforePendingSave) {
    throw new Error("A second cue edit mutated the in-memory project before the save revision returned");
  }
  if (typeof releaseStudioProjectSave !== "function") throw new Error("Pending Studio save release hook was not installed");
  releaseStudioProjectSave();
  const pendingSaveResponse = await pendingProjectSaveResponse;
  if (!pendingSaveResponse.ok()) throw new Error("Revisioned Studio project save failed after editor lock release");
  await page.waitForFunction(() => {
    const panel = document.querySelector("#studio-timeline-panel");
    return panel && !panel.inert && !panel.hasAttribute("aria-busy") &&
      document.querySelector("#studio-project-revision")?.textContent.includes("REV 6");
  });
  if (studioProjectSaved?.revision !== 6) {
    throw new Error("Studio editor did not resume with the committed revision after save completion");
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
      const mediaBin = document.querySelector(".studio-media-bin");
      const keyframeControls = document.querySelector(".studio-keyframe-controls");
      const rects = [form, planner, editor, mediaBin, keyframeControls].filter(Boolean).map(node => {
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
  await page.locator('[data-view="settings"]').click();
  await page.waitForFunction(() => document.querySelector("#view-settings")?.classList.contains("active"));
  await page.locator("#connect-youtube").waitFor({ state: "visible" });
  await page.waitForFunction(() => document.querySelectorAll("#social-platforms article").length === 1);
  if (await page.locator("#connect-tiktok").isVisible()) throw new Error("TikTok connection UI must remain hidden until provider approval");
  if (await page.locator("#social-platforms").innerText().then(text => /TikTok/i.test(text)) ||
      await page.locator("#connections").innerText().then(text => /TikTok/i.test(text)) ||
      await page.locator("#social-channels").innerText().then(text => /TikTok/i.test(text)) ||
      await page.locator("#publishing-channels").innerText().then(text => /TikTok/i.test(text)) ||
      await page.locator("#platform-targets").innerText().then(text => /TikTok/i.test(text)) ||
      await page.locator("#channel option").count() !== 1) {
    throw new Error("A dormant TikTok account or channel leaked into the YouTube-only workspace surface");
  }
  if (!(await page.locator("#tiktok-inbox-panel").isHidden())) throw new Error("TikTok Creator Inbox must remain hidden");
  await page.locator("#connect-youtube").click();
  await page.waitForURL("https://accounts.google.com/**");
  if (youtubeConnectRequestCount !== 1) throw new Error("YouTube account connect did not call the authenticated OAuth start endpoint");
  if (!requests.some(item => item.path.endsWith("/trends")) || !requests.some(item => item.path.endsWith("/voice-preview"))) {
    throw new Error("Market or voice preview did not call its authenticated backend endpoint");
  }
  process.stdout.write(JSON.stringify({ result: "passed", marketCountries: 4, responsiveViewports: viewportChecks, trendToStudio: "passed", liveStoryboard: "passed", voicePreviewApi: "passed", privateMediaLifecycle: "passed", privateMediaUpload: "passed", youtubeOAuthStart: "passed", tiktokConnectionHidden: "passed", mobileMarketLayout: "passed" }, null, 2));
} finally {
  await browser.close();
}
