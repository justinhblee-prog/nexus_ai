/*
 * NEXUS publish-status panel (Naver blog / Tistory registration status)
 *
 * Renders the latest `draft_saved` / `published` / `failed` registration report
 * per draft+channel in the "승인·배포" view and registers a generated Naver blog
 * SEO package as a pending manifest draft for the home-PC watcher
 * (GET /api/naver-blog/manifest -> POST /api/publish/report).
 *
 * The registration status panel scales to 300-1,000+ records with channel
 * chips (publishTotals.by_channel), a client-side search, date groups
 * (오늘 / 어제 / 최근 7일 / 이전) and `더 보기` paging through
 * GET .../publish/report?channel=&limit=&offset=.
 */
(function (global) {
  "use strict";

  var STATUS_LABELS = {
    draft_saved: "임시저장",
    published: "발행",
    uploaded_private: "비공개 업로드",
    uploaded_unlisted: "일부 공개 업로드",
    inbox_delivered: "인박스 전달",
    failed: "실패",
    pending: "발행 대기",
    queued: "발행 대기",
    ready: "발행 준비",
    approved: "발행 승인",
    cancelled: "취소"
  };
  var CHANNEL_LABELS = {
    tistory: "티스토리",
    naver_blog: "네이버 블로그",
    youtube: "YouTube",
    tiktok: "TikTok",
    instagram: "Instagram",
    threads: "Threads"
  };
  var CHANNELS = ["tistory", "naver_blog", "youtube", "tiktok", "instagram", "threads"];
  var DATE_GROUPS = [
    { key: "today", label: "오늘" },
    { key: "yesterday", label: "어제" },
    { key: "week", label: "최근 7일" },
    { key: "older", label: "이전" }
  ];
  var DEFAULT_LOAD_LIMIT = 50;
  var LOAD_MORE_LIMIT = 100;
  var MAX_API_LIMIT = 200;
  var EMPTY_MARKUP = '<div class="empty" data-publish-report-empty>아직 등록 상태 보고가 없습니다. 집 PC 워처가 임시저장·발행 결과를 보내면 여기에 채널별 현황이 표시됩니다.</div>';

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (character) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[character];
    });
  }

  function clean(value) {
    return String(value == null ? "" : value).trim();
  }

  function validReport(report) {
    return Boolean(report) && typeof report === "object";
  }

  function statusLabel(status) {
    var key = clean(status).toLowerCase();
    return STATUS_LABELS[key] || key || "상태 미확인";
  }

  function statusTone(status) {
    var key = clean(status).toLowerCase();
    if (key === "published") return "green";
    if (key === "failed") return "rose";
    if (key === "draft_saved" || key === "uploaded_private" || key === "uploaded_unlisted" || key === "inbox_delivered") return "amber";
    return "";
  }

  function channelLabel(channel) {
    var key = clean(channel).toLowerCase();
    return CHANNEL_LABELS[key] || key || "채널 미확인";
  }

  function reportChannel(report) {
    return clean(report && (report.channel || report.platform)).toLowerCase() || "naver_blog";
  }

  function reportStamp(report) {
    return clean(report && (report.published_at || report.saved_at || report.created_at));
  }

  function reportKey(report) {
    var postId = clean(report && report.post_id);
    if (postId) return reportChannel(report) + "|" + postId;
    return reportChannel(report) + "|" + clean(report && report.title) + "|" + reportStamp(report);
  }

  function safeEditorUrl(value) {
    var raw = clean(value);
    if (!raw) return "";
    try {
      var url = new URL(raw);
      if (url.protocol !== "https:" && url.protocol !== "http:") return "";
      if (!url.hostname || url.username || url.password) return "";
      return url.href;
    } catch (_) {
      return "";
    }
  }

  function formatTime(value) {
    var raw = clean(value);
    if (!raw) return "";
    var date = new Date(raw);
    if (Number.isNaN(date.getTime())) return raw;
    try {
      return date.toLocaleString("ko-KR", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
    } catch (_) {
      return raw;
    }
  }

  /* ---------------------------------------------------------------------------
   * Date groups (Asia/Seoul calendar days)
   * ------------------------------------------------------------------------- */

  function seoulDay(value) {
    var raw = clean(value);
    if (!raw) return "";
    var date = new Date(raw);
    if (Number.isNaN(date.getTime())) return "";
    try {
      return date.toLocaleDateString("en-CA", { timeZone: "Asia/Seoul" });
    } catch (_) {
      return "";
    }
  }

  function dayIndex(day) {
    var match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(day || "");
    if (!match) return null;
    return Math.floor(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])) / 86400000);
  }

  function dateGroupKey(value, now) {
    var reference = now instanceof Date ? now.toISOString() : (now || new Date().toISOString());
    var today = seoulDay(reference);
    var day = seoulDay(value);
    if (!today || !day) return "older";
    var diff = dayIndex(today) - dayIndex(day);
    if (diff === null || Number.isNaN(diff)) return "older";
    if (diff <= 0) return "today";
    if (diff === 1) return "yesterday";
    if (diff < 7) return "week";
    return "older";
  }

  function groupReportsByDate(reports, now) {
    var buckets = { today: [], yesterday: [], week: [], older: [] };
    (Array.isArray(reports) ? reports : []).forEach(function (report) {
      if (!validReport(report)) return;
      buckets[dateGroupKey(reportStamp(report), now)].push(report);
    });
    return DATE_GROUPS.filter(function (group) { return buckets[group.key].length > 0; })
      .map(function (group) { return { key: group.key, label: group.label, items: buckets[group.key] }; });
  }

  /* ---------------------------------------------------------------------------
   * Search (title / channel / slug / status) and channel filter
   * ------------------------------------------------------------------------- */

  function reportSlug(report) {
    var parts = [];
    var postId = clean(report && report.post_id);
    if (postId) parts.push(postId);
    var url = safeEditorUrl(report && (report.editor_url || report.url));
    if (url) {
      try {
        var segments = new URL(url).pathname.split("/").filter(Boolean);
        var last = segments.length ? decodeURIComponent(segments[segments.length - 1]) : "";
        if (last) parts.push(last);
      } catch (_) {
        /* malformed encoding: post_id still counts as the slug */
      }
    }
    return parts.join(" ");
  }

  function searchableText(report) {
    var channel = reportChannel(report);
    return [
      clean(report && report.title),
      channel,
      CHANNEL_LABELS[channel] || "",
      reportSlug(report),
      clean(report && report.category),
      clean(report && report.status).toLowerCase(),
      statusLabel(report && report.status)
    ].join("\n").toLowerCase();
  }

  function matchesQuery(report, query) {
    var needle = clean(query).toLowerCase();
    if (!needle) return true;
    if (!validReport(report)) return false;
    var haystack = searchableText(report);
    return needle.split(/\s+/).every(function (part) { return haystack.indexOf(part) !== -1; });
  }

  function filterReports(reports, options) {
    var opts = options || {};
    var channel = clean(opts.channel).toLowerCase();
    var query = clean(opts.query);
    return (Array.isArray(reports) ? reports : []).filter(function (report) {
      if (!validReport(report)) return false;
      if (channel && reportChannel(report) !== channel) return false;
      return matchesQuery(report, query);
    });
  }

  /* ---------------------------------------------------------------------------
   * Totals
   * ------------------------------------------------------------------------- */

  function summarize(reports) {
    var list = Array.isArray(reports) ? reports.filter(function (item) { return item && typeof item === "object"; }) : [];
    var summary = { draft_saved: 0, published: 0, uploaded_private: 0, uploaded_unlisted: 0, inbox_delivered: 0, failed: 0, total: list.length };
    var byChannel = {};
    list.forEach(function (report) {
      var status = clean(report.status).toLowerCase();
      if (Object.prototype.hasOwnProperty.call(summary, status) && status !== "total") summary[status] += 1;
      var channel = clean(report.channel).toLowerCase() || "naver_blog";
      if (!byChannel[channel]) byChannel[channel] = { draft_saved: 0, published: 0, uploaded_private: 0, uploaded_unlisted: 0, inbox_delivered: 0, failed: 0, total: 0, today_published: 0, today_failed: 0, today_uploaded_private: 0, today_uploaded_unlisted: 0, today_inbox_delivered: 0 };
      byChannel[channel].total += 1;
      if (Object.prototype.hasOwnProperty.call(byChannel[channel], status) && status !== "total") byChannel[channel][status] += 1;
    });
    CHANNELS.forEach(function (channel) {
      if (!byChannel[channel]) byChannel[channel] = { draft_saved: 0, published: 0, uploaded_private: 0, uploaded_unlisted: 0, inbox_delivered: 0, failed: 0, total: 0, today_published: 0, today_failed: 0, today_uploaded_private: 0, today_uploaded_unlisted: 0, today_inbox_delivered: 0 };
    });
    var today = new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Seoul" });
    var todaySummary = { published: 0, failed: 0, uploaded_private: 0, uploaded_unlisted: 0, inbox_delivered: 0, total: 0 };
    list.forEach(function (report) {
      var stamp = clean(report.published_at || report.saved_at || report.created_at);
      var day = "";
      var parsed = new Date(stamp);
      if (!Number.isNaN(parsed.getTime())) day = parsed.toLocaleDateString("en-CA", { timeZone: "Asia/Seoul" });
      if (day !== today) return;
      todaySummary.total += 1;
      var status = clean(report.status).toLowerCase();
      var channel = clean(report.channel || report.platform).toLowerCase() || "naver_blog";
      if (Object.prototype.hasOwnProperty.call(todaySummary, status) && status !== "total") {
        todaySummary[status] += 1;
        if (byChannel[channel] && Object.prototype.hasOwnProperty.call(byChannel[channel], "today_" + status)) {
          byChannel[channel]["today_" + status] += 1;
        }
      }
    });
    return { summary: summary, by_channel: byChannel, today: todaySummary };
  }

  function summarizeTotals(reports, serverTotals) {
    var local = summarize(reports);
    var source = serverTotals && typeof serverTotals === "object" ? serverTotals : null;
    if (!source || !source.summary) return local;
    var summary = {};
    ["draft_saved", "published", "uploaded_private", "uploaded_unlisted", "inbox_delivered", "failed", "total"].forEach(function (key) {
      var value = Number(source.summary[key]);
      summary[key] = Number.isFinite(value) ? value : Number(local.summary[key] || 0);
    });
    var byChannel = {};
    CHANNELS.forEach(function (channel) {
      var base = local.by_channel[channel] || {};
      var provided = source.by_channel && source.by_channel[channel] && typeof source.by_channel[channel] === "object"
        ? source.by_channel[channel]
        : null;
      var bucket = {};
      ["draft_saved", "published", "uploaded_private", "uploaded_unlisted", "inbox_delivered", "failed", "total", "today_published", "today_failed", "today_uploaded_private", "today_uploaded_unlisted", "today_inbox_delivered"].forEach(function (key) {
        var value = provided ? Number(provided[key]) : NaN;
        bucket[key] = Number.isFinite(value) ? value : Number(base[key] || 0);
      });
      byChannel[channel] = bucket;
    });
    var today = {};
    ["published", "failed", "uploaded_private", "uploaded_unlisted", "inbox_delivered", "total"].forEach(function (key) {
      var value = source.today ? Number(source.today[key]) : NaN;
      today[key] = Number.isFinite(value) ? value : Number(local.today[key] || 0);
    });
    return { summary: summary, by_channel: byChannel, today: today };
  }

  function channelTotal(totals, channel) {
    if (!channel) return Number(totals && totals.summary && totals.summary.total) || 0;
    var bucket = totals && totals.by_channel ? totals.by_channel[channel] : null;
    return bucket ? Number(bucket.total) || 0 : 0;
  }

  /* ---------------------------------------------------------------------------
   * Panel state (channel filter, search, open groups, loaded datasets)
   * ------------------------------------------------------------------------- */

  function normalizeDataset(input) {
    var source = input || {};
    var items = Array.isArray(source.items) ? source.items.filter(validReport) : [];
    var total = Number(source.total);
    if (!Number.isFinite(total) || total < items.length) total = items.length;
    var offset = Number(source.offset);
    if (!Number.isFinite(offset) || offset < items.length) offset = items.length;
    return {
      items: items,
      offset: offset,
      total: total,
      hasMore: source.hasMore != null ? Boolean(source.hasMore) : offset < total,
      loading: Boolean(source.loading),
      error: clean(source.error)
    };
  }

  function createPanelState() {
    return {
      workspaceId: "",
      channel: "",
      query: "",
      open: {},
      totals: null,
      datasets: {},
      loader: null,
      host: null,
      allSignature: "",
      now: null
    };
  }

  function seedAllDataset(state, reports, totals) {
    var fresh = (Array.isArray(reports) ? reports : []).filter(validReport);
    var total = Number(totals && totals.summary && totals.summary.total);
    if (!Number.isFinite(total) || total < fresh.length) total = fresh.length;
    var existing = state.datasets[""];
    if (!existing) {
      state.datasets[""] = normalizeDataset({
        items: fresh,
        offset: fresh.length,
        total: total,
        hasMore: fresh.length < total
      });
      return state.datasets[""];
    }
    if (total === 0 && !fresh.length) {
      state.datasets[""] = normalizeDataset({ items: [], offset: 0, total: 0, hasMore: false });
      return state.datasets[""];
    }
    // A fresh top slice is authoritative; rows already paged in stay appended.
    var seen = {};
    var merged = [];
    fresh.concat(existing.items).forEach(function (report) {
      var key = reportKey(report);
      if (seen[key]) return;
      seen[key] = true;
      merged.push(report);
    });
    existing.items = merged;
    existing.offset = Math.max(Number(existing.offset) || 0, merged.length);
    existing.total = Math.max(total, merged.length);
    existing.hasMore = merged.length < existing.total;
    if (merged.length >= existing.total) existing.error = "";
    return existing;
  }

  function buildViewState(reports, serverTotals) {
    var list = (Array.isArray(reports) ? reports : []).filter(validReport);
    var state = createPanelState();
    state.totals = summarizeTotals(list, serverTotals);
    seedAllDataset(state, list, state.totals);
    return state;
  }

  var panel = createPanelState();

  function getPanelState() {
    return panel;
  }

  function resetPanel() {
    var host = panel.host;
    panel = createPanelState();
    panel.host = host;
    return panel;
  }

  function configure(options) {
    var opts = options || {};
    var nextWorkspace = clean(opts.workspaceId);
    if (nextWorkspace && nextWorkspace !== panel.workspaceId) {
      var host = panel.host;
      panel = createPanelState();
      panel.workspaceId = nextWorkspace;
      panel.host = host;
    } else if (nextWorkspace) {
      panel.workspaceId = nextWorkspace;
    }
    var hasLoader = typeof opts.loadPage === "function" || Object.prototype.hasOwnProperty.call(opts, "accessToken");
    if (hasLoader) {
      panel.loader = {
        workspaceId: panel.workspaceId,
        accessToken: clean(opts.accessToken != null ? opts.accessToken : (panel.loader && panel.loader.accessToken)),
        loadPage: typeof opts.loadPage === "function" ? opts.loadPage : ((panel.loader && panel.loader.loadPage) || null)
      };
    }
    return panel;
  }

  /* ---------------------------------------------------------------------------
   * Paged loading (channel switch + 더 보기)
   * ------------------------------------------------------------------------- */

  function pageFromPayload(payload, fallbackTotal, requestOffset) {
    var source = payload && typeof payload === "object" ? payload : {};
    var items = Array.isArray(source.items) ? source.items.filter(validReport) : [];
    var total = Number(source.total);
    var summaryTotal = source.summary ? Number(source.summary.total) : NaN;
    if (!Number.isFinite(total)) total = Number.isFinite(summaryTotal) ? summaryTotal : (Number(fallbackTotal) || 0);
    var offset = Number(source.offset);
    if (!Number.isFinite(offset)) offset = Number(requestOffset) || 0;
    var hasMore = source.has_more != null ? Boolean(source.has_more) : (offset + items.length) < total;
    return {
      items: items,
      offset: offset + items.length,
      total: Math.max(total, offset + items.length),
      hasMore: hasMore,
      loading: false,
      error: ""
    };
  }

  async function requestPage(state, params, options) {
    if (options && typeof options.loadPage === "function") {
      return await options.loadPage(params);
    }
    var loader = (state && state.loader) || {};
    if (typeof loader.loadPage === "function") return await loader.loadPage(params);
    if (typeof global.fetch === "function" && loader.workspaceId) {
      return await fetchPublishReports({
        workspaceId: loader.workspaceId,
        accessToken: loader.accessToken,
        channel: params.channel,
        limit: params.limit,
        offset: params.offset
      });
    }
    throw new Error("발행 등록 현황을 불러오는 방법이 설정되지 않았습니다.");
  }

  function activeDataset(state) {
    return state.datasets[state.channel || ""] || null;
  }

  function localChannelDataset(state, channel) {
    var all = state.datasets[""];
    if (!all) return null;
    var total = channelTotal(state.totals, channel);
    var rows = all.items.filter(function (report) { return reportChannel(report) === channel; });
    if (!all.hasMore) {
      return normalizeDataset({ items: rows, offset: rows.length, total: Math.max(total, rows.length), hasMore: false });
    }
    if (total > 0 && rows.length >= total) {
      return normalizeDataset({ items: rows, offset: rows.length, total: rows.length, hasMore: false });
    }
    return null;
  }

  async function selectChannel(channel, options) {
    var opts = options || {};
    var state = opts.state || panel;
    var next = clean(channel).toLowerCase();
    if (!Object.prototype.hasOwnProperty.call(CHANNEL_LABELS, next)) next = "";
    state.channel = next;
    state.open = {};
    if (!next) {
      paint(state);
      return state.datasets[""] || null;
    }
    var local = localChannelDataset(state, next);
    if (local) {
      state.datasets[next] = local;
      paint(state);
      return local;
    }
    var cached = state.datasets[next];
    if (cached && !cached.error && !cached.loading) {
      paint(state);
      return cached;
    }
    var total = channelTotal(state.totals, next);
    var dataset = normalizeDataset({
      items: cached ? cached.items : [],
      offset: cached ? cached.offset : 0,
      total: total,
      hasMore: total > 0,
      loading: true
    });
    state.datasets[next] = dataset;
    paint(state);
    try {
      var payload = await requestPage(state, { channel: next, limit: DEFAULT_LOAD_LIMIT, offset: 0 }, opts);
      var page = normalizeDataset(pageFromPayload(payload, total, 0));
      state.datasets[next] = page;
      paint(state);
      return page;
    } catch (error) {
      dataset.loading = false;
      dataset.error = clean(error && error.message) || "발행 등록 현황을 불러오지 못했습니다.";
      paint(state);
      return dataset;
    }
  }

  async function loadMore(options) {
    var opts = options || {};
    var state = opts.state || panel;
    var channel = state.channel || "";
    var dataset = activeDataset(state);
    if (!dataset || dataset.loading) return dataset || null;
    if (!dataset.hasMore && !dataset.error) return dataset;
    dataset.loading = true;
    dataset.error = "";
    paint(state);
    var requestOffset = Number(dataset.offset) || dataset.items.length;
    try {
      var payload = await requestPage(state, { channel: channel, limit: LOAD_MORE_LIMIT, offset: requestOffset }, opts);
      var page = pageFromPayload(payload, dataset.total, requestOffset);
      var seen = {};
      dataset.items.forEach(function (report) { seen[reportKey(report)] = true; });
      var added = [];
      page.items.forEach(function (report) {
        var key = reportKey(report);
        if (seen[key]) return;
        seen[key] = true;
        added.push(report);
      });
      dataset.items = dataset.items.concat(added);
      dataset.offset = requestOffset + page.items.length;
      dataset.total = Math.max(Number(dataset.total) || 0, page.total, dataset.items.length);
      dataset.hasMore = page.hasMore && page.items.length > 0 && dataset.offset < dataset.total;
      if (added.length) {
        // Keep paged-in rows visible: open the date group(s) that received them.
        var addedKeys = {};
        added.forEach(function (report) { addedKeys[reportKey(report)] = true; });
        var groups = groupReportsByDate(filterReports(dataset.items, { query: state.query }), state.now || new Date());
        groups.forEach(function (group) {
          var hasNew = group.items.some(function (report) { return addedKeys[reportKey(report)]; });
          if (hasNew) state.open[group.key] = true;
        });
      }
    } catch (error) {
      dataset.error = clean(error && error.message) || "발행 등록 현황을 불러오지 못했습니다.";
    }
    dataset.loading = false;
    paint(state);
    return dataset;
  }

  function setQuery(query, options) {
    var opts = options || {};
    var state = opts.state || panel;
    state.query = clean(query);
    state.open = {};
    updateResults(state);
    return state;
  }

  function toggleGroup(key, open, options) {
    var opts = options || {};
    var state = opts.state || panel;
    if (!key) return state;
    state.open[key] = Boolean(open);
    return state;
  }

  /* ---------------------------------------------------------------------------
   * Markup
   * ------------------------------------------------------------------------- */

  function reportRowMarkup(report) {
    var status = clean(report.status).toLowerCase();
    var tone = statusTone(status);
    var url = safeEditorUrl(report.editor_url || report.url);
    var title = clean(report.title) || "제목 미정";
    var when = formatTime(report.saved_at || report.created_at);
    var error = clean(report.error);
    return (
      '<div class="item publish-report-item" data-publish-report-item data-publish-status="' + esc(status) + '" data-publish-channel="' + esc(clean(report.channel || report.platform) || "naver_blog") + '">' +
        '<div class="item-main">' +
          '<b>' + esc(title) + '</b>' +
          '<div class="meta">' + esc(channelLabel(report.channel || report.platform)) + ' · ' + esc(statusLabel(status)) + (clean(report.category) ? ' · ' + esc(clean(report.category)) : '') + (Array.isArray(report.coupang_links) && report.coupang_links.length ? ' · 쿠팡 링크 ' + report.coupang_links.length + '개' : '') + (when ? ' · ' + esc(when) : '') +
            (error ? ' · ' + esc(error.slice(0, 120)) : '') +
          '</div>' +
        '</div>' +
        '<span class="pill ' + esc(tone) + '">' + esc(statusLabel(status)) + '</span>' +
        (url ? '<a class="btn" href="' + esc(url) + '" target="_blank" rel="noopener noreferrer">에디터 열기 ↗</a>' : '<span class="muted">에디터 링크 없음</span>') +
      '</div>'
    );
  }

  function channelChipsMarkup(state, totals) {
    var active = state.channel || "";
    var chips = [{ key: "", label: "전체", count: Number(totals.summary.total) || 0 }];
    CHANNELS.forEach(function (channel) {
      var bucket = totals.by_channel && totals.by_channel[channel];
      chips.push({ key: channel, label: CHANNEL_LABELS[channel] || channel, count: bucket ? Number(bucket.total) || 0 : 0 });
    });
    return '<div class="publish-chips" role="group" aria-label="채널 필터" data-publish-chips>' + chips.map(function (chip) {
      var selected = chip.key === active;
      return '<button type="button" class="publish-chip' + (selected ? ' is-active' : '') + '" aria-pressed="' + (selected ? 'true' : 'false') + '" data-publish-action="channel" data-publish-channel-filter="' + esc(chip.key) + '" data-publish-chip="' + esc(chip.key || "all") + '">' +
        esc(chip.label) + ' <b data-publish-chip-count>' + chip.count + '</b></button>';
    }).join("") + '</div>';
  }

  function scopeTotal(state) {
    var totals = state.totals || summarize([]);
    var total = state.channel ? channelTotal(totals, state.channel) : Number(totals.summary.total) || 0;
    var dataset = activeDataset(state);
    return Math.max(total, dataset ? dataset.items.length : 0);
  }

  function resultCountText(state) {
    var dataset = activeDataset(state);
    var loaded = dataset ? dataset.items.length : 0;
    var shown = dataset ? filterReports(dataset.items, { channel: state.channel, query: state.query }).length : 0;
    return "표시 " + shown + " / 불러온 " + loaded + " · 전체 " + scopeTotal(state);
  }

  function groupOpenDefault(state, key, firstKey) {
    if (Object.prototype.hasOwnProperty.call(state.open, key)) return Boolean(state.open[key]);
    if (clean(state.query)) return true;
    return key === firstKey;
  }

  function resultsMarkup(state) {
    var dataset = activeDataset(state);
    if (!dataset) {
      if (state.channel) return '<div class="empty" data-publish-loading>발행 등록 현황을 불러오는 중…</div>';
      return EMPTY_MARKUP;
    }
    if (dataset.loading && !dataset.items.length) {
      return '<div class="empty" data-publish-loading>발행 등록 현황을 불러오는 중…</div>';
    }
    if (!dataset.items.length) {
      if (dataset.error) return '<div class="empty" data-publish-error>' + esc(dataset.error) + '</div>';
      if (state.channel) return '<div class="empty" data-publish-empty-channel>' + esc(channelLabel(state.channel)) + ' 등록 기록이 없습니다.</div>';
      return EMPTY_MARKUP;
    }
    var filtered = filterReports(dataset.items, { channel: state.channel, query: state.query });
    if (!filtered.length) {
      return '<div class="empty" data-publish-empty-filter>' + (clean(state.query) ? "검색 조건에 맞는 발행 기록이 없습니다." : "표시할 발행 기록이 없습니다.") + '</div>';
    }
    var groups = groupReportsByDate(filtered, state.now || new Date());
    var firstKey = groups.length ? groups[0].key : "";
    return groups.map(function (group) {
      return '<details class="publish-group" data-publish-group="' + esc(group.key) + '"' + (groupOpenDefault(state, group.key, firstKey) ? ' open' : '') + '>' +
        '<summary class="publish-group-summary"><span>' + esc(group.label) + '</span> <b>' + group.items.length + '</b>건</summary>' +
        '<div class="list">' + group.items.map(reportRowMarkup).join("") + '</div>' +
      '</details>';
    }).join("");
  }

  function moreMarkup(state) {
    var dataset = activeDataset(state);
    if (!dataset) return "";
    if (dataset.loading) {
      return '<button type="button" class="btn" data-publish-action="load-more" disabled>불러오는 중…</button>';
    }
    if (dataset.error) {
      return '<span class="muted" data-publish-load-error>' + esc(dataset.error) + '</span>' +
        '<button type="button" class="btn" data-publish-action="load-more">다시 불러오기</button>';
    }
    if (!dataset.hasMore) return "";
    var remaining = Math.max(0, Number(dataset.total || 0) - dataset.items.length);
    return '<button type="button" class="btn" data-publish-action="load-more">더 보기' + (remaining ? ' (남은 ' + remaining + '건)' : '') + '</button>';
  }

  function hasAnyRecords(state) {
    var total = Number(state.totals && state.totals.summary && state.totals.summary.total) || 0;
    if (total > 0) return true;
    var all = state.datasets[""];
    if (all && all.items.length) return true;
    var other = activeDataset(state);
    return Boolean(other && other.items.length);
  }

  function renderPanelMarkup(state) {
    var totals = state.totals || summarize([]);
    if (!hasAnyRecords(state)) return EMPTY_MARKUP;
    var summaryMarkup =
      '<div class="publish-report-summary" data-publish-report-summary>' +
        '<span>임시저장 <b>' + totals.summary.draft_saved + '</b></span>' +
        '<span>발행 <b>' + totals.summary.published + '</b></span>' +
        '<span>비공개 업로드 <b>' + totals.summary.uploaded_private + '</b></span>' +
        '<span>일부 공개 업로드 <b>' + totals.summary.uploaded_unlisted + '</b></span>' +
        '<span>인박스 전달 <b>' + totals.summary.inbox_delivered + '</b></span>' +
        '<span>실패 <b>' + totals.summary.failed + '</b></span>' +
        '<span>전체 <b>' + totals.summary.total + '</b></span>' +
        '<span>오늘 발행 <b>' + totals.today.published + '</b></span>' +
        '<span>오늘 실패 <b>' + totals.today.failed + '</b></span>' +
      '</div>';
    var channelSummaryMarkup =
      '<div class="publish-channel-summary" data-publish-channel-summary>' +
      CHANNELS.map(function (channel) {
        var bucket = totals.by_channel[channel] || { published: 0, today_published: 0 };
        return '<span data-publish-channel-count="' + channel + '">' + esc(CHANNEL_LABELS[channel]) +
          ' 누적 발행 <b>' + bucket.published + '</b> · 오늘 <b>' + bucket.today_published + '</b>' +
          (bucket.uploaded_private ? ' · 비공개 업로드 <b>' + bucket.uploaded_private + '</b>' : '') +
          (bucket.uploaded_unlisted ? ' · 일부 공개 업로드 <b>' + bucket.uploaded_unlisted + '</b>' : '') +
          (bucket.inbox_delivered ? ' · 인박스 전달 <b>' + bucket.inbox_delivered + '</b>' : '') +
          (bucket.failed ? ' · 실패 <b>' + bucket.failed + '</b>' : '') + '</span>';
      }).join("") + '</div>';
    return '<div class="publish-panel" data-publish-panel>' +
      summaryMarkup +
      channelSummaryMarkup +
      '<div class="publish-controls" data-publish-controls>' +
        channelChipsMarkup(state, totals) +
        '<div class="publish-search-row">' +
          '<input type="search" class="publish-search" data-publish-search value="' + esc(state.query) + '" placeholder="제목 · 채널 · 슬러그 · 상태 검색" aria-label="발행 등록 검색" autocomplete="off">' +
          '<span class="muted publish-result-count" data-publish-result-count>' + esc(resultCountText(state)) + '</span>' +
        '</div>' +
      '</div>' +
      '<div class="publish-results" data-publish-results>' + resultsMarkup(state) + '</div>' +
      '<div class="publish-more" data-publish-more>' + moreMarkup(state) + '</div>' +
    '</div>';
  }

  function renderMarkup(reports, serverTotals, options) {
    var opts = options || {};
    var state = opts.state || buildViewState(reports, serverTotals);
    return renderPanelMarkup(state);
  }

  /* ---------------------------------------------------------------------------
   * DOM host binding
   * ------------------------------------------------------------------------- */

  function closestAttr(element, attribute) {
    var node = element;
    while (node && typeof node.getAttribute === "function") {
      if (node.getAttribute(attribute) != null) return node;
      node = node.parentElement || node.parentNode || null;
    }
    return null;
  }

  function paint(state) {
    var host = state && state.host;
    if (!host) return;
    var doc = host.ownerDocument || (typeof document !== "undefined" ? document : null);
    var active = doc && doc.activeElement;
    var focusedSearch = active && typeof active.getAttribute === "function" && active.getAttribute("data-publish-search") != null ? active : null;
    var selection = null;
    if (focusedSearch) {
      try { selection = { start: focusedSearch.selectionStart, end: focusedSearch.selectionEnd }; } catch (_) { selection = null; }
    }
    host.innerHTML = renderPanelMarkup(state);
    if (focusedSearch && typeof host.querySelector === "function") {
      var input = host.querySelector("[data-publish-search]");
      if (input && typeof input.focus === "function") {
        input.focus();
        try { if (selection) input.setSelectionRange(selection.start, selection.end); } catch (_) { /* ignore */ }
      }
    }
  }

  function updateResults(state) {
    var host = state && state.host;
    if (!host || typeof host.querySelector !== "function") {
      paint(state);
      return;
    }
    var results = host.querySelector("[data-publish-results]");
    var count = host.querySelector("[data-publish-result-count]");
    var more = host.querySelector("[data-publish-more]");
    if (!results || !count || !more) {
      paint(state);
      return;
    }
    // Typing only swaps the result regions so the search input keeps focus/IME composition.
    results.innerHTML = resultsMarkup(state);
    count.textContent = resultCountText(state);
    more.innerHTML = moreMarkup(state);
  }

  function bindHost(host) {
    if (!host || host.__nexusPublishBound || typeof host.addEventListener !== "function") return;
    host.__nexusPublishBound = true;
    host.addEventListener("click", function (event) {
      var target = closestAttr(event.target, "data-publish-action");
      if (!target) return;
      var action = target.getAttribute("data-publish-action");
      if (action === "channel") {
        if (typeof event.preventDefault === "function") event.preventDefault();
        void selectChannel(target.getAttribute("data-publish-channel-filter") || "");
      } else if (action === "load-more") {
        if (typeof event.preventDefault === "function") event.preventDefault();
        void loadMore();
      }
    });
    host.addEventListener("input", function (event) {
      var target = closestAttr(event.target, "data-publish-search");
      if (!target) return;
      setQuery(target.value || "");
    });
    host.addEventListener("keydown", function (event) {
      var target = closestAttr(event.target, "data-publish-search");
      if (!target) return;
      if (event.key === "Escape") {
        if (typeof event.preventDefault === "function") event.preventDefault();
        setQuery("");
      }
    });
    host.addEventListener("toggle", function (event) {
      var target = event.target;
      if (!target || typeof target.getAttribute !== "function") return;
      var key = target.getAttribute("data-publish-group");
      if (!key) return;
      panel.open[key] = Boolean(target.open);
    }, true);
  }

  function reportsSignature(reports) {
    return reports.map(reportKey).join("~") + "|" + (reports.length ? reportStamp(reports[0]) : "");
  }

  function renderInto(container, reports, serverTotals) {
    if (!container) return;
    var list = (Array.isArray(reports) ? reports : []).filter(validReport);
    panel.totals = summarizeTotals(list, serverTotals);
    var signature = reportsSignature(list);
    var changed = Boolean(panel.allSignature) && panel.allSignature !== signature;
    if (changed) {
      Object.keys(panel.datasets).forEach(function (key) {
        if (key) delete panel.datasets[key];
      });
    }
    panel.allSignature = signature;
    seedAllDataset(panel, list, panel.totals);
    panel.host = container;
    bindHost(container);
    container.innerHTML = renderPanelMarkup(panel);
    if (changed && panel.channel) void selectChannel(panel.channel);
  }

  /* Convert a NEXUS_NAVER_BLOG package (frontend/naver-blog-package.js) into the
     draft payload the manifest/watcher understands. */
  /* 2026-12-31 필수 고지(문서: docs/BLOG_AFFILIATE_AI_DISCLOSURE_RULES.md).
     body_lines 로 넘기는 모든 초안의 첫 줄은 대가성 고지, 그 바로 뒤가 AI 가상인물 고지다. */
  var COUPANG_DISCLOSURE_FALLBACK = "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.";
  var AI_VIRTUAL_PERSON_NOTICE = "광고, 인공지능(AI)을 기반으로 생성된 가상인물이 포함된 게시물입니다.";
  var AI_VIRTUAL_PERSON_LABEL = "광고, 가상 인물";

  function buildDraftPayload(pkg, options) {
    var source = pkg || {};
    var opts = options || {};
    var titles = Array.isArray(source.titles) ? source.titles : [];
    var title = clean(opts.title) || clean(source.headline) || clean(titles[0] && titles[0].text) || clean(source.topic) || "네이버 블로그 초안";
    var lines = [];
    var affiliate = source.affiliate || {};
    var disclosures = Array.isArray(affiliate.disclosures) ? affiliate.disclosures.filter(Boolean) : (affiliate.disclosure ? [affiliate.disclosure] : []);
    var topDisclosure = clean(disclosures[0] || "");
    if (/쿠팡\s*파트너스/.test(topDisclosure)) topDisclosure = (global.NEXUS_NAVER_BLOG && global.NEXUS_NAVER_BLOG.COUPANG_DISCLOSURE) || COUPANG_DISCLOSURE_FALLBACK;
    if (topDisclosure) lines.push(topDisclosure);
    if (source.ai_virtual_person === true) lines.push(AI_VIRTUAL_PERSON_NOTICE);
    var sections = Array.isArray(source.sections) ? source.sections : [];
    sections.forEach(function (section) {
      var heading = clean(section && section.heading);
      if (heading) lines.push("## " + heading);
      var paragraphs = Array.isArray(section && section.paragraphs) ? section.paragraphs : [];
      paragraphs.forEach(function (paragraph) {
        var text = clean(paragraph);
        if (text) lines.push(text);
      });
      lines.push("");
    });
    var images = [];
    var plan = Array.isArray(source.image_plan) ? source.image_plan : [];
    plan.forEach(function (entry, index) {
      var src = clean(entry && entry.src);
      if (!/^https?:\/\//i.test(src)) return;
      images.push({
        placeholder: "img" + (index + 1),
        url: src,
        filename: "image-" + (index + 1) + ".jpg",
        alt: clean(entry && entry.alt),
        caption: clean(entry && entry.caption),
        label: entry && entry.ai_virtual_person === true ? AI_VIRTUAL_PERSON_LABEL : clean(entry && entry.label),
        ai_virtual_person: Boolean(entry && entry.ai_virtual_person === true)
      });
    });
    var tags = (Array.isArray(source.hashtags) ? source.hashtags : [])
      .map(function (tag) { return clean(tag).replace(/^#+/, ""); })
      .filter(Boolean);
    var markdown = "";
    try {
      if (global.NEXUS_NAVER_BLOG && typeof global.NEXUS_NAVER_BLOG.toMarkdown === "function") {
        markdown = global.NEXUS_NAVER_BLOG.toMarkdown(source);
      }
    } catch (_) {
      markdown = "";
    }
    var topic = clean(source.topic) || title;
    var slug = topic.toLowerCase().replace(/[^0-9a-z가-힣]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40) || "naver-blog";
    var postId = clean(opts.post_id) || ("nexus-" + slug + "-" + Date.now().toString(36));
    return {
      post_id: postId,
      channel: clean(opts.channel) || "naver_blog",
      title: title,
      body_lines: lines,
      markdown: markdown,
      images: images,
      tags: tags,
      status: clean(opts.status) || "pending",
      scheduled_at: clean(opts.scheduled_at) || clean(source.schedule_at) || clean(source.scheduled_at),
      affiliate: source.affiliate || null,
      ctas: Array.isArray(source.ctas) ? source.ctas.map(function (cta) { return { variable: cta.variable, active: Boolean(cta.active), url: cta.url || "", platform: cta.platform || "", label: cta.label || "" }; }) : []
    };
  }

  async function fetchPublishReports(options) {
    var opts = options || {};
    var workspaceId = encodeURIComponent(opts.workspaceId || "");
    var limitValue = Number(opts.limit);
    var limit = Number.isFinite(limitValue) && limitValue > 0 ? Math.min(MAX_API_LIMIT, Math.floor(limitValue)) : 50;
    var offsetValue = Number(opts.offset);
    var offset = Number.isFinite(offsetValue) && offsetValue > 0 ? Math.floor(offsetValue) : 0;
    var channel = clean(opts.channel).toLowerCase();
    var query = "limit=" + limit + (offset ? "&offset=" + offset : "") + (channel ? "&channel=" + encodeURIComponent(channel) : "");
    var url = query === "limit=50"
      ? "/api/hosted/workspaces/" + workspaceId + "/publish/report?limit=50"
      : "/api/hosted/workspaces/" + workspaceId + "/publish/report?" + query;
    var response = await fetch(url, {
      credentials: "include",
      cache: "no-store",
      headers: { Accept: "application/json", Authorization: "Bearer " + (opts.accessToken || "") }
    });
    if (!response.ok) throw new Error("등록 현황을 불러오지 못했습니다. (" + response.status + ")");
    return response.json();
  }

  async function registerDraft(options) {
    var opts = options || {};
    var workspaceId = encodeURIComponent(opts.workspaceId || "");
    var response = await fetch("/api/hosted/workspaces/" + workspaceId + "/naver-blog/drafts", {
      method: "POST",
      credentials: "include",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
        Authorization: "Bearer " + (opts.accessToken || "")
      },
      body: JSON.stringify(opts.payload || {})
    });
    var body = await response.json().catch(function () { return {}; });
    if (!response.ok) {
      var error = new Error(typeof body.detail === "string" ? body.detail : "발행 대기열 등록에 실패했습니다. (" + response.status + ")");
      error.status = response.status;
      throw error;
    }
    return body;
  }

  var api = {
    STATUS_LABELS: STATUS_LABELS,
    CHANNEL_LABELS: CHANNEL_LABELS,
    CHANNELS: CHANNELS,
    DATE_GROUPS: DATE_GROUPS,
    statusLabel: statusLabel,
    statusTone: statusTone,
    channelLabel: channelLabel,
    safeEditorUrl: safeEditorUrl,
    summarize: summarize,
    summarizeTotals: summarizeTotals,
    dateGroupKey: dateGroupKey,
    groupReportsByDate: groupReportsByDate,
    matchesQuery: matchesQuery,
    filterReports: filterReports,
    reportRowMarkup: reportRowMarkup,
    createPanelState: createPanelState,
    buildViewState: buildViewState,
    renderPanelMarkup: renderPanelMarkup,
    renderMarkup: renderMarkup,
    renderInto: renderInto,
    configure: configure,
    getPanelState: getPanelState,
    resetPanel: resetPanel,
    selectChannel: selectChannel,
    setQuery: setQuery,
    loadMore: loadMore,
    toggleGroup: toggleGroup,
    buildDraftPayload: buildDraftPayload,
    fetchPublishReports: fetchPublishReports,
    registerDraft: registerDraft
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  global.NexusPublishStatus = api;
})(typeof window !== "undefined" ? window : globalThis);
