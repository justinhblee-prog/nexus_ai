import { chromium } from "playwright";

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1365, height: 900 } });
const workspaceId = "wsp_22222222-2222-4222-8222-222222222222";
const approvalRequests = [];
const jobRequests = [];
const newsEvidenceRequests = [];
const naverRequests = [];
let intelligenceFetches = 0;
let failDelayedUSIntelligence = false;
let failNextKRIntelligence = false;
let delayKRIntelligence = false;
const intelligence = {
  as_of: "2026-12-03T00:00:00Z",
  total: 2,
  regions: [{ country_code: "KR", trend_count: 2 }],
  country_coverage: [{ country_code: "KR", trend_count: 2 }],
  gdelt_evidence_enabled: true,
  naver_datalab_enabled: true,
  cross_market_topics: [{
    topic: "NEXUS Global Radar Signal 인공지능",
    market_count: 2,
    source_count: 3,
    regions: ["KR", "US"],
    market_evidence: [
      { evidence_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", region: "KR", recorded_at: "2026-12-03T00:00:00Z", timestamp_basis: "source_observed_at", source_name: "Google Trends KR", source_url: "https://trends.google.com/trending?geo=KR" },
      { evidence_id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", region: "US", recorded_at: "2026-12-03T01:00:00Z", timestamp_basis: "source_observed_at", source_name: "Google Trends US", source_url: "https://trends.google.com/trending?geo=US" }
    ],
    relationships: [
      { from_market: "KR", to_market: "US", kind: "source_link", status: "observed_relationship", evidence_ids: ["aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"], evidence_url: "https://example.test/kr-us-source-link" },
      { from_market: "KR", to_market: "US", kind: "documented_association", status: "observed_relationship", evidence_ids: ["aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"], evidence_url: "https://example.test/kr-us-association" }
    ]
  }],
  relationships: [
    { from_market: "KR", to_market: "US", kind: "source_link", status: "observed_relationship", evidence_ids: ["aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"], evidence_url: "https://example.test/kr-us-source-link" },
    { from_market: "KR", to_market: "US", kind: "documented_association", status: "observed_relationship", evidence_ids: ["aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"], evidence_url: "https://example.test/kr-us-association" }
  ],
  trends: [
    {
      topic: "NEXUS Global Radar Signal 인공지능",
      country_code: "KR",
      category: "technology",
      source: "Google Trends KR",
      source_url: "https://trends.google.com/trending?geo=KR",
      source_score: 81,
      source_score_label: "Google Trends index",
      source_rank: 1,
      source_status: "success",
      stale: false,
      velocity_pct: null,
      observed_at: "2026-12-03T00:00:00Z"
    },
    {
      topic: "ORBITALMANGO unknown source must stay out of current map metrics",
      country_code: "KR",
      category: "technology",
      source: "Unknown health provider",
      source_status: "unknown",
      stale: false,
      source_score: 99,
      source_rank: 1
    },
    {
      topic: "SILVERPINE failed source must stay out of current map metrics",
      country_code: "KR",
      category: "technology",
      source: "Failed health provider",
      source_status: "failed",
      stale: false,
      source_score: 98,
      source_rank: 2
    },
    {
      topic: "COPPERBADGER stale success must stay out of current map metrics",
      country_code: "KR",
      category: "technology",
      source: "Stale health provider",
      source_status: "success",
      stale: true,
      source_score: 97,
      source_rank: 3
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
    if (path.endsWith("/overview")) return json({ job_count: 0, queued_count: 0, review_pending_count: 0, published_count: 0, active_channel_count: 1, worker_activation: { render: false, upload: false, trends: false, account_deletion: false }, worker_health: "not_observed" });
    if (path.endsWith("/channels")) return json({ items: [{ channel_id: "33333333-3333-4333-8333-333333333333", platform: "youtube", display_name: "NEXUS QA Channel", is_active: true }] });
    if (path.endsWith("/jobs") && request.method() === "POST") {
      jobRequests.push(request.postDataJSON());
      return json({ job: { job_id: "unexpected-job" }, idempotent_replay: false });
    }
    if (path.endsWith("/jobs")) return json({ items: [] });
    if (path.endsWith("/topic-queue")) return json({ items: [] });
    if (path.endsWith("/trends")) return json({ items: [] });
    if (path.endsWith("/naver-datalab") && request.method() === "POST") {
      naverRequests.push(request.postDataJSON());
      return json({
        provider: "NAVER DataLab Search Trend",
        storage_policy: "ephemeral_only_no_persistence_or_cache",
        results: [{ title: "NEXUS Global Radar Signal 인공지능", keywords: ["NEXUS Global Radar Signal 인공지능"], data: [
          { period: "2026-12-01", ratio: 42 }, { period: "2026-12-02", ratio: 100 }
        ] }]
      });
    }
    if (path.endsWith("/news-evidence")) {
      newsEvidenceRequests.push({ url: request.url(), authorization: request.headers().authorization });
      return json({ provider: "GDELT DOC 2.0", persisted: false, causal_propagation_claimed: false, items: [{ title: "AI agents expand across markets", source_country: "United States", language: "English", seen_at: "20261213T120000Z", source_url: "https://example.test/ai-agents-story" }] });
    }
    if (path.endsWith("/intelligence")) {
      intelligenceFetches += 1;
      if (url.searchParams.get("region") === "US") {
        await new Promise(resolve => setTimeout(resolve, 300));
        if (failDelayedUSIntelligence) return route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ detail: "simulated stale request failure" }) });
      }
      if (url.searchParams.get("region") === "KR" && failNextKRIntelligence) {
        failNextKRIntelligence = false;
        return route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ detail: "simulated selected-country failure" }) });
      }
      if (url.searchParams.get("region") === "KR" && delayKRIntelligence) await new Promise(resolve => setTimeout(resolve, 500));
      return json(intelligence);
    }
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
  /* The expert panels live in the collapsed detail drawer since the 2026-12-17 pass. */
  const openDetailDrawer = async () => {
    const drawer = page.locator("[data-intel-drawer]");
    if (!(await drawer.count())) throw new Error("Dashboard lost its intelligence detail drawer");
    if (await drawer.evaluate(node => node.open)) return;
    await page.locator("[data-intel-toggle]").click();
    await page.waitForFunction(() => document.querySelector("[data-intel-drawer]")?.open === true);
  };
  await radar.locator(".ngi-trend").first().waitFor({ state: "attached", timeout: 15000 });
  if (!(await radar.evaluate(node => node.textContent)).includes("NEXUS Global Radar Signal 인공지능")) throw new Error("Global Intelligence API signal did not render");
  const kpisBeforeMap = await radar.locator(".ngi-kpis").evaluate(node =>
    Boolean(node.compareDocumentPosition(document.querySelector(".ngi-market-map")) & Node.DOCUMENT_POSITION_FOLLOWING)
  );
  if (!kpisBeforeMap) throw new Error("The four KPI tiles must be the first dashboard row, directly above the map");
  const firstScreen = await radar.evaluate(node => {
    const kpis = node.querySelector(".ngi-kpis")?.getBoundingClientRect();
    const map = node.querySelector(".ngi-market-map")?.getBoundingClientRect();
    return { kpisTop: Math.round(kpis?.top || 0), mapTop: Math.round(map?.top || 0), mapBottom: Math.round(map?.bottom || 0), viewport: window.innerHeight };
  });
  if (firstScreen.kpisTop > 420) throw new Error("The KPI row was pushed off the first screen: " + JSON.stringify(firstScreen));
  if (firstScreen.mapTop < firstScreen.kpisTop) throw new Error("The map is painted above the KPI row");
  const timelineInsideDrawer = await page.evaluate(() => Boolean(document.querySelector("#global-intelligence-root [data-intel-drawer] .ngi-timeline")));
  if (!timelineInsideDrawer) throw new Error("The observation timeline must move into the collapsed detail drawer so the map keeps the first screen");
  if (await page.evaluate(() => document.querySelector("[data-intel-drawer]")?.open) !== false) {
    throw new Error("The intelligence detail drawer must start collapsed so the map keeps the first screen");
  }
  await openDetailDrawer();
  const mapWords = radar.locator(".ngi-map-word");
  if (!(await mapWords.count())) throw new Error("Global trend word cloud did not render from collected trend records");
  const renderedMapWords = (await mapWords.allTextContents()).join(" ").toLocaleUpperCase("en");
  const renderedMarketWords = (await radar.locator(".ngi-market-word").allTextContents()).join(" ").toLocaleUpperCase("en");
  if (!renderedMarketWords.includes("RADAR")) throw new Error("Fresh successful source signal disappeared from the market word cloud");
  for (const excludedSignalToken of ["ORBITALMANGO", "SILVERPINE", "COPPERBADGER"]) {
    if (renderedMapWords.includes(excludedSignalToken)) {
      throw new Error("Unknown, failed, or stale source-health row leaked into global map metrics: " + excludedSignalToken);
    }
    if (renderedMarketWords.includes(excludedSignalToken)) {
      throw new Error("Unknown, failed, or stale source-health row leaked into market word cloud: " + excludedSignalToken);
    }
  }
  await radar.locator(".ngi-world-map").evaluate(node => { node.dataset.smokeIdentity = "preserve-world-map"; });
  const selectedWordButton = radar.locator(".ngi-market-word").first();
  const selectedWord = await selectedWordButton.getAttribute("data-map-word");
  await selectedWordButton.click();
  if (!(await radar.locator("[data-word-insight]").innerText()).includes(selectedWord)) {
    throw new Error("Selecting a global word did not show its related market/trend insight");
  }
  if (await radar.locator(".ngi-world-map[data-smoke-identity='preserve-world-map']").count() !== 1) {
    throw new Error("Selecting a word replaced the primary world map");
  }
  const evidenceRoutes = radar.locator(".ngi-propagation-route");
  if (await evidenceRoutes.count() !== 2) throw new Error(`Only explicitly evidenced market relationships should render as map routes (selected word: ${selectedWord}; route count: ${await evidenceRoutes.count()}; propagation panel: ${(await radar.locator("[data-propagation-panel]").innerText()).slice(0, 1200)})`);
  const directedRoute = radar.locator('.ngi-propagation-route[data-relationship-kind="source_link"]');
  const associatedRoute = radar.locator('.ngi-propagation-route[data-relationship-kind="documented_association"]');
  if (await directedRoute.count() !== 1 || !(await directedRoute.getAttribute("marker-end"))) throw new Error("A source-linked relationship must show its direction marker");
  if (await associatedRoute.count() !== 1 || await associatedRoute.getAttribute("marker-end")) throw new Error("A documented association must not imply direction");
  if (await radar.locator(".ngi-propagation-particle animateMotion mpath").count() !== 1) throw new Error("Only the explicitly directed source relationship may carry a flow particle");
  if (await radar.locator(".ngi-route-evidence-list .ngi-route-evidence").count() !== 2) throw new Error("Rendered map routes must expose their supporting relationship records");
  await radar.locator("[data-gdelt-evidence]").click();
  await radar.locator(".ngi-gdelt-item").getByText("AI agents expand across markets").waitFor({ state: "visible", timeout: 10000 });
  if (newsEvidenceRequests.length !== 1) throw new Error("Selected-trend news evidence did not make exactly one explicit lookup request");
  const newsEvidenceRequest = new URL(newsEvidenceRequests[0].url);
  if (!newsEvidenceRequest.pathname.endsWith("/intelligence/news-evidence") || newsEvidenceRequest.searchParams.get("query") !== "NEXUS Global Radar Signal 인공지능" || newsEvidenceRequest.searchParams.get("timespan") !== "7d") {
    throw new Error("News evidence request lost selected trend or requested time window: " + newsEvidenceRequests[0].url);
  }
  if (newsEvidenceRequests[0].authorization !== "Bearer mock-token") throw new Error("News evidence request omitted workspace access token");
  if (await radar.locator(".ngi-gdelt-evidence").innerText().then(text => !text.includes("결과는 저장되지 않았습니다"))) {
    throw new Error("News evidence results were not labelled as non-persisted external article mentions");
  }

  // Exercise a real pointer hit inside the USA country path. Bounding-box center
  // clicks are unreliable for SVG paths because neighboring countries overlap
  // their rectangular bounds, so find an actual interior point and transform it
  // into viewport coordinates before asking Playwright to click.
  const usaPath = radar.locator('.ngi-country-shape[data-map-country="US"]');
  const pointerTarget = await usaPath.evaluate((path) => {
    const bounds = path.getBBox();
    const rect = path.getBoundingClientRect();
    const matrix = path.getScreenCTM();
    if (!matrix || typeof path.isPointInFill !== "function") {
      throw new Error("SVG fill hit-testing is unavailable in this browser");
    }
    const point = path.ownerSVGElement.createSVGPoint();
    for (let row = 1; row < 40; row += 1) {
      for (let column = 1; column < 40; column += 1) {
        point.x = bounds.x + (bounds.width * column) / 40;
        point.y = bounds.y + (bounds.height * row) / 40;
        if (!path.isPointInFill(point)) continue;
        const screen = point.matrixTransform(matrix);
        if (screen.x >= rect.left && screen.x <= rect.right && screen.y >= rect.top && screen.y <= rect.bottom) {
          return { x: screen.x - rect.left, y: screen.y - rect.top };
        }
      }
    }
    throw new Error("Could not find an interior pointer target for the USA country path");
  });
  await usaPath.click({ position: pointerTarget });
  await page.waitForFunction(() => {
    const detail = document.querySelector("#global-intelligence-root [data-map-detail]");
    return detail && !detail.hasAttribute("aria-busy");
  }, null, { timeout: 10000 });
  if (await radar.locator('.ngi-country-shape[data-map-country="US"].is-selected').count() !== 1) {
    throw new Error("A real pointer click inside the USA country shape did not select that country");
  }
  if (await radar.locator(".ngi-world-map[data-smoke-identity='preserve-world-map']").count() !== 1) {
    throw new Error("Pointer-based country selection replaced the mounted world map");
  }

  // "⤢ 크게 보기" lifts the same map into a viewport-filling overlay (chips, spread
  // badges, selected-market panel included) and ESC returns to the one-screen layout.
  const inlineFrame = await radar.locator(".ngi-map-frame").evaluate(node => Math.round(node.getBoundingClientRect().width));
  await radar.locator("[data-map-expand]").click();
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root .ngi-market-map.is-map-expanded"));
  await page.waitForTimeout(220);
  const expandedState = await page.evaluate(() => {
    const map = document.querySelector("#global-intelligence-root .ngi-market-map");
    const frame = map.querySelector(".ngi-map-frame").getBoundingClientRect();
    const canvas = map.querySelector("[data-dot-map]");
    return {
      frameWidth: Math.round(frame.width),
      frameHeight: Math.round(frame.height),
      canvasWidth: canvas ? canvas.width : 0,
      bodyLocked: document.body.classList.contains("ngi-map-expanded"),
      closeVisible: !map.querySelector("[data-map-collapse]").hidden,
      keepsChips: Boolean(map.querySelector(".ngi-topic-focus")),
      keepsDetail: Boolean(map.querySelector("[data-map-detail]")),
      selected: document.querySelector("#global-intelligence-root .ngi-country-shape.is-selected")?.dataset.mapCountry || ""
    };
  });
  if (!(expandedState.frameWidth > inlineFrame * 1.1)) throw new Error("The expanded map did not grow to the viewport: " + JSON.stringify({ inlineFrame, expandedState }));
  if (!expandedState.bodyLocked || !expandedState.closeVisible) throw new Error("The expanded map overlay did not lock the page or expose its close control: " + JSON.stringify(expandedState));
  if (!expandedState.keepsChips || !expandedState.keepsDetail) throw new Error("The expanded map dropped the topic chips or the selected-market panel: " + JSON.stringify(expandedState));
  if (!expandedState.canvasWidth) throw new Error("The expanded map lost its dot canvas");
  if (expandedState.selected !== "US") throw new Error("Expanding the map lost the selected country: " + JSON.stringify(expandedState));
  await page.keyboard.press("Escape");
  await page.waitForFunction(() => !document.querySelector("#global-intelligence-root .ngi-market-map.is-map-expanded"));
  const collapsedState = await page.evaluate(() => ({
    locked: document.body.classList.contains("ngi-map-expanded"),
    closeHidden: document.querySelector("#global-intelligence-root [data-map-collapse]")?.hidden !== false,
    selected: document.querySelector("#global-intelligence-root .ngi-country-shape.is-selected")?.dataset.mapCountry || ""
  }));
  if (collapsedState.locked || !collapsedState.closeHidden) throw new Error("ESC did not restore the one-screen layout: " + JSON.stringify(collapsedState));
  if (collapsedState.selected !== "US") throw new Error("Leaving the expanded map lost the selected country: " + JSON.stringify(collapsedState));

  const krMarketResponse = page.waitForResponse(response => {
    const url = new URL(response.url());
    return url.pathname.endsWith("/intelligence") && url.searchParams.get("region") === "KR";
  }, { timeout: 10000 });
  await radar.locator('.ngi-country-shape[data-map-country="KR"]').focus();
  await radar.locator('.ngi-country-shape[data-map-country="KR"]').press("Enter");
  await krMarketResponse;
  // Do not treat an old, already-idle detail panel as completion. The selected
  // country's request must finish and its heading/word cloud must be rendered.
  await page.waitForFunction(() => {
    const detail = document.querySelector("#global-intelligence-root [data-map-detail]");
    return detail
      && !detail.hasAttribute("aria-busy")
      && !detail.querySelector(".ngi-detail-loading")
      && detail.querySelector(".ngi-map-detail-head strong")?.textContent.includes("대한민국");
  }, null, { timeout: 10000 });
  if (await radar.locator(".ngi-world-map[data-smoke-identity='preserve-world-map']").count() !== 1) {
    throw new Error("Selecting a country replaced the primary world map");
  }
  if (!(await radar.locator(".ngi-market-word").count())) {
    const diagnostic = await radar.locator(".ngi-map-detail").evaluate(node => ({
      text: node.innerText,
      html: node.querySelector(".ngi-market-word-list")?.innerHTML,
      selectedCountry: document.querySelector('.ngi-country-shape.is-selected')?.getAttribute("data-map-country"),
      selectedMarkers: [...document.querySelectorAll(".ngi-map-point.is-selected")].map(point => point.getAttribute("data-map-country"))
    }));
    throw new Error("Selected-country word cloud did not refresh in the right-side detail: " + JSON.stringify(diagnostic));
  }

  // NAVER is an explicit user action only: selecting a market must not call it.
  if (naverRequests.length !== 0) throw new Error("Selecting a country triggered an automatic NAVER request");
  const naverResponse = page.waitForResponse(response => new URL(response.url()).pathname.endsWith("/naver-datalab"));
  await radar.locator("[data-naver-datalab]").click();
  await naverResponse;
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root [data-naver-results]")?.innerText.includes("42.0"));
  if (naverRequests.length !== 1) throw new Error("NAVER on-demand lookup should make exactly one provider request");
  const naverPayload = naverRequests[0];
  if (!Array.isArray(naverPayload.keyword_groups) || naverPayload.keyword_groups.length < 1 ||
      naverPayload.keyword_groups.length > 5 ||
      naverPayload.keyword_groups.some(group => !Array.isArray(group.keywords) || group.keywords.length !== 1 ||
        !String(group.keywords[0] || "").trim() || group.groupName !== group.keywords[0])) {
    throw new Error("NAVER lookup did not derive bounded, non-empty query groups from observed trends: " + JSON.stringify(naverPayload));
  }
  const naverStart = new Date(naverPayload.start_date + "T00:00:00");
  const naverEnd = new Date(naverPayload.end_date + "T00:00:00");
  if (Math.round((naverEnd - naverStart) / 86400000) !== 29 || naverPayload.time_unit !== "date") {
    throw new Error("NAVER lookup did not request the trailing 30 local calendar days");
  }
  if (await radar.locator(".ngi-world-map[data-smoke-identity='preserve-world-map']").count() !== 1) {
    throw new Error("NAVER lookup replaced the persistent world map");
  }
  if (!(await radar.locator("[data-naver-results]").innerText()).includes("각 검색어 그룹의 최고 관심도를 100")) {
    throw new Error("NAVER result did not disclose its per-group relative-index normalization");
  }

  // Selecting a country outside the configured collector markets must keep the map
  // mounted, avoid a fabricated API request, and invalidate any older in-flight request.
  await radar.locator(".ngi-world-map").evaluate(node => { node.dataset.unconfiguredIdentity = "preserve-map"; });
  const requestsBeforeUnconfiguredSelection = intelligenceFetches;
  const staleUSFailure = page.waitForResponse(response => {
    const url = new URL(response.url());
    return url.pathname.endsWith("/intelligence") && url.searchParams.get("region") === "US" && response.status() === 503;
  }, { timeout: 10000 });
  failDelayedUSIntelligence = true;
  await radar.locator('.ngi-country-shape[data-map-country="US"]').focus();
  await radar.locator('.ngi-country-shape[data-map-country="US"]').press("Enter");
  await radar.locator('.ngi-country-shape[data-map-country="RU"]').focus();
  await radar.locator('.ngi-country-shape[data-map-country="RU"]').press("Enter");
  await staleUSFailure;
  await page.waitForTimeout(350);
  failDelayedUSIntelligence = false;
  if (intelligenceFetches !== requestsBeforeUnconfiguredSelection + 1) {
    throw new Error("An unconfigured market selection unexpectedly requested collector data");
  }
  if (await radar.locator('.ngi-country-shape[data-map-country="RU"].is-selected').count() !== 1) {
    throw new Error("An older configured-market response overrode the unconfigured country selection");
  }
  if (await radar.locator('[data-filter="country"]').inputValue() !== "") {
    throw new Error("Selecting an unconfigured country left the previous configured trend-list country filter active");
  }
  if (!(await radar.locator(".ngi-map-detail-head strong").innerText()).includes(new Intl.DisplayNames(["ko"], { type: "region" }).of("RU"))) {
    throw new Error("The unconfigured country name was not shown in the persistent right-side panel");
  }
  if (!(await radar.locator("[data-map-summary]").innerText()).includes("현재 구성된 수집 대상 시장에 포함되지 않았습니다")) {
    throw new Error("The unconfigured country was not explicitly labelled as outside collector coverage");
  }
  if (await radar.locator('.ngi-world-map[data-unconfigured-identity="preserve-map"]').count() !== 1) {
    throw new Error("Selecting an unconfigured country replaced the mounted world map");
  }
  if (await radar.locator(".ngi-detail-loading").count()) {
    throw new Error("A stale request left the unconfigured country detail in a loading state");
  }

  // Race two country requests: the older US response is deliberately slower.
  // The newer KR selection must remain authoritative without replacing the map.
  await radar.locator(".ngi-world-map").evaluate(node => { node.dataset.raceIdentity = "preserve-map"; });
  await radar.locator('.ngi-country-shape[data-map-country="US"]').focus();
  await radar.locator('.ngi-country-shape[data-map-country="US"]').press("Enter");
  await radar.locator('.ngi-country-shape[data-map-country="KR"]').focus();
  await radar.locator('.ngi-country-shape[data-map-country="KR"]').press("Enter");
  await page.waitForFunction(() => {
    const detail = document.querySelector("#global-intelligence-root [data-map-detail]");
    return detail && !detail.hasAttribute("aria-busy");
  }, null, { timeout: 10000 });
  if (await radar.locator('.ngi-country-shape[data-map-country="KR"].is-selected').count() !== 1) {
    throw new Error("A stale country response overrode the latest selected market");
  }
  if (await radar.locator('.ngi-world-map[data-race-identity="preserve-map"]').count() !== 1) {
    throw new Error("Rapid country selection replaced the mounted world map");
  }
  if (!(await radar.locator(".ngi-map-detail-head strong").innerText()).includes("대한민국")) {
    throw new Error("Rapid country selection did not preserve the latest country detail");
  }

  // The map must remain mounted while the selected country's data is loading.
  delayKRIntelligence = true;
  await radar.locator('.ngi-country-shape[data-map-country="US"]').focus();
  await radar.locator('.ngi-country-shape[data-map-country="US"]').press("Enter");
  await radar.locator('.ngi-country-shape[data-map-country="KR"]').focus();
  await radar.locator('.ngi-country-shape[data-map-country="KR"]').press("Enter");
  await page.waitForFunction(() => {
    const detail = document.querySelector("#global-intelligence-root [data-map-detail]");
    return detail?.hasAttribute("aria-busy") && detail.querySelector(".ngi-detail-loading");
  }, null, { timeout: 5000 });
  if (await radar.locator('.ngi-world-map[data-race-identity="preserve-map"]').count() !== 1) {
    throw new Error("The world map disappeared while country data was loading");
  }
  if (!(await radar.locator(".ngi-detail-loading").isVisible())) {
    throw new Error("Country data loading state was not visible in the detail panel");
  }

  // A locale switch during an in-flight request must translate the live status.
  const englishLoadingProbe = await page.evaluate(() => {
    window.NEXUS_I18N.setLocale("en");
    return { locale: window.NEXUS_I18N.getLocale(), translated: window.NEXUS_I18N.translate("선택 국가 데이터를 불러오는 중…") };
  });
  const englishLoadingText = await radar.locator(".ngi-detail-loading").innerText();
  if (!englishLoadingText.includes("Loading data for the selected country…")) {
    throw new Error("Country loading status did not switch to English: " + JSON.stringify({ englishLoadingProbe, englishLoadingText }));
  }
  const englishMapLabels = await radar.locator(".ngi-map-label").allTextContents();
  if (englishMapLabels.join(" | ") !== "Americas | Europe · Africa | Asia Pacific") {
    throw new Error("Global map region labels did not switch to English: " + JSON.stringify(englishMapLabels));
  }
  await page.evaluate(() => window.NEXUS_I18N.setLocale("ja"));
  if (!(await radar.locator(".ngi-detail-loading").innerText()).includes("選択した国のデータを読み込み中…")) {
    throw new Error("Country loading status did not switch to Japanese");
  }
  const japaneseMapLabels = await radar.locator(".ngi-map-label").allTextContents();
  if (japaneseMapLabels.join(" | ") !== "南北アメリカ | ヨーロッパ・アフリカ | アジア太平洋") {
    throw new Error("Global map region labels did not switch to Japanese: " + JSON.stringify(japaneseMapLabels));
  }
  await page.evaluate(() => window.NEXUS_I18N.setLocale("ko"));
  await page.waitForFunction(() => {
    const detail = document.querySelector("#global-intelligence-root [data-map-detail]");
    return detail && !detail.hasAttribute("aria-busy");
  }, null, { timeout: 10000 });
  delayKRIntelligence = false;

  // A stale request failure must be ignored just like a stale success response.
  failDelayedUSIntelligence = true;
  await radar.locator('.ngi-country-shape[data-map-country="US"]').focus();
  await radar.locator('.ngi-country-shape[data-map-country="US"]').press("Enter");
  await radar.locator('.ngi-country-shape[data-map-country="KR"]').focus();
  await radar.locator('.ngi-country-shape[data-map-country="KR"]').press("Enter");
  await page.waitForFunction(() => {
    const detail = document.querySelector("#global-intelligence-root [data-map-detail]");
    return detail && !detail.hasAttribute("aria-busy");
  }, null, { timeout: 10000 });
  await page.waitForTimeout(350);
  failDelayedUSIntelligence = false;
  if (!(await radar.locator(".ngi-map-detail-head strong").innerText()).includes("대한민국")) {
    throw new Error("A stale failed country request replaced the latest country detail");
  }
  if ((await radar.locator("[data-map-summary]").innerText()).includes("simulated stale request failure")) {
    throw new Error("A stale failed country request overwrote the latest successful detail");
  }
  if (await radar.locator(".ngi-detail-loading").count()) {
    throw new Error("A stale failed country request left the detail panel in a loading state");
  }

  // A current-country failure must preserve the last rendered analysis and expose
  // an actionable retry instead of replacing the panel summary with an error.
  const summaryBeforeCountryFailure = await radar.locator("[data-map-summary]").innerText();
  const failedKRResponse = page.waitForResponse(response => {
    const url = new URL(response.url());
    return url.pathname.endsWith("/intelligence") && url.searchParams.get("region") === "KR" && response.status() === 503;
  }, { timeout: 10000 });
  failNextKRIntelligence = true;
  await radar.locator('.ngi-country-shape[data-map-country="KR"]').focus();
  await radar.locator('.ngi-country-shape[data-map-country="KR"]').press("Enter");
  await failedKRResponse;
  await radar.locator(".ngi-detail-error").waitFor({ state: "visible", timeout: 10000 });
  if (await radar.locator("[data-map-summary]").innerText() !== summaryBeforeCountryFailure) {
    throw new Error("A selected-country failure erased the previously rendered market summary");
  }
  if (!(await radar.locator(".ngi-detail-error").innerText()).includes("Intelligence API returned 503")) {
    throw new Error("The selected-country error was not shown with its safe HTTP status in an accessible alert");
  }
  const retryResponse = page.waitForResponse(response => {
    const url = new URL(response.url());
    return url.pathname.endsWith("/intelligence") && url.searchParams.get("region") === "KR" && response.status() === 200;
  }, { timeout: 10000 });
  await radar.locator(".ngi-detail-retry").click();
  await retryResponse;
  await page.waitForFunction(() => {
    const detail = document.querySelector("#global-intelligence-root [data-map-detail]");
    return detail && !detail.hasAttribute("aria-busy") && !detail.querySelector(".ngi-detail-error");
  }, null, { timeout: 10000 });
  if (await radar.locator(".ngi-world-map[data-race-identity='preserve-map']").count() !== 1) {
    throw new Error("Retrying selected-country data replaced the mounted world map");
  }

  const radarText = await radar.evaluate(node => node.textContent);
  if (!radarText.includes("81") || !radarText.includes("Google Trends index")) {
    throw new Error("Source-local score and score label were not displayed");
  }
  if (!radarText.includes("—")) throw new Error("Missing velocity was rendered as a numeric value");
  if (await radar.locator('a[href^="javascript:"], a[href*="@example.com"]').count()) throw new Error("Unsafe or credentialed source URL was rendered as a clickable link");


  // Verify the rendered locale formatter handles interpolated market counts and
  // does not confuse the stale-signal label with the Previous navigation label.
  const localeChecks = await page.evaluate(() => {
    const i18n = window.NEXUS_I18N;
    const en = i18n.setLocale("en");
    const enValues = {
      coverage: i18n.translate("2 신규 신호 / 5 전체 신호"),
      stale: i18n.translate("3 이전 신호"),
      sources: i18n.translate("2/4 수집 출처"),
      previous: i18n.translate("이전"),
      signal: i18n.translate("신호"),
      source: i18n.translate("출처"),
      sourceLink: i18n.translate("출처 ↗"),
      observedSourceLink: i18n.translate("관측 출처 ↗"),
      identityEvidenceLink: i18n.translate("식별 근거 ↗"),
      staleBadge: i18n.translate("· 이전 관측"),
      marketMetric: i18n.translate("3개 시장"),
      signalMetric: i18n.translate("8개 신호 · 3개 시장"),
      worldwide: i18n.translate("전 세계"), titleFallback: i18n.translate("제목 미확인"),
      scoreFallback: i18n.translate("출처 점수"), sourcesFallback: i18n.translate("수집 소스"),
      gdeltAction: i18n.translate("선택 트렌드 뉴스 근거 조회 · 최근 7일")
    };
    i18n.setLocale("ja");
    const jaValues = {
      coverage: i18n.translate("2 신규 신호 / 5 전체 신호"),
      stale: i18n.translate("3 이전 신호"),
      sources: i18n.translate("2/4 수집 출처"),
      previous: i18n.translate("이전"),
      sourceLink: i18n.translate("출처 ↗"),
      observedSourceLink: i18n.translate("관측 출처 ↗"),
      identityEvidenceLink: i18n.translate("식별 근거 ↗"),
      staleBadge: i18n.translate("· 이전 관측"),
      marketMetric: i18n.translate("3개 시장"),
      signalMetric: i18n.translate("8개 신호 · 3개 시장"),
      worldwide: i18n.translate("전 세계"), titleFallback: i18n.translate("제목 미확인"),
      scoreFallback: i18n.translate("출처 점수"), sourcesFallback: i18n.translate("수집 소스"),
      gdeltAction: i18n.translate("선택 트렌드 뉴스 근거 조회 · 최근 7일")
    };
    i18n.setLocale("ko");
    return { en, enValues, jaValues };
  });
  if (localeChecks.enValues.coverage !== "Fresh signals: 2 / 5 total signals" ||
      localeChecks.enValues.stale !== "Stale signals: 3" ||
      localeChecks.enValues.sources !== "Sources: 2/4" ||
      localeChecks.enValues.previous !== "Previous" ||
      localeChecks.enValues.signal !== "Signal" ||
      localeChecks.enValues.source !== "Source" ||
      localeChecks.enValues.sourceLink !== "Source ↗" ||
      localeChecks.enValues.observedSourceLink !== "Observed source ↗" ||
      localeChecks.enValues.identityEvidenceLink !== "Identity evidence ↗" ||
      localeChecks.enValues.staleBadge !== "· Historical observation" ||
      localeChecks.enValues.marketMetric !== "3 markets" ||
      localeChecks.enValues.signalMetric !== "8 signals · 3 markets" ||
      localeChecks.enValues.worldwide !== "Worldwide" || localeChecks.enValues.titleFallback !== "Title unavailable" ||
      localeChecks.enValues.scoreFallback !== "Source score" || localeChecks.enValues.sourcesFallback !== "Collection sources" ||
      localeChecks.enValues.gdeltAction !== "Retrieve news evidence for selected trend · last 7 days") {
    throw new Error("English market coverage localization or singular labels are incorrect: " + JSON.stringify(localeChecks.enValues));
  }
  if (localeChecks.jaValues.coverage !== "新規シグナル: 2 / 全5件" ||
      localeChecks.jaValues.stale !== "過去のシグナル: 3" ||
      localeChecks.jaValues.sources !== "収集ソース: 2/4" ||
      localeChecks.jaValues.previous !== "前へ" ||
      localeChecks.jaValues.sourceLink !== "出典 ↗" ||
      localeChecks.jaValues.observedSourceLink !== "観測元 ↗" ||
      localeChecks.jaValues.identityEvidenceLink !== "識別根拠 ↗" ||
      localeChecks.jaValues.staleBadge !== "· 過去の観測" ||
      localeChecks.jaValues.marketMetric !== "3市場" ||
      localeChecks.jaValues.signalMetric !== "8件のシグナル · 3市場" ||
      localeChecks.jaValues.worldwide !== "全世界" || localeChecks.jaValues.titleFallback !== "タイトル不明" ||
      localeChecks.jaValues.scoreFallback !== "ソーススコア" || localeChecks.jaValues.sourcesFallback !== "収集ソース" ||
      localeChecks.jaValues.gdeltAction !== "選択したトレンドのニュース根拠を取得・過去7日間") {
    throw new Error("Japanese market coverage localization or Previous label is incorrect: " + JSON.stringify(localeChecks.jaValues));
  }

  // Exercise the actual filter controls, including a valid zero-result combination.
  await openDetailDrawer();
  await radar.locator('[data-filter="country"]').selectOption("KR");
  await radar.locator('[data-filter="category"]').selectOption("finance");
  await radar.locator(".ngi-filter-empty").waitFor({ state: "visible" });
  if (!(await radar.locator(".ngi-filter-summary").innerText()).includes("0개 표시")) {
    throw new Error("Zero-match filter feedback did not report zero visible trends");
  }
  await radar.locator("[data-reset]").click();
  // Resetting the country filter also refreshes the global region API; wait for that response to rerender the cards.
  await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-trend:not([hidden])").length === 6, null, { timeout: 10000 });
  if (await radar.locator(".ngi-filter-empty").isVisible()) throw new Error("Filter reset did not clear the no-match state");
  if (await radar.locator(".ngi-trend:visible").count() !== 6) throw new Error("Filter reset did not restore all trend cards");

  await radar.locator('[data-select="0"]').click();
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"));
  if (approvalRequests.length !== 1) throw new Error("Selecting a trend did not create exactly one first-stage approval request");
  if (approvalRequests[0].topic !== "NEXUS Global Radar Signal 인공지능" || approvalRequests[0].region !== "KR" ||
      approvalRequests[0].source_name !== "Google Trends KR") throw new Error("Approval request lost trend provenance: " + JSON.stringify(approvalRequests[0]));
  if (jobRequests.length) throw new Error("Trend selection bypassed approval and created a production job");
  if (await page.locator("#topic").inputValue() !== "NEXUS Global Radar Signal 인공지능") throw new Error("Approved trend topic was not handed to Studio");
  const context = await page.locator("#studio-source-context").innerText();
  if (!context.includes("KR") || !context.includes("Google Trends KR") || !context.includes("81")) {
    throw new Error("Approved trend provenance was not preserved in the Studio brief");
  }

  await page.locator('.nav button[data-view="dashboard"]').click();
  await openDetailDrawer();
  await radar.locator('[data-cross-topic="NEXUS Global Radar Signal 인공지능"]').click();
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"));
  if (approvalRequests.length !== 2 || approvalRequests[1].topic !== "NEXUS Global Radar Signal 인공지능") {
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
  await openDetailDrawer();
  await radar.locator(".ngi-signal-row").getByText("AI 에이전트 업무 자동화").waitFor({ state: "visible", timeout: 10000 });
  if (!(await radar.evaluate(node => node.textContent)).includes("DEMO")) throw new Error("Demo provenance label was not displayed");
  if (intelligenceFetches !== liveIntelligenceFetches) throw new Error("Demo preview unexpectedly fetched live intelligence");
  const visibleApprovalActions = await radar.locator(".ngi-card-actions button, .ngi-overlap[data-cross-topic]").evaluateAll(nodes =>
    nodes.filter(node => getComputedStyle(node).display !== "none" && node.getClientRects().length > 0).length
  );
  if (visibleApprovalActions) throw new Error("Demo preview exposed visible approval actions");
  if (approvalRequests.length !== approvalsBeforeDemo || jobRequests.length !== jobsBeforeDemo) {
    throw new Error("Demo preview mutated approval or production job state");
  }
  await page.locator('.nav button[data-view="discovery"]').click();
  await page.waitForFunction(() => document.querySelector("#view-discovery")?.classList.contains("active"));
  const demoTopicActions = await page.locator("#topic-list [data-use-topic], #topic-list [data-delete-topic]").count();
  const demoTopicFormDisabled = await page.locator("#topic-form input, #topic-form button").evaluateAll(nodes =>
    nodes.length > 0 && nodes.every(node => node.disabled)
  );
  if (demoTopicActions || !demoTopicFormDisabled) throw new Error("Demo Discovery exposed live topic-queue actions");
  if (await page.locator("#trends [data-request-trend], #trends [data-save-trend], #trends [data-start-trend]").count()) {
    throw new Error("Demo Discovery exposed live trend actions");
  }
  if (approvalRequests.length !== approvalsBeforeDemo || jobRequests.length !== jobsBeforeDemo) {
    throw new Error("Demo Discovery mutated approval or production job state");
  }
  await page.locator('.nav button[data-view="dashboard"]').click();
  await page.waitForFunction(() => document.querySelector("#view-dashboard")?.classList.contains("active"));

  await page.setViewportSize({ width: 390, height: 844 });
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
  if (overflow) throw new Error("Global Intelligence workspace overflows the mobile viewport");

  console.log(JSON.stringify({
    result: "passed",
    sourceBackedSignal: "passed",
    selectedTrendNewsEvidence: "passed",
    unknownMetricHandling: "passed",
    unsafeSourceUrlRejected: "passed",
    firstStageApproval: "passed",
    approvedTrendStudioHandoff: "passed",
    productionNotStarted: "passed",
    demoPreviewReadOnly: "passed",
    mobileViewport: "passed"
  }, null, 2));
} finally {
  await browser.close();
}
