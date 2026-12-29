/* Run: node tests/test_settings_nav.js */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const src = readFileSync(fileURLToPath(new URL("../frontend/nexus-settings-nav.js", import.meta.url)), "utf8");
const sb = { console, document: { getElementById: () => null, querySelector: () => null } };
sb.window = sb;
vm.createContext(sb);
vm.runInContext(src, sb);
const nav = sb.NexusSettingsNav;

// Seven existing boxes are listed; only the first starts open, the rest are folded.
const sec = Object.fromEntries(nav._sections.map((s) => [s.key, s]));
assert.equal(JSON.stringify(nav._sections.map((s) => s.key)),
  JSON.stringify(["platforms", "accounts", "manual", "keys", "policy", "aistudio", "layout"]));
assert.equal(nav._isOpen(sec.platforms, {}), true);
for (const k of ["accounts", "manual", "keys", "policy", "aistudio", "layout"]) assert.equal(nav._isOpen(sec[k], {}), false, k);
// What the person chose wins over the default, both ways.
assert.equal(nav._isOpen(sec.platforms, { platforms: false }), false);
assert.equal(nav._isOpen(sec.keys, { keys: true }), true);
// The boxes are the existing elements by id (the API key panel and the AI Studio connection among them).
assert.ok(sec.keys.nodes.includes("#watcher-api-keys"));
assert.ok(sec.aistudio.nodes.includes("#ai-studio-settings"));
// the rules panel and the publish-safety box next to it fold together (they are neighbours in the page)
assert.equal(JSON.stringify(sec.policy.nodes), JSON.stringify(["#settings-rules-section", "#settings-rules-section + .settings-grid"]));

// Existing boxes are never moved, rebuilt or re-rendered: only a class is toggled and headers are inserted.
assert.ok(/classList\.toggle\("st-collapsed"/.test(src));
assert.ok(!/removeChild|\.remove\(\)|replaceChild|replaceWith|outerHTML|innerHTML/.test(src), "existing nodes are never removed or replaced");
assert.ok(!/fetch\(|XMLHttpRequest|\/api\//.test(src), "no network access");
assert.ok(/try \{ localStorage\.setItem/.test(src) && /try \{ var v = JSON\.parse\(localStorage\.getItem/.test(src));
// Our own changes must not re-trigger the observer forever.
assert.ok(/closest\("#st-nav, \.st-head"\)/.test(src));
console.log("settings nav tests passed");
