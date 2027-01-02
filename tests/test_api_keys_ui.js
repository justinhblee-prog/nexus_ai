/* Run: node tests/test_api_keys_ui.js */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const src = readFileSync(fileURLToPath(new URL("../frontend/nexus-api-keys.js", import.meta.url)), "utf8");
const created = [];
let anchorVisible = true;
const clipboardWrites = [];
const makeNode = (tag) => ({
  tag, dataset: {}, attrs: {}, children: [], parentNode: null, textContent: "",
  set innerHTML(v) { this._html = v; }, get innerHTML() { return this._html; },
  setAttribute(k, v) { this.attrs[k] = v; }, appendChild(c) { c.parentNode = this; this.children.push(c); },
  removeChild(c) { this.children = this.children.filter((x) => x !== c); c.parentNode = null; }
});
const sandbox = {
  console,
  navigator: { clipboard: { writeText: (t) => { clipboardWrites.push(t); return Promise.resolve(); } } },
  document: {
    getElementById: (id) => {
      if (id === "manual-channel-panel" && anchorVisible) return { parentNode: { insertBefore: (el) => created.push(el) }, nextSibling: null };
      return null;
    },
    createElement: (tag) => makeNode(tag)
  }
};
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(src, sandbox);
const ak = sandbox.NexusApiKeys;

assert.equal(ak._when(null), "사용 기록 없음");
// Editors and viewers never see the key card, and nothing is requested.
let calls = 0;
ak.init({ state: () => ({ active: { workspace_id: "ws1", member_role: "editor" } }), api: () => { calls += 1; return Promise.resolve({}); } });
assert.equal(created.length, 0);
assert.equal(calls, 0);
// The plain key is never written to storage by the module.
assert.ok(!/localStorage|sessionStorage/.test(src));
assert.ok(/X-Api-Key/.test(src));
// Failures surface the server's detail instead of hiding it behind a generic toast.
assert.ok(/function errorText\(e\)/.test(src));
assert.ok(/say\("API 키를 만들지 못했습니다\." \+ errorText\(e\), true\)/.test(src));
assert.ok(/say\("키를 폐기하지 못했습니다\." \+ errorText\(e\), true\)/.test(src));
// JSON bodies must declare application/json or FastAPI rejects the request with 422.
const posts = src.match(/bridge\.api\([^;]+?\{ method: "POST"[^;]+?\}\)/g) || [];
// create, revoke, reveal (POST is reused through postJson? no: postJson passes method POST directly, see below)
assert.ok(posts.length >= 1);
for (const call of posts) assert.ok(/headers: \{ "Content-Type": "application\/json" \}/.test(call), call);
assert.ok(/function postJson\(path, body\) \{\s*return bridge\.api\(path, \{ method: "POST", headers: \{ "Content-Type": "application\/json" \}, body: body \}\);\s*\}/.test(src));
// Revoked keys are folded away: active keys stay in the list, revoked ones go to a collapsed fold (newest first, max 5 shown).
const mk = (n, r) => ({ id: "k" + n, name: "n" + n, key_prefix: "nxk_" + n, revoked_at: r });
const sp = ak._split([mk(1, null), mk(2, "2026-12-01T00:00:00Z"), mk(3, "2026-12-03T00:00:00Z"), mk(4, null),
  mk(5, "2026-12-02T00:00:00Z"), mk(6, "2026-12-04T00:00:00Z"), mk(7, "2026-12-05T00:00:00Z"), mk(8, "2026-12-06T00:00:00Z"), mk(9, "2026-12-07T00:00:00Z")]);
assert.deepEqual(JSON.parse(JSON.stringify(sp.on.map((k) => k.id))), ["k1", "k4"]);
assert.deepEqual(JSON.parse(JSON.stringify(sp.off.map((k) => k.id))), ["k9", "k8", "k7", "k6", "k3"]);
assert.equal(sp.hidden, 2);
assert.equal(sp.total, 7);
assert.ok(/<details class="ak-off"/.test(src) && /폐기된 키 /.test(src));

