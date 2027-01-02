/* Run: node tests/test_view_cache.js
   Executes the shipped menu re-entry cache (frontend/nexus-view-cache.js) and the
   shipped go(name) / loadReviewBlogQueue code lifted from workspace.html against
   stubs, so the 60-second rule is verified by behaviour, not only by string match. */
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const ROOT = path.resolve(__dirname, "..");
const cacheModule = require(path.join(ROOT, "frontend", "nexus-view-cache.js"));
const html = fs.readFileSync(path.join(ROOT, "workspace.html"), "utf8");

/* ------------------------------------------------------------------ */
/* 1. Pure cache helper: 60s TTL, workspace-scoped key, clear          */
/* ------------------------------------------------------------------ */
{
  let now = 1_000_000;
  const cache = cacheModule.createViewEntryCache({ now: () => now });
  assert.equal(cache.ttlMs, 60000);
  assert.equal(cache.isFresh("ws1|review"), false, "unseen view is never fresh");

  cache.mark("ws1|review");
  assert.equal(cache.isFresh("ws1|review"), true);
  assert.equal(cache.isFresh("ws2|review"), false, "another workspace does not share the entry");
  now += 59_999;
  assert.equal(cache.isFresh("ws1|review"), true, "still fresh inside 60 seconds");
  now += 1;
  assert.equal(cache.isFresh("ws1|review"), false, "expires at 60 seconds");

  cache.mark("ws1|review");
  cache.mark("ws1|settings");
  cache.clear("ws1|review");
  assert.equal(cache.isFresh("ws1|review"), false, "single key clears on invalidate");
  assert.equal(cache.isFresh("ws1|settings"), true, "other keys stay");
  cache.clear();
  assert.equal(cache.isFresh("ws1|settings"), false, "workspace switch clears every entry");
}

/* ------------------------------------------------------------------ */
/* 2. go(name): a re-click inside 60s calls no loader; force / switch   */
/* ------------------------------------------------------------------ */
function buildGoProbe() {
  const start = html.indexOf("const viewEntryCache=window.NexusViewCache.createViewEntryCache();");
  assert.ok(start >= 0, "view-entry cache block is present in workspace.html");
  const goStart = html.indexOf("function go(name){", start);
  const goEnd = html.indexOf("\n", goStart);
  const source = html.slice(start, goEnd);
  assert.ok(source.includes("markViewEntryRead(name)"), "go marks the entry after loading");

  const calls = [];
  const el = () => ({
    classList: { toggle() {}, add() {}, remove() {} },
    dataset: {}, textContent: "", hidden: false, innerHTML: "",
    setAttribute() {}, removeAttribute() {}, scrollTo() {}, addEventListener() {},
  });
  const window = { NexusViewCache: cacheModule, scrollTo() {} };
  const document = {
    querySelectorAll: () => [],
    querySelector: () => null,
    documentElement: { dataset: {}, scrollTo() {} },
    getElementById: () => el(),
  };
  let fakeNow = 2_000_000;
  const realNow = Date.now;
  Date.now = () => fakeNow;

  const active = { workspace_id: "ws1", member_role: "owner" };
  const loadSocialAccounts = (...args) => calls.push(["social", ...args]);
  const loadApprovalGovernance = (...args) => calls.push(["governance", ...args]);
  const loadReviewBlogQueue = (...args) => calls.push(["blog", ...args]);
  const loadTikTokInboxVariants = (...args) => calls.push(["tiktok", ...args]);
  const loadInstagramPublishVariants = (...args) => calls.push(["instagram", ...args]);
  const syncSettings = () => {};
  const renderWorkflowBridge = () => {};
  let currentView = "dashboard";
  const currentViewName = () => currentView;
  const viewGroup = {};

  const factory = new Function(
    "window", "document", "$", "active", "viewGroup", "Date",
    "loadSocialAccounts", "loadApprovalGovernance", "loadReviewBlogQueue",
    "loadTikTokInboxVariants", "loadInstagramPublishVariants",
    "syncSettings", "renderWorkflowBridge", "currentViewName",
    source + "\nreturn { go, isViewEntryFresh, invalidateViewEntryCache, refreshActiveViewData };"
  );
  const $ = () => el();
  const api = factory(
    window, document, $, active, viewGroup, Date,
    loadSocialAccounts, loadApprovalGovernance, loadReviewBlogQueue,
    loadTikTokInboxVariants, loadInstagramPublishVariants,
    syncSettings, renderWorkflowBridge, currentViewName
  );
  return {
    api, calls, active,
    setView: (name) => { currentView = name; },
    advance: (ms) => { fakeNow += ms; },
    restore: () => { Date.now = realNow; },
  };
}

