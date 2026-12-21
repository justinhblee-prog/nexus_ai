/* NEXUS contrast guard (2026-12-21)
   Four themes × four layouts × many legacy stylesheets produced text that was the
   same colour as its background (e.g. "시장 분석" on the country panel, brief
   numbers in Clean Light). Users had to select text to read it.
   After each render this walks visible text, computes the WCAG contrast ratio
   against the effective background and, only when it is clearly unreadable
   (< 3:1), switches that element to near-black or near-white, whichever reads
   better. Theme changes clear all overrides and re-check.
   shortcut: background images are approximated by their first colour stop and
   the map canvas/SVG is skipped; fix the source rule when a case is found
   (tests/test_contrast_guard_contract.py keeps the guard wired in). */
(function () {
  "use strict";
  var MIN_RATIO = 3;
  var DARK = { r: 15, g: 23, b: 42 };
  var LIGHT = { r: 248, g: 250, b: 252 };
  var MARK = "data-nx-contrast";

  function parse(c) {
    var m = c && c.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    var v = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number);
    return { r: v[0], g: v[1], b: v[2], a: v.length > 3 ? v[3] : 1 };
  }
  function blend(f, bg) {
    return { r: f.r * f.a + bg.r * (1 - f.a), g: f.g * f.a + bg.g * (1 - f.a), b: f.b * f.a + bg.b * (1 - f.a), a: 1 };
  }
  function lum(c) {
    function f(x) { x /= 255; return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); }
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  }
  function ratio(a, b) { var l1 = lum(a), l2 = lum(b); return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05); }
  function background(el) {
    var stack = [], e = el, solid = false;
    while (e && e.nodeType === 1) {
      var cs = getComputedStyle(e);
      var c = parse(cs.backgroundColor);
      if (cs.backgroundImage && cs.backgroundImage !== "none" && (!c || c.a < 0.5)) {
        if (/url\(/.test(cs.backgroundImage)) return null; /* photo/texture: unknown */
        var g = cs.backgroundImage.match(/rgba?\([^)]+\)/);
        if (g) c = parse(g[0]);
      }
      if (c && c.a > 0) stack.push(c);
      if (c && c.a >= 0.95) { solid = true; break; }
      e = e.parentElement;
    }
    var base = parse(getComputedStyle(document.body).backgroundColor);
    if (!solid && (!base || base.a < 0.9)) base = { r: 255, g: 255, b: 255, a: 1 };
    if (solid) base = stack.pop();
    for (var i = stack.length - 1; i >= 0; i--) base = blend(stack[i], base);
    return base;
  }
  function skip(el) {
    return !!el.closest("svg,canvas,video,img,script,style,option,select,textarea,input,.ngi-map-frame,[data-nx-contrast-skip]");
  }

  function clear() {
    document.querySelectorAll("[" + MARK + "]").forEach(function (el) {
      el.style.removeProperty("color");
      el.removeAttribute(MARK);
    });
  }
  function check(root) {
    var seen = new Set();
    var walker = document.createTreeWalker(root || document.body, NodeFilter.SHOW_TEXT);
    var node, fixed = 0;
    while ((node = walker.nextNode())) {
      if (!node.nodeValue || !node.nodeValue.trim()) continue;
      var el = node.parentElement;
      if (!el || seen.has(el)) continue;
      seen.add(el);
      if (el.hasAttribute(MARK) || !el.offsetParent || skip(el)) continue;
      var cs = getComputedStyle(el);
      if (cs.visibility === "hidden") continue;
      var fg = parse(cs.color);
      if (!fg || fg.a < 0.35) continue;
      var bg = background(el);
      if (!bg) continue;
      var shown = blend(fg, bg);
      if (ratio(shown, bg) >= MIN_RATIO) continue;
      var pick = ratio(DARK, bg) >= ratio(LIGHT, bg) ? DARK : LIGHT;
      el.style.setProperty("color", "rgb(" + pick.r + "," + pick.g + "," + pick.b + ")", "important");
      el.setAttribute(MARK, "");
      fixed += 1;
    }
    return fixed;
  }

  var timer = 0;
  function schedule() {
    if (timer) return;
    timer = window.setTimeout(function () {
      timer = 0;
      /* clear + check in the same task: no repaint in between, so no flicker,
         and an element whose background changed is re-judged from scratch. */
      try { clear(); check(document.body); } catch (_) {}
    }, 250);
  }

  function boot() {
    var themeObserver = new MutationObserver(function () { schedule(); });
    themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ["data-nexus-theme", "data-layout", "class"] });
    var bodyObserver = new MutationObserver(function (records) {
      for (var i = 0; i < records.length; i++) {
        var r = records[i];
        if (r.type === "attributes" && r.attributeName === MARK) continue;
        if (r.type === "attributes" && r.attributeName === "style" && r.target.hasAttribute && r.target.hasAttribute(MARK)) continue;
        schedule();
        return;
      }
    });
    bodyObserver.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["class", "hidden", "open", "aria-selected"] });
    document.addEventListener("nexus:localechange", function () { schedule(); });
    schedule();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot); else boot();
  window.NexusContrastGuard = { check: check, clear: clear, ratio: ratio, schedule: schedule };
})();
