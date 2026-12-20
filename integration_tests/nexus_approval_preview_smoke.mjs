/* Playwright smoke: Intelligence → Studio → Approval · Publish connected flow
 * and the pre-approval full-content preview (2026-12-18).
 *
 *  1. Intelligence handoff announces the handed-off trend in Studio and in the
 *     workflow bridge; submitting the Studio form advances the bridge to step 03.
 *  2. Review card "승인 전 미리보기" opens the full video preview modal:
 *     destination channel (YouTube · JTRENDS · 비공개 업로드), video, scenes,
 *     captions, voice script, per-platform title/description/hashtags and
 *     approve / revise (send back to Studio) / reject actions.
 *  3. "수정 · 스튜디오로 돌려보내기" loads the item into Studio with a handoff banner.
 *  4. Blog approval queue previews the whole post before external publish:
 *     title, formatted body (headings, tables), attached image, Coupang affiliate
 *     link + disclosure, tags, then approve / revise / reject.
 *
 * Run from the repository root while a static server serves it on :4173:
 *   python3 -m http.server 4173 &
 *   node integration_tests/nexus_approval_preview_smoke.mjs
 */
import { chromium } from "playwright";
import { mkdirSync } from "node:fs";

const SHOT_DIR = process.env.NEXUS_SCREENSHOT_DIR || "screenshots";
mkdirSync(SHOT_DIR, { recursive: true });

const workspaceId = "wsp_99999999-9999-4999-8999-999999999999";
const userId = "11111111-1111-4111-8111-111111111111";
const channelId = "33333333-3333-4333-8333-333333333333";
const jobOriginal = "11111111-1111-4111-8111-111111111111";
const jobCreated = "22222222-2222-4222-8222-222222222222";
const queueKey = `nexus-blog-approval-queue:${userId}:${workspaceId}`;

const projectDoc = {
  schema_version: 1, project_id: "44444444-4444-4444-8444-444444444444", revision: 1,
  profile: { width: 1080, height: 1920, fps_num: 30, fps_den: 1 }, duration_ms: 20000,
  language_variants: ["ko"],
  tracks: [
    { id: "55555555-5555-4555-8555-555555555551", kind: "video", order: 0, clips: [] },
    { id: "55555555-5555-4555-8555-555555555552", kind: "audio", order: 1, clips: [] },
    {
      id: "55555555-5555-4555-8555-555555555553", kind: "caption", order: 2, language: "ko",
      cues: [
        { id: "66666666-6666-4666-8666-666666666661", start_ms: 0, end_ms: 2000, text: "지금 이게 난리 났어요" },
        { id: "66666666-6666-4666-8666-666666666662", start_ms: 3000, end_ms: 9000, text: "세 가지 기준으로 봅니다" }
      ]
    }
  ]
};

const originalScript = "[후킹 · 0~2초]\n화면: 경량패딩 클로즈업\n자막: 지금 이게 난리 났어요\n\n[장면 1 · 3~9초]\n화면: 비교 컷\n자막: 세 가지 기준으로 봅니다";

let jobs = [
  {
    job_id: jobOriginal, channel_id: channelId, topic: "경량패딩", title: "경량패딩 3초 비교",
    script: originalScript, stage: "review_pending", approval_status: "pending", privacy_status: "private",
    has_preview: true, created_at: "2026-12-18T03:00:00Z", updated_at: "2026-12-18T03:00:00Z"
  }
];
const jobsPosts = [];
const approveRequests = [];
const rejectRequests = [];
const draftAttempts = [];
const draftSaves = [];
let serverDrafts = [];
let draftsUnavailable = true;

const variants = [
  {
    variant_id: "77777777-7777-4777-8777-777777777771", platform_id: "youtube", locale: "ko", status: "review_pending",
    metadata: {
      width: 1080, height: 1920,
      content: {
        title: "경량패딩 3초 비교", description: "이번 겨울 경량패딩 고르는 기준",
        hashtags: ["#경량패딩", "#쇼츠"]
      }
    },
    signed_url: "https://cdn.example.com/nexus-signed-preview.mp4", expires_in: 300
  },
  {
    variant_id: "77777777-7777-4777-8777-777777777772", platform_id: "tiktok", locale: "ko", status: "review_pending",
    metadata: {
      width: 1080, height: 1920,
      content: { title: "경량패딩 틱톡 컷", description: "틱톡용 설명", hashtags: ["#패션", "#겨울"] }
    }
  }
];

