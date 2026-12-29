/* Run: node tests/test_review_nav.js */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const src = readFileSync(fileURLToPath(new URL("../frontend/nexus-review-nav.js", import.meta.url)), "utf8");
const sb = { console, document: { getElementById: () => null, querySelector: () => null } };
sb.window = sb;
vm.createContext(sb);
vm.runInContext(src, sb);
const nav = sb.NexusReviewNav;

// Counts are read from numbers shown on the screen.
assert.equal(nav._num("12건"), 12);
assert.equal(nav._num("0건"), 0);
assert.equal(nav._num("건수 없음"), null);
assert.equal(nav._num(null), null);

// Default fold state: boxes with work are open, empty ones and settings are folded, the order form stays open.
const sec = Object.fromEntries(nav._sections.map((s) => [s.key, s]));
assert.equal(nav._isOpen(sec.final, { n: 13 }, {}), true);
assert.equal(nav._isOpen(sec.final, { n: 0 }, {}), false);
assert.equal(nav._isOpen(sec.blog, { n: 0 }, {}), false);
assert.equal(nav._isOpen(sec.auto, { n: null }, {}), false);
assert.equal(nav._isOpen(sec.policy, { n: null }, {}), false);
assert.equal(nav._isOpen(sec.lipsync, { n: 0 }, {}), true);
// What the person chose wins over the default, both ways.
assert.equal(nav._isOpen(sec.final, { n: 13 }, { final: false }), false);
assert.equal(nav._isOpen(sec.auto, { n: null }, { auto: true }), true);

// The existing boxes are never moved, rebuilt or re-rendered: only a class is toggled and headers are inserted.
assert.ok(/classList\.toggle\("rv-collapsed"/.test(src));
assert.ok(!/removeChild|\.remove\(\)|replaceChild|replaceWith|outerHTML/.test(src), "existing nodes are never removed or replaced");
assert.ok(!/innerHTML/.test(src), "built with textContent only");
// Storage is optional and only holds the fold choices.
assert.ok(/try \{ localStorage\.setItem/.test(src) && /try \{ var v = JSON\.parse\(localStorage\.getItem/.test(src));
assert.ok(!/fetch\(|XMLHttpRequest|\/api\//.test(src), "no network access");
// Our own changes must not re-trigger the observer forever.
assert.ok(/closest\("#rv-nav, \.rv-head"\)/.test(src));
console.log("review nav tests passed");
