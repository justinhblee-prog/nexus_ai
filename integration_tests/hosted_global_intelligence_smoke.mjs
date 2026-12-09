import { chromium } from "playwright";

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1365, height: 900 } });
const workspaceId = "wsp_22222222-2222-4222-8222-222222222222";
const approvalRequests = [];
const jobRequests = [];
let intelligenceFetches = 0;
const intelligence = {
  as_of: "2026-12-03T00:00:00Z",
  total: 5,
  regions: [{ country_code: "KR", trend_count: 3 }],
  country_coverage: [{ country_code: "KR", trend_count: 3 }],
  cross_market_topics: [{
    topic: "NEXUS Global Radar Signal",
    market_count: 2,
    source_count: 3,
    regions: ["KR", "US"]
  }],
  canonical_identity_metadata_available: true,
  cross_language_topics: [
    {
      canonical_topic_id: "wikidata:q123",
      canonical_topic_label: "AI agents",
      match_method: "human_verified",
      relationship_claim: "verified_entity_identity_only",
      market_count: 2,
      source_count: 2,
      languages: ["ko", "en"],
      market_evidence: [
        { region: "KR", source_name: "KR News", source_url: "https://example.kr/ai-agents", recorded_at: "2026-12-01T07:00:00Z", timestamp_basis: "signal_record_created_at", match_evidence: "Human-verified same named entity", match_evidence_url: "https://www.wikidata.org/wiki/Q123" },
        { region: "KR", source_name: "KR News", source_url: "https://example.kr/ai-agents", recorded_at: "2026-12-01T08:00:00Z", timestamp_basis: "source_observed_at", match_evidence: "Human-verified same named entity", match_evidence_url: "https://www.wikidata.org/wiki/Q123" },
        { region: "US", source_name: "US News", source_url: "https://example.com/ai-agents", recorded_at: "2026-12-01T09:00:00Z", timestamp_basis: "source_observed_at", match_evidence: "Human-verified same named entity", match_evidence_url: "https://www.wikidata.org/wiki/Q123" }
      ]
    },
    {
      canonical_topic_id: "wikidata:q456",
      canonical_topic_label: "Simultaneous topic",
      match_method: "provider_entity_id",
      relationship_claim: "verified_entity_identity_only",
      market_count: 2,
      source_count: 2,
      languages: ["ko", "en"],
      market_evidence: [
        { region: "KR", source_name: "KR News", source_url: "https://example.kr/simultaneous", recorded_at: "2026-12-02T08:00:00Z", timestamp_basis: "source_observed_at", match_evidence: "Provider entity ID match", match_evidence_url: "https://www.wikidata.org/wiki/Q456" },
        { region: "US", source_name: "US News", source_url: "https://example.com/simultaneous", recorded_at: "2026-12-02T08:00:00Z", timestamp_basis: "source_observed_at", match_evidence: "Provider entity ID match", match_evidence_url: "https://www.wikidata.org/wiki/Q456" }
      ]
    },
    {
      canonical_topic_id: "wikidata:q789",
      canonical_topic_label: "Exact-title overlap is not verified identity",
      match_method: "normalized_exact_title",
      relationship_claim: "verified_entity_identity_only",
      market_count: 2,
      source_count: 2,
      languages: ["ko", "en"],
      market_evidence: [
        { region: "KR", source_name: "KR News", source_url: "https://example.kr/exact-title", recorded_at: "2026-12-03T08:00:00Z", timestamp_basis: "source_observed_at", match_evidence: "Exact title only", match_evidence_url: "https://example.com/evidence" },
        { region: "US", source_name: "US News", source_url: "https://example.com/exact-title", recorded_at: "2026-12-03T09:00:00Z", timestamp_basis: "source_observed_at", match_evidence: "Exact title only", match_evidence_url: "https://example.com/evidence" }
      ]
    }
  ],
  trends: [
    {
      topic: "AI agents",
      canonical_topic_id: "wikidata:q123",
      country_code: "KR",
      category: "technology",
      source: "KR News",
      source_url: "https://example.kr/ai-agents",
      source_score: 75,
      source_rank: 1,
      observed_at: "2026-12-01T08:00:00Z"
    },
    {
      topic: "Simultaneous topic",
      canonical_topic_id: "wikidata:q456",
      country_code: "KR",
      category: "technology",
      source: "KR News",
      source_url: "https://example.kr/simultaneous",
      source_score: 72,
      source_rank: 2,
      observed_at: "2026-12-02T08:00:00Z"
    },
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
    if (path.endsWith("/overview")) return json({ job_count: 0, queued_count: 0, review_pending_count: 0, published_count: 0, active_channel_count: 1, worker_activation: { render: false, upload: false, trends: false, account_deletion: false }, worker_health: "not_observed" });
    if (path.endsWith("/channels")) return json({ items: [{ channel_id: "33333333-3333-4333-8333-333333333333", platform: "youtube", display_name: "NEXUS QA Channel", is_active: true }] });
    if (path.endsWith("/jobs") && request.method() === "POST") {
      jobRequests.push(request.postDataJSON());
      return json({ job: { job_id: "unexpected-job" }, idempotent_replay: false });
    }
    if (path.endsWith("/jobs")) return json({ items: [] });
    if (path.endsWith("/topic-queue")) return json({ items: [] });
    if (path.endsWith("/trends")) return json({ items: [] });
    if (path.endsWith("/intelligence")) { intelligenceFetches += 1; return json(intelligence); }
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
  await radar.locator(".ngi-trend").first().waitFor({ state: "attached", timeout: 15000 });
  if (!(await radar.innerText()).includes("NEXUS Global Radar Signal")) throw new Error("Global Intelligence API signal did not render");
  if (!(await radar.innerText()).includes("81") || !(await radar.innerText()).includes("Google Trends index")) {
    throw new Error("Source-local score and score label were not displayed");
  }
  if (!(await radar.innerText()).includes("—")) throw new Error("Missing velocity was rendered as a numeric value");
  if (await radar.locator('a[href^="javascript:"], a[href*="@example.com"]').count()) throw new Error("Unsafe or credentialed source URL was rendered as a clickable link");
  if (await radar.locator(".ngi-propagation-arc").count() !== 1) throw new Error("Verified source observations did not draw a single chronology connector");
  if (await radar.locator(".ngi-propagation-node").count() !== 2) throw new Error("Spread view did not collapse evidence to one earliest observation per market");
  if (!(await radar.locator(".ngi-propagation-brief").innerText()).includes("AI agents")) throw new Error("Selected canonical topic was not shown in the spread theatre");
  await radar.locator('[data-canonical-topic="wikidata:q456"]').click();
  if (await radar.locator(".ngi-propagation-arc").count() !== 0) throw new Error("Simultaneous observations incorrectly produced a directional connector");
  if (!(await radar.locator(".ngi-propagation-brief").innerText()).includes("방향성 연결선을 표시하지 않습니다")) throw new Error("The spread view did not explain why simultaneous observations have no direction");
  await radar.locator('[data-canonical-topic="wikidata:q123"]').click();
  if (await radar.locator(".ngi-propagation-arc").count() !== 1) throw new Error("Selecting a verified cross-language topic did not restore its evidence-gated connector");
  await radar.locator('[data-canonical-topic="wikidata:q789"]').click();
  if (await radar.locator(".ngi-propagation-arc").count() !== 0) throw new Error("Exact-title overlap incorrectly passed the verified-identity method allowlist");
  if (!(await radar.locator(".ngi-propagation-brief").innerText()).includes("방향성 연결선을 표시하지 않습니다")) throw new Error("Unsupported identity method did not explain the missing directional connector");
  await radar.locator('[data-canonical-topic="wikidata:q123"]').click();
  if (await radar.locator(".ngi-propagation-arc").count() !== 1) throw new Error("Verified chronology connector did not recover after the unsupported-method case");

  // Exercise the actual filter controls, including a valid zero-result combination.
  await radar.locator('[data-filter="country"]').selectOption("KR");
  await radar.locator('[data-filter="category"]').selectOption("finance");
  await radar.locator(".ngi-filter-empty").waitFor({ state: "visible" });
  if (!(await radar.locator(".ngi-filter-summary").innerText()).includes("0개 표시")) {
    throw new Error("Zero-match filter feedback did not report zero visible trends");
  }
  await radar.locator("[data-reset]").click();
  // Resetting the country filter also refreshes the global region API; wait for that response to rerender the cards.
  await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-trend:not([hidden])").length === 5, null, { timeout: 10000 });
  if (await radar.locator(".ngi-filter-empty").isVisible()) throw new Error("Filter reset did not clear the no-match state");
  if (await radar.locator(".ngi-trend:visible").count() !== 5) throw new Error("Filter reset did not restore all trend cards");

  await radar.locator('[data-select="2"]').click(); // The two canonical-topic fixtures precede the Google Trends approval fixture.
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
  await radar.locator(".ngi-signal-row").getByText("AI 에이전트 업무 자동화").waitFor({ state: "visible", timeout: 10000 });
  if (!(await radar.innerText()).includes("DEMO")) throw new Error("Demo provenance label was not displayed");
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
    unknownMetricHandling: "passed",
    unsafeSourceUrlRejected: "passed",
    firstStageApproval: "passed",
    approvedTrendStudioHandoff: "passed",
    productionNotStarted: "passed",
    demoPreviewReadOnly: "passed",
    verifiedTrendSpread: "passed",
    simultaneousObservationGuard: "passed",
    mobileViewport: "passed"
  }, null, 2));
} finally {
  await browser.close();
}