const tableDraft = {
  post_id: "nexus-table-demo", channel: "tistory", title: "가습기 비교표",
  markdown: [
    "# 가습기 비교표",
    "",
    "## 추천 기준",
    "",
    "| 구분 | 무게 | 가격 |",
    "| --- | --- | --- |",
    "| A형 | 1.2kg | 4만원 |",
    "| B형 | 2.1kg | 3만원 |",
    "",
    "제휴 링크: https://link.coupang.com/a/demo",
    "",
    "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.",
    "",
    "#가습기 #비교"
  ].join("\n"),
  body_lines: [], images: [{ url: "https://cdn.example.com/humid.png", alt: "가습기 비교 이미지", caption: "가습기 비교" }],
  tags: ["가습기", "비교"], status: "pending", created_at: "2026-12-18T02:00:00Z", updated_at: "2026-12-18T02:00:00Z"
};

const browser = await chromium.launch({ headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 950 } });
const page = await context.newPage();
const errors = [];
page.on("console", message => {
  if (message.type() === "error" && !/Failed to load resource|net::ERR/.test(message.text())) errors.push(message.text());
});
page.on("pageerror", error => errors.push("PAGE: " + error.message));
page.on("dialog", async dialog => { await dialog.accept(); });
const assert = (condition, message) => { if (!condition) throw new Error(message); };

