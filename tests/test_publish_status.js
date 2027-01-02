/* Run: node tests/test_publish_status.js */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const require = createRequire(import.meta.url);
globalThis.NEXUS_NAVER_BLOG = {
  toMarkdown(pkg) { return "# " + (pkg.titles?.[0]?.text || pkg.topic || ""); }
};
const lib = require("../frontend/publish-status.js");

assert.equal(typeof lib.renderMarkup, "function");
assert.equal(lib.statusLabel("draft_saved"), "임시저장");
assert.equal(lib.statusLabel("published"), "발행");
assert.equal(lib.statusLabel("failed"), "실패");
assert.equal(lib.channelLabel("naver_blog"), "네이버 블로그");
assert.equal(lib.channelLabel("tistory"), "티스토리");
assert.equal(lib.safeEditorUrl("javascript:alert(1)"), "");
assert.equal(lib.safeEditorUrl("https://blog.naver.com/PostWriteForm.naver?logNo=1"), "https://blog.naver.com/PostWriteForm.naver?logNo=1");

const reports = [
  { post_id: "p1", channel: "naver_blog", status: "draft_saved", title: "경량패딩 <추천>", editor_url: "https://blog.naver.com/PostWriteForm.naver?logNo=1", saved_at: "2026-12-18T00:30:00+00:00", error: "" },
  { post_id: "p2", channel: "tistory", status: "published", title: "가습기 비교", editor_url: "https://example.tistory.com/1", saved_at: "2026-12-18T01:30:00+00:00", error: "" },
  { post_id: "p3", channel: "naver_blog", status: "failed", title: "비니", editor_url: "", saved_at: "2026-12-18T02:30:00+00:00", error: "SmartEditor timeout" }
];
const totals = lib.summarize(reports);
assert.equal(totals.summary.draft_saved, 1);
assert.equal(totals.summary.published, 1);
assert.equal(totals.summary.failed, 1);
assert.equal(totals.by_channel.naver_blog.draft_saved, 1);
assert.equal(totals.by_channel.tistory.published, 1);
// Server totals (all records) win over counting the capped list.
const serverTotals = lib.summarize(Array.from({ length: 78 }, () => ({ channel: "tistory", status: "published" })));
assert.match(lib.renderMarkup([{ channel: "tistory", status: "published" }], serverTotals), /전체 <b>78<\/b>/);

const markup = lib.renderMarkup(reports);
assert.ok(markup.includes("data-publish-report-item"));
assert.ok(markup.includes("data-publish-report-summary"));
assert.ok(markup.includes("임시저장"));
assert.ok(markup.includes("에디터 열기"));
assert.ok(markup.includes("경량패딩 &lt;추천&gt;"), "report title must be escaped");
assert.ok(!markup.includes("<추천>"));
assert.ok(markup.includes('href="https://blog.naver.com/PostWriteForm.naver?logNo=1"'));
assert.ok(lib.renderMarkup([]).includes("data-publish-report-empty"));

const payload = lib.buildDraftPayload({
  topic: "경량패딩 추천",
  titles: [{ text: "올겨울 경량패딩 추천 3선" }],
  sections: [{ heading: "추천 기준", paragraphs: ["가볍고 따뜻한 제품을 골랐습니다.", "가격대도 비교했습니다."] }],
  hashtags: ["#경량패딩", "#패션"],
  image_plan: [
    { src: "https://cdn.example.test/a.jpg", alt: "대표 이미지", caption: "대표" },
    { src: "asset-uuid-not-url", alt: "자산 id" }
  ]
}, { post_id: "nexus-test-001" });
assert.equal(payload.post_id, "nexus-test-001");
assert.equal(payload.channel, "naver_blog");
assert.equal(payload.status, "pending");
assert.equal(payload.title, "올겨울 경량패딩 추천 3선");
assert.ok(payload.body_lines.includes("## 추천 기준"));
assert.ok(payload.body_lines.includes("가볍고 따뜻한 제품을 골랐습니다."));
assert.deepEqual(payload.tags, ["경량패딩", "패션"]);
assert.equal(payload.images.length, 1, "only http(s) image URLs belong in the watcher manifest");
assert.equal(payload.images[0].placeholder, "img1");
assert.equal(payload.markdown, "# 올겨울 경량패딩 추천 3선");

