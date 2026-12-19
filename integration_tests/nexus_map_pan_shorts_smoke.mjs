/*
 * Playwright smoke (2026-12-18): map pan/zoom UX + short-form vs blog split + honest facts.
 *
 * 1. Desktop mouse drag pans 1:1 in CSS pixels at any zoom, starting on open ocean
 *    OR on a market hub (the old capture handler swallowed drags that started on a hub),
 *    and a drag never selects a country.
 * 2. Wheel zoom keeps the cursor anchor; ↺ reset returns to 1x / (0,0) immediately.
 * 3. Mobile touch: single-finger drag pans 1:1 without scrolling the page, and a
 *    two-finger pinch zooms around the pinch midpoint.
 * 4. Channel-purpose filter (전체 / 🎬 영상(유튜브·틱톡) / 📝 블로그(검색·쇼핑)) narrows
 *    every panel; short-form rows appear beside blog rows with format badges and
 *    data-studio-format=video|blog.
 * 5. Studio opens the short-form script format for video rows and the blog outline
 *    for 검색·쇼핑 rows.
 * 6. Honest facts: unverified growth % (Google Trends RSS / curated fallback) is never
 *    printed; factual tags (동시 포착 / 순위 / 실시간 포착) and the measured-API note
 *    appear instead; estimated dotted routes are absent and all ambient arcs are
 *    observed shared-topic links.
 */
import { chromium } from "playwright";
import { mkdirSync } from "node:fs";

const OUT_DIR = process.env.NEXUS_SCREENSHOT_DIR || "screenshots";
mkdirSync(OUT_DIR, { recursive: true });
const workspaceId = "wsp_77777777-7777-4777-8777-777777777777";
const BASE = "http://127.0.0.1:4173/workspace.html";
const assert = (cond, msg) => { if (!cond) throw new Error(msg); };
/* Controllable API behaviour for the refresh-loading and timeout-recovery checks. */
let intelligenceDelayMs = 0;
let intelligenceFailureMode = null;
let overviewFailuresRemaining = 0;
let overviewRequests = 0;
let intelligenceRequests = 0;

const trend = (overrides) => ({
  category: "retail", source_status: "success", stale: false, observed_at: "2026-12-18T03:00:00Z",
  revenue_excluded: false, revenue_category: "food_life", revenue_category_label: "푸드·라이프", revenue_category_emoji: "🍽️",
  ...overrides
});

const TRENDS = [
  /* KR blog (검색·쇼핑) — growth_pct carried but unverified (RSS approximate traffic) */
  trend({ topic: "경량패딩 추천", country_code: "KR", source: "Google Trends KR · 검색", source_name: "Google Trends KR · 검색", source_url: "https://trends.google.com/trending?geo=KR",
    source_rank: 1, source_score: 88, source_score_label: "Google Trends approximate search traffic", velocity_pct: 43.0, kr_search_shopping: true, blog_topic: true, source_category: "검색·쇼핑", platform: "검색·쇼핑", revenue_category: "fashion_beauty", revenue_category_label: "패션·뷰티", revenue_category_emoji: "👗" }),
  trend({ topic: "가습기", country_code: "KR", source: "KR 검색·쇼핑 큐레이션", source_name: "KR 검색·쇼핑 큐레이션", source_url: "https://trends.google.com/trending?geo=KR",
    source_status: "fallback", source_rank: 2, source_score: 76, source_score_label: "NEXUS KR 검색·쇼핑 큐레이션 순위", velocity_pct: null, kr_search_shopping: true, curated_fallback: true, blog_topic: true, source_category: "검색·쇼핑", platform: "검색·쇼핑", revenue_category: "living_appliance", revenue_category_label: "리빙·가전", revenue_category_emoji: "🏠" }),
  trend({ topic: "AI안경", country_code: "KR", source: "Google Trends KR", source_name: "Google Trends KR", source_url: "https://trends.google.com/trending?geo=KR",
    source_rank: 3, source_score: 92, source_score_label: "Google Trends approximate search traffic", velocity_pct: 61.0, kr_search_shopping: true, blog_topic: true, source_category: "검색·쇼핑", platform: "검색·쇼핑", revenue_category: "ai_tech", revenue_category_label: "AI·테크", revenue_category_emoji: "🤖" }),
  /* KR short-form video — TikTok, YouTube (with measured views series), Instagram */
  trend({ topic: "숏폼 댄스 챌린지", country_code: "KR", source: "TikTok KR", source_name: "TikTok KR", source_url: "https://www.tiktok.com/discover/dance-challenge",
    source_rank: 1, source_score: 85, source_score_label: "TikTok rank", velocity_pct: 22.5, revenue_category: "comedy_meme", revenue_category_label: "코믹·엔터", revenue_category_emoji: "😂" }),
  trend({ topic: "AI 크리에이터 브이로그", country_code: "KR", source: "YouTube mostPopular KR", source_name: "YouTube mostPopular KR", source_url: "https://www.youtube.com/feed/trending",
    source_rank: 2, source_score: 120000, source_score_label: "YouTube public video views", views: 120000, velocity_pct: 12.0, revenue_category: "ai_tech", revenue_category_label: "AI·테크", revenue_category_emoji: "🤖", video_performance_evidence: true }),
  /* partner markets for cross-market co-observation (same topics captured together) */
  trend({ topic: "숏폼 댄스 챌린지", country_code: "US", source: "TikTok US", source_name: "TikTok US", source_url: "https://www.tiktok.com/discover/dance-challenge", source_rank: 1, source_score: 90, source_score_label: "TikTok rank", velocity_pct: null, revenue_category: "comedy_meme", revenue_category_label: "코믹·엔터", revenue_category_emoji: "😂" }),
  trend({ topic: "숏폼 댄스 챌린지", country_code: "JP", source: "TikTok JP", source_name: "TikTok JP", source_url: "https://www.tiktok.com/discover/dance-challenge", source_rank: 2, source_score: 80, source_score_label: "TikTok rank", velocity_pct: null, revenue_category: "comedy_meme", revenue_category_label: "코믹·엔터", revenue_category_emoji: "😂" }),
  trend({ topic: "경량패딩 추천", country_code: "US", source: "Google Trends US", source_name: "Google Trends US", source_url: "https://trends.google.com/trending?geo=US", source_rank: 2, source_score: 74, source_score_label: "Google Trends approximate search traffic", velocity_pct: 18.0, revenue_category: "fashion_beauty", revenue_category_label: "패션·뷰티", revenue_category_emoji: "👗" }),
  trend({ topic: "경량패딩 추천", country_code: "JP", source: "Google Trends JP", source_name: "Google Trends JP", source_url: "https://trends.google.com/trending?geo=JP", source_rank: 3, source_score: 68, source_score_label: "Google Trends approximate search traffic", velocity_pct: null, revenue_category: "fashion_beauty", revenue_category_label: "패션·뷰티", revenue_category_emoji: "👗" }),
  trend({ topic: "AI 크리에이터 브이로그", country_code: "US", source: "YouTube mostPopular US", source_name: "YouTube mostPopular US", source_url: "https://www.youtube.com/feed/trending", source_rank: 3, source_score: 95000, source_score_label: "YouTube public video views", views: 95000, velocity_pct: 9.5, revenue_category: "ai_tech", revenue_category_label: "AI·테크", revenue_category_emoji: "🤖", video_performance_evidence: true }),
  trend({ topic: "Puffer Jacket Sale", topic_ko: "경량패딩 할인", country_code: "US", source: "Google Trends US", source_name: "Google Trends US", source_url: "https://trends.google.com/trending?geo=US", source_rank: 4, source_score: 64, source_score_label: "Google Trends approximate search traffic", velocity_pct: 18.0, revenue_category: "fashion_beauty", revenue_category_label: "패션·뷰티", revenue_category_emoji: "👗" })
];

