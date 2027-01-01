/* 데이터 전문가 4명: what each one says about a video, and how often the same opinion was right before.
   Used by 시뮬레이션 and by the video detail of 지도 보기. Votes come from the server (trend_experts.py);
   this file only words them. It never calls the network: the page's api() answers nexus:experts-request. */
(function () {
  "use strict";
  var NAME = { spread: "확산", channel: "채널", korea: "한국 시장", make: "제작" }, ORDER = ["spread", "channel", "korea", "make"];
  var VOTE = { yes: ["✓", "찬성"], no: ["✕", "반대"], mixed: ["△", "보류"], unknown: ["?", "모름"] };
  var RESULT = { pick: "확산·채널 모두 찬성", near: "한쪽 찬성, 반대 없음", split: "의견 갈림", drop: "제외 의견", thin: "근거 부족" };
  var D = {}, busy = {}, failed = {};
  function esc(v) { return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function num(v) { return v >= 1e4 ? (v / 1e4).toFixed(v >= 1e5 ? 0 : 1) + "만" : Math.round(v).toLocaleString("ko-KR"); }
  function times(v) { return (v >= 10 ? Math.round(v).toLocaleString("ko-KR") : v.toFixed(1)) + "배"; }
  function load(source) { source = source || "wide"; if (D[source] || busy[source] || failed[source]) return; busy[source] = true; document.dispatchEvent(new CustomEvent("nexus:experts-request", { detail: { source: source } })); }
  function of(id) { return D.wide && D.wide.now ? D.wide.now[id] || null : null; }
  function why(name, x) {
    var f = x.facts, v = x.votes[ORDER.indexOf(name)];
    if (name === "spread") return v === "unknown" ? "두 번 이상 측정해야 알 수 있습니다." : "최근 속도가 그 전의 " + times(f.ratio) + "입니다(시간당 " + num(f.recent) + "회).";
    if (name === "channel") return (f.reach == null ? "구독자 수를 모릅니다." : "조회수가 구독자의 " + times(f.reach) + "입니다.") + (f.same ? " 제목이 비슷한 다른 영상 " + f.same + "개" + (f.channels ? "(채널 " + f.channels + "곳)" : "") + "." : " 제목이 비슷한 다른 영상은 찾지 못했습니다.");
    if (name === "korea") return f.kr ? "이미 한국 차트에 있습니다." : f.native ? "한국어 영상입니다." : (f.spread >= 3 ? f.spread + "개국에 떴지만 한국 차트에는 없습니다." : "아직 " + (f.spread || 1) + "개국에서만 떠서 한국에서 통할지 모릅니다.") + (f.korean ? " 제목이 비슷한 한국어 영상 " + f.korean + "개." : "");
    return f.make + (f.seconds ? " · 길이 " + (f.seconds >= 60 ? Math.floor(f.seconds / 60) + "분 " : "") + (f.seconds % 60) + "초" : "") + ".";
  }
  function badges(id) {
    var x = of(id); if (!x) return "";
    return '<span class="nx-votes">' + ORDER.map(function (n, k) { var v = VOTE[x.votes[k]]; return '<i class="is-' + x.votes[k] + '" title="' + esc(why(n, x)) + '">' + v[0] + " " + NAME[n] + '<span class="nx-sr"> ' + v[1] + "</span></i>"; }).join("") + "</span>";
  }
  function details(id) {
    var x = of(id); if (!x) return "";
    return '<div class="nx-detail"><p><b>' + RESULT[x.result] + '</b></p><ul>' + ORDER.map(function (n, k) { var v = VOTE[x.votes[k]]; return '<li class="is-' + x.votes[k] + '"><b>' + NAME[n] + " " + v[1] + "</b><span>" + esc(why(n, x)) + "</span></li>"; }).join("") + "</ul></div>";
  }
  /* A rate is called better or worse only when the gap is larger than luck allows with that many videos. */
  function board(goal) {
    var d = D.wide && D.wide.measured >= 30 ? D.wide : D.chart && D.chart.measured ? D.chart : D.wide; if (!d) return "";
    var t = (d.board || {})[goal] || {}, all = t.all || [0, 0, 0], base = all[1] ? all[0] / all[1] : 0;
    var head = '<h3>전문가 성적</h3><p class="nsim-note">' + (d === D.chart ? "14개국 기록 기준입니다. " : "") + "두 번째로 본 순간의 의견을 하루 뒤 조회수로 채점합니다.</p>";
    if (!all[1]) return head + '<p class="nsim-empty">아직 채점할 결과가 없습니다. 같은 영상을 두 번 보고 하루가 지나야 나옵니다.</p>';
    var row = function (key, text) {
      var r = t[key]; if (!r) return ""; var rate = r[1] ? r[0] / r[1] : null, luck = r[1] ? 1.64 * Math.sqrt(base * (1 - base) / r[1]) : 1, gap = rate == null ? 0 : rate - base;
      var word = r[1] < 30 ? "표본 부족" : gap > luck ? "더 잘 맞음" : gap < -luck ? "덜 맞음" : "차이 없음";
      return '<tr><th scope="row">' + text + "</th><td>" + (rate == null ? "—" : Math.round(rate * 100) + "%") + "</td><td>" + r[0] + "/" + r[1] + "</td><td>" + word + "</td></tr>";
    };
    return head + '<table class="nx-board"><thead><tr><th scope="col">의견</th><th scope="col">적중</th><th scope="col">표본</th><th scope="col">판정</th></tr></thead><tbody><tr><th scope="row">전체</th><td>' + Math.round(base * 100) + "%</td><td>" + all[0] + "/" + all[1] + "</td><td>기준</td></tr>" +
      row("spread:yes", "확산 찬성") + row("spread:no", "확산 반대") + row("channel:yes", "채널 찬성") + row("channel:no", "채널 반대") + row("result:pick", "둘 다 찬성") + "</tbody></table>" +
      '<p class="nsim-note">하루 뒤 측정값이 없는 ' + (all[2] - all[1]) + "개는 뺐습니다. 한국 시장과 제작 의견은 원본 조회수로 채점할 수 없어, 우리가 만든 영상의 성과가 쌓인 뒤 채점합니다.</p>";
  }
  document.addEventListener("nexus:experts-result", function (e) {
    var d = (e && e.detail) || {}, s = d.source === "chart" ? "chart" : "wide"; busy[s] = false;
    if (d.ok && d.data && d.data.now) { D[s] = d.data; if (s === "wide" && !(d.data.measured >= 30)) load("chart"); }
    else { failed[s] = true; setTimeout(function () { failed[s] = false; }, 60000); }
    document.dispatchEvent(new CustomEvent("nexus:experts-ready"));
  });
  window.NexusExperts = { load: load, badges: badges, details: details, board: board, result: function (id) { var x = of(id); return x ? x.result : ""; }, votes: function (id) { var x = of(id); return x ? x.votes : null; } };
})();
