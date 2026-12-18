import { chromium } from "playwright";
import { mkdir } from "node:fs/promises";

/* NEXUS manual SNS/blog channel registration smoke (2026-12-18):
   - Settings -> 계정 및 채널 관리: manual platform form (5 platforms)
   - owner registers Naver blog -> POST /social/manual-channels payload verified
   - lists reflect the registration immediately with 수동 등록 badge + honest status
   - blog row links to Publishing registration status panel
   - manual channel is excluded from job-creation channel selector
   - delete -> DELETE /social/manual-channels/{id} -> removed from both lists
   - client-side validation blocks unsafe input without sending POST
   - viewer role sees read-only form with no delete controls
   Screenshot: artifacts/nexus-manual-social-channels-1440.png */

await mkdir("artifacts", { recursive: true });
const userId = "11111111-1111-4111-8111-111111111111";
const workspaceId = "wsp_22222222-2222-4222-8222-222222222222";
const oauthConnectionId = "33333333-3333-4333-8333-333333333333";
const oauthChannelId = "55555555-5555-4555-8555-555555555555";
const session = {
  access_token: "mock-hosted-access-token",
  user: { id: userId, email: "owner@example.test" }
};
const supabaseShim = `
window.supabase = { createClient() {
  var storageKey = "nexus-hosted-auth-session";
  function readSession() {
    try { return JSON.parse(localStorage.getItem(storageKey) || "null"); } catch (_) { return null; }
  }
  return { auth: {
    getSession: async () => ({ data: { session: readSession() }, error: null }),
    getUser: async () => ({ data: { user: readSession() && readSession().user || null }, error: null }),
    signOut: async () => ({ error: null }),
    onAuthStateChange: () => ({ data: { subscription: { unsubscribe() {} } } })
  }};
}};
`;

const platformCatalog = [
  { id: "youtube", label: "YouTube", kind: "social", display_name_label: "채널명", display_name_placeholder: "예: NEXUS 공식 채널", handle_label: "채널 핸들 또는 채널 ID", handle_placeholder: "예: @nexus_channel", url_label: "채널 URL", url_placeholder: "https://www.youtube.com/@nexus_channel", publish_mode: "manual_only", publish_status: "manual_registration_only", status_label: "수동 등록 · 자동 업로드는 OAuth 연결 필요", detail: "수동 등록한 YouTube 채널은 계정·게시 채널 목록에 표시됩니다. 비공개 자동 업로드는 Google OAuth로 연결한 계정에서만 동작합니다.", auto_publish_supported: false },
  { id: "tiktok", label: "TikTok", kind: "social", display_name_label: "채널명", display_name_placeholder: "예: NEXUS 숏폼", handle_label: "TikTok 핸들", handle_placeholder: "예: nexus_shorts", url_label: "채널 URL", url_placeholder: "https://www.tiktok.com/@nexus_shorts", publish_mode: "direct_publish", publish_status: "manual_registration_direct_publish", status_label: "수동 등록 · 직접 발행", detail: "수동 등록한 TikTok 계정은 직접 발행 대상으로 표시됩니다. 자동 업로드는 승인된 OAuth 연결과 Creator Inbox 전달 동의가 필요합니다.", auto_publish_supported: false },
  { id: "instagram", label: "Instagram", kind: "social", display_name_label: "채널명", display_name_placeholder: "예: NEXUS 인스타그램", handle_label: "Instagram 핸들", handle_placeholder: "예: nexus.official", url_label: "프로필 URL", url_placeholder: "https://www.instagram.com/nexus.official/", publish_mode: "direct_publish", publish_status: "manual_registration_direct_publish", status_label: "수동 등록 · 직접 발행", detail: "Instagram은 게시 API 연동 전까지 수동 등록으로 관리하며, 콘텐츠는 Instagram 앱에서 직접 발행합니다.", auto_publish_supported: false },
  { id: "naver_blog", label: "네이버 블로그", kind: "blog", display_name_label: "블로그명", display_name_placeholder: "예: NEXUS 트렌드 노트", handle_label: "네이버 블로그 ID", handle_placeholder: "예: nexustrend", url_label: "블로그 URL", url_placeholder: "https://blog.naver.com/nexustrend", publish_mode: "watcher_or_direct", publish_status: "manual_registration_watcher_direct", status_label: "수동 등록 · 워처/직접 발행", detail: "등록 후 NEXUS 발행 대기열과 집 PC 네이버 워처(임시저장), 직접 발행 흐름에 연결됩니다. 자동 공개 게시는 하지 않습니다.", auto_publish_supported: false },
  { id: "tistory", label: "티스토리", kind: "blog", display_name_label: "블로그명", display_name_placeholder: "예: NEXUS 생활경제", handle_label: "티스토리 블로그 ID 또는 주소", handle_placeholder: "예: nexuslife", url_label: "블로그 URL", url_placeholder: "https://nexuslife.tistory.com/", publish_mode: "watcher_or_direct", publish_status: "manual_registration_watcher_direct", status_label: "수동 등록 · 워처/직접 발행", detail: "등록 후 발행 대기열·발행 등록 현황과 연결되며, 티스토리에는 직접 발행하고 결과를 기록합니다. 자동 공개 게시는 하지 않습니다.", auto_publish_supported: false }
];

