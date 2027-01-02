/* NEXUS watcher API keys (Settings > 외부 워처 API 키).
   Owners/admins issue a key that an external watcher or assistant sends as the
   X-Api-Key header to GET /api/coupang-targets, POST /api/coupang-links and the
   Naver/Tistory publish watcher paths (GET /api/naver-blog/manifest, POST/GET /api/publish/report).
   The key is still shown once at creation, and owners/admins can reveal or copy an
   active key again through POST .../api-keys/{id}/reveal. The server keeps the SHA-256
   hash used for authentication, the "nxk_xxxxxxxx" prefix and an AES-GCM encrypted copy;
   the encryption key stays on the server. Keys issued before encrypted storage existed
   cannot be revealed and are labelled as legacy keys. The revealed plaintext only lives
   in this page's memory until hidden or the list reloads; it is never written to browser storage.
   Keys only reach the Coupang link rows of this workspace and can be revoked here. */
(function () {
  "use strict";

  var bridge = null;
  var lastWs = "";
  var shown = {};

  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function ctx() {
    var s = bridge && typeof bridge.state === "function" ? bridge.state() || {} : {};
    return { ws: s.active && s.active.workspace_id, role: String((s.active && s.active.member_role) || "").toLowerCase() };
  }
  function isAdmin() { var r = ctx().role; return r === "owner" || r === "admin"; }
  function say(msg, err) { if (bridge && typeof bridge.say === "function") bridge.say(msg, err); }
  function errorText(e) { return e && e.message ? " (" + e.message + ")" : ""; }
  function base() { return "/api/hosted/workspaces/" + encodeURIComponent(ctx().ws) + "/api-keys"; }
  function when(v) {
    if (!v) return "사용 기록 없음";
    var d = new Date(v);
    return isNaN(d) ? String(v) : d.toLocaleString("ko-KR", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" });
  }
  function has(list, id) { return Object.prototype.hasOwnProperty.call(list, id); }
  function copyText(text) {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") return navigator.clipboard.writeText(text);
    return Promise.reject(new Error("클립보드를 사용할 수 없습니다."));
  }
  function postJson(path, body) {
    return bridge.api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: body });
  }
  // Never cached or written to storage; the plaintext stays in closure memory only while shown.
  function reveal(id) {
    return postJson(base() + "/" + encodeURIComponent(id) + "/reveal", "{}").then(function (res) {
      if (!res || !res.key) throw new Error("키를 받지 못했습니다.");
      return res.key;
    });
  }

  function host() {
    var el = document.getElementById("watcher-api-keys");
    if (el) return el;
    var anchor = document.getElementById("manual-channel-panel");
    if (!anchor || !anchor.parentNode) return null;
    el = document.createElement("article");
    el.className = "card section";
    el.id = "watcher-api-keys";
    anchor.parentNode.insertBefore(el, anchor.nextSibling);
    return el;
  }

  function shell(el) {
    el.innerHTML =
      '<div class="view-head"><div><h4>외부 워처 · 비서 API 키</h4>' +
      '<p class="muted">집 PC 쿠팡 봇이나 네이버·티스토리 워처가 <code>X-Api-Key</code> 헤더로 <code>GET /api/coupang-targets</code>, <code>POST /api/coupang-links</code>, <code>GET /api/naver-blog/manifest</code>, <code>POST /api/publish/report</code>를 호출할 때 씁니다. 키는 만들 때 한 번 보이고, 소유자·관리자는 사용 중인 키를 <b>보기</b>·<b>복사</b>로 다시 볼 수 있습니다. 서버에는 인증용 해시와 암호화된 사본만 저장되며, 다시 본 키는 <b>숨기기</b>를 누르거나 화면을 벗어나면 지워집니다. 암호화 사본이 없는 이전 발급 키는 다시 볼 수 없고, 폐기 후 새로 만들면 다시 보기·복사할 수 있습니다. 이 키로는 이 워크스페이스의 쿠팡 링크와 발행 대기열(매니페스트·발행 보고)만 다룰 수 있습니다.</p></div></div>' +
      '<form class="ak-form" data-ak-form autocomplete="off"><input data-ak-name maxlength="60" placeholder="예: 집 PC 쿠팡 봇" aria-label="키 이름" required>' +
      '<button class="btn primary" type="submit">새 키 만들기</button></form>' +
      '<div class="ak-once" data-ak-once hidden></div>' +
      '<div class="ak-list" data-ak-list><p class="muted">불러오는 중…</p></div>';
  }

  // Revoked keys pile up as keys are rotated: the list shows the active keys, and the revoked ones sit in a
  // collapsed fold (newest first, at most MAX_OFF shown). Nothing is deleted - only hidden from this view.
  var MAX_OFF = 5;
  function split(items) {
    var on = [], off = [];
    (items || []).forEach(function (k) { (k.revoked_at ? off : on).push(k); });
    off.sort(function (a, b) { return String(b.revoked_at).localeCompare(String(a.revoked_at)); });
    return { on: on, off: off.slice(0, MAX_OFF), hidden: Math.max(0, off.length - MAX_OFF), total: off.length };
  }

  function actions(k) {
    if (k.revoked_at) return "";
    var id = esc(k.id);
    var html = "";
    if (k.can_reveal) {
      html += '<button class="btn" type="button" data-ak-reveal="' + id + '">' + (has(shown, k.id) ? "숨기기" : "보기") + '</button>' +
        '<button class="btn" type="button" data-ak-copy="' + id + '">복사</button>';
    } else if (k.can_reveal === false) {
      html += '<span class="muted ak-legacy">이전 발급 키 (재발급 시 다시 보기 가능)</span>';
    }
    html += '<button class="btn" type="button" data-ak-revoke="' + id + '">폐기</button>';
    return html;
  }

  function row(k) {
    var off = !!k.revoked_at;
    var plain = has(shown, k.id) ? shown[k.id] : "";
    return '<div class="ak-row' + (off ? " is-off" : "") + '" data-ak-row="' + esc(k.id) + '"><b>' + esc(k.name) + '</b><code>' + esc(k.key_prefix) + '…</code>' +
      '<span class="muted">' + (off ? "폐기됨" : "마지막 사용 " + esc(when(k.last_used_at))) + "</span>" +
      '<span class="ak-actions">' + actions(k) + "</span>" +
      (plain ? '<div class="ak-reveal" data-ak-reveal-box><code data-ak-plain>' + esc(plain) + "</code></div>" : "") + "</div>";
  }

  function paint(el, items) {
    var list = el.querySelector("[data-ak-list]");
    if (!items.length) { list.innerHTML = '<p class="muted">아직 만든 키가 없습니다.</p>'; return; }
    var old = list.querySelector("details");
    var wasOpen = !!(old && old.open);
    var g = split(items);
    var html = g.on.length ? g.on.map(row).join("") : '<p class="muted">사용 중인 키가 없습니다.</p>';
    if (g.total) {
      html += '<details class="ak-off"' + (wasOpen ? " open" : "") + '><summary>폐기된 키 ' + g.total + '개</summary>' +
        g.off.map(row).join("") +
        (g.hidden ? '<p class="muted">이전 폐기 키 ' + g.hidden + '개는 목록에서 생략했습니다.</p>' : "") + "</details>";
    }
    list.innerHTML = html;
  }

  function load(el) {
    shown = {};
    return bridge.api(base()).then(function (res) { paint(el, (res && res.items) || []); })
      .catch(function (e) {
        el.querySelector("[data-ak-list]").innerHTML = '<p class="muted">키 목록을 불러오지 못했습니다. ' + esc((e && e.message) || "") + "</p>";
      });
  }

  function showPlain(el, id, key) {
    shown[id] = key;
    var rowEl = el.querySelector('[data-ak-row="' + id + '"]');
    if (rowEl && !rowEl.querySelector("[data-ak-reveal-box]")) {
      var box = document.createElement("div");
      box.className = "ak-reveal";
      box.setAttribute("data-ak-reveal-box", "");
      var code = document.createElement("code");
      code.setAttribute("data-ak-plain", "");
      code.textContent = key;
      box.appendChild(code);
      rowEl.appendChild(box);
    }
  }

  function hidePlain(el, id) {
    delete shown[id];
    var box = el.querySelector('[data-ak-row="' + id + '"] [data-ak-reveal-box]');
    if (box && box.parentNode) box.parentNode.removeChild(box);
  }

  function wire(el) {
    el.addEventListener("submit", function (ev) {
      if (!ev.target.matches("[data-ak-form]")) return;
      ev.preventDefault();
      var input = el.querySelector("[data-ak-name]");
      var name = String(input.value || "").replace(/\s+/g, " ").trim();
      if (!name) return;
      postJson(base(), JSON.stringify({ name: name })).then(function (res) {
        input.value = "";
        var once = el.querySelector("[data-ak-once]");
        once.hidden = false;
        once.innerHTML = '<p><b>지금 복사해 두세요.</b> 소유자·관리자는 아래 목록에서도 다시 보고 복사할 수 있습니다.</p><div class="ak-key"><code data-ak-key>' + esc(res.key) + '</code><button class="btn" type="button" data-ak-copy-once>복사</button><button class="btn" type="button" data-ak-hide>닫기</button></div>';
        say("API 키를 만들었습니다. 지금 복사해 두세요.");
        return load(el);
      }).catch(function (e) { say("API 키를 만들지 못했습니다." + errorText(e), true); });
    });
    el.addEventListener("click", function (ev) {
      var t = ev.target;
      if (t.matches("[data-ak-copy-once]")) {
        var key = el.querySelector("[data-ak-key]").textContent;
        copyText(key).then(function () { say("키를 복사했습니다."); })
          .catch(function (e) { say("키를 복사하지 못했습니다." + errorText(e), true); });
      } else if (t.matches("[data-ak-hide]")) {
        var once = el.querySelector("[data-ak-once]");
        once.hidden = true;
        once.innerHTML = "";
      } else if (t.matches("[data-ak-reveal]")) {
        var id = t.dataset.akReveal;
        if (has(shown, id)) {
          hidePlain(el, id);
          t.textContent = "보기";
          return;
        }
        t.disabled = true;
        reveal(id).then(function (plain) {
          showPlain(el, id, plain);
          t.textContent = "숨기기";
          t.disabled = false;
        }).catch(function (e) {
          t.disabled = false;
          say("API 키를 다시 보지 못했습니다." + errorText(e), true);
        });
      } else if (t.matches("[data-ak-copy]")) {
        var cid = t.dataset.akCopy;
        var pending = has(shown, cid) ? Promise.resolve(shown[cid]) : reveal(cid);
        pending.then(copyText).then(function () { say("키를 복사했습니다."); })
          .catch(function (e) { say("키를 복사하지 못했습니다." + errorText(e), true); });
      } else if (t.matches("[data-ak-revoke]")) {
        t.disabled = true;
        postJson(base() + "/" + encodeURIComponent(t.dataset.akRevoke) + "/revoke", "{}")
          .then(function () { say("키를 폐기했습니다."); return load(el); })
          .catch(function (e) { t.disabled = false; say("키를 폐기하지 못했습니다." + errorText(e), true); });
      }
    });
  }

  function refresh() {
    var c = ctx();
    var el = document.getElementById("watcher-api-keys");
    if (!c.ws || !isAdmin()) { if (el) el.hidden = true; return; }
    el = host();
    if (!el) return;
    el.hidden = false;
    if (!el.dataset.akReady) { shell(el); wire(el); el.dataset.akReady = "1"; }
    if (c.ws !== lastWs) { lastWs = c.ws; load(el); }
  }

  function init(b) {
    bridge = b;
    refresh();
    var view = document.getElementById("view-settings");
    if (view && typeof MutationObserver === "function") {
      new MutationObserver(function () { refresh(); })
        .observe(view, { attributes: true, attributeFilter: ["class", "hidden"] });
    }
    return { refresh: refresh };
  }

  window.NexusApiKeys = { init: init, _when: when, _split: split, _row: row, _wire: wire };
})();