{
  const probe = buildGoProbe();
  const { api, calls, active } = probe;
  try {
    // First visit reads the view data once.
    api.go("review");
    assert.deepEqual(calls.map((c) => c[0]), ["governance", "blog"]);
    assert.equal(calls[0][1], false, "a plain menu visit is not forced");
    assert.equal(calls[1][1], 300000, "blog queue keeps its 5-minute TTL on menu visits");

    // Re-clicking the same menu and bouncing away/back inside 60s sends nothing.
    calls.length = 0;
    api.go("review");
    api.go("dashboard");
    api.go("review");
    assert.equal(calls.length, 0, "60초 안 재클릭·재방문은 중복 호출 0회");

    // A forced go (explicit refresh / after an action) bypasses the entry cache.
    api.go("review", { force: true });
    assert.deepEqual(calls.map((c) => c[0]), ["governance", "blog"]);
    assert.equal(calls[0][1], true, "force:true reaches the loader");
    assert.equal(calls[1][1], 300000, "blog still receives its TTL argument");

    // Settings has its own entry: first visit reads, re-click is silent, force re-reads.
    calls.length = 0;
    api.go("settings");
    assert.deepEqual(calls.map((c) => c[0]), ["social"]);
    assert.equal(calls[0][1], false);
    calls.length = 0;
    api.go("settings");
    assert.equal(calls.length, 0);
    api.go("settings", { force: true });
    assert.deepEqual(calls.map((c) => c[0]), ["social"]);
    assert.equal(calls[0][1], true);

    // Another workspace is a different entry, so it always reads.
    calls.length = 0;
    active.workspace_id = "ws2";
    api.go("review");
    assert.deepEqual(calls.map((c) => c[0]), ["governance", "blog"]);
    calls.length = 0;
    api.go("review");
    assert.equal(calls.length, 0, "ws2 keeps its own 60s entry");

    // Workspace change clears every entry (the workspace-choice handler calls invalidateViewEntryCache()).
    active.workspace_id = "ws1";
    calls.length = 0;
    api.invalidateViewEntryCache();
    api.go("review");
    assert.deepEqual(calls.map((c) => c[0]), ["governance", "blog"], "invalidated entry reads again");

    // 60 seconds later the entry is stale and the next visit reads again.
    calls.length = 0;
    api.go("dashboard");
    probe.advance(60000);
    api.go("review");
    assert.deepEqual(calls.map((c) => c[0]), ["governance", "blog"], "60초가 지나면 다시 읽는다");

    // Explicit refresh helper forces the visible screen's data.
    calls.length = 0;
    probe.setView("review");
    api.declaredRefresh = api.refreshActiveViewData();
    assert.deepEqual(calls.map((c) => c[0]), ["governance", "blog"]);
    assert.equal(calls[0][1], true);
    assert.equal(calls[1][1], 0, "explicit refresh reads the blog queue without TTL");
  } finally {
    probe.restore();
  }
}

