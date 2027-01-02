/* Run: node tests/test_view_snapshot_store.js
   Executes the shipped persistent snapshot store (frontend/nexus-view-cache.js)
   against an in-memory localStorage stub, so the rules of the 2027-01-02
   localStorage restore are verified by behaviour:
     - first visit (no snapshot) -> one server load + saved
     - restart with a fresh snapshot (inside 15 min) -> painted, 0 network calls
     - restart with a stale snapshot -> painted first, 1 background refresh, saved
     - logout / 401 clearAll -> every nexus:view-snapshot: key removed, other keys kept
     - account switch clearOtherUsers -> only the signed-in user's snapshots remain
     - QuotaExceededError and corrupt JSON fall back silently to the server
     - another user / workspace never shares a snapshot
     - secrets (tokens, api keys, passwords, JWTs) are never written */
"use strict";
const assert = require("node:assert/strict");
const path = require("node:path");

const ROOT = path.resolve(__dirname, "..");
const cache = require(path.join(ROOT, "frontend", "nexus-view-cache.js"));

const SLICES = ["overview", "jobs", "channels", "analytics", "schedules", "trendApprovals"];
const MIN = 60 * 1000;

function createMemoryStorage(options) {
  const opts = options || {};
  const map = new Map();
  const store = {
    failSetItem: false,
    failGetItem: false,
    get length() { return map.size; },
    key(i) { return Array.from(map.keys())[i] ?? null; },
    getItem(k) {
      if (store.failGetItem) throw new Error("storage disabled");
      return map.has(k) ? map.get(k) : null;
    },
    setItem(k, v) {
      if (store.failSetItem) {
        const err = new Error("quota");
        err.name = "QuotaExceededError";
        throw err;
      }
      map.set(String(k), String(v));
    },
    removeItem(k) { map.delete(k); },
    clear() { map.clear(); },
    keys() { return Array.from(map.keys()); }
  };
  return store;
}

function sampleData(tag) {
  return {
    overview: { workspace: tag, pending: 2 },
    jobs: [{ job_id: "j1", topic: "topic " + tag, stage: "queued" }],
    channels: [{ platform: "youtube", display_name: "ch " + tag }],
    analytics: { views: 100 },
    schedules: [],
    trendApprovals: []
  };
}

/* Simulates app boot / visit using the same decision rule the workspace uses:
   paint a snapshot if present; inside the 15-minute fresh + complete window skip
   the server; otherwise call the server once and overwrite the snapshot. */
function createVisit(store, user, ws) {
  return async function visit(serverFetch) {
    const started = store.readWorkspace(user, ws, SLICES);
    const painted = Boolean(started && Object.keys(started.fields).length);
    const fresh = painted && started.fresh === true && started.complete !== false;
    let calls = 0;
    if (!painted || !fresh) {
      calls += 1;
      const freshData = await serverFetch();
      store.writeWorkspace(user, ws, freshData, SLICES);
    }
    return { painted, fresh, calls };
  };
}

