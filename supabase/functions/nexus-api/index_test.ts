import { createNexusApiHandler } from "./index.ts";

function assert(condition: unknown, message: string): asserts condition {
  if (!condition) throw new Error(message);
}

const userId = "5b8f0d7e-2c44-4f7c-9d6f-2f9a3a8b6c10";
const validClaims = {
  iss: "https://example.supabase.co/auth/v1",
  aud: "authenticated",
};
function makeUserJwt(claims: Record<string, unknown> = {}) {
  return "e30." + btoa(JSON.stringify({ ...validClaims, sub: userId, role: "authenticated", ...claims })) + ".signature";
}
const userJwt = makeUserJwt();
const env = {
  get(name: string) {
    return ({
      SUPABASE_URL: "https://example.supabase.co",
      SUPABASE_PUBLISHABLE_KEY: "sb_publishable_test-key",
    } as Record<string, string>)[name];
  },
};

Deno.test("project config rejects secret and legacy service-role keys before any upstream call", async () => {
  for (const key of [
    "sb_secret_not-public",
    "e30." + btoa(JSON.stringify({ role: "service_role" })) + ".signature",
  ]) {
    let calls = 0;
    const unsafeEnv = {
      get(name: string) {
        return ({
          SUPABASE_URL: "https://example.supabase.co",
          SUPABASE_ANON_KEY: key,
        } as Record<string, string>)[name];
      },
    };
    const handler = createNexusApiHandler({
      env: unsafeEnv,
      fetchImpl: async () => {
        calls += 1;
        return Response.json({});
      },
    });
    const response = await handler(new Request("https://nexus.example/nexus-api/api/hosted/session", {
      headers: { authorization: "Bearer " + userJwt },
    }));
    assert(response.status === 503, "secret/service-role keys must fail configuration");
    assert(calls === 0, "unsafe key must never reach Supabase");
  }
});

Deno.test("URL-safe unpadded legacy anon JWT remains accepted but service-role JWT does not", async () => {
  let encoded = "";
  for (let index = 0; index < 128; index += 1) {
    encoded = btoa(JSON.stringify({ role: "anon", padding: "x".repeat(index) }));
    if (/[+/]/.test(encoded)) break;
  }
  assert(/[+/]/.test(encoded), "fixture must exercise base64url character normalization");
  const payload = encoded.replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
  const anonKey = "e30." + payload + ".signature";
  const legacyEnv = {
    get(name: string) {
      return ({
        SUPABASE_URL: "https://example.supabase.co",
        SUPABASE_ANON_KEY: anonKey,
      } as Record<string, string>)[name];
    },
  };
  const handler = createNexusApiHandler({
    env: legacyEnv,
    fetchImpl: async (input, init) => {
      const url = String(input);
      if (url.endsWith("/auth/v1/user")) {
        assert(new Headers(init?.headers).get("apikey") === anonKey, "only the anon JWT is forwarded as apikey");
        return Response.json({ id: userId });
      }
      return Response.json(false);
    },
  });
  const response = await handler(new Request("https://nexus.example/nexus-api/api/hosted/session", {
    headers: { authorization: "Bearer " + userJwt },
  }));
  assert(response.status === 200, "legacy anon key compatibility should remain");
});

Deno.test("session requires a bearer token", async () => {
  let calls = 0;
  const handler = createNexusApiHandler({
    env,
    fetchImpl: async () => {
      calls += 1;
      return Response.json({});
    },
  });
  const response = await handler(new Request("https://nexus.example/nexus-api/api/hosted/session"));
  assert(response.status === 401, "missing token must be rejected");
  assert(calls === 0, "missing token must not call Supabase");
});