const payload = {
  as_of: "2026-12-18T03:00:00Z",
  total: TRENDS.length,
  include_news: false,
  excluded_news_count: 0,
  trends: TRENDS,
  revenue_categories: [
    { key: "fashion_beauty", label: "패션·뷰티", emoji: "👗" },
    { key: "living_appliance", label: "리빙·가전", emoji: "🏠" },
    { key: "ai_tech", label: "AI·테크", emoji: "🤖" },
    { key: "comedy_meme", label: "코믹·엔터", emoji: "😂" },
    { key: "kids_pet", label: "유아·키즈", emoji: "🧸" },
    { key: "food_life", label: "푸드·라이프", emoji: "🍽️" }
  ],
  revenue_summary: { fashion_beauty: 4, living_appliance: 1, ai_tech: 3, comedy_meme: 3 },
  country_coverage: [
    { region: "KR", name: "대한민국", coverage_status: "observed", signal_count: 6, fresh_signal_count: 6, successful_source_count: 3, configured_source_count: 3, observation_count: 18, latest_observed_at: "2026-12-18T03:00:00Z" },
    { region: "US", name: "미국", coverage_status: "observed", signal_count: 3, fresh_signal_count: 3, successful_source_count: 3, configured_source_count: 3, observation_count: 12, latest_observed_at: "2026-12-18T03:00:00Z" },
    { region: "JP", name: "일본", coverage_status: "observed", signal_count: 2, fresh_signal_count: 2, successful_source_count: 2, configured_source_count: 2, observation_count: 6, latest_observed_at: "2026-12-18T03:00:00Z" },
    { region: "DE", name: "독일", coverage_status: "observed", signal_count: 1, fresh_signal_count: 1, successful_source_count: 1, configured_source_count: 1, observation_count: 2, latest_observed_at: "2026-12-18T02:00:00Z" }
  ],
  cross_market_topics: [
    { topic: "숏폼 댄스 챌린지", regions: ["KR", "US", "JP"], market_count: 3, source_count: 3 },
    { topic: "경량패딩 추천", regions: ["KR", "US", "JP"], market_count: 3, source_count: 3 },
    { topic: "AI 크리에이터 브이로그", regions: ["KR", "US"], market_count: 2, source_count: 2 }
  ],
  relationships: [],
  category_summary: [{ category: "retail", regions: ["KR", "US", "JP"], signal_count: 9, market_count: 3, source_count: 4 }],
  global_timeseries: [
    { date: "2026-12-17", observation_count: 8, market_count: 4, source_count: 4 },
    { date: "2026-12-18", observation_count: 11, market_count: 4, source_count: 4 }
  ],
  market_timeseries: [
    { date: "2026-12-18", region: "KR", observation_count: 6 },
    { date: "2026-12-18", region: "US", observation_count: 3 }
  ],
  global_summary: { configured_market_count: 46, observed_market_count: 4, observed_signal_count: 12, observed_source_count: 6, coverage_pct: 8.7 },
  scan: { status: "success", item_count: 12, completed_at: "2026-12-18T03:00:00Z" },
  fallback_scan: null, fallback_scanned_regions: [], fallback_regions: [],
  kr_search_shopping: {
    enabled: true, region: "KR", category: "검색·쇼핑", live_available: true, fallback_active: true,
    sources: {
      google: { name: "Google Trends KR · 검색", status: "success", item_count: 2 },
      curated: { name: "KR 검색·쇼핑 큐레이션", status: "fallback", item_count: 1 }
    },
    updated_at: "2026-12-18T03:00:00Z", item_count: 3
  },
  source_inventory: [
    { id: "youtube", label: "YouTube", purpose: "video", count: 2, connected: true, status: "collected", note: "YouTube Data API · 공개 영상 지표" },
    { id: "tiktok", label: "TikTok", purpose: "video", count: 3, connected: true, status: "collected", note: "TikTok 공개 신호" },
    { id: "instagram", label: "Instagram", purpose: "video", count: 0, connected: false, status: "not_connected", note: "수집 소스 미연결 · 0건" },
    { id: "search_shopping", label: "검색·쇼핑", purpose: "blog", count: 3, connected: true, status: "collected", note: "KR Google Trends RSS · NEXUS 큐레이션" },
    { id: "search_news", label: "검색·뉴스", purpose: "search", count: 3, connected: true, status: "collected", note: "Google Trends RSS · 공개 뉴스 피드" }
  ]
};

const KOREAN_TITLES = {
  "숏폼 댄스 챌린지": "숏폼 댄스 챌린지", "경량패딩 추천": "경량패딩 추천"
};

