/* 시뮬레이션: move a range on a graph and see at once how videos picked that way did in the past,
   what each expert says about the condition, and which of today's videos fit it.
   - A point is one video at the moment it was first found; its result is the measurement about a day later.
   - The later third of the measured history is held back. Graphs under the handles and suggestions use the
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
    { key: "spread", title: "뜬 나라 수", edges: [1, 2, 3, 5, 10, INF], ends: ["1", "2", "3", "5", "10", "끝"], more: true }
  ];
  var GOAL = [["x2", "하루 뒤 2배 이상"], ["100000", "하루 새 10만 회 이상 증가"], ["500000", "하루 새 50만 회 이상 증가"]];
  /* how many standard errors a gap needs after N tries so that luck alone passes 1 time in 20 over all of them */
  var LUCK = [[1, 1.64], [2, 1.96], [3, 2.13], [5, 2.33], [10, 2.58], [20, 2.81], [50, 3.09], [100, 3.29], [500, 3.72]];
  var PANEL = [["", "모두"], ["near", "반대 없음"], ["pick", "확산·채널 모두 찬성"]];
  var ICON = { yes: "✓", no: "✕", mixed: "△", unknown: "?" }, SAY = { yes: "찬성", no: "반대", mixed: "보류", unknown: "모름" };
  function blank() { var r = { cat: "", country: "" }; DIMS.forEach(function (d) { r[d.key] = [0, d.edges.length - 1]; }); return r; }
  function copy(r) { return JSON.parse(JSON.stringify(r)); }
  function X() { return window.NexusExperts || { load: function () {}, badges: function () { return ""; }, details: function () { return ""; }, board: function () { return ""; }, result: function () { return ""; }, votes: function () { return null; } }; }
  var S = { src: "wide", rule: blank(), goal: "x2", lead: 12, daily: 3, pin: null, tried: {}, data: {}, busy: {}, error: {}, trail: [], sel: {}, auto: true, panel: "", open: "", more: false };
  try {
    var saved = JSON.parse(window.localStorage.getItem(KEY) || "null");
    if (saved && saved.rule) {
      DIMS.forEach(function (d) { var v = saved.rule[d.key], top = d.edges.length - 1; if (Array.isArray(v) && v[0] >= 0 && v[1] <= top && v[0] < v[1]) S.rule[d.key] = [v[0], v[1]]; });
      S.rule.cat = String(saved.rule.cat || ""); S.rule.country = String(saved.rule.country || "");
      if (GOAL.some(function (g) { return g[0] === saved.goal; })) S.goal = saved.goal;
      S.lead = Math.min(18, Math.max(0, Number(saved.lead) || 0)); S.daily = Math.min(10, Math.max(1, Number(saved.daily) || 3));
      if (saved.tried && typeof saved.tried === "object") S.tried = saved.tried;
    }
  } catch (e) { /* start empty */ }
  function remember() { try { window.localStorage.setItem(KEY, JSON.stringify({ rule: S.rule, goal: S.goal, lead: S.lead, daily: S.daily, tried: S.tried })); } catch (e) { /* not remembered */ } }

  function esc(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function num(v) { return v >= 1e8 ? (v / 1e8).toFixed(1) + "억" : v >= 1e4 ? (v / 1e4).toFixed(v >= 1e5 ? 0 : 1) + "만" : Math.round(v).toLocaleString("ko-KR"); }
  function hours(h) { return h < 1 ? "1시간 이내" : h >= 48 ? Math.round(h / 24) + "일" : Math.round(h) + "시간"; }
  function names() { return (window.NexusFlowMap && window.NexusFlowMap.names) || {}; }
  function nm(c) { return names()[c] || c; }
  function clock(ms) { var d = new Date(ms); return (d.getMonth() + 1) + "/" + d.getDate() + " " + String(d.getHours()).padStart(2, "0") + "시"; }
  function pct(r) { return r == null ? "—" : Math.round(r * 100) + "%"; }
  function times(v) { return v.toFixed(v >= 10 ? 0 : 1) + "배"; }
  function quantile(list, q) { if (!list.length) return null; var a = list.slice().sort(function (x, y) { return x - y; }), k = (a.length - 1) * q, f = Math.floor(k); return a[f] + (a[Math.min(a.length - 1, f + 1)] - a[f]) * (k - f); }

  /* ---------- history ---------- */
  function read(raw) {
    /* videos of the very first run were on the charts already: when they appeared is unknown, so they are not "found" */
    var start = Date.parse(raw.first_run), cats = raw.categories || {}, pts = (raw.points || []).map(function (p) {
      var at = Date.parse(p[5]), age = Math.max(0, (at - Date.parse(p[4])) / 3600000), codes = p[7] || [], path = [[0, p[6]]], flat = p[11] || [];
      for (var i = 0; i + 1 < flat.length; i += 2) path.push([flat[i], flat[i + 1]]);
      if (p[8] != null && path.length === 1) path.push([p[9] || END, p[8]]);
      return { id: p[0], title: p[1], cat: cats[p[2]] || "", music: !!p[3] || p[2] === "10", at: at, views: p[6], codes: codes, spread: codes.length, later: p[8], hours: p[9], age: age, speed: p[6] / Math.max(1, age), reach: p[10] ? p[6] / p[10] : null, path: path, mid: path.some(function (s) { return s[0] >= 3 && s[0] < 18; }) };
    }).filter(function (p) { return !p.music && p.at > start && p.views > 0; }).sort(function (a, b) { return a.at - b.at; });
    /* the line between "choose the rule" and "check the rule": two thirds of the measured videos, cut between runs */
    var known = pts.filter(function (p) { return p.later != null; }), cut = known.length ? known[Math.floor(known.length * 2 / 3)].at : 0;
    pts.forEach(function (p) { p.check = p.at >= cut; });
    return { points: pts, known: known.length, cut: cut, first: start, last: Date.parse(raw.last_run), cats: Object.keys(pts.reduce(function (o, p) { if (p.cat) o[p.cat] = 1; return o; }, {})).sort(), codes: Object.keys(pts.reduce(function (o, p) { p.codes.forEach(function (c) { o[c] = 1; }); return o; }, {})).sort(function (a, b) { return nm(a).localeCompare(nm(b), "ko"); }) };
  }
  function open(d, v) { return v[0] === 0 && v[1] === d.edges.length - 1; }
  function inside(d, v, value) {
    if (open(d, v)) return true; if (value == null) return false; /* an unknown value never counts as fitting */
    return value >= d.edges[v[0]] && (value < d.edges[v[1]] || v[1] === d.edges.length - 1);
  }
  function fits(r, x, skip) {
    if ((r.cat && x.cat !== r.cat) || (r.country && x.codes.indexOf(r.country) < 0)) return false;
    return DIMS.every(function (d) { return d.key === skip || inside(d, r[d.key], x[d.key]); });
  }
  function hit(p) { return S.goal === "x2" ? p.later >= 2 * p.views : p.later - p.views >= Number(S.goal); }
  function tally(list) { var o = { all: list.length, known: 0, hit: 0 }; list.forEach(function (p) { if (p.later != null) { o.known += 1; if (hit(p)) o.hit += 1; } }); o.rate = o.known ? o.hit / o.known : null; return o; }
  function score(rule) {
    var pts = S.data[S.src].points, mine = pts.filter(function (p) { return fits(rule, p); }), half = function (l, c) { return tally(l.filter(function (p) { return p.check === c; })); };
    return { mine: tally(mine), tune: half(mine, false), check: half(mine, true), all: tally(pts), allTune: half(pts, false), allCheck: half(pts, true), list: mine };
  }

  /* ---------- growth between measurements: a straight line, and the last value held to hour 24 ---------- */
  function at(p, h) {
    for (var i = 1; i < p.path.length; i += 1) if (p.path[i][0] >= h) { var a = p.path[i - 1], b = p.path[i]; return a[1] + (b[1] - a[1]) * (h - a[0]) / Math.max(0.1, b[0] - a[0]); }
    return p.path[p.path.length - 1][1];
  }
  function curve(list) {
    var known = list.filter(function (p) { return p.later != null; }), out = [];
    if (known.length < BIN_MIN) return { n: known.length, steps: [] };
    for (var h = 0; h <= END; h += 3) { var v = known.map(function (p) { return Math.max(1, at(p, h) / p.views); }); out.push({ h: h, mid: quantile(v, 0.5), low: quantile(v, 0.25), high: quantile(v, 0.75) }); }
    return { n: known.length, steps: out, drawn: known.filter(function (p) { return !p.mid; }).length };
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
  function describe(r) { return [r.cat, r.country && nm(r.country)].concat(DIMS.map(function (d) { return open(d, r[d.key]) ? "" : d.title + " " + span(d, r[d.key]); })).filter(Boolean).join(" · ") || "조건 없음"; }
  function label(list, v) { for (var i = 0; i < list.length; i += 1) if (list[i][0] === v) return list[i][1]; return v; }
  function empty(r) { return describe(r) === "조건 없음"; }
  function period() { return S.src + ":" + S.data[S.src].cut; }
  function tries() { var t = S.tried[period()]; return t ? t.length : 0; }
  function luck() { var n = Math.max(1, tries()); for (var i = 0; i < LUCK.length; i += 1) if (LUCK[i][0] >= n) return LUCK[i][1]; return 4; }
  function verdict(s, none) {
    if (none) return ["unknown", "아직 조건이 없습니다. 그래프의 막대를 움직이거나 아래 제안을 눌러 보세요."];
    if (s.mine.known < MIN) return ["unknown", "결과를 아는 영상이 " + s.mine.known + "개뿐입니다. " + MIN + "개는 있어야 합니다."];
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
      if (t.known >= MIN && t.known < now.tune.known && t.rate > (now.tune.rate || 0) + 0.02) out.push({ key: key, value: value, text: text, t: t });
    };
    DIMS.forEach(function (m) {
      var v = S.rule[m.key], i;
      for (i = v[0] + 1; i < v[1]; i += 1) { add(m.key, [i, v[1]], m.title + " " + span(m, [i, v[1]])); add(m.key, [v[0], i], m.title + " " + span(m, [v[0], i])); }
    });
    if (!S.rule.cat) d.cats.forEach(function (c) { add("cat", c, c); });
    if (!S.rule.country) d.codes.forEach(function (c) { add("country", c, nm(c)); });
    var used = {}; return out.sort(function (a, b) { return b.t.rate - a.t.rate || b.t.known - a.t.known; }).filter(function (x) { if (used[x.key]) return false; used[x.key] = 1; return true; }).slice(0, 4);
  }

  /* ---------- today's videos, from the same data as the map ---------- */
  function today(all) {
    var f = window.NexusFlowMap, d = f && f._state && f._state.data && f._state.data.video;
    if (!d) return null;
    return d.items.filter(function (i) { return !{ music: 1, trailer: 1, sports: 1 }[i.kind]; }).map(function (i) {
      var codes = i.markets.map(function (m) { return m.code; }).concat(i.markets.length ? [] : i.charts || []);
      return { id: i.id, title: i.title, url: i.url, cat: i.category, codes: codes, spread: codes.length, age: i.age_hours, views: i.views, speed: i.views / Math.max(1, i.age_hours), reach: i.subscribers ? i.views / i.subscribers : null };
    }).filter(function (x) { var r = X().result(x.id); return fits(S.rule, x) && (all || !S.panel || r === "pick" || (S.panel === "near" && r === "near")); }).sort(function (a, b) { return b.speed - a.speed; });
  }

  /* ---------- the panel: each expert judges the condition, not one video ---------- */
  function panel(s, none, t) {
    var d = S.data[S.src], rows = [], v = verdict(s, none), left = remaining(s.list, S.lead || 12), usual = remaining(d.points, S.lead || 12).share, late = left.share != null && left.share < 0.25;
    /* little growth left is the condition's fault only when it is worse than usual; otherwise the production time is */
    rows.push(["확산", left.share == null ? "unknown" : left.share >= 0.5 ? "yes" : late && left.share < usual - 0.05 ? "no" : "mixed",
      left.share == null ? "중간에 측정한 영상이 " + left.n + "개뿐이라 언제 식는지 모릅니다." : (S.lead ? S.lead + "시간 걸려 올리면 그 뒤로 하루 성장의 " : "하루 성장 중 12시간 이후에 나온 몫이 ") + pct(left.share) + (S.lead ? "가 남아 있습니다" : "입니다") + "(영상 " + left.n + "개의 가운데 값, 전체는 " + pct(usual) + ")." + (late && S.lead ? " 제작 시간을 줄여야 합니다." : "")]);
    var big = function (l) { var r = l.filter(function (p) { return p.reach != null; }); return { n: r.length, high: r.length ? r.filter(function (p) { return p.reach >= 20; }).length / r.length : 0, low: r.length ? r.filter(function (p) { return p.reach < 1.5; }).length / r.length : 0 }; }, me = big(s.list), ev = big(d.points);
    rows.push(["채널", me.n < MIN ? "unknown" : me.high > ev.high + 0.05 ? "yes" : me.low > ev.low + 0.05 ? "no" : "mixed",
      me.n < MIN ? "구독자 수를 아는 영상이 " + me.n + "개뿐입니다." : "조회수가 구독자의 20배를 넘은 영상이 " + pct(me.high) + "입니다(전체는 " + pct(ev.high) + "). 높을수록 채널 크기보다 소재의 힘입니다."]);
    var count = function (k) { var o = { yes: 0, no: 0, mixed: 0, n: 0 }; (t || []).forEach(function (x) { var w = X().votes(x.id); if (w) { o.n += 1; o[w[k]] = (o[w[k]] || 0) + 1; } }); return o; }, kr = count(2), mk = count(3);
    var vote = function (o) { return !o.n ? "unknown" : o.yes >= S.daily ? "yes" : o.no === o.n ? "no" : "mixed"; };
    rows.push(["한국 시장", vote(kr), !kr.n ? "지금 맞는 영상 중 의견이 나온 것이 없습니다." : "지금 맞는 " + kr.n + "개 중 3개국 이상에 떴는데 한국에는 아직 없는 영상이 " + kr.yes + "개입니다."]);
    rows.push(["제작", vote(mk), !mk.n ? "지금 맞는 영상 중 의견이 나온 것이 없습니다." : "지금 맞는 " + mk.n + "개 중 바로 만들 수 있는 분야가 " + mk.yes + "개, 어려운 분야가 " + mk.no + "개입니다."]);
    rows.push(["통계", v[0], v[1]]);
    var bad = rows.filter(function (r) { return r[1] === "no"; }).map(function (r) { return r[0]; }), unsure = rows.filter(function (r) { return r[1] === "unknown"; }).map(function (r) { return r[0]; });
    var end = none ? ["unknown", "조건을 정하면 전문가가 종합해 판단합니다."] : bad.length ? ["no", bad.join("·") + " 전문가가 반대합니다. 이 조건으로는 고르지 않는 편이 낫습니다."] : v[0] === "yes" ? ["yes", "써 볼 만한 조건입니다." + (unsure.length ? " 모르는 것: " + unsure.join("·") + "." : "")] : ["mixed", "아직 정하기 이릅니다. 기록이 더 쌓이면 다시 확인하세요."];
    return '<section><h3>전문가 판단</h3><p class="nsim-verdict is-' + end[0] + '"><i aria-hidden="true">' + ICON[end[0]] + "</i>" + esc(end[1]) + '</p><ul class="nsim-judges">' + rows.map(function (r) { return '<li class="is-' + r[1] + '"><b>' + r[0] + " <i>" + ICON[r[1]] + " " + SAY[r[1]] + "</i></b><span>" + esc(r[2]) + "</span></li>"; }).join("") + "</ul></section>";
  }

  /* ---------- graphs ---------- */
  function bins(d) {
    /* each graph shows the videos the other conditions leave, from the period used to choose */
    var list = S.data[S.src].points.filter(function (p) { return !p.check && fits(S.rule, p, d.key); }), out = [];
    for (var i = 0; i < d.edges.length - 1; i += 1) out.push(tally(list.filter(function (p) { var v = p[d.key]; return v != null && v >= d.edges[i] && (v < d.edges[i + 1] || i === d.edges.length - 2); })));
    return out;
  }
  function bars(d, base) {
    var list = bins(d), v = S.rule[d.key], top = Math.max(0.1, base || 0);
    list.forEach(function (b) { if (b.known >= BIN_MIN) top = Math.max(top, b.rate); });
    return '<div class="nsim-bars" style="--n:' + list.length + '">' + list.map(function (b, i) {
      var on = i >= v[0] && i < v[1], few = b.known < BIN_MIN, text = d.ends[i] + "~" + d.ends[i + 1] + " · " + (few ? "표본 부족(결과를 아는 영상 " + b.known + "개)" : "적중 " + pct(b.rate) + ", " + b.known + "개 중 " + b.hit + "개");
      return '<span class="' + (on ? "is-on" : "") + (few ? " is-few" : "") + '" title="' + esc(text) + '"><em>' + (few ? "" : pct(b.rate)) + '</em><i style="height:' + (few ? 4 : Math.max(2, b.rate / top * 44)).toFixed(0) + 'px"></i></span>';
    }).join("") + (base ? '<u style="bottom:' + (base / top * 44).toFixed(0) + 'px"></u>' : "") + "</div>";
  }
  function chart(s, none) {
    var lines = [{ name: "아무거나", cls: "is-all", c: curve(S.data[S.src].points) }];
    if (S.pin) lines.push({ name: "고정한 조건", cls: "is-pin", c: curve(S.data[S.src].points.filter(function (p) { return fits(S.pin.rule, p); })) });
    if (!none) lines.push({ name: "지금 조건", cls: "is-now", c: curve(s.list) });
    lines = lines.filter(function (l) { return l.c.steps.length; });
    if (!lines.length) return '<p class="nsim-empty">곡선을 그릴 영상이 부족합니다. 하루 뒤 결과를 아는 영상이 ' + BIN_MIN + "개는 있어야 합니다.</p>";
    var W = 640, H = 270, L = 62, R = 16, T = 14, B = 34, top = 1.2;
    lines.forEach(function (l) { l.c.steps.forEach(function (p) { top = Math.max(top, l.cls === "is-now" ? p.high : p.mid); }); });
    top = 1 + (top - 1) * 1.06;
    var x = function (h) { return L + (W - L - R) * h / END; }, y = function (v) { return H - B - (H - T - B) * (Math.min(v, top) - 1) / (top - 1); };
    var step = [0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 500].filter(function (q) { return (top - 1) / q <= 5; })[0] || 1000, grid = "";
    for (var g = 1; g <= top; g += step) grid += '<line class="g" x1="' + L + '" x2="' + (W - R) + '" y1="' + y(g) + '" y2="' + y(g) + '"/><text x="' + (L - 7) + '" y="' + (y(g) + 4) + '" text-anchor="end">' + (step < 1 ? g.toFixed(1) : Math.round(g)) + "배</text>";
    [0, 6, 12, 18, 24].forEach(function (h) { grid += '<text x="' + x(h) + '" y="' + (H - 10) + '" text-anchor="' + (h === 0 ? "start" : h === 24 ? "end" : "middle") + '">' + (h ? h + "시간" : "발견") + "</text>"; });
    var now = lines.filter(function (l) { return l.cls === "is-now"; })[0], band = now ? '<path class="band" d="M' + now.c.steps.map(function (p) { return x(p.h).toFixed(1) + "," + y(p.high).toFixed(1); }).join("L") + "L" + now.c.steps.slice().reverse().map(function (p) { return x(p.h).toFixed(1) + "," + y(p.low).toFixed(1); }).join("L") + 'Z"/>' : "";
    var lead = S.lead ? '<line class="lead" x1="' + x(S.lead) + '" x2="' + x(S.lead) + '" y1="' + T + '" y2="' + (H - B) + '"/><text class="leadt" x="' + (x(S.lead) - 6) + '" y="' + (T + 10) + '" text-anchor="end">' + (S.lead > 3 ? "우리 게시" : "") + "</text>" : "";
    var paths = lines.map(function (l) { var e = l.c.steps[l.c.steps.length - 1]; return '<path class="l ' + l.cls + '" d="M' + l.c.steps.map(function (p) { return x(p.h).toFixed(1) + "," + y(p.mid).toFixed(1); }).join("L") + '"/><circle class="' + l.cls + '" cx="' + x(e.h) + '" cy="' + y(e.mid) + '" r="4"/>'; }).join("");
    var info = lines.map(function (l) { return { n: l.name, c: l.cls, v: l.c.steps.map(function (p) { return Math.round(p.mid * 100) / 100; }) }; });
    return '<div class="nsim-key">' + lines.slice().reverse().map(function (l) { return '<span class="' + l.cls + '"><i></i>' + l.name + " <b>" + times(l.c.steps[l.c.steps.length - 1].mid) + "</b> <small>" + l.c.n + "개</small></span>"; }).join("") + '</div><div class="nsim-plot" data-nsim-plot="' + esc(JSON.stringify(info)) + '"><svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="발견한 뒤 24시간 동안 조회수가 몇 배가 됐는지. ' + esc(lines.map(function (l) { return l.name + " " + times(l.c.steps[l.c.steps.length - 1].mid); }).join(", ")) + '">' + grid + band + lead + paths + '<line class="hair" y1="' + T + '" y2="' + (H - B) + '" visibility="hidden"/></svg><div class="nsim-tip" hidden></div></div>' +
      '<p class="nsim-note">발견 때를 1배로 놓은 가운데 값입니다.' + (now ? " 옅은 면에는 지금 조건 영상의 절반이 들어갑니다." : "") + (now && now.c.drawn ? " 중간 측정이 없는 " + now.c.drawn + "개는 처음과 끝을 직선으로 이었습니다." : "") + "</p>" +
      '<details class="nsim-table"><summary>표로 보기</summary><table class="nx-board"><thead><tr><th scope="col">발견 뒤</th>' + lines.map(function (l) { return '<th scope="col">' + l.name + "</th>"; }).join("") + "</tr></thead><tbody>" + [0, 2, 4, 6, 8].map(function (k) { return '<tr><th scope="row">' + k * 3 + "시간</th>" + lines.map(function (l) { return "<td>" + times(l.c.steps[k].mid) + "</td>"; }).join("") + "</tr>"; }).join("") + "</tbody></table></details>";
  }
  function forecast(x) {
    var r = neighbours(x, pool()); if (!r) return '<p class="nsim-note">비슷한 과거 영상이 부족해 예상 범위를 그리지 않습니다. 결과를 아는 영상이 ' + NEAR * 3 + "개 이상 쌓이면 나옵니다.</p>";
    var max = r.high * 1.05, px = function (v) { return ((v - 1) / Math.max(0.05, max - 1) * 100).toFixed(1); }, t = trust();
    return '<div class="nsim-fore"><p><b>하루 뒤 예상 ' + num(x.views * r.low) + " ~ " + num(x.views * r.high) + '회</b> <small>가운데 ' + num(x.views * r.mid) + '회, 지금 ' + num(x.views) + '회</small></p><div class="nsim-range" aria-hidden="true"><i style="left:' + px(r.low) + "%;right:" + (100 - px(r.high)) + '%"></i><b style="left:' + px(r.mid) + '%"></b></div><small>크기·속도·올린 지가 가장 비슷한 과거 영상 ' + NEAR + "개 중 80%가 이 범위였습니다." + (t ? " 확인 기간 영상으로 시험하면 " + t.n + "개 중 " + t.ok + "개가 범위 안에 들어왔습니다." : " 이 범위가 얼마나 맞는지는 아직 확인하지 못했습니다.") + "</small></div>";
  }

  /* ---------- screen: the frame is drawn once so a handle is never replaced while it is being dragged ---------- */
  function choice(key, title, list) { return "<label>" + title + '<select data-nsim-rule="' + key + '">' + list.map(function (o) { return '<option value="' + esc(o[0]) + '"' + (S.rule[key] === o[0] ? " selected" : "") + ">" + esc(o[1]) + "</option>"; }).join("") + "</select></label>"; }
  function range(d) {
    var top = d.edges.length - 1, v = S.rule[d.key], input = function (side, name) { return '<input type="range" min="0" max="' + top + '" step="1" value="' + v[side] + '" data-nsim-dim="' + d.key + '" data-nsim-side="' + side + '" aria-label="' + d.title + " " + name + '">'; };
    return '<div class="nsim-dim" data-nsim-box="' + d.key + '"><p><b>' + d.title + '</b><span data-nsim-span></span></p><div data-nsim-bars></div><div class="nsim-two"><s></s>' + input(0, "최소") + input(1, "최대") + '</div><div class="nsim-ends" aria-hidden="true">' + d.ends.map(function (e) { return "<span>" + e + "</span>"; }).join("") + "</div></div>";
  }
  function one(key, title, min, max, step, value) { return '<div class="nsim-dim"><p><b>' + title + '</b><span data-nsim-' + key + '-text></span></p><input class="nsim-one" type="range" min="' + min + '" max="' + max + '" step="' + step + '" value="' + value + '" data-nsim-one="' + key + '" aria-label="' + title + '"></div>'; }
  function tile(title, value, note) { return "<div><dt>" + title + "</dt><dd>" + value + "</dd><small>" + note + "</small></div>"; }
  function head() { return '<div class="nsim-head"><h2>시뮬레이션</h2><p>그래프의 막대를 움직이면 과거에 그렇게 골랐을 때의 결과와 전문가 판단, 지금 맞는 영상이 함께 바뀝니다.</p></div><div class="nsim-seg" role="group" aria-label="기록">' + [["wide", "46개국 분야 차트"], ["chart", "14개국 인기 차트"]].map(function (o) { return '<button type="button" data-nsim-src="' + o[0] + '" aria-pressed="' + (S.src === o[0]) + '">' + o[1] + "</button>"; }).join("") + "</div>"; }
  function frame() {
    var d = S.data[S.src];
    if (S.error[S.src]) return head() + '<p class="nsim-empty" role="alert">기록을 불러오지 못했습니다. <button type="button" class="nsim-btn" data-nsim-reload>다시 불러오기</button></p>';
    if (!d) return head() + '<p class="nsim-empty" role="status">과거 기록을 불러오는 중입니다.</p>';
    return head() + '<p class="nsim-note">' + (d.points.length ? "기록 " + clock(d.first) + " ~ " + clock(d.last) + " · 영상 " + d.points.length.toLocaleString("ko-KR") + "개(음악·예고편·경기와 첫 수집분 제외) · 하루 뒤 결과를 아는 영상 " + d.known.toLocaleString("ko-KR") + "개" : "과거 기록이 아직 없습니다. 지금 영상과 전문가 의견은 볼 수 있습니다.") + (S.src === "chart" ? " · 차트에 계속 남은 영상만 측정돼 실제보다 좋게 보입니다." : "") + "</p>" +
      '<div class="nsim-lab"><div class="nsim-controls"><p class="nsim-live" data-nsim-live></p><div class="nsim-form"><label>적중 기준<select data-nsim-goal>' + GOAL.map(function (o) { return '<option value="' + o[0] + '"' + (S.goal === o[0] ? " selected" : "") + ">" + o[1] + "</option>"; }).join("") + "</select></label></div>" +
      one("lead", "제작에 걸리는 시간", 0, 18, 3, S.lead) + one("daily", "하루에 만들 개수", 1, 10, 1, S.daily) +
      '<p class="nsim-note">아래 그래프의 높이는 그 구간의 적중률, 점선은 전체 적중률입니다.</p>' + DIMS.filter(function (m) { return !m.more; }).map(range).join("") +
      '<details class="nsim-more"' + (S.more ? " open" : "") + "><summary>조건 더 보기</summary><div>" + DIMS.filter(function (m) { return m.more; }).map(range).join("") + '<div class="nsim-form">' + choice("cat", "분야", [["", "전체"]].concat(d.cats.map(function (c) { return [c, c]; }))) + choice("country", "처음 뜬 나라", [["", "전체"]].concat(d.codes.map(function (c) { return [c, nm(c)]; }))) + "</div></div></details>" +
      '<div class="nsim-row"><button type="button" class="nsim-btn" data-nsim-clear>조건 지우기</button><button type="button" class="nsim-btn" data-nsim-pin>이 조건 고정해 비교</button></div></div><div class="nsim-out" data-nsim-out></div></div><div data-nsim-now></div>';
  }
  function output(s) {
    var d = S.data[S.src], none = empty(S.rule), t = today(true), left = remaining(s.list, S.lead), top = daily(s.list, S.daily), base = daily(d.points, S.daily);
    var graph = '<section><h3>하루 동안 얼마나 컸나</h3>' + (S.pin ? '<p class="nsim-note">고정: ' + esc(describe(S.pin.rule)) + ' <button type="button" class="nsim-link" data-nsim-unpin>비교 끝내기</button></p>' : "") + (d.known ? chart(s, none) : '<p class="nsim-empty">하루 뒤 결과를 아는 영상이 아직 없습니다. 영상을 새로 발견하고 18시간이 지나면 나옵니다. 그동안 14개국 기록으로 시험해 보세요.</p>') + "</section>";
    var kpi = d.known ? '<section><dl class="nsim-kpi">' + tile("적중", pct(s.mine.rate), s.mine.known + "개 중 " + s.mine.hit + "개 · 아무거나 " + pct(s.all.rate)) + tile("확인 기간 적중", pct(s.check.rate), clock(d.cut) + " 이후 " + s.check.known + "개 · 아무거나 " + pct(s.allCheck.rate)) + tile("하루 " + S.daily + "개만 골랐다면", pct(top.rate), top.known + "개 중 " + top.hit + "개 · 조건 없이 " + pct(base.rate)) + tile("게시 뒤 남은 성장", left.share == null ? "—" : pct(left.share), left.share == null ? "중간 측정 " + left.n + "개, 부족" : "발견 뒤 하루 성장 중") + "</dl>" + (s.mine.all > s.mine.known ? '<p class="nsim-note">결과를 모르는 ' + (s.mine.all - s.mine.known) + "개는 하루 뒤 측정값이 없는 영상입니다. 모두 실패로 보면 적중은 " + pct(s.mine.all ? s.mine.hit / s.mine.all : null) + "입니다.</p>" : "") + "</section>" : "";
    var tips = d.known ? suggestions(s) : [];
    var narrow = d.known ? '<section><h3>더 좁히면</h3>' + (tips.length ? '<div class="nsim-tips">' + tips.map(function (x) { return '<button type="button" data-nsim-tip="' + esc(x.key) + '" data-nsim-value="' + esc(JSON.stringify(x.value)) + '"><b>' + esc(x.text) + "</b><small>적중 " + pct(x.t.rate) + " · " + x.t.known + "개</small></button>"; }).join("") + '</div><p class="nsim-note">' + clock(d.cut) + " 이전 기록만으로 찾은 제안입니다. 누른 뒤 확인 기간 적중을 보세요.</p>" : '<p class="nsim-note">' + (s.tune.known < MIN * 1.5 ? "결과를 아는 영상이 " + s.tune.known + "개뿐이라 제안할 수 없습니다." : "적중률이 더 오르는 조건이 없습니다.") + "</p>") + "</section>" : "";
    var trail = S.trail.length ? '<details class="nsim-more"><summary>좁혀 온 과정 ' + S.trail.length + '단계</summary><ol class="nsim-trail">' + S.trail.map(function (r, k) { return '<li><button type="button" data-nsim-back="' + k + '"><span>' + esc(describe(r.rule)) + "</span><small>" + esc(label(GOAL, r.goal)) + " · " + r.known + "개 중 적중 " + pct(r.rate) + " · 확인 기간 " + pct(r.check) + "</small></button></li>"; }).join("") + "</ol></details>" : "";
    var past = s.list.filter(function (p) { return p.later != null; }).sort(function (a, b) { return b.later - b.views - (a.later - a.views); }).slice(0, 8);
    var pastHtml = past.length ? '<details class="nsim-more"><summary>이 조건으로 골랐을 과거 영상</summary><ol class="nsim-list">' + past.map(function (p) { return '<li><a href="https://www.youtube.com/watch?v=' + esc(p.id) + '" target="_blank" rel="noopener noreferrer">' + esc(p.title) + "</a><small>" + esc(p.cat || "분야 미확인") + " · " + clock(p.at) + " 발견 · " + num(p.views) + " → " + num(p.later) + "</small><b class=\"" + (hit(p) ? "is-hit" : "") + '">' + (hit(p) ? "적중" : "아님") + "</b></li>"; }).join("") + '</ol><p class="nsim-note">조회수가 많이 는 순서로 ' + past.length + "개입니다.</p></details>" : "";
    var board = X().board(S.goal);
    return graph + kpi + panel(s, none, t) + narrow + (trail || pastHtml || board ? "<div>" + trail + pastHtml + (board ? '<details class="nsim-more"><summary>영상별 전문가 성적</summary>' + board + "</details>" : "") + "</div>" : "");
  }
  function nowView() {
    var t = today(), n = Object.keys(S.sel).length;
    return '<section class="nsim-now"><h3>지금 이 조건에 맞는 영상' + (t ? " " + t.length + "개" : "") + '</h3><div class="nsim-panel"><span>영상별 전문가 의견</span><div class="nsim-seg" role="group" aria-label="영상별 전문가 의견">' + PANEL.map(function (o) { return '<button type="button" data-nsim-panel="' + o[0] + '" aria-pressed="' + (S.panel === o[0]) + '">' + o[1] + "</button>"; }).join("") + "</div></div>" +
      (!t ? '<p class="nsim-empty">지도 자료를 불러오는 중입니다.</p>' : t.length ? '<ol class="nsim-list is-pick">' + t.slice(0, 20).map(function (x) { var on = S.open === x.id; return '<li><label><input type="checkbox" data-nsim-pick="' + esc(x.id) + '"' + (S.sel[x.id] ? " checked" : "") + ' aria-label="' + esc(x.title) + ' 선택"></label><img src="https://i.ytimg.com/vi/' + esc(x.id) + '/mqdefault.jpg" alt="" loading="lazy" width="80" height="45"><span><a href="' + esc(x.url) + '" target="_blank" rel="noopener noreferrer">' + esc(x.title) + "</a><small>" + esc(x.cat || "분야 미확인") + " · " + esc(x.codes.slice(0, 3).map(nm).join("·") + (x.codes.length > 3 ? " 외 " + (x.codes.length - 3) + "개국" : "")) + " · 올린 지 " + hours(x.age) + '</small><button type="button" class="nx-open" data-nsim-open="' + esc(x.id) + '" aria-expanded="' + on + '">' + (X().badges(x.id) || "예상 범위 보기") + "</button></span><b>" + num(x.speed) + "<small>시간당 평균</small></b>" + (on ? '<div class="nsim-openbox">' + forecast(x) + X().details(x.id) + "</div>" : "") + "</li>"; }).join("") + "</ol>" + (t.length > 20 ? '<p class="nsim-note">빠른 순서로 20개입니다.</p>' : "") : '<p class="nsim-empty">지금은 맞는 영상이 없습니다.</p>') +
      '<div class="nsim-acts"><button type="button" class="nsim-btn is-main" data-nsim-make="video"' + (n ? "" : " disabled") + ">" + (n ? n + "개 " : "") + '쇼츠로 의뢰</button><button type="button" class="nsim-btn" data-nsim-make="blog"' + (n ? "" : " disabled") + '>블로그로 의뢰</button></div><p class="nsim-note">게시는 완성본을 보고 최종 승인한 뒤에만 진행됩니다.</p></section>';
  }
  function pane() { return document.querySelector('[data-ngi-pane="sim"]'); }
  function swap(el, html) {
    if (!el || el.__html === html) return;
    var a = document.activeElement, keep = a && el.contains(a) ? Array.prototype.filter.call(a.attributes, function (x) { return x.name.indexOf("data-nsim") === 0; }).map(function (x) { return "[" + x.name + '="' + String(x.value).replace(/["\\]/g, "\\$&") + '"]'; }).join("") : "";
    var plain = function (x) { return x.textContent.replace(/\d+/g, ""); }, opened = Array.prototype.map.call(el.querySelectorAll("details[open]>summary"), plain);
    el.__html = html; el.innerHTML = html;
    Array.prototype.forEach.call(el.querySelectorAll("details>summary"), function (x) { if (opened.indexOf(plain(x)) >= 0) x.parentNode.open = true; });
    if (keep) { var again = el.querySelector(keep); if (again) again.focus({ preventScroll: true }); }
  }
  function render(again) {
    var p = pane(); if (!p || p.hidden) return; var h = p.querySelector("#nexus-simulation");
    if (!h) { h = document.createElement("div"); h.id = "nexus-simulation"; p.appendChild(h); again = true; }
    var d = S.data[S.src], mark = S.src + (S.error[S.src] ? "!" : d ? d.last + ":" + d.points.length : "");
    if (again || h.__mark !== mark) { h.__mark = mark; h.innerHTML = frame(); }
    if (!d || S.error[S.src]) return;
    var s = score(S.rule);
    DIMS.forEach(function (m) {
      var box = h.querySelector('[data-nsim-box="' + m.key + '"]'), v = S.rule[m.key], top = m.edges.length - 1; if (!box) return;
      box.querySelector("[data-nsim-span]").textContent = span(m, v); swap(box.querySelector("[data-nsim-bars]"), d.known ? bars(m, s.allTune.rate) : "");
      var line = box.querySelector(".nsim-two s"); line.style.left = v[0] / top * 100 + "%"; line.style.right = 100 - v[1] / top * 100 + "%";
      Array.prototype.forEach.call(box.querySelectorAll("input"), function (i) { var side = Number(i.getAttribute("data-nsim-side")); if (Number(i.value) !== v[side]) i.value = v[side]; i.setAttribute("aria-valuetext", m.ends[v[side]]); });
    });
    h.querySelector("[data-nsim-lead-text]").textContent = S.lead ? S.lead + "시간" : "바로"; h.querySelector("[data-nsim-daily-text]").textContent = S.daily + "개";
    h.querySelector("[data-nsim-live]").textContent = d.known ? "적중 " + pct(s.mine.rate) + " · 아무거나 " + pct(s.all.rate) + " · 결과를 아는 영상 " + s.mine.known + "개" : "하루 뒤 결과가 아직 없습니다";
    swap(h.querySelector("[data-nsim-out]"), output(s)); swap(h.querySelector("[data-nsim-now]"), nowView());
  }
  var queued = 0;
  function soon() { if (queued) return; queued = window.requestAnimationFrame(function () { queued = 0; render(); }); }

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
  function change(next, goal) { var before = copy(S.rule), old = S.goal; Object.keys(next || {}).forEach(function (k) { S.rule[k] = next[k]; }); if (goal) S.goal = goal; settle(before, old); var h = document.getElementById("nexus-simulation"); if (h) Array.prototype.forEach.call(h.querySelectorAll("select[data-nsim-rule]"), function (x) { x.value = S.rule[x.getAttribute("data-nsim-rule")]; }); }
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
  var grabbed = null;
  document.addEventListener("input", function (e) {
    var t = e.target; if (!(t instanceof Element) || !t.closest("#nexus-simulation")) return;
    if (t.hasAttribute("data-nsim-dim")) {
      var k = t.getAttribute("data-nsim-dim"), side = Number(t.getAttribute("data-nsim-side")), v = S.rule[k].slice(), n = Number(t.value);
      if (!grabbed) grabbed = copy(S.rule);
      v[side] = side ? Math.max(n, v[0] + 1) : Math.min(n, v[1] - 1); t.value = v[side]; S.rule[k] = v; soon();
    } else if (t.hasAttribute("data-nsim-one")) { S[t.getAttribute("data-nsim-one")] = Number(t.value); soon(); }
  });
  document.addEventListener("change", function (e) {
    var t = e.target; if (!(t instanceof Element) || !t.closest("#nexus-simulation")) return;
    if (t.hasAttribute("data-nsim-dim")) { var before = grabbed; grabbed = null; settle(before, S.goal); }
    else if (t.hasAttribute("data-nsim-one")) { remember(); render(); }
    else if (t.hasAttribute("data-nsim-rule")) { var o = {}; o[t.getAttribute("data-nsim-rule")] = t.value; change(o); }
    else if (t.hasAttribute("data-nsim-goal")) change({}, t.value);
    else if (t.hasAttribute("data-nsim-pick")) { var id = t.getAttribute("data-nsim-pick"); if (t.checked) S.sel[id] = 1; else delete S.sel[id]; render(); }
  });
  function point(e) {
    var plot = e.target instanceof Element ? e.target.closest("#nexus-simulation .nsim-plot") : null;
    Array.prototype.forEach.call(document.querySelectorAll("#nexus-simulation .nsim-plot"), function (p) { if (p !== plot) { p.querySelector(".nsim-tip").hidden = true; p.querySelector(".hair").setAttribute("visibility", "hidden"); } });
    if (!plot) return;
    var box = plot.getBoundingClientRect(), px = (e.clientX - box.left) / box.width * 640, k = Math.max(0, Math.min(8, Math.round((px - 62) / 562 * 8))), x = 62 + 562 * k / 8, hair = plot.querySelector(".hair"), tip = plot.querySelector(".nsim-tip");
    hair.setAttribute("x1", x); hair.setAttribute("x2", x); hair.setAttribute("visibility", "visible");
    tip.textContent = ""; var title = document.createElement("small"); title.textContent = k ? "발견 " + k * 3 + "시간 뒤" : "발견한 때"; tip.appendChild(title);
    JSON.parse(plot.getAttribute("data-nsim-plot")).reverse().forEach(function (l) { var r = document.createElement("span"), i = document.createElement("i"), b = document.createElement("b"); r.className = l.c; b.textContent = times(l.v[k]); r.appendChild(i); r.appendChild(b); r.appendChild(document.createTextNode(" " + l.n)); tip.appendChild(r); });
    tip.hidden = false; tip.style.left = Math.min(box.width - tip.offsetWidth - 4, Math.max(4, x / 640 * box.width + (k > 5 ? -tip.offsetWidth - 10 : 10))) + "px";
  }
  document.addEventListener("pointermove", point); document.addEventListener("pointerdown", point);
  document.addEventListener("click", function (e) {
    var b = e.target instanceof Element ? e.target.closest("#nexus-simulation button") : null; if (!b) return;
    var a = function (n) { return b.getAttribute("data-nsim-" + n); }, has = function (n) { return b.hasAttribute("data-nsim-" + n); };
    if (has("src")) { S.auto = false; S.src = a("src"); S.trail = []; S.sel = {}; S.pin = null; load(S.src); render(true); }
    else if (has("reload")) { S.error[S.src] = false; load(S.src); render(true); }
    else if (has("panel")) { S.panel = a("panel"); S.sel = {}; render(); }
    else if (has("open")) { S.open = S.open === a("open") ? "" : a("open"); render(); }
    else if (has("clear")) change(blank());
    else if (has("pin")) { S.pin = { rule: copy(S.rule) }; render(); }
    else if (has("unpin")) { S.pin = null; render(); }
    else if (has("tip")) { var o = {}; o[a("tip")] = JSON.parse(a("value")); change(o); }
    else if (has("back")) { var k = Number(a("back")), t = S.trail[k]; S.trail = S.trail.slice(0, k); S.rule = copy(t.rule); S.goal = t.goal; S.sel = {}; remember(); render(true); }
    else if (has("make")) {
      var picked = (today() || []).filter(function (x) { return S.sel[x.id]; }); if (!picked.length) return;
      S.sel = {}; render();
      document.dispatchEvent(new CustomEvent("nexus:studio-queue", { detail: { items: picked.map(function (x) { return { topic: x.title, platform: "YouTube", region: x.codes[0] || "", category: x.cat || "", sourceName: "YouTube", sourceUrl: x.url, format: a("make") }; }) } }));
    }
  });
  document.addEventListener("toggle", function (e) { var t = e.target; if (t instanceof Element && t.matches("#nexus-simulation .nsim-controls>details")) S.more = t.open; }, true);
  var wait = null;
  function mount() {
    var p = pane(); if (!p || p.hidden) return;
    load("wide"); X().load(); if (!today()) { if (!S.asked) { S.asked = true; document.dispatchEvent(new CustomEvent("nexus:spread-map-request", { detail: { source: "video" } })); } }
    if (!p.querySelector("#nexus-simulation")) render();
  }
  new MutationObserver(function () { clearTimeout(wait); wait = setTimeout(mount, 120); }).observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ["hidden"] });
  mount();
  window.NexusSimulation = { _state: S, _score: score, _curve: curve, _remaining: remaining, _trust: trust };
})();
