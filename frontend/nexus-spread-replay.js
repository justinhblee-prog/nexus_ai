/* "번지는 순서 재생": 같은 화제가 어느 나라에서 먼저 관측됐고 어디로 이어졌는지를
   관측 시각 순서대로 지도 위에서 재생한다.
   - 데이터: global-intelligence.js 가 보내는 nexus:topic-focus 이벤트(이미 수집된 관측값)만 사용.
   - 나라별 '최초 관측 시각'만 쓴다. 관측 시각이 없는 나라는 '시각 미상'(0이 아님)으로 따로 표시한다.
   - 화살/점의 이동은 관측 순서일 뿐 인과관계가 아니다. 화면에도 그렇게 적는다.
   - 나라 위치는 개략 배치(경도·위도 단순 투영)다. */
(function () {
  "use strict";
  var PANEL_ID = "nx-spread-replay";
  var LOOP_MS = 9000;
  var HOLD_MS = 2200;
  var state = { topics: [], sel: 0, p: 0, playing: true, hold: 0, selCode: "", lookups: {}, msgs: {}, busy: false };
  var timer = null;
  var reduce = false;
  try { reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) { reduce = false; }
  if (reduce) { state.playing = false; state.p = 1; }

  var NAMES = null;
  function nameOf(code) {
    try {
      if (!NAMES) NAMES = new Intl.DisplayNames(["ko"], { type: "region" });
      return NAMES.of(code) || code;
    } catch (e) { return code; }
  }

  function css() {
    if (document.getElementById("nx-spread-css")) return;
    var s = document.createElement("style");
    s.id = "nx-spread-css";
    s.textContent =
      "#nx-spread-replay{margin:10px 0 14px;padding:12px 14px;border:1px solid #d8d9e6;border-radius:14px;background:#14122e;color:#f1efff}" +
      "#nx-spread-replay h4{margin:0 0 2px;font-size:15px}" +
      "#nx-spread-replay .nxs-note{margin:0 0 8px;font-size:12px;color:#b4afd9}" +
      "#nx-spread-replay .nxs-tabs{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px}" +
      "#nx-spread-replay .nxs-tab{padding:5px 11px;border-radius:999px;border:1px solid #4a45a0;background:#221e4d;color:#f1efff;font-size:12.5px;cursor:pointer}" +
      "#nx-spread-replay .nxs-tab.is-on{background:#ffd23f;border-color:#ffd23f;color:#2a1f6b;font-weight:800}" +
      "#nx-spread-replay .nxs-map{position:relative;width:100%;aspect-ratio:2/1;border-radius:12px;overflow:hidden;background-color:#120f2c;background-image:radial-gradient(#2f2b63 1.2px,transparent 1.2px);background-size:22px 22px}" +
      "#nx-spread-replay .nxs-dot{position:absolute;border-radius:50%;pointer-events:none}" +
      "#nx-spread-replay .nxs-node{position:absolute;transform:translate(-50%,-50%);border:0;padding:0;background:transparent;min-width:28px;min-height:28px;display:flex;align-items:center;justify-content:center;cursor:pointer}" +
      "#nx-spread-replay .nxs-node i{display:block;border-radius:50%}" +
      "#nx-spread-replay .nxs-tag{position:absolute;transform:translate(-50%,0);font-size:11.5px;line-height:1.25;text-align:center;white-space:nowrap;pointer-events:none}" +
      "#nx-spread-replay .nxs-bar{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-top:8px}" +
      "#nx-spread-replay .nxs-btn{padding:6px 12px;border-radius:10px;border:1px solid #4a45a0;background:#2a2660;color:#f1efff;font-size:12.5px;cursor:pointer}" +
      "#nx-spread-replay .nxs-btn.is-main{background:#ffd23f;border-color:#ffd23f;color:#2a1f6b;font-weight:800}" +
      "#nx-spread-replay .nxs-btn[disabled]{opacity:.5;cursor:default}" +
      "#nx-spread-replay .nxs-lookup{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:6px 0}" +
      "#nx-spread-replay .nxs-lmsg{font-size:12.5px;color:#cfcaf5;line-height:1.5}" +
      "#nx-spread-replay .nxs-track{flex:1 1 160px;height:8px;border-radius:999px;background:#2a2660;overflow:hidden}" +
      "#nx-spread-replay .nxs-track b{display:block;height:100%;background:#8f7dff}" +
      "#nx-spread-replay .nxs-time{font-size:12.5px;font-weight:700;color:#ffd23f}" +
      "#nx-spread-replay .nxs-list{margin:8px 0 0;padding:0;list-style:none;display:flex;flex-direction:column;gap:3px;font-size:12.5px}" +
      "#nx-spread-replay .nxs-list li{display:flex;justify-content:space-between;gap:8px;padding:3px 8px;border-radius:8px;background:#221e4d}" +
      "#nx-spread-replay .nxs-list li.is-off{opacity:.45}" +
      "#nx-spread-replay .nxs-list li.is-sel{outline:1px solid #fff}";
    document.head.appendChild(s);
  }

  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function clamp(x, a, b) { return Math.max(a, Math.min(b, x)); }

  function build(topic) {
    var known = topic.markets.filter(function (m) { return Number.isFinite(m.at) && m.xy; });
    var unknown = topic.markets.filter(function (m) { return !Number.isFinite(m.at); });
    known.sort(function (a, b) { return a.at - b.at; });
    var t0 = known.length ? known[0].at : 0;
    var span = known.length ? known[known.length - 1].at - t0 : 0;
    return { known: known, unknown: unknown, t0: t0, span: span };
  }

  function hoursLabel(ms) {
    var h = ms / 3600000;
    if (h < 1) return Math.max(0, Math.round(h * 60)) + "분";
    if (h < 48) return (Math.round(h * 10) / 10) + "시간";
    return (Math.round(h / 2.4) / 10) + "일";
  }

  function pos(xy) {
    return { x: clamp((xy[0] + 180) / 360 * 100, 3, 97), y: clamp((90 - xy[1]) / 160 * 100 - 4, 4, 94) };
  }

  function tkey(t) { return String(t || "").trim().toLowerCase(); }
  function lookupMsg(topic) {
    return state.msgs[tkey(topic.title)] || "버튼을 누르면 이 화제가 잡힌 나라별 가장 이른 업로드 시각을 지금 조회합니다. (비용 때문에 같은 화제는 6시간에 1번)";
  }
  function applyLookup(topic) {
    var known = state.lookups[tkey(topic.title)];
    if (!known) return;
    /* 조회 값만 쓴다. 조회에서 못 찾은 나라는 수집 시각(기준이 다름)을 섞지 않고 '시각 미상'으로 둔다. */
    topic.markets.forEach(function (m) { m.at = Number.isFinite(known[m.code]) ? known[m.code] : null; });
  }
  function mergeResult(title, res) {
    var map = {}, n = 0;
    (res && res.markets || []).forEach(function (r) {
      var ms = Date.parse(r && r.first_seen_at || "");
      if (r && r.code && Number.isFinite(ms)) { map[r.code] = ms; n++; }
    });
    if (n) state.lookups[tkey(title)] = map;
    return n;
  }
  function clockOf(iso) {
    var d = new Date(iso || ""); if (isNaN(d.getTime())) return "방금";
    return ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2);
  }
  function agoOf(iso) {
    var ms = Date.now() - Date.parse(iso || ""); if (!Number.isFinite(ms) || ms < 0) return "조금 전에";
    var m = Math.round(ms / 60000);
    return m < 60 ? Math.max(1, m) + "분 전에" : (Math.round(m / 6) / 10) + "시간 전에";
  }
  function waitOf(mins) { return mins < 60 ? mins + "분" : (Math.round(mins / 6) / 10) + "시간"; }

  function html() {
    var topic = state.topics[state.sel];
    if (!topic) return "";
    var b = build(topic);
    var tabs = state.topics.map(function (t, i) {
      return '<button type="button" class="nxs-tab' + (i === state.sel ? " is-on" : "") + '" data-nxs-topic="' + i + '">' + esc(t.title) + "</button>";
    }).join("");
    var rows = b.known.map(function (m) {
      return '<li data-nxs-row="' + esc(m.code) + '"><span>' + esc(nameOf(m.code)) + "</span><b></b></li>";
    }).join("") + b.unknown.map(function (m) {
      return '<li class="is-off"><span>' + esc(nameOf(m.code)) + "</span><b>시간 미상</b></li>";
    }).join("");
    return "<h4>번지는 순서 재생</h4>" +
      '<p class="nxs-note">나라별 최초 관측 시각 순서입니다. 이동 표시는 관측 순서이며 인과가 아닙니다. 나라 위치는 개략 배치입니다.</p>' +
      '<div class="nxs-tabs">' + tabs + "</div>" +
      '<div class="nxs-lookup"><button type="button" class="nxs-btn" data-nxs-lookup' + (state.busy ? " disabled" : "") + '>확산 조회</button>' +
      '<span class="nxs-lmsg" data-nxs-lmsg>' + esc(lookupMsg(topic)) + "</span></div>" +
      '<div class="nxs-map" data-nxs-map></div>' +
      '<div class="nxs-bar"><button type="button" class="nxs-btn is-main" data-nxs-play></button>' +
      '<button type="button" class="nxs-btn" data-nxs-restart>처음부터</button>' +
      '<div class="nxs-track"><b data-nxs-bar></b></div><span class="nxs-time" data-nxs-time></span></div>' +
      '<ul class="nxs-list">' + rows + "</ul>";
  }

  function paint() {
    var el = document.getElementById(PANEL_ID);
    var topic = state.topics[state.sel];
    if (!el || !topic) return;
    var b = build(topic);
    var map = el.querySelector("[data-nxs-map]");
    var tNow = b.t0 + state.p * b.span;
    var out = [];
    var origin = b.known[0];
    var o = origin ? pos(origin.xy) : null;
    b.known.forEach(function (m, i) {
      var p = pos(m.xy);
      var shown = m.at <= tNow + 1;
      var since = clamp(b.span ? (tNow - m.at) / (b.span * 0.12) : 1, 0, 1);
      var size = shown ? 10 + 8 * since : 8;
      var color = shown ? (i === 0 ? "#ffd23f" : "#8f7dff") : "#3a3675";
      if (shown && i > 0 && o && b.span) {
        var prog = clamp((tNow - b.known[0].at) / Math.max(1, m.at - b.known[0].at), 0, 1);
        for (var k = 0; k < 10; k++) {
          var u = ((k / 10 + state.hold * 0.0006) % 1) * prog;
          var mx = (o.x + p.x) / 2, my = (o.y + p.y) / 2 - Math.hypot(p.x - o.x, p.y - o.y) * 0.25;
          var x = (1 - u) * (1 - u) * o.x + 2 * (1 - u) * u * mx + u * u * p.x;
          var y = (1 - u) * (1 - u) * o.y + 2 * (1 - u) * u * my + u * u * p.y;
          var s = 3 + 3 * u;
          out.push('<div class="nxs-dot" style="left:calc(' + x.toFixed(2) + "% - " + s / 2 + "px);top:calc(" + y.toFixed(2) + "% - " + s / 2 + "px);width:" + s + "px;height:" + s + "px;background:#8f7dff;opacity:" + (0.25 + 0.75 * u).toFixed(2) + '"></div>');
        }
      }
      out.push('<button type="button" class="nxs-node" data-nxs-code="' + esc(m.code) + '" aria-label="' + esc(nameOf(m.code)) + '" style="left:' + p.x.toFixed(2) + "%;top:" + p.y.toFixed(2) + '%"><i style="width:' + size.toFixed(1) + "px;height:" + size.toFixed(1) + "px;background:" + color + ";box-shadow:" + (shown ? "0 0 14px " + color : "none") + ";border:2px solid " + (state.selCode === m.code ? "#fff" : "transparent") + '"></i></button>');
      out.push('<div class="nxs-tag" style="left:' + p.x.toFixed(2) + "%;top:calc(" + p.y.toFixed(2) + "% + " + (size / 2 + 6).toFixed(0) + 'px);color:' + (shown ? "#f1efff" : "#7f79b5") + '"><b>' + esc(nameOf(m.code)) + "</b>" + (shown ? '<br><span style="color:#b4afd9">' + (i === 0 ? "최초 관측" : "+" + hoursLabel(m.at - b.t0)) + "</span>" : "") + "</div>");
    });
    b.unknown.forEach(function (m) {
      if (!m.xy) return;
      var p = pos(m.xy);
      out.push('<div class="nxs-dot" style="left:calc(' + p.x.toFixed(2) + '% - 8px);top:calc(' + p.y.toFixed(2) + '% - 8px);width:16px;height:16px;background:#5a54a8;border:2px dashed #b4afd9"></div>');
      out.push('<div class="nxs-tag" style="left:' + p.x.toFixed(2) + '%;top:calc(' + p.y.toFixed(2) + '% + 12px);color:#b4afd9"><b>' + esc(nameOf(m.code)) + '</b><br><span>관측됨 · 시각 미상</span></div>');
    });
    map.innerHTML = out.join("");
    el.querySelector("[data-nxs-bar]").style.width = Math.round(state.p * 100) + "%";
    el.querySelector("[data-nxs-time]").textContent = !b.known.length ? "관측 시각이 없어 순서는 표시하지 않습니다" : b.span ? (state.p >= 1 ? "전체 " + hoursLabel(b.span) + " 동안" : "최초 관측 후 +" + hoursLabel(tNow - b.t0)) : "관측 시각이 같거나 하나뿐입니다";
    el.querySelector("[data-nxs-play]").textContent = state.playing ? "일시정지" : (state.p >= 1 ? "다시 재생" : "재생");
    el.querySelectorAll("[data-nxs-row]").forEach(function (li) {
      var m = b.known.filter(function (x) { return x.code === li.getAttribute("data-nxs-row"); })[0];
      var shown = m && m.at <= tNow + 1;
      li.classList.toggle("is-off", !shown);
      li.classList.toggle("is-sel", state.selCode === li.getAttribute("data-nxs-row"));
      li.querySelector("b").textContent = shown ? (m === b.known[0] ? "최초 관측" : "+" + hoursLabel(m.at - b.t0)) : "아직";
    });
  }

  function tick() {
    var el = document.getElementById(PANEL_ID);
    if (!el || document.hidden) return;
    state.hold += 1;
    if (state.playing) {
      if (state.p < 1) state.p = Math.min(1, state.p + 90 / LOOP_MS);
      else {
        state.holdMs = (state.holdMs || 0) + 90;
        if (state.holdMs > HOLD_MS) { state.p = 0; state.holdMs = 0; }
      }
    }
    paint();
  }

  function mount() {
    if (!state.topics.length && !state.empty) return;
    var hot = document.querySelector("section.ngi-hot");
    if (!hot) return;
    var existing = document.getElementById(PANEL_ID);
    if (existing && hot.contains(existing)) return;
    if (existing) existing.remove();
    css();
    var panel = document.createElement("div");
    panel.id = PANEL_ID;
    panel.innerHTML = state.topics.length ? html() : '<h4>번지는 순서 재생</h4><p class="nxs-note">지금은 2개 나라 이상에서 같은 제목으로 관측된 화제가 없어 재생할 항목이 없습니다. 새로 수집되면 여기에 나타납니다.</p>';
    var anchor = hot.querySelector("[data-hot-hero]");
    if (anchor && anchor.parentNode) anchor.parentNode.insertBefore(panel, anchor);
    else hot.appendChild(panel);
    if (state.topics.length) { paint(); if (!timer) timer = setInterval(tick, 90); }
  }

  function rebuild() {
    var el = document.getElementById(PANEL_ID);
    if (el) { el.innerHTML = html(); paint(); }
  }

  document.addEventListener("click", function (e) {
    var t = e.target instanceof Element ? e.target : null;
    if (!t) return;
    var el = document.getElementById(PANEL_ID);
    if (!el || !el.contains(t)) return;
    var lk = t.closest("[data-nxs-lookup]");
    if (lk) {
      var cur = state.topics[state.sel];
      if (!cur || state.busy) return;
      state.busy = true;
      state.msgs[tkey(cur.title)] = "조회 중입니다… 나라별로 몇 초 걸립니다.";
      rebuild();
      var codes = cur.markets.map(function (m) { return m.code; }).slice(0, 6);
      document.dispatchEvent(new CustomEvent("nexus:spread-lookup", { detail: { topic: cur.title, markets: codes } }));
      return;
    }
    var tab = t.closest("[data-nxs-topic]");
    if (tab) { state.sel = Number(tab.getAttribute("data-nxs-topic")) || 0; state.p = 0; state.holdMs = 0; state.selCode = ""; state.playing = !reduce; rebuild(); return; }
    var play = t.closest("[data-nxs-play]");
    if (play) { if (!state.playing && state.p >= 1) state.p = 0; state.playing = !state.playing; paint(); return; }
    if (t.closest("[data-nxs-restart]")) { state.p = 0; state.holdMs = 0; state.playing = true; paint(); return; }
    var node = t.closest("[data-nxs-code]");
    if (node) { state.selCode = node.getAttribute("data-nxs-code"); state.playing = false; paint(); }
  });

  document.addEventListener("nexus:topic-focus", function (ev) {
    var d = ev && ev.detail;
    var list = d && Array.isArray(d.topics) ? d.topics : [];
    var prevTitle = state.topics[state.sel] && state.topics[state.sel].title;
    state.topics = list.filter(function (t) { return t && t.title && Array.isArray(t.markets) && t.markets.length >= 2; });
    state.topics.forEach(applyLookup);
    var keep = state.topics.findIndex(function (t) { return t.title === prevTitle; });
    state.sel = keep >= 0 ? keep : 0;
    state.empty = !state.topics.length;
    var old = document.getElementById(PANEL_ID);
    if (old) old.remove();
    setTimeout(mount, 0);
  });

  document.addEventListener("nexus:spread-lookup-result", function (ev) {
    var d = (ev && ev.detail) || {};
    var data = d.ok ? d.data : null, key = tkey(d.topic), msg, applied = 0;
    state.busy = false;
    if (!data) msg = "조회에 실패했습니다. 잠시 뒤 다시 시도해 주세요.";
    else if (data.status === "ok") {
      applied = mergeResult(d.topic, data);
      msg = applied
        ? "조회 완료 · " + clockOf(data.looked_up_at) + " 기준. 나라별 최근 업로드 중 가장 이른 시각이며, 관측 순서일 뿐 인과가 아닙니다."
        : "조회했지만 이 화제의 최근 72시간 업로드를 찾지 못했습니다. 시각은 계속 미상입니다.";
    } else if (data.status === "cooldown") {
      applied = data.result ? mergeResult(d.topic, data.result) : 0;
      var mins = Math.max(1, Math.ceil((Number(data.retry_after_seconds) || 0) / 60));
      msg = "이미 " + agoOf(data.looked_up_at) + " 조회했습니다. " + waitOf(mins) + " 뒤에 다시 조회할 수 있어요. 지난 결과를 보여 드립니다.";
    } else if (data.status === "daily_limit") msg = "오늘 조회 한도에 도달했습니다. 내일 다시 조회해 주세요.";
    else if (data.status === "unavailable") msg = "조회 기능이 꺼져 있습니다. 서버에 유튜브 키가 설정되어 있지 않습니다.";
    else msg = "조회에 실패했습니다. 잠시 뒤 다시 시도해 주세요.";
    state.msgs[key] = msg;
    state.topics.forEach(function (t) { if (tkey(t.title) === key) applyLookup(t); });
    if (applied) { state.p = 0; state.holdMs = 0; state.selCode = ""; state.playing = !reduce; }
    rebuild();
  });

  var debounce = null;
  new MutationObserver(function () {
    clearTimeout(debounce);
    debounce = setTimeout(mount, 200);
  }).observe(document.documentElement, { childList: true, subtree: true });
})();
