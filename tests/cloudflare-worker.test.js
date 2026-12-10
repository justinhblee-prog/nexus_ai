import test from "node:test";
import assert from "node:assert/strict";
import worker from "../cloudflare/worker.js";

const APP_ORIGIN = "https://nexus-preview.example.workers.dev";
const API_ORIGIN = "https://nexus-api-preview.example.net";
const OAUTH_ORIGIN = "https://nexus-oauth-preview.example.net";

function assetEnv() {
  return {
    NEXUS_API_ORIGIN: API_ORIGIN,
    NEXUS_OAUTH_API_ORIGIN: OAUTH_ORIGIN,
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


test("hosted auth config is served at the edge using only the public Supabase key", async () => {
  const response = await worker.fetch(
    new Request(APP_ORIGIN + "/api/hosted/auth-config"),
    {
      NEXUS_HOSTED_AUTH_ENABLED: "true",
      NEXUS_SUPABASE_URL: "https://project-ref.supabase.co",
      NEXUS_SUPABASE_PUBLISHABLE_KEY: "sb_publishable_example_public_key"
    }
  );
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), {
    supabase_url: "https://project-ref.supabase.co",
    publishable_key: "sb_publishable_example_public_key"
  });
  assert.equal(response.headers.get("cache-control"), "no-store");
});

test("hosted auth config rejects missing, non-HTTPS, and privileged Supabase keys", async () => {
  const cases = [
    {},
    { NEXUS_HOSTED_AUTH_ENABLED: "false", NEXUS_SUPABASE_URL: "https://project-ref.supabase.co", NEXUS_SUPABASE_PUBLISHABLE_KEY: "sb_publishable_public" },
    { NEXUS_SUPABASE_URL: "http://project-ref.supabase.co", NEXUS_SUPABASE_PUBLISHABLE_KEY: "sb_publishable_public" },
    { NEXUS_SUPABASE_URL: "https://project-ref.supabase.co/path", NEXUS_SUPABASE_PUBLISHABLE_KEY: "sb_publishable_public" },
    { NEXUS_SUPABASE_URL: "https://project-ref.supabase.co", NEXUS_SUPABASE_PUBLISHABLE_KEY: "sb_secret_do_not_expose" },
    { NEXUS_SUPABASE_URL: "https://project-ref.supabase.co", NEXUS_SUPABASE_PUBLISHABLE_KEY: "e30." + btoa(JSON.stringify({ role: "service_role" })) + ".signature" },
  ];
  for (const env of cases) {
    const response = await worker.fetch(new Request(APP_ORIGIN + "/api/hosted/auth-config"), env);
    assert.equal(response.status, 503);
    assert.equal((await response.json()).detail, "Supabase public authentication configuration is unavailable.");
  }
});

test("hosted auth config retains URL-safe unpadded legacy anon JWT compatibility", async () => {
  let encoded = "";
  for (let index = 0; index < 128; index += 1) {
    encoded = btoa(JSON.stringify({ role: "anon", padding: "x".repeat(index) }));
    if (/[+/]/.test(encoded)) break;
  }
  assert.match(encoded, /[+/]/, "fixture must exercise base64url character normalization");
  const payload = encoded.replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
  const anonKey = "e30." + payload + ".signature";
  const response = await worker.fetch(
    new Request(APP_ORIGIN + "/api/hosted/auth-config"),
    {
      NEXUS_HOSTED_AUTH_ENABLED: "true",
      NEXUS_SUPABASE_URL: "https://project-ref.supabase.co",
      NEXUS_SUPABASE_PUBLISHABLE_KEY: anonKey
    }
  );
  assert.equal(response.status, 200);
  assert.equal((await response.json()).publishable_key, anonKey);
});

test("hosted auth config is GET-only", async () => {
  const response = await worker.fetch(
    new Request(APP_ORIGIN + "/api/hosted/auth-config", { method: "POST" }),
    {}
  );
  assert.equal(response.status, 405);
});

