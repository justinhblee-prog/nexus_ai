/* 흐름 지도: the default lens of the existing "지도 보기" tab.
   One map (flat, globe, zoom and full screen are the existing ones) answers, at the same time,
   what came into a country, what went out, what rose together and what is only there, and carries
   the chosen topics on to 제작 → 최종 승인 → 게시 → 성과.
   - Data: GET /spread-map?source=video|search. This file never calls the network; the page's own
     api() answers the nexus:spread-map-request event.
   - The order is the order in which charts first showed a topic, not proof of movement.
   - Requests go through the existing nexus:studio-queue event. Final approval and publishing stay on
     their own screens; nothing is approved or published from here. */
(function () {
  "use strict";
  var NAMES = { KR: "한국", US: "미국", JP: "일본", GB: "영국", CA: "캐나다", AU: "호주", DE: "독일", FR: "프랑스", ES: "스페인", IT: "이탈리아", BR: "브라질", MX: "멕시코", IN: "인도", ID: "인도네시아", AE: "아랍에미리트", AR: "아르헨티나", AT: "오스트리아", BD: "방글라데시", BE: "벨기에", CH: "스위스", CL: "칠레", CO: "콜롬비아", DK: "덴마크", EG: "이집트", FI: "핀란드", HK: "홍콩", IE: "아일랜드", IL: "이스라엘", KE: "케냐", MY: "말레이시아", NG: "나이지리아", NL: "네덜란드", NO: "노르웨이", NZ: "뉴질랜드", PH: "필리핀", PK: "파키스탄", PL: "폴란드", PT: "포르투갈", SA: "사우디아라비아", SE: "스웨덴", SG: "싱가포르", TH: "태국", TR: "튀르키예", TW: "대만", VN: "베트남", ZA: "남아프리카" };
  var KIND = { music: "음악", trailer: "예고편", sports: "경기", routine: "날씨·새해", topic: "화제" };
  var SKIP = { music: 1, trailer: 1, sports: 1, routine: 1 };
  var FLOW = [["in", "들어옴"], ["out", "나감"], ["same", "동시에"], ["only", "여기만"]];
  var STAGES = ["발견", "제작", "최종 승인", "게시", "성과"];
  var CACHE = "nexus-flow-map-v1:", FRESH = 300000, RANGES = [12, 24, 48];
  var S = { mode: "flow", src: "video", max: 48, country: "", id: "", cat: "", em: "", sel: {}, play: false, back: null, data: {}, asked: {}, busy: {}, error: {}, say: "" };
  var MEMO = {}, JOBS = {}, FAILED = {};
  try { if (window.localStorage.getItem("nexus-map-lens") === "market") S.mode = "market"; } catch (e) { /* default */ }

  function esc(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function nm(c) { return NAMES[c] || c; }
  function names(l, max) { max = max || 99; return l.slice(0, max).map(nm).join("·") + (l.length > max ? " 외 " + (l.length - max) + "개국" : ""); }
  function num(v) {
    if (v == null) return "측정 중";
    if (v >= 1e8) return (v / 1e8).toFixed(1) + "억";
    if (v >= 1e4) return (v / 1e4).toFixed(v >= 1e5 ? 0 : 1) + "만";
    return Number(v).toLocaleString("ko-KR");
  }
  function hours(h) { return h < 1 ? "1시간 이내" : h >= 48 ? Math.round(h / 24) + "일" : Math.round(h) + "시간"; }
  function entered(i) { return i.entered_at && i.age_hours - i.range_hours >= 3 ? " · " + hours(i.range_hours) + " 전 차트에 새로 오름" : ""; }
  function clock(iso) { var d = new Date(iso); return isNaN(d) ? "시각 미상" : (d.getMonth() + 1) + "/" + d.getDate() + " " + String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0"); }
  function norm(v) { return String(v || "").toLowerCase().replace(/\s+/g, " ").trim(); }
  function eun(w) { var k = w.charCodeAt(w.length - 1) - 44032; return w + (k >= 0 && k % 28 ? "은" : "는"); }

  /* ---------- data ---------- */
  function data() { return S.data[S.src] || null; }
  /* hours since upload, or since it was new on a chart, whichever is later in time */
  function span(i) { return i.range_hours == null ? i.age_hours : i.range_hours; }
  function items(max) { var d = data(); return d ? (S.src === "video" ? d.items.filter(function (i) { return span(i) <= (max || S.max); }) : d.items) : []; }
  /* one basis for every number (stage, time buttons, table, map, ranking, list): topics that can be made.
     Music, trailers and match footage are counted apart and only shown when that row is chosen. */
  function pool() { return S.src === "video" ? ranked() : items(); }
  function shown() { return S.cat ? pool().filter(function (i) { return category(i) === S.cat; }) : useful(pool()); }
  function find(id) { var d = data(); return id && d ? d.items.filter(function (i) { return i.id === id; })[0] || null : null; }
  function all(i) { return i.markets.map(function (m) { return m.code; }); }
  function origins(i) { return i.route[0] ? i.route[0].markets : []; }
  function category(i) { return (SKIP[i.kind] && KIND[i.kind]) || i.category || KIND[i.kind] || "분야 미확인"; }
  /* how this topic relates to one country; "chart" = only on that country's category chart */
  function flow(i, c) {
    var codes = all(i);
    if (codes.indexOf(c) < 0) return (i.charts || []).indexOf(c) >= 0 ? "chart" : "";
    if (codes.length < 2) return "only";
    if (i.route.length < 2) return "same";
    return origins(i).indexOf(c) >= 0 ? "out" : "in";
  }
  function count(c) {
    var key = S.src + S.max + c + "|" + S.cat; if (MEMO[key]) return MEMO[key];
    var o = { in: 0, out: 0, same: 0, only: 0, now: 0, sum: 0, top: 0, cat: "" }, cats = {};
    shown().forEach(function (i) {
      var f = flow(i, c); if (f && f !== "chart") o[f] += 1;
      if (i.markets.some(function (m) { return m.code === c && m.active; })) { o.now += 1; o.sum += i.rate_per_hour || 0; if (!SKIP[i.kind]) { o.top = Math.max(o.top, i.rate_per_hour || 0); if (i.category) cats[i.category] = (cats[i.category] || 0) + 1; } }
    });
    o.cat = Object.keys(cats).sort(function (a, b) { return cats[b] - cats[a]; })[0] || "";
    return (MEMO[key] = o);
  }
  /* Past record (stored observations, December 2026): share of videos that doubled 16-36 hours later, by age. */
  function odds(age) { return age < 12 ? 9 : age < 24 ? 5 : 2; }
  function score(i) {
    var a = i.age_hours, p = a < 6 ? 0.9 : a < 18 ? 0.9 - (a - 6) / 12 * 0.4 : a < 36 ? 0.5 - (a - 18) / 18 * 0.27 : 0.23 - (a - 36) / 24 * 0.19;
    /* found only by a keyword search: no country chart confirms it yet, so it counts half */
    return (i.rate_per_hour || 0) * Math.max(0.04, p) * (i.markets.length || (i.charts || []).length ? 1 : 0.5);
  }
  function ranked(max) {
    if (S.src === "search") return items().filter(function (i) { return i.route.length > 1; });
    return items(max).filter(function (i) { return (i.rate_per_hour || 0) >= 1000; }).sort(function (a, b) { return score(b) - score(a); });
  }
  function useful(l) { return l.filter(function (i) { return !SKIP[i.kind]; }); }
  /* An empty range always says why, and which wider range has something. */
  function wider() { return S.src === "video" ? RANGES.filter(function (h) { return h > S.max && useful(ranked(h)).length; })[0] || 0 : 0; }
  function since() { var d = data(), t = d && Date.parse(d.collected_at); return t ? (Date.now() - t) / 3600000 : 0; }
  function whyEmpty() {
    if (S.src !== "video") return "여러 나라로 번진 검색어가 아직 없습니다.";
    var gap = Math.round(since()), next = wider();
    return (gap >= 1 && gap >= S.max / 4 ? "마지막 수집이 " + gap + "시간 전이라 그 뒤에 올라온 영상은 아직 모릅니다. " : "") + "최근 " + S.max + "시간에 올라왔거나 새로 뜬 소재는 0개입니다." + (next ? " " + next + "시간 이내에는 " + useful(ranked(next)).length + "개 있습니다." : "");
  }
  function jobs() {
    var b = window.NexusProductionBoard, l = []; JOBS = {};
    try { l = b && b._collect ? b._collect() || [] : []; } catch (e) { l = []; }
    var n = [0, 0, 0, 0, 0];
    l.forEach(function (x) {
      var at = x.step >= 6 ? (/배포됨|발행됨/.test(x.label) ? 4 : 3) : x.step === 5 ? 2 : 1;
      n[at] += 1; if (!JOBS[norm(x.title)]) JOBS[norm(x.title)] = { at: at, label: x.label || STAGES[at] };
    });
    var m = window.NexusAutoMake; FAILED = {};
    if (m) { m.refresh(); m.items().slice().reverse().forEach(function (x) { /* newest last, so that it wins */
      if (x.at) { n[x.at] += 1; JOBS[norm(x.title)] = { at: x.at, label: x.label, auto: true }; delete FAILED[norm(x.title)]; }
      else if (x.auto) { delete JOBS[norm(x.title)]; FAILED[norm(x.title)] = x.label; }
    }); }
    return n;
  }
  function job(i) { return JOBS[norm(i.title)] || null; }

  /* ---------- map ---------- */
  function mapFlows() {
    var d = data(); if (!d) return { arcs: [], nodes: {} };
    var it = find(S.id), c = it ? "" : S.country, by = {}, peers = {}, linked = {}, ex = {}, l = it ? [it] : shown();
    l.forEach(function (i) {
      if (c && flow(i, c) === "same") all(i).forEach(function (x) { if (x !== c) peers[x] = (peers[x] || 0) + 1; });
      i.route.slice(1).forEach(function (s) {
        s.markets.forEach(function (to) {
          origins(i).forEach(function (from) {
            if (c && from !== c && to !== c) return;
            var e = by[from + to] = by[from + to] || { id: from + ">" + to, from: from, to: to, topics: [], leadMs: 0 };
            e.topics.push(i.title); e.leadMs = Math.max(e.leadMs, s.after_hours * 3600000);
          });
        });
      });
    });
    var arcs = Object.keys(by).map(function (k) { by[k].topicCount = by[k].topics.length; return by[k]; }).sort(function (a, b) { return b.topicCount - a.topicCount; });
    if (!it && !c) arcs = arcs.slice(0, 16);
    arcs.forEach(function (a) {
      linked[a.from] = linked[a.to] = 1;
      if (c) { var o = a.from === c ? a.to : a.from, dir = a.to === c ? "in" : "out"; (ex[o] = ex[o] || {})[dir] = a.topicCount; a.dim = !!S.em && S.em !== dir; }
    });
    if (c) Object.keys(peers).forEach(function (x) { linked[x] = 1; arcs.unshift({ id: c + "=" + x, from: c, to: x, topics: [], topicCount: peers[x], same: true, dim: !!S.em && S.em !== "same" }); });
    var most = Math.max.apply(null, d.markets.map(function (x) { return S.src === "video" ? count(x).sum : count(x).in + count(x).out; }).concat([1])), nodes = {}, stage = section() && section().querySelector(".ngi-map-stage"), small = !!stage && stage.clientWidth > 0 && stage.clientWidth < 520;
    d.markets.forEach(function (x) {
      var k = count(x), n = { name: nm(x), rank: k.in + k.out, radius: 9, text: "", parts: [] };
      if (it) {
        var step = -1; it.route.forEach(function (s, j) { if (s.markets.indexOf(x) >= 0) step = j; });
        if (step < 0) { n.dim = true; n.only = 1; n.radius = 6; }
        else { n.radius = 14; n.text = step + 1; n.rank = 999 - step; n[step ? "in" : "out"] = 1; n.parts = [{ text: step ? "+" + Math.round(it.route[step].after_hours) + "시간" : "처음 발견", tone: step ? "in" : "out" }]; }
      } else if (c && x !== c) {
        var e = ex[x] || {}, t = (e.in || 0) + (e.out || 0) + (peers[x] || 0);
        if (!t) { n.dim = true; n.only = 1; n.radius = 6; }
        else { n.radius = S.src === "video" ? 13 : 8; n.text = t; n.out = e.in || 0; n.in = e.out || 0; n.same = peers[x] || 0; n.rank = t; n.parts = [e.in ? { text: e.in + "개 보냄", tone: "in" } : null, e.out ? { text: e.out + "개 받음", tone: "out" } : null].filter(Boolean); }
      } else {
        n.in = k.in; n.out = k.out; n.same = k.same; n.only = k.only;
        n.radius = x === c ? 24 : S.src === "video" ? 10 + 8 * Math.sqrt(k.sum / most) : 4 + 5 * Math.sqrt((k.in + k.out) / most);
        n.text = S.src === "video" || x === c ? k.now : "";
        /* no video from this country in the chosen range: a plain dot, not a "0" that reads like a measurement */
        if (!k.now && x !== c && S.src === "video") { n.text = ""; n.radius = 6; }
        n.hot = !c && S.src === "video" && k.top >= 100000;
        if (x === c) n.rank = 9999;
        n.parts = [k.in ? { text: "↓" + k.in, tone: "in" } : null, k.out ? { text: "↑" + k.out, tone: "out" } : null].filter(Boolean);
        if (!n.parts.length && k.cat && !S.cat) n.parts = [{ text: k.cat, tone: "ink" }];
      }
      if (small) n.radius = Math.max(n.text === "" ? 3.5 : 8, n.radius * 0.72);
      nodes[x] = n;
    });
    /* 46 big circles push each other off their countries: the leaders and Korea keep theirs, the rest are dots that can still be pressed */
    if (!it && !c && S.src === "video" && d.markets.length > 20) {
      var lead = d.markets.slice().sort(function (a, b) { return count(b).sum - count(a).sum; }), keep = {};
      lead.slice(0, small ? 7 : 13).concat("KR").forEach(function (x) { keep[x] = 1; });
      Object.keys(nodes).forEach(function (x) { var n = nodes[x]; if (keep[x]) { n.rank += 1000; n.hot = lead.indexOf(x) < 5; } else { n.radius = 5; n.text = ""; n.parts = []; n.hot = false; } });
    }
    return { arcs: arcs, nodes: nodes };
  }
  function handles() {
    var m = section(); if (!m) return [];
    var a = m.querySelector("[data-dot-map]"), b = m.querySelector("[data-globe-map]");
    return [a && a.__nexusMapHandle, b && b.__nexusGlobeHandle].filter(function (h) { return h && h.setFlows; });
  }
  function paintMap() { var f = S.mode === "flow" ? mapFlows() : null; handles().forEach(function (h) { h.setFlows(f); h.__nfm = true; }); }

  /* ---------- 지금 수집: starts the existing collector; the server keeps the limits ---------- */
  var C = { state: "", since: 0, busy: false, timer: null, asked: false };
  function collectCall(action) { C.busy = action === "start"; document.dispatchEvent(new CustomEvent("nexus:trend-collect-request", { detail: { action: action } })); }
  function collectLater(ms) { clearTimeout(C.timer); C.timer = setTimeout(function () { collectCall("status"); }, ms); }
  function collectButton() {
    if (!C.state || C.can === false) return "";
    var run = C.busy || C.state === "running", wait = Date.parse(C.next) > Date.now();
    return '<button type="button" class="nfm-btn nfm-collect" data-nfm-collect' + (run ? ' disabled aria-busy="true"' : "") + ">" + (run ? "수집 중…" : C.state === "unconfigured" ? "지금 수집 (연결 필요)" : wait ? "지금 수집 (" + clock(C.next).split(" ").pop() + "부터)" : "지금 수집") + "</button>";
  }
  function collectSay() {
    return { running: "새로 수집하고 있습니다. 보통 몇 분 걸리고, 끝나면 지도가 자동으로 바뀝니다.",
      cooldown: C.result && C.result !== "success" ? "마지막 수집이 실패했습니다. " + clock(C.next) + "부터 다시 시도할 수 있습니다." : "최근 1시간 안에 이미 수집했습니다. " + clock(C.next) + "부터 다시 할 수 있습니다.",
      daily_limit: "오늘 수동 수집 6번을 모두 썼습니다. " + clock(C.next) + "부터 다시 할 수 있습니다.",
      unconfigured: "수집을 시작할 GitHub 연결이 아직 없습니다. Vercel 환경 변수 NEXUS_TREND_DISPATCH_TOKEN을 등록하면 켜집니다.",
      unavailable: "GitHub에 연결하지 못해 수집을 시작하지 못했습니다. 잠시 뒤 다시 눌러 주세요." }[C.state] || "";
  }
  document.addEventListener("nexus:trend-collect-result", function (e) {
    var d = (e && e.detail) || {}, r = d.ok ? d.data || {} : null, started = d.action === "start", waiting = C.since > 0; C.busy = false;
    if (!r) {
      if (started) S.say = "수집을 시작하지 못했습니다. 잠시 뒤 다시 눌러 주세요.";
      if (waiting) collectLater(20000);
      render(); return;
    }
    C.can = r.can_start !== false; C.next = r.next_at; C.result = r.last_result;
    if (started && r.started) C.since = Date.parse(r.requested_at);
    /* GitHub lists a new run a few seconds late: until ours appears, keep waiting (at most 3 minutes) */
    var mine = Date.parse(r.last_started_at) >= C.since - 60000;
    C.state = !started && waiting && r.state !== "running" && !mine && Date.now() - C.since < 180000 ? "running" : r.state || "unavailable";
    if (C.state === "running") { if (!C.since) C.since = Date.parse(r.last_started_at) || Date.now(); collectLater(15000); if (started) S.say = collectSay(); }
    else if (waiting && !started) {
      C.since = 0;
      if (mine && r.last_result === "success") { S.asked = {}; S.say = "수집이 끝났습니다. 지도를 새 데이터로 바꿨습니다."; load(true); }
      else S.say = mine ? collectSay() : "수집이 시작됐는지 확인하지 못했습니다. 잠시 뒤 다시 확인해 주세요.";
    } else if (started) S.say = collectSay();
    render();
  });

  /* ---------- pieces ---------- */
  function where(i) { return i.markets.length ? names(all(i), 3) : (i.charts || []).length ? names(i.charts) + " 분야별 차트" : "검색으로 발견, 나라 미확인"; }
  function tag(i, c) {
    var f = c ? flow(i, c) : "", r = i.route;
    if (f === "in") { var s = r.filter(function (x) { return x.markets.indexOf(c) >= 0; })[0]; return '<span class="nfm-in">← ' + esc(names(origins(i), 3)) + "에서 먼저, " + Math.round(s.after_hours) + "시간 뒤 들어옴</span>"; }
    if (f === "out") return '<span class="nfm-out">→ ' + esc(names([].concat.apply([], r.slice(1).map(function (x) { return x.markets; })), 3)) + "에서 " + Math.round(r[1].after_hours) + "시간 뒤 발견</span>";
    if (f === "same") return '<span class="nfm-same">⇄ ' + esc(names(all(i).filter(function (x) { return x !== c; }), 3)) + "와 동시에</span>";
    if (f === "only") return "<span>● 아직 이 나라에서만</span>";
    if (!c && S.src === "search" && r.length > 1) return '<span class="nfm-out">' + esc(names(origins(i), 2)) + '</span> → <span class="nfm-in">' + esc(names(r[1].markets, 2)) + "</span>";
    return "<span>" + esc(where(i)) + "</span>";
  }
  function thumb(i) { return S.src === "video" ? '<img src="https://i.ytimg.com/vi/' + esc(i.id) + '/mqdefault.jpg" alt="" loading="lazy" width="96" height="54">' : ""; }
  function ko(t) { var n = window.NexusContentTranslate; if (n && n.want) n.want([t]); return (n && n.text && n.text(t)) || ""; }
  function row(i) {
    var w = job(i), on = !!S.sel[i.id], k = ko(i.title);
    return '<li class="nfm-row' + (on ? " is-on" : "") + '">' + (w ? '<span class="nfm-state">' + esc(STAGES[w.at].replace("최종 ", "")) + "</span>" : '<label class="nfm-check"><input type="checkbox" data-nfm-pick="' + esc(i.id) + '"' + (on ? " checked" : "") + ' aria-label="' + esc(i.title) + ' 선택"></label>') +
      '<button type="button" class="nfm-open" data-nfm-id="' + esc(i.id) + '">' + thumb(i) + "<span><strong" + (k ? ' title="' + esc(i.title) + '"' : "") + ">" + esc(k || i.title) + "</strong><small>" + tag(i, S.country) + "</small><small>" + esc(category(i)) + (S.src === "video" ? " · 올린 지 " : " · 처음 잡힌 지 ") + hours(i.age_hours) + entered(i) + "</small></span>" +
      '<span class="nfm-rate">' + (S.src === "video" ? "<b>" + (i.rate_per_hour == null ? "—" : "+" + num(i.rate_per_hour)) + "</b><small>시간당" + (i.rate_basis === "average" ? " 평균" : "") + "</small>" : "<b>" + i.markets.length + "개국</b><small>검색어</small>") + "</span></button></li>";
  }
  function chips(l) {
    var n = {}, skip = {}; l.forEach(function (i) { var c = category(i); n[c] = (n[c] || 0) + 1; if (SKIP[i.kind]) skip[c] = 1; });
    var k = Object.keys(n).sort(function (a, b) { return (skip[a] || 0) - (skip[b] || 0) || n[b] - n[a]; });
    if (S.cat && !n[S.cat]) S.cat = "";
    return '<div class="nfm-chips" role="group" aria-label="분야">' + ['<button type="button" data-nfm-cat="" aria-pressed="' + !S.cat + '">전체 ' + l.length + "</button>"].concat(k.map(function (c) { return '<button type="button" data-nfm-cat="' + esc(c) + '" aria-pressed="' + (S.cat === c) + '">' + esc(c) + " " + n[c] + "</button>"; })).join("") + "</div>";
  }
  /* the world view starts from categories: how many, how many spread, and from which countries */
  function origin(l) {
    if (S.src !== "video") return chips(l);
    var by = {}, total = { n: 0, wide: 0, by: {} };
    l.forEach(function (i) {
      var k = category(i), r = by[k] = by[k] || { n: 0, wide: 0, by: {}, skip: !!SKIP[i.kind] };
      (r.skip ? [r] : [r, total]).forEach(function (x) { x.n += 1; if (i.markets.length > 1) x.wide += 1; (origins(i).length ? origins(i) : (i.charts || []).slice(0, 1)).forEach(function (c) { x.by[c] = (x.by[c] || 0) + 1; }); });
    });
    if (S.cat && !by[S.cat]) S.cat = "";
    var line = function (k, r) {
      var top = Object.keys(r.by).sort(function (a, b) { return r.by[b] - r.by[a]; }).slice(0, 3);
      return '<tr><th scope="row"><button type="button" data-nfm-cat="' + esc(k) + '" aria-pressed="' + (S.cat === k) + '">' + esc(k || "전체") + (r.skip ? " <small>제외</small>" : "") + "</button></th><td>" + r.n + "</td><td>" + (r.wide || '<span aria-hidden="true">·</span>') + '</td><td class="nfm-tops">' + (top.map(function (c) { return esc(nm(c)) + " " + r.by[c]; }).join(" · ") || "검색으로 발견") + "</td></tr>";
    };
    return '<table class="nfm-matrix"><caption>어떤 분야가 어디서 뜨는지. 분야를 누르면 지도와 목록이 그 분야만 보입니다.</caption><thead><tr><th scope="col">분야</th><th scope="col">영상</th><th scope="col">여러 나라</th><th scope="col">많이 뜬 나라</th></tr></thead><tbody>' + line("", total) +
      Object.keys(by).sort(function (a, b) { return by[a].skip - by[b].skip || by[b].n - by[a].n; }).map(function (k) { return line(k, by[k]); }).join("") + "</tbody></table>";
  }
  /* 분야 x 방향: every number opens exactly the videos it counted */
  function matrix(c) {
    var by = {}, sum = { n: 0 }, cols = FLOW.concat([["chart", "분야 차트만"]]);
    pool().forEach(function (i) {
      var f = flow(i, c); if (!f) return; var k = category(i), r = by[k] = by[k] || { n: 0, skip: !!SKIP[i.kind] };
      r.n += 1; r[f] = (r[f] || 0) + 1; if (!r.skip) { sum.n += 1; sum[f] = (sum[f] || 0) + 1; }
    });
    var kinds = Object.keys(by); if (!kinds.length) return "";
    cols = cols.filter(function (f) { return kinds.some(function (k) { return by[k][f[0]]; }); });
    if (S.cat && !by[S.cat]) S.cat = "";
    var line = function (k, r) {
      var cell = function (em, n) { return n ? '<button type="button" data-nfm-cell="' + em + '" data-nfm-of="' + esc(k) + '" aria-pressed="' + (S.cat === k && S.em === em) + '">' + n + "</button>" : '<span aria-hidden="true">·</span>'; };
      return '<tr><th scope="row"><button type="button" data-nfm-cell="" data-nfm-of="' + esc(k) + '" aria-pressed="' + (S.cat === k && !S.em) + '">' + esc(k || "전체") + " <small>" + r.n + (r.skip ? " 제외" : "") + "</small></button></th>" + cols.map(function (f) { return '<td class="nfm-' + f[0] + '">' + cell(f[0], r[f[0]]) + "</td>"; }).join("") + "</tr>";
    };
    return '<table class="nfm-matrix"><caption>분야별로 들어온 것과 나간 것. 숫자를 누르면 그 영상만 보입니다.</caption><thead><tr><th scope="col">분야</th>' + cols.map(function (f) { return '<th scope="col" class="nfm-' + f[0] + '">' + f[1] + "</th>"; }).join("") + "</tr></thead><tbody>" + line("", sum) +
      kinds.sort(function (a, b) { return by[a].skip - by[b].skip || by[b].n - by[a].n; }).map(function (k) { return line(k, by[k]); }).join("") + "</tbody></table>";
  }
  /* which countries are on the other end of the chosen direction */
  function partners(l, c) {
    if (S.em !== "in" && S.em !== "out") return "";
    var n = {}; l.forEach(function (i) { (S.em === "in" ? origins(i) : [].concat.apply([], i.route.slice(1).map(function (s) { return s.markets; }))).forEach(function (x) { n[x] = (n[x] || 0) + 1; }); });
    var k = Object.keys(n).sort(function (a, b) { return n[b] - n[a]; });
    return k.length ? '<p class="nfm-from nfm-' + S.em + '">' + (S.em === "in" ? "먼저 뜬 나라: " : "나중에 뜬 나라: ") + k.slice(0, 6).map(function (x) { return esc(nm(x)) + " " + n[x]; }).join(" · ") + "</p>" : "";
  }
  function listOf(l, empty) {
    var v = l.filter(function (i) { return !S.cat || category(i) === S.cat; }), top = v.filter(function (i) { return !job(i); }).slice(0, 5);
    return { top: top.length ? '<button type="button" class="nfm-btn" data-nfm-top="' + esc(top.map(function (i) { return i.id; }).join("\n")) + '">상위 ' + top.length + "개 선택</button>" : "", html: v.length ? '<ol class="nfm-list">' + v.slice(0, 30).map(row).join("") + "</ol>" + (v.length > 30 ? '<p class="nfm-note">빠른 순서로 30개까지 보여 줍니다. 전체 ' + v.length + "개.</p>" : "") : '<p class="nfm-empty">' + esc(empty) + "</p>" };
  }
  /* automatic: the home PC does everything up to the final approval. By hand: the topic opens in the studio. */
  function choices(attr) {
    var b = function (kind, label, main) { return '<button type="button" class="nfm-btn' + (main ? " is-main" : "") + '" data-nfm-' + attr + '="' + kind + '">' + label + "</button>"; }, video = S.src === "video";
    return (video ? b("auto", "쇼츠 자동 제작", true) : "") + b("video", "쇼츠 직접 제작", !video) + b("blog", "블로그 직접 쓰기");
  }
  function makes(i) {
    var w = job(i);
    if (!w) return choices("make");
    if (w.auto && w.at === 1) return '<button type="button" class="nfm-btn" data-goto="review">제작 상태 보기</button>';
    return w.at === 1 ? '<button type="button" class="nfm-btn is-main" data-nfm-studio>제작 이어가기</button>' : w.at === 2 ? '<button type="button" class="nfm-btn is-main" data-goto="review">완성본 보고 승인하기</button>' : '<button type="button" class="nfm-btn is-main" data-goto="publishing">게시 상태 보기</button>';
  }
  function home() {
    var l = ranked(), good = useful(l), pool = S.cat ? l : good, next = wider(), a = listOf(pool, S.src === "video" ? "최근 " + S.max + "시간에 올라왔거나 새로 뜬 소재가 없습니다." : whyEmpty());
    if (!pool.length && next) a.html += '<button type="button" class="nfm-btn is-main" data-nfm-max="' + next + '">' + next + "시간으로 보기 (" + useful(ranked(next)).length + "개)</button>";
    return '<div class="nfm-head"><h3>' + (S.src === "video" ? "지금 만들 소재" : "여러 나라로 번진 검색어") + "</h3>" + a.top + "</div>" + (l.length ? origin(l) : "") + (S.cat || !l.length || S.src === "video" ? "" : '<p class="nfm-note">' + (S.src === "video" ? "음악·예고편·경기" : "경기·날씨·새해") + "를 뺀 " + good.length + "개입니다.</p>") + a.html;
  }
  function seen(c) {
    return shown().filter(function (i) { var f = flow(i, c); return f && (!S.em || f === S.em); }).sort(function (x, y) { return S.src === "video" ? (y.rate_per_hour || 0) - (x.rate_per_hour || 0) : y.markets.length - x.markets.length; });
  }
  /* the videos of the list this one was opened from, in the same order */
  function siblings() {
    var b = S.back || {}, old = { cat: S.cat, em: S.em }; S.cat = b.cat || ""; S.em = b.em || "";
    var l = b.country ? seen(b.country) : S.cat ? ranked().filter(function (i) { return category(i) === S.cat; }) : useful(ranked());
    S.cat = old.cat; S.em = old.em; return l;
  }
  function pager(i) {
    var l = siblings(), k = l.map(function (x) { return x.id; }).indexOf(i.id); if (k < 0 || l.length < 2) return "";
    var b = function (n, label) { return '<button type="button" class="nfm-btn" data-nfm-step="' + (l[n] ? esc(l[n].id) : "") + '"' + (l[n] ? "" : " disabled") + ">" + label + "</button>"; };
    return '<div class="nfm-pager" role="group" aria-label="목록에서 이동">' + b(k - 1, "← 이전") + "<span>" + (k + 1) + " / " + l.length + "</span>" + b(k + 1, "다음 →") + "</div>";
  }
  function country() {
    var c = S.country, l = seen(c);
    var h = matrix(c), v = l.filter(function (i) { return !S.cat || category(i) === S.cat; }), a = listOf(l, "해당하는 소재가 없습니다."); h += partners(v, c);
    return '<div class="nfm-head"><h3>' + esc(nm(c)) + "에서 보이는 것</h3>" + a.top + "</div>" + h + a.html;
  }
  function spark(i) {
    var h = i.history || []; if (h.length < 2) return '<p class="nfm-note">아직 한 번만 측정돼 증가 곡선이 없습니다.</p>';
    var t0 = Date.parse(i.published_at), t1 = Date.parse(h[h.length - 1][0]), top = Math.max.apply(null, h.map(function (x) { return x[1]; })) || 1;
    var p = [[4, 56]].concat(h.map(function (x) { return [4 + 392 * (Date.parse(x[0]) - t0) / Math.max(1, t1 - t0), 56 - 48 * x[1] / top]; }));
    return '<svg class="nfm-spark" viewBox="0 0 400 62" role="img" aria-label="올린 뒤 조회수 증가 곡선"><path class="ax" d="M4 57H396"/><path class="ln" d="M' + p.map(function (x) { return x[0].toFixed(1) + " " + x[1].toFixed(1); }).join("L") + '"/>' + p.slice(1).map(function (x) { return '<circle cx="' + x[0].toFixed(1) + '" cy="' + x[1].toFixed(1) + '" r="3"/>'; }).join("") + "</svg>";
  }
  function detail(i) {
    var X = window.NexusExperts; if (X) X.load();
    var video = S.src === "video", ratio = i.subscribers ? i.views / i.subscribers : null, why = [], w = job(i);
    if (video) {
      why.push("올린 지 " + hours(i.age_hours) + (i.age_hours <= 48 ? ". 지난 기록에서 이 나이대 영상은 10개 중 " + odds(i.age_hours) + "개가 하루 안팎에 2배로 컸습니다." : entered(i) + ". 이틀이 넘은 영상이 얼마나 더 크는지는 아직 기록이 없습니다."));
      if (ratio >= 3) why.push("조회수가 구독자의 " + Math.round(ratio).toLocaleString("ko-KR") + "배입니다. 구독자가 아닌 사람들에게도 많이 퍼졌습니다.");
      if (all(i).indexOf("KR") < 0 && (i.charts || []).indexOf("KR") < 0) why.push("한국 차트에는 아직 없습니다.");
    } else why.push("검색어만으로는 왜 뜨는지 알 수 없습니다. 의뢰하기 전에 검색 결과를 확인하세요.");
    if (i.route.length === 1 && all(i).length > 1) why.push(names(all(i), 5) + "에서 같은 때 발견돼 어디가 먼저인지 알 수 없습니다.");
    if (i.started_before_window) why.push("자료를 읽은 기간 이전에 이미 떠 있었을 수 있습니다.");
    var media = !video ? "" : S.play ? '<div class="nfm-media' + (i.duration_seconds <= 180 ? " is-short" : "") + '"><iframe src="https://www.youtube-nocookie.com/embed/' + esc(i.id) + '?autoplay=1&playsinline=1" title="원본 영상" allow="autoplay; encrypted-media; picture-in-picture" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe></div>'
      : '<button type="button" class="nfm-media" data-nfm-play aria-label="원본 영상 재생"><img src="https://i.ytimg.com/vi/' + esc(i.id) + '/hqdefault.jpg" alt=""><span>▶ 원본 재생</span></button>';
    return '<div class="nfm-head"><button type="button" class="nfm-btn" data-nfm-back>목록</button>' + pager(i) + '<a class="nfm-btn" href="' + esc(i.url) + '" target="_blank" rel="noopener noreferrer">' + (video ? "원문 열기" : "검색 결과 보기") + " ↗</a></div>" + media +
      '<h4 class="nfm-title" data-ko-original="' + esc(i.title) + '">' + esc(ko(i.title) || i.title) + "</h4>" + (ko(i.title) ? '<p class="nfm-note">' + esc(i.title) + "</p>" : "") + '<p class="nfm-note">' + esc(category(i)) + " · " + esc(where(i)) + "</p>" +
      (video ? '<dl class="nfm-kpi"><div><dt>조회수</dt><dd>' + num(i.views) + "</dd></div><div><dt>시간당" + (i.rate_basis === "average" ? " 평균" : "") + "</dt><dd>" + (i.rate_per_hour == null ? "측정 중" : "+" + num(i.rate_per_hour)) + "</dd></div><div><dt>올린 지</dt><dd>" + hours(i.age_hours) + "</dd></div><div><dt>구독자의</dt><dd>" + (ratio == null ? "미상" : ratio < 0.1 ? "0.1배 미만" : (ratio >= 10 ? Math.round(ratio).toLocaleString("ko-KR") : ratio.toFixed(1)) + "배") + "</dd></div></dl>" + spark(i) : "") +
      (i.route.length > 1 ? '<h5>퍼진 순서</h5><ol class="nfm-route">' + i.route.map(function (s, k) { return '<li class="' + (k ? "nfm-in" : "nfm-out") + '"><b>' + (k + 1) + "</b><span>" + esc(names(s.markets)) + "</span><small>" + (k ? s.after_hours + "시간 뒤 · " : "") + clock(s.at) + "</small></li>"; }).join("") + "</ol>" : "") +
      (video && X ? X.details(i.id).replace('<div class="nx-detail">', '<div class="nx-detail"><h5>전문가 의견</h5>') : "") + '<h5>판단 근거</h5><ul class="nfm-why">' + why.map(function (t) { return "<li>" + esc(t) + "</li>"; }).join("") + "</ul>" +
      (w ? '<p class="nfm-note">현재 상태: ' + esc(w.label) + "</p>" : "") + '<div class="nfm-acts">' + makes(i) + "</div>" + (FAILED[norm(i.title)] && !w ? '<p class="nfm-note" role="alert">' + esc(FAILED[norm(i.title)]) + "</p>" : "") + '<p class="nfm-note">' + (video && !w ? "자동 제작은 집 PC가 대본과 아나운서 영상까지 만듭니다. 약 10분 걸립니다. " : "") + "게시는 완성본을 보고 최종 승인한 뒤에만 진행됩니다.</p>" + pager(i);
  }

  /* ---------- layout ---------- */
  function section() { return document.querySelector('[data-ngi-pane="map"] .ngi-market-map'); }
  function put(id, parent, before, tagName) {
    var el = document.getElementById(id);
    if (!el || el.parentElement !== parent) { if (el) el.remove(); el = document.createElement(tagName || "div"); el.id = id; parent.insertBefore(el, before || null); }
    return el;
  }
  function set(el, html) { if (el.__html !== html) { el.__html = html; el.innerHTML = html; } }
  function hello() { var i = useful(ranked())[0]; return !i ? whyEmpty() : S.src === "video" ? "지금 가장 먼저 볼 소재는 '" + (ko(i.title) || i.title).slice(0, 40) + "'입니다. 시간당 " + num(i.rate_per_hour) + "회씩 늘고 있습니다." : "시차를 두고 다른 나라로 번진 검색어가 " + ranked().length + "개 있습니다."; }
  function sayCountry(c) {
    var k = count(c), b = shown().filter(function (i) { return flow(i, c); }).sort(function (x, y) { return (y.rate_per_hour || 0) - (x.rate_per_hour || 0); })[0];
    return eun(nm(c)) + " 들어온 것 " + k.in + "개, 나간 것 " + k.out + "개, 동시에 뜬 것 " + k.same + "개입니다." + (S.src === "video" ? (b ? " 가장 빠른 것은 '" + b.title.slice(0, 34) + "'입니다." : " 잡힌 소재가 없습니다.") : "");
  }
  function cellSay() {
    if (!S.country) return "";
    var label = { in: "들어온 것", out: "나간 것", same: "동시에 뜬 것", only: "여기서만 뜬 것", chart: "분야 차트에만 있는 것" }[S.em] || "보이는 것";
    return nm(S.country) + (S.cat ? " · " + S.cat : "") + " · " + label + " " + shown().filter(function (i) { var f = flow(i, S.country); return f && (!S.em || f === S.em); }).length + "개입니다.";
  }
  function top() {
    var n = jobs(), d = data(), age = since(); n[0] = d ? useful(ranked()).length : 0;
    var seg = function (attr, list, cur) { return '<div class="nfm-seg" role="group">' + list.map(function (x) { return '<button type="button" data-nfm-' + attr + '="' + x[0] + '" aria-pressed="' + (String(cur) === String(x[0])) + '">' + x[1] + "</button>"; }).join("") + "</div>"; };
    return '<ol class="nfm-rail" aria-label="제작 흐름">' + STAGES.map(function (s, k) { return '<li><button type="button" data-nfm-stage="' + k + '" class="' + (k === 2 && n[k] ? "is-wait" : n[k] ? "is-on" : "") + '"><i>' + n[k] + "</i><b>" + s + "</b><small>" + (k === 0 ? "소재" : k === 2 ? (n[k] ? "결정 필요" : "사람은 여기만") : "") + "</small></button></li>"; }).join("") + "</ol>" +
      (S.mode === "flow" ? '<div class="nfm-talk"><p aria-live="polite">' + esc(S.say || (d ? hello() : "")) + '</p><form data-nfm-ask><input type="text" autocomplete="off" aria-label="무엇을 볼지 쓰기" placeholder="예: 일본, 영국 나간 것, 가장 새로운 것"><button class="nfm-btn">보기</button></form></div>' : "") +
      '<div class="nfm-tools">' + seg("mode", [["flow", "흐름 지도"], ["market", "시장 지도"]], S.mode) + (S.mode === "flow" ? seg("src", [["video", "유튜브 영상"], ["search", "검색어"]], S.src) + (S.src === "video" ? seg("max", RANGES.map(function (h) { return [h, h + "시간" + (d ? " <small>" + useful(ranked(h)).length + "</small>" : "")]; }), S.max) : "") + collectButton() +
      (d ? '<span class="nfm-note">' + (d.collected_at ? "마지막 수집 " + clock(d.collected_at) + (age > 8 ? " (" + Math.round(age) + "시간 전)" : "") : "수집 기록 없음") + " · " + (S.src === "video" ? d.markets.length + "개 나라의 유튜브 차트" : d.markets.length + "개 나라의 인기 검색어") + (S.busy[S.src] ? " · 새로 확인 중" : "") + "</span>" : "") : "") + "</div>";
  }
  function bar() {
    if (!data()) return "";
    if (S.country && !S.id) { var k = count(S.country); return '<div class="nfm-bal">' + FLOW.map(function (f) { return '<button type="button" class="nfm-' + f[0] + (S.em && S.em !== f[0] ? " is-off" : "") + '" style="--n:' + Math.max(1, k[f[0]]) + '" data-nfm-em="' + f[0] + '" aria-pressed="' + (S.em === f[0]) + '"><b>' + k[f[0]] + "</b><small>" + f[1] + "</small></button>"; }).join("") + '</div><button type="button" class="nfm-btn" data-nfm-world>세계 전체 보기</button>'; }
    if (S.id) return '<button type="button" class="nfm-btn" data-nfm-world>세계 전체 보기</button>';
    var l = data().markets.map(function (c) { return [c, count(c)]; }).sort(function (a, b) { return S.src === "video" ? b[1].sum - a[1].sum : b[1].out - a[1].out; }).slice(0, 5);
    if (!l.some(function (x) { return S.src === "video" ? x[1].sum : x[1].out; })) return "";
    return '<div class="nfm-head"><h3>나라 순위</h3><small class="nfm-note">' + (S.src === "video" ? "인기 차트 영상의 시간당 조회수 합" : "먼저 뜬 뒤 다른 나라로 번진 검색어 수") + '</small></div><ol class="nfm-rank">' + l.map(function (x, n) { return '<li><button type="button" data-nfm-country="' + x[0] + '"><small>' + (n + 1) + " " + esc(nm(x[0])) + "</small><b>" + (S.src === "video" ? "+" + num(x[1].sum) : x[1].out + "개") + "</b></button></li>"; }).join("") + '</ol><p class="nfm-note">' + (S.src === "video" ? "원 안 숫자는 그 나라 차트에 지금 있는 소재 수입니다(음악·예고편·경기 제외). " + (data().markets.length > 20 ? "큰 원은 조회수가 가장 빨리 느는 나라들과 한국이고, 작은 점도 누르면 열립니다. " : "") : "") + "↓는 다른 나라에서 먼저 뜬 뒤 들어온 것, ↑는 여기서 먼저 뜬 것입니다. " + '나라별 차트에서 처음 발견된 순서입니다. 실제 이동이나 원인을 증명하지는 않습니다.</p>';
  }
  function panel() {
    var d = data(), i = find(S.id);
    if (!d) return S.error[S.src] ? '<p class="nfm-empty" role="alert">' + esc(S.error[S.src]) + ' <button type="button" class="nfm-btn" data-nfm-reload>다시 불러오기</button></p>' : '<p class="nfm-empty" role="status">나라별 흐름을 불러오는 중입니다. 처음 한 번은 10초 넘게 걸릴 수 있습니다.</p>';
    return i ? detail(i) : S.country ? country() : home();
  }
  function bulk() { var n = Object.keys(S.sel).length; return n ? "<b>" + n + '개 선택</b>' + choices("bulk") + '<button type="button" class="nfm-btn" data-nfm-clear>선택 해제</button>' : ""; }
  function render() {
    var m = section(); if (!m) return;
    var host = m.parentElement, side = m.querySelector(".ngi-map-side"), column = m.querySelector(".ngi-map-column"); if (!side || !column) return;
    var on = S.mode === "flow";
    if (m.classList.contains("nfm-on") !== on) m.classList.toggle("nfm-on", on);
    var t = put("nfm-top", host, m), focused = t.contains(document.activeElement) && document.activeElement.tagName === "INPUT", typed = focused ? document.activeElement.value : "";
    set(t, top());
    if (focused) { var q = t.querySelector("input"); if (q && document.activeElement !== q) { q.value = typed; q.focus(); } }
    set(put("nfm-bar", column), on ? bar() : "");
    set(put("nfm-panel", side, side.firstChild, "section"), on ? panel() : "");
    var b = put("nfm-bulk", side); set(b, on ? bulk() : ""); b.hidden = !b.innerHTML;
    if (!m.__nfm) {
      m.__nfm = true;
      /* On the flow map a country press only changes this view; the market analysis request stays on 시장 지도. */
      ["click", "keydown"].forEach(function (type) {
        m.addEventListener(type, function (e) {
          if (S.mode !== "flow" || (type === "keydown" && e.key !== "Enter" && e.key !== " ")) return;
          var c = e.target instanceof Element ? e.target.closest(".ngi-map-stage [data-map-country]") : null; if (!c) return;
          e.preventDefault(); e.stopPropagation(); pickCountry(String(c.getAttribute("data-map-country") || "").toUpperCase());
        });
      });
    }
    paintMap();
  }

  /* ---------- actions ---------- */
  function go(next, text) { S.country = ""; S.id = ""; S.cat = ""; S.em = ""; S.play = false; Object.keys(next || {}).forEach(function (k) { S[k] = next[k]; }); S.say = text || ""; render(); }
  function pickCountry(c) {
    if (!data()) return;
    if (data().markets.indexOf(c) < 0) { S.say = eun(nm(c)) + (S.src === "video" ? " 유튜브 차트를 수집하지 않는 나라입니다. '검색어'에서 볼 수 있는지 확인해 보세요." : " 검색어를 수집하지 않는 나라입니다."); render(); return; }
    var cat = S.cat && pool().some(function (i) { return flow(i, c) && category(i) === S.cat; }) ? S.cat : "";
    go({ country: c, cat: cat }); S.say = cat ? cellSay() : sayCountry(c); render();
  }
  function openItem(id) {
    var i = find(id); if (!i) return; var back = { country: S.country, cat: S.cat, em: S.em };
    go({ id: id, back: back }, heard(i)); if (S.id === id) near();
  }
  function near() { var p = document.getElementById("nfm-panel"); if (p && (window.innerWidth < 1100 || p.getBoundingClientRect().top < 0)) p.scrollIntoView({ block: "start" }); }
  function step(id) { var i = find(id); if (i) { go({ id: id, back: S.back }, heard(i)); near(); } }
  function heard(i) {
    return i.route.length > 1 ? names(origins(i), 3) + "에서 먼저 발견되고 " + i.route[1].after_hours + "시간 뒤 " + names(i.route[1].markets, 3) + "에서 발견됐습니다." : "";
  }
  function request(list, format) {
    if (!list.length) return;
    S.sel = {}; render();
    if (format === "auto") {
      document.dispatchEvent(new CustomEvent("nexus:auto-make", { detail: { items: list.map(function (i) {
        var codes = all(i), many = i.route.length > 1;
        return { title: i.title.slice(0, 300), title_ko: ko(i.title).slice(0, 300), category: category(i).slice(0, 60), url: i.url, age_hours: Math.round(i.age_hours * 10) / 10, views: i.views || 0, rate_per_hour: Math.round(i.rate_per_hour || 0),
          first: many ? origins(i).slice(0, 3).map(nm) : [], then: many ? [].concat.apply([], i.route.slice(1).map(function (s) { return s.markets; })).slice(0, 4).map(nm) : [], markets: many ? [] : codes.slice(0, 5).map(nm), countries: codes.length, in_korea: codes.indexOf("KR") >= 0 || (i.charts || []).indexOf("KR") >= 0 };
      }) } }));
      return;
    }
    document.dispatchEvent(new CustomEvent("nexus:studio-queue", { detail: { items: list.map(function (i) {
      return { topic: i.title, platform: i.network === "youtube" ? "YouTube" : "Google Trends", region: origins(i)[0] || (i.charts || [])[0] || (i.found_by_search || [])[0] || "", category: i.category || "", sourceName: i.network === "youtube" ? "YouTube" : "Google Trends", sourceUrl: i.url, format: format };
    }) } }));
  }
  function ask(q) {
    q = String(q || "").trim(); if (!q || !data()) return;
    if (/승인/.test(q)) { var n = jobs()[2]; S.say = n ? "최종 승인을 기다리는 것이 " + n + "개 있습니다. 위의 '최종 승인'을 누르면 보고 결정할 수 있습니다." : "승인을 기다리는 것이 없습니다."; render(); return; }
    var code = Object.keys(NAMES).filter(function (c) { return q.indexOf(NAMES[c]) >= 0; }).sort(function (a, b) { return NAMES[b].length - NAMES[a].length; })[0];
    var em = /들어온|유입/.test(q) ? "in" : /나간|퍼진/.test(q) ? "out" : /동시/.test(q) ? "same" : "";
    if (code) { pickCountry(code); if (S.country === code && em) { S.em = em; S.say = nm(code) + " " + { in: "들어온 것", out: "나간 것", same: "동시에 뜬 것" }[em] + " " + count(code)[em] + "개입니다."; render(); } return; }
    if (/새로운|최신/.test(q)) { var f = useful(ranked()).slice().sort(function (a, b) { return a.age_hours - b.age_hours; })[0]; if (f) { openItem(f.id); S.say = "가장 새로운 소재입니다. " + hours(f.age_hours) + " 됐습니다."; render(); } return; }
    var word = norm(q), hit = items().filter(function (i) { return norm(i.title + " " + category(i)).indexOf(word) >= 0; })[0];
    var cat = ranked().map(category).filter(function (c) { return norm(c).indexOf(word) >= 0; })[0];
    if (cat) go({ cat: cat }, cat + " 소재입니다."); else if (hit) openItem(hit.id); else { S.say = "'" + q + "'에 맞는 소재가 없습니다. 나라 이름, 분야, '들어온 것', '새로운 것', '승인'으로 써 보세요."; render(); }
  }

  /* ---------- loading: show the last result at once, then replace it ---------- */
  function load(force) {
    var s = S.src; if (S.mode !== "flow" || S.busy[s] || (!force && Date.now() - (S.asked[s] || 0) < FRESH)) return;
    if (!S.data[s]) { try { var c = JSON.parse(window.localStorage.getItem(CACHE + s) || "null"); if (c && Array.isArray(c.items) && Array.isArray(c.markets)) { S.data[s] = c; MEMO = {}; } } catch (e) { /* no saved result */ } }
    S.busy[s] = true; S.asked[s] = Date.now(); S.error[s] = "";
    document.dispatchEvent(new CustomEvent("nexus:spread-map-request", { detail: { source: s } })); render();
  }
  document.addEventListener("nexus:spread-map-result", function (e) {
    var d = (e && e.detail) || {}, s = d.source || "video"; S.busy[s] = false;
    if (d.ok && d.data && Array.isArray(d.data.items) && Array.isArray(d.data.markets)) {
      S.data[s] = d.data; MEMO = {}; if (S.src === s && S.id && !find(S.id)) S.id = "";
      try { window.localStorage.setItem(CACHE + s, JSON.stringify(d.data)); } catch (err) { /* storage full or blocked: next open waits again */ }
    } else S.error[s] = "나라별 흐름을 불러오지 못했습니다.";
    render();
  });
  document.addEventListener("nexus:experts-ready", function () { if (S.id) render(); });
  document.addEventListener("nexus:auto-make-changed", function () { var m = section(); if (m && m.offsetParent && !S.play) render(); });
  document.addEventListener("nexus:titles-translated", function () { var m = section(); if (m && m.offsetParent) render(); });
  document.addEventListener("nexus:flow-hit", function (e) {
    var h = (e && e.detail) || {}; if (S.mode !== "flow") return;
    if (h.kind === "arc") { S.say = nm(h.from) + "에서 먼저 발견되고 " + nm(h.to) + "에서 나중에 발견된 것 " + h.topics.length + "개: " + h.topics.slice(0, 2).map(function (t) { return t.slice(0, 30); }).join(", ") + (h.topics.length > 2 ? " 외" : ""); render(); }
    else if (h.code) pickCountry(h.code);
  });
  document.addEventListener("submit", function (e) { var f = e.target; if (f instanceof Element && f.matches("[data-nfm-ask]")) { e.preventDefault(); ask(f.querySelector("input").value); } });
  document.addEventListener("change", function (e) {
    var t = e.target, id = t instanceof Element ? t.getAttribute("data-nfm-pick") : null; if (!id) return;
    if (t.checked) S.sel[id] = 1; else delete S.sel[id]; render();
  });
  document.addEventListener("click", function (e) {
    var b = e.target instanceof Element ? e.target.closest("#nfm-top button, #nfm-bar button, #nfm-panel button, #nfm-bulk button") : null; if (!b) return;
    var a = function (n) { return b.getAttribute("data-nfm-" + n); }, has = function (n) { return b.hasAttribute("data-nfm-" + n); }, i = find(S.id);
    if (has("mode")) { S.mode = a("mode"); try { window.localStorage.setItem("nexus-map-lens", S.mode); } catch (x) { /* not remembered */ } S.say = ""; render(); load(false); }
    else if (has("src")) { S.src = a("src"); S.sel = {}; go({}); load(false); }
    else if (has("max")) { S.max = Number(a("max")); MEMO = {}; go(S.country ? { country: S.country } : {}); }
    else if (has("country")) pickCountry(a("country"));
    else if (has("step")) step(a("step"));
    else if (has("id")) openItem(a("id"));
    else if (has("cat")) { S.cat = a("cat"); render(); }
    else if (has("cell")) { S.cat = a("of"); S.em = a("cell"); S.say = cellSay(); render(); }
    else if (has("em")) { S.em = S.em === a("em") ? "" : a("em"); S.say = cellSay(); render(); }
    else if (has("world")) go({});
    else if (has("back")) { var p = S.back || {}; go(p, p.country ? sayCountry(p.country) : ""); }
    else if (has("play")) { S.play = true; render(); }
    else if (has("collect")) { if (C.state === "unconfigured" || Date.parse(C.next) > Date.now()) S.say = collectSay(); else collectCall("start"); render(); }
    else if (has("reload")) load(true);
    else if (has("top")) { a("top").split("\n").forEach(function (x) { S.sel[x] = 1; }); render(); }
    else if (has("clear")) { S.sel = {}; render(); }
    else if (has("bulk")) request(Object.keys(S.sel).map(find).filter(Boolean), a("bulk"));
    else if (has("make") && i) { b.disabled = true; request([i], a("make")); }
    else if (has("studio") && i) { var s = document.querySelector('.nav [data-view="studio"]'); if (s) s.click(); try { window.NexusProductionBoard.openTopic(i.title, ""); } catch (x) { /* the studio itself is open */ } }
    else if (has("stage")) { var k = Number(a("stage")); if (!k) go({}); else { var v = ["", "studio", "review", "publishing", "analytics"][k], n = document.querySelector('.nav [data-view="' + v + '"]'); if (n) n.click(); } }
  });

  document.addEventListener("keydown", function (e) { /* left and right move through the list while a video is open */
    if (!S.id || e.altKey || e.ctrlKey || e.metaKey || (e.key !== "ArrowLeft" && e.key !== "ArrowRight")) return;
    var t = e.target, p = document.getElementById("nfm-panel"); if (!p || !p.offsetParent || (t instanceof Element && t.closest("input,select,textarea,[role=slider],svg,canvas,.ngi-map-column"))) return;
    var b = p.querySelectorAll(".nfm-pager button")[e.key === "ArrowLeft" ? 0 : 1]; if (b && !b.disabled) { e.preventDefault(); step(b.getAttribute("data-nfm-step")); }
  });

  var wait = null;
  function mount() {
    var pane = document.querySelector('[data-ngi-pane="map"]'), m = section(); if (!pane || !m || pane.hidden) return;
    var stale = !document.getElementById("nfm-top") || !m.querySelector("#nfm-panel") || handles().some(function (h) { return !h.__nfm; });
    if (stale) render();
    load(false);
    if (!C.asked && S.mode === "flow") { C.asked = true; collectCall("status"); }
  }
  new MutationObserver(function () { clearTimeout(wait); wait = setTimeout(mount, 120); }).observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ["hidden"] });
  setInterval(function () { if (!document.hidden && document.getElementById("nfm-top") && !document.querySelector('[data-ngi-pane="map"][hidden]') && !S.play) render(); }, 15000);
  mount();
  window.NexusFlowMap = { _state: S, _flows: mapFlows, names: NAMES };
})();
