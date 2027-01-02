/* 시뮬레이션: move a range on a graph and see at once how videos picked that way did in the past,
   what each expert says about the condition, and which of today's videos fit it.
   - A point is one video at the moment it was first found; its result is the measurement about a day later.
   - Two groups answer two questions. "이미 뜬 것": videos already on a chart, will they keep growing?
     "뜰 후보": videos sampled before any chart, will they reach one within two days? They are never mixed.
   - The later third of the measured history is held back (while few collections exist, a random third). Graphs under the handles and suggestions use the
     earlier part only, so a condition that merely fits the past shows up in the check period.
   - Every condition tried raises the bar for calling a gap real: many tries find a lucky one.
   - A video that was not measured again is "unknown", never a failure or a success.
   - This file never calls the network: the page's own api() answers nexus:simulation-request.
   - A request goes through the existing nexus:studio-queue event; nothing is approved or published here. */
(function () {
  "use strict";
  var MIN = 30, BIN_MIN = 10, END = 24, NEAR = 40, KEY = "nexus-simulation-v2", INF = Infinity;
  /* each range is a pair of edges; the handles can only stop on an edge */
  var DIMS = [
    { key: "age", title: "올린 지", edges: [0, 3, 6, 12, 24, 48, 96, 168], ends: ["방금", "3시간", "6시간", "12시간", "1일", "2일", "4일", "7일"] },
    { key: "speed", title: "시간당 조회수", edges: [0, 100, 1000, 5000, 20000, 50000, 200000, INF], ends: ["0", "100", "1천", "5천", "2만", "5만", "20만", "끝"] },
    { key: "reach", title: "구독자 대비 조회수", edges: [0, 0.1, 0.5, 1.5, 5, 20, 100, INF], ends: ["0", "0.1배", "0.5배", "1.5배", "5배", "20배", "100배", "끝"] },
    { key: "views", title: "조회수", edges: [0, 10000, 50000, 200000, 1000000, 5000000, INF], ends: ["0", "1만", "5만", "20만", "100만", "500만", "끝"], more: true },
    { key: "spread", title: "뜬 나라 수", edges: [1, 2, 3, 5, 10, INF], ends: ["1", "2", "3", "5", "10", "끝"], only: "charts" },
    { key: "lift", title: "채널 평소 대비", edges: [0, 0.1, 0.5, 1, 2, 5, 20, INF], ends: ["0", "0.1배", "0.5배", "1배", "2배", "5배", "20배", "끝"], only: "rising" }
  ];
  var SOURCES = [["wide", "이미 뜬 것"], ["rising", "뜰 후보"], ["chart", "14개국 옛 기록"]];
  function dims() { return DIMS.filter(function (d) { return !d.only || (d.only === "rising") === (S.src === "rising"); }); }
  var GOAL = [["chart", "이틀 안에 차트 진입"], ["x2", "하루 뒤 2배 이상"], ["100000", "하루 새 10만 회 이상 증가"], ["500000", "하루 새 50만 회 이상 증가"]];
  /* how many standard errors a gap needs after N tries so that luck alone passes 1 time in 20 over all of them */
  var LUCK = [[1, 1.64], [2, 1.96], [3, 2.13], [5, 2.33], [10, 2.58], [20, 2.81], [50, 3.09], [100, 3.29], [500, 3.72]];
  var TITLE = { dots: "영상 분포", curve: "발견 뒤 하루 성장", clock: "올린 시각(한국 시간)", flow: "새로 발견한 영상", cats: "분야별 시간당 조회수" };
  var ONES = { lead: ["제작에 걸리는 시간", 0, 18, 3], daily: ["하루에 만들 개수", 1, 10, 1] };
  var PANEL = [["", "모두"], ["near", "반대 없음"], ["pick", "확산·채널 모두 찬성"]];
  var ICON = { yes: "✓", no: "✕", mixed: "△", unknown: "?" }, SAY = { yes: "찬성", no: "반대", mixed: "보류", unknown: "모름" };
  function blank() { var r = { cat: [], country: [], q: "" }; DIMS.forEach(function (d) { r[d.key] = [0, d.edges.length - 1]; }); return r; }
  function copy(r) { return JSON.parse(JSON.stringify(r)); }
  function X() { return window.NexusExperts || { load: function () {}, badges: function () { return ""; }, details: function () { return ""; }, board: function () { return ""; }, result: function () { return ""; }, votes: function () { return null; } }; }
  /* 2027-01-02: S.rule/S.goal/S.lead/S.daily are the applied condition every result is computed from; S.draft holds what the filter bar is being set to until [조회]. */
  var S = { src: "wide", rule: blank(), goal: "x2", lead: 12, daily: 3, draft: null, pin: null, tried: {}, data: {}, busy: {}, error: {}, trail: [], sel: {}, auto: true, panel: "", open: "", chip: "", view: "all", x: "age", y: "speed", dot: "" };
  var CALLS = { render: 0, score: 0, paint: 0 };
  var VIEWS = [["all", "한눈에 보기"], ["dots", "영상 분포"], ["curve", "성장 곡선"], ["clock", "올린 시각"], ["flow", "발견 흐름"], ["cats", "분야 비교"]];
  try {
    var saved = JSON.parse(window.localStorage.getItem(KEY) || "null");
    if (saved && saved.rule) {
      DIMS.forEach(function (d) { var v = saved.rule[d.key], top = d.edges.length - 1; if (Array.isArray(v) && v[0] >= 0 && v[1] <= top && v[0] < v[1]) S.rule[d.key] = [v[0], v[1]]; });
      S.rule.cat = Array.isArray(saved.rule.cat) ? saved.rule.cat.map(String).filter(Boolean) : (typeof saved.rule.cat === "string" && saved.rule.cat ? [saved.rule.cat] : []);
      S.rule.country = Array.isArray(saved.rule.country) ? saved.rule.country.map(String).filter(Boolean) : (typeof saved.rule.country === "string" && saved.rule.country ? [saved.rule.country] : []);
      S.rule.q = typeof saved.rule.q === "string" ? saved.rule.q : "";
      if (GOAL.some(function (g) { return g[0] === saved.goal; })) S.goal = saved.goal;
      S.lead = Math.min(18, Math.max(0, Number(saved.lead) || 0)); S.daily = Math.min(10, Math.max(1, Number(saved.daily) || 3));
      if (VIEWS.some(function (v) { return v[0] === saved.view; })) S.view = saved.view;
      if (S.goal === "chart") S.goal = "x2";
      if (saved.tried && typeof saved.tried === "object") S.tried = saved.tried;
    }
  } catch (e) { /* start empty */ }
  function snapshot(rule, goal, lead, daily) { return { rule: copy(rule), goal: goal, lead: lead, daily: daily }; }
  function sync() { S.draft = snapshot(S.rule, S.goal, S.lead, S.daily); }
  function sameList(a, b) { a = (a || []).slice().sort(); b = (b || []).slice().sort(); return a.length === b.length && a.every(function (x, i) { return x === b[i]; }); }
  function sameRule(a, b) {
    if (!a || !b || String(a.q || "") !== String(b.q || "") || !sameList(a.cat, b.cat) || !sameList(a.country, b.country)) return false;
    return DIMS.every(function (d) { var x = a[d.key] || [], y = b[d.key] || []; return x[0] === y[0] && x[1] === y[1]; });
  }
  /* a pick in the filter bar not yet applied by [조회] */
  function dirty() { return !sameRule(S.draft.rule, S.rule) || S.draft.goal !== S.goal || S.draft.lead !== S.lead || S.draft.daily !== S.daily; }
  sync();
  function remember() { try { window.localStorage.setItem(KEY, JSON.stringify({ rule: S.rule, goal: S.goal, lead: S.lead, daily: S.daily, tried: S.tried, view: S.view })); } catch (e) { /* not remembered */ } }

  function esc(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function num(v) { return v >= 1e8 ? (v / 1e8).toFixed(1) + "억" : v >= 1e4 ? (v / 1e4).toFixed(v >= 1e5 ? 0 : 1) + "만" : Math.round(v).toLocaleString("ko-KR"); }
  function hours(h) { return h < 1 ? "1시간 이내" : h >= 48 ? Math.round(h / 24) + "일" : Math.round(h) + "시간"; }
  function names() { return (window.NexusFlowMap && window.NexusFlowMap.names) || {}; }
  function nm(c) { return names()[c] || c; }
  function clock(ms) { var d = new Date(ms); return (d.getMonth() + 1) + "/" + d.getDate() + " " + String(d.getHours()).padStart(2, "0") + "시"; }
  function pct(r) { return r == null ? "—" : (r > 0 && r < 0.095 ? (r * 100).toFixed(1) : Math.round(r * 100)) + "%"; }
  function times(v) { return v.toFixed(v >= 10 ? 0 : v < 1.2 ? 2 : 1) + "배"; }
  function span_(h) { return h < 1 ? Math.round(h * 60) + "분" : (h % 1 ? h.toFixed(1) : h) + "시간"; }
  function quantile(list, q) { if (!list.length) return null; var a = list.slice().sort(function (x, y) { return x - y; }), k = (a.length - 1) * q, f = Math.floor(k); return a[f] + (a[Math.min(a.length - 1, f + 1)] - a[f]) * (k - f); }

  /* ---------- history ---------- */
  function read(raw, src) {
    var start = Date.parse(raw.first_run), cats = raw.categories || {}, pts = (raw.points || []).map(function (p) {
      var at = Date.parse(p[5]), age = Math.max(0, (at - Date.parse(p[4])) / 3600000), codes = p[7] || [], path = [[0, p[6]]], flat = p[11] || [];
      for (var i = 0; i + 1 < flat.length; i += 2) path.push([flat[i], flat[i + 1]]);
      if (p[8] != null && path.length === 1) path.push([p[9] || END, p[8]]);
      return { pub: Date.parse(p[4]), id: p[0], title: p[1], cat: cats[p[2]] || "", music: !!p[3] || p[2] === "10", at: at, views: p[6], codes: codes, spread: codes.length, later: p[8], hours: p[9], age: age, speed: p[6] / Math.max(1, age), reach: p[10] ? p[6] / p[10] : null, lift: p[13] ? p[6] / p[13] : null, charted: p[12] == null ? null : p[12], from: p[14] || "", path: path, mid: path.some(function (s) { return s[0] >= 3 && s[0] < 18; }) };
    }).filter(function (p) { return p.views > 0; }).sort(function (a, b) { return a.at - b.at; }), last = Date.parse(raw.last_run);
    /* 2027-01-02: music videos stay in the data so a title search ("체포하겠어") finds them; without a search word
       the counts and graphs below still use the same non-music videos as before. */
    var plain = pts.filter(function (p) { return !p.music; });
    pts.forEach(function (p) { p.first = src !== "rising" && p.at <= start; /* both outcomes wait the same two days: counting a hit at once and a miss later would inflate the rate */ p.done = last - p.at >= 48 * 3600000; });
    /* the line between "choose the rule" and "check the rule": two thirds of the measured videos, cut between runs */
    var known = plain.filter(function (p) { return p.later != null; }), cut = known.length ? known[Math.floor(known.length * 2 / 3)].at : 0;
    /* one collection holding most results cannot be cut by time: then a fixed random third is held back */
    var runs = {}; known.forEach(function (p) { runs[p.at] = (runs[p.at] || 0) + 1; });
    var big = Math.max.apply(null, [0].concat(Object.keys(runs).map(function (k) { return runs[k]; }))), mix = src === "rising" || Object.keys(runs).length < 4 || big > known.length * 0.4;
    pts.forEach(function (p) { var h = 0; for (var i = 0; i < p.id.length; i += 1) h = (h * 31 + p.id.charCodeAt(i)) >>> 0; p.check = mix ? h % 3 === 0 : p.at >= cut; });
    function active() { return S.rule.q ? pts : plain; }
    return { all: pts, get every() { return active(); }, get points() { return active(); }, get known() { var a = active(); return S.goal === "chart" ? a.filter(knows).length : a.filter(function (p) { return p.later != null; }).length; }, mix: mix, cut: mix ? "mix" : cut, first: start, last: last, entered: plain.filter(function (p) { return p.charted != null; }).length, cats: Object.keys(plain.reduce(function (o, p) { if (p.cat) o[p.cat] = 1; return o; }, {})).sort(), codes: Object.keys(plain.reduce(function (o, p) { p.codes.forEach(function (c) { o[c] = 1; }); return o; }, {})).sort(function (a, b) { return nm(a).localeCompare(nm(b), "ko"); }) };
  }
  function open(d, v) { return v[0] === 0 && v[1] === d.edges.length - 1; }
  function inside(d, v, value) {
    if (open(d, v)) return true; if (value == null) return false; /* an unknown value never counts as fitting */
    return value >= d.edges[v[0]] && (value < d.edges[v[1]] || v[1] === d.edges.length - 1);
  }
  function fits(r, x, skip) {
    /* 2027-01-02: several 분야/나라 at once (OR inside one filter) and a title keyword. */
    if (r.cat && r.cat.length && r.cat.indexOf(x.cat) < 0) return false;
    if (r.country && r.country.length && !(x.codes || []).some(function (c) { return r.country.indexOf(c) >= 0; })) return false;
    if (r.q && String(x.title || "").toLocaleLowerCase().indexOf(String(r.q).toLocaleLowerCase()) < 0) return false;
    return DIMS.every(function (d) { return d.key === skip || inside(d, r[d.key], x[d.key]); });
  }
  function knows(p) { return S.goal === "chart" ? p.done : p.later != null; }
  function hit(p) { if (S.goal === "chart") return p.charted != null && p.charted <= 48; return S.goal === "x2" ? p.later >= 2 * p.views : p.later - p.views >= Number(S.goal); }
  function tally(list) { var o = { all: list.length, known: 0, hit: 0 }; list.forEach(function (p) { if (knows(p)) { o.known += 1; if (hit(p)) o.hit += 1; } }); o.rate = o.known ? o.hit / o.known : null; return o; }
  function score(rule) {
    CALLS.score += 1;
    var pts = S.data[S.src].points, mine = pts.filter(function (p) { return fits(rule, p); }), half = function (l, c) { return tally(l.filter(function (p) { return p.check === c; })); };
    return { mine: tally(mine), tune: half(mine, false), check: half(mine, true), all: tally(pts), allTune: half(pts, false), allCheck: half(pts, true), list: mine };
  }

  /* ---------- growth between measurements: a straight line, and the last value held to hour 24 ---------- */
  function at(p, h) {
    for (var i = 1; i < p.path.length; i += 1) if (p.path[i][0] >= h) { var a = p.path[i - 1], b = p.path[i]; return a[1] + (b[1] - a[1]) * (h - a[0]) / Math.max(0.1, b[0] - a[0]); }
    return p.path[p.path.length - 1][1];
  }
  /* how far the curve can be drawn: a full day when it was measured, otherwise as long as enough videos were followed */
  function horizon() {
    var d = S.data[S.src]; if (d.reach_) return d.reach_;
    var list = d.every; if (list.filter(function (p) { return p.later != null; }).length >= MIN) return (d.reach_ = END);
    d.reach_ = [18, 12, 8, 6, 4, 2, 1].filter(function (h) { return list.filter(function (p) { return p.path[p.path.length - 1][0] >= h; }).length >= MIN; })[0] || 0; return d.reach_;
  }
  function curve(list) {
    var far = horizon(), known = list.filter(function (p) { return far === END ? p.later != null : far && p.path[p.path.length - 1][0] >= far; }), out = [];
    if (known.length < BIN_MIN) return { n: known.length, steps: [] };
    for (var k = 0; k <= 8; k += 1) { var h = far * k / 8, v = known.map(function (p) { return Math.max(1, at(p, h) / p.views); }); out.push({ h: h, mid: quantile(v, 0.5), low: quantile(v, 0.25), high: quantile(v, 0.75) }); }
    return { n: known.length, steps: out, drawn: far === END ? known.filter(function (p) { return !p.mid; }).length : 0 };
  }
  /* part of the first day's growth still to come at hour h; only videos with a measurement in between can say */
  function remaining(list, h) {
    var v = list.filter(function (p) { return p.later != null && p.mid; }).map(function (p) { var total = at(p, END) - p.views; return total > 0 ? 1 - (at(p, h) - p.views) / total : null; }).filter(function (x) { return x != null; });
    return { n: v.length, share: v.length >= BIN_MIN ? Math.max(0, quantile(v, 0.5)) : null };
  }
  /* what would really have been made: the fastest few of each day */
  function daily(list, k) {
    var days = {}, got = []; list.forEach(function (p) { var d = new Date(p.at), key = d.getMonth() + "-" + d.getDate(); (days[key] = days[key] || []).push(p); });
    Object.keys(days).forEach(function (d) { got = got.concat(days[d].sort(function (a, b) { return b.speed - a.speed; }).slice(0, k)); });
    return tally(got);
  }

  /* ---------- range for one video: how the most similar past videos grew ---------- */
  function shape(x) { return [Math.log(x.views + 1), Math.log(x.speed + 1), Math.log(x.age + 1)]; }
  function neighbours(x, pool) {
    if (pool.length < NEAR * 3) return null;
    var me = shape(x), d = pool.map(function (p) { var s = p.shape || (p.shape = shape(p)); return [Math.abs(s[0] - me[0]) / 2 + Math.abs(s[1] - me[1]) / 2 + Math.abs(s[2] - me[2]), p.later / p.views]; }).sort(function (a, b) { return a[0] - b[0]; }).slice(0, NEAR).map(function (v) { return v[1]; });
    return { low: Math.max(1, quantile(d, 0.1)), mid: Math.max(1, quantile(d, 0.5)), high: Math.max(1, quantile(d, 0.9)) };
  }
  function pool(check) { return S.data[S.src].points.filter(function (p) { return p.later != null && (check == null || p.check === check); }); }
  function trust() {
    var d = S.data[S.src]; if (d.trust !== undefined) return d.trust;
    var base = pool(false), test = pool(true).slice(-200), ok = 0, n = 0;
    test.forEach(function (p) { var r = neighbours(p, base); if (r) { n += 1; var g = Math.max(1, p.later / p.views); if (g >= r.low * 0.999 && g <= r.high * 1.001) ok += 1; } });
    return (d.trust = n >= 20 ? { ok: ok, n: n } : null);
  }

  /* ---------- words ---------- */
  function span(d, v) { var top = d.edges.length - 1; return v[0] === 0 && v[1] === top ? "전체" : v[0] === 0 ? d.ends[v[1]] + (d.key === "age" ? " 이내" : " 미만") : v[1] === top ? d.ends[v[0]] + " 이상" : d.ends[v[0]] + "~" + d.ends[v[1]]; }
  function describe(r) { return [(r.cat && r.cat.length ? r.cat.join(" · ") : ""), (r.country && r.country.length ? r.country.map(nm).join(" · ") : ""), (r.q ? '\"' + r.q + '\"' : "")].concat(DIMS.map(function (d) { return open(d, r[d.key]) ? "" : d.title + " " + span(d, r[d.key]); })).filter(Boolean).join(" · ") || "조건 없음"; }
  function label(list, v) { for (var i = 0; i < list.length; i += 1) if (list[i][0] === v) return list[i][1]; return v; }
  function empty(r) { return describe(r) === "조건 없음"; }
  function period() { return S.src + ":" + S.data[S.src].cut; }
  function tries() { var t = S.tried[period()]; return t ? t.length : 0; }
  function luck() { var n = Math.max(1, tries()); for (var i = 0; i < LUCK.length; i += 1) if (LUCK[i][0] >= n) return LUCK[i][1]; return 4; }
  function verdict(s, none) {
    if (none) return ["unknown", "아직 조건이 없습니다. 위의 조건 버튼을 누르거나 분포 그래프에서 영역을 끌어 보세요."];
    if (s.mine.known < MIN) return ["unknown", "결과를 아는 영상이 " + s.mine.known + "개뿐입니다. " + MIN + "개는 있어야 합니다."];
    if (s.all.hit < 10) return ["unknown", "적중한 영상이 모두 합쳐 " + s.all.hit + "개뿐이라 무엇이 다른지 아직 비교할 수 없습니다."];
    if (s.check.known < BIN_MIN) return ["unknown", "확인 기간에 결과를 아는 영상이 " + s.check.known + "개뿐입니다."];
    var need = luck() * Math.sqrt(s.allCheck.rate * (1 - s.allCheck.rate) / s.check.known), gain = s.check.rate - s.allCheck.rate, n = tries();
    if (gain <= 0) return ["no", "확인 기간에는 아무거나 고른 것(" + pct(s.allCheck.rate) + ")보다 낫지 않습니다(" + pct(s.check.rate) + "). 과거에만 맞은 조건일 수 있습니다."];
    if (gain <= need) return ["mixed", "확인 기간에 " + pct(s.check.rate) + "로 아무거나 고른 것(" + pct(s.allCheck.rate) + ")보다 높지만 우연일 수 있습니다." + (n > 1 ? " 조건을 " + n + "번 시험해 기준을 높였습니다." : "")];
    if (fragile(s)) return ["mixed", "확인 기간에도 잘 맞았지만, 막대를 한 칸만 옮겨도 효과가 크게 줄어듭니다. 우연히 맞은 경계일 수 있습니다."];
    return ["yes", "확인 기간에도 아무거나 고른 것(" + pct(s.allCheck.rate) + ")보다 잘 맞았습니다(" + pct(s.check.rate) + "). 막대를 한 칸 옮겨도 비슷합니다."];
  }
  /* a good condition sits on a plateau: one step to either side keeps most of the gain */
  function fragile(s) {
    var base = s.allTune.rate || 0, gain = (s.tune.rate || 0) - base; if (gain <= 0) return false;
    return DIMS.some(function (d) {
      var v = S.rule[d.key]; if (open(d, v)) return false;
      return [[v[0] - 1, v[1]], [v[0] + 1, v[1]], [v[0], v[1] - 1], [v[0], v[1] + 1]].some(function (w) {
        if (w[0] < 0 || w[1] > d.edges.length - 1 || w[0] >= w[1] || open(d, w)) return false;
        var r = copy(S.rule); r[d.key] = w; var t = tally(S.data[S.src].points.filter(function (p) { return !p.check && fits(r, p); }));
        return t.known >= MIN && t.rate - base < gain * 0.3;
      });
    });
  }
  function suggestions(now) {
    var d = S.data[S.src], out = [], add = function (key, value, text) {
      var r = copy(S.rule); r[key] = value; var t = tally(d.points.filter(function (p) { return !p.check && fits(r, p); }));
      if (t.known >= MIN && t.known < now.tune.known && t.hit >= 3 && t.rate > (now.tune.rate || 0) + Math.min(0.02, (now.tune.rate || 0) * 0.2)) out.push({ key: key, value: value, text: text, t: t });
    };
    dims().forEach(function (m) {
      var v = S.rule[m.key], i;
      for (i = v[0] + 1; i < v[1]; i += 1) { add(m.key, [i, v[1]], m.title + " " + span(m, [i, v[1]])); add(m.key, [v[0], i], m.title + " " + span(m, [v[0], i])); }
    });
    if (!(S.rule.cat || []).length) d.cats.forEach(function (c) { add("cat", [c], c); });
    if (!(S.rule.country || []).length) d.codes.forEach(function (c) { add("country", [c], nm(c)); });
    var used = {}; return out.sort(function (a, b) { return b.t.rate - a.t.rate || b.t.known - a.t.known; }).filter(function (x) { if (used[x.key]) return false; used[x.key] = 1; return true; }).slice(0, 4);
  }

  /* ---------- today's videos, from the same data as the map ---------- */
  function today(all) {
    if (S.src === "rising") { /* candidates of the last two days that no chart shows yet, at their latest measurement */
      var c = S.data.rising; if (!c) return null;
      return c.every.filter(function (p) { return p.charted == null && c.last - p.at < 48 * 3600000 && fits(S.rule, p); }).map(function (p) { var e = p.path[p.path.length - 1], age = p.age + e[0]; return { id: p.id, title: p.title, url: "https://www.youtube.com/watch?v=" + p.id, cat: p.cat, codes: p.codes, spread: p.spread, age: age, views: e[1], speed: e[1] / Math.max(1, age), reach: p.reach, music: p.music }; }).sort(function (a, b) { return b.speed - a.speed; });
    }
    var f = window.NexusFlowMap, d = f && f._state && f._state.data && f._state.data.video;
    if (!d) return null;
    return d.items.filter(function (i) { return !{ trailer: 1, sports: 1 }[i.kind] && (i.kind !== "music" || !!S.rule.q); }).map(function (i) {
      var codes = i.markets.map(function (m) { return m.code; }).concat(i.markets.length ? [] : i.charts || []);
      return { id: i.id, title: i.title, url: i.url, cat: i.category, codes: codes, spread: codes.length, age: i.age_hours, views: i.views, speed: i.views / Math.max(1, i.age_hours), reach: i.subscribers ? i.views / i.subscribers : null, music: i.kind === "music" };
    }).filter(function (x) { var r = X().result(x.id); return fits(S.rule, x) && (all || !S.panel || r === "pick" || (S.panel === "near" && r === "near")); }).sort(function (a, b) { return b.speed - a.speed; });
  }

  /* ---------- the panel: each expert judges the condition, not one video ---------- */
  function panel(s, none, t) {
    var d = S.data[S.src], rows = [], v = verdict(s, none), left = remaining(s.list, S.lead || 12), usual = remaining(d.points, S.lead || 12).share, late = left.share != null && left.share < 0.25;
    /* little growth left is the condition's fault only when it is worse than usual; otherwise the production time is */
    rows.push(["확산", left.share == null ? "unknown" : left.share >= 0.5 ? "yes" : late && left.share < usual - 0.05 ? "no" : "mixed",
      left.share == null ? "중간에 측정한 영상이 " + left.n + "개뿐이라 언제 식는지 모릅니다." : (S.lead ? S.lead + "시간 걸려 올리면 그 뒤로 하루 성장의 " : "하루 성장 중 12시간 이후에 나온 몫이 ") + pct(left.share) + (S.lead ? "가 남아 있습니다" : "입니다") + "(영상 " + left.n + "개의 가운데 값, 전체는 " + pct(usual) + ")." + (late && S.lead ? " 제작 시간을 줄여야 합니다." : "")]);
    var big = function (l) { var r = l.filter(function (p) { return p.reach != null; }); return { n: r.length, high: r.length ? r.filter(function (p) { return p.reach >= 20; }).length / r.length : 0, low: r.length ? r.filter(function (p) { return p.reach < 1.5; }).length / r.length : 0 }; }, me = big(chosen()), ev = big(d.every);
    rows.push(["채널", me.n < MIN ? "unknown" : me.high > ev.high + 0.05 ? "yes" : me.low > ev.low + 0.05 ? "no" : "mixed",
      me.n < MIN ? "구독자 수를 아는 영상이 " + me.n + "개뿐입니다." : "조회수가 구독자의 20배를 넘은 영상이 " + pct(me.high) + "입니다(전체는 " + pct(ev.high) + "). 높을수록 채널 크기보다 소재의 힘입니다."]);
    var count = function (k) { var o = { yes: 0, no: 0, mixed: 0, n: 0 }; (t || []).forEach(function (x) { var w = X().votes(x.id); if (w) { o.n += 1; o[w[k]] = (o[w[k]] || 0) + 1; } }); return o; }, kr = count(2), mk = count(3);
    var vote = function (o) { return !o.n ? "unknown" : o.yes >= S.daily ? "yes" : o.no === o.n ? "no" : "mixed"; };
    rows.push(["한국 시장", vote(kr), !kr.n ? "지금 맞는 영상 중 의견이 나온 것이 없습니다." : "지금 맞는 " + kr.n + "개 중 3개국 이상에 떴는데 한국에는 아직 없는 영상이 " + kr.yes + "개입니다."]);
    rows.push(["제작", vote(mk), !mk.n ? "지금 맞는 영상 중 의견이 나온 것이 없습니다." : "지금 맞는 " + mk.n + "개 중 바로 만들 수 있는 분야가 " + mk.yes + "개, 어려운 분야가 " + mk.no + "개입니다."]);
    rows.push(["통계", v[0], v[1]]);
    var bad = rows.filter(function (r) { return r[1] === "no"; }).map(function (r) { return r[0]; }), unsure = rows.filter(function (r) { return r[1] === "unknown"; }).map(function (r) { return r[0]; });
    var end = none ? ["unknown", "조건을 정하면 전문가가 종합해 판단합니다."] : bad.length ? ["no", bad.join("·") + " 전문가가 반대합니다. 이 조건으로는 고르지 않는 편이 낫습니다."] : v[0] === "yes" ? ["yes", "써 볼 만한 조건입니다." + (unsure.length ? " 모르는 것: " + unsure.join("·") + "." : "")] : ["mixed", "아직 정하기 이릅니다. 기록이 더 쌓이면 다시 확인하세요."];
    return '<p class="nsim-verdict is-' + end[0] + '"><i aria-hidden="true">' + ICON[end[0]] + "</i>" + esc(end[1]) + '</p><ul class="nsim-judges">' + rows.map(function (r) { return '<li class="is-' + r[1] + '"><b>' + r[0] + " <i>" + ICON[r[1]] + " " + SAY[r[1]] + "</i></b><span title=\"" + esc(r[2]) + "\">" + esc(r[2]) + "</span></li>"; }).join("") + "</ul>";
  }

  /* ---------- graphs ---------- */
  function bins(d) {
    /* each graph shows the videos the other conditions leave, from the period used to choose */
    var list = S.data[S.src].points.filter(function (p) { return !p.check && fits(S.rule, p, d.key); }), out = [];
    for (var i = 0; i < d.edges.length - 1; i += 1) out.push(tally(list.filter(function (p) { var v = p[d.key]; return v != null && v >= d.edges[i] && (v < d.edges[i + 1] || i === d.edges.length - 2); })));
    return out;
  }
  /* the same distribution for the big popover bars and for the mini bar inside a chosen chip */
  function barData(d, base) {
    var list = bins(d), rated = list.some(function (b) { return b.known >= BIN_MIN; }), top = Math.max(0.1, base || 0), size = [], most = 1;
    if (!rated) { /* no outcome yet: show how many videos sit in each range instead of an empty graph */
      var all = S.data[S.src].every.filter(function (p) { return fits(S.rule, p, d.key); });
      size = list.map(function (b, i) { return all.filter(function (p) { var q = p[d.key]; return q != null && q >= d.edges[i] && (q < d.edges[i + 1] || i === d.edges.length - 2); }).length; }); most = Math.max.apply(null, size.concat(1));
    }
    list.forEach(function (b) { if (b.known >= BIN_MIN) top = Math.max(top, b.rate); });
    return { rated: rated, top: top, rows: list.map(function (b, i) { var few = rated && b.known < BIN_MIN; return { b: b, i: i, few: few, count: rated ? 0 : size[i], high: !rated ? size[i] / most * 44 : few ? 4 : b.rate / top * 44 }; }) };
  }
  function bars(d, base) {
    var v = S.draft.rule[d.key], data = barData(d, base), rated = data.rated, top = data.top;
    return '<div class="nsim-bars" style="--n:' + data.rows.length + '">' + data.rows.map(function (r) {
      var b = r.b, i = r.i, on = i >= v[0] && i < v[1], few = r.few;
      return '<span class="' + (on ? "is-on" : "") + (few ? " is-few" : "") + '" title="' + esc(d.ends[i] + "~" + d.ends[i + 1] + " · " + (!rated ? r.count + "개" : few ? "표본 부족(" + b.known + "개)" : "적중 " + pct(b.rate) + ", " + b.known + "개 중 " + b.hit + "개")) + '"><em>' + (!rated ? r.count || "" : few ? "" : pct(b.rate)) + '</em><i style="height:' + Math.max(2, r.high).toFixed(0) + 'px"></i></span>';
    }).join("") + (rated && base ? '<u style="bottom:' + (base / top * 44).toFixed(0) + 'px"></u>' : "") + '</div><p class="nsim-note">' + "막대를 누르거나 끌어 고릅니다. " + (rated ? "높이는 적중률, 점선은 전체 적중률" : "높이는 영상 수(결과가 모이면 적중률)") + "</p>";
  }
  /* 2027-01-02: inside a chosen range chip (올린 지·시간당 조회수·구독자 대비 조회수·조회수·뜬 나라 수·채널 평소 대비) a mini distribution bar:
     bars over the whole distribution (light) with the chosen range in purple, a thin rail with both ends, and short end ticks.
     Heights come from barData() - the same current data as the big popover bars - and the chosen range follows S.draft only. */
  function miniEnd(d, side) { var n = d.edges.length - 1; if (side) return d.edges[n] === INF ? d.ends[n - 1] + "+" : d.ends[n]; return /배/.test(d.ends[1] || "") ? "0배" : d.ends[0]; }
  function miniHtml(d) {
    var n = d.edges.length - 1, cells = "";
    for (var i = 0; i < n; i += 1) cells += "<u></u>";
    return '<em class="nsim-mini" data-nsim-mini="' + d.key + '" aria-hidden="true"><i class="nsim-mini-bars" style="--n:' + n + '">' + cells + '</i><i class="nsim-mini-rail"><u></u><s></s><s></s></i><i class="nsim-mini-ends"><u>' + esc(miniEnd(d, 0)) + "</u><u>" + esc(miniEnd(d, 1)) + "</u></i></em>";
  }
  var MB = { key: "", src: null, map: {} };
  function miniBars(d) {
    var src = S.data[S.src]; if (!src) return [];
    var key = S.src + "|" + S.goal + "|" + JSON.stringify(S.rule) + "|" + (S.base || 0);
    if (MB.key !== key || MB.src !== src) { MB.key = key; MB.src = src; MB.map = {}; }
    if (MB.map[d.key]) return MB.map[d.key];
    return (MB.map[d.key] = barData(d, S.base || 0).rows.map(function (r) { return Math.max(2, Math.min(10, Math.round(r.high / 44 * 10))); }));
  }
  function paintMini(b, d, v, set) {
    var mi = b.querySelector("[data-nsim-mini]"), n = d.edges.length - 1; if (!mi) return;
    var rail = mi.querySelector(".nsim-mini-rail");
    if (rail) {
      var seg = rail.querySelector("u"), dots = rail.querySelectorAll("s");
      if (seg) { seg.style.left = (v[0] / n * 100) + "%"; seg.style.width = ((v[1] - v[0]) / n * 100) + "%"; }
      if (dots.length > 1) { dots[0].style.left = (v[0] / n * 100) + "%"; dots[1].style.left = (v[1] / n * 100) + "%"; }
    }
    if (!set) return;
    var hs = miniBars(d), box = mi.querySelector(".nsim-mini-bars"), cells = box ? box.querySelectorAll("u") : [];
    Array.prototype.forEach.call(cells, function (el, i) { el.style.height = (hs[i] || 2) + "px"; el.classList.toggle("is-on", i >= v[0] && i < v[1]); });
  }
  function chart(s, none) {
    var lines = [{ name: "아무거나", cls: "is-all", c: curve(S.data[S.src].points) }];
    if (S.pin) lines.push({ name: "고정한 조건", cls: "is-pin", c: curve(S.data[S.src].points.filter(function (p) { return fits(S.pin.rule, p); })) });
    if (!none) lines.push({ name: "지금 조건", cls: "is-now", c: curve(s.list) });
    lines = lines.filter(function (l) { return l.c.steps.length; });
    if (!lines.length) return '<p class="nsim-empty">곡선을 그릴 영상이 부족합니다. 하루 뒤 결과를 아는 영상이 ' + BIN_MIN + "개는 있어야 합니다.</p>";
    var far = horizon(), W = room("curve"), H = tall(), L = 50, R = 16, T = 14, B = 34, top = far === END ? 1.2 : 1.02;
    lines.forEach(function (l) { l.c.steps.forEach(function (p) { top = Math.max(top, l.cls === "is-now" ? p.high : p.mid); }); });
    top = 1 + (top - 1) * 1.06;
    var x = function (h) { return L + (W - L - R) * h / far; }, y = function (v) { return H - B - (H - T - B) * (Math.min(v, top) - 1) / (top - 1); };
    var step = [0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 500].filter(function (q) { return (top - 1) / q <= 5; })[0] || 1000, grid = "";
    for (var g = 1; g <= top; g += step) grid += '<line class="g" x1="' + L + '" x2="' + (W - R) + '" y1="' + y(g) + '" y2="' + y(g) + '"/><text x="' + (L - 7) + '" y="' + (y(g) + 4) + '" text-anchor="end">' + (step < 0.01 ? g.toFixed(3) : step < 0.1 ? g.toFixed(2) : step < 1 ? g.toFixed(1) : Math.round(g)) + "배</text>";
    (W < 480 ? [0, 0.5, 1] : [0, 0.25, 0.5, 0.75, 1]).forEach(function (f) { var h = far * f; grid += '<text x="' + x(h) + '" y="' + (H - 10) + '" text-anchor="' + (f === 0 ? "start" : f === 1 ? "end" : "middle") + '">' + (h ? span_(h) : "발견") + "</text>"; });
    var now = lines.filter(function (l) { return l.cls === "is-now"; })[0], band = now ? '<path class="band" d="M' + now.c.steps.map(function (p) { return x(p.h).toFixed(1) + "," + y(p.high).toFixed(1); }).join("L") + "L" + now.c.steps.slice().reverse().map(function (p) { return x(p.h).toFixed(1) + "," + y(p.low).toFixed(1); }).join("L") + 'Z"/>' : "";
    var lead = S.lead && S.lead <= far ? '<line class="lead" x1="' + x(S.lead) + '" x2="' + x(S.lead) + '" y1="' + T + '" y2="' + (H - B) + '"/><text class="leadt" x="' + (x(S.lead) - 6) + '" y="' + (T + 10) + '" text-anchor="end">' + (S.lead > 3 ? "우리 게시" : "") + "</text>" : "";
    var paths = lines.map(function (l) { var e = l.c.steps[l.c.steps.length - 1]; return '<path class="l ' + l.cls + '" d="M' + l.c.steps.map(function (p) { return x(p.h).toFixed(1) + "," + y(p.mid).toFixed(1); }).join("L") + '"/><circle class="' + l.cls + '" cx="' + x(e.h) + '" cy="' + y(e.mid) + '" r="4"/>'; }).join("");
    var info = lines.map(function (l) { return { n: l.name, c: l.cls, v: l.c.steps.map(function (p) { return Math.round(p.mid * 100) / 100; }) }; });
    return '<div class="nsim-key">' + lines.slice().reverse().map(function (l) { return '<span class="' + l.cls + '"><i></i>' + l.name + " <b>" + times(l.c.steps[l.c.steps.length - 1].mid) + "</b> <small>" + l.c.n + "개</small></span>"; }).join("") + '</div><div class="nsim-plot" data-nsim-width="' + W + '" data-nsim-far="' + far + '" data-nsim-plot="' + esc(JSON.stringify(info)) + '"><svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="발견한 뒤 ' + span_(far) + ' 동안 조회수가 몇 배가 됐는지. ' + esc(lines.map(function (l) { return l.name + " " + times(l.c.steps[l.c.steps.length - 1].mid); }).join(", ")) + '">' + grid + band + lead + paths + '<line class="hair" y1="' + T + '" y2="' + (H - B) + '" visibility="hidden"/></svg><div class="nsim-tip" hidden></div></div>' +
      (far < END ? '<p class="nsim-note">아직 ' + span_(far) + '까지만 잰 기록입니다. 하루가 지나면 24시간 곡선으로 바뀝니다.</p>' : "") + (mini() ? "" : '<p class="nsim-note">발견 때를 1배로 놓은 가운데 값입니다.' + (now ? " 옅은 면에는 지금 조건 영상의 절반이 들어갑니다." : "") + (now && now.c.drawn ? " 중간 측정이 없는 " + now.c.drawn + "개는 처음과 끝을 직선으로 이었습니다." : "") + "</p>" +
      '<details class="nsim-table"><summary>표로 보기</summary><table class="nx-board"><thead><tr><th scope="col">발견 뒤</th>' + lines.map(function (l) { return '<th scope="col">' + l.name + "</th>"; }).join("") + "</tr></thead><tbody>" + [0, 2, 4, 6, 8].map(function (k) { return '<tr><th scope="row">' + span_(far * k / 8) + "</th>" + lines.map(function (l) { return "<td>" + times(l.c.steps[k].mid) + "</td>"; }).join("") + "</tr>"; }).join("") + "</tbody></table></details>");
  }
  function forecast(x) {
    var r = neighbours(x, pool()); if (!r) return '<p class="nsim-note">비슷한 과거 영상이 부족해 예상 범위를 그리지 않습니다. 결과를 아는 영상이 ' + NEAR * 3 + "개 이상 쌓이면 나옵니다.</p>";
    var max = r.high * 1.05, px = function (v) { return ((v - 1) / Math.max(0.05, max - 1) * 100).toFixed(1); }, t = trust();
    return '<div class="nsim-fore"><p><b>하루 뒤 예상 ' + num(x.views * r.low) + " ~ " + num(x.views * r.high) + '회</b> <small>가운데 ' + num(x.views * r.mid) + '회, 지금 ' + num(x.views) + '회</small></p><div class="nsim-range" aria-hidden="true"><i style="left:' + px(r.low) + "%;right:" + (100 - px(r.high)) + '%"></i><b style="left:' + px(r.mid) + '%"></b></div><small>크기·속도·올린 지가 가장 비슷한 과거 영상 ' + NEAR + "개 중 80%가 이 범위였습니다." + (t ? " 확인 기간 영상으로 시험하면 " + t.n + "개 중 " + t.ok + "개가 범위 안에 들어왔습니다." : " 이 범위가 얼마나 맞는지는 아직 확인하지 못했습니다.") + "</small></div>";
  }

  /* ---------- screen: the frame is drawn once so a handle is never replaced while it is being dragged ---------- */
  function choice(key, title, list) { return '<label class="nsim-pick"><span>' + title + '</span><select data-nsim-rule="' + key + '">' + list.map(function (o) { return '<option value="' + esc(o[0]) + '"' + (S.draft.rule[key] === o[0] ? " selected" : "") + ">" + esc(o[1]) + "</option>"; }).join("") + "</select></label>"; }
  /* 2027-01-02: 분야·나라를 여러 개 고를 수 있는 체크 목록. 아무것도 안 고르거나 전부 고르면 전체.
     칩은 다른 필터와 같은 플로팅 팝오버(칩 바로 아래)로 이 목록을 연다. */
  function multi(key, title) { return '<button type="button" class="nsim-chip nsim-chip-multi" data-nsim-chip="' + key + '" data-nsim-multi-chip="' + key + '" aria-expanded="false" aria-controls="nsim-filter-pop"><span>' + title + '</span><b data-nsim-multi-label></b></button>'; }
  function multiPanel(key) {
    var d = S.data[S.src] || { cats: [], codes: [] }, title = key === "cat" ? "분야" : "나라", items = key === "cat" ? d.cats.map(function (c) { return [c, c]; }) : d.codes.map(function (c) { return [c, nm(c)]; });
    var picked = S.draft.rule[key] || [], all = !picked.length || picked.length === items.length;
    return '<div class="nsim-multi" data-nsim-multi="' + key + '"><p class="nsim-pop-title"><b>' + title + '</b><span data-nsim-multi-state>' + (all ? "전체" : picked.length + "개 선택") + '</span></p><div class="nsim-multi-actions"><button type="button" data-nsim-multi-all="' + key + '">전체 선택</button><button type="button" data-nsim-multi-none="' + key + '">전체 해제</button></div><div class="nsim-multi-list">' + items.map(function (o) { return '<label class="nsim-multi-opt"><input type="checkbox" data-nsim-multi-opt="' + key + '" value="' + esc(o[0]) + '"' + (picked.indexOf(o[0]) >= 0 ? " checked" : "") + "> " + esc(o[1]) + "</label>"; }).join("") + "</div></div>";
  }
  function popHtml(key) { return !key ? "" : '<div class="nsim-pop-in">' + (dim(key) ? range(dim(key)) : ONES[key] ? one(key) : multiPanel(key)) + "</div>"; }
  function range(d) {
    var top = d.edges.length - 1, v = S.draft.rule[d.key], input = function (side, name) { return '<input type="range" min="0" max="' + top + '" step="1" value="' + v[side] + '" data-nsim-dim="' + d.key + '" data-nsim-side="' + side + '" aria-label="' + d.title + " " + name + '">'; };
    return '<div class="nsim-dim" data-nsim-box="' + d.key + '"><p><b>' + d.title + '</b><span data-nsim-span></span></p><div data-nsim-bars></div><div class="nsim-two"><s></s>' + input(0, "최소") + input(1, "최대") + '</div><div class="nsim-ends" aria-hidden="true">' + d.ends.map(function (e) { return "<span>" + e + "</span>"; }).join("") + "</div></div>";
  }
  function one(key) { var o = ONES[key]; return '<div class="nsim-dim"><p><b>' + o[0] + '</b><span data-nsim-' + key + '-text></span></p><input class="nsim-one" type="range" min="' + o[1] + '" max="' + o[2] + '" step="' + o[3] + '" value="' + S.draft[key] + '" data-nsim-one="' + key + '" aria-label="' + o[0] + '"></div>'; }
  function tile(title, value, note) { return "<div><dt>" + title + "</dt><dd>" + value + "</dd><small>" + note + "</small></div>"; }
  function head() {
    var d = S.data[S.src];
    return '<div class="nsim-head"><h2>시뮬레이션</h2><div class="nsim-seg" role="group" aria-label="기록">' + SOURCES.map(function (o) { return '<button type="button" data-nsim-src="' + o[0] + '" aria-pressed="' + (S.src === o[0]) + '">' + o[1] + "</button>"; }).join("") + "</div>" + (d ? '<p class="nsim-note">영상 ' + d.every.length.toLocaleString("ko-KR") + "개 · " + (S.goal === "chart" ? "이틀이 지나 결과를 아는 영상 " : "하루 뒤 결과를 아는 영상 ") + d.known.toLocaleString("ko-KR") + "개" + (S.src === "rising" ? " · 차트에 오른 영상 " + d.entered + "개" : "") + " · " + clock(d.last) + " 기준" + (S.src === "chart" ? " · 차트에 남은 영상만 측정돼 실제보다 좋게 보입니다" : "") + '</p><span class="nsim-undo"><button type="button" class="nsim-link" data-nsim-clear>조건 지우기</button><button type="button" class="nsim-link" data-nsim-pin>고정해 비교</button></span>' : "") + "</div>";
  }
  function frame() {
    var d = S.data[S.src], chip = function (key, title) { var m = dim(key); return '<button type="button" class="nsim-chip' + (m ? " is-range" : "") + '" data-nsim-chip="' + key + '" aria-expanded="false" aria-controls="nsim-filter-pop"><span>' + title + "</span><b></b>" + (m ? miniHtml(m) : "") + "</button>"; };
    if (S.error[S.src]) return head() + '<p class="nsim-empty" role="alert">기록을 불러오지 못했습니다. <button type="button" class="nsim-btn" data-nsim-reload>다시 불러오기</button></p>';
    if (!d) return head() + '<p class="nsim-empty" role="status">기록을 불러오는 중입니다.</p>';
    if (!d.every.length) return head() + '<p class="nsim-empty">' + (S.src === "rising" ? "아직 모은 후보가 없습니다. 다음 수집부터 쌓입니다." : "아직 모은 영상이 없습니다.") + "</p>";
    return head() + '<div class="nsim-strip"><div class="nsim-chips">' + dims().map(function (m) { return chip(m.key, m.title); }).join("") + multi("cat", "분야") + multi("country", "나라") + '<label class="nsim-pick nsim-search"><span>제목 검색</span><input type="search" data-nsim-search value="' + esc(S.draft.rule.q || "") + '" placeholder="예: 체포하겠어" aria-label="영상 제목 키워드 검색"></label>' +
      chip("lead", "제작 시간") + chip("daily", "하루 개수") + '<label class="nsim-pick"><span>적중 기준</span><select data-nsim-goal>' + GOAL.filter(function (o) { return o[0] !== "chart" || S.src === "rising"; }).map(function (o) { return '<option value="' + o[0] + '"' + (S.draft.goal === o[0] ? " selected" : "") + ">" + o[1] + "</option>"; }).join("") + '</select></label></div><div class="nsim-run"><span class="nsim-pending" data-nsim-pending hidden>적용 대기</span><button type="button" class="nsim-apply" data-nsim-apply aria-label="현재 조건으로 조회"><span>조회</span><i aria-hidden="true"></i></button></div></div><div class="nsim-top"><div class="nsim-pop" id="nsim-filter-pop" data-nsim-pop hidden></div><div data-nsim-tiles></div></div>' +
      '<div class="nsim-tabs"><div role="group" aria-label="그래프">' + VIEWS.map(function (v) { return '<button type="button" data-nsim-view="' + v[0] + '">' + v[1] + "</button>"; }).join("") + '</div><span class="nsim-key"><span class="is-now"><i class="dot"></i>조건에 맞음 <b data-nsim-in></b></span><span class="is-all"><i class="dot"></i>그 밖·전체</span><span class="is-pin"><i class="ring"></i>' + (S.goal === "chart" ? "차트 진입" : "하루 뒤 적중") + "</span></span></div>" +
      '<p class="nsim-chart-empty" data-nsim-nochart hidden><b>현재 조건에 맞는 영상이 없습니다.</b><span>조건을 완화하거나 지워 주세요.</span></p>' +
      '<div class="nsim-board">' + VIEWS.slice(1).map(function (v) { return '<section class="nsim-cell is-' + v[0] + '" data-nsim-cell="' + v[0] + '"><h3>' + TITLE[v[0]] + '</h3><div data-nsim-body="' + v[0] + '"></div></section>'; }).join("") + '<section class="nsim-cell is-experts"><h3>전문가 판단</h3><div data-nsim-verdicts></div></section></div><div data-nsim-more></div><div data-nsim-now></div>';
  }
  /* ---------- five ways to look at the same videos ---------- */
  function chosen() { return S.data[S.src].every.filter(function (p) { return fits(S.rule, p); }); }
  function median(list, key) { return quantile(list.map(function (p) { return p[key]; }), 0.5); }
  function dim(key) { return DIMS.filter(function (d) { return d.key === key; })[0]; }
  function mini() { return S.view === "all"; }
  function room(key) { var c = document.querySelector('#nexus-simulation [data-nsim-body="' + key + '"]'); return Math.max(260, Math.round((c && c.clientWidth) || 380)); }
  function tall() { var c = document.querySelector("#nexus-simulation"), v = c ? parseInt(window.getComputedStyle(c).getPropertyValue("--tall"), 10) : 0; return (v || 212) + (mini() ? 20 : 170); }
  function graph(key, s) {
    var d = S.data[S.src], list = chosen(), axis = function (side) { return '<label class="nsim-pick"><span>' + (side === "x" ? "가로" : "세로") + '</span><select data-nsim-axis="' + side + '">' + dims().map(function (m) { return '<option value="' + m.key + '"' + (S[side] === m.key ? " selected" : "") + ">" + m.title + "</option>"; }).join("") + "</select></label>"; };
    if (key === "curve") return (S.pin ? '<p class="nsim-note">고정: ' + esc(describe(S.pin.rule)) + ' <button type="button" class="nsim-link" data-nsim-unpin>비교 끝내기</button></p>' : "") + (horizon() ? chart(s, empty(S.rule)) : '<p class="nsim-empty">같은 영상을 두 번 이상 재면 그려집니다. 다음 수집부터 나옵니다.</p>');
    if (key === "clock") return clockView(list);
    if (key === "flow") return flowView(d);
    if (key === "cats") return catsView();
    return '<div class="nsim-axes">' + axis("x") + axis("y") + '</div><div class="nsim-dots"><canvas data-nsim-canvas role="img" aria-label="영상 하나가 점 하나인 분포 그래프. 조건은 위의 버튼으로도 바꿀 수 있습니다."></canvas><div class="nsim-tip" hidden></div></div><p class="nsim-note" data-nsim-dot>마우스로 끌면 그 범위가 조건이 되고, 점을 누르면 영상 정보가 나옵니다.</p>';
  }
  function place(d, v) { /* 0..1 along the axis; every range between two edges has the same width */
    var e = d.edges, n = e.length - 1, i = 0; while (i < n - 1 && v >= e[i + 1]) i += 1;
    var lo = e[i], hi = e[i + 1] === INF ? lo * 20 : e[i + 1], f = lo > 0 ? Math.log(v / lo) / Math.log(hi / lo) : v / hi;
    return (i + Math.max(0, Math.min(0.97, f))) / n;
  }
  var DOTS = { list: [], box: null, drag: null };
  function dots() {
    var c = document.querySelector("#nexus-simulation [data-nsim-canvas]"); if (!c) return;
    var w = c.clientWidth, h = c.clientHeight, r = (window.devicePixelRatio || 1) * Math.max(1, c.getBoundingClientRect().width / (w || 1)), X_ = dim(S.x), Y_ = dim(S.y), css = window.getComputedStyle(c), ink = css.color, now = css.getPropertyValue("--now").trim(), pin = css.getPropertyValue("--pin").trim(); if (!w) return;
    if (c.width !== Math.round(w * r) || c.height !== Math.round(h * r)) { c.width = Math.round(w * r); c.height = Math.round(h * r); }
    var g = c.getContext("2d"), L = 52, R_ = 10, T = 10, B = 28, px = function (f) { return L + (w - L - R_) * f; }, py = function (f) { return h - B - (h - T - B) * f; };
    DOTS.box = { L: L, R: R_, T: T, B: B, w: w, h: h }; DOTS.list = [];
    g.setTransform(r, 0, 0, r, 0, 0); g.clearRect(0, 0, w, h); g.font = (parseFloat(css.getPropertyValue("--nx-fs")) < 1 ? "12px " : "13px ") + css.fontFamily;
    var vx = S.draft.rule[S.x], vy = S.draft.rule[S.y], nx = X_.edges.length - 1, ny = Y_.edges.length - 1, k;
    if (!open(X_, vx) || !open(Y_, vy)) { g.globalAlpha = 0.1; g.fillStyle = now; g.fillRect(px(vx[0] / nx), py(vy[1] / ny), px(vx[1] / nx) - px(vx[0] / nx), py(vy[0] / ny) - py(vy[1] / ny)); }
    g.strokeStyle = ink; g.fillStyle = ink; g.lineWidth = 1;
    for (k = 0; k <= nx; k += 1) { g.globalAlpha = 0.1; g.beginPath(); g.moveTo(px(k / nx), T); g.lineTo(px(k / nx), h - B); g.stroke(); g.globalAlpha = 0.72; g.textAlign = k === 0 ? "left" : k === nx ? "right" : "center"; g.fillText(X_.ends[k], px(k / nx), h - 9); }
    for (k = 0; k <= ny; k += 1) { g.globalAlpha = 0.1; g.beginPath(); g.moveTo(L, py(k / ny)); g.lineTo(w - R_, py(k / ny)); g.stroke(); g.globalAlpha = 0.72; g.textAlign = "right"; g.fillText(Y_.ends[k], L - 7, py(k / ny) + (k === ny ? 9 : 4)); }
    var inN = 0, both = [[], []];
    S.data[S.src].every.forEach(function (p, i) {
      var a = p[S.x], b = p[S.y]; if (a == null || b == null) return;
      var shake = function (d, f, n) { return d.key === "spread" ? Math.min(0.99, f + ((i * n) % 17) / 17 * 0.8 / (d.edges.length - 1)) : f; }, on = fits(S.rule, p);
      if (on) inN += 1; both[on ? 1 : 0].push({ p: p, x: px(shake(X_, place(X_, a), 7)), y: py(shake(Y_, place(Y_, b), 11)) });
    });
    [0, 1].forEach(function (on) { g.fillStyle = on ? now : ink; g.globalAlpha = on ? 0.5 : 0.16; both[on].forEach(function (q) { g.beginPath(); g.arc(q.x, q.y, on ? 2.8 : 2.2, 0, 7); g.fill(); DOTS.list.push(q); }); });
    var won = DOTS.list.filter(function (q) { return knows(q.p) && hit(q.p); }); /* many hits: thinner rings, so that the dots stay visible */
    g.globalAlpha = won.length > 150 ? 0.45 : 1; g.strokeStyle = pin; g.lineWidth = won.length > 150 ? 1 : 1.6; won.forEach(function (q) { g.beginPath(); g.arc(q.x, q.y, won.length > 150 ? 3.4 : 4.6, 0, 7); g.stroke(); });
    g.globalAlpha = 1; var mark = DOTS.list.filter(function (q) { return q.p.id === S.dot; })[0]; if (mark) { g.strokeStyle = ink; g.lineWidth = 2; g.beginPath(); g.arc(mark.x, mark.y, 7, 0, 7); g.stroke(); }
    if (DOTS.drag && DOTS.drag.moved) { var q = DOTS.drag; g.globalAlpha = 0.16; g.fillStyle = now; g.fillRect(q.x0, q.y0, q.x1 - q.x0, q.y1 - q.y0); g.globalAlpha = 1; g.strokeStyle = now; g.strokeRect(q.x0, q.y0, q.x1 - q.x0, q.y1 - q.y0); }
    var t = document.querySelector("#nexus-simulation [data-nsim-in]"); if (t) t.textContent = inN.toLocaleString("ko-KR") + "개";
  }
  function dotInfo(p) {
    var el = document.querySelector("#nexus-simulation [data-nsim-dot]"); if (!el) return;
    var now = (today(true) || []).some(function (x) { return x.id === p.id; });
    DOTS.shown = p;
    el.innerHTML = link("https://www.youtube.com/watch?v=" + p.id, p.title) + " " + origin(p.title) + " " + (p.music ? "음악 · " : "") + esc(p.cat || "분야 미확인") + " · " + esc(p.codes.slice(0, 3).map(nm).join("·") + (p.codes.length > 3 ? " 외 " + (p.codes.length - 3) + "개국" : "")) + " · 발견 때 " + num(p.views) + "회, 시간당 " + num(p.speed) + "회" + (p.later != null ? " → 하루 뒤 " + num(p.later) + "회" : "") + (now ? ' <button type="button" class="nsim-link" data-nsim-add="' + esc(p.id) + '">' + (S.sel[p.id] ? "선택 취소" : "의뢰할 영상으로 선택") + "</button>" : "");
  }
  function near(c, e) { var b = c.getBoundingClientRect(), z = c.clientWidth / (b.width || 1), x = (e.clientX - b.left) * z, y = (e.clientY - b.top) * z, best = null, d = e.pointerType === "touch" ? 400 : 144; DOTS.list.forEach(function (q) { var k = (q.x - x) * (q.x - x) + (q.y - y) * (q.y - y); if (k <= d) { d = k; best = q; } }); return { x: x, y: y, q: best }; }
  /* when were the charting videos uploaded (Korean time), by field */
  function clockView(list) {
    var by = {}; list.forEach(function (p) { if (!p.cat) return; var h = Math.floor(new Date(p.pub + 9 * 3600000).getUTCHours() / 3), o = by[p.cat] = by[p.cat] || { n: 0, h: [0, 0, 0, 0, 0, 0, 0, 0] }; o.n += 1; o.h[h] += 1; });
    var rows = Object.keys(by).map(function (c) { return [c, by[c]]; }).filter(function (r) { return r[1].n >= 20; }).sort(function (a, b) { return b[1].n - a[1].n; }).slice(0, mini() ? 6 : 9);
    if (!rows.length) return '<p class="nsim-empty">조건에 맞는 영상이 분야마다 20개는 있어야 합니다.</p>';
    var total = { n: 0, h: [0, 0, 0, 0, 0, 0, 0, 0] }; rows.forEach(function (r) { total.n += r[1].n; r[1].h.forEach(function (v, k) { total.h[k] += v; }); }); rows.unshift(["모든 분야", total]);
    var top = 0; rows.forEach(function (r) { r[1].h.forEach(function (v) { top = Math.max(top, v / r[1].n); }); });
    return '<div class="nsim-scroll"><table class="nsim-heat"><thead><tr><th scope="col">분야</th>' + [0, 3, 6, 9, 12, 15, 18, 21].map(function (h) { return '<th scope="col">' + h + (mini() ? "시" : "~" + (h + 3) + "시") + "</th>"; }).join("") + '<th scope="col">영상</th></tr></thead><tbody>' + rows.map(function (r) { var most = Math.max.apply(null, r[1].h); return '<tr><th scope="row">' + esc(r[0]) + "</th>" + r[1].h.map(function (v, k) { var f = v / r[1].n; return '<td class="' + (v === most ? "is-top" : "") + '" style="--p:' + Math.round(f / top * 78) + '%" title="' + esc(r[0] + " " + k * 3 + "~" + (k * 3 + 3) + "시: " + v + "개") + '">' + pct(f) + "</td>"; }).join("") + "<td>" + r[1].n.toLocaleString("ko-KR") + "</td></tr>"; }).join("") + '</tbody></table></div>' + (mini() ? "" : '<p class="nsim-note">' + (S.src === "rising" ? "후보 영상이" : "차트에 오른 영상이") + ' 올라온 시각(한국 시간)입니다. 굵은 칸이 그 분야에서 가장 많은 시간대입니다. 원래 많이 올리는 시각일 수도 있어, 이 시각에 올리면 뜬다는 뜻은 아닙니다.</p>');
  }
  /* how many new videos each collection found, and how many of them fit */
  function flowView(d) {
    var by = {}; d.points.forEach(function (p) { if (p.first) return; var k = Math.floor(p.at / 3600000) * 3600000, o = by[k] = by[k] || { n: 0, on: 0 }; o.n += 1; if (fits(S.rule, p)) o.on += 1; });
    var runs = Object.keys(by).map(Number).sort(function (a, b) { return a - b; }).slice(-Math.max(6, Math.floor(W / 34))); if (!runs.length) return '<p class="nsim-empty">두 번째 수집부터 나옵니다.</p>';
    var W = room("flow"), H = tall(), L = 38, B = 44, T = 22, top = Math.max.apply(null, runs.map(function (k) { return by[k].n; })), slot = (W - L - 8) / Math.max(mini() ? 4 : 6, runs.length), bw = Math.min(70, slot * 0.7), y = function (v) { return H - B - (H - T - B) * v / top; }, skip = Math.ceil(runs.length / Math.max(3, Math.floor(W / 64)));
    return '<div class="nsim-plot"><svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="수집할 때마다 새로 발견한 영상 수">' + [0, 0.5, 1].map(function (f) { var v = Math.round(top * f); return '<line class="g" x1="' + L + '" x2="' + (W - 8) + '" y1="' + y(v) + '" y2="' + y(v) + '"/><text x="' + (L - 6) + '" y="' + (y(v) + 4) + '" text-anchor="end">' + v + "</text>"; }).join("") + runs.map(function (k, i) {
      var o = by[k], x = L + slot * i + (slot - bw) / 2; return "<g><title>" + clock(k) + " · 새 영상 " + o.n + "개, 조건에 맞음 " + o.on + '개</title><rect class="rest" x="' + x + '" width="' + bw + '" y="' + y(o.n) + '" height="' + Math.max(0, y(o.on) - y(o.n)) + '"/><rect class="on" x="' + x + '" width="' + bw + '" y="' + y(o.on) + '" height="' + (H - B - y(o.on)) + '"/>' + (i % skip === 0 ? '<text x="' + (x + bw / 2) + '" y="' + (H - B + 17) + '" text-anchor="middle">' + clock(k).replace(" ", '</text><text x="' + (x + bw / 2) + '" y="' + (H - B + 33) + '" text-anchor="middle">') + "</text>" : "") + (runs.length <= 14 ? '<text class="leadt" x="' + (x + bw / 2) + '" y="' + (y(o.n) - 5) + '" text-anchor="middle">' + o.n + "</text>" : "") + "</g>";
    }).join("") + '</svg></div>' + (mini() ? "" : '<p class="nsim-note">수집할 때마다 새로 발견한 영상 수입니다. 수집 간격이 길수록 많아지고, 처음 모은 것은 언제 떴는지 몰라 뺐습니다.</p>');
  }
  function catsView() {
    var d = S.data[S.src], r = copy(S.rule); r.cat = []; r.q = ""; var by = {}; d.every.forEach(function (p) { if (p.cat && fits(r, p)) (by[p.cat] = by[p.cat] || []).push(p); });
    var rows = Object.keys(by).map(function (c) { var t = tally(by[c]); return { c: c, n: by[c].length, speed: median(by[c], "speed"), wide: by[c].filter(function (p) { return p.spread >= 2; }).length / by[c].length, t: t }; }).filter(function (x) { return x.n >= 5; }).sort(function (a, b) { return b.speed - a.speed; }).slice(0, 14), top = rows.length ? rows[0].speed : 1;
    if (mini()) {
      var all = {}; d.every.forEach(function (p) { if (p.cat) (all[p.cat] = all[p.cat] || []).push(p.speed); });
      var keep = Object.keys(all).sort(function (a, b) { return all[b].length - all[a].length; }).slice(0, 8).map(function (c) { return { c: c, all: quantile(all[c], 0.5), now: by[c] && by[c].length >= 5 ? median(by[c], "speed") : null, n: (by[c] || []).length }; }), most = Math.max.apply(null, [1].concat(keep.map(function (x) { return Math.max(x.all, x.now || 0); })));
      return '<table class="nsim-rank is-mini"><tbody>' + keep.map(function (x) { return '<tr class="' + (S.draft.rule.cat.indexOf(x.c) >= 0 ? "is-on" : "") + '"><th scope="row"><button type="button" data-nsim-cat="' + esc(x.c) + '" aria-pressed="' + (S.draft.rule.cat.indexOf(x.c) >= 0) + '">' + esc(x.c) + '</button></th><td title="' + esc(x.c + " 시간당 조회수 가운데 값: 조건 " + (x.now == null ? "영상 부족" : num(x.now)) + ", 전체 " + num(x.all)) + '"><i style="width:' + ((x.now || 0) / most * 100).toFixed(0) + '%"></i><u style="left:' + (x.all / most * 100).toFixed(0) + '%"></u></td><td>' + (x.now == null ? "—" : num(x.now)) + "</td></tr>"; }).join("") + "</tbody></table>";
    }
    if (!rows.length) return '<p class="nsim-empty">조건에 맞는 영상이 너무 적습니다.</p>';
    return '<div class="nsim-scroll"><table class="nsim-rank"><thead><tr><th scope="col">분야</th><th scope="col">시간당 조회수(가운데 값)</th><th scope="col">영상</th><th scope="col">2개국 이상</th><th scope="col">하루 뒤 적중</th></tr></thead><tbody>' + rows.map(function (x) { return '<tr class="' + (S.draft.rule.cat.indexOf(x.c) >= 0 ? "is-on" : "") + '"><th scope="row"><button type="button" data-nsim-cat="' + esc(x.c) + '" aria-pressed="' + (S.draft.rule.cat.indexOf(x.c) >= 0) + '">' + esc(x.c) + '</button></th><td><i style="width:' + Math.max(1, x.speed / top * 62).toFixed(0) + '%"></i>' + num(x.speed) + "</td><td>" + x.n.toLocaleString("ko-KR") + "</td><td>" + pct(x.wide) + "</td><td>" + (x.t.known >= BIN_MIN ? pct(x.t.rate) : "결과 부족") + "</td></tr>"; }).join("") + '</tbody></table></div><p class="nsim-note">분야 이름을 누르면 조건에 들어갑니다. 영상이 적은 분야의 값은 쉽게 흔들립니다.</p>';
  }
  function tiles(s) {
    var d = S.data[S.src], left = remaining(s.list, S.lead), top = daily(s.list, S.daily), base = daily(d.points, S.daily), fit = chosen().length;
    return '<dl class="nsim-kpi">' + tile("조건에 맞는 영상", fit.toLocaleString("ko-KR") + "개", "전체의 " + pct(fit / Math.max(1, d.every.length))) + (!d.known ? "" : tile(S.goal === "chart" ? "차트 진입" : "하루 뒤 적중", pct(s.mine.rate), s.mine.known ? s.mine.known + "개 중 " + s.mine.hit + "개 · 아무거나 " + pct(s.all.rate) : "아직 결과 없음") + tile(d.mix ? "확인용 1/3 적중" : "확인 기간 적중", pct(s.check.rate), s.check.known ? s.check.known + "개 · 아무거나 " + pct(s.allCheck.rate) : "아직 결과 없음") + tile("하루 " + S.daily + "개만", pct(top.rate), top.known ? top.known + "개 중 " + top.hit + "개 · 조건 없이 " + pct(base.rate) : "아직 결과 없음")) + "</dl>" + (!d.known ? '<p class="nsim-note">' + (S.goal === "chart" ? "후보를 모은 지 이틀이 지나야 차트에 올랐는지 셀 수 있습니다." : "적중률은 하루 뒤 다시 잰 다음부터 나옵니다.") + "</p>" : "") + (d.known && s.mine.all > s.mine.known && s.mine.known ? '<p class="nsim-note">결과를 모르는 ' + (s.mine.all - s.mine.known) + "개를 모두 실패로 보면 적중은 " + pct(s.mine.hit / s.mine.all) + "입니다.</p>" : "");
  }
  function more(s) {
    var d = S.data[S.src], tips = d.known ? suggestions(s) : [];
    var narrow = tips.length ? '<section><h3>더 좁히면</h3><div class="nsim-tips">' + tips.map(function (x) { return '<button type="button" data-nsim-tip="' + esc(x.key) + '" data-nsim-value="' + esc(JSON.stringify(x.value)) + '"><b>' + esc(x.text) + "</b><small>적중 " + pct(x.t.rate) + " · " + x.t.known + "개</small></button>"; }).join("") + "</div></section>" : "";
    var trail = S.trail.length ? '<details class="nsim-more"><summary>좁혀 온 과정 ' + S.trail.length + '단계</summary><ol class="nsim-trail">' + S.trail.map(function (r, k) { return '<li><button type="button" data-nsim-back="' + k + '"><span>' + esc(describe(r.rule)) + "</span><small>" + esc(label(GOAL, r.goal)) + " · " + r.known + "개 중 적중 " + pct(r.rate) + " · 확인 기간 " + pct(r.check) + "</small></button></li>"; }).join("") + "</ol></details>" : "";
    var past = s.list.filter(function (p) { return p.later != null && knows(p); }).sort(function (a, b) { return b.later - b.views - (a.later - a.views); }).slice(0, 8);
    var pastHtml = past.length ? '<details class="nsim-more"><summary>이 조건으로 골랐을 과거 영상</summary><ol class="nsim-list">' + past.map(function (p) { return '<li>' + link("https://www.youtube.com/watch?v=" + p.id, p.title) + "<small>" + (p.music ? '<em class="nsim-badge">음악</em>' : "") + esc(p.cat || "분야 미확인") + " · " + clock(p.at) + " 발견 · " + num(p.views) + " → " + num(p.later) + "</small><b class=\"" + (hit(p) ? "is-hit" : "") + '">' + (hit(p) ? "적중" : "아님") + "</b></li>"; }).join("") + "</ol></details>" : "";
    var board = d.known ? X().board(S.goal) : "", folds = trail + pastHtml + (board ? '<details class="nsim-more"><summary>영상별 전문가 성적</summary>' + board + "</details>" : "");
    return narrow + (folds ? '<div class="nsim-folds">' + folds + "</div>" : "");
  }
  function nowView() {
    var t = today(), n = Object.keys(S.sel).length; if (t) ask(t.slice(0, 20).map(function (x) { return x.title; }));
    return '<section class="nsim-now"><h3>' + (S.src === "rising" ? "아직 차트에 없는, 이 조건에 맞는 후보" : "지금 이 조건에 맞는 영상") + (t ? " " + t.length + "개" : "") + '</h3><div class="nsim-panel"' + (S.src === "rising" ? " hidden" : "") + '><span>영상별 전문가 의견</span><div class="nsim-seg" role="group" aria-label="영상별 전문가 의견">' + PANEL.map(function (o) { return '<button type="button" data-nsim-panel="' + o[0] + '" aria-pressed="' + (S.panel === o[0]) + '">' + o[1] + "</button>"; }).join("") + "</div></div>" +
      (!t ? '<p class="nsim-empty">지도 자료를 불러오는 중입니다.</p>' : t.length ? '<ol class="nsim-list is-pick">' + t.slice(0, 20).map(function (x) { var on = S.open === x.id; return '<li><label><input type="checkbox" data-nsim-pick="' + esc(x.id) + '"' + (S.sel[x.id] ? " checked" : "") + ' aria-label="' + esc(ko(x.title) || x.title) + ' 선택"></label><img src="https://i.ytimg.com/vi/' + esc(x.id) + '/mqdefault.jpg" alt="" loading="lazy" width="80" height="45"><span>' + link(x.url, x.title) + origin(x.title) + "<small>" + (x.music ? '<em class="nsim-badge">음악</em> ' : "") + esc(x.cat || "분야 미확인") + " · " + esc(x.codes.slice(0, 3).map(nm).join("·") + (x.codes.length > 3 ? " 외 " + (x.codes.length - 3) + "개국" : "")) + " · 올린 지 " + hours(x.age) + '</small><button type="button" class="nx-open" data-nsim-open="' + esc(x.id) + '" aria-expanded="' + on + '">' + (X().badges(x.id) || "예상 범위 보기") + "</button></span><b>" + num(x.speed) + "<small>시간당 평균</small></b>" + (on ? '<div class="nsim-openbox">' + forecast(x) + X().details(x.id) + "</div>" : "") + "</li>"; }).join("") + "</ol>" + (t.length > 20 ? '<p class="nsim-note">빠른 순서로 20개입니다.</p>' : "") : '<p class="nsim-empty">지금은 맞는 영상이 없습니다.</p>') +
      '<div class="nsim-acts">' + [["auto", (n ? n + "개 " : "") + "쇼츠 자동 제작"], ["video", "쇼츠 직접 제작"], ["blog", "블로그 직접 쓰기"]].map(function (o, k) { return '<button type="button" class="nsim-btn' + (k ? "" : " is-main") + '" data-nsim-make="' + o[0] + '"' + (n ? "" : " disabled") + ">" + o[1] + "</button>"; }).join("") + '</div><p class="nsim-note">게시는 완성본을 보고 최종 승인한 뒤에만 진행됩니다.</p></section>';
  }
  /* titles in the reader's language, through the page's own translation setting; the original stays beside it */
  function ko(t) { var n = window.NexusContentTranslate; return (n && n.text && n.text(t)) || ""; }
  function ask(list, first) { var n = window.NexusContentTranslate; if (n && n.want) n.want(list, first); }
  function link(url, t) { var k = ko(t); return '<a href="' + esc(url) + '" target="_blank" rel="noopener noreferrer"' + (k ? ' title="' + esc(t) + '"' : "") + ">" + esc(k || t) + "</a>"; }
  function origin(t) { return ko(t) ? '<small class="nsim-orig">' + esc(t) + "</small>" : ""; }
  function pane() { return document.querySelector('[data-ngi-pane="sim"]'); }
  function swap(el, html) {
    if (!el || el.__html === html) return;
    var a = document.activeElement, keep = a && el.contains(a) ? Array.prototype.filter.call(a.attributes, function (x) { return x.name.indexOf("data-nsim") === 0; }).map(function (x) { return "[" + x.name + '="' + String(x.value).replace(/["\\]/g, "\\$&") + '"]'; }).join("") : "";
    var plain = function (x) { return x.textContent.replace(/\d+/g, ""); }, opened = Array.prototype.map.call(el.querySelectorAll("details[open]>summary"), plain);
    el.__html = html; el.innerHTML = html;
    Array.prototype.forEach.call(el.querySelectorAll("details>summary"), function (x) { if (opened.indexOf(plain(x)) >= 0) x.parentNode.open = true; });
    if (keep) { var again = el.querySelector(keep); if (again) again.focus({ preventScroll: true }); }
  }
  function paint() {
    /* 2027-01-02: follows S.draft only. The filter controls move; results (tables, graphs, KPI) stay as applied. */
    CALLS.paint += 1;
    var h = document.getElementById("nexus-simulation"); if (!h) return;
    var r = S.draft.rule;
    Array.prototype.forEach.call(h.querySelectorAll("[data-nsim-chip]"), function (b) {
      var k = b.getAttribute("data-nsim-chip"), m = dim(k), on = S.chip === k, text, set = null;
      if (m) { text = span(m, r[k]); set = !open(m, r[k]); }
      else if (ONES[k]) { text = k === "lead" ? (S.draft.lead ? S.draft.lead + "시간" : "바로") : S.draft.daily + "개"; set = k === "lead" ? S.draft.lead !== 12 : S.draft.daily !== 3; }
      else { var pk = r[k] || [], pool = k === "cat" ? (S.data[S.src] || { cats: [] }).cats : (S.data[S.src] || { codes: [] }).codes, all = !pk.length || pk.length === pool.length; text = all ? "전체" : pk.length === 1 ? (k === "country" ? nm(pk[0]) : pk[0]) : pk.length + "개 선택"; set = !all; }
      var lab = b.querySelector("b"); if (lab) lab.textContent = text;
      b.classList.toggle("is-set", !!set); b.classList.toggle("is-open", on); b.setAttribute("aria-expanded", String(on));
      if (m) paintMini(b, m, r[k], !!set);
    });
    var search = h.querySelector("[data-nsim-search]"); if (search && document.activeElement !== search && search.value !== (r.q || "")) search.value = r.q || "";
    var goal = h.querySelector("[data-nsim-goal]"); if (goal && goal.value !== S.draft.goal) goal.value = S.draft.goal;
    Array.prototype.forEach.call(h.querySelectorAll(".nsim-strip select[data-nsim-rule]"), function (x) { x.parentNode.classList.toggle("is-set", !!x.value); });
    var pop = h.querySelector("[data-nsim-pop]"), m = dim(S.chip), box = m && pop && pop.querySelector("[data-nsim-box]");
    if (box) {
      var v = r[m.key], top = m.edges.length - 1, line = box.querySelector(".nsim-two s"); box.querySelector("[data-nsim-span]").textContent = span(m, v); line.style.left = v[0] / top * 100 + "%"; line.style.right = 100 - v[1] / top * 100 + "%";
      Array.prototype.forEach.call(box.querySelectorAll("input[data-nsim-dim]"), function (i) { var side = Number(i.getAttribute("data-nsim-side")); if (Number(i.value) !== v[side]) i.value = v[side]; i.setAttribute("aria-valuetext", m.ends[v[side]]); });
      Array.prototype.forEach.call(box.querySelectorAll(".nsim-bars > span"), function (s, i) { s.classList.toggle("is-on", i >= v[0] && i < v[1]); });
    }
    var t = pop && pop.querySelector("[data-nsim-lead-text],[data-nsim-daily-text]"); if (t) t.textContent = S.chip === "lead" ? (S.draft.lead ? S.draft.lead + "시간" : "바로 게시") : S.draft.daily + "개";
    var mbox = pop && pop.querySelector("[data-nsim-multi]");
    if (mbox) {
      var mkey = mbox.getAttribute("data-nsim-multi"), mpicked = r[mkey] || [], mopts = mbox.querySelectorAll("input[data-nsim-multi-opt]");
      Array.prototype.forEach.call(mopts, function (x) { x.checked = mpicked.indexOf(x.value) >= 0; });
      var mstate = mbox.querySelector("[data-nsim-multi-state]"); if (mstate) mstate.textContent = !mpicked.length || mpicked.length === mopts.length ? "전체" : mpicked.length + "개 선택";
    }
    Array.prototype.forEach.call(h.querySelectorAll("[data-nsim-cat]"), function (b) { var on = (r.cat || []).indexOf(b.getAttribute("data-nsim-cat")) >= 0; b.setAttribute("aria-pressed", String(on)); var tr = b.closest ? b.closest("tr") : null; if (tr) tr.classList.toggle("is-on", on); });
    var bad = dirty(), ap = h.querySelector("[data-nsim-apply]"), hint = h.querySelector("[data-nsim-pending]");
    if (ap) { ap.classList.toggle("is-dirty", bad); ap.setAttribute("aria-label", bad ? "적용 대기 중인 조건으로 조회" : "현재 조건으로 조회"); }
    if (hint) hint.hidden = !bad;
    if (pop) pop.hidden = !S.chip;
    if (S.chip) place();
    dots();
  }
  function showChip() {
    /* opening a chip only shows its handle panel for the draft; results are not recomputed */
    var h = document.getElementById("nexus-simulation"); if (!h) return;
    var pop = h.querySelector("[data-nsim-pop]"); if (!pop) return;
    if (!S.chip) { pop.hidden = true; paint(); return; }
    pop.__chip = S.chip; pop.innerHTML = popHtml(S.chip); pop.hidden = false;
    pop.classList.toggle("is-multi", S.chip === "cat" || S.chip === "country");
    var m = dim(S.chip), box = m && pop.querySelector("[data-nsim-box]");
    if (box) swap(box.querySelector("[data-nsim-bars]"), bars(m, S.base || 0));
    paint();
  }
  function closeChip(focus) {
    /* 2027-01-02: hide the floating filter popover (same chip again, outside click, Esc or [조회]) */
    if (!S.chip) return;
    var key = S.chip, h = document.getElementById("nexus-simulation"); S.chip = "";
    if (!h) return;
    var pop = h.querySelector("[data-nsim-pop]"); if (pop) { pop.hidden = true; pop.__chip = null; pop.innerHTML = ""; pop.classList.remove("is-above"); pop.classList.remove("is-multi"); }
    paint();
    if (focus) { var btn = h.querySelector('[data-nsim-chip="' + key + '"]'); if (btn && btn.focus) btn.focus({ preventScroll: true }); }
  }
  function place() {
    /* 2027-01-02: float the filter card right under the chip that was clicked; nudge it left when it would leave the screen */
    var h = document.getElementById("nexus-simulation"); if (!h) return;
    var pop = h.querySelector("[data-nsim-pop]"); if (!pop || !S.chip) return;
    var btn = h.querySelector('[data-nsim-chip="' + S.chip + '"]'); if (!btn || !btn.getBoundingClientRect) return;
    var r = btn.getBoundingClientRect(), de = document.documentElement || {}, vw = de.clientWidth || window.innerWidth || 0, vh = window.innerHeight || de.clientHeight || 0; if (!vw || !vh) return;
    var pad = 8, gap = 6, mobile = vw <= 640, w = pop.offsetWidth || (S.chip === "cat" || S.chip === "country" ? 300 : 360), hgt = pop.offsetHeight || 0;
    if (r.bottom < 0 || r.top > vh) { closeChip(false); return; } /* the chip scrolled out of sight: the card goes with it */
    if (mobile) w = Math.min(w, vw - pad * 2);
    var left = mobile ? pad : Math.max(pad, Math.min(r.left, vw - pad - w)), top = r.bottom + gap, above = false;
    pop.classList.remove("is-above");
    if (top + hgt > vh - pad && r.top - gap - hgt >= pad) { top = r.top - gap - hgt; above = true; pop.classList.add("is-above"); }
    if (!above && top + hgt > vh - pad) top = Math.max(pad, vh - pad - hgt);
    pop.style.left = Math.round(left) + "px"; pop.style.top = Math.round(top) + "px";
    if (mobile) pop.style.width = Math.round(vw - pad * 2) + "px"; else pop.style.width = "";
    var arrow = Math.round(Math.max(16, Math.min(w - 16, r.left + r.width / 2 - left)));
    if (pop.style.setProperty) pop.style.setProperty("--arrow", arrow + "px"); else pop.style["--arrow"] = arrow + "px";
  }
  function render(again) {
    CALLS.render += 1;
    var p = pane(); if (!p || p.hidden) return; var h = p.querySelector("#nexus-simulation");
    if (!h) { h = document.createElement("div"); h.id = "nexus-simulation"; p.appendChild(h); again = true; }
    var d = S.data[S.src], mark = S.src + (S.error[S.src] ? "!" : d ? d.last + ":" + d.every.length : "");
    if (again || h.__mark !== mark) { h.__mark = mark; h.innerHTML = frame(); }
    if (!d || S.error[S.src] || !d.every.length) { paint(); return; }
    if (S.chip && (dim(S.chip) ? dims().indexOf(dim(S.chip)) < 0 : !ONES[S.chip] && S.chip !== "cat" && S.chip !== "country")) S.chip = "";
    var s = score(S.rule), pop = h.querySelector("[data-nsim-pop]");
    S.base = s.allTune.rate;
    if (pop.__chip !== S.chip) { pop.__chip = S.chip; pop.innerHTML = popHtml(S.chip); pop.classList.toggle("is-multi", S.chip === "cat" || S.chip === "country"); }
    var m = dim(S.chip), box = m && pop.querySelector("[data-nsim-box]");
    if (box) swap(box.querySelector("[data-nsim-bars]"), bars(m, S.base));
    Array.prototype.forEach.call(h.querySelectorAll(".nsim-tabs button"), function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-nsim-view") === S.view)); });
    /* a very wide screen has room beside the handles: the experts move there and every graph stays in view */
    var judges = h.querySelector(".is-experts"), home = h.querySelector(window.matchMedia("(min-width:2200px)").matches ? ".nsim-top" : ".nsim-board"); if (judges.parentNode !== home) home.appendChild(judges);
    /* 2027-01-02: when no video fits the applied condition, the charts below stay empty instead of drawing the whole dataset */
    var none = !s.list.length, noChart = h.querySelector("[data-nsim-nochart]"); h.classList.toggle("is-nomatch", none); if (noChart) noChart.hidden = !none; judges.hidden = none;
    h.querySelector(".nsim-board").classList.toggle("is-all", mini() && !none);
    Array.prototype.forEach.call(h.querySelectorAll("[data-nsim-cell]"), function (c) { var k = c.getAttribute("data-nsim-cell"); c.hidden = none || (!mini() && S.view !== k); if (!c.hidden) swap(c.querySelector("[data-nsim-body]"), graph(k, s)); });
    swap(h.querySelector("[data-nsim-tiles]"), tiles(s)); swap(h.querySelector("[data-nsim-verdicts]"), panel(s, empty(S.rule), today(true))); swap(h.querySelector("[data-nsim-more]"), more(s)); swap(h.querySelector("[data-nsim-now]"), nowView()); paint();
  }
  var queued = 0, painting = 0;
  function soon() { if (queued) return; queued = window.requestAnimationFrame(function () { queued = 0; render(); }); }
  function paintSoon() { if (painting) return; painting = window.requestAnimationFrame(function () { painting = 0; paint(); }); }

  /* ---------- actions ---------- */
  function settle(before, goal) { /* one finished move: remember where we were and count it as a try */
    var d = S.data[S.src];
    if (d && d.known) {
      var text = describe(S.rule) + S.goal, key = period(), list = S.tried[key] || [];
      if (!empty(S.rule) && list.indexOf(text) < 0) { var keep = {}; Object.keys(S.tried).slice(-3).forEach(function (k) { keep[k] = S.tried[k]; }); keep[key] = list.concat(text).slice(-600); S.tried = keep; }
      if (before && describe(before) + goal !== text) { var now = S.goal; S.goal = goal; var s = score(before); S.goal = now; S.trail = S.trail.concat({ rule: before, goal: goal, known: s.mine.known, rate: s.mine.rate, check: s.check.rate }).slice(-8); }
    }
    S.sel = {}; remember(); render();
  }
  /* [조회] (or Enter in the title search): copy draft to applied, count the try, recompute and redraw once */
  function applyDraft() {
    var before = copy(S.rule), old = S.goal;
    S.rule = copy(S.draft.rule); S.goal = S.draft.goal; S.lead = S.draft.lead; S.daily = S.draft.daily;
    closeChip(false);
    settle(before, old);
  }
  /* a pick in the filter bar: only the draft and the bar move; results wait for [조회] */
  function edit(next, goal) { Object.keys(next || {}).forEach(function (k) { S.draft.rule[k] = next[k]; }); if (goal) S.draft.goal = goal; paint(); }
  function load(src) { if (S.busy[src] || S.data[src]) return; S.busy[src] = true; S.error[src] = false; document.dispatchEvent(new CustomEvent("nexus:simulation-request", { detail: { source: src } })); }
  document.addEventListener("nexus:simulation-result", function (e) {
    var d = (e && e.detail) || {}, src = d.source === "chart" || d.source === "rising" ? d.source : "wide"; S.busy[src] = false;
    if (d.ok && d.data && Array.isArray(d.data.points)) S.data[src] = read(d.data, src); else S.error[src] = true;
    render();
  });
  document.addEventListener("nexus:spread-map-result", function () { render(); });
  document.addEventListener("nexus:experts-ready", function () { render(); });
  document.addEventListener("nexus:titles-translated", function () {
    if (!pane() || pane().hidden) return; render(); if (DOTS.shown && DOTS.shown.id === S.dot) dotInfo(DOTS.shown);
    var b = document.querySelector("#nexus-simulation .nsim-dots .nsim-tip:not([hidden]) b"); if (b && ko(DOTS.over)) b.textContent = ko(DOTS.over).slice(0, 60);
  });
  document.addEventListener("input", function (e) {
    var t = e.target; if (!(t instanceof Element) || !t.closest("#nexus-simulation")) return;
    if (t.hasAttribute("data-nsim-dim")) {
      var k = t.getAttribute("data-nsim-dim"), side = Number(t.getAttribute("data-nsim-side")), v = S.draft.rule[k].slice(), n = Number(t.value);
      v[side] = side ? Math.max(n, v[0] + 1) : Math.min(n, v[1] - 1); t.value = v[side]; S.draft.rule[k] = v; paintSoon();
    } else if (t.hasAttribute("data-nsim-one")) { S.draft[t.getAttribute("data-nsim-one")] = Number(t.value); paintSoon(); }
    else if (t.hasAttribute("data-nsim-search")) { S.draft.rule.q = String(t.value || "").trim(); paintSoon(); }
  });
  document.addEventListener("change", function (e) {
    var t = e.target; if (!(t instanceof Element) || !t.closest("#nexus-simulation")) return;
    if (t.hasAttribute("data-nsim-dim") || t.hasAttribute("data-nsim-one")) paint();
    else if (t.hasAttribute("data-nsim-rule")) { var o = {}; o[t.getAttribute("data-nsim-rule")] = t.value; edit(o); }
    else if (t.hasAttribute("data-nsim-multi-opt")) { var mk = t.getAttribute("data-nsim-multi-opt"), mb = t.closest("[data-nsim-multi]"), mv = mb ? Array.prototype.filter.call(mb.querySelectorAll("input[data-nsim-multi-opt]"), function (x) { return x.checked; }).map(function (x) { return x.value; }) : [], mo = {}; mo[mk] = mv; edit(mo); }
    else if (t.hasAttribute("data-nsim-search")) edit({ q: String(t.value || "").trim() });
    else if (t.hasAttribute("data-nsim-goal")) { S.draft.goal = t.value; paint(); }
    else if (t.hasAttribute("data-nsim-axis")) { S[t.getAttribute("data-nsim-axis")] = t.value; render(); }
    else if (t.hasAttribute("data-nsim-pick")) { var id = t.getAttribute("data-nsim-pick"); if (t.checked) S.sel[id] = 1; else delete S.sel[id]; render(); }
  });
  /* Esc closes the open filter popover; Enter in the title search queries like [조회] (composition Enter is skipped) */
  document.addEventListener("keydown", function (e) {
    var t = e.target;
    if ((e.key === "Escape" || e.key === "Esc" || e.keyCode === 27) && S.chip) { e.preventDefault(); closeChip(true); return; }
    if (!(t instanceof Element) || !t.closest("#nexus-simulation") || !t.hasAttribute("data-nsim-search")) return;
    if (e.key !== "Enter" && e.keyCode !== 13) return;
    if (e.isComposing || e.keyCode === 229) return;
    e.preventDefault(); S.draft.rule.q = String(t.value || "").trim(); applyDraft();
  });
  /* the bars and the line under them answer too, not only the two small handles: a click takes one bar, a drag takes several */
  var sweep = null;
  function barAt(box, e) { var r = box.querySelector(".nsim-two").getBoundingClientRect(); return (e.clientX - r.left) / r.width * (dim(S.chip).edges.length - 1); }
  function sweeping(e) {
    var at = barAt(sweep.box, e), top = dim(sweep.key).edges.length - 1, n, v;
    if (sweep.side < 0) { n = Math.max(0, Math.min(top - 1, Math.floor(at))); if (n !== sweep.from) sweep.moved = true; v = [Math.min(n, sweep.from), Math.max(n, sweep.from) + 1]; }
    else { v = S.draft.rule[sweep.key].slice(); n = Math.max(0, Math.min(top, Math.round(at))); v[sweep.side] = sweep.side ? Math.max(n, v[0] + 1) : Math.min(n, v[1] - 1); }
    S.draft.rule[sweep.key] = v; paintSoon();
  }
  document.addEventListener("pointerdown", function (e) {
    var t = e.target instanceof Element && !e.button && !sweep ? e.target.closest("#nexus-simulation [data-nsim-box] .nsim-bars,#nexus-simulation [data-nsim-box] .nsim-two") : null; if (!t || e.target.closest("input")) return;
    var box = t.closest("[data-nsim-box]"), key = box.getAttribute("data-nsim-box"), v = S.draft.rule[key], at = barAt(box, e), bar = t.classList.contains("nsim-bars");
    sweep = { box: box, key: key, id: e.pointerId, before: copy(S.draft.rule), from: Math.max(0, Math.min(dim(key).edges.length - 2, Math.floor(at))), side: bar ? -1 : Math.abs(at - v[0]) <= Math.abs(at - v[1]) ? 0 : 1, moved: false };
    box.setPointerCapture(e.pointerId); e.preventDefault(); sweeping(e);
  });
  document.addEventListener("pointermove", function (e) { if (sweep && e.pointerId === sweep.id) sweeping(e); });
  document.addEventListener("pointerup", function (e) {
    if (!sweep || e.pointerId !== sweep.id) return;
    var w = sweep, old = w.before[w.key]; sweep = null;
    if (w.side < 0 && !w.moved && old[0] === w.from && old[1] === w.from + 1) S.draft.rule[w.key] = [0, dim(w.key).edges.length - 1]; /* the only chosen bar again: all of them */
    paint();
  });
  document.addEventListener("pointercancel", function (e) { if (sweep && e.pointerId === sweep.id) { S.draft.rule = sweep.before; sweep = null; paint(); } });
  function point(e) {
    var plot = e.target instanceof Element ? e.target.closest("#nexus-simulation .nsim-plot") : null;
    Array.prototype.forEach.call(document.querySelectorAll("#nexus-simulation .nsim-plot"), function (p) { if (p !== plot && p.querySelector(".nsim-tip")) { p.querySelector(".nsim-tip").hidden = true; p.querySelector(".hair").setAttribute("visibility", "hidden"); } });
    if (!plot || !plot.hasAttribute("data-nsim-plot")) return;
    var box = plot.getBoundingClientRect(), full = Number(plot.getAttribute("data-nsim-width")), wide = full - 66, px = (e.clientX - box.left) / box.width * full, k = Math.max(0, Math.min(8, Math.round((px - 50) / wide * 8))), x = 50 + wide * k / 8, hair = plot.querySelector(".hair"), tip = plot.querySelector(".nsim-tip");
    hair.setAttribute("x1", x); hair.setAttribute("x2", x); hair.setAttribute("visibility", "visible");
    tip.textContent = ""; var title = document.createElement("small"); title.textContent = k ? "발견 " + span_(Number(plot.getAttribute("data-nsim-far")) * k / 8) + " 뒤" : "발견한 때"; tip.appendChild(title);
    JSON.parse(plot.getAttribute("data-nsim-plot")).reverse().forEach(function (l) { var r = document.createElement("span"), i = document.createElement("i"), b = document.createElement("b"); r.className = l.c; b.textContent = times(l.v[k]); r.appendChild(i); r.appendChild(b); r.appendChild(document.createTextNode(" " + l.n)); tip.appendChild(r); });
    tip.hidden = false; tip.style.left = Math.min(plot.clientWidth - tip.offsetWidth - 4, Math.max(4, x / full * plot.clientWidth + (k > 5 ? -tip.offsetWidth - 10 : 10))) + "px";
  }
  document.addEventListener("pointermove", point); document.addEventListener("pointerdown", point);
  document.addEventListener("click", function (e) {
    var el = e.target instanceof Element ? e.target : null;
    /* a click anywhere outside the open card (and not on a chip) closes it */
    if (S.chip && el && !el.closest("[data-nsim-pop]") && !el.closest("#nexus-simulation [data-nsim-chip]")) closeChip(false);
    var b = el ? el.closest("#nexus-simulation button") : null; if (!b) return;
    var a = function (n) { return b.getAttribute("data-nsim-" + n); }, has = function (n) { return b.hasAttribute("data-nsim-" + n); };
    if (has("src")) { S.auto = false; S.src = a("src"); S.goal = S.src === "rising" ? "chart" : S.goal === "chart" ? "x2" : S.goal; S.rule = blank(); sync(); S.panel = ""; if (!dims().some(function (m) { return m.key === S.x; })) S.x = "age"; if (!dims().some(function (m) { return m.key === S.y; })) S.y = "speed"; S.trail = []; S.sel = {}; S.pin = null; load(S.src); render(true); }
    else if (has("reload")) { S.error[S.src] = false; load(S.src); render(true); }
    else if (has("apply")) applyDraft();
    else if (has("view")) { S.view = a("view"); remember(); render(); }
    else if (has("chip")) { var ck = a("chip"); if (S.chip === ck) closeChip(true); else { S.chip = ck; showChip(); if (dim(ck) || ONES[ck]) { var ci = document.querySelector("#nexus-simulation [data-nsim-pop] input"); if (ci) ci.focus({ preventScroll: true }); } } }
    else if (has("cat")) { var cs = S.draft.rule.cat, cAt = cs.indexOf(a("cat")); edit({ cat: cAt >= 0 ? cs.filter(function (c) { return c !== a("cat"); }) : cs.concat([a("cat")]) }); }
    else if (has("multi-all") || has("multi-none")) { var mKey = a(has("multi-all") ? "multi-all" : "multi-none"), mBox = b.closest("[data-nsim-multi]"), mOn = has("multi-all"), mAll = mBox ? Array.prototype.map.call(mBox.querySelectorAll("input[data-nsim-multi-opt]"), function (x) { return x.value; }) : [], mNext = {}; mNext[mKey] = mOn ? mAll : []; edit(mNext); }
    else if (has("add")) { if (S.sel[a("add")]) delete S.sel[a("add")]; else S.sel[a("add")] = 1; b.textContent = S.sel[a("add")] ? "선택 취소" : "의뢰할 영상으로 선택"; render(); }
    else if (has("panel")) { S.panel = a("panel"); S.sel = {}; render(); }
    else if (has("open")) { S.open = S.open === a("open") ? "" : a("open"); render(); }
    else if (has("clear")) { S.draft = snapshot(blank(), S.draft.goal, S.draft.lead, S.draft.daily); var sf = document.querySelector("#nexus-simulation [data-nsim-search]"); if (sf) sf.value = ""; applyDraft(); }
    else if (has("pin")) { S.pin = { rule: copy(S.rule) }; if (!mini()) S.view = "curve"; render(); }
    else if (has("unpin")) { S.pin = null; render(); }
    else if (has("tip")) { var o = {}; o[a("tip")] = JSON.parse(a("value")); edit(o); }
    else if (has("back")) { var k = Number(a("back")), t = S.trail[k]; S.trail = S.trail.slice(0, k); S.rule = copy(t.rule); S.goal = t.goal; sync(); S.sel = {}; remember(); render(true); }
    else if (has("make")) {
      var picked = (today() || []).filter(function (x) { return S.sel[x.id]; }); if (!picked.length) return;
      S.sel = {}; render();
      if (a("make") === "auto") {
        document.dispatchEvent(new CustomEvent("nexus:auto-make", { detail: { items: picked.map(function (x) {
          return { title: x.title.slice(0, 300), title_ko: ko(x.title).slice(0, 300), category: (x.cat || "").slice(0, 60), url: x.url, age_hours: Math.round(x.age * 10) / 10, views: Math.round(x.views || 0), rate_per_hour: Math.round(x.speed || 0), markets: S.src === "rising" ? [] : x.codes.slice(0, 5).map(nm), countries: S.src === "rising" ? 0 : x.codes.length, in_korea: x.codes.indexOf("KR") >= 0 };
        }) } }));
        return;
      }
      document.dispatchEvent(new CustomEvent("nexus:studio-queue", { detail: { items: picked.map(function (x) { return { topic: x.title, platform: "YouTube", region: x.codes[0] || "", category: x.cat || "", sourceName: "YouTube", sourceUrl: x.url, format: a("make") }; }) } }));
    }
  });
  /* the distribution graph: drag an area with a mouse or pen, tap a dot with anything */
  function canvas(e) { return e.target instanceof Element && e.target.matches("#nexus-simulation [data-nsim-canvas]") ? e.target : null; }
  document.addEventListener("pointerdown", function (e) { var c = canvas(e); if (!c || e.button) return; var n = near(c, e); DOTS.drag = { x0: n.x, y0: n.y, x1: n.x, y1: n.y, moved: false, touch: e.pointerType === "touch" }; if (!DOTS.drag.touch) { c.setPointerCapture(e.pointerId); e.preventDefault(); } });
  document.addEventListener("pointermove", function (e) {
    var c = canvas(e), tip = document.querySelector("#nexus-simulation .nsim-dots .nsim-tip"); if (!c) { if (tip) tip.hidden = true; return; }
    var n = near(c, e), q = DOTS.drag;
    if (q && !q.touch) { q.x1 = n.x; q.y1 = n.y; q.moved = q.moved || Math.abs(q.x1 - q.x0) + Math.abs(q.y1 - q.y0) > 8; tip.hidden = true; dots(); return; }
    tip.hidden = !n.q; clearTimeout(DOTS.rest); if (!n.q) return;
    var full = n.q.p.title; if (!ko(full)) DOTS.rest = setTimeout(function () { ask([full], true); }, 350); /* only where the pointer rests */
    DOTS.over = full; tip.textContent = ""; var b = document.createElement("b"); b.textContent = (ko(full) || full).slice(0, 60); tip.appendChild(b); var s = document.createElement("small"); s.textContent = (n.q.p.cat || "분야 미확인") + " · " + num(n.q.p.views) + "회 · 시간당 " + num(n.q.p.speed) + "회"; tip.appendChild(s);
    tip.style.left = Math.max(0, Math.min(c.clientWidth - tip.offsetWidth, n.q.x + 12)) + "px"; tip.style.top = (n.q.y > 70 ? n.q.y - 62 : n.q.y + 14) + "px";
  });
  document.addEventListener("pointerup", function (e) {
    var q = DOTS.drag, c = document.querySelector("#nexus-simulation [data-nsim-canvas]"); DOTS.drag = null; if (!q || !c) return;
    if (!q.moved) { var n = near(c, e).q; if (n) { S.dot = n.p.id; dots(); ask([n.p.title], true); dotInfo(n.p); } return; }
    var o = DOTS.box, cut = function (d, a, b) { var k = d.edges.length - 1, lo = Math.max(0, Math.min(k - 1, Math.round(Math.min(a, b) * k))), hi = Math.max(lo + 1, Math.min(k, Math.round(Math.max(a, b) * k))); return [lo, hi]; }, fx = function (x) { return (x - o.L) / (o.w - o.L - o.R); }, fy = function (y) { return (o.h - o.B - y) / (o.h - o.T - o.B); }, next = {};
    next[S.x] = cut(dim(S.x), fx(q.x0), fx(q.x1)); if (S.y !== S.x) next[S.y] = cut(dim(S.y), fy(q.y0), fy(q.y1));
    /* 2027-01-02: a range dragged on the scatter plot is the reader's own chart action, so it applies at once:
       draft + applied together, and the other four graphs, KPI and expert verdicts follow in one redraw. */
    edit(next); applyDraft();
  });
  document.addEventListener("pointercancel", function () { DOTS.drag = null; });
  window.addEventListener("resize", function () { if (pane() && !pane().hidden) soon(); if (S.chip) place(); });
  window.addEventListener("scroll", function () { if (S.chip) place(); }, true);
  var wait = null;
  function mount() {
    var p = pane(); if (!p || p.hidden) return;
    load("wide"); X().load(); if (!today()) { if (!S.asked) { S.asked = true; document.dispatchEvent(new CustomEvent("nexus:spread-map-request", { detail: { source: "video" } })); } }
    if (!p.querySelector("#nexus-simulation")) render();
  }
  new MutationObserver(function () { clearTimeout(wait); wait = setTimeout(mount, 120); }).observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ["hidden"] });
  mount();
  window.NexusSimulation = { _state: S, _score: score, _curve: curve, _remaining: remaining, _trust: trust, _dirty: dirty, _apply: applyDraft, _edit: edit, _paint: paint, _sync: sync, _calls: CALLS, _minibar: function (key) { return miniBars(dim(key)); }, _barData: function (key, base) { return barData(dim(key), base); } };
})();
