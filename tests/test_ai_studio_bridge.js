/* Unit checks for the NEXUS ↔ AI Studio bridge helpers (no browser needed).
   Run: node tests/test_ai_studio_bridge.js */
import { readFileSync } from "node:fs";
import vm from "node:vm";

const source = readFileSync(new URL("../frontend/ai-studio-bridge.js", import.meta.url), "utf8");
const sandbox = { window: {}, URL, AbortController, setTimeout, clearTimeout, console };
sandbox.window.window = sandbox.window;
vm.createContext(sandbox);
vm.runInContext(source, sandbox);
const bridge = sandbox.window.NEXUS_AI_STUDIO;

if (!bridge) throw new Error("NEXUS_AI_STUDIO was not exported");

const assert = (condition, message) => { if (!condition) throw new Error(message); };
const equal = (actual, expected, label) => {
  if (JSON.stringify(actual) !== JSON.stringify(expected)) {
    throw new Error(`${label}: expected ${JSON.stringify(expected)} got ${JSON.stringify(actual)}`);
  }
};

/* URL normalisation rejects anything that is not a plain http(s) address. */
equal(bridge.normalizeBaseUrl("http://127.0.0.1:8000/"), "http://127.0.0.1:8000", "trailing slash");
/* Recommended targets: the deployed Render API is the default, local stays a preset. */
equal(bridge.LIVE_BASE_URL, "https://ai-studio-api-qokk.onrender.com", "live base url");
equal(bridge.LOCAL_BASE_URL, "http://127.0.0.1:8000", "local base url");
equal(bridge.DEFAULT_BASE_URL, bridge.LIVE_BASE_URL, "default base url is the live server");
equal(bridge.RECOMMENDED_BASE_URLS.map(item => item.url), [bridge.LIVE_BASE_URL, bridge.LOCAL_BASE_URL], "recommended url presets");
equal(bridge.normalizeBaseUrl("https://studio.example.com/api/"), "https://studio.example.com/api", "path prefix");
equal(bridge.normalizeBaseUrl("javascript:alert(1)"), "", "javascript scheme rejected");
equal(bridge.normalizeBaseUrl("ftp://example.com"), "", "ftp scheme rejected");
equal(bridge.normalizeBaseUrl("https://user:pass@example.com"), "", "credentials rejected");
equal(bridge.normalizeBaseUrl(""), "", "empty rejected");
equal(bridge.normalizeBaseUrl("http://127.0.0.1:8000/health"), "http://127.0.0.1:8000/health", "explicit path kept");

equal(bridge.healthUrls("http://127.0.0.1:8000"), ["http://127.0.0.1:8000/health", "http://127.0.0.1:8000/api/health"], "health order");
equal(bridge.healthUrls("nonsense"), [], "invalid base has no health url");

/* Endpoint shapes match the standalone AI Studio API. */
assert(bridge.assetListUrl("http://h:1", "nexus-studio", "image") === "http://h:1/v1/assets?workspace_id=nexus-studio&kind=image", "asset list url");
assert(bridge.jobListUrl("http://h:1", "nexus-studio", 5) === "http://h:1/v1/generation-jobs?workspace_id=nexus-studio&limit=5", "job list url");
assert(bridge.generationJobsUrl("http://h:1") === "http://h:1/v1/generation-jobs", "generation jobs url");
assert(bridge.workspaceListUrl("http://h:1") === "http://h:1/v1/workspaces", "workspace list url");
let threw = false;
try { bridge.assetListUrl("http://h:1", "", "image"); } catch (_) { threw = true; }
assert(threw, "asset list without workspace id must throw");

