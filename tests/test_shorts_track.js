/* Run: node tests/test_shorts_track.js */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

const sandbox = { console, document: { addEventListener() {}, querySelector: () => null }, Element: class {}, setTimeout, clearTimeout, Promise };
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(readFileSync(fileURLToPath(new URL("../frontend/nexus-shorts-track.js", import.meta.url)), "utf8"), sandbox);
const track = sandbox.NexusShortsTrack;
const ev = (type, details = {}, at = "2026-12-21T01:00:00Z") => ({ event_type: type, details, created_at: at });
const states = (r) => Array.from(r.steps, (s) => s.state).join(",");

// Events arrive newest first, as the API returns them.
let r = track._renderProgress([]);
assert.equal(r.started, false);
assert.equal(r.progress, null);

r = track._renderProgress([ev("render.phase", { phase: "generating" }), ev("render.started")]);
assert.equal(states(r), "done,now,,,");
assert.equal(r.progress, 40);

r = track._renderProgress([ev("render.progress", { progress: 0.72 }), ev("render.phase", { phase: "generating" }), ev("render.started")]);
assert.equal(r.progress, 72);

r = track._renderProgress([ev("render.failed", { error_type: "render_timeout", attempt: 2 }), ev("render.phase", { phase: "generating" }), ev("render.started")]);
assert.equal(r.failed.error, "render_timeout");
assert.equal(r.attempt, 2);
assert.equal(states(r), "done,fail,,,");

r = track._renderProgress([ev("render.completed"), ev("render.qa_passed", { qa_status: "passed" }), ev("render.started")]);
assert.equal(r.completed, true);
assert.equal(r.progress, 100);
assert.equal(states(r), "done,done,done,done,done");

// A new attempt after a failure clears the failure.
r = track._renderProgress([ev("render.started"), ev("render.failed", { error_type: "x" })]);
assert.equal(r.failed, null);

let qa = track._qaChecks([]);
assert.equal(qa.known, false);
qa = track._qaChecks([ev("render.qa_failed", { qa_status: "failed", qa_passed_count: 8, qa_failed_count: 1, qa_error_codes: ["vertical_1080x1920"] })]);
assert.equal(qa.known, true);
assert.equal(qa.passed, false);
assert.equal(qa.items.find((i) => i.key === "vertical_1080x1920").state, "fail");
assert.equal(qa.items.find((i) => i.key === "aac_audio").state, "ok");
qa = track._qaChecks([ev("render.qa_failed", { qa_status: "failed", qa_error_codes: ["ffprobe_timeout"] })]);
assert.equal(qa.items[qa.items.length - 1].key, "ffprobe_timeout");

// Publish tab: failed variant gets a retry only for editors and above; text is escaped.
const item = { jobId: "j1", no: 3, step: 5, jobStage: "review_pending" };
track._cache.j1 = { events: [], variants: [
  { variant_id: "v1", platform_id: "youtube", status: "review_pending", metadata: { width: 1080, height: 1920, output_role: "original" } },
  { variant_id: "v2", platform_id: "tiktok", status: "failed", failure_code: "<x>", metadata: {} }
] };
let html = track._view(item, { role: "editor" });
assert.match(html, /YouTube Shorts/);
assert.match(html, /data-st-retry="v2"/);
assert.match(html, /&lt;x&gt;/);
assert.match(html, /data-st-go="review"/);
html = track._view(item, { role: "viewer" });
assert.doesNotMatch(html, /data-st-retry/);
html = track._view({ ...item, step: 3, jobStage: "queued" }, { role: "editor" });
assert.match(html, /렌더 워커가 켜져 있어야/);
console.log("shorts track tests passed");
