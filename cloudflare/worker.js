const API_PATHS = ["/api", "/output", "/docs", "/openapi.json", "/redoc"];
const OAUTH_PROXY_PATTERNS = [
  /^\/api\/hosted\/workspaces\/[^/]+\/(?:youtube|tiktok)\/connect$/,
  /^\/api\/hosted\/(?:youtube|tiktok)\/callback$/
];

function isApiRequest(pathname) {
  return API_PATHS.some((prefix) => pathname === prefix || pathname.startsWith(prefix + "/"));
}

function isOAuthProxyRequest(pathname) {
  return OAUTH_PROXY_PATTERNS.some((pattern) => pattern.test(pathname));
}

function apiOriginFromEnv(value, requestUrl) {
  if (typeof value !== "string" || !value.trim()) return null;
  let parsed;
  try {
    parsed = new URL(value.trim());
  } catch {
    return null;
  }
  if (
    parsed.protocol !== "https:" ||
    parsed.username ||
    parsed.password ||
    !parsed.hostname ||
    (parsed.pathname !== "/" && parsed.pathname !== "") ||
    parsed.search ||
    parsed.hash ||
    parsed.host === requestUrl.host
  ) {
    return null;
  }
  return parsed;
}

function jsonError(status, detail) {
  return new Response(JSON.stringify({ detail }), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
      "x-content-type-options": "nosniff"
    }
  });
}


function isSafeSupabasePublishableKey(value) {
  if (typeof value !== "string" || !value.trim()) return false;
  const key = value.trim();
  if (key.startsWith("sb_publishable_")) return key.length > "sb_publishable_".length;
  if (key.startsWith("sb_secret_")) return false;
  // Backward compatibility for legacy Supabase anon JWTs only.
  const parts = key.split(".");
  if (parts.length !== 3) return false;
  try {
    const payload = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    const padded = payload.padEnd(Math.ceil(payload.length / 4) * 4, "=");
    const claims = JSON.parse(atob(padded));
    return claims && claims.role === "anon";
  } catch {
    return false;
  }
}

function publicSupabaseAuthConfig(env) {
  const authEnabled = typeof env.NEXUS_HOSTED_AUTH_ENABLED === "string"
    && ["1", "true", "yes", "on"].includes(env.NEXUS_HOSTED_AUTH_ENABLED.trim().toLowerCase());
  if (!authEnabled) {
    return jsonError(503, "Supabase public authentication configuration is unavailable.");
  }
  const rawUrl = typeof env.NEXUS_SUPABASE_URL === "string" ? env.NEXUS_SUPABASE_URL.trim() : "";
  const publishableKey = typeof env.NEXUS_SUPABASE_PUBLISHABLE_KEY === "string"
    ? env.NEXUS_SUPABASE_PUBLISHABLE_KEY.trim()
    : "";
  let projectUrl;
  try {
    projectUrl = new URL(rawUrl);
  } catch {
    return jsonError(503, "Supabase public authentication configuration is unavailable.");
  }
  if (
    projectUrl.protocol !== "https:" ||
    !projectUrl.hostname ||
    projectUrl.username ||
    projectUrl.password ||
    (projectUrl.pathname !== "/" && projectUrl.pathname !== "") ||
    projectUrl.search ||
    projectUrl.hash ||
    !isSafeSupabasePublishableKey(publishableKey)
  ) {
    return jsonError(503, "Supabase public authentication configuration is unavailable.");
  }
  return new Response(JSON.stringify({
    supabase_url: projectUrl.origin,
    publishable_key: publishableKey
  }), {
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
      "x-content-type-options": "nosniff"
    }
  });
}

async function proxyHostedBootstrapRequest(request, env) {
  const incoming = new URL(request.url);
  if (request.method !== "GET") return jsonError(405, "Method not allowed.");
  const browserOrigin = request.headers.get("origin");
  if (browserOrigin && browserOrigin !== incoming.origin) {
    return jsonError(403, "Cross-origin request rejected.");
  }

  const authorization = request.headers.get("authorization") || "";
  if (!/^Bearer\s+\S+$/i.test(authorization)) {
    return jsonError(401, "Valid Supabase bearer token required");
  }

  const configResponse = publicSupabaseAuthConfig(env);
  if (!configResponse.ok) return configResponse;

  const rawUrl = env.NEXUS_SUPABASE_URL.trim();
  const projectUrl = new URL(rawUrl);
  const upstreamUrl = new URL(
    "/functions/v1/nexus-api" + incoming.pathname + incoming.search,
    projectUrl.origin
  );
  const headers = new Headers({
    authorization,
    apikey: env.NEXUS_SUPABASE_PUBLISHABLE_KEY.trim(),
    accept: "application/json"
  });

  let upstreamResponse;
  try {
    upstreamResponse = await fetch(upstreamUrl.toString(), {
      method: "GET",
      headers,
      redirect: "manual"
    });
  } catch {
    return jsonError(502, "Supabase hosted API is unavailable.");
  }

  const responseHeaders = new Headers(upstreamResponse.headers);
  responseHeaders.delete("set-cookie");
  responseHeaders.set("cache-control", "private, no-store, max-age=0");
  responseHeaders.set("pragma", "no-cache");
  responseHeaders.set("x-content-type-options", "nosniff");
  return new Response(upstreamResponse.body, {
    status: upstreamResponse.status,
    statusText: upstreamResponse.statusText,
    headers: responseHeaders
  });
}

