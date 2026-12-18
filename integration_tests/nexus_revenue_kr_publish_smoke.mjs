/*
 * Playwright smoke for the 2026-12-18 pass:
 *   1. revenue-category chips (#8040/#8057) + 시사·뉴스 포함 toggle
 *   2. country click -> "이 나라에서 퍼지는 트렌드 Top" spread list + 스튜디오 제작
 *   3. KR 검색·쇼핑 source (#7993/#7998) badges + fallback status
 *   4. Naver/Tistory publish registration status (#7886): manifest draft queue,
 *      POST /publish/report, publishing panel and Recent Activity.
 *
 * Run from the repository root while a static server serves it on :4173:
 *   python3 -m http.server 4173 &
 *   node integration_tests/nexus_revenue_kr_publish_smoke.mjs
 */
import { chromium } from "playwright";
import { mkdirSync } from "node:fs";

const OUT_DIR = process.env.NEXUS_SCREENSHOT_DIR || "/workspace/output/nexus-sns-20261218";
mkdirSync(OUT_DIR, { recursive: true });

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
page.on("pageerror", error => console.log("PAGE ERROR:", error.message));
page.on("console", message => { if (message.type() === "error") console.log("CONSOLE ERROR:", message.text()); });
const workspaceId = "wsp_22222222-2222-4222-8222-222222222222";
const draftPosts = [];
const intelligenceRequests = [];

const baseTrend = {
  category: "retail",
  source_url: "https://trends.google.com/trending?geo=KR",
  stale: false,
  observed_at: "2026-12-18T00:00:00Z",
  source_rank: 1,
  source_score_label: "Google Trends index"
};

const revenueTrends = [
  { ...baseTrend, topic: "경량패딩 추천", country_code: "KR", revenue_category: "fashion_beauty", revenue_category_label: "패션·뷰티", revenue_category_emoji: "👗", revenue_excluded: false,
    source: "Google Trends KR", source_name: "Google Trends KR · 검색", source_status: "success", source_score: 88, velocity_pct: 42.5,
    kr_search_shopping: true, source_category: "검색·쇼핑", platform: "검색·쇼핑", curated_fallback: false, blog_topic: true },
  { ...baseTrend, topic: "가습기", country_code: "KR", revenue_category: "living_appliance", revenue_category_label: "리빙·가전", revenue_category_emoji: "🏠", revenue_excluded: false,
    source: "KR 검색·쇼핑 큐레이션", source_name: "KR 검색·쇼핑 큐레이션", source_url: "https://trends.google.com/trending?geo=KR", source_status: "fallback", source_score: 76, velocity_pct: null,
    kr_search_shopping: true, source_category: "검색·쇼핑", platform: "검색·쇼핑", curated_fallback: true, fallback: true, blog_topic: true },
  { ...baseTrend, topic: "AI안경", country_code: "KR", revenue_category: "ai_tech", revenue_category_label: "AI·테크", revenue_category_emoji: "🤖", revenue_excluded: false,
    source: "Google Trends KR", source_name: "Google Trends KR · 검색", source_status: "success", source_score: 92, velocity_pct: 61.0, source_rank: 2,
    kr_search_shopping: true, source_category: "검색·쇼핑", platform: "검색·쇼핑", curated_fallback: false, blog_topic: true },
  { ...baseTrend, topic: "비니 스타일링", country_code: "US", revenue_category: "fashion_beauty", revenue_category_label: "패션·뷰티", revenue_category_emoji: "👗", revenue_excluded: false,
    source: "Google Trends US", source_name: "Google Trends US", source_url: "https://trends.google.com/trending?geo=US", source_status: "success", source_score: 70, velocity_pct: 18.0, source_rank: 3 },
  { ...baseTrend, topic: "크리스마스 케이크", country_code: "KR", revenue_category: "food_life", revenue_category_label: "푸드·라이프", revenue_category_emoji: "🍽️", revenue_excluded: false,
    source: "Google Trends KR", source_name: "Google Trends KR", source_status: "success", source_score: 65, velocity_pct: 24.0, source_rank: 4 }
];
const newsTrend = {
  ...baseTrend, topic: "국회 본회의 탄핵 표결", country_code: "KR", category: "politics",
  revenue_category: "news", revenue_category_label: "시사·뉴스", revenue_category_emoji: "📰",
  revenue_excluded: true, revenue_exclusion_reason: "정치·사건·재난 등 비수익 시사 뉴스 (감지: 탄핵)",
  source: "Google News KR", source_name: "Google News KR", source_url: "https://news.google.com/rss?hl=ko&gl=KR&ceid=KR:ko",
  source_status: "success", source_score: 99, velocity_pct: 300.0, source_rank: 1
};

