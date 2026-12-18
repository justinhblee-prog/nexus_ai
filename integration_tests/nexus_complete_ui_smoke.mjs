import { chromium } from "playwright";
import { mkdir, readFile } from "node:fs/promises";

/* NEXUS completion pass smoke (2026-12-18):
   - Jarvis-style canvas dot-matrix world map with bezier arcs, pulses and hub ripples
   - selecting a market highlights its spread arcs and updates the right panel
   - KPI cards carry mini SVG sparklines with glow
   - Studio NLE: AI draft timeline (Video/Audio/Caption), program monitor 9:16/16:9,
     drag / trim / split / snap / zoom / undo-redo, JSON + SRT export, PNG render
   Covers 1440px desktop and the unfolded Fold7 900px width.
   Screenshots are written to NEXUS_SCREENSHOT_DIR (default: screenshots/). */

const SHOT_DIR = process.env.NEXUS_SCREENSHOT_DIR || "screenshots";
await mkdir(SHOT_DIR, { recursive: true });
const workspaceId = "wsp_55555555-5555-4555-8555-555555555555";

const browser = await chromium.launch({ headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 950 }, acceptDownloads: true });
const page = await context.newPage();
const errors = [];
page.on("console", message => { if (message.type() === "error" && !/Failed to load resource|net::ERR/.test(message.text())) errors.push(message.text()); });
page.on("pageerror", error => errors.push("PAGE: " + error.message));
const fail = message => { throw new Error(message); };
const step = name => { console.error("STEP: " + name); };
const assert = (condition, message) => { if (!condition) fail(message); };