async function proxyApiRequest(request, env) {
  const incoming = new URL(request.url);
  const oauthRequest = isOAuthProxyRequest(incoming.pathname);
  const configuredOrigin = oauthRequest ? env.NEXUS_OAUTH_API_ORIGIN : env.NEXUS_API_ORIGIN;
  const apiOrigin = apiOriginFromEnv(configuredOrigin, incoming);
  if (!apiOrigin) {
    const label = oauthRequest ? "NEXUS OAuth API origin" : "NEXUS API origin";
    return jsonError(503, label + " is not configured as a valid HTTPS origin.");
  }

  // Enforce same-origin browser requests at the edge before rewriting Origin
  // to the selected upstream. The FastAPI origin guard then sees a same-origin
  // request, while cross-site requests are rejected here.
  const browserOrigin = request.headers.get("origin");
  if (browserOrigin && browserOrigin !== incoming.origin) {
    return jsonError(403, "Cross-origin request rejected.");
  }

  const upstreamUrl = new URL(incoming.pathname + incoming.search, apiOrigin);
  const upstreamRequest = new Request(upstreamUrl.toString(), request);
  const headers = new Headers(upstreamRequest.headers);
  // Hosted auth uses Supabase bearer tokens, not upstream-origin cookies. Do not
  // forward browser cookies across origins or let the upstream set cookies on
  // the Cloudflare browser origin.
  headers.delete("cookie");
  if (browserOrigin) headers.set("origin", apiOrigin.origin);
  const forwardedRequest = new Request(upstreamRequest, { headers });

  let upstreamResponse;
  try {
    upstreamResponse = await fetch(forwardedRequest, { redirect: "manual" });
  } catch {
    return jsonError(502, "NEXUS API upstream is unavailable.");
  }

  const responseHeaders = new Headers(upstreamResponse.headers);
  responseHeaders.delete("set-cookie");
  responseHeaders.set("cache-control", "private, no-store, max-age=0");
  responseHeaders.set("pragma", "no-cache");
  responseHeaders.set("x-content-type-options", "nosniff");
  return new Response(upstreamResponse.body, {
    status: upstreamResponse.status,
    statusText: upstreamResponse.statusText,
    headers: responseHeaders
  });
}

async function serveAsset(request, env, pathname) {
  if (!env.ASSETS || typeof env.ASSETS.fetch !== "function") {
    return jsonError(503, "Cloudflare static asset binding is unavailable.");
  }

  const assetUrl = new URL(request.url);
  if (pathname === "/") assetUrl.pathname = "/workspace.html";
  else if (pathname === "/signup" || pathname === "/login") assetUrl.pathname = "/signup.html";

  const assetRequest = new Request(assetUrl.toString(), request);
  const response = await env.ASSETS.fetch(assetRequest);
  if (response.status === 404) return response;

  const headers = new Headers(response.headers);
  if (assetUrl.pathname.endsWith(".html")) {
    headers.set("cache-control", "no-store");
  } else if (/\.(?:js|css)$/.test(assetUrl.pathname)) {
    headers.set("cache-control", "public, max-age=300, must-revalidate");
  }
  headers.set("x-content-type-options", "nosniff");
  return new Response(response.body, {
    status: response.status,
    statusText: response.statusText,
    headers
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/_nexus/edge-health") {
      const hostedAuthEnabled = typeof env.NEXUS_HOSTED_AUTH_ENABLED === "string"
        && ["1", "true", "yes", "on"].includes(env.NEXUS_HOSTED_AUTH_ENABLED.trim().toLowerCase());
      const supabaseUrlConfigured = typeof env.NEXUS_SUPABASE_URL === "string"
        && env.NEXUS_SUPABASE_URL.trim().length > 0;
      const publishableKeyConfigured = typeof env.NEXUS_SUPABASE_PUBLISHABLE_KEY === "string"
        && env.NEXUS_SUPABASE_PUBLISHABLE_KEY.trim().length > 0;
      const authConfigReady = hostedAuthEnabled
        && supabaseUrlConfigured
        && publishableKeyConfigured
        && publicSupabaseAuthConfig(env).status === 200;
      return new Response(JSON.stringify({
        status: "ok",
        platform: "cloudflare-workers",
        api_origin_configured: Boolean(env.NEXUS_API_ORIGIN),
        oauth_origin_configured: Boolean(env.NEXUS_OAUTH_API_ORIGIN),
        hosted_auth_enabled: hostedAuthEnabled,
        supabase_url_configured: supabaseUrlConfigured,
        supabase_publishable_key_configured: publishableKeyConfigured,
        supabase_auth_config_ready: authConfigReady
      }), {
        headers: {
          "content-type": "application/json; charset=utf-8",
          "cache-control": "no-store",
          "x-content-type-options": "nosniff"
        }
      });
    }

    if (url.pathname === "/api/hosted/auth-config") {
      if (request.method !== "GET") return jsonError(405, "Method not allowed.");
      return publicSupabaseAuthConfig(env);
    }

    if (
      url.pathname === "/api/hosted/session" ||
      url.pathname === "/api/hosted/workspaces"
    ) {
      return proxyHostedBootstrapRequest(request, env);
    }

    if (isApiRequest(url.pathname)) return proxyApiRequest(request, env);
    return serveAsset(request, env, url.pathname);
  }
};
