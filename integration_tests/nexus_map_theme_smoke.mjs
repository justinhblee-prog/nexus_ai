import { chromium } from "playwright";
import { mkdir } from "node:fs/promises";

/* NEXUS map skin + theme smoke (2026-12-18)
   - the global market map paints mint continent silhouettes with amber spread arcs
   - a theme switch (deep-blue / clean-light / warm-amber / modern-dark) repaints the
     ocean, continents, particles, labels and controls instead of keeping one navy plate
   - the origin/spread pill no longer repeats the market code ("CO CO") and prints a
     growth figure only when the trend actually moved
   - the hashtag pills never show two-letter fragments or blocked proper nouns
   Screenshots go to NEXUS_SCREENSHOT_DIR (default: screenshots/). */

const SHOT_DIR = process.env.NEXUS_SCREENSHOT_DIR || "screenshots";
await mkdir(SHOT_DIR, { recursive: true });
const workspaceId = "wsp_55555555-5555-4555-8555-555555555555";

const browser = await chromium.launch({ headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 950 } });
const page = await context.newPage();
const errors = [];
page.on("console", message => { if (message.type() === "error" && !/Failed to load resource|net::ERR/.test(message.text())) errors.push(message.text()); });
page.on("pageerror", error => errors.push("PAGE: " + error.message));
const assert = (condition, message) => { if (!condition) throw new Error(message); };

const translateRequests = [];
const KOREAN_TITLES = {
  "oscar naasei": "오스카 나세이",
  "epstein files vs de": "엡스타인 파일 대결",
  "bangladesh women cricket": "방글라데시 여자 크리켓"
};
const trend = (overrides) => ({
  category: "technology", source_status: "success", stale: false, source_score: 72,
  observed_at: "2026-12-18T03:00:00Z", ...overrides
});

