/* 확산 지도: one map that answers "무엇이 어느 나라에서 떠서 어디로 갔나".
   - Data: GET /spread-map (stored observations only). This file never calls the network; the page's
     own api() answers the nexus:spread-map-request event.
   - An arrow is the order in which country charts first showed a video, not proof of movement.
   - Country pressed: what came in / went out / started there. Video pressed: content, route, and the
     existing 제작 → 승인 → 게시 screens. Final approval stays on the review screen. */
(function () {
  "use strict";
  var ID = "nx-spread-map";
  var GEO = window.NEXUS_SPREAD_LAND;
  if (!GEO) return;
  var NAMES = { KR: "한국", US: "미국", JP: "일본", GB: "영국", CA: "캐나다", AU: "호주", DE: "독일", FR: "프랑스", ES: "스페인", IT: "이탈리아", BR: "브라질", MX: "멕시코", IN: "인도", ID: "인도네시아" };
  /* true position of the country, and where its marker is drawn (Europe is spread out so it can be read and pressed) */
  var AT = { KR: [127.8, 36.4], US: [-98, 39], JP: [138.5, 36.5], GB: [-1.8, 53], CA: [-104, 57], AU: [134, -25], DE: [10.4, 51], FR: [2.4, 46.6], ES: [-3.7, 40.2], IT: [12.5, 42.8], BR: [-52, -10], MX: [-102, 23.5], IN: [79, 22], ID: [113.5, -1.5] };
  var DRAW = { CA: [28, 24], US: [36, 56], MX: [40, 104], GB: [129, 35], FR: [124, 65], ES: [129, 95], DE: [199, 36], IT: [201, 72], KR: [300, 64], JP: [339, 86], IN: [259, 104], ID: [301, 134], AU: [336, 170] };
  var SIDE = { GB: "l", FR: "l", ES: "l", DE: "r", IT: "r", CA: "r", US: "b", MX: "b", BR: "r", KR: "t", JP: "b", IN: "l", ID: "l", AU: "b" };
  var KIND = { music: "음악", trailer: "예고편", sports: "경기" };
  var state = { data: null, loading: false, error: "", max: 48, all: true, country: "", flow: "in", id: "", play: false, askedAt: 0, showOld: false, w: 340 };
  var calm = false;
  try { calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) { calm = false; }

  function esc(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function name(c) { return NAMES[c] || c; }
  function merc(a) { return Math.log(Math.tan(Math.PI / 4 + a * Math.PI / 360)) * 180 / Math.PI; }
  function truePt(c) { var p = AT[c]; return p ? [(p[0] - GEO.lon0) * GEO.scale, (GEO.top - merc(p[1])) * GEO.scale] : null; }
  function pt(c) { return DRAW[c] || truePt(c); }
  function num(v) {
    if (v == null) return "측정 중";
    if (v >= 1e8) return (v / 1e8).toFixed(1) + "억";
    if (v >= 1e4) return (v / 1e4).toFixed(v >= 1e5 ? 0 : 1) + "만";
    return Number(v).toLocaleString("ko-KR");
  }
  function hours(h) { return h < 1 ? "1시간 이내" : (h < 48 ? Math.round(h) + "시간" : Math.round(h / 24) + "일"); }
  function clock(iso) {
    var d = new Date(iso); if (isNaN(d)) return "시각 미상";
    return (d.getMonth() + 1) + "/" + d.getDate() + " " + String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
  }
  function names(list) { return list.map(name).join(", "); }
  function norm(v) { return String(v || "").toLowerCase().replace(/\s+/g, " ").trim(); }

  function stepOf(item, code) { for (var i = 0; i < item.route.length; i++) if (item.route[i].markets.indexOf(code) >= 0) return i; return -1; }
  /* Countries of the first run were found together, so none of them is singled out as the origin:
     every one of them gets a line to each later country. */
  function origins(item) { return item.route[0] ? item.route[0].markets : []; }
  function pool() {
    return (state.data ? state.data.items : []).filter(function (i) {
      return i.age_hours <= state.max && (state.all || i.kind === "video");
    });
  }
  function active(item, code) { return item.markets.some(function (m) { return m.code === code && m.active; }); }
  function flows(code) {
    var out = { in: [], out: [], same: [], here: [] };
    pool().forEach(function (i) {
      var s = stepOf(i, code); if (s < 0) return;
      if (s > 0) out.in.push(i); else if (i.route.length > 1) out.out.push(i); else if (i.markets.length > 1) out.same.push(i); else out.here.push(i);
    });
    return out;
  }
  function current() { return state.id && state.data ? state.data.items.filter(function (i) { return i.id === state.id; })[0] : null; }

  /* ---------- map ---------- */
  function curve(a, b) {
    var p = pt(a), q = pt(b); if (!p || !q) return "";
    var dx = q[0] - p[0], dy = q[1] - p[1], d = Math.hypot(dx, dy) || 1, r = (state.w < 560 ? 14 : 18) * GEO.w / state.w;
    var mx = (p[0] + q[0]) / 2, my = (p[1] + q[1]) / 2 - Math.min(46, d * 0.24);
    var a1 = Math.hypot(mx - p[0], my - p[1]) || 1, a2 = Math.hypot(q[0] - mx, q[1] - my) || 1;
    return "M" + (p[0] + (mx - p[0]) / a1 * r).toFixed(1) + " " + (p[1] + (my - p[1]) / a1 * r).toFixed(1) +
      "Q" + mx.toFixed(1) + " " + my.toFixed(1) + " " + (q[0] - (q[0] - mx) / a2 * (r * 1.15)).toFixed(1) + " " + (q[1] - (q[1] - my) / a2 * (r * 1.15)).toFixed(1);
  }
  function edges(items, code, dir) {
    var by = {};
    items.forEach(function (i) {
      i.route.slice(1).forEach(function (s) {
        s.markets.forEach(function (to) {
          if (code && dir === "in" && to !== code) return;
          origins(i).forEach(function (from) {
            if (code && dir === "out" && from !== code) return;
            var k = from + ">" + to; (by[k] = by[k] || { a: from, b: to, n: 0 }).n += 1;
          });
        });
      });
    });
    return Object.keys(by).map(function (k) { return by[k]; }).sort(function (x, y) { return y.n - x.n; });
  }
  function mapView() {
    var item = current(), lines = [], marks = {}, title, note, codes = (state.data ? state.data.markets : []).filter(pt);
    if (item) {
      title = "이 영상이 퍼진 순서";
      note = item.route.length > 1 ? "번호는 나라별 인기 차트에서 처음 발견된 순서입니다. 같은 번호는 같은 때 발견돼 어디가 먼저인지 알 수 없습니다." : (item.markets.length ? "아직 다른 나라 차트로 넘어간 기록이 없습니다." : "검색으로 찾은 영상이라 어느 나라에서 뜨는지는 확인되지 않았습니다.");
      item.markets.forEach(function (m) { var s = stepOf(item, m.code); marks[m.code] = { text: s + 1, cls: (s ? "is-in" : "is-first") + (m.active ? "" : " is-gone") }; });
      lines = edges([item]);
    } else if (state.country) {
      var f = flows(state.country), list = f[state.flow];
      title = name(state.country) + (state.flow === "in" ? "로 들어온 것" : state.flow === "out" ? "에서 나간 것" : state.flow === "same" ? "과 다른 나라에서 동시에 뜬 것" : "에서만 뜨는 것");
      note = state.flow === "here" ? "다른 나라 차트에서는 아직 발견되지 않은 영상입니다." : state.flow === "same" ? "같은 수집에서 여러 나라에 함께 발견돼 순서를 알 수 없습니다. 숫자는 함께 뜬 영상 수입니다." : "숫자는 영상 수입니다. 선이 굵을수록 많습니다.";
      lines = state.flow === "in" || state.flow === "out" ? edges(list, state.country, state.flow) : [];
      codes.forEach(function (c) { marks[c] = { text: "", cls: "is-dim" }; });
      lines.forEach(function (l) { var other = state.flow === "in" ? l.a : l.b; if (other !== state.country) marks[other] = { text: l.n, cls: state.flow === "in" ? "is-first" : "is-in" }; });
      if (state.flow === "same") list.forEach(function (i) { i.markets.forEach(function (m) { if (m.code !== state.country && marks[m.code]) marks[m.code] = { text: (Number(marks[m.code].text) || 0) + 1, cls: "is-first" }; }); });
      marks[state.country] = { text: list.length, cls: "is-sel" };
    } else {
      var items = pool();
      title = "지금 어디서 뜨고, 어디로 퍼지나";
      note = "원 안의 숫자는 지금 그 나라 인기 차트에 있는 영상 수, 화살표는 많이 건너간 길입니다. 나라를 누르면 들어온 것과 나간 것이 나옵니다.";
      codes.forEach(function (c) { var n = items.filter(function (i) { return active(i, c); }).length; marks[c] = { text: n, cls: n ? "is-first" : "is-dim" }; });
      lines = edges(items).slice(0, 8);
    }
    var most = Math.max.apply(null, [1].concat(lines.map(function (l) { return l.n; })));
    var land = '<path class="nsm-land" d="' + GEO.land + '"/>' + Object.keys(GEO.c).map(function (c) {
      return '<path class="nsm-c' + (marks[c] && !/is-dim/.test(marks[c].cls) ? " is-lit" : (codes.indexOf(c) >= 0 ? " is-cov" : "")) + '" d="' + GEO.c[c] + '"/>';
    }).join("");
    var lead = codes.filter(function (c) { return DRAW[c] && marks[c]; }).map(function (c) {
      var a = truePt(c), b = pt(c); return '<path class="nsm-lead" d="M' + a[0].toFixed(1) + " " + a[1].toFixed(1) + "L" + b[0] + " " + b[1] + '"/>';
    }).join("");
    var arcs = lines.map(function (l, i) {
      var d = curve(l.a, l.b); if (!d) return "";
      var thin = Math.min(1, 430 / state.w), w = ((lines.length > 9 ? 0.7 : 1.1) + (most > 1 ? 1.5 * l.n / most : 0.3)) * thin;
      return '<path class="nsm-arc" d="' + d + '" stroke-width="' + w.toFixed(2) + '" marker-end="url(#nsm-tip)"><title>' + esc(name(l.a) + " → " + name(l.b) + " " + l.n + "개") + "</title></path>" +
        (calm ? "" : '<circle class="nsm-dot" r="' + (1.9 * thin).toFixed(2) + '"><animateMotion dur="' + (2.4 + (i % 4) * 0.4) + 's" repeatCount="indefinite" path="' + d + '"/></circle>');
    }).join("");
    var pins = codes.filter(function (c) { return marks[c]; }).map(function (c) {
      var p = pt(c), m = marks[c];
      return '<button type="button" class="nsm-pin ' + m.cls + " side-" + (SIDE[c] || "b") + '" data-nsm-country="' + c + '" style="left:' + (p[0] / GEO.w * 100).toFixed(2) + "%;top:" + (p[1] / GEO.h * 100).toFixed(2) + '%" aria-label="' + esc(name(c) + (m.text !== "" ? " " + m.text : "")) + '"><i>' + esc(m.text) + "</i><span>" + esc(name(c)) + "</span></button>";
    }).join("");
    return '<div class="nsm-maphead"><strong>' + esc(title) + "</strong>" + (item || state.country ? '<button type="button" class="nsm-back" data-nsm-reset>전체 보기</button>' : "") + "</div>" +
      '<div class="nsm-stage"><svg viewBox="0 0 ' + GEO.w + " " + GEO.h + '" aria-hidden="true"><defs><marker id="nsm-tip" viewBox="0 0 8 8" refX="6" refY="4" markerWidth="4.4" markerHeight="4.4" markerUnits="strokeWidth" orient="auto"><path d="M0 0L8 4L0 8Z" class="nsm-tip"/></marker></defs>' + land + lead + arcs + "</svg>" + pins + "</div>" +
      '<ul class="nsm-legend"><li class="is-first">' + (item ? "처음 발견" : !state.country ? "지금 뜨는 곳" : state.flow === "in" ? "온 곳" : state.flow === "same" ? "함께 뜬 곳" : "지금 뜨는 곳") + '</li>' + (item ? '<li class="is-in">나중에 들어감</li>' : lines.length ? '<li class="is-in">건너간 길</li>' : "") + (item ? '<li class="is-gone">차트에서 내려감</li>' : "") + '<li class="is-cov">수집하는 나라</li></ul><p class="nsm-note">' + esc(note) + "</p>";
  }

  /* ---------- panel ---------- */
  function row(i, k) {
    var where = i.markets.length ? names(i.markets.slice(0, 3).map(function (m) { return m.code; })) + (i.markets.length > 3 ? " 외 " + (i.markets.length - 3) + "곳" : "") : "나라 확인 안 됨";
    return '<li><button type="button" class="nsm-row" data-nsm-id="' + esc(i.id) + '"><b class="nsm-no">' + (k + 1) + '</b><img src="https://i.ytimg.com/vi/' + esc(i.id) + '/mqdefault.jpg" alt="" loading="lazy" width="72" height="41"><span class="nsm-rowmain"><strong>' + esc(i.title) + "</strong><small>" + esc(where) + " · 올린 지 " + hours(i.age_hours) + "</small></span>" +
      '<span class="nsm-rate"><b>' + (i.rate_per_hour == null ? "—" : "+" + num(i.rate_per_hour)) + "</b><small>시간당" + (i.rate_basis === "average" ? " 평균" : "") + "</small></span></button></li>";
  }
  function list(items, empty) { return items.length ? '<ol class="nsm-list">' + items.slice(0, 20).map(row).join("") + "</ol>" : '<p class="nsm-empty">' + esc(empty) + "</p>"; }

  function work(item) {
    var b = window.NexusProductionBoard, all = [];
    try { all = b && b._collect ? b._collect() || [] : []; } catch (e) { all = []; }
    return all.filter(function (x) { return norm(x.title) === norm(item.title); })[0] || null;
  }
  function steps(item) {
    var w = work(item), at = !w ? 2 : (w.step >= 6 ? 4 : (w.step === 5 ? 3 : 2));
    var label = ["내용 확인", "제작", "최종 승인", "게시"], act;
    if (!w) act = '<button type="button" class="nsm-go" data-nsm-make="video">쇼츠로 제작</button><button type="button" class="nsm-go is-sub" data-nsm-make="blog">블로그로 제작</button>';
    else if (at === 2) act = '<button type="button" class="nsm-go" data-nsm-open>제작 이어가기</button>';
    else if (at === 3) act = '<button type="button" class="nsm-go" data-goto="review">완성본 보고 승인하기</button>';
    else act = '<button type="button" class="nsm-go" data-goto="publishing">게시 상태 보기</button>';
    return '<ol class="nsm-steps">' + label.map(function (t, i) { var n = i + 1; return '<li class="' + (n < at ? "is-done" : n === at ? "is-now" : "") + '"' + (n === at ? ' aria-current="step"' : "") + "><i>" + (n < at ? "✓" : n) + "</i>" + t + "</li>"; }).join("") + "</ol>" +
      (w ? '<p class="nsm-note">현재 상태: ' + esc(w.label || "제작 목록에 있음") + "</p>" : "") + '<div class="nsm-acts">' + act + "</div>" +
      '<p class="nsm-note">게시는 완성본을 보고 최종 승인한 뒤에만 진행됩니다.</p>';
  }
  function spark(item) {
    var h = item.history; if (h.length < 2) return '<p class="nsm-note">아직 한 번만 측정돼 증가 곡선이 없습니다.</p>';
    var t0 = Date.parse(item.published_at), t1 = Date.parse(h[h.length - 1][0]), top = Math.max.apply(null, h.map(function (x) { return x[1]; })) || 1;
    var p = [[4, 60]].concat(h.map(function (x) { return [4 + 292 * (Date.parse(x[0]) - t0) / Math.max(1, t1 - t0), 60 - 52 * x[1] / top]; }));
    var e = p[p.length - 1];
    return '<figure class="nsm-spark"><svg viewBox="0 0 300 66" role="img" aria-label="올린 뒤 조회수 증가 곡선"><path class="ax" d="M4 60H296"/><path class="ln" d="M' + p.map(function (x) { return x[0].toFixed(1) + " " + x[1].toFixed(1); }).join("L") + '"/><circle cx="' + e[0].toFixed(1) + '" cy="' + e[1].toFixed(1) + '" r="4"/></svg><figcaption><span>올린 때</span><span>' + clock(h[h.length - 1][0]) + " 측정</span></figcaption></figure>";
  }
  function detail(i) {
    var short = i.duration_seconds != null && i.duration_seconds <= 180, ratio = i.subscribers ? i.views / i.subscribers : null;
    var media = state.play
      ? '<iframe src="https://www.youtube-nocookie.com/embed/' + esc(i.id) + '?autoplay=1&playsinline=1" title="원본 영상" allow="autoplay; encrypted-media; picture-in-picture" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe>'
      : '<button type="button" class="nsm-play" data-nsm-play aria-label="원본 영상 재생"><img src="https://i.ytimg.com/vi/' + esc(i.id) + '/hqdefault.jpg" alt=""><span>▶ 원본 재생</span></button>';
    var route = i.route.map(function (s, k) {
      return '<li class="' + (k ? "is-in" : "is-first") + '"><i>' + (k + 1) + "</i><div><strong>" + esc(names(s.markets)) + "</strong><small>" + (k ? "첫 발견 " + s.after_hours + "시간 뒤 · " : "") + clock(s.at) + (k === 0 && i.started_before_window ? " · 이보다 먼저 떴을 수 있음" : "") + "</small></div></li>";
    }).join("");
    var gone = i.markets.filter(function (m) { return !m.active; }).map(function (m) { return m.code; });
    return '<div class="nsm-media' + (short && state.play ? " is-short" : "") + '">' + media + "</div>" +
      '<h4 class="nsm-title" data-ko-original="' + esc(i.title) + '">' + esc(i.title) + "</h4>" +
      '<p class="nsm-note">유튜브' + (KIND[i.kind] ? " · " + KIND[i.kind] : "") + (short ? " · 짧은 영상" : "") + ' · <a href="' + esc(i.url) + '" target="_blank" rel="noopener noreferrer">원문 열기 ↗</a></p>' +
      '<dl class="nsm-kpi"><div><dt>조회수</dt><dd>' + num(i.views) + "</dd></div><div><dt>시간당" + (i.rate_basis === "average" ? " (평균)" : "") + "</dt><dd>" + (i.rate_per_hour == null ? "측정 중" : "+" + num(i.rate_per_hour)) + "</dd></div><div><dt>올린 지</dt><dd>" + hours(i.age_hours) + "</dd></div><div><dt>구독자의</dt><dd>" + (ratio == null ? "미상" : ratio < 0.1 ? "0.1배 미만" : (ratio >= 10 ? Math.round(ratio).toLocaleString("ko-KR") : ratio.toFixed(1)) + "배") + "</dd></div></dl>" +
      spark(i) + '<h5>퍼진 경로</h5>' + (route ? '<ol class="nsm-route">' + route + "</ol>" : '<p class="nsm-note">' + esc(names(i.found_by_search)) + " 대상 검색에서 찾았습니다. 그 나라에서 인기라는 뜻은 아닙니다.</p>") +
      (gone.length ? '<p class="nsm-note">지금은 차트에서 내려간 나라: ' + esc(names(gone)) + "</p>" : "") + "<h5>다음 단계</h5>" + steps(i);
  }
  function panel() {
    var item = current();
    if (item) return '<div class="nsm-panelhead"><button type="button" class="nsm-back" data-nsm-list>← 목록</button></div>' + detail(item);
    if (state.country) {
      var f = flows(state.country), tab = function (k, t) { return '<button type="button" data-nsm-flow="' + k + '" aria-pressed="' + (state.flow === k) + '">' + t + " <b>" + f[k].length + "</b></button>"; };
      return '<div class="nsm-panelhead"><strong>' + esc(name(state.country)) + '</strong></div><div class="nsm-tabs">' + tab("in", "들어온 것") + tab("out", "나간 것") + tab("same", "동시에") + tab("here", "여기만") + "</div>" +
        list(f[state.flow], state.flow === "in" ? "이 시간 범위에서 다른 나라를 거쳐 들어온 영상이 없습니다." : state.flow === "out" ? "이 시간 범위에서 다른 나라로 나간 영상이 없습니다." : state.flow === "same" ? "여러 나라에서 동시에 발견된 영상이 없습니다." : "이 나라에서만 뜨는 영상이 없습니다.");
    }
    return '<div class="nsm-panelhead"><strong>빠르게 크는 순</strong></div>' + list(pool(), "이 시간 범위에 해당하는 영상이 없습니다. 범위를 넓히거나 음악·예고편 빼기를 꺼 보세요.");
  }

  function html() {
    var d = state.data, chip = function (h, t) { return '<button type="button" data-nsm-max="' + h + '" aria-pressed="' + (state.max === h) + '">' + t + "</button>"; };
    var age = d && d.collected_at ? (Date.now() - Date.parse(d.collected_at)) / 3600000 : null;
    var body = !d ? '<p class="nsm-empty" role="status">' + (state.error ? esc(state.error) + ' <button type="button" class="nsm-back" data-nsm-reload>다시 불러오기</button>' : "확산 지도를 불러오는 중입니다…") + "</p>"
      : '<div class="nsm-grid"><div class="nsm-map">' + mapView() + '</div><div class="nsm-panel" aria-live="polite">' + panel() + "</div></div>";
    return '<header class="nsm-head"><div><h3>확산 지도</h3><p class="nsm-note">' + (d ? (d.collected_at ? "마지막 수집 " + clock(d.collected_at) + (age > 8 ? ' · <b class="nsm-warn">' + Math.round(age) + "시간 전 자료입니다</b>" : "") : "최근 수집 기록이 없습니다") + " · 유튜브 " + d.markets.length + "개 나라" : "") + "</p></div>" +
      '<div class="nsm-filter"><div class="nsm-tabs" role="group" aria-label="올린 지">' + chip(12, "12시간 이내") + chip(24, "24시간") + chip(48, "48시간") + '</div><label><input type="checkbox" data-nsm-all' + (state.all ? "" : " checked") + "> 음악·예고편·경기 빼기</label></div></header>" + body +
      '<div class="nsm-foot"><p class="nsm-note">나라별 인기 차트에서 처음 발견된 순서입니다. 실제 이동이나 원인을 증명하지는 않습니다.</p><button type="button" class="nsm-back" data-nsm-old aria-expanded="' + state.showOld + '">' + (state.showOld ? "기존 화면 접기" : "기존 화면 보기 (비교용)") + "</button></div>";
  }
  function render() {
    var el = document.getElementById(ID); if (!el) return;
    el.innerHTML = html();
    var stage = el.querySelector(".nsm-stage"), w = stage ? stage.clientWidth : 0;
    /* arrow gaps and widths follow the drawn size, so they meet the markers on phone and PC */
    if (w && Math.abs(w - state.w) > 24) { state.w = w; el.innerHTML = html(); }
    el.parentElement.classList.toggle("nsm-hide-old", !state.showOld);
  }
  function load(force) {
    if (state.loading || (!force && Date.now() - state.askedAt < 300000)) return;
    state.loading = true; state.askedAt = Date.now(); state.error = "";
    document.dispatchEvent(new CustomEvent("nexus:spread-map-request"));
  }
  function mount() {
    var pane = document.querySelector('[data-ngi-pane="hot"]'); if (!pane) return;
    var el = document.getElementById(ID);
    if (!el || el.parentElement !== pane) {
      if (el) el.remove();
      el = document.createElement("section"); el.id = ID; el.setAttribute("aria-label", "확산 지도");
      pane.insertBefore(el, pane.firstChild); render();
    }
    if (!pane.hidden) load(false);
  }
  function show() {
    render();
    var el = document.getElementById(ID), map = el && el.querySelector(".nsm-map");
    if (map && map.getBoundingClientRect().top < 0) map.scrollIntoView({ block: "start", behavior: calm ? "auto" : "smooth" });
  }

  document.addEventListener("nexus:spread-map-result", function (e) {
    var d = (e && e.detail) || {}; state.loading = false;
    if (d.ok && d.data && Array.isArray(d.data.items)) { state.data = d.data; if (state.id && !current()) state.id = ""; }
    else { state.error = "확산 지도를 불러오지 못했습니다."; state.askedAt = 0; if (state.data) return; state.askedAt = Date.now(); }
    render();
  });
  document.addEventListener("change", function (e) {
    var t = e.target; if (t instanceof Element && t.matches("#" + ID + " [data-nsm-all]")) { state.all = !t.checked; render(); }
  });
  document.addEventListener("click", function (e) {
    var t = e.target instanceof Element ? e.target : null, el = document.getElementById(ID);
    if (!t || !el || !el.contains(t)) return;
    var b = t.closest("button"); if (!b) return;
    var a = function (n) { return b.getAttribute("data-nsm-" + n); };
    if (a("country")) { state.country = a("country"); state.id = ""; state.play = false; var f = flows(state.country); state.flow = f.in.length ? "in" : f.out.length ? "out" : f.same.length ? "same" : "here"; show(); }
    else if (a("id")) { state.id = a("id"); state.play = false; show(); }
    else if (a("flow")) { state.flow = a("flow"); render(); }
    else if (a("max")) { state.max = Number(a("max")); render(); }
    else if (b.hasAttribute("data-nsm-reset")) { state.id = ""; state.country = ""; state.play = false; render(); }
    else if (b.hasAttribute("data-nsm-list")) { state.id = ""; state.play = false; render(); }
    else if (b.hasAttribute("data-nsm-play")) { state.play = true; render(); }
    else if (b.hasAttribute("data-nsm-reload")) { load(true); render(); }
    else if (b.hasAttribute("data-nsm-old")) { state.showOld = !state.showOld; render(); }
    else if (a("make") || b.hasAttribute("data-nsm-open")) {
      var i = current(); if (!i) return;
      if (b.hasAttribute("data-nsm-open")) {
        var go = document.querySelector('.nav [data-view="studio"]'); if (go) go.click();
        try { window.NexusProductionBoard.openTopic(i.title, ""); } catch (err) { /* the studio itself is open */ }
        return;
      }
      b.disabled = true;
      document.dispatchEvent(new CustomEvent("nexus:studio-queue", { detail: { items: [{ topic: i.title, platform: "YouTube", region: origins(i)[0] || i.found_by_search[0] || "", category: "", sourceName: "YouTube", sourceUrl: i.url, format: a("make") }] } }));
    }
  });
  var sized = null;
  window.addEventListener("resize", function () {
    clearTimeout(sized);
    sized = setTimeout(function () { var s = document.querySelector("#" + ID + " .nsm-stage"); if (s && s.clientWidth && !state.play && Math.abs(s.clientWidth - state.w) > 24) render(); }, 200);
  });
  var wait = null;
  new MutationObserver(function () { clearTimeout(wait); wait = setTimeout(mount, 150); }).observe(document.documentElement, { childList: true, subtree: true, attributes: true, attributeFilter: ["hidden"] });
  mount();
})();
