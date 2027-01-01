/* NEXUS workspace settings navigator (워크스페이스 설정).
   Adds, without touching what the existing boxes do: a sticky list of the setting boxes and a fold/unfold
   header on each box. Existing nodes are never moved, re-created or re-rendered: a folded box only gets the class
   "st-collapsed" (CSS display:none), so every other module keeps working with the same elements.
   The only thing stored is which boxes the person folded or opened, in this browser (localStorage, optional). */
(function () {
  "use strict";

  var STORE = "nexus.settingsNav.v1";
  var timer = null;
  var observing = false;

  function q(sel, root) { return (root || document).querySelector(sel); }
  function make(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  /* Each box is one existing element of the settings screen. Only the first box starts open. */
  var SECTIONS = [
    { key: "members", title: "사용자와 권한", nodes: ["#workspace-members"], open: true },
    { key: "platforms", title: "연결 가능한 플랫폼", nodes: ["#social-platforms"], open: true },
    { key: "accounts", title: "연결된 소셜 계정", nodes: ["#settings-accounts-section .v3-settings-cols"], open: false },
    { key: "manual", title: "수동 계정 · 블로그 등록", nodes: ["#manual-channel-panel"], open: false },
    { key: "keys", title: "외부 워처 · 비서 API 키", nodes: ["#watcher-api-keys"], open: false },
    { key: "policy", title: "자동화 · 게시 안전 규칙", nodes: ["#settings-rules-section", "#settings-rules-section + .settings-grid"], open: false },
    { key: "aistudio", title: "AI Studio 서버 연결", nodes: ["#ai-studio-settings"], open: false },
    { key: "layout", title: "메인 레이아웃", nodes: ["#settings-layout-section"], open: false }
  ];

  function nodesOf(def) {
    var out = [];
    def.nodes.forEach(function (s) { var n = q(s); if (n) out.push(n); });
    return out;
  }

  function readSaved() {
    try { var v = JSON.parse(localStorage.getItem(STORE) || "{}"); return v && typeof v === "object" ? v : {}; }
    catch (_) { return {}; }
  }
  function writeSaved(v) { try { localStorage.setItem(STORE, JSON.stringify(v)); } catch (_) { /* storage is optional */ } }

  function isOpen(def, saved) {
    return Object.prototype.hasOwnProperty.call(saved, def.key) ? !!saved[def.key] : !!def.open;
  }

  function ensureHead(def, first) {
    var h = q('.st-head[data-st-key="' + def.key + '"]');
    if (!h) {
      h = make("div", "st-head");
      h.setAttribute("data-st-key", def.key);
      var btn = make("button", "st-toggle");
      btn.type = "button";
      btn.setAttribute("aria-expanded", "true");
      btn.appendChild(make("span", "st-chev"));
      btn.appendChild(make("span", "st-title", def.title));
      h.appendChild(btn);
    }
    if (h.nextElementSibling !== first) first.parentNode.insertBefore(h, first);
    return h;
  }

  function ensureNav(view) {
    var nav = q("#st-nav");
    if (nav) return nav;
    nav = make("div", "st-nav");
    nav.id = "st-nav";
    var bar = make("div", "st-bar");
    var chips = make("div", "st-chips");
    SECTIONS.forEach(function (d) {
      var c = make("button", "st-chip", d.title);
      c.type = "button";
      c.setAttribute("data-st-go", d.key);
      c.setAttribute("data-st-chip", d.key);
      chips.appendChild(c);
    });
    var all = make("div", "st-all");
    var open = make("button", "st-link", "모두 펼치기");
    open.type = "button"; open.setAttribute("data-st-all", "open");
    var close = make("button", "st-link", "모두 접기");
    close.type = "button"; close.setAttribute("data-st-all", "close");
    all.appendChild(open); all.appendChild(close);
    bar.appendChild(chips); bar.appendChild(all);
    nav.appendChild(bar);
    var anchor = q("#settings-command", view);
    if (anchor && anchor.parentNode === view) view.insertBefore(nav, anchor.nextSibling);
    else view.insertBefore(nav, view.firstChild);
    return nav;
  }

  function render() {
    var view = q("#view-settings");
    if (!view) return;
    var nav = ensureNav(view);
    var saved = readSaved();
    SECTIONS.forEach(function (def) {
      var nodes = nodesOf(def);
      var chipEl = q('[data-st-chip="' + def.key + '"]', nav);
      if (!nodes.length) { if (chipEl) chipEl.hidden = true; return; }
      if (chipEl) chipEl.hidden = false;
      var open = isOpen(def, saved);
      var head = ensureHead(def, nodes[0]);
      head.firstChild.setAttribute("aria-expanded", open ? "true" : "false");
      nodes.forEach(function (n) { n.classList.toggle("st-collapsed", !open); });
    });
  }

  function schedule() {
    if (timer) return;
    timer = setTimeout(function () { timer = null; try { render(); } catch (_) { /* never break the screen */ } }, 150);
  }

  function setOpen(key, open) {
    var saved = readSaved();
    saved[key] = !!open;
    writeSaved(saved);
  }

  function go(key) {
    setOpen(key, true);
    render();
    var head = q('.st-head[data-st-key="' + key + '"]');
    if (head && head.scrollIntoView) head.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function onClick(ev) {
    var t = ev.target && ev.target.closest ? ev.target : null;
    if (!t) return;
    var tog = t.closest(".st-toggle");
    if (tog) {
      setOpen(tog.parentNode.getAttribute("data-st-key"), tog.getAttribute("aria-expanded") !== "true");
      render();
      return;
    }
    var to = t.closest("[data-st-go]");
    if (to) { go(to.getAttribute("data-st-go")); return; }
    var all = t.closest("[data-st-all]");
    if (all) {
      var openAll = all.getAttribute("data-st-all") === "open";
      var saved = readSaved();
      SECTIONS.forEach(function (d) { saved[d.key] = openAll; });
      writeSaved(saved);
      render();
    }
  }

  function init() {
    var view = q("#view-settings");
    if (!view) return { render: render };
    if (!view.getAttribute("data-st-wired")) {
      view.setAttribute("data-st-wired", "1");
      view.addEventListener("click", onClick);
    }
    render();
    if (!observing && typeof MutationObserver === "function") {
      observing = true;
      new MutationObserver(function (list) {
        for (var i = 0; i < list.length; i++) {
          var tg = list[i].target;
          var el = tg && (tg.nodeType === 1 ? tg : tg.parentNode);
          if (el && el.closest && !el.closest("#st-nav, .st-head")) { schedule(); return; }
        }
      }).observe(view, { childList: true, subtree: true, characterData: true });
    }
    return { render: render };
  }

  window.NexusSettingsNav = { init: init, _isOpen: isOpen, _sections: SECTIONS };
})();
