/*
 * NEXUS publish-status panel (Naver blog / Tistory registration status)
 *
 * Renders the latest `draft_saved` / `published` / `failed` registration report
 * per draft+channel in the "승인·배포" view and registers a generated Naver blog
 * SEO package as a pending manifest draft for the home-PC watcher
 * (GET /api/naver-blog/manifest -> POST /api/publish/report).
 */
(function (global) {
  "use strict";

  var STATUS_LABELS = {
    draft_saved: "임시저장",
    published: "발행",
    uploaded_private: "비공개 업로드",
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

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (character) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[character];
    });
  }

  function clean(value) {
    return String(value == null ? "" : value).trim();
  }

  function statusLabel(status) {
    var key = clean(status).toLowerCase();
    return STATUS_LABELS[key] || key || "상태 미확인";
  }

  function statusTone(status) {
    var key = clean(status).toLowerCase();
    if (key === "published") return "green";
    if (key === "failed") return "rose";
    if (key === "draft_saved" || key === "uploaded_private" || key === "inbox_delivered") return "amber";
    return "";
  }

  function channelLabel(channel) {
    var key = clean(channel).toLowerCase();
    return CHANNEL_LABELS[key] || key || "채널 미확인";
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

  function summarize(reports) {
    var list = Array.isArray(reports) ? reports.filter(function (item) { return item && typeof item === "object"; }) : [];
    var summary = { draft_saved: 0, published: 0, uploaded_private: 0, inbox_delivered: 0, failed: 0, total: list.length };
    var byChannel = {};
    list.forEach(function (report) {
      var status = clean(report.status).toLowerCase();
      if (Object.prototype.hasOwnProperty.call(summary, status) && status !== "total") summary[status] += 1;
      var channel = clean(report.channel).toLowerCase() || "naver_blog";
      if (!byChannel[channel]) byChannel[channel] = { draft_saved: 0, published: 0, uploaded_private: 0, inbox_delivered: 0, failed: 0, total: 0, today_published: 0, today_failed: 0, today_uploaded_private: 0, today_inbox_delivered: 0 };
      byChannel[channel].total += 1;
      if (Object.prototype.hasOwnProperty.call(byChannel[channel], status) && status !== "total") byChannel[channel][status] += 1;
    });
    CHANNELS.forEach(function (channel) {
      if (!byChannel[channel]) byChannel[channel] = { draft_saved: 0, published: 0, uploaded_private: 0, inbox_delivered: 0, failed: 0, total: 0, today_published: 0, today_failed: 0, today_uploaded_private: 0, today_inbox_delivered: 0 };
    });
    var today = new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Seoul" });
    var todaySummary = { published: 0, failed: 0, uploaded_private: 0, inbox_delivered: 0, total: 0 };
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

  function renderMarkup(reports, serverTotals) {
    var list = Array.isArray(reports) ? reports.filter(function (item) { return item && typeof item === "object"; }) : [];
    if (!list.length) {
      return '<div class="empty" data-publish-report-empty>아직 등록 상태 보고가 없습니다. 집 PC 워처가 임시저장·발행 결과를 보내면 여기에 채널별 현황이 표시됩니다.</div>';
    }
    // Server totals cover all records; the list itself is capped by the API limit.
    var totals = serverTotals || summarize(list);
    var summaryMarkup =
      '<div class="publish-report-summary" data-publish-report-summary>' +
        '<span>임시저장 <b>' + totals.summary.draft_saved + '</b></span>' +
        '<span>발행 <b>' + totals.summary.published + '</b></span>' +
        '<span>비공개 업로드 <b>' + totals.summary.uploaded_private + '</b></span>' +
        '<span>인박스 전달 <b>' + totals.summary.inbox_delivered + '</b></span>' +
        '<span>실패 <b>' + totals.summary.failed + '</b></span>' +
        '<span>전체 <b>' + totals.summary.total + '</b></span>' +
        '<span>오늘 발행 <b>' + totals.today.published + '</b></span>' +
        '<span>오늘 실패 <b>' + totals.today.failed + '</b></span>' +
      '</div>' +
      '<div class="publish-channel-summary" data-publish-channel-summary>' +
      CHANNELS.map(function (channel) {
        var bucket = totals.by_channel[channel] || { published: 0, today_published: 0 };
        return '<span data-publish-channel-count="' + channel + '">' + esc(CHANNEL_LABELS[channel]) +
          ' 누적 발행 <b>' + bucket.published + '</b> · 오늘 <b>' + bucket.today_published + '</b>' +
          (bucket.uploaded_private ? ' · 비공개 업로드 <b>' + bucket.uploaded_private + '</b>' : '') +
          (bucket.inbox_delivered ? ' · 인박스 전달 <b>' + bucket.inbox_delivered + '</b>' : '') +
          (bucket.failed ? ' · 실패 <b>' + bucket.failed + '</b>' : '') + '</span>';
      }).join("") + '</div>';
    return summaryMarkup + '<div class="list" data-publish-report-rows>' + list.map(reportRowMarkup).join("") + '</div>';
  }

  function renderInto(container, reports, serverTotals) {
    if (!container) return;
    container.innerHTML = renderMarkup(reports, serverTotals);
  }

  /* Convert a NEXUS_NAVER_BLOG package (frontend/naver-blog-package.js) into the
     draft payload the manifest/watcher understands. */
  function buildDraftPayload(pkg, options) {
    var source = pkg || {};
    var opts = options || {};
    var titles = Array.isArray(source.titles) ? source.titles : [];
    var title = clean(opts.title) || clean(source.headline) || clean(titles[0] && titles[0].text) || clean(source.topic) || "네이버 블로그 초안";
    var lines = [];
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
        caption: clean(entry && entry.caption)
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
    var response = await fetch("/api/hosted/workspaces/" + workspaceId + "/publish/report?limit=50", {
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
    statusLabel: statusLabel,
    statusTone: statusTone,
    channelLabel: channelLabel,
    safeEditorUrl: safeEditorUrl,
    summarize: summarize,
    reportRowMarkup: reportRowMarkup,
    renderMarkup: renderMarkup,
    renderInto: renderInto,
    buildDraftPayload: buildDraftPayload,
    fetchPublishReports: fetchPublishReports,
    registerDraft: registerDraft
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  global.NexusPublishStatus = api;
})(typeof window !== "undefined" ? window : globalThis);
