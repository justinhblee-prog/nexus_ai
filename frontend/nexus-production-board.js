/* NEXUS production board (02 제작).
   Every production request -- a trend saved to the topic queue, a video job or a blog
   draft -- gets a stable number 1..N in arrival order. The number's colour shows how far
   the request has come (new -> checked -> making -> editing -> waiting approval ->
   published), a request can be excluded and restored, and shorts and blog requests run
   on their own lanes: shorts go script -> video -> video edit, blogs go outline ->
   draft -> text edit, both then approval and publishing.
   Checked / excluded / kind choices are kept per workspace in this browser. */
(function () {
  "use strict";

  var bridge = null;
  var ui = { view: "list", kind: "all", filter: "all", selected: "", picked: {} };
  var STAGES = {
    shorts: ["의뢰", "대본", "영상 제작", "영상 편집", "승인 대기", "배포"],
    blog: ["의뢰", "개요", "원고", "글 편집", "승인 대기", "발행"]
  };
  var TONES = ["new", "seen", "make", "edit", "wait", "done"];

  function st() { return bridge && typeof bridge.state === "function" ? bridge.state() || {} : {}; }
  function $(id) { return document.getElementById(id); }
  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function norm(v) { return String(v || "").trim().toLocaleLowerCase(); }
  function time(v) { var t = Date.parse(v || ""); return isNaN(t) ? 0 : t; }

  function storeKey() {
    var s = st();
    var ws = s.active && s.active.workspace_id ? s.active.workspace_id : "demo";
    return "nexus-production-board:" + ws;
  }
  function loadMarks() {
    try {
      var raw = JSON.parse(window.localStorage.getItem(storeKey()) || "{}");
      return { seen: raw.seen || {}, excluded: raw.excluded || {}, kind: raw.kind || {}, first: raw.first || {} };
    } catch (_) { return { seen: {}, excluded: {}, kind: {}, first: {} }; }
  }
  function saveMarks(marks) {
    try { window.localStorage.setItem(storeKey(), JSON.stringify(marks)); } catch (_) {}
  }

  function guessKind(text) {
    return /blog|naver|tistory|블로그|티스토리|네이버/i.test(String(text || "")) ? "blog" : "shorts";
  }

  /* Stage 1..6 and a short label for a video job. */
  function jobStage(job) {
    var s = norm(job.stage), a = norm(job.approval_status);
    if (s === "published") return { step: 6, label: "배포됨", tone: "done" };
    if (s === "approved" || s === "uploading" || a === "approved") return { step: 6, label: "배포 중", tone: "done" };
    if (s === "review_pending") return { step: 5, label: "승인 대기", tone: "wait" };
    if (s === "cancelled" || s === "rejected" || a === "rejected") return { step: 4, label: "수정 필요", tone: "edit", alert: true };
    if (s === "rendered") return { step: 4, label: "편집·검수", tone: "edit" };
    if (s === "failed") return { step: 3, label: "제작 실패", tone: "make", alert: true };
    if (s === "rendering") return { step: 3, label: "렌더 중", tone: "make" };
    return { step: 3, label: "제작 대기", tone: "make" };
  }
  function blogStage(item) {
    var s = norm(item.status);
    if (s === "published") return { step: 6, label: "발행됨", tone: "done" };
    if (s === "approved") return { step: 6, label: "발행 대기", tone: "done" };
    if (s === "rejected") return { step: 4, label: "수정 필요", tone: "edit", alert: true };
    if (s === "pending" || s === "queued" || s === "ready" || s === "approved_local") return { step: 5, label: "승인 대기", tone: "wait" };
    return { step: 4, label: "글 편집", tone: "edit" };
  }

  /* Builds the numbered request list from the workspace data. A topic that already has
     a job or a blog draft with the same title shows that later stage instead. */
  function collect() {
    var s = st(), data = s.data || {}, marks = loadMarks();
    var byTopic = {};
    var items = [];
    function add(item) {
      var key = norm(item.title);
      if (key && byTopic[key]) {
        var prev = byTopic[key];
        if (item.step > prev.step) {
          prev.rejected = !!item.rejected; prev.step = item.step; prev.label = item.label; prev.tone = item.tone; prev.alert = item.alert;
          prev.jobId = item.jobId || prev.jobId; prev.blogId = item.blogId || prev.blogId;
          if (item.kindFixed) { prev.kind = item.kind; prev.kindFixed = true; }
        }
        /* Two channel drafts (Naver + Tistory) of one topic merge into one board
           row, but "승인 대기" counts drafts, so remember how many drafts it has. */
        if (item.blogDraft) prev.blogDrafts = (prev.blogDrafts || 0) + 1;
        prev.created = Math.min(prev.created || item.created, item.created || prev.created);
        return;
      }
      if (item.blogDraft) item.blogDrafts = 1;
      items.push(item);
      if (key) byTopic[key] = item;
    }
    (Array.isArray(data.topics) ? data.topics : []).forEach(function (t) {
      var id = "t:" + (t.topic_id || t.topic);
      add({ id: id, title: String(t.topic || "").trim(), region: t.region || "GLOBAL", source: t.source_name || t.source || "",
        created: time(t.created_at), step: 1, label: "새 의뢰", tone: "new", kind: guessKind([t.category, t.source_name, t.source].join(" ")) });
    });
    (Array.isArray(data.jobs) ? data.jobs : []).forEach(function (j) {
      var stage = jobStage(j);
      add({ id: "j:" + j.job_id, jobId: j.job_id, jobStage: j.stage, title: String(j.topic || j.title || "").trim(), region: j.region || "",
        source: j.platform || "", created: time(j.created_at), step: stage.step, label: stage.label, tone: stage.tone, alert: stage.alert,
        kind: "shorts", kindFixed: true, rejected: norm(j.stage) === "cancelled" || norm(j.approval_status) === "rejected" });
    });
    (Array.isArray(s.reviewBlogItems) ? s.reviewBlogItems : []).forEach(function (b) {
      var stage = blogStage(b);
      add({ id: "b:" + (b.post_id || b.draft_id || b.id || b.title), blogId: b.post_id || b.draft_id || b.id, title: String(b.topic || b.title || "").trim(), region: b.region || "",
        source: b.platform || "블로그", created: time(b.created_at), step: stage.step, label: stage.label, tone: stage.tone, alert: stage.alert,
        kind: "blog", kindFixed: true, blogDraft: true, rejected: norm(b.status) === "rejected" || norm(b.status) === "cancelled" });
    });
    var current = norm($("topic") && $("topic").value);
    items = items.filter(function (it) { return it.title; });
    /* Requests that show up after the board was first filled go to the end, so the
       numbers people already know never move. */
    var known = Object.keys(marks.first).map(function (k) { return marks.first[k]; });
    var tail = known.length ? Math.max.apply(null, known) : 0;
    items.sort(function (a, b) { return (a.created - b.created) || a.title.localeCompare(b.title); });
    items.forEach(function (it) {
      if (!it.kindFixed && marks.kind[it.id]) it.kind = marks.kind[it.id];
      if (it.step === 1 && current && norm(it.title) === current) { it.step = 2; it.label = it.kind === "blog" ? "개요 작성" : "대본 작성"; it.tone = "seen"; }
      if (it.step === 1 && marks.seen[it.id]) { it.tone = "seen"; it.label = "확인함"; }
      it.excluded = !!marks.excluded[it.id] || !!it.rejected;
      if (!marks.first[it.id]) {
        var at = it.created || Date.now();
        if (known.length) { tail += 1; at = Math.max(at, tail); }
        marks.first[it.id] = at;
      }
      it.order = marks.first[it.id];
    });
    saveMarks(marks);
    items.sort(function (a, b) { return (a.order - b.order) || a.title.localeCompare(b.title); });
    items.forEach(function (it, i) { it.no = i + 1; });
    return items;
  }

  function visible(items) {
    return items.filter(function (it) {
      if (ui.kind !== "all" && it.kind !== ui.kind) return false;
      if (ui.filter === "excluded") return it.excluded;
      if (it.excluded) return ui.filter === "all";
      if (ui.filter === "new") return it.step === 1 && it.tone === "new";
      if (ui.filter === "doing") return it.step >= 1 && it.step <= 4 && !(it.step === 1 && it.tone === "new");
      if (ui.filter === "wait") return it.step === 5;
      if (ui.filter === "stale") return it.step <= 4 && it.created && Date.now() - it.created > 3 * 86400000;
      if (ui.filter === "done") return it.step === 6;
      if (/^s\d$/.test(ui.filter)) return it.step === Number(ui.filter.slice(1));
      return true;
    });
  }

  function typeBadge(kind) {
    return kind === "blog" ? '<span class="pb-type is-blog">블로그</span>' : '<span class="pb-type is-shorts">쇼츠</span>';
  }
  function dots(it) {
    var html = "";
    for (var k = 1; k <= 6; k += 1) html += '<i class="' + (k < it.step || it.step === 6 ? "is-done" : k === it.step ? "is-now" : "") + '"></i>';
    return '<span class="pb-dots" aria-hidden="true">' + html + "</span>";
  }
  /* The one next action for a request, with where it happens. */
  function nextStep(it) {
    var blog = it.kind === "blog";
    if (it.excluded) return null;
    if (it.step === 1) return blog ? { verb: "글 쓰기 시작", where: "아래 블로그 에디터" } : { verb: "대본 쓰기 시작", where: "아래 스튜디오" };
    if (it.step === 2) return blog ? { verb: "개요 이어 쓰기", where: "아래 블로그 에디터" } : { verb: "대본 이어 쓰기", where: "아래 스튜디오" };
    if (it.step === 3) return blog ? { verb: "원고 쓰기", where: "아래 블로그 에디터" } : { verb: "제작 현황 보기", where: "아래 제작 탭" };
    if (it.step === 4) return { verb: blog ? "글 편집하기" : "영상 편집하기", where: blog ? "아래 블로그 에디터" : "스튜디오 타임라인" };
    if (it.step === 5) return { verb: "검토·승인하기", where: "03 검토·승인" };
    return { verb: "게시 확인", where: "04 게시" };
  }
  function rowHtml(it) {
    var tone = it.excluded ? "x" : it.tone;
    return '<div class="pb-row' + (it.id === ui.selected ? " is-selected" : "") + (it.excluded ? " is-excluded" : "") + '" data-pb-item="' + esc(it.id) + '" role="button" tabindex="0">' +
      '<input type="checkbox" data-pb-pick="' + esc(it.id) + '"' + (ui.picked[it.id] ? " checked" : "") + ' aria-label="' + it.no + '번 선택">' +
      '<span class="pb-no is-' + tone + '">' + it.no + "</span>" +
      '<span class="pb-main"><span class="pb-title">' + typeBadge(it.kind) + esc(it.title) + '</span><span class="pb-meta">' + esc([it.region, it.source].filter(Boolean).join(" · ")) + dots(it) + "</span></span>" +
      '<span class="pb-state is-' + tone + (it.alert ? " is-alert" : "") + '">' + esc(it.excluded ? "제외됨" : it.label) + "</span>" +
      (nextStep(it) ? '<button type="button" class="pb-next" data-pb-open="' + esc(it.id) + '" title="' + esc(nextStep(it).where) + '">' + esc(nextStep(it).verb) + " →</button>" : '<span></span>') + "</div>";
  }

  var COMMON = ["의뢰", "대본·개요", "제작·원고", "편집", "승인", "배포"];
  var DAY = 86400000;
  function stageNames() { return ui.kind === "all" ? COMMON : STAGES[ui.kind]; }
  function lensItems(items) { return items.filter(function (it) { return !it.excluded && (ui.kind === "all" || it.kind === ui.kind); }); }
  /* "승인 대기" is counted in drafts, the same unit the 02 console and 03 검토·승인 use:
     a topic with a Naver draft and a Tistory draft waiting counts as 2. */
  function waitUnits(items) {
    return (Array.isArray(items) ? items : []).filter(function (it) { return it && it.step === 5 && !it.excluded; })
      .reduce(function (n, it) { return n + Math.max(1, it.blogDrafts || 0); }, 0);
  }

  /* One infographic for the whole pipeline: a progress ring, six connected stage
     nodes (click = filter the list below) and three "what next" cards. */
  function flowHtml(items) {
    var live = lensItems(items), names = stageNames(), now = Date.now();
    var per = [1, 2, 3, 4, 5, 6].map(function (k) { return live.filter(function (it) { return it.step === k; }); });
    var fresh = per[0].filter(function (it) { return it.tone === "new"; });
    var started = live.filter(function (it) { return it.step >= 2; }).length;
    var pct = live.length ? Math.round(started * 100 / live.length) : 0;
    var perCount = per.map(function (list, i) { return i === 4 ? waitUnits(list) : list.length; });
    var hot = -1, hotN = 0;
    per.slice(0, 5).forEach(function (list, i) { if (perCount[i] > hotN) { hotN = perCount[i]; hot = i; } });
    var reach = 0;
    per.forEach(function (list, i) { if (list.length) reach = i; });
    var ring = '<div class="pb-ring" role="img" aria-label="착수율 ' + pct + '%"><svg viewBox="0 0 36 36" aria-hidden="true"><circle cx="18" cy="18" r="15.9" class="pb-ring-bg"/><circle cx="18" cy="18" r="15.9" class="pb-ring-fg" stroke-dasharray="' + pct + " " + (100 - pct) + '" transform="rotate(-90 18 18)"/></svg><b>' + pct + "%<small>착수 " + started + " / " + live.length + "건</small></b></div>";
    var nodes = per.map(function (list, i) {
      var k = i + 1, n = perCount[i];
      var on = ui.filter === "s" + k || (k === 1 && ui.filter === "new");
      var sh = list.filter(function (it) { return it.kind === "shorts"; }).length;
      var sub = k === 1 ? "확인 전 " + fresh.length : k === 5 ? "03 검토" : k === 6 ? "04 게시" : ui.kind === "all" ? "쇼츠 " + sh + " · 블로그 " + (n - sh) : STAGES[ui.kind][i];
      var split = n ? '<i style="width:' + Math.round(sh * 100 / n) + '%" class="is-shorts"></i><i style="width:' + (100 - Math.round(sh * 100 / n)) + '%" class="is-blog"></i>' : "";
      return '<button type="button" class="pb-node' + (n ? " has" : "") + (on ? " is-on" : "") + (i === hot ? " is-hot" : "") + '" data-pb-lane="' + ui.kind + '" data-pb-step="' + k + '" aria-pressed="' + on + '" title="' + esc(names[i]) + ' 단계만 보기">' +
        (k === 1 && fresh.length ? '<span class="pb-flag" data-pb-fresh>새 ' + fresh.length + "</span>" : "") +
        '<span class="pb-dot">' + n + '</span><span class="pb-nm">' + esc(names[i]) + '</span><span class="pb-nm2">' + esc(sub) + '</span><span class="pb-split">' + split + "</span></button>";
    }).join("");
    var line = Math.round(reach * 100 / 5);
    var todo;
    if (fresh.length) todo = '<button type="button" class="pb-go" data-pb-item="' + esc(fresh[0].id) + '">' + fresh[0].no + "번부터 새 의뢰 " + fresh.length + "건 확인 →</button>";
    else if (perCount[4]) todo = '<button type="button" class="pb-go" data-pb-go="review">승인 대기 ' + perCount[4] + "건 검토하기 →</button>";
    else if (live.length) todo = "<p>" + (per[1].length + per[2].length + per[3].length) + "건 제작 진행 중</p>";
    else todo = '<button type="button" class="pb-go" data-pb-go="discovery">01 발견에서 트렌드 가져오기 →</button>';
    var oldest = hot >= 0 ? per[hot].reduce(function (m, it) { return it.created && it.created < m ? it.created : m; }, now) : now;
    var days = Math.floor((now - oldest) / DAY);
    var stuck = hot >= 0 ? "<p>" + esc(names[hot]) + " " + hotN + "건" + (days >= 1 ? " · 최장 " + days + "일째" : "") + "</p>" : "<p>막힌 곳 없음</p>";
    var stale = live.filter(function (it) { return it.step <= 4 && it.created && now - it.created > 3 * DAY; });
    var cool = stale.length ? '<button type="button" class="pb-go is-warn" data-pb-stale>' + stale.length + "건 · 트렌드 식기 전에 →</button>" : "<p>모두 3일 이내 의뢰</p>";
    return '<div class="pb-flow">' + ring +
      '<div class="pb-nodes" style="--pb-reach:' + line + '%">' + nodes + "</div>" +
      '<div class="pb-ins"><div><em>지금 할 일</em>' + todo + '</div><div><em>막힌 곳</em>' + stuck + '</div><div><em>3일 넘게 머문 의뢰</em>' + cool + "</div></div></div>";
  }

  function filterLabel(items) {
    var names = stageNames(), live = lensItems(items);
    if (/^s\d$/.test(ui.filter)) { var k = Number(ui.filter.slice(1)); return names[k - 1] + " 단계 " + (k === 5 ? waitUnits(live) : live.filter(function (it) { return it.step === k; }).length) + "건"; }
    if (ui.filter === "new") return "확인 전 " + live.filter(function (it) { return it.step === 1 && it.tone === "new"; }).length + "건";
    if (ui.filter === "stale") return "3일 넘게 머문 의뢰";
    if (ui.filter === "excluded") return "제외 " + items.filter(function (it) { return it.excluded && (ui.kind === "all" || it.kind === ui.kind); }).length + "건";
    return "";
  }

  function selectAllHtml(ids) {
    var n = ids.filter(function (id) { return ui.picked[id]; }).length;
    var all = ids.length > 0 && n === ids.length;
    return '<label class="pb-selall"><input type="checkbox" data-pb-all="' + (all ? "off" : "on") + '"' + (all ? " checked" : "") + (ids.length ? "" : " disabled") + '> 전체 선택 <span>' + n + " / " + ids.length + "건</span></label>";
  }

  function boardHtml(items) {
    var cols = [1, 2, 3, 4, 5, 6].map(function (step) {
      var list = items.filter(function (it) { return !it.excluded && it.step === step; });
      return '<div class="pb-col"><div class="pb-col-head"><span>' + step + ". " + STAGES.shorts[step - 1] + (step >= 2 && step <= 4 ? " / " + STAGES.blog[step - 1] : "") + "</span><b>" + list.length + "</b></div>" +
        list.map(function (it) {
          return '<div class="pb-card' + (it.id === ui.selected ? " is-selected" : "") + '" data-pb-item="' + esc(it.id) + '" role="button" tabindex="0"><input type="checkbox" data-pb-pick="' + esc(it.id) + '"' + (ui.picked[it.id] ? " checked" : "") + '><span class="pb-no is-' + it.tone + '">' + it.no + '</span><span class="pb-title">' + typeBadge(it.kind) + esc(it.title) + '</span><span class="pb-state is-' + it.tone + (it.alert ? " is-alert" : "") + '">' + esc(it.label) + "</span></div>";
        }).join("") + "</div>";
    }).join("");
    return '<div class="pb-kanban">' + cols + "</div>";
  }

  function focusHtml(it) {
    if (!it) return '<div class="pb-focus is-empty">번호를 누르면 그 의뢰를 확인 처리하고 바로 다음 작업 화면으로 이어집니다.</div>';
    var names = STAGES[it.kind] || STAGES.shorts;
    var steps = names.map(function (n, i) {
      var k = i + 1, cls = k < it.step || it.step === 6 ? "is-done" : k === it.step ? "is-now" : "";
      return '<span class="pb-step ' + cls + '"><i>' + (cls === "is-done" ? "✓" : k) + "</i>" + n + "</span>";
    }).join("");
    var ns = nextStep(it) || { verb: "", where: "" };
    var next = ns.verb + " · " + ns.where;
    return '<div class="pb-focus"><span class="pb-no is-' + (it.excluded ? "x" : it.tone) + '">' + it.no + '</span><span class="pb-focus-title">' + typeBadge(it.kind) + esc(it.title) + "</span>" +
      '<span class="pb-steps">' + steps + "</span>" +
      '<span class="pb-focus-actions">' + (it.kindFixed ? "" : '<button type="button" class="pb-btn" data-pb-kind="' + esc(it.id) + '">' + (it.kind === "blog" ? "쇼츠로 바꾸기" : "블로그로 바꾸기") + "</button>") +
      '<button type="button" class="pb-btn" data-pb-exclude="' + esc(it.id) + '">' + (it.excluded ? "복원" : "제외") + "</button>" +
      (it.excluded ? "" : '<button type="button" class="pb-btn is-primary" data-pb-open="' + esc(it.id) + '">' + next + " →</button>") + "</span></div>";
  }

  var lastItems = [];
  /* Typing in the request editor below the board must not be interrupted by a data
     refresh; the board catches up when the field loses focus. */
  var deferred = false;
  /* A request handed over from 01 발견 is opened as soon as the refreshed data
     reaches the board, so the button never depends on how fast the list reloads. */
  var pendingOpen = null;

  function editing(host) {
    var el = document.activeElement;
    var stageHost = $("studio-workbench-stage");
    var inside = !!(el && (host.contains(el) || (stageHost && stageHost.contains(el))));
    return !!(inside && /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) && el.closest(".pb-track"));
  }
  function notifySelection(it, source) {
    if (!it) return;
    try {
      document.dispatchEvent(new CustomEvent("nexus:studio-board-select", { detail: {
        id: it.id, kind: it.kind, jobId: it.jobId || "", title: it.title, no: it.no, source: source || "select"
      } }));
    } catch (_) {}
  }
  function markKind(it, format) {
    if (!it || !format || it.kindFixed) return;
    var want = format === "blog" ? "blog" : "shorts";
    if (it.kind === want) return;
    var marks = loadMarks();
    marks.kind[it.id] = want;
    saveMarks(marks);
  }
  function resolvePending(items) {
    if (!pendingOpen) return items;
    var want = pendingOpen;
    var found = items.filter(function (it) {
      return (want.id && it.id === want.id) || (want.key && norm(it.title) === want.key);
    })[0];
    if (!found) return items;
    pendingOpen = null;
    var oldKind = found.kind;
    var wantKind = want.format === "blog" ? "blog" : (want.format ? "shorts" : "");
    markKind(found, want.format || "");
    if (!found.kindFixed && wantKind && oldKind !== wantKind) {
      items = collect();
      lastItems = items;
      found = items.filter(function (it) { return it.id === found.id; })[0] || found;
    }
    ui.selected = found.id;
    markSeen(found);
    notifySelection(found, want.source || "open");
    return items;
  }

  function render() {
    var host = $("production-board");
    if (!host) return;
    if (editing(host)) { deferred = true; return; }
    deferred = false;
    var boot = st();
    if (boot.data && boot.data.topics === null && !boot.samplePreview) {
      host.innerHTML = '<div class="pb-empty">의뢰 목록을 불러오는 중입니다… (오래 걸리면 새로고침해 주세요)</div>';
      var bootFlow = $("studio-board-flow"); if (bootFlow) bootFlow.innerHTML = "";
      return;
    }
    var items = collect();
    lastItems = items;
    items = resolvePending(items);
    lastItems = items;
    var flowHost = $("studio-board-flow");
    if (flowHost) flowHost.innerHTML = flowHtml(items);
    var list = visible(items);
    var picked = Object.keys(ui.picked).filter(function (id) { return ui.picked[id]; });
    var counts = {
      all: items.length,
      shorts: items.filter(function (it) { return it.kind === "shorts"; }).length,
      blog: items.filter(function (it) { return it.kind === "blog"; }).length,
      fresh: items.filter(function (it) { return !it.excluded && it.step === 1 && it.tone === "new"; }).length,
      wait: waitUnits(items),
      done: items.filter(function (it) { return !it.excluded && it.step === 6; }).length,
      excluded: items.filter(function (it) { return it.excluded; }).length
    };
    counts.doing = items.length - counts.fresh - counts.wait - counts.done - counts.excluded;
    var selected = items.filter(function (it) { return it.id === ui.selected; })[0] || null;
    var lens = function (key, label, n, color) {
      return '<button type="button" data-pb-lens="' + key + '" class="' + (ui.kind === key ? "is-on" : "") + '">' + (color ? '<i class="pb-c is-' + key + '"></i>' : "") + label + " " + n + "</button>";
    };
    var fl = filterLabel(items);
    host.innerHTML =
      '<div class="pb-head"><div><span class="pb-kicker">02 제작 · 의뢰 목록</span><h3>제작 의뢰 ' + (counts.all - counts.excluded) + "건</h3>" +
      '<p>번호를 누르면 오른쪽 작업대에서 이어서 작업합니다.</p></div>' +
      '<div class="pb-seg" role="group" aria-label="의뢰 종류">' + lens("all", "전체", counts.all - counts.excluded) + lens("shorts", "쇼츠", items.filter(function (it) { return !it.excluded && it.kind === "shorts"; }).length, true) + lens("blog", "블로그", items.filter(function (it) { return !it.excluded && it.kind === "blog"; }).length, true) + "</div></div>" +
      '<div class="pb-fbar">' + (fl ? '<button type="button" class="pb-chip" data-pb-filter="all">' + esc(fl) + ' <span aria-hidden="true">✕</span><span class="pb-sr">필터 해제</span></button>' : '<span class="pb-fnote">전체 ' + (counts.all - counts.excluded) + "건</span>") +
      '<button type="button" class="pb-link' + (ui.filter === "excluded" ? " is-on" : "") + '" data-pb-filter="' + (ui.filter === "excluded" ? "all" : "excluded") + '">제외 ' + counts.excluded + "</button>" +
      '<span class="pb-legend"><i class="is-new"></i>새 의뢰<i class="is-seen"></i>확인함<i class="is-make"></i>제작<i class="is-edit"></i>편집<i class="is-wait"></i>승인 대기<i class="is-done"></i>배포</span>' +
      '<span class="pb-seg is-mini" role="group" aria-label="보기 방식"><button type="button" data-pb-view="list" class="' + (ui.view === "list" ? "is-on" : "") + '">목록</button><button type="button" data-pb-view="board" class="' + (ui.view === "board" ? "is-on" : "") + '">보드</button></span></div>' +
      (items.length ? selectAllHtml((ui.view === "board" ? items.filter(function (it) { return !it.excluded && (ui.kind === "all" || it.kind === ui.kind); }) : list).map(function (it) { return it.id; })) : "") + (items.length ? (ui.view === "board" ? boardHtml(items.filter(function (it) { return ui.kind === "all" || it.kind === ui.kind; })) : '<div class="pb-list">' + (list.map(rowHtml).join("") || '<div class="pb-empty">이 조건에 맞는 의뢰가 없습니다.</div>') + "</div>")
        : '<div class="pb-empty">아직 제작 의뢰가 없습니다. 01 발견에서 트렌드를 골라 넘기면 여기에 번호 순서대로 쌓입니다.</div>') +
      (picked.length ? '<div class="pb-bulk"><b>' + picked.length + '건 선택</b>' +
        '<span class="pb-bulk-group"><em>목록 정리</em><button type="button" class="pb-btn" data-pb-bulk="exclude">목록에서 빼기</button><button type="button" class="pb-btn" data-pb-bulk="restore">다시 넣기</button></span>' +
        '<span class="pb-bulk-group"><em>만들 종류 지정</em><button type="button" class="pb-btn" data-pb-bulk="shorts">쇼츠 영상으로</button><button type="button" class="pb-btn" data-pb-bulk="blog">블로그 글로</button></span>' +
        '<span class="pb-bulk-group"><em>영구 삭제</em><button type="button" class="pb-btn" data-pb-bulk="delete">저장 주제 삭제</button></span>' +
        '<button type="button" class="pb-btn" data-pb-bulk="clear">선택 해제</button>' +
        '<span class="pb-bulk-hint">종류만 바뀌고 제작은 시작되지 않습니다. 각 줄의 <b>다음 할 일 →</b> 버튼으로 이어서 진행하세요.</span></div>' : "");
    /* The selected request's workbench is rendered on the right, in its own stage. */
    var stageHost = $("studio-workbench-stage");
    if (stageHost) {
      var trackHtml = "";
      if (selected && !selected.excluded) {
        if (selected.kind === "blog" || selected.jobId) trackHtml = '<div class="pb-track" data-pb-track></div>';
        else trackHtml = '<div class="pb-focus is-empty"><span>' + esc(selected.no + "번 " + selected.title) + ' · 쇼츠 작업대 탭에서 후킹·장면 자막을 만들고 타임라인으로 이어가세요.</span><button type="button" class="pb-btn is-primary" data-sw-tab="nle">쇼츠 작업대 열기 →</button></div>';
      } else {
        trackHtml = '<div class="pb-focus is-empty">왼쪽 의뢰 목록에서 항목을 고르면 여기에 작업대(블로그 에디터 / 쇼츠 작업대)가 열립니다. 새 주제는 ‘주제·원고’ 탭에서 입력하세요.</div>';
      }
      stageHost.innerHTML = (selected && !selected.excluded ? focusHtml(selected) : "") + trackHtml;
      var track = stageHost.querySelector("[data-pb-track]");
      if (track && selected.kind === "blog" && window.NexusBlogBlocks) window.NexusBlogBlocks.mount(track, selected, bridge);
      else if (track && window.NexusShortsTrack) window.NexusShortsTrack.mount(track, selected, bridge);
    }
  }

  function find(id) { return lastItems.filter(function (it) { return it.id === id; })[0] || null; }

  function markSeen(it) {
    var marks = loadMarks();
    if (!marks.seen[it.id]) { marks.seen[it.id] = Date.now(); saveMarks(marks); }
  }

  function revealTrack() {
    window.setTimeout(function () {
      var track = document.querySelector("#studio-workbench-stage [data-pb-track]");
      if (track) track.scrollIntoView({ block: "start", behavior: "smooth" });
    }, 60);
  }
  /* One entry point for selecting a request and opening its workbench on the right. */
  function selectItem(id, options) {
    var opts = options || {};
    var it = find(id);
    if (!it) {
      if (id) { ui.selected = id; pendingOpen = { id: id, format: opts.format || "", source: opts.source || "select" }; render(); }
      return null;
    }
    markKind(it, opts.format || "");
    ui.selected = it.id;
    markSeen(it);
    render();
    it = find(id) || it;
    if (!opts.quiet) notifySelection(it, opts.source || "select");
    return it;
  }
  function openTopic(title, format) {
    var key = norm(title);
    if (!key) return null;
    var it = lastItems.filter(function (x) { return norm(x.title) === key; })[0];
    if (!it) { pendingOpen = { key: key, format: format || "", source: "open" }; return null; }
    return selectItem(it.id, { format: format || "", source: "open" });
  }
  function openItem(it) {
    if (!it || it.excluded) return;
    markSeen(it);
    if (it.step >= 5) { if (bridge && bridge.go) bridge.go(it.step === 5 ? "review" : "publishing"); return; }
    var say = function (msg) { if (bridge && typeof bridge.say === "function") bridge.say(msg); };
    if (it.kind === "blog") {
      ui.selected = it.id; render(); notifySelection(it, "open"); revealTrack();
      say(it.no + "번 의뢰를 작업대의 블로그 에디터에 열었습니다.");
      return;
    }
    if (it.jobId && it.step === 4) {
      ui.selected = it.id; render(); notifySelection(it, "open");
      document.dispatchEvent(new CustomEvent("nexus:studio-open-job", { detail: { jobId: it.jobId, stage: it.jobStage || "" } }));
      try { if (window.NexusStudioSimplify && window.NexusStudioSimplify.unfold) window.NexusStudioSimplify.unfold("studio-timeline-panel"); } catch (_) {}
      var panel = document.getElementById("studio-timeline-panel");
      if (panel) panel.scrollIntoView({ block: "start", behavior: "smooth" });
      say(it.no + "번 영상을 쇼츠 작업대 타임라인에 열었습니다.");
      return;
    }
    if (it.jobId) {
      ui.selected = it.id; render(); notifySelection(it, "open"); revealTrack();
      say(it.no + "번 제작 현황을 작업대에 열었습니다.");
      return;
    }
    ui.selected = it.id; render(); notifySelection(it, "open");
    document.dispatchEvent(new CustomEvent("nexus:studio-draft", { detail: { topic: it.title, platform: it.source || "", region: it.region || "", evidence: it.source || "", format: "" } }));
    try { if (window.NexusConsoleV3 && window.NexusConsoleV3.setStudioMode) window.NexusConsoleV3.setStudioMode("shorts", { scroll: false, announce: false }); } catch (_) {}
    say(it.no + "번 의뢰를 작업대의 쇼츠 대본 작성에 불러왔습니다.");
  }

  function onClick(event) {
    var node = event.target instanceof Element ? event.target : null;
    if (!node || !(node.closest("#production-board") || node.closest("#studio-workbench-stage"))) return;
    var el;
    if ((el = node.closest("[data-pb-all]"))) {
      var on = el.dataset.pbAll === "on";
      var pool = ui.view === "board" ? lastItems.filter(function (it) { return !it.excluded && (ui.kind === "all" || it.kind === ui.kind); }) : visible(lastItems);
      pool.forEach(function (it) { ui.picked[it.id] = on; });
      render(); return;
    }
    if ((el = node.closest("[data-pb-pick]"))) { ui.picked[el.dataset.pbPick] = el.checked; render(); return; }
    if ((el = node.closest("[data-pb-view]"))) { ui.view = el.dataset.pbView; render(); return; }
    if ((el = node.closest("[data-pb-lens]"))) { ui.kind = el.dataset.pbLens; render(); return; }
    if ((el = node.closest("[data-pb-fresh]"))) { ui.filter = ui.filter === "new" ? "all" : "new"; render(); return; }
    if ((el = node.closest("[data-pb-stale]"))) { ui.filter = ui.filter === "stale" ? "all" : "stale"; render(); return; }
    if ((el = node.closest("[data-pb-go]"))) { if (bridge && bridge.go) bridge.go(el.dataset.pbGo); return; }
    if ((el = node.closest("[data-pb-filter]"))) { ui.filter = el.dataset.pbFilter; render(); return; }
    if ((el = node.closest("[data-pb-lane]"))) {
      var step = el.dataset.pbStep;
      var want = step === "x" ? "excluded" : "s" + step;
      ui.filter = ui.filter === want ? "all" : want;
      render(); return;
    }
    var marks;
    if ((el = node.closest("[data-pb-kind]"))) {
      marks = loadMarks(); var cur = find(el.dataset.pbKind);
      marks.kind[el.dataset.pbKind] = cur && cur.kind === "blog" ? "shorts" : "blog"; saveMarks(marks); render(); return;
    }
    if ((el = node.closest("[data-pb-exclude]"))) {
      marks = loadMarks(); var id = el.dataset.pbExclude;
      if (marks.excluded[id]) delete marks.excluded[id]; else marks.excluded[id] = Date.now();
      saveMarks(marks); render(); return;
    }
    if ((el = node.closest("[data-pb-bulk]"))) {
      var action = el.dataset.pbBulk;
      if (action === "delete") {
        if (el.dataset.armed !== "1") {
          el.dataset.armed = "1"; el._o = el.textContent; el.textContent = "정말 삭제? 한 번 더 클릭";
          setTimeout(function () { el.dataset.armed = ""; if (el.isConnected) el.textContent = el._o; }, 6000);
          return;
        }
        var ids = Object.keys(ui.picked).filter(function (pid) { return ui.picked[pid] && pid.indexOf("t:") === 0; }).map(function (pid) { return pid.slice(2); });
        document.dispatchEvent(new CustomEvent("nexus:board-delete-topics", { detail: { ids: ids } }));
        ui.picked = {}; render(); return;
      }
      marks = loadMarks();
      Object.keys(ui.picked).forEach(function (pid) {
        if (!ui.picked[pid]) return;
        if (action === "exclude") marks.excluded[pid] = Date.now();
        if (action === "restore") delete marks.excluded[pid];
        if (action === "shorts" || action === "blog") { var it = find(pid); if (it && !it.kindFixed) marks.kind[pid] = action; }
      });
      saveMarks(marks); ui.picked = {}; render(); return;
    }
    if ((el = node.closest("[data-pb-open]"))) { openItem(find(el.dataset.pbOpen)); return; }
    if ((el = node.closest("[data-pb-item]"))) {
      var item = find(el.dataset.pbItem);
      if (!item) return;
      ui.selected = item.id;
      markSeen(item);
      render();
      notifySelection(item, "select");
    }
  }

  function onKey(event) {
    var node = event.target instanceof Element ? event.target : null;
    if (!node || !node.matches("#production-board [data-pb-item]")) return;
    if (event.key === "Enter" || event.key === " ") { event.preventDefault(); node.click(); }
  }

  var bound = false;
  function init(nextBridge) {
    bridge = nextBridge || bridge;
    if (!bound) {
      bound = true;
      document.addEventListener("click", onClick);
      document.addEventListener("keydown", onKey);
      document.addEventListener("focusout", function () { if (deferred) window.setTimeout(function () { if (deferred) render(); }, 0); });
      ["nexus:studio-draft", "nexus:studio-queue"].forEach(function (name) {
        document.addEventListener(name, function () { window.setTimeout(render, 80); });
      });
      var topic = $("topic");
      if (topic) topic.addEventListener("change", function () { render(); });
    }
    render();
  }

  window.NexusProductionBoard = { init: init, render: render, selectItem: selectItem, openTopic: openTopic, _collect: collect, _jobStage: jobStage, _blogStage: blogStage, _waitUnits: waitUnits };
})();