Deno.test("session returns only the verified Supabase identity", async () => {
  const handler = createNexusApiHandler({
    env,
    fetchImpl: async (input, init) => {
      const url = String(input);
      const headers = new Headers(init?.headers);
      assert(headers.get("authorization") === "Bearer " + userJwt, "user JWT must be forwarded");
      assert(headers.get("apikey") === "sb_publishable_test-key", "publishable key belongs in apikey");
      if (url.endsWith("/auth/v1/user")) {
        return Response.json({ id: userId, email: "member@example.test", user_metadata: { unsafe: true } });
      }
      assert(url.endsWith("/rest/v1/rpc/is_account_deletion_tombstoned"), "account deletion state must be checked");
      return Response.json(false);
    },
  });
  const response = await handler(new Request("https://nexus.example/nexus-api/api/hosted/session", {
    headers: { authorization: "Bearer " + userJwt },
  }));
  const body = await response.json();
  assert(response.status === 200, "valid session should succeed");
  assert(body.authenticated === true, "session should be authenticated");
  assert(body.user.user_id === userId, "user id must come from Supabase Auth");
  assert(body.user.role === "authenticated", "role must be fixed by the server");
  assert(!("user_metadata" in body.user), "untrusted metadata must not be copied");
});

Deno.test("session preserves only well-formed AMR claims after Auth validates the token", async () => {
  const payload = btoa(JSON.stringify({
    ...validClaims,
    sub: userId,
    role: "authenticated",
    amr: [
      { method: "password", timestamp: 1796860800 },
      { method: "malformed", timestamp: "not-a-number" },
      { method: "x".repeat(65), timestamp: 1796860800 },
    ],
  }));
  const handler = createNexusApiHandler({
    env,
    fetchImpl: async (input) => {
      const url = String(input);
      if (url.endsWith("/auth/v1/user")) return Response.json({ id: userId });
      if (url.endsWith("/rest/v1/rpc/is_account_deletion_tombstoned")) return Response.json(false);
      throw new Error("unexpected request");
    },
  });
  const response = await handler(new Request("https://nexus.example/nexus-api/api/hosted/session", {
    headers: { authorization: "Bearer e30." + payload + ".signature" },
  }));
  const body = await response.json();
  assert(response.status === 200, "verified session should succeed");
  assert(body.user.amr.length === 1, "only well-formed AMR entries should be retained");
  assert(body.user.amr[0].method === "password", "verified authentication method should be preserved");
});

Deno.test("verified service-role JWT is rejected even if Auth lookup returns a user", async () => {
  const elevatedJwt = makeUserJwt({ role: "service_role" });
  let tombstoneCalls = 0;
  const handler = createNexusApiHandler({
    env,
    fetchImpl: async (input) => {
      const url = String(input);
      if (url.endsWith("/auth/v1/user")) return Response.json({ id: userId });
      if (url.endsWith("/rest/v1/rpc/is_account_deletion_tombstoned")) tombstoneCalls += 1;
      return Response.json(false);
    },
  });
  const response = await handler(new Request("https://nexus.example/nexus-api/api/hosted/session", {
    headers: { authorization: "Bearer " + elevatedJwt },
  }));
  assert(response.status === 401, "elevated JWT role must not be downgraded to authenticated");
  assert(tombstoneCalls === 0, "elevated JWT must be rejected before account or workspace reads");
});

Deno.test("JWT subject, role, issuer, and audience must match the Auth-verified project", async () => {
  const invalidTokens = [
    makeUserJwt({ sub: "00000000-0000-0000-0000-000000000000" }),
    makeUserJwt({ role: "anon" }),
    makeUserJwt({ role: "service_role" }),
    makeUserJwt({ iss: "https://other-project.supabase.co/auth/v1" }),
    makeUserJwt({ aud: "anon" }),
    makeUserJwt({ aud: ["anon", "service_role"] }),
  ];
  for (const token of invalidTokens) {
    let tombstoneCalls = 0;
    const handler = createNexusApiHandler({
      env,
      fetchImpl: async (input) => {
        const url = String(input);
        if (url.endsWith("/auth/v1/user")) return Response.json({ id: userId });
        if (url.endsWith("/rest/v1/rpc/is_account_deletion_tombstoned")) tombstoneCalls += 1;
        return Response.json(false);
      },
    });
    const response = await handler(new Request("https://nexus.example/nexus-api/api/hosted/session", {
      headers: { authorization: "Bearer " + token },
    }));
    assert(response.status === 401, "subject mismatch or non-authenticated role must be rejected");
    assert(tombstoneCalls === 0, "invalid identity claims must be rejected before account checks");
  }
});