const autoId = lib.buildDraftPayload({ topic: "AI안경", titles: [{ text: "AI안경" }], sections: [], hashtags: [], image_plan: [] });
assert.ok(autoId.post_id.startsWith("nexus-ai안경-"));
assert.equal(autoId.images.length, 0);
assert.equal(autoId.title, "AI안경");

/* 2026-12-31: body_lines start with the Coupang disclosure, then the AI virtual person notice; image labels survive. */
const disclosed = lib.buildDraftPayload({
  topic: "경량패딩 시착",
  headlines: ["경량패딩 시착"], title: "경량패딩 시착",
  sections: [{ heading: "입어보니", paragraphs: ["핏이 좋았습니다."] }],
  image_plan: [{ src: "https://cdn.example.test/model.jpg", alt: "시착", caption: "시착 컷", ai_virtual_person: true, label: "광고, 가상 인물" }],
  affiliate: { platform: "coupang", disclosure: "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다." },
  ai_virtual_person: true
}, { post_id: "nexus-ai-001" });
assert.equal(disclosed.body_lines[0], "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.");
assert.equal(disclosed.body_lines[1], "광고, 인공지능(AI)을 기반으로 생성된 가상인물이 포함된 게시물입니다.");
assert.ok(disclosed.body_lines.indexOf("## 입어보니") > 1, "top notices come before the body");
assert.equal(disclosed.images[0].label, "광고, 가상 인물");
assert.equal(disclosed.images[0].ai_virtual_person, true);

/* Initial load() must keep the server totals (78) instead of recounting the capped 50-row list. */
{
  const workspaceHtml = readFileSync(fileURLToPath(new URL("../workspace.html", import.meta.url)), "utf8");
  const loadSource = workspaceHtml.split("\n").find((line) => line.startsWith("async function load(){"));
  assert.ok(loadSource, "workspace.html load() must be a single extractable line");
  assert.ok(workspaceHtml.includes("publishTotals:payload.publishTotals??null"), "cache hydration keeps publishTotals");

  const reports = Array.from({ length: 50 }, (_, i) => ({ post_id: "p" + i, channel: "tistory", status: "published" }));
  const serverTotals = {
    summary: { draft_saved: 0, published: 78, uploaded_private: 0, inbox_delivered: 0, failed: 0, total: 78 },
    by_channel: { tistory: { published: 78, total: 78, today_published: 0 } },
    today: { published: 0, failed: 0, uploaded_private: 0, inbox_delivered: 0, total: 0 }
  };
  let renderedTotals = null;
  const baseApi = async (url) => {
    if (url.endsWith("/publish/report")) return { items: reports, ...serverTotals };
    if (url.endsWith("/channels")) return { items: [] };
    if (url.endsWith("/overview") || url.endsWith("/analytics") || url.endsWith("/trends")) return {};
    return { items: [] };
  };
  const sandbox = {
    console,
    window: { clearTimeout() {}, setTimeout() { return 0; } },
    api: baseApi,
    active: { workspace_id: "ws-test" },
    data: { overview: {}, channels: [], jobs: [], publishReports: [], publishTotals: null },
    loadRequestId: 0, loadRecoveryTimer: null, lastSuccessfulLoadAt: null,
    setTopRefreshBusy() {}, $() { return null; }, say() {}, setSyncBadge() {},
    allowNetworkOverlay() {}, writeWorkspaceDataCache() {}, persistWorkspaceSnapshot() {},
    render() { renderedTotals = sandbox.data.publishTotals; },
    renderTopics() {}, renderTrends() {},
    loadGlobalIntelligence: async () => {}
  };
  vm.createContext(sandbox);
  vm.runInContext(loadSource, sandbox);
  await sandbox.load();
  assert.equal(sandbox.data.publishReports.length, 50, "the visible list keeps the capped 50 rows");
  assert.equal(sandbox.data.publishTotals && sandbox.data.publishTotals.summary.total, 78, "initial load() stores server totals (78), not the 50-row recount");
  assert.equal(sandbox.data.publishTotals.by_channel, serverTotals.by_channel);
  assert.equal(sandbox.data.publishTotals.today, serverTotals.today);
  assert.equal(renderedTotals && renderedTotals.summary.total, 78, "the first render after load() sees 78");

  const previousTotals = sandbox.data.publishTotals;
  sandbox.api = async (url) => {
    if (url.endsWith("/publish/report")) throw new Error("report timeout");
    return { items: [] };
  };
  await sandbox.load();
  assert.equal(sandbox.data.publishTotals, previousTotals, "a failed report refresh keeps the previous totals");
}

