/* NEXUS members (설정 > 사용자와 권한).
   The owner gives access by e-mail; the person joins by signing in with that confirmed address. Nothing is mailed and
   there is no secret link. Only the owner invites, changes a role or removes someone; an admin sees the list. */
(function () {
  "use strict";
  var bridge = null, seenWs = "", data = null, busy = false;
  var ROLE = { owner: "소유자", admin: "관리", editor: "제작", viewer: "보기" };
  var DOES = { admin: "제작과 최종 승인", editor: "제작 의뢰와 수정", viewer: "지도와 결과 보기만" };

  function esc(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function ctx() { var s = (bridge && bridge.state && bridge.state()) || {}; return { ws: s.active && s.active.workspace_id, role: String((s.active && s.active.member_role) || "").toLowerCase(), demo: !!s.samplePreview }; }
  function base() { return "/api/hosted/workspaces/" + encodeURIComponent(ctx().ws); }
  function say(t, bad) { if (bridge && bridge.say) bridge.say(t, bad); }
  function day(v) { var d = new Date(v); return isNaN(d) ? "" : d.getMonth() + 1 + "/" + d.getDate(); }
  function options(now) { return ["viewer", "editor", "admin"].map(function (r) { return '<option value="' + r + '"' + (r === now ? " selected" : "") + ">" + ROLE[r] + " (" + DOES[r] + ")</option>"; }).join(""); }

  function host() {
    var el = document.getElementById("workspace-members"); if (el) return el;
    var anchor = document.getElementById("settings-accounts-section"); if (!anchor || !anchor.parentNode) return null;
    el = document.createElement("article"); el.className = "card section"; el.id = "workspace-members"; anchor.parentNode.insertBefore(el, anchor); return el;
  }
  function person(m, mine) {
    var fixed = m.role === "owner" || !mine;
    return '<li data-mb-user="' + esc(m.user_id) + '"><b>' + esc(m.email || "이메일 없음") + "</b>" + (fixed ? "<span>" + esc(ROLE[m.role] || m.role) + "</span>" : '<select data-mb-role aria-label="' + esc(m.email) + ' 권한">' + options(m.role) + '</select><button type="button" class="btn" data-mb-remove>내보내기</button>') + "</li>";
  }
  function paint() {
    var el = host(), mine = ctx().role === "owner"; if (!el) return;
    if (!data) { el.innerHTML = '<div class="view-head"><div><h3>사용자와 권한</h3></div></div><p class="muted">불러오는 중입니다.</p>'; return; }
    var wait = data.invites || [];
    el.innerHTML = '<div class="view-head"><div><h3>사용자와 권한</h3><p class="muted">' + (mine ? "이메일로 권한을 주면, 그 이메일로 가입하거나 로그인하는 것만으로 이 워크스페이스에 들어옵니다. 메일은 자동으로 가지 않으니 주소를 직접 알려 주세요." : "사용자 추가와 권한 변경은 소유자만 할 수 있습니다.") + "</p></div></div>" +
      (mine ? '<form class="mb-form" data-mb-form autocomplete="off"><input type="email" data-mb-email maxlength="254" required placeholder="이메일 주소" aria-label="이메일 주소"><select data-mb-new aria-label="권한">' + options("editor") + '</select><button class="btn primary" type="submit">권한 주기</button><button class="btn" type="button" data-mb-copy>안내문 복사</button></form>' : "") +
      '<ul class="mb-list">' + (data.members || []).map(function (m) { return person(m, mine); }).join("") + "</ul>" +
      (wait.length ? '<h4>아직 들어오지 않은 사람</h4><ul class="mb-list">' + wait.map(function (i) {
        var late = Date.parse(i.expires_at) < Date.now();
        return '<li data-mb-invite="' + esc(i.email) + '"><b>' + esc(i.email) + "</b><span>" + esc(ROLE[i.role] || i.role) + " · " + (late ? "기한이 지남" : day(i.expires_at) + "까지") + "</span>" + (mine ? '<button type="button" class="btn" data-mb-cancel>권한 취소</button>' : "") + "</li>";
      }).join("") + "</ul>" : "");
  }
  function load() {
    var c = ctx(), el = host(); if (!el) return Promise.resolve();
    el.hidden = !c.ws || c.demo || (c.role !== "owner" && c.role !== "admin"); if (el.hidden) return Promise.resolve();
    return bridge.api(base() + "/team").then(function (r) { if (c.ws !== ctx().ws) return; seenWs = c.ws; data = r || {}; paint(); }, function (e) {
      seenWs = ""; el.innerHTML = '<div class="view-head"><div><h3>사용자와 권한</h3></div></div><p role="alert">목록을 불러오지 못했습니다. ' + esc((e && e.message) || "") + ' <button type="button" class="btn" data-mb-reload>다시 불러오기</button></p>';
    });
  }
  function send(path, method, body, done) {
    if (busy) return; busy = true;
    bridge.api(base() + path, { method: method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) })
      .then(function () { say(done); return load(); }, function (e) { say("바꾸지 못했습니다. " + ((e && e.message) || ""), true); return load(); }).then(function () { busy = false; });
  }
  function invitation() { return "NEXUS STUDIO PRO 사용 권한을 드렸습니다.\n아래 주소에서 제가 등록한 이메일로 가입하거나 로그인해 주세요.\n" + window.location.origin + "/signup"; }

  document.addEventListener("submit", function (e) {
    var f = e.target; if (!(f instanceof Element) || !f.matches("[data-mb-form]")) return; e.preventDefault();
    var mail = f.querySelector("[data-mb-email]").value.trim().toLowerCase(), role = f.querySelector("[data-mb-new]").value; if (!mail) return;
    send("/invites", "POST", { email: mail, role: role }, mail + "에게 '" + ROLE[role] + "' 권한을 주었습니다. 이 이메일로 로그인하면 들어옵니다.");
  });
  document.addEventListener("change", function (e) {
    var s = e.target instanceof Element && e.target.matches("#workspace-members [data-mb-role]") ? e.target : null; if (!s) return;
    send("/members/" + encodeURIComponent(s.closest("[data-mb-user]").getAttribute("data-mb-user")) + "/role", "PATCH", { role: s.value }, "권한을 '" + ROLE[s.value] + "'(으)로 바꿨습니다.");
  });
  document.addEventListener("click", function (e) {
    var b = e.target instanceof Element ? e.target.closest("#workspace-members button") : null; if (!b) return;
    if (b.hasAttribute("data-mb-reload")) load();
    else if (b.hasAttribute("data-mb-copy")) { if (navigator.clipboard) navigator.clipboard.writeText(invitation()).then(function () { say("안내문을 복사했습니다. 메신저나 메일에 붙여 넣어 보내 주세요."); }, function () { say("복사하지 못했습니다. 주소: " + window.location.origin + "/signup", true); }); }
    else if (b.hasAttribute("data-mb-cancel")) { var i = b.closest("[data-mb-invite]").getAttribute("data-mb-invite"); send("/invites/remove", "POST", { email: i }, i + "의 권한을 취소했습니다."); }
    else if (b.hasAttribute("data-mb-remove")) {
      var li = b.closest("[data-mb-user]"), who = li.querySelector("b").textContent;
      if (!window.confirm(who + "을(를) 이 워크스페이스에서 내보낼까요? 바로 접속할 수 없게 됩니다. 만든 작업물은 남습니다.")) return;
      send("/members/" + encodeURIComponent(li.getAttribute("data-mb-user")) + "/remove", "POST", {}, who + "을(를) 내보냈습니다.");
    }
  });
  function show() { var v = document.getElementById("view-settings"); if (v && v.classList.contains("active") && seenWs !== ctx().ws) { data = null; paint(); load(); } }
  function init(b) { bridge = b; show(); var v = document.getElementById("view-settings"); if (v) new MutationObserver(show).observe(v, { attributes: true, attributeFilter: ["class"] }); }
  window.NexusMembers = { init: init, refresh: load };
})();
