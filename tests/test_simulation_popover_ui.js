/* Run: node tests/test_simulation_popover_ui.js
   2027-01-02: the simulation filter chips open a floating card right under the clicked chip (not a fixed panel under the bar),
   with aria-expanded/.is-open, closing on the same chip / outside click / Esc / [조회].
   Also: a title search finds music videos (p.music is kept in the data, shown with a 음악 badge) and a 0-result condition
   empties the charts below instead of drawing the whole dataset.
   Loads frontend/nexus-simulation.js in a vm with a tiny DOM stub and drives the real handlers. */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const src = readFileSync(fileURLToPath(new URL("../frontend/nexus-simulation.js", import.meta.url)), "utf8");

class ClassList {
  constructor() { this.s = new Set(); }
  add(...c) { c.forEach((x) => this.s.add(x)); }
  remove(...c) { c.forEach((x) => this.s.delete(x)); }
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
  /* enough of closest() for the popover outside-click check */
  closest(sel) {
    if (sel === "[data-nsim-pop]") return this.hasAttribute("data-nsim-pop") ? this : null;
    if (sel === "#nexus-simulation [data-nsim-chip]") return this.hasAttribute("data-nsim-chip") ? this : null;
    if (sel.indexOf("#nexus-simulation") === 0) return this;
    return null;
  }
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
const S = sim._state;
const h = byId.get("nexus-simulation");
const click = (n) => (listeners.click || []).forEach((fn) => fn({ target: n }));
const key = (n, k) => (listeners.keydown || []).forEach((fn) => fn({ target: n, key: k, keyCode: 0, isComposing: false, preventDefault() {} }));
const button = (attr, val) => { const b = new Node("button"); b.setAttribute(attr, val); return b; };

/* fixture: 90 ordinary videos + one music video (p[3]=true) whose title holds 체포하겠어 */
const points = [];
for (let i = 0; i < 90; i += 1) {
  const pub = Date.parse("2027-01-01T00:00:00Z") + i * 600000, at = pub + 3600000, views = 500 + i * 1000;
  points.push(["v" + String(i).padStart(10, "0"), "고양이 영상 " + i, String(i % 3), false, new Date(pub).toISOString(), new Date(at).toISOString(), views,
    i % 3 === 0 ? ["KR", "US"] : ["US"], Math.round(views * (i % 2 ? 2.5 : 1.2)), 24, 1000 + i, [], i % 2 ? 10 : null, 200, "KR"]);
}
const mPub = Date.parse("2027-01-01T05:00:00Z");
points.push(["BACYGuQjvNQ", "ILLIT (아일릿) '체포하겠어 (You’re Under Arrest)' | PRESS START ENCORE in JAPAN", null, true,
  new Date(mPub).toISOString(), new Date(mPub + 3600000).toISOString(), 3560000, ["BR", "DE", "ID"], 7200000, 24, 200000, [], 20, 100000, "JP"]);
const raw = { first_run: "2026-12-30T00:00:00Z", last_run: "2027-01-02T06:00:00Z", categories: { 0: "동물", 1: "코미디", 2: "음악" }, points };
(listeners["nexus:simulation-result"] || []).forEach((fn) => fn({ detail: { ok: true, source: "wide", data: raw } }));
const data = S.data.wide;
const pop = h.querySelector("[data-nsim-pop]");

/* ---- 1) nothing is open at first; the card is hidden and the chips carry aria-expanded=false ---- */
assert.equal(S.chip, "", "no chip is open on load");
assert.equal(pop.hidden, true, "popover starts hidden");
assert.ok(/class="nsim-pop"[^>]*data-nsim-pop hidden/.test(h.__html), "frame markup renders the card hidden");
assert.equal((h.__html.match(/<details class="nsim-multi"/g) || []).length, 0, "분야/나라 are chips now, not a separate details panel");
assert.ok(/data-nsim-chip="cat"/.test(h.__html) && /data-nsim-chip="country"/.test(h.__html), "분야 and 나라 are filter chips");
assert.ok(/data-nsim-chip="age"[^>]*aria-expanded="false"/.test(h.__html), "chips start with aria-expanded=false");
assert.ok(/class="nsim-chart-empty" data-nsim-nochart hidden/.test(h.__html), "empty-chart note exists in the frame, hidden");

/* ---- 2) clicking a chip opens its card right there (no result recompute), same chip closes it ---- */
let base = { render: sim._calls.render, score: sim._calls.score };
click(button("data-nsim-chip", "age"));
assert.equal(S.chip, "age", "clicking 올린 지 opens its card");
assert.equal(pop.hidden, false, "card visible");
assert.equal(pop.__chip, "age");
assert.ok(/data-nsim-box="age"/.test(pop.innerHTML) && /nsim-bars/.test(pop.innerHTML), "card holds the range bars for 올린 지");
assert.equal(sim._calls.render, base.render, "opening the card does not redraw results");
assert.equal(sim._calls.score, base.score, "opening the card does not recompute");
click(button("data-nsim-chip", "age"));
assert.equal(S.chip, "", "clicking the same chip again closes it");
assert.equal(pop.hidden, true, "card hidden again");
assert.equal(pop.innerHTML, "", "card content cleared on close");
assert.equal(sim._calls.render, base.render, "closing does not redraw results");

/* ---- 3) outside click, Esc, and [조회] all close it ---- */
click(button("data-nsim-chip", "speed"));
assert.equal(S.chip, "speed");
const outside = new Node("h2");
click(outside);
assert.equal(S.chip, "", "a click outside the card closes it");
assert.equal(pop.hidden, true);

click(button("data-nsim-chip", "views"));
assert.equal(S.chip, "views");
key(new Node("div"), "Escape");
assert.equal(S.chip, "", "Esc closes the card");
assert.equal(pop.hidden, true);

click(button("data-nsim-chip", "daily"));
assert.equal(S.chip, "daily");
assert.ok(/data-nsim-one="daily"/.test(pop.innerHTML), "하루 개수 chip opens its own card");
const apply = button("data-nsim-apply", "");
click(apply);
assert.equal(S.chip, "", "[조회] closes the card");
assert.equal(pop.hidden, true, "[조회] hides it");

/* ---- 4) 분야/나라 chips open the multi checklist in the same card; picks stay in draft ---- */
base = { render: sim._calls.render, score: sim._calls.score };
click(button("data-nsim-chip", "cat"));
assert.equal(S.chip, "cat");
assert.equal(pop.hidden, false);
assert.ok(/data-nsim-multi="cat"/.test(pop.innerHTML) && /data-nsim-multi-opt="cat"/.test(pop.innerHTML), "분야 card has the checklist");
assert.ok(/data-nsim-multi-all="cat"/.test(pop.innerHTML) && /data-nsim-multi-none="cat"/.test(pop.innerHTML), "card has 전체 선택 / 전체 해제");
click(button("data-nsim-chip", "country"));
assert.equal(S.chip, "country", "clicking 나라 switches the card to that chip");
assert.ok(/data-nsim-multi="country"/.test(pop.innerHTML), "나라 checklist shown");
click(button("data-nsim-chip", "country"));
assert.equal(S.chip, "", "same 나라 chip closes it");

/* ---- 5) music videos: out of the default counts, found by a title search and badged ---- */
assert.equal(data.all.length, 91, "music video is kept in the loaded data");
assert.equal(data.every.length, 90, "without a search word the default counts stay on the 90 non-music videos");
sim._edit({ q: "체포하겠어" });
assert.equal(data.every.length, 90, "typing alone (draft) does not pull music into the results yet");
sim._apply();
assert.equal(S.rule.q, "체포하겠어");
assert.equal(data.every.length, 91, "with an applied search word music is part of the counts");
const found = sim._score(S.rule);
assert.ok(found.list.some((p) => p.id === "BACYGuQjvNQ" && p.music === true), "체포하겠어 finds the music video BACYGuQjvNQ");
assert.equal(found.mine.all, 1, "exactly the one matching video");
const moreEl = h.querySelector("[data-nsim-more]");
assert.ok(/nsim-badge">음악/.test(moreEl.innerHTML) && /BACYGuQjvNQ/.test(moreEl.innerHTML), "the matched past list shows a 음악 badge");

/* ---- 6) a condition with 0 matches empties the charts below and shows the empty note ---- */
sim._edit({ q: "없는제목xyz" });
sim._apply();
const none = sim._score(S.rule);
assert.equal(none.list.length, 0, "no video matches");
assert.equal(h.classList.contains("is-nomatch"), true, "root is marked is-nomatch");
assert.equal(h.querySelector("[data-nsim-nochart]").hidden, false, "empty-chart note is shown");
assert.ok(/현재 조건에 맞는 영상이 없습니다/.test(h.__html) && /조건을 완화하거나 지워 주세요/.test(h.__html), "empty note wording");
assert.ok(/>0개</.test(h.querySelector("[data-nsim-tiles]").innerHTML), "KPI shows 0개");
assert.equal(h.querySelector(".is-experts").hidden, true, "expert panel hidden when there is nothing to judge");

/* clearing the condition brings every chart back */
click(button("data-nsim-clear", ""));
assert.equal(S.rule.q || "", "", "조건 지우기 clears the search word");
assert.equal(data.every.length, 90, "back to the 90 default videos");
assert.equal(h.classList.contains("is-nomatch"), false, "is-nomatch removed");
assert.equal(h.querySelector("[data-nsim-nochart]").hidden, true, "empty note hidden again");

console.log("ok: simulation chips open a popover under the chip; music search and zero-result empty charts work");
