/* Run: node tests/test_lipsync_orders_ui.js */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const src = readFileSync(fileURLToPath(new URL("../frontend/nexus-lipsync-orders.js", import.meta.url)), "utf8");

function makeEnv(role) {
  const created = [];
  const view = { className: "view", hidden: false };
  const sandbox = {
    console,
    document: {
      getElementById: (id) => (id === "view-review" ? { ...view, appendChild: (el) => created.push(el) } : null),
      createElement: () => ({
        dataset: {}, hidden: false, addEventListener() {},
        querySelector: () => ({ innerHTML: "" }),
        set innerHTML(v) { this._html = v; }, get innerHTML() { return this._html; }
      })
    }
  };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(src, sandbox);
  let calls = 0;
  sandbox.NexusLipsyncOrders.init({
    state: () => ({ active: { workspace_id: "ws1", member_role: role } }),
    api: () => { calls += 1; return Promise.resolve({ items: [] }); }
  });
  return { sandbox, created, calls: () => calls };
}

// The visible state follows the PC stage first, then the review/approval/publish stage.
const { sandbox, created, calls } = makeEnv("viewer");
const st = sandbox.NexusLipsyncOrders._stateOf;
assert.equal(st({ status: "new", order_state: "queued" }), "queued");
assert.equal(st({ status: "producing", order_state: "running" }), "running");
assert.equal(st({ status: "review", order_state: "done" }), "review");
assert.equal(st({ status: "approved", order_state: "done" }), "approved");
assert.equal(st({ status: "published", order_state: "done" }), "published");
assert.equal(st({ status: "rejected", order_state: "failed" }), "failed");
assert.equal(st({ status: "rejected", order_state: "done" }), "rejected", "a human rejection is its own state");
assert.equal(st({ status: "rejected", order_state: "expired" }), "expired");

// Announcers are laid out like the AI STUDIO library: grouped by shot type (id suffix), library order inside each group.
const grp = sandbox.NexusLipsyncOrders._groupAnnouncers([
  { id: "yujin", name: "A" }, { id: "yujin_ots", name: "B" }, { id: "seoa_3d", name: "C" },
  { id: "yujin_stand", name: "D" }, { id: "yujin_full", name: "E" }
]);
const J = (v) => JSON.stringify(v); // arrays from the vm sandbox have another prototype
assert.equal(J(grp.map((g) => g.key)), J(["front", "side", "full"]));
assert.equal(J(grp[0].items.map((x) => x.id)), J(["yujin", "seoa_3d"]), "front keeps the catalog order");
assert.equal(J(grp[1].items.map((x) => x.id)), J(["yujin_ots", "yujin_stand"]));
assert.equal(grp[2].items.length, 1);
assert.ok(/lo-ghead/.test(src) && !/data-lo-search/.test(src), "no search box, no per-person headings");

// The preview has its own full-screen button (the browser one can be clipped in a narrow box).
assert.ok(/data-lo-fullscreen/.test(src) && /requestFullscreen/.test(src));

// Nothing is requested before the review tab is active (no polling in the background).
assert.equal(created.length, 1, "panel is created once");
assert.equal(calls(), 0);

// A viewer's panel has no order form and no approve button.
assert.ok(/canEdit\(\) \? formHtml\(\)/.test(src));
assert.ok(/s === "review" && canApprove\(\)/.test(src));

