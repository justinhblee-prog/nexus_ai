import { chromium } from "playwright";
import { mkdir, readFile } from "node:fs/promises";

/* Release UI smoke for the 2026-12-17 workspace brief:
   - four selectable visual themes (modern-dark default) with localStorage
   - five core menus in work order with the legacy views kept as sub screens
   - NEXUS ↔ AI Studio bridge (health, assets, generation, offline fallback)
   - Naver Blog SEO package (titles, sections, hashtags, image plan, exports)
   Screenshots are written to NEXUS_SCREENSHOT_DIR (default: screenshots/). */

const SHOT_DIR = process.env.NEXUS_SCREENSHOT_DIR || "screenshots";
await mkdir(SHOT_DIR, { recursive: true });

const browser = await chromium.launch({ headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 950 }, acceptDownloads: true });
const page = await context.newPage();
const workspaceId = "wsp_22222222-2222-4222-8222-222222222222";
const result = { result: "failed" };
let preferencesSaveBody = null;
let aiStudioJobBody = null;
let aiStudioJobKey = null;
let aiStudioAssetRequests = 0;
let overviewRequests = 0;
let intelligenceRequests = 0;

const fail = message => { throw new Error(message); };
const step = name => { console.error("STEP: " + name); };
const equal = (actual, expected, label) => {
  if (JSON.stringify(actual) !== JSON.stringify(expected)) fail(label + ": expected " + JSON.stringify(expected) + " but got " + JSON.stringify(actual));
};