/* Analytics publish report prefers the server totals (78) over the capped list and falls back when absent. */
{
  const consoleV3Source = readFileSync(fileURLToPath(new URL("../frontend/nexus-console-v3.js", import.meta.url)), "utf8");
  const host = { innerHTML: "" };
  const store = new Map();
  const sandbox = {
    console,
    Element: class {},
    localStorage: { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v)) },
    requestAnimationFrame: (cb) => cb(),
    addEventListener() {},
    location: { origin: "https://example.test" },
    document: {
      getElementById: (id) => (id === "analytics-publish-report" ? host : null),
      querySelector: (sel) => (sel === ".view.active" ? { id: "view-analytics" } : null),
      querySelectorAll: () => [],
      addEventListener() {},
      dispatchEvent() {},
      createElement: () => ({ style: {}, dataset: {}, classList: { add() {}, toggle() {} }, setAttribute() {} })
    },
    CustomEvent: class { constructor(type, init) { this.type = type; this.detail = init && init.detail; } },
    setTimeout, clearTimeout
  };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(consoleV3Source, sandbox);

  const reports50 = Array.from({ length: 50 }, (_, i) => ({ post_id: "p" + i, channel: "tistory", status: "published", title: "t" + i }));
  const totals78 = {
    summary: { draft_saved: 0, published: 78, uploaded_private: 0, inbox_delivered: 0, failed: 0, total: 78 },
    by_channel: { tistory: { published: 60, total: 60 }, naver_blog: { published: 18, total: 18 } },
    today: { published: 0, failed: 0, uploaded_private: 0, inbox_delivered: 0, total: 0 }
  };
  const baseData = { analytics: {}, channels: [], jobs: [], publishReports: reports50 };
  sandbox.NexusConsoleV3.init({ state: () => ({ data: { ...baseData, publishTotals: totals78 } }) });
  assert.match(host.innerHTML, /발행 완료 <strong>78<\/strong>/, "analytics shows the server total 78");
  assert.match(host.innerHTML, /<td>티스토리<\/td><td class="num">60<\/td><td class="num">0<\/td><td class="num">0<\/td><td class="num">60<\/td>/, "analytics channel table uses server by_channel totals");
  host.innerHTML = "";
  sandbox.NexusConsoleV3.init({ state: () => ({ data: { ...baseData, publishTotals: null } }) });
  assert.match(host.innerHTML, /발행 완료 <strong>50<\/strong>/, "analytics falls back to counting the report list without totals");
}

/* ---------------------------------------------------------------------------
 * Scalable panel: channel chips, search, date grouping and 더 보기 pagination
 * ------------------------------------------------------------------------- */
const NOW = new Date("2026-12-27T09:00:00+09:00");

function makeReport(overrides) {
  return {
    post_id: "p",
    channel: "tistory",
    status: "published",
    title: "글",
    editor_url: "",
    error: "",
    saved_at: "2026-12-27T08:00:00+09:00",
    ...(overrides || {})
  };
}