try {
  await page.route("https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2", route =>
    route.fulfill({
      status: 200, contentType: "application/javascript",
      body: `window.supabase = { createClient: () => ({ auth: {
        getSession: async () => ({ data: { session: { access_token: "mock-token", user: { id: "${userId}", email: "owner@nexus.test" } } }, error: null }),
        onAuthStateChange: () => ({ data: { subscription: { unsubscribe: () => {} } } }),
        signOut: async () => ({ error: null })
      } }) };`
    })
  );
  await page.route("http://127.0.0.1:8000/**", route => {
    const path = new URL(route.request().url()).pathname;
    if (path === "/health") return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ ok: true }) });
    return route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ items: [] }) });
  });
  await page.route("**/api/**", async route => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    const json = (value, status = 200) => route.fulfill({ status, contentType: "application/json", body: JSON.stringify(value) });
    if (path === "/api/hosted/auth-config") return json({ supabase_url: "https://example.supabase.co", publishable_key: "sb_publishable_mock" });
    if (path === "/api/hosted/session") return json({ authenticated: true, user: { user_id: userId } });
    if (path === "/api/hosted/workspaces") return json({ items: [{ workspace_id: workspaceId, workspace_name: "NEXUS QA", member_role: "owner" }] });
    if (path.endsWith("/preferences") && request.method() === "GET") return json({ configured: true, settings: { locale: "ko", layout: "intelligence", theme: "nexus", accent: "#4d8dff", card: "rounded", density: "comfortable", font: "pretendard", chart: "expanded" }, locale_persisted: true });
    if (path.endsWith("/preferences") && request.method() === "PUT") return json({ ok: true, locale_persisted: true });
    if (path.endsWith("/overview")) return json({ job_count: jobs.length, queued_count: 0, review_pending_count: jobs.filter(j => j.stage === "review_pending").length, published_count: 0, active_channel_count: 1, worker_activation: { render: false, upload: false, trends: false, account_deletion: false }, worker_health: "not_observed" });
    if (path.endsWith("/channels")) return json({ items: [{ channel_id: channelId, platform: "youtube", display_name: "JTRENDS", is_active: true, connection_mode: "oauth" }] });
    if (path.endsWith("/approval-policy") && request.method() === "GET") return json({ configured: true, policy: { trend_approval_mode: "required", production_approval_mode: "recommended", publishing_approval_mode: "required", prevent_self_approval: false, allow_auto_publish: false, youtube_privacy_status: "private" }, can_review_delegated: true, delegations: [] });
    if (path.endsWith("/members")) return json({ items: [{ user_id: userId, email: "owner@nexus.test", role: "owner" }] });
    if (path.endsWith("/production-approvals")) return json({ items: [] });
    if (path.endsWith("/approval-events")) return json({ items: [] });
    if (path.endsWith("/trend-approvals") && request.method() === "GET") return json({ items: [] });
    if (path.endsWith("/trend-approvals") && request.method() === "POST") {
      const body = request.postDataJSON();
      return json({ approval: { approval_id: "88888888-8888-4888-8888-888888888888", status: "approved", ...body } });
    }
    if (path.endsWith("/topic-queue")) return json({ items: [] });
    if (path.endsWith("/schedules")) return json({ items: [] });
    if (path.endsWith("/trends")) return json({ items: [], country_coverage: [], cross_market_topics: [], category_summary: [], global_timeseries: [], scan: { status: "success", item_count: 0 } });
    if (path.endsWith("/analytics")) return json({ status: "not_connected", channels: [] });
    if (path.endsWith("/publish/report") && request.method() === "GET") return json({ items: [], count: 0 });
    if (path.includes("/social/")) return json({ items: [] });
    if (path.endsWith("/intelligence")) return json({ as_of: "2026-12-18T03:00:00Z", trends: [], country_coverage: [], cross_market_topics: [], category_summary: [], global_timeseries: [], relationships: [], scan: { status: "success", item_count: 0 } });
    if (path.endsWith("/translate")) return json({ items: [], target: "ko", persisted: false });
    if (path.endsWith("/platform-variants")) return json({ items: variants });
    if (path.endsWith("/preview")) return json({ signed_url: "https://cdn.example.com/nexus-signed-preview.mp4", expires_in: 300 });
    if (path.endsWith("/studio-assets")) return json({ assets: [] });
    if (path.endsWith("/studio-project") && request.method() === "GET") return json({ project: projectDoc, revision: 1 });
    if (path.endsWith("/studio-project") && request.method() === "PUT") {
      const body = request.postDataJSON();
      return json({ project: { ...(body.project || projectDoc), revision: 1 }, revision: 1, saved: true });
    }
    if (path.endsWith("/approve") && request.method() === "POST") {
      const jobId = path.split("/").slice(-2)[0];
      approveRequests.push(jobId);
      jobs = jobs.map(job => job.job_id === jobId ? { ...job, approval_status: "approved", stage: "approved" } : job);
      return json({ job: { job_id: jobId, approval_status: "approved" }, variant_status_sync: "complete", variant_count: 2 });
    }
    if (path.endsWith("/reject") && request.method() === "POST") {
      const jobId = path.split("/").slice(-2)[0];
      rejectRequests.push(jobId);
      jobs = jobs.map(job => job.job_id === jobId ? { ...job, approval_status: "rejected", stage: "cancelled" } : job);
      return json({ job: { job_id: jobId, approval_status: "rejected" }, variant_status_sync: "complete", variant_count: 2 });
    }
    if (path.endsWith("/naver-blog/drafts") && request.method() === "GET") {
      if (draftsUnavailable) return json({ detail: "네이버 블로그 초안 저장소 마이그레이션이 아직 적용되지 않았습니다." }, 503);
      return json({ items: serverDrafts, count: serverDrafts.length, storage: "server" });
    }
    if (path.endsWith("/naver-blog/drafts") && request.method() === "POST") {
      const body = request.postDataJSON();
      draftAttempts.push(body);
      if (draftsUnavailable) return json({ detail: "네이버 블로그 초안 저장소 마이그레이션이 아직 적용되지 않았습니다." }, 503);
      draftSaves.push(body);
      const saved = { ...body, updated_at: new Date().toISOString() };
      serverDrafts = [saved, ...serverDrafts.filter(item => item.post_id !== body.post_id)];
      return json({ item: saved, storage: "server", created: false });
    }
    if (path.endsWith("/jobs") && request.method() === "GET") return json({ items: jobs, has_more: false, next_offset: null });
    if (path.endsWith("/jobs") && request.method() === "POST") {
      const body = request.postDataJSON();
      jobsPosts.push(body);
      const created = {
        job_id: jobCreated, channel_id: body.channel_id, topic: body.topic, title: body.title, script: body.script,
        stage: "review_pending", approval_status: "pending", privacy_status: "private", has_preview: true,
        created_at: new Date().toISOString(), updated_at: new Date().toISOString()
      };
      jobs = [created, ...jobs];
      return json({ job: { ...created, stage: "queued" }, idempotent_replay: false });
    }
    if (path.endsWith("/events")) return json({ items: [] });
    return json({});
  });

  await page.goto("http://127.0.0.1:4173/workspace.html", { waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => document.querySelector("#workspace-name")?.textContent.includes("NEXUS QA"), null, { timeout: 20000 });
  await page.waitForFunction(() => document.querySelector("#view-dashboard")?.classList.contains("active"), null, { timeout: 10000 });

  const hasTokenSetter = await page.evaluate(() => typeof window.NexusGlobalIntelligence?.setAccessToken === "function");
  assert(hasTokenSetter, "NexusGlobalIntelligence must expose setAccessToken for refreshed Supabase sessions");

  /* 1) Intelligence hand-off → Studio banner + workflow bridge */
  await page.evaluate(() => document.dispatchEvent(new CustomEvent("nexus:studio-draft", {
    detail: { topic: "가습기", platform: "YouTube", format: "video", region: "KR", evidence: "테스트 근거" }
  })));
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"), null, { timeout: 5000 });
  await page.waitForFunction(() => {
    const banner = document.querySelector("#studio-handoff-banner");
    return banner && !banner.hidden && banner.textContent.includes("가습기");
  }, null, { timeout: 5000 });
  const studioHandoff = await page.evaluate(() => {
    const banner = document.querySelector("#studio-handoff-banner");
    const bridge = document.querySelector("#nexus-flow-bridge");
    return {
      bannerText: banner?.textContent || "",
      bannerTopic: banner?.querySelector("[data-studio-handoff-topic]")?.textContent || "",
      bridgeContext: bridge?.querySelector("[data-flow-context]")?.textContent || "",
      activeStep: bridge?.querySelector("[data-flow-step][aria-current='step']")?.getAttribute("data-flow-step") || "",
      topic: document.querySelector("#topic")?.value || "",
      title: document.querySelector("#studio-title")?.value || "",
      script: document.querySelector("#studio-script")?.value || ""
    };
  });
  assert(studioHandoff.bannerTopic.includes("가습기"), "Studio handoff banner must name the handed-off trend: " + JSON.stringify(studioHandoff));
  assert(studioHandoff.bannerText.includes("인텔리전스 → 02 스튜디오"), "Studio handoff banner must show the flow connection");
  assert(studioHandoff.bridgeContext.includes("가습기"), "Workflow bridge must show the handed-off trend: " + studioHandoff.bridgeContext);
  assert(studioHandoff.activeStep === "studio", "Workflow bridge must mark step 02 Studio active: " + studioHandoff.activeStep);
  assert(studioHandoff.topic === "가습기" && studioHandoff.script.includes("후킹"), "Studio draft was not loaded from the intelligence handoff");
  await page.screenshot({ path: `${SHOT_DIR}/approval-flow-studio-handoff-1440.png` });

  /* 2) Submit the Studio form → bridge advances to Approval with preview CTA */
  await page.waitForFunction(() => document.querySelectorAll('[data-target-platform]:checked').length > 0, null, { timeout: 5000 });
  await page.locator("#create-form button[type=submit]").click();
  await page.waitForFunction(() => document.querySelector("[data-flow-action='review']")?.textContent.includes("승인 화면에서 미리보기"), null, { timeout: 10000 });
  await page.waitForFunction(() => document.querySelector("[data-flow-step='review']")?.getAttribute("aria-current") === "step", null, { timeout: 5000 });
  await page.waitForFunction(() => document.querySelector("#notice")?.textContent.includes("승인 · 배포 화면에서 작성물을 미리 본 뒤 승인하세요."), null, { timeout: 10000 });
  const submitState = await page.evaluate(() => ({
    notice: document.querySelector("#notice")?.textContent || "",
    bridgeContext: document.querySelector("[data-flow-context]")?.textContent || "",
    reviewCta: document.querySelector("[data-flow-action='review']")?.textContent || ""
  }));
  assert(submitState.notice.includes("승인 · 배포 화면에서 작성물을 미리 본 뒤 승인하세요."), "Studio submit must point to the pre-approval preview: " + submitState.notice);
  assert(submitState.bridgeContext.includes("가습기"), "Workflow bridge must carry the submitted title/topic into step 03");
  assert(jobsPosts.length === 1 && jobsPosts[0].topic === "가습기", "Studio create form did not submit the handed-off topic");

  /* 3) Review card → full pre-approval video preview modal */
  await page.locator("[data-flow-action='review']").click();
  await page.waitForFunction(() => document.querySelector("#view-review")?.classList.contains("active"), null, { timeout: 5000 });
  await page.waitForSelector(`#review-list [data-approval-preview="${jobOriginal}"]`, { timeout: 10000 });
  await page.locator(`#review-list [data-approval-preview="${jobOriginal}"]`).click();
  await page.waitForSelector("[data-ap-video-preview]", { timeout: 10000 });
  const videoModal = await page.evaluate(() => {
    const root = document.querySelector("#approval-preview-root");
    return {
      target: root?.querySelector("[data-ap-video-target]")?.textContent || "",
      title: root?.querySelector("[data-ap-video-title]")?.textContent || "",
      hasVideo: Boolean(root?.querySelector("[data-ap-video-player]")),
      scenes: [...root.querySelectorAll("[data-ap-video-scene]")].map(node => node.textContent.trim()),
      captions: [...root.querySelectorAll("[data-ap-caption-cue]")].map(node => node.textContent.trim()),
      script: root?.querySelector("[data-ap-video-script]")?.textContent || "",
      variants: [...root.querySelectorAll("[data-ap-video-variant]")].map(node => ({
        platform: node.dataset.platform,
        title: node.querySelector("[data-ap-variant-title]")?.textContent || "",
        description: node.querySelector("[data-ap-variant-description]")?.textContent || "",
        hashtags: node.querySelector("[data-ap-variant-hashtags]")?.textContent || ""
      })),
      buttons: ["approve", "revise", "reject"].map(kind => Boolean(root.querySelector(`[data-ap-modal-${kind}]`)))
    };
  });
  assert(videoModal.target.includes("YouTube · JTRENDS · 비공개 업로드"), "Preview must show the destination channel + private upload: " + videoModal.target);
  assert(videoModal.title === "경량패딩 3초 비교", "Preview must show the authored title: " + videoModal.title);
  assert(videoModal.hasVideo, "Preview must render the signed video player");
  assert(videoModal.scenes.length === 2 && videoModal.scenes[0].includes("후킹 · 0~2초"), "Preview must show parsed scene storyboard: " + JSON.stringify(videoModal.scenes));
  assert(videoModal.captions.length === 2 && videoModal.captions[0].includes("지금 이게 난리 났어요"), "Preview must show caption cues: " + JSON.stringify(videoModal.captions));
  assert(videoModal.script.includes("[장면 1 · 3~9초]"), "Preview must show the voice/script text");
  const youtubeVariant = videoModal.variants.find(item => item.platform === "youtube");
  const tiktokVariant = videoModal.variants.find(item => item.platform === "tiktok");
  assert(youtubeVariant && youtubeVariant.title === "경량패딩 3초 비교" && youtubeVariant.description.includes("경량패딩 고르는 기준") && youtubeVariant.hashtags.includes("#경량패딩"), "YouTube platform metadata missing: " + JSON.stringify(youtubeVariant));
  assert(tiktokVariant && tiktokVariant.title === "경량패딩 틱톡 컷", "TikTok platform metadata missing: " + JSON.stringify(tiktokVariant));
  assert(videoModal.buttons.every(Boolean), "Preview modal must offer 승인 / 수정 / 반려 actions");
  await page.screenshot({ path: `${SHOT_DIR}/approval-preview-video-modal-1440.png` });

  /* 4) 수정 · 스튜디오로 돌려보내기 → Studio prefilled + handoff banner */
  await page.locator("[data-ap-modal-revise]").click();
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"), null, { timeout: 5000 });
  await page.waitForFunction(() => document.querySelector("[data-studio-handoff-topic]")?.textContent.includes("경량패딩"), null, { timeout: 5000 });
  const revised = await page.evaluate(() => ({
    topic: document.querySelector("#topic")?.value || "",
    title: document.querySelector("#studio-title")?.value || "",
    script: document.querySelector("#studio-script")?.value || "",
    banner: document.querySelector("#studio-handoff-banner")?.textContent || "",
    activeStep: document.querySelector("[data-flow-step][aria-current='step']")?.getAttribute("data-flow-step") || ""
  }));
  assert(revised.topic === "경량패딩" && revised.title === "경량패딩 3초 비교" && revised.script.includes("후킹"), "Revise action must prefill the Studio fields: " + JSON.stringify(revised));
  assert(revised.banner.includes("승인 대기 작업을 스튜디오로 돌려보냈습니다"), "Revise action must announce the return to Studio: " + revised.banner);
  assert(revised.activeStep === "studio", "Workflow bridge must return to step 02 Studio after revise: " + revised.activeStep);
  await page.screenshot({ path: `${SHOT_DIR}/approval-flow-studio-revise-1440.png` });

  /* 5) Approve the pending job from the preview modal */
  await page.locator('.nav [data-view="review"]').first().click();
  await page.waitForFunction(() => document.querySelector("#view-review")?.classList.contains("active"), null, { timeout: 5000 });
  await page.waitForSelector(`#review-list [data-approval-preview="${jobOriginal}"]`, { timeout: 10000 });
  await page.locator(`#review-list [data-approval-preview="${jobOriginal}"]`).click();
  await page.waitForSelector("[data-ap-modal-approve]", { timeout: 10000 });
  await page.locator("[data-ap-modal-approve]").click();
  for (let i = 0; i < 50 && !approveRequests.includes(jobOriginal); i += 1) await page.waitForTimeout(100);
  assert(approveRequests.includes(jobOriginal), "Preview modal 승인 must approve the job through the hosted API");
  await page.waitForFunction(() => !document.querySelector("#approval-preview-root")?.innerHTML, null, { timeout: 5000 });
  await page.waitForFunction(jobId => !document.querySelector(`#review-list [data-approval-preview="${jobId}"]`), jobOriginal, { timeout: 10000 });

  /* 6) Blog: generate Naver package → register (server 503 → browser queue) */
  await page.locator('.nav [data-view="studio"]').first().click();
  await page.waitForFunction(() => document.querySelector("#view-studio")?.classList.contains("active"), null, { timeout: 5000 });
  await page.locator('[data-studio-format-choice="blog"]').click();
  await page.waitForFunction(() => document.querySelector("#view-studio")?.dataset.studioMode === "blog", null, { timeout: 5000 });
  await page.fill("#topic", "경량패딩");
  await page.fill("#studio-title", "경량패딩 추천 정리");
  await page.fill("#studio-script", "경량패딩을 고를 때는 무게와 보온성을 먼저 봅니다. 가격 대비 품질이 좋은 제품을 비교합니다.");
  await page.selectOption("#naver-blog-affiliate-platform", "coupang");
  await page.fill("#naver-blog-affiliate-url", "https://link.coupang.com/a/test123");
  await page.locator("#naver-blog-generate").click();
  await page.waitForFunction(() => document.querySelector("#naver-blog-queue-register")?.disabled === false, null, { timeout: 5000 });
  await page.locator("#naver-blog-queue-register").click();
  await page.waitForFunction(key => {
    try { return JSON.parse(localStorage.getItem(key) || "[]").length === 1; } catch (_) { return false; }
  }, queueKey, { timeout: 5000 });
  const localAfterRegister = await page.evaluate(key => JSON.parse(localStorage.getItem(key) || "[]"), queueKey);
  assert(localAfterRegister.length === 1 && localAfterRegister[0].post_id, "Registering a blog package must keep a preview-able pending item");
  assert(draftAttempts.length >= 1 && draftAttempts[0].status === "pending", "Blog queue registration must attempt POST /naver-blog/drafts");
  const studioPostId = localAfterRegister[0].post_id;
  const studioBlogTitle = localAfterRegister[0].title;
  assert(studioBlogTitle.includes("경량패딩"), "Studio blog title must lead with the topic: " + studioBlogTitle);

  /* Seed a table-format Tistory draft to verify formatted body (table) preview */
  await page.evaluate(({ key, item }) => {
    const arr = JSON.parse(localStorage.getItem(key) || "[]");
    arr.unshift(item);
    localStorage.setItem(key, JSON.stringify(arr));
  }, { key: queueKey, item: tableDraft });

  /* 7) Review · Publish lists pending blog posts and previews the full post */
  await page.locator('.nav [data-view="review"]').first().click();
  await page.waitForFunction(() => document.querySelector("#view-review")?.classList.contains("active"), null, { timeout: 5000 });
  await page.waitForFunction(() => document.querySelectorAll("#review-blog-queue [data-review-blog-item]").length >= 2, null, { timeout: 10000 });
  const reviewBlogText = await page.locator("#review-blog-section").innerText();
  assert(reviewBlogText.includes("블로그 글 승인 대기") && reviewBlogText.includes(studioBlogTitle) && reviewBlogText.includes("가습기 비교표"), "Review view must list pending blog posts: " + reviewBlogText.slice(0, 300));
  await page.locator("#review-blog-section").scrollIntoViewIfNeeded();
  await page.screenshot({ path: `${SHOT_DIR}/approval-review-blog-queue-1440.png` });

  const studioCard = page.locator("#review-blog-queue [data-review-blog-item]").filter({ hasText: studioBlogTitle });
  await studioCard.locator("[data-blog-preview]").click();
  await page.waitForSelector("[data-ap-blog-preview]", { timeout: 5000 });
  const blogModal = await page.evaluate(() => {
    const root = document.querySelector("#approval-preview-root");
    return {
      channel: root?.querySelector("[data-ap-blog-channel]")?.getAttribute("data-ap-blog-channel") || "",
      title: root?.querySelector("[data-ap-blog-title]")?.textContent || "",
      headings: [...root.querySelectorAll("[data-ap-blog-body] .ap-md-heading")].map(node => node.textContent),
      paragraphs: root.querySelectorAll("[data-ap-blog-body] p").length,
      affiliateHref: root?.querySelector(".ap-affiliate-link")?.getAttribute("href") || "",
      disclosures: root?.querySelectorAll("[data-ap-affiliate-disclosure]").length || 0,
      tags: [...root.querySelectorAll("[data-ap-blog-tags] .ap-hashtag")].map(node => node.textContent),
      buttons: ["approve", "revise", "reject"].map(kind => Boolean(root.querySelector(`[data-ap-blog-modal-${kind}]`)))
    };
  });
  assert(blogModal.channel === "네이버 블로그" && blogModal.title === studioBlogTitle, "Blog preview must show channel + title: " + JSON.stringify(blogModal));
  assert(blogModal.headings.length >= 2 && blogModal.headings.includes("들어가며"), "Blog preview must render subheadings: " + JSON.stringify(blogModal.headings));
  assert(blogModal.paragraphs >= 2, "Blog preview must render body paragraphs");
  assert(blogModal.affiliateHref === "https://link.coupang.com/a/test123", "Blog preview must show the Coupang affiliate link: " + blogModal.affiliateHref);
  assert(blogModal.disclosures >= 2, "Blog preview must show the affiliate disclosure at top and bottom: " + blogModal.disclosures);
  assert(blogModal.tags.length >= 5 && blogModal.tags[0].startsWith("#"), "Blog preview must show hashtags: " + JSON.stringify(blogModal.tags));
  assert(blogModal.buttons.every(Boolean), "Blog preview modal must offer 승인 / 수정 / 반려");
  await page.screenshot({ path: `${SHOT_DIR}/approval-preview-blog-modal-1440.png` });
  await page.locator("[data-ap-modal-close]").click();
  await page.waitForFunction(() => !document.querySelector("#approval-preview-root")?.innerHTML, null, { timeout: 5000 });

  /* Table draft: formatted table + image + affiliate detection + disclosure */
  const tableCard = page.locator("#review-blog-queue [data-review-blog-item]").filter({ hasText: "가습기 비교표" });
  await tableCard.locator("[data-blog-preview]").click();
  await page.waitForSelector("[data-ap-md-table]", { timeout: 5000 });
  const tableModal = await page.evaluate(() => {
    const root = document.querySelector("#approval-preview-root");
    return {
      channel: root?.querySelector("[data-ap-blog-channel]")?.getAttribute("data-ap-blog-channel") || "",
      headers: [...root.querySelectorAll("[data-ap-md-table] th")].map(node => node.textContent),
      cells: [...root.querySelectorAll("[data-ap-md-table] td")].map(node => node.textContent),
      image: root?.querySelector("[data-ap-blog-image] img")?.getAttribute("src") || "",
      affiliateHref: root?.querySelector(".ap-affiliate-link")?.getAttribute("href") || "",
      disclosures: root?.querySelectorAll("[data-ap-affiliate-disclosure]").length || 0,
      tags: [...root.querySelectorAll("[data-ap-blog-tags] .ap-hashtag")].map(node => node.textContent)
    };
  });
  assert(tableModal.channel === "티스토리", "Tistory draft preview must show its channel");
  assert(tableModal.headers.join("|") === "구분|무게|가격", "Markdown table headers must render: " + JSON.stringify(tableModal.headers));
  assert(tableModal.cells.includes("1.2kg") && tableModal.cells.includes("4만원"), "Markdown table cells must render: " + JSON.stringify(tableModal.cells));
  assert(tableModal.image === "https://cdn.example.com/humid.png", "Attached image preview must render: " + tableModal.image);
  assert(tableModal.affiliateHref === "https://link.coupang.com/a/demo", "Affiliate link must be detected from markdown: " + tableModal.affiliateHref);
  assert(tableModal.disclosures >= 2, "Affiliate disclosure must render top and bottom");
  assert(tableModal.tags.join(",") === "#가습기,#비교", "Tags must render: " + JSON.stringify(tableModal.tags));
  await page.screenshot({ path: `${SHOT_DIR}/approval-preview-blog-table-modal-1440.png` });

  /* 8) Approve the table draft once the draft store is reachable → saved as approved */
  draftsUnavailable = false;
  await page.locator("[data-ap-blog-modal-approve]").click();
  await page.waitForFunction(() => !document.querySelector("#approval-preview-root")?.innerHTML, null, { timeout: 5000 });
  for (let i = 0; i < 50 && !draftSaves.some(item => item.post_id === "nexus-table-demo" && item.status === "approved"); i += 1) await page.waitForTimeout(100);
  const approvedDraft = draftSaves.find(item => item.post_id === "nexus-table-demo" && item.status === "approved");
  assert(approvedDraft, "Approving a blog draft must POST status=approved to /naver-blog/drafts: " + JSON.stringify(draftSaves));
  await page.waitForFunction(() => document.querySelector("#review-blog-pending-count")?.textContent.trim() === "1건", null, { timeout: 5000 });
  const remainingBlogTitles = await page.locator("#review-blog-queue [data-review-blog-item]").allInnerTexts();
  assert(remainingBlogTitles.length === 1 && remainingBlogTitles[0].includes(studioBlogTitle), "Approved blog post must leave the pending queue: " + JSON.stringify(remainingBlogTitles));
  assert(studioPostId.startsWith("nexus-"), "Studio blog post id must be a NEXUS id: " + studioPostId);

  assert(errors.length === 0, "browser console errors: " + errors.join(" | "));
  process.stdout.write(JSON.stringify({
    result: "passed",
    checks: [
      "session-token-setter", "studio-handoff-banner", "workflow-bridge-step-02", "studio-submit-advances-bridge",
      "video-preview-target-channel", "video-preview-scenes-captions-script", "video-preview-platform-metadata",
      "video-preview-revise-to-studio", "video-preview-approve", "blog-package-register-local-queue",
      "blog-preview-title-body-affiliate-tags", "blog-preview-markdown-table-image", "blog-preview-approve"
    ],
    screenshots: [
      `${SHOT_DIR}/approval-flow-studio-handoff-1440.png`,
      `${SHOT_DIR}/approval-preview-video-modal-1440.png`,
      `${SHOT_DIR}/approval-preview-blog-modal-1440.png`,
      `${SHOT_DIR}/approval-preview-blog-table-modal-1440.png`
    ]
  }));
} finally {
  await browser.close();
}