// Approval needs a confirmation, goes through the bearer API only, and publishing is never triggered here.
assert.ok(/window\.confirm\(/.test(src));
assert.ok(/\/approve"/.test(src));
assert.ok(/\/reject"/.test(src));
assert.ok(!/\/api\/lipsync\//.test(src), "the browser never uses the X-Api-Key routes");
assert.ok(!/published|publish_url/.test(src.replace(/s === "published"|"published"|publish_url|publish_privacy|published:/g, "")), "no publish call");

// Links are signed https links only, never stored; JSON bodies declare their type; the rights box is required.
assert.ok(!/localStorage|sessionStorage/.test(src));
assert.ok(/\^https:\\\/\\\//.test(src));
const posts = src.match(/bridge\.api\([^;]+?\{ method: "POST"[^;]+?\}\)/g) || [];
assert.equal(posts.length, 3, "order, reject and approve are the only POSTs");
for (const call of posts) assert.ok(/headers: \{ "Content-Type": "application\/json" \}/.test(call), call);
assert.ok(/rights_confirmed: true/.test(src), "the order still carries the flag the server and the PC agent require");
assert.ok(!/data-lo-rights|복제 목소리 사용 권한/.test(src), "no rights checkbox or wording in the order form");
// All order text is escaped before it is written into the page.
assert.ok(/esc\(it\.title\)/.test(src) && /esc\(it\.order_error\)/.test(src));

// Rendering: an editor sees "최종 승인" only on a finished (review) order; a viewer never does.
async function render(role) {
  const parts = {};
  const panel = { dataset: {}, hidden: false, addEventListener() {}, querySelector: (sel) => (parts[sel] = parts[sel] || { innerHTML: "" }), set innerHTML(v) {}, get innerHTML() { return ""; } };
  const sb = {
    console, setInterval: () => 1, clearInterval() {},
    document: {
      getElementById: (id) => (id === "view-review" ? { className: "view active", hidden: false, appendChild() {} } : id === "lipsync-orders" ? panel : null),
      createElement: () => panel
    }
  };
  sb.window = sb;
  vm.createContext(sb);
  vm.runInContext(src, sb);
  const files = { mp4: { bytes: 1 }, srt: { bytes: 1 } };
  const items = [
    { request_id: "r1", title: "<b>x</b>", status: "review", order_state: "done", order_spec: { announcer: "cg12" }, result_files: files },
    { request_id: "r2", title: "q", status: "new", order_state: "queued", order_spec: {}, order_expires_at: "2026-12-30T00:00:00Z", result_files: {} },
    { request_id: "r3", title: "p", status: "published", order_state: "done", order_spec: {}, result_files: files, publish_url: "javascript:alert(1)", publish_privacy: "public" }
  ];
  sb.NexusLipsyncOrders.init({ state: () => ({ active: { workspace_id: "ws1", member_role: role } }), api: () => Promise.resolve({ items }) });
  await new Promise((r) => setTimeout(r, 20));
  return parts["[data-lo-list]"].innerHTML;
}
const editorHtml = await render("editor");
assert.ok(editorHtml.includes('data-lo-approve="r1"'));
assert.ok(!editorHtml.includes('data-lo-approve="r2"') && !editorHtml.includes('data-lo-approve="r3"'));
assert.ok(!editorHtml.includes("<b>x</b>") && editorHtml.includes("&lt;b&gt;x&lt;/b&gt;"), "titles are escaped");
assert.ok(!editorHtml.includes("javascript:"), "only https publish links are rendered");
assert.ok(editorHtml.includes("PC 대기 중") && editorHtml.includes("검토 대기") && editorHtml.includes("게시됨"));
const viewerHtml = await render("viewer");
assert.ok(!viewerHtml.includes("data-lo-approve") && viewerHtml.includes("data-lo-preview"));
// Announcer picker: choose by clicking, never by typing an ID. Only visible announcers with a loop video are offered.
const cat = sandbox.NexusLipsyncOrders._parseCatalog({
  items: [
    { id: "seoa_3d", name: { ko: "서아 3D" }, loop: "assets/a.mp4", voice: "seoa", image: "assets/a.webp" },
    { id: "old_hidden", name: { ko: "숨김" }, loop: "assets/b.mp4", voice: "x", hidden: true },
    { id: "no_loop", name: { ko: "루프없음" }, loop: null, voice: "y" },
    { id: "bad id!", name: { ko: "잘못된ID" }, loop: "assets/c.mp4", voice: "z" },
    { id: "cg12_front", name: { ko: "하연 정면" }, loop: "x.mp4.b64", voice: "hayeon", thumb: "/_blob/abc" },
    { id: "cg12_ots", name: { ko: "하연 OTS" }, loop: "x2.mp4", voice: "hayeon", image: "http://insecure.example/x.webp" }
  ]
});
assert.equal(JSON.stringify(cat.announcers.map((a) => a.id)), JSON.stringify(["seoa_3d", "cg12_front", "cg12_ots"]));
assert.equal(JSON.stringify(cat.voices), JSON.stringify([{ id: "seoa", label: "서아 3D" }, { id: "hayeon", label: "하연" }]), "one voice per preset, labelled by the announcer");
assert.equal(cat.announcers[0].img, "https://ai-studio-site-853.pages.dev/assets/a.webp");
assert.equal(cat.announcers[1].img, "https://ai-studio-site-853.pages.dev/_blob/abc");
assert.equal(cat.announcers[2].img, "", "only https images are used");
assert.equal(sandbox.NexusLipsyncOrders._siteUrl(""), "");
assert.ok(/type="hidden" data-lo-announcer/.test(src), "the announcer is stored by clicking, not typed");
assert.ok(!/<input data-lo-announcer/.test(src) && !/<input data-lo-voice/.test(src), "no free-text ID boxes");
assert.ok(/아나운서를 선택해 주세요/.test(src), "ordering without a choice is refused");
assert.ok(/credentials: "omit"/.test(src) && !/localStorage|sessionStorage/.test(src), "catalog is fetched without credentials and kept in memory");

// Simple screen: the form asks only for what is required (options are folded) and the list puts the orders
// that need a person first; finished/failed ones are folded under "지난 주문".
assert.ok(/<details class="lo-more lo-wide">.*data-lo-voice.*data-lo-srt/s.test(src), "voice and subtitles are folded options");
assert.ok(editorHtml.indexOf('data-lo-approve="r1"') < editorHtml.indexOf('class="lo-past"'), "orders to check come first");
assert.ok(editorHtml.includes("지난 주문 (1)") && editorHtml.indexOf("게시됨") > editorHtml.indexOf('class="lo-past"'), "published orders are folded");
assert.ok(/el\.dataset\.loSig === sig/.test(src), "an unchanged list is not repainted (keeps an open preview playing)");

// Thumbnails stored as base64 text (*.webp.b64) are decoded into a data: image, only after a strict base64 check.
assert.ok(/data-lo-b64/.test(src) && /data:image\/webp;base64,/.test(src), "b64 thumbnails are decoded");
assert.ok(/\^\[A-Za-z0-9\+\\\/=\]\+\$/.test(src), "only plain base64 text is accepted");

// the subtitle button saves the file (download link) instead of opening a tab that a pop-up blocker can swallow
assert.ok(!/window\.open\(/.test(src), "subtitle button must not use window.open");
assert.ok(/dl\.download = "subtitles\.srt"/.test(src) && /download=" \+ encodeURIComponent/.test(src), "subtitle button downloads subtitles.srt");
// An open reject box (with the typed reason) and an open preview survive a repaint of the order list.
const mkNode = (attrs, kids) => Object.assign({ hidden: false, firstChild: null, parentNode: null, kids }, attrs);
const taOld = { value: "3번째 문장 발음 수정" };
const rbOld = { hidden: false, querySelector: (s) => (s === "[data-lo-reject-reason]" ? taOld : null) };
const pvOld = { hidden: false, firstChild: {}, tag: "old-preview" };
const rowOld = { getAttribute: () => "id1", querySelector: (s) => (s === "[data-lo-reject-box]" ? rbOld : s === "[data-lo-preview-box]" ? pvOld : null) };
const listOld = { querySelectorAll: () => [rowOld] };
const snap = sandbox.NexusLipsyncOrders._snapshot(listOld);
assert.equal(snap.id1.reject, true);
assert.equal(snap.id1.reason, "3번째 문장 발음 수정");
assert.equal(snap.id1.preview, pvOld);
const taNew = { value: "" };
const rbNew = { hidden: true, querySelector: (s) => (s === "[data-lo-reject-reason]" ? taNew : null) };
let replaced = null;
const pvNew = { parentNode: { replaceChild: (a, b) => { replaced = [a, b]; } } };
const rowNew = { getAttribute: () => "id1", querySelector: (s) => (s === "[data-lo-reject-box]" ? rbNew : s === "[data-lo-preview-box]" ? pvNew : null) };
sandbox.NexusLipsyncOrders._restore({ querySelectorAll: () => [rowNew] }, snap);
assert.equal(rbNew.hidden, false, "the reject box stays open");
assert.equal(taNew.value, "3번째 문장 발음 수정", "the typed reason is kept");
assert.equal(replaced[0], pvOld, "the open preview is put back");
// A row that was not open is untouched, and a vanished row is ignored.
const rbIdle = { hidden: true, querySelector: () => ({ value: "" }) };
sandbox.NexusLipsyncOrders._restore({ querySelectorAll: () => [{ getAttribute: () => "other", querySelector: () => rbIdle }] }, snap);
assert.equal(rbIdle.hidden, true);
// "크게 보기" falls back to an in-page enlarged view when the browser ignores the full screen request.
assert.ok(/function enlarge\(vid\)/.test(src) && /lo-overlay/.test(src) && /fullscreenElement/.test(src));
assert.ok(/Escape/.test(src), "the enlarged view closes with Esc");
console.log("lipsync orders ui tests passed");
