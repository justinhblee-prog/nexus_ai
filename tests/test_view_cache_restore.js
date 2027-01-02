/* Run: node tests/test_view_cache_restore.js
   Executes the shipped code lifted from workspace.html against stubs:
     - the persistent snapshot helpers + hydrateWorkspaceCache()
     - the boot block (hydrate -> fresh reuse / stale-while-revalidate / no cache)
   so the first-paint / TTL / background refresh rules are verified by behaviour,
   not only by string match. */
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const ROOT = path.resolve(__dirname, "..");
const cacheModule = require(path.join(ROOT, "frontend", "nexus-view-cache.js"));
const html = fs.readFileSync(path.join(ROOT, "workspace.html"), "utf8");
const MIN = 60 * 1000;

const SLICES = ["overview", "jobs", "channels", "analytics", "schedules", "trendApprovals", "topics", "trends", "publishReports", "publishTotals", "renderQueue"];

function sliceBlock(startMarker, endMarker) {
  const start = html.indexOf(startMarker);
  assert.ok(start >= 0, "missing start marker: " + startMarker);
  const end = html.indexOf(endMarker, start);
  assert.ok(end > start, "missing end marker: " + endMarker);
  return html.slice(start, end);
}

const helperSource = sliceBlock("const PERSISTED_WORKSPACE_SLICES=", "const snapshotTimeLabel=") +
  sliceBlock("const snapshotTimeLabel=", "\n");
const hydrateSource = sliceBlock("async function hydrateWorkspaceCache(){", "\nasync function refreshWorkspaceDataInBackground(){");
const bootSource = sliceBlock("prunePersistedSnapshotsForUser();\nconst bootPaint=", "\n const returnParams=new URLSearchParams(window.location.search);");

function createMemoryStorage() {
  const map = new Map();
  return {
    get length() { return map.size; },
    key(i) { return Array.from(map.keys())[i] ?? null; },
    getItem(k) { return map.has(k) ? map.get(k) : null; },
    setItem(k, v) { map.set(String(k), String(v)); },
    removeItem(k) { map.delete(k); },
    clear() { map.clear(); },
    keys() { return Array.from(map.keys()); }
  };
}

function sampleData(tag) {
  return {
    overview: { workspace: tag, pending: 2 },
    jobs: [{ job_id: "j1", topic: "job " + tag }],
    channels: [{ platform: "youtube", display_name: "ch " + tag }],
    analytics: { views: 100 },
    schedules: [],
    trendApprovals: [{ approval_id: "a1", topic: "trend " + tag }],
    topics: [{ id: "q1" }],
    trends: { items: [{ keyword: "k" }] },
    publishReports: [],
    publishTotals: null,
    renderQueue: null
  };
}

function buildWorkspaceProbe(storage, state) {
  const calls = { render: 0, topics: 0, trends: 0, intelligence: [], badge: [], say: [] };
  const window = { NexusViewCache: cacheModule, localStorage: storage };
  const render = () => { calls.render += 1; };
  const renderTopics = () => { calls.topics += 1; };
  const renderTrends = () => { calls.trends += 1; };
  const loadGlobalIntelligence = (flag) => { calls.intelligence.push(flag); return Promise.resolve(); };
  const say = (msg, isErr) => { calls.say.push([msg, Boolean(isErr)]); };
  const setSyncBadge = (text, badgeState) => { calls.badge.push([text, badgeState]); };
  const readWorkspaceDataCache = () => state.sessionCache || null;
  const factory = new Function(
    "window", "state", "render", "renderTopics", "renderTrends", "loadGlobalIntelligence", "say", "setSyncBadge", "readWorkspaceDataCache",
    `
    let data=state.data, lastSuccessfulLoadAt=state.lastSuccessfulLoadAt;
    const verify=state.verify, active=state.active, samplePreview=state.samplePreview;
    ${helperSource}
    ${hydrateSource}
    return {
      hydrateWorkspaceCache, persistWorkspaceSnapshot, readPersistedWorkspaceSnapshot,
      prunePersistedSnapshotsForUser, snapshotTimeLabel,
      setData: (next) => { data = next; },
      getData: () => data,
      getLastSuccess: () => lastSuccessfulLoadAt
    };
    `
  );
  const api = factory(window, state, render, renderTopics, renderTrends, loadGlobalIntelligence, say, setSyncBadge, readWorkspaceDataCache);
  return { api, calls };
}

