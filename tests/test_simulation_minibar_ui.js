/* Run: node tests/test_simulation_minibar_ui.js
   2027-01-02: every range chip (올린 지·시간당 조회수·구독자 대비 조회수·조회수·뜬 나라 수·채널 평소 대비) carries a mini
   distribution bar inside the chip: whole distribution (light) vs chosen range (purple), a thin rail with both ends and
   short end ticks. The bar heights come from the same barData() the big popover bars use (the current data, not fixed
   numbers); the chosen range follows S.draft at once while results still wait for [조회] / Enter / scatter pointerup.
   Non-range chips (분야·나라·제작 시간·하루 개수) get no mini bar. Loads frontend/nexus-simulation.js in a vm. */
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
const S = sim._state;
const h = byId.get("nexus-simulation");

/* fixture: 180 videos found 1..24 hours after upload, speeds spread over the bins, half of them hits */
const points = [];
for (let i = 0; i < 180; i += 1) {
  const pub = Date.parse("2026-12-29T00:00:00Z") + i * 300000;
  const ageH = 1 + (i % 24);
  const at = pub + ageH * 3600000;
  const views = 400 + (i % 30) * 900 + (i % 7) * 6000;
  const codes = i % 4 === 0 ? ["KR", "US"] : i % 3 === 0 ? ["US", "GB", "JP"] : ["US"];
  points.push(["v" + String(i).padStart(10, "0"), "고양이 영상 " + i, String(i % 3), false,
    new Date(pub).toISOString(), new Date(at).toISOString(), views, codes,
    Math.round(views * (i % 2 ? 2.6 : 1.1)), 24, Math.round(views / (0.2 + (i % 9) * 0.6)), [], i % 4 === 0 ? 20 : null,
    Math.round(views / (0.5 + (i % 6) * 0.5)), "KR"]);
}
const raw = { first_run: "2026-12-28T00:00:00Z", last_run: "2027-01-02T06:00:00Z", categories: { 0: "동물", 1: "코미디", 2: "음악" }, points };
(listeners["nexus:simulation-result"] || []).forEach((fn) => fn({ detail: { ok: true, source: "wide", data: raw } }));
assert.ok(S.data.wide && S.base, "the result and the all-videos base rate are ready");

/* ---- 1) markup: every range chip carries the mini bar; non-range chips do not ---- */
const chipsHtml = {};
for (const m of h.__html.matchAll(/<button[^>]*data-nsim-chip="([a-z]+)"[^>]*>([\s\S]*?)<\/button>/g)) chipsHtml[m[1]] = m[0];
for (const key of ["age", "speed", "reach", "views", "spread"]) {
  const html = chipsHtml[key];
  assert.ok(html, key + " chip is rendered");
  assert.ok(/class="nsim-chip is-range"/.test(html), key + " is marked as a range chip");
  assert.ok(html.includes('data-nsim-mini="' + key + '"'), key + " chip holds its mini bar");
  assert.ok(/class="nsim-mini-bars" style="--n:\d+"/.test(html), key + " has the distribution bars");
  assert.ok(/class="nsim-mini-rail"><u><\/u><s><\/s><s><\/s><\/i>/.test(html), key + " has the chosen-range rail with both end dots");
  assert.ok(/class="nsim-mini-ends"/.test(html), key + " has the end ticks");
  assert.ok(/aria-hidden="true"/.test(html), key + " mini bar stays out of the accessible name");
}
for (const key of ["cat", "country", "lead", "daily"]) {
  assert.ok(chipsHtml[key], key + " chip is rendered");
  assert.ok(!/is-range/.test(chipsHtml[key]) && !/nsim-mini/.test(chipsHtml[key]), key + " keeps its plain one-line chip");
}
/* the short end ticks are the real range ends, with the open end written as a plus */
assert.ok(/<u>방금<\/u><u>7일<\/u>/.test(chipsHtml.age), "age ends 방금 ~ 7일");
assert.ok(/<u>0<\/u><u>20만\+<\/u>/.test(chipsHtml.speed), "speed ends 0 ~ 20만+");
assert.ok(/<u>0배<\/u><u>100배\+<\/u>/.test(chipsHtml.reach), "reach ends 0배 ~ 100배+");
assert.ok(/<u>0<\/u><u>500만\+<\/u>/.test(chipsHtml.views), "views ends 0 ~ 500만+");
assert.ok(/<u>1<\/u><u>10\+<\/u>/.test(chipsHtml.spread), "spread ends 1 ~ 10+");
assert.equal((chipsHtml.age.match(/class="nsim-mini-bars"[^>]*>(.*?)<\/i>/)[1].match(/<u><\/u>/g) || []).length, 7, "age draws one bar per bin (7)");
assert.equal((chipsHtml.spread.match(/class="nsim-mini-bars"[^>]*>(.*?)<\/i>/)[1].match(/<u><\/u>/g) || []).length, 5, "spread draws one bar per bin (5)");

