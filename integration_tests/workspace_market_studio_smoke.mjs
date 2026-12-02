import { chromium } from "playwright";
import { mkdir } from "node:fs/promises";

await mkdir("artifacts", { recursive: true });

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1365, height: 900 } });
const workspaceId = "wsp_22222222-2222-4222-8222-222222222222";
const requests = [];
let voicePreviewBody = null;
let createJobBody = null;
const trends = [
  { region: "KR", topic: "Korea AI Creator Trend", source_name: "Google Trends KR", source_url: "https://trends.google.com/trending?geo=KR", rank_no: 1, source_rank: 1, source_score: 82, source_score_label: "Approximate traffic", observed_at: "2026-12-02T00:00:00Z", history: [] },
  { region: "US", topic: "US Robotics Trend", source_name: "Google Trends US", source_url: "https://trends.google.com/trending?geo=US", rank_no: 1, source_rank: 1, source_score: 79, history: [] },
  { region: "JP", topic: "Japan Anime Trend", source_name: "Google Trends JP", source_url: "https://trends.google.com/trending?geo=JP", rank_no: 1, source_rank: 1, source_score: 74, history: [] },
  { region: "GB", topic: "UK Climate Trend", source_name: "Google Trends GB", source_url: "https://trends.google.com/trending?geo=GB", rank_no: 1, source_rank: 1, source_score: 70, history: [] },
  { region: "CA", topic: "Unsafe Source Scheme Probe", source_name: "Untrusted Test Feed", source_url: "javascript:alert(1)", rank_no: 2, source_rank: 2, history: [] }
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
    if (path.endsWith("/jobs")) return json({ items: [] });
    if (path.endsWith("/topic-queue")) return json({ items: [] });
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
    if (path.endsWith("/analytics")) return json({ status: "not_connected", channels: [] });
    if (path.endsWith("/schedules")) return json({ items: [] });
    if (path.endsWith("/voice-preview") && request.method() === "POST") {
      voicePreviewBody = request.postDataJSON();
      return json({ content_type: "audio/mpeg", audio_base64: "SUQzAwAAAAAA" });
    }
    return json({});
  });

  await page.goto("http://127.0.0.1:4173/workspace.html", { waitUntil: "domcontentloaded" });
  await page.locator("#market-countries .market-country").first().waitFor({ state: "visible", timeout: 10000 });
  if (await page.locator("#market-countries .market-country").count() !== 4) throw new Error("Expected four observed market cards");
  if (!(await page.locator("#market-hot-signals").innerText()).includes("Korea AI Creator Trend")) throw new Error("Market hot-signal feed did not render the API result");
  if (!(await page.locator("#global-market-kpis").innerText()).includes("4/46")) throw new Error("Global coverage KPI did not distinguish configured and observed markets");
  if (!(await page.locator("#cross-market-topics").innerText()).includes("Shared AI Trend")) throw new Error("Cross-market overlap analysis did not render");
  if (!(await page.locator("#global-trend-timeline").innerText()).includes("마이그레이션이 아직 적용되지 않았습니다")) throw new Error("Missing trend-history schema was incorrectly presented as an empty history");
  if (!(await page.locator("#category-breakdown").innerText()).includes("Future Leak")) throw new Error("Category intelligence did not render");
  if (await page.locator("#market-hot-signals [data-start-hot-trend]").count() !== 5) throw new Error("Dashboard hot signals must expose direct Studio actions");
  if (await page.locator('#market-hot-signals a[href^="javascript:"]').count() !== 0) throw new Error("Dashboard rendered an unsafe source URL as a clickable link");
  await page.locator('#market-hot-signals [data-start-hot-trend="0"]').click();
  if (!(await page.locator("#view-studio").evaluate(node => node.classList.contains("active")))) throw new Error("Dashboard hot trend did not open Studio");
  if (await page.locator("#topic").inputValue() !== "Korea AI Creator Trend" || !(await page.locator("#studio-source-context").innerText()).includes("Google Trends KR")) {
    throw new Error("Dashboard trend action did not transfer topic and source provenance into Studio");
  }
  await page.locator('[data-view="dashboard"]').click();
  if (!(await page.locator("#view-dashboard").evaluate(node => node.classList.contains("active")))) throw new Error("Could not return to dashboard after direct Studio handoff");
  if (!(await page.locator(".coverage-details").evaluate(node => node.open))) await page.locator(".coverage-details summary").click();
  if (!(await page.locator("#country-coverage-list").innerText()).includes("미관측")) throw new Error("Unobserved markets must be distinguished from zero-trend markets");
  if (!(await page.locator("#trend-region-filter").innerText()).includes("독일")) throw new Error("Country filter did not include configured but currently unobserved markets");

  await page.locator('[data-market-region="KR"]').click();
  if (!(await page.locator("#view-discovery").evaluate(node => node.classList.contains("active")))) throw new Error("Selecting a country did not open Discovery");
  if (await page.locator("#trend-region-filter").inputValue() !== "KR") throw new Error("Country selection did not apply the matching region filter");
  if (await page.locator('#trends a[href^="javascript:"]').count() !== 0) throw new Error("Discovery rendered an unsafe source URL as a clickable link");
  await page.locator('[data-start-trend="Korea AI Creator Trend"]').click();
  if (!(await page.locator("#view-studio").evaluate(node => node.classList.contains("active")))) throw new Error("Selected trend did not navigate to Studio");
  if (await page.locator("#topic").inputValue() !== "Korea AI Creator Trend" ||
      await page.locator("#studio-title").inputValue() !== "Korea AI Creator Trend") throw new Error("Selected trend was not transferred into the Studio brief");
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
  await page.locator("#external-tts-consent").check();
  await page.locator("#voice-preview-generate").click();
  await page.waitForFunction(() => document.querySelector("#voice-preview-status")?.textContent.includes("음성 샘플 생성 완료"));
  if (!voicePreviewBody || voicePreviewBody.external_tts_consent !== true ||
      voicePreviewBody.voice_profile !== "ko-KR-InJoonNeural" ||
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

  // The header theme switcher must apply each distinct theme immediately,
  // including its own accent and dashboard information hierarchy.
  const themeOptions = [
    { layout: "intelligence", theme: "spotify", accent: "#1ed760" },
    { layout: "creator", theme: "pinterest", accent: "#e60023" },
    { layout: "global", theme: "runwayml", accent: "#c9ccd1" },
    { layout: "operations", theme: "apple", accent: "#0066cc" }
  ];
  for (const option of themeOptions) {
    await page.locator("#header-layout").selectOption(option.layout);
    await page.waitForFunction(expected => document.documentElement.dataset.theme === expected, option.theme);
    const themeCheck = await page.evaluate(() => ({
      theme: document.documentElement.dataset.theme,
      accent: getComputedStyle(document.documentElement).getPropertyValue("--accent").trim(),
      visibleCopy: [...document.querySelectorAll(".theme-dashboard-context [data-theme-copy]")]
        .filter(node => getComputedStyle(node).display !== "none")
        .map(node => node.textContent.trim()).join(" ")
    }));
    if (themeCheck.theme !== option.theme || themeCheck.accent !== option.accent || !themeCheck.visibleCopy) {
      throw new Error("Header theme selector did not apply its complete visual identity: " + JSON.stringify({ option, themeCheck }));
    }
  }

  // Exercise every workspace destination, not just the trend-to-Studio path.
  // Each navigation must clear document, main, active-view and declared nested scroll offsets.
  const menuViews = ["dashboard", "discovery", "studio", "review", "publishing", "analytics", "operations", "settings"];
  let commonShell = null;
  for (const view of menuViews) {
    await page.evaluate(() => {
      window.scrollTo(0, 480);
      const main = document.querySelector(".main");
      if (main) main.scrollTop = 480;
      document.querySelectorAll(".view, [data-scroll-container]").forEach(node => { node.scrollTop = 480; node.scrollLeft = 24; });
    });
    await page.locator('[data-view="' + view + '"]').click();
    await page.evaluate(() => new Promise(resolve =>
      requestAnimationFrame(() => requestAnimationFrame(resolve))
    ));
    await page.waitForFunction(name => {
      const main = document.querySelector(".main");
      return document.querySelector("#view-" + name)?.classList.contains("active") &&
        window.scrollY <= 2 && (document.scrollingElement?.scrollTop || 0) <= 2 &&
        (main?.scrollTop || 0) <= 2 &&
        [...document.querySelectorAll(".view, [data-scroll-container]")].every(node => node.scrollTop <= 2 && node.scrollLeft <= 2);
    }, view);
    const geometry = await page.evaluate(() => {
      const main = document.querySelector(".main");
      const top = document.querySelector(".top");
      const active = document.querySelector(".view.active");
      const first = active?.firstElementChild;
      return {
        mainTop: main?.getBoundingClientRect().top ?? null,
        topHeaderTop: top?.getBoundingClientRect().top ?? null,
        activeViewTop: active?.getBoundingClientRect().top ?? null,
        firstContentTop: first?.getBoundingClientRect().top ?? null
      };
    });
    if (commonShell === null) commonShell = geometry;
    for (const key of ["mainTop", "topHeaderTop", "activeViewTop", "firstContentTop"]) {
      if (geometry[key] === null || Math.abs(geometry[key] - commonShell[key]) > (key === "firstContentTop" ? 8 : 2)) {
        throw new Error("Workspace menu destination does not share a consistent top alignment (" + view + "): " + JSON.stringify({ baseline: commonShell, current: geometry }));
      }
    }
  }

  // Re-run the top-alignment contract under every visual theme, not only the
  // default theme. Theme changes alter card geometry and content hierarchy.
  for (const theme of ["spotify", "pinterest", "runwayml", "apple"]) {
    await page.locator('[data-view="settings"]').click();
    await page.locator('[data-layout-choice="' + ({spotify:"intelligence",pinterest:"creator",runwayml:"global",apple:"operations"})[theme] + '"]').click();
    await page.waitForFunction(expected => document.documentElement.dataset.theme === expected, theme);
    await page.locator('[data-view="dashboard"]').evaluate(node => node.click());
    await page.waitForFunction(() => document.querySelector("#view-dashboard")?.classList.contains("active"));
    if (!(await page.locator("#market-hot-signals [data-start-hot-trend]").first().isVisible())) {
      throw new Error("Dashboard trend-to-Studio action is hidden in the " + theme + " theme");
    }
    await page.screenshot({ path: "artifacts/nexus-theme-" + theme + ".png", fullPage: true });
    let themeShell = null;
    for (const view of menuViews) {
      await page.evaluate(() => {
        window.scrollTo(0, 480);
        const main = document.querySelector(".main");
        if (main) main.scrollTop = 480;
        document.querySelectorAll(".view, [data-scroll-container]").forEach(node => { node.scrollTop = 480; node.scrollLeft = 24; });
      });
      // The initial pass above exercises real pointer clicks. Here the
      // test has deliberately scrolled the sticky sidebar under the pointer;
      // dispatch the already-covered nav action directly to isolate scroll reset.
      await page.locator('[data-view="' + view + '"]').evaluate(node => node.click());
      await page.evaluate(() => new Promise(resolve =>
        requestAnimationFrame(() => requestAnimationFrame(resolve))
      ));
      await page.waitForFunction(name => {
        const main = document.querySelector(".main");
        return document.querySelector("#view-" + name)?.classList.contains("active") &&
          window.scrollY <= 2 && (document.scrollingElement?.scrollTop || 0) <= 2 &&
          (main?.scrollTop || 0) <= 2 &&
          [...document.querySelectorAll(".view, [data-scroll-container]")].every(node => node.scrollTop <= 2 && node.scrollLeft <= 2);
      }, view);
      const geometry = await page.evaluate(() => {
        const main = document.querySelector(".main");
        const top = document.querySelector(".top");
        const active = document.querySelector(".view.active");
        const first = active?.firstElementChild;
        const sidebar = document.querySelector(".sidebar");
        const nav = document.querySelector(".sidebar .nav");
        const app = document.querySelector(".app");
        const rect = node => {
          const box = node?.getBoundingClientRect();
          return box ? { top: box.top, height: box.height, width: box.width } : null;
        };
        return {
          mainTop: main?.getBoundingClientRect().top ?? null,
          topHeaderTop: top?.getBoundingClientRect().top ?? null,
          activeViewTop: active?.getBoundingClientRect().top ?? null,
          firstContentTop: first?.getBoundingClientRect().top ?? null,
          sidebar: rect(sidebar), nav: rect(nav),
          sidebarDirection: sidebar ? getComputedStyle(sidebar).flexDirection : null,
          navDirection: nav ? getComputedStyle(nav).flexDirection : null,
          appRows: app ? getComputedStyle(app).gridTemplateRows : null
        };
      });
      if (themeShell === null) themeShell = geometry;
      for (const key of ["mainTop", "topHeaderTop", "activeViewTop", "firstContentTop"]) {
        if (geometry[key] === null || Math.abs(geometry[key] - themeShell[key]) > (key === "firstContentTop" ? 8 : 2)) {
          throw new Error("Workspace menu alignment changed under " + theme + " (" + view + "): " + JSON.stringify({ baseline: themeShell, current: geometry }));
        }
      }
      const activeTheme = await page.evaluate(() => document.documentElement.dataset.theme);
      if (activeTheme !== theme) throw new Error("Workspace navigation changed the selected visual theme (" + theme + " -> " + activeTheme + ")");
    }
  }

  await page.setViewportSize({ width: 390, height: 844 });
  await page.locator('[data-view="dashboard"]').click();
  const mobile = await page.evaluate(() => ({ width: innerWidth, scrollWidth: document.documentElement.scrollWidth, cards: [...document.querySelectorAll("#market-countries .market-country")].map(node => {
    const rect = node.getBoundingClientRect(); return rect.width > 0 && rect.left >= 0 && rect.right <= innerWidth;
  }) }));
  if (mobile.scrollWidth > mobile.width + 2 || mobile.cards.length !== 4 || mobile.cards.some(value => !value)) {
    throw new Error("Market-first dashboard does not fit the mobile viewport: " + JSON.stringify(mobile));
  }
  if (!requests.some(item => item.path.endsWith("/trends")) || !requests.some(item => item.path.endsWith("/voice-preview"))) {
    throw new Error("Market or voice preview did not call its authenticated backend endpoint");
  }
  process.stdout.write(JSON.stringify({ result: "passed", marketCountries: 4, trendToStudio: "passed", liveStoryboard: "passed", voicePreviewApi: "passed", workspaceNavigationThemes: ["spotify", "pinterest", "runwayml", "apple"], mobileMarketLayout: "passed" }, null, 2));
} finally {
  await browser.close();
}