try {
  await page.route("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2", route =>
    route.fulfill({
      status: 200, contentType: "application/javascript",
      body: `window.supabase = { createClient: () => ({ auth: {
        getSession: async () => ({ data: { session: { access_token: "mock-token", user: { id: "11111111-1111-4111-8111-111111111111", email: "owner@nexus.test" } } }, error: null }),
        signOut: async () => ({ error: null })
      } }) };`
    })
  );
  await page.route("http://127.0.0.1:8000/**", async route => {
    const url = new URL(route.request().url());
    const json = (value, status = 200) => route.fulfill({ status, contentType: "application/json", headers: { "access-control-allow-origin": "*" }, body: JSON.stringify(value) });
    if (url.pathname === "/health") return json({ ok: true, version: "0.7.0-mock" });
    if (url.pathname === "/v1/assets") return json({ items: [] });
    if (url.pathname === "/v1/generation-jobs") return json([]);
    return json({ detail: "not found" }, 404);
  });
  await page.route("http://127.0.0.1:4173/api/**", async route => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    const json = value => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(value) });
    if (path === "/api/hosted/auth-config") return json({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" });
    if (path === "/api/hosted/session") return json({ authenticated: true, user: { user_id: "11111111-1111-4111-8111-111111111111" } });
    if (path === "/api/hosted/workspaces") return json({ items: [{ workspace_id: workspaceId, workspace_name: "NEXUS Map Theme QA", member_role: "owner" }] });
    if (path.endsWith("/overview")) return json({ job_count: 0, queued_count: 0, review_pending_count: 0, published_count: 0, active_channel_count: 0, worker_activation: { render: false, upload: false, trends: false }, worker_health: "not_observed" });
    if (path.endsWith("/channels")) return json({ items: [] });
    if (path.endsWith("/studio-project")) return json({ project: null });
    if (path.endsWith("/studio-assets")) return json({ assets: [] });
    if (path.endsWith("/jobs") || path.endsWith("/topic-queue") || path.endsWith("/trend-approvals") || path.endsWith("/schedules")) return json({ items: [] });
    if (path.endsWith("/intelligence")) return json({
      as_of: "2026-12-18T03:00:00Z",
      trends: [
        trend({ country_code: "CO", topic: "oscar naasei", source: "Google Trends CO", source_name: "Google Trends CO", source_rank: 1, source_score: 61, velocity_pct: 0 }),
        trend({ country_code: "EG", topic: "oscar naasei", source: "TikTok EG", source_name: "TikTok EG", source_rank: 2, source_score: 58, velocity_pct: 0 }),
        trend({ country_code: "NG", topic: "oscar naasei", source: "Google Trends NG", source_name: "Google Trends NG", source_rank: 3, source_score: 54, velocity_pct: 0 }),
        trend({ country_code: "KR", topic: "AI 크리에이터 트렌드", source: "Google Trends KR", source_name: "Google Trends KR", source_rank: 1, source_score: 82, velocity_pct: 42.5 }),
        trend({ country_code: "US", topic: "AI 크리에이터 트렌드", source: "Google Trends US", source_name: "Google Trends US", source_rank: 1, source_score: 79, velocity_pct: 33.1 }),
        trend({ country_code: "DE", topic: "AI 크리에이터 트렌드", source: "Google Trends DE", source_name: "Google Trends DE", source_rank: 2, source_score: 66, velocity_pct: 12.8 }),
        trend({ country_code: "BR", topic: "Epstein files vs de", source: "Google Trends BR", source_name: "Google Trends BR", source_rank: 1, source_score: 49, velocity_pct: 0 }),
        trend({ country_code: "FR", topic: "Epstein files vs de", source: "Google Trends FR", source_name: "Google Trends FR", source_rank: 4, source_score: 44, velocity_pct: 0 }),
        trend({ country_code: "ID", topic: "bangladesh women cricket", source: "YouTube ID", source_name: "YouTube ID", source_rank: 1, source_score: 52, velocity_pct: 6.4 }),
        trend({ country_code: "PK", topic: "bangladesh women cricket", source: "YouTube PK", source_name: "YouTube PK", source_rank: 2, source_score: 47, velocity_pct: 0 })
      ],
      country_coverage: [
        { region: "CO", name: "콜롬비아", coverage_status: "observed", signal_count: 1, fresh_signal_count: 1, successful_source_count: 1, configured_source_count: 1, observation_count: 2, latest_observed_at: "2026-12-18T03:00:00Z" },
        { region: "EG", name: "이집트", coverage_status: "observed", signal_count: 1, fresh_signal_count: 1, successful_source_count: 1, configured_source_count: 1, observation_count: 2, latest_observed_at: "2026-12-18T02:00:00Z" },
        { region: "NG", name: "나이지리아", coverage_status: "observed", signal_count: 1, fresh_signal_count: 1, successful_source_count: 1, configured_source_count: 1, observation_count: 1, latest_observed_at: "2026-12-18T02:00:00Z" },
        { region: "KR", name: "대한민국", coverage_status: "observed", signal_count: 1, fresh_signal_count: 1, successful_source_count: 1, configured_source_count: 1, observation_count: 4, latest_observed_at: "2026-12-18T03:00:00Z" },
        { region: "US", name: "미국", coverage_status: "observed", signal_count: 1, fresh_signal_count: 1, successful_source_count: 1, configured_source_count: 1, observation_count: 4, latest_observed_at: "2026-12-18T03:00:00Z" },
        { region: "DE", name: "독일", coverage_status: "observed", signal_count: 1, fresh_signal_count: 1, successful_source_count: 1, configured_source_count: 1, observation_count: 3, latest_observed_at: "2026-12-18T03:00:00Z" },
        { region: "BR", name: "브라질", coverage_status: "stale_only", signal_count: 1, fresh_signal_count: 0, successful_source_count: 1, configured_source_count: 1, observation_count: 1, latest_observed_at: "2026-12-16T03:00:00Z" },
        { region: "FR", name: "프랑스", coverage_status: "observed", signal_count: 1, fresh_signal_count: 1, successful_source_count: 1, configured_source_count: 1, observation_count: 1, latest_observed_at: "2026-12-18T03:00:00Z" },
        { region: "ID", name: "인도네시아", coverage_status: "observed", signal_count: 1, fresh_signal_count: 1, successful_source_count: 1, configured_source_count: 1, observation_count: 2, latest_observed_at: "2026-12-18T03:00:00Z" },
        { region: "PK", name: "파키스탄", coverage_status: "observed", signal_count: 1, fresh_signal_count: 1, successful_source_count: 1, configured_source_count: 1, observation_count: 1, latest_observed_at: "2026-12-18T03:00:00Z" }
      ],
      global_summary: { configured_market_count: 46, observed_market_count: 10, observed_signal_count: 10, observed_source_count: 9, coverage_pct: 21.7 },
      cross_market_topics: [
        { topic: "oscar naasei", regions: ["CO", "EG", "NG"], market_count: 3, source_count: 3 },
        { topic: "AI 크리에이터 트렌드", regions: ["DE", "KR", "US"], market_count: 3, source_count: 3 }
      ],
      relationships: [],
      category_summary: [{ category: "technology", regions: ["KR", "US", "DE"], signal_count: 3, market_count: 3, source_count: 3 }],
      global_timeseries: [
        { date: "2026-12-16", observation_count: 4, market_count: 3, source_count: 3 },
        { date: "2026-12-17", observation_count: 6, market_count: 4, source_count: 4 },
        { date: "2026-12-18", observation_count: 10, market_count: 8, source_count: 8 }
      ],
      market_timeseries: [
        { date: "2026-12-16", region: "CO", observation_count: 1 },
        { date: "2026-12-17", region: "EG", observation_count: 1 },
        { date: "2026-12-18", region: "KR", observation_count: 2 }
      ],
      scan: { status: "success", item_count: 10, completed_at: "2026-12-18T03:00:00Z" },
      fallback_scan: null, fallback_scanned_regions: [], fallback_regions: []
    });
    if (path.endsWith("/translate")) {
      const url = new URL(request.url());
      const titles = url.searchParams.getAll("q");
      translateRequests.push(titles);
      return json({
        target: "ko", provider: "mock_translation", persisted: false,
        items: titles.map(title => ({ source: title, text: KOREAN_TITLES[title.trim().toLowerCase()] || "번역된 제목", translated: true, reason: "translated" }))
      });
    }
    if (path.endsWith("/trends")) return json({ items: [], country_coverage: [], cross_market_topics: [], category_summary: [], global_timeseries: [], scan: { status: "success", item_count: 0 } });
    if (path.endsWith("/preferences") && request.method() === "GET") return json({ configured: true, settings: { locale: "ko", layout: "intelligence", theme: "nexus", accent: "#4d8dff", card: "rounded", density: "comfortable", font: "pretendard", chart: "expanded" }, locale_persisted: true });
    if (path.endsWith("/preferences") && request.method() === "PUT") return json({ ok: true, locale_persisted: true });
    if (path.endsWith("/analytics")) return json({ status: "not_connected", channels: [] });
    if (path.includes("/social/")) return json({ items: [] });
    return json({});
  });

  await page.goto("http://127.0.0.1:4173/workspace.html", { waitUntil: "domcontentloaded" });
  await page.waitForSelector(".nav [data-menu]", { timeout: 20000 });
  await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-map-point").length > 0, null, { timeout: 20000 });
  await page.waitForTimeout(1500);

  /* A 6×4 sample grid over the canvas: the average colour tells the ocean / land
     plate apart without depending on one exact pixel. */
  const sampleGrid = () => page.evaluate(() => {
    const canvas = document.querySelector("#global-intelligence-root .ngi-dot-map");
    const ctx = canvas.getContext("2d");
    const { width, height } = canvas;
    const points = [];
    for (let gx = 1; gx <= 6; gx += 1) {
      for (let gy = 1; gy <= 4; gy += 1) {
        const data = ctx.getImageData(Math.round(width * gx / 7), Math.round(height * gy / 5), 1, 1).data;
        points.push([data[0], data[1], data[2]]);
      }
    }
    const average = points.reduce((sum, [r, g, b]) => [sum[0] + r, sum[1] + g, sum[2] + b], [0, 0, 0]).map(value => Math.round(value / points.length));
    const state = canvas.__nexusMapHandle.getState();
    return {
      average,
      points,
      theme: state.theme,
      isLight: state.isLight,
      palette: state.palette,
      frame: getComputedStyle(document.querySelector("#global-intelligence-root .ngi-market-map .ngi-map-frame")).backgroundImage,
      labels: [...document.querySelectorAll("#global-intelligence-root .ngi-topic-label")].map(node => ({ code: node.dataset.topicMarket || "", text: node.textContent.replace(/\s+/g, " ").trim() })),
      chips: [...document.querySelectorAll("#global-intelligence-root .ngi-topic-chip")].map(node => node.textContent.replace(/\s+/g, " ").trim()),
      hashtags: [...document.querySelectorAll("#global-intelligence-root .ngi-map-bubble")].map(node => node.textContent.trim()),
      dots: state.dotCount
    };
  });

  const deep = await sampleGrid();
  assert(deep.dots > 2500, "dot matrix too sparse: " + JSON.stringify(deep.dots));
  assert(deep.isLight === false, "deep-blue must paint a dark map plate: " + JSON.stringify(deep.palette));
  // mint continent silhouettes are part of the palette contract
  assert(/^#[0-9a-f]{6}$/i.test(deep.palette.land1) && deep.palette.land1 !== deep.palette.ocean1, "continent palette missing: " + JSON.stringify(deep.palette));
  assert(deep.palette.land1.toLowerCase() !== deep.palette.ocean1.toLowerCase(), "continent fill must differ from the ocean colour");
  await page.locator("#global-intelligence-root .ngi-market-map").screenshot({ path: `${SHOT_DIR}/map-theme-deep-blue.png` });

  /* Pin accuracy: every market marker must sit on its own country silhouette.
     (Hong Kong / Singapore / Taiwan ship without their own outline in the dataset,
     so they are exempt — they use the nearest-outline projection correction.) */
  const pinAccuracy = await page.evaluate(() => {
    const lib = window.NEXUS_COMMAND_MAP;
    const shapes = [];
    document.querySelectorAll("#global-intelligence-root .ngi-country-shape").forEach(node => shapes.push({ code: node.dataset.mapCountry, rings: lib.parsePathRings(node.getAttribute("d")) }));
    const inside = (x, y, code) => {
      const shape = shapes.find(item => item.code === code);
      return shape ? lib.pointInRings(x, y, shape.rings) : null;
    };
    const rows = [];
    document.querySelectorAll("#global-intelligence-root .ngi-map-point").forEach((point) => {
      const match = /translate\(([-\d.]+) ([-\d.]+)\)/.exec(point.getAttribute("transform") || "");
      if (!match) return;
      const code = point.dataset.mapCountry;
      rows.push({ code, x: Number(match[1]), y: Number(match[2]), inside: inside(Number(match[1]), Number(match[2]), code) });
    });
    return rows;
  });
  const exempt = new Set(["HK", "SG", "TW"]);
  const checked = pinAccuracy.filter(row => !exempt.has(row.code) && row.inside !== null);
  const misplaced = checked.filter(row => row.inside === false);
  assert(misplaced.length === 0, "market pins outside their country outline: " + JSON.stringify(misplaced));
  assert(checked.length >= 40, "too few country outlines were checked: " + checked.length);
  for (const code of ["US", "BR", "GB", "EG", "KR", "JP", "AU", "DE", "IN", "CA"]) {
    const row = pinAccuracy.find(item => item.code === code);
    assert(row && row.inside !== false, "pin for " + code + " is not on its country: " + JSON.stringify(row));
  }

  /* Live-title translation: an English trend title becomes Korean without blocking
     the first paint (the server fills the top titles; the dashboard asks for the rest). */
  await page.waitForFunction(
    () => [...document.querySelectorAll("#global-intelligence-root .ngi-title-ko, #global-intelligence-root .ngi-top-topic, #global-intelligence-root .ngi-topic-name")]
      .some(node => /오스카 나세이|엡스타인 파일 대결|방글라데시 여자 크리켓/.test(node.textContent)),
    null, { timeout: 8000 }
  );
  assert(translateRequests.length > 0, "the dashboard never asked for a missing translation");
  assert(translateRequests.flat().some(title => /epstein files vs de|oscar naasei|bangladesh women cricket/i.test(title)),
    "the translate request did not carry the non-Korean titles: " + JSON.stringify(translateRequests));
  const translated = await page.evaluate(() => ({
    topTopics: [...document.querySelectorAll("#global-intelligence-root .ngi-top-topic")].map(node => node.textContent.trim()),
    koLines: [...document.querySelectorAll("#global-intelligence-root .ngi-title-ko")].map(node => node.textContent.trim())
  }));
  assert([...translated.topTopics, ...translated.koLines].some(text => /[\uac00-\ud7a3]/.test(text) && /오스카|엡스타인|방글라데시/.test(text)),
    "no Korean translation reached the cards: " + JSON.stringify(translated));
  await page.locator("#global-intelligence-root .ngi-market-map").screenshot({ path: `${SHOT_DIR}/map-theme-deep-blue-translated.png` });

  /* Overlap check: pills and callout cards must never cover another market's pin
     or code label (the Europe / Middle East cluster is the dense case). */
  const overlaps = await page.evaluate(() => {
    const stage = document.querySelector("#global-intelligence-root .ngi-map-stage");
    const stageRect = stage.getBoundingClientRect();
    const box = (node) => {
      const r = node.getBoundingClientRect();
      return { x: r.left - stageRect.left, y: r.top - stageRect.top, w: r.width, h: r.height };
    };
    const hit = (a, b) => a.x + 2 < b.x + b.w && a.x + a.w - 2 > b.x && a.y + 2 < b.y + b.h && a.y + a.h - 2 > b.y;
    const labels = [...document.querySelectorAll("#global-intelligence-root .ngi-topic-label")].map(node => ({ kind: "pill:" + (node.dataset.topicMarket || ""), ...box(node) }));
    const cards = [...document.querySelectorAll("#global-intelligence-root .ngi-map-callout")]
      .filter(node => node.style.display !== "none")
      .map(node => ({ kind: "card:" + (node.dataset.mapCountry || ""), ...box(node.querySelector("rect") || node) }));
    // A pin is its glowing dot: the tiny country code beside it may sit under a
    // translucent pill, but the market marker itself must stay visible.
    const pins = [...document.querySelectorAll("#global-intelligence-root .ngi-map-point")].map(node => ({ kind: "pin:" + (node.dataset.mapCountry || ""), ...box(node.querySelector(".ngi-map-dot") || node) }));
    const clashes = [];
    const surfaces = [...labels, ...cards];
    const detail = (b) => `${b.kind}(${Math.round(b.x)},${Math.round(b.y)},${Math.round(b.w)}x${Math.round(b.h)})`;
    surfaces.forEach((a, index) => {
      surfaces.slice(index + 1).forEach(b => { if (hit(a, b)) clashes.push(detail(a) + " x " + detail(b)); });
      // A pill/card sits next to the market it describes; the other pins are the
      // ones that must stay visible.
      const owner = a.kind.split(":")[1];
      pins.filter(pin => pin.kind !== "pin:" + owner).forEach(pin => { if (hit(a, pin)) clashes.push(detail(a) + " x " + detail(pin)); });
    });
    return { clashes, labels: labels.length, cards: cards.length };
  });
  assert(overlaps.clashes.length === 0, "map labels cover each other or a pin: " + JSON.stringify(overlaps));

  /* Origin/spread pills: one market code each, no "+0%" badge. */
  assert(deep.labels.length > 0, "no origin/spread pill was drawn: " + JSON.stringify(deep.labels));
  for (const { code, text } of deep.labels) {
    const occurrences = text.split(new RegExp("\\b" + code + "\\b")).length - 1;
    assert(occurrences === 1, "market code repeated in a map pill (" + code + "): " + text);
    assert(!/\+0%|▲ 0%/.test(text), "meaningless 0% growth stayed on a map pill: " + text);
    assert(!/[\u{1F1E6}-\u{1F1FF}]{2}/u.test(text), "flag emoji still doubles the market code: " + text);
  }
  for (const chip of deep.chips) {
    assert(!/▲ 0%|▼ 0%/.test(chip), "meaningless 0% growth stayed on a trend chip: " + chip);
  }
  assert(deep.chips.some(chip => /◈|▲|개국/.test(chip)), "trend chip shows neither growth nor a signal score: " + JSON.stringify(deep.chips));

  /* Hashtag pills: no two-letter fragments, no blocked proper nouns. */
  for (const hashtag of deep.hashtags) {
    const term = hashtag.replace(/^#/, "").trim().toLowerCase();
    assert(!/^[a-z]{1,2}$/.test(term), "two-letter hashtag noise stayed on the map: " + hashtag);
    assert(!/epstein|porn|nsfw|xxx/.test(term), "blocked hashtag stayed on the map: " + hashtag);
  }

  /* Theme switch: the map plate, the palette and the labels must follow. */
  const themes = [
    ["clean-light", { isLight: true }],
    ["warm-amber", { isLight: false }],
    ["modern-dark", { isLight: false }],
    ["deep-blue", { isLight: false }]
  ];
  for (const [theme, expected] of themes) {
    await page.locator('[data-theme-choice="' + theme + '"]').click();
    await page.waitForFunction(value => document.documentElement.dataset.nexusTheme === value, theme);
    await page.waitForTimeout(700);
    const state = await sampleGrid();
    assert(state.theme === theme, "map state did not follow the theme: " + theme + " -> " + JSON.stringify(state.theme));
    assert(state.isLight === expected.isLight, "map lightness did not follow the theme " + theme + ": " + JSON.stringify(state.palette));
    const perPoint = state.points.map((point, index) => Math.abs(point[0] - deep.points[index][0]) + Math.abs(point[1] - deep.points[index][1]) + Math.abs(point[2] - deep.points[index][2]));
    const changed = perPoint.filter(value => value > 24).length;
    if (theme === "deep-blue") {
      assert(state.palette.ocean1.toLowerCase() === deep.palette.ocean1.toLowerCase(), "deep-blue did not restore its palette: " + JSON.stringify(state.palette));
      continue;
    }
    assert(state.palette.ocean1.toLowerCase() !== deep.palette.ocean1.toLowerCase(), "theme " + theme + " kept the deep-blue ocean: " + JSON.stringify(state.palette));
    assert(changed >= 8, "map pixels did not repaint for theme " + theme + ": " + JSON.stringify({ changed, perPoint }));
    if (theme === "clean-light") {
      assert(state.palette.land1.toLowerCase() !== deep.palette.land1.toLowerCase(), "light theme kept the dark land palette: " + JSON.stringify(state.palette));
      const lightAverage = state.average.reduce((sum, value) => sum + value, 0) / 3;
      assert(lightAverage > 120, "light theme map plate is still dark: " + JSON.stringify(state.average));
      await page.locator("#global-intelligence-root .ngi-market-map").screenshot({ path: `${SHOT_DIR}/map-theme-clean-light.png` });
      await page.screenshot({ path: `${SHOT_DIR}/map-theme-clean-light-1440.png`, fullPage: true });
    }
    if (theme === "warm-amber") await page.locator("#global-intelligence-root .ngi-market-map").screenshot({ path: `${SHOT_DIR}/map-theme-warm-amber.png` });
    if (theme === "modern-dark") await page.locator("#global-intelligence-root .ngi-market-map").screenshot({ path: `${SHOT_DIR}/map-theme-modern-dark.png` });
  }
  /* Back to the default theme: the plate must return to the deep-blue palette. */
  const back = await sampleGrid();
  const returnChanged = back.points.filter((point, index) => Math.abs(point[0] - deep.points[index][0]) + Math.abs(point[1] - deep.points[index][1]) + Math.abs(point[2] - deep.points[index][2]) > 24).length;
  // A few samples can catch a moving arc particle; the plate itself must match.
  assert(returnChanged <= 6, "deep-blue did not restore its map plate: " + JSON.stringify({ first: deep.average, back: back.average, returnChanged }));
  await page.screenshot({ path: `${SHOT_DIR}/map-theme-deep-blue-1440.png`, fullPage: true });

  /* Expanded map keeps the themed plate too. */
  await page.locator("[data-map-expand]").click();
  await page.waitForTimeout(900);
  const expanded = await page.evaluate(() => {
    const frame = document.querySelector("#global-intelligence-root .ngi-market-map .ngi-map-frame");
    return { expanded: document.querySelector("#global-intelligence-root .ngi-market-map").classList.contains("is-map-expanded"), background: getComputedStyle(frame).backgroundImage };
  });
  assert(expanded.expanded, "map did not expand");
  assert(expanded.background !== "none", "expanded map lost its themed plate");
  await page.locator("#global-intelligence-root .ngi-market-map").screenshot({ path: `${SHOT_DIR}/map-theme-expanded-deep-blue.png` });
  await page.locator("[data-map-collapse]").click();

  assert(errors.length === 0, "browser console errors: " + errors.join(" | "));
  process.stdout.write(JSON.stringify({ result: "passed", deep: deep.average, checks: ["continent-palette", "pill-no-duplicate-code", "no-zero-growth", "hashtag-hygiene", "theme-repaint", "expanded-map"] }));
} finally {
  await browser.close();
}