// Reveal / copy / hide controls on active keys.
const revealable = { id: "r1", name: "봇", key_prefix: "nxk_abcdefgh", revoked_at: null, can_reveal: true };
const legacy = { id: "l1", name: "옛 봇", key_prefix: "nxk_oldoldol", revoked_at: null, can_reveal: false };
const revoked = { id: "v1", name: "폐기 봇", key_prefix: "nxk_revoked1", revoked_at: "2027-01-01T00:00:00Z", can_reveal: false };
const rHtml = ak._row(revealable), lHtml = ak._row(legacy), vHtml = ak._row(revoked);
assert.ok(rHtml.includes('data-ak-reveal="r1">보기</button>') && rHtml.includes('data-ak-copy="r1">복사</button>') && rHtml.includes('data-ak-revoke="r1"'));
assert.ok(lHtml.includes("이전 발급 키 (재발급 시 다시 보기 가능)") && !lHtml.includes("data-ak-reveal") && !lHtml.includes("data-ak-copy") && lHtml.includes('data-ak-revoke="l1"'));
assert.ok(!vHtml.includes("data-ak-reveal") && !vHtml.includes("data-ak-copy") && vHtml.includes("폐기됨"));
assert.ok(/\/reveal"/.test(src) && /숨기기/.test(src));
// The header copy no longer promises the key can only ever be seen once.
assert.ok(!/이 창을 벗어나면 다시 볼 수 없습니다/.test(src));

// End-to-end click wiring: 보기 fetches the key, shows it in the row, 숨기기 removes it from the DOM.
anchorVisible = false;
const apiCalls = [];
const notices = [];
const bridge = {
  state: () => ({ active: { workspace_id: "ws1", member_role: "admin" } }),
  api: (path, opts) => { apiCalls.push([path, opts || {}]); return Promise.resolve({ key: "nxk_fullsecretkey0123456789012345678901234567890", item: { id: "r1" } }); },
  say: (m, err) => notices.push([m, !!err])
};
ak.init(bridge);
assert.equal(created.length, 0);
const el = {
  handlers: {},
  rows: {},
  addEventListener(type, fn) { this.handlers[type] = fn; },
  querySelector(sel) {
    let m = sel.match(/^\[data-ak-row="([^"]+)"\]$/);
    if (m) return this.rows[m[1]] || null;
    m = sel.match(/^\[data-ak-row="([^"]+)"\] \[data-ak-reveal-box\]$/);
    if (m) return (this.rows[m[1]] && this.rows[m[1]].childNodes.find((c) => c.attrs && "data-ak-reveal-box" in c.attrs)) || null;
    return null;
  }
};
const rowEl = {
  childNodes: [], querySelector: () => null,
  appendChild(c) { c.parentNode = rowEl; this.childNodes.push(c); },
  removeChild(c) { this.childNodes = this.childNodes.filter((x) => x !== c); c.parentNode = null; }
};
el.rows.r1 = rowEl;
ak._wire(el);
const btn = { dataset: { akReveal: "r1" }, textContent: "보기", disabled: false, matches: (s) => s === "[data-ak-reveal]" };
el.handlers.click({ target: btn });
await new Promise((r) => setTimeout(r, 0));
const revealCall = apiCalls.find(([p]) => p === "/api/hosted/workspaces/ws1/api-keys/r1/reveal");
assert.ok(revealCall, "reveal endpoint called");
assert.equal(revealCall[1].method, "POST");
assert.equal(revealCall[1].headers["Content-Type"], "application/json");
assert.equal(btn.textContent, "숨기기");
const box = rowEl.childNodes[0];
assert.ok(box && box.attrs["data-ak-reveal-box"] === "");
assert.equal(box.children[0].textContent, "nxk_fullsecretkey0123456789012345678901234567890");
// 복사 while shown copies the held plaintext without another server call.
const copyBtn = { dataset: { akCopy: "r1" }, matches: (s) => s === "[data-ak-copy]" };
const before = apiCalls.length;
el.handlers.click({ target: copyBtn });
await new Promise((r) => setTimeout(r, 0));
assert.equal(apiCalls.length, before);
assert.equal(clipboardWrites.at(-1), "nxk_fullsecretkey0123456789012345678901234567890");
assert.equal(notices.at(-1)[0], "키를 복사했습니다.");
// 숨기기 clears the plaintext from the row.
el.handlers.click({ target: btn });
assert.equal(btn.textContent, "보기");
assert.equal(rowEl.childNodes.length, 0);
assert.equal(el.querySelector('[data-ak-row="r1"] [data-ak-reveal-box]'), null);

console.log("api keys ui tests passed");