/* ------------------------------------------------------------------ */
/* 1. Key shape, first visit, fresh restart, stale restart             */
/* ------------------------------------------------------------------ */
(async () => {
  let now = 1_800_000_000_000;
  const storage = createMemoryStorage();
  const store = cache.createSnapshotStore({ storage, now: () => now });

  assert.equal(store.key("u1", "ws1", "overview"), "nexus:view-snapshot:v1:u1:ws1:overview", "key carries user, workspace and slice with the v1 prefix");
  assert.equal(cache.SNAPSHOT_PREFIX, "nexus:view-snapshot:");
  assert.equal(cache.SNAPSHOT_VERSION, "v1");
  assert.equal(cache.SNAPSHOT_TTL_MS, 15 * 60 * 1000, "15-minute fresh window");
  assert.equal(store.ttlMs, 15 * 60 * 1000);

  const visit = createVisit(store, "u1", "ws1");
  let serverData = sampleData("first");

  // First visit: nothing stored -> one server load, snapshot saved.
  const first = await visit(async () => serverData);
  assert.deepEqual(first, { painted: false, fresh: false, calls: 1 }, "첫 방문: 서버 1회");
  assert.ok(storage.keys().some((k) => k === "nexus:view-snapshot:v1:u1:ws1:overview"));
  assert.equal(store.readWorkspace("u1", "ws1", SLICES).fields.overview.workspace, "first");

  // Restart with a fresh snapshot (inside 15 min): painted, 0 network calls.
  now += 14 * MIN;
  serverData = sampleData("should-not-be-read");
  const second = await visit(async () => serverData);
  assert.deepEqual(second, { painted: true, fresh: true, calls: 0 }, "신선한 캐시: 즉시 렌더 + 네트워크 0회");
  const freshSnap = store.readWorkspace("u1", "ws1", SLICES);
  assert.equal(freshSnap.fields.overview.workspace, "first", "fresh snapshot is reused as-is");
  assert.equal(freshSnap.complete, true);

  // Restart after the 15-minute window: painted first, one background refresh, saved.
  now += 1 * MIN; // total 15 minutes -> stale
  serverData = sampleData("revalidated");
  const staleRead = store.readWorkspace("u1", "ws1", SLICES);
  assert.equal(staleRead.fresh, false, "15분이 지나면 stale");
  assert.equal(staleRead.fields.overview.workspace, "first", "stale snapshot is still available to paint first");
  const third = await visit(async () => serverData);
  assert.deepEqual(third, { painted: true, fresh: false, calls: 1 }, "오래된 캐시: 즉시 렌더 + 백그라운드 갱신 1회");
  const refreshed = store.readWorkspace("u1", "ws1", SLICES);
  assert.equal(refreshed.fields.overview.workspace, "revalidated", "성공 시 저장소를 덮어쓴다");
  assert.equal(refreshed.fresh, true, "갱신된 스냅샷은 다시 신선하다");

  // TTL boundary: exactly 15 minutes is stale, one millisecond earlier is fresh.
  now += 15 * MIN - 1;
  assert.equal(store.readWorkspace("u1", "ws1", SLICES).fresh, true);
  now += 1;
  assert.equal(store.readWorkspace("u1", "ws1", SLICES).fresh, false);

  console.log("OK snapshot store: visit flow (first / fresh / stale)");
})();

/* ------------------------------------------------------------------ */
/* 2. User / workspace isolation                                       */
/* ------------------------------------------------------------------ */
{
  const now = 1_800_000_000_000;
  const storage = createMemoryStorage();
  const store = cache.createSnapshotStore({ storage, now: () => now });
  store.writeWorkspace("u1", "ws1", sampleData("u1ws1"), SLICES);
  store.writeWorkspace("u2", "ws1", sampleData("u2ws1"), SLICES);
  store.writeWorkspace("u1", "ws2", sampleData("u1ws2"), SLICES);

  assert.equal(store.readWorkspace("u1", "ws1", SLICES).fields.overview.workspace, "u1ws1");
  assert.equal(store.readWorkspace("u2", "ws1", SLICES).fields.overview.workspace, "u2ws1");
  assert.equal(store.readWorkspace("u1", "ws2", SLICES).fields.overview.workspace, "u1ws2");
  assert.equal(store.readWorkspace("u2", "ws2", SLICES), null, "다른 user·workspace 격리");
  assert.equal(store.read("u2", "ws1", "overview").payload.workspace, "u2ws1");
  assert.equal(store.read("u1", "ws2", "overview").payload.workspace, "u1ws2");
  assert.equal(store.read("u1", "ws1", "jobs").payload.length, 1);
  assert.equal(store.read("u2", "ws2", "jobs"), null);

  // Account switch prune keeps only the signed-in user's current version.
  storage.setItem("nexus:view-snapshot:v0:u1:ws1:overview", JSON.stringify({ savedAt: now, payload: {} }));
  storage.setItem("nexus-theme", "clean-light");
  storage.setItem("nexus-workspace-settings:u1:ws1", "{}");
  const removed = store.clearOtherUsers("u2");
  assert.ok(removed >= 3, "other user's and old-version keys are removed");
  assert.ok(storage.keys().includes("nexus:view-snapshot:v1:u2:ws1:overview"), "current user's key stays");
  assert.equal(store.readWorkspace("u1", "ws1", SLICES), null, "이전 사용자 스냅샷 삭제");
  assert.equal(store.read("u1", "ws2", "overview"), null);
  assert.ok(storage.keys().includes("nexus-theme"), "unrelated localStorage keys are never touched");
  assert.ok(storage.keys().includes("nexus-workspace-settings:u1:ws1"));
}

