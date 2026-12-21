/* Run: node tests/test_production_board.js */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const store = new Map();
const sandbox = {
  console,
  localStorage: {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v))
  },
  document: { getElementById: (id) => (id === "topic" ? { value: "겨울 패딩", addEventListener() {} } : null), addEventListener() {}, querySelector: () => null },
  CustomEvent: class {},
  Element: class {},
  setTimeout
};
sandbox.window = sandbox;
vm.createContext(sandbox);
const src = readFileSync(fileURLToPath(new URL("../frontend/nexus-production-board.js", import.meta.url)), "utf8");
vm.runInContext(src, sandbox);
const board = sandbox.NexusProductionBoard;
assert.equal(typeof board.init, "function");

assert.equal(board._jobStage({ stage: "published" }).step, 6);
assert.equal(board._jobStage({ stage: "review_pending" }).step, 5);
assert.equal(board._jobStage({ stage: "rendered" }).step, 4);
assert.equal(board._jobStage({ stage: "failed" }).alert, true);
assert.equal(board._jobStage({ stage: "queued" }).step, 3);
assert.equal(board._jobStage({ stage: "rendered", approval_status: "approved" }).step, 6);
assert.equal(board._blogStage({ status: "draft" }).label, "글 편집");
assert.equal(board._blogStage({ status: "pending" }).step, 5);
assert.equal(board._blogStage({ status: "published" }).label, "발행됨");

const state = {
  active: { workspace_id: "ws1" },
  data: {
    topics: [
      { topic_id: "a", topic: "가습기 비교", region: "KR", category: "blog", created_at: "2026-12-20T01:00:00Z" },
      { topic_id: "b", topic: "겨울 패딩", region: "KR", created_at: "2026-12-20T02:00:00Z" },
      { topic_id: "c", topic: "AI 스피커", region: "US", created_at: "2026-12-20T03:00:00Z" }
    ],
    jobs: [{ job_id: "j1", topic: "AI 스피커", stage: "review_pending", created_at: "2026-12-20T04:00:00Z" }]
  },
  reviewBlogItems: [{ draft_id: "d1", title: "가습기 비교", status: "draft", created_at: "2026-12-20T05:00:00Z" }]
};
board.init({ state: () => state });
const items = board._collect();
assert.deepEqual(Array.from(items, (it) => it.no), [1, 2, 3], "numbers follow arrival order");
assert.deepEqual(Array.from(items, (it) => it.title), ["가습기 비교", "겨울 패딩", "AI 스피커"]);
assert.equal(items[0].kind, "blog");
assert.equal(items[0].step, 4, "blog draft moves the topic to the text-edit stage");
assert.equal(items[1].step, 2, "topic open in studio is at the script stage");
assert.equal(items[2].kind, "shorts");
assert.equal(items[2].step, 5, "video job waiting approval");
assert.equal(items[2].jobId, "j1");

const marks = JSON.parse(store.get("nexus-production-board:ws1"));
marks.excluded[items[1].id] = true;
store.set("nexus-production-board:ws1", JSON.stringify(marks));
state.data.topics.push({ topic_id: "z", topic: "새 트렌드", created_at: "2026-12-19T00:00:00Z" });
const again = board._collect();
assert.equal(again.find((it) => it.title === "겨울 패딩").excluded, true);
assert.equal(again[again.length - 1].title, "새 트렌드", "a later arrival never renumbers earlier requests");
assert.equal(again[0].no, 1);
console.log("production board tests passed");
