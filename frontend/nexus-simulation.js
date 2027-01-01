/* 시뮬레이션: try a picking rule on stored history, narrow it step by step, then use it on today's videos.
   - A point is one video at the moment it was first found; its result is the measurement about a day later.
   - The later third of the measured history is held back. Rules are suggested from the earlier part only,
     so a rule that merely fits the past shows up as "does not hold in the check period".
   - A video that was not measured again is "unknown", never a failure or a success.
   - This file never calls the network: the page's own api() answers nexus:simulation-request.
   - A request goes through the existing nexus:studio-queue event; nothing is approved or published here. */
(function () {
  "use strict";
  var MIN = 30, KEY = "nexus-simulation-v1";
  var AGE = [[0, "제한 없음"], [6, "6시간 이내"], [12, "12시간 이내"], [24, "24시간 이내"], [48, "48시간 이내"]];
  var SPEED = [[0, "제한 없음"], [1000, "1천 이상"], [5000, "5천 이상"], [20000, "2만 이상"], [50000, "5만 이상"]];
  var SPREAD = [[0, "제한 없음"], [2, "2개국 이상"], [3, "3개국 이상"], [5, "5개국 이상"]];
  var VIEWS = [[0, "제한 없음"], [10000, "1만 이상"], [50000, "5만 이상"], [200000, "20만 이상"]];
  var GOAL = [["x2", "하루 뒤 2배 이상"], ["100000", "하루 새 10만 회 이상 증가"], ["500000", "하루 새 50만 회 이상 증가"]];
  var EMPTY = { cat: "", country: "", age: 0, speed: 0, spread: 0, views: 0 };
  /* an opinion filter for today's list only: past points were first sightings, the experts judge at the second */
  var PANEL = [["", "모두"], ["near", "반대 없음"], ["pick", "확산·채널 모두 찬성"]];
  function X() { return window.NexusExperts || { load: function () {}, badges: function () { return ""; }, details: function () { return ""; }, board: function () { return ""; }, result: function () { return ""; } }; }
  var S = { src: "wide", rule: Object.assign({}, EMPTY), goal: "x2", data: {}, busy: {}, error: {}, trail: [], sel: {}, auto: true, panel: "", open: "" };
  try { var saved = JSON.parse(window.localStorage.getItem(KEY) || "null"); if (saved && saved.rule) { S.rule = Object.assign({}, EMPTY, saved.rule); S.goal = saved.goal || "x2"; } } catch (e) { /* start empty */ }

  function esc(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function num(v) { return v >= 1e8 ? (v / 1e8).toFixed(1) + "억" : v >= 1e4 ? (v / 1e4).toFixed(v >= 1e5 ? 0 : 1) + "만" : Math.round(v).toLocaleString("ko-KR"); }
  function hours(h) { return h < 1 ? "1시간 이내" : h >= 48 ? Math.round(h / 24) + "일" : Math.round(h) + "시간"; }
  function names() { return (window.NexusFlowMap && window.NexusFlowMap.names) || {}; }
  function nm(c) { return names()[c] || c; }
  function clock(ms) { var d = new Date(ms); return (d.getMonth() + 1) + "/" + d.getDate() + " " + String(d.getHours()).padStart(2, "0") + "시"; }

  /* ---------- history ---------- */
  function read(raw) {
    /* videos of the very first run were on the charts already: when they appeared is unknown, so they are not "found" */
    var start = Date.parse(raw.first_run), cats = raw.categories || {}, pts = (raw.points || []).map(function (p) {
      var at = Date.parse(p[5]), age = Math.max(0, (at - Date.parse(p[4])) / 3600000);
      return { id: p[0], title: p[1], cat: cats[p[2]] || "", music: !!p[3] || p[2] === "10", at: at, views: p[6], codes: p[7] || [], later: p[8], hours: p[9], age: age, speed: p[6] / Math.max(1, age) };
    }).filter(function (p) { return !p.music && p.at > start; }).sort(function (a, b) { return a.at - b.at; });
    /* the line between "choose the rule" and "check the rule": two thirds of the measured videos, cut between runs */
    var known = pts.filter(function (p) { return p.later != null; }), cut = known.length ? known[Math.floor(known.length * 2 / 3)].at : 0;
    pts.forEach(function (p) { p.check = p.at >= cut; });
    return { points: pts, known: known.length, cut: cut, first: Date.parse(raw.first_run), last: Date.parse(raw.last_run), cats: Object.keys(pts.reduce(function (o, p) { if (p.cat) o[p.cat] = 1; return o; }, {})).sort(), codes: Object.keys(pts.reduce(function (o, p) { p.codes.forEach(function (c) { o[c] = 1; }); return o; }, {})).sort(function (a, b) { return nm(a).localeCompare(nm(b), "ko"); }) };
  }
  function fits(r, x) {
    return (!r.cat || x.cat === r.cat) && (!r.country || x.codes.indexOf(r.country) >= 0) && (!r.age || x.age <= r.age) && x.speed >= r.speed && x.codes.length >= r.spread && x.views >= r.views;
  }
  function hit(p) { return S.goal === "x2" ? p.later >= 2 * p.views : p.later - p.views >= Number(S.goal); }
  function tally(list) { var o = { all: list.length, known: 0, hit: 0 }; list.forEach(function (p) { if (p.later != null) { o.known += 1; if (hit(p)) o.hit += 1; } }); o.rate = o.known ? o.hit / o.known : null; return o; }
  function score(rule) {
    var pts = S.data[S.src].points, mine = pts.filter(function (p) { return fits(rule, p); }), half = function (l, c) { return tally(l.filter(function (p) { return p.check === c; })); };
    return { mine: tally(mine), tune: half(mine, false), check: half(mine, true), all: tally(pts), allCheck: half(pts, true), list: mine };
  }
  function pct(r) { return r == null ? "—" : Math.round(r * 100) + "%"; }

  /* ---------- words ---------- */
  function label(list, v) { for (var i = 0; i < list.length; i += 1) if (String(list[i][0]) === String(v)) return list[i][1]; return String(v); }
  function describe(r) {
    return [r.cat, r.country && nm(r.country), r.age && "올린 지 " + label(AGE, r.age), r.speed && "시간당 " + label(SPEED, r.speed), r.spread && label(SPREAD, r.spread), r.views && "조회수 " + label(VIEWS, r.views)].filter(Boolean).join(" · ") || "조건 없음";
  }
  function verdict(s, none) {
    if (none) return ["wait", "아직 조건이 없습니다. 아래 제안을 누르거나 위에서 조건을 골라 보세요."];
    if (s.mine.known < MIN) return ["wait", "결과를 아는 영상이 " + s.mine.known + "개뿐이라 아직 믿을 수 없습니다. " + MIN + "개는 있어야 합니다."];
    if (s.check.known < 10) return ["wait", "확인 기간에 결과를 아는 영상이 " + s.check.known + "개뿐입니다. 기록이 더 쌓여야 합니다."];
    /* how far the rate can move by luck alone with this many videos (one-sided 95%) */
    var luck = 1.64 * Math.sqrt(s.allCheck.rate * (1 - s.allCheck.rate) / s.check.known), gain = s.check.rate - s.allCheck.rate;
    if (gain <= 0) return ["bad", "확인 기간에는 아무거나 고른 것(" + pct(s.allCheck.rate) + ")보다 낫지 않습니다. 과거에만 맞은 조건일 수 있습니다."];
    if (gain <= luck) return ["wait", "확인 기간에 " + pct(s.check.rate) + "로 아무거나 고른 것(" + pct(s.allCheck.rate) + ")보다 높지만, 이 정도 차이는 우연일 수 있습니다."];
    return ["good", "확인 기간에도 아무거나 고른 것(" + pct(s.allCheck.rate) + ")보다 잘 맞았습니다(" + pct(s.check.rate) + ")."];
  }
  function suggestions(now) {
    var d = S.data[S.src], out = [], add = function (key, value, text) {
      if (String(S.rule[key]) === String(value) || !value) return;
      var r = Object.assign({}, S.rule); r[key] = value;
      var t = tally(d.points.filter(function (p) { return !p.check && fits(r, p); }));
      if (t.known >= MIN && t.known < now.tune.known && t.rate > (now.tune.rate || 0) + 0.02) out.push({ key: key, value: value, text: text, t: t });
    };
    AGE.forEach(function (o) { if (!S.rule.age || o[0] < S.rule.age) add("age", o[0], "올린 지 " + o[1]); });
    SPEED.forEach(function (o) { if (o[0] > S.rule.speed) add("speed", o[0], "시간당 " + o[1]); });
    SPREAD.forEach(function (o) { if (o[0] > S.rule.spread) add("spread", o[0], o[1]); });
    VIEWS.forEach(function (o) { if (o[0] > S.rule.views) add("views", o[0], "조회수 " + o[1]); });
    if (!S.rule.cat) d.cats.forEach(function (c) { add("cat", c, c); });
    if (!S.rule.country) d.codes.forEach(function (c) { add("country", c, nm(c)); });
    var used = {}; return out.sort(function (a, b) { return b.t.rate - a.t.rate || b.t.known - a.t.known; }).filter(function (x) { used[x.key] = (used[x.key] || 0) + 1; return used[x.key] <= 2; }).slice(0, 5);
  }

  /* ---------- today's videos, from the same data as the map ---------- */
  function today() {
    var f = window.NexusFlowMap, d = f && f._state && f._state.data && f._state.data.video;
    if (!d) return null;
    return d.items.filter(function (i) { return !{ music: 1, trailer: 1, sports: 1 }[i.kind]; }).map(function (i) {
      return { id: i.id, title: i.title, url: i.url, cat: i.category, codes: i.markets.map(function (m) { return m.code; }).concat(i.markets.length ? [] : i.charts || []), age: i.age_hours, views: i.views, speed: i.views / Math.max(1, i.age_hours) };
    }).filter(function (x) { var r = X().result(x.id); return fits(S.rule, x) && (!S.panel || r === "pick" || (S.panel === "near" && r === "near")); }).sort(function (a, b) { return b.speed - a.speed; });
  }

  /* ---------- screen ---------- */
  function select(key, title, list) {
    return "<label>" + title + '<select data-nsim-rule="' + key + '">' + list.map(function (o) { return '<option value="' + esc(o[0]) + '"' + (String(S.rule[key]) === String(o[0]) ? " selected" : "") + ">" + esc(o[1]) + "</option>"; }).join("") + "</select></label>";
  }
  function tile(title, value, note) { return "<div><dt>" + title + "</dt><dd>" + value + "</dd><small>" + note + "</small></div>"; }
  function view() {
    var d = S.data[S.src];
    var head = '<div class="nsim-head"><h2>시뮬레이션</h2><p>과거에 이 조건으로 골랐다면 하루 뒤 얼마나 컸는지 확인하고, 잘 맞는 조건으로 좁힌 뒤 오늘 영상에 적용합니다.</p></div><div class="nsim-seg" role="group" aria-label="기록">' + [["wide", "46개국 분야 차트"], ["chart", "14개국 인기 차트"]].map(function (o) { return '<button type="button" data-nsim-src="' + o[0] + '" aria-pressed="' + (S.src === o[0]) + '">' + o[1] + "</button>"; }).join("") + "</div>";
    if (S.error[S.src]) return head + '<p class="nsim-empty" role="alert">기록을 불러오지 못했습니다. <button type="button" class="nsim-btn" data-nsim-reload>다시 불러오기</button></p>';
    if (!d) return head + '<p class="nsim-empty" role="status">과거 기록을 불러오는 중입니다.</p>';
    var range = !d.points.length ? '<p class="nsim-note">과거 기록이 아직 없습니다. 두 번째 수집부터 쌓입니다. 지금 영상과 전문가 의견은 볼 수 있습니다.</p>' : '<p class="nsim-note">기록 ' + clock(d.first) + " ~ " + clock(d.last) + " · 영상 " + d.points.length.toLocaleString("ko-KR") + "개(음악·예고편·경기와 첫 수집분 제외) · 하루 뒤 결과를 아는 영상 " + d.known + "개</p>";
    var s = score(S.rule), base = !Object.keys(EMPTY).some(function (k) { return S.rule[k]; }), v = verdict(s, base), tips = suggestions(s);
    var form = '<div class="nsim-form">' + select("cat", "분야", [["", "전체"]].concat(d.cats.map(function (c) { return [c, c]; }))) + select("country", "처음 뜬 나라", [["", "전체"]].concat(d.codes.map(function (c) { return [c, nm(c)]; }))) + select("age", "올린 지", AGE) + select("speed", "시간당 조회수", SPEED) + select("spread", "뜬 나라 수", SPREAD) + select("views", "조회수", VIEWS) +
      '<label>적중 기준<select data-nsim-goal>' + GOAL.map(function (o) { return '<option value="' + o[0] + '"' + (S.goal === o[0] ? " selected" : "") + ">" + o[1] + "</option>"; }).join("") + "</select></label></div>" +
      (S.goal === "x2" ? '<p class="nsim-note">갓 올라온 영상은 원래 2배가 되기 쉽습니다. 실제로 크게 터진 것을 보려면 늘어난 조회수 기준으로 바꿔 비교하세요.</p>' : "");
    var result = d.known ? '<dl class="nsim-kpi">' + tile("고른 영상", s.mine.all.toLocaleString("ko-KR") + "개", "결과를 아는 것 " + s.mine.known + "개") + tile("적중", pct(s.mine.rate), s.mine.known + "개 중 " + s.mine.hit + "개") + tile("아무거나 골랐다면", pct(s.all.rate), s.all.known + "개 중 " + s.all.hit + "개") + tile("확인 기간 적중", pct(s.check.rate), clock(d.cut) + " 이후 " + s.check.known + "개 · 같은 기간 전체는 " + pct(s.allCheck.rate)) + "</dl>" +
      '<p class="nsim-verdict is-' + v[0] + '">' + esc(v[1]) + "</p>" + (s.mine.all > s.mine.known ? '<p class="nsim-note">결과를 모르는 ' + (s.mine.all - s.mine.known) + "개는 하루 뒤 측정값이 없는 영상입니다. 모두 실패로 보면 적중은 " + pct(s.mine.all ? s.mine.hit / s.mine.all : null) + "입니다.</p>" : "")
      : '<p class="nsim-verdict is-wait">하루 뒤 결과를 아는 영상이 아직 없습니다. 첫 수집 뒤 18시간이 지나야 나옵니다. 그동안 14개국 기록으로 시험해 보세요.</p>';
    var narrow = d.known ? '<section><h3>더 좁히면</h3>' + (tips.length ? '<div class="nsim-tips">' + tips.map(function (x) { return '<button type="button" data-nsim-tip="' + esc(x.key) + '" data-nsim-value="' + esc(x.value) + '"><b>' + esc(x.text) + "</b><small>적중 " + pct(x.t.rate) + " · " + x.t.known + "개</small></button>"; }).join("") + '</div><p class="nsim-note">조건을 정하는 기간(' + clock(d.cut) + ' 이전)만으로 계산한 제안입니다. 누른 뒤 "확인 기간 적중"을 보세요.</p>' : '<p class="nsim-note">' + (s.tune.known < MIN * 1.5 ? "결과를 아는 영상이 " + s.tune.known + "개뿐이라 아직 제안할 수 없습니다. 수집이 쌓이면 나옵니다." : "결과를 아는 영상이 " + MIN + "개 이상 남으면서 적중률이 더 오르는 조건이 없습니다.") + "</p>") + "</section>" : "";
    var trail = S.trail.length ? '<section><h3>좁혀 온 과정</h3><ol class="nsim-trail">' + S.trail.map(function (t, k) { return '<li><button type="button" data-nsim-back="' + k + '"><span>' + esc(describe(t.rule)) + "</span><small>" + esc(label(GOAL, t.goal)) + " · " + t.known + "개 중 적중 " + pct(t.rate) + " · 확인 기간 " + pct(t.check) + "</small></button></li>"; }).join("") + "</ol></section>" : "";
    var past = s.list.filter(function (p) { return p.later != null; }).sort(function (a, b) { return b.later - b.views - (a.later - a.views); }).slice(0, 8);
    var pastHtml = past.length ? '<section><h3>이 조건으로 골랐을 영상</h3><ol class="nsim-list">' + past.map(function (p) { return '<li><a href="https://www.youtube.com/watch?v=' + esc(p.id) + '" target="_blank" rel="noopener noreferrer">' + esc(p.title) + "</a><small>" + esc(p.cat || "분야 미확인") + " · " + clock(p.at) + " 발견 · " + num(p.views) + " → " + num(p.later) + "</small><b class=\"" + (hit(p) ? "is-hit" : "") + '">' + (hit(p) ? "적중" : "아님") + "</b></li>"; }).join("") + '</ol><p class="nsim-note">조회수가 많이 는 순서로 ' + past.length + "개입니다.</p></section>" : "";
    var t = today(), n = Object.keys(S.sel).length;
    var nowHtml = '<section class="nsim-now"><h3>지금 이 조건에 맞는 영상' + (t ? " " + t.length + "개" : "") + "</h3>" + '<div class="nsim-panel"><span>전문가 의견</span><div class="nsim-seg" role="group" aria-label="전문가 의견">' + PANEL.map(function (o) { return '<button type="button" data-nsim-panel="' + o[0] + '" aria-pressed="' + (S.panel === o[0]) + '">' + o[1] + "</button>"; }).join("") + "</div></div>" + (v[0] !== "good" && d.known ? '<p class="nsim-note">이 조건은 아직 확인되지 않았습니다. 참고로만 보세요.</p>' : "") +
      (!t ? '<p class="nsim-empty">지도 자료를 불러오는 중입니다.</p>' : t.length ? '<ol class="nsim-list is-pick">' + t.slice(0, 20).map(function (x) { return '<li><label><input type="checkbox" data-nsim-pick="' + esc(x.id) + '"' + (S.sel[x.id] ? " checked" : "") + ' aria-label="' + esc(x.title) + ' 선택"></label><img src="https://i.ytimg.com/vi/' + esc(x.id) + '/mqdefault.jpg" alt="" loading="lazy" width="80" height="45"><span><a href="' + esc(x.url) + '" target="_blank" rel="noopener noreferrer">' + esc(x.title) + "</a><small>" + esc(x.cat || "분야 미확인") + " · " + esc(x.codes.slice(0, 3).map(nm).join("·") + (x.codes.length > 3 ? " 외 " + (x.codes.length - 3) + "개국" : "")) + " · 올린 지 " + hours(x.age) + "</small>" + (X().badges(x.id) ? '<button type="button" class="nx-open" data-nsim-open="' + esc(x.id) + '" aria-expanded="' + (S.open === x.id) + '">' + X().badges(x.id) + "</button>" : "") + "</span><b>" + num(x.speed) + "<small>시간당 평균</small></b>" + (S.open === x.id ? X().details(x.id) : "") + "</li>"; }).join("") + "</ol>" + (t.length > 20 ? '<p class="nsim-note">빠른 순서로 20개입니다.</p>' : "") : '<p class="nsim-empty">지금은 맞는 영상이 없습니다.</p>') +
      '<div class="nsim-acts"><button type="button" class="nsim-btn is-main" data-nsim-make="video"' + (n ? "" : " disabled") + ">" + (n ? n + "개 " : "") + '쇼츠로 의뢰</button><button type="button" class="nsim-btn" data-nsim-make="blog"' + (n ? "" : " disabled") + '>블로그로 의뢰</button></div><p class="nsim-note">게시는 완성본을 보고 최종 승인한 뒤에만 진행됩니다.</p></section>';
    return head + range + form + (base ? "" : '<button type="button" class="nsim-btn" data-nsim-clear>조건 지우기</button>') + '<div class="nsim-cols"><div>' + result + narrow + trail + (X().board(S.goal) ? "<section>" + X().board(S.goal) + "</section>" : "") + pastHtml + "</div>" + nowHtml + "</div>";
  }
  function pane() { return document.querySelector('[data-ngi-pane="sim"]'); }
  function render() {
    var p = pane(); if (!p || p.hidden) return; var h = p.querySelector("#nexus-simulation");
    if (!h) { h = document.createElement("div"); h.id = "nexus-simulation"; p.appendChild(h); }
    var html = view(); if (h.__html === html) return;
    var a = document.activeElement, keep = a && h.contains(a) ? ["data-nsim-rule", "data-nsim-goal", "data-nsim-pick", "data-nsim-src"].map(function (k) { return a.hasAttribute(k) ? "[" + k + '="' + a.getAttribute(k) + '"]' : ""; }).join("") : "";
    h.__html = html; h.innerHTML = html;
    if (keep) { var again = h.querySelector(keep); if (again) again.focus({ preventScroll: true }); }
  }

  /* ---------- actions ---------- */
  function change(next, goal) {
    var d = S.data[S.src]; if (d && d.known) { var s = score(S.rule), last = S.trail[S.trail.length - 1], text = describe(S.rule) + S.goal; if (!last || describe(last.rule) + last.goal !== text) S.trail = S.trail.concat({ rule: S.rule, goal: S.goal, known: s.mine.known, rate: s.mine.rate, check: s.check.rate }).slice(-8); }
    S.rule = Object.assign({}, S.rule, next || {}); if (goal) S.goal = goal; S.sel = {};
    try { window.localStorage.setItem(KEY, JSON.stringify({ rule: S.rule, goal: S.goal })); } catch (e) { /* not remembered */ }
    render();
  }
  function load(src) { if (S.busy[src] || S.data[src]) return; S.busy[src] = true; S.error[src] = false; document.dispatchEvent(new CustomEvent("nexus:simulation-request", { detail: { source: src } })); }
  document.addEventListener("nexus:simulation-result", function (e) {
    var d = (e && e.detail) || {}, src = d.source === "chart" ? "chart" : "wide"; S.busy[src] = false;
    if (d.ok && d.data && Array.isArray(d.data.points)) S.data[src] = read(d.data); else S.error[src] = true;
    /* until the new collection has results of its own, open on the older record that has some */
    if (src === "wide" && S.auto && S.src === "wide" && !S.error.wide && S.data.wide.known < MIN) { S.src = "chart"; load("chart"); }
    render();
  });
  document.addEventListener("nexus:spread-map-result", function () { render(); });
  document.addEventListener("nexus:experts-ready", function () { render(); });
  document.addEventListener("change", function (e) {
    var t = e.target; if (!(t instanceof Element) || !t.closest("#nexus-simulation")) return;
    if (t.hasAttribute("data-nsim-rule")) { var k = t.getAttribute("data-nsim-rule"), o = {}; o[k] = k === "cat" || k === "country" ? t.value : Number(t.value); change(o); }
    else if (t.hasAttribute("data-nsim-goal")) change({}, t.value);
    else if (t.hasAttribute("data-nsim-pick")) { var id = t.getAttribute("data-nsim-pick"); if (t.checked) S.sel[id] = 1; else delete S.sel[id]; render(); }
  });
  document.addEventListener("click", function (e) {
    var b = e.target instanceof Element ? e.target.closest("#nexus-simulation button") : null; if (!b) return;
    var a = function (n) { return b.getAttribute("data-nsim-" + n); }, has = function (n) { return b.hasAttribute("data-nsim-" + n); };
    if (has("src")) { S.auto = false; S.src = a("src"); S.trail = []; S.sel = {}; load(S.src); render(); }
    else if (has("reload")) { S.error[S.src] = false; load(S.src); render(); }
    else if (has("panel")) { S.panel = a("panel"); S.sel = {}; render(); }
    else if (has("open")) { S.open = S.open === a("open") ? "" : a("open"); render(); }
    else if (has("clear")) change(EMPTY);
    else if (has("tip")) { var o = {}, k = a("tip"); o[k] = k === "cat" || k === "country" ? a("value") : Number(a("value")); change(o); }
    else if (has("back")) { var t = S.trail[Number(a("back"))]; S.trail = S.trail.slice(0, Number(a("back"))); S.rule = t.rule; S.goal = t.goal; S.sel = {}; render(); }
    else if (has("make")) {
      var picked = (today() || []).filter(function (x) { return S.sel[x.id]; }); if (!picked.length) return;
      S.sel = {}; render();
      document.dispatchEvent(new CustomEvent("nexus:studio-queue", { detail: { items: picked.map(function (x) { return { topic: x.title, platform: "YouTube", region: x.codes[0] || "", category: x.cat || "", sourceName: "YouTube", sourceUrl: x.url, format: a("make") }; }) } }));
    }
  });
  var wait = null;
  function mount() {
    var p = pane(); if (!p || p.hidden) return;
    load("wide"); X().load(); if (!today()) { if (!S.asked) { S.asked = true; document.dispatchEvent(new CustomEvent("nexus:spread-map-request", { detail: { source: "video" } })); } }
    if (!p.querySelector("#nexus-simulation")) render();
  }
  new MutationObserver(function () { clearTimeout(wait); wait = setTimeout(mount, 120); }).observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ["hidden"] });
  mount();
  window.NexusSimulation = { _state: S, _score: score };
})();
