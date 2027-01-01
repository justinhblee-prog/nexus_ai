/* NEXUS automatic production.
   "쇼츠 자동 제작" hands a found video's measured facts to the home PC, which writes the script, makes the
   announcer video with subtitles and sends it back to 검토·승인. A person gives the one final approval there.
   It uses the existing lip-sync order route: nothing here approves or publishes. */
(function () {
  "use strict";
  var bridge = null, ws = "", orders = [], timer = null, busy = false;
  var DEFAULT_ANNOUNCER = "cg10_front", MAX = 5, MINUTES = 10;

  function ctx() { var s = (bridge && bridge.state && bridge.state()) || {}; return { ws: s.active && s.active.workspace_id, role: String((s.active && s.active.member_role) || "").toLowerCase(), demo: !!s.samplePreview }; }
  function base() { return "/api/hosted/workspaces/" + encodeURIComponent(ctx().ws) + "/lipsync-orders"; }
  function say(t, bad) { if (bridge && bridge.say) bridge.say(t, bad); }
  function auto(o) { return (o && o.order_spec && o.order_spec.auto) || null; }
  function open(o) { return o.order_state === "queued" || o.order_state === "running"; }
  /* the stage of the shared flow: 1 making, 2 waiting for the person, 3 approved, 4 published; 0 stopped */
  function stage(o) {
    if (o.status === "published") return { at: 4, label: "게시됨" };
    if (o.status === "approved") return { at: 3, label: "승인됨, 게시 대기" };
    if (o.status === "review" && o.order_state === "done") return { at: 2, label: "완성됨, 최종 승인 대기" };
    if (o.order_state === "running") return { at: 1, label: "집 PC에서 제작 중" };
    if (o.order_state === "queued") return { at: 1, label: "집 PC가 가져가기를 기다리는 중" };
    return { at: 0, label: /^CANCELLED:/.test(o.order_error || "") ? "" : o.order_state === "expired" ? "집 PC가 하루 안에 가져가지 않아 만료됨" : o.status === "rejected" && o.order_state === "done" ? "반려됨" : "자동 제작 실패: " + (o.order_error || "이유 미상") };
  }
  function items() { return orders.map(function (o) { var s = stage(o), a = auto(o); return { id: o.request_id, title: (a && a.title) || o.title, at: s.at, label: s.label, auto: !!a }; }); }

  function refresh() {
    clearTimeout(timer); var c = ctx(); if (!c.ws || c.demo) { orders = []; return Promise.resolve(); }
    return bridge.api(base()).then(function (r) {
      if (c.ws !== ctx().ws) return;
      var next = (r && r.items) || [], before = JSON.stringify(orders), ready = next.filter(function (o) { return auto(o) && stage(o).at === 2 && orders.some(function (p) { return p.request_id === o.request_id && open(p); }); });
      orders = next; ws = c.ws;
      if (ready.length) say("자동 제작이 끝났습니다. 검토·승인에서 보고 최종 승인해 주세요: " + ready.map(function (o) { return o.title; }).join(", ").slice(0, 120));
      if (JSON.stringify(orders) !== before) document.dispatchEvent(new CustomEvent("nexus:auto-make-changed"));
    }).catch(function () { /* the last known state stays on screen */ }).then(function () { clearTimeout(timer); if (orders.some(open)) timer = setTimeout(tick, 60000); });
  }
  function tick() { if (document.hidden) { timer = setTimeout(tick, 60000); return; } refresh(); }

  function announcer() { var o = orders.filter(function (x) { return x.order_state === "done" && x.order_spec && x.order_spec.announcer; })[0]; return o ? { id: o.order_spec.announcer, voice: o.order_spec.voice || "" } : { id: DEFAULT_ANNOUNCER, voice: "" }; }
  function make(list) {
    var c = ctx(); if (busy || !list.length) return Promise.resolve();
    if (c.demo) { say("샘플 미리보기에서는 자동 제작을 맡길 수 없습니다.", true); return Promise.resolve(); }
    if (["owner", "admin", "editor"].indexOf(c.role) < 0) { say("제작을 맡길 권한이 없습니다. 워크스페이스 관리자에게 요청해 주세요.", true); return Promise.resolve(); }
    busy = true;
    return refresh().then(function () {
      var doing = {}; orders.forEach(function (o) { var a = auto(o); if (a && (open(o) || stage(o).at === 2)) doing[a.title] = 1; });
      var fresh = list.filter(function (a) { return !doing[a.title]; }), now = fresh.slice(0, MAX), who = announcer(), ok = 0, bad = "";
      var run = now.reduce(function (p, a) {
        return p.then(function () {
          return bridge.api(base(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ title: String(a.title_ko || a.title).slice(0, 200), spec: { announcer: who.id, voice: who.voice, script: "", srt: true, rights_confirmed: true, auto: a } }) })
            .then(function () { ok += 1; }, function (e) { bad = (e && e.message) || "오류"; });
        });
      }, Promise.resolve());
      return run.then(function () {
        var t = [];
        if (ok) t.push(ok + "개를 집 PC에 맡겼습니다. 대본부터 영상까지 만들어 약 " + ok * MINUTES + "분 뒤 '최종 승인'에 올라옵니다.");
        if (list.length > fresh.length) t.push(list.length - fresh.length + "개는 이미 만들고 있거나 승인을 기다리고 있습니다.");
        if (fresh.length > now.length) t.push("한 번에 " + MAX + "개까지라 " + (fresh.length - now.length) + "개는 맡기지 않았습니다.");
        if (bad) t.push("맡기지 못한 것이 있습니다: " + bad);
        say(t.join(" "), !!bad); return refresh();
      });
    }).then(function () { busy = false; }, function () { busy = false; });
  }
  document.addEventListener("nexus:auto-make", function (e) { make(((e.detail && e.detail.items) || []).filter(function (a) { return a && a.title; })); });
  /* the owner's switch, above the videos that wait for approval */
  var plan = null, planWs = "";
  function agree(list) { /* how often the person decided what the AI advised: the basis for handing approval over one day */
    var n = 0, same = 0; list.forEach(function (o) {
      var a = o.check && o.check.advice, d = o.order_state === "done" && (o.status === "approved" || o.status === "published" ? "approve" : o.status === "rejected" ? "hold" : ""); if (!a || !d) return; n += 1; if (a === d) same += 1;
    }); return n ? "지금까지 결정 " + n + "건 중 " + same + "건이 AI 의견과 같았습니다." : "";
  }
  function panel(el, list) {
    var box = el.querySelector("[data-am-panel]"), c = ctx(); if (!box || !c.ws || c.demo) return;
    if (planWs !== c.ws) { planWs = c.ws; plan = null; bridge.api("/api/hosted/workspaces/" + encodeURIComponent(c.ws) + "/auto-make").then(function (p) { if (ctx().ws === c.ws) { plan = p; panel(el, list); } }, function () { planWs = ""; }); return; }
    if (!plan) return;
    var on = plan.enabled, mine = plan.can_change;
    box.innerHTML = '<div class="am-bar"><p><b>AI 자동 제작 ' + (on ? "켜짐" : "꺼짐") + "</b> " + (on ? "AI가 소재를 골라 하루 " + plan.per_day + "편까지 만들어 아래에 올립니다. 보고 승인이나 반려만 누르면 됩니다." : "켜면 AI가 소재 선정부터 영상까지 합니다. 승인 전에는 게시되지 않습니다.") + " " + agree(list) + "</p>" +
      (mine ? '<label>하루 <select data-am-day>' + [1, 2, 3, 5, 10].concat([1, 2, 3, 5, 10].indexOf(plan.per_day) < 0 ? [plan.per_day] : []).map(function (k) { return '<option value="' + k + '"' + (k === plan.per_day ? " selected" : "") + ">" + k + "편</option>"; }).join("") + '</select></label><button type="button" class="btn' + (on ? "" : " primary") + '" data-am-switch aria-pressed="' + on + '">' + (on ? "끄기" : "켜기") + "</button>" : "") + "</div>";
    box.onclick = function (e) { if (e.target.closest("[data-am-switch]")) save(!plan.enabled, plan.per_day); };
    box.onchange = function (e) { if (e.target.matches("[data-am-day]")) save(plan.enabled, Number(e.target.value)); };
    function save(enabled, day) {
      bridge.api("/api/hosted/workspaces/" + encodeURIComponent(c.ws) + "/auto-make", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ enabled: enabled, per_day: day }) })
        .then(function (p) { plan = p; panel(el, list); say(enabled ? "켰습니다. 다음 수집이 끝나면 AI가 하루 " + day + "편까지 만들기 시작합니다." : "껐습니다. 이미 맡긴 영상은 그대로 완성됩니다."); }, function (x) { say("바꾸지 못했습니다. " + ((x && x.message) || ""), true); panel(el, list); });
    }
  }
  function init(b) { bridge = b; refresh(); }
  window.NexusAutoMake = { init: init, items: items, panel: panel, refresh: function () { if (bridge && ctx().ws !== ws) refresh(); }, _stage: stage };
})();
