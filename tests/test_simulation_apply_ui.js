/* Run: node tests/test_simulation_apply_ui.js
   2027-01-02: the simulation filter bar keeps picks in a draft; results only change on [조회] (or Enter in the title search).
   Loads frontend/nexus-simulation.js in a vm with a tiny DOM stub and drives the real handlers. */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const src = readFileSync(fileURLToPath(new URL("../frontend/nexus-simulation.js", import.meta.url)), "utf8");

class ClassList {
  constructor() { this.s = new Set(); }
  add(c) { this.s.add(c); }
  remove(c) { this.s.delete(c); }
  contains(c) { return this.s.has(c); }
  toggle(c, on) { const v = on === undefined ? !this.s.has(c) : !!on; if (v) this.s.add(c); else this.s.delete(c); return v; }
}
class Element {}
const byId = new Map();
class Node extends Element {
  constructor(tag = "div") {
    super();
    this.tagName = String(tag).toUpperCase();
    this.attrs = {}; this.children = []; this.classList = new ClassList();
    this.hidden = false; this.style = {}; this.__html = ""; this._html = "";
    this.value = ""; this.checked = false; this.parentNode = null; this.textContent = "";
    this.clientWidth = 0; this.clientHeight = 0; this.open = false;
    this._q = new Map();
  }
  get innerHTML() { return this._html; }
  set innerHTML(v) { this._html = String(v); this.__html = String(v); }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; }
  hasAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k); }
  removeAttribute(k) { delete this.attrs[k]; }
  appendChild(c) { c.parentNode = this; this.children.push(c); if (c.id) byId.set(c.id, c); return c; }
  querySelector(sel) { if (!this._q.has(sel)) { const n = new Node("div"); n.parentNode = this; this._q.set(sel, n); } return this._q.get(sel); }
  querySelectorAll() { return []; }
  addEventListener() {}
  contains() { return false; }
  focus() {}
  matches() { return false; }
  getBoundingClientRect() { return { left: 0, top: 0, width: 100, height: 100 }; }
  closest(sel) { return sel.startsWith("#nexus-simulation") ? this : null; }
}
class Pane extends Node {
  querySelector(sel) { return sel === "#nexus-simulation" ? byId.get("nexus-simulation") || null : super.querySelector(sel); }
}

