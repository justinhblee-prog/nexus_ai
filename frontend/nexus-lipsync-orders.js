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

  var STATUS = {
    queued: "PC 대기 중", running: "PC에서 제작 중", review: "검토 대기", approved: "승인됨 (게시 대기)",
    published: "게시됨", failed: "실패", expired: "만료됨"
  };

  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function ctx() {
    var s = bridge && typeof bridge.state === "function" ? bridge.state() || {} : {};
    return { ws: s.active && s.active.workspace_id, role: String((s.active && s.active.member_role) || "").toLowerCase() };
  }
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
    if (os === "failed" || os === "expired") return os;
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
      '<label>아나운서 ID<input data-lo-announcer maxlength="80" pattern="[A-Za-z0-9_-]+" placeholder="예: cg12" required></label>' +
      '<label>목소리 ID (선택)<input data-lo-voice maxlength="40" pattern="[A-Za-z0-9_-]*" placeholder="비우면 아나운서 추천 목소리"></label>' +
      '<label class="lo-wide">대본<textarea data-lo-script maxlength="3000" rows="4" required placeholder="읽을 문장을 입력하세요 (최대 3000자)"></textarea></label>' +
      '<label class="lo-check"><input type="checkbox" data-lo-srt checked> 자막(SRT) 함께 만들기</label>' +
      '<label class="lo-check"><input type="checkbox" data-lo-rights> 복제 목소리 사용 권한을 확인했습니다</label>' +
      '<button class="btn primary" type="submit">주문하기</button></form>';
  }

  function shell(el) {
    el.innerHTML =
      '<div class="view-head"><div><h4>립싱크 영상 주문</h4>' +
      '<p class="muted">주문하면 집 PC의 AI STUDIO가 24시간 안에 가져가 영상과 자막을 만듭니다. 완성되면 여기서 확인하고 <b>최종 승인</b>을 한 번만 누르세요. 승인 전에는 아무것도 게시되지 않습니다.</p></div></div>' +
      '<div data-lo-formhost></div><div class="lo-list" data-lo-list><p class="muted">불러오는 중…</p></div>';
    el.querySelector("[data-lo-formhost]").innerHTML = canEdit() ? formHtml() : '<p class="muted">보기 권한만 있어 주문할 수 없습니다.</p>';
  }

  function rowHtml(it) {
    var s = stateOf(it);
    var spec = it.order_spec || {};
    var files = it.result_files || {};
    var out = '<div class="lo-row lo-' + esc(s) + '" data-lo-id="' + esc(it.request_id) + '">' +
      '<div class="lo-main"><b>' + esc(it.title) + '</b><span class="lo-badge">' + esc(STATUS[s]) + "</span>" +
      '<span class="muted">' + esc(spec.announcer || "") + (spec.voice ? " · " + esc(spec.voice) : "") + " · " + esc(when(it.created_at)) + "</span></div>";
    if (s === "failed" && it.order_error) out += '<p class="muted">' + esc(it.order_error) + "</p>";
    if (s === "queued" || s === "running") out += '<p class="muted">만료: ' + esc(when(it.order_expires_at)) + " (PC가 꺼져 있으면 만료됩니다)</p>";
    if (files.mp4 && (s === "review" || s === "approved" || s === "published")) {
      out += '<div class="lo-actions"><button class="btn" type="button" data-lo-preview="' + esc(it.request_id) + '">영상 미리보기</button>' +
        (files.srt ? '<button class="btn" type="button" data-lo-srt-link="' + esc(it.request_id) + '">자막 받기</button>' : "") +
        (s === "review" && canEdit() ? '<button class="btn primary" type="button" data-lo-approve="' + esc(it.request_id) + '">최종 승인</button>' : "") + "</div>" +
        '<div class="lo-preview" data-lo-preview-box hidden></div>';
    }
    if (s === "published" && it.publish_url && /^https:\/\//.test(it.publish_url)) {
      out += '<p><a href="' + esc(it.publish_url) + '" target="_blank" rel="noopener noreferrer">게시된 영상 열기</a> <span class="muted">(' + esc(it.publish_privacy || "") + ")</span></p>";
    }
    return out + "</div>";
  }

  function paint(el, items) {
    var list = el.querySelector("[data-lo-list]");
    list.innerHTML = items.length ? items.map(rowHtml).join("") : '<p class="muted">아직 주문이 없습니다.</p>';
  }

  function load(el) {
    return bridge.api(base()).then(function (res) { paint(el, (res && res.items) || []); })
      .catch(function (e) {
        el.querySelector("[data-lo-list]").innerHTML = '<p class="muted">주문 목록을 불러오지 못했습니다. ' + esc((e && e.message) || "") + "</p>";
      });
  }

  function fileLink(id, role) {
    return bridge.api(base() + "/" + encodeURIComponent(id) + "/file?role=" + role);
  }

  function wire(el) {
    el.addEventListener("submit", function (ev) {
      if (!ev.target.matches("[data-lo-form]")) return;
      ev.preventDefault();
      var f = ev.target;
      if (!f.querySelector("[data-lo-rights]").checked) { say("복제 목소리 사용 권한 확인에 체크해 주세요.", true); return; }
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
      if (!body.title || !body.spec.announcer || !body.spec.script) return;
      var btn = f.querySelector("button[type=submit]");
      btn.disabled = true;
      bridge.api(base(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
        .then(function () { f.reset(); f.querySelector("[data-lo-srt]").checked = true; say("주문했습니다. 집 PC가 가져가면 제작이 시작됩니다."); return load(el); })
        .catch(function (e) { say("주문하지 못했습니다." + errorText(e), true); })
        .then(function () { btn.disabled = false; });
    });
    el.addEventListener("click", function (ev) {
      var t = ev.target;
      var row = t.closest ? t.closest("[data-lo-id]") : null;
      if (t.matches("[data-lo-preview]")) {
        var box = row && row.querySelector("[data-lo-preview-box]");
        t.disabled = true;
        fileLink(t.dataset.loPreview, "mp4").then(function (res) {
          if (!res || !/^https:\/\//.test(res.url || "")) throw new Error("미리보기 링크가 올바르지 않습니다");
          box.hidden = false;
          box.innerHTML = '<video controls preload="metadata" src="' + esc(res.url) + '"></video><p class="muted">미리보기 링크는 5분 뒤 만료됩니다.</p>';
        }).catch(function (e) { say("영상을 불러오지 못했습니다." + errorText(e), true); })
          .then(function () { t.disabled = false; });
      } else if (t.matches("[data-lo-srt-link]")) {
        t.disabled = true;
        fileLink(t.dataset.loSrtLink, "srt").then(function (res) {
          if (!res || !/^https:\/\//.test(res.url || "")) throw new Error("자막 링크가 올바르지 않습니다");
          window.open(res.url, "_blank", "noopener");
        }).catch(function (e) { say("자막을 불러오지 못했습니다." + errorText(e), true); })
          .then(function () { t.disabled = false; });
      } else if (t.matches("[data-lo-approve]")) {
        if (typeof window.confirm === "function" && !window.confirm("이 영상을 최종 승인할까요? 승인하면 게시 담당 비서가 이 영상을 게시할 수 있습니다.")) return;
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
      if (!el.dataset.loReady) { wire(el); el.dataset.loReady = "1"; }
      lastWs = c.ws;
    }
    if (visible()) {
      load(el);
      if (!timer && typeof setInterval === "function") timer = setInterval(function () { if (visible()) load(el); else stopTimer(); }, 20000);
    } else {
      stopTimer();
    }
  }

  function init(b) {
    bridge = b;
    refresh();
    var view = document.getElementById("view-review");
    if (view && typeof MutationObserver === "function") {
      new MutationObserver(function () { refresh(); })
        .observe(view, { attributes: true, attributeFilter: ["class", "hidden"] });
    }
    return { refresh: refresh };
  }

  window.NexusLipsyncOrders = { init: init, _stateOf: stateOf, _when: when };
})();