function channelBucket(total, published) {
  return { draft_saved: 0, published: published == null ? total : published, uploaded_private: 0, inbox_delivered: 0, failed: 0, total };
}

const totals78 = {
  summary: { draft_saved: 3, published: 70, uploaded_private: 2, inbox_delivered: 1, failed: 2, total: 78 },
  by_channel: {
    tistory: channelBucket(23, 21),
    naver_blog: channelBucket(22, 20),
    youtube: channelBucket(21, 19),
    tiktok: channelBucket(8, 7),
    instagram: channelBucket(3, 2),
    threads: channelBucket(1, 1)
  },
  today: { published: 4, failed: 1, uploaded_private: 0, inbox_delivered: 0, total: 6 }
};

/* 50-row initial slice covering every channel, newest first. */
const slice50 = [];
for (let i = 0; i < 50; i += 1) {
  const channel = i < 20 ? "tistory" : i < 36 ? "naver_blog" : i < 46 ? "youtube" : i < 49 ? "tiktok" : "threads";
  slice50.push(makeReport({
    post_id: "p" + i,
    channel,
    status: i % 7 === 0 ? "failed" : "published",
    title: i === 3 ? "경량패딩 추천 3선" : i === 12 ? "가습기 비교" : "글 " + i,
    saved_at: new Date(NOW.getTime() - i * 3600 * 1000).toISOString()
  }));
}

/* 1. Channel chips expose server publishTotals.by_channel counts. */
{
  const state = lib.buildViewState(slice50, totals78);
  const html = lib.renderPanelMarkup(state);
  for (const [key, label, count] of [
    ["", "전체", 78], ["tistory", "티스토리", 23], ["naver_blog", "네이버 블로그", 22], ["youtube", "YouTube", 21],
    ["tiktok", "TikTok", 8], ["instagram", "Instagram", 3], ["threads", "Threads", 1]
  ]) {
    assert.ok(
      html.includes(`data-publish-channel-filter="${key}"`),
      `channel chip ${key} must render`
    );
    assert.ok(
      html.includes(`${label} <b data-publish-chip-count>${count}</b>`),
      `channel chip ${label} must show server count ${count}`
    );
  }
  assert.ok(html.includes('data-publish-action="channel"'), "chips are channel filter buttons");
  assert.match(html, /class="publish-chip is-active" aria-pressed="true" data-publish-action="channel" data-publish-channel-filter=""/);
  assert.ok(html.includes("data-publish-search"), "search input must render");
}

/* 2. Channel filter: local when the channel rows are already in memory, otherwise fetch by channel. */
{
  const calls = [];
  const state = lib.buildViewState(slice50, totals78);
  const threads = await lib.selectChannel("threads", {
    state,
    loadPage: async (params) => { calls.push(params); return { items: [], total: 0 }; }
  });
  assert.equal(calls.length, 0, "a channel whose rows are all in the initial slice needs no request");
  assert.equal(threads.items.length, 1);
  assert.equal(threads.items[0].channel, "threads");
  assert.equal(state.channel, "threads");
  let html = lib.renderPanelMarkup(state);
  assert.ok(!html.includes('data-publish-channel="tistory"'), "channel filter hides other channels");
  assert.match(html, /aria-pressed="true" data-publish-action="channel" data-publish-channel-filter="threads"/);

  const tistoryRows = Array.from({ length: 23 }, (_, i) => makeReport({ post_id: "t" + i, channel: "tistory", title: "티스토리 글 " + i }));
  const filtered = await lib.selectChannel("tistory", {
    state,
    loadPage: async (params) => {
      calls.push(params);
      return { items: tistoryRows, total: 23, offset: 0, limit: 50, has_more: false, summary: { total: 23 } };
    }
  });
  assert.deepEqual(calls, [{ channel: "tistory", limit: 50, offset: 0 }], "a truncated channel is fetched with ?channel=&limit=&offset=0");
  assert.equal(filtered.items.length, 23);
  assert.equal(filtered.hasMore, false);
  html = lib.renderPanelMarkup(state);
  assert.ok(html.includes("티스토리 글 22"));
  assert.ok(!html.includes("data-publish-channel=\"naver_blog\""));
  assert.ok(html.includes("티스토리 <b data-publish-chip-count>23</b>"), "chip count keeps the server total");

  await lib.selectChannel("tistory", { state, loadPage: async () => { throw new Error("should not refetch"); } });
  assert.equal(calls.length, 1, "a fetched channel dataset is cached");

  await lib.selectChannel("", { state, loadPage: async () => { throw new Error("should not fetch all"); } });
  assert.equal(state.channel, "");
  assert.equal(state.datasets[""].items.length, 50);
}

