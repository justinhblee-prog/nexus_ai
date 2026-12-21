/* NEXUS shorts track (02 제작, 쇼츠 의뢰 상세).
   Shown under the production board when a shorts request with a video job is selected.
   Three tabs follow the video lane:
   - 영상 제작: render progress from the job's own event history (started -> generating ->
     quality check -> saving media -> done), with the failure reason when a render fails.
   - 영상 편집: the automatic pre-release checks (the render QA result) and shortcuts to
     the Studio timeline and the rendered original.
   - 배포: one card per platform version (YouTube / Instagram / TikTok ...), its state, and
     a retry for a failed version. Approval and publishing stay on 03 / 04.
   Only reads job data, except the failed-version retry, which the server limits to
   owner / admin / editor. */
(function () {
  "use strict";

  var cache = {};
  var ui = { tab: {}, preview: {} };
  var timer = null;
  var STALE_MS = 15000;

  var PHASES = [
    { key: "started", label: "작업 준비" },
    { key: "generating", label: "영상 생성" },
    { key: "quality_check", label: "품질 검사" },
    { key: "persisting_media", label: "미디어 저장" },
    { key: "completed", label: "완료" }
  ];
  var QA_CHECKS = [
    ["video_stream_present", "영상 트랙"],
    ["audio_stream_present", "오디오 트랙"],
    ["vertical_1080x1920", "세로 1080×1920"],
    ["h264_video", "H.264 코덱"],
    ["mobile_compatible_pixel_format", "모바일 색상 형식"],
    ["aac_audio", "AAC 오디오"],
    ["audio_sample_rate_compatible", "오디오 샘플레이트"],
    ["audio_channel_count_present", "오디오 채널"],
    ["duration_in_shorts_range", "길이 1~180초"]
  ];
  var PLATFORMS = {
    youtube: "YouTube Shorts", instagram: "Instagram Reels", tiktok: "TikTok",
    facebook: "Facebook Reels", linkedin: "LinkedIn", naver_blog: "네이버 블로그", tistory: "티스토리"
  };
  var VARIANT_STATES = {
    queued: ["대기", "wait"], rendering: ["만드는 중", "make"], review_pending: ["승인 대기", "wait"],
    approved: ["승인됨", "done"], failed: ["실패", "alert"], rejected: ["반려", "alert"]
  };
  var ERRORS = {
    render_timeout: "렌더 시간 초과", worker_unavailable: "렌더 워커 꺼짐", video_quality_failed: "품질 검사 실패",
    tts_failed: "음성 생성 실패", ffmpeg_failed: "영상 합성 실패"
  };

  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function clock(v) {
    var t = Date.parse(v || "");
    if (isNaN(t)) return "";
    var d = new Date(t);
    return (d.getMonth() + 1) + "/" + d.getDate() + " " + String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
  }

  function pct(d) {
    var p = Number(d.percent != null ? d.percent : d.progress);
    return isNaN(p) ? "" : (p <= 1 ? Math.round(p * 100) : Math.round(p)) + "%";
  }

  /* Render progress from newest-first job events. */
  function renderProgress(events) {
    var list = (Array.isArray(events) ? events : []).slice().reverse();
    var reached = {}, failed = null, progress = null, attempt = null;
    list.forEach(function (e) {
      var d = e.details || {}, type = String(e.event_type || "");
      if (type === "render.started") { reached.started = true; failed = null; }
      if (type === "render.phase" && d.phase) { reached.started = true; reached[d.phase] = true; }
      if (type === "render.qa_passed" || type === "render.qa_failed") reached.quality_check = true;
      if (type === "render.completed") { PHASES.forEach(function (p) { reached[p.key] = true; }); failed = null; }
      if (type === "render.failed" || type === "render.qa_failed") failed = { type: type, error: d.error_type || (d.qa_error_codes && d.qa_error_codes[0]) || "", at: e.created_at };
      if (d.progress != null || d.percent != null) {
        var p = Number(d.percent != null ? d.percent : d.progress);
        if (!isNaN(p)) progress = p <= 1 ? Math.round(p * 100) : Math.round(p);
      }
      if (d.attempt != null) attempt = d.attempt;
    });
    var done = 0;
    PHASES.forEach(function (p, i) { if (reached[p.key]) done = i + 1; });
    /* The newest reached phase is the one running now (or the one that failed). */
    var steps = PHASES.map(function (p, i) {
      var state = "";
      if (reached.completed || i < done - 1) state = reached[p.key] || reached.completed ? "done" : "";
      else if (i === done - 1) state = failed ? "fail" : "now";
      return { key: p.key, label: p.label, state: state };
    });
    if (reached.completed) progress = 100;
    else if (progress == null && done) progress = Math.round((done / PHASES.length) * 100);
    return { steps: steps, done: done, failed: failed, progress: progress, attempt: attempt, started: !!reached.started, completed: !!reached.completed };
  }

  /* Pre-release checks from the newest QA event. */
  function qaChecks(events) {
    var qa = null;
    (Array.isArray(events) ? events : []).some(function (e) {
      if (e.event_type === "render.qa_passed" || e.event_type === "render.qa_failed") { qa = e.details || {}; return true; }
      return false;
    });
    if (!qa) return { known: false, items: QA_CHECKS.map(function (c) { return { key: c[0], label: c[1], state: "" }; }) };
    var bad = {};
    (qa.qa_error_codes || []).forEach(function (code) { bad[code] = true; });
    var extra = (qa.qa_error_codes || []).filter(function (code) { return !QA_CHECKS.some(function (c) { return c[0] === code; }); });
    return {
      known: true,
      passed: qa.qa_status === "passed",
      passedCount: qa.qa_passed_count, failedCount: qa.qa_failed_count,
      items: QA_CHECKS.map(function (c) { return { key: c[0], label: c[1], state: bad[c[0]] ? "fail" : "ok" }; })
        .concat(extra.map(function (code) { return { key: code, label: ERRORS[code] || code, state: "fail" }; }))
    };
  }

  function variantCard(v, canRetry) {
    var st = VARIANT_STATES[v.status] || [v.status || "확인 필요", ""];
    var meta = v.metadata || {};
    var size = meta.width && meta.height ? meta.width + "×" + meta.height : "";
    var role = meta.output_role === "original" ? "원본" : meta.output_role === "adaptation" ? "플랫폼 변환" : "";
    return '<div class="st-variant"><div class="st-variant-head"><b>' + esc(PLATFORMS[v.platform_id] || v.platform_id) + "</b>" +
      '<span class="pb-state is-' + st[1] + (st[1] === "alert" ? " is-alert" : "") + '">' + esc(st[0]) + "</span></div>" +
      '<div class="st-variant-meta">' + esc([size, role, v.locale, v.failure_code ? "오류 " + v.failure_code : "", clock(v.updated_at)].filter(Boolean).join(" · ")) + "</div>" +
      (v.status === "failed" && canRetry ? '<button type="button" class="pb-btn" data-st-retry="' + esc(v.variant_id) + '">이 버전 다시 만들기</button>' : "") +
      "</div>";
  }

  function defaultTab(item) {
    if (item.step >= 5) return "publish";
    if (item.step === 4) return "edit";
    return "make";
  }

  function view(item, ctx) {
    var c = cache[item.jobId] || {};
    var tab = ui.tab[item.jobId] || defaultTab(item);
    var tabs = [["make", "영상 제작"], ["edit", "영상 편집"], ["publish", "배포"]].map(function (t) {
      return '<button type="button" class="st-tab' + (tab === t[0] ? " is-on" : "") + '" data-st-tab="' + t[0] + '">' + t[1] + "</button>";
    }).join("");
    var body;
    if (c.error && !c.events) body = '<div class="st-note is-error">' + esc(c.error) + "</div>";
    else if (!c.events) body = '<div class="st-note">작업 기록을 불러오는 중…</div>';
    else if (tab === "make") body = makeView(item, c);
    else if (tab === "edit") body = editView(item, c);
    else body = publishView(item, c, ctx);
    return '<div class="st-head"><span class="st-kicker">쇼츠 트랙 · ' + item.no + "번 의뢰</span>" + '<span class="st-tabs" role="tablist">' + tabs + "</span>" +
      '<button type="button" class="st-refresh" data-st-refresh title="새로고침" aria-label="작업 기록 새로고침">↻</button></div>' + body;
  }

  function makeView(item, c) {
    var r = renderProgress(c.events);
    var stage = String(item.jobStage || "");
    var steps = r.steps.map(function (s) {
      return '<span class="st-step is-' + (s.state || "todo") + '"><i>' + (s.state === "done" ? "✓" : s.state === "fail" ? "!" : "") + "</i>" + s.label + "</span>";
    }).join('<span class="st-line"></span>');
    var note;
    if (r.failed) note = '<div class="st-note is-error"><b>렌더 실패</b> · ' + esc(ERRORS[r.failed.error] || r.failed.error || "원인 미상") + (r.failed.at ? " · " + esc(clock(r.failed.at)) : "") + (r.attempt != null ? " · 시도 " + esc(r.attempt) : "") + "<br>대본이나 설정을 고친 뒤 스튜디오에서 다시 제작 요청하세요.</div>";
    else if (!r.started && (stage === "queued" || stage === "")) note = '<div class="st-note">렌더 대기 중입니다. 집 PC 렌더 워커가 켜져 있어야 시작됩니다.</div>';
    else if (r.completed) note = '<div class="st-note is-ok">영상이 만들어졌습니다. 영상 편집 탭에서 출고 점검을 확인하세요.</div>';
    else note = '<div class="st-note">' + esc(r.steps[Math.max(0, r.done - 1)].label) + " 중" + (r.attempt != null ? " · 시도 " + esc(r.attempt) : "") + "</div>";
    var bar = '<div class="st-bar"><span style="width:' + Math.max(0, Math.min(100, r.progress || 0)) + '%"></span></div><div class="st-bar-label">' + (r.progress != null ? r.progress + "%" : "시작 전") + "</div>";
    var log = (c.events || []).slice(0, 6).map(function (e) {
      var d = e.details || {};
      var what = { "render.started": "렌더 시작", "render.phase": ({ generating: "영상 생성", quality_check: "품질 검사", persisting_media: "미디어 저장" })[d.phase] || d.phase, "render.progress": "진행 " + pct(d), "render.qa_passed": "출고 점검 통과", "render.qa_failed": "출고 점검 실패", "render.completed": "렌더 완료", "render.failed": "렌더 실패" }[e.event_type] || e.event_type;
      return "<li><time>" + esc(clock(e.created_at)) + "</time>" + esc(what) + "</li>";
    }).join("");
    return '<div class="st-steps">' + steps + "</div>" + bar + note +
      (log ? '<ol class="st-log">' + log + "</ol>" : "") +
      '<div class="st-actions"><button type="button" class="pb-btn is-primary" data-st-open-studio>타임라인에서 열기 ↓</button></div>';
  }

  function editView(item, c) {
    var qa = qaChecks(c.events);
    var chips = qa.items.map(function (q) {
      return '<span class="st-chip is-' + (q.state || "todo") + '">' + (q.state === "ok" ? "✓ " : q.state === "fail" ? "! " : "") + esc(q.label) + "</span>";
    }).join("");
    var head = qa.known
      ? (qa.passed ? '<div class="st-note is-ok">출고 점검 통과' : '<div class="st-note is-error">출고 점검에서 고칠 곳이 있습니다') + (qa.passedCount != null ? " · 통과 " + esc(qa.passedCount) + " / 실패 " + esc(qa.failedCount || 0) : "") + "</div>"
      : '<div class="st-note">아직 렌더 품질 검사 전입니다. 영상이 만들어지면 자동으로 점검합니다.</div>';
    var pv = ui.preview[item.jobId];
    var player = pv && pv.url ? '<video class="st-video" controls playsinline src="' + esc(pv.url) + '"></video><div class="st-variant-meta">비공개 서명 미리보기 · ' + esc(pv.expires || 300) + "초 동안 유효</div>"
      : pv && pv.error ? '<div class="st-note is-error">' + esc(pv.error) + "</div>" : "";
    return '<div class="st-sub">출고 점검 (렌더 직후 자동)</div>' + head + '<div class="st-chips">' + chips + "</div>" + player +
      '<div class="st-actions"><button type="button" class="pb-btn" data-st-preview>' + (pv && pv.loading ? "불러오는 중…" : "만든 영상 보기") + "</button>" +
      '<button type="button" class="pb-btn is-primary" data-st-open-studio>타임라인에서 편집 ↓</button></div>';
  }

  function publishView(item, c, ctx) {
    var role = ctx && ctx.role;
    var canRetry = role === "owner" || role === "admin" || role === "editor";
    var variants = Array.isArray(c.variants) ? c.variants : null;
    var cards = variants == null
      ? '<div class="st-note">' + esc(c.variantsError || "플랫폼별 버전을 불러오는 중…") + "</div>"
      : variants.length ? '<div class="st-variants">' + variants.map(function (v) { return variantCard(v, canRetry); }).join("") + "</div>"
        : '<div class="st-note">아직 플랫폼별 버전이 없습니다. 제작 요청 때 고른 플랫폼마다 렌더 후 자동으로 만들어집니다.</div>';
    var go = item.step >= 6 ? ["publishing", "04 게시에서 보기 →"] : ["review", "03 검토·승인으로 →"];
    return '<div class="st-sub">플랫폼별 버전 · 승인 전에는 게시되지 않습니다</div>' + cards +
      (c.retryMessage ? '<div class="st-note">' + esc(c.retryMessage) + "</div>" : "") +
      '<div class="st-actions"><button type="button" class="pb-btn is-primary" data-st-go="' + go[0] + '">' + go[1] + "</button></div>";
  }

  var bridge = null, current = null, host = null;

  function ctx() {
    var s = bridge && typeof bridge.state === "function" ? bridge.state() || {} : {};
    return { ws: s.active && s.active.workspace_id, role: s.active && s.active.member_role, sample: !!s.samplePreview };
  }

  function paint() {
    if (!host || !host.isConnected || !current) return;
    host.innerHTML = view(current, ctx());
  }

  function load(item, force) {
    var c = cache[item.jobId] || (cache[item.jobId] = {});
    var info = ctx();
    if (!bridge || typeof bridge.api !== "function" || !info.ws) { c.error = "로그인한 워크스페이스에서만 작업 기록을 볼 수 있습니다."; paint(); return; }
    if (c.loading || (!force && c.at && Date.now() - c.at < STALE_MS)) return;
    c.loading = true;
    var base = "/api/hosted/workspaces/" + encodeURIComponent(info.ws) + "/jobs/" + encodeURIComponent(item.jobId);
    Promise.allSettled([
      bridge.api(base + "/events?limit=50&offset=0"),
      bridge.api("/api/hosted/jobs/" + encodeURIComponent(item.jobId) + "/platform-variants")
    ]).then(function (res) {
      c.loading = false; c.at = Date.now();
      if (res[0].status === "fulfilled") { c.events = (res[0].value && res[0].value.items) || []; c.error = ""; }
      else c.error = "작업 기록을 불러오지 못했습니다. " + ((res[0].reason && res[0].reason.message) || "");
      if (res[1].status === "fulfilled") { c.variants = (res[1].value && res[1].value.items) || []; c.variantsError = ""; }
      else c.variantsError = "플랫폼별 버전을 불러오지 못했습니다.";
      paint();
    });
  }

  function schedule() {
    if (timer) window.clearTimeout(timer);
    timer = window.setTimeout(function () {
      timer = null;
      if (!host || !host.isConnected || !current) return;
      var stage = String(current.jobStage || "");
      if (stage === "queued" || stage === "rendering") { load(current, true); schedule(); }
    }, STALE_MS);
  }

  /* Called by the production board after every render. */
  function mount(el, item, nextBridge) {
    bridge = nextBridge || bridge;
    host = el; current = item;
    if (!el || !item || !item.jobId) return;
    paint();
    load(item, false);
    schedule();
  }

  /* Load the job into the studio timeline (it does not need to be in the recent list),
     unfold the folded timeline panel and scroll to it so the result is visible. */
  function openInStudio(item) {
    try { document.dispatchEvent(new CustomEvent("nexus:studio-tab", { detail: { tab: "nle" } })); } catch (_) {}
    document.dispatchEvent(new CustomEvent("nexus:studio-open-job", { detail: { jobId: item.jobId, stage: item.jobStage || "" } }));
    try { if (window.NexusStudioSimplify && window.NexusStudioSimplify.unfold) window.NexusStudioSimplify.unfold("studio-timeline-panel"); } catch (_) {}
    var panel = document.getElementById("studio-timeline-panel");
    if (panel) {
      panel.scrollIntoView({ block: "start", behavior: "smooth" });
      panel.classList.add("is-flash");
      window.setTimeout(function () { panel.classList.remove("is-flash"); }, 1600);
    }
    if (bridge && typeof bridge.say === "function") bridge.say((item.no ? item.no + "번 " : "") + "작업을 아래 스튜디오 타임라인에 열었습니다.");
  }

  function onClick(event) {
    var node = event.target instanceof Element ? event.target : null;
    if (!node || !host || !host.contains(node) || !current) return;
    var el, item = current;
    if ((el = node.closest("[data-st-tab]"))) { ui.tab[item.jobId] = el.dataset.stTab; paint(); return; }
    if (node.closest("[data-st-refresh]")) { load(item, true); return; }
    if (node.closest("[data-st-open-studio]")) { openInStudio(item); return; }
    if ((el = node.closest("[data-st-go]"))) { if (bridge && bridge.go) bridge.go(el.dataset.stGo); return; }
    if (node.closest("[data-st-preview]")) {
      var pv = ui.preview[item.jobId] = { loading: true };
      paint();
      bridge.api("/api/hosted/jobs/" + encodeURIComponent(item.jobId) + "/preview").then(function (r) {
        ui.preview[item.jobId] = { url: r && r.signed_url, expires: r && r.expires_in };
      }, function (e) {
        ui.preview[item.jobId] = { error: "아직 볼 수 있는 영상이 없습니다. " + ((e && e.message) || "") };
      }).then(paint);
      return pv;
    }
    if ((el = node.closest("[data-st-retry]"))) {
      var info = ctx(), c = cache[item.jobId] || (cache[item.jobId] = {});
      el.disabled = true;
      bridge.api("/api/hosted/workspaces/" + encodeURIComponent(info.ws) + "/jobs/" + encodeURIComponent(item.jobId) + "/variants/" + encodeURIComponent(el.dataset.stRetry) + "/retry", { method: "POST" })
        .then(function () { c.retryMessage = "다시 만들기를 요청했습니다. 렌더 워커가 처리하면 상태가 바뀝니다."; }, function (e) { c.retryMessage = "다시 만들기 요청 실패: " + ((e && e.message) || ""); })
        .then(function () { load(item, true); paint(); });
    }
  }

  document.addEventListener("click", onClick);

  window.NexusShortsTrack = { mount: mount, _renderProgress: renderProgress, _qaChecks: qaChecks, _view: view, _cache: cache };
})();