function buildBootProbe() {
  return function runBoot(options) {
    const opts = options || {};
    const calls = { badge: [], loads: [], overlay: [], settings: 0, governance: 0, render: 0, intelligence: 0 };
    const state = {
      lastSuccessfulLoadAt: opts.lastSuccessfulLoadAt ?? null,
      loadSucceeds: opts.loadSucceeds === true,
      nowAfterLoad: opts.nowAfterLoad ?? null,
      calls
    };
    const setSyncBadge = (text, badgeState) => { calls.badge.push([text, badgeState]); };
    const snapshotTimeLabel = (savedAt) => "이전 자료 · " + new Date(Number(savedAt)).toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit", hour12: false }) + " 기준";
    const hydrateWorkspaceCache = async () => opts.paint || false;
    const loadWorkspaceSettings = () => { calls.settings += 1; return Promise.resolve(); };
    const loadApprovalGovernance = () => { calls.governance += 1; return Promise.resolve(); };
    const allowNetworkOverlay = (value) => { calls.overlay.push(value); };
    const render = () => { calls.render += 1; };
    const renderTopics = () => {};
    const renderTrends = () => {};
    const loadGlobalIntelligence = () => { calls.intelligence += 1; return Promise.resolve(); };
    const factory = new Function(
      "state", "hydrateWorkspaceCache", "snapshotTimeLabel", "setSyncBadge", "loadWorkspaceSettings",
      "loadApprovalGovernance", "allowNetworkOverlay", "render", "renderTopics", "renderTrends", "loadGlobalIntelligence", "prunePersistedSnapshotsForUser",
      `
      return (async()=>{
        let lastSuccessfulLoadAt=state.lastSuccessfulLoadAt;
        const load=(loadOptions)=>{
          state.calls.loads.push(loadOptions);
          return Promise.resolve().then(()=>{ if(state.loadSucceeds) lastSuccessfulLoadAt=new Date(state.nowAfterLoad ?? Date.now()); });
        };
        ${bootSource}
        await backgroundSync;
        return { lastSuccessfulLoadAt };
      })();
      `
    );
    const prunePersistedSnapshotsForUser = () => { calls.pruned = (calls.pruned || 0) + 1; return 0; };
    return factory(
      state, hydrateWorkspaceCache, snapshotTimeLabel, setSyncBadge, loadWorkspaceSettings,
      loadApprovalGovernance, allowNetworkOverlay, render, renderTopics, renderTrends, loadGlobalIntelligence, prunePersistedSnapshotsForUser
    ).then((result) => ({ calls, result }));
  };
}