const themePalettes = {
  "modern-dark": { background: "#121417", accent: "#34d399" },
  "clean-light": { background: "#f8fafc", accent: "#4f46e5" },
  "warm-amber": { background: "#1b1917", accent: "#f0b23f" },
  "deep-blue": { background: "#050811", accent: "#4d8dff" }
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

  /* Standalone AI Studio server (project default http://127.0.0.1:8000). */
  await page.route("http://127.0.0.1:8000/**", async route => {
    const request = route.request();
    const url = new URL(request.url());
    const json = (value, status = 200) => route.fulfill({ status, contentType: "application/json", headers: { "access-control-allow-origin": "*" }, body: JSON.stringify(value) });
    if (url.pathname === "/health") return json({ ok: true, version: "0.7.0-mock" });
    if (url.pathname === "/v1/assets") {
      aiStudioAssetRequests += 1;
      if ((url.searchParams.get("workspace_id") || "") !== "nexus-studio") return json({ detail: "workspace not found" }, 404);
      return json({ items: [
        { asset_id: "asset-1111", asset_kind: "image", media_type: "image/png", size_bytes: 204800 },
        { asset_id: "asset-2222", asset_kind: "image", media_type: "image/jpeg", size_bytes: 512000 }
      ] });
    }
    if (url.pathname === "/v1/generation-jobs" && request.method() === "POST") {
      aiStudioJobBody = request.postDataJSON();
      aiStudioJobKey = request.headers()["idempotency-key"] || null;
      return json({ job_id: "job-ai-studio-0001", status: "queued", workspace_id: aiStudioJobBody.workspace_id, category: aiStudioJobBody.category, resolution: aiStudioJobBody.resolution, created_at: new Date().toISOString() }, 202);
    }
    if (url.pathname === "/v1/generation-jobs") return json([]);
    return json({ detail: "not found" }, 404);
  });
  /* Unreachable server, used to prove the offline sample fallback. */
  await page.route("http://127.0.0.1:9/**", route => route.abort());

  await page.route("http://127.0.0.1:4173/api/**", async route => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const json = value => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(value) });
    if (path === "/api/__test-loading") {
      const delay = Number(url.searchParams.get("delay") || "600");
      await new Promise(resolve => setTimeout(resolve, delay));
      return json({ ok: true });
    }
    if (path === "/api/hosted/auth-config") return json({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" });
    if (path === "/api/hosted/session") return json({ authenticated: true, user: { user_id: "11111111-1111-4111-8111-111111111111" } });
    if (path === "/api/hosted/workspaces") return json({ items: [{ workspace_id: workspaceId, workspace_name: "NEXUS Release QA", member_role: "owner" }] });
    if (path.endsWith("/overview")) { overviewRequests += 1; return json({ job_count: 6, queued_count: 1, review_pending_count: 2, published_count: 3, active_channel_count: 1, worker_activation: { render: false, upload: false, trends: false, account_deletion: false }, worker_health: "not_observed" }); }
    if (path.endsWith("/channels")) return json({ items: [{ channel_id: "33333333-3333-4333-8333-333333333333", platform: "youtube", display_name: "NEXUS Release Channel", is_active: true }] });
    if (path.endsWith("/jobs") && request.method() === "POST") return json({ job: { job_id: "job-1", stage: "queued" }, idempotent_replay: false });
    if (path.endsWith("/studio-project")) return json({ project: null });
    if (path.endsWith("/studio-assets")) return json({ assets: [] });
    if (path.includes("/jobs/") && path.endsWith("/events")) return json({ items: [] });
    if (path.endsWith("/jobs")) return json({ items: [
      { job_id: "job-1", title: "AI 크리에이터 트렌드 정리", topic: "AI 크리에이터 트렌드", stage: "review_pending", approval_status: "pending", created_at: "2026-12-16T01:00:00Z", channel_id: "33333333-3333-4333-8333-333333333333" },
      { job_id: "job-2", title: "숏폼 편집 자동화", topic: "숏폼 편집 자동화", stage: "published", approval_status: "approved", created_at: "2026-12-15T04:00:00Z", channel_id: "33333333-3333-4333-8333-333333333333" }
    ] });
    if (path.endsWith("/topic-queue")) return json({ items: [] });
    if (path.endsWith("/trend-approvals")) return json({ items: [] });
    if (path.endsWith("/intelligence")) {
      intelligenceRequests += 1;
      return json({
        as_of: "2026-12-16T00:00:00Z",
        trends: [
          { country_code: "KR", topic: "AI 크리에이터 트렌드", category: "technology", source: "Google Trends KR", source_url: "https://trends.google.com/trending?geo=KR", source_rank: 1, source_score: 82, source_score_label: "Approximate traffic", source_status: "success", observed_at: "2026-12-16T00:00:00Z" },
          { country_code: "US", topic: "US Robotics Trend", category: "technology", source: "Google Trends US", source_rank: 1, source_score: 79, source_status: "success" },
          { country_code: "JP", topic: "Japan Anime Trend", category: "entertainment", source: "Google Trends JP", source_rank: 1, source_score: 74, source_status: "success" },
          { country_code: "GB", topic: "UK Climate Trend", category: "news", source: "Google Trends GB", source_rank: 1, source_score: 70, source_status: "success" }
        ],
        country_coverage: ["KR", "US", "JP", "GB", "CA", "DE"].map(region => ({
          region,
          name: ({ KR: "대한민국", US: "미국", JP: "일본", GB: "영국", CA: "캐나다", DE: "독일" })[region] || region,
          coverage_status: ["KR", "US", "JP", "GB"].includes(region) ? "observed" : "not_observed",
          signal_count: ["KR", "US", "JP", "GB"].includes(region) ? 1 : 0,
          successful_source_count: ["KR", "US", "JP", "GB"].includes(region) ? 1 : 0,
          configured_source_count: 1
        })),
        global_summary: { configured_market_count: 46, observed_market_count: 4, observed_signal_count: 4, observed_source_count: 4, coverage_pct: 8.7, coverage_note: "설정된 46개 시장 중 실제 데이터가 관측된 4개 시장만 집계합니다." },
        cross_market_topics: [{ topic: "Shared AI Trend", regions: ["KR", "US"], market_count: 2, source_count: 2 }],
        relationships: [],
        category_summary: [{ category: "Future Leak", regions: ["KR", "US"], signal_count: 2, market_count: 2, source_count: 2 }],
        global_timeseries: [
          { date: "2026-12-10", observation_count: 1, market_count: 1, source_count: 1 },
          { date: "2026-12-11", observation_count: 2, market_count: 1, source_count: 1 },
          { date: "2026-12-12", observation_count: 2, market_count: 2, source_count: 2 },
          { date: "2026-12-13", observation_count: 3, market_count: 2, source_count: 2 },
          { date: "2026-12-14", observation_count: 3, market_count: 3, source_count: 3 },
          { date: "2026-12-15", observation_count: 4, market_count: 3, source_count: 3 },
          { date: "2026-12-16", observation_count: 4, market_count: 4, source_count: 4 }
        ],
        scan: { status: "success", item_count: 4, completed_at: "2026-12-16T00:00:00Z" },
        fallback_scan: null, fallback_scanned_regions: [], fallback_regions: []
      });
    }
    if (path.endsWith("/trends")) return json({ items: [], market_summary: {}, global_summary: { configured_market_count: 46, observed_market_count: 0, observed_signal_count: 0, observed_source_count: 0 }, country_coverage: [], cross_market_topics: [], category_summary: [], scan: { status: "success", item_count: 0 }, observation_store_available: false });
    if (path.endsWith("/preferences") && request.method() === "GET") return json({ configured: true, settings: { locale: "ko", layout: "intelligence", theme: "nexus", accent: "#4d8dff", card: "rounded", density: "comfortable", font: "pretendard", chart: "expanded" }, locale_persisted: true });
    if (path.endsWith("/preferences") && request.method() === "PUT") { preferencesSaveBody = request.postDataJSON(); return json({ ok: true, locale_persisted: true }); }
    if (path.endsWith("/analytics")) return json({ status: "not_connected", channels: [] });
    if (path.endsWith("/schedules")) return json({ items: [] });
    if (path.endsWith("/social/platforms")) return json({ items: [] });
    if (path.endsWith("/social/connections")) return json({ items: [] });
    return json({});
  });

  await page.goto("http://127.0.0.1:4173/workspace.html", { waitUntil: "domcontentloaded" });
  await page.waitForSelector(".nav [data-menu]", { timeout: 15000 });
  await page.waitForFunction(() => document.documentElement.dataset.theme === "nexus");

  step("five core menus");
  /* ------------------------------------------------ five core menus ----- */
  const menuOrder = await page.$$eval(".nav [data-menu]", nodes => nodes.map(node => [node.dataset.menu, node.dataset.view, node.innerText.replace(/\s+/g, " ").trim()]));
  equal(menuOrder.map(item => item[0]), ["intelligence", "studio", "approve", "insights", "setup"], "Five core menus in work order");
  equal(menuOrder.map(item => item[1]), ["dashboard", "studio", "review", "analytics", "settings"], "Core menu primary views");
  const menuLabels = menuOrder.map(item => item[2]).join("|");
  if (!menuLabels.includes("인텔리전스") || !menuLabels.includes("승인 · 배포") || !menuLabels.includes("성과 분석")) {
    fail("Core menu labels did not follow the requested order: " + menuLabels);
  }
  const navViews = await page.$$eval(".nav [data-view]", nodes => nodes.map(node => node.dataset.view));
  equal(navViews.length, 8, "Every legacy view stays reachable from the navigation");
  const subViews = await page.$$eval(".nav .nav-sub [data-view]", nodes => nodes.map(node => node.dataset.view));
  equal(subViews, ["discovery", "publishing", "operations"], "Sub screens for 인텔리전스, 승인·배포 and 설정");

  const menuExpectations = [
    ["intelligence", "view-dashboard"],
    ["studio", "view-studio"],
    ["approve", "view-review"],
    ["insights", "view-analytics"],
    ["setup", "view-settings"]
  ];
  for (const [menu, view] of menuExpectations) {
    await page.locator(`.nav [data-menu="${menu}"]`).click();
    await page.waitForFunction(target => document.querySelector("#" + target)?.classList.contains("active"), view);
    const groupActive = await page.locator(`.nav [data-menu="${menu}"]`).evaluate(node => node.classList.contains("is-group-active"));
    if (!groupActive) fail("Core menu did not keep its active group state: " + menu);
    const tabCount = await page.locator(`#${view} > .view-tabs .view-tab`).count();
    const multiScreen = ["view-dashboard", "view-discovery", "view-review", "view-publishing", "view-settings", "view-operations"].includes(view);
    if (multiScreen && tabCount < 2) fail("Core menu view has no sub-screen tabs: " + view);
    if (!multiScreen && tabCount !== 0) fail("Single-screen core menu grew unexpected tabs: " + view);
  }
  await page.locator('.nav [data-menu="intelligence"]').click();
  await page.locator('.nav .nav-sub [data-view="discovery"]').click();
  await page.waitForFunction(() => document.querySelector("#view-discovery")?.classList.contains("active"));
  if (!(await page.locator('.nav [data-menu="intelligence"]').evaluate(node => node.classList.contains("is-group-active")))) {
    fail("Sub screen navigation dropped its parent core menu state");
  }
  await page.locator('.nav [data-menu="intelligence"]').click();

  step("four themes");
  /* ----------------------------------------------------- four themes ---- */
  const themeNames = await page.$$eval("[data-theme-choice]", nodes => nodes.map(node => node.dataset.themeChoice));
  equal(themeNames, ["modern-dark", "clean-light", "warm-amber", "deep-blue"], "Four selectable visual themes");
  equal(await page.locator("#header-theme").count(), 0, "Retired header theme switcher stays removed");
  const themeShots = [];
  await page.locator('.nav [data-menu="intelligence"]').click();
  for (const theme of Object.keys(themePalettes)) {
    await page.locator(`[data-theme-choice="${theme}"]`).click();
    await page.waitForFunction(value => document.documentElement.dataset.nexusTheme === value, theme);
    const applied = await page.evaluate(() => ({
      attribute: document.documentElement.dataset.nexusTheme,
      background: getComputedStyle(document.documentElement).getPropertyValue("--bg").trim(),
      accent: getComputedStyle(document.documentElement).getPropertyValue("--accent").trim(),
      bodyBackground: getComputedStyle(document.body).backgroundColor,
      stored: window.localStorage.getItem("nexus-theme"),
      pressed: [...document.querySelectorAll("[data-theme-choice]")].filter(node => node.getAttribute("aria-pressed") === "true").map(node => node.dataset.themeChoice)
    }));
    if (applied.background !== themePalettes[theme].background) fail(`Theme ${theme} did not apply its surface palette: ${JSON.stringify(applied)}`);
    if (applied.accent.toLowerCase() !== themePalettes[theme].accent) fail(`Theme ${theme} did not apply its accent: ${JSON.stringify(applied)}`);
    if (applied.stored !== theme) fail(`Theme ${theme} was not stored in localStorage: ${JSON.stringify(applied)}`);
    equal(applied.pressed, [theme], `Theme ${theme} is the only pressed option`);
    await page.screenshot({ path: `${SHOT_DIR}/theme-${theme}-dashboard.png`, fullPage: true });
    themeShots.push(`${SHOT_DIR}/theme-${theme}-dashboard.png`);
  }
  await page.locator('[data-theme-choice="warm-amber"]').click();
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.waitForSelector(".nav [data-menu]");
  await page.waitForFunction(() => document.documentElement.dataset.nexusTheme === "warm-amber");
  if (!(await page.locator('[data-theme-choice="warm-amber"]').evaluate(node => node.getAttribute("aria-pressed") === "true"))) {
    fail("Stored theme was not restored after reload");
  }

  step("menu screenshots");
  /* -------------------------------- five core menu screenshots -------- */
  await page.locator('[data-theme-choice="modern-dark"]').click();
  await page.waitForFunction(() => document.documentElement.dataset.nexusTheme === "modern-dark");
  const menuShots = [];
  for (const [menu, view] of menuExpectations) {
    await page.locator(`.nav [data-menu="${menu}"]`).click();
    await page.waitForFunction(target => document.querySelector("#" + target)?.classList.contains("active"), view);
    await page.screenshot({ path: `${SHOT_DIR}/menu-${menu}.png`, fullPage: true });
    menuShots.push(`${SHOT_DIR}/menu-${menu}.png`);
  }

  step("ai studio bridge");
  /* ------------------------------------------- AI Studio bridge -------- */
  await page.locator('.nav [data-menu="setup"]').click();
  await page.locator("#ai-studio-url").fill("http://127.0.0.1:8000");
  await page.locator("#ai-studio-test").click();
  await page.waitForFunction(() => document.querySelector("#ai-studio-bridge-state")?.textContent.includes("연결됨"), null, { timeout: 10000 });
  if (!(await page.locator("#ai-studio-health").innerText()).includes("0.7.0-mock")) fail("AI Studio health check did not report the server version");
  await page.screenshot({ path: `${SHOT_DIR}/settings-ai-studio-connection.png`, fullPage: true });

  await page.locator('.nav [data-menu="studio"]').click();
  await page.locator("#ai-studio-workspace").fill("nexus-studio");
  await page.locator("#ai-studio-load").click();
  await page.waitForFunction(() => document.querySelectorAll("#ai-studio-assets .ai-studio-card").length === 2, null, { timeout: 10000 });
  if (aiStudioAssetRequests < 1) fail("AI Studio asset list endpoint was never called");
  await page.locator("#ai-studio-model-url").fill("https://cdn.example.com/model.png");
  await page.locator("#ai-studio-garment-url").fill("https://cdn.example.com/garment.png");
  await page.locator("#ai-studio-prompt").fill("스튜디오 조명, 미니멀 배경");
  await page.locator("#ai-studio-category").selectOption("tops");
  await page.locator("#ai-studio-generate").click();
  await page.waitForFunction(() => document.querySelector("#ai-studio-jobs")?.textContent.includes("job-ai-studio-0001"), null, { timeout: 10000 });
  if (!aiStudioJobBody || aiStudioJobBody.workspace_id !== "nexus-studio" || aiStudioJobBody.category !== "tops") {
    fail("AI Studio generation request body was not built from the panel: " + JSON.stringify(aiStudioJobBody));
  }
  if (!aiStudioJobKey) fail("AI Studio generation request did not send an Idempotency-Key");
  await page.screenshot({ path: `${SHOT_DIR}/studio-ai-studio-assets.png`, fullPage: true });

  step("ai studio offline");
  /* Offline fallback: an unreachable server must degrade to a sample preview. */
  await page.locator('.nav [data-menu="setup"]').click();
  await page.locator("#ai-studio-url").fill("http://127.0.0.1:9");
  await page.locator("#ai-studio-save").click();
  await page.locator("#ai-studio-test").click();
  await page.waitForFunction(() => document.querySelector("#ai-studio-bridge-state")?.textContent.includes("연결 안 됨"), null, { timeout: 20000 });
  await page.locator('.nav [data-menu="studio"]').click();
  await page.locator("#ai-studio-load").click();
  await page.waitForFunction(() => document.querySelectorAll("#ai-studio-assets .ai-studio-sample-tag").length === 3, null, { timeout: 20000 });
  if (!(await page.locator("#ai-studio-status").innerText()).includes("샘플")) fail("Offline AI Studio did not explain the sample fallback");
  await page.screenshot({ path: `${SHOT_DIR}/studio-ai-studio-offline-sample.png`, fullPage: true });

  step("naver package");
  /* ------------------------------------- Naver Blog SEO package -------- */
  await page.locator("#topic").fill("AI 크리에이터 트렌드");
  await page.locator("#studio-title").fill("AI 크리에이터 트렌드 정리");
  await page.locator("#studio-script").fill("Hook\nAI 크리에이터 시장이 빠르게 커지고 있습니다.\n\nBody\n국내외 크리에이터가 같은 도구를 씁니다. 편집 자동화가 핵심입니다. 숏폼 제작 비용이 절반으로 줄었습니다.\n\nPayoff\n다음 트렌드를 미리 잡는 사람이 유리합니다.");
  await page.locator("#studio-scenes").fill("장면 1 · 오프닝 / 시장 그래프\n장면 2 · 핵심 설명 / 편집 자동화 화면\n장면 3 · 결론 / CTA");
  await page.locator("#naver-blog-affiliate-url").fill("https://link.coupang.com/a/nexus123");
  await page.locator("#naver-blog-affiliate-platform").selectOption("coupang");
  await page.waitForFunction(() => document.querySelector("#naver-blog-affiliate-preview-text")?.textContent.includes("쿠팡 파트너스 활동의 일환으로"));
  await page.locator("#naver-blog-generate").click();
  await page.waitForFunction(() => document.querySelectorAll("#naver-blog-result .naver-title").length >= 3);
  const packageState = await page.evaluate(() => ({
    titles: [...document.querySelectorAll("#naver-blog-result .naver-title b")].map(node => node.textContent.trim()),
    sections: [...document.querySelectorAll("#naver-blog-result .naver-section b")].map(node => node.textContent.trim()),
    hashtags: [...document.querySelectorAll("#naver-blog-result .naver-hashtag")].map(node => node.textContent.trim()),
    images: document.querySelectorAll("#naver-blog-result .naver-package-block .item").length,
    exportTitles: document.querySelectorAll("#naver-blog-export-result .naver-title").length,
    affiliateLine: document.querySelector("#naver-blog-result .naver-affiliate-line")?.textContent || "",
    affiliateLink: document.querySelector("#naver-blog-result .naver-affiliate-link")?.textContent || "",
    exportAffiliateLine: document.querySelector("#naver-blog-export-result .naver-affiliate-line")?.textContent || ""
  }));
  if (packageState.titles.length < 3) fail("Naver package did not produce three search titles");
  if (packageState.titles.some(title => Array.from(title).length > 32)) fail("Naver package title exceeded 32 characters: " + JSON.stringify(packageState.titles));
  if (packageState.sections.length < 3) fail("Naver package did not produce sections: " + JSON.stringify(packageState.sections));
  if (packageState.hashtags.length < 10 || packageState.hashtags.length > 15) fail("Naver package hashtag count is out of range: " + packageState.hashtags.length);
  if (packageState.images < 1) fail("Naver package produced no image placement guidance");
  if (packageState.exportTitles < 3) fail("Approval·distribution screen did not receive the package");
  const coupangDisclosure = "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.";
  if (!packageState.affiliateLine.includes(coupangDisclosure)) fail("Coupang disclosure was not rendered in the package: " + packageState.affiliateLine);
  if (!packageState.affiliateLine.includes("쿠팡 파트너스")) fail("Affiliate platform label missing from the package");
  if (!packageState.affiliateLink.includes("https://link.coupang.com/a/nexus123")) fail("Affiliate link missing from the package");
  if (!packageState.exportAffiliateLine.includes(coupangDisclosure)) fail("Approval·distribution export did not receive the affiliate disclosure");
  if (await page.locator("#naver-blog-copy").isDisabled()) fail("Copy action stayed disabled after generating the package");
  if (await page.locator("#naver-blog-disclosure-copy").isDisabled()) fail("Disclosure copy action stayed disabled for an affiliate package");
  if (await page.locator("#naver-blog-export-disclosure-copy").isDisabled()) fail("Distribution disclosure copy action stayed disabled");
  await page.screenshot({ path: `${SHOT_DIR}/studio-naver-blog-package.png`, fullPage: true });

  const markdownDownload = page.waitForEvent("download", { timeout: 10000 });
  await page.locator("#naver-blog-markdown").click();
  const markdown = await markdownDownload;
  if (!/\.md$/.test(markdown.suggestedFilename())) fail("Markdown export did not download a .md file: " + markdown.suggestedFilename());
  const markdownText = await readFile(await markdown.path(), "utf8");
  if (markdownText.split(coupangDisclosure).length - 1 !== 2) fail("Markdown export did not place the disclosure at the top and the bottom");
  if (markdownText.indexOf(coupangDisclosure) > markdownText.indexOf("## 들어가며")) fail("Markdown top disclosure came after the body");
  if (markdownText.lastIndexOf(coupangDisclosure) < markdownText.indexOf("## 마무리")) fail("Markdown bottom disclosure came before the body ended");
  if (!markdownText.includes("제휴 링크: https://link.coupang.com/a/nexus123")) fail("Markdown export lost the affiliate link");
  const htmlDownload = page.waitForEvent("download", { timeout: 10000 });
  await page.locator("#naver-blog-html").click();
  const html = await htmlDownload;
  if (!/\.html$/.test(html.suggestedFilename())) fail("HTML export did not download a .html file: " + html.suggestedFilename());
  const htmlText = await readFile(await html.path(), "utf8");
  if (!htmlText.includes('<p class="affiliate-disclosure" data-placement="top">' + coupangDisclosure + '</p>')) fail("HTML export has no top disclosure");
  if (!htmlText.includes('<p class="affiliate-disclosure" data-placement="bottom">' + coupangDisclosure + '</p>')) fail("HTML export has no bottom disclosure");
  if (!htmlText.includes('href="https://link.coupang.com/a/nexus123"') || !htmlText.includes('rel="sponsored nofollow noopener"')) fail("HTML export lost the sponsored affiliate link");

  /* Changing the affiliate platform refreshes the package without a regenerate click. */
  await page.locator("#naver-blog-affiliate-platform").selectOption("musinsa");
  await page.waitForFunction(() => document.querySelector("#naver-blog-result .naver-affiliate-line")?.textContent.includes("무신사 큐레이터 활동의 일환으로"));
  await page.locator("#naver-blog-affiliate-platform").selectOption("custom");
  await page.waitForFunction(() => !document.querySelector("#naver-blog-affiliate-custom-field").hidden);
  await page.locator("#naver-blog-affiliate-custom").fill("이 포스팅은 제휴 활동의 일환으로 수수료를 제공받습니다.");
  await page.locator("#naver-blog-affiliate-custom").dispatchEvent("change");
  await page.waitForFunction(() => document.querySelector("#naver-blog-result .naver-affiliate-line")?.textContent.includes("제휴 활동의 일환으로 수수료를 제공받습니다"));
  await page.locator("#naver-blog-affiliate-url").fill("javascript:alert(1)");
  await page.locator("#naver-blog-affiliate-url").dispatchEvent("change");
  const invalidStatus = await page.locator("#naver-blog-status").innerText();
  if (!invalidStatus.includes("http:// 또는 https://")) fail("Invalid affiliate link was not refused: " + invalidStatus);
  await page.locator("#naver-blog-affiliate-url").fill("https://link.coupang.com/a/nexus123");
  await page.locator("#naver-blog-affiliate-platform").selectOption("coupang");
  await page.waitForFunction(text => document.querySelector("#naver-blog-result .naver-affiliate-line")?.textContent.includes(text), coupangDisclosure);

  await page.locator('.nav [data-menu="approve"]').click();
  await page.screenshot({ path: `${SHOT_DIR}/approve-naver-blog-export.png`, fullPage: true });

  step("responsive");
  /* --------------------------------------------- responsive checks ----- */
  const widths = [390, 673, 1024, 1180];
  const responsive = [];
  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });
    await page.locator('.nav [data-menu="intelligence"]').click();
    const metrics = await page.evaluate(() => {
      const nav = document.querySelector(".nav");
      const buttons = [...nav.querySelectorAll("[data-view]")];
      return {
        viewport: window.innerWidth,
        document: document.documentElement.scrollWidth,
        navButtons: buttons.length,
        allVisible: buttons.every(button => { const rect = button.getBoundingClientRect(); return rect.width > 0 && rect.left >= 0 && rect.right <= window.innerWidth; }),
        themeVisible: getComputedStyle(document.querySelector(".theme-switcher")).display !== "none"
      };
    });
    responsive.push({ width, ...metrics });
    if (metrics.document > metrics.viewport + 2) fail(`Workspace overflowed at ${width}px: ${JSON.stringify(responsive)}`);
    if (!metrics.allVisible) fail(`Navigation items were clipped at ${width}px: ${JSON.stringify(responsive)}`);
    if (metrics.navButtons !== 8) fail(`Navigation lost a destination at ${width}px: ${JSON.stringify(responsive)}`);
    if (width === 390) {
      if (!metrics.themeVisible) fail("Theme selector disappeared on mobile");
      await page.screenshot({ path: `${SHOT_DIR}/mobile-390-intelligence.png`, fullPage: true });
    }
    if (width === 1024) await page.screenshot({ path: `${SHOT_DIR}/tablet-1024-intelligence.png`, fullPage: true });
  }

  step("release shell at the unfolded Fold width");
  /* ------------------------- one-line header + rail + right panel (900px) --- */
  await page.setViewportSize({ width: 900, height: 1000 });
  await page.locator('.nav [data-menu="intelligence"]').click();
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root .ngi-map-point"), null, { timeout: 15000 });
  await page.waitForTimeout(400);
  const shell = await page.evaluate(() => {
    const shown = selector => {
      const node = document.querySelector(selector);
      if (!node) return false;
      const rect = node.getBoundingClientRect();
      return getComputedStyle(node).display !== "none" && rect.width > 0 && rect.height > 0;
    };
    const sidebar = document.querySelector(".sidebar").getBoundingClientRect();
    const header = document.querySelector("header.top").getBoundingClientRect();
    const frame = document.querySelector(".ngi-map-frame").getBoundingClientRect();
    const detail = document.querySelector(".ngi-map-detail").getBoundingClientRect();
    const layout = document.querySelector(".ngi-map-layout");
    return {
      topModes: shown(".top-modes"),
      viewTabs: shown(".view.active .view-tabs"),
      sidebarWidth: Math.round(sidebar.width),
      sidebarHeight: Math.round(sidebar.height),
      headerHeight: Math.round(header.height),
      mapColumns: getComputedStyle(layout).gridTemplateColumns.split(" ").filter(Boolean).length,
      detailWidth: Math.round(detail.width),
      detailBesideMap: detail.left >= frame.right - 2,
      scrollWidth: document.documentElement.scrollWidth,
      viewport: window.innerWidth
    };
  });
  if (shell.topModes || shell.viewTabs) fail("The duplicate menu layers still render at 900px: " + JSON.stringify(shell));
  if (shell.sidebarWidth > 280 || shell.sidebarHeight < 600) fail("The left navigation is not a full-height rail at 900px: " + JSON.stringify(shell));
  if (shell.headerHeight > 92) fail("The header is not a single line at 900px: " + JSON.stringify(shell));
  if (shell.mapColumns !== 2 || !shell.detailBesideMap) fail("The map and the right country panel stacked at 900px: " + JSON.stringify(shell));
  if (shell.scrollWidth > shell.viewport + 2) fail("The workspace overflows horizontally at 900px: " + JSON.stringify(shell));
  /* The unfolded Fold7 target: a 248-260px country rail beside the map. */
  if (shell.detailWidth < 248 || shell.detailWidth > 260) fail("The country rail is outside the 248-260px target at 900px: " + JSON.stringify(shell));
  await page.screenshot({ path: `${SHOT_DIR}/fold-900-intelligence.png`, fullPage: true });

  step("collapsed intelligence detail drawer");
  /* --------------- the long expert panels stay collapsed until asked ----- */
  const drawerState = await page.evaluate(() => {
    const drawer = document.querySelector("[data-intel-drawer]");
    const firstScreenPanels = [...document.querySelectorAll("[data-intel-drawer] [aria-label]")].map(node => node.getAttribute("aria-label"));
    const quick = document.querySelectorAll(".ngi-quick-action").length;
    const notice = document.querySelector("#notice");
    return {
      exists: Boolean(drawer),
      open: Boolean(drawer?.open),
      groups: [...document.querySelectorAll("[data-intel-group]")].map(node => node.dataset.intelGroup),
      panels: firstScreenPanels,
      hasPipeline: Boolean(document.querySelector(".ngi-pipeline")),
      quick,
      noticePosition: notice ? getComputedStyle(notice).position : null,
      noticeInHeaderRow: notice ? Math.round(notice.getBoundingClientRect().height) : 0,
      kpisAboveMap: Boolean(document.querySelector(".ngi-kpis")?.compareDocumentPosition(document.querySelector(".ngi-market-map")) & Node.DOCUMENT_POSITION_FOLLOWING)
    };
  });
  if (!drawerState.exists || drawerState.open) fail("The intelligence detail drawer must exist and start collapsed: " + JSON.stringify(drawerState));
  if (JSON.stringify(drawerState.groups) !== JSON.stringify(["keywords", "markets", "signals", "trend-monitoring"])) fail("The detail drawer lost a group: " + JSON.stringify(drawerState.groups));
  const drawerText = await page.evaluate(() => document.querySelector("[data-intel-drawer]").textContent);
  for (const label of ["수집 소스 상태", "카테고리별 신호 분포", "국가 간 공통 관측 트렌드", "다국어 동일 주제 분석", "지역별 주요 관측", "실제 관측 키워드 분석", "수집된 트렌드 신호", "공개 피드 수집 상태"]) {
    if (!drawerText.includes(label)) fail("A legacy detail panel is no longer inside the drawer: " + label);
  }
  if (!drawerState.panels.includes("카테고리별 신호 분포") || !drawerState.panels.includes("실제 관측 키워드 분석")) {
    fail("The drawer sections lost their aria labels: " + JSON.stringify(drawerState.panels));
  }
  if (!drawerState.hasPipeline || drawerState.quick < 4) fail("The first screen lost the pipeline or the quick actions: " + JSON.stringify(drawerState));
  if (!drawerState.kpisAboveMap) fail("The KPI strip must stay above the map on the command centre");
  if (drawerState.noticePosition !== "fixed") fail("The sync status line is not a transient toast anymore: " + JSON.stringify(drawerState));
  const collapsedHeight = await page.evaluate(() => Math.round(document.querySelector("[data-intel-drawer]").getBoundingClientRect().height));
  if (collapsedHeight > 90) fail("The collapsed drawer is taller than one row: " + collapsedHeight);
  await page.locator("[data-intel-toggle]").click();
  await page.waitForFunction(() => document.querySelector("[data-intel-drawer]")?.open === true);
  const expanded = await page.evaluate(() => {
    const drawer = document.querySelector("[data-intel-drawer]");
    return {
      open: drawer.open,
      height: Math.round(drawer.getBoundingClientRect().height),
      compactStates: [...document.querySelectorAll("[data-compact-state]")].map(node => node.textContent.trim().slice(0, 40)),
      emptyBoxes: [...document.querySelectorAll("[data-intel-drawer] .ngi-panel-empty:not(.is-compact), [data-intel-drawer] .ngi-empty")]
        .map(node => (node.closest("[aria-label]")?.getAttribute("aria-label") || node.parentElement.className || "?" ) + " · " + Math.round(node.getBoundingClientRect().height) + "px")
    };
  });
  if (!expanded.open || expanded.height < collapsedHeight * 3) fail("Expanding the drawer did not reveal the detail panels: " + JSON.stringify(expanded));
  if (expanded.emptyBoxes.length > 0) fail("A zero-data section still renders as a large empty box: " + JSON.stringify(expanded));
  await page.screenshot({ path: `${SHOT_DIR}/fold-900-detail-expanded.png`, fullPage: true });
  await page.locator("[data-intel-toggle]").click();
  await page.waitForFunction(() => document.querySelector("[data-intel-drawer]")?.open === false);

  step("map callout selects its market");
  const callout = page.locator("#global-intelligence-root .ngi-map-callout").first();
  const calloutCountry = await callout.getAttribute("data-map-country");
  if (!calloutCountry) fail("Map callout cards carry no market code");
  await callout.click();
  await page.waitForFunction(code => {
    const heading = document.querySelector("#global-intelligence-root .ngi-map-detail-head strong");
    return Boolean(heading) && document.querySelector(`.ngi-country-shape.is-selected[data-map-country="${code}"]`);
  }, calloutCountry, { timeout: 15000 });
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${SHOT_DIR}/fold-900-country-selected.png`, fullPage: true });

  step("centred loading overlay");
  await page.evaluate(() => { window.__nexusReleaseLoadingProbe = fetch("/api/__test-loading?delay=650"); });
  const overlay = page.locator("#nexus-network-loading");
  await overlay.waitFor({ state: "visible" });
  const overlayState = await page.evaluate(() => {
    const node = document.querySelector("#nexus-network-loading");
    const card = node.querySelector(".nexus-loading-card").getBoundingClientRect();
    return {
      spinner: Boolean(node.querySelector(".nexus-loading-spinner")),
      centerX: card.left + card.width / 2,
      centerY: card.top + card.height / 2,
      width: window.innerWidth,
      height: window.innerHeight
    };
  });
  if (!overlayState.spinner) fail("The loading overlay has no spinner");
  if (Math.abs(overlayState.centerX - overlayState.width / 2) > 24 || Math.abs(overlayState.centerY - overlayState.height / 2) > 24) {
    fail("The loading overlay is not centred in the window: " + JSON.stringify(overlayState));
  }
  await page.screenshot({ path: `${SHOT_DIR}/loading-overlay.png` });
  await page.evaluate(() => window.__nexusReleaseLoadingProbe);
  await overlay.waitFor({ state: "hidden" });

  step("cached reload");
  const requestsBeforeReload = { overview: overviewRequests, intelligence: intelligenceRequests };
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.waitForSelector(".nav [data-menu]");
  await page.waitForFunction(() => document.querySelector("#notice")?.textContent.includes("저장된 화면 데이터로 즉시 표시했습니다"), null, { timeout: 15000 });
  await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-map-point").length > 0, null, { timeout: 15000 });
  const requestsAfterReload = { overview: overviewRequests, intelligence: intelligenceRequests };
  if (requestsAfterReload.overview !== requestsBeforeReload.overview || requestsAfterReload.intelligence !== requestsBeforeReload.intelligence) {
    fail("A reload inside the 5-minute cache window re-queried the server: " + JSON.stringify({ requestsBeforeReload, requestsAfterReload }));
  }
  await page.screenshot({ path: `${SHOT_DIR}/fold-900-cached-reload.png`, fullPage: true });

  step("jarvis dot-arc command map");
  /* --------------------- Jarvis dot-matrix map + glow arcs (canvas) ----- */
  await page.setViewportSize({ width: 1440, height: 950 });
  await page.locator('.nav [data-menu="intelligence"]').click();
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root .ngi-dot-map")?.__nexusMapHandle, null, { timeout: 15000 });
  await page.waitForTimeout(900);
  const dotMap = await page.evaluate(() => {
    const canvas = document.querySelector("#global-intelligence-root .ngi-dot-map");
    const state = canvas.__nexusMapHandle.getState();
    const rect = canvas.getBoundingClientRect();
    const context = canvas.getContext("2d");
    const sample = context.getImageData(Math.round(canvas.width * 0.5), Math.round(canvas.height * 0.5), 1, 1).data;
    return {
      dots: state.dotCount,
      ambient: state.ambientArcs.length,
      focus: state.focusArcs.length,
      width: Math.round(rect.width),
      height: Math.round(rect.height),
      painted: [sample[0], sample[1], sample[2], sample[3]],
      stage: Boolean(document.querySelector("#global-intelligence-root .ngi-map-stage .ngi-dot-map")),
      countryShapes: document.querySelectorAll("#global-intelligence-root .ngi-country-shape").length,
      kpiSparklines: document.querySelectorAll("#global-intelligence-root .ngi-kpi-sparkline").length,
      kpiSeries: document.querySelectorAll("#global-intelligence-root .ngi-kpi-sparkline .ngi-kpi-spark-line").length
    };
  });
  if (!dotMap.stage || dotMap.dots < 5000) fail("The canvas dot matrix did not sample the world land mass: " + JSON.stringify(dotMap));
  if (dotMap.width < 300 || dotMap.height < 150 || dotMap.painted[3] === 0) fail("The canvas dot map did not paint at 1440px: " + JSON.stringify(dotMap));
  if (dotMap.ambient < 1) fail("The command map drew no arc between observed markets: " + JSON.stringify(dotMap));
  if (dotMap.countryShapes < 170) fail("Country hit targets were removed from the canvas map layer: " + JSON.stringify(dotMap));
  if (dotMap.kpiSparklines !== 4 || dotMap.kpiSeries < 4) fail("Every KPI card must carry a plotted mini SVG sparkline: " + JSON.stringify(dotMap));
  await page.locator('#global-intelligence-root .ngi-country-shape[data-map-country="KR"]').click({ force: true });
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root .ngi-dot-map")?.__nexusMapHandle?.getState()?.selectedRegion === "KR", null, { timeout: 15000 });
  await page.waitForTimeout(400);
  const focusArcs = await page.evaluate(() => document.querySelector("#global-intelligence-root .ngi-dot-map").__nexusMapHandle.getState().focusArcs.map(arc => ({ from: arc.from, to: arc.to, kind: arc.kind })));
  if (!focusArcs.length || !focusArcs.some(arc => arc.from === "KR")) fail("Selecting a market did not highlight its spread arcs: " + JSON.stringify(focusArcs));
  if (!(await page.locator("#global-intelligence-root .ngi-map-detail-head strong").innerText()).includes("대한민국")) fail("Selecting a market on the canvas map did not update the right panel");
  await page.screenshot({ path: `${SHOT_DIR}/command-centre-dots-1440.png`, fullPage: true });
  await page.screenshot({ path: `${SHOT_DIR}/command-centre-map-detail-1440.png`, clip: await page.locator("#global-intelligence-root .ngi-market-map").boundingBox() });
  await page.setViewportSize({ width: 900, height: 1200 });
  await page.waitForTimeout(700);
  const foldMap = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    width: window.innerWidth,
    canvas: Math.round(document.querySelector("#global-intelligence-root .ngi-dot-map").getBoundingClientRect().width),
    detailWidth: Math.round(document.querySelector("#global-intelligence-root .ngi-map-detail").getBoundingClientRect().width)
  }));
  if (foldMap.scrollWidth > foldMap.width + 2 || foldMap.canvas < 150 || foldMap.detailWidth < 248 || foldMap.detailWidth > 260) {
    fail("The dot map broke the Fold7 layout: " + JSON.stringify(foldMap));
  }
  await page.screenshot({ path: `${SHOT_DIR}/command-centre-dots-900.png`, fullPage: true });

  step("studio NLE timeline editor");
  /* ------------------------- Studio NLE (timeline editor) --------------- */
  await page.locator('.nav [data-menu="studio"]').click();
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"));
  await page.locator("#studio-title").fill("AI 크리에이터 트렌드 정리");
  await page.locator("#studio-script").fill("Hook\nAI 크리에이터 시장이 빠르게 커지고 있습니다.\n\nBody\n국내외 크리에이터가 같은 도구를 씁니다. 편집 자동화가 핵심입니다. 숏폼 제작 비용이 절반으로 줄었습니다.\n\nPayoff\n다음 트렌드를 미리 잡는 사람이 유리합니다.");
  await page.locator("#studio-scenes").fill("장면 1 · 오프닝 / 시장 그래프\n장면 2 · 핵심 설명 / 편집 자동화 화면\n장면 3 · 결론 / CTA");
  await page.locator("#nle-duration").selectOption("30000");
  await page.locator("#nle-ai-draft").click();
  await page.waitForFunction(() => {
    const timeline = document.getElementById("studio-nle-editor")?.__nexusNleHandle?.getTimeline?.();
    return Boolean(timeline) && timeline.tracks.every(track => track.clips.length > 0);
  }, null, { timeout: 10000 });
  const nleDraft = await page.evaluate(() => {
    const handle = document.getElementById("studio-nle-editor").__nexusNleHandle;
    const timeline = handle.getTimeline();
    return {
      ratio: timeline.ratio, duration: timeline.duration_ms,
      tracks: timeline.tracks.map(track => track.kind + ":" + track.clips.length),
      timecode: document.getElementById("nle-timecode").textContent,
      clipBlocks: document.querySelectorAll("#nle-tl-tracks .nle-clip").length,
      trimHandles: document.querySelectorAll("#nle-tl-tracks .nle-trim").length,
      lanes: [...document.querySelectorAll("#nle-tl-tracks .nle-lane")].map(node => node.dataset.nleLane),
      canvasRatio: document.getElementById("nle-preview-canvas").dataset.ratio
    };
  });
  if (nleDraft.tracks.join(",") !== "video:3,audio:3,caption:5") fail("AI draft did not lay out the three timeline tracks: " + JSON.stringify(nleDraft));
  if (JSON.stringify(nleDraft.lanes) !== JSON.stringify(["video", "audio", "caption"])) fail("Timeline lost its multi-track lanes: " + JSON.stringify(nleDraft));
  if (nleDraft.clipBlocks < 11 || nleDraft.trimHandles < 22) fail("Timeline clips or trim handles are missing: " + JSON.stringify(nleDraft));
  if (!/^00:00\.0 \/ 00:30\.0$/.test(nleDraft.timecode)) fail("Timecode format mismatch: " + nleDraft.timecode);
  if (nleDraft.canvasRatio !== "9:16") fail("Program monitor did not start on the 9:16 shorts ratio: " + nleDraft.canvasRatio);
  // scrub to the first caption, split the first video clip at the playhead, then undo + redo
  await page.evaluate(() => { const el = document.getElementById("nle-scrubber"); el.value = "3200"; el.dispatchEvent(new Event("input", { bubbles: true })); });
  await page.waitForTimeout(150);
  const scrubState = await page.evaluate(() => document.getElementById("studio-nle-editor").__nexusNleHandle.getState().playMs);
  if (Math.abs(scrubState - 3200) > 30) fail("Playhead scrubber did not move to 3.2s: " + scrubState);
  await page.locator("#nle-tl-tracks .nle-clip.kind-video").first().click();
  await page.locator("#nle-split").click();
  await page.waitForFunction(() => document.getElementById("studio-nle-editor").__nexusNleHandle.getState().timeline.tracks[0].clips.length === 4, null, { timeout: 5000 });
  await page.locator("#nle-undo").click();
  await page.waitForFunction(() => document.getElementById("studio-nle-editor").__nexusNleHandle.getState().timeline.tracks[0].clips.length === 3, null, { timeout: 5000 });
  await page.locator("#nle-redo").click();
  await page.waitForFunction(() => document.getElementById("studio-nle-editor").__nexusNleHandle.getState().timeline.tracks[0].clips.length === 4, null, { timeout: 5000 });
  // 16:9 program-monitor ratio toggle
  await page.locator('[data-nle-ratio="16:9"]').click();
  const ratioDims = await page.locator("#nle-preview-canvas").evaluate(el => ({ w: el.width, h: el.height, ratio: el.dataset.ratio }));
  if (ratioDims.w !== 960 || ratioDims.h !== 540 || ratioDims.ratio !== "16:9") fail("16:9 program monitor ratio failed: " + JSON.stringify(ratioDims));
  await page.locator('[data-nle-ratio="9:16"]').click();
  // timeline JSON export
  const jsonDownload = page.waitForEvent("download", { timeout: 8000 });
  await page.locator("#nle-export-json").click();
  const jsonFile = await jsonDownload;
  const exported = JSON.parse(await readFile(await jsonFile.path(), "utf8"));
  if (exported.version !== 1 || exported.tracks.length !== 3 || exported.tracks[2].clips.length !== 5 || exported.tracks[0].clips.length !== 4) {
    fail("Exported timeline JSON is incomplete: " + JSON.stringify({ version: exported.version, tracks: exported.tracks?.map(t => t.kind + ":" + t.clips.length) }));
  }
  // SRT caption export
  const srtDownload = page.waitForEvent("download", { timeout: 8000 });
  await page.locator("#nle-export-srt").click();
  const srtFile = await srtDownload;
  const srtText = await readFile(await srtFile.path(), "utf8");
  if (!srtText.includes("-->") || !srtText.includes("AI 크리에이터")) fail("SRT caption export is empty: " + srtText.slice(0, 80));
  await page.waitForTimeout(300);
  await page.screenshot({ path: `${SHOT_DIR}/studio-nle-timeline-1440.png`, fullPage: true });
  await page.screenshot({ path: `${SHOT_DIR}/studio-nle-editor-1440.png`, clip: await page.locator("#studio-nle-editor").boundingBox() });
  await page.setViewportSize({ width: 900, height: 1100 });
  await page.waitForTimeout(500);
  const foldNle = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    width: window.innerWidth,
    monitor: Math.round(document.getElementById("nle-preview-canvas").getBoundingClientRect().width),
    timelineScrollable: document.getElementById("nle-tl-scroll").scrollWidth >= document.getElementById("nle-tl-scroll").clientWidth
  }));
  if (foldNle.scrollWidth > foldNle.width + 2 || foldNle.monitor < 100) fail("The NLE broke the Fold7 layout: " + JSON.stringify(foldNle));
  await page.screenshot({ path: `${SHOT_DIR}/studio-nle-timeline-900.png`, fullPage: true });

  Object.assign(result, {
    result: "passed",
    cachedReload: "passed",
    releaseShell900: shell,
    coreMenus: menuOrder.map(item => item[0]),
    legacyViewsKept: navViews.length,
    themes: themeNames,
    themeScreenshots: themeShots,
    menuScreenshots: menuShots,
    aiStudioConnected: "passed",
    aiStudioGenerationBody: { workspace_id: aiStudioJobBody.workspace_id, category: aiStudioJobBody.category, resolution: aiStudioJobBody.resolution },
    aiStudioOfflineFallback: "passed",
    naverPackage: { titles: packageState.titles.length, sections: packageState.sections.length, hashtags: packageState.hashtags.length, imageGuides: packageState.images, affiliateDisclosure: "top+bottom" },
    naverExports: ["markdown", "html"],
    responsive: responsive.map(item => item.width),
    preferencesTheme: preferencesSaveBody?.theme || null,
    dotArcMap: { dots: dotMap.dots, ambientArcs: dotMap.ambient, focusArcs: focusArcs.map(arc => arc.from + ">" + arc.to), kpiSparklines: dotMap.kpiSparklines, foldMap },
    studioNle: { tracks: nleDraft.tracks, timecode: nleDraft.timecode, lanes: nleDraft.lanes, ratio168: ratioDims, exportedTracks: exported.tracks.map(t => t.kind + ":" + t.clips.length), srt: srtFile.suggestedFilename(), foldNle }
  });
  console.log(JSON.stringify(result, null, 2));
} catch (error) {
  console.error(JSON.stringify({ ...result, result: "failed", error: error.message }, null, 2));
  process.exitCode = 1;
} finally {
  await browser.close();
}
