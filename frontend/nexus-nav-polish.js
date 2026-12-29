/* NEXUS left menu polish: the "국가·소스별 탐색" item gets a compass icon the same size as the other menu icons and a
   small count badge (how many trends are collected, read from the source chips already on the discovery screen).
   Nothing is fetched and no existing node is removed: the item keeps opening the same screen. */
(function () {
  "use strict";

  var ITEM = '.nav-sub-item[data-view="discovery"]';
  var timer = null;
  var observing = false;
  var tries = 0;

  function q(sel, root) { return (root || document).querySelector(sel); }
  function svgEl(tag, attrs) {
    var e = document.createElementNS("http://www.w3.org/2000/svg", tag);
    Object.keys(attrs).forEach(function (k) { e.setAttribute(k, attrs[k]); });
    return e;
  }

  function setCompass(btn) {
    var svg = q("svg", btn);
    if (!svg || svg.getAttribute("data-nxn-compass")) return;
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    svg.appendChild(svgEl("circle", { cx: "12", cy: "12", r: "9" }));
    svg.appendChild(svgEl("polygon", { points: "15.5 8.5 13.5 13.5 8.5 15.5 10.5 10.5" }));
    svg.setAttribute("data-nxn-compass", "1");
  }

  /* [{label, count}] from the source chips of the discovery list (data-source-count), or null when not drawn yet. */
  function sourceCounts() {
    var chips = document.querySelectorAll("[data-source-chip]");
    if (!chips.length) return null;
    var out = [];
    for (var i = 0; i < chips.length; i++) {
      var n = parseInt(chips[i].getAttribute("data-source-count"), 10);
      if (!isFinite(n)) continue;
      var label = String(chips[i].textContent || "").replace(/\s*\d+건.*$/, "").replace(/\s+/g, " ").trim();
      out.push({ label: label, count: n });
    }
    return out;
  }

  function total(list) {
    var t = 0;
    list.forEach(function (x) { t += x.count; });
    return t;
  }

  function badge(btn, list) {
    var b = q(".nxn-count", btn);
    var t = list ? total(list) : 0;
    if (!list || t <= 0) { if (b) b.hidden = true; return; }
    if (!b) {
      b = document.createElement("span");
      b.className = "nxn-count";
      btn.appendChild(b);
    }
    b.hidden = false;
    var text = String(t);
    if (b.textContent !== text) b.textContent = text;
    var detail = "수집된 트렌드 " + t + "건 · " + list.filter(function (x) { return x.count > 0; })
      .map(function (x) { return x.label + " " + x.count; }).join(" · ");
    if (b.getAttribute("title") !== detail) b.setAttribute("title", detail);
  }

  function render() {
    var btn = q(ITEM);
    if (!btn) return;
    setCompass(btn);
    badge(btn, sourceCounts());
  }

  function schedule() {
    if (timer) return;
    timer = setTimeout(function () { timer = null; try { render(); } catch (_) { /* never break the screen */ } }, 400);
  }

  function init() {
    render();
    if (!observing && typeof MutationObserver === "function") {
      observing = true;
      var root = document.getElementById("global-intelligence-root") || document.body;
      new MutationObserver(function (list) {
        for (var i = 0; i < list.length; i++) {
          var tg = list[i].target;
          var el = tg && (tg.nodeType === 1 ? tg : tg.parentNode);
          if (el && el.closest && !el.closest(".nxn-count")) { schedule(); return; }
        }
      }).observe(root, { childList: true, subtree: true });
    }
    if (!q(ITEM) && tries < 10) { tries += 1; setTimeout(init, 1000); }
    return { render: render };
  }

  window.NexusNavPolish = { init: init, _total: total };
})();
