/* Run: node tests/test_coupang_links_ui.js */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const sandbox = { console, document: { body: null }, setTimeout, clearTimeout, Event: class { constructor(t) { this.type = t; } } };
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(readFileSync(fileURLToPath(new URL("../frontend/nexus-coupang-links.js", import.meta.url)), "utf8"), sandbox);
const cl = sandbox.NexusCoupangLinks;

assert.equal(cl._baseDraft("b-7:naver_blog"), "b-7");
assert.equal(cl._baseDraft("b-7:tistory"), "b-7");
assert.equal(cl._baseDraft("nexus-abc"), "nexus-abc");

// A finished link fills an empty URL field and fires change; a hand-typed non-Coupang link stays.
function row(variable, value) {
  const events = [];
  const input = { value, dispatchEvent: (e) => events.push(e.type) };
  const badge = { dataset: {}, textContent: "", title: "" };
  return { events, input, badge, dataset: { apAffiliateVar: variable }, querySelector: (sel) => (sel === "[data-ap-var-url]" ? input : sel === "[data-cp-badge]" ? badge : null) };
}
const r1 = row("LINK_1", "");
const r2 = row("LINK_2", "https://my.shop/x");
const r3 = row("LINK_3", "");
const editor = { querySelectorAll: () => [r1, r2, r3], isConnected: false };
cl._paint(editor, [
  { slot_index: 1, status: "done", short_url: "https://link.coupang.com/a/aa1", keyword: "k" },
  { slot_index: 2, status: "done", short_url: "https://link.coupang.com/a/bb2", keyword: "k" },
  { slot_index: 3, status: "done", short_url: "https://evil.example/x", keyword: "k" }
]);
assert.equal(r1.input.value, "https://link.coupang.com/a/aa1");
assert.deepEqual(r1.events, ["input", "change"]);
assert.equal(r1.badge.textContent, "쿠팡 링크 완료");
assert.equal(r2.input.value, "https://my.shop/x");
assert.equal(r3.input.value, "", "only link.coupang.com links are filled");
console.log("coupang links ui tests passed");
