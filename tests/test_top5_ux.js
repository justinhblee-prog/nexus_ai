/* Regression tests for the 2026-12-22 NEXUS TOP 5 UX simplification + globe auto-rotation.
   Run: node tests/test_top5_ux.js */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const read = (rel) => readFileSync(fileURLToPath(new URL(rel, import.meta.url)), "utf8");
const load = (rel, extra = {}) => {
  const store = new Map();
  const sandbox = {
    console, setTimeout, clearTimeout,
    localStorage: { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v)) },
    document: { getElementById: () => null, addEventListener() {}, querySelector: () => null, dispatchEvent() {} },
    CustomEvent: class { constructor(type, init) { this.type = type; this.detail = init && init.detail; } },
    Element: class {}, ...extra
  };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(read(rel), sandbox);
  return { sandbox, store };
};

/* 1. Shorts kit: bracketed meta labels are dropped and captions split by sentence. */
{
  const nle = load("../frontend/studio-nle.js").sandbox.NEXUS_STUDIO_NLE;
  const autoDraft = [
    "[후킹 · 0~2초]",
    "KR에서 지금 막 포착된 \"캠핑 난로 추천\", 첫 컷에 궁금증을 남기세요.",
    "",
    "[장면 1 · 0~3초 | 후킹 컷]",
    "화면: 캠핑 난로 추천 핵심 장면 클로즈업 + 큼직한 자막",
    "자막: \"지금 KR에서 이게 난리 났어요\"",
    "",
    "[장면 2 · 3~9초 | 핵심 포인트]",
    "화면: 반응·장면 2~3컷 빠른 컷 편집",
    "자막: \"포인트 1 · 포인트 2 · 포인트 3\"",
    "",
    "[장면 3 · 9~15초 | 마무리 CTA]",
    "화면: 결과 화면 + 댓글 유도 오버레이",
    "자막: \"여러분은 어떻게 생각하세요? 댓글로 알려주세요\"",
    "",
    "[캡션 · 해시태그]",
    "#캠핑난로추천 #KR #숏폼트렌드 #YouTube",
    "",
    "[근거] KR · YouTube · 출처 순위 6"
  ].join("\n");
  const sentences = nle.splitSentences(autoDraft);
  assert.ok(sentences.every((line) => !/[\[\]]/.test(line)), "bracket labels removed: " + JSON.stringify(sentences));
  assert.ok(!sentences.some((line) => /^(화면|자막)\s*:/.test(line)), "screen/caption prefixes stripped: " + JSON.stringify(sentences));
  assert.ok(!sentences.some((line) => line.startsWith("#")), "hashtag line dropped from narration");
  assert.ok(sentences.includes("지금 KR에서 이게 난리 났어요"), "caption sentence kept");
  assert.ok(sentences.includes("여러분은 어떻게 생각하세요?") && sentences.includes("댓글로 알려주세요"), "caption split by sentence: " + JSON.stringify(sentences));
  assert.ok(sentences.length <= 8, "caption pieces are clean sentences, not fragments: " + sentences.length);

  const scenesText = "장면 1 · 0~3초 후킹 / 캠핑난로 클로즈업\n장면 2 · 3~9초 핵심 포인트 / 반응 컷\n장면 3 · 15~20초 CTA / 결과 화면";
  const scenes = nle.splitScenes(scenesText);
  assert.deepEqual(Array.from(scenes, (s) => s.label), ["후킹", "핵심 포인트", "CTA"], "scene timing meta removed from labels");

  const kit = nle.buildShortsKit({ topic: "캠핑 난로 추천", script: autoDraft, scenes: scenesText, tone: "hooking", durationMs: 30000 });
  assert.ok(!/[\[\]]/.test(kit.hook), "hook is a pure sentence: " + kit.hook);
  assert.ok(!/[\[\]]/.test(kit.script_text.replace(/^Hook$/gm, "")), "kit script has no bracket labels");
  assert.ok(kit.scenes.slice(1).every((scene) => scene.script && !/[\[\]]/.test(scene.script)), "body scenes are clean");
  assert.ok(kit.scenes.length <= 6, "scene count stays compact: " + kit.scenes.length);
}

/* 2. Blog editor: real product name in CTA + draft meta for the approval preview. */
{
  const bb = load("../frontend/nexus-blog-blocks.js").sandbox.NexusBlogBlocks;
  const blocks = Array.from(bb.seed("compare", { topic: "캠핑 난로 추천" }));
  const cta = blocks.find((b) => b.type === "cta");
  assert.equal(cta.product, "캠핑 난로 추천", "CTA product is the request topic, not 제품 1");
  assert.equal(cta.keyword, "캠핑 난로 추천", "Coupang search keyword is the topic");
  const table = blocks.find((b) => b.type === "table");
  assert.ok(!/제품\s*1/.test(table.rows), "comparison rows use the real topic instead of 제품 1: " + table.rows);
  assert.ok(/캠핑 난로 추천/.test(table.rows), "comparison rows carry the topic");
  const html = bb.toHtml(blocks);
  assert.ok(html.includes("👉 캠핑 난로 추천 쿠팡 최저가 확인하기"), "CTA button names the real product");
}

