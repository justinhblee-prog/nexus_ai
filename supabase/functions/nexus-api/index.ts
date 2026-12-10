type Env = { get(name: string): string | undefined };

type HandlerDeps = {
  env: Env;
  fetchImpl?: typeof fetch;
};

const JSON_HEADERS = {
  "content-type": "application/json; charset=utf-8",
  "cache-control": "no-store",
  "x-content-type-options": "nosniff",
};

function json(status: number, body: Record<string, unknown>): Response {
  return new Response(JSON.stringify(body), { status, headers: JSON_HEADERS });
}

function publishableKey(env: Env): string | null {
  const named = env.get("SUPABASE_PUBLISHABLE_KEYS");
  if (named) {
    try {
      const parsed = JSON.parse(named) as Record<string, unknown>;
      if (typeof parsed.default === "string" && parsed.default.trim()) {
        return parsed.default.trim();
      }
    } catch {
      return null;
    }
  }
  const direct = env.get("SUPABASE_PUBLISHABLE_KEY") || env.get("SUPABASE_ANON_KEY");
  return direct?.trim() || null;
}

function isSafePublishableKey(value: string): boolean {
  const key = value.trim();
  if (key.startsWith("sb_publishable_")) {
    return key.length > "sb_publishable_".length;
  }
  if (key.startsWith("sb_secret_")) return false;

  // Legacy JWT keys are accepted only when their signed public role is anon.
  // In particular, never accept a legacy service_role JWT through the fallback
  // SUPABASE_ANON_KEY variable merely because it is syntactically a JWT.
  const parts = key.split(".");
  if (parts.length !== 3 || !parts[1]) return false;
  try {
    const payload = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    const claims = JSON.parse(atob(payload.padEnd(Math.ceil(payload.length / 4) * 4, "=")));
    return claims !== null && typeof claims === "object" && claims.role === "anon";
  } catch {
    return false;
  }
}

function projectConfig(env: Env): { url: string; key: string } | null {
  const rawUrl = env.get("SUPABASE_URL")?.trim() || "";
  const key = publishableKey(env);
  try {
    const parsed = new URL(rawUrl);
    if (
      parsed.protocol !== "https:" ||
      !parsed.hostname ||
      parsed.username ||
      parsed.password ||
      (parsed.pathname !== "/" && parsed.pathname !== "") ||
      parsed.search ||
      parsed.hash ||
      !key ||
      !isSafePublishableKey(key)
    ) return null;
    return { url: parsed.origin, key };
  } catch {
    return null;
  }
}

function routePath(pathname: string): string {
  // Supabase Edge Functions receive the function-name prefix in the path.
  const prefix = "/nexus-api";
  return pathname.startsWith(prefix + "/") ? pathname.slice(prefix.length) : pathname;
}

async function verifiedUser(
  request: Request,
  config: { url: string; key: string },
  fetchImpl: typeof fetch,
): Promise<{ user_id: string; email: string | null; role: "authenticated" } | Response> {
  const authorization = request.headers.get("authorization") || "";
  if (!/^Bearer\s+\S+$/i.test(authorization)) {
    return json(401, { detail: "Valid Supabase bearer token required" });
  }

  let response: Response;
  try {
    response = await fetchImpl(config.url + "/auth/v1/user", {
      method: "GET",
      headers: { apikey: config.key, authorization },
    });
  } catch {
    return json(502, { detail: "Supabase identity verification is temporarily unavailable" });
  }

  if (!response.ok) {
    return response.status === 401 || response.status === 403
      ? json(401, { detail: "Valid Supabase bearer token required" })
      : json(502, { detail: "Supabase identity verification is temporarily unavailable" });
  }

  let user: { id?: unknown; email?: unknown };
  try {
    user = await response.json();
  } catch {
    return json(502, { detail: "Supabase identity response was invalid" });
  }
  if (typeof user.id !== "string" || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(user.id)) {
    return json(401, { detail: "Valid Supabase bearer token required" });
  }
  const verifiedUser = {
    user_id: user.id,
    email: typeof user.email === "string" ? user.email : null,
    role: "authenticated" as const,
  };

  let claims: Record<string, unknown>;
  try {
    const token = authorization.replace(/^Bearer\s+/i, "");
    const payload = token.split(".")[1];
    if (!payload) throw new Error("JWT payload is missing");
    const normalized = payload.replace(/-/g, "+").replace(/_/g, "/");
    claims = JSON.parse(atob(normalized.padEnd(Math.ceil(normalized.length / 4) * 4, "=")));
  } catch {
    return json(401, { detail: "Valid Supabase bearer token required" });
  }
  // Auth /user validates the token signature and expiry. Also enforce the
  // same project issuer and authenticated audience as the FastAPI verifier,
  // then bind the subject to the Auth-verified identity.
  const expectedIssuer = config.url + "/auth/v1";
  const audience = claims.aud;
  const audienceMatches = Array.isArray(audience)
    ? audience.includes("authenticated")
    : audience === "authenticated";
  if (
    claims.sub !== user.id ||
    claims.role !== "authenticated" ||
    claims.iss !== expectedIssuer ||
    !audienceMatches
  ) {
    return json(401, { detail: "Valid Supabase bearer token required" });
  }
  if (Array.isArray(claims.amr)) {
    const amr = claims.amr.flatMap((entry: unknown) => {
      if (!entry || typeof entry !== "object") return [];
      const value = entry as Record<string, unknown>;
      if (
        typeof value.method !== "string" ||
        value.method.length < 1 ||
        value.method.length > 64 ||
        typeof value.timestamp !== "number" ||
        !Number.isFinite(value.timestamp)
      ) return [];
      return [{ method: value.method, timestamp: Math.trunc(value.timestamp) }];
    });
    if (amr.length) Object.assign(verifiedUser, { amr });
  }

  return verifiedUser;
}

