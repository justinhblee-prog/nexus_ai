/* NEXUS contrast guard v2 (2026-12-21)
   Four themes x four layouts x many legacy stylesheets left text that is the
   same colour as what is painted behind it. After each render this walks the
   visible text, works out the colour actually painted behind it and, when the
   WCAG ratio is below 4.5:1 (3:1 for large text), switches that element to the
   first readable colour of: theme --muted, theme --text, near-black, near-white.

   v1 judged gradients by their first colour stop and could not read
   color-mix()/color(srgb) values, so it painted white text on light chips.
   v2 normalises every colour through a 1x1 canvas, averages all stops of each
   gradient layer, composites every layer (element, ::before/::after overlays,
   ancestors) down to the first opaque one and applies the opacity chain.
   shortcut: photo backgrounds (url()) and the map canvas are skipped; a real
   pixel check runs in the review harness (audit.js) - fix the source rule there
   when it finds a case this cannot see. */
(function () {
  "use strict";
  var MARK = "data-nx-contrast";
  var DARK = { r: 15, g: 23, b: 42, a: 1 };
  var LIGHT = { r: 248, g: 250, b: 252, a: 1 };
  var COLOR_RE = /(rgba?\([^)]*\)|color\([^)]*\)|oklch\([^)]*\)|oklab\([^)]*\)|lab\([^)]*\)|lch\([^)]*\)|hsla?\([^)]*\)|#[0-9a-f]{3,8}\b|transparent)/gi;
  var cache = new Map();
  var ctx = null;

  function toRgba(value) {
    if (!value) return null;
    var key = String(value).trim();
    if (cache.has(key)) return cache.get(key);
    var out = null;
    var m = key.match(/^rgba?\(([^)]+)\)$/i);
    if (m) {
      var v = m[1].split(/[ ,\/]+/).filter(Boolean).map(function (x) { return x.indexOf("%") > -1 ? parseFloat(x) / 100 : Number(x); });
      out = { r: v[0], g: v[1], b: v[2], a: v.length > 3 ? v[3] : 1 };
    } else if (key.toLowerCase() === "transparent") {
      out = { r: 0, g: 0, b: 0, a: 0 };
    } else {
      try {
        if (!ctx) { var c = document.createElement("canvas"); c.width = c.height = 1; ctx = c.getContext("2d", { willReadFrequently: true }); }
        ctx.clearRect(0, 0, 1, 1);
        ctx.fillStyle = "rgba(0,0,0,0)";
        ctx.fillStyle = key;
        ctx.fillRect(0, 0, 1, 1);
        var d = ctx.getImageData(0, 0, 1, 1).data;
        out = d[3] ? { r: d[0] * 255 / d[3] > 255 ? d[0] : d[0], g: d[1], b: d[2], a: d[3] / 255 } : { r: 0, g: 0, b: 0, a: 0 };
        if (d[3]) { out.r = Math.min(255, d[0] / (d[3] / 255)); out.g = Math.min(255, d[1] / (d[3] / 255)); out.b = Math.min(255, d[2] / (d[3] / 255)); }
      } catch (_) { out = null; }
    }
    cache.set(key, out);
    return out;
  }
  function over(top, bottom) {
    var a = top.a + bottom.a * (1 - top.a);
    if (a <= 0) return { r: 0, g: 0, b: 0, a: 0 };
    return {
      r: (top.r * top.a + bottom.r * bottom.a * (1 - top.a)) / a,
      g: (top.g * top.a + bottom.g * bottom.a * (1 - top.a)) / a,
      b: (top.b * top.a + bottom.b * bottom.a * (1 - top.a)) / a,
      a: a
    };
  }
  function lum(c) {
    function f(x) { x /= 255; return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); }
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  }
  function ratio(a, b) { var l1 = lum(a), l2 = lum(b); return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05); }

  /* Background layers of one box, topmost first. A gradient layer counts as the
     average of its stops (transparent stops pull the alpha down). */
  function layersOf(cs) {
    var layers = [];
    var img = cs.backgroundImage;
    if (img && img !== "none") {
      if (/url\(/i.test(img)) return null;
      var parts = img.split(/,(?![^(]*\))(?=\s*(?:repeating-)?(?:linear|radial|conic)-gradient)/i);
      parts.forEach(function (part) {
        var stops = part.match(COLOR_RE) || [];
        var sum = { r: 0, g: 0, b: 0, a: 0 }, n = 0;
        stops.forEach(function (s) {
          var c = toRgba(s);
          if (!c) return;
          sum.r += c.r * c.a; sum.g += c.g * c.a; sum.b += c.b * c.a; sum.a += c.a; n += 1;
        });
        if (n && sum.a > 0) layers.push({ r: sum.r / sum.a, g: sum.g / sum.a, b: sum.b / sum.a, a: sum.a / n });
      });
    }
    var bg = toRgba(cs.backgroundColor);
    if (bg && bg.a > 0) layers.push(bg);
    return layers;
  }
  function overlayLayers(el) {
    var out = [];
    ["::before", "::after"].forEach(function (p) {
      var ps = getComputedStyle(el, p);
      if (!ps || ps.content === "none" || ps.content === "normal") return;
      if (ps.position !== "absolute" && ps.position !== "fixed") return;
      if (parseFloat(ps.opacity) === 0 || ps.display === "none") return;
      if (Number(ps.zIndex) > 0) return; /* sits above the text: decoration */
      var rect = el.getBoundingClientRect();
      if (parseFloat(ps.width) < rect.width * 0.8 || parseFloat(ps.height) < rect.height * 0.8) return;
      var l = layersOf(ps);
      if (!l) return;
      var op = parseFloat(ps.opacity);
      l.forEach(function (c) { out.push({ r: c.r, g: c.g, b: c.b, a: c.a * (isNaN(op) ? 1 : op) }); });
    });
    return out;
  }
  function background(el) {
    var stack = [];
    for (var e = el; e && e.nodeType === 1; e = e.parentElement) {
      var cs = getComputedStyle(e);
      var own = layersOf(cs);
      if (own === null) return null;
      var layers = overlayLayers(e).concat(own);
      var op = parseFloat(cs.opacity);
      for (var i = 0; i < layers.length; i++) {
        var c = layers[i];
        if (!isNaN(op) && op < 1) c = { r: c.r, g: c.g, b: c.b, a: c.a * op };
        stack.push(c);
        if (c.a >= 0.98) return flatten(stack);
      }
    }
    stack.push({ r: 255, g: 255, b: 255, a: 1 });
    return flatten(stack);
  }
  function flatten(stack) {
    var base = stack[stack.length - 1];
    for (var i = stack.length - 2; i >= 0; i--) base = over(stack[i], base);
    base.a = 1;
    return base;
  }
  function opacityChain(el) {
    var o = 1;
    for (var e = el; e && e.nodeType === 1; e = e.parentElement) {
      var v = parseFloat(getComputedStyle(e).opacity);
      if (!isNaN(v)) o *= v;
    }
    return o;
  }
  function skip(el) {
    return !!el.closest("svg,canvas,video,img,script,style,option,select,textarea,input,.ngi-map-frame,[data-nx-contrast-skip],button:disabled,[aria-disabled='true']");
  }
  function themeColor(name) {
    return toRgba(getComputedStyle(document.documentElement).getPropertyValue(name).trim());
  }

  function clear() {
    document.querySelectorAll("[" + MARK + "]").forEach(function (el) {
      el.style.removeProperty("color");
      el.style.removeProperty("-webkit-text-fill-color");
      el.removeAttribute(MARK);
    });
  }
  function check(root) {
    var seen = new Set();
    var walker = document.createTreeWalker(root || document.body, NodeFilter.SHOW_TEXT);
    var node, fixed = 0;
    var candidates = [themeColor("--muted"), themeColor("--text"), DARK, LIGHT].filter(function (c) { return c && c.a > 0.9; });
    while ((node = walker.nextNode())) {
      if (!node.nodeValue || !node.nodeValue.trim()) continue;
      var el = node.parentElement;
      if (!el || seen.has(el)) continue;
      seen.add(el);
      if (el.hasAttribute(MARK) || skip(el)) continue;
      var rect = el.getClientRects();
      if (!rect.length) continue;
      var cs = getComputedStyle(el);
      if (cs.visibility === "hidden" || cs.backgroundClip === "text" || cs.webkitBackgroundClip === "text") continue;
      var fg = toRgba(cs.webkitTextFillColor && cs.webkitTextFillColor !== cs.color && toRgba(cs.webkitTextFillColor) && toRgba(cs.webkitTextFillColor).a > 0 ? cs.webkitTextFillColor : cs.color);
      if (!fg) continue;
      var bg = background(el);
      if (!bg) continue;
      var op = opacityChain(el);
      var shown = over({ r: fg.r, g: fg.g, b: fg.b, a: fg.a * op }, bg);
      var size = parseFloat(cs.fontSize) || 12;
      var weight = parseInt(cs.fontWeight, 10) || 400;
      var need = size >= 18 || (size >= 14 && weight >= 700) ? 3 : 4.5;
      if (ratio(shown, bg) >= need) continue;
      var pick = null;
      for (var i = 0; i < candidates.length; i++) {
        var c = candidates[i];
        if (ratio(over({ r: c.r, g: c.g, b: c.b, a: op }, bg), bg) >= need) { pick = c; break; }
      }
      if (!pick) pick = ratio(DARK, bg) >= ratio(LIGHT, bg) ? DARK : LIGHT;
      var value = "rgb(" + Math.round(pick.r) + "," + Math.round(pick.g) + "," + Math.round(pick.b) + ")";
      el.style.setProperty("color", value, "important");
      el.style.setProperty("-webkit-text-fill-color", value, "important");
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
      try { clear(); check(document.body); } catch (_) {}
    }, 250);
  }

  function boot() {
    new MutationObserver(function () { schedule(); }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-nexus-theme", "data-layout", "data-sidebar", "class"] });
    new MutationObserver(function (records) {
      for (var i = 0; i < records.length; i++) {
        var r = records[i];
        if (r.type === "attributes" && (r.attributeName === MARK || r.attributeName === "style")) continue;
        schedule();
        return;
      }
    }).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["class", "hidden", "open", "aria-selected", "aria-expanded"] });
    document.addEventListener("nexus:localechange", schedule);
    schedule();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot); else boot();
  window.NexusContrastGuard = { check: check, clear: clear, ratio: ratio, schedule: schedule, background: background };
})();
