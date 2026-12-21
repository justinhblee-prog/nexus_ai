/* NEXUS Coupang link queue for the 03 review queue (blog approval preview).
   Adds "쿠팡 링크 대기열 등록" to the affiliate link editor of a blog draft: each {{LINK_n}}
   row's product name is queued as a search keyword for the home-PC Coupang bot, and a
   pending / done / failed badge is shown per row. When the bot has issued a
   link.coupang.com link it is filled into that row's URL field (the existing change
   handler then updates the preview). Approval itself is unchanged. */
(function () {
  "use strict";

  var bridge = null;
  var DRAFT_ID = /^[A-Za-z0-9._:-]{1,200}$/;
  var COUPANG = /^https:\/\/link\.coupang\.com\//;

  function clean(v) { return String(v == null ? "" : v).replace(/\s+/g, " ").trim(); }
  function ctx() {
    var s = bridge && typeof bridge.state === "function" ? bridge.state() || {} : {};
    return { ws: s.active && s.active.workspace_id, role: String((s.active && s.active.member_role) || "").toLowerCase() };
  }
  function ready() { return !!(bridge && typeof bridge.api === "function" && ctx().ws); }
  function canWrite() { var r = ctx().role; return r === "owner" || r === "admin" || r === "editor"; }
  function say(msg, err) { if (bridge && typeof bridge.say === "function") bridge.say(msg, err); }
  /* Queue drafts sent from the block editor use <draft>:<channel> as post id. */
  function baseDraft(postId) { return String(postId || "").replace(/:(naver_blog|tistory)$/, ""); }
  function path(ws) { return "/api/hosted/workspaces/" + encodeURIComponent(ws) + "/coupang-link-requests"; }
  function slotOf(variable) { var m = /^LINK_(\d{1,2})$/.exec(String(variable || "")); var n = m ? Number(m[1]) : 0; return n >= 1 && n <= 50 ? n : 0; }

  var LABELS = { pending: "쿠팡 링크 대기", done: "쿠팡 링크 완료", failed: "쿠팡 링크 실패" };

  function paint(editor, items) {
    var bySlot = {};
    (items || []).forEach(function (it) { bySlot[it.slot_index] = it; });
    Array.prototype.forEach.call(editor.querySelectorAll("[data-ap-affiliate-var]"), function (row) {
      var it = bySlot[slotOf(row.dataset.apAffiliateVar)];
      var badge = row.querySelector("[data-cp-badge]");
      if (badge) {
        badge.dataset.cpState = it ? it.status : "none";
        badge.textContent = it ? LABELS[it.status] || it.status : "쿠팡 링크 미등록";
        badge.title = it && it.status === "failed" ? it.error || "" : it ? "검색어: " + it.keyword : "";
      }
      var input = row.querySelector("[data-ap-var-url]");
      if (it && it.status === "done" && COUPANG.test(it.short_url || "") && input && input.value !== it.short_url && (!clean(input.value) || COUPANG.test(input.value))) {
        input.value = it.short_url;
        input.dispatchEvent(new Event("input", { bubbles: true }));
        input.dispatchEvent(new Event("change", { bubbles: true }));
      }
    });
    var pending = (items || []).some(function (it) { return it.status === "pending"; });
    window.clearTimeout(editor._cpTimer);
    if (pending) editor._cpTimer = window.setTimeout(function () { if (editor.isConnected) load(editor); }, 20000);
  }

  function load(editor) {
    var ws = ctx().ws, draft = editor.dataset.cpDraft;
    if (!ready() || !draft) return;
    bridge.api(path(ws) + "?draft_id=" + encodeURIComponent(draft)).then(function (r) { paint(editor, r && r.items); }, function () {});
  }

  function queue(editor, button) {
    var items = [];
    Array.prototype.forEach.call(editor.querySelectorAll("[data-ap-affiliate-var]"), function (row) {
      var slot = slotOf(row.dataset.apAffiliateVar);
      var name = clean((row.querySelector("[data-ap-var-label]") || {}).value);
      if (slot && name && !/^제품\s*\d+$/.test(name)) items.push({ slot_index: slot, keyword: name.slice(0, 120), product_name: name.slice(0, 200) });
    });
    var note = editor.querySelector("[data-cp-note]");
    if (!items.length) { if (note) note.textContent = "상품명을 실제 검색어로 바꾼 뒤 등록하세요."; return; }
    if (!ready() || !canWrite()) { say("로그인한 워크스페이스의 편집자만 쿠팡 링크를 요청할 수 있습니다.", true); return; }
    button.disabled = true;
    bridge.api(path(ctx().ws), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ draft_id: editor.dataset.cpDraft, items: items })
    }).then(function (r) {
      button.disabled = false;
      if (note) note.textContent = items.length + "개 검색어를 등록했습니다. 집 PC 봇이 링크를 만들면 자동으로 채워집니다.";
      paint(editor, r && r.items);
    }, function (e) {
      button.disabled = false;
      if (note) note.textContent = "등록 실패: " + ((e && e.message) || "");
    });
  }

  function enhance(editor) {
    if (editor.dataset.cpReady) return;
    var draft = baseDraft(editor.dataset.apEditorPost);
    editor.dataset.cpReady = "1";
    if (!DRAFT_ID.test(draft) || !ready()) return;
    editor.dataset.cpDraft = draft;
    var bar = document.createElement("div");
    bar.className = "cp-bar";
    bar.innerHTML = '<button type="button" class="btn" data-cp-queue>쿠팡 링크 대기열 등록</button><span class="ap-note" data-cp-note>상품명을 검색어로 집 PC 쿠팡 봇에 보냅니다.</span>';
    var head = editor.querySelector(".ap-editor-head");
    if (head && head.parentNode) head.parentNode.insertBefore(bar, head.nextSibling); else editor.insertBefore(bar, editor.firstChild);
    Array.prototype.forEach.call(editor.querySelectorAll("[data-ap-affiliate-var]"), function (row) {
      if (!slotOf(row.dataset.apAffiliateVar)) return;
      var badge = document.createElement("span");
      badge.className = "cp-badge";
      badge.setAttribute("data-cp-badge", "");
      badge.dataset.cpState = "none";
      badge.textContent = "쿠팡 링크 미등록";
      row.appendChild(badge);
    });
    bar.querySelector("[data-cp-queue]").addEventListener("click", function (event) { queue(editor, event.currentTarget); });
    load(editor);
  }

  function scan(node) {
    if (!node || node.nodeType !== 1) return;
    if (node.matches && node.matches("[data-ap-affiliate-editor]")) enhance(node);
    if (node.querySelectorAll) Array.prototype.forEach.call(node.querySelectorAll("[data-ap-affiliate-editor]"), enhance);
  }

  function init(nextBridge) {
    bridge = nextBridge || bridge;
    if (init.started || typeof MutationObserver !== "function") return;
    init.started = true;
    new MutationObserver(function (records) {
      records.forEach(function (r) { Array.prototype.forEach.call(r.addedNodes, scan); });
    }).observe(document.body, { childList: true, subtree: true });
    scan(document.body);
  }

  window.NexusCoupangLinks = { init: init, _baseDraft: baseDraft, _paint: paint };
})();