Deno.test("account status verification failure fails closed", async () => {
  const handler = createNexusApiHandler({
    env,
    fetchImpl: async (input) => {
      const url = String(input);
      if (url.endsWith("/auth/v1/user")) return Response.json({ id: userId });
      return new Response("unavailable", { status: 503 });
    },
  });
  const response = await handler(new Request("https://nexus.example/nexus-api/api/hosted/session", {
    headers: { authorization: "Bearer " + userJwt },
  }));
  assert(response.status === 503, "account status uncertainty must fail closed");
});

Deno.test("workspace list scopes membership lookup to the verified user and preserves response shape", async () => {
  const requested: Array<{ url: URL; headers: Headers }> = [];
  const handler = createNexusApiHandler({
    env,
    fetchImpl: async (input, init) => {
      const url = new URL(String(input));
      const headers = new Headers(init?.headers);
      if (url.pathname.endsWith("/auth/v1/user")) {
        return Response.json({ id: userId, email: "member@example.test" });
      }
      if (url.pathname.endsWith("/rest/v1/rpc/is_account_deletion_tombstoned")) {
        return Response.json(false);
      }
      requested.push({ url, headers });
      if (url.pathname.endsWith("/rest/v1/workspaces")) {
        return Response.json([{
          workspace_id: "wsp_12345678-1234-1234-1234-123456789abc",
          workspace_name: "Studio",
          owner_id: userId,
          created_at: "2026-12-10T00:00:00Z",
        }]);
      }
      return Response.json([{
        workspace_id: "wsp_12345678-1234-1234-1234-123456789abc",
        role: "owner",
      }]);
    },
  });
  const response = await handler(new Request(
    "https://nexus.example/nexus-api/api/hosted/workspaces?user_id=00000000-0000-0000-0000-000000000000",
    { headers: { authorization: "Bearer " + userJwt } },
  ));
  const body = await response.json();
  assert(response.status === 200, "workspace list should succeed");
  assert(body.items.length === 1, "one visible workspace should be returned");
  assert(body.items[0].member_role === "owner", "member role should be joined");
  const membershipRequest = requested.find((item) => item.url.pathname.endsWith("/rest/v1/workspace_members"));
  assert(membershipRequest, "membership lookup must occur");
  assert(membershipRequest.url.searchParams.get("user_id") === "eq." + userId, "caller-supplied user id must be ignored");
  assert(membershipRequest.headers.get("authorization") === "Bearer " + userJwt, "RLS-scoped user JWT must reach PostgREST");
});


Deno.test("account deletion tombstone blocks session and workspace bootstrap", async () => {
  for (const path of ["/api/hosted/session", "/api/hosted/workspaces"]) {
    let workspaceReads = 0;
    const handler = createNexusApiHandler({
      env,
      fetchImpl: async (input) => {
        const url = String(input);
        if (url.endsWith("/auth/v1/user")) return Response.json({ id: userId });
        if (url.endsWith("/rest/v1/rpc/is_account_deletion_tombstoned")) return Response.json(true);
        if (url.includes("/rest/v1/workspaces") || url.includes("/rest/v1/workspace_members")) {
          workspaceReads += 1;
        }
        throw new Error("workspace reads must not run for tombstoned accounts");
      },
    });
    const response = await handler(new Request("https://nexus.example/nexus-api" + path, {
      headers: { authorization: "Bearer " + userJwt },
    }));
    const body = await response.json();
    assert(response.status === 401, "tombstoned account must be rejected for " + path);
    assert(body.detail === "This account is no longer active", "deletion response must match existing API");
    assert(workspaceReads === 0, "tombstoned account must not trigger workspace reads");
  }
});

Deno.test("unknown routes and non-GET methods fail closed", async () => {
  const handler = createNexusApiHandler({ env, fetchImpl: async () => Response.json({ id: userId }) });
  const unknown = await handler(new Request("https://nexus.example/nexus-api/api/hosted/admin"));
  const mutation = await handler(new Request("https://nexus.example/nexus-api/api/hosted/session", { method: "POST" }));
  assert(unknown.status === 404, "unknown routes must not be handled");
  assert(mutation.status === 405, "unimplemented methods must not be handled");
});
