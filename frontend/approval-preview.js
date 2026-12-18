/* NEXUS approval preview & workflow bridge helpers.
 *
 * Renders the final authored output for the human approval step before anything
 * leaves NEXUS:
 *   - blog posts (Naver / Tistory): title, formatted body (headings, tables,
 *     lists, quotes, paragraphs), attached images, Coupang/affiliate links and
 *     disclosure, tags
 *   - short-form video (YouTube / TikTok / Instagram): video preview or
 *     storyboard + scene script, captions, voice script, title/description/
 *     hashtags per platform variant, and the destination channel + privacy
 *
 * Everything is escaped; only http(s) URLs become links or images. The helper
 * is pure (no DOM access) so Node unit tests can exercise it directly.
 */
(function (global) {
  'use strict';

  var CHANNEL_LABELS = {
    naver_blog: '네이버 블로그',
    tistory: '티스토리'
  };
  var PLATFORM_LABELS = {
    youtube: 'YouTube Shorts',
    tiktok: 'TikTok',
    instagram: 'Instagram Reels',
    facebook: 'Facebook Reels',
    linkedin: 'LinkedIn'
  };
  var TARGET_PLATFORM_LABELS = {
    youtube: 'YouTube',
    tiktok: 'TikTok',
    instagram: 'Instagram'
  };
  var VARIANT_STATUS_LABELS = {
    queued: '제작 대기',
    rendering: '렌더링 중',
    review_pending: '승인 대기',
    approved: '승인 완료',
    failed: '실패',
    cancelled: '취소'
  };
  var PENDING_STATUSES = ['pending', 'queued', 'ready', 'draft', 'approved'];
  var JOB_STAGE_LABELS = {
    queued: '제작 대기',
    rendering: '영상 제작 중',
    rendered: '검수 대기',
    review_pending: '최종 승인 대기',
    approved: '승인 완료',
    uploading: '비공개 업로드 중',
    published: '게시 완료',
    failed: '실패 · 확인 필요',
    cancelled: '반려'
  };
  var DRAFT_STATUS_LABELS = {
    pending: '승인 대기',
    queued: '발행 대기',
    ready: '발행 준비',
    draft: '초안',
    approved: '승인 완료',
    draft_saved: '임시저장',
    published: '발행 완료',
    failed: '실패',
    cancelled: '반려',
    approved_local: '승인 (로컬 보관)'
  };

  function clean(value) {
    return String(value == null ? '' : value).replace(/\s+/g, ' ').trim();
  }

  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (character) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[character];
    });
  }

  function safeUrl(value) {
    var raw = clean(value);
    if (!raw) return '';
    if (!/^https?:\/\//i.test(raw)) return '';
    if (/^https?:\/\/[^/?#]*@/i.test(raw)) return '';
    try {
      var url = new URL(raw);
      if (url.protocol !== 'https:' && url.protocol !== 'http:') return '';
      if (url.username || url.password) return '';
      return url.href;
    } catch (_) {
      return '';
    }
  }

  function looksLikeUrl(value) {
    return /^https?:\/\/[^\s<>"']+$/i.test(clean(value));
  }

  function channelLabel(channel) {
    var key = clean(channel).toLowerCase() || 'naver_blog';
    return CHANNEL_LABELS[key] || key;
  }

  function platformLabel(platformId) {
    var key = clean(platformId).toLowerCase();
    return PLATFORM_LABELS[key] || key || '플랫폼 미지정';
  }

  function draftStatusLabel(status) {
    var key = clean(status).toLowerCase();
    return DRAFT_STATUS_LABELS[key] || key || '상태 미확인';
  }

  function jobStageLabel(stage) {
    var key = clean(stage).toLowerCase();
    return JOB_STAGE_LABELS[key] || clean(stage) || '승인 대기';
  }

  function isPendingBlogStatus(status) {
    return PENDING_STATUSES.indexOf(clean(status).toLowerCase()) >= 0 || clean(status).toLowerCase() === 'approved_local';
  }

  /* Statuses that still need a human approval decision in Review · Publish.
     A server-side 'approved' draft is already approved and is no longer awaiting review. */
  function isAwaitingApprovalBlogStatus(status) {
    var key = clean(status).toLowerCase();
    return key === 'pending' || key === 'queued' || key === 'ready' || key === 'draft' || key === 'approved_local';
  }

  function normalizeTag(tag) {
    return clean(tag).replace(/^#+/, '');
  }

  function formatClock(ms) {
    var total = Math.max(0, Math.round(Number(ms || 0) / 1000));
    var minutes = Math.floor(total / 60);
    var seconds = total % 60;
    return String(minutes).padStart(2, '0') + ':' + String(seconds).padStart(2, '0');
  }

  function formatDate(value) {
    if (!value) return '';
    var date = new Date(value);
    if (Number.isNaN(date.getTime())) return clean(value);
    try {
      return date.toLocaleString('ko-KR', { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' });
    } catch (_) {
      return clean(value);
    }
  }

  /* ---------------------------------------------------------------- markdown */

  function applyLinks(text) {
    return text.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, function (match, label, url) {
      var href = safeUrl(url.replace(/&amp;/g, '&'));
      if (!href) return label + ' (' + url + ')';
      return '<a href="' + esc(href) + '" target="_blank" rel="noopener noreferrer">' + label + '</a>';
    });
  }

  function autolink(text) {
    return text.replace(/(^|[\s(])(https?:\/\/[^\s<>"']+)/g, function (match, prefix, raw) {
      var trailing = '';
      var url = raw;
      var punctuation = /[.,;:!?)\]}>]+$/;
      var found = punctuation.exec(url);
      if (found) {
        trailing = found[0];
        url = url.slice(0, url.length - trailing.length);
      }
      var href = safeUrl(url.replace(/&amp;/g, '&'));
      if (!href) return match;
      return prefix + '<a href="' + esc(href) + '" target="_blank" rel="noopener noreferrer">' + esc(url) + '</a>' + trailing;
    });
  }

  function renderInline(input) {
    var text = esc(String(input == null ? '' : input));
    text = text.replace(/`([^`]+)`/g, '<code>$1</code>');
    text = text.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    text = text.replace(/(^|[^*])\*([^*\s][^*]*)\*/g, '$1<em>$2</em>');
    text = applyLinks(text);
    text = autolink(text);
    text = text.replace(/(^|\s)(#[0-9A-Za-z가-힣_]+)/g, '$1<span class="ap-hashtag">$2</span>');
    return text;
  }

  function splitTableRow(line) {
    var trimmed = String(line || '').trim().replace(/^\|/, '').replace(/\|$/, '');
    return trimmed.split('|').map(function (cell) { return cell.trim(); });
  }

  function isTableSeparator(line) {
    return /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$/.test(String(line || '')) && /\|/.test(String(line || ''));
  }

  function isBlockStart(lines, index) {
    var line = String(lines[index] || '');
    var trimmed = line.trim();
    if (!trimmed) return true;
    if (/^```/.test(trimmed)) return true;
    if (/^#{1,4}\s+/.test(trimmed)) return true;
    if (/^>\s?/.test(trimmed)) return true;
    if (/^([-*+]|\d+[.)])\s+/.test(trimmed)) return true;
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) return true;
    if (/^!\[[^\]]*\]\([^)]*\)\s*$/.test(trimmed)) return true;
    if (trimmed.indexOf('|') >= 0 && index + 1 < lines.length && isTableSeparator(lines[index + 1])) return true;
    return false;
  }

  function renderMarkdown(markdown) {
    var lines = String(markdown || '').replace(/\r\n?/g, '\n').split('\n');
    var html = [];
    var index = 0;
    while (index < lines.length) {
      var line = lines[index];
      var trimmed = String(line || '').trim();
      if (!trimmed) { index += 1; continue; }

      if (/^```/.test(trimmed)) {
        var code = [];
        index += 1;
        while (index < lines.length && !/^```/.test(String(lines[index]).trim())) {
          code.push(lines[index]);
          index += 1;
        }
        if (index < lines.length) index += 1;
        html.push('<pre class="ap-code"><code>' + esc(code.join('\n')) + '</code></pre>');
        continue;
      }

      var heading = /^(#{1,4})\s+(.*)$/.exec(trimmed);
      if (heading) {
        var level = Math.min(4, heading[1].length + 1);
        html.push('<h' + level + ' class="ap-md-heading">' + renderInline(heading[2]) + '</h' + level + '>');
        index += 1;
        continue;
      }

      if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
        html.push('<hr class="ap-md-rule">');
        index += 1;
        continue;
      }

      if (/^>\s?/.test(trimmed)) {
        var quote = [];
        while (index < lines.length && /^>\s?/.test(String(lines[index]).trim())) {
          quote.push(String(lines[index]).trim().replace(/^>\s?/, ''));
          index += 1;
        }
        html.push('<blockquote class="ap-md-quote">' + quote.map(renderInline).join('<br>') + '</blockquote>');
        continue;
      }

      var standaloneImage = /^!\[([^\]]*)\]\(([^)\s]+)\)\s*$/.exec(trimmed);
      if (standaloneImage) {
        var imageSrc = safeUrl(standaloneImage[2]);
        if (imageSrc) {
          html.push('<figure class="ap-md-figure" data-ap-md-image><img src="' + esc(imageSrc) + '" alt="' + esc(standaloneImage[1]) + '" loading="lazy">' +
            '<figcaption>' + esc(standaloneImage[1]) + '</figcaption></figure>');
        } else {
          html.push('<p class="ap-image-placeholder" data-ap-md-image-placeholder>🖼 ' + esc(standaloneImage[1] || '이미지') + ' · ' + esc(standaloneImage[2]) + '</p>');
        }
        index += 1;
        continue;
      }

      if (trimmed.indexOf('|') >= 0 && index + 1 < lines.length && isTableSeparator(lines[index + 1])) {
        var headerCells = splitTableRow(trimmed);
        index += 2;
        var rows = [];
        while (index < lines.length && String(lines[index]).trim() && String(lines[index]).indexOf('|') >= 0) {
          rows.push(splitTableRow(lines[index]));
          index += 1;
        }
        var tableHtml = '<div class="ap-table-wrap" data-ap-md-table><table class="ap-md-table"><thead><tr>' +
          headerCells.map(function (cell) { return '<th>' + renderInline(cell) + '</th>'; }).join('') +
          '</tr></thead><tbody>' +
          rows.map(function (row) {
            return '<tr>' + headerCells.map(function (_, cellIndex) {
              return '<td>' + renderInline(row[cellIndex] || '') + '</td>';
            }).join('') + '</tr>';
          }).join('') +
          '</tbody></table></div>';
        html.push(tableHtml);
        continue;
      }

      var unordered = /^[-*+]\s+/.test(trimmed);
      var ordered = /^\d+[.)]\s+/.test(trimmed);
      if (unordered || ordered) {
        var pattern = ordered ? /^\d+[.)]\s+/ : /^[-*+]\s+/;
        var items = [];
        while (index < lines.length && pattern.test(String(lines[index]).trim())) {
          items.push('<li>' + renderInline(String(lines[index]).trim().replace(pattern, '')) + '</li>');
          index += 1;
        }
        html.push((ordered ? '<ol class="ap-md-list">' : '<ul class="ap-md-list">') + items.join('') + (ordered ? '</ol>' : '</ul>'));
        continue;
      }

      var paragraph = [];
      while (index < lines.length && !isBlockStart(lines, index)) {
        paragraph.push(String(lines[index]).trim());
        index += 1;
      }
      if (paragraph.length) html.push('<p>' + paragraph.map(renderInline).join('<br>') + '</p>');
      else index += 1;
    }
    return html.join('\n');
  }

  function renderBodyLines(bodyLines) {
    var lines = Array.isArray(bodyLines) ? bodyLines : [];
    var html = [];
    var list = [];
    function flushList() {
      if (!list.length) return;
      html.push('<ul class="ap-md-list">' + list.map(function (item) { return '<li>' + renderInline(item) + '</li>'; }).join('') + '</ul>');
      list = [];
    }
    lines.forEach(function (raw) {
      var line = String(raw == null ? '' : raw).trim();
      if (!line) { flushList(); return; }
      var heading = /^(#{1,4})\s+(.*)$/.exec(line);
      if (heading) {
        flushList();
        var level = Math.min(4, heading[1].length + 1);
        html.push('<h' + level + ' class="ap-md-heading">' + renderInline(heading[2]) + '</h' + level + '>');
        return;
      }
      if (/^[-*+]\s+/.test(line)) {
        list.push(line.replace(/^[-*+]\s+/, ''));
        return;
      }
      flushList();
      html.push('<p>' + renderInline(line) + '</p>');
    });
    flushList();
    return html.join('\n');
  }

  /* ------------------------------------------------------------------- blog */

  function firstHttpUrl(text) {
    var match = /(https?:\/\/[^\s<>"')]+)/i.exec(String(text || ''));
    if (!match) return '';
    var raw = match[1].replace(/[.,;:!?]+$/, '');
    return safeUrl(raw);
  }

  function normalizeAffiliate(input, markdown, bodyLines) {
    var source = input || {};
    var url = safeUrl(source.url);
    var label = clean(source.label) || '';
    var disclosure = clean(source.disclosure) || '';
    var active = Boolean(source.active) || Boolean(url) || Boolean(disclosure);
    if (!url) {
      var text = [String(markdown || '')].concat(Array.isArray(bodyLines) ? bodyLines : []).join('\n');
      var explicit = /제휴\s*링크\s*[:：]\s*(https?:\/\/\S+)/i.exec(text);
      if (explicit) url = safeUrl(explicit[1]);
      if (!url) {
        var coupang = /(https?:\/\/(?:link\.)?coupang\.com[^\s<>"')]+)/i.exec(text);
        if (coupang) url = safeUrl(coupang[1]);
      }
      if (!disclosure) {
        var disclosureLine = text.split('\n').map(clean).find(function (line) {
          return /파트너스 활동|제휴 활동|수수료를 제공받/.test(line);
        });
        if (disclosureLine) disclosure = disclosureLine;
      }
    }
    if (url && !label) label = /coupang/i.test(url) ? '쿠팡 파트너스' : '제휴 링크';
    if (disclosure) active = true;
    return { active: active, label: label || '제휴', url: url || '', disclosure: disclosure || '' };
  }

  function normalizeImages(images) {
    var out = [];
    (Array.isArray(images) ? images : []).forEach(function (image) {
      if (!image) return;
      var src = safeUrl(typeof image === 'string' ? image : image.url || image.src);
      if (!src) return;
      out.push({ url: src, alt: clean(image.alt || image.caption || ''), caption: clean(image.caption || image.alt || '') });
    });
    return out;
  }

  function renderBlogPreview(input) {
    var data = input || {};
    var channel = channelLabel(data.channel);
    var status = draftStatusLabel(data.status || 'pending');
    var title = clean(data.title) || '제목 없음';
    var markdown = String(data.markdown || '');
    var bodyLines = Array.isArray(data.body_lines) ? data.body_lines : [];
    var bodyHtml = markdown.trim() ? renderMarkdown(markdown) : renderBodyLines(bodyLines);
    var images = normalizeImages(data.images);
    var tags = (Array.isArray(data.tags) ? data.tags : []).map(normalizeTag).filter(Boolean);
    var affiliate = normalizeAffiliate(data.affiliate, markdown, bodyLines);
    var meta = [data.post_id ? 'ID ' + clean(data.post_id) : '', formatDate(data.updated_at || data.created_at)].filter(Boolean).join(' · ');

    var html = [];
    html.push('<section class="ap-preview ap-blog-preview" data-ap-blog-preview data-ap-blog-channel="' + esc(channel) + '">');
    html.push('  <div class="ap-preview-toolbar">');
    html.push('    <span class="ap-channel-badge">' + esc(channel) + '</span>');
    html.push('    <span class="ap-pill amber" data-ap-blog-status>' + esc(status) + '</span>');
    html.push('    <span class="ap-preview-note">외부 발행 전 최종 작성물 · 사람이 승인해야 발행 대기로 넘어갑니다.</span>');
    html.push('  </div>');
    html.push('  <article class="ap-blog-sheet">');
    html.push('    <h2 class="ap-blog-title" data-ap-blog-title>' + esc(title) + '</h2>');
    if (meta) html.push('    <p class="ap-blog-meta">' + esc(meta) + '</p>');
    if (affiliate.disclosure) {
      html.push('    <p class="ap-affiliate-disclosure" data-ap-affiliate-disclosure data-placement="top">' + esc(affiliate.disclosure) + '</p>');
    }
    html.push('    <div class="ap-blog-body" data-ap-blog-body>' + bodyHtml + '</div>');
    if (images.length) {
      html.push('    <div class="ap-blog-images" data-ap-blog-images>');
      images.forEach(function (image) {
        html.push('      <figure class="ap-blog-image" data-ap-blog-image><img src="' + esc(image.url) + '" alt="' + esc(image.alt) + '" loading="lazy">' +
          (image.caption ? '<figcaption>' + esc(image.caption) + '</figcaption>' : '') + '</figure>');
      });
      html.push('    </div>');
    } else {
      html.push('    <p class="ap-note" data-ap-blog-images-empty>첨부 이미지 없음</p>');
    }
    html.push('    <div class="ap-affiliate" data-ap-affiliate data-ap-affiliate-active="' + (affiliate.active ? 'true' : 'false') + '">');
    html.push('      <b>제휴 · 쿠팡 링크</b>');
    if (affiliate.url) {
      html.push('      <a class="ap-affiliate-link" href="' + esc(affiliate.url) + '" target="_blank" rel="sponsored nofollow noopener noreferrer">' + esc(affiliate.label) + ' · ' + esc(affiliate.url) + '</a>');
    } else if (affiliate.active) {
      html.push('      <span class="ap-note">제휴 링크 URL이 입력되지 않았습니다.</span>');
    } else {
      html.push('      <span class="ap-note" data-ap-affiliate-empty>제휴·쿠팡 링크 없음</span>');
    }
    html.push('    </div>');
    if (affiliate.disclosure) {
      html.push('    <p class="ap-affiliate-disclosure" data-ap-affiliate-disclosure data-placement="bottom">' + esc(affiliate.disclosure) + '</p>');
    }
    html.push('    <div class="ap-tags" data-ap-blog-tags>' + (tags.length ? tags.map(function (tag) { return '<span class="ap-hashtag">#' + esc(tag) + '</span>'; }).join('') : '<span class="ap-note">태그 없음</span>') + '</div>');
    html.push('  </article>');
    html.push('</section>');
    return html.join('\n');
  }

  /* ------------------------------------------------------------------ video */

  function parseScenes(script) {
    var lines = String(script || '').split(/\n+/).map(function (line) { return line.trim(); }).filter(Boolean);
    var scenes = [];
    var current = null;
    lines.forEach(function (line) {
      var bracket = /^\[([^\]]+)\]/.exec(line);
      var numbered = /^장면\s*\d+\s*[·:.-]/.test(line);
      if (bracket || numbered) {
        if (current) scenes.push(current);
        var heading = bracket ? bracket[1] : line;
        var rest = bracket ? line.replace(/^\[[^\]]+\]\s*/, '') : '';
        current = { heading: heading, lines: rest ? [rest] : [] };
      } else if (current) {
        current.lines.push(line);
      } else {
        current = { heading: '도입', lines: [line] };
      }
    });
    if (current) scenes.push(current);
    return scenes;
  }

  function collectCaptionTracks(project) {
    var tracks = [];
    var source = Array.isArray(project && project.tracks) ? project.tracks : [];
    source.forEach(function (track) {
      if (!track || track.kind !== 'caption') return;
      var cues = (Array.isArray(track.cues) ? track.cues : []).slice().sort(function (a, b) {
        return (Number(a.start_ms) || 0) - (Number(b.start_ms) || 0);
      });
      if (cues.length) tracks.push({ language: track.language || 'ko', cues: cues });
    });
    return tracks;
  }

  function targetChannelText(job, channel) {
    var platform = clean(channel && channel.platform) || '';
    var platformIds = String(platform || '').split(/[,\s]+/).filter(Boolean);
    var label = platformIds.length ? platformIds.map(function (id) { return TARGET_PLATFORM_LABELS[clean(id).toLowerCase()] || platformLabel(id); }).join(' · ') : '대상 채널 미지정';
    var name = clean(channel && channel.display_name) || '';
    var privacy = clean(job && job.privacy_status).toLowerCase();
    var visibility = privacy && privacy !== 'private' ? '공개 업로드' : '비공개 업로드';
    return label + (name ? ' · ' + name : '') + ' · ' + visibility;
  }

  function renderVideoPreview(input) {
    var data = input || {};
    var job = data.job || {};
    var channel = data.channel || {};
    var variants = Array.isArray(data.variants) ? data.variants : [];
    var project = data.project || null;
    var title = clean(job.title) || clean(job.topic) || '제목 미정';
    var topic = clean(job.topic);
    var script = String(job.script || '');
    var scenes = parseScenes(script);
    var captionTracks = collectCaptionTracks(project);
    var signedUrl = safeUrl(data.signed_url || '');
    if (!signedUrl) {
      variants.some(function (variant) {
        var candidate = safeUrl(variant && variant.signed_url);
        if (candidate) { signedUrl = candidate; return true; }
        return false;
      });
    }
    var target = targetChannelText(job, channel);

    var html = [];
    html.push('<section class="ap-preview ap-video-preview" data-ap-video-preview>');
    html.push('  <div class="ap-preview-toolbar">');
    html.push('    <span class="ap-channel-badge">숏폼 영상</span>');
    html.push('    <span class="ap-pill amber" data-ap-video-stage>' + esc(jobStageLabel(job.stage)) + '</span>');
    html.push('    <span class="ap-preview-note">외부 업로드 전 최종 작성물 · 공개 게시·업로드는 사람이 승인해야 진행됩니다.</span>');
    html.push('  </div>');
    html.push('  <div class="ap-video-grid">');
    html.push('    <div class="ap-video-left">');
    if (signedUrl) {
      html.push('      <video class="preview ap-video-player" controls playsinline preload="metadata" src="' + esc(signedUrl) + '" data-ap-video-player></video>');
      html.push('      <p class="ap-note">보안 서명 URL · 제한 시간 동안 재생 가능</p>');
    } else {
      html.push('      <div class="ap-video-placeholder" data-ap-video-player-missing><b>영상 미리보기 준비 대기</b><span>렌더링 완료 전에는 장면·자막·대본으로 작성을 확인합니다.</span></div>');
    }
    html.push('      <div class="ap-target-channel" data-ap-video-target><span>대상 채널</span><b>' + esc(target) + '</b></div>');
    html.push('      <div class="ap-block">');
    html.push('        <h4>콘텐츠 제목</h4>');
    html.push('        <p class="ap-video-title" data-ap-video-title>' + esc(title) + '</p>');
    if (topic && topic !== title) html.push('        <p class="ap-note" data-ap-video-topic>트렌드 주제 · ' + esc(topic) + '</p>');
    html.push('      </div>');
    html.push('      <div class="ap-block">');
    html.push('        <h4>장면 구성 · 스토리보드 <small>' + scenes.length + '개 장면</small></h4>');
    html.push('        <div class="ap-scene-list" data-ap-video-scenes>');
    scenes.forEach(function (scene, index) {
      html.push('          <article class="ap-scene-card" data-ap-video-scene><span class="ap-scene-index">' + String(index + 1).padStart(2, '0') + '</span><div><b>' + esc(scene.heading) + '</b>' +
        scene.lines.map(function (line) { return '<p>' + esc(line) + '</p>'; }).join('') + '</div></article>');
    });
    if (!scenes.length) html.push('          <p class="ap-note">장면 대본이 비어 있습니다.</p>');
    html.push('        </div>');
    html.push('      </div>');
    html.push('      <div class="ap-block">');
    html.push('        <h4>음성 · 대본 전문</h4>');
    html.push('        <pre class="ap-script" data-ap-video-script>' + esc(script || '대본이 비어 있습니다.') + '</pre>');
    html.push('      </div>');
    html.push('    </div>');
    html.push('    <div class="ap-video-right">');
    html.push('      <div class="ap-block">');
    html.push('        <h4>자막 <small>' + (captionTracks.length ? captionTracks.map(function (track) { return track.language + ' ' + track.cues.length + '개'; }).join(' · ') : '자막 구간 없음') + '</small></h4>');
    html.push('        <div class="ap-caption-list" data-ap-video-captions>');
    if (captionTracks.length) {
      captionTracks.forEach(function (track) {
        track.cues.forEach(function (cue) {
          html.push('          <div class="ap-caption-row" data-ap-caption-cue><time>' + esc(formatClock(cue.start_ms)) + ' → ' + esc(formatClock(cue.end_ms)) + '</time><span>' + esc(clean(cue.text)) + '</span></div>');
        });
      });
    } else {
      html.push('          <p class="ap-note">타임라인 자막 구간이 아직 저장되지 않았습니다.</p>');
    }
    html.push('        </div>');
    html.push('      </div>');
    html.push('      <div class="ap-block">');
    html.push('        <h4>플랫폼별 게시 메타데이터 <small>' + variants.length + '개 파생본</small></h4>');
    html.push('        <div class="ap-variant-list" data-ap-video-variants>');
    if (variants.length) {
      variants.forEach(function (variant) {
        var metadata = variant && variant.metadata && typeof variant.metadata === 'object' ? variant.metadata : {};
        var content = metadata.content && typeof metadata.content === 'object' ? metadata.content : {};
        var variantTitle = clean(content.title) || title;
        var description = clean(content.description || content.copy_text || '');
        var hashtags = (Array.isArray(content.hashtags) ? content.hashtags : []).map(function (tag) {
          return String(tag).indexOf('#') === 0 ? String(tag) : '#' + String(tag);
        }).filter(Boolean);
        var statusKey = clean(variant.status).toLowerCase();
        html.push('          <article class="ap-variant-card" data-ap-video-variant data-platform="' + esc(variant.platform_id) + '">');
        html.push('            <div class="ap-variant-head"><b>' + esc(platformLabel(variant.platform_id)) + '</b><span class="ap-pill" data-ap-variant-status>' + esc(VARIANT_STATUS_LABELS[statusKey] || statusKey || '상태 미확인') + '</span></div>');
        html.push('            <p class="ap-note">' + esc([variant.locale ? '대상 언어 ' + variant.locale : '', metadata.width && metadata.height ? metadata.width + '×' + metadata.height : '', content.localization_status === 'translated_requires_review' ? '번역본 · 검수 필요' : ''].filter(Boolean).join(' · ')) + '</p>');
        html.push('            <div class="ap-variant-field"><span>제목</span><b data-ap-variant-title>' + esc(variantTitle) + '</b></div>');
        html.push('            <div class="ap-variant-field"><span>설명 · 캡션</span><p data-ap-variant-description>' + esc(description || '설명이 비어 있습니다.') + '</p></div>');
        html.push('            <div class="ap-variant-field"><span>해시태그</span><div class="ap-tags" data-ap-variant-hashtags>' + (hashtags.length ? hashtags.map(function (tag) { return '<span class="ap-hashtag">' + esc(tag) + '</span>'; }).join('') : '<span class="ap-note">해시태그 없음</span>') + '</div></div>');
        html.push('          </article>');
      });
    } else {
      html.push('          <p class="ap-note">플랫폼별 파생본이 아직 생성되지 않았습니다. 승인 시 렌더·파생본 생성이 진행됩니다.</p>');
    }
    html.push('        </div>');
    html.push('      </div>');
    html.push('    </div>');
    html.push('  </div>');
    html.push('</section>');
    return html.join('\n');
  }

  /* ----------------------------------------------------------- flow bridge */

  function flowBridgeHtml(model) {
    var data = model || {};
    var stage = clean(data.stage) || 'idle';
    var view = clean(data.view) || '';
    var steps = [
      ['dashboard', '01', '인텔리전스', '트렌드 선택'],
      ['studio', '02', '스튜디오', '내용 작성'],
      ['review', '03', '승인 · 배포', '미리보기 후 승인']
    ];
    var current = 'dashboard';
    if (view === 'review' || view === 'publishing') current = 'review';
    else if (stage === 'submitted') current = 'review';
    else if (view === 'studio' || stage === 'studio') current = 'studio';
    var activeIndex = steps.findIndex(function (step) { return step[0] === current; });
    if (activeIndex < 0) activeIndex = 0;
    var topic = clean(data.topic);
    var title = clean(data.title);
    var reviewCount = Number(data.reviewCount || 0);
    var contextParts = [];
    if (topic) contextParts.push('트렌드 “' + topic + '”');
    if (title && title !== topic) contextParts.push('작성물 “' + title + '”');
    var stepHtml = steps.map(function (step, index) {
      var isActive = index === activeIndex;
      var isDone = index < activeIndex;
      return '<button type="button" class="flow-step' + (isActive ? ' is-active' : '') + (isDone ? ' is-done' : '') + '" data-flow-step="' + step[0] + '" data-flow-goto="' + step[0] + '"' + (isActive ? ' aria-current="step"' : '') + '>' +
        '<span class="flow-step-no">' + step[1] + '</span><span class="flow-step-copy"><b>' + step[2] + '</b><small>' + step[3] + '</small></span></button>';
    }).join('<span class="flow-step-arrow" aria-hidden="true">→</span>');
    var action = '';
    if (stage === 'submitted' && view !== 'review' && view !== 'publishing') {
      action = '<span class="flow-bridge-count" data-flow-review-count>승인 대기 ' + reviewCount + '건</span><button type="button" class="btn primary flow-bridge-action" data-flow-action="review" data-flow-goto="review">승인 화면에서 미리보기 →</button>';
    } else if (current === 'studio') {
      action = '<button type="button" class="btn flow-bridge-action" data-flow-action="review" data-flow-goto="review">승인 · 배포에서 확인 →</button>';
    } else if (current === 'review') {
      action = '<span class="flow-bridge-count" data-flow-review-count>승인 대기 ' + reviewCount + '건</span><button type="button" class="btn flow-bridge-action" data-flow-action="studio" data-flow-goto="studio">스튜디오로 돌아가기</button>';
    }
    var show = Boolean(topic || title || stage === 'studio' || stage === 'submitted' || view === 'studio' || view === 'review' || view === 'publishing');
    return '<div class="flow-bridge-inner"' + (show ? '' : ' hidden') + ' data-flow-stage="' + esc(stage) + '" data-flow-current="' + esc(current) + '">' +
      '<div class="flow-bridge-steps" aria-label="작업 흐름">' + stepHtml + '</div>' +
      (contextParts.length ? '<div class="flow-bridge-context" data-flow-context>' + esc(contextParts.join(' · ')) + '</div>' : '') +
      (action ? '<div class="flow-bridge-actions">' + action + '</div>' : '') +
      '</div>';
  }

  var api = {
    CHANNEL_LABELS: CHANNEL_LABELS,
    PLATFORM_LABELS: PLATFORM_LABELS,
    channelLabel: channelLabel,
    platformLabel: platformLabel,
    draftStatusLabel: draftStatusLabel,
    jobStageLabel: jobStageLabel,
    isPendingBlogStatus: isPendingBlogStatus,
    isAwaitingApprovalBlogStatus: isAwaitingApprovalBlogStatus,
    safeUrl: safeUrl,
    looksLikeUrl: looksLikeUrl,
    renderInline: renderInline,
    renderMarkdown: renderMarkdown,
    renderBlogPreview: renderBlogPreview,
    renderVideoPreview: renderVideoPreview,
    parseScenes: parseScenes,
    flowBridgeHtml: flowBridgeHtml
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  global.NexusApprovalPreview = api;
})(typeof window !== 'undefined' ? window : globalThis);
