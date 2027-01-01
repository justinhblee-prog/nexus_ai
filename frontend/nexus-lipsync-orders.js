/* NEXUS lip-sync video orders (검토 > 립싱크 영상 주문).
   Editors order a video made on the home PC (AI STUDIO), watch its status, preview the finished
   mp4 + subtitles and give the ONE final approval. Nothing here publishes: approval only lets the
   publishing assistant see the item. Preview links are short-lived signed links requested on demand
   and are never stored. Viewers see the list but get no order form and no approve button. */
(function () {
  "use strict";

  var bridge = null;
  var lastWs = "";
  var timer = null;
  var lastItems = [];

  var STATUS = {
    queued: "PC 대기 중", running: "PC에서 제작 중", review: "검토 대기", approved: "승인됨 (게시 대기)",
    published: "게시됨", failed: "실패", expired: "만료됨", rejected: "보완 필요", cancelled: "취소됨"
  };

  /* Announcer / voice catalog: read from the AI STUDIO site (public, CORS-open JSON) so the order form
     is a click-to-choose list and never asks anyone to know an ID. Only visible announcers that have a
     loop video can be ordered (the home-PC agent needs the loop). Kept in memory only. */
  var SITE = "https://ai-studio-site-853.pages.dev/";
  var catalog = null;
  var catalogLoading = null;

  function siteUrl(p) {
    if (typeof p !== "string" || !p) return "";
    if (/^\/\//.test(p)) return "";
    if (/^[A-Za-z][A-Za-z0-9+.-]*:/.test(p)) return /^https:\/\//.test(p) ? p : "";
    var u = p.charAt(0) === "/" ? SITE.replace(/\/$/, "") + p : SITE + p;
    return /^https:\/\//.test(u) ? u : "";
  }
  function shortName(n) { return String(n || "").replace(/\s+(정면|OTS|스탠딩(\s*전신)?|전신)$/, ""); }

  function parseCatalog(doc) {
    var items = (doc && doc.items) || [];
    var announcers = [];
    var voiceLabel = {};
    var voiceOrder = [];
    items.forEach(function (it) {
      if (!it || it.hidden || !it.loop || !/^[A-Za-z0-9_-]{1,80}$/.test(String(it.id || ""))) return;
      var name = (it.name && (it.name.ko || it.name.en)) || it.id;
      var voice = /^[A-Za-z0-9_-]{1,40}$/.test(String(it.voice || "")) ? it.voice : "";
      announcers.push({ id: it.id, name: String(name), voice: voice, img: siteUrl(it.thumb || it.image) });
      if (voice && !voiceLabel[voice]) { voiceLabel[voice] = shortName(name); voiceOrder.push(voice); }
    });
    return {
      announcers: announcers,
      voices: voiceOrder.map(function (v) { return { id: v, label: voiceLabel[v] }; })
    };
  }

  function loadCatalog() {
    if (catalog) return Promise.resolve(catalog);
    if (typeof fetch !== "function") return Promise.reject(new Error("fetch unavailable"));
    if (!catalogLoading) {
      catalogLoading = fetch(SITE + "assets/announcers/announcers.json", { cache: "no-cache", credentials: "omit" })
        .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
        .then(function (d) {
          var c = parseCatalog(d);
          if (!c.announcers.length) throw new Error("empty list");
          catalog = c;
          catalogLoading = null;
          return c;
        }, function (e) { catalogLoading = null; throw e; });
    }
    return catalogLoading;
  }

  /* Most thumbnails on the AI STUDIO site are base64 text files (*.webp.b64), not images: fetch the text and
     show it as a data: image. Decoded thumbnails are kept in memory only. */
  var thumbCache = {};
  function hydrateThumbs(root) {
    var imgs = root && root.querySelectorAll ? root.querySelectorAll("img[data-lo-b64]") : [];
    Array.prototype.forEach.call(imgs, function (img) {
      var u = img.getAttribute("data-lo-b64") || "";
      if (!/^https:\/\//.test(u)) return;
      if (thumbCache[u]) { img.src = thumbCache[u]; return; }
      if (typeof fetch !== "function") return;
      fetch(u, { credentials: "omit" })
        .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.text(); })
        .then(function (t) {
          t = String(t).trim();
          if (!/^[A-Za-z0-9+\/=]+$/.test(t) || t.length > 600000) throw new Error("not an image");
          thumbCache[u] = "data:image/webp;base64," + t;
          img.src = thumbCache[u];
        })
        .catch(function () { img.style.visibility = "hidden"; });
    });
  }

  /* Announcer picker, laid out like the AI STUDIO announcer library: small cards side by side, grouped by
     shot type (front desk / OTS + standing / full-body weather), each group in the library's own order.
     The shot type comes from the id suffix, exactly as the library does it. */
  var SHOT_GROUPS = [
    { key: "front", label: "정면(데스크)" },
    { key: "side", label: "OTS · 스탠딩" },
    { key: "full", label: "전신 날씨" }
  ];
  function shotOf(id) {
    id = String(id || "");
    if (/_full$/.test(id)) return "full";
    if (/_(ots|stand)$/.test(id)) return "side";
    return "front";
  }

  function groupAnnouncers(list) {
    var by = { front: [], side: [], full: [] };
    (list || []).forEach(function (a) { by[shotOf(a.id)].push(a); });
    return SHOT_GROUPS.filter(function (g) { return by[g.key].length; })
      .map(function (g) { return { key: g.key, label: g.label, items: by[g.key] }; });
  }

  function pickHtml(a) {
    return '<button type="button" class="lo-pick" data-lo-pick="' + esc(a.id) + '" title="' + esc(a.name) + '" aria-pressed="false">' +
      (a.img ? (/\.b64$/.test(a.img) ? '<img data-lo-b64="' + esc(a.img) + '" alt="">' : '<img src="' + esc(a.img) + '" alt="" loading="lazy">') : '<span class="lo-noimg"></span>') +
      "<span>" + esc(a.name) + "</span></button>";
  }

  function pickerHtml(list) {
    return groupAnnouncers(list).map(function (g) {
      return '<div class="lo-ghead"><span>' + esc(g.label) + "</span><i>" + g.items.length + "</i></div>" +
        '<div class="lo-gitems">' + g.items.map(pickHtml).join("") + "</div>";
    }).join("");
  }

  function choose(el, id) {
    var inp = el.querySelector("[data-lo-announcer]");
    if (inp) inp.value = id || "";
    var btns = el.querySelectorAll ? el.querySelectorAll("[data-lo-pick]") : [];
    Array.prototype.forEach.call(btns, function (b) {
      var on = !!id && b.dataset.loPick === id;
      b.setAttribute("aria-pressed", on ? "true" : "false");
      if (b.classList) b.classList.toggle("lo-on", on);
    });
  }

  function fillPicker(el) {
    var box = el.querySelector("[data-lo-picker]");
    if (!box) return;
    box.innerHTML = '<p class="muted">아나운서 목록을 불러오는 중…</p>';
    loadCatalog().then(function (c) {
      var cur = el.querySelector("[data-lo-picker]");
      if (!cur) return;
      cur.innerHTML = pickerHtml(c.announcers);
      hydrateThumbs(cur);
      var sel = el.querySelector("[data-lo-voice]");
      if (sel) {
        sel.innerHTML = '<option value="">아나운서 기본 목소리</option>' + c.voices.map(function (v) {
          return '<option value="' + esc(v.id) + '">' + esc(v.label) + " 목소리</option>";
        }).join("");
      }
    }).catch(function () {
      var cur = el.querySelector("[data-lo-picker]");
      if (cur) cur.innerHTML = '<p class="muted">아나운서 목록을 불러오지 못했습니다. <button type="button" class="btn" data-lo-retry>다시 불러오기</button></p>';
    });
  }

  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function ctx() {
    var s = bridge && typeof bridge.state === "function" ? bridge.state() || {} : {};
    return { ws: s.active && s.active.workspace_id, role: String((s.active && s.active.member_role) || "").toLowerCase() };
  }
  function canApprove() { var r = ctx().role; return r === "owner" || r === "admin"; }
  function canEdit() { var r = ctx().role; return r === "owner" || r === "admin" || r === "editor"; }
  function say(msg, err) { if (bridge && typeof bridge.say === "function") bridge.say(msg, err); }
  function errorText(e) { return e && e.message ? " (" + e.message + ")" : ""; }
  function base() { return "/api/hosted/workspaces/" + encodeURIComponent(ctx().ws) + "/lipsync-orders"; }
  function when(v) {
    if (!v) return "";
    var d = new Date(v);
    return isNaN(d) ? String(v) : d.toLocaleString("ko-KR", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" });
  }

  /* The visible state of an order: the final stages come from the request status, the PC stages
     from order_state. A failed/expired order is shown as such even though its status is 'rejected'. */
  function stateOf(item) {
    var os = item && item.order_state;
    if (os === "failed" && /^CANCELLED:/.test(String((item && item.order_error) || ""))) return "cancelled";
    if (os === "failed" || os === "expired") return os;
    if (item && item.status === "rejected" && os === "done") return "rejected";
    var st = item && item.status;
    if (st === "published" || st === "approved" || st === "review") return st;
    if (os === "running") return "running";
    return "queued";
  }

  function host() {
    var el = document.getElementById("lipsync-orders");
    if (el) return el;
    var view = document.getElementById("view-review");
    if (!view) return null;
    el = document.createElement("article");
    el.className = "card section";
    el.id = "lipsync-orders";
    view.appendChild(el);
    return el;
  }

  function formHtml() {
    return '<form class="lo-form" data-lo-form autocomplete="off">' +
      '<label>제목<input data-lo-title maxlength="200" placeholder="예: 12월 29일 뉴스 요약" required></label>' +
      '<div class="lo-field lo-wide"><span class="lo-legend">아나운서 선택</span>' +
      '<div class="lo-picker" data-lo-picker><p class="muted">아나운서 목록을 불러오는 중…</p></div>' +
      '<input type="hidden" data-lo-announcer></div>' +
      '<label class="lo-wide">대본<textarea data-lo-script maxlength="3000" rows="4" required placeholder="읽을 문장을 입력하세요 (최대 3000자)"></textarea></label>' +
      '<details class="lo-more lo-wide"><summary>옵션 더 보기 (목소리 · 자막)</summary><div class="lo-more-body">' +
      '<label>목소리<select data-lo-voice><option value="">아나운서 기본 목소리</option></select></label>' +
      '<label class="lo-check"><input type="checkbox" data-lo-srt checked> 자막(SRT) 함께 만들기</label>' +
      '</div></details>' +
      '<button class="btn primary" type="submit">주문하기</button></form>';
  }

  function shell(el) {
    el.innerHTML =
      '<div class="view-head"><div><h4>립싱크 영상 주문</h4>' +
      '<p class="muted">집 PC가 영상과 자막을 만듭니다. 완성되면 확인하고 <b>최종 승인</b>을 한 번만 누르세요. 승인 전에는 게시되지 않습니다.</p></div></div>' +
      '<div data-am-panel></div><div class="lo-list" data-lo-list><p class="muted">불러오는 중…</p></div><details class="lo-hand"><summary>직접 주문하기</summary><div data-lo-formhost></div></details>';
    el.querySelector("[data-lo-formhost]").innerHTML = canEdit() ? formHtml() : '<p class="muted">보기 권한만 있어 주문할 수 없습니다.</p>';
    if (canEdit()) fillPicker(el);
  }

  function rowHtml(it) {
    var s = stateOf(it);
    var files = it.result_files || {};
    var out = '<div class="lo-row lo-' + esc(s) + '" data-lo-id="' + esc(it.request_id) + '">' +
      '<div class="lo-main"><b>' + esc(it.title) + '</b><span class="lo-badge">' + esc(STATUS[s]) + "</span>" +
      '<span class="muted">' + esc(when(it.created_at)) + "</span></div>";
    var au = it.order_spec && it.order_spec.auto;
    var ck = it.check;
    if (au && au.review_flag) out += '<div class="lo-clip"><p><b>짧은 클립 검토 필요</b> 멘트·자막 합성, 출처 표기, 유튜브 비공개 선테스트(Content ID 통과)를 확인한 뒤 공개하세요.</p>' +
      ((au.clip_rules || []).length ? "<ul>" + au.clip_rules.map(function (r) { return "<li>" + esc(r) + "</li>"; }).join("") + "</ul>" : "") + "</div>";
    if (au && ck) out += '<div class="lo-check"><p><b class="lo-advice is-' + (ck.advice === "approve" ? "ok" : "hold") + '">AI 의견: ' + (ck.advice === "approve" ? "승인 권함" : "한 번 더 보세요") + "</b> " + esc((ck.reasons || []).join(" · ")) + '</p><p class="lo-script">' + esc(ck.script || "") + "</p></div>";
    if (au && (au.why || []).length) out += '<p class="muted"><b>고른 이유</b> ' + esc(au.why.join(" ")) + "</p>";
    if (au) out += '<p class="muted">' + (au.by === "ai" ? "AI가 고른 소재" : "직접 고른 소재") + " · 숫자는 모두 수집 기록에서 가져왔습니다." + (/^https:\/\//.test(au.url || "") ? ' <a href="' + esc(au.url) + '" target="_blank" rel="noopener noreferrer">원본 영상</a>' : "") + "</p>";
    if (s === "rejected") {
      out += '<p class="lo-reason"><b>반려 사유</b> ' + esc(it.order_error || "") + "</p>";
      if (canEdit()) out += '<div class="lo-actions"><button class="btn primary" type="button" data-lo-redo="' + esc(it.request_id) + '">' + (au ? "다시 자동 제작" : "수정해서 다시 주문") + '</button></div>';
    }
    if (s === "failed" && it.order_error) out += '<p class="muted">' + esc(it.order_error) + "</p>";
    if (s === "queued" || s === "running") out += '<p class="muted">만료: ' + esc(when(it.order_expires_at)) + " (PC가 꺼져 있으면 만료됩니다)</p>";
    if ((s === "queued" || s === "running") && canEdit()) out += '<div class="lo-actions"><button class="btn" type="button" data-lo-cancel="' + esc(it.request_id) + '">제작 취소</button></div>';
    if (s === "review" && canEdit() && !canApprove()) out += '<p class="muted">최종 승인은 소유자와 관리 권한이 합니다.</p>';
    if (files.mp4 && (s === "review" || s === "approved" || s === "published")) {
      out += '<div class="lo-actions"><button class="btn" type="button" data-lo-preview="' + esc(it.request_id) + '">영상 미리보기</button>' +
        (files.srt ? '<button class="btn" type="button" data-lo-srt-link="' + esc(it.request_id) + '">자막 받기</button>' : "") +
        (s === "review" && canApprove() ? '<button class="btn primary" type="button" data-lo-approve="' + esc(it.request_id) + '">최종 승인</button>' : "") +
        (s === "review" && canApprove() ? '<button class="btn" type="button" data-lo-reject-open="' + esc(it.request_id) + '">반려</button>' : "") + "</div>" +
        '<div class="lo-preview" data-lo-preview-box hidden></div>' +
        (s === "review" && canApprove() ? '<div class="lo-reject-box" data-lo-reject-box hidden><label>반려 사유 (필수)<textarea data-lo-reject-reason maxlength="500" rows="2" placeholder="무엇을 고쳐야 하는지 적어 주세요. 예: 입 모양이 어색함, 3번째 문장 발음 수정"></textarea></label>' +
          '<div class="lo-actions"><button class="btn primary" type="button" data-lo-reject-submit="' + esc(it.request_id) + '">반려 확정</button><button class="btn" type="button" data-lo-reject-cancel>취소</button></div></div>' : "");
    }
    if (s === "published" && it.publish_url && /^https:\/\//.test(it.publish_url)) {
      out += '<p><a href="' + esc(it.publish_url) + '" target="_blank" rel="noopener noreferrer">게시된 영상 열기</a> <span class="muted">(' + esc(it.publish_privacy || "") + ")</span></p>";
    }
    return out + "</div>";
  }

  /* A repaint (a new or changed order) rebuilds the whole list. Keep what the person is in the middle of: an open
     reject box with its typed reason, and an open preview (the video node itself, so it keeps its position). */
  function rowsOf(list) { return list && list.querySelectorAll ? Array.prototype.slice.call(list.querySelectorAll("[data-lo-id]")) : []; }
  function snapshot(list) {
    var snap = {};
    rowsOf(list).forEach(function (row) {
      var id = row.getAttribute("data-lo-id");
      var rb = row.querySelector("[data-lo-reject-box]");
      var pv = row.querySelector("[data-lo-preview-box]");
      var ta = rb && rb.querySelector("[data-lo-reject-reason]");
      var s = {};
      if (rb && !rb.hidden) { s.reject = true; s.reason = ta ? ta.value : ""; }
      if (pv && !pv.hidden && pv.firstChild) s.preview = pv;
      if (s.reject || s.preview) snap[id] = s;
    });
    return snap;
  }
  function restore(list, snap) {
    rowsOf(list).forEach(function (row) {
      var s = snap[row.getAttribute("data-lo-id")];
      if (!s) return;
      var rb = row.querySelector("[data-lo-reject-box]");
      if (s.reject && rb) {
        rb.hidden = false;
        var ta = rb.querySelector("[data-lo-reject-reason]");
        if (ta) ta.value = s.reason;
      }
      var nb = row.querySelector("[data-lo-preview-box]");
      if (s.preview && nb && nb.parentNode) nb.parentNode.replaceChild(s.preview, nb);
    });
  }

  /* "크게 보기": the browser's own full screen where it works (Chrome). Some embedded browsers (the desktop app's pane)
     ignore the request without any error, so when the page is not in full screen shortly after, the video is
     enlarged inside the page instead (a full-window view with a close button). */
  function enlarge(vid) {
    var home = vid.parentNode;
    var next = vid.nextSibling;
    var wasPlaying = !vid.paused;
    var ov = document.createElement("div");
    ov.className = "lo-overlay";
    ov.setAttribute("role", "dialog");
    ov.setAttribute("aria-label", "영상 크게 보기");
    var close = document.createElement("button");
    close.type = "button";
    close.className = "btn lo-overlay-close";
    close.textContent = "닫기";
    ov.appendChild(close);
    ov.appendChild(vid);
    document.body.appendChild(ov);
    function onKey(e) { if (e && e.key === "Escape") done(); }
    function done() {
      document.removeEventListener("keydown", onKey);
      if (home) home.insertBefore(vid, next && next.parentNode === home ? next : null);
      if (ov.parentNode) ov.parentNode.removeChild(ov);
    }
    close.addEventListener("click", done);
    ov.addEventListener("click", function (e) { if (e.target === ov) done(); });
    document.addEventListener("keydown", onKey);
    if (wasPlaying && vid.play) { try { var p = vid.play(); if (p && p.catch) p.catch(function () {}); } catch (_) {} }
  }
  function inFullscreen() { return !!(document.fullscreenElement || document.webkitFullscreenElement); }
  function openLarge(vid) {
    var rq = vid.requestFullscreen || vid.webkitRequestFullscreen;
    if (rq) {
      try { var pr = rq.call(vid); if (pr && pr.catch) pr.catch(function () { if (!inFullscreen()) enlarge(vid); }); } catch (_) { enlarge(vid); return; }
      setTimeout(function () { if (!inFullscreen() && vid.parentNode && !(vid.parentNode.className || "").match(/lo-overlay/)) enlarge(vid); }, 500);
    } else {
      enlarge(vid);
    }
  }

  function paint(el, items) {
    lastItems = items;
    var list = el.querySelector("[data-lo-list]");
    var sig = JSON.stringify(items);
    if (el.dataset && el.dataset.loSig === sig) return; /* nothing changed: keep an open preview playing */
    if (el.dataset) el.dataset.loSig = sig;
    if (!items.length) { list.innerHTML = '<p class="muted">아직 주문이 없습니다.</p>'; return; }
    var prev = typeof list.querySelector === "function" ? list.querySelector("details.lo-past") : null;
    var wasOpen = !!(prev && prev.open);
    var now = [];
    var past = [];
    items.forEach(function (it) {
      var s = stateOf(it);
      (s === "review" || s === "queued" || s === "running" ? now : past).push(it);
    });
    now.sort(function (a, b) { return (stateOf(a) === "review" ? 0 : 1) - (stateOf(b) === "review" ? 0 : 1); });
    var html = now.length ? now.map(rowHtml).join("") : '<p class="muted">지금 확인할 주문이 없습니다.</p>';
    if (past.length) html += '<details class="lo-past"' + (wasOpen ? " open" : "") + "><summary>지난 주문 (" + past.length + ")</summary>" + past.map(rowHtml).join("") + "</details>";
    var snap = snapshot(list);
    list.innerHTML = html;
    restore(list, snap);
    if (window.NexusAutoMake && window.NexusAutoMake.panel) window.NexusAutoMake.panel(el, items);
  }

  /* read again only when it can have changed: every 20 s while the PC is making something, else every five minutes */
  var readAt = 0;
  function due() { return Date.now() - readAt > (lastItems.some(function (it) { var s = stateOf(it); return s === "queued" || s === "running"; }) ? 15000 : 300000); }
  function load(el) {
    readAt = Date.now();
    return bridge.api(base()).then(function (res) { paint(el, (res && res.items) || []); })
      .catch(function (e) {
        readAt = 0;
        el.querySelector("[data-lo-list]").innerHTML = '<p class="muted">주문 목록을 불러오지 못했습니다. ' + esc((e && e.message) || "") + "</p>";
      });
  }

  function fileLink(id, role) {
    return bridge.api(base() + "/" + encodeURIComponent(id) + "/file?role=" + role);
  }

  /* "수정해서 다시 주문": copy a rejected order's settings back into the order form. Nothing is sent
     until the person presses the order button again; a new order is made from scratch. */
  function redo(el, id) {
    var it = null;
    lastItems.forEach(function (x) { if (x && x.request_id === id) it = x; });
    var f = el.querySelector("[data-lo-form]");
    if (it && it.order_spec && it.order_spec.auto) { document.dispatchEvent(new CustomEvent("nexus:auto-make", { detail: { items: [it.order_spec.auto] } })); return; }
    if (!it || !f) return;
    var sp = it.order_spec || {};
    f.querySelector("[data-lo-title]").value = it.title || "";
    f.querySelector("[data-lo-script]").value = sp.script || "";
    var v = f.querySelector("[data-lo-voice]");
    if (v) v.value = sp.voice || "";
    f.querySelector("[data-lo-srt]").checked = sp.srt !== false;
    choose(el, sp.announcer || "");
    var fold = f.closest && f.closest("details"); if (fold) fold.open = true;
    if (f.scrollIntoView) f.scrollIntoView({ block: "start" });
    say("이전 주문 내용을 불러왔습니다. 고칠 부분을 수정한 뒤 '주문하기'를 눌러 주세요.");
  }

  function wire(el) {
    el.addEventListener("submit", function (ev) {
      if (!ev.target.matches("[data-lo-form]")) return;
      ev.preventDefault();
      var f = ev.target;
      var body = {
        title: String(f.querySelector("[data-lo-title]").value || "").trim(),
        spec: {
          announcer: String(f.querySelector("[data-lo-announcer]").value || "").trim(),
          voice: String(f.querySelector("[data-lo-voice]").value || "").trim(),
          script: String(f.querySelector("[data-lo-script]").value || "").trim(),
          srt: !!f.querySelector("[data-lo-srt]").checked,
          rights_confirmed: true
        }
      };
      if (!body.spec.announcer) { say("아나운서를 선택해 주세요.", true); return; }
      if (!body.title || !body.spec.script) return;
      var btn = f.querySelector("button[type=submit]");
      btn.disabled = true;
      bridge.api(base(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
        .then(function () { f.reset(); choose(el, ""); f.querySelector("[data-lo-srt]").checked = true; say("주문했습니다. 집 PC가 가져가면 제작이 시작됩니다."); return load(el); })
        .catch(function (e) { say("주문하지 못했습니다." + errorText(e), true); })
        .then(function () { btn.disabled = false; });
    });
    el.addEventListener("error", function (ev) {
      if (ev.target && ev.target.tagName === "IMG") ev.target.style.visibility = "hidden";
    }, true);
    el.addEventListener("click", function (ev) {
      var t = ev.target;
      var pick = t.closest ? t.closest("[data-lo-pick]") : null;
      if (pick) { choose(el, pick.dataset.loPick); return; }
      if (t.matches && t.matches("[data-lo-retry]")) { fillPicker(el); return; }
      var row = t.closest ? t.closest("[data-lo-id]") : null;
      if (t.matches("[data-lo-preview]")) {
        var box = row && row.querySelector("[data-lo-preview-box]");
        t.disabled = true;
        fileLink(t.dataset.loPreview, "mp4").then(function (res) {
          if (!res || !/^https:\/\//.test(res.url || "")) throw new Error("미리보기 링크가 올바르지 않습니다");
          box.hidden = false;
          box.innerHTML = '<video controls playsinline preload="metadata" src="' + esc(res.url) + '"></video><div class="lo-actions"><button class="btn" type="button" data-lo-fullscreen>크게 보기</button></div><p class="muted">미리보기 링크는 5분 뒤 만료됩니다.</p><p data-lo-words></p>';
          /* the spoken words, so that a fact can be checked before the approval */
          fileLink(t.dataset.loPreview, "srt").then(function (s) { return fetch(s.url); }).then(function (r) { return r.ok ? r.text() : ""; }).then(function (x) {
            var p = box.querySelector("[data-lo-words]"), w = x.replace(/^\uFEFF/, "").split(/\r?\n/).filter(function (l) { return l.trim() && !/^\d+$/.test(l.trim()) && l.indexOf("-->") < 0; }).join(" ");
            if (p && w) { p.textContent = w; var b = document.createElement("b"); b.textContent = "대본 "; p.insertBefore(b, p.firstChild); }
          }).catch(function () {});
        }).catch(function (e) { say("영상을 불러오지 못했습니다." + errorText(e), true); })
          .then(function () { t.disabled = false; });
      } else if (t.matches("[data-lo-srt-link]")) {
        t.disabled = true;
        fileLink(t.dataset.loSrtLink, "srt").then(function (res) {
          if (!res || !/^https:\/\//.test(res.url || "")) throw new Error("자막 링크가 올바르지 않습니다");
          var dl = document.createElement("a");
          dl.href = res.url + (res.url.indexOf("?") < 0 ? "?" : "&") + "download=" + encodeURIComponent("subtitles.srt");
          dl.download = "subtitles.srt";
          dl.rel = "noopener";
          dl.style.display = "none";
          document.body.appendChild(dl);
          dl.click();
          document.body.removeChild(dl);
          say("자막 파일 받기를 시작했습니다. 다운로드 폴더를 확인해 주세요.");
        }).catch(function (e) { say("자막을 불러오지 못했습니다." + errorText(e), true); })
          .then(function () { t.disabled = false; });
      } else if (t.matches("[data-lo-fullscreen]")) {
        var vid = row && row.querySelector("video");
        if (vid) openLarge(vid);
      } else if (t.matches("[data-lo-reject-open]")) {
        var rb = row && row.querySelector("[data-lo-reject-box]");
        if (rb) { rb.hidden = !rb.hidden; if (!rb.hidden) { var ta = rb.querySelector("[data-lo-reject-reason]"); if (ta && ta.focus) ta.focus(); } }
      } else if (t.matches("[data-lo-reject-cancel]")) {
        var rb2 = row && row.querySelector("[data-lo-reject-box]");
        if (rb2) rb2.hidden = true;
      } else if (t.matches("[data-lo-reject-submit]")) {
        var rb3 = row && row.querySelector("[data-lo-reject-box]");
        var reason = String((rb3 && rb3.querySelector("[data-lo-reject-reason]").value) || "").trim();
        if (!reason) { say("반려 사유를 입력해 주세요.", true); return; }
        t.disabled = true;
        bridge.api(base() + "/" + encodeURIComponent(t.dataset.loRejectSubmit) + "/reject", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ reason: reason }) })
          .then(function () { say("반려했습니다. 사유를 남겼고, 이 영상은 게시되지 않습니다."); return load(el); })
          .catch(function (e) { t.disabled = false; say("반려하지 못했습니다." + errorText(e), true); });
      } else if (t.matches("[data-lo-cancel]")) {
        if (typeof window.confirm === "function" && !window.confirm("이 주문의 제작을 취소할까요? 취소한 주문은 되돌릴 수 없습니다. (이미 PC에서 만들던 영상은 버려집니다)")) return;
        t.disabled = true;
        bridge.api(base() + "/" + encodeURIComponent(t.dataset.loCancel) + "/cancel", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" })
          .then(function () { say("제작을 취소했습니다."); return load(el); })
          .catch(function (e) { t.disabled = false; say("취소하지 못했습니다." + errorText(e), true); });
      } else if (t.matches("[data-lo-redo]")) {
        redo(el, t.dataset.loRedo);
      } else if (t.matches("[data-lo-approve]")) {
        var aid = t.dataset.loApprove, aflagged = lastItems.some(function (x) { return x && x.request_id === aid && x.order_spec && x.order_spec.auto && x.order_spec.auto.review_flag; });
        var aq = aflagged ? "짧은 클립 영상입니다. 멘트·자막 합성과 출처 표기, 유튜브 비공개 선테스트(Content ID 통과)를 확인했나요? 최종 승인하면 게시 담당 비서가 이 영상을 게시할 수 있습니다." : "이 영상을 최종 승인할까요? 승인하면 게시 담당 비서가 이 영상을 게시할 수 있습니다.";
        if (typeof window.confirm === "function" && !window.confirm(aq)) return;
        t.disabled = true;
        bridge.api(base() + "/" + encodeURIComponent(t.dataset.loApprove) + "/approve", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" })
          .then(function () { say("최종 승인했습니다. 게시 대기 상태입니다."); return load(el); })
          .catch(function (e) { t.disabled = false; say("승인하지 못했습니다." + errorText(e), true); });
      }
    });
  }

  function visible() {
    var view = document.getElementById("view-review");
    return !!view && /\bactive\b/.test(view.className || "") && !view.hidden;
  }

  function stopTimer() { if (timer) { clearInterval(timer); timer = null; } }

  function refresh() {
    var c = ctx();
    var el = document.getElementById("lipsync-orders");
    if (!c.ws) { if (el) el.hidden = true; stopTimer(); return; }
    el = host();
    if (!el) return;
    el.hidden = false;
    if (c.ws !== lastWs || !el.dataset.loReady) {
      shell(el);
      el.dataset.loSig = "";
      if (!el.dataset.loReady) { wire(el); el.dataset.loReady = "1"; }
      lastWs = c.ws; readAt = 0;
    }
    if (visible()) {
      if (due()) load(el);
      if (!timer && typeof setInterval === "function") timer = setInterval(function () { if (!visible()) stopTimer(); else if (due()) load(el); }, 20000);
    } else {
      stopTimer();
    }
  }

  function init(b) {
    bridge = b;
    refresh();
    if (document.addEventListener) document.addEventListener("nexus:auto-make-changed", function () { readAt = 0; refresh(); });
    var view = document.getElementById("view-review");
    if (view && typeof MutationObserver === "function") {
      new MutationObserver(function () { refresh(); })
        .observe(view, { attributes: true, attributeFilter: ["class", "hidden"] });
    }
    return { refresh: refresh };
  }

  window.NexusLipsyncOrders = { init: init, _stateOf: stateOf, _when: when, _parseCatalog: parseCatalog, _siteUrl: siteUrl, _groupAnnouncers: groupAnnouncers, _snapshot: snapshot, _restore: restore };
})();