const crossMarketTopics = [
  { topic: "경량패딩 추천", regions: ["KR", "US", "JP"], market_count: 3, source_count: 3,
    market_evidence: [
      { evidence_id: "ev-1", region: "KR", recorded_at: "2026-12-18T00:00:00Z", timestamp_basis: "source_observed_at", source_name: "Google Trends KR", source_url: "https://trends.google.com/trending?geo=KR" },
      { evidence_id: "ev-2", region: "US", recorded_at: "2026-12-18T01:00:00Z", timestamp_basis: "source_observed_at", source_name: "Google Trends US", source_url: "https://trends.google.com/trending?geo=US" },
      { evidence_id: "ev-3", region: "JP", recorded_at: "2026-12-18T02:00:00Z", timestamp_basis: "source_observed_at", source_name: "Google Trends JP", source_url: "https://trends.google.com/trending?geo=JP" }
    ] },
  { topic: "가습기", regions: ["KR", "US"], market_count: 2, source_count: 2,
    market_evidence: [
      { evidence_id: "ev-4", region: "KR", recorded_at: "2026-12-18T00:00:00Z", timestamp_basis: "source_observed_at", source_name: "KR 검색·쇼핑 큐레이션", source_url: "https://trends.google.com/trending?geo=KR" },
      { evidence_id: "ev-5", region: "US", recorded_at: "2026-12-18T01:00:00Z", timestamp_basis: "source_observed_at", source_name: "Google Trends US", source_url: "https://trends.google.com/trending?geo=US" }
    ] }
];

let publishReportsData = [
  { post_id: "nexus-1", channel: "naver_blog", status: "draft_saved", title: "경량패딩 추천 3선", editor_url: "https://blog.naver.com/PostWriteForm.naver?logNo=1", saved_at: "2026-12-18T00:30:00+00:00", error: "", created_at: "2026-12-18T00:31:00+00:00" },
  { post_id: "nexus-2", channel: "tistory", status: "published", title: "가습기 비교", editor_url: "https://example.tistory.com/1", saved_at: "2026-12-18T01:30:00+00:00", error: "", created_at: "2026-12-18T01:31:00+00:00" },
  { post_id: "nexus-3", channel: "naver_blog", status: "failed", title: "AI안경", editor_url: "", saved_at: "2026-12-18T02:30:00+00:00", error: "SmartEditor timeout", created_at: "2026-12-18T02:31:00+00:00" }
];