/* 2b. Channel fetch failure shows an error + retry button and keeps the channel selected. */
{
  const errorState = lib.buildViewState(slice50, totals78);
  const errored = await lib.selectChannel("instagram", {
    state: errorState,
    loadPage: async () => { throw new Error("network down"); }
  });
  assert.equal(errored.error, "network down");
  assert.equal(errorState.channel, "instagram");
  const html = lib.renderPanelMarkup(errorState);
  assert.ok(html.includes("network down"));
  assert.ok(html.includes("다시 불러오기"));
}

/* 3. Search filters title/channel/slug/status (multi-word AND, case-insensitive). */
{
  assert.ok(lib.matchesQuery(makeReport({ title: "경량패딩 추천", channel: "naver_blog", post_id: "nexus-winter-padding" }), "패딩"));
  assert.ok(lib.matchesQuery(makeReport({ channel: "naver_blog" }), "NAVER"), "channel key matches case-insensitively");
  assert.ok(lib.matchesQuery(makeReport({ channel: "naver_blog" }), "네이버"), "channel label matches");
  assert.ok(lib.matchesQuery(makeReport({ post_id: "nexus-humidifier-review" }), "humidifier"), "slug/post_id matches");
  assert.ok(lib.matchesQuery(makeReport({ post_id: "x", editor_url: "https://example.tistory.com/entry/겨울-자동차-배터리" }), "배터리"), "editor url slug matches");
  assert.ok(lib.matchesQuery(makeReport({ status: "failed" }), "실패"), "status label matches");
  assert.ok(lib.matchesQuery(makeReport({ title: "경량패딩 추천", channel: "naver_blog" }), "패딩 네이버"), "tokens are ANDed");
  assert.ok(!lib.matchesQuery(makeReport({ title: "가습기" }), "자동차"));

  const state = lib.buildViewState(slice50, totals78);
  lib.setQuery("가습기", { state });
  let html = lib.renderPanelMarkup(state);
  assert.ok(html.includes("가습기 비교"));
  assert.ok(!html.includes("경량패딩 추천 3선"), "non-matching rows are hidden while searching");
  assert.ok(html.includes('value="가습기"'), "search input keeps the query");
  assert.match(html, /<span class="muted publish-result-count" data-publish-result-count>표시 1 \/ 불러온 50 · 전체 78<\/span>/);

  lib.setQuery("없는검색어", { state });
  html = lib.renderPanelMarkup(state);
  assert.ok(html.includes("data-publish-empty-filter"));
  assert.ok(html.includes("검색 조건에 맞는 발행 기록이 없습니다."));

  lib.setQuery('\"><script>alert(1)</script>', { state });
  html = lib.renderPanelMarkup(state);
  assert.ok(!html.includes("<script>alert(1)</script>"), "query is escaped in the input value");
}