(async () => {
  const realNow = Date.now;
  let fakeNow = 1_800_000_000_000;
  Date.now = () => fakeNow;
  try {
    /* ---------------- hydrateWorkspaceCache probe ---------------- */
    const storage = createMemoryStorage();
    const state = {
      data: {},
      lastSuccessfulLoadAt: null,
      verify: { user: { user_id: "u1" } },
      active: { workspace_id: "ws1" },
      samplePreview: false,
      sessionCache: null
    };
    const { api, calls } = buildWorkspaceProbe(storage, state);

    // First visit: no snapshot -> false so the boot fetches from the server.
    assert.equal(await api.hydrateWorkspaceCache(), false, "저장된 스냅샷이 없으면 서버 로드로 간다");
    assert.equal(calls.render, 0);
    assert.equal(calls.say.length, 0);

    // Store a snapshot (as load() does after a successful server read) and restart.
    const store = cacheModule.createSnapshotStore({ storage, allowedSlices: SLICES, now: () => fakeNow });
    const saved = store.writeWorkspace("u1", "ws1", sampleData("first"), SLICES);
    assert.equal(saved, SLICES.length, "core slices saved under the user+workspace keys");
    assert.ok(storage.keys().includes("nexus:view-snapshot:v1:u1:ws1:overview"));
    assert.ok(storage.keys().includes("nexus:view-snapshot:v1:u1:ws1:trendApprovals"));

    // Restart inside the 15-minute window: painted immediately from localStorage.
    fakeNow += 5 * MIN;
    const freshPaint = await api.hydrateWorkspaceCache();
    assert.equal(freshPaint.painted, true, "재시작(신선한 캐시): 즉시 렌더");
    assert.equal(freshPaint.fresh, true, "TTL 내면 첫 서버 로딩 생략");
    assert.equal(freshPaint.savedAt, 1_800_000_000_000);
    assert.equal(api.getData().overview.workspace, "first");
    assert.equal(api.getData().jobs.length, 1);
    assert.equal(api.getData().trendApprovals.length, 1);
    assert.equal(api.getData().publishTotals, null);
    assert.equal(calls.render, 1, "render() fills the first screen");
    assert.equal(calls.topics, 1);
    assert.equal(calls.trends, 1);
    assert.equal(calls.badge.length, 1);
    assert.equal(calls.badge[0][0], "이전 자료 · " + new Date(1_800_000_000_000).toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit", hour12: false }) + " 기준");
    assert.equal(calls.badge[0][1], "ok");
    assert.equal(api.getLastSuccess().getTime(), 1_800_000_000_000);

    // Restart after 15 minutes: still painted first, marked stale (warn) so boot revalidates.
    fakeNow += 16 * MIN;
    const stalePaint = await api.hydrateWorkspaceCache();
    assert.equal(stalePaint.painted, true, "재시작(오래된 캐시): 화면은 먼저 즉시 렌더");
    assert.equal(stalePaint.fresh, false, "TTL이 지나면 stale → 백그라운드 갱신 대상");
    assert.equal(calls.badge[1][1], "warn");
    assert.equal(api.getData().overview.workspace, "first", "이전 자료를 먼저 보여준다");

    // The background refresh succeeded: store overwrite is what load() calls.
    api.setData(sampleData("revalidated"));
    const wrote = api.persistWorkspaceSnapshot();
    assert.equal(wrote, SLICES.length);
    const overwritten = store.readWorkspace("u1", "ws1", SLICES);
    assert.equal(overwritten.fields.overview.workspace, "revalidated", "성공 시 저장소를 덮어쓴다");
    assert.equal(overwritten.fresh, true);

    // Another account never reads this snapshot.
    const otherState = { ...state, verify: { user: { user_id: "u2" } } };
    const other = buildWorkspaceProbe(storage, otherState);
    assert.equal(await other.api.hydrateWorkspaceCache(), false, "다른 사용자 격리");
    // Another workspace never reads it either.
    const otherWs = buildWorkspaceProbe(storage, { ...state, active: { workspace_id: "ws2" } });
    assert.equal(await otherWs.api.hydrateWorkspaceCache(), false, "다른 워크스페이스 격리");

    // Pruning on boot removes a previous account's snapshots, keeps the current user's.
    storage.setItem("nexus:view-snapshot:v1:u0:ws1:overview", JSON.stringify({ savedAt: fakeNow, payload: { overview: {} } }));
    api.prunePersistedSnapshotsForUser();
    assert.equal(storage.getItem("nexus:view-snapshot:v1:u0:ws1:overview"), null, "계정 전환 시 이전 사용자 스냅샷 삭제");
    assert.ok(storage.getItem("nexus:view-snapshot:v1:u1:ws1:overview"), "현재 사용자 스냅샷 유지");

    // Corrupt stored JSON falls back to the server (false), silently.
    const corruptStorage = createMemoryStorage();
    corruptStorage.setItem("nexus:view-snapshot:v1:u1:ws1:overview", "{broken");
    const corruptProbe = buildWorkspaceProbe(corruptStorage, { ...state });
    assert.equal(await corruptProbe.api.hydrateWorkspaceCache(), false, "손상 JSON → 서버 로드 폴백");
    assert.equal(corruptStorage.keys().length, 0, "손상 키 제거");

    // Quota error on write is swallowed and later reads fall back.
    const quotaStorage = createMemoryStorage();
    quotaStorage.setItem = () => { const e = new Error("quota"); e.name = "QuotaExceededError"; throw e; };
    const quotaProbe = buildWorkspaceProbe(quotaStorage, { ...state });
    quotaProbe.api.setData(sampleData("quota"));
    assert.doesNotThrow(() => quotaProbe.api.persistWorkspaceSnapshot());
    assert.equal(quotaProbe.api.persistWorkspaceSnapshot(), 0);
    assert.equal(await quotaProbe.api.hydrateWorkspaceCache(), false, "저장 실패 → 서버 로드 폴백");

    /* ---------------- boot block probe ---------------- */
    const runBoot = buildBootProbe();
    const savedAt = 1_800_000_000_000;
    const cachedLabel = "이전 자료 · " + new Date(savedAt).toLocaleTimeString("ko-KR", { hour: "2-digit", minute: "2-digit", hour12: false }) + " 기준";

    // No snapshot: one server load, render happens, final badge shows the sync time.
    const empty = await runBoot({ paint: false, loadSucceeds: true, nowAfterLoad: savedAt + 1000 });
    assert.equal(empty.calls.loads.length, 1, "첫 방문: 서버 1회 로드");
    assert.deepEqual(empty.calls.loads[0], { silent: true });
    assert.equal(empty.calls.render, 1);
    assert.equal(empty.calls.pruned, 1);
    assert.equal(empty.calls.badge[0][1], "warn");
    assert.equal(empty.calls.badge.at(-1)[1], "ok", "로드 성공 후 배지 ok");

    // Fresh snapshot: no server load at all, badge keeps the '이전 자료' label.
    const fresh = await runBoot({ paint: { painted: true, fresh: true, savedAt }, lastSuccessfulLoadAt: new Date(savedAt) });
    assert.equal(fresh.calls.loads.length, 0, "신선한 캐시: 네트워크 0회");
    assert.equal(fresh.calls.render, 0, "hydrate already painted; boot does not re-render");
    assert.deepEqual(fresh.calls.badge.at(-1), [cachedLabel, "ok"]);

    // Stale snapshot: exactly one silent background revalidation; failed refresh keeps the cached label.
    const staleFail = await runBoot({ paint: { painted: true, fresh: false, savedAt }, lastSuccessfulLoadAt: new Date(savedAt), loadSucceeds: false });
    assert.equal(staleFail.calls.loads.length, 1, "오래된 캐시: 백그라운드 갱신 1회");
    assert.deepEqual(staleFail.calls.loads[0], { silent: true, recovery: true }, "조용히 1회, 자동 재시도 타이머 없음(recovery)");
    assert.equal(staleFail.calls.render, 0);
    assert.deepEqual(staleFail.calls.badge.at(-1), [cachedLabel, "warn"], "갱신 실패 시 이전 자료 배지 유지");

    // Stale snapshot + successful refresh: badge moves to the new sync time.
    const newTime = savedAt + 20 * MIN;
    const staleOk = await runBoot({ paint: { painted: true, fresh: false, savedAt }, lastSuccessfulLoadAt: new Date(savedAt), loadSucceeds: true, nowAfterLoad: newTime });
    assert.equal(staleOk.calls.loads.length, 1);
    assert.equal(staleOk.result.lastSuccessfulLoadAt.getTime(), newTime);
    assert.equal(staleOk.calls.badge.at(-1)[1], "ok");

    console.log("OK workspace hydrate + boot snapshot restore probes");
  } finally {
    Date.now = realNow;
  }
})().catch((error) => {
  console.error(error && error.stack || error);
  process.exit(1);
});
