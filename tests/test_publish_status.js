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
    allowNetworkOverlay() {}, writeWorkspaceDataCache() {},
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

console.log("NEXUS_PUBLISH_STATUS: all checks passed");