/* 4. Date grouping: 오늘 / 어제 / 최근 7일 / 이전 with KST day boundaries. */
{
  assert.equal(lib.dateGroupKey("2026-12-27T00:10:00+09:00", NOW), "today");
  assert.equal(lib.dateGroupKey("2026-12-26T15:30:00+00:00", NOW), "today", "KST midnight boundary belongs to today");
  assert.equal(lib.dateGroupKey("2026-12-26T14:30:00+00:00", NOW), "yesterday", "23:30 KST the day before is yesterday");
  assert.equal(lib.dateGroupKey("2026-12-21T03:00:00+09:00", NOW), "week", "6 days ago is within the last 7 days");
  assert.equal(lib.dateGroupKey("2026-12-20T23:59:00+09:00", NOW), "older", "7 days ago falls into 이전");
  assert.equal(lib.dateGroupKey("", NOW), "older", "undated records fall into 이전");
  assert.equal(lib.dateGroupKey("not-a-date", NOW), "older");

  const dated = [
    makeReport({ post_id: "today-1", title: "오늘 글", saved_at: "2026-12-27T08:00:00+09:00" }),
    makeReport({ post_id: "yday-1", title: "어제 글", saved_at: "2026-12-26T20:00:00+09:00" }),
    makeReport({ post_id: "week-1", title: "주간 글", saved_at: "2026-12-23T10:00:00+09:00" }),
    makeReport({ post_id: "old-1", title: "이전 글 A", saved_at: "2026-12-10T10:00:00+09:00" }),
    makeReport({ post_id: "old-2", title: "이전 글 B", saved_at: "2026-11-30T10:00:00+09:00" })
  ];
  const grouped = lib.groupReportsByDate(dated, NOW);
  assert.deepEqual(grouped.map((group) => [group.key, group.items.length]), [["today", 1], ["yesterday", 1], ["week", 1], ["older", 2]]);

  const state = lib.buildViewState(dated, lib.summarize(dated));
  state.now = NOW;
  let html = lib.renderPanelMarkup(state);
  assert.match(html, /<details class="publish-group" data-publish-group="today" open>/);
  assert.match(html, /<summary class="publish-group-summary"><span>오늘<\/span> <b>1<\/b>건<\/summary>/);
  assert.match(html, /<details class="publish-group" data-publish-group="yesterday">/);
  assert.match(html, /<details class="publish-group" data-publish-group="week">/);
  assert.match(html, /<details class="publish-group" data-publish-group="older">/);
  assert.match(html, /<span>이전<\/span> <b>2<\/b>건/);
  assert.ok(html.indexOf('data-publish-group="today"') < html.indexOf('data-publish-group="older"'), "groups render newest first");

  lib.toggleGroup("older", true, { state });
  lib.toggleGroup("today", false, { state });
  html = lib.renderPanelMarkup(state);
  assert.match(html, /<details class="publish-group" data-publish-group="older" open>/);
  assert.match(html, /<details class="publish-group" data-publish-group="today">/);

  lib.setQuery("이전 글", { state });
  html = lib.renderPanelMarkup(state);
  assert.match(html, /<details class="publish-group" data-publish-group="older" open>/, "search results expand their group");
  assert.ok(html.includes("이전 글 A") && html.includes("이전 글 B"));

  const onlyOld = lib.buildViewState([makeReport({ saved_at: "2026-12-01T10:00:00+09:00" })]);
  onlyOld.now = NOW;
  assert.match(lib.renderPanelMarkup(onlyOld), /<details class="publish-group" data-publish-group="older" open>/, "the latest non-empty group is open even when it is 이전");
}