function buildServerState(role) {
  return {
    role,
    manual: [],
    postCalls: [],
    deleteCalls: [],
    oauthConnection: {
      connection_id: oauthConnectionId, provider: "youtube", provider_account_id: "UC_TEST",
      display_name: "NEXUS OAuth Channel", status: "connected", scopes: ["openid"],
      connection_mode: "oauth", manual_registered: false,
      created_at: "2026-12-18T09:00:00+00:00", updated_at: "2026-12-18T09:00:00+00:00", disconnected_at: null
    },
    oauthChannel: {
      channel_id: oauthChannelId, platform: "youtube", provider_channel_id: "UC_TEST",
      display_name: "NEXUS OAuth Channel", persona: "전문가 톤", is_active: true,
      connection_mode: "oauth", manual_registered: false, selectable_for_jobs: true,
      created_at: "2026-12-18T09:00:00+00:00", updated_at: "2026-12-18T09:00:00+00:00"
    }
  };
}

async function installRoutes(context, state, apiLog) {
  await context.route("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2", route =>
    route.fulfill({ status: 200, contentType: "application/javascript", body: supabaseShim })
  );
  await context.route("https://esm.sh/@supabase/supabase-js@2.119.2", route =>
    route.fulfill({ status: 200, contentType: "application/javascript", body: supabaseShim })
  );
  await context.route("**/api/**", async route => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    apiLog.push(request.method() + " " + path);
    const json = (value, status = 200) => route.fulfill({
      status, contentType: "application/json", body: JSON.stringify(value)
    });
    const platformPrefix = "/api/hosted/workspaces/" + workspaceId;
    if (path === "/api/hosted/auth-config") return json({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" });
    if (path === "/api/hosted/session") return json({ authenticated: true, user: { user_id: userId } });
    if (path === "/api/hosted/workspaces") return json({ items: [{ workspace_id: workspaceId, workspace_name: "NEXUS Manual QA", member_role: state.role }] });
    if (path.endsWith("/preferences")) return json({ configured: false, settings: null });
    if (path.endsWith("/overview")) return json({
      workspace_id: workspaceId, channel_count: 1 + state.manual.length, active_channel_count: 1 + state.manual.length,
      job_count: 0, queued_count: 0, review_pending_count: 0, published_count: 0,
      worker_activation: { render: false, upload: false, trends: false, account_deletion: false },
      worker_health: "not_observed"
    });
    if (path.endsWith("/social/platforms")) {
      const oauthCounts = { youtube: 1 };
      return json({
        items: [
          { id: "youtube", label: "YouTube", status: "ready", connectable: true, connected_account_count: oauthCounts.youtube, manual_registration_supported: true, manual_account_count: state.manual.filter(item => item.platform === "youtube").length },
          { id: "tiktok", label: "TikTok", status: "ready", connectable: true, connected_account_count: 0, manual_registration_supported: true, manual_account_count: state.manual.filter(item => item.platform === "tiktok").length },
          { id: "instagram", label: "Instagram", status: "coming_soon", connectable: false, connected_account_count: 0, manual_registration_supported: true, manual_account_count: state.manual.filter(item => item.platform === "instagram").length }
        ],
        manual_platforms: platformCatalog.map(item => ({
          ...item,
          registration_supported: true,
          registered_count: state.manual.filter(entry => entry.platform === item.id).length,
          connected_account_count: item.id === "youtube" ? 1 : 0
        }))
      });
    }
    if (path.endsWith("/social/manual-channels") && request.method() === "POST") {
      if (!["owner", "admin"].includes(state.role)) return json({ detail: "워크스페이스 소유자 또는 관리자만 수동 채널을 등록할 수 있습니다." }, 403);
      const payload = request.postDataJSON();
      state.postCalls.push(payload);
      const definition = platformCatalog.find(item => item.id === payload.platform);
      if (!definition) return json({ detail: "지원하지 않는 플랫폼" }, 422);
      if (state.manual.some(item => item.platform === payload.platform && item.handle.toLowerCase() === payload.handle.toLowerCase())) {
        return json({ detail: "이미 같은 플랫폼에 동일한 핸들/ID가 등록되어 있습니다." }, 409);
      }
      const connectionId = "66666666-6666-4666-8666-" + String(state.manual.length + 1).padStart(12, "0");
      const now = "2026-12-18T10:0" + state.manual.length + ":00+00:00";
      const item = {
        connection_id: connectionId, channel_id: connectionId,
        provider: payload.platform, platform: payload.platform,
        provider_account_id: payload.handle, handle: payload.handle,
        display_name: payload.display_name, profile_url: payload.profile_url,
        status: "manual_registered", status_label: definition.status_label,
        connection_mode: "manual", manual_registered: true,
        publish_mode: definition.publish_mode, publish_status: definition.publish_status,
        publish_status_label: definition.status_label, auto_publish_supported: false,
        is_active: true, selectable_for_jobs: false, created_at: now, updated_at: now
      };
      state.manual.unshift(item);
      return json({ item, storage: "hosted", connection_mode: "manual" });
    }
    const manualDeletePrefix = platformPrefix + "/social/manual-channels/";
    if (path.startsWith(manualDeletePrefix) && request.method() === "DELETE") {
      if (!["owner", "admin"].includes(state.role)) return json({ detail: "워크스페이스 소유자 또는 관리자만 수동 채널을 삭제할 수 있습니다." }, 403);
      const channelId = path.slice(manualDeletePrefix.length);
      state.deleteCalls.push(channelId);
      const before = state.manual.length;
      state.manual = state.manual.filter(item => item.connection_id !== channelId);
      if (state.manual.length === before) return json({ detail: "수동 등록 채널을 찾을 수 없습니다." }, 404);
      return json({ deleted: true, channel_id: channelId, connection_id: channelId, connection_mode: "manual" });
    }
    if (path.endsWith("/social/connections")) {
      const manualItems = state.manual.map(item => ({
        connection_id: item.connection_id, channel_id: item.connection_id,
        provider: item.provider, platform: item.platform,
        provider_account_id: item.handle, handle: item.handle,
        display_name: item.display_name, profile_url: item.profile_url,
        status: item.status, status_label: item.status_label,
        connection_mode: "manual", manual_registered: true,
        publish_mode: item.publish_mode, publish_status: item.publish_status,
        publish_status_label: item.publish_status_label, auto_publish_supported: false,
        is_active: true, selectable_for_jobs: false,
        created_at: item.created_at, updated_at: item.updated_at
      }));
      return json({ items: [...manualItems, state.oauthConnection], manual_count: manualItems.length });
    }
    if (path.endsWith("/channels")) {
      return json({
        items: [
          state.oauthChannel,
          ...state.manual.map(item => ({
            ...item, channel_id: item.connection_id, provider_channel_id: item.handle, persona: "수동 등록", is_active: true
          }))
        ],
        manual_count: state.manual.length
      });
    }
    if (path.endsWith("/jobs")) return json({ items: [] });
    if (path.endsWith("/topic-queue")) return json({ items: [] });
    if (path.endsWith("/analytics")) return json({ status: "not_connected", note: "Mocked Analytics is not connected.", channels: [] });
    if (path.endsWith("/schedules")) return json({ items: [] });
    if (path.endsWith("/publish/report")) return json({ items: [], summary: {}, by_channel: {} });
    if (path.endsWith("/trend-approvals")) return json({ items: [] });
    if (path.endsWith("/approval-policy")) return json({ policy: { trend_approval_mode: "required", production_approval_mode: "required", publishing_approval_mode: "required", prevent_self_approval: true } });
    if (path.endsWith("/approval-delegations")) return json({ items: [] });
    if (path.endsWith("/approval-events")) return json({ items: [] });
    if (path.endsWith("/trends")) return json({
      items: [], market_summary: {}, global_summary: { configured_market_count: 46, observed_market_count: 0, observed_signal_count: 0, observed_source_count: 0 },
      country_coverage: [], cross_market_topics: [], category_summary: [], scan: { status: "success", item_count: 0, completed_at: "2026-12-18T00:00:00Z" }, observation_store_available: false
    });
    if (path.endsWith("/intelligence")) return json({
      as_of: "2026-12-18T00:00:00Z", total: 1,
      regions: [{ country_code: "KR", trend_count: 1 }],
      trends: [{ topic: "AI Creator Trend", country_code: "KR", category: "technology", source: "QA fixture", source_url: "https://trends.google.com/trending?geo=KR", source_score: 80, source_score_label: "QA", source_rank: 1, velocity_pct: 12.5, observed_at: "2026-12-18T00:00:00Z" }],
      global_summary: { configured_market_count: 46, observed_market_count: 1, observed_signal_count: 1, observed_source_count: 1, coverage_pct: 2.2 },
      country_coverage: [{ region: "KR", name: "대한민국", coverage_status: "observed", signal_count: 1, successful_source_count: 1, configured_source_count: 1 }],
      cross_market_topics: [], category_summary: [], scan: { status: "success", item_count: 1, completed_at: "2026-12-18T00:00:00Z" }
    });
    return json({});
  });
}

async function newSessionPage(context) {
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  await page.addInitScript(value => {
    localStorage.setItem("nexus-hosted-auth-session", JSON.stringify(value));
  }, session);
  return { page, errors };
}

const browser = await chromium.launch({ headless: true });
try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  const ownerState = buildServerState("owner");
  const apiLog = [];
  await installRoutes(context, ownerState, apiLog);
  const { page, errors } = await newSessionPage(context);
  await page.goto("http://127.0.0.1:4173/workspace.html", { waitUntil: "domcontentloaded" });
  await page.waitForSelector("#view-dashboard.active", { timeout: 15000 });
  await page.locator('[data-view="settings"]').click();
  await page.waitForFunction(() => document.querySelector("#heading")?.textContent === "Settings");
  await page.waitForFunction(() => document.querySelector("#account-notice")?.textContent.includes("동기화 완료"), null, { timeout: 10000 });

  // 1. Manual form exposes the five required platforms and owner can edit.
  const options = await page.locator("#manual-channel-platform option").allTextContents();
  for (const label of ["YouTube", "TikTok", "Instagram", "네이버 블로그", "티스토리"]) {
    if (!options.includes(label)) throw new Error("Manual platform selector is missing " + label);
  }
  if (!(await page.locator("#manual-channel-form").isVisible())) throw new Error("Manual channel registration form is not visible");
  if (await page.locator("#manual-channel-submit").isDisabled()) throw new Error("Owner should be able to submit manual channel registration");
  // 2. Selecting a blog platform updates the field labels honestly.
  await page.locator("#manual-channel-platform").selectOption("naver_blog");
  if ((await page.locator("#manual-channel-handle-label").textContent()).trim() !== "네이버 블로그 ID") {
    throw new Error("Naver blog selection did not update the handle label");
  }
  if (!(await page.locator("#manual-channel-status-hint").textContent()).includes("워처/직접 발행")) {
    throw new Error("Naver blog selection did not show the watcher/direct publishing guidance");
  }

  // 3. Client-side validation blocks an invalid URL without sending a POST.
  await page.locator("#manual-channel-name").fill("NEXUS 트렌드 노트");
  await page.locator("#manual-channel-handle").fill("nexustrend");
  await page.locator("#manual-channel-url").fill("ftp://blog.naver.com/nexustrend");
  const beforeInvalid = ownerState.postCalls.length;
  await page.locator("#manual-channel-submit").click();
  await page.waitForFunction(() => document.querySelector("#manual-channel-notice")?.textContent.includes("http(s)://"));
  if (ownerState.postCalls.length !== beforeInvalid) throw new Error("Invalid URL was submitted to the manual channel API");

  // 4. Register a Naver blog -> lists reflect it immediately with manual badge + honest status.
  await page.locator("#manual-channel-url").fill("https://blog.naver.com/nexustrend");
  await page.locator("#manual-channel-submit").click();
  await page.waitForFunction(() => document.querySelector("#connections")?.textContent.includes("NEXUS 트렌드 노트"), null, { timeout: 10000 });
  if (ownerState.postCalls.length !== beforeInvalid + 1) throw new Error("Manual channel POST was not sent exactly once");
  const posted = ownerState.postCalls.at(-1);
  if (posted.platform !== "naver_blog" || posted.display_name !== "NEXUS 트렌드 노트" || posted.handle !== "nexustrend" || posted.profile_url !== "https://blog.naver.com/nexustrend") {
    throw new Error("Unexpected manual channel POST payload: " + JSON.stringify(posted));
  }
  const connectionsText = await page.locator("#connections").innerText();
  const channelsText = await page.locator("#social-channels").innerText();
  const platformsText = await page.locator("#social-platforms").innerText();
  for (const expected of ["수동 등록", "네이버 블로그 · NEXUS 트렌드 노트", "수동 등록 · 워처/직접 발행", "@nexustrend"]) {
    if (!connectionsText.includes(expected)) throw new Error("#connections missing: " + expected + " -> " + connectionsText);
  }
  for (const expected of ["수동 등록", "네이버 블로그 · NEXUS 트렌드 노트", "수동 등록 · 워처/직접 발행", "발행 등록 현황 보기"]) {
    if (!channelsText.includes(expected)) throw new Error("#social-channels missing: " + expected + " -> " + channelsText);
  }
  if (!platformsText.includes("네이버 블로그") || !platformsText.includes("수동 등록 1개")) {
    throw new Error("Platform catalogue did not show the manual registration count: " + platformsText);
  }
  if (!connectionsText.includes("OAuth 연결") || !connectionsText.includes("NEXUS OAuth Channel")) {
    throw new Error("OAuth connection row lost its OAuth badge/name after manual registration");
  }
  const manualBadgeCount = await page.locator("#connections .manual-badge").count();
  if (manualBadgeCount < 1) throw new Error("Manual registration badge is missing in #connections");
  const channelBadgeCount = await page.locator("#social-channels .manual-badge").count();
  if (channelBadgeCount < 1) throw new Error("Manual registration badge is missing in #social-channels");
  if (!(await page.locator("#manual-channel-notice").textContent()).includes("수동 등록 완료")) {
    throw new Error("Manual registration success notice was not shown");
  }
  // 5. Manual channel is NOT offered as a Shorts job source channel.
  const studioOptions = await page.locator("#channel option").allTextContents();
  if (studioOptions.some(text => text.includes("NEXUS 트렌드 노트"))) {
    throw new Error("Manual channel leaked into the Shorts job channel selector");
  }
  if (!studioOptions.some(text => text.includes("NEXUS OAuth Channel"))) {
    throw new Error("OAuth channel disappeared from the Shorts job channel selector");
  }
  const desktopOverflow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth
  }));
  if (desktopOverflow.scrollWidth > desktopOverflow.innerWidth + 1) {
    throw new Error("Settings view overflows horizontally at 1440px: " + JSON.stringify(desktopOverflow));
  }
  await page.screenshot({ path: "artifacts/nexus-manual-social-channels-settings-1440.png", fullPage: true });

  // 6. Blog row links to the Publishing registration status panel.
  await page.locator("#social-channels [data-goto-publish-report]").click();
  await page.waitForSelector("#view-publishing.active", { timeout: 5000 });
  const publishingText = await page.locator("#publishing-channels").innerText();
  if (!publishingText.includes("NEXUS 트렌드 노트") || !publishingText.includes("수동 등록")) {
    throw new Error("Publishing view did not reflect the manual blog channel: " + publishingText);
  }
  await page.screenshot({ path: "artifacts/nexus-manual-social-channels-1440.png", fullPage: true });

  // 7. Delete the manual registration from Settings -> removed from both lists.
  await page.locator('[data-view="settings"]').click();
  await page.waitForFunction(() => document.querySelector("#heading")?.textContent === "Settings");
  await page.waitForFunction(() => document.querySelector("#account-notice")?.textContent.includes("동기화 완료"), null, { timeout: 10000 });
  await page.locator("#connections [data-manual-delete]").first().click();
  await page.waitForFunction(() => !document.querySelector("#connections")?.textContent.includes("NEXUS 트렌드 노트"), null, { timeout: 10000 });
  if (ownerState.deleteCalls.length !== 1) throw new Error("Manual channel DELETE was not sent exactly once");
  if ((await page.locator("#social-channels").innerText()).includes("NEXUS 트렌드 노트")) {
    throw new Error("Deleted manual channel remained in #social-channels");
  }
  if ((await page.locator("#connections").innerText()).includes("NEXUS 트렌드 노트")) {
    throw new Error("Deleted manual channel remained in #connections");
  }
  if (await page.locator("#connections .manual-badge").count() !== 1) {
    throw new Error("Only the OAuth connection badge should remain after deleting the manual channel");
  }

  // 8. Tistory registration shows the Tistory-specific label and persists in #channels too.
  await page.locator("#manual-channel-platform").selectOption("tistory");
  if ((await page.locator("#manual-channel-handle-label").textContent()).trim() !== "티스토리 블로그 ID 또는 주소") {
    throw new Error("Tistory selection did not update the handle label");
  }
  await page.locator("#manual-channel-name").fill("NEXUS 생활경제");
  await page.locator("#manual-channel-handle").fill("nexuslife");
  await page.locator("#manual-channel-url").fill("https://nexuslife.tistory.com/");
  await page.locator("#manual-channel-submit").click();
  await page.waitForFunction(() => document.querySelector("#social-channels")?.textContent.includes("NEXUS 생활경제"), null, { timeout: 10000 });
  if (!(await page.locator("#social-channels").innerText()).includes("티스토리 · NEXUS 생활경제")) {
    throw new Error("Tistory manual channel did not render with its platform label");
  }
  if (errors.length) throw new Error("Owner session page errors: " + errors.join(" | "));
  await page.close();

  // 9. Viewer role: read-only manual form, no delete controls, no POST/DELETE.
  const viewerContext = await browser.newContext({ viewport: { width: 1365, height: 900 } });
  const viewerState = buildServerState("viewer");
  viewerState.manual = [ownerState.manual[0]].filter(Boolean);
  const viewerLog = [];
  await installRoutes(viewerContext, viewerState, viewerLog);
  const { page: viewerPage, errors: viewerErrors } = await newSessionPage(viewerContext);
  await viewerPage.goto("http://127.0.0.1:4173/workspace.html", { waitUntil: "domcontentloaded" });
  await viewerPage.waitForSelector("#view-dashboard.active", { timeout: 15000 });
  await viewerPage.locator('[data-view="settings"]').click();
  await viewerPage.waitForFunction(() => document.querySelector("#account-notice")?.textContent.includes("동기화 완료"), null, { timeout: 10000 });
  if (!(await viewerPage.locator("#manual-channel-submit").isDisabled())) {
    throw new Error("Viewer role must not be able to submit manual channel registrations");
  }
  if (!(await viewerPage.locator("#manual-channel-name").isDisabled()) || !(await viewerPage.locator("#manual-channel-platform").isDisabled())) {
    throw new Error("Viewer role manual form inputs must be disabled");
  }
  if ((await viewerPage.locator("#manual-channel-submit").textContent()).trim() !== "소유자·관리자만 등록 가능") {
    throw new Error("Viewer role did not see the owner/admin-only submit label");
  }
  if (!(await viewerPage.locator("#manual-channel-notice").textContent()).includes("소유자 또는 관리자만")) {
    throw new Error("Viewer role did not see the permission notice");
  }
  if (await viewerPage.locator("#connections [data-manual-delete]").count() !== 0) {
    throw new Error("Viewer role must not see manual channel delete controls");
  }
  if ((await viewerPage.locator("#connections").innerText()).includes("수동 등록") === false) {
    throw new Error("Viewer role should still see the manual registration list in read-only mode");
  }
  if (viewerErrors.length) throw new Error("Viewer session page errors: " + viewerErrors.join(" | "));
  await viewerPage.close();
  await viewerContext.close();

  if (viewerState.postCalls.length || viewerState.deleteCalls.length) {
    throw new Error("Viewer role triggered a manual channel write request");
  }
  if (!apiLog.some(line => line === "GET /api/hosted/workspaces/" + workspaceId + "/social/manual-channels") &&
      !apiLog.some(line => line.endsWith("/social/connections"))) {
    throw new Error("Manual channel lists were not loaded from the host API");
  }
  await context.close();
  process.stdout.write(JSON.stringify({
    result: "passed",
    flow: "Settings manual channel form -> POST -> connections/channels badge -> publishing link -> DELETE -> role read-only check",
    platforms: platformCatalog.map(item => item.id),
    manualRegistrationPost: posted,
    deleteCalls: ownerState.deleteCalls.length,
    viewerReadOnly: true,
    screenshot: "artifacts/nexus-manual-social-channels-1440.png"
  }, null, 2));
} finally {
  await browser.close();
}