async function accountTombstoneResponse(
  config: { url: string; key: string },
  authorization: string,
  fetchImpl: typeof fetch,
): Promise<Response | null> {
  let response: Response;
  try {
    response = await fetchImpl(config.url + "/rest/v1/rpc/is_account_deletion_tombstoned", {
      method: "POST",
      headers: {
        apikey: config.key,
        authorization,
        "content-type": "application/json",
        accept: "application/json",
      },
      body: "{}",
    });
  } catch {
    return json(503, { detail: "Account status could not be verified safely" });
  }
  if (!response.ok) {
    return json(503, { detail: "Account status could not be verified safely" });
  }
  try {
    const tombstoned = await response.json();
    if (typeof tombstoned !== "boolean") {
      return json(503, { detail: "Account status could not be verified safely" });
    }
    return tombstoned
      ? json(401, { detail: "This account is no longer active" })
      : null;
  } catch {
    return json(503, { detail: "Account status could not be verified safely" });
  }
}

async function getWorkspaceList(
  config: { url: string; key: string },
  authorization: string,
  userId: string,
  fetchImpl: typeof fetch,
): Promise<Response> {
  const headers = { apikey: config.key, authorization, accept: "application/json" };
  const workspacesUrl = new URL(config.url + "/rest/v1/workspaces");
  workspacesUrl.searchParams.set("select", "workspace_id,workspace_name,owner_id,created_at");
  workspacesUrl.searchParams.set("order", "created_at.asc");

  const membershipsUrl = new URL(config.url + "/rest/v1/workspace_members");
  membershipsUrl.searchParams.set("select", "workspace_id,role");
  membershipsUrl.searchParams.set("user_id", "eq." + userId);

  let workspacesResponse: Response;
  let membershipsResponse: Response;
  try {
    [workspacesResponse, membershipsResponse] = await Promise.all([
      fetchImpl(workspacesUrl, { method: "GET", headers }),
      fetchImpl(membershipsUrl, { method: "GET", headers }),
    ]);
  } catch {
    return json(502, { detail: "Workspace lookup is temporarily unavailable" });
  }

  for (const response of [workspacesResponse, membershipsResponse]) {
    if (!response.ok) {
      const status = response.status >= 400 && response.status < 500 ? response.status : 502;
      return json(status, { detail: "Workspace lookup failed" });
    }
  }

  try {
    const [items, memberships] = await Promise.all([
      workspacesResponse.json() as Promise<Array<Record<string, unknown>>>,
      membershipsResponse.json() as Promise<Array<Record<string, unknown>>>,
    ]);
    if (!Array.isArray(items) || !Array.isArray(memberships)) {
      return json(502, { detail: "Workspace response was invalid" });
    }
    const roles = new Map<string, string>();
    for (const membership of memberships) {
      if (typeof membership.workspace_id === "string" && typeof membership.role === "string") {
        roles.set(membership.workspace_id, membership.role);
      }
    }
    return json(200, {
      items: items.map((item) => ({
        ...item,
        member_role: typeof item.workspace_id === "string"
          ? roles.get(item.workspace_id) ?? null
          : null,
      })),
    });
  } catch {
    return json(502, { detail: "Workspace response was invalid" });
  }
}

export function createNexusApiHandler({ env, fetchImpl = fetch }: HandlerDeps) {
  return async (request: Request): Promise<Response> => {
    const path = routePath(new URL(request.url).pathname);
    if (request.method !== "GET") {
      return json(405, { detail: "Method not allowed" });
    }
    if (path !== "/api/hosted/session" && path !== "/api/hosted/workspaces") {
      return json(404, { detail: "Route not found" });
    }

    const config = projectConfig(env);
    if (!config) {
      return json(503, { detail: "Hosted Supabase API configuration is unavailable" });
    }

    const user = await verifiedUser(request, config, fetchImpl);
    if (user instanceof Response) return user;

    const inactive = await accountTombstoneResponse(
      config,
      request.headers.get("authorization") || "",
      fetchImpl,
    );
    if (inactive) return inactive;

    if (path === "/api/hosted/session") {
      return json(200, { authenticated: true, user });
    }
    return getWorkspaceList(
      config,
      request.headers.get("authorization") || "",
      user.user_id,
      fetchImpl,
    );
  };
}

if (import.meta.main) {
  Deno.serve(createNexusApiHandler({
    env: { get: (name) => Deno.env.get(name) },
  }));
}