const listeners = {};
const paneNode = new Pane("div");
const document = {
  documentElement: new Node("html"),
  activeElement: null,
  addEventListener(type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
  dispatchEvent(ev) { (listeners[ev.type] || []).forEach((fn) => fn(ev)); return true; },
  createElement(tag) { return new Node(tag); },
  getElementById(id) { return byId.get(id) || null; },
  querySelector(sel) { return sel === '[data-ngi-pane="sim"]' ? paneNode : null; },
  querySelectorAll() { return []; },
};
const storage = new Map();
const sandbox = {
  console, setTimeout, clearTimeout, document,
  localStorage: { getItem: (k) => (storage.has(k) ? storage.get(k) : null), setItem: (k, v) => storage.set(k, String(v)) },
  requestAnimationFrame: (fn) => { fn(); return 1; },
  matchMedia: () => ({ matches: false, addEventListener() {}, addListener() {} }),
  addEventListener() {},
  devicePixelRatio: 1,
  Element,
  CustomEvent: class { constructor(type, init) { this.type = type; this.detail = init && init.detail; } },
  MutationObserver: class { observe() {} disconnect() {} },
};
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(src, sandbox);

const sim = sandbox.NexusSimulation;
assert.ok(sim && sim._state && sim._apply && sim._edit && sim._dirty && sim._calls, "test hooks are exposed");
const S = sim._state;

/* feed one real simulation answer (same shape the page's api() returns) */
const points = [];
for (let i = 0; i < 90; i += 1) {
  const pub = Date.parse("2027-01-01T00:00:00Z") + i * 600000;
  const at = pub + 3600000;
  const views = 500 + i * 1000;
  const codes = i % 3 === 0 ? ["KR", "US"] : ["US"];
  points.push([
    "v" + String(i).padStart(10, "0"), "고양이 영상 " + i, String(i % 3), false,
    new Date(pub).toISOString(), new Date(at).toISOString(), views, codes,
    Math.round(views * (i % 2 ? 2.5 : 1.2)), 24, 1000 + i, [], i % 2 ? 10 : null, 200, "KR",
  ]);
}
const raw = {
  first_run: "2026-12-30T00:00:00Z", last_run: "2027-01-02T06:00:00Z",
  categories: { 0: "동물", 1: "코미디", 2: "음악" }, points,
};
(listeners["nexus:simulation-result"] || []).forEach((fn) => fn({ detail: { ok: true, source: "wide", data: raw } }));

assert.equal(S.draft.rule.age[0], S.rule.age[0], "draft starts equal to applied");
assert.equal(sim._dirty(), false, "a fresh screen has nothing waiting");
const h = byId.get("nexus-simulation");
assert.ok(h && /data-nsim-apply/.test(h.__html), "the strip renders the [조회] button");
assert.ok(/data-nsim-pending/.test(h.__html) && /적용 대기/.test(h.__html), "the strip renders the pending hint");
assert.ok(/<button[^>]*nsim-apply[^>]*data-nsim-apply[^>]*>.*조회/.test(h.__html), "the [조회] button is labeled 조회");

const applied0 = JSON.stringify(S.rule);
const goal0 = S.goal;
const base = { render: sim._calls.render, score: sim._calls.score };
assert.ok(base.score >= 1, "the first result was computed once");
const tilesEl = h.querySelector("[data-nsim-tiles]");
const tiles0 = tilesEl.__html;
assert.ok(tiles0 && /nsim-kpi/.test(tiles0), "the KPI block is drawn from the applied condition");

/* 1) three filter picks in a row: draft moves, nothing is recomputed or redrawn */
sim._edit({ age: [2, 5] });
sim._edit({ speed: [1, 4] });
const goalInput = new Node("select");
goalInput.setAttribute("data-nsim-goal", "");
goalInput.value = "100000";
(listeners["change"] || []).forEach((fn) => fn({ target: goalInput }));
assert.equal(sim._dirty(), true, "picks wait for [조회]");
assert.equal(JSON.stringify(S.rule), applied0, "applied filters did not move");
assert.equal(S.goal, goal0, "applied goal did not move");
assert.equal(S.draft.rule.age[0], 2, "draft holds the age pick");
assert.equal(S.draft.rule.speed[0], 1, "draft holds the speed pick");
assert.equal(S.draft.goal, "100000", "draft holds the goal pick");
assert.equal(sim._calls.score, base.score, "no recalculation while picking (score calls unchanged)");
assert.equal(sim._calls.render, base.render, "no result redraw while picking (render calls unchanged)");
const applyBtn = h.querySelector("[data-nsim-apply]");
assert.equal(applyBtn.classList.contains("is-dirty"), true, "the [조회] button is highlighted while picks wait");
assert.equal(h.querySelector("[data-nsim-pending]").hidden, false, "the pending hint is shown");
assert.equal(tilesEl.__html, tiles0, "the result table/KPI block is untouched while picks wait");

/* 2) [조회] click applies the draft once and recomputes once */
const click = (btn) => (listeners["click"] || []).forEach((fn) => fn({ target: btn }));
const btn = new Node("button");
btn.setAttribute("data-nsim-apply", "");
click(btn);
assert.equal(JSON.stringify(S.rule) === applied0, false, "applied filters moved on [조회]");
assert.equal(S.rule.age[0], 2); assert.equal(S.rule.age[1], 5);
assert.equal(S.rule.speed[0], 1); assert.equal(S.rule.speed[1], 4);
assert.equal(S.goal, "100000");
assert.equal(sim._dirty(), false, "nothing waits after [조회]");
assert.equal(sim._calls.render, base.render + 1, "[조회] redraws the result once");
assert.ok(sim._calls.score > base.score, "[조회] recalculates the score");
assert.equal(applyBtn.classList.contains("is-dirty"), false, "the highlight clears after [조회]");
assert.equal(h.querySelector("[data-nsim-pending]").hidden, true, "the pending hint hides after [조회]");
assert.notEqual(tilesEl.__html, tiles0, "the result block is redrawn on [조회]");

/* 3) Enter in the title search looks at once, like [조회] */
const search = new Node("input");
search.setAttribute("data-nsim-search", "");
search.value = "  고양이 ";
const beforeEnter = { render: sim._calls.render, score: sim._calls.score };
const composing = { target: search, key: "Enter", keyCode: 229, isComposing: true, preventDefault() { throw new Error("composition Enter must not submit"); } };
(listeners["keydown"] || []).forEach((fn) => fn(composing));
assert.equal(S.rule.q || "", "", "Enter during Korean composition does not query");
let prevented = 0;
(listeners["keydown"] || []).forEach((fn) => fn({ target: search, key: "Enter", keyCode: 13, isComposing: false, preventDefault() { prevented += 1; } }));
assert.equal(prevented, 1, "Enter is handled");
assert.equal(S.rule.q, "고양이", "Enter applies the search word");
assert.equal(S.draft.rule.q, "고양이");
assert.equal(sim._calls.render, beforeEnter.render + 1, "Enter queries once");
assert.ok(sim._calls.score > beforeEnter.score, "Enter recalculates");
assert.equal(sim._dirty(), false);

/* typing alone (change event without Enter) still waits for [조회] */
const stale = new Node("input");
stale.setAttribute("data-nsim-search", "");
stale.value = "체포하겠어";
const beforeType = { render: sim._calls.render, score: sim._calls.score };
(listeners["change"] || []).forEach((fn) => fn({ target: stale }));
assert.equal(sim._dirty(), true, "a typed word waits for [조회]");
assert.equal(S.rule.q, "고양이", "typing did not apply the old word away");
assert.equal(S.draft.rule.q, "체포하겠어");
assert.equal(sim._calls.render, beforeType.render, "typing does not redraw results");
assert.equal(sim._calls.score, beforeType.score, "typing does not recalculate");

/* 4) 조건 지우기 resets draft and applied together and looks once */
const clearBtn = new Node("button");
clearBtn.setAttribute("data-nsim-clear", "");
const beforeClear = { render: sim._calls.render, score: sim._calls.score };
click(clearBtn);
assert.deepEqual(JSON.parse(JSON.stringify(S.rule)), { cat: [], country: [], q: "", age: [0, 7], speed: [0, 7], reach: [0, 7], views: [0, 6], spread: [0, 5], lift: [0, 7] });
assert.deepEqual(JSON.parse(JSON.stringify(S.draft.rule)), JSON.parse(JSON.stringify(S.rule)), "clear resets draft and applied the same way");
assert.equal(S.goal, "100000", "조건 지우기 only clears conditions, not the hit rule");
assert.equal(sim._dirty(), false, "nothing waits after 조건 지우기");
assert.equal(sim._calls.render, beforeClear.render + 1, "조건 지우기 looks once");
assert.ok(sim._calls.score > beforeClear.score);

console.log("ok: simulation filter picks wait in draft; [조회] / Enter / 조건 지우기 apply once");