/* ------------------------------------------------------------------ */
/* 3. loadReviewBlogQueue: in-flight join, TTL, force, failure, switch */
/* ------------------------------------------------------------------ */
async function runBlogQueueProbe() {
  const start = html.indexOf("let reviewBlogRead={ws:'',at:0},reviewBlogInFlight=null;");
  const end = html.indexOf("function renderReviewBlogQueue(){", start);
  assert.ok(start >= 0 && end > start, "loadReviewBlogQueue block is present");
  const source = html.slice(start, end);

  let fakeNow = 3_000_000;
  const realNow = Date.now;
  Date.now = () => fakeNow;
  let apiCalls = 0;
  let pending = [];
  let failNext = false;
  const active = { workspace_id: "ws1" };
  let reviewBlogItems = [];
  let reviewBlogServerMessage = "";
  const renders = [];
  const window = { NexusConsoleV3: { sync() {} }, NexusProductionBoard: { render() {} } };
  const api = () => {
    apiCalls += 1;
    return new Promise((resolve, reject) => {
      pending.push({ resolve, reject, fail: failNext });
      failNext = false;
    });
  };
  const readLocalBlogQueue = () => [];
  const renderReviewBlogQueue = () => renders.push(reviewBlogItems.length);
  const renderWorkflowBridge = () => {};

  const factory = new Function(
    "active", "window", "api", "readLocalBlogQueue", "renderReviewBlogQueue", "renderWorkflowBridge",
    "let reviewBlogItems=[],reviewBlogServerMessage='';\n" + source +
    "\nreturn { loadReviewBlogQueue, get items(){return reviewBlogItems}, get message(){return reviewBlogServerMessage}, get read(){return reviewBlogRead} };"
  );
  const q = factory(active, window, api, readLocalBlogQueue, renderReviewBlogQueue, renderWorkflowBridge);

  async function flush() {
    for (let i = 0; i < 6; i += 1) await new Promise((r) => setImmediate(r));
  }
  try {
    // Two calls while the first request is on the wire share one network read.
    const p1 = q.loadReviewBlogQueue(300000);
    const p2 = q.loadReviewBlogQueue(300000);
    await flush();
    assert.equal(apiCalls, 1, "in-flight TTL calls join the same request");
    pending.shift().resolve({ items: [{ post_id: "a", status: "pending", updated_at: "2027-01-02T00:00:00Z" }] });
    await Promise.all([p1, p2]);
    assert.equal(q.items.length, 1, "the shared result is rendered");

    // Inside the TTL a menu click sends nothing; an action (no argument) forces a read.
    await q.loadReviewBlogQueue(300000);
    assert.equal(apiCalls, 1, "menu click inside the TTL makes 0 calls");
    const forced = q.loadReviewBlogQueue();
    await flush();
    assert.equal(apiCalls, 2, "an action without TTL always reads again");
    pending.shift().resolve({ items: [] });
    await forced;

    // A forced call while a TTL read is in flight waits, then reads fresh data.
    const slow = q.loadReviewBlogQueue(0);
    await flush();
    const forcedAgain = q.loadReviewBlogQueue(0);
    await flush();
    assert.equal(apiCalls, 3, "second forced call waits for the in-flight one");
    pending.shift().resolve({ items: [] });
    await flush();
    await flush();
    assert.equal(apiCalls, 4, "forced call then re-reads after the in-flight one");
    pending.shift().resolve({ items: [] });
    await Promise.all([slow, forcedAgain]);

    // Failure is not cached: the next visit retries immediately.
    fakeNow += 300001;
    failNext = true;
    const failing = q.loadReviewBlogQueue(300000);
    await flush();
    pending.shift().reject(new Error("boom"));
    await failing;
    assert.ok(q.message.includes("boom"), "failure message is kept");
    const retry = q.loadReviewBlogQueue(300000);
    await flush();
    assert.equal(apiCalls, 6, "a failed read is retried on the next visit");
    pending.shift().resolve({ items: [] });
    await retry;

    // TTL expiry re-reads.
    fakeNow += 300001;
    const later = q.loadReviewBlogQueue(300000);
    await flush();
    assert.equal(apiCalls, 7, "after the TTL the list is read again");
    pending.shift().resolve({ items: [] });
    await later;

    // Another workspace never shares the TTL.
    active.workspace_id = "ws2";
    const other = q.loadReviewBlogQueue(300000);
    await flush();
    assert.equal(apiCalls, 8, "workspace switch reads that workspace's list");
    pending.shift().resolve({ items: [] });
    await other;
  } finally {
    Date.now = realNow;
  }
}

runBlogQueueProbe()
  .then(() => { console.log("OK view cache + menu/go + blog queue probes"); })
  .catch((error) => { console.error(error && error.stack || error); process.exit(1); });