const result = { result: "failed" };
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
    if (url.pathname === "/v1/assets") return json({ items: [
      { asset_id: "asset-1111", asset_kind: "image", media_type: "image/png", size_bytes: 204800 },
      { asset_id: "asset-2222", asset_kind: "image", media_type: "image/jpeg", size_bytes: 512000 }
    ] });
    if (url.pathname === "/v1/generation-jobs") return json([]);
    return json({ detail: "not found" }, 404);
  });
  await page.route("http://127.0.0.1:4173/api/**", async route => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const json = value => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(value) });
    if (path === "/api/hosted/auth-config") return json({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" });
    if (path === "/api/hosted/session") return json({ authenticated: true, user: { user_id: "11111111-1111-4111-8111-111111111111" } });
    if (path === "/api/hosted/workspaces") return json({ items: [{ workspace_id: workspaceId, workspace_name: "NEXUS Complete QA", member_role: "owner" }] });
    if (path.endsWith("/overview")) return json({ job_count: 2, queued_count: 0, review_pending_count: 1, published_count: 1, active_channel_count: 1, worker_activation: { render: false, upload: false, trends: false }, worker_health: "not_observed" });
    if (path.endsWith("/channels")) return json({ items: [{ channel_id: "33333333-3333-4333-8333-333333333333", platform: "youtube", display_name: "NEXUS Complete Channel", is_active: true }] });
    if (path.endsWith("/studio-project")) return json({ project: null });
    if (path.endsWith("/studio-assets")) return json({ assets: [] });
    if (path.endsWith("/jobs")) return json({ items: [] });
    if (path.endsWith("/topic-queue") || path.endsWith("/trend-approvals") || path.endsWith("/schedules")) return json({ items: [] });
    if (path.endsWith("/intelligence")) return json({
      as_of: "2026-12-16T00:00:00Z",
      trends: [
        { country_code: "KR", topic: "AI 크리에이터 트렌드", category: "technology", source: "Google Trends KR", source_name: "Google Trends KR", source_url: "https://trends.google.com/trending?geo=KR", source_rank: 1, source_score: 82, source_status: "success", observed_at: "2026-12-16T00:00:00Z", velocity_pct: 42.5 },
        { country_code: "US", topic: "AI 크리에이터 트렌드", category: "technology", source: "Google Trends US", source_name: "Google Trends US", source_rank: 1, source_score: 79, source_status: "success", observed_at: "2026-12-16T00:00:00Z", velocity_pct: 33.1 },
        { country_code: "JP", topic: "Japan Anime Trend", category: "entertainment", source: "Google Trends JP", source_name: "Google Trends JP", source_rank: 1, source_score: 74, source_status: "success", observed_at: "2026-12-16T00:00:00Z", velocity_pct: 18.4 },
        { country_code: "GB", topic: "UK Climate Trend", category: "news", source: "Google Trends GB", source_name: "Google Trends GB", source_rank: 1, source_score: 70, source_status: "success", observed_at: "2026-12-16T00:00:00Z", velocity_pct: 7.2 },
        { country_code: "DE", topic: "AI 크리에이터 트렌드", category: "technology", source: "Google Trends DE", source_name: "Google Trends DE", source_rank: 2, source_score: 66, source_status: "success", observed_at: "2026-12-16T00:00:00Z", velocity_pct: 12.8 }
      ],
      country_coverage: ["KR", "US", "JP", "GB", "CA", "DE"].map(region => ({
        region, name: ({ KR: "대한민국", US: "미국", JP: "일본", GB: "영국", CA: "캐나다", DE: "독일" })[region] || region,
        coverage_status: region === "CA" ? "not_observed" : "observed",
        signal_count: region === "CA" ? 0 : 2, fresh_signal_count: region === "CA" ? 0 : 2,
        successful_source_count: region === "CA" ? 0 : 1, configured_source_count: 1,
        observation_count: region === "CA" ? 0 : 4, latest_observed_at: "2026-12-16T00:00:00Z"
      })),
      global_summary: { configured_market_count: 46, observed_market_count: 5, observed_signal_count: 5, observed_source_count: 4, coverage_pct: 10.9 },
      cross_market_topics: [{ topic: "AI 크리에이터 트렌드", regions: ["DE", "KR", "US"], market_count: 3, source_count: 3 }],
      relationships: [],
      category_summary: [{ category: "technology", regions: ["KR", "US", "DE"], signal_count: 3, market_count: 3, source_count: 3 }],
      global_timeseries: [
        { date: "2026-12-10", observation_count: 2, market_count: 1, source_count: 1 },
        { date: "2026-12-11", observation_count: 3, market_count: 2, source_count: 2 },
        { date: "2026-12-12", observation_count: 3, market_count: 2, source_count: 2 },
        { date: "2026-12-13", observation_count: 5, market_count: 3, source_count: 3 },
        { date: "2026-12-14", observation_count: 4, market_count: 3, source_count: 3 },
        { date: "2026-12-15", observation_count: 7, market_count: 4, source_count: 4 },
        { date: "2026-12-16", observation_count: 9, market_count: 5, source_count: 4 }
      ],
      market_timeseries: [
        { date: "2026-12-10", region: "KR", observation_count: 2 },
        { date: "2026-12-11", region: "US", observation_count: 3 },
        { date: "2026-12-12", region: "JP", observation_count: 3 },
        { date: "2026-12-13", region: "GB", observation_count: 5 },
        { date: "2026-12-14", region: "DE", observation_count: 4 },
        { date: "2026-12-15", region: "KR", observation_count: 7 },
        { date: "2026-12-16", region: "US", observation_count: 9 }
      ],
      scan: { status: "success", item_count: 5, completed_at: "2026-12-16T00:00:00Z" },
      fallback_scan: null, fallback_scanned_regions: [], fallback_regions: []
    });
    if (path.endsWith("/trends")) return json({ items: [], country_coverage: [], cross_market_topics: [], category_summary: [], global_timeseries: [], scan: { status: "success", item_count: 0 } });
    if (path.endsWith("/preferences") && request.method() === "GET") return json({ configured: true, settings: { locale: "ko", layout: "intelligence", theme: "nexus", accent: "#4d8dff", card: "rounded", density: "comfortable", font: "pretendard", chart: "expanded" }, locale_persisted: true });
    if (path.endsWith("/preferences") && request.method() === "PUT") return json({ ok: true, locale_persisted: true });
    if (path.endsWith("/analytics")) return json({ status: "not_connected", channels: [] });
    if (path.includes("/social/")) return json({ items: [] });
    return json({});
  });

  await page.goto("http://127.0.0.1:4173/workspace.html", { waitUntil: "domcontentloaded" });
  await page.waitForSelector(".nav [data-menu]", { timeout: 15000 });
  await page.waitForFunction(() => document.querySelectorAll("#global-intelligence-root .ngi-map-point").length > 0, null, { timeout: 15000 });

  step("dot-arc command map (1440px)");
  await page.waitForTimeout(1400);
  const mapState = await page.evaluate(() => {
    const canvas = document.querySelector("#global-intelligence-root .ngi-dot-map");
    const handle = canvas.__nexusMapHandle;
    const state = handle.getState();
    const rect = canvas.getBoundingClientRect();
    return {
      dots: state.dotCount, width: Math.round(rect.width), height: Math.round(rect.height),
      ambient: state.ambientArcs.map(arc => arc.kind + ":" + arc.from + ">" + arc.to),
      focus: state.focusArcs.map(arc => arc.from + ">" + arc.to),
      kpi: document.querySelectorAll("#global-intelligence-root .ngi-kpi-sparkline").length,
      kpiPlotted: document.querySelectorAll("#global-intelligence-root .ngi-kpi-sparkline .ngi-kpi-spark-line").length,
      shapes: document.querySelectorAll("#global-intelligence-root .ngi-country-shape").length,
      ratio: rect.width / rect.height
    };
  });
  assert(mapState.dots > 2500, "dot matrix too sparse: " + JSON.stringify(mapState));
  assert(Math.abs(mapState.ratio - 2) < 0.08, "map canvas is not 2:1: " + JSON.stringify(mapState));
  assert(mapState.ambient.length >= 2, "no ambient arcs: " + JSON.stringify(mapState.ambient));
  assert(mapState.kpi === 4 && mapState.kpiPlotted === 4, "KPI sparklines missing: " + JSON.stringify(mapState));
  assert(mapState.shapes >= 170, "country hit layer missing");
  await page.locator('.ngi-country-shape[data-map-country="KR"]').click({ force: true });
  await page.waitForFunction(() => document.querySelector("#global-intelligence-root .ngi-dot-map").__nexusMapHandle.getState().selectedRegion === "KR", null, { timeout: 15000 });
  await page.waitForTimeout(1200);
  const selected = await page.evaluate(() => ({
    focus: document.querySelector("#global-intelligence-root .ngi-dot-map").__nexusMapHandle.getState().focusArcs.map(arc => arc.from + ">" + arc.to),
    heading: document.querySelector("#global-intelligence-root .ngi-map-detail-head strong").textContent,
    selectedShape: Boolean(document.querySelector('.ngi-country-shape.is-selected[data-map-country="KR"]'))
  }));
  assert(selected.focus.some(arc => arc.startsWith("KR>")), "selected market focus arcs missing: " + JSON.stringify(selected));
  assert(selected.heading.includes("대한민국") && selected.selectedShape, "right panel did not follow the map selection: " + JSON.stringify(selected));
  await page.screenshot({ path: `${SHOT_DIR}/complete-command-centre-1440.png`, fullPage: true });
  await page.locator("#global-intelligence-root .ngi-market-map").screenshot({ path: `${SHOT_DIR}/complete-command-map-1440.png` });

  step("dot-arc command map (Fold7 900px)");
  await page.setViewportSize({ width: 900, height: 1200 });
  await page.waitForTimeout(800);
  const fold = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth, width: innerWidth,
    canvas: Math.round(document.querySelector("#global-intelligence-root .ngi-dot-map").getBoundingClientRect().width),
    detail: Math.round(document.querySelector("#global-intelligence-root .ngi-map-detail").getBoundingClientRect().width),
    dots: document.querySelector("#global-intelligence-root .ngi-dot-map").__nexusMapHandle.getState().dotCount
  }));
  assert(fold.scrollWidth <= fold.width + 2, "900px horizontal overflow: " + JSON.stringify(fold));
  assert(fold.canvas >= 150 && fold.dots > 2500, "900px dot map did not resize: " + JSON.stringify(fold));
  assert(fold.detail >= 248 && fold.detail <= 260, "900px country rail outside 248-260px: " + JSON.stringify(fold));
  await page.screenshot({ path: `${SHOT_DIR}/complete-command-centre-900.png`, fullPage: true });

  step("Studio NLE (1440px)");
  await page.setViewportSize({ width: 1440, height: 950 });
  await page.locator('.nav [data-menu="setup"]').click();
  await page.locator("#ai-studio-url").fill("http://127.0.0.1:8000");
  await page.locator("#ai-studio-save").click();
  await page.locator('.nav [data-menu="studio"]').click();
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"));
  await page.locator("#ai-studio-workspace").fill("nexus-studio");
  await page.locator("#ai-studio-load").click();
  await page.waitForFunction(() => document.querySelectorAll("#nle-ai-assets [data-nle-add-asset]").length === 2, null, { timeout: 10000 });
  await page.locator("#studio-title").fill("AI 크리에이터 트렌드 정리");
  await page.locator("#studio-script").fill("Hook\nAI 크리에이터 시장이 빠르게 커지고 있습니다.\n\nBody\n국내외 크리에이터가 같은 도구를 씁니다. 편집 자동화가 핵심입니다. 숏폼 제작 비용이 절반으로 줄었습니다.\n\nPayoff\n다음 트렌드를 미리 잡는 사람이 유리합니다.");
  await page.locator("#studio-scenes").fill("장면 1 · 오프닝 / 시장 그래프\n장면 2 · 핵심 설명 / 편집 자동화 화면\n장면 3 · 결론 / CTA");
  await page.waitForTimeout(200);
  const sourceSummary = await page.locator("#nle-source-summary").innerText();
  assert(sourceSummary.includes("대본 5문장") && sourceSummary.includes("장면 3개"), "NLE source summary did not follow the studio editor: " + sourceSummary);
  await page.locator("#nle-ai-draft").click();
  await page.waitForTimeout(400);
  const snapshot = () => page.evaluate(() => {
    const handle = document.getElementById("studio-nle-editor").__nexusNleHandle;
    const state = handle.getState();
    return {
      playMs: Math.round(state.playMs), playing: state.playing, ratio: state.ratio, zoom: state.zoom, snap: state.snap,
      undo: state.undo.length, redo: state.redo.length,
      timeline: state.timeline ? {
        duration: state.timeline.duration_ms, ratio: state.timeline.ratio,
        tracks: state.timeline.tracks.map(track => ({ kind: track.kind, clips: track.clips.map(clip => ({ id: clip.id, text: clip.text, start: clip.start_ms, dur: clip.duration_ms, asset: clip.asset_id || null })) }))
      } : null,
      timecode: document.getElementById("nle-timecode").textContent,
      lanes: [...document.querySelectorAll("#nle-tl-tracks .nle-lane")].map(node => node.dataset.nleLane)
    };
  });
  let state = await snapshot();
  assert(state.timeline && state.timeline.tracks.map(track => track.clips.length).join(",") === "3,3,5", "AI draft clip layout: " + JSON.stringify(state.timeline && state.timeline.tracks.map(track => track.clips.length)));
  assert(state.timeline.tracks[0].clips.every(clip => clip.asset), "AI draft did not use the AI Studio assets");
  assert(state.lanes.join(",") === "video,audio,caption", "timeline lanes: " + state.lanes.join(","));
  assert(state.timecode === "00:00.0 / 00:30.0", "timecode: " + state.timecode);
  // play / pause
  await page.locator("#nle-play").click();
  await page.waitForTimeout(800);
  state = await snapshot();
  assert(state.playing && state.playMs > 400, "playback did not advance: " + JSON.stringify(state));
  await page.locator("#nle-play").click();
  // scrub to a caption then capture the program monitor with the overlay
  await page.evaluate(() => { const el = document.getElementById("nle-scrubber"); el.value = "3200"; el.dispatchEvent(new Event("input", { bubbles: true })); });
  await page.waitForTimeout(200);
  state = await snapshot();
  assert(Math.abs(state.playMs - 3200) < 30, "scrubber did not move the playhead: " + state.playMs);
  await page.locator("#studio-nle-editor").screenshot({ path: `${SHOT_DIR}/complete-studio-nle-1440.png` });
  await page.screenshot({ path: `${SHOT_DIR}/complete-studio-1440-full.png`, fullPage: true });
  // drag a caption clip
  await page.evaluate(() => { const el = document.getElementById("nle-scrubber"); el.value = "0"; el.dispatchEvent(new Event("input", { bubbles: true })); });
  const captionClip = page.locator("#nle-tl-tracks .nle-clip.kind-caption").nth(1);
  await captionClip.scrollIntoViewIfNeeded();
  await page.waitForTimeout(150);
  const beforeCaption = (await snapshot()).timeline.tracks[2].clips[1];
  let box = await captionClip.boundingBox();
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 + 40, box.y + box.height / 2, { steps: 6 });
  await page.mouse.up();
  await page.waitForTimeout(200);
  const afterCaption = (await snapshot()).timeline.tracks[2].clips[1];
  assert(afterCaption.start !== beforeCaption.start, "drag move did not move the caption clip");
  // trim the first video clip from its end handle
  const videoClip = page.locator("#nle-tl-tracks .nle-clip.kind-video").first();
  await videoClip.scrollIntoViewIfNeeded();
  const beforeVideo = (await snapshot()).timeline.tracks[0].clips[0];
  box = await videoClip.boundingBox();
  await page.mouse.move(box.x + box.width - 3, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width - 3 - 30, box.y + box.height / 2, { steps: 5 });
  await page.mouse.up();
  await page.waitForTimeout(200);
  const afterVideo = (await snapshot()).timeline.tracks[0].clips[0];
  assert(afterVideo.dur < beforeVideo.dur, "trim handle did not shorten the clip: " + beforeVideo.dur + " -> " + afterVideo.dur);
  // split at playhead 3200, undo, redo
  await page.evaluate(() => { const el = document.getElementById("nle-scrubber"); el.value = "3200"; el.dispatchEvent(new Event("input", { bubbles: true })); });
  await page.locator("#nle-tl-tracks .nle-clip.kind-video").first().click();
  await page.locator("#nle-split").click();
  await page.waitForTimeout(200);
  state = await snapshot();
  assert(state.timeline.tracks[0].clips.length === 4, "split did not create a second half: " + state.timeline.tracks[0].clips.length);
  await page.locator("#nle-undo").click();
  await page.waitForTimeout(150);
  assert((await snapshot()).timeline.tracks[0].clips.length === 3, "undo did not revert the split");
  await page.locator("#nle-redo").click();
  await page.waitForTimeout(150);
  assert((await snapshot()).timeline.tracks[0].clips.length === 4, "redo did not re-apply the split");
  // snap + zoom + ratio
  await page.locator("#nle-snap-toggle").click();
  assert((await snapshot()).snap === false, "snap toggle failed");
  await page.locator("#nle-snap-toggle").click();
  const widthBefore = await page.locator("#nle-tl-inner").evaluate(node => node.getBoundingClientRect().width);
  await page.locator("#nle-zoom-in").click();
  await page.locator("#nle-zoom-in").click();
  await page.waitForTimeout(100);
  const widthAfter = await page.locator("#nle-tl-inner").evaluate(node => node.getBoundingClientRect().width);
  assert(widthAfter > widthBefore, "zoom did not widen the timeline");
  await page.locator('[data-nle-ratio="16:9"]').click();
  await page.waitForTimeout(150);
  const dims = await page.locator("#nle-preview-canvas").evaluate(node => ({ w: node.width, h: node.height, ratio: node.dataset.ratio }));
  assert(dims.w === 960 && dims.h === 540 && dims.ratio === "16:9", "16:9 ratio: " + JSON.stringify(dims));
  await page.locator("#studio-nle-editor").screenshot({ path: `${SHOT_DIR}/complete-studio-nle-16x9.png` });
  await page.locator('[data-nle-ratio="9:16"]').click();
  // exports: JSON, SRT, PNG
  const jsonDownload = page.waitForEvent("download", { timeout: 8000 });
  await page.locator("#nle-export-json").click();
  const jsonFile = await jsonDownload;
  const exported = JSON.parse(await readFile(await jsonFile.path(), "utf8"));
  assert(exported.version === 1 && exported.tracks.length === 3 && exported.tracks[0].clips.length === 4, "timeline JSON export shape");
  const srtDownload = page.waitForEvent("download", { timeout: 8000 });
  await page.locator("#nle-export-srt").click();
  const srtFile = await srtDownload;
  const srtText = await readFile(await srtFile.path(), "utf8");
  assert(srtText.includes("-->") && srtText.includes("AI 크리에이터"), "SRT export content");
  const pngDownload = page.waitForEvent("download", { timeout: 8000 });
  await page.locator("#nle-render-png").click();
  const pngFile = await pngDownload;
  const pngBytes = await readFile(await pngFile.path());
  assert(pngBytes.length > 2000 && pngBytes[0] === 0x89 && pngBytes[1] === 0x50, "PNG frame download invalid");
  // inspector edit
  await page.locator("#nle-tl-tracks .nle-clip.kind-caption").first().click();
  await page.locator("#nle-clip-text").fill("AI 크리에이터 시장, 지금 뜹니다!");
  await page.locator("#nle-clip-style").selectOption("high_contrast");
  await page.locator("#nle-clip-apply").click();
  await page.waitForTimeout(150);
  assert((await snapshot()).timeline.tracks[2].clips[0].text === "AI 크리에이터 시장, 지금 뜹니다!", "inspector caption edit failed");

  step("Studio NLE (Fold7 900px)");
  await page.setViewportSize({ width: 900, height: 1100 });
  await page.waitForTimeout(500);
  const foldNle = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth, width: innerWidth,
    monitor: Math.round(document.getElementById("nle-preview-canvas").getBoundingClientRect().width),
    timelineScrollable: document.getElementById("nle-tl-scroll").scrollWidth >= document.getElementById("nle-tl-scroll").clientWidth
  }));
  assert(foldNle.scrollWidth <= foldNle.width + 2, "900px NLE horizontal overflow: " + JSON.stringify(foldNle));
  assert(foldNle.monitor >= 100, "900px program monitor collapsed: " + JSON.stringify(foldNle));
  await page.screenshot({ path: `${SHOT_DIR}/complete-studio-nle-900-full.png`, fullPage: true });
  await page.locator("#studio-nle-editor").screenshot({ path: `${SHOT_DIR}/complete-studio-nle-900.png` });
  // mobile 390 no overflow
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(400);
  const mobileNle = await page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, width: innerWidth }));
  assert(mobileNle.scrollWidth <= mobileNle.width + 2, "390px NLE horizontal overflow: " + JSON.stringify(mobileNle));

  assert(errors.length === 0, "console/page errors: " + JSON.stringify(errors));
  Object.assign(result, {
    result: "passed",
    commandMap: {
      dots: mapState.dots, ambientArcs: mapState.ambient.length, kpiSparklines: mapState.kpi,
      selectedFocusArcs: selected.focus, fold900: fold
    },
    studioNle: {
      tracks: state.timeline.tracks.map(track => track.kind + ":" + track.clips.length),
      timecode: state.timecode, dragMove: [beforeCaption.start, afterCaption.start],
      trim: [beforeVideo.dur, afterVideo.dur], ratio168: dims,
      exports: [jsonFile.suggestedFilename(), srtFile.suggestedFilename(), pngFile.suggestedFilename()],
      fold900: foldNle, mobile390: mobileNle
    }
  });
  console.log(JSON.stringify(result, null, 2));
} catch (error) {
  console.error(JSON.stringify({ ...result, result: "failed", error: error.message }, null, 2));
  process.exitCode = 1;
} finally {
  await browser.close();
}