/* 5. 더 보기 paging: offset advances, rows append, button hides at the end, failures retry. */
{
  const state = lib.buildViewState(slice50, totals78);
  state.now = NOW;
  let html = lib.renderPanelMarkup(state);
  assert.match(html, /data-publish-action="load-more">더 보기 \(남은 28건\)<\/button>/);
  assert.match(html, /표시 50 \/ 불러온 50 · 전체 78/);

  const calls = [];
  const extra = Array.from({ length: 28 }, (_, i) => makeReport({
    post_id: "p" + (50 + i),
    channel: "tistory",
    title: "옛글 " + i,
    saved_at: new Date(NOW.getTime() - (50 + i) * 3600 * 1000).toISOString()
  }));
  const result = await lib.loadMore({
    state,
    loadPage: async (params) => {
      calls.push(params);
      return { items: extra, total: 78, offset: 50, limit: 100, has_more: false, summary: { total: 78 } };
    }
  });
  assert.deepEqual(calls, [{ channel: "", limit: 100, offset: 50 }], "더 보기 requests the next offset with a larger limit");
  assert.equal(result.items.length, 78);
  assert.equal(result.offset, 78);
  assert.equal(result.hasMore, false);
  html = lib.renderPanelMarkup(state);
  assert.ok(!html.includes('data-publish-action="load-more"'), "더 보기 disappears once every row is loaded");
  assert.match(html, /표시 78 \/ 불러온 78 · 전체 78/);
  assert.ok(html.includes("옛글 27"));
  assert.match(html, /<details class="publish-group" data-publish-group="week" open>/, "the group that received new rows opens");

  await lib.loadMore({ state, loadPage: async () => { throw new Error("should not request"); } });
  assert.equal(calls.length, 1);

  const channelTotals = {
    summary: { ...totals78.summary, total: 120 },
    by_channel: { ...totals78.by_channel, tistory: channelBucket(120, 110) },
    today: totals78.today
  };
  const channelState = lib.buildViewState(slice50, channelTotals);
  channelState.now = NOW;
  const firstPage = Array.from({ length: 50 }, (_, i) => makeReport({ post_id: "c" + i, channel: "tistory" }));
  const channelCalls = [];
  const loaded = await lib.selectChannel("tistory", {
    state: channelState,
    loadPage: async (params) => {
      channelCalls.push(params);
      return { items: firstPage, total: 120, offset: 0, limit: 50, has_more: true, summary: { total: 120 } };
    }
  });
  assert.equal(loaded.hasMore, true);
  assert.equal(loaded.total, 120);
  assert.match(lib.renderPanelMarkup(channelState), /더 보기 \(남은 70건\)/);
  const restPage = Array.from({ length: 70 }, (_, i) => makeReport({ post_id: "c" + (50 + i), channel: "tistory" }));
  const done = await lib.loadMore({
    state: channelState,
    loadPage: async (params) => {
      channelCalls.push(params);
      return { items: restPage, total: 120, offset: 50, limit: 100, has_more: false, summary: { total: 120 } };
    }
  });
  assert.deepEqual(channelCalls, [
    { channel: "tistory", limit: 50, offset: 0 },
    { channel: "tistory", limit: 100, offset: 50 }
  ]);
  assert.equal(done.items.length, 120);
  assert.equal(done.hasMore, false);
  assert.ok(!lib.renderPanelMarkup(channelState).includes('data-publish-action="load-more"'));

  const failState = lib.buildViewState(slice50, totals78);
  failState.now = NOW;
  const failed = await lib.loadMore({ state: failState, loadPage: async () => { throw new Error("timeout"); } });
  assert.equal(failed.error, "timeout");
  assert.equal(failed.items.length, 50, "loaded rows survive a failed page");
  assert.equal(failed.hasMore, true);
  const failHtml = lib.renderPanelMarkup(failState);
  assert.ok(failHtml.includes("timeout"));
  assert.ok(failHtml.includes("다시 불러오기"));
  const retryCalls = [];
  await lib.loadMore({
    state: failState,
    loadPage: async (params) => { retryCalls.push(params); return { items: extra, total: 78, offset: 50, has_more: false, summary: { total: 78 } }; }
  });
  assert.deepEqual(retryCalls, [{ channel: "", limit: 100, offset: 50 }]);
  assert.equal(failState.datasets[""].error, "");
}

