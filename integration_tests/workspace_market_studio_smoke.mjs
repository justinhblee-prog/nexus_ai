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
const studioAssetId = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";
const uploadedStudioAssetId = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
let studioAssetUploadCount = 0;
let studioAssets = [{
  asset_id: studioAssetId, asset_kind: "image", media_type: "image/png", size_bytes: 68
}];
let studioProjectSaved = null;
let studioAssetDeleteCount = 0;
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
    if (path === "/api/hosted/session") return json({ authenticated: true, user: { user_id: "11111111-1111-4111-8111-111111111111" } });
    if (path === "/api/hosted/workspaces") return json({ items: [{ workspace_id: workspaceId, workspace_name: "NEXUS QA", member_role: "owner" }] });
    if (path.endsWith("/overview")) return json({ job_count: 0, queued_count: 0, review_pending_count: 0, published_count: 0, active_channel_count: 1, worker_activation: { render: false, upload: false, trends: false, account_deletion: false }, worker_health: "not_observed" });
    if (path.endsWith("/channels")) return json({ items: [{ channel_id: "33333333-3333-4333-8333-333333333333", platform: "youtube", display_name: "NEXUS QA Channel", is_active: true }] });
    if (path.endsWith("/jobs") && request.method() === "POST") {
      createJobBody = request.postDataJSON();
      return json({ job: { job_id: "job-trend-context-1", stage: "queued" }, idempotent_replay: false });
    }
    if (path.endsWith("/studio-project") && request.method() === "GET") return json({ project: studioProjectSaved ? structuredClone(studioProjectSaved) : null });
    if (path.endsWith("/studio-project") && request.method() === "PUT") {
      const body = request.postDataJSON();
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
    if (path.endsWith("/studio-assets") && request.method() === "POST") {
      studioAssetUploadCount += 1;
      const asset = {
        asset_id: uploadedStudioAssetId, asset_kind: "image", media_type: "image/png", size_bytes: 68
      };
      studioAssets.push(asset);
      return json({ asset });
    }
    if (path.endsWith("/signed-url")) return json({
      url: "https://example.supabase.co/private-media", media_type: "image/png", expires_in: 300
    });
    if (path.includes("/studio-assets/") && request.method() === "DELETE") {
      studioAssetDeleteCount += 1;
      studioAssets = studioAssets.filter(asset => asset.asset_id !== path.split("/").at(-1));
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
  /* Expert panels live in the collapsed detail drawer since the 2026-12-17 pass. */
  const openDetailDrawer = async () => {
    for (let attempt = 0; attempt < 6; attempt++) {
      if (await page.evaluate(() => document.querySelector("[data-intel-drawer]")?.open) === true) {
        await page.waitForTimeout(150);
        return;
      }
      await page.locator(".ngi-intel-summary").first().click({ timeout: 5000 }).catch(() => {});
      await page.waitForTimeout(250);
    }
    if (await page.evaluate(() => document.querySelector("[data-intel-drawer]")?.open) !== true) {
      throw new Error("The intelligence detail drawer did not open");
    }
  };
  await page.waitForFunction(() => window.NEXUS_I18N?.getLocale() === "ko");
  await radar.locator('[data-map-country="CA"] title').first().waitFor({ state: "attached" });
  const englishLocaleSave = page.waitForResponse(response => response.url().includes("/preferences") && response.request().method() === "PUT");
  await page.locator("#header-locale").selectOption("en");
  await page.waitForFunction(() => window.NEXUS_I18N?.getLocale() === "en");
  await page.evaluate(() => {
    window.__nexusLoadingProbe = Promise.all([
      fetch("/api/__test-loading?delay=280"),
      fetch("/api/__test-loading?delay=720"),
      fetch("https://example.supabase.co/storage/v1/object/sign/mock?delay=560")
    ]);
  });
  /* The full-screen loading overlay is retired (2026-12-18 artwork pass): concurrent API
     traffic reports through the small header badge only and never covers the workspace. */
  await page.waitForTimeout(360);
  const overlayDuringLoad = await page.evaluate(() => {
    const node = document.querySelector("#nexus-network-loading");
    return Boolean(node) && !node.hidden && getComputedStyle(node).display !== "none";
  });
  if (overlayDuringLoad) {
    throw new Error("The retired full-screen loading overlay reappeared during concurrent API requests");
  }
  await page.evaluate(() => window.__nexusLoadingProbe);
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
  const englishIntelligenceText = await radar.evaluate(node => node.textContent);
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
  await page.evaluate(() => {
    window.__nexusLoadingProbe = fetch("/api/__test-loading?delay=480");
  });
  /* Same retired-overlay contract in the Japanese locale. */
  await page.waitForTimeout(240);
  const japaneseOverlay = await page.evaluate(() => {
    const node = document.querySelector("#nexus-network-loading");
    return Boolean(node) && !node.hidden && getComputedStyle(node).display !== "none";
  });
  if (japaneseOverlay) throw new Error("The retired loading overlay appeared in the Japanese locale");
  await page.evaluate(() => window.__nexusLoadingProbe);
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
  const japaneseIntelligenceText = await radar.evaluate(node => node.textContent);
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
  if (await page.locator("html").getAttribute("data-theme") !== "nexus") throw new Error("Workspace did not keep the fixed NEXUS theme");
  if (await page.locator("#header-theme").count() !== 0 || await page.locator("#accent-preset").count() !== 1) throw new Error("Workspace must expose the accent preset selector instead of the retired header theme switcher");
  if (preferencesSaveBody?.theme !== "navy" || preferencesSaveBody?.accent !== "#4d8dff") throw new Error("Fixed NEXUS theme and accent were not persisted to workspace preferences: " + JSON.stringify(preferencesSaveBody));
  await radar.locator(".ngi-shell").waitFor({ state: "visible", timeout: 10000 });
  if (await page.evaluate(() => document.querySelector("[data-intel-drawer]")?.open) !== false) {
    throw new Error("The intelligence detail drawer did not start collapsed");
  }
  await openDetailDrawer();
  if (await radar.locator(".ngi-trend").count() !== 4) throw new Error("Global Intelligence did not render all four API trend signals");
  if (!(await radar.locator(".ngi-kpis").innerText()).includes("4")) throw new Error("Observed market and signal KPIs did not render");
  if (await radar.locator(".ngi-map-point").count() !== 46 || await radar.locator(".ngi-country-shape").count() < 170) throw new Error("World map must render country boundaries and all 46 configured markets, including unobserved markets");
  const dashboardBox = await radar.boundingBox();
  const mapBox = await radar.locator(".ngi-market-map").boundingBox();
  const crossMarketBox = await radar.locator('[aria-label="국가 간 공통 관측 트렌드"]').boundingBox();
  /* 2026-12-19 right-panel pass: the map card + wide market panel use the full
     command row; the Pipeline Overview lives inside the right panel as a compact bar. */
  const pipelineOverviewBox = await radar.locator(".ngi-pipeline-overview").boundingBox();
  if (!dashboardBox || !mapBox || mapBox.width < dashboardBox.width * 0.85) throw new Error("PC world map card must use the full Global Intelligence canvas width");
  if (!pipelineOverviewBox) throw new Error("The Pipeline Overview bar is missing inside the right panel");
  if (pipelineOverviewBox.x < mapBox.x + mapBox.width * 0.5 || pipelineOverviewBox.x + pipelineOverviewBox.width > mapBox.x + mapBox.width + 4) {
    throw new Error("The Pipeline Overview bar must sit inside the wide right panel of the map card: " + JSON.stringify({ pipelineOverviewBox, mapBox }));
  }
  if (pipelineOverviewBox.height > 80) throw new Error("Empty Pipeline Overview must collapse to a compact bar: " + JSON.stringify(pipelineOverviewBox));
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
  /* The KR silhouette sits under the sticky header and the dot-map hub marker in some
     1440 layouts; scroll the map into view and dispatch the click on the country shape so
     the root delegated [data-map-country] handler still drives the real selection flow. */
  await radar.locator(".ngi-market-map").scrollIntoViewIfNeeded();
  await radar.locator('.ngi-country-shape[data-map-country="KR"]').first().dispatchEvent("click");
  await page.waitForFunction(() => document.querySelector(".ngi-map-detail")?.textContent.includes("Korea AI Creator Trend"));
  if (await radar.locator(".ngi-detail-loading").count() !== 0) throw new Error("Country selection must render from the loaded snapshot without a loading box");
  if (await radar.locator("[data-map-detail]").getAttribute("aria-busy")) throw new Error("Country selection must not mark the detail busy while re-fetching");
  const mapStayedMounted = await radar.locator(".ngi-market-map").evaluate(el => el === window.__nexusMapBeforeCountrySelect);
  if (!mapStayedMounted) throw new Error("Selecting a country remounted or navigated away from the world map");
  const selectedCountryDetail = await radar.locator(".ngi-map-detail").innerText();
  if (!selectedCountryDetail.includes("대한민국") || !selectedCountryDetail.includes("Korea AI Creator Trend")) {
    throw new Error("Country selection did not update the right-side market detail panel");
  }
  await openDetailDrawer();
  await radar.locator('[data-cross-topic="Korea AI Creator Trend"]').click();
  await radar.locator('[data-map-propagation-routes] .ngi-propagation-route').waitFor({ state: "attached" });
  const routeEvidenceCount = await radar.locator('[data-map-propagation-routes] .ngi-propagation-route').getAttribute("data-evidence-count");
  if (routeEvidenceCount !== "2") throw new Error("Map did not render the explicit two-evidence KR → US relationship for the selected trend");
  await page.locator("#nexus-network-loading").waitFor({ state: "hidden" }).catch(() => {});
  await page.waitForTimeout(400);
  await openDetailDrawer();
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
  await openDetailDrawer();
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
    buffer: Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/9XcAAAAASUVORK5CYII=", "base64")
  });
  await page.locator("#studio-media-upload").click();
  const uploadedAssetRow = page.locator("#studio-media-bin-items [data-bin-asset='" + uploadedStudioAssetId + "']");
  await uploadedAssetRow.waitFor({ state: "visible", timeout: 10000 });
  if (studioAssetUploadCount !== 1 || studioProjectSaved?.revision !== 2 ||
      !studioProjectSaved.tracks.some(track => (track.clips || []).some(clip => clip.asset_id === uploadedStudioAssetId))) {
    throw new Error("Studio private upload did not register the asset and persist its timeline clip");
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
  );
  await page.locator("#studio-media-track-rows tr[data-clip-id='" + sharedClipId + "'] [data-clip-delete]").click();
  const lastClipCommand = await lastClipCommandResponse;
  if (!lastClipCommand.ok()) throw new Error("Last shared timeline clip deletion command was rejected");
  const remainingSharedReferences = studioProjectSaved.tracks.reduce(
    (count, track) => count + (track.clips || []).filter(clip => clip.asset_id === uploadedStudioAssetId).length, 0
  );
  if (remainingSharedReferences !== 0) {
    throw new Error("Last clip command left unexpected shared asset references: " + remainingSharedReferences);
  }
  const clipCleanup = await clipCleanupResponse.catch(() => null);
  if (!clipCleanup || !clipCleanup.ok() || studioAssetDeleteCount < 2) {
    throw new Error("Final timeline reference was removed but private asset cleanup was not requested: " +
      JSON.stringify(requests.filter(item => item.path.includes("/studio-assets/"))) +
      " | revision=" + studioProjectSaved?.revision);
  }
  await page.locator("#studio-media-bin-refresh").click();
  await page.waitForFunction(() => document.querySelectorAll("#studio-media-bin-items [data-bin-asset]").length === 0);
  if (studioAssetDeleteCount < 2 || studioAssets.length !== 0 ||
      studioProjectSaved?.revision !== 5 ||
      studioProjectSaved.tracks.some(track => (track.clips || []).some(clip => clip.asset_id === uploadedStudioAssetId))) {
    throw new Error("Deleting the last timeline clip did not clean up its private media object and revisioned project");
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
  // 2026-12-17 release brief: four selectable themes, five core menus, the
  // AI Studio bridge and the Naver Blog SEO package must work on the same page.
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.locator('[data-view="dashboard"]').click();
  await page.waitForFunction(() => document.querySelector("#view-dashboard")?.classList.contains("active"));
  const coreMenus = await page.$$eval(".nav [data-menu]", nodes => nodes.map(node => node.dataset.menu));
  if (coreMenus.join(",") !== "intelligence,studio,approve,insights,setup") {
    throw new Error("Workspace did not expose the five core menus in work order: " + coreMenus.join(","));
  }
  const navDestinations = await page.$$eval(".nav [data-view]", nodes => nodes.map(node => node.dataset.view));
  if (navDestinations.length !== 8) throw new Error("Workspace navigation lost a legacy destination: " + navDestinations.join(","));
  const themeNames = await page.$$eval("[data-theme-choice]", nodes => nodes.map(node => node.dataset.themeChoice));
  if (themeNames.join(",") !== "modern-dark,clean-light,warm-amber,deep-blue") {
    throw new Error("Theme selector does not expose the four requested themes: " + themeNames.join(","));
  }
  for (const [theme, background, accent] of [
    ["modern-dark", "#121417", "#34d399"],
    ["clean-light", "#f8fafc", "#4f46e5"],
    ["warm-amber", "#1b1917", "#f0b23f"],
    ["deep-blue", "#050811", "#4d8dff"]
  ]) {
    await page.locator('[data-theme-choice="' + theme + '"]').click();
    await page.waitForFunction(value => document.documentElement.dataset.nexusTheme === value, theme);
    const applied = await page.evaluate(() => ({
      surface: getComputedStyle(document.documentElement).getPropertyValue("--bg").trim(),
      accent: getComputedStyle(document.documentElement).getPropertyValue("--accent").trim(),
      stored: window.localStorage.getItem("nexus-theme")
    }));
    if (applied.surface !== background || applied.accent.toLowerCase() !== accent || applied.stored !== theme) {
      throw new Error("Theme " + theme + " did not apply and persist: " + JSON.stringify(applied));
    }
  }
  await page.locator('[data-theme-choice="modern-dark"]').click();
  for (const [menu, view] of [["studio", "view-studio"], ["approve", "view-review"], ["insights", "view-analytics"], ["setup", "view-settings"], ["intelligence", "view-dashboard"]]) {
    await page.locator('.nav [data-menu="' + menu + '"]').click();
    await page.waitForFunction(target => document.querySelector("#" + target)?.classList.contains("active"), view);
    const groupState = await page.locator('.nav [data-menu="' + menu + '"]').evaluate(node => node.classList.contains("is-group-active"));
    if (!groupState) throw new Error("Core menu did not stay highlighted: " + menu);
  }
  // AI Studio bridge: an unreachable server degrades to the sample preview without errors.
  await page.route("http://127.0.0.1:8000/**", route => route.abort());
  // The default AI Studio target is the hosted Render API; abort it too so this offline-fallback check never waits on the public network.
  await page.route("https://ai-studio-api-qokk.onrender.com/**", route => route.abort());
  await page.locator('.nav [data-menu="studio"]').click();
  await page.locator("#ai-studio-workspace").fill("nexus-studio");
  await page.locator("#ai-studio-load").click();
  await page.waitForFunction(() => document.querySelectorAll("#ai-studio-assets .ai-studio-sample-tag").length === 3, null, { timeout: 20000 });
  if (!(await page.locator("#ai-studio-status").innerText()).includes("샘플")) {
    throw new Error("AI Studio offline fallback did not explain the sample preview");
  }
  // Naver Blog SEO package from the studio material.
  await page.locator("#topic").fill("AI 크리에이터 트렌드");
  await page.locator("#studio-title").fill("AI 크리에이터 트렌드 정리");
  await page.locator("#studio-script").fill("Hook\nAI 크리에이터 시장이 빠르게 커지고 있습니다.\n\nBody\n국내외 크리에이터가 같은 도구를 씁니다. 편집 자동화가 핵심입니다.");
  await page.locator("#studio-scenes").fill("장면 1 · 오프닝 / 시장 그래프\n장면 2 · 핵심 설명 / 편집 자동화 화면");
  await page.locator('[data-studio-format-choice="blog"]').click();
  await page.waitForFunction(() => document.querySelector("#view-studio")?.dataset.studioMode === "blog", null, { timeout: 5000 });
  await page.locator("#naver-blog-generate").click();
  await page.waitForFunction(() => document.querySelectorAll("#naver-blog-result .naver-title").length >= 3);
  const naverState = await page.evaluate(() => ({
    titles: [...document.querySelectorAll("#naver-blog-result .naver-title b")].map(node => node.textContent.trim()),
    hashtags: document.querySelectorAll("#naver-blog-result .naver-hashtag").length,
    sections: document.querySelectorAll("#naver-blog-result .naver-section").length,
    exportTitles: document.querySelectorAll("#naver-blog-export-result .naver-title").length
  }));
  if (naverState.titles.some(title => Array.from(title).length > 32) || naverState.hashtags < 10 || naverState.hashtags > 15 ||
      naverState.sections < 3 || naverState.exportTitles < 3) {
    throw new Error("Naver Blog SEO package is incomplete: " + JSON.stringify(naverState));
  }
  // 2026-12-18 completion pass: Studio NLE timeline + Jarvis dot-arc command map.
  await page.locator("#studio-title").fill("AI 크리에이터 트렌드 정리");
  await page.locator('[data-studio-format-choice="shorts"]').click();
  await page.waitForFunction(() => document.querySelector("#view-studio")?.dataset.studioMode === "shorts", null, { timeout: 5000 });
  await page.locator("#nle-ai-draft").click();
  await page.waitForFunction(() => {
    const timeline = document.getElementById("studio-nle-editor")?.__nexusNleHandle?.getTimeline?.();
    return Boolean(timeline) && timeline.tracks.every(track => track.clips.length > 0);
  }, null, { timeout: 10000 });
  const nleDraft = await page.evaluate(() => {
    const state = document.getElementById("studio-nle-editor").__nexusNleHandle.getState();
    return {
      tracks: state.timeline.tracks.map(track => track.kind + ":" + track.clips.length),
      timecode: document.getElementById("nle-timecode").textContent,
      lanes: [...document.querySelectorAll("#nle-tl-tracks .nle-lane")].map(node => node.dataset.nleLane)
    };
  });
  if (nleDraft.tracks.join(",") !== "video:2,audio:2,caption:3" || nleDraft.lanes.join(",") !== "video,audio,caption" || nleDraft.timecode !== "00:00.0 / 00:30.0") {
    throw new Error("Studio NLE AI draft timeline is incomplete: " + JSON.stringify(nleDraft));
  }
  await page.setViewportSize({ width: 900, height: 1100 });
  await page.waitForTimeout(400);
  const nleFold = await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, width: innerWidth, monitor: Math.round(document.getElementById("nle-preview-canvas").getBoundingClientRect().width) }));
  if (nleFold.scrollWidth > nleFold.width + 2 || nleFold.monitor < 100) throw new Error("Studio NLE overflowed at 900px: " + JSON.stringify(nleFold));
  await page.setViewportSize({ width: 1440, height: 900 });

  await page.locator('[data-view="dashboard"]').click();
  await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-map-point").length > 0, null, { timeout: 15000 });
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root .ngi-dot-map")?.__nexusMapHandle, null, { timeout: 15000 });
  const dotMap = await page.evaluate(() => {
    const canvas = document.querySelector("#global-intelligence-root .ngi-dot-map");
    const state = canvas.__nexusMapHandle.getState();
    return { dots: state.dotCount, ambient: state.ambientArcs.length, kpi: document.querySelectorAll("#global-intelligence-root .ngi-kpi-sparkline").length, shapes: document.querySelectorAll("#global-intelligence-root .ngi-country-shape").length };
  });
  if (dotMap.dots < 2500 || dotMap.shapes < 170 || dotMap.kpi !== 4 || dotMap.ambient < 1) throw new Error("Jarvis dot-arc command map is incomplete: " + JSON.stringify(dotMap));
  await page.setViewportSize({ width: 900, height: 1100 });
  await page.waitForTimeout(500);
  const mapFold = await page.evaluate(() => { const canvas = document.querySelector("#global-intelligence-root .ngi-dot-map"); return { scrollWidth: document.documentElement.scrollWidth, width: innerWidth, dots: canvas.__nexusMapHandle.getState().dotCount, canvasWidth: Math.round(canvas.getBoundingClientRect().width) }; });
  if (mapFold.scrollWidth > mapFold.width + 2 || mapFold.dots < 2500 || mapFold.canvasWidth < 150) throw new Error("Jarvis dot-arc map broke the Fold7 900px layout: " + JSON.stringify(mapFold));

  if (!requests.some(item => item.path.endsWith("/trends")) || !requests.some(item => item.path.endsWith("/voice-preview"))) {
    throw new Error("Market or voice preview did not call its authenticated backend endpoint");
  }
  process.stdout.write(JSON.stringify({ result: "passed", marketCountries: 4, responsiveViewports: viewportChecks, trendToStudio: "passed", liveStoryboard: "passed", voicePreviewApi: "passed", privateMediaLifecycle: "passed", privateMediaUpload: "passed", mobileMarketLayout: "passed", coreMenus: coreMenus.join(","), themes: themeNames, aiStudioOfflineFallback: "passed", naverBlogPackage: naverState }, null, 2));
} finally {
  await browser.close();
}
