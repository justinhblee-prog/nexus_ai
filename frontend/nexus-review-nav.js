/* NEXUS review screen navigator (03 검토·승인).
   Adds, without touching what the existing boxes do: a row of summary tiles (what needs a person),
   a sticky list of the boxes and a fold/unfold header on each box. Existing nodes are never moved,
   re-created or re-rendered: a collapsed box only gets the class "rv-collapsed" (CSS display:none),
   so every other module keeps working with the same elements. Counts are read from the screen itself.
   The only thing stored is which boxes the person folded, in this browser (localStorage, optional). */
(function () {
  "use strict";

  var STORE = "nexus.reviewNav.v1";
  var timer = null;
  var observing = false;

  function q(sel, root) { return (root || document).querySelector(sel); }
  function num(text) {
    var m = String(text == null ? "" : text).match(/\d+/);
    return m ? parseInt(m[0], 10) : null;
  }
  function make(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  /* The existing summary row (#review-summary) holds the counts: [final review, rejected, trend approvals]. */
  function chip(i) {
    var box = q("#review-summary");
    var c = box && box.querySelectorAll(".nx-chip")[i];
    var b = c && c.querySelector("b");
    return b ? num(b.textContent) : null;
  }
  function lipsyncCounts() {
    var el = q("#lipsync-orders");
    if (!el) return null;
    return {
      review: el.querySelectorAll(".lo-row.lo-review").length,
      working: el.querySelectorAll(".lo-row.lo-queued, .lo-row.lo-running").length
    };
  }

  var SECTIONS = [
    {
      key: "final", title: "최종 검수 · 반려", nodes: ["#review-bulk-bar", "#review-list"],
      info: function () {
        var a = chip(0), b = chip(1);
        if (a == null && b == null) return { n: null, text: "" };
        return { n: (a || 0) + (b || 0), text: "대기 " + (a || 0) + " · 반려 " + (b || 0) };
      },
      open: function (i) { return i.n > 0; }
    },
    {
      key: "policy", title: "승인 및 전결 정책", nodes: [".review-governance"],
      info: function () {
        var c = chip(2);
        return c == null ? { n: null, text: "설정" } : { n: c, text: "1차 승인 대기 " + c };
      },
      open: function (i) { return i.n > 0; }
    },
    {
      key: "auto", title: "자동 승인 규칙", nodes: ["#auto-approval-rule-card"],
      info: function () { return { n: null, text: "설정" }; },
      open: function () { return false; }
    },
    {
      key: "blog", title: "블로그 글 승인 대기", nodes: ["#review-blog-section"],
      info: function () {
        var el = q("#review-blog-section .view-head-actions");
        var n = el ? num(el.textContent) : null;
        return { n: n, text: n == null ? "" : n + "건" };
      },
      open: function (i) { return i.n > 0; }
    },
    {
      key: "lipsync", title: "립싱크 영상 주문", nodes: ["#lipsync-orders"],
      info: function () {
        var c = lipsyncCounts();
        if (!c) return { n: null, text: "" };
        return { n: c.review + c.working, review: c.review, text: "확인 " + c.review + " · 제작 중 " + c.working };
      },
      open: function () { return true; }
    }
  ];

  /* Tiles: what needs a person right now. Each one jumps to its box. */
  var TILES = [
    { go: "final", label: "최종 검수 대기", value: function () { return chip(0); } },
    { go: "final", label: "반려 · 재검수", value: function () { return chip(1); } },
    { go: "policy", label: "트렌드 1차 승인 대기", value: function () { return chip(2); } },
    { go: "blog", label: "블로그 승인 대기", value: function () { var i = byKey("blog").info(); return i.n; } },
    { go: "lipsync", label: "립싱크 검토 대기", value: function () { var c = lipsyncCounts(); return c ? c.review : null; } }
  ];

  function byKey(k) {
    for (var i = 0; i < SECTIONS.length; i++) if (SECTIONS[i].key === k) return SECTIONS[i];
    return null;
  }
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

  function isOpen(def, info, saved) {
    return Object.prototype.hasOwnProperty.call(saved, def.key) ? !!saved[def.key] : !!def.open(info);
  }

  function ensureHead(def, first) {
    var h = q('.rv-head[data-rv-key="' + def.key + '"]');
    if (!h) {
      h = make("div", "rv-head");
      h.setAttribute("data-rv-key", def.key);
      var btn = make("button", "rv-toggle");
      btn.type = "button";
      btn.setAttribute("aria-expanded", "true");
      btn.appendChild(make("span", "rv-chev"));
      btn.appendChild(make("span", "rv-title", def.title));
      btn.appendChild(make("span", "rv-badge"));
      h.appendChild(btn);
    }
    if (h.nextElementSibling !== first) first.parentNode.insertBefore(h, first);
    return h;
  }

  function ensureNav(view) {
    var nav = q("#rv-nav");
    if (nav) return nav;
    nav = make("div", "rv-nav");
    nav.id = "rv-nav";
    var tiles = make("div", "rv-tiles");
    TILES.forEach(function (t, i) {
      var b = make("button", "rv-tile");
      b.type = "button";
      b.setAttribute("data-rv-go", t.go);
      b.setAttribute("data-rv-tile", String(i));
      b.appendChild(make("b", null, "–"));
      b.appendChild(make("span", null, t.label));
      tiles.appendChild(b);
    });
    var bar = make("div", "rv-bar");
    var chips = make("div", "rv-chips");
    SECTIONS.forEach(function (d) {
      var c = make("button", "rv-chip");
      c.type = "button";
      c.setAttribute("data-rv-go", d.key);
      c.setAttribute("data-rv-chip", d.key);
      c.appendChild(make("span", null, d.title));
      c.appendChild(make("i", null, ""));
      chips.appendChild(c);
    });
    var all = make("div", "rv-all");
    var open = make("button", "rv-link", "모두 펼치기");
    open.type = "button"; open.setAttribute("data-rv-all", "open");
    var close = make("button", "rv-link", "모두 접기");
    close.type = "button"; close.setAttribute("data-rv-all", "close");
    all.appendChild(open); all.appendChild(close);
    bar.appendChild(chips); bar.appendChild(all);
    nav.appendChild(tiles); nav.appendChild(bar);
    var anchor = q("#review-command", view);
    if (anchor && anchor.parentNode === view) view.insertBefore(nav, anchor.nextSibling);
    else view.insertBefore(nav, view.firstChild);
    return nav;
  }

  function setText(el, text) { if (el && el.textContent !== text) el.textContent = text; }

  function render() {
    var view = q("#view-review");
    if (!view) return;
    var nav = ensureNav(view);
    var saved = readSaved();
    SECTIONS.forEach(function (def) {
      var nodes = nodesOf(def);
      var chipEl = q('[data-rv-chip="' + def.key + '"]', nav);
      if (!nodes.length) { if (chipEl) chipEl.hidden = true; return; }
      if (chipEl) chipEl.hidden = false;
      var info = def.info();
      var open = isOpen(def, info, saved);
      var head = ensureHead(def, nodes[0]);
      var btn = head.firstChild;
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      head.classList.toggle("rv-has-work", info.n != null && info.n > 0);
      setText(q(".rv-badge", head), info.text || "");
      nodes.forEach(function (n) { n.classList.toggle("rv-collapsed", !open); });
      if (chipEl) {
        chipEl.classList.toggle("rv-has-work", info.n != null && info.n > 0);
        setText(q("i", chipEl), info.n != null && info.n > 0 ? String(info.n) : "");
      }
    });
    TILES.forEach(function (t, i) {
      var el = q('[data-rv-tile="' + i + '"]', nav);
      if (!el) return;
      var v = t.value();
      setText(q("b", el), v == null ? "–" : String(v));
      el.classList.toggle("on", v != null && v > 0);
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
    var head = q('.rv-head[data-rv-key="' + key + '"]');
    if (head && head.scrollIntoView) head.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function onClick(ev) {
    var t = ev.target && ev.target.closest ? ev.target : null;
    if (!t) return;
    var tog = t.closest(".rv-toggle");
    if (tog) {
      var key = tog.parentNode.getAttribute("data-rv-key");
      setOpen(key, tog.getAttribute("aria-expanded") !== "true");
      render();
      return;
    }
    var to = t.closest("[data-rv-go]");
    if (to) { go(to.getAttribute("data-rv-go")); return; }
    var all = t.closest("[data-rv-all]");
    if (all) {
      var openAll = all.getAttribute("data-rv-all") === "open";
      var saved = readSaved();
      SECTIONS.forEach(function (d) { saved[d.key] = openAll; });
      writeSaved(saved);
      render();
    }
  }

  function init() {
    var view = q("#view-review");
    if (!view) return { render: render };
    if (!view.getAttribute("data-rv-wired")) {
      view.setAttribute("data-rv-wired", "1");
      view.addEventListener("click", onClick);
    }
    render();
    if (!observing && typeof MutationObserver === "function") {
      observing = true;
      new MutationObserver(function (list) {
        for (var i = 0; i < list.length; i++) {
          var tg = list[i].target;
          var el = tg && (tg.nodeType === 1 ? tg : tg.parentNode);
          if (el && el.closest && !el.closest("#rv-nav, .rv-head")) { schedule(); return; }
        }
      }).observe(view, { childList: true, subtree: true, characterData: true });
    }
    return { render: render };
  }

  window.NexusReviewNav = { init: init, _num: num, _isOpen: isOpen, _sections: SECTIONS };
})();
