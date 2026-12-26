/* ============================================================================
   NEXUS 02–05 Console v3 (2026-12-20)
   Renders the command bars, format workbench switch, approval queue filters,
   performance report (channel data-availability matrix + publish report) and
   the settings console. Talks to the workspace through window.NexusConsoleV3
   bridge provided by workspace.html; never replaces existing API contracts.
   ========================================================================== */
(function () {
  "use strict";

  var bridge = null;
  var bound = false;
  var reviewFilter = "all";

  /* Vector icons (UI UX Pro Max: no emoji as structural icons). */
  var SVG_ATTR = ' viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"';
  var ICON_BLOG = '<svg class="v3-svg"' + SVG_ATTR + '><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M8 13h8M8 17h5"/></svg>';
  var ICON_VIDEO = '<svg class="v3-svg"' + SVG_ATTR + '><rect x="2" y="5" width="14" height="14" rx="2"/><path d="m16 10 6-3v10l-6-3"/></svg>';
  function $(id) { return document.getElementById(id); }
  function qa(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function num(v) {
    if (v == null || v === "") return "—";
    return Number(v).toLocaleString("ko-KR", { maximumFractionDigits: 1 });
  }
  function timeText(v) {
    if (!v) return "";
    var d = new Date(v);
    if (Number.isNaN(d.getTime())) return String(v);
    return d.toLocaleString("ko-KR", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false });
  }
  function safeHttpUrl(v) {
    var raw = String(v == null ? "" : v).trim();
    if (!raw) return "";
    try {
      var u = new URL(raw, window.location.origin);
      return u.protocol === "https:" || u.protocol === "http:" ? u.toString() : "";
    } catch (_) { return ""; }
  }
  function st() { return bridge && typeof bridge.state === "function" ? bridge.state() || {} : {}; }

  var PLATFORM = {
    youtube: { label: "YouTube", icon: "▶" },
    tiktok: { label: "TikTok", icon: "♪" },
    instagram: { label: "Instagram", icon: "◎" },
    naver_blog: { label: "네이버 블로그", icon: "N" },
    tistory: { label: "티스토리", icon: "T" },
    threads: { label: "Threads", icon: "@" },
    facebook: { label: "Facebook", icon: "f" },
    linkedin: { label: "LinkedIn", icon: "in" }
  };
  function platformMeta(id) {
    var k = String(id || "").toLowerCase();
    return PLATFORM[k] || { label: id || "채널", icon: "◆" };
  }
  function isManualChannel(ch) {
    return Boolean(ch) && (ch.connection_mode === "manual" || ch.manual_registered === true);
  }
  function channelCapability(ch) {
    var p = String(ch && ch.platform || "").toLowerCase();
    if (!isManualChannel(ch)) {
      if (p === "youtube") return { text: "자동 업로드 가능 · 비공개 업로드 기본", tone: "is-green" };
      return { text: "OAuth 연결됨", tone: "is-green" };
    }
    if (p === "naver_blog") return { text: "워처 임시저장 · 직접 발행", tone: "is-blue" };
    if (p === "tistory") return { text: "직접 발행 · 발행 현황 기록", tone: "is-blue" };
    if (p === "tiktok") return { text: "직접 발행 · 자동 업로드는 OAuth 필요", tone: "is-blue" };
    if (p === "instagram") return { text: "직접 발행 · API 연동 준비 중", tone: "is-blue" };
    if (p === "youtube") return { text: "직접 발행 · 자동 업로드는 OAuth 연결 필요", tone: "is-blue" };
    return { text: ch.status_label || "수동 등록", tone: "is-blue" };
  }
  function externalLinkForChannel(ch) {
    var url = safeHttpUrl(ch && (ch.profile_url || ch.url));
    if (url) return url;
    if (!isManualChannel(ch) && String(ch && ch.platform || "").toLowerCase() === "youtube") return "https://studio.youtube.com";
    return "";
  }

  /* ======================================================================
     STUDIO
     ====================================================================== */
  function currentStudioMode() {
    var view = $("view-studio");
    var mode = view && view.dataset ? String(view.dataset.studioMode || "") : "";
    if (mode === "shorts" || mode === "blog") return mode;
    try {
      var saved = localStorage.getItem("nexus-studio-mode");
      if (saved === "shorts" || saved === "blog") return saved;
    } catch (_) {}
    return "blog";
  }

  function setStudioMode(mode, options) {
    var opts = options || {};
    var view = $("view-studio");
    if (!view) return;
    var next = mode === "shorts" || mode === "video" ? "shorts" : "blog";
    view.dataset.studioMode = next;
    view.dataset.studioFormat = next === "shorts" ? "video" : "blog";
    try { localStorage.setItem("nexus-studio-mode", next); } catch (_) {}
    qa("[data-studio-format-choice]", view).forEach(function (b) {
      var on = b.dataset.studioFormatChoice === next;
      b.classList.toggle("is-active", on);
      b.setAttribute("aria-pressed", String(on));
      var cta = b.querySelector(".v3-format-cta");
      if (cta) cta.textContent = on ? "선택됨 ✓" : "선택";
    });
    try {
      document.dispatchEvent(new CustomEvent("nexus:studio-mode-changed", { detail: { mode: next } }));
    } catch (_) {}
    if (opts.scroll !== false) {
      var target = (view.querySelector && view.querySelector(".studio-workspace-card")) || (next === "blog" ? $("naver-blog-panel") : $("studio-nle-editor"));
      if (target && target.scrollIntoView) {
        try { target.scrollIntoView({ behavior: opts.instant ? "auto" : "smooth", block: "start" }); } catch (_) { target.scrollIntoView(); }
      }
    }
    if (opts.announce !== false && bridge && typeof bridge.say === "function") {
      bridge.say(next === "blog"
        ? "블로그 작업대로 전환했습니다. 제휴 상품 링크와 블로그 패키지를 만들고 발행 대기열에 등록하세요."
        : "쇼츠 작업대로 전환했습니다. 후킹·장면 자막·음성을 만들고 제작 요청을 보내세요.");
    }
    syncStudioCommandState();
  }

  function studioSteps(state) {
    var topic = ($("topic") && $("topic").value || "").trim();
    var title = ($("studio-title") && $("studio-title").value || "").trim();
    var script = ($("studio-script") && $("studio-script").value || "").trim();
    var scenes = ($("studio-scenes") && $("studio-scenes").value || "").trim();
    var mode = currentStudioMode();
    var pkg = state.naverBlogPackage || null;
    var hookNode = $("nle-shorts-hook");
    var shortsBuilt = Boolean(hookNode && hookNode.dataset && hookNode.dataset.built === "true") || Boolean($("nle-shorts-apply") && !$("nle-shorts-apply").disabled);
    if (mode === "blog") {
      return [
        { label: "주제·제목 입력", done: Boolean(topic && title), next: !(topic && title) },
        { label: "본문·장면 메모 작성", done: Boolean(script || scenes), next: Boolean(topic && title) && !(script || scenes) },
        { label: "상품 링크·제휴 설정", done: Boolean(pkg), next: Boolean(script) && !pkg },
        { label: "네이버로 보내기 → 03 검토·승인", done: false, next: Boolean(pkg) }
      ];
    }
    return [
      { label: "주제·제목 입력", done: Boolean(topic && title), next: !(topic && title) },
      { label: "대본·장면 구성", done: Boolean(script && scenes), next: Boolean(topic && title) && !(script && scenes) },
      { label: "2초 후킹·장면 자막 만들기", done: Boolean(shortsBuilt), next: Boolean(script) && !shortsBuilt },
      { label: "채널 선택 후 제작 요청", done: false, next: Boolean(shortsBuilt) }
    ];
  }

  /* The "current topic" line under the studio heading. It is rebuilt on every sync,
     so a trend handed over from the map shows up even when the console was already
     rendered before the topic arrived. */
  function studioContextLine(topic, handoff) {
    var contextLine = "";
    if (topic || handoff && handoff.topic) {
      var region = handoff && handoff.region ? " · " + esc(handoff.region) : "";
      var src = handoff && handoff.platform ? " · " + esc(handoff.platform) : "";
      contextLine = '<div class="v3-topic-line"><span>현재 주제</span><b>' + esc(topic || handoff.topic) + '</b><span>' + region + src + "</span></div>";
    } else {
      contextLine = '<div class="v3-topic-line"><span class="muted">아직 주제가 없습니다. 아래 1번 원고 입력칸에 트렌드 주제를 입력하거나 <button type="button" class="v3-panel-link" data-goto="dashboard">01 발견에서 트렌드 선택</button></span></div>';
    }
    return contextLine;
  }

  function renderStudioCommand() {
    var host = $("studio-command");
    if (!host) return;
    var state = st();
    var data = state.data || {};
    var mode = currentStudioMode();
    var topic = ($("topic") && $("topic").value || "").trim();
    var badge = $("studio-format-badge");
    var recommended = badge && badge.dataset ? String(badge.dataset.format || "") : "";
    var handoff = state.studioHandoff || null;
    var jobs = Array.isArray(data.jobs) ? data.jobs : [];
    var pendingJobs = jobs.filter(function (j) { return j.approval_status === "pending" && j.stage === "review_pending"; }).length;
    var pendingBlogs = (state.reviewBlogItems || []).filter(function (it) {
      try { return window.NexusApprovalPreview && window.NexusApprovalPreview.isAwaitingApprovalBlogStatus(it.status); } catch (_) { return false; }
    }).length;
    var pendingTotal = pendingJobs + pendingBlogs;
    var steps = studioSteps(state);
    var blogPick = recommended === "blog" || (handoff && handoff.format === "blog");
    var shortsPick = recommended === "video" || (handoff && (handoff.format === "video" || handoff.format === "shorts"));
    var contextLine = studioContextLine(topic, handoff);

    host.innerHTML =
      '<div class="v3-headline">' +
        '<div>' +
          '<span class="v3-kicker">02 · 제작 — 제작 워크스페이스</span>' +
          '<h3 class="v3-title">무엇을 만들까요?</h3>' +
          '<p class="v3-sub">트렌드를 <b>블로그 글</b>이나 <b>쇼츠</b>로 골라 바로 작성하고, 완성하면 03 검토·승인으로 넘깁니다.</p>' +
          contextLine +
        '</div>' +
        '<div class="v3-chip-row">' +
          '<span class="v3-stat" data-studio-pending-count>승인 대기 <strong>' + pendingTotal + '</strong>건</span>' +
          '<button type="button" class="btn primary" data-goto="review">03 검토·승인으로 넘기기 →</button>' +
        '</div>' +
      '</div>' +
      '<div class="v3-grid-2">' +
        '<div class="v3-format-grid" role="group" aria-label="제작 포맷 선택">' +
          '<button type="button" class="v3-format-card' + (mode === "blog" ? " is-active" : "") + '" data-studio-format-choice="blog" aria-pressed="' + (mode === "blog") + '">' +
            '<span class="v3-format-icon" aria-hidden="true">' + ICON_BLOG + '</span>' +
            '<span class="v3-format-copy"><strong>블로그 글</strong><small>네이버 블로그 · 티스토리 · 제휴 상품 링크</small></span>' +
            (blogPick ? '<span class="v3-format-flag">인텔리전스 추천</span>' : '') +
            '<span class="v3-format-cta v3-format-flag is-pick">' + (mode === "blog" ? "선택됨 ✓" : "선택") + '</span>' +
          '</button>' +
          '<button type="button" class="v3-format-card' + (mode === "shorts" ? " is-active" : "") + '" data-studio-format-choice="shorts" aria-pressed="' + (mode === "shorts") + '">' +
            '<span class="v3-format-icon" aria-hidden="true">' + ICON_VIDEO + '</span>' +
            '<span class="v3-format-copy"><strong>쇼츠</strong><small>YouTube Shorts · TikTok · Instagram</small></span>' +
            (shortsPick ? '<span class="v3-format-flag">인텔리전스 추천</span>' : '') +
            '<span class="v3-format-cta v3-format-flag is-pick">' + (mode === "shorts" ? "선택됨 ✓" : "선택") + '</span>' +
          '</button>' +
        '</div>' +
        '<div>' +
          '<ol class="v3-steps" aria-label="제작 단계">' +
            steps.map(function (s, i) {
              return '<li class="' + (s.done ? "is-done" : s.next ? "is-next" : "") + '"><i>' + (s.done ? "✓" : String(i + 1)) + '</i><span>' + esc(s.label) + '</span></li>';
            }).join("") +
          '</ol>' +
          '<p class="v3-section-hint">' + (mode === "blog"
            ? "2. 상품 링크·제휴 설정 → 3. 블로그 패키지 생성 → 4. 네이버로 보내기. 등록한 글은 03 검토·승인의 ‘블로그 글 승인 대기’에 나타납니다."
            : "2. 후킹·장면 자막 만들기 → 3. 음성·이미지 소재 확인 → 4. 채널 선택 후 제작 요청. 만든 영상은 03 검토·승인의 최종 검수 대기에 나타납니다.") + '</p>' +
        '</div>' +
      '</div>';

    host.dataset.mode = mode;
  }

  function syncStudioCommandState() {
    var state = st();
    var line = document.querySelector("#studio-command .v3-topic-line");
    if (line) {
      var topicNow = ($("topic") && $("topic").value || "").trim();
      var handoffNow = state.studioHandoff || null;
      var key = [topicNow, handoffNow && handoffNow.topic, handoffNow && handoffNow.region, handoffNow && handoffNow.platform].join("|");
      if (line.dataset.topicKey !== key) {
        var holder = document.createElement("div");
        holder.innerHTML = studioContextLine(topicNow, handoffNow);
        var fresh = holder.firstElementChild;
        if (fresh) { fresh.dataset.topicKey = key; line.replaceWith(fresh); }
      }
    }
    var steps = studioSteps(state);
    qa("#studio-command .v3-steps li").forEach(function (li, i) {
      var s = steps[i];
      if (!s) return;
      li.className = s.done ? "is-done" : s.next ? "is-next" : "";
      var mark = li.querySelector("i");
      if (mark) mark.textContent = s.done ? "✓" : String(i + 1);
    });
    qa("[data-studio-format-choice]").forEach(function (b) {
      var on = b.dataset.studioFormatChoice === currentStudioMode();
      b.classList.toggle("is-active", on);
      b.setAttribute("aria-pressed", String(on));
      var cta = b.querySelector(".v3-format-cta");
      if (cta) cta.textContent = on ? "선택됨 ✓" : "선택";
    });
    /* The approval count uses the same draft-count rule as 03 검토·승인. */
    var pendingJobsNow = ((state.data && Array.isArray(state.data.jobs)) ? state.data.jobs : []).filter(function (j) { return j.approval_status === "pending" && j.stage === "review_pending"; }).length;
    var pendingBlogsNow = (state.reviewBlogItems || []).filter(function (it) {
      try { return window.NexusApprovalPreview && window.NexusApprovalPreview.isAwaitingApprovalBlogStatus(it.status); } catch (_) { return false; }
    }).length;
    var pendingStat = document.querySelector("#studio-command [data-studio-pending-count] strong");
    if (pendingStat) pendingStat.textContent = String(pendingJobsNow + pendingBlogsNow);
  }

  /* ======================================================================
     REVIEW — approval queue console
     ====================================================================== */
  function reviewCounts() {
    var state = st();
    var data = state.data || {};
    var jobs = Array.isArray(data.jobs) ? data.jobs : [];
    var pendingVideo = jobs.filter(function (j) { return j.approval_status === "pending" && j.stage === "review_pending"; }).length;
    var rejected = jobs.filter(function (j) { return j.approval_status === "rejected" && j.stage === "cancelled"; }).length;
    var trendPending = (data.trendApprovals || []).filter(function (x) { return x && x.status === "pending"; }).length;
    var blogPending = (state.reviewBlogItems || []).filter(function (it) {
      try { return window.NexusApprovalPreview && window.NexusApprovalPreview.isAwaitingApprovalBlogStatus(it.status); } catch (_) { return false; }
    }).length;
    return { pendingVideo: pendingVideo, rejected: rejected, trendPending: trendPending, blogPending: blogPending, total: pendingVideo + blogPending };
  }

  function renderReviewCommand() {
    var host = $("review-command");
    if (!host) return;
    var c = reviewCounts();
    var allCount = c.pendingVideo + c.blogPending + c.rejected;
    host.innerHTML =
      '<div class="v3-headline">' +
        '<div>' +
          '<span class="v3-kicker">03 · 검토·승인 — 승인 큐</span>' +
          '<h3 class="v3-title">초안을 한눈에 비교하고, 미리보기 → 승인 → 채널별 발행</h3>' +
          '<p class="v3-sub">영상과 블로그 초안을 한 큐에서 확인합니다. 모든 항목은 사람의 최종 승인 후에만 비공개 업로드·발행 대기열로 넘어갑니다.</p>' +
        '</div>' +
        '<div class="v3-chip-row">' +
          '<span class="v3-stat' + (c.total ? " is-warn" : "") + '">승인 대기 <strong>' + c.total + '</strong>건</span>' +
          '<button type="button" class="btn" data-goto="studio">02 제작에서 초안 만들기 →</button>' +
          '<button type="button" class="btn" data-goto="publishing">04 게시 현황 보기 →</button>' +
        '</div>' +
      '</div>' +
      '<div class="v3-chip-row" role="toolbar" aria-label="승인 큐 필터">' +
        '<div class="v3-tabs" role="tablist" aria-label="승인 초안 종류">' +
          '<button type="button" role="tab" class="v3-tab' + (reviewFilter === "all" ? " is-active" : "") + '" data-review-filter="all" aria-selected="' + (reviewFilter === "all") + '">전체 ' + allCount + '</button>' +
          '<button type="button" role="tab" class="v3-tab' + (reviewFilter === "video" ? " is-active" : "") + '" data-review-filter="video" aria-selected="' + (reviewFilter === "video") + '">' + ICON_VIDEO + ' 영상 ' + c.pendingVideo + '</button>' +
          '<button type="button" role="tab" class="v3-tab' + (reviewFilter === "blog" ? " is-active" : "") + '" data-review-filter="blog" aria-selected="' + (reviewFilter === "blog") + '">' + ICON_BLOG + ' 블로그 ' + c.blogPending + '</button>' +
          '<button type="button" role="tab" class="v3-tab' + (reviewFilter === "rejected" ? " is-active" : "") + '" data-review-filter="rejected" aria-selected="' + (reviewFilter === "rejected") + '">↩ 반려·수정 ' + c.rejected + '</button>' +
        '</div>' +
        '<span class="v3-stat">트렌드 1차 승인 대기 <strong>' + c.trendPending + '</strong>건</span>' +
      '</div>' +
      '<div class="v3-note"><b>승인 후 경로</b> · 영상 → YouTube 비공개 업로드 · TikTok 인박스 전달 / 블로그 → 승인 후 집 PC 워처가 네이버 임시저장, 티스토리는 직접 발행 · 결과는 <b>05 성과</b>의 발행 리포트에 기록됩니다.</div>';
  }

  function applyReviewFilter() {
    var view = $("view-review");
    if (!view) return;
    view.dataset.reviewFilter = reviewFilter;
    qa("#view-review [data-queue-kind]").forEach(function (node) {
      var kind = node.dataset.queueKind;
      var show = reviewFilter === "all" || kind === reviewFilter ||
        (reviewFilter === "video" && kind === "video") || (reviewFilter === "blog" && kind === "blog");
      node.hidden = !show;
    });
    var blogSection = $("review-blog-section");
    var listNode = $("review-list");
    if (listNode) listNode.style.display = reviewFilter === "blog" ? "none" : "";
    if (blogSection) {
      var blogVisibleCount = qa("#review-blog-queue [data-review-blog-item]").filter(function (n) { return !n.hidden; }).length;
      blogSection.style.display = (reviewFilter === "video" || reviewFilter === "rejected") ? "none" : "";
      var blogEmpty = $("review-blog-queue") && $("review-blog-queue").querySelector(".empty");
      if (blogEmpty && reviewFilter === "blog" && blogVisibleCount === 0) blogEmpty.hidden = false;
    }
    /* "현재 검토할 콘텐츠가 없습니다" is a video empty state: it stays out of the
       page when blog drafts are waiting and only appears under the 영상 filter. */
    var videoEmpty = view.querySelector("[data-review-video-empty]");
    if (videoEmpty) {
      var videoCards = qa("#review-list [data-queue-kind='video']").filter(function (n) { return !n.hidden; }).length;
      videoEmpty.hidden = !(reviewFilter === "video" && videoCards === 0);
    }
    qa("#review-command [data-review-filter]").forEach(function (b) {
      var on = b.dataset.reviewFilter === reviewFilter;
      b.classList.toggle("is-active", on);
      b.setAttribute("aria-selected", String(on));
    });
  }

  /* ======================================================================
     ANALYTICS — performance & publish report
     ====================================================================== */
  function analyticsStatusLabel(status) {
    return ({
      connected: "YouTube 연결됨",
      partial: "일부 지표만 수집",
      not_connected: "Analytics 연결 대기",
      scope_required: "Analytics 권한 추가 필요",
      reauth_required: "Google 재인증 필요",
      error: "조회 오류",
      channel_mismatch: "채널 불일치"
    })[status] || "연결 대기";
  }

  function renderAnalyticsCommand() {
    var host = $("analytics-command");
    if (!host) return;
    var state = st();
    var data = state.data || {};
    var an = data.analytics || {};
    var ok = an.status === "connected" || an.status === "partial";
    var kpis = $("analytics-kpis");
    if (kpis) {
      var kpiNote = $("analytics-kpi-note");
      if (!kpiNote) {
        kpiNote = document.createElement("div");
        kpiNote.id = "analytics-kpi-note";
        kpiNote.className = "v3-note";
        kpiNote.style.margin = "-4px 0 14px";
        kpis.insertAdjacentElement("afterend", kpiNote);
      }
      if (ok && Number(an.views || 0) === 0) {
        kpiNote.hidden = false;
        kpiNote.innerHTML = "<b>왜 0으로 보이나요?</b> 승인·공개 전 콘텐츠는 조회수가 집계되지 않고, YouTube Analytics는 <b>2일 지연(D-2)</b>으로 반영됩니다. 쇼츠를 공개로 전환한 뒤 이틀 후부터 숫자가 올라갑니다.";
      } else if (ok) {
        kpiNote.hidden = true;
      } else if (an.status === "reauth_required" || an.status === "scope_required" || an.status === "error") {
        kpiNote.hidden = false;
        kpiNote.innerHTML = "<b>YouTube 연결을 확인해 주세요.</b> 관리 › 워크스페이스 설정에서 YouTube 계정을 다시 연결하거나 권한을 추가하면 Analytics 지표가 다시 수집됩니다.";
      } else {
        kpiNote.hidden = false;
        kpiNote.innerHTML = "<b>아직 YouTube Analytics가 연결되지 않았습니다.</b> 관리 › 워크스페이스 설정에서 YouTube 계정을 연결하면 실제 조회수·시청 시간이 수집됩니다.";
      }
    }
    var tone = ok ? "is-green" : an.status === "reauth_required" || an.status === "scope_required" || an.status === "error" ? "is-rose" : "is-amber";
    var period = an.period_start && an.period_end ? esc(an.period_start) + " ~ " + esc(an.period_end) + " (28일)" : "최근 완료 28일";
    var updated = an.updated_at ? timeText(an.updated_at) : "";
    host.innerHTML =
      '<div class="v3-headline">' +
        '<div>' +
          '<span class="v3-kicker">05 · 성과 — 성과·발행 리포트</span>' +
          '<h3 class="v3-title">채널별 수집 가능 상태와 발행 실적</h3>' +
          '<p class="v3-sub">YouTube는 Analytics API로 실제 지표를 수집하고(2일 지연 집계), 수동 등록 채널은 외부 조회수를 가져오지 못하므로 <b>발행 이력 중심</b>으로 보여줍니다. 수집할 수 없는 숫자는 0으로 표시하지 않습니다.</p>' +
        '</div>' +
        '<div class="v3-chip-row">' +
          '<span class="v3-badge ' + tone + '">' + esc(analyticsStatusLabel(an.status)) + '</span>' +
          '<span class="v3-stat">기준 기간 <strong style="font-size:11px">' + period + '</strong></span>' +
          (updated ? '<span class="v3-stat">마지막 수집 <strong style="font-size:11px">' + esc(updated) + '</strong></span>' : '') +
        '</div>' +
      '</div>';
  }

  function renderAnalyticsMatrix() {
    var host = $("analytics-channel-matrix");
    if (!host) return;
    var state = st();
    var data = state.data || {};
    var an = data.analytics || {};
    var channels = Array.isArray(data.channels) ? data.channels.slice() : [];
    var ytResults = Array.isArray(an.channels) ? an.channels : [];
    var ok = an.status === "connected" || an.status === "partial";
    var pill = $("analytics-channel-pill");
    if (pill) {
      var oauthCount = channels.filter(function (c) { return !isManualChannel(c); }).length;
      var manualCount = channels.length - oauthCount;
      pill.textContent = "실시간 " + oauthCount + " · 수동 등록 " + manualCount;
    }
    if (!channels.length) {
      host.innerHTML = '<div class="empty v3-empty-cta"><b>연결된 채널이 없습니다</b><span>관리 › 워크스페이스 설정에서 YouTube OAuth 연결 또는 수동 채널 등록을 먼저 진행하세요.</span><button type="button" class="btn primary" data-goto="settings">설정에서 채널 연결 →</button></div>';
      return;
    }
    var rows = channels.map(function (ch) {
      var meta = platformMeta(ch.platform);
      var manual = isManualChannel(ch);
      var link = externalLinkForChannel(ch);
      var caps = channelCapability(ch);
      var isYoutubeOauth = !manual && String(ch.platform || "").toLowerCase() === "youtube";
      var name = esc(ch.display_name || meta.label || ch.platform);
      var badges = '<span class="v3-badge ' + (manual ? "is-blue" : "is-green") + '">' + (manual ? "수동 등록" : "OAuth 연결") + '</span>' +
        (manual ? '' : '<span class="v3-badge is-green">실시간 지표</span>');
      var mid = "";
      var side = "";
      if (isYoutubeOauth) {
        var yt = ytResults.find(function (c) { return String(c.channel_id || "") === String(ch.channel_id || "") || String(c.display_name || "") === String(ch.display_name || ""); }) || ytResults[0] || null;
        var metricLine = ok
          ? "조회수 " + num(an.views) + " · 시청 " + num(an.watch_minutes) + "분 · 구독자 " + num(an.subscriber_count) + " · 참여율 " + (an.engagement_rate == null ? "—" : num(an.engagement_rate) + "%")
          : "아직 집계된 지표가 없습니다 — 공개 후 D-2 집계로 반영됩니다.";
        var zeroNote = ok && Number(an.views || 0) === 0 ? " <span class=\"v3-badge is-amber\">집계 중 · 공개 후 반영</span>" : "";
        mid = '<div class="v3-matrix-mid"><b>' + metricLine + zeroNote + '</b><span>수집 항목 · YouTube Analytics API (2일 지연 집계, 최근 28일)</span>' +
          (yt && yt.status && yt.status !== "connected" ? '<span>채널 상태: ' + esc(yt.status) + '</span>' : '') +
          (an.updated_at ? '<span>마지막 수집 ' + esc(timeText(an.updated_at)) + (an.source ? " · " + esc(an.source) : "") + '</span>' : '') +
          '</div>';
        side = '<div class="v3-matrix-side"><span class="v3-badge ' + (ok ? "is-green" : "is-amber") + '">' + esc(analyticsStatusLabel(an.status)) + '</span>' +
          (link ? '<a class="v3-panel-link" href="' + esc(link) + '" target="_blank" rel="noopener noreferrer">YouTube Studio 열기 ↗</a>' : '') + '</div>';
      } else {
        mid = '<div class="v3-matrix-mid"><b>외부 조회수 자동 수집 불가 — 발행 이력 기준으로 집계</b><span>' + esc(caps.text) + '</span>' +
          '<span>' + (manual ? '수동 등록 채널은 플랫폼 지표 API가 연결되지 않아 방문자·조회수를 가져오지 않습니다.' : '이 채널의 지표 API는 아직 연결되지 않았습니다.') + '</span></div>';
        side = '<div class="v3-matrix-side"><span class="v3-badge is-amber">발행 이력만 추적</span>' +
          (link ? '<a class="v3-panel-link" href="' + esc(link) + '" target="_blank" rel="noopener noreferrer">채널 열기 ↗</a>' : '') + '</div>';
      }
      return '<div class="v3-matrix-row" data-analytics-channel="' + esc(ch.channel_id || ch.platform) + '">' +
        '<span class="v3-matrix-icon" aria-hidden="true">' + esc(meta.icon) + '</span>' +
        '<div class="v3-matrix-main"><b>' + name + ' ' + badges + '</b><small>' + esc(meta.label) + (ch.handle ? ' · @' + esc(String(ch.handle).replace(/^@/, '')) : '') + (ch.is_active === false ? ' · 비활성' : '') + '</small></div>' +
        mid + side + '</div>';
    }).join("");
    host.innerHTML = rows;
  }

  function renderAnalyticsPublish() {
    var host = $("analytics-publish-report");
    if (!host) return;
    var state = st();
    var data = state.data || {};
    var reports = Array.isArray(data.publishReports) ? data.publishReports : [];
    var jobs = Array.isArray(data.jobs) ? data.jobs : [];
    var overview = data.overview || {};
    // Server totals cover all publish records; the list itself is capped by the API limit.
    var totals = data.publishTotals && data.publishTotals.summary ? data.publishTotals : null;
    var counts = { published: 0, draft_saved: 0, failed: 0 };
    var byChannel = {};
    if (totals) {
      counts.published = Number(totals.summary.published || 0);
      counts.draft_saved = Number(totals.summary.draft_saved || 0);
      counts.failed = Number(totals.summary.failed || 0);
      var buckets = totals.by_channel || {};
      Object.keys(buckets).forEach(function (key) {
        var b = buckets[key] || {};
        var published = Number(b.published || 0), draft = Number(b.draft_saved || 0), failed = Number(b.failed || 0);
        byChannel[key] = { published: published, draft_saved: draft, failed: failed, total: Number(b.total != null ? b.total : published + draft + failed + Number(b.uploaded_private || 0) + Number(b.inbox_delivered || 0)) };
      });
    } else {
      reports.forEach(function (r) { if (counts[r.status] != null) counts[r.status] += 1; });
      reports.forEach(function (r) {
        var key = String(r.channel || "naver_blog");
        if (!byChannel[key]) byChannel[key] = { published: 0, draft_saved: 0, failed: 0, total: 0 };
        byChannel[key].total += 1;
        if (byChannel[key][r.status] != null) byChannel[key][r.status] += 1;
      });
    }
    var statusLabel = { published: "발행 완료", draft_saved: "임시저장", failed: "실패" };
    var statusTone = { published: "is-green", draft_saved: "is-amber", failed: "is-rose" };
    var channelRows = Object.keys(byChannel).map(function (key) {
      var meta = platformMeta(key);
      var b = byChannel[key];
      return '<tr><td>' + esc(meta.label) + '</td><td class="num">' + b.published + '</td><td class="num">' + b.draft_saved + '</td><td class="num">' + b.failed + '</td><td class="num">' + b.total + '</td></tr>';
    }).join("");
    var reportRows = reports.slice(0, 10).map(function (r) {
      var meta = platformMeta(r.channel);
      var link = safeHttpUrl(r.editor_url);
      var tone = statusTone[r.status] || "";
      var label = statusLabel[r.status] || r.status || "기록";
      return '<div class="v3-report-row"><span class="v3-matrix-icon" aria-hidden="true">' + esc(meta.icon) + '</span>' +
        '<div><b>' + esc(r.title || "제목 없는 발행 기록") + '</b><small>' + esc(meta.label) + ' · ' + esc(timeText(r.saved_at || r.created_at)) + (r.error ? ' · ' + esc(String(r.error).slice(0, 80)) : '') + '</small></div>' +
        '<div class="v3-report-side"><span class="v3-badge ' + tone + '">' + esc(label) + '</span>' +
        (link ? '<a class="v3-panel-link" href="' + esc(link) + '" target="_blank" rel="noopener noreferrer">글 열기 ↗</a>' : '') + '</div></div>';
    }).join("");
    var jobRows = jobs.slice(0, 8).map(function (j) {
      var meta = platformMeta((data.channels || []).find(function (c) { return c.channel_id === j.channel_id; }) && ((data.channels || []).find(function (c) { return c.channel_id === j.channel_id; }) || {}).platform);
      var stage = j.stage || "";
      var stageLabel = stage === "published" ? "게시 완료" : stage === "review_pending" ? "승인 대기" : stage === "queued" ? "제작 대기" : stage === "rendered" ? "렌더 완료" : stage === "cancelled" ? "반려·취소" : stage || "상태 미정";
      var tone = stage === "published" ? "is-green" : stage === "review_pending" ? "is-amber" : stage === "cancelled" ? "is-rose" : "is-blue";
      return '<div class="v3-report-row"><span class="v3-matrix-icon" aria-hidden="true">' + ICON_VIDEO + '</span>' +
        '<div><b>' + esc(j.title || j.topic || "제목 미정") + '</b><small>' + esc(meta.label) + ' · ' + esc(timeText(j.created_at)) + '</small></div>' +
        '<div class="v3-report-side"><span class="v3-badge ' + tone + '">' + esc(stageLabel) + '</span><button type="button" class="v3-panel-link" data-goto="review">03 검토·승인에서 보기</button></div></div>';
    }).join("");

    host.innerHTML =
      '<div class="v3-panel-head"><div><h3>발행 리포트</h3><p>승인 후 외부에 발행된 기록과 제작 작업 현황입니다. 수동 등록 채널은 이 발행 이력이 성과의 기준이 됩니다.</p></div>' +
        '<button type="button" class="v3-panel-link" data-goto="publishing">게시·등록 현황 전체 보기 →</button></div>' +
      '<div class="v3-chip-row">' +
        '<span class="v3-stat is-ok">발행 완료 <strong>' + counts.published + '</strong></span>' +
        '<span class="v3-stat">임시저장 <strong>' + counts.draft_saved + '</strong></span>' +
        '<span class="v3-stat' + (counts.failed ? " is-rose" : "") + '">실패 <strong>' + counts.failed + '</strong></span>' +
        '<span class="v3-stat">제작 작업 <strong>' + (overview.job_count != null ? overview.job_count : jobs.length) + '</strong></span>' +
        '<span class="v3-stat">승인 대기 <strong>' + (overview.review_pending_count != null ? overview.review_pending_count : jobs.filter(function (j) { return j.stage === "review_pending"; }).length) + '</strong></span>' +
      '</div>' +
      (channelRows
        ? '<div class="v3-table-wrap"><table class="v3-table"><thead><tr><th>채널</th><th class="num">발행 완료</th><th class="num">임시저장</th><th class="num">실패</th><th class="num">합계</th></tr></thead><tbody>' + channelRows + '</tbody></table></div>'
        : '<div class="empty v3-empty-cta"><b>아직 외부 발행 기록이 없습니다</b><span>03 검토·승인에서 첫 글을 승인하면 집 PC 워처가 발행을 진행하고, 결과가 이 표에 채널별로 기록됩니다.</span><button type="button" class="btn primary" data-goto="review">03 검토·승인으로 이동 →</button></div>') +
      (reportRows ? '<div class="v3-report-list">' + reportRows + '</div>' : '') +
      (jobRows ? '<div class="v3-panel-head" style="margin-top:4px"><div><h3 style="font-size:12px">최근 제작 작업</h3></div></div><div class="v3-report-list">' + jobRows + '</div>' : '');
  }

  /* ======================================================================
     SETTINGS — workspace settings console
     ====================================================================== */
  function renderSettingsCommand() {
    var host = $("settings-command");
    if (!host) return;
    var state = st();
    var data = state.data || {};
    var channels = Array.isArray(data.channels) ? data.channels : [];
    var manual = channels.filter(isManualChannel);
    var oauth = channels.filter(function (c) { return !isManualChannel(c); });
    var autoUpload = oauth.filter(function (c) { return String(c.platform || "").toLowerCase() === "youtube" && c.is_active !== false; }).length;
    host.innerHTML =
      '<div class="v3-headline">' +
        '<div>' +
          '<span class="v3-kicker">관리 · 설정 — 워크스페이스 설정 콘솔</span>' +
          '<h3 class="v3-title">채널 연결과 자동화 규칙을 한눈에</h3>' +
          '<p class="v3-sub">OAuth 연결(자동 업로드 가능)과 수동 등록(직접 발행·워처)을 구분해 보여줍니다. 공개 자동 게시는 어떤 채널에서도 허용되지 않습니다.</p>' +
          '<div class="v3-jump" aria-label="설정 섹션 바로가기">' +
            '<a href="#settings-platform-section" data-v3-jump="settings-platform-section">플랫폼 연결 상태</a>' +
            '<a href="#settings-accounts-section" data-v3-jump="settings-accounts-section">연결된 계정·게시 채널</a>' +
            '<a href="#manual-channel-panel" data-v3-jump="manual-channel-panel">수동 계정 · 블로그 등록</a>' +
            '<a href="#settings-rules-section" data-v3-jump="settings-rules-section">자동화·발행 규칙</a>' +
            '<a href="#ai-studio-settings" data-v3-jump="ai-studio-settings">AI Studio 서버</a>' +
            '<a href="#settings-layout-section" data-v3-jump="settings-layout-section">화면·레이아웃</a>' +
          '</div>' +
        '</div>' +
        '<div class="v3-chip-row">' +
          '<span class="v3-stat is-ok">OAuth 연결 <strong>' + oauth.length + '</strong></span>' +
          '<span class="v3-stat">수동 등록 <strong>' + manual.length + '</strong></span>' +
          '<span class="v3-stat">자동 업로드 가능 <strong>' + autoUpload + '</strong></span>' +
          '<span class="v3-stat is-rose">공개 자동 게시 <strong style="font-size:11px">차단</strong></span>' +
        '</div>' +
      '</div>';
  }

  function decorateSettings() {
    var settingsView = $("view-settings");
    if (!settingsView) return;
    // Platform status cards: classify connected / manual / coming-soon for prioritised styling.
    qa("#social-platforms .card").forEach(function (card) {
      var text = card.textContent || "";
      card.classList.remove("v3-platform-coming", "v3-platform-connected", "v3-platform-manual");
      var pill = card.querySelector(".pill");
      var pillText = pill ? pill.textContent || "" : "";
      var hasConnected = /연결됨/.test(pillText);
      var hasManual = /수동\s*[1-9]/.test(pillText);
      if (hasConnected) card.classList.add("v3-platform-connected");
      else if (hasManual) card.classList.add("v3-platform-manual");
      else if (/연동 준비 중|운영자 설정 필요/.test(pillText)) card.classList.add("v3-platform-coming");
      else if (/수동 등록 가능|연결 가능/.test(pillText)) card.classList.add("v3-platform-manual");
      else card.classList.add("v3-platform-coming");
    });
    // Capability badges on the two legacy lists (#connections / #social-channels).
    function addBadges(container, mode) {
      if (!container) return;
      qa(".item", container).forEach(function (row) {
        if (row.dataset.v3Decorated === "true") return;
        row.dataset.v3Decorated = "true";
        var nameNode = row.querySelector("b");
        var nameText = nameNode ? nameNode.textContent || "" : "";
        var platform = "";
        Object.keys(PLATFORM).forEach(function (key) {
          if (!platform && nameText.indexOf(PLATFORM[key].label + " ·") === 0) platform = key;
        });
        if (!platform) return;
        var manual = mode === "manual" || row.dataset.connectionMode === "manual" || row.classList.contains("manual-channel-item");
        var cap = channelCapability({ platform: platform, connection_mode: manual ? "manual" : "oauth" });
        var badges = row.querySelector(".v3-cap-badges");
        if (!badges) {
          badges = document.createElement("div");
          badges.className = "v3-cap-badges";
          var detail = row.querySelector(".item-main") || row;
          detail.appendChild(badges);
        }
        badges.innerHTML = '<span class="v3-badge ' + (manual ? "is-blue" : "is-green") + '">' + (manual ? "수동 등록" : "OAuth 연결") + '</span>' +
          '<span class="v3-badge ' + cap.tone + '">' + esc(cap.text) + '</span>';
      });
    }
    addBadges($("connections"));
    addBadges($("social-channels"));
  }

  /* ======================================================================
     SYNC + EVENT WIRING
     ====================================================================== */
  var syncScheduled = false;
  function sync() {
    if (!bridge || syncScheduled) return;
    syncScheduled = true;
    window.requestAnimationFrame(function () {
      syncScheduled = false;
      try {
        var view = (document.querySelector(".view.active") || {}).id || "";
        if ($("studio-command")) { if (!qa("#studio-command .v3-format-card").length) renderStudioCommand(); else syncStudioCommandState(); }
        if (view === "view-review" || qa("#review-command .v3-tab").length) { renderReviewCommand(); applyReviewFilter(); }
        if (view === "view-analytics") { renderAnalyticsCommand(); renderAnalyticsMatrix(); renderAnalyticsPublish(); }
        if (view === "view-settings") { renderSettingsCommand(); decorateSettings(); }
      } catch (err) {
        if (window.console && console.warn) console.warn("NexusConsoleV3 sync failed", err);
      }
    });
  }

  function bind() {
    if (bound) return;
    bound = true;
    document.addEventListener("click", function (event) {
      var node = event.target instanceof Element ? event.target : null;
      if (!node) return;
      var formatBtn = node.closest("[data-studio-format-choice]");
      if (formatBtn) {
        event.preventDefault();
        setStudioMode(formatBtn.dataset.studioFormatChoice);
        return;
      }
      var filterBtn = node.closest("button[data-review-filter]");
      if (filterBtn && filterBtn.closest("#review-command")) {
        event.preventDefault();
        reviewFilter = filterBtn.dataset.reviewFilter || "all";
        applyReviewFilter();
        renderReviewCommand();
        return;
      }
      var refreshBtn = node.closest("[data-v3-analytics-refresh]");
      if (refreshBtn) {
        event.preventDefault();
        var legacy = $("refresh-analytics");
        if (legacy) legacy.click();
        return;
      }
      var jump = node.closest("[data-v3-jump]");
      if (jump) {
        event.preventDefault();
        var target = $(jump.dataset.v3Jump);
        if (target && target.scrollIntoView) {
          try { target.scrollIntoView({ behavior: "smooth", block: "start" }); } catch (_) { target.scrollIntoView(); }
        }
      }
    }, true);
    ["topic", "studio-title", "studio-script", "studio-scenes"].forEach(function (id) {
      var input = $(id);
      if (input) {
        input.addEventListener("input", function () { syncStudioCommandState(); });
        input.addEventListener("change", function () { syncStudioCommandState(); });
      }
    });
    ["nle-shorts-build", "nle-shorts-apply", "naver-blog-generate"].forEach(function (id) {
      var btn = $(id);
      if (btn) btn.addEventListener("click", function () { window.setTimeout(syncStudioCommandState, 60); });
    });
    document.addEventListener("nexus:studio-mode-changed", function () { syncStudioCommandState(); });
    window.addEventListener("resize", function () { /* layout only; nothing to recompute */ });
  }

  function init(nextBridge) {
    bridge = nextBridge || null;
    bind();
    var view = $("view-studio");
    if (view && !view.dataset.studioMode) {
      var mode = currentStudioMode();
      view.dataset.studioMode = mode;
      view.dataset.studioFormat = mode === "shorts" ? "video" : "blog";
    }
    sync();
  }

  window.NexusConsoleV3 = {
    init: init,
    sync: sync,
    setStudioMode: setStudioMode,
    getStudioMode: currentStudioMode,
    getReviewFilter: function () { return reviewFilter; },
    setReviewFilter: function (f) { reviewFilter = f || "all"; applyReviewFilter(); renderReviewCommand(); }
  };
})();