/* 6. fetchPublishReports keeps the legacy ?limit=50 URL and adds offset/channel. */
{
  const originalFetch = globalThis.fetch;
  const urls = [];
  globalThis.fetch = async (url) => { urls.push(String(url)); return { ok: true, json: async () => ({ items: [] }) }; };
  try {
    await lib.fetchPublishReports({ workspaceId: "ws 1", accessToken: "tok" });
    await lib.fetchPublishReports({ workspaceId: "ws 1", channel: "tistory", limit: 100, offset: 50 });
    await lib.fetchPublishReports({ workspaceId: "ws 1", limit: 500, offset: -3 });
  } finally {
    globalThis.fetch = originalFetch;
  }
  assert.equal(urls[0], "/api/hosted/workspaces/ws%201/publish/report?limit=50");
  assert.equal(urls[1], "/api/hosted/workspaces/ws%201/publish/report?limit=100&offset=50&channel=tistory");
  assert.equal(urls[2], "/api/hosted/workspaces/ws%201/publish/report?limit=200", "limit is capped at the API maximum 200");
}

/* 7. Host binding: chip click, search input, 더 보기 click and details toggle. */
{
  function fakeHost() {
    const listeners = {};
    return {
      innerHTML: "",
      addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
      dispatch(type, event) { (listeners[type] || []).forEach((fn) => fn(event)); }
    };
  }
  function fakeTarget(attrs) {
    return { ...attrs, getAttribute: (name) => (Object.prototype.hasOwnProperty.call(attrs, name) ? attrs[name] : null), parentElement: null };
  }
  lib.resetPanel();
  const calls = [];
  const host = fakeHost();
  lib.configure({
    workspaceId: "ws-live",
    accessToken: "tok",
    loadPage: async (params) => {
      calls.push(params);
      if (params.channel === "tistory") {
        return { items: Array.from({ length: 23 }, (_, i) => makeReport({ post_id: "t" + i, channel: "tistory", title: "티스토리 " + i })), total: 23, offset: 0, has_more: false, summary: { total: 23 } };
      }
      return { items: [makeReport({ post_id: "more-1", channel: "threads", title: "더 불러온 글" })], total: 79, offset: 50, has_more: false, summary: { total: 79 } };
    }
  });
  lib.renderInto(host, slice50, totals78);
  const state = lib.getPanelState();
  assert.equal(state.workspaceId, "ws-live");
  assert.ok(host.innerHTML.includes('data-publish-search'));
  assert.equal(state.datasets[""].hasMore, true);

  host.dispatch("click", {
    target: fakeTarget({ "data-publish-action": "channel", "data-publish-channel-filter": "tistory" }),
    preventDefault() {}
  });
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.deepEqual(calls[0], { channel: "tistory", limit: 50, offset: 0 });
  assert.equal(state.channel, "tistory");
  assert.equal(state.datasets.tistory.items.length, 23);
  assert.ok(host.innerHTML.includes("티스토리 22"));

  host.dispatch("input", { target: fakeTarget({ "data-publish-search": "", value: "티스토리 7" }) });
  assert.equal(state.query, "티스토리 7");
  assert.ok(host.innerHTML.includes('value="티스토리 7"'));
  host.dispatch("keydown", { target: fakeTarget({ "data-publish-search": "" }), key: "Escape", preventDefault() {} });
  assert.equal(state.query, "");

  host.dispatch("click", {
    target: fakeTarget({ "data-publish-action": "channel", "data-publish-channel-filter": "" }),
    preventDefault() {}
  });
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.equal(state.channel, "");
  const before = calls.length;
  host.dispatch("click", { target: fakeTarget({ "data-publish-action": "load-more" }), preventDefault() {} });
  await new Promise((resolve) => setTimeout(resolve, 0));
  assert.deepEqual(calls[before], { channel: "", limit: 100, offset: 50 });
  assert.equal(state.datasets[""].items.length, 51);
  assert.ok(host.innerHTML.includes("더 불러온 글"));

  host.dispatch("toggle", { target: { getAttribute: (name) => (name === "data-publish-group" ? "week" : null), open: true } });
  assert.equal(state.open.week, true);

  // Rendering again with a fresh first slice merges instead of dropping paged rows.
  lib.renderInto(host, slice50, totals78);
  assert.equal(state.datasets[""].items.length, 51, "paged-in rows survive a dashboard refresh");
  lib.resetPanel();
}

console.log("NEXUS_PUBLISH_STATUS: all checks passed");
