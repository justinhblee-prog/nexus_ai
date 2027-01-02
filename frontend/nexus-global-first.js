/* Global-first radar (글로벌 선점 · KR 미진입) — Discovery filter chip model + card rendering.
   Pure helpers live on window.NEXUS_GLOBAL_FIRST_MODEL so workspace.html wires the chip
   and Node tests exercise the exact same code. No data is invented here: every number
   and country badge comes from GET /api/hosted/workspaces/{ws}/global-first. */
(function (root) {
  "use strict";

  var ALLOWED_DAYS = [7, 14];
  var ALLOWED_MIN_MARKETS = [3, 5, 10];
  var MAX_BADGES = 8;

  function escapeHtml(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (ch) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
    });
  }

  function flagEmoji(code) {
    var cc = String(code || "").trim().toUpperCase();
    if (!/^[A-Z]{2}$/.test(cc)) return "🏳️";
    return String.fromCodePoint.apply(String, cc.split("").map(function (ch) {
      return 0x1F1E6 + ch.charCodeAt(0) - 65;
    }));
  }

  function buildQuery(state) {
    var s = state || {};
    var days = ALLOWED_DAYS.indexOf(Number(s.days)) >= 0 ? Number(s.days) : 14;
    var minMarkets = ALLOWED_MIN_MARKETS.indexOf(Number(s.minMarkets)) >= 0 ? Number(s.minMarkets) : 3;
    var params = new URLSearchParams();
    params.set("days", String(days));
    params.set("min_markets", String(minMarkets));
    if (s.includeAutoMusic === true) params.set("include_auto_music", "true");
    return params.toString();
  }

  function itemRegions(item) {
    if (!item || !Array.isArray(item.regions)) return [];
    var seen = {};
    var out = [];
    item.regions.forEach(function (code) {
      var cc = String(code || "").trim().toUpperCase();
      if (/^[A-Z]{2}$/.test(cc) && !seen[cc]) { seen[cc] = true; out.push(cc); }
    });
    return out;
  }

  /* Same filter semantics as the Discovery list (trendItemMatchesFilters), extended to a
     multi-country cluster: a region selection matches when ANY selected market is one of
     the cluster's markets, so selecting KR yields nothing (KR is not reached yet). */
  function matchesFilters(item, state) {
    if (!item || typeof item !== "object") return false;
    var s = state || {};
    var regions = itemRegions(item);
    if (Array.isArray(s.regions) && s.regions.length) {
      var wantedRegions = s.regions.map(function (code) { return String(code || "").toUpperCase(); });
      if (!wantedRegions.some(function (code) { return regions.indexOf(code) >= 0; })) return false;
    }
    if (Array.isArray(s.sources) && s.sources.length && s.sources.indexOf(String(item.source_name || "")) < 0) return false;
    if (Array.isArray(s.categories) && s.categories.length && s.categories.indexOf(String(item.revenue_category || "")) < 0) return false;
    if (s.opportunity === "monetizable") {
      var lib = root.NEXUS_REVENUE_OPPORTUNITY;
      var checker = lib && typeof lib.isMonetizable === "function" ? lib.isMonetizable : null;
      var monetizable = checker ? checker(item) : Boolean(item.affiliate_fit || item.shorts_fit);
      if (!monetizable) return false;
    }
    var query = String(s.query || "").trim().toLowerCase();
    if (query) {
      var haystack = [item.keyword, item.topic, item.source_name].map(function (value) {
        return String(value || "").toLowerCase();
      });
      if (!haystack.some(function (text) { return text.indexOf(query) >= 0; })) return false;
    }
    return true;
  }

  function filterItems(items, state) {
    return (Array.isArray(items) ? items : []).filter(function (item) { return matchesFilters(item, state); });
  }

  var countFormatter = new Intl.NumberFormat("ko-KR");

  function formatCount(value) {
    var n = Number(value);
    return Number.isFinite(n) && n >= 0 ? countFormatter.format(Math.round(n)) : "—";
  }

  function formatViews(value) {
    if (value === null || value === undefined || value === "" || !Number.isFinite(Number(value))) return "조회수 미측정";
    return "최고 조회수 " + formatCount(value) + "회";
  }

  function pad2(value) { return String(value).padStart(2, "0"); }

  function formatObservedAt(value) {
    var parsed = new Date(String(value || ""));
    if (Number.isNaN(parsed.getTime())) return "첫 포착 시각 미확인";
    return "첫 포착 " + pad2(parsed.getMonth() + 1) + "-" + pad2(parsed.getDate()) + " " + pad2(parsed.getHours()) + ":" + pad2(parsed.getMinutes());
  }

  function safeHref(url) {
    var text = String(url || "").trim();
    return /^https?:\/\/\S+$/i.test(text) ? text : "";
  }

  function countryBadges(regions) {
    var list = itemRegions({ regions: regions });
    var shown = list.slice(0, MAX_BADGES);
    var more = list.length - shown.length;
    return shown.map(function (code) {
      return '<span class="gf-country" data-gf-country="' + escapeHtml(code) + '" title="' + escapeHtml(code) + '">' +
        flagEmoji(code) + " " + escapeHtml(code) + "</span>";
    }).join("") + (more > 0 ? '<span class="gf-country is-more" data-gf-country-more>+' + more + "</span>" : "");
  }

  function renderItem(item, index, homeRegion) {
    var home = String(homeRegion || "KR").toUpperCase();
    var regions = itemRegions(item);
    var markets = Number(item.market_count) > 0 ? Number(item.market_count) : regions.length;
    var href = safeHref(item.source_url);
    var topicText = escapeHtml(item.topic || "");
    var autoFlag = item.auto_music_only
      ? '<span class="gf-auto-flag is-only" data-gf-auto-music="only">🎵 자동 음원 전용</span>'
      : (item.is_auto_music_topic ? '<span class="gf-auto-flag" data-gf-auto-music="mixed" title="이 화제 묶음에 자동 음원(- Topic) 신호가 일부 포함되어 있습니다">🎵 자동 음원 신호 포함</span>' : "");
    var titleMarkup = href
      ? '<a class="gf-topic-link" href="' + escapeHtml(href) + '" target="_blank" rel="noopener noreferrer" data-gf-topic>' + topicText + "</a>"
      : '<span class="gf-topic-text" data-gf-topic>' + topicText + "</span>";
    var originMarkup = href
      ? '<a class="btn gf-origin" href="' + escapeHtml(href) + '" target="_blank" rel="noopener noreferrer" data-gf-origin>원본 보기 ↗</a>'
      : '<span class="gf-origin-missing" data-gf-origin-missing>원본 링크 없음</span>';
    var source = item.source_name ? '<span class="gf-source">' + escapeHtml(item.source_name) + "</span>" : "";
    var position = Number(index) >= 0 ? Number(index) + 1 : "";
    return '<li class="gf-item" data-gf-item data-gf-keyword="' + escapeHtml(item.keyword || "") + '" data-gf-markets="' + escapeHtml(markets) + '" data-gf-auto-music="' + (item.is_auto_music_topic ? "true" : "false") + '">' +
      '<span class="gf-rank" aria-hidden="true">' + escapeHtml(position) + "</span>" +
      '<div class="gf-main">' +
        '<div class="gf-title"><span class="gf-keyword" data-gf-keyword-chip>#' + escapeHtml(item.keyword || "") + "</span> " + titleMarkup + " " + autoFlag + "</div>" +
        '<div class="gf-reach" data-gf-reach>🌍 해외 ' + escapeHtml(markets) + "개국 확산 · " + flagEmoji(home) + " " + escapeHtml(home) + " 아직 없음</div>" +
        '<div class="gf-countries" data-gf-countries aria-label="포착 국가">' + countryBadges(regions) + "</div>" +
        '<div class="gf-meta">' +
          '<span class="gf-first" data-gf-first>' + escapeHtml(formatObservedAt(item.first_observed_at)) + "</span>" +
          '<span class="gf-views" data-gf-max-views>' + escapeHtml(formatViews(item.max_views)) + "</span>" +
          source +
        "</div>" +
      "</div>" +
      originMarkup +
    "</li>";
  }

  function renderList(items, options) {
    var opts = options || {};
    var list = Array.isArray(items) ? items : [];
    if (!list.length) {
      return '<p class="gf-empty" data-gf-empty>' + escapeHtml(opts.emptyText || "조건에 맞는 글로벌 선점 화제가 없습니다.") + "</p>";
    }
    return '<ol class="gf-list" data-gf-list>' + list.map(function (item, index) {
      return renderItem(item, index, opts.homeRegion);
    }).join("") + "</ol>";
  }

  var api = {
    ALLOWED_DAYS: ALLOWED_DAYS,
    ALLOWED_MIN_MARKETS: ALLOWED_MIN_MARKETS,
    buildQuery: buildQuery,
    matchesFilters: matchesFilters,
    filterItems: filterItems,
    formatCount: formatCount,
    formatViews: formatViews,
    formatObservedAt: formatObservedAt,
    countryBadges: countryBadges,
    renderItem: renderItem,
    renderList: renderList,
    escapeHtml: escapeHtml,
    flagEmoji: flagEmoji
  };

  root.NEXUS_GLOBAL_FIRST_MODEL = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
