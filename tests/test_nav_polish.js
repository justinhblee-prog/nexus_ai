/* Run: node tests/test_nav_polish.js */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const read = (p) => readFileSync(fileURLToPath(new URL(p, import.meta.url)), "utf8");
const src = read("../frontend/nexus-nav-polish.js");
const sb = { console, document: { getElementById: () => null, querySelector: () => null } };
sb.window = sb;
vm.createContext(sb);
vm.runInContext(src, sb);
assert.equal(sb.NexusNavPolish._total([{ count: 38 }, { count: 0 }, { count: 12 }]), 50);

// The counts come from the screen (source chips); nothing is fetched and no existing node is removed.
assert.ok(/data-source-count/.test(src));
assert.ok(!/fetch\(|XMLHttpRequest|\/api\//.test(src), "no network access");
assert.ok(!/innerHTML|outerHTML|\.remove\(\)|replaceChild|replaceWith/.test(src), "no markup is parsed and no node is replaced");
assert.ok(/closest\("\.nxn-count"\)/.test(src), "our own badge must not re-trigger the observer");

// The studio button of the discovery list no longer falls into the first grid column (it was pushed outside the list).
const css = read("../frontend/global-intelligence.css");
assert.ok(/\.ngi-collected-studio\{width:auto!important;grid-column:3 \/ -1;justify-self:start\}/.test(css));
assert.ok(!/\.ngi-collected-studio\{width:auto!important;justify-self:end\}/.test(css));
// The 화제 tab explains itself.
assert.ok(/ngi-hot-help/.test(read("../frontend/global-intelligence.js")));
console.log("nav polish tests passed");
