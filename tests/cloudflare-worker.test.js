import test from "node:test";
import assert from "node:assert/strict";
import worker from "../cloudflare/worker.js";

const APP_ORIGIN = "https://nexus-preview.example.workers.dev";
const API_ORIGIN = "https://nexus-api-preview.vercel.app";

function assetEnv() {
  return {
    NEXUS_API_ORIGIN: API_ORIGIN,
    ASSETS: {
      async fetch(request) {
        return new Response(new URL(request.url).pathname, {
          headers: { "content-type": "text/plain" }
        });
      }
    }
  };
}

test("root serves the authenticated workspace shell without caching", async () => {
  const response = await worker.fetch(new Request(APP_ORIGIN + "/"), assetEnv());
  assert.equal(await response.text(), "/workspace.html");
  assert.equal(response.headers.get("cache-control"), "no-store");
});

test("login and signup share the account entrypoint", async () => {
  for (const path of ["/login", "/signup"]) {
    const response = await worker.fetch(new Request(APP_ORIGIN + path), assetEnv());
    assert.equal(await response.text(), "/signup.html");
    assert.equal(response.headers.get("cache-control"), "no-store");
  }
});

test("frontend modules are served from the static asset binding", async () => {
  const response = await worker.fetch(
    new Request(APP_ORIGIN + "/frontend/global-intelligence.js"),
    assetEnv()
  );
  assert.equal(await response.text(), "/frontend/global-intelligence.js");
  assert.match(response.headers.get("cache-control"), /max-age=300/);
});

test("API proxy preserves path, query, method, and bearer token and disables caching", async () => {
  const originalFetch = globalThis.fetch;
  let captured;
  globalThis.fetch = async (request) => {
    captured = request;
    return new Response(JSON.stringify({ ok: true }), {
      status: 200,
      headers: { "content-type": "application/json" }
    });
  };
  try {
    const response = await worker.fetch(new Request(
      APP_ORIGIN + "/api/hosted/workspaces?limit=5",
      { headers: { authorization: "Bearer example-token" } }
    ), assetEnv());
    assert.equal(response.status, 200);
    assert.equal(captured.url, API_ORIGIN + "/api/hosted/workspaces?limit=5");
    assert.equal(captured.headers.get("authorization"), "Bearer example-token");
    assert.equal(response.headers.get("cache-control"), "private, no-store, max-age=0");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("same-origin mutation is forwarded with upstream Origin for FastAPI's origin guard", async () => {
  const originalFetch = globalThis.fetch;
  let captured;
  globalThis.fetch = async (request) => {
    captured = request;
    return new Response("created", { status: 201 });
  };
  try {
    const response = await worker.fetch(new Request(APP_ORIGIN + "/api/hosted/jobs", {
      method: "POST",
      headers: {
        origin: APP_ORIGIN,
        "content-type": "application/json"
      },
      body: JSON.stringify({ topic: "test" })
    }), assetEnv());
    assert.equal(response.status, 201);
    assert.equal(captured.headers.get("origin"), API_ORIGIN);
    assert.equal(captured.method, "POST");
    assert.equal(await captured.text(), JSON.stringify({ topic: "test" }));
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("cross-origin mutation is rejected before reaching the API", async () => {
  const originalFetch = globalThis.fetch;
  let called = false;
  globalThis.fetch = async () => {
    called = true;
    return new Response("unexpected");
  };
  try {
    const response = await worker.fetch(new Request(APP_ORIGIN + "/api/hosted/jobs", {
      method: "POST",
      headers: { origin: "https://attacker.example", "content-type": "application/json" },
      body: "{}"
    }), assetEnv());
    assert.equal(response.status, 403);
    assert.equal(called, false);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("missing API origin fails closed without making an outbound request", async () => {
  const response = await worker.fetch(
    new Request(APP_ORIGIN + "/api/hosted/session"),
    { ASSETS: { fetch: async () => new Response("asset") } }
  );
  assert.equal(response.status, 503);
});

test("non-HTTPS, path-bearing, and same-host API origins are rejected", async () => {
  for (const invalid of [
    "http://nexus-api-preview.vercel.app",
    "https://nexus-api-preview.vercel.app/private/path",
    APP_ORIGIN
  ]) {
    const response = await worker.fetch(
      new Request(APP_ORIGIN + "/api/health"),
      { ...assetEnv(), NEXUS_API_ORIGIN: invalid }
    );
    assert.equal(response.status, 503, invalid);
  }
});

test("edge health reports configuration state without exposing the API origin", async () => {
  const response = await worker.fetch(
    new Request(APP_ORIGIN + "/_nexus/edge-health"),
    assetEnv()
  );
  const body = await response.json();
  assert.deepEqual(body, {
    status: "ok",
    platform: "cloudflare-workers",
    api_origin_configured: true
  });
  assert.equal(response.headers.get("cache-control"), "no-store");
});
