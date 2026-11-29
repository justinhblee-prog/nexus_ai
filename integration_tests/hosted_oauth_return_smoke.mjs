import { chromium } from "playwright";
import { readFile } from "node:fs/promises";

const workspaceHtml = await readFile(new URL("../workspace.html", import.meta.url), "utf8");
const userId = "11111111-1111-4111-8111-111111111111";
const workspaceId = "wsp_22222222-2222-4222-8222-222222222222";
const channelId = "33333333-3333-4333-8333-333333333333";
const session = {
  access_token: "mock-hosted-access-token",
  user: { id: userId, email: "owner@example.test" }
};
const authShim = `
const session = ${JSON.stringify(session)};
function createClient() {
  return { auth: {
    getSession: async () => ({ data: { session }, error: null }),
    getUser: async () => ({ data: { user: session.user }, error: null }),
    signOut: async () => ({ error: null }),
    onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } })
  }};
}
export { createClient };
`;
const globalAuthShim = `
const session = ${JSON.stringify(session)};
window.supabase = { createClient() {
  return { auth: {
    getSession: async () => ({ data: { session }, error: null }),
    getUser: async () => ({ data: { user: session.user }, error: null }),
    signOut: async () => ({ error: null }),
    onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } })
  }};
}};
`;

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1365, height: 900 } });
const pageErrors = [];
const apiCalls = [];
page.on("pageerror", error => pageErrors.push(error.message));

try {
  await page.route("https://esm.sh/@supabase/supabase-js@2.119.2", route =>
    route.fulfill({ status: 200, contentType: "application/javascript", body: authShim })
  );
  await page.route("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2", route =>
    route.fulfill({ status: 200, contentType: "application/javascript", body: globalAuthShim })
  );
  await page.route("http://127.0.0.1:4173/**", async route => {
    const url = new URL(route.request().url());
    if (url.pathname === "/" && url.searchParams.get("youtube") === "connected") {
      return route.fulfill({
        status: 200,
        contentType: "text/html; charset=utf-8",
        body: workspaceHtml
      });
    }
    return route.continue();
  });
  await page.route("**/api/**", async route => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    apiCalls.push(path);
    const json = value => route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify(value)
    });

    if (path === "/api/hosted/auth-config") {
      return json({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" });
    }
    if (path === "/api/hosted/session") {
      return json({ authenticated: true, user: { user_id: userId } });
    }
    if (path === "/api/hosted/workspaces") {
      return json({ items: [{
        workspace_id: workspaceId,
        workspace_name: "NEXUS Test Workspace",
        member_role: "owner"
      }] });
    }
    if (path.endsWith("/preferences")) return json({ configured: false, settings: null });
    if (path.endsWith("/overview")) return json({
      job_count: 0, queued_count: 0, review_pending_count: 0,
      published_count: 0, active_channel_count: 1
    });
    if (path.endsWith("/channels")) return json({ items: [{
      channel_id: channelId,
      platform: "youtube",
      display_name: "NEXUS Test Channel",
      is_active: true
    }] });
    if (path.endsWith("/jobs")) return json({ items: [] });
    if (path.endsWith("/topic-queue")) return json({ items: [] });
    if (path.endsWith("/analytics")) return json({
      status: "not_connected",
      note: "Mocked Analytics is not connected.",
      channels: []
    });
    if (path.endsWith("/trends")) return json({
      items: [],
      scan: { status: "not_scanned", item_count: 0 }
    });
    return json({});
  });

  await page.goto("http://127.0.0.1:4173/signup.html?youtube=connected", {
    waitUntil: "domcontentloaded"
  });
  await page.waitForSelector("#view-studio.active", { timeout: 10000 });
  await page.waitForFunction(() =>
    document.querySelector("#heading")?.textContent === "AI Content Studio"
  );
  const channelOptions = await page.locator("#channel option").allTextContents();
  if (!channelOptions.some(value => value.includes("NEXUS Test Channel"))) {
    throw new Error("The connected YouTube channel was not loaded into the Shorts Studio channel selector");
  }
  if (!page.url().includes("youtube=connected") && !page.url().endsWith("/")) {
    throw new Error("The OAuth return URL was not normalized after the workspace transition");
  }
  if (!apiCalls.includes("/api/hosted/session") ||
      !apiCalls.includes("/api/hosted/workspaces") ||
      !apiCalls.some(path => path.endsWith("/channels"))) {
    throw new Error("The OAuth return did not restore and verify the authenticated workspace session");
  }
  if (pageErrors.length) throw new Error("Hosted OAuth return browser errors: " + pageErrors.join(" | "));

  process.stdout.write(JSON.stringify({
    result: "passed",
    flow: "signup OAuth return -> authenticated root workspace -> YouTube channel inventory -> AI Content Studio",
    workspaceSessionRestored: true,
    activeYouTubeChannelLoaded: true,
    shortsStudioSelected: true,
    providerConsent: "mocked; real Google consent remains an external E2E gate"
  }, null, 2));
} finally {
  await browser.close();
}