/* Generation body: field names, defaults and refusals. */
const body = bridge.buildGenerationJob({
  workspaceId: "nexus-studio",
  modelUrl: "https://cdn.example.com/model.png",
  garmentUrl: "https://cdn.example.com/garment.png",
  category: "tops",
  mode: "quality",
  resolution: "4k",
  prompt: "  studio light  "
});
equal(body, {
  workspace_id: "nexus-studio",
  model_image_url: "https://cdn.example.com/model.png",
  garment_image_url: "https://cdn.example.com/garment.png",
  category: "tops",
  mode: "quality",
  resolution: "4k",
  output_format: "png",
  prompt: "studio light"
}, "generation body");

const defaults = bridge.buildGenerationJob({
  workspaceId: "nexus-studio",
  modelUrl: "http://cdn.example.com/m.png",
  garmentUrl: "http://cdn.example.com/g.png",
  category: "nonsense",
  mode: "nonsense",
  resolution: "nonsense"
});
equal([defaults.category, defaults.mode, defaults.resolution, defaults.prompt], ["auto", "balanced", "2k", undefined], "generation defaults");

for (const [input, label] of [
  [{ workspaceId: "a", modelUrl: "https://x/y.png", garmentUrl: "https://x/z.png" }, "workspace id too short"],
  [{ workspaceId: "nexus studio", modelUrl: "https://x/y.png", garmentUrl: "https://x/z.png" }, "workspace id with space"],
  [{ workspaceId: "nexus-studio", modelUrl: "not-a-url", garmentUrl: "https://x/z.png" }, "model url invalid"],
  [{ workspaceId: "nexus-studio", modelUrl: "https://x/y.png", garmentUrl: "javascript:alert(1)" }, "garment url scheme"]
]) {
  let failed = false;
  try { bridge.buildGenerationJob(input); } catch (_) { failed = true; }
  assert(failed, "generation body must reject: " + label);
}

assert(bridge.buildGenerationJob({
  workspaceId: "nexus-studio",
  modelUrl: "https://x/y.png",
  garmentUrl: "https://x/z.png",
  prompt: "x".repeat(700)
}).prompt.length === 500, "prompt is capped at 500 characters");

/* Failure messages separate auth, missing route and unreachable server. */
assert(bridge.describeFailure(401).includes("액세스 토큰"), "401 message mentions the token");
assert(bridge.describeFailure(404).includes("404"), "404 message explains the route");
assert(bridge.describeFailure(0).includes("연결하지 못했습니다"), "network message explains the connection");
assert(bridge.describeFailure(422, "bad body").includes("bad body"), "422 keeps the server detail");

/* Config: URL in localStorage, token only in sessionStorage. */
const makeStorage = () => {
  const map = new Map();
  return {
    getItem: key => (map.has(key) ? map.get(key) : null),
    setItem: (key, value) => map.set(key, String(value)),
    removeItem: key => map.delete(key),
    dump: () => Object.fromEntries(map)
  };
};
const local = makeStorage();
const session = makeStorage();
equal(bridge.readConfig({ localStorage: local, sessionStorage: session }), { baseUrl: "https://ai-studio-api-qokk.onrender.com", token: "" }, "default config");
bridge.writeConfig({ baseUrl: "https://studio.example.com/", token: "secret-token" }, { localStorage: local, sessionStorage: session });
assert(!JSON.stringify(local.dump()).includes("secret-token"), "token must not be written to localStorage");
equal(bridge.readConfig({ localStorage: local, sessionStorage: session }), { baseUrl: "https://studio.example.com", token: "secret-token" }, "round trip");
threw = false;
try { bridge.writeConfig({ baseUrl: "javascript:alert(1)" }, { localStorage: local, sessionStorage: session }); } catch (_) { threw = true; }
assert(threw, "invalid base url must be refused when saving");
bridge.clearConfig({ localStorage: local, sessionStorage: session });
equal(bridge.readConfig({ localStorage: local, sessionStorage: session }), { baseUrl: "https://ai-studio-api-qokk.onrender.com", token: "" }, "clear resets to default");
bridge.writeConfig({ baseUrl: bridge.LOCAL_BASE_URL }, { localStorage: local, sessionStorage: session });
equal(bridge.readConfig({ localStorage: local, sessionStorage: session }).baseUrl, "http://127.0.0.1:8000", "local preset can still be saved");
bridge.clearConfig({ localStorage: local, sessionStorage: session });