async function routeApp(page) {
  await page.route("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2", route => route.fulfill({
    status: 200, contentType: "application/javascript",
    body: `window.supabase = { createClient: () => ({ auth: {
      getSession: async () => ({ data: { session: { access_token: "mock-token", user: { id: "11111111-1111-4111-8111-111111111111", email: "owner@nexus.test" } } }, error: null }),
      signOut: async () => ({ error: null })
    } }) };`
  }));
  await page.route("**/api/**", async route => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const json = value => route.fulfill({ status: 200, contentType: "application/json", headers: { "access-control-allow-origin": "*" }, body: JSON.stringify(value) });
    if (path === "/api/hosted/auth-config") return json({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" });
    if (path === "/api/hosted/session") return json({ authenticated: true, user: { user_id: "11111111-1111-4111-8111-111111111111" } });
    if (path === "/api/hosted/workspaces") return json({ items: [{ workspace_id: workspaceId, workspace_name: "NEXUS Pan QA", member_role: "owner" }] });
    if (path.endsWith("/overview")) {
      overviewRequests += 1;
      if (overviewFailuresRemaining > 0) { overviewFailuresRemaining -= 1; return route.abort(); }
      return json({ job_count: 0, queued_count: 0, review_pending_count: 0, published_count: 0, active_channel_count: 1, worker_activation: { render: false, upload: false, trends: false, account_deletion: false } });
    }
    if (path.endsWith("/channels")) return json({ items: [{ channel_id: "33333333-3333-4333-8333-333333333333", platform: "youtube", display_name: "NEXUS QA Channel", is_active: true }] });
    if (path.endsWith("/jobs") || path.endsWith("/topic-queue") || path.endsWith("/trend-approvals") || path.endsWith("/schedules")) return json({ items: [] });
    if (path.endsWith("/intelligence")) {
      intelligenceRequests += 1;
      if (intelligenceDelayMs > 0) await new Promise(resolve => setTimeout(resolve, intelligenceDelayMs));
      if (intelligenceFailureMode === "http500") return route.fulfill({ status: 500, contentType: "application/json", body: JSON.stringify({ detail: "temporary upstream failure" }) });
      return json(payload);
    }
    if (path.endsWith("/translate")) {
      const titles = url.searchParams.getAll("q");
      return json({ target: "ko", provider: "mock_translation", persisted: false, items: titles.map(title => ({ source: title, text: KOREAN_TITLES[title.trim().toLowerCase()] || title, translated: true, reason: "translated" })) });
    }
    if (path.endsWith("/trends")) return json({ items: [], country_coverage: [], cross_market_topics: [], category_summary: [], global_timeseries: [], scan: { status: "success", item_count: 0 } });
    if (path.endsWith("/preferences") && request.method() === "GET") return json({ configured: true, settings: { locale: "ko", layout: "intelligence", theme: "nexus", accent: "#4d8dff", card: "rounded", density: "comfortable", font: "pretendard", chart: "expanded" }, locale_persisted: true });
    if (path.endsWith("/preferences") && request.method() === "PUT") return json({ ok: true, locale_persisted: true });
    if (path.endsWith("/analytics")) return json({ status: "not_connected", channels: [] });
    if (path.includes("/social/")) return json({ items: [] });
    if (path.endsWith("/publish/report")) return json({ items: [], count: 0, history_count: 0, summary: {}, by_channel: {} });
    if (path.endsWith("/naver-blog/manifest")) return json({ items: [], count: 0, pending_statuses: [] });
    return json({});
  });
}

const viewOf = (page) => page.evaluate(() => {
  const canvas = document.querySelector("#global-intelligence-root [data-dot-map]");
  const handle = canvas?.__nexusMapHandle;
  const svg = document.querySelector("#global-intelligence-root .ngi-world-map");
  const stage = document.querySelector("#global-intelligence-root .ngi-map-stage");
  const rect = stage ? stage.getBoundingClientRect() : { left: 0, top: 0, width: 0, height: 0 };
  return {
    state: handle?.getState?.() || null,
    svgTransform: svg ? getComputedStyle(svg).transform : "",
    rect: { left: rect.left, top: rect.top, width: rect.width, height: rect.height },
    scrollY: window.scrollY,
    selected: [...document.querySelectorAll("#global-intelligence-root .ngi-map-point.is-selected")].map(n => n.dataset.mapCountry || "")
  };
});
const waitSettled = (page, timeout = 4000) => page.waitForFunction(() => {
  const s = document.querySelector("#global-intelligence-root [data-dot-map]")?.__nexusMapHandle?.getState?.();
  if (!s) return false;
  return Math.abs(s.goalZoom - s.zoom) < 0.003 && Math.abs(s.goalTx - s.tx) < 1 && Math.abs(s.goalTy - s.ty) < 1
    && Math.abs(s.staticZoom - s.zoom) < 0.02;
}, null, { timeout });

const browser = await chromium.launch({ headless: true });
try {
  /* ============================================================ desktop ===== */
  const context = await browser.newContext({ viewport: { width: 1440, height: 950 } });
  const page = await context.newPage();
  const errors = [];
  page.on("console", m => { if (m.type() === "error" && !/Failed to load resource|net::ERR/.test(m.text())) errors.push(m.text()); });
  page.on("pageerror", e => errors.push("PAGE: " + e.message));
  await routeApp(page);
  await page.goto(BASE, { waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-map-point").length > 0, null, { timeout: 20000 });
  await page.waitForTimeout(1200);

  /* --- honest display + channel split (before zooming) ------------------- */
  const honesty = await page.evaluate(() => {
    const root = document.querySelector("#global-intelligence-root");
    const text = root.innerText;
    const map = root.querySelector(".ngi-market-map");
    const mapText = map ? map.innerText : "";
    const state = root.querySelector("[data-dot-map]").__nexusMapHandle.getState();
    return {
      mapText,
      hasEstimated: root.querySelectorAll(".ngi-map-estimated-route").length,
      legend: root.querySelector(".ngi-route-legend")?.innerText || "",
      honestyNote: root.querySelector("[data-map-honesty-note]")?.textContent || "",
      ambientKinds: [...new Set((state.ambientArcs || []).map(a => a.kind))],
      ambientCount: (state.ambientArcs || []).length,
      focusKinds: [...new Set((state.focusArcs || []).map(a => a.kind))],
      filterChips: [...root.querySelectorAll(".ngi-channel-chip")].map(n => n.textContent.replace(/\s+/g, " ").trim()),
      trendingText: root.querySelector(".ngi-trending")?.innerText || "",
      trendingVideo: [...root.querySelectorAll(".ngi-trending-item[data-channel-purpose='video']")].map(n => n.innerText),
      trendingBlog: [...root.querySelectorAll(".ngi-trending-item[data-channel-purpose='blog']")].map(n => n.innerText),
      trendingFormats: [...root.querySelectorAll(".ngi-trending-item")].map(n => n.querySelector("[data-studio-format]")?.dataset.studioFormat || ""),
      chips: [...root.querySelectorAll(".ngi-topic-chip")].map(n => ({ text: n.textContent.replace(/\s+/g, " ").trim(), purpose: n.dataset.channelPurpose || "" }))
    };
  });
  assert(honesty.hasEstimated === 0, "estimated dotted routes must not be drawn by default: " + honesty.hasEstimated);
  assert(!honesty.legend.includes("추정 경로"), "route legend still advertises estimated routes: " + honesty.legend);
  assert(honesty.legend.includes("다국가 동시 포착 연결") && honesty.legend.includes("전파 인과 아님"), "route legend lost honest wording: " + honesty.legend);
  assert(honesty.honestyNote.includes("실측 시계열 API") && honesty.honestyNote.includes("전파 인과 아님"), "map honesty note missing: " + honesty.honestyNote);
  assert(honesty.ambientKinds.every(k => k === "shared") && honesty.ambientCount >= 2, "ambient arcs must all be observed shared-topic links: " + JSON.stringify(honesty.ambientKinds));
  for (const chipText of honesty.filterChips) {
    assert(/전체|영상\(유튜브·틱톡\)|블로그\(검색·쇼핑\)/.test(chipText), "channel filter chip missing: " + JSON.stringify(honesty.filterChips));
  }
  assert(honesty.filterChips.length === 3, "channel filter must offer 전체 / 영상 / 블로그: " + JSON.stringify(honesty.filterChips));
  assert(honesty.trendingVideo.length >= 1 && honesty.trendingBlog.length >= 1, "Trending Opportunities must show short-form video beside blog: " + JSON.stringify({ video: honesty.trendingVideo.length, blog: honesty.trendingBlog.length }));
  assert(honesty.trendingFormats.includes("video") && honesty.trendingFormats.includes("blog"), "Trending Opportunities studio formats missing: " + JSON.stringify(honesty.trendingFormats));
  assert(honesty.trendingVideo.some(t => /숏폼|틱톡|유튜브/.test(t)), "video badge text missing in Trending Opportunities: " + JSON.stringify(honesty.trendingVideo));
  assert(honesty.trendingBlog.some(t => t.includes("블로그 글감")), "blog badge text missing in Trending Opportunities: " + JSON.stringify(honesty.trendingBlog));
  assert(honesty.chips.some(c => c.purpose === "video") && honesty.chips.some(c => c.purpose === "blog"), "trend chips must include both video and blog topics: " + JSON.stringify(honesty.chips));
  // No unverified growth % on the map or Trending Opportunities (43.0 / 61.0 / 22.5 came from RSS / TikTok rank without a measured series)
  for (const [label, text] of [["map", honesty.mapText], ["trending", honesty.trendingText]]) {
    assert(!/(43|61|22\.5|18\.0?)\s*%/.test(text), "unverified growth % leaked into " + label + ": " + text.slice(0, 400));
    assert(!/▲ (43|61|22|18)/.test(text), "unverified ▲ growth leaked into " + label);
  }
  assert(!honesty.mapText.includes("▲ 43%"), "43% fabricated rise is still shown on the map");
  // The verified YouTube public video views series may show its measured rise (12.0% for KR views)
  assert(/▲ 12(\.0)?%|실측 변화율|실측 시계열 변화율/.test(honesty.mapText + honesty.trendingText), "verified measured growth missing for YouTube views metric");
  const collected = await page.evaluate(() => {
    const root = document.querySelector("#global-intelligence-root");
    return {
      hasSection: Boolean(root.querySelector("[data-collected-feed]")),
      heading: root.querySelector("[data-collected-feed] h3")?.textContent.trim() || "",
      chips: [...root.querySelectorAll("[data-source-chip]")].map(n => ({ id: n.dataset.sourceChip, count: Number(n.dataset.sourceCount), status: n.dataset.sourceStatus, connected: n.dataset.sourceConnected, text: n.innerText.replace(/\s+/g, " ").trim(), title: n.title })),
      catChips: [...root.querySelectorAll("[data-shorts-category-chip]")].map(n => ({ key: n.dataset.shortsCategoryChip, count: Number(n.dataset.shortsCategoryCount), text: n.innerText.replace(/\s+/g, " ").trim() })),
      rows: [...root.querySelectorAll("[data-collected-row]")].map(n => ({ source: n.dataset.collectedSource, purpose: n.dataset.channelPurpose, topic: n.dataset.trendTopic, region: n.dataset.trendRegion, platform: n.dataset.trendPlatform, text: n.innerText.replace(/\s+/g, " ").trim(), format: n.querySelector("[data-studio-format]")?.dataset.studioFormat || "", studio: n.querySelector("[data-studio-draft]")?.textContent.trim() || "" })),
      toggle: { text: root.querySelector("[data-collected-toggle]")?.innerText.replace(/\s+/g, " ").trim() || "", expanded: root.querySelector("[data-collected-toggle]")?.getAttribute("aria-expanded"), bodyHidden: root.querySelector("[data-collected-body]")?.hidden },
      total: root.querySelector("[data-collected-total]")?.textContent.trim() || "",
      scrollBox: (() => { const el = root.querySelector(".ngi-collected-list"); if (!el) return null; const r = el.getBoundingClientRect(); return { h: Math.round(r.height), scrollHeight: el.scrollHeight, overflow: getComputedStyle(el).overflowY }; })()
    };
  });
  assert(collected.hasSection && collected.heading.includes("취합된 트렌드 전체 보기"), "collected trend feed section missing: " + JSON.stringify({ hasSection: collected.hasSection, heading: collected.heading }));
  assert(collected.chips.length === 5, "source chips should list YouTube/TikTok/Instagram/검색·쇼핑/검색·뉴스: " + JSON.stringify(collected.chips));
  const chipById = Object.fromEntries(collected.chips.map(c => [c.id, c]));
  assert(chipById.youtube && chipById.youtube.count === 2 && chipById.youtube.text.includes("YouTube") && chipById.youtube.text.includes("2건"), "YouTube chip count wrong: " + JSON.stringify(chipById.youtube));
  assert(chipById.tiktok && chipById.tiktok.count === 3 && chipById.tiktok.text.includes("TikTok") && chipById.tiktok.text.includes("3건"), "TikTok chip count wrong: " + JSON.stringify(chipById.tiktok));
  assert(chipById.search_shopping && chipById.search_shopping.count === 3 && chipById.search_shopping.text.includes("검색·쇼핑") && chipById.search_shopping.text.includes("3건"), "검색·쇼핑 chip count wrong: " + JSON.stringify(chipById.search_shopping));
  assert(chipById.search_news && chipById.search_news.count === 3 && chipById.search_news.text.includes("검색·뉴스") && chipById.search_news.text.includes("3건"), "검색·뉴스 chip count wrong: " + JSON.stringify(chipById.search_news));
  assert(chipById.instagram && chipById.instagram.count === 0 && chipById.instagram.status === "not_connected" && chipById.instagram.connected === "false", "Instagram missing-source chip must be honestly not connected: " + JSON.stringify(chipById.instagram));
  assert(chipById.instagram.text.includes("0건") && chipById.instagram.text.includes("미연결"), "Instagram chip copy must read 0건 · 미연결: " + JSON.stringify(chipById.instagram.text));
  assert(chipById.instagram.text.match(/Instagram\s*0건 · 미연결/) && /YouTube\s*2건/.test(chipById.youtube.text) && /TikTok\s*3건/.test(chipById.tiktok.text) && /검색·쇼핑\s*3건/.test(chipById.search_shopping.text), "source chip format is not '소스 N건': " + JSON.stringify(collected.chips.map(c => c.text)));
  assert(collected.rows.length === 11 && collected.total === "11", "collected feed must list every collected trend (11): " + JSON.stringify({ rows: collected.rows.length, total: collected.total }));
  assert(collected.toggle.expanded === "true" && collected.toggle.bodyHidden === false, "collected feed should be visible by default: " + JSON.stringify(collected.toggle));
  assert(collected.toggle.text.includes("취합된 트렌드 전체 보기") && collected.toggle.text.includes("11건"), "collected toggle label missing: " + collected.toggle.text);
  assert(collected.scrollBox && collected.scrollBox.overflow === "auto" && collected.scrollBox.h <= 430, "collected list should be a scrollable feed: " + JSON.stringify(collected.scrollBox));
  for (const row of collected.rows) {
    assert(/대한민국|미국|일본|글로벌/.test(row.text), "collected row missing country: " + row.text.slice(0, 120));
    assert(/Google Trends|YouTube|TikTok|Instagram|큐레이션/.test(row.text), "collected row missing source: " + row.text.slice(0, 120));
    assert(/\d{1,2}\. \d{1,2}\.|오전|오후/.test(row.text), "collected row missing observed time: " + row.text.slice(0, 160));
    assert(row.studio.includes("스튜디오 제작"), "collected row missing one-click studio button: " + row.studio);
    assert(row.format === (row.purpose === "blog" ? "blog" : "video"), "collected row studio format mismatch: " + JSON.stringify(row));
  }
  // The collection summary shows the five confirmed short-form categories in order.
  assert(collected.catChips.length === 5, "collected summary must show the five shorts categories: " + JSON.stringify(collected.catChips));
  const expectedCat = { ai_tech: 2, comedy_meme: 3, living_appliance: 0, fashion_beauty: 0, kids_pet: 0 };
  for (const [key, count] of Object.entries(expectedCat)) {
    const chip = collected.catChips.find(c => c.key === key);
    assert(chip && chip.count === count, "shorts category chip count wrong for " + key + ": " + JSON.stringify(chip));
  }
  for (const [key, label] of Object.entries({ ai_tech: "AI·테크", comedy_meme: "코미디·밈", living_appliance: "리빙·꿀템", fashion_beauty: "패션·뷰티", kids_pet: "펫·키즈" })) {
    const chip = collected.catChips.find(c => c.key === key);
    assert(chip.text.includes(label) && chip.text.includes(expectedCat[key] + "건"), "shorts category chip label/count missing: " + JSON.stringify(chip));
  }
  // Rows that are blog topics use the blog categories (리빙·가전 / 패션·뷰티 / 꿀템 비교).
  const blogRowTexts = collected.rows.filter(r => r.purpose === "blog").map(r => r.text);
  assert(blogRowTexts.some(t => t.includes("패션·뷰티")) && blogRowTexts.some(t => t.includes("리빙·가전")) && blogRowTexts.some(t => t.includes("꿀템 비교")), "blog rows must use blog-centric categories: " + JSON.stringify(blogRowTexts));
  const foreign = collected.rows.find(r => r.topic === "Puffer Jacket Sale");
  assert(foreign && foreign.text.includes("경량패딩 할인") && foreign.text.includes("Puffer Jacket Sale"), "foreign trend must show Korean title with original: " + JSON.stringify(foreign));
  const videoFeed = collected.rows.filter(r => r.purpose === "video");
  const blogFeed = collected.rows.filter(r => r.purpose === "blog");
  assert(videoFeed.length === 5 && blogFeed.length === 3, "collected feed channel split wrong: " + JSON.stringify({ video: videoFeed.length, blog: blogFeed.length }));
  // Toggle collapses and re-opens the list without losing data.
  await page.locator("[data-collected-toggle]").click();
  let feedState = await page.evaluate(() => ({ hidden: document.querySelector("[data-collected-body]").hidden, expanded: document.querySelector("[data-collected-toggle]").getAttribute("aria-expanded") }));
  assert(feedState.hidden === true && feedState.expanded === "false", "collected feed toggle did not collapse: " + JSON.stringify(feedState));
  await page.screenshot({ path: `${OUT_DIR}/pan-shorts-collected-feed-collapsed.png` });
  await page.locator("[data-collected-toggle]").click();
  feedState = await page.evaluate(() => ({ hidden: document.querySelector("[data-collected-body]").hidden, expanded: document.querySelector("[data-collected-toggle]").getAttribute("aria-expanded"), rows: document.querySelectorAll("[data-collected-row]").length }));
  assert(feedState.hidden === false && feedState.expanded === "true" && feedState.rows === 11, "collected feed toggle did not reopen: " + JSON.stringify(feedState));
  await page.locator("[data-collected-feed]").scrollIntoViewIfNeeded();
  await page.waitForTimeout(200);
  await page.screenshot({ path: `${OUT_DIR}/pan-shorts-collected-feed.png` });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.waitForTimeout(200);
  await page.screenshot({ path: `${OUT_DIR}/pan-shorts-desktop-overview.png` });

  /* --- select KR: spread list needs video rows beside blog rows ---------- */
  const krShape = page.locator('#global-intelligence-root .ngi-country-shape[data-map-country="KR"]');
  await krShape.dispatchEvent("click");
  await page.waitForFunction(() => document.querySelector(".ngi-map-detail")?.textContent.includes("이 나라에서 퍼지는 트렌드 Top"), null, { timeout: 8000 });
  await page.waitForTimeout(500);
  const spreadInfo = await page.evaluate(() => {
    const rows = [...document.querySelectorAll("[data-country-spread-list] [data-country-spread-row]")];
    return rows.map(row => ({
      purpose: row.dataset.channelPurpose || "",
      text: row.innerText.replace(/\s+/g, " "),
      format: row.querySelector("[data-studio-format]")?.dataset.studioFormat || "",
      badge: row.querySelector("[data-channel-badge]")?.textContent.trim() || "",
      facts: [...row.querySelectorAll("[data-fact-tag]")].map(n => n.dataset.factTag)
    }));
  });
  const videoRows = spreadInfo.filter(r => r.purpose === "video");
  const blogRows = spreadInfo.filter(r => r.purpose === "blog");
  assert(spreadInfo.length >= 4, "spread list too short: " + JSON.stringify(spreadInfo));
  assert(videoRows.length >= 1, "short-form video rows were buried from the KR spread list: " + JSON.stringify(spreadInfo));
  assert(blogRows.length >= 1, "blog rows missing from the KR spread list: " + JSON.stringify(spreadInfo));
  assert(spreadInfo[0].purpose !== undefined, "spread rows missing purpose attribute");
  assert(videoRows.every(r => r.text.includes("스튜디오 제작") && r.format === "video"), "video rows must carry data-studio-format=video: " + JSON.stringify(videoRows));
  assert(blogRows.every(r => r.text.includes("블로그 글감") && r.format === "blog"), "blog rows must carry 블로그 글감 badge + data-studio-format=blog: " + JSON.stringify(blogRows));
  assert(videoRows.some(r => /유튜브 숏폼|틱톡 숏폼|인스타 숏폼|영상 쇼츠/.test(r.text)), "video format badge text missing: " + JSON.stringify(videoRows));
  assert(spreadInfo.every(r => !/(43|61|22\.5|18\.0?)\s*%/.test(r.text)), "unverified growth % leaked into spread rows: " + JSON.stringify(spreadInfo));
  assert(blogRows.some(r => r.facts.includes("metric") || r.facts.includes("shared")), "blog rows lack factual tags: " + JSON.stringify(blogRows));
  await page.locator("[data-country-spread-list]").scrollIntoViewIfNeeded();
  await page.waitForTimeout(250);
  await page.screenshot({ path: `${OUT_DIR}/pan-shorts-kr-spread-mix.png` });

  /* --- channel-purpose filter narrows every panel without refetch -------- */
  await page.locator('.ngi-channel-chip[data-channel-purpose="video"]').click();
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root").dataset.ngiChannelPurpose === "video");
  await page.waitForTimeout(500);
  const videoOnly = await page.evaluate(() => ({
    purpose: document.querySelector("#global-intelligence-root").dataset.ngiChannelPurpose,
    spread: [...document.querySelectorAll("[data-country-spread-list] [data-country-spread-row]")].map(r => r.dataset.channelPurpose || r.querySelector("[data-studio-format]")?.dataset.studioFormat),
    trending: [...document.querySelectorAll(".ngi-trending-item")].map(n => n.dataset.channelPurpose),
    chips: [...document.querySelectorAll(".ngi-topic-chip")].map(n => n.dataset.channelPurpose || ""),
    mapText: document.querySelector("#global-intelligence-root .ngi-market-map")?.innerText || "",
    selected: [...document.querySelectorAll("#global-intelligence-root .ngi-map-point.is-selected")].map(n => n.dataset.mapCountry),
    collectedPurposes: [...document.querySelectorAll("[data-collected-row]")].map(n => n.dataset.channelPurpose),
    collectedTotal: document.querySelector("[data-collected-total]")?.textContent.trim() || "",
    categoryScope: document.querySelector("[data-revenue-filter]")?.dataset.categoryScope || "",
    revenueChips: [...document.querySelectorAll("[data-revenue-category]")].map(n => n.textContent.replace(/\s+/g, " ").trim())
  }));
  assert(videoOnly.purpose === "video", "channel purpose filter did not apply");
  assert(videoOnly.spread.length > 0 && videoOnly.spread.every(p => p === "video"), "video filter still shows blog rows: " + JSON.stringify(videoOnly.spread));
  assert(videoOnly.trending.length > 0 && videoOnly.trending.every(p => p === "video"), "video filter Trending still mixes blog: " + JSON.stringify(videoOnly.trending));
  assert(!videoOnly.mapText.includes("경량패딩 추천"), "video filter left blog keyword on the map");
  assert(videoOnly.collectedPurposes.length === 5 && videoOnly.collectedPurposes.every(p => p === "video"), "collected feed did not follow the video filter: " + JSON.stringify(videoOnly.collectedPurposes));
  assert(videoOnly.collectedTotal === "5", "collected feed total should reflect the active filter: " + videoOnly.collectedTotal);
  assert(videoOnly.categoryScope === "shorts" && videoOnly.revenueChips.length === 6, "video filter must offer the five shorts category chips + 전체: " + JSON.stringify(videoOnly.revenueChips));
  for (const label of ["AI·테크", "코미디·밈", "리빙·꿀템", "패션·뷰티", "펫·키즈"]) {
    assert(videoOnly.revenueChips.some(t => t.includes(label)), "video category chip missing " + label + ": " + JSON.stringify(videoOnly.revenueChips));
  }

  await page.locator('.ngi-channel-chip[data-channel-purpose="blog"]').click();
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root").dataset.ngiChannelPurpose === "blog");
  await page.waitForTimeout(500);
  const blogOnly = await page.evaluate(() => ({
    spread: [...document.querySelectorAll("[data-country-spread-list] [data-country-spread-row]")].map(r => r.dataset.channelPurpose || ""),
    trending: [...document.querySelectorAll(".ngi-trending-item")].map(n => n.dataset.channelPurpose),
    mapText: document.querySelector("#global-intelligence-root .ngi-market-map")?.innerText || "",
    categoryScope: document.querySelector("[data-revenue-filter]")?.dataset.categoryScope || "",
    revenueChips: [...document.querySelectorAll("[data-revenue-category]")].map(n => n.textContent.replace(/\s+/g, " ").trim())
  }));
  assert(blogOnly.spread.length > 0 && blogOnly.spread.every(p => p === "blog"), "blog filter still shows video rows: " + JSON.stringify(blogOnly.spread));
  assert(blogOnly.categoryScope === "blog" && blogOnly.revenueChips.length === 4, "blog filter must offer 리빙·가전 / 패션·뷰티 / 꿀템 비교 + 전체: " + JSON.stringify(blogOnly.revenueChips));
  for (const label of ["리빙·가전", "패션·뷰티", "꿀템 비교"]) {
    assert(blogOnly.revenueChips.some(t => t.includes(label)), "blog category chip missing " + label + ": " + JSON.stringify(blogOnly.revenueChips));
  }
  assert(!blogOnly.revenueChips.some(t => t.includes("펫·키즈") || t.includes("리빙·꿀템")), "shorts category chips leaked into the blog category filter: " + JSON.stringify(blogOnly.revenueChips));
  // Blog category chip filters within the blog rows without a refetch.
  await page.locator('[data-revenue-category="fashion_beauty"]').click();
  await page.waitForFunction(() => document.querySelectorAll("[data-country-spread-row]").length > 0 && [...document.querySelectorAll("[data-country-spread-row]")].every(r => r.innerText.includes("패션·뷰티")));
  await page.locator('[data-revenue-category=""]').click();
  await page.waitForFunction(() => [...document.querySelectorAll("[data-country-spread-row]")].some(r => r.innerText.includes("리빙·가전")));
  assert(blogOnly.trending.length > 0 && blogOnly.trending.every(p => p === "blog"), "blog filter Trending still mixes video: " + JSON.stringify(blogOnly.trending));
  assert(blogOnly.mapText.includes("경량패딩 추천"), "blog filter did not show the blog keyword");

  await page.locator('.ngi-channel-chip[data-channel-purpose=""]').click();
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root").dataset.ngiChannelPurpose === "");
  await page.waitForTimeout(500);
  await page.screenshot({ path: `${OUT_DIR}/pan-shorts-channel-filter-all.png` });

  /* --- studio hand-off: video row opens shorts format, blog row opens blog */
  const videoBtn = page.locator("[data-country-spread-list] [data-country-spread-row][data-channel-purpose='video'] [data-studio-draft]").first();
  await videoBtn.dispatchEvent("click");
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"), null, { timeout: 6000 });
  const videoStudio = await page.evaluate(() => ({
    format: document.querySelector("#view-studio")?.dataset.studioFormat || "",
    script: document.querySelector("#studio-script")?.value || "",
    scenes: document.querySelector("#studio-scenes")?.value || "",
    badge: document.querySelector("[data-studio-format-badge]")?.textContent || "",
    topic: document.querySelector("#topic")?.value || "",
    notice: document.querySelector("#notice")?.textContent || ""
  }));
  assert(videoStudio.format === "video", "video row did not open the video studio format: " + JSON.stringify(videoStudio));
  for (const marker of ["후킹", "장면 1", "장면 2", "장면 3", "장면 4", "자막", "해시태그"]) {
    assert(videoStudio.script.includes(marker), "shorts script missing " + marker + ": " + videoStudio.script.slice(0, 200));
  }
  assert(/0~3초|4~|장면 1/.test(videoStudio.scenes) && videoStudio.scenes.includes("후킹"), "shorts scene cuts missing: " + videoStudio.scenes);
  assert(videoStudio.badge.includes("숏폼"), "studio format badge not updated: " + videoStudio.badge);
  assert(/숏폼/.test(videoStudio.notice), "studio notice did not mention short-form format: " + videoStudio.notice);
  await page.screenshot({ path: `${OUT_DIR}/pan-shorts-studio-video-format.png` });

  await page.locator('[data-view="dashboard"]').first().click().catch(() => {});
  await page.locator('[data-goto="dashboard"]').first().click().catch(() => {});
  await page.waitForFunction(() => document.querySelector("#view-dashboard")?.classList.contains("active") || document.querySelector("#global-intelligence-root .ngi-market-map"), null, { timeout: 6000 });
  await page.waitForTimeout(400);
  // Ensure KR is still selected and the blog row exists.
  if (!(await page.locator("[data-country-spread-list] [data-country-spread-row][data-channel-purpose='blog']").count())) {
    await page.locator('#global-intelligence-root .ngi-country-shape[data-map-country="KR"]').dispatchEvent("click");
    await page.waitForFunction(() => document.querySelector(".ngi-map-detail")?.textContent.includes("이 나라에서 퍼지는 트렌드 Top"), null, { timeout: 8000 });
    await page.waitForTimeout(400);
  }
  const blogBtn = page.locator("[data-country-spread-list] [data-country-spread-row][data-channel-purpose='blog'] [data-studio-draft]").first();
  await blogBtn.dispatchEvent("click");
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"), null, { timeout: 6000 });
  const blogStudio = await page.evaluate(() => ({
    format: document.querySelector("#view-studio")?.dataset.studioFormat || "",
    script: document.querySelector("#studio-script")?.value || "",
    scenes: document.querySelector("#studio-scenes")?.value || "",
    badge: document.querySelector("[data-studio-format-badge]")?.textContent || ""
  }));
  assert(blogStudio.format === "blog", "blog row did not open the blog studio format: " + JSON.stringify(blogStudio));
  assert(blogStudio.script.includes("검색·쇼핑 트렌드 글감") && blogStudio.scenes.includes("본문"), "blog outline script/scenes missing: " + JSON.stringify(blogStudio));
  assert(!blogStudio.script.includes("장면 1"), "blog hand-off kept the previous shorts script");
  await page.screenshot({ path: `${OUT_DIR}/pan-shorts-studio-blog-format.png` });

  // Fresh dashboard for the map gesture checks (no country selected).
  await page.goto(BASE, { waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-map-point").length > 0, null, { timeout: 20000 });
  await page.waitForTimeout(1200);
  const fresh = await viewOf(page);
  assert(fresh.state.selectedRegion === "" && fresh.selected.length === 0, "fresh dashboard unexpectedly kept a selection");
  // One-click studio hand-off straight from the collected feed (video row → shorts format).
  await page.locator('[data-collected-row][data-channel-purpose="video"] [data-studio-draft]').first().dispatchEvent("click");
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"), null, { timeout: 6000 });
  const feedVideoStudio = await page.evaluate(() => ({ format: document.querySelector("#view-studio")?.dataset.studioFormat || "", script: document.querySelector("#studio-script")?.value || "", topic: document.querySelector("#topic")?.value || "" }));
  assert(feedVideoStudio.format === "video" && feedVideoStudio.script.includes("장면 1") && feedVideoStudio.script.includes("후킹"), "collected feed video row did not load the shorts studio format: " + JSON.stringify(feedVideoStudio));
  // … and back to a fresh dashboard for the blog row hand-off.
  await page.goto(BASE, { waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-map-point").length > 0, null, { timeout: 20000 });
  await page.waitForTimeout(900);
  await page.locator('[data-collected-row][data-channel-purpose="blog"] [data-studio-draft]').first().dispatchEvent("click");
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"), null, { timeout: 6000 });
  const feedBlogStudio = await page.evaluate(() => ({ format: document.querySelector("#view-studio")?.dataset.studioFormat || "", script: document.querySelector("#studio-script")?.value || "" }));
  assert(feedBlogStudio.format === "blog" && feedBlogStudio.script.includes("검색·쇼핑 트렌드 글감"), "collected feed blog row did not load the blog studio outline: " + JSON.stringify(feedBlogStudio));
  await page.goto(BASE, { waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-map-point").length > 0, null, { timeout: 20000 });
  await page.waitForTimeout(1000);

  /* --- desktop mouse: zoom, drag 1:1, hub-start drag, reset, wheel anchor */
  const zoomIn = page.locator('#global-intelligence-root [data-map-zoom="in"]');
  await zoomIn.click();
  await waitSettled(page);
  const zoomOnce = (await viewOf(page)).state.zoom;
  assert(zoomOnce > 1.3 && zoomOnce <= 1.5, "zoom-in button did not zoom: " + zoomOnce);
  await zoomIn.click();
  await waitSettled(page);
  let view = await viewOf(page);
  assert(view.state.zoom > 1.8, "second zoom-in did not zoom: " + view.state.zoom);
  assert(view.svgTransform !== "none" && /matrix/.test(view.svgTransform), "overlay transform not applied: " + view.svgTransform);
  await page.screenshot({ path: `${OUT_DIR}/pan-shorts-desktop-zoomed.png` });

  const { rect } = view;
  const cx = rect.left + rect.width / 2, cy = rect.top + rect.height / 2;
  // Drag starting on open ocean (center-ish), move up-left so tx/ty are inside bounds.
  const dx = -110, dy = -55;
  await page.mouse.move(cx, cy);
  await page.mouse.down();
  await page.mouse.move(cx + dx / 2, cy + dy / 2, { steps: 6 });
  await page.mouse.move(cx + dx, cy + dy, { steps: 6 });
  await page.mouse.up();
  await page.waitForTimeout(120);
  let afterDrag = await viewOf(page);
  assert(Math.abs((afterDrag.state.tx - view.state.tx) - dx) <= 1.5, "mouse drag tx is not 1:1: " + JSON.stringify({ before: view.state.tx, after: afterDrag.state.tx, dx }));
  assert(Math.abs((afterDrag.state.ty - view.state.ty) - dy) <= 1.5, "mouse drag ty is not 1:1: " + JSON.stringify({ before: view.state.ty, after: afterDrag.state.ty, dy }));
  assert(afterDrag.selected.length === 0 && afterDrag.state.selectedRegion === "", "mouse drag selected a country: " + JSON.stringify(afterDrag.selected));
  assert(/translate\(/.test(afterDrag.svgTransform) || /matrix/.test(afterDrag.svgTransform), "SVG overlay did not follow the pan");
  // CSS matrix must reflect the same translation/scale as the canvas view.
  const matrix = await page.evaluate(() => new DOMMatrix(getComputedStyle(document.querySelector("#global-intelligence-root .ngi-world-map")).transform));
  assert(Math.abs(matrix.e - afterDrag.state.tx) < 1.5 && Math.abs(matrix.f - afterDrag.state.ty) < 1.5, "SVG/CSS transform drifted from canvas view: " + JSON.stringify({ e: matrix.e, f: matrix.f, tx: afterDrag.state.tx, ty: afterDrag.state.ty }));
  assert(Math.abs(matrix.a - afterDrag.state.zoom) < 0.01, "SVG scale drifted from canvas zoom");
  await page.screenshot({ path: `${OUT_DIR}/pan-shorts-desktop-panned.png` });

  // Drag starting on a market hub: it must PAN, not get swallowed as a hub tap.
  view = await viewOf(page);
  const hubCandidate = await page.evaluate(() => {
    const stage = document.querySelector("#global-intelligence-root .ngi-map-stage").getBoundingClientRect();
    for (const point of document.querySelectorAll("#global-intelligence-root .ngi-map-point")) {
      const dot = point.querySelector(".ngi-map-dot");
      if (!dot) continue;
      const r = dot.getBoundingClientRect();
      const x = r.left + r.width / 2, y = r.top + r.height / 2;
      if (x < stage.left + 36 || x > stage.right - 36 || y < stage.top + 36 || y > stage.bottom - 36) continue;
      const top = document.elementFromPoint(x, y);
      if (top && top.closest(".ngi-map-point") === point) return { code: point.dataset.mapCountry, x, y };
    }
    return null;
  });
  assert(hubCandidate, "no visible hub dot found for hub-start drag test");
  const H = { k: view.state.zoom, W: view.rect.width, Hh: view.rect.height };
  const minTx = -(H.k - 1) * H.W, minTy = -(H.k - 1) * H.Hh;
  // Move toward the centre of the allowed pan range so the drag never hits a bound.
  const hdx = (view.state.tx - 45 >= minTx) ? -45 : 45;
  const hdy = (view.state.ty + 45 <= 0) ? 45 : -45;
  const hx = hubCandidate.x, hy = hubCandidate.y;
  await page.mouse.move(hx, hy);
  await page.mouse.down();
  await page.mouse.move(hx + hdx / 2, hy + hdy / 2, { steps: 5 });
  await page.mouse.move(hx + hdx, hy + hdy, { steps: 5 });
  await page.mouse.up();
  await page.waitForTimeout(120);
  afterDrag = await viewOf(page);
  assert(Math.abs((afterDrag.state.tx - view.state.tx) - hdx) <= 1.5 && Math.abs((afterDrag.state.ty - view.state.ty) - hdy) <= 1.5,
    "drag starting on hub " + hubCandidate.code + " did not pan 1:1: " + JSON.stringify({ before: [view.state.tx, view.state.ty], after: [afterDrag.state.tx, afterDrag.state.ty], hdx, hdy, hub: hubCandidate }));
  assert(afterDrag.state.selectedRegion === "" && afterDrag.selected.length === 0, "hub-start drag also selected a country/opened clue: " + JSON.stringify(afterDrag.selected));
  assert(afterDrag.state.focusArcs.length === 0, "hub drag opened clue arcs");

  // Wheel zoom toward the cursor keeps the map point under the cursor anchored.
  view = await viewOf(page);
  const anchorClientX = view.rect.left + view.rect.width * 0.62, anchorClientY = view.rect.top + view.rect.height * 0.42;
  const anchorBefore = await page.evaluate(([x, y]) => {
    const s = document.querySelector("#global-intelligence-root [data-dot-map]").__nexusMapHandle.getState();
    const r = document.querySelector("#global-intelligence-root .ngi-map-stage").getBoundingClientRect();
    return { mapX: (x - r.left - s.tx) / s.zoom, mapY: (y - r.top - s.ty) / s.zoom };
  }, [anchorClientX, anchorClientY]);
  await page.mouse.move(anchorClientX, anchorClientY);
  await page.mouse.wheel(0, -240);
  await waitSettled(page);
  const afterWheel = await viewOf(page);
  assert(afterWheel.state.zoom > view.state.zoom + 0.1, "wheel did not zoom in: " + JSON.stringify({ before: view.state.zoom, after: afterWheel.state.zoom }));
  const anchorAfter = await page.evaluate(([x, y]) => {
    const s = document.querySelector("#global-intelligence-root [data-dot-map]").__nexusMapHandle.getState();
    const r = document.querySelector("#global-intelligence-root .ngi-map-stage").getBoundingClientRect();
    return { mapX: (x - r.left - s.tx) / s.zoom, mapY: (y - r.top - s.ty) / s.zoom };
  }, [anchorClientX, anchorClientY]);
  assert(Math.abs(anchorAfter.mapX - anchorBefore.mapX) < 6 && Math.abs(anchorAfter.mapY - anchorBefore.mapY) < 6,
    "wheel zoom drifted from the cursor anchor: " + JSON.stringify({ anchorBefore, anchorAfter }));

  // Reset button returns immediately to 1x / (0,0) and clears the transform.
  await page.locator('#global-intelligence-root [data-map-zoom="reset"]').click();
  await page.waitForTimeout(120);
  const reset = await viewOf(page);
  assert(Math.abs(reset.state.zoom - 1) < 1e-6 && Math.abs(reset.state.tx) < 1e-6 && Math.abs(reset.state.ty) < 1e-6, "reset did not return to 1x/(0,0): " + JSON.stringify(reset.state));
  assert(Math.abs(reset.state.staticZoom - 1) < 1e-6, "reset did not rebuild the 1x static layer: " + reset.state.staticZoom);
  assert(reset.svgTransform === "none" || /matrix\(1, 0, 0, 1, 0, 0\)/.test(reset.svgTransform), "reset left a stale overlay transform: " + reset.svgTransform);

  /* --- ⟳ / top 새로고침: non-blocking loading feedback, completion, failure recovery --- */
  const refreshBefore = intelligenceRequests;
  intelligenceDelayMs = 700;
  await page.locator("#global-intelligence-root [data-intelligence-refresh]").click();
  await page.waitForFunction(() => {
    const root = document.querySelector("#global-intelligence-root");
    const btn = root?.querySelector("[data-intelligence-refresh]");
    const status = root?.querySelector("[data-refresh-status]");
    return Boolean(btn?.classList.contains("is-loading") && btn.getAttribute("aria-busy") === "true"
      && status && !status.hidden && status.textContent.includes("불러오는 중…"));
  }, null, { timeout: 3000 });
  const refreshLoading = await page.evaluate(() => {
    const root = document.querySelector("#global-intelligence-root");
    const btn = root.querySelector("[data-intelligence-refresh]");
    const icon = btn.querySelector(".ngi-refresh-icon");
    const status = root.querySelector("[data-refresh-status]");
    const inline = root.querySelector("[data-inline-loading]");
    const inlineStyle = getComputedStyle(inline);
    const map = root.querySelector(".ngi-market-map");
    const rect = inline.getBoundingClientRect();
    const overlay = document.getElementById("nexus-network-loading");
    return {
      isBusy: btn.getAttribute("aria-busy"),
      anim: icon ? getComputedStyle(icon).animationName : "",
      statusText: status.textContent,
      statusState: status.dataset.state || "",
      inlineRefreshing: inline.classList.contains("is-refreshing"),
      inlineVisible: inline.classList.contains("is-refreshing") && rect.height > 0 && inlineStyle.position === "static" && inlineStyle.visibility !== "hidden",
      inlineText: inline.innerText.trim(),
      mapPoints: root.querySelectorAll(".ngi-map-point").length,
      mapVisible: Boolean(map && map.getBoundingClientRect().height > 100),
      overlayHidden: !overlay || overlay.hidden || getComputedStyle(overlay).display === "none",
      blockingDialog: Boolean(document.querySelector("dialog[open]")),
      statusBesideButton: Boolean(status.compareDocumentPosition(btn) & Node.DOCUMENT_POSITION_FOLLOWING)
    };
  });
  assert(refreshLoading.isBusy === "true", "⟳ button must expose aria-busy=true while loading: " + JSON.stringify(refreshLoading));
  assert(refreshLoading.anim.includes("ngi-refresh-spin"), "⟳ icon has no CSS spin animation: " + JSON.stringify(refreshLoading));
  assert(refreshLoading.statusText.includes("불러오는 중…") && refreshLoading.statusState === "loading", "Header status chip missing 불러오는 중…: " + JSON.stringify(refreshLoading));
  assert(refreshLoading.inlineRefreshing && refreshLoading.inlineVisible && refreshLoading.inlineText.includes("불러오는 중…"), "Inline map loading strip not shown non-blocking: " + JSON.stringify(refreshLoading));
  assert(refreshLoading.mapPoints > 0 && refreshLoading.mapVisible, "Dashboard/map disappeared while refreshing: " + JSON.stringify(refreshLoading));
  assert(refreshLoading.overlayHidden && !refreshLoading.blockingDialog, "Refresh must not cover the screen with a blocking overlay: " + JSON.stringify(refreshLoading));
  assert(refreshLoading.statusBesideButton, "Status chip is not beside the ⟳ button: " + JSON.stringify(refreshLoading));
  await page.screenshot({ path: `${OUT_DIR}/refresh-loading-desktop.png` });

  await page.waitForFunction(() => {
    const root = document.querySelector("#global-intelligence-root");
    const btn = root?.querySelector("[data-intelligence-refresh]");
    const status = root?.querySelector("[data-refresh-status]");
    return Boolean(btn && !btn.classList.contains("is-loading") && btn.getAttribute("aria-busy") === "false"
      && status && status.dataset.state === "done" && status.textContent.includes("동기화 완료"));
  }, null, { timeout: 8000 });
  assert(intelligenceRequests > refreshBefore, "⟳ refresh did not re-request intelligence: " + JSON.stringify({ before: refreshBefore, after: intelligenceRequests }));
  const refreshDone = await page.evaluate(() => {
    const root = document.querySelector("#global-intelligence-root");
    const status = root.querySelector("[data-refresh-status]");
    const live = root.querySelector(".ngi-header .ngi-live");
    const inline = root.querySelector("[data-inline-loading]");
    return { statusText: status.textContent, liveText: live?.textContent || "", inlineRefreshing: inline.classList.contains("is-refreshing"), mapPoints: root.querySelectorAll(".ngi-map-point").length };
  });
  assert(refreshDone.statusText.includes("동기화 완료") && refreshDone.statusText.includes("2026-12-18T03:00:00Z"), "Completion chip lost 동기화 완료/as_of: " + JSON.stringify(refreshDone));
  assert(refreshDone.liveText.includes("2026-12-18T03:00:00Z"), "Header live timestamp was not refreshed: " + JSON.stringify(refreshDone));
  assert(!refreshDone.inlineRefreshing && refreshDone.mapPoints > 0, "Refresh did not clear loading and keep the dashboard: " + JSON.stringify(refreshDone));

  /* Failure path: loading must always clear and show guidance while keeping the dashboard. */
  intelligenceFailureMode = "http500";
  await page.locator("#global-intelligence-root [data-intelligence-refresh]").click();
  await page.waitForFunction(() => {
    const root = document.querySelector("#global-intelligence-root");
    const btn = root?.querySelector("[data-intelligence-refresh]");
    const status = root?.querySelector("[data-refresh-status]");
    return Boolean(btn && !btn.classList.contains("is-loading") && btn.getAttribute("aria-busy") === "false"
      && status && status.dataset.state === "warn" && status.textContent.includes("동기화 지연"));
  }, null, { timeout: 5000 });
  const refreshWarn = await page.evaluate(() => ({
    status: document.querySelector("#global-intelligence-root [data-refresh-status]")?.textContent || "",
    inlineRefreshing: document.querySelector("#global-intelligence-root [data-inline-loading]")?.classList.contains("is-refreshing") || false,
    mapPoints: document.querySelectorAll("#global-intelligence-root .ngi-map-point").length,
    notice: (document.querySelector("#global-intelligence-root .ngi-sync-notice")?.innerText || "").trim()
  }));
  assert(refreshWarn.status.includes("동기화 지연") && refreshWarn.inlineRefreshing === false && refreshWarn.mapPoints > 0, "Failed refresh did not recover loading state with guidance: " + JSON.stringify(refreshWarn));
  assert(refreshWarn.notice.includes("불러오지 못했습니다"), "Failed refresh did not surface inline guidance: " + JSON.stringify(refreshWarn));
  intelligenceFailureMode = null;

  /* Top 새로고침 button: same 불러오는 중… feedback + one automatic retry of a transient network failure. */
  intelligenceDelayMs = 700;
  overviewFailuresRemaining = 1;
  const overviewBefore = overviewRequests;
  await page.locator("#refresh").click();
  await page.waitForFunction(() => {
    const btn = document.getElementById("refresh");
    return Boolean(btn && btn.classList.contains("is-loading") && btn.textContent.includes("불러오는 중…"));
  }, null, { timeout: 3000 });
  const topBusy = await page.evaluate(() => ({
    disabled: document.getElementById("refresh").disabled,
    label: document.getElementById("refresh").textContent,
    ariaBusy: document.getElementById("refresh").getAttribute("aria-busy"),
    giBusy: document.querySelector("#global-intelligence-root [data-intelligence-refresh]")?.classList.contains("is-loading") || false
  }));
  assert(topBusy.disabled && topBusy.label.includes("불러오는 중…") && topBusy.ariaBusy === "true", "Top refresh button has no loading feedback: " + JSON.stringify(topBusy));
  assert(topBusy.giBusy, "GI refresh button did not show loading while the top refresh runs: " + JSON.stringify(topBusy));
  await page.waitForFunction(() => {
    const btn = document.getElementById("refresh");
    const giBtn = document.querySelector("#global-intelligence-root [data-intelligence-refresh]");
    const giStatus = document.querySelector("#global-intelligence-root [data-refresh-status]");
    return Boolean(btn && !btn.disabled && !btn.classList.contains("is-loading") && btn.textContent.trim() === "새로고침"
      && giBtn && !giBtn.classList.contains("is-loading") && giStatus && giStatus.textContent.includes("동기화 완료"));
  }, null, { timeout: 12000 });
  assert(overviewRequests >= overviewBefore + 2, "Transient network failure was not retried once: " + JSON.stringify({ before: overviewBefore, after: overviewRequests }));
  const topDone = await page.evaluate(() => ({
    giStatus: document.querySelector("#global-intelligence-root [data-refresh-status]")?.textContent || "",
    notice: document.getElementById("notice")?.textContent || "",
    syncLabel: document.querySelector("#sync-badge .top-sync-label")?.textContent || ""
  }));
  assert(topDone.giStatus.includes("동기화 완료"), "Top refresh did not end with the 동기화 완료 chip: " + JSON.stringify(topDone));
  assert(!topDone.notice.includes(".."), "Top refresh completion notice has a duplicated period: " + topDone.notice);

  /* Core failure: the grouped error copy must not duplicate periods and must not leave spinners stuck. */
  overviewFailuresRemaining = 5;
  intelligenceDelayMs = 0;
  await page.locator("#refresh").click();
  await page.waitForFunction(() => {
    const notice = document.getElementById("notice");
    return Boolean(notice && notice.textContent.includes("핵심 워크스페이스 데이터를 갱신하지 못했습니다"));
  }, null, { timeout: 8000 });
  const coreFailure = await page.evaluate(() => ({
    notice: document.getElementById("notice")?.textContent || "",
    giStatus: document.querySelector("#global-intelligence-root [data-refresh-status]")?.textContent || "",
    button: { disabled: document.getElementById("refresh").disabled, text: document.getElementById("refresh").textContent, busy: document.getElementById("refresh").getAttribute("aria-busy") },
    mapPoints: document.querySelectorAll("#global-intelligence-root .ngi-map-point").length
  }));
  assert(!coreFailure.notice.includes(".."), "Core sync error copy has a duplicated period: " + coreFailure.notice);
  assert(coreFailure.giStatus.includes("동기화 지연"), "GI refresh state did not return from loading to guidance: " + JSON.stringify(coreFailure));
  assert(!coreFailure.button.disabled && !coreFailure.button.text.includes("불러오는 중") && (coreFailure.button.busy === null || coreFailure.button.busy === "false"), "Top refresh button stayed stuck in loading: " + JSON.stringify(coreFailure));
  assert(coreFailure.mapPoints > 0, "Failed core refresh lost the painted dashboard: " + JSON.stringify(coreFailure));
  overviewFailuresRemaining = 0;

  assert(errors.length === 0, "desktop console errors: " + errors.join(" | "));
  await context.close();

  /* ============================================================= mobile ==== */
  const mobileContext = await browser.newContext({ viewport: { width: 412, height: 915 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
  const mobile = await mobileContext.newPage();
  const mobileErrors = [];
  mobile.on("pageerror", e => mobileErrors.push("PAGE: " + e.message));
  await routeApp(mobile);
  await mobile.goto(BASE, { waitUntil: "domcontentloaded" });
  await mobile.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-map-point").length > 0, null, { timeout: 20000 });
  await mobile.waitForTimeout(1200);

  const touchStyle = await mobile.evaluate(() => {
    const stage = document.querySelector("#global-intelligence-root .ngi-map-stage");
    const canvas = document.querySelector("#global-intelligence-root [data-dot-map]");
    const svg = document.querySelector("#global-intelligence-root .ngi-world-map");
    const shape = document.querySelector("#global-intelligence-root .ngi-country-shape");
    return {
      stageTouch: getComputedStyle(stage).touchAction,
      canvasTouch: getComputedStyle(canvas).touchAction,
      svgTouch: getComputedStyle(svg).touchAction,
      shapeTouch: shape ? getComputedStyle(shape).touchAction : "",
      stageSelect: getComputedStyle(stage).userSelect,
      stageCursor: getComputedStyle(stage).cursor
    };
  });
  assert(touchStyle.stageTouch === "none" && touchStyle.canvasTouch === "none" && touchStyle.svgTouch === "none", "touch-action:none missing on the map surface: " + JSON.stringify(touchStyle));
  assert(touchStyle.stageSelect === "none", "user-select:none missing on the map stage: " + JSON.stringify(touchStyle));
  assert(touchStyle.stageCursor === "grab", "map stage cursor is not grab: " + touchStyle.stageCursor);

  const cdp = await mobileContext.newCDPSession(mobile);
  // The mobile dashboard stacks the map below the KPI tiles: bring the map stage
  // into the viewport so the touch coordinates land on it.
  await mobile.locator("#global-intelligence-root .ngi-map-stage").evaluate(node => node.scrollIntoView({ block: "center" }));
  await mobile.waitForTimeout(300);
  const mrect = await mobile.evaluate(() => {
    const r = document.querySelector("#global-intelligence-root .ngi-map-stage").getBoundingClientRect();
    return { left: r.left, top: r.top, width: r.width, height: r.height };
  });
  assert(mrect.top >= 0 && mrect.top + mrect.height <= 915, "map stage did not scroll into the mobile viewport: " + JSON.stringify(mrect));
  const mcx = Math.round(mrect.left + mrect.width / 2), mcy = Math.round(mrect.top + mrect.height / 2);
  const touch = (type, points) => cdp.send("Input.dispatchTouchEvent", {
    type,
    touchPoints: points.map((p, i) => ({ x: p.x, y: p.y, id: p.id ?? i + 1, radiusX: 12, radiusY: 12, force: 1 }))
  });

  /* two-finger pinch out: 60px apart -> 150px apart (2.5x) */
  const scrollBefore = (await viewOf(mobile)).scrollY;
  await touch("touchStart", [{ x: mcx - 30, y: mcy, id: 1 }, { x: mcx + 30, y: mcy, id: 2 }]);
  for (let step = 1; step <= 8; step += 1) {
    const half = 30 + (75 - 30) * (step / 8);
    await touch("touchMove", [{ x: mcx - half, y: mcy, id: 1 }, { x: mcx + half, y: mcy, id: 2 }]);
    await mobile.waitForTimeout(16);
  }
  await touch("touchEnd", []);
  await waitSettled(mobile);
  let mview = await viewOf(mobile);
  assert(mview.state.zoom > 1.8 && mview.state.zoom < 3.2, "two-finger pinch did not zoom the map: " + mview.state.zoom);
  assert(mview.scrollY === scrollBefore, "pinch scrolled the page: " + JSON.stringify({ before: scrollBefore, after: mview.scrollY }));
  await mobile.screenshot({ path: `${OUT_DIR}/pan-shorts-mobile-pinched.png` });

  /* one-finger touch drag: pan 1:1 in CSS px, page must not scroll, no country click */
  mview = await viewOf(mobile);
  const tdx = -48, tdy = -36;
  const startX = mrect.left + mrect.width * 0.55, startY = mrect.top + mrect.height * 0.55;
  await touch("touchStart", [{ x: Math.round(startX), y: Math.round(startY), id: 11 }]);
  for (let step = 1; step <= 8; step += 1) {
    await touch("touchMove", [{ x: Math.round(startX + tdx * step / 8), y: Math.round(startY + tdy * step / 8), id: 11 }]);
    await mobile.waitForTimeout(16);
  }
  await touch("touchEnd", []);
  await mobile.waitForTimeout(160);
  const afterTouch = await viewOf(mobile);
  assert(Math.abs((afterTouch.state.tx - mview.state.tx) - tdx) <= 2.5, "touch drag tx is not 1:1: " + JSON.stringify({ before: mview.state.tx, after: afterTouch.state.tx, tdx }));
  assert(Math.abs((afterTouch.state.ty - mview.state.ty) - tdy) <= 2.5, "touch drag ty is not 1:1: " + JSON.stringify({ before: mview.state.ty, after: afterTouch.state.ty, tdy }));
  assert(afterTouch.scrollY === scrollBefore, "touch drag scrolled the page: " + JSON.stringify({ before: scrollBefore, after: afterTouch.scrollY }));
  assert(afterTouch.selected.length === 0 && afterTouch.state.selectedRegion === "", "touch drag selected a country: " + JSON.stringify(afterTouch.selected));
  await mobile.screenshot({ path: `${OUT_DIR}/pan-shorts-mobile-panned.png` });
  await mobile.locator('#global-intelligence-root [data-map-zoom="reset"]').tap();
  await mobile.waitForTimeout(150);
  const mreset = await viewOf(mobile);
  assert(Math.abs(mreset.state.zoom - 1) < 1e-6 && Math.abs(mreset.state.tx) < 1e-6, "mobile reset did not return to 1x: " + JSON.stringify(mreset.state));
  assert(mobileErrors.length === 0, "mobile page errors: " + mobileErrors.join(" | "));
  await mobileContext.close();

  process.stdout.write(JSON.stringify({
    result: "passed",
    checks: [
      "honest-no-estimated-routes", "honest-no-unverified-growth", "channel-filter", "shortform-blog-spread-mix",
      "studio-video-format", "studio-blog-format", "collected-source-chips", "collected-feed-full-list",
      "collected-feed-honest-unconnected", "collected-feed-toggle", "collected-feed-studio-video-blog",
      "mouse-drag-1to1", "hub-start-drag-pan", "wheel-cursor-anchor",
      "reset-immediate", "touch-action-none", "touch-pinch-zoom", "touch-drag-1to1-no-scroll",
      "refresh-spinner-status-chip", "refresh-completion-as-of", "refresh-failure-recovery",
      "top-refresh-feedback", "core-load-auto-retry", "core-error-copy-single-period"
    ],
    zoomAfterPinch: mview.state.zoom
  }));
} finally {
  await browser.close();
}
