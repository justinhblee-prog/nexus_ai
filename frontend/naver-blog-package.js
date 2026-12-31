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
  /* 2026-12-31 쿠팡 파트너스 1·2차 반려 + 공정위 지침으로 확정한 필수 문구.
     규칙 원문/근거: docs/BLOG_AFFILIATE_AI_DISCLOSURE_RULES.md */
  var COUPANG_DISCLOSURE = '이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.';
  var AI_VIRTUAL_PERSON_NOTICE = '광고, 인공지능(AI)을 기반으로 생성된 가상인물이 포함된 게시물입니다.';
  var AI_VIRTUAL_PERSON_LABEL = '광고, 가상 인물';
  var DISCLOSURE_TOP_STYLE = 'color:#C0392B;font-size:19px;font-weight:bold;margin:0 0 14px;line-height:1.55;';
  var AI_VIRTUAL_PERSON_STYLE = 'color:#C0392B;font-size:16px;font-weight:bold;margin:0 0 14px;line-height:1.55;';
  var AI_VIRTUAL_PERSON_IMAGE_STYLE = 'position:absolute;top:8px;left:8px;z-index:2;display:inline-block;padding:4px 10px;border-radius:999px;background:#111;color:#fff;border:1.5px solid #fff;font-size:13px;font-weight:800;line-height:1.2;';
  var CONDITIONAL_AFFILIATE_WORDING = /(?:받을|제공받을)\s*수\s*(?:있|도)|수\s*있(?:습니다|음)|될\s*수\s*있/;
  var AFFILIATE_PLATFORMS = {
    none: { label: '없음', disclosure: '' },
    coupang: {
      label: '쿠팡 파트너스',
      disclosure: COUPANG_DISCLOSURE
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
  var LINK_VARIABLE_PATTERN = /\{\{\s*LINK_([A-Za-z0-9_]+)\s*\}\}/g;
  var COMPARE_ONLY_LABEL = '비교 참고용';
  var TONE_LABELS = { review: '담백한 리뷰', hooking: '후킹 강조' };
  var COMPARISON_COLUMNS = ['구분', '핵심 스펙', '가격', '한 줄평', '바로가기'];
  var CTA_STYLE = 'display:inline-block;padding:12px 20px;border-radius:999px;background:#ff6b57;color:#fff;font-weight:800;text-decoration:none;box-shadow:0 8px 20px rgba(255,107,87,.28)';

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
      .filter(function (line) { return line && !SCRIPT_LABELS.test(line) && line.indexOf('|') < 0; });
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

  /* ------------------------------------------------------- 제휴 링크 변수 & 상품
     Product-level affiliate link variables ({{LINK_1}}, {{LINK_2}}, ...). A
     valid URL turns its CTA on; an empty link stays as a "비교 참고용" note
     instead of a broken anchor. Per-product platform overrides the global one
     so the Fair Trade Commission disclosure follows the selected platform. */
  function normalizeLinkVariable(value) {
    var text = clean(value).replace(/[{}]/g, '').toUpperCase();
    if (!text) return '';
    var match = /^(?:LINK_)?([A-Z0-9_]+)$/.exec(text);
    return match ? 'LINK_' + match[1] : '';
  }

  function extractLinkVariables(text) {
    var names = [];
    var source = String(text == null ? '' : text);
    var match;
    LINK_VARIABLE_PATTERN.lastIndex = 0;
    while ((match = LINK_VARIABLE_PATTERN.exec(source)) !== null) {
      var name = 'LINK_' + match[1];
      if (names.indexOf(name) < 0) names.push(name);
    }
    return names;
  }

  function nextLinkVariable(names) {
    var max = 0;
    (Array.isArray(names) ? names : []).forEach(function (name) {
      var match = /^LINK_(\d+)$/.exec(normalizeLinkVariable(name));
      if (match) max = Math.max(max, Number(match[1]) || 0);
    });
    return 'LINK_' + (max + 1);
  }

  function normalizeLinks(input) {
    var out = {};
    if (Array.isArray(input)) {
      input.forEach(function (item) {
        if (!item || typeof item !== 'object') return;
        var key = normalizeLinkVariable(item.variable || item.name || item.key);
        if (!key) return;
        out[key] = normalizeLinkEntry(item, key);
      });
      return out;
    }
    if (input && typeof input === 'object') {
      Object.keys(input).forEach(function (rawKey) {
        var key = normalizeLinkVariable(rawKey);
        if (!key) return;
        out[key] = normalizeLinkEntry(input[rawKey], key);
      });
    }
    return out;
  }

  function normalizeLinkEntry(value, key) {
    var source = value && typeof value === 'object' ? value : { url: value };
    var platform = clean(source.platform).toLowerCase();
    if (!AFFILIATE_PLATFORMS[platform]) platform = '';
    return {
      variable: key,
      url: safeAffiliateUrl(source.url),
      platform: platform,
      label: truncate(clean(source.label || source.product || source.name), 60)
    };
  }

  function normalizeProducts(source, links) {
    var products = [];
    var seen = {};
    var numericCounter = 1;
    function allocateVariable() {
      while (numericCounter < 1000) {
        var candidate = 'LINK_' + numericCounter;
        numericCounter += 1;
        if (!products.some(function (item) { return item.variable === candidate; })) return candidate;
      }
      return 'LINK_' + (products.length + 1);
    }
    function push(name, spec, price, note, variable) {
      var label = clean(name);
      if (!label) return;
      var key = normalizeLinkVariable(variable) || allocateVariable();
      var signature = label.toLowerCase() + '|' + key;
      if (seen[signature]) return;
      seen[signature] = true;
      products.push({
        name: truncate(label, 60),
        spec: truncate(clean(spec) || '확인 필요', 60),
        price: truncate(clean(price) || '확인 필요', 30),
        note: truncate(clean(note) || '한 줄평 입력', 60),
        variable: key
      });
    }
    (Array.isArray(source.products) ? source.products : []).forEach(function (item) {
      if (!item || typeof item !== 'object') return;
      push(item.name || item.product || item.title, item.spec || item.specs || item.option, item.price, item.note || item.comment || item.summary, item.link_var || item.variable);
    });
    var script = String(source.script || '');
    var sceneText = String(source.scenes || '');
    script.split(/\n+/).concat(sceneText.split(/\n+/)).forEach(function (rawLine) {
      var line = clean(rawLine);
      if (!line || line.indexOf('|') < 0) return;
      if (/^\|?\s*:?-{2,}/.test(line)) return;
      var cells = line.replace(/^\|/, '').replace(/\|$/, '').split('|').map(clean);
      if (cells.length < 2) return;
      if (/^(구분|제품|상품|항목|이름|모델)$/.test(cells[0])) return;
      push(cells[0], cells[1], cells[2], cells[3], '');
    });
    extractLinkVariables(script + '\n' + sceneText + '\n' + String(source.title || '')).forEach(function (variable) {
      if (products.some(function (item) { return item.variable === variable; })) return;
      push('상품 ' + variable.replace(/^LINK_/, '') + ' · ' + variable, '', '', '', variable);
    });
    if (!products.length && source.include_table !== false) {
      push('제품 1 · 가성비', '스펙 확인 필요', '가격 확인 필요', '가격 대비 만족도 중심', 'LINK_1');
      push('제품 2 · 추천', '스펙 확인 필요', '가격 확인 필요', '무난한 균형형', 'LINK_2');
      push('제품 3 · 프리미엄', '스펙 확인 필요', '가격 확인 필요', '상위 옵션 비교', 'LINK_3');
    }
    return products.map(function (item, index) {
      var link = links[item.variable] || {};
      var platform = clean(link.platform || '').toLowerCase();
      if (!AFFILIATE_PLATFORMS[platform]) platform = '';
      var url = platform === 'none' ? '' : safeAffiliateUrl(link.url);
      return {
        index: index,
        name: link.label || item.name,
        spec: truncate(clean(item.spec) || '확인 필요', 60),
        price: truncate(clean(item.price) || '확인 필요', 30),
        note: truncate(clean(item.note) || '한 줄평 입력', 60),
        variable: item.variable,
        platform: platform,
        url: url,
        active: Boolean(url) && platform !== 'none'
      };
    });
  }

  function buildCtas(products, links, globalPlatform, globalAffiliate) {
    return (Array.isArray(products) ? products : []).map(function (product) {
      var link = links[product.variable] || {};
      var platform = clean(link.platform || product.platform || '').toLowerCase();
      if (!AFFILIATE_PLATFORMS[platform]) platform = AFFILIATE_PLATFORMS[globalPlatform] ? globalPlatform : 'none';
      var url = platform === 'none' ? '' : safeAffiliateUrl(link.url || product.url || '');
      var active = Boolean(url) && platform !== 'none';
      var disclosure = disclosureFor(platform);
      return {
        variable: product.variable,
        product: product.name,
        label: active ? (product.name + ' 최저가 확인') : (COMPARE_ONLY_LABEL + ' · ' + product.name),
        platform: platform,
        url: url,
        active: active,
        state: active ? 'active' : 'compare_only',
        cta_label: active ? product.name + ' 최저가 확인' : COMPARE_ONLY_LABEL,
        disclosure: disclosure
      };
    });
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

  function hasConditionalAffiliateWording(text) {
    return CONDITIONAL_AFFILIATE_WORDING.test(String(text == null ? '' : text));
  }

  /* AI로 생성된 가상인물(모델·시착·화보·인물 연출컷) 이미지 판별.
     AI Studio 자산의 slot(tryon/lookbook/model/person) 또는 명시 플래그·라벨 키워드로 찾는다. */
  function isAiVirtualPersonImage(image) {
    if (!image || typeof image !== 'object') return false;
    if (image.ai_virtual_person === true || image.virtual_person === true || image.ai_person === true) return true;
    var slot = clean(image.slot).toLowerCase();
    if (['tryon', 'lookbook', 'model', 'person', 'ai_person', 'virtual_person', 'ai_model'].indexOf(slot) >= 0) return true;
    return /가상\s*인물|가상인물|AI\s*(?:시착|화보|모델|인물)|시착\s*이미지|화보\s*이미지|인물\s*연출/i.test(clean([image.label, image.alt, image.caption, image.title].join(' ')));
  }

  function detectAiVirtualPerson(source) {
    if (!source) return false;
    if (source.ai_virtual_person === true || source.aiVirtualPerson === true) return true;
    return (Array.isArray(source.images) ? source.images : []).some(isAiVirtualPersonImage);
  }

  function pkgHasAiVirtualPerson(pkg) {
    if (!pkg) return false;
    if (pkg.ai_virtual_person === true) return true;
    if (Array.isArray(pkg.image_plan) && pkg.image_plan.some(function (item) {
      return item && (item.ai_virtual_person === true || /시착\s*이미지|화보\s*이미지|가상\s*인물|가상인물/.test(clean([item.source, item.alt, item.caption].join(' '))));
    })) return true;
    return pkgHasAiNoticeInText(pkg);
  }

  function pkgHasAiNoticeInText(pkg) {
    var text = [String((pkg && pkg.markdown) || '')].concat((pkg && pkg.image_plan) ? pkg.image_plan.map(function (i) { return clean(i && (i.label || i.alt || i.caption)); }) : []).join(' ');
    return text.indexOf(AI_VIRTUAL_PERSON_NOTICE) >= 0;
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
   * topic so the keyword is not cut off in mobile search results. Seed 0 keeps
   * the original three; every "제목 3안 다시 뽑기" (title_seed + 1) rotates
   * through long-tail purchase-intent patterns (후기·비교·추천·가격). */
  function buildTitles(source, keywords, seed) {
    var topic = clean(source.topic) || clean(source.title) || '콘텐츠 아이디어';
    var label = categoryLabel((source.trend || {}).category || source.category);
    var region = regionLabel((source.trend || {}).region || source.region);
    var labelSuffix = topic.indexOf(label) >= 0 ? '핵심 정리' : label + ' 핵심 정리';
    var base = [
      topic + ' ' + labelSuffix,
      region + '에서 주목받는 ' + topic,
      topic + ' - 지금 읽어야 할 ' + label + ' 포인트',
      topic + ' 총정리 · 키워드와 활용법'
    ];
    var longTail = [
      topic + ' 솔직 후기 · 가성비 비교 추천',
      topic + ' 고르는 기준 3가지 · 가격 비교',
      topic + ' 후기 비교 - 구매 전 체크리스트',
      topic + ' 추천 · 스펙·가격 한눈에 정리',
      topic + ' 실제 사용 후기 · 장단점 비교',
      topic + ' 비교표 · 가성비 최저가 정리'
    ];
    var rotation = Math.abs(Math.floor(Number(seed) || 0));
    var candidates = rotation
      ? [0, 1, 2].map(function (offset) { return longTail[(rotation - 1 + offset) % longTail.length]; })
      : base;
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

  function buildBody(source, tone) {
    var hooking = tone === 'hooking';
    var topic = clean(source.topic) || clean(source.title) || '콘텐츠 아이디어';
    var trend = source.trend || {};
    var label = categoryLabel(trend.category || source.category);
    var region = regionLabel(trend.region || source.region);
    var lines = scriptLines(source.script);
    var body = boundedSentences(lines.join(' '), 900);
    var sceneLines = String(source.scenes || '')
      .split(/\n+/)
      .map(function (line) { return clean(line); })
      .filter(function (line) { return line && line.indexOf('|') < 0; });
    var sections = [];

    var intro = body.slice(0, 2);
    if (!intro.length) {
      intro = [topic + '은(는) ' + region + ' ' + label + ' 영역에서 최근 관측된 주제입니다.'];
    }
    sections.push({
      heading: hooking ? '3초 만에 핵심부터' : '들어가며',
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
      heading: hooking ? '마무리 - 저장해두고 최저가 확인' : '마무리',
      paragraphs: hooking
        ? [topic + ' 비교는 여기까지입니다. 구매 전 아래 가격표와 최저가 링크를 꼭 확인하세요.', '저장해두고 다음 업데이트도 이어서 확인하세요.']
        : [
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
      var aiPerson = isAiVirtualPersonImage(image);
      plan.push({
        after: section.heading,
        src: image ? (image.url || image.asset_id) : null,
        source: image ? (image.sample ? 'AI Studio 샘플 프리뷰' : image.slot === 'tryon' ? 'AI Studio 시착 이미지' : image.slot === 'lookbook' ? 'AI Studio 화보 이미지' : 'AI Studio 자산') : '직접 업로드',
        alt: truncate(clean(source.topic) + ' ' + section.heading + ' 설명 이미지', 60),
        caption: truncate(section.heading + ' · ' + clean(source.topic), 60),
        note: image ? '본문 소제목 아래에 배치하고 대체 텍스트를 유지하세요.' : 'AI Studio에서 생성한 이미지를 올린 뒤 대체 텍스트를 채우세요.',
        ai_virtual_person: aiPerson,
        label: aiPerson ? AI_VIRTUAL_PERSON_LABEL : ''
      });
    });
    if (plan.length < 2) {
      plan.push({
        after: sections.length ? sections[sections.length - 1].heading : '본문',
        src: null,
        source: '직접 업로드',
        alt: truncate(clean(source.topic) + ' 대표 이미지', 60),
        caption: truncate(clean(source.topic) + ' 대표 이미지', 60),
        note: '글 상단 대표 이미지로 배치하세요.',
        ai_virtual_person: false,
        label: ''
      });
    }
    return plan;
  }

  function buildKeySummary(source, sections, tone) {
    var topic = clean(source.topic) || clean(source.title) || '콘텐츠 아이디어';
    var hooking = tone === 'hooking';
    var fromBody = [];
    sections.forEach(function (section) {
      (section.paragraphs || []).forEach(function (paragraph) {
        if (fromBody.length >= 3) return;
        var cleaned = stripLinkTokens(paragraph);
        if (cleaned) fromBody.push(truncate(cleaned, 90));
      });
    });
    var fallback = hooking
      ? [topic + ', 지금 확인 안 하면 나중에 후회합니다.', '가격·스펙 비교는 아래 표에서 한눈에 끝냅니다.', '마지막 최저가 링크를 꼭 확인하세요.']
      : [topic + ' 핵심만 빠르게 정리했습니다.', '가격·스펙은 아래 비교표에서 확인할 수 있습니다.', '구매 전 체크포인트를 함께 정리했습니다.'];
    var summary = [];
    for (var index = 0; index < 3; index += 1) {
      summary.push(clean(fromBody[index]) || fallback[index]);
    }
    return summary;
  }

  function buildComparisonTable(topic, products, includeTable) {
    if (includeTable === false) return null;
    var rows = (Array.isArray(products) ? products : []).filter(function (product) { return product && product.name; }).map(function (product) {
      return { name: product.name, spec: product.spec, price: product.price, note: product.note, variable: product.variable };
    });
    if (!rows.length) return null;
    return { caption: truncate(topic + ' 스펙·가격 비교표', 60), columns: COMPARISON_COLUMNS.slice(), rows: rows.slice(0, 8) };
  }

  function linkTokenMarkup(variable, ctasByVar, mode) {
    var cta = ctasByVar[variable];
    if (!cta) return '';
    if (mode === 'html') {
      if (cta.active) return '<a class="naver-cta-button" data-cta-variable="' + escapeHtml(variable) + '" href="' + escapeHtml(cta.url) + '" target="_blank" rel="sponsored nofollow noopener" style="' + CTA_STYLE + '">👉 ' + escapeHtml(cta.label) + '</a>';
      return '<span class="naver-cta-compare" data-cta-variable="' + escapeHtml(variable) + '" data-cta-state="compare_only">' + escapeHtml(COMPARE_ONLY_LABEL) + ' · ' + escapeHtml(cta.product) + '</span>';
    }
    if (mode === 'markdown') {
      if (cta.active) return '[👉 ' + cta.label + '](' + cta.url + ')';
      return '**' + COMPARE_ONLY_LABEL + '** · ' + cta.product;
    }
    return cta.active ? '👉 ' + cta.label + ': ' + cta.url : COMPARE_ONLY_LABEL + ' · ' + cta.product;
  }

  /* Link tokens in running text. A sentence with no active (URL-filled) link used to
     collapse to "자세한 링크는 와 에서 확인하세요."; now inactive tokens are removed
     with their connectors and an all-empty sentence is replaced by a natural guide,
     so only links the user actually entered appear in the sentence. */
  var EMPTY_LINK_GUIDE = '상세 가격과 구성은 아래 비교표와 공식 판매 페이지에서 확인하세요.';
  var LINK_TOKEN_PATTERN = /\{\{\s*LINK_([A-Za-z0-9_]+)\s*\}\}/g;
  var LINK_SHELL_PATTERN = /^\s*(?:자세한\s*)?(?:링크|상품\s*정보|가격\s*정보|구매\s*정보)\s*[:：]?\s*$/;
  var LINK_DANGLING_PATTERN = /^\s*(?:자세한\s*)?(?:링크|상품\s*정보|가격\s*정보|구매\s*정보)\s*(?:는|은|가|이)?\s*에서\s*확인하세요[.!]?\s*$/;
  function tidyLinkText(text) {
    var value = String(text == null ? '' : text);
    value = value.replace(LINK_TOKEN_PATTERN, ' ');
    value = value.replace(/\s*(?:와|과|및|,|·)\s*(?=(?:와|과|및|,|·)?\s*(?:에서|에|을|를|의|은|는|으로|로|부터|까지|와|과|,|\.|!|\?|$))/g, ' ');
    value = value.replace(/(^|[\s>])(?:와|과|및|,|·)\s*/g, '$1');
    value = value.replace(/\s{2,}/g, ' ').replace(/\s+([.,!?])/g, '$1').trim();
    if (LINK_SHELL_PATTERN.test(value) || LINK_DANGLING_PATTERN.test(value)) return '';
    return value;
  }
  function stripLinkTokens(text) {
    return tidyLinkText(text);
  }
  function replaceLinkTokens(text, ctasByVar, mode) {
    var source = String(text == null ? '' : text);
    if (!/\{\{\s*LINK_[A-Za-z0-9_]+\s*\}\}/.test(source)) return source;
    return source.split(/(?<=[.!?。！？])\s+/).map(function (segment) {
      if (!/\{\{\s*LINK_[A-Za-z0-9_]+\s*\}\}/.test(segment)) return segment;
      var activeCount = 0;
      var replaced = segment.replace(LINK_TOKEN_PATTERN, function (_match, number) {
        var variable = 'LINK_' + number;
        var cta = ctasByVar && ctasByVar[variable];
        if (!cta || !cta.active) return '';
        activeCount += 1;
        return linkTokenMarkup(variable, ctasByVar, mode);
      });
      if (!activeCount) return EMPTY_LINK_GUIDE;
      replaced = replaced
        .replace(/\s*(?:와|과|및|,|·)\s*(?=(?:와|과|및|,|·)?\s*(?:에서|에|을|를|의|은|는|으로|로|부터|까지|와|과|,|\.|!|\?|<|$))/g, ' ')
        .replace(/(<\/a>|\)|\]|<\/span>)\s+(에서|에|으로|로)/g, '$1$2')
        .replace(/\s{2,}/g, ' ')
        .replace(/\s+([.,!?])/g, '$1')
        .trim();
      if (!replaced || LINK_SHELL_PATTERN.test(replaced) || LINK_DANGLING_PATTERN.test(replaced)) return EMPTY_LINK_GUIDE;
      return replaced;
    }).join(' ');
  }

  function build(sourceInput) {
    var source = sourceInput || {};
    var topic = clean(source.topic) || clean(source.title) || '콘텐츠 아이디어';
    var keywords = collectKeywords(source);
    var tone = clean(source.tone).toLowerCase() === 'hooking' ? 'hooking' : 'review';
    var includeTable = source.include_table !== false;
    var titleSeed = Math.max(0, Math.floor(Number(source.title_seed) || 0));
    var sections = buildBody(source, tone);
    var titles = buildTitles(source, keywords, titleSeed);
    var selectedIndex = Math.max(0, Math.min(titles.length - 1, Math.floor(Number(source.selected_title) || 0)));
    var headline = titles[selectedIndex] ? titles[selectedIndex].text : truncate(topic, MAX_TITLE_LENGTH);
    var affiliate = normalizeAffiliate(source.affiliate);
    var aiVirtualPerson = detectAiVirtualPerson(source);
    var rawLinks = source.links || (source.affiliate && source.affiliate.links) || {};
    var links = normalizeLinks(rawLinks);
    var products = normalizeProducts(source, links);
    var ctas = buildCtas(products, links, affiliate.platform, affiliate);
    var ctasByVar = {};
    ctas.forEach(function (cta) { ctasByVar[cta.variable] = cta; });
    var disclosureLines = unique([affiliate.disclosure].concat(ctas.filter(function (cta) { return cta.active; }).map(function (cta) { return cta.disclosure; })).filter(Boolean));
    if (!affiliate.active && ctas.some(function (cta) { return cta.active; })) affiliate.active = true;
    affiliate.links = {};
    Object.keys(links).forEach(function (key) {
      var link = links[key];
      var platform = link.platform || affiliate.platform;
      affiliate.links[key] = { url: link.url, platform: platform, label: link.label };
    });
    affiliate.disclosures = disclosureLines;
    affiliate.disclosure = disclosureLines[0] || '';
    affiliate.placements = disclosureLines.length ? ['top', 'bottom'] : [];
    var comparisonTable = buildComparisonTable(topic, products, includeTable);
    if (comparisonTable) {
      var closing = sections.pop();
      sections.push({
        heading: '한눈에 비교표 · 스펙·가격',
        paragraphs: [],
        table: comparisonTable,
        purpose: '구글·네이버 검색 스니펫과 체류 시간을 살리는 HTML 비교표'
      });
      sections.push(closing);
    }
    var keySummary = buildKeySummary(source, sections, tone);
    sections.forEach(function (section) {
      if (section.paragraphs) section.paragraphs = section.paragraphs.map(function (paragraph) { return clean(paragraph); });
    });
    var descriptionSource = sections[0].paragraphs.map(stripLinkTokens).filter(Boolean).join(' ') || topic;
    var imagePlanSections = sections.filter(function (section) { return !section.table; });
    var seoNotes = [
      '제목은 ' + MAX_TITLE_LENGTH + '자 이내로 유지하고 핵심 키워드를 앞쪽에 둡니다.',
      '소제목마다 이미지 1장과 대체 텍스트를 넣으면 네이버 이미지 검색 유입에 유리합니다.',
      '같은 문단에 키워드를 반복하기보다 소제목·첫 문단·해시태그에 나눠 배치합니다.'
    ];
    if (disclosureLines.length) {
      seoNotes.push('제휴 대가성 고지 문구를 글 상단과 하단에 모두 넣어 공정위 표시광고 기준을 지킵니다.');
    }
    if (disclosureLines.some(function (d) { return /쿠팡\s*파트너스/.test(d); })) {
      seoNotes.push('쿠팡 파트너스 링크가 있는 글은 본문 최상단 첫 요소(대표 이미지보다 위)에 확정형 대가성 문구를 color:#C0392B·19px·굵게 넣습니다.');
    }
    if (aiVirtualPerson) {
      seoNotes.push('AI 생성 가상인물 이미지에는 글 최상단 고지 문구와 사진 좌상단 "광고, 가상 인물" 라벨을 함께 넣습니다.');
    }
    if (hasConditionalAffiliateWording(affiliate.disclosure)) {
      seoNotes.push('대가성 문구에 "받을 수 있음" 같은 조건부 표현을 쓰지 말고 확정형으로 씁니다.');
    }
    if (ctas.length) {
      seoNotes.push('제휴 링크가 비어 있는 비교 상품은 깨진 링크 대신 "비교 참고용"으로 표시됩니다.');
    }
    if (comparisonTable) {
      seoNotes.push('스펙·가격 비교표는 HTML 표로 내보내져 검색 스니펫과 체류 시간을 높입니다.');
    }
    return {
      generator: 'NEXUS Naver Blog SEO package',
      topic: topic,
      tone: tone,
      tone_label: TONE_LABELS[tone],
      source: {
        region: regionLabel((source.trend || {}).region || source.region),
        category: categoryLabel((source.trend || {}).category || source.category),
        source_name: clean((source.trend || {}).source_name),
        source_url: clean((source.trend || {}).source_url)
      },
      titles: titles,
      selected_title_index: selectedIndex,
      headline: headline,
      title_seed: titleSeed,
      key_summary: keySummary,
      comparison_table: comparisonTable,
      products: products,
      ctas: ctas,
      meta_description: truncate(descriptionSource, 80),
      keywords: keywords,
      sections: sections,
      hashtags: buildHashtags(source, keywords),
      image_plan: buildImagePlan(imagePlanSections, source),
      affiliate: affiliate,
      ai_virtual_person: aiVirtualPerson,
      ai_virtual_person_notice: aiVirtualPerson ? AI_VIRTUAL_PERSON_NOTICE : '',
      ai_virtual_person_label: AI_VIRTUAL_PERSON_LABEL,
      schedule_at: clean(source.schedule_at || source.scheduled_at),
      seo_notes: seoNotes
    };
  }

  function pkgDisclosures(pkg, affiliate) {
    if (AffiliateDisclosures(affiliate)) return AffiliateDisclosures(affiliate);
    return affiliate.disclosure ? [affiliate.disclosure] : [];
  }
  function AffiliateDisclosures(affiliate) {
    return Array.isArray(affiliate && affiliate.disclosures) ? affiliate.disclosures.filter(Boolean) : [];
  }

  function pkgHeadline(pkg) {
    if (pkg && pkg.headline) return pkg.headline;
    return pkg && pkg.titles && pkg.titles[0] ? pkg.titles[0].text : (pkg && pkg.topic) || '';
  }

  function pkgCtas(pkg) {
    var ctas = Array.isArray(pkg && pkg.ctas) ? pkg.ctas : [];
    var map = {};
    ctas.forEach(function (cta) { if (cta && cta.variable) map[cta.variable] = cta; });
    return { list: ctas, map: map };
  }

  function toMarkdown(pkg) {
    var lines = [];
    var affiliate = pkg.affiliate || normalizeAffiliate(null);
    var disclosures = pkgDisclosures(pkg, affiliate);
    var ctas = pkgCtas(pkg);
    var aiNotice = pkgHasAiVirtualPerson(pkg) ? AI_VIRTUAL_PERSON_NOTICE : '';
    lines.push('# ' + pkgHeadline(pkg));
    lines.push('');
    disclosures.forEach(function (disclosure) {
      lines.push(disclosure);
      lines.push('');
    });
    if (aiNotice) {
      lines.push(aiNotice);
      lines.push('');
    }
    if (pkg.meta_description) {
      lines.push('> ' + pkg.meta_description);
      lines.push('');
    }
    if (Array.isArray(pkg.key_summary) && pkg.key_summary.length) {
      lines.push('### ' + (pkg.tone === 'hooking' ? '3줄 핵심 요약 · 후킹 강조' : '3줄 핵심 요약'));
      lines.push('');
      pkg.key_summary.forEach(function (item, index) {
        lines.push((index + 1) + '. ' + replaceLinkTokens(item, ctas.map, 'markdown'));
      });
      lines.push('');
    }
    (pkg.sections || []).forEach(function (section, sectionIndex) {
      if (sectionIndex > 0) {
        lines.push('---');
        lines.push('');
      }
      lines.push('## ' + section.heading);
      lines.push('');
      (section.paragraphs || []).forEach(function (paragraph) {
        lines.push(replaceLinkTokens(paragraph, ctas.map, 'markdown'));
        lines.push('');
      });
      if (section.table && Array.isArray(section.table.rows)) {
        lines.push('| ' + section.table.columns.join(' | ') + ' |');
        lines.push('| ' + section.table.columns.map(function () { return '---'; }).join(' | ') + ' |');
        section.table.rows.forEach(function (row) {
          var cta = ctas.map[row.variable];
          var ctaCell = cta ? replaceLinkTokens('{{' + row.variable + '}}', ctas.map, 'markdown') : '';
          lines.push('| ' + [row.name, row.spec, row.price, row.note, ctaCell].map(function (cell) {
            return String(cell == null ? '' : cell).replace(/\|/g, '\\|');
          }).join(' | ') + ' |');
        });
        lines.push('');
      }
      var image = (pkg.image_plan || []).find(function (item) { return item.after === section.heading; });
      if (image) {
        var mdLabel = image.ai_virtual_person ? AI_VIRTUAL_PERSON_LABEL + ' · ' : '';
        lines.push(image.src ? '![' + mdLabel + image.alt + '](' + image.src + ')' : '![' + mdLabel + image.alt + '](이미지 경로를 입력하세요)');
        lines.push('');
        lines.push('*' + mdLabel + image.caption + '*');
        lines.push('');
      }
    });
    lines.push('---');
    lines.push('');
    if (ctas.list.length) {
      lines.push('### 제품별 최저가 · 비교 링크');
      lines.push('');
      ctas.list.forEach(function (cta) {
        if (cta.active) lines.push('- 👉 [' + cta.label + '](' + cta.url + ')');
        else lines.push('- ' + cta.product + ' · ' + COMPARE_ONLY_LABEL + ' (제휴 링크 미입력)');
      });
      lines.push('');
    }
    if (affiliate.url) {
      lines.push('제휴 링크: ' + affiliate.url);
      lines.push('');
    }
    disclosures.forEach(function (disclosure) {
      lines.push(disclosure);
      lines.push('');
    });
    lines.push((pkg.hashtags || []).join(' '));
    return lines.join('\n').replace(/\n{3,}/g, '\n\n').trim() + '\n';
  }

  /* Token-preserving Markdown for the approval preview editor. The body keeps
     {{LINK_n}} placeholders so changing a link/platform in the preview can
     re-resolve the CTA inline without regenerating the whole draft. */
  function toTemplateMarkdown(pkg) {
    var lines = [];
    lines.push('# ' + pkgHeadline(pkg));
    lines.push('');
    if (pkg.meta_description) {
      lines.push('> ' + pkg.meta_description);
      lines.push('');
    }
    if (Array.isArray(pkg.key_summary) && pkg.key_summary.length) {
      lines.push('### 3줄 핵심 요약');
      lines.push('');
      pkg.key_summary.forEach(function (item, index) { lines.push((index + 1) + '. ' + item); });
      lines.push('');
    }
    (pkg.sections || []).forEach(function (section, sectionIndex) {
      if (sectionIndex > 0) { lines.push('---'); lines.push(''); }
      lines.push('## ' + section.heading);
      lines.push('');
      (section.paragraphs || []).forEach(function (paragraph) { lines.push(paragraph); lines.push(''); });
      if (section.table && Array.isArray(section.table.rows)) {
        lines.push('| ' + section.table.columns.join(' | ') + ' |');
        lines.push('| ' + section.table.columns.map(function () { return '---'; }).join(' | ') + ' |');
        section.table.rows.forEach(function (row) {
          lines.push('| ' + [row.name, row.spec, row.price, row.note, '{{' + row.variable + '}}'].map(function (cell) {
            return String(cell == null ? '' : cell).replace(/\|/g, '\\|');
          }).join(' | ') + ' |');
        });
        lines.push('');
      }
      var image = (pkg.image_plan || []).find(function (item) { return item.after === section.heading; });
      if (image) {
        var mdLabel = image.ai_virtual_person ? AI_VIRTUAL_PERSON_LABEL + ' · ' : '';
        lines.push(image.src ? '![' + mdLabel + image.alt + '](' + image.src + ')' : '![' + mdLabel + image.alt + '](이미지 경로를 입력하세요)');
        lines.push('');
        lines.push('*' + mdLabel + image.caption + '*');
        lines.push('');
      }
    });
    lines.push('---');
    lines.push('');
    lines.push((pkg.hashtags || []).join(' '));
    return lines.join('\n').replace(/\n{3,}/g, '\n\n').trim() + '\n';
  }

  function escapeHtml(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (character) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[character];
    });
  }

  function ctaMarkup(cta, variant) {
    if (cta.active) {
      return '<a class="naver-cta-button' + (variant ? ' ' + variant : '') + '" data-cta-variable="' + escapeHtml(cta.variable) + '" href="' + escapeHtml(cta.url) + '" target="_blank" rel="sponsored nofollow noopener" style="' + CTA_STYLE + '">👉 ' + escapeHtml(cta.label) + '</a>';
    }
    return '<span class="naver-cta-compare' + (variant ? ' ' + variant : '') + '" data-cta-variable="' + escapeHtml(cta.variable) + '" data-cta-state="compare_only">' + escapeHtml(COMPARE_ONLY_LABEL) + ' · ' + escapeHtml(cta.product) + '</span>';
  }

  function toHtml(pkg) {
    var html = [];
    var affiliate = pkg.affiliate || normalizeAffiliate(null);
    var disclosures = pkgDisclosures(pkg, affiliate);
    var ctas = pkgCtas(pkg);
    var aiNotice = pkgHasAiVirtualPerson(pkg) ? AI_VIRTUAL_PERSON_NOTICE : '';
    html.push('<article class="naver-blog-post">');
    html.push('  <h1>' + escapeHtml(pkgHeadline(pkg)) + '</h1>');
    disclosures.forEach(function (disclosure, index) {
      html.push('  <p class="affiliate-disclosure" data-placement="top"' + (index === 0 ? ' style="' + DISCLOSURE_TOP_STYLE + '"' : '') + '>' + escapeHtml(disclosure) + '</p>');
    });
    if (aiNotice) html.push('  <p class="ai-virtual-person-notice" data-ai-virtual-person-notice style="' + AI_VIRTUAL_PERSON_STYLE + '">' + escapeHtml(aiNotice) + '</p>');
    if (pkg.meta_description) html.push('  <p class="summary">' + escapeHtml(pkg.meta_description) + '</p>');
    if (Array.isArray(pkg.key_summary) && pkg.key_summary.length) {
      html.push('  <div class="naver-key-summary" data-key-summary><b>3줄 핵심 요약</b><ol>' +
        pkg.key_summary.map(function (item) { return '<li>' + replaceLinkTokens(escapeHtml(item), ctas.map, 'html') + '</li>'; }).join('') + '</ol></div>');
    }
    (pkg.sections || []).forEach(function (section, sectionIndex) {
      if (sectionIndex > 0) html.push('  <hr class="naver-divider">');
      html.push('  <section>');
      html.push('    <h2>' + escapeHtml(section.heading) + '</h2>');
      (section.paragraphs || []).forEach(function (paragraph) {
        html.push('    <p>' + replaceLinkTokens(escapeHtml(paragraph), ctas.map, 'html') + '</p>');
      });
      if (section.table && Array.isArray(section.table.rows)) {
        html.push('    <div class="naver-table-wrap" data-comparison-table><table class="naver-compare-table">');
        html.push('      <caption>' + escapeHtml(section.table.caption || '') + '</caption>');
        html.push('      <thead><tr>' + section.table.columns.map(function (column) { return '<th>' + escapeHtml(column) + '</th>'; }).join('') + '</tr></thead>');
        html.push('      <tbody>' + section.table.rows.map(function (row) {
          var cta = ctas.map[row.variable];
          var ctaCell = cta ? '<td>' + ctaMarkup(cta, 'is-compact') + '</td>' : '';
          return '<tr><td>' + escapeHtml(row.name) + '</td><td>' + escapeHtml(row.spec) + '</td><td>' + escapeHtml(row.price) + '</td><td>' + escapeHtml(row.note) + '</td>' + ctaCell + '</tr>';
        }).join('') + '</tbody>');
        html.push('    </table></div>');
      }
      var image = (pkg.image_plan || []).find(function (item) { return item.after === section.heading; });
      if (image) {
        var aiImg = image.ai_virtual_person === true;
        html.push('    <figure' + (aiImg ? ' class="ai-virtual-person-image" style="position:relative;"' : '') + '>');
        if (aiImg) html.push('      <span class="ai-virtual-person-label" data-ai-virtual-person-label style="' + AI_VIRTUAL_PERSON_IMAGE_STYLE + '">' + escapeHtml(AI_VIRTUAL_PERSON_LABEL) + '</span>');
        html.push('      <img src="' + escapeHtml(image.src || '') + '" alt="' + escapeHtml(aiImg ? AI_VIRTUAL_PERSON_LABEL + ' · ' + image.alt : image.alt) + '">');
        html.push('      <figcaption>' + (aiImg ? '<b>' + escapeHtml(AI_VIRTUAL_PERSON_LABEL) + '</b> · ' : '') + escapeHtml(image.caption) + '</figcaption>');
        html.push('    </figure>');
      }
      html.push('  </section>');
    });
    if (ctas.list.length) {
      html.push('  <section class="naver-cta-section" data-cta-section>');
      html.push('    <h2>제품별 최저가 · 비교 링크</h2>');
      ctas.list.forEach(function (cta) { html.push('    ' + ctaMarkup(cta)); });
      html.push('  </section>');
    }
    if (affiliate.url) {
      html.push('  <p class="affiliate-link">제휴 링크: <a href="' + escapeHtml(affiliate.url) + '" rel="sponsored nofollow noopener" target="_blank">' + escapeHtml(affiliate.label) + ' 제휴 링크</a></p>');
    }
    disclosures.forEach(function (disclosure) {
      html.push('  <p class="affiliate-disclosure" data-placement="bottom">' + escapeHtml(disclosure) + '</p>');
    });
    html.push('  <p class="hashtags">' + (pkg.hashtags || []).map(escapeHtml).join(' ') + '</p>');
    html.push('</article>');
    return html.join('\n') + '\n';
  }

  function toPlainText(pkg) {
    var blocks = [];
    var affiliate = pkg.affiliate || normalizeAffiliate(null);
    var disclosures = pkgDisclosures(pkg, affiliate);
    var ctas = pkgCtas(pkg);
    blocks.push(pkgHeadline(pkg));
    disclosures.forEach(function (disclosure) { blocks.push(disclosure); });
    if (pkgHasAiVirtualPerson(pkg)) blocks.push(AI_VIRTUAL_PERSON_NOTICE);
    if (pkg.meta_description) blocks.push(pkg.meta_description);
    if (Array.isArray(pkg.key_summary) && pkg.key_summary.length) {
      blocks.push('3줄 핵심 요약');
      pkg.key_summary.forEach(function (item, index) { blocks.push((index + 1) + '. ' + replaceLinkTokens(item, ctas.map, 'text')); });
    }
    (pkg.sections || []).forEach(function (section) {
      blocks.push(section.heading);
      (section.paragraphs || []).forEach(function (paragraph) { blocks.push(replaceLinkTokens(paragraph, ctas.map, 'text')); });
      if (section.table && Array.isArray(section.table.rows)) {
        blocks.push(section.table.columns.join(' | '));
        section.table.rows.forEach(function (row) {
          var cta = ctas.map[row.variable];
          blocks.push([row.name, row.spec, row.price, row.note].join(' | ') + (cta ? ' | ' + (cta.active ? '👉 ' + cta.label + ': ' + cta.url : COMPARE_ONLY_LABEL) : ''));
        });
      }
    });
    if (ctas.list.length) {
      blocks.push('제품별 최저가 · 비교 링크');
      ctas.list.forEach(function (cta) {
        blocks.push(cta.active ? '👉 ' + cta.label + ': ' + cta.url : cta.product + ' · ' + COMPARE_ONLY_LABEL);
      });
    }
    if (affiliate.url) blocks.push('제휴 링크: ' + affiliate.url);
    disclosures.forEach(function (disclosure) { blocks.push(disclosure); });
    blocks.push((pkg.hashtags || []).join(' '));
    return blocks.filter(Boolean).join('\n\n') + '\n';
  }

  global.NEXUS_NAVER_BLOG = {
    MAX_TITLE_LENGTH: MAX_TITLE_LENGTH,
    MAX_HASHTAGS: MAX_HASHTAGS,
    MIN_HASHTAGS: MIN_HASHTAGS,
    AFFILIATE_PLATFORMS: AFFILIATE_PLATFORMS,
    COUPANG_DISCLOSURE: COUPANG_DISCLOSURE,
    AI_VIRTUAL_PERSON_NOTICE: AI_VIRTUAL_PERSON_NOTICE,
    AI_VIRTUAL_PERSON_LABEL: AI_VIRTUAL_PERSON_LABEL,
    DISCLOSURE_TOP_STYLE: DISCLOSURE_TOP_STYLE,
    hasConditionalAffiliateWording: hasConditionalAffiliateWording,
    isAiVirtualPersonImage: isAiVirtualPersonImage,
    AFFILIATE_PLATFORM_ORDER: AFFILIATE_PLATFORM_ORDER.slice(),
    DEFAULT_CUSTOM_DISCLOSURE: DEFAULT_CUSTOM_DISCLOSURE,
    COMPARE_ONLY_LABEL: COMPARE_ONLY_LABEL,
    TONE_LABELS: TONE_LABELS,
    extractLinkVariables: extractLinkVariables,
    nextLinkVariable: nextLinkVariable,
    normalizeLinks: normalizeLinks,
    validateAffiliateUrl: validateAffiliateUrl,
    normalizeAffiliate: normalizeAffiliate,
    disclosureFor: disclosureFor,
    build: build,
    toMarkdown: toMarkdown,
    toTemplateMarkdown: toTemplateMarkdown,
    toHtml: toHtml,
    toPlainText: toPlainText
  };
})(typeof window !== 'undefined' ? window : globalThis);