/* ---- 2) heights are the same current-data distribution as the big popover bars, not fixed numbers ---- */
for (const key of ["age", "speed", "reach", "views", "spread"]) {
  const hs = sim._minibar(key), rows = sim._barData(key, S.base).rows;
  assert.equal(hs.length, rows.length, key + " mini bars match the bin count");
  hs.forEach((v, i) => {
    assert.ok(v >= 2 && v <= 10, key + " bar height stays inside the mini track");
    assert.equal(v, Math.max(2, Math.min(10, Math.round(rows[i].high / 44 * 10))), key + " bar " + i + " comes from barData()");
  });
}
const age0 = sim._minibar("age").join(",");
assert.ok(new Set(sim._minibar("age")).size > 1, "age mini bars differ by bin (a real distribution)");
const beforeHeights = {};
for (const key of ["age", "speed", "reach", "views", "spread"]) beforeHeights[key] = sim._minibar(key).join(",");

/* ---- 3) typing a draft pick does not touch results: the applied rule and heights stay until [조회] ---- */
const before = { render: sim._calls.render, score: sim._calls.score };
sim._edit({ age: [2, 4], speed: [1, 5] });
assert.equal(sim._dirty(), true, "the picks wait for [조회]");
assert.equal(S.rule.age[0], 0, "applied age did not move yet");
assert.equal(sim._minibar("age").join(","), age0, "mini bar heights follow the applied data until [조회]");
assert.equal(sim._calls.score, before.score, "no recalculation while picking");
assert.equal(sim._calls.render, before.render, "no result redraw while picking");

/* ---- 4) [조회] applies the picks; the distribution (bins of the other filters) is recomputed from the new rule ---- */
sim._apply();
assert.equal(S.rule.age[0], 2);
assert.ok(sim._calls.score > before.score, "[조회] recalculates");
const afterHeights = {};
for (const key of ["age", "speed", "reach", "views", "spread"]) afterHeights[key] = sim._minibar(key).join(",");
assert.ok(Object.keys(beforeHeights).some((k) => beforeHeights[k] !== afterHeights[k]), "at least one mini distribution moved with the applied condition (data-linked, not fixed)");
assert.ok(Object.keys(afterHeights).every((k) => /^\d+(,\d+)+$/.test(afterHeights[k])), "mini bar heights stay concrete after applying a range");

/* ---- 5) the rising source adds 채널 평소 대비 (lift), which also carries its mini bar and end ticks ---- */
const srcBtn = new Node("button"); srcBtn.setAttribute("data-nsim-src", "rising");
(listeners["click"] || []).forEach((fn) => fn({ target: srcBtn }));
(listeners["nexus:simulation-result"] || []).forEach((fn) => fn({ detail: { ok: true, source: "rising", data: raw } }));
const liftMatch = h.__html.match(/<button[^>]*data-nsim-chip="lift"[^>]*>[\s\S]*?<\/button>/);
assert.ok(liftMatch, "lift chip is rendered on the rising source");
assert.ok(liftMatch[0].includes('data-nsim-mini="lift"'), "lift chip holds its mini bar");
assert.ok(/<u>0배<\/u><u>20배\+<\/u>/.test(liftMatch[0]), "lift ends 0배 ~ 20배+");

console.log("ok: range chips carry a data-linked mini distribution bar whose range follows the draft");