function intelligencePayload(includeNews) {
  const trends = includeNews ? [...revenueTrends, newsTrend] : [...revenueTrends];
  return {
    as_of: "2026-12-18T03:00:00Z",
    total: trends.length,
    include_news: includeNews,
    excluded_news_count: includeNews ? 0 : 1,
    revenue_categories: [
      { key: "fashion_beauty", label: "패션·뷰티", emoji: "👗" },
      { key: "living_appliance", label: "리빙·가전", emoji: "🏠" },
      { key: "ai_tech", label: "AI·테크", emoji: "🤖" },
      { key: "comedy_meme", label: "코믹·엔터", emoji: "😂" },
      { key: "kids_pet", label: "유아·키즈", emoji: "🧸" },
      { key: "food_life", label: "푸드·라이프", emoji: "🍽️" }
    ],
    revenue_summary: { fashion_beauty: 2, living_appliance: 1, ai_tech: 1, food_life: 1 },
    regions: [{ country_code: "KR", trend_count: 4, fresh_signal_count: 4 }, { country_code: "US", trend_count: 1, fresh_signal_count: 1 }],
    country_coverage: [
      { country_code: "KR", name: "대한민국", coverage_status: "observed", fresh_signal_count: 4, observation_count: 4, source_count: 2 },
      { country_code: "US", name: "미국", coverage_status: "observed", fresh_signal_count: 1, observation_count: 1, source_count: 1 }
    ],
    cross_market_topics: crossMarketTopics,
    trends,
    kr_search_shopping: {
      enabled: true, region: "KR", category: "검색·쇼핑", live_available: false, fallback_active: true,
      sources: {
        google: { name: "Google Trends KR · 검색", status: "fallback", item_count: 1 },
        curated: { name: "KR 검색·쇼핑 큐레이션", status: "fallback", item_count: 2 }
      },
      updated_at: "2026-12-18T03:00:00Z", item_count: 3,
      note: "Google Trends KR 실시간 조회가 실패하면 NEXUS 큐레이션 글감으로 안전하게 대체합니다."
    }
  };
}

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
    if (path.endsWith("/overview")) return json({ job_count: 1, queued_count: 0, review_pending_count: 0, published_count: 0, active_channel_count: 1, worker_activation: { render: false, upload: false, trends: false, account_deletion: false } });
    if (path.endsWith("/channels")) return json({ items: [{ channel_id: "33333333-3333-4333-8333-333333333333", platform: "youtube", display_name: "NEXUS QA Channel", is_active: true }] });
    if (path.endsWith("/jobs")) return json({ items: [] });
    if (path.endsWith("/topic-queue")) return json({ items: [] });
    if (path.endsWith("/trends")) return json({ items: [] });
    if (path.endsWith("/analytics")) return json({ status: "not_connected", channels: [] });
    if (path.endsWith("/schedules")) return json({ items: [] });
    if (path.endsWith("/trend-approvals")) return json({ items: [] });
    if (path.endsWith("/intelligence")) {
      const includeNews = url.searchParams.get("include_news") === "true";
      intelligenceRequests.push({ region: url.searchParams.get("region") || "", includeNews });
      return json(intelligencePayload(includeNews));
    }
    if (path.endsWith("/publish/report") && request.method() === "GET") {
      return json({
        items: publishReportsData,
        count: publishReportsData.length,
        history_count: publishReportsData.length,
        summary: {
          draft_saved: publishReportsData.filter(r => r.status === "draft_saved").length,
          published: publishReportsData.filter(r => r.status === "published").length,
          failed: publishReportsData.filter(r => r.status === "failed").length,
          total: publishReportsData.length
        },
        by_channel: {}
      });
    }
    if (path.endsWith("/publish/report") && request.method() === "POST") {
      const body = request.postDataJSON();
      publishReportsData = [{ ...body, created_at: new Date().toISOString() }, ...publishReportsData];
      return json({ item: { ...body, status_label: "임시저장" }, storage: "server" });
    }
    if (path.endsWith("/naver-blog/drafts") && request.method() === "POST") {
      const body = request.postDataJSON();
      draftPosts.push(body);
      return json({ item: { ...body }, storage: "server", created: true });
    }
    if (path.endsWith("/naver-blog/manifest")) return json({ items: draftPosts, count: draftPosts.length, pending_statuses: ["pending", "queued", "ready", "draft", "approved"] });
    return json({});
  });

  await page.goto("http://127.0.0.1:4173/workspace.html", { waitUntil: "domcontentloaded" });
  const radar = page.locator("#global-intelligence-root");
  await radar.locator(".ngi-trend").first().waitFor({ state: "attached", timeout: 15000 });
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root")?.textContent.includes("경량패딩 추천"));

  // 1. Revenue-category chips + default news exclusion.
  const chipLabels = await radar.locator("[data-revenue-category]").allTextContents();
  for (const label of ["전체", "패션·뷰티", "리빙·가전", "AI·테크", "코믹·엔터", "유아·키즈", "푸드·라이프"]) {
    if (!chipLabels.some(text => text.replace(/\s+/g, " ").includes(label))) throw new Error("Missing revenue chip: " + label + " in " + JSON.stringify(chipLabels));
  }
  const radarText = await radar.innerText();
  if (radarText.includes("국회 본회의 탄핵 표결")) throw new Error("Politics/crime news must be excluded by default");
  const chipsBeforeMap = await radar.evaluate(node => {
    const chips = node.querySelector("[data-revenue-filter]");
    const frame = node.querySelector(".ngi-map-frame");
    if (!chips || !frame) return false;
    return Boolean(chips.compareDocumentPosition(frame) & Node.DOCUMENT_POSITION_FOLLOWING) && chips.closest(".ngi-market-map") !== null;
  });
  if (!chipsBeforeMap) throw new Error("Revenue chips must sit at the top of the map section, before the map frame");

  // 2. Category chip filters the snapshot (trend cards / market panels) without a refetch.
  const trendCardText = async () => radar.evaluate(node => [...node.querySelectorAll(".ngi-trend")].map(card => card.textContent).join(" \n "));
  const requestsBeforeChip = intelligenceRequests.length;
  await radar.locator('[data-revenue-category="ai_tech"]').click();
  await page.waitForFunction(() => {
    const cards = [...document.querySelectorAll("#global-intelligence-root .ngi-trend")].map(node => node.textContent).join(" ");
    return cards.includes("AI안경") && !cards.includes("경량패딩");
  }, null, { timeout: 5000 });
  const aiChipText = await trendCardText();
  if (!aiChipText.includes("AI안경")) throw new Error("AI·테크 chip did not keep the AI안경 trend");
  if (aiChipText.includes("가습기") || aiChipText.includes("크리스마스 케이크")) throw new Error("AI·테크 chip leaked other categories");
  if (intelligenceRequests.length !== requestsBeforeChip) throw new Error("Category chip must filter the loaded snapshot, not refetch");
  await page.screenshot({ path: OUT_DIR + "/local-v4-chip-ai-tech-1440.png" });

  // 3. 시사·뉴스 포함 toggle refetches with include_news=true and shows the excluded news.
  await radar.locator('[data-revenue-category=""]').click();
  await page.waitForFunction(() => [...document.querySelectorAll("#global-intelligence-root .ngi-trend")].map(node => node.textContent).join(" ").includes("경량패딩"), null, { timeout: 5000 });
  await radar.locator("[data-revenue-news-toggle]").click();
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root")?.textContent.includes("국회 본회의 탄핵 표결"), null, { timeout: 5000 });
  if (!intelligenceRequests.some(item => item.includeNews === true)) throw new Error("News toggle did not request include_news=true");
  await radar.locator("[data-revenue-news-toggle]").click();
  await page.waitForFunction(() => !document.querySelector("#global-intelligence-root")?.textContent.includes("국회 본회의 탄핵 표결"), null, { timeout: 5000 });
  await page.waitForFunction(() => [...document.querySelectorAll("#global-intelligence-root .ngi-trend")].map(node => node.textContent).join(" ").includes("경량패딩"), null, { timeout: 5000 });

  // 4. Clicking KR opens the right panel with the "이 나라에서 퍼지는 트렌드 Top" spread list.
  const krShape = radar.locator('.ngi-country-shape[data-map-country="KR"]').first();
  await krShape.dispatchEvent("click");
  await page.waitForFunction(() => document.querySelector(".ngi-map-detail")?.textContent.includes("이 나라에서 퍼지는 트렌드 Top"));
  const spreadList = radar.locator("[data-country-spread-list]");
  const spreadRows = spreadList.locator("[data-country-spread-row]");
  const rowCount = await spreadRows.count();
  if (rowCount < 3) throw new Error("Country spread list should show multiple rows, got " + rowCount);
  const firstRowText = await spreadRows.first().innerText();
  if (!firstRowText.includes("경량패딩 추천")) throw new Error("Top spread row should lead with the widest-spread topic: " + firstRowText);
  if (!firstRowText.includes("패션·뷰티")) throw new Error("Spread row is missing its revenue category badge: " + firstRowText);
  if (!firstRowText.includes("US") || !firstRowText.includes("JP")) throw new Error("Spread row did not show spread countries: " + firstRowText);
  if (!firstRowText.includes("스튜디오 제작")) throw new Error("Spread row is missing the Studio button: " + firstRowText);
  const badgeCount = await spreadList.locator(".ngi-platform-badge").count();
  if (!badgeCount) throw new Error("Spread list rows lost their platform badge");
  // KR 검색·쇼핑 badges + provider status
  const detailText = await radar.locator(".ngi-map-detail").innerText();
  if (!detailText.includes("검색·쇼핑")) throw new Error("KR search/shopping platform badge did not render in the country detail");
  if (!detailText.includes("블로그 글감")) throw new Error("Blog topic badge did not render for KR search/shopping rows");
  if (!detailText.includes("폴백")) throw new Error("Curated fallback badge did not render for the fallback KR row");
  if (!detailText.includes("큐레이션 폴백")) throw new Error("KR search/shopping provider status did not report the fallback state");
  const blogButton = spreadList.locator('[data-studio-draft][data-studio-format="blog"]').first();
  if (!(await blogButton.count())) throw new Error("KR search/shopping row is missing the blog-format Studio button");
  if (await krShape.evaluate(node => Boolean(node.closest(".ngi-world-map"))) !== true) throw new Error("World map did not stay mounted after country selection");
  await spreadList.scrollIntoViewIfNeeded();
  await page.waitForTimeout(350);
  await page.screenshot({ path: OUT_DIR + "/local-v4-kr-spread-list-1440.png" });

  // Recent Activity surfaces publish registration status with editor links.
  const activity = radar.locator(".ngi-activity");
  const activityText = await activity.innerText();
  for (const expected of ["임시저장", "발행", "실패", "네이버 블로그", "티스토리", "에디터 열기"]) {
    if (!activityText.includes(expected)) throw new Error("Recent Activity is missing publish status text: " + expected + " in " + activityText);
  }
  if (!(await activity.locator('a[href="https://blog.naver.com/PostWriteForm.naver?logNo=1"]').count())) {
    throw new Error("Recent Activity did not link to the reported editor URL");
  }

  // 5. Studio hand-off from the KR spread list carries the blog format.
  await blogButton.dispatchEvent("click");
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"));
  const studioTopic = await page.locator("#topic").inputValue();
  if (!studioTopic) throw new Error("Studio topic was not filled from the spread list");
  const studioScript = await page.locator("#studio-script").inputValue();
  if (!studioScript.includes("검색·쇼핑 트렌드 글감")) throw new Error("Blog-format script was not loaded into Studio: " + studioScript.slice(0, 80));

  // 6. Publishing view shows the registration panel and queues the Naver blog draft.
  await page.locator('[data-view="publishing"]').first().click();
  await page.waitForFunction(() => document.querySelector("#view-publishing")?.classList.contains("active"));
  const reportList = page.locator("#publish-report-list");
  await reportList.locator("[data-publish-report-item]").first().waitFor({ state: "visible", timeout: 5000 });
  const reportText = await reportList.innerText();
  for (const expected of ["임시저장", "발행", "실패", "경량패딩 추천 3선", "SmartEditor timeout", "에디터 열기"]) {
    if (!reportText.includes(expected)) throw new Error("Publish report panel missing: " + expected);
  }
  const reportState = await page.locator("#publish-report-state").innerText();
  if (!reportState.includes("임시저장 1") || !reportState.includes("발행 1") || !reportState.includes("실패 1")) {
    throw new Error("Publish report state pill is wrong: " + reportState);
  }
  await page.locator("#publish-report-panel").scrollIntoViewIfNeeded();
  await page.waitForTimeout(300);
  await page.screenshot({ path: OUT_DIR + "/local-v4-publish-status-1440.png" });

  // Generate the SEO package from the studio draft, then register it in the publish queue.
  const exportPanel = page.locator("#naver-blog-export");
  await exportPanel.scrollIntoViewIfNeeded();
  await page.locator("#naver-blog-export-refresh").click();
  await page.waitForFunction(() => document.querySelector("#naver-blog-export-queue-register")?.disabled === false);
  await page.locator("#naver-blog-export-queue-register").click();
  await page.waitForFunction(() => document.querySelector("#naver-blog-export-state")?.textContent.includes("패키지"));
  await page.waitForTimeout(300);
  if (!draftPosts.length) throw new Error("Queue register button did not POST a draft to /api/hosted/workspaces/{id}/naver-blog/drafts");
  const draft = draftPosts[0];
  if (!String(draft.post_id).startsWith("nexus-")) throw new Error("Draft post_id is not a NEXUS id: " + draft.post_id);
  if (draft.channel !== "naver_blog" || draft.status !== "pending") throw new Error("Draft channel/status is wrong: " + JSON.stringify({ channel: draft.channel, status: draft.status }));
  if (!draft.title || !Array.isArray(draft.body_lines) || !draft.body_lines.length) throw new Error("Draft payload is missing title/body_lines");
  const manifest = await page.evaluate(async (ws) => {
    const res = await fetch("/api/naver-blog/manifest?workspace_id=" + encodeURIComponent(ws), { headers: { Authorization: "Bearer mock-token" } });
    return res.json();
  }, workspaceId);
  if (!manifest.items?.some(item => item.post_id === draft.post_id && item.status === "pending")) {
    throw new Error("Queued draft did not appear in the watcher manifest");
  }
  // Reload publishing view and confirm the refreshed report list still renders.
  await page.locator('[data-view="dashboard"]').first().click();
  await page.waitForFunction(() => document.querySelector("#view-dashboard")?.classList.contains("active"));
  await radar.locator(".ngi-market-map").scrollIntoViewIfNeeded();
  await page.waitForTimeout(400);
  await page.screenshot({ path: OUT_DIR + "/local-v4-complete-1440.png" });
  await page.screenshot({ path: OUT_DIR + "/local-v4-complete-full-1440.png", fullPage: true });

  console.log(JSON.stringify({
    result: "passed",
    checks: [
      "revenue-chips", "news-excluded-by-default", "chip-filter-no-refetch", "include-news-toggle-refetch",
      "kr-spread-list", "spread-countries", "revenue-badge", "search-shopping-badges", "fallback-status",
      "recent-activity-publish-status", "studio-blog-handoff", "publish-report-panel", "queue-register-manifest"
    ],
    draft_post_id: draft.post_id,
    draft_title: draft.title,
    draft_body_lines: draft.body_lines.length,
    draft_tags: draft.tags,
    spread_rows: rowCount,
    screenshots: [
      OUT_DIR + "/local-v4-complete-1440.png",
      OUT_DIR + "/local-v4-kr-spread-list-1440.png",
      OUT_DIR + "/local-v4-chip-ai-tech-1440.png",
      OUT_DIR + "/local-v4-publish-status-1440.png"
    ]
  }));
} finally {
  await browser.close();
}