test("hosted session and workspace bootstrap route to the Supabase Edge Function with user JWT and publishable key", async () => {
  const originalFetch = globalThis.fetch;
  const captured = [];
  globalThis.fetch = async (url, init) => {
    captured.push({ url: String(url), init });
    return new Response(JSON.stringify({ authenticated: true, user: { user_id: "verified-user" } }), {
      status: 200,
      headers: { "content-type": "application/json", "set-cookie": "upstream=must-not-leak" }
    });
  };
  const env = {
    NEXUS_HOSTED_AUTH_ENABLED: "true",
    NEXUS_SUPABASE_URL: "https://project-ref.supabase.co",
    NEXUS_SUPABASE_PUBLISHABLE_KEY: "sb_publishable_worker_key"
  };
  try {
    for (const path of ["/api/hosted/session", "/api/hosted/workspaces?limit=5"]) {
      const response = await worker.fetch(new Request(APP_ORIGIN + path, {
        headers: {
          authorization: "Bearer verified-user-jwt",
          apikey: "caller-controlled-key",
          cookie: "browser=session-cookie"
        }
      }), env);
      assert.equal(response.status, 200);
      assert.equal(response.headers.get("set-cookie"), null);
      assert.equal(response.headers.get("cache-control"), "private, no-store, max-age=0");
    }
    assert.equal(captured.length, 2);
    assert.equal(captured[0].url, "https://project-ref.supabase.co/functions/v1/nexus-api/api/hosted/session");
    assert.equal(captured[1].url, "https://project-ref.supabase.co/functions/v1/nexus-api/api/hosted/workspaces?limit=5");
    for (const item of captured) {
      const headers = new Headers(item.init.headers);
      assert.equal(item.init.method, "GET");
      assert.equal(headers.get("authorization"), "Bearer verified-user-jwt");
      assert.equal(headers.get("apikey"), "sb_publishable_worker_key");
      assert.equal(headers.get("cookie"), null);
    }
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("hosted bootstrap rejects missing bearer tokens, cross-origin requests, and non-GET methods", async () => {
  const originalFetch = globalThis.fetch;
  let called = false;
  globalThis.fetch = async () => {
    called = true;
    return new Response("{}");
  };
  const env = {
    NEXUS_HOSTED_AUTH_ENABLED: "true",
    NEXUS_SUPABASE_URL: "https://project-ref.supabase.co",
    NEXUS_SUPABASE_PUBLISHABLE_KEY: "sb_publishable_worker_key"
  };
  try {
    const missing = await worker.fetch(new Request(APP_ORIGIN + "/api/hosted/session"), env);
    const crossOrigin = await worker.fetch(new Request(APP_ORIGIN + "/api/hosted/session", {
      headers: { authorization: "Bearer user-jwt", origin: "https://attacker.example" }
    }), env);
    const mutation = await worker.fetch(new Request(APP_ORIGIN + "/api/hosted/session", {
      method: "POST",
      headers: { authorization: "Bearer user-jwt" }
    }), env);
    assert.equal(missing.status, 401);
    assert.equal(crossOrigin.status, 403);
    assert.equal(mutation.status, 405);
    assert.equal(called, false);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("hosted bootstrap fails closed when public Supabase configuration is unavailable", async () => {
  const response = await worker.fetch(
    new Request(APP_ORIGIN + "/api/hosted/workspaces", {
      headers: { authorization: "Bearer user-jwt" }
    }),
    {}
  );
  assert.equal(response.status, 503);
});

test("ordinary API proxy preserves path, query, method, and bearer token and disables caching", async () => {
  const originalFetch = globalThis.fetch;
  let captured;
  globalThis.fetch = async (request) => {
    captured = request;
    return new Response(JSON.stringify({ ok: true }), {
      status: 200,
      headers: {
        "content-type": "application/json",
        "set-cookie": "nexus_session=upstream-origin-only; HttpOnly"
      }
    });
  };
  try {
    const response = await worker.fetch(new Request(
      APP_ORIGIN + "/api/hosted/jobs?limit=5",
      { headers: {
        authorization: "Bearer example-token",
        cookie: "nexus_session=browser-origin-only"
      } }
    ), assetEnv());
    assert.equal(response.status, 200);
    assert.equal(captured.url, API_ORIGIN + "/api/hosted/jobs?limit=5");
    assert.equal(captured.headers.get("authorization"), "Bearer example-token");
    assert.equal(captured.headers.get("cookie"), null);
    assert.equal(response.headers.get("set-cookie"), null);
    assert.equal(response.headers.get("cache-control"), "private, no-store, max-age=0");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("YouTube and TikTok OAuth initiation use the separately configured OAuth API origin", async () => {
  const originalFetch = globalThis.fetch;
  const captured = [];
  globalThis.fetch = async (request) => {
    captured.push(request);
    return new Response(JSON.stringify({ authorization_url: "https://provider.example/auth" }), {
      status: 200,
      headers: { "content-type": "application/json" }
    });
  };
  try {
    for (const provider of ["youtube", "tiktok"]) {
      const response = await worker.fetch(new Request(
        APP_ORIGIN + "/api/hosted/workspaces/workspace-123/" + provider + "/connect",
        {
          method: "POST",
          headers: {
            origin: APP_ORIGIN,
            authorization: "Bearer example-token",
            "content-type": "application/json"
          },
          body: "{}"
        }
      ), assetEnv());
      assert.equal(response.status, 200);
    }
    assert.equal(captured.length, 2);
    assert.ok(captured.every((request) => request.url.startsWith(OAUTH_ORIGIN + "/api/")));
    assert.ok(captured.every((request) => request.headers.get("origin") === OAUTH_ORIGIN));
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("OAuth callback paths also use the OAuth API origin when proxied through the Worker", async () => {
  const originalFetch = globalThis.fetch;
  let captured;
  globalThis.fetch = async (request) => {
    captured = request;
    return new Response(null, { status: 303, headers: { location: APP_ORIGIN + "/signup?youtube=connected" } });
  };
  try {
    const response = await worker.fetch(new Request(
      APP_ORIGIN + "/api/hosted/youtube/callback?code=sample&state=sample"
    ), assetEnv());
    assert.equal(response.status, 303);
    assert.equal(captured.url, OAUTH_ORIGIN + "/api/hosted/youtube/callback?code=sample&state=sample");
    assert.equal(response.headers.get("location"), APP_ORIGIN + "/signup?youtube=connected");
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

test("cross-origin request is rejected before reaching the API", async () => {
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

test("missing primary or OAuth API origin fails closed", async () => {
  const noPrimary = await worker.fetch(
    new Request(APP_ORIGIN + "/api/health"),
    { ...assetEnv(), NEXUS_API_ORIGIN: undefined }
  );
  assert.equal(noPrimary.status, 503);

  const noOAuth = await worker.fetch(
    new Request(APP_ORIGIN + "/api/hosted/workspaces/workspace-123/youtube/connect", { method: "POST" }),
    { ...assetEnv(), NEXUS_OAUTH_API_ORIGIN: undefined }
  );
  assert.equal(noOAuth.status, 503);
});

test("non-HTTPS, path-bearing, and same-host API origins are rejected", async () => {
  for (const invalid of [
    "http://nexus-api-preview.example.net",
    "https://nexus-api-preview.example.net/private/path",
    APP_ORIGIN
  ]) {
    const response = await worker.fetch(
      new Request(APP_ORIGIN + "/api/health"),
      { ...assetEnv(), NEXUS_API_ORIGIN: invalid }
    );
    assert.equal(response.status, 503, invalid);
  }
});

test("edge health reports non-secret API and hosted auth configuration state", async () => {
  const response = await worker.fetch(
    new Request(APP_ORIGIN + "/_nexus/edge-health"),
    {
      ...assetEnv(),
      NEXUS_HOSTED_AUTH_ENABLED: "true",
      NEXUS_SUPABASE_URL: "https://project-ref.supabase.co",
      NEXUS_SUPABASE_PUBLISHABLE_KEY: "sb_publishable_example_public_key"
    }
  );
  const body = await response.json();
  assert.deepEqual(body, {
    status: "ok",
    platform: "cloudflare-workers",
    api_origin_configured: true,
    oauth_origin_configured: true,
    hosted_auth_enabled: true,
    supabase_url_configured: true,
    supabase_publishable_key_configured: true,
    supabase_auth_config_ready: true
  });
  assert.equal(JSON.stringify(body).includes("sb_publishable_example_public_key"), false);
  assert.equal(JSON.stringify(body).includes("project-ref"), false);
  assert.equal(response.headers.get("cache-control"), "no-store");
});

test("edge health reports missing hosted auth configuration without exposing values", async () => {
  const response = await worker.fetch(
    new Request(APP_ORIGIN + "/_nexus/edge-health"),
    assetEnv()
  );
  const body = await response.json();
  assert.equal(body.hosted_auth_enabled, false);
  assert.equal(body.supabase_url_configured, false);
  assert.equal(body.supabase_publishable_key_configured, false);
  assert.equal(body.supabase_auth_config_ready, false);
});


test("generated static headers disable browser caching for root and HTML shells", async () => {
  const fs = await import("node:fs/promises");
  const headers = await fs.readFile("dist/cloudflare/_headers", "utf8");
  assert.match(headers, /^\/\n  Cache-Control: no-store\n/m);
  assert.match(headers, /^\/\*\.html\n  Cache-Control: no-store\n/m);
});


test("Wrangler deploy config owns the deterministic static asset build hook", async () => {
  const fs = await import("node:fs/promises");
  const config = JSON.parse(await fs.readFile("wrangler.jsonc", "utf8"));
  assert.equal(config.main, "cloudflare/worker.js");
  assert.equal(config.build, undefined);
  assert.equal(config.assets.directory, "./dist/cloudflare");
  assert.equal(config.workers_dev, false);
  assert.equal(config.vars?.NEXUS_API_ORIGIN, undefined);
  assert.equal(config.vars?.NEXUS_OAUTH_API_ORIGIN, undefined);
});


test("local Cloudflare Preview script builds assets before invoking Wrangler", async () => {
  const fs = await import("node:fs/promises");
  const packageJson = JSON.parse(await fs.readFile("package.json", "utf8"));
  assert.equal(
    packageJson.scripts["preview:cloudflare"],
    "npm run build:cloudflare && npx wrangler preview"
  );
});
