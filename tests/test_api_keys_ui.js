/* Run: node tests/test_api_keys_ui.js */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const src = readFileSync(fileURLToPath(new URL("../frontend/nexus-api-keys.js", import.meta.url)), "utf8");
const created = [];
const sandbox = {
  console,
  document: {
    getElementById: (id) => (id === "manual-channel-panel" ? { parentNode: { insertBefore: (el) => created.push(el) }, nextSibling: null } : null),
    createElement: () => ({ dataset: {}, set innerHTML(v) { this._html = v; }, get innerHTML() { return this._html; } })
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
assert.equal(posts.length, 2);
for (const call of posts) assert.ok(/headers: \{ "Content-Type": "application\/json" \}/.test(call), call);
console.log("api keys ui tests passed");