/* 2b. Draft meta attached when a blog post goes to the Naver/Tistory queue. */
{
  const calls = [];
  const bridge = {
    state: () => ({ active: { workspace_id: "wsp_1", member_role: "editor" } }),
    api: (path, opts) => {
      calls.push([path, opts]);
      return Promise.resolve({ doc: null, items: [] });
    },
    say: () => {}
  };
  const store = new Map();
  const sandbox = {
    console, setTimeout, clearTimeout,
    document: { addEventListener() {} }, Element: class {},
    localStorage: { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v)) }
  };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(read("../frontend/nexus-blog-blocks.js"), sandbox);
  const bb2 = sandbox.NexusBlogBlocks;
  const host = { isConnected: true, innerHTML: "", querySelector: () => null, contains: () => true };
  const item = { id: "t:topic-1", no: 3, title: "캠핑 난로 추천" };
  bb2.mount(host, item, bridge);
  const meta = bb2._draftMeta(item);
  assert.equal(meta.topic, "캠핑 난로 추천");
  assert.equal(meta.products[0].variable, "LINK_1");
  assert.equal(meta.products[0].name, "캠핑 난로 추천", "draft meta carries the real product name");
  assert.equal(meta.products[0].keyword, "캠핑 난로 추천");
  assert.equal(meta.affiliate.platform, "coupang", "Coupang affiliation is the default for the queued draft");
  assert.match(meta.affiliate.disclosure, /쿠팡 파트너스/);
  assert.equal(meta.affiliate.links.LINK_1.label, "캠핑 난로 추천");
}

/* 3. Approval preview: flow-bridge context names the current work, not a stale "작성물". */
{
  const preview = load("../frontend/approval-preview.js").sandbox.NexusApprovalPreview;
  const bridge = preview.flowBridgeHtml({ stage: "studio", view: "studio", topic: "캠핑 난로 추천", title: "캠핑 난로 추천 정리" });
  assert.match(bridge, /data-flow-context>트렌드 “캠핑 난로 추천” · 작업 “캠핑 난로 추천 정리”</);
  assert.ok(!bridge.includes("작성물"), "old 작성물 label is gone");
  const noWork = preview.flowBridgeHtml({ stage: "studio", view: "studio", topic: "캠핑 난로 추천" });
  assert.match(noWork, /data-flow-context>트렌드 “캠핑 난로 추천”</);
  assert.ok(!noWork.includes("작업 “"), "no work title → no title label");

  /* Affiliate editor: real product name + Coupang default from the draft meta. */
  const editor = preview.renderAffiliateEditor({
    post_id: "t:topic-1:naver_blog", title: "캠핑 난로 추천", topic: "캠핑 난로 추천",
    body_lines: ["👉 캠핑 난로 추천 쿠팡 최저가 확인하기: {{LINK_1}}"],
    products: [{ variable: "LINK_1", name: "캠핑 난로 추천", url: "" }],
    affiliate: { platform: "coupang", disclosure: "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다." }
  });
  assert.match(editor, /data-ap-var-label[^>]*value="캠핑 난로 추천"/, "variable panel shows the actual product name");
  assert.ok(!editor.includes("제품 1"), "placeholder product name is gone");
  assert.match(editor, /<option value="coupang" selected>쿠팡 파트너스<\/option>/, "affiliate platform defaults to 쿠팡 파트너스");
}

/* 4. Production board: merged channel drafts count as drafts for 승인 대기. */
{
  const board = load("../frontend/nexus-production-board.js").sandbox.NexusProductionBoard;
  const state = {
    active: { workspace_id: "ws1" },
    data: { topics: [{ topic_id: "c19", topic: "캠핑 난로 추천", region: "KR", created_at: "2026-12-22T01:00:00Z" }], jobs: [] },
    reviewBlogItems: [
      { post_id: "t:c19:naver_blog", title: "캠핑 난로 추천", status: "pending", created_at: "2026-12-22T02:00:00Z" },
      { post_id: "t:c19:tistory", title: "캠핑 난로 추천", status: "pending", created_at: "2026-12-22T02:01:00Z" }
    ]
  };
  board.init({ state: () => state });
  const items = board._collect();
  assert.equal(items.length, 1, "two drafts of one topic merge into one board row");
  assert.equal(items[0].step, 5);
  assert.equal(items[0].blogDrafts, 2, "merged row remembers it has two drafts");
  assert.equal(board._waitUnits(items), 2, "승인 대기 count follows the draft count (2)");
}

/* 5. 3D globe auto-rotation constant: slow axial rotation (1~3°/s). */
{
  const map = load("../frontend/nexus-command-map.js").sandbox.NEXUS_COMMAND_MAP;
  assert.ok(map.GLOBE_AUTO_ROTATE_DEG_PER_SEC >= 1 && map.GLOBE_AUTO_ROTATE_DEG_PER_SEC <= 3, "globe auto-rotation speed is 1~3 deg/s");
  const src = read("../frontend/nexus-command-map.js");
  assert.ok(src.includes("view.lon - dt * GLOBE_AUTO_ROTATE_DEG_PER_SEC"), "rotation only changes longitude (west→east)");
  assert.ok(src.includes("if (autoRotate && !drag && !target && dt > 0)"), "rotation pauses while dragging or turning to a target");
  assert.ok(src.includes("stopAutoRotate();"), "interactions stop the rotation");
}

console.log("TOP5 UX + globe regression tests passed");
