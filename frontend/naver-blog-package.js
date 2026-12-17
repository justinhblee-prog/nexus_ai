/* Naver Blog SEO package generator.
 *
 * Turns the trend / script / storyboard material already in NEXUS, together
 * with AI Studio image references, into a Naver-search-oriented blog package:
 * search titles, an intro, sections, hashtags and an image placement guide,
 * exportable as Markdown or HTML.
 *
 * The generator is deterministic and offline: no network call, no model. It
 * only rearranges the text the user wrote or selected, so nothing is invented
 * about the topic and the result can be edited by hand afterwards.
 */
(function (global) {
  'use strict';

  var MAX_TITLE_LENGTH = 32;
  var MAX_HASHTAGS = 15;
  var MIN_HASHTAGS = 10;
  var CATEGORY_LABELS = {
    technology: '테크',
    business: '비즈니스',
    finance: '금융',
    gaming: '게임',
    entertainment: '엔터테인먼트',
    education: '교육',
    health: '건강',
    lifestyle: '라이프스타일',
    sports: '스포츠',
    news: '뉴스',
    other: '트렌드'
  };
  var REGION_LABELS = {
    KR: '대한민국', US: '미국', JP: '일본', GB: '영국', CA: '캐나다', AU: '호주',
    DE: '독일', FR: '프랑스', ES: '스페인', IT: '이탈리아', BR: '브라질', MX: '멕시코',
    IN: '인도', ID: '인도네시아', SG: '싱가포르', TW: '대만', GLOBAL: '글로벌'
  };
  var SCRIPT_LABELS = /^(hook|body|payoff|opening|intro|outro|scene|장면|도입|본문|마무리)\s*[:：]?$/i;

  /* Affiliate (제휴) monetisation: the platform fixes the Fair Trade Commission
   * disclosure sentence so every export carries the exact wording at the top
   * and the bottom of the post. "custom" lets the operator type their own. */
  var AFFILIATE_PLATFORMS = {
    none: { label: '없음', disclosure: '' },
    coupang: {
      label: '쿠팡 파트너스',
      disclosure: '이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.'
    },
    musinsa: {
      label: '무신사 큐레이터',
      disclosure: '이 포스팅은 무신사 큐레이터 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.'
    },
    custom: { label: '직접 입력', disclosure: '' }
  };
  var AFFILIATE_PLATFORM_ORDER = ['none', 'coupang', 'musinsa', 'custom'];
  var DEFAULT_CUSTOM_DISCLOSURE = '이 포스팅은 제휴 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.';
  var MAX_DISCLOSURE_LENGTH = 200;

  function clean(value) {
    return String(value == null ? '' : value).replace(/\s+/g, ' ').trim();
  }

  function truncate(value, limit) {
    var text = clean(value);
    var characters = Array.from(text);
    if (characters.length <= limit) return text;
    return characters.slice(0, Math.max(1, limit - 1)).join('').trim() + '…';
  }

  function scriptLines(script) {
    return String(script || '')
      .split(/\n+/)
      .map(function (line) { return clean(line); })
      .filter(function (line) { return line && !SCRIPT_LABELS.test(line); });
  }

  function sentences(text) {
    var source = clean(text);
    if (!source) return [];
    var parts = source.match(/[^.!?。！？]+[.!?。！？]?/g) || [source];
    return parts.map(function (part) { return clean(part); }).filter(Boolean);
  }

  function boundedSentences(text, limit) {
    var out = [];
    var total = 0;
    sentences(text).forEach(function (sentence) {
      if (total >= limit) return;
      var trimmed = truncate(sentence, Math.max(20, limit - total));
      if (!trimmed) return;
      out.push(trimmed);
      total += trimmed.length;
    });
    return out;
  }

  function unique(list) {
    var seen = {};
    var out = [];
    list.forEach(function (item) {
      var value = clean(item);
      if (!value) return;
      var key = value.toLowerCase();
      if (seen[key]) return;
      seen[key] = true;
      out.push(value);
    });
    return out;
  }

  function words(value) {
    return clean(value)
      .split(/[\s,·/|()[\]{}"'“”‘’:;.!?~-]+/)
      .map(function (word) { return word.replace(/^#+/, '').trim(); })
      .filter(function (word) { return Array.from(word).length >= 2; });
  }

  /* Only plain http(s) links survive: a javascript: or data: value is never
   * placed into an exported anchor or markdown link. */
  function safeAffiliateUrl(value) {
    var text = clean(value);
    if (!text) return '';
    if (!/^https?:\/\/[^\s<>"'`]+$/i.test(text)) return '';
    if (/^https?:\/\/[^/?#]*@/i.test(text)) return '';
    if (typeof URL !== 'function') return text;
    try {
      var url = new URL(text);
      if (url.protocol !== 'https:' && url.protocol !== 'http:') return '';
      if (url.username || url.password) return '';
      return url.toString();
    } catch (_) {
      return '';
    }
  }

  function validateAffiliateUrl(value) {
    var text = clean(value);
    if (!text) return '';
    return safeAffiliateUrl(text) ? '' : '제휴 링크 URL은 http:// 또는 https:// 주소여야 합니다.';
  }

  function normalizeAffiliate(input) {
    var source = input || {};
    var platform = clean(source.platform).toLowerCase();
    if (!AFFILIATE_PLATFORMS[platform]) platform = 'none';
    var preset = AFFILIATE_PLATFORMS[platform];
    var label = preset.label;
    var disclosure = '';
    if (platform === 'custom') {
      label = truncate(clean(source.custom_label) || '직접 입력 제휴', 40);
      disclosure = truncate(clean(source.custom_disclosure) || DEFAULT_CUSTOM_DISCLOSURE, MAX_DISCLOSURE_LENGTH);
    } else if (platform !== 'none') {
      disclosure = preset.disclosure;
    }
    var url = platform === 'none' ? '' : safeAffiliateUrl(source.url);
    return {
      platform: platform,
      label: label,
      url: url,
      disclosure: disclosure,
      active: platform !== 'none',
      placements: disclosure ? ['top', 'bottom'] : []
    };
  }

  function disclosureFor(platform, customDisclosure, customLabel) {
    return normalizeAffiliate({ platform: platform, custom_disclosure: customDisclosure, custom_label: customLabel }).disclosure;
  }

  function categoryLabel(category) {
    var key = clean(category).toLowerCase();
    return CATEGORY_LABELS[key] || CATEGORY_LABELS.other;
  }

  function regionLabel(region) {
    var key = clean(region).toUpperCase();
    return REGION_LABELS[key] || clean(region) || REGION_LABELS.GLOBAL;
  }

  function collectKeywords(source) {
    var topic = clean(source.topic);
    var trend = source.trend || {};
    var base = []
      .concat(words(topic))
      .concat(words(trend.source_name))
      .concat(words(source.title));
    var keywords = unique(base).slice(0, 6);
    var category = clean(trend.category || source.category).toLowerCase();
    var label = categoryLabel(category);
    if (keywords.indexOf(label) < 0) keywords.push(label);
    var region = regionLabel(trend.region || source.region);
    if (keywords.indexOf(region) < 0) keywords.push(region);
    return keywords.slice(0, 8);
  }

  /* Titles stay inside Naver's practical 32-character window and lead with the
   * topic so the keyword is not cut off in mobile search results. */
  function buildTitles(source, keywords) {
    var topic = clean(source.topic) || clean(source.title) || '콘텐츠 아이디어';
    var label = categoryLabel((source.trend || {}).category || source.category);
    var region = regionLabel((source.trend || {}).region || source.region);
    var labelSuffix = topic.indexOf(label) >= 0 ? '핵심 정리' : label + ' 핵심 정리';
    var candidates = [
      topic + ' ' + labelSuffix,
      region + '에서 주목받는 ' + topic,
      topic + ' — 지금 읽어야 할 ' + label + ' 포인트',
      topic + ' 총정리 · 키워드와 활용법'
    ];
    var seen = {};
    var titles = [];
    candidates.forEach(function (candidate) {
      var text = truncate(candidate, MAX_TITLE_LENGTH);
      if (seen[text]) return;
      seen[text] = true;
      titles.push({ text: text, length: Array.from(text).length });
    });
    if (!titles.length) titles.push({ text: truncate(topic, MAX_TITLE_LENGTH), length: Array.from(topic).length });
    return titles.slice(0, 3);
  }

  function buildBody(source) {
    var topic = clean(source.topic) || clean(source.title) || '콘텐츠 아이디어';
    var trend = source.trend || {};
    var label = categoryLabel(trend.category || source.category);
    var region = regionLabel(trend.region || source.region);
    var lines = scriptLines(source.script);
    var body = boundedSentences(lines.join(' '), 900);
    var sceneLines = String(source.scenes || '')
      .split(/\n+/)
      .map(function (line) { return clean(line); })
      .filter(Boolean);
    var sections = [];

    var intro = body.slice(0, 2);
    if (!intro.length) {
      intro = [topic + '은(는) ' + region + ' ' + label + ' 영역에서 최근 관측된 주제입니다.'];
    }
    sections.push({
      heading: '들어가며',
      paragraphs: intro,
      purpose: '검색 유입 첫 문단 · 주제와 독자 이득을 한 번에 제시'
    });

    var middle = body.slice(2);
    var chunkSize = Math.max(1, Math.ceil(middle.length / 3));
    for (var index = 0; index < 3; index += 1) {
      var chunk = middle.slice(index * chunkSize, (index + 1) * chunkSize);
      if (!chunk.length) break;
      sections.push({
        heading: '핵심 포인트 ' + (index + 1) + ' · ' + truncate(topic, 18),
        paragraphs: chunk,
        purpose: '소제목 2~3개로 문단을 나눠 체류 시간 확보'
      });
    }

    if (sceneLines.length) {
      sections.push({
        heading: '장면 구성 · 활용 아이디어',
        paragraphs: sceneLines.slice(0, 4).map(function (line) { return truncate(line, 160); }),
        purpose: '이미지·영상 제작으로 이어지는 실행 문단'
      });
    }

    sections.push({
      heading: '마무리',
      paragraphs: [
        topic + ' 정리는 여기까지입니다. 다음 업데이트가 관측되면 이 글에 이어서 정리합니다.',
        '궁금한 점이나 다뤘으면 하는 관점은 댓글로 남겨 주세요.'
      ],
      purpose: '행동 유도(댓글·구독) 문단'
    });
    return sections;
  }

  function buildHashtags(source, keywords) {
    var topic = clean(source.topic) || clean(source.title);
    var trend = source.trend || {};
    var tags = [];
    if (topic) tags.push('#' + topic.replace(/\s+/g, ''));
    tags = tags.concat([
      '#' + (clean(trend.category) ? categoryLabel(trend.category) : CATEGORY_LABELS.other),
      '#' + regionLabel(trend.region || source.region),
      '#트렌드', '#네이버블로그', '#콘텐츠제작', '#NEXUS', '#AI스튜디오'
    ]);
    keywords.forEach(function (keyword) { tags.push('#' + keyword.replace(/\s+/g, '')); });
    if (clean(trend.source_name)) tags.push('#' + clean(trend.source_name).replace(/\s+/g, ''));
    var selected = unique(tags).slice(0, MAX_HASHTAGS);
    while (selected.length < MIN_HASHTAGS) {
      var filler = ['#정보공유', '#리뷰', '#요약정리', '#인사이트', '#숏폼'][selected.length % 5];
      if (selected.indexOf(filler) >= 0) break;
      selected.push(filler);
    }
    return selected;
  }

  function buildImagePlan(sections, source) {
    var images = (source.images || []).filter(function (image) {
      return image && (image.url || image.asset_id);
    });
    var plan = [];
    var cursor = 0;
    sections.forEach(function (section, index) {
      if (index === 0) return;
      var image = images[cursor % Math.max(1, images.length)] || null;
      cursor += 1;
      plan.push({
        after: section.heading,
        src: image ? (image.url || image.asset_id) : null,
        source: image ? (image.sample ? 'AI Studio 샘플 프리뷰' : 'AI Studio 자산') : '직접 업로드',
        alt: truncate(clean(source.topic) + ' ' + section.heading + ' 설명 이미지', 60),
        caption: truncate(section.heading + ' · ' + clean(source.topic), 60),
        note: image ? '본문 소제목 아래에 배치하고 대체 텍스트를 유지하세요.' : 'AI Studio에서 생성한 이미지를 올린 뒤 대체 텍스트를 채우세요.'
      });
    });
    if (plan.length < 2) {
      plan.push({
        after: sections.length ? sections[sections.length - 1].heading : '본문',
        src: null,
        source: '직접 업로드',
        alt: truncate(clean(source.topic) + ' 대표 이미지', 60),
        caption: truncate(clean(source.topic) + ' 대표 이미지', 60),
        note: '글 상단 대표 이미지로 배치하세요.'
      });
    }
    return plan;
  }

  function build(sourceInput) {
    var source = sourceInput || {};
    var topic = clean(source.topic) || clean(source.title);
    var keywords = collectKeywords(source);
    var sections = buildBody(source);
    var titles = buildTitles(source, keywords);
    var descriptionSource = sections[0].paragraphs.join(' ') || topic;
    var affiliate = normalizeAffiliate(source.affiliate);
    var seoNotes = [
      '제목은 ' + MAX_TITLE_LENGTH + '자 이내로 유지하고 핵심 키워드를 앞쪽에 둡니다.',
      '소제목마다 이미지 1장과 대체 텍스트를 넣으면 네이버 이미지 검색 유입에 유리합니다.',
      '같은 문단에 키워드를 반복하기보다 소제목·첫 문단·해시태그에 나눠 배치합니다.'
    ];
    if (affiliate.disclosure) {
      seoNotes.push('제휴 대가성 고지 문구를 글 상단과 하단에 모두 넣어 공정위 표시광고 기준을 지킵니다.');
    }
    return {
      generator: 'NEXUS Naver Blog SEO package',
      topic: topic,
      source: {
        region: regionLabel((source.trend || {}).region || source.region),
        category: categoryLabel((source.trend || {}).category || source.category),
        source_name: clean((source.trend || {}).source_name),
        source_url: clean((source.trend || {}).source_url)
      },
      titles: titles,
      meta_description: truncate(descriptionSource, 80),
      keywords: keywords,
      sections: sections,
      hashtags: buildHashtags(source, keywords),
      image_plan: buildImagePlan(sections, source),
      affiliate: affiliate,
      seo_notes: seoNotes
    };
  }

  function toMarkdown(pkg) {
    var lines = [];
    var affiliate = pkg.affiliate || normalizeAffiliate(null);
    lines.push('# ' + (pkg.titles[0] ? pkg.titles[0].text : pkg.topic));
    lines.push('');
    if (affiliate.disclosure) {
      lines.push(affiliate.disclosure);
      lines.push('');
    }
    if (pkg.meta_description) {
      lines.push('> ' + pkg.meta_description);
      lines.push('');
    }
    (pkg.sections || []).forEach(function (section) {
      lines.push('## ' + section.heading);
      lines.push('');
      (section.paragraphs || []).forEach(function (paragraph) {
        lines.push(paragraph);
        lines.push('');
      });
      var image = (pkg.image_plan || []).find(function (item) { return item.after === section.heading; });
      if (image) {
        lines.push(image.src ? '![' + image.alt + '](' + image.src + ')' : '![' + image.alt + '](이미지 경로를 입력하세요)');
        lines.push('');
        lines.push('*' + image.caption + '*');
        lines.push('');
      }
    });
    lines.push('---');
    lines.push('');
    if (affiliate.url) {
      lines.push('제휴 링크: ' + affiliate.url);
      lines.push('');
    }
    if (affiliate.disclosure) {
      lines.push(affiliate.disclosure);
      lines.push('');
    }
    lines.push((pkg.hashtags || []).join(' '));
    return lines.join('\n').replace(/\n{3,}/g, '\n\n').trim() + '\n';
  }

  function escapeHtml(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (character) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[character];
    });
  }

  function toHtml(pkg) {
    var html = [];
    var affiliate = pkg.affiliate || normalizeAffiliate(null);
    html.push('<article class="naver-blog-post">');
    html.push('  <h1>' + escapeHtml(pkg.titles[0] ? pkg.titles[0].text : pkg.topic) + '</h1>');
    if (affiliate.disclosure) html.push('  <p class="affiliate-disclosure" data-placement="top">' + escapeHtml(affiliate.disclosure) + '</p>');
    if (pkg.meta_description) html.push('  <p class="summary">' + escapeHtml(pkg.meta_description) + '</p>');
    (pkg.sections || []).forEach(function (section) {
      html.push('  <section>');
      html.push('    <h2>' + escapeHtml(section.heading) + '</h2>');
      (section.paragraphs || []).forEach(function (paragraph) {
        html.push('    <p>' + escapeHtml(paragraph) + '</p>');
      });
      var image = (pkg.image_plan || []).find(function (item) { return item.after === section.heading; });
      if (image) {
        html.push('    <figure>');
        html.push('      <img src="' + escapeHtml(image.src || '') + '" alt="' + escapeHtml(image.alt) + '">');
        html.push('      <figcaption>' + escapeHtml(image.caption) + '</figcaption>');
        html.push('    </figure>');
      }
      html.push('  </section>');
    });
    if (affiliate.url) {
      html.push('  <p class="affiliate-link">제휴 링크: <a href="' + escapeHtml(affiliate.url) + '" rel="sponsored nofollow noopener" target="_blank">' + escapeHtml(affiliate.label) + ' 제휴 링크</a></p>');
    }
    if (affiliate.disclosure) html.push('  <p class="affiliate-disclosure" data-placement="bottom">' + escapeHtml(affiliate.disclosure) + '</p>');
    html.push('  <p class="hashtags">' + (pkg.hashtags || []).map(escapeHtml).join(' ') + '</p>');
    html.push('</article>');
    return html.join('\n') + '\n';
  }

  function toPlainText(pkg) {
    var blocks = [];
    var affiliate = pkg.affiliate || normalizeAffiliate(null);
    blocks.push(pkg.titles[0] ? pkg.titles[0].text : pkg.topic);
    if (affiliate.disclosure) blocks.push(affiliate.disclosure);
    if (pkg.meta_description) blocks.push(pkg.meta_description);
    (pkg.sections || []).forEach(function (section) {
      blocks.push(section.heading);
      (section.paragraphs || []).forEach(function (paragraph) { blocks.push(paragraph); });
    });
    if (affiliate.url) blocks.push('제휴 링크: ' + affiliate.url);
    if (affiliate.disclosure) blocks.push(affiliate.disclosure);
    blocks.push((pkg.hashtags || []).join(' '));
    return blocks.filter(Boolean).join('\n\n') + '\n';
  }

  global.NEXUS_NAVER_BLOG = {
    MAX_TITLE_LENGTH: MAX_TITLE_LENGTH,
    MAX_HASHTAGS: MAX_HASHTAGS,
    MIN_HASHTAGS: MIN_HASHTAGS,
    AFFILIATE_PLATFORMS: AFFILIATE_PLATFORMS,
    AFFILIATE_PLATFORM_ORDER: AFFILIATE_PLATFORM_ORDER.slice(),
    DEFAULT_CUSTOM_DISCLOSURE: DEFAULT_CUSTOM_DISCLOSURE,
    validateAffiliateUrl: validateAffiliateUrl,
    normalizeAffiliate: normalizeAffiliate,
    disclosureFor: disclosureFor,
    build: build,
    toMarkdown: toMarkdown,
    toHtml: toHtml,
    toPlainText: toPlainText
  };
})(typeof window !== 'undefined' ? window : globalThis);