/* ------------------------------------------------------------------ */
/* 3. Logout / 401 clearAll removes every snapshot key only            */
/* ------------------------------------------------------------------ */
{
  const now = 1_800_000_000_000;
  const storage = createMemoryStorage();
  const store = cache.createSnapshotStore({ storage, now: () => now });
  store.writeWorkspace("u1", "ws1", sampleData("a"), SLICES);
  store.writeWorkspace("u1", "ws2", sampleData("b"), SLICES);
  store.writeWorkspace("u2", "ws9", sampleData("c"), SLICES);
  storage.setItem("nexus-theme", "clean-light");
  storage.setItem("nexus-view-snapshot-other", "keep");

  const removed = store.clearAll();
  assert.equal(removed, SLICES.length * 3, "logout: nexus:view-snapshot: 키 전체 삭제");
  assert.equal(storage.keys().filter((k) => k.startsWith("nexus:view-snapshot:")).length, 0);
  assert.ok(storage.keys().includes("nexus-theme"), "비관련 키 유지");
  assert.ok(storage.keys().includes("nexus-view-snapshot-other"), "prefix가 다른 키는 유지");
}

/* ------------------------------------------------------------------ */
/* 4. QuotaExceededError / corrupt JSON / disabled storage fallback     */
/* ------------------------------------------------------------------ */
(async () => {
  const now = 1_800_000_000_000;

  // QuotaExceededError on setItem: write returns false, nothing throws, server fallback.
  const quotaStorage = createMemoryStorage();
  const quotaStore = cache.createSnapshotStore({ storage: quotaStorage, now: () => now });
  quotaStorage.failSetItem = true;
  let saved;
  assert.doesNotThrow(() => { saved = quotaStore.writeWorkspace("u1", "ws1", sampleData("q"), SLICES); });
  assert.equal(saved, 0, "QuotaExceededError → 조용히 저장 생략");
  assert.equal(quotaStore.readWorkspace("u1", "ws1", SLICES), null);
  const visit = createVisit(quotaStore, "u1", "ws1");
  const result = await visit(async () => sampleData("server"));
  assert.deepEqual(result, { painted: false, fresh: false, calls: 1 }, "저장 실패 시 서버 로드로 폴백");

  // Corrupt JSON: read returns null, removes the broken key, no throw.
  const corruptStorage = createMemoryStorage();
  const corruptStore = cache.createSnapshotStore({ storage: corruptStorage, now: () => now });
  corruptStorage.setItem(corruptStore.key("u1", "ws1", "overview"), "{not-json");
  corruptStorage.setItem(corruptStore.key("u1", "ws1", "jobs"), JSON.stringify({ nope: true }));
  let parsed = "unset";
  assert.doesNotThrow(() => { parsed = corruptStore.readWorkspace("u1", "ws1", SLICES); });
  assert.equal(parsed, null, "손상 JSON → null");
  assert.equal(corruptStorage.keys().filter((k) => k.startsWith("nexus:view-snapshot:")).length, 0, "손상 키는 조용히 제거");

  // getItem itself throwing (storage disabled) also falls back silently.
  const brokenStorage = createMemoryStorage();
  const brokenStore = cache.createSnapshotStore({ storage: brokenStorage, now: () => now });
  brokenStorage.failGetItem = true;
  brokenStore.writeWorkspace("u1", "ws1", sampleData("x"), SLICES);
  assert.equal(brokenStore.readWorkspace("u1", "ws1", SLICES), null);

  // No storage object at all (private mode) never throws.
  const nullStore = cache.createSnapshotStore({ storage: null, now: () => now });
  assert.equal(nullStore.writeWorkspace("u1", "ws1", sampleData("x"), SLICES), 0);
  assert.equal(nullStore.readWorkspace("u1", "ws1", SLICES), null);
  assert.equal(nullStore.clearAll(), 0);

  console.log("OK snapshot store: quota / corrupt JSON / disabled storage");
})();