/* Health check: /health first, /api/health fallback, honest failure. */
const calls = [];
const healthFetch = statuses => async url => {
  calls.push(url);
  const status = statuses[url.replace(/^https?:\/\/[^/]+/, "")];
  if (status === "throw") throw new Error("blocked by CORS");
  return {
    ok: status === 200,
    status,
    json: async () => ({ ok: true, version: "0.7.0" })
  };
};
let health = await bridge.checkHealth("http://127.0.0.1:8000", { fetchImpl: healthFetch({ "/health": 200 }) });
equal(health.connected, true, "connected via /health");
equal(health.endpoint, "http://127.0.0.1:8000/health", "primary health endpoint");
equal(health.version, "0.7.0", "health version");
calls.length = 0;
health = await bridge.checkHealth("http://127.0.0.1:8000", { fetchImpl: healthFetch({ "/health": 404, "/api/health": 200 }) });
equal(health.connected, true, "fallback to /api/health");
equal(health.endpoint, "http://127.0.0.1:8000/api/health", "fallback endpoint");
equal(calls, ["http://127.0.0.1:8000/health", "http://127.0.0.1:8000/api/health"], "health probe order");
health = await bridge.checkHealth("http://127.0.0.1:8000", { fetchImpl: healthFetch({ "/health": "throw", "/api/health": "throw" }) });
equal(health.connected, false, "unreachable server is not connected");
assert(typeof health.error === "string" && health.error.length > 0, "unreachable server explains the failure");
health = await bridge.checkHealth("not-a-url", { fetchImpl: healthFetch({}) });
equal(health.connected, false, "invalid base url is not connected");

const samples = bridge.sampleAssets();
assert(samples.length === 3 && samples.every(asset => asset.sample === true), "sample assets are marked as samples");


/* ---------- 2026-12-19 AI Studio try-on / lookbook slot ---------- */
const fashionSlot = bridge.buildLookbookSlot({ topic: "경량패딩 추천", revenue_category: "fashion_beauty" });
equal(fashionSlot.slot, "tryon", "fashion topic gets try-on slot");
equal(fashionSlot.content_type, "fashion", "fashion content type");
equal(fashionSlot.category, "outerwear", "fashion category preset");
assert(fashionSlot.prompt.includes("경량패딩 추천") && fashionSlot.prompt.includes("시착"), "fashion slot prompt suggests try-on");
equal(fashionSlot.requires_model, true, "try-on slot requires model image");
const livingSlot = bridge.buildLookbookSlot({ topic: "가습기 추천", revenue_category: "living_appliance" });
equal(livingSlot.slot, "lookbook", "living topic gets lookbook slot");
equal(livingSlot.content_type, "living", "living content type");
assert(livingSlot.prompt.includes("가습기 추천") && livingSlot.prompt.includes("화보"), "living slot prompt suggests lookbook");
const genericSlot = bridge.buildLookbookSlot({ topic: "AI 크리에이터 트렌드" });
equal(genericSlot.slot, "lookbook", "generic topic falls back to lookbook slot");
equal(genericSlot.content_type, "general", "generic content type");
equal(genericSlot.category, "auto", "generic category auto");
assert(Object.keys(bridge.LOOKBOOK_SLOTS).join(",") === "tryon,lookbook", "slot presets exported");
assert(bridge.slotOfAsset({ slot: "tryon" }).label === "시착 이미지" && bridge.slotOfAsset({ slot: "unknown" }) === null, "slotOfAsset resolves known slots");

console.log(JSON.stringify({
  result: "passed",
  checks: 39,
  healthOrder: bridge.HEALTH_PATHS,
  defaultBaseUrl: bridge.DEFAULT_BASE_URL,
  generationFields: Object.keys(body)
}, null, 2));