/* ------------------------------------------------------------------ */
/* 5. Expiry hard cap, slice size, scope budget, allowlist             */
/* ------------------------------------------------------------------ */
{
  let now = 1_800_000_000_000;
  const storage = createMemoryStorage();
  const store = cache.createSnapshotStore({ storage, now: () => now });

  store.write("u1", "ws1", "overview", { ok: 1 });
  now += 7 * 24 * 60 * MIN;
  assert.ok(store.read("u1", "ws1", "overview"), "7일 경계는 아직 유효");
  now += 1;
  assert.equal(store.read("u1", "ws1", "overview"), null, "7일이 지나면 무시하고 삭제");
  assert.equal(storage.keys().filter((k) => k.startsWith("nexus:view-snapshot:")).length, 0);

  // Oversized slice and scope budget: skipped so the rest of the snapshot still saves.
  const smallStorage = createMemoryStorage();
  const smallStore = cache.createSnapshotStore({ storage: smallStorage, now: () => now, sliceMaxChars: 260, scopeBudgetChars: 420 });
  const data = {
    overview: { title: "small" },
    jobs: [{ title: "x".repeat(400) }],
    channels: [{ platform: "youtube", display_name: "ch" }]
  };
  const savedCount = smallStore.writeWorkspace("u1", "ws1", data, ["overview", "jobs", "channels"]);
  assert.equal(savedCount, 2, "oversized slice is skipped, small slices are kept");
  const back = smallStore.readWorkspace("u1", "ws1", ["overview", "jobs", "channels"]);
  assert.equal(back.complete, false, "누락된 슬라이스가 있으면 complete=false → 다음 부팅에서 백그라운드 갱신");
  assert.ok(back.fields.overview);
  assert.equal(back.fields.jobs, undefined);

  // Slice allowlist: an unlisted slice is never written.
  const allowStore = cache.createSnapshotStore({ storage: createMemoryStorage(), now: () => now, allowedSlices: ["overview"] });
  assert.equal(allowStore.write("u1", "ws1", "overview", { a: 1 }), true);
  assert.equal(allowStore.write("u1", "ws1", "secrets", { a: 1 }), false);
  assert.equal(allowStore.read("u1", "ws1", "secrets"), null);
}

/* ------------------------------------------------------------------ */
/* 6. Secrets are never written to browser storage                     */
/* ------------------------------------------------------------------ */
{
  const now = 1_800_000_000_000;
  const storage = createMemoryStorage();
  const store = cache.createSnapshotStore({ storage, now: () => now });
  const jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ1MSJ9.signature";
  const payload = {
    overview: {
      title: "visible",
      access_token: "secret-access",
      refresh_token: "secret-refresh",
      api_key: "nx_live_abc",
      apiKey: "camel",
      password: "hunter2",
      authorization: "Bearer abc",
      cookie: "session=abc",
      nested: { secret: "s", plaintext_key: "nx_plain", note: "Bearer abcdefghijklmnop", safe: "yes" },
      jwt,
      items: [{ id: "1", token: "t", label: "keep me" }]
    },
    jobs: [{ job_id: "j1", description: "regular text", client_secret: "cs" }]
  };
  const savedCount = store.writeWorkspace("u1", "ws1", payload, ["overview", "jobs"]);
  assert.ok(savedCount >= 1);
  const raw = storage.keys().map((k) => storage.getItem(k)).join("\n");
  for (const secret of ["secret-access", "secret-refresh", "nx_live_abc", "camel", "hunter2", "Bearer abc", "session=abc", "nx_plain", "abcdefghijklmnop", jwt, "client_secret"]) {
    assert.equal(raw.includes(secret), false, "민감정보가 저장소에 남지 않는다: " + secret);
  }
  const back = store.readWorkspace("u1", "ws1", ["overview", "jobs"]);
  assert.equal(back.fields.overview.title, "visible");
  assert.equal(back.fields.overview.nested.safe, "yes");
  assert.equal(back.fields.overview.items[0].label, "keep me");
  assert.equal(back.fields.jobs[0].description, "regular text");
  assert.equal(cache.isSensitiveKey("token_count"), false, "일반 필드(token_count)는 유지");
  assert.equal(cache.isSensitiveKey("access_token"), true);
  assert.equal(cache.isSensitiveKey("plaintext-key"), true);
  assert.equal(cache.isSensitiveKey("apiKey"), true);
  assert.equal(cache.isSensitiveKey("refreshToken"), true, "camelCase 토큰 필드도 제거");
  assert.equal(cache.isSensitiveKey("keyword"), false);
}

/* ------------------------------------------------------------------ */
/* 7. Existing 60-second view-entry cache stays intact                 */
/* ------------------------------------------------------------------ */
{
  let now = 5000;
  const entry = cache.createViewEntryCache({ now: () => now });
  entry.mark("ws1|review");
  assert.equal(entry.isFresh("ws1|review"), true);
  now += 60000;
  assert.equal(entry.isFresh("ws1|review"), false);
  entry.clear();
  assert.equal(entry.isFresh("ws1|review"), false);
}

console.log("OK snapshot store probes");
