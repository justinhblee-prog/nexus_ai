/* NEXUS Global Intelligence dashboard module.
 * Mount with NexusGlobalIntelligence.mount({root, workspaceId, apiBase}).
 * The API contract is documented in docs/global-intelligence-api.md.
 */
(() => {
  "use strict";
  const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[c]);
  const activeLocale = () => window.NEXUS_I18N?.getLocale?.() || document.documentElement.lang || "ko";
  const tr = (value) => window.NEXUS_I18N?.translate?.(value) || value;
  /* Multi-select filters (2027-01-02): the country / category / interest / Shorts
     filters accept several values at once.  Nothing checked or everything checked
     means 전체 (no restriction), and one checked box behaves exactly like the
     single value the old <select> sent. */
  const multiInputs = (box) => box ? [...box.querySelectorAll('[data-multi-list] input[type="checkbox"]')] : [];
  const multiSelected = (box) => {
    const inputs = multiInputs(box);
    const picked = inputs.filter((input) => input.checked).map((input) => input.value).filter((value) => value && value !== "ALL");
    return (!picked.length || picked.length === inputs.length) ? [] : picked;
  };
  const multiLabel = (box) => {
    if (!box) return;
    const inputs = multiInputs(box);
    const picked = inputs.filter((input) => input.checked);
    const text = !inputs.length || !picked.length || picked.length === inputs.length ? "전체"
      : (picked.length === 1 ? String(picked[0].parentElement?.textContent || picked[0].value).trim() : picked.length + "개 선택");
    const label = box.querySelector("[data-multi-label]");
    if (label) label.textContent = text;
  };
  const multiSetAll = (box, on) => { multiInputs(box).forEach((input) => { input.checked = Boolean(on); }); multiLabel(box); };
  const multiSetValues = (box, values) => {
    if (!box) return;
    const wanted = new Set(values || []);
    multiInputs(box).forEach((input) => { input.checked = wanted.has(input.value); });
    multiLabel(box);
  };
  const multiMarkup = (name, title, allLabel, options) => `<details class="ngi-multi" data-filter="${name}" aria-label="${esc(title)}"><summary><span>${esc(title)}</span> <b data-multi-label>${esc(allLabel)}</b></summary><div class="ngi-multi-panel"><div class="ngi-multi-actions"><button type="button" data-multi-all>${esc(tr("전체 선택"))}</button><button type="button" data-multi-none>${esc(tr("전체 해제"))}</button></div><div class="ngi-multi-list" data-multi-list>${options.map(([value, label]) => `<label class="ngi-multi-opt"><input type="checkbox" value="${esc(value)}" checked> <span>${esc(label)}</span></label>`).join("")}</div></div></details>`;
  const number = (value) => value === null || value === undefined || value === "" ? "—" : Number.isFinite(Number(value))
    ? new Intl.NumberFormat(activeLocale(), { notation: "compact", maximumFractionDigits: 1 }).format(Number(value))
    : "—";
  const countLabel = (value, unitKey) => `${number(value)}${activeLocale() === "en" ? " " : ""}${tr(unitKey)}`;
  const signalCount = (value) => value === null || value === undefined || value === "" || !Number.isFinite(Number(value)) ? null : Number(value);
  const isFreshSignal = (trend) => trend?.stale !== true && String(trend?.source_status || "").trim().toLowerCase() === "success";
  /* Viral freshness / acceleration filters (client-side only; zero DB change).
     - Freshness is measured against published_at; a missing/invalid timestamp is
       excluded whenever a strict window is selected.
     - viewsPerHour = views / max(1, hoursSincePublished) so a brand-new upload
       never divides by zero and the score matches the collector's 1h age floor.
     - Missing views or publish time yields null (never a fabricated 0). */
  const TREND_FRESHNESS_WINDOWS = Object.freeze({ "24h": 24, "48h": 48, "7d": 168 });
  const TREND_MIN_VIEW_OPTIONS = Object.freeze([5000, 50000, 100000]);
  const trendPublishedMs = (trend) => {
    const raw = trend?.published_at;
    if (raw === null || raw === undefined || raw === "" || typeof raw === "boolean") return null;
    const ms = typeof raw === "number" ? raw : Date.parse(String(raw));
    return Number.isFinite(ms) ? ms : null;
  };
  const trendViewsCount = (trend) => {
    const raw = trend?.views;
    if (raw === null || raw === undefined || raw === "" || typeof raw === "boolean") return null;
    const value = Number(raw);
    return Number.isFinite(value) && value >= 0 ? value : null;
  };
  const isCuratedTrend = (trend) => trend?.curated_fallback === true || String(trend?.source_status || "") === "fallback" || /큐레이션|curated/i.test(String(trend?.source_name || trend?.source || ""));
  const trendAgeHours = (trend, nowMs = Date.now()) => {
    const published = trendPublishedMs(trend);
    if (published === null) return null;
    return Math.max(0, (nowMs - published) / 3600000);
  };
  const trendViewsPerHour = (trend, nowMs = Date.now()) => {
    const views = trendViewsCount(trend);
    const ageHours = trendAgeHours(trend, nowMs);
    if (views === null || ageHours === null) return null;
    return views / Math.max(1, ageHours);
  };
  const trendMatchesFreshness = (trend, windowKey, nowMs = Date.now()) => {
    const maxHours = TREND_FRESHNESS_WINDOWS[String(windowKey || "")];
    if (!maxHours) return true;
    const ageHours = trendAgeHours(trend, nowMs);
    return ageHours !== null && ageHours <= maxHours;
  };
  const trendMatchesMinViews = (trend, minViews) => {
    const floor = Number(minViews);
    if (!Number.isFinite(floor) || floor <= 0) return true;
    const views = trendViewsCount(trend);
    return views !== null && views >= floor;
  };
  const trendOutlierScore = (trend) => {
    if (trend?.outlier_eligible !== true) return null;
    const raw = trend?.outlier_ratio;
    if (raw === null || raw === undefined || raw === "" || typeof raw === "boolean") return null;
    const ratio = Number(raw);
    return Number.isFinite(ratio) && ratio >= 0 ? ratio : null;
  };
  /* Summary stats for the visible (filtered) rows. Zero-match is reported honestly:
     averageOutlier / maxVelocity are null (rendered as an em dash) when nothing
     eligible was measured. */
  const summarizeTrendMetrics = (items, nowMs = Date.now()) => {
    const list = Array.isArray(items) ? items.filter((item) => item && typeof item === "object") : [];
    let within24h = 0;
    let outlierEligible = 0;
    let outlierSum = 0;
    let velocityMeasured = 0;
    let maxVelocity = null;
    list.forEach((item) => {
      const ageHours = trendAgeHours(item, nowMs);
      if (ageHours !== null && ageHours <= 24) within24h += 1;
      const outlier = trendOutlierScore(item);
      if (outlier !== null) { outlierEligible += 1; outlierSum += outlier; }
      const velocity = trendViewsPerHour(item, nowMs);
      if (velocity !== null) {
        velocityMeasured += 1;
        if (maxVelocity === null || velocity > maxVelocity) maxVelocity = velocity;
      }
    });
    return {
      visible: list.length,
      total: list.length,
      within24h,
      outlierEligible,
      averageOutlier: outlierEligible ? outlierSum / outlierEligible : null,
      velocityMeasured,
      maxVelocity: velocityMeasured ? maxVelocity : null
    };
  };
  const normalizeTopic = (value) => String(value ?? "").trim().replace(/\s+/g, " ").toLowerCase();
  const tokenizeTrendTopic = (value) => {
    const topic = String(value ?? "").normalize("NFKC").trim();
    if (!topic) return [];
    let tokens = [];
    try {
      if (typeof Intl.Segmenter === "function") {
        const segmenter = new Intl.Segmenter(activeLocale(), { granularity: "word" });
        tokens = [...segmenter.segment(topic)].filter((part) => part.isWordLike).map((part) => part.segment);
      } else tokens = topic.match(/[\p{L}\p{N}]{2,}/gu) || [];
    } catch (_) { tokens = topic.match(/[\p{L}\p{N}]{2,}/gu) || []; }
    const stopWords = new Set(["the","and","for","with","from","this","that","are","was","were","have","has","will","your","about","global","trend","trends","news","signal","signals","nexus","technology","finance","source","sources","provider","untrusted","unsafe","credentialed","must","not","become","link","open","data","new","update","today","관련","이슈","동향","트렌드","뉴스","분석","시장","국가","글로벌","정보","최신","の","に","は","を","と","が","で","から","まで","ニュース","トレンド","分析","市場","世界"]);
    return [...new Set(tokens.map((token) => token.trim().toLocaleLowerCase(activeLocale())).filter((token) => [...token].length >= 2 && !stopWords.has(token) && !/^\d+$/.test(token) && isPublishableTerm(token)))];
  };
  /* Hashtag / keyword hygiene: a market's "leading keyword" pill must not be a
     two-letter fragment (#vs, #de), a language glue word, or a sensitive proper
     noun that carries no trend meaning. The rule is script-aware so short Korean
     and CJK words (전쟁, 地震) stay while Latin fragments go. */
  const HASHTAG_NOISE = new Set([
    "vs", "de", "du", "des", "der", "die", "das", "und", "van", "von", "la", "le", "les", "el", "en", "et", "al", "il",
    "por", "con", "para", "que", "del", "una", "uno", "los", "las", "the", "of", "to", "in", "on", "at", "by", "is", "it",
    "amp", "www", "http", "https", "com", "net", "org", "via", "per", "etc", "new", "old", "top", "best", "free", "full",
    "se", "su", "na", "wa", "ga", "no", "wo", "zu", "im", "am", "um", "mit", "fur", "über", "ueber", "sur", "sous", "aux"
  ]);
  // Patterns for content that is not publishable as a market keyword (profanity,
  // adult or violence-related proper nouns) — filtered instead of listed in full.
  const HASHTAG_BLOCKED_PATTERN = /(epstein|porn|nsfw|xxx|nude|naked|escort|rape|suicide|hitler|nazi|isis)/i;
  const isPublishableTerm = (term) => {
    const text = String(term || "").trim();
    if (!text) return false;
    if (/^[0-9]+$/.test(text)) return false;
    if (HASHTAG_BLOCKED_PATTERN.test(text)) return false;
    if (/^[a-z]+$/.test(text)) return text.length >= 3 && !HASHTAG_NOISE.has(text);
    if (HASHTAG_NOISE.has(text)) return false;
    // Non-Latin scripts (Korean, CJK, Cyrillic, Arabic) are meaningful from two characters.
    return [...text].length >= 2;
  };
  const collectTrendWords = (items) => {
    const stats = new Map();
    (Array.isArray(items) ? items : []).forEach((trend, index) => {
      const region = String(trend?.country_code || trend?.region || "").trim().toUpperCase();
      tokenizeTrendTopic(trend?.topic).forEach((term) => {
        if (!stats.has(term)) stats.set(term, { term, trendIndexes: new Set(), marketCounts: new Map(), sources: new Set(), titles: new Set() });
        const item = stats.get(term); item.trendIndexes.add(index);
        if (region) item.marketCounts.set(region, (item.marketCounts.get(region) || 0) + 1);
        const source = String(trend?.source_name || trend?.source || "").trim(); if (source) item.sources.add(source);
        const title = String(trend?.topic || "").trim(); if (title) item.titles.add(title);
      });
    });
    return [...stats.values()].map((item) => ({ ...item, count: item.trendIndexes.size, marketCount: item.marketCounts.size, marketCodes: [...item.marketCounts.keys()] }))
      .sort((a, b) => b.count - a.count || b.marketCount - a.marketCount || a.term.localeCompare(b.term));
  };
  const localizedCountryName = (country) => {
    if (!country) return "";
    const code = String(country.code || "").toUpperCase();
    const locale = window.NEXUS_I18N?.getLocale?.() || document.documentElement.lang || "ko";
    if (/^[A-Z]{2}$/.test(code) && typeof Intl.DisplayNames === "function") {
      try {
        const label = new Intl.DisplayNames([locale], { type: "region" }).of(code);
        if (label && label !== code) return label;
      } catch (_) {}
    }
    return country.name || code;
  };
  const recordedTimeLabel = (value) => {
    if (!value) return tr("실제 신호 관측 시각 미제공");
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime()) ? String(value).slice(0, 40)
      : new Intl.DateTimeFormat(activeLocale(), { dateStyle: "short", timeStyle: "short" }).format(parsed);
  };
  const pct = (value) => value === null || value === undefined || value === "" ? "—" : Number.isFinite(Number(value)) ? `${Number(value) > 0 ? "+" : ""}${Number(value).toFixed(1)}%` : "—";
  const flagEmoji = (code) => /^[A-Za-z]{2}$/.test(String(code || ""))
    ? String(code).toUpperCase().replace(/./g, (letter) => String.fromCodePoint(127397 + letter.charCodeAt(0)))
    : "🌐";
  // External source anchors must not expose credentials or ambiguous URL parsing.
  const safeUrl = (value) => {
    // Match the API's URL boundary before browser parsing or anchor rendering.
    if (typeof value !== "string" || !value || value.length > 2048
      || value.trim() !== value || /[\s\\]/.test(value)
      || /[\u0000-\u001f\u007f]/.test(value)) return "";
    try {
      const url = new URL(value);
      if (url.protocol !== "https:" || !url.hostname
        || url.username || url.password) return "";
      return url.href;
    } catch { return ""; }
  };
  const shortsInterestCategoryLabel = (category) => tr(({
    entertainment: "엔터테인먼트", animals_nature: "동물·자연", food_cooking: "음식·요리",
    beauty_fashion: "뷰티·패션", technology_ai: "기술·AI", travel_lifestyle: "여행·라이프스타일",
    sports_gaming: "스포츠·게임", knowledge_discovery: "지식·발견", people_culture: "인물·문화",
    products_shopping: "제품·쇼핑", movies_anime_tv: "영화·애니·TV", music_audio: "음악·오디오", family_parenting: "가족·육아", business_finance: "비즈니스·금융",
    automotive: "자동차", public_interest: "공익·사건", unclassified: "관심 분야 미분류"
  })[category] || "관심 분야 미분류");
  const shortsEvidenceStatusLabel = (status) => tr(({
    candidate_requires_video_evidence: "영상 성과 확인 필요",
    short_form_candidate_format_unverified: "Shorts 형식 확인 필요",
    performance_evidence_available: "Shorts 추천 검토 가능",
    excluded_public_interest: "일반 Shorts 소재 제외",
    review_required: "분류 검토 필요"
  })[status] || "분류 검토 필요");
  const coverageLabel = (status) => tr(({
    observed: "최신 신호 관측", stale_only: "과거 신호만 있음 · 최신 수집 확인 필요", scanned_no_signals: "수집 완료 · 신호 없음",
    source_failed: "소스 수집 실패", not_observed: "수집 대상 · 아직 미관측", not_configured: "수집 대상 미설정"
  })[status] || "상태 미확인");

  /* 2026-12-18 confirmed content categories.
     Short-form (YouTube · TikTok · Instagram) uses these five categories
     (mirrors revenue_taxonomy.py); blog / 검색·쇼핑 rows are mapped to the
     blog-centric 리빙·가전 / 패션·뷰티 / 꿀템 비교 set. Politics/news stays
     excluded by default and can be re-enabled with the include-news toggle. */
  const REVENUE_CATEGORIES = [
    { key: "ai_tech", label: "AI·테크", emoji: "🤖", description: "신기한 가젯, AI 툴·영상" },
    { key: "comedy_meme", label: "코미디·밈", emoji: "😂", description: "유행 챌린지, 일상 공감" },
    { key: "living_appliance", label: "리빙·꿀템", emoji: "🏠", description: "생활·자취·가전 30초 리뷰" },
    { key: "fashion_beauty", label: "패션·뷰티", emoji: "👗", description: "시즌템, 코디, 하울" },
    { key: "kids_pet", label: "펫·키즈", emoji: "🧸", description: "반려동물·육아·가족 공감" }
  ];
  const BLOG_CATEGORIES = [
    { key: "living_appliance", label: "리빙·가전", emoji: "🏠", description: "생활·자취·가전·주방 추천" },
    { key: "fashion_beauty", label: "패션·뷰티", emoji: "👗", description: "시즌템·코디·하울" },
    { key: "finds_compare", label: "꿀템 비교", emoji: "🔎", description: "꿀템·가성비·최저가 비교" }
  ];
  const REVENUE_CATEGORY_MAP = Object.fromEntries(REVENUE_CATEGORIES.map((item) => [item.key, item]));
  const BLOG_CATEGORY_MAP = Object.fromEntries(BLOG_CATEGORIES.map((item) => [item.key, item]));
  const CATEGORY_KEY_ALIASES = { food_life: "living_appliance" };
  const shortsCategoryOf = (trend) => {
    const raw = String(trend?.revenue_category || "").trim();
    const key = CATEGORY_KEY_ALIASES[raw] || raw;
    if (REVENUE_CATEGORY_MAP[key]) return REVENUE_CATEGORY_MAP[key];
    if (key === "news") return { key: "news", label: trend?.revenue_category_label || "시사·뉴스", emoji: trend?.revenue_category_emoji || "📰" };
    return { key: key || "other", label: trend?.revenue_category_label || "기타", emoji: trend?.revenue_category_emoji || "🗂️" };
  };
  const blogCategoryOf = (trend) => {
    const raw = String(trend?.revenue_category || "").trim();
    const key = CATEGORY_KEY_ALIASES[raw] || raw;
    const topic = String(trend?.topic || trend?.title || "").toLocaleLowerCase();
    if (key === "fashion_beauty" || /(패션|뷰티|화장품|스킨케어|코디|하울|패딩|코트|니트|신발|가방|향수)/.test(topic)) return BLOG_CATEGORY_MAP.fashion_beauty;
    if (key === "living_appliance") return BLOG_CATEGORY_MAP.living_appliance;
    if (/(꿀템|비교|가성비|최저가|후기|순위|베스트|추천|할인|특가|언박싱|리뷰)/.test(topic)) return BLOG_CATEGORY_MAP.finds_compare;
    if (["ai_tech", "comedy_meme", "kids_pet"].includes(key)) return BLOG_CATEGORY_MAP.finds_compare;
    return BLOG_CATEGORY_MAP.living_appliance;
  };
  const revenueCategoryOf = (trend) => channelPurposeOf(trend) === "blog" ? blogCategoryOf(trend) : shortsCategoryOf(trend);
  const revenueBadgeMarkup = (trend, extraClass = "") => {
    const meta = revenueCategoryOf(trend);
    return `<span class="ngi-revenue-badge${extraClass ? " " + extraClass : ""}" data-revenue-badge="${esc(meta.key)}">${esc(meta.emoji)} ${esc(tr(meta.label))}</span>`;
  };

  /* ------------------------------------------------------------------ 수익형 기회
     "수익형(블로그 제휴 / 쇼츠 바이럴)" 관점. The API annotates every trend
     with affiliate_fit / shorts_fit / opportunity_reason, but older snapshots
     and test fixtures lack the fields, so the same deterministic term rules
     run client-side as a fallback. News/politics rows and plain sports
     headlines never receive a badge. */
  const OPPORTUNITY_AFFILIATE_TERMS = [
    "추천", "비교", "후기", "가성비", "최저가", "할인", "특가", "순위", "베스트", "리뷰", "언박싱", "쇼핑",
    "가격", "스펙", "구매", "신상", "코디", "스타일링", "하울", "착용", "실사용", "장단점", "꿀템", "필수템",
    "패션", "뷰티", "화장품", "스킨케어", "메이크업", "향수", "립스틱", "쿠션팩트", "패딩", "경량패딩", "코트",
    "니트", "가디건", "비니", "스니커즈", "운동화", "가방", "부츠", "목도리", "장갑", "가전", "가습기",
    "공기청정기", "제습기", "청소기", "로봇청소기", "에어프라이어", "커피머신", "무드등", "조명", "인테리어",
    "가구", "침구", "이불", "매트리스", "노트북", "스마트폰", "스마트워치", "이어폰", "헤드폰", "모니터",
    "키보드", "마우스", "아이폰", "갤럭시", "안경", "스마트글래스", "드론", "스피커", "태블릿",
    "review", "best", "deal", "deals", "sale", "price", "comparison", "vs", "unboxing", "outfit", "ootd",
    "skincare", "fashion", "beauty", "gadget", "gadgets", "shopping", "buying guide", "haul", "styling",
    "recommendation", "recommended", "top picks", "coupon", "discount", "worth it",
    "おすすめ", "比較", "レビュー", "口コミ", "コーデ", "ファッション", "美容", "家電", "推荐", "测评", "对比", "穿搭", "好物"
  ];
  const OPPORTUNITY_SHORTS_TERMS = [
    "챌린지", "밈", "반전", "핫플", "꿀팁", "레시피", "먹방", "브이로그", "루틴", "리액션", "asmr", "몰카",
    "코미디", "웃긴", "예능", "아이돌", "댄스", "커버곡", "영화", "드라마", "애니", "게임", "게임플레이",
    "동물", "강아지", "고양이", "반려동물", "육아", "아기", "키즈", "여행", "캠핑", "집꾸미기", "정리정돈",
    "요리", "디저트", "홈카페", "메이크업", "헤어스타일", "네일", "운동", "홈트", "요가", "필라테스",
    "가드닝", "쇼츠", "숏폼", "바이럴", "신기한", "놀라운", "꿀조합", "초간단", "3초", "30초", "만족", "힐링",
    "viral", "challenge", "meme", "memes", "funny", "prank", "dance", "recipe", "satisfying", "routine",
    "vlog", "tips", "hack", "hacks", "haul", "makeup", "hairstyle", "workout", "fitness", "travel",
    "camping", "pets", "cute", "baby", "kids", "movie", "drama", "anime", "music", "song", "game",
    "gameplay", "gadget", "gadgets", "チャレンジ", "レシピ", "かわいい", "挑戦", "舞蹈", "美食", "萌宠"
  ];
  const OPPORTUNITY_AFFILIATE_CATEGORIES = new Set(["fashion_beauty", "living_appliance"]);
  const OPPORTUNITY_SHORTS_CATEGORIES = new Set(["fashion_beauty", "living_appliance", "ai_tech", "comedy_meme", "kids_pet"]);
  const OPPORTUNITY_NEWS_RE = /(대통령|탄핵|선거|총선|여론조사|경찰|수사|검찰|재판|화재|참사|지진|태풍|홍수|전쟁|테러|폭발|사고|속보|breaking|election|president|earthquake|tsunami|war|shooting|wildfire|選挙|速報|地震|事故|事件)/i;
  const OPPORTUNITY_NEWS_GUARDS = [/(사고력|사고방식|사고 싶)/i, /정치적 올바름/i, /free trial/i, /ward/i, /policeman/i];
  const OPPORTUNITY_FORMAT_LABELS = { both: "블로그 제휴 + 쇼츠 바이럴", blog_affiliate: "블로그 제휴", shorts_viral: "쇼츠 바이럴", none: "" };
  const opportunityMatchTerms = (text, terms) => terms.filter((term) => text.includes(term)).slice(0, 2);
  const opportunityOf = (trend) => {
    const topic = String(trend?.topic || trend?.title || trend?.query || "").trim();
    const text = topic.toLocaleLowerCase();
    const category = String(trend?.revenue_category || "").trim();
    if (trend && typeof trend.affiliate_fit === "boolean" && typeof trend.shorts_fit === "boolean") {
      const format = String(trend.recommended_format || (trend.affiliate_fit && trend.shorts_fit ? "both" : trend.affiliate_fit ? "blog_affiliate" : trend.shorts_fit ? "shorts_viral" : "none"));
      return {
        affiliate_fit: trend.affiliate_fit,
        shorts_fit: trend.shorts_fit,
        recommended_format: format,
        recommended_format_label: String(trend.recommended_format_label || OPPORTUNITY_FORMAT_LABELS[format] || ""),
        opportunity_badges: Array.isArray(trend.opportunity_badges) ? trend.opportunity_badges : [],
        opportunity_reason: String(trend.opportunity_reason || ""),
        source: "api"
      };
    }
    if (trend?.revenue_excluded === true || trend?.revenue_category === "news") {
      return { affiliate_fit: false, shorts_fit: false, recommended_format: "none", recommended_format_label: "", opportunity_badges: [], opportunity_reason: "비수익 시사 뉴스 — 수익형 후보에서 제외", source: "fallback" };
    }
    const newsHit = OPPORTUNITY_NEWS_RE.test(text) && !OPPORTUNITY_NEWS_GUARDS.some((pattern) => pattern.test(text));
    if (newsHit) {
      return { affiliate_fit: false, shorts_fit: false, recommended_format: "none", recommended_format_label: "", opportunity_badges: [], opportunity_reason: "비수익 시사 뉴스 — 수익형 후보에서 제외", source: "fallback" };
    }
    const affiliateMatches = opportunityMatchTerms(text, OPPORTUNITY_AFFILIATE_TERMS);
    const shortsMatches = opportunityMatchTerms(text, OPPORTUNITY_SHORTS_TERMS);
    const categoryMeta = category ? (shortsCategoryOf(trend).label || "") : "";
    const affiliateFit = affiliateMatches.length > 0 || OPPORTUNITY_AFFILIATE_CATEGORIES.has(category);
    const shortsFit = shortsMatches.length > 0 || OPPORTUNITY_SHORTS_CATEGORIES.has(category);
    const reasons = [];
    if (affiliateFit) reasons.push(`구매 의도(${affiliateMatches.join("·") || categoryMeta || tr("제품 카테고리")}) → 블로그 제휴 비교·추천에 적합`);
    if (shortsFit) reasons.push(`숏폼 신호(${shortsMatches.join("·") || categoryMeta || tr("숏폼 카테고리")}) → 첫 2초 후킹 쇼츠에 적합`);
    const format = affiliateFit && shortsFit ? "both" : affiliateFit ? "blog_affiliate" : shortsFit ? "shorts_viral" : "none";
    return {
      affiliate_fit: affiliateFit,
      shorts_fit: shortsFit,
      recommended_format: format,
      recommended_format_label: OPPORTUNITY_FORMAT_LABELS[format],
      opportunity_badges: [],
      opportunity_reason: format === "both" ? "블로그 제휴 + 쇼츠 바이럴 모두 적합 · " + reasons.join(" / ") : (reasons[0] || "수익형 신호 약함 — 구매 의도·바이럴 요소 미감지"),
      source: "fallback"
    };
  };
  const isMonetizableTrend = (trend) => { const opp = opportunityOf(trend); return Boolean(opp.affiliate_fit || opp.shorts_fit); };
  const opportunityBadgeMarkup = (trend, options = {}) => {
    const opp = opportunityOf(trend);
    if (!opp.affiliate_fit && !opp.shorts_fit) return "";
    const parts = [];
    if (opp.affiliate_fit) parts.push(`<span class="ngi-opportunity-badge is-affiliate" data-opportunity-badge="affiliate" title="${esc(tr("블로그 제휴 비교·추천 글에 적합"))}">💰 ${esc(tr("제휴 적합"))}</span>`);
    if (opp.shorts_fit) parts.push(`<span class="ngi-opportunity-badge is-shorts" data-opportunity-badge="shorts" title="${esc(tr("첫 2초 후킹 쇼츠에 적합"))}">🎬 ${esc(tr("쇼츠 적합"))}</span>`);
    return `<span class="ngi-opportunity-badges${options.className ? " " + options.className : ""}" data-opportunity-badges data-opportunity-format="${esc(opp.recommended_format)}">${parts.join("")}</span>`;
  };
  const opportunityFormatMarkup = (trend) => {
    const opp = opportunityOf(trend);
    if (!opp.recommended_format || opp.recommended_format === "none") return "";
    return `<span class="ngi-opportunity-format" data-opportunity-format-label>${esc(tr("추천 포맷"))} · ${esc(tr(opp.recommended_format_label || OPPORTUNITY_FORMAT_LABELS[opp.recommended_format] || ""))}</span>`;
  };
  const opportunityReasonMarkup = (trend, extraClass = "") => {
    const opp = opportunityOf(trend);
    if (!opp.affiliate_fit && !opp.shorts_fit) return "";
    return `<span class="ngi-opportunity-reason${extraClass ? " " + extraClass : ""}" data-opportunity-reason>${esc(tr(opp.opportunity_reason))}</span>`;
  };
  const publishChannelLabel = (channel) => {
    const key = String(channel || "").trim().toLowerCase();
    return ({ naver_blog: tr("네이버 블로그"), tistory: tr("티스토리") })[key] || key || tr("채널 미확인");
  };
  const publishStatusLabel = (status) => {
    const key = String(status || "").trim().toLowerCase();
    return ({ draft_saved: tr("임시저장"), published: tr("발행"), failed: tr("실패") })[key] || key || tr("상태 미확인");
  };

  /* Korean rendering of a foreign trend title. A backend-provided Korean field always
     wins; otherwise the shared trend glossary renders the common vocabulary (for
     example "AI Tools for Creators" → "창작용 AI 도구") so a Korean reader can follow
     a US/JP trend without losing the original line, which stays visible underneath. */
  const KO_TREND_PHRASES = [
    [/\bai\s+tools?\s+for\s+creat(?:ors|ivity)\b/i, "창작용 AI 도구"],
    [/\bai\s+creat(?:or|ors|ivity)\b/i, "AI 크리에이터"],
    [/\bk[-\s]?beauty(?:\s*(?:&|and)\s*skincare)?\b/i, "K-뷰티 & 스킨케어"],
    [/\bskincare\b/i, "스킨케어"],
    [/\banime(?:\s*(?:&|and)\s*gaming)?\b/i, "애니메이션 & 게임"],
    [/\bsustainable\s+living\s+tips\b/i, "친환경 라이프스타일 팁"],
    [/\bsustainable\s+living\b/i, "친환경 라이프스타일"],
    [/\bhealthy\s+lifestyle\b/i, "건강한 라이프스타일"],
    [/\btravel\s+in\s+japan\b/i, "일본 여행"],
    [/\btech\s+innovation\b/i, "기술 혁신"],
    [/\bk[-\s]?pop\s+comeback\b/i, "K-팝 컴백"],
    [/\bnext[-\s]gen\s+ev\s+tech\b/i, "차세대 전기차 기술"],
    [/\belectric\s+vehicles?\b/i, "전기차"],
    [/\bclimate\s+change\b/i, "기후 변화"],
    [/\bai\s+agents?\b/i, "AI 에이전트"],
    [/\bgenerative\s+ai\b/i, "생성형 AI"],
    [/\bshort[-\s]form\b/i, "숏폼"],
    [/\bcontent\s+creation\b/i, "콘텐츠 제작"],
    [/\bmachine\s+learning\b/i, "머신러닝"],
    [/\bdata\s+privacy\b/i, "데이터 프라이버시"]
  ];
  const KO_TREND_WORDS = {
    ai: "AI", artificial: "인공", intelligence: "지능", tools: "도구", tool: "도구", creators: "크리에이터", creator: "크리에이터",
    creativity: "창의성", creative: "창작", beauty: "뷰티", skin: "피부", care: "케어", makeup: "메이크업", fashion: "패션",
    anime: "애니메이션", animation: "애니메이션", gaming: "게임", game: "게임", games: "게임", esports: "e스포츠",
    sustainable: "친환경", green: "그린", eco: "에코", living: "라이프스타일", lifestyle: "라이프스타일", tips: "팁",
    travel: "여행", tourism: "관광", food: "음식", recipe: "레시피", cooking: "요리", music: "음악", song: "노래",
    movie: "영화", movies: "영화", film: "영화", drama: "드라마", series: "시리즈", tv: "TV",
    tech: "기술", technology: "기술", innovation: "혁신", startup: "스타트업", startups: "스타트업", business: "비즈니스",
    finance: "금융", market: "시장", markets: "시장", stocks: "주식", crypto: "가상자산", bitcoin: "비트코인",
    climate: "기후", energy: "에너지", solar: "태양광", battery: "배터리", ev: "전기차", cars: "자동차", car: "자동차",
    robot: "로봇", robots: "로봇", robotics: "로보틱스", space: "우주", science: "과학", health: "건강", fitness: "피트니스",
    workout: "운동", diet: "다이어트", parenting: "육아", education: "교육", study: "학습", school: "학교",
    politics: "정치", election: "선거", economy: "경제", weather: "날씨", summer: "여름", winter: "겨울",
    trend: "트렌드", trends: "트렌드", viral: "바이럴", challenge: "챌린지", dance: "댄스", review: "리뷰",
    best: "베스트", top: "인기", new: "신규", guide: "가이드", how: "방법", to: "", the: "", for: "", of: "", and: "·", in: "", with: "",
    football: "축구", soccer: "축구", basketball: "농구", baseball: "야구", tennis: "테니스", golf: "골프", olympics: "올림픽",
    trailer: "예고편", teaser: "티저", unboxing: "언박싱", review2: "리뷰", tutorial: "튜토리얼", vlog: "브이로그",
    podcast: "팟캐스트", interview: "인터뷰", documentary: "다큐멘터리", news: "뉴스", politics: "정치", election: "선거",
    concert: "콘서트", festival: "페스티벌", album: "앨범", comeback: "컴백", debut: "데뷔", dance: "댄스", challenge: "챌린지",
    meme: "밈", asmr: "ASMR", mukbang: "먹방", coffee: "커피", dessert: "디저트", recipe2: "레시피", hotel: "호텔",
    shopping: "쇼핑", sale: "할인", discount: "할인", price: "가격", deal: "특가", deals: "특가", product: "제품",
    products: "제품", gadget: "가젯", gadgets: "가젯", smartphone: "스마트폰", iphone: "아이폰", android: "안드로이드",
    japan: "일본", japanese: "일본", korea: "한국", korean: "한국", us: "미국", usa: "미국", china: "중국", india: "인도",
    uk: "영국", france: "프랑스", germany: "독일", brazil: "브라질", world: "글로벌", global: "글로벌"
  };
  /* ------------------------------------------- live title translation -----
     Public trend feeds arrive in their market's language. The server fills the
     top Korean titles; anything it could not translate inside its budget is
     requested here in the background, cached by source text, and written into
     the cards, chips and map pills as it arrives. The first paint never waits.
     Every non-Korean title in the response is queued (all collected trends and
     cross-market topics, not only the first few) and sent in sequential batches
     until it has a Korean reading. */
  const TRANSLATION_BATCH_SIZE = 25;
  const TRANSLATION_TIMEOUT_MS = 5000;
  const TRANSLATION_RETRY_LIMIT = 2;
  const translationCache = new Map();
  const translationAttempts = new Map();
  let translationContext = null;
  /* Supabase rotates the browser access token while a long page stays open.
     The workspace calls setAccessToken on auth state changes; the mounted
     dashboard applies the new token to its closure so every request from this
     dashboard (intelligence, translation queue, evidence, NAVER lookup) uses
     the current token instead of the one captured at mount. */
  let applyRefreshedAccessToken = null;
  let translationAbort = null;
  let translationQueue = [];
  let translationQueued = new Set();
  let translationInFlight = new Set();
  let translationRoot = null;
  let translationDraining = false;
  let translationEpoch = 0;
  const translationKey = (value) => String(value || "").trim().replace(/\s+/g, " ").toLowerCase();
  const needsKoreanTitle = (value) => {
    const text = String(value || "").trim();
    if (!text || /[\uac00-\ud7a3]/.test(text)) return false;
    // Any Unicode letter counts: Japanese / Arabic / Cyrillic / Greek / Thai titles
    // are not Korean just because they have no Latin letters (\w is ASCII-only).
    return /\p{L}/u.test(text);
  };
  const cachedKoreanTitle = (value) => translationCache.get(translationKey(value)) || "";
  const declaredKoreanTitle = (trend) => trend?.topic_ko || trend?.topic_ko_kr || trend?.translated_topic || trend?.localized_topic || trend?.title_ko || trend?.topic_localized || "";
  const koreanTrendTitle = (trend) => {
    const original = String(trend?.topic || trend?.title || "").trim();
    if (!original) return { ko: "", original: "", translated: false };
    const declared = declaredKoreanTitle(trend);
    if (declared && String(declared).trim()) return { ko: String(declared).trim(), original, translated: true };
    if (/[\uac00-\ud7a3]/.test(original)) return { ko: original, original, translated: false };
    const cached = cachedKoreanTitle(original);
    if (cached) return { ko: cached, original, translated: true };
    let rendered = original;
    let hits = 0;
    KO_TREND_PHRASES.forEach(([pattern, korean]) => {
      if (pattern.test(rendered)) { rendered = rendered.replace(pattern, korean); hits += 1; }
    });
    const tokens = rendered.split(/(\s+)/);
    rendered = tokens.map((token) => {
      const bare = token.replace(/[^A-Za-z]/g, "").toLowerCase();
      if (!bare) return token;
      const mapped = KO_TREND_WORDS[bare];
      if (mapped === undefined) return token;
      hits += 1;
      return token.replace(new RegExp(bare, "i"), mapped);
    }).join("").replace(/\s{2,}/g, " ").replace(/\s+([·,])/g, "$1").trim();
    const englishLeft = (rendered.match(/[A-Za-z]{4,}/g) || []).length;
    if (!hits || englishLeft > 1) return { ko: "", original, translated: false };
    return { ko: rendered, original, translated: true };
  };
  const collectPendingTitles = (data, priorityTitles = []) => {
    const pending = new Map();
    const consider = (title) => {
      const text = String(title || "").trim().slice(0, 240);
      if (!needsKoreanTitle(text)) return;
      const key = translationKey(text);
      if (!key || translationCache.has(key) || pending.has(key)) return;
      pending.set(key, text);
    };
    (Array.isArray(priorityTitles) ? priorityTitles : []).forEach(consider);
    (Array.isArray(data?.trends) ? data.trends : []).forEach((trend) => {
      if (!trend || typeof trend !== "object") return;
      consider(declaredKoreanTitle(trend) ? "" : (trend?.topic || trend?.title));
    });
    (Array.isArray(data?.cross_market_topics) ? data.cross_market_topics : []).forEach((topic) => {
      consider(topic?.topic_ko ? "" : topic?.topic);
    });
    return [...pending.values()];
  };
  const applyTitleTranslations = (root) => {
    if (!root || !root.querySelectorAll) return;
    root.querySelectorAll("[data-ko-source]").forEach((node) => {
      const korean = translationCache.get(String(node.dataset.koSource || ""));
      if (!korean) return;
      if (!node.dataset.koOriginal) node.dataset.koOriginal = node.textContent;
      if (node.dataset.koMode === "line") {
        /* Korean first: the translated reading becomes the main title and the
           original is kept beneath it in the muted original line. */
        if (node.textContent !== korean) node.textContent = korean;
        node.setAttribute("title", `${node.dataset.koOriginal} · ${korean}`);
        let line = node.nextElementSibling;
        if (!line || !line.classList || !line.classList.contains("ngi-title-ko")) {
          line = document.createElement("em");
          line.className = "ngi-title-ko";
          line.setAttribute("lang", "en");
          line.setAttribute("title", tr("원문 트렌드 제목"));
          if (node.parentElement) node.parentElement.insertBefore(line, node.nextSibling);
        }
        if (line.textContent !== node.dataset.koOriginal) line.textContent = node.dataset.koOriginal;
        return;
      }
      if (node.textContent !== korean) node.textContent = korean;
      node.setAttribute("title", `${node.dataset.koOriginal} · ${korean}`);
    });
  };
  const resetTitleTranslationQueue = () => {
    translationEpoch += 1;
    try { translationAbort?.abort(); } catch (_) {}
    translationAbort = null;
    translationQueue = [];
    translationQueued = new Set();
    translationInFlight = new Set();
    translationDraining = false;
  };
  const enqueueTranslationTitles = (titles, options = {}) => {
    const fresh = [];
    (Array.isArray(titles) ? titles : []).forEach((raw) => {
      const title = String(raw || "").trim().slice(0, 240);
      const key = translationKey(title);
      if (!key || !needsKoreanTitle(title)) return;
      if (translationCache.has(key) || translationQueued.has(key) || translationInFlight.has(key)) return;
      if ((translationAttempts.get(key) || 0) > TRANSLATION_RETRY_LIMIT) return;
      translationQueued.add(key);
      fresh.push(title);
    });
    if (!fresh.length) return 0;
    translationQueue = options.priority ? [...fresh, ...translationQueue] : [...translationQueue, ...fresh];
    return fresh.length;
  };
  const flushTitleTranslationQueue = () => {
    if (translationDraining || !translationQueue.length || !translationContext) return;
    translationDraining = true;
    const epoch = translationEpoch;
    const runBatch = () => {
      if (epoch !== translationEpoch || !translationContext) { translationDraining = false; return; }
      const batch = translationQueue.splice(0, TRANSLATION_BATCH_SIZE);
      if (!batch.length) { translationDraining = false; return; }
      const batchKeys = batch.map((title) => translationKey(title));
      batchKeys.forEach((key) => { translationQueued.delete(key); translationInFlight.add(key); });
      const controller = typeof AbortController === "function" ? new AbortController() : null;
      translationAbort = controller;
      const timer = controller ? window.setTimeout(() => { try { controller.abort(); } catch (_) {} }, TRANSLATION_TIMEOUT_MS) : null;
      const url = new URL(translationContext.url, window.location.origin);
      batch.forEach((title) => url.searchParams.append("q", title.slice(0, 240)));
      url.searchParams.set("target", "ko");
      const finishKeys = () => batchKeys.forEach((key) => translationInFlight.delete(key));
      const requeue = (titles) => {
        if (epoch !== translationEpoch) return;
        const retry = [];
        titles.forEach((title) => {
          const key = translationKey(title);
          if (translationCache.has(key) || translationQueued.has(key) || translationInFlight.has(key)) return;
          const attempts = (translationAttempts.get(key) || 0) + 1;
          translationAttempts.set(key, attempts);
          if (attempts > TRANSLATION_RETRY_LIMIT) return;
          translationQueued.add(key);
          retry.push(String(title).slice(0, 240));
        });
        if (retry.length) translationQueue.push(...retry);
      };
      fetch(url.toString(), {
        credentials: "include",
        headers: { Accept: "application/json", Authorization: "Bearer " + translationContext.accessToken },
        signal: controller ? controller.signal : undefined
      }).then((response) => response.ok ? response.json() : null).then((payload) => {
        if (epoch !== translationEpoch) return;
        if (!payload) { finishKeys(); requeue(batch); return; }
        const items = Array.isArray(payload?.items) ? payload.items : [];
        let translatedAny = false;
        const budgetExhausted = [];
        items.forEach((item) => {
          if (!item?.source) return;
          const key = translationKey(item.source);
          if (item.translated && item.text) {
            translationCache.set(key, item.text);
            translationAttempts.delete(key);
            translatedAny = true;
          } else if (item.reason === "budget_exhausted") {
            budgetExhausted.push(String(item.source));
          } else {
            translationAttempts.set(key, TRANSLATION_RETRY_LIMIT + 1);
          }
        });
        finishKeys();
        if (!items.length) requeue(batch);
        if (budgetExhausted.length) requeue(budgetExhausted);
        if (translatedAny) applyTitleTranslations(translationRoot);
      }).catch(() => {
        if (epoch !== translationEpoch) return;
        finishKeys();
        requeue(batch);
      }).finally(() => {
        if (timer) window.clearTimeout(timer);
        if (translationAbort === controller) translationAbort = null;
        if (epoch !== translationEpoch) { translationDraining = false; return; }
        if (translationQueue.length) runBatch();
        else translationDraining = false;
      });
    };
    runBatch();
  };
  const requestTitleTranslations = (root, data, options = {}) => {
    if (root) translationRoot = root;
    applyTitleTranslations(translationRoot || root);
    if (!translationContext) return;
    const pending = collectPendingTitles(data, options.priorityTitles || []);
    if (pending.length) enqueueTranslationTitles(pending, { priority: options.priority === true });
    flushTitleTranslationQueue();
  };
  /* A clue the user pressed (spread focus panel) asks for its own title right
     away, in front of the background queue. */
  const ensureTitleTranslation = (root, trend) => {
    const original = String(trend?.topic || trend?.title || "").trim();
    if (!original || activeLocale() !== "ko" || !needsKoreanTitle(original)) return;
    const key = translationKey(original);
    if (translationCache.has(key)) { applyTitleTranslations(root); return; }
    if (root) translationRoot = root;
    if (!translationContext) return;
    enqueueTranslationTitles([original], { priority: true });
    flushTitleTranslationQueue();
  };
  const trendTitleMarkup = (trend, options = {}) => {
    const { ko, original, translated } = koreanTrendTitle(trend);
    const koreanFirst = activeLocale() === "ko" && translated;
    // data-ko-source marks the title for the background translation patch.
    const sourceAttr = ` data-ko-source="${esc(translationKey(original))}" data-ko-mode="line"`;
    if (!koreanFirst) return `<strong${options.strongClass ? ` class="${options.strongClass}"` : ""} title="${esc(original)}"${original && activeLocale() === "ko" ? sourceAttr : ""}>${esc(original)}</strong>`;
    return `<span class="ngi-trend-title-pair"><strong${options.strongClass ? ` class="${options.strongClass}"` : ""} title="${esc(original)}">${esc(ko)}</strong><em class="ngi-trend-original" lang="en" title="${esc(tr("원문 트렌드 제목"))}">${esc(original)}</em></span>`;
  };

  /* SNS platform classification for trend analysis. An explicit API field wins;
     otherwise the public source name/URL decides. Sources that are search/news
     aggregators (Google Trends, Hacker News, GDELT) are kept apart from SNS so a
     market's platform mix is never invented. */
  const SNS_PLATFORMS = [
    { id: "youtube", label: "YouTube", color: "#ff5f5f", short: "YT" },
    { id: "shorts", label: "Shorts", color: "#ff8a5c", short: "SH" },
    { id: "tiktok", label: "TikTok", color: "#4de1ff", short: "TT" },
    { id: "instagram", label: "Instagram", color: "#c77dff", short: "IG" },
    { id: "x", label: "X", color: "#9fb8ff", short: "X" },
    { id: "reddit", label: "Reddit", color: "#ff6b3d", short: "RD" },
    { id: "bluesky", label: "Bluesky", color: "#3b9bff", short: "BS" },
    { id: "mastodon", label: "Mastodon", color: "#9b7bff", short: "MA" },
    { id: "lemmy", label: "Lemmy", color: "#4fc58b", short: "LM" }
  ];
  const SEARCH_PLATFORM = { id: "search", label: tr("검색·뉴스"), color: "#7f9cbb", short: "WEB" };
  const SEARCH_SHOPPING_PLATFORM = { id: "search_shopping", label: tr("검색·쇼핑"), color: "#5fd0ff", short: "SHOP" };
  const platformById = (id) => SNS_PLATFORMS.find((platform) => platform.id === id) || SEARCH_PLATFORM;
  const classifyTrendPlatform = (trend) => {
    const declared = String(trend?.platform || trend?.source_platform || (Array.isArray(trend?.platforms) ? trend.platforms[0] : "") || "").trim().toLowerCase();
    const declaredMatch = SNS_PLATFORMS.find((platform) => platform.id === declared || platform.label.toLowerCase() === declared);
    /* KR 검색·쇼핑 source (Google Trends KR live search + NEXUS curated shopping
       keywords) is kept as its own non-SNS platform so the blog/video hand-off
       is visible without pretending it is a social network signal. */
    if (trend?.kr_search_shopping === true || String(trend?.source_category || "").trim() === "검색·쇼핑" || declared === "검색·쇼핑") {
      return SEARCH_SHOPPING_PLATFORM;
    }
    const haystack = [trend?.source_name, trend?.source, trend?.source_url, trend?.title, trend?.topic].filter(Boolean).join(" ").toLowerCase();
    const shortsHint = /shorts|short-form|숏폼|쇼츠/.test(haystack);
    if (/youtu\.?be/.test(haystack) || declaredMatch?.id === "youtube") return shortsHint ? platformById("shorts") : platformById("youtube");
    if (/tiktok/.test(haystack) || declaredMatch?.id === "tiktok") return platformById("tiktok");
    if (/instagram|insta\b|reels/.test(haystack) || declaredMatch?.id === "instagram") return platformById("instagram");
    if (/(^|[^a-z])x\.com|twitter|\bx trends\b|\bx\s*\/\s*trends\b/.test(haystack) || declaredMatch?.id === "x") return platformById("x");
    if (/reddit/.test(haystack) || declaredMatch?.id === "reddit") return platformById("reddit");
    if (/bluesky|bsky/.test(haystack) || declaredMatch?.id === "bluesky") return platformById("bluesky");
    if (/mastodon/.test(haystack) || declaredMatch?.id === "mastodon") return platformById("mastodon");
    if (/lemmy/.test(haystack) || declaredMatch?.id === "lemmy") return platformById("lemmy");
    if (declaredMatch) return declaredMatch;
    return SEARCH_PLATFORM;
  };
  const platformMix = (items) => {
    const stats = new Map();
    (Array.isArray(items) ? items : []).forEach((trend) => {
      const platform = classifyTrendPlatform(trend);
      const entry = stats.get(platform.id) || { platform, count: 0, observations: 0 };
      entry.count += 1;
      entry.observations += 1;
      stats.set(platform.id, entry);
    });
    return [...stats.values()].sort((a, b) => b.count - a.count || a.platform.label.localeCompare(b.platform.label));
  };
  /* ------------------------------------------------------- honest signal layer --
     A growth % is printed only when the provider exposes a measured metric series
     (for example YouTube public video views). Google Trends RSS approximate traffic,
     Hacker News points and the curated NEXUS fallback are observations, not measured
     time series, so their growth_pct is never shown as a rise. Those rows instead
     carry the observed facts: live capture, source rank and multi-market capture. */
  const VERIFIED_VELOCITY_LABEL = /(youtube public video views|naver datalab|search interest index|measured views|실측 조회수)/i;
  const hasVerifiedVelocityMetric = (trend) => {
    if (!trend || trend.velocity_pct === null || trend.velocity_pct === undefined) return false;
    if (!Number.isFinite(Number(trend.velocity_pct))) return false;
    if (trend.velocity_verified === true) return true;
    return VERIFIED_VELOCITY_LABEL.test(String(trend.source_score_label || ""));
  };
  /* Channel purpose: YouTube / TikTok / Instagram are short-form video signals;
     the KR 검색·쇼핑 source and blog-flagged rows are blog topics. Everything else
     (plain search / news feeds) is its own neutral capture channel. */
  const CHANNEL_PURPOSES = ["video", "blog", "search"];
  const channelPurposeOf = (trend) => {
    if (trend?.kr_search_shopping === true || trend?.blog_topic === true) return "blog";
    const platform = classifyTrendPlatform(trend);
    if (platform.id === "search_shopping") return "blog";
    if (["youtube", "shorts", "tiktok", "instagram"].includes(platform.id)) return "video";
    return "search";
  };
  const videoFormatLabel = (platform) => platform.id === "tiktok" ? tr("틱톡 숏폼")
    : platform.id === "instagram" ? tr("인스타 숏폼")
      : platform.id === "shorts" ? tr("영상 쇼츠") : tr("유튜브 숏폼");
  const studioFormatOf = (trend) => channelPurposeOf(trend) === "blog" ? "blog" : "video";
  const channelBadgeMarkup = (trend) => {
    const purpose = channelPurposeOf(trend);
    if (purpose === "blog") return `<span class="ngi-channel-badge is-blog ngi-blog-badge" data-channel-badge="blog">📝 ${esc(tr("블로그 글감"))}</span>`;
    if (purpose === "video") {
      const platform = classifyTrendPlatform(trend);
      return `<span class="ngi-channel-badge is-video" data-channel-badge="video" data-video-platform="${esc(platform.id)}">🎬 ${esc(videoFormatLabel(platform))}</span>`;
    }
    const communityPlatform = classifyTrendPlatform(trend);
    if (["reddit", "bluesky", "mastodon", "lemmy"].includes(communityPlatform.id)) {
      return `<span class="ngi-channel-badge is-community" data-channel-badge="community" data-video-platform="${esc(communityPlatform.id)}">💬 ${esc(tr("커뮤니티 SNS"))}</span>`;
    }
    return "";
  };
  /* 2026-12-21 first-screen tidy: each trend row/card keeps only three chips —
     source platform, category and one monetisation icon. The detailed opportunity
     and evidence text stays in the drill-down and the detail drawer. */
  const compactTrendChipsMarkup = (trend, platform) => {
    const category = shortsInterestCategoryLabel(trend?.content_category || "unclassified");
    const opp = opportunityOf(trend);
    const fitGlyph = opp.affiliate_fit && opp.shorts_fit ? "💰🎬" : opp.affiliate_fit ? "💰" : opp.shorts_fit ? "🎬" : "";
    const fitTitle = opp.affiliate_fit && opp.shorts_fit
      ? `${tr("블로그 제휴 비교·추천 글에 적합")} · ${tr("첫 2초 후킹 쇼츠에 적합")}`
      : opp.affiliate_fit ? tr("블로그 제휴 비교·추천 글에 적합") : opp.shorts_fit ? tr("첫 2초 후킹 쇼츠에 적합") : "";
    return `<span class="ngi-platform-badge" style="--platform-color:${platform.color}"><i aria-hidden="true"></i>${esc(platform.label)}</span>${category ? `<span class="ngi-trend-chip is-category" data-trend-category-chip>${esc(category)}</span>` : ""}${fitGlyph ? `<span class="ngi-trend-chip is-fit" data-opportunity-format="${esc(opp.recommended_format)}" title="${esc(fitTitle)}">${fitGlyph}</span>` : ""}`;
  };
  /* Collection source buckets for the "수집 현황 / 취합된 트렌드" panel. A row is
     counted once in the first bucket that matches, so a KR 검색·쇼핑 row is never
     double-counted as generic search news. */
  const SOURCE_BUCKET_DEFS = [
    { id: "youtube", label: "YouTube", purpose: "video", match: (trend) => ["youtube", "shorts"].includes(classifyTrendPlatform(trend).id) },
    { id: "tiktok", label: "TikTok", purpose: "video", match: (trend) => classifyTrendPlatform(trend).id === "tiktok" },
    { id: "instagram", label: "Instagram", purpose: "video", match: (trend) => classifyTrendPlatform(trend).id === "instagram" },
    { id: "x", label: "X", purpose: "video", match: (trend) => classifyTrendPlatform(trend).id === "x" },
    { id: "community", label: "커뮤니티 SNS", purpose: "search", match: (trend) => ["reddit", "bluesky", "mastodon", "lemmy"].includes(classifyTrendPlatform(trend).id) },
    { id: "search_shopping", label: "검색·쇼핑", purpose: "blog", match: (trend) => channelPurposeOf(trend) === "blog" },
    { id: "search_news", label: "검색·뉴스", purpose: "search", match: () => true }
  ];
  const sourceBucketDef = (trend) => SOURCE_BUCKET_DEFS.find((def) => def.match(trend)) || SOURCE_BUCKET_DEFS[SOURCE_BUCKET_DEFS.length - 1];
  const SOURCE_DEFAULT_NOTE = {
    youtube: "YouTube Data API 키 미설정 · 수집 0건",
    tiktok: "수집 소스 미연결",
    instagram: "수집 소스 미연결",
    x: "수집 소스 미연결",
    community: "Reddit · Bluesky · Mastodon · Lemmy 공개 피드",
    search_shopping: "KR Google Trends RSS · 쇼핑 트렌드 뉴스 · NEXUS 큐레이션",
    search_news: "Google Trends RSS · 공개 뉴스 피드"
  };
  const crossMarketCountOf = (trend, crossMarketList) => {
    const key = normalizeTopic(trend?.topic);
    const match = (Array.isArray(crossMarketList) ? crossMarketList : []).find((item) => normalizeTopic(item?.topic) === key);
    return match ? Math.max(0, Number(match.market_count) || (Array.isArray(match.regions) ? match.regions.length : 0)) : 0;
  };
  /* 2026-12-19 — creator-first ranking. Per-country Top 10 and the default lists put
     SNS/YouTube video signals, monetisable 제휴/쇼츠 keywords and viral phrases above
     plain politics/sports/news headlines. Ranking only reorders observed rows; it never
     invents a score, a view count or a signal. */
  const TREND_VIRAL_RE = /(챌린지|밈|반전|핫플|꿀팁|레시피|먹방|브이로그|루틴|리액션|쇼츠|숏폼|바이럴|신기한|놀라운|초간단|challenge|meme|memes|viral|shorts|reel|trend|fyp|tiktok|asmr|haul|ootd|리뷰|추천|비교|가성비|최저가|할인|특가|후기|순위|베스트|언박싱|꿀템|신제품|신상)/i;
  const TREND_NEWS_SPORTS_RE = /(대통령|탄핵|선거|총선|여론조사|경찰|수사|검찰|재판|화재|참사|지진|태풍|홍수|전쟁|테러|폭발|사고|속보|breaking|election|president|earthquake|tsunami|war|shooting|wildfire|축구|야구|농구|배구|골프|테니스|배드민턴|크리켓|리그|토트넘|프리미어리그|챔피언스리그|월드컵|올림픽|경기\s*결과|스코어카드|득점|결승골|우승|뉴캐슬|브렌트퍼드|브렌트포드|웨스트햄|첼시|리버풀|아스널|맨유|맨체스터|sports|football|soccer|baseball|basketball|cricket|tennis|premier league|champions league|world cup|olympics|match result)/i;
  const trendIsLowValueNews = (trend) => {
    if (!trend || typeof trend !== "object") return true;
    const category = String(trend.category || "").trim().toLowerCase();
    const revenueKey = String(trend.revenue_category || "").trim().toLowerCase();
    const revenueLabel = String(trend.revenue_category_label || "");
    const topic = String(trend.topic || trend.title || "");
    if (trend.revenue_excluded === true) return true;
    if (["news", "politics", "sports"].includes(category) || ["news", "politics", "sports"].includes(revenueKey)) return true;
    if (/(시사|뉴스|정치|스포츠)/.test(revenueLabel)) return true;
    return TREND_NEWS_SPORTS_RE.test(topic);
  };
  const trendPriorityScore = (trend, crossMarketList = []) => {
    if (!trend || typeof trend !== "object") return -1000;
    const opp = opportunityOf(trend);
    const purpose = channelPurposeOf(trend);
    const platform = classifyTrendPlatform(trend);
    const topic = String(trend.topic || trend.title || "");
    let score = 0;
    if (trendIsLowValueNews(trend)) score -= 120;
    if (purpose === "video") score += 46;
    if (["youtube", "shorts", "tiktok", "instagram"].includes(platform.id)) score += 18;
    if (["reddit", "bluesky", "mastodon", "lemmy"].includes(platform.id)) score += 40;
    if (purpose === "blog") score += 14;
    if (opp.affiliate_fit) score += 34;
    if (opp.shorts_fit) score += 34;
    if (opp.affiliate_fit && opp.shorts_fit) score += 10;
    if (TREND_VIRAL_RE.test(topic)) score += 22;
    if (trend.kr_search_shopping === true) score += 8;
    score += Math.min(18, Math.max(0, Number(trend.source_score) || 0) / 6);
    const rank = Number(trend.source_rank);
    if (Number.isFinite(rank) && rank > 0) score += Math.max(0, 12 - rank);
    const velocity = Number(trend.velocity_pct);
    if (Number.isFinite(velocity)) score += Math.max(-10, Math.min(20, velocity / 10));
    score += Math.min(20, crossMarketCountOf(trend, crossMarketList) * 5);
    return score;
  };
  const factTagsMarkup = (trend, crossMarketList, extra = {}) => {
    const tags = [];
    const sharedMarkets = Math.max(crossMarketCountOf(trend, crossMarketList), Number(extra.marketCount) || 0);
    if (sharedMarkets >= 2) tags.push(`<span class="ngi-fact-tag is-shared" data-fact-tag="shared">${esc(`${sharedMarkets}${tr("개국 동시 포착")}`)}</span>`);
    const rank = Number(trend?.source_rank);
    const region = String(trend?.country_code || trend?.region || "").toUpperCase();
    if (Number.isFinite(rank) && rank > 0) tags.push(`<span class="ngi-fact-tag is-rank" data-fact-tag="rank">${esc(`${region || tr("전체")} ${rank}${tr("위")}`)}</span>`);
    if (trend?.curated_fallback) tags.push(`<span class="ngi-fact-tag is-fallback" data-fact-tag="fallback">${esc(tr("큐레이션 폴백"))}</span>`);
    else if (isFreshSignal(trend)) tags.push(`<span class="ngi-fact-tag is-live" data-fact-tag="live">${esc(tr("실시간 포착"))}</span>`);
    if (trend?.velocity_unverified === true) tags.push(`<span class="ngi-fact-tag is-metric" data-fact-tag="metric" title="${esc(tr("실측 시계열 API(조회수·검색량) 미연동 · 상승률을 표시하지 않습니다"))}">${esc(tr("실측 API 미연동"))}</span>`);
    return tags.join("");
  };
  const dominantPlatformByTopic = (items) => {
    const tally = new Map();
    (Array.isArray(items) ? items : []).forEach((trend) => {
      const key = normalizeTopic(trend?.topic);
      if (!key) return;
      const platform = classifyTrendPlatform(trend);
      const entry = tally.get(key) || new Map();
      entry.set(platform.id, (entry.get(platform.id) || 0) + 1);
      tally.set(key, entry);
    });
    const result = {};
    tally.forEach((entry, key) => {
      const [id] = [...entry.entries()].sort((a, b) => b[1] - a[1])[0];
      result[key] = platformById(id);
    });
    return result;
  };
  /* One SNS trend focus: which market observed it first, which markets carry it
     and how fast it is climbing. Only observed signals are used. */
  const buildTopicFocus = (items) => {
    const groups = new Map();
    (Array.isArray(items) ? items : []).forEach((trend) => {
      const key = normalizeTopic(trend?.topic);
      if (!key) return;
      const entry = groups.get(key) || { key, topic: String(trend.topic || "").trim(), platforms: new Map(), purposes: new Map(), markets: new Map() };
      const platform = classifyTrendPlatform(trend);
      entry.platforms.set(platform.id, (entry.platforms.get(platform.id) || 0) + 1);
      const purpose = channelPurposeOf(trend);
      entry.purposes.set(purpose, (entry.purposes.get(purpose) || 0) + 1);
      const code = String(trend.country_code || "").toUpperCase();
      if (code) {
        const previous = entityMapGet(entry.markets, code);
        const observedAt = Date.parse(trend.observed_at || trend.observedAt || "") || Number.POSITIVE_INFINITY;
        const velocity = Number(trend.velocity_pct);
        entry.markets.set(code, {
          code,
          observedAt: Math.min(previous?.observedAt ?? Number.POSITIVE_INFINITY, observedAt),
          score: Math.max(previous?.score ?? 0, Number(trend.source_score) || 0),
          velocity: Number.isFinite(velocity) ? (previous && Number.isFinite(previous.velocity) ? Math.max(previous.velocity, velocity) : velocity) : (previous?.velocity ?? null),
          source: trend.source_name || trend.source || "",
          platform
        });
      }
      groups.set(key, entry);
    });
    return [...groups.values()].map((entry) => {
      const [platformId] = [...entry.platforms.entries()].sort((a, b) => b[1] - a[1])[0] || ["search"];
      const [purpose] = [...entry.purposes.entries()].sort((a, b) => b[1] - a[1])[0] || ["search"];
      const markets = [...entry.markets.values()].sort((a, b) => (a.observedAt - b.observedAt) || (b.score - a.score));
      const origin = markets[0] || null;
      const destinations = markets.slice(1).sort((a, b) => (Number(b.velocity ?? -Infinity) - Number(a.velocity ?? -Infinity)) || (b.score - a.score));
      const growth = markets.reduce((best, market) => Number.isFinite(market.velocity) && (best === null || market.velocity > best) ? market.velocity : best, null);
      return { key: entry.key, topic: entry.topic, purpose, platform: platformById(platformId), origin, destinations, markets, growth, marketCount: markets.length };
    }).sort((a, b) => b.marketCount - a.marketCount || (Number(b.growth ?? -Infinity) - Number(a.growth ?? -Infinity)));
  };
  const entityMapGet = (map, key) => (map && typeof map.get === "function" ? map.get(key) : undefined);
  let activeTopicKey = "";
  let lastTopicFocus = [];
  let lastPinBoxes = [];
  /* Primary market of a 확산 트렌드 topic: its origin, otherwise the first market
     observed with it. Uppercased ISO-3166 alpha-2, or "" when no market exists. */
  const topicPrimaryCountryCode = (topic) => {
    const raw = topic?.origin?.code || topic?.markets?.[0]?.code || topic?.destinations?.[0]?.code || "";
    const code = String(raw).trim().toUpperCase();
    return /^[A-Z]{2}$/.test(code) ? code : "";
  };
  /* A topic chip is also a location request: turn the map to the topic's primary
     country (flat map center/zoom or globe rotation with auto-rotation stopped) and
     open that market's right-hand analysis panel through the existing country
     selection path. */
  const focusTopicCountry = (root, code) => {
    const globeMode = mapProjection() === "globe";
    const globeHandle = root.querySelector("[data-globe-map]")?.__nexusGlobeHandle;
    const flatHandle = root.querySelector("[data-dot-map]")?.__nexusMapHandle;
    if (globeMode) {
      globeHandle?.stopAutoRotate?.();
      syncGlobeAutoRotateButton(root, false);
      globeHandle?.select?.(code);
    }
    if (typeof root.__nexusSelectCountry === "function") root.__nexusSelectCountry(code);
    else root.querySelector(`.ngi-world-map [data-map-country="${code}"]`)?.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
    /* Opening the panel repaints the live map via select(), which resets the flat
       map's zoom goal, so the flat-map focus is applied after the panel opens. */
    if (!globeMode) flatHandle?.focus?.(code);
  };
  const applyTopicFocus = (root, topicKey) => {
    activeTopicKey = String(topicKey || "");
    root.querySelectorAll("[data-topic-focus]").forEach((chip) => {
      const active = String(chip.dataset.topicFocus || "") === activeTopicKey;
      chip.classList.toggle("is-active", active);
      chip.setAttribute("aria-selected", active ? "true" : "false");
    });
    const layer = root.querySelector("[data-topic-labels]");
    if (layer) {
      layer.innerHTML = topicLabelsMarkup(lastTopicFocus, activeTopicKey, lastPinBoxes);
      if (typeof window !== "undefined") {
        window.requestAnimationFrame(() => layoutMapOverlays(root));
        window.setTimeout(() => layoutMapOverlays(root), 140);
      }
    }
    root.querySelector("[data-dot-map]")?.__nexusMapHandle?.setTopic?.(activeTopicKey);
    root.querySelector("[data-globe-map]")?.__nexusGlobeHandle?.setTopic?.(activeTopicKey);
    /* 전체 (empty key) only clears the topic filter and keeps the current view. */
    if (!activeTopicKey) return;
    const topic = lastTopicFocus.find((item) => item.key === activeTopicKey) || null;
    const code = topicPrimaryCountryCode(topic);
    if (code) focusTopicCountry(root, code);
  };
  const shortTopic = (topic, limit = 22) => {
    const text = String(topic || "").trim();
    return [...text].length > limit ? [...text].slice(0, limit - 1).join("") + "…" : text;
  };
  /* A measured 0% is not a rise: growth badges print a figure only when a
     comparable observation actually moved, otherwise the caller shows why. */
  const isMeaningfulGrowth = (value) => Number.isFinite(Number(value)) && Math.abs(Number(value)) >= 0.5;
  /* A growth figure is only printed when a comparable observation actually moved
     the trend; a measured 0% is replaced by the observed signal score, so the chip
     never claims "▲ 0%" as if it were a rise. */
  const topicScoreOf = (topic) => {
    const values = (topic.markets || topic.destinations || []).map((market) => Number(market.score)).filter((value) => Number.isFinite(value) && value > 0);
    if (values.length) return Math.max(...values);
    return Number.isFinite(Number(topic.score)) && Number(topic.score) > 0 ? Number(topic.score) : null;
  };
  const topicGrowthMarkup = (topic, className) => {
    /* Only a verified measured-series change is shown as a %; otherwise the chip
       states the observed fact — how many markets captured the topic together. */
    const growth = Number(topic.growth);
    if (Number.isFinite(growth) && Math.abs(growth) >= 0.5) {
      return `<b class="${className} ngi-topic-growth ${growth >= 0 ? "is-up" : "is-down"}" title="${esc(tr("실측 시계열 변화율"))}">${growth >= 0 ? "▲" : "▼"} ${Math.round(Math.abs(growth))}%</b>`;
    }
    if (Number(topic.marketCount) >= 2) {
      return `<b class="${className} ngi-topic-signal ngi-topic-shared" title="${esc(tr("같은 주제가 여러 국가에서 동시에 포착됨"))}">${esc(`${topic.marketCount}${tr("개국 동시 포착")}`)}</b>`;
    }
    const score = topicScoreOf(topic);
    if (score !== null) return `<b class="${className} ngi-topic-signal" title="${esc(tr("관측 신호 점수 · 상승률 비교 이력 없음"))}">◈ ${Math.round(score)}</b>`;
    return `<b class="${className} ngi-topic-signal" title="${esc(tr("관측 시장 수"))}">${esc(countLabel(topic.marketCount, "개국"))}</b>`;
  };
  const topicChipsMarkup = (topics, activeKey) => {
    if (!topics.length) return "";
    const all = `<button type="button" class="ngi-topic-chip ${!activeKey ? "is-active" : ""}" data-topic-focus="" role="tab" aria-selected="${!activeKey}"><span>${esc(tr("전체"))}</span></button>`;
    /* Channel-diverse pick: the strongest topic first, then at least one short-form
       video topic and one blog topic when the data carries them, so short-form
       (YouTube / TikTok / Instagram) never disappears under blog keywords. */
    const ordered = [];
    const push = (topic) => { if (topic && !ordered.includes(topic)) ordered.push(topic); };
    push(topics[0]);
    ["video", "blog"].forEach((purpose) => {
      if (!ordered.some((topic) => topic.purpose === purpose)) push(topics.find((topic) => topic.purpose === purpose));
    });
    topics.forEach((topic) => { if (ordered.length < 4) push(topic); });
    const chips = ordered.slice(0, 4).map((topic, index) => {
      const active = topic.key === activeKey;
      const title = koreanTrendTitle(topic);
      const koFirst = activeLocale() === "ko" && title.translated;
      const primary = koFirst ? title.ko : title.original;
      const secondary = koFirst ? title.original : "";
      const titleAttr = [title.original, title.translated ? title.ko : "", topic.platform.label, topic.purpose === "video" ? videoFormatLabel(topic.platform) : topic.purpose === "blog" ? tr("블로그 글감") : "", countLabel(topic.marketCount, "개국")].filter(Boolean).join(" · ");
      const purposeBadge = topic.purpose === "video"
        ? `<span class="ngi-channel-badge is-video" data-channel-badge="video">🎬 ${esc(videoFormatLabel(topic.platform))}</span>`
        : topic.purpose === "blog" ? `<span class="ngi-channel-badge is-blog" data-channel-badge="blog">📝 ${esc(tr("블로그 글감"))}</span>` : "";
      return `<button type="button" class="ngi-topic-chip ${active ? "is-active" : ""}" data-topic-focus="${esc(topic.key)}" data-channel-purpose="${esc(topic.purpose || "search")}" role="tab" aria-selected="${active}" title="${esc(titleAttr)}">
        <i class="ngi-topic-rank">${index + 1}</i>
        <span class="ngi-topic-name" data-ko-source="${esc(translationKey(topic.topic))}" data-ko-mode="replace">${esc(shortTopic(primary, 20))}</span>
        ${secondary ? `<em class="ngi-topic-original" lang="en">${esc(shortTopic(secondary, 18))}</em>` : ""}
        <span class="ngi-platform-badge" style="--platform-color:${topic.platform.color}"><i aria-hidden="true"></i>${esc(topic.platform.label)}</span>
        ${purposeBadge}
        ${topicGrowthMarkup(topic, "")}
      </button>`;
    }).join("");
    return `<div class="ngi-topic-focus" role="tablist" aria-label="${esc(tr("SNS 트렌드 확산 필터"))}"><span class="ngi-topic-focus-label">${esc(tr("확산 트렌드"))}</span>${all}${chips}</div>`;
  };
  /* ------------------------------------------------- 평면 / 지구본 toggle ---
     The flat map stays the default; the choice is remembered on this device. */
  const MAP_PROJECTION_KEY = "nexus-map-projection";
  const mapProjection = () => {
    try { return window.localStorage?.getItem(MAP_PROJECTION_KEY) === "globe" ? "globe" : "flat"; } catch (_) { return "flat"; }
  };
  const applyMapProjection = (scope, next) => {
    if (next) { try { window.localStorage?.setItem(MAP_PROJECTION_KEY, next); } catch (_) {} }
    const mode = next || mapProjection();
    const globe = mode === "globe";
    scope?.querySelectorAll?.(".ngi-map-frame").forEach((frame) => frame.classList.toggle("is-globe", globe));
    scope?.querySelectorAll?.("[data-map-projection]").forEach((button) => button.setAttribute("aria-pressed", String(button.dataset.mapProjection === mode)));
    const globeCanvas = scope?.querySelector?.("[data-globe-map]");
    globeCanvas?.__nexusGlobeHandle?.setActive?.(globe);
    const autoOn = globeCanvas?.__nexusGlobeHandle?.getState?.().autoRotate !== false;
    scope?.querySelectorAll?.("[data-globe-autorotate]").forEach((button) => button.setAttribute("aria-pressed", String(autoOn)));
    return mode;
  };
  const syncGlobeAutoRotateButton = (scope, on) => {
    scope?.querySelectorAll?.("[data-globe-autorotate]").forEach((button) => button.setAttribute("aria-pressed", String(on !== false)));
  };
  /* --------------------------------------------------------- map anchoring ---
     A market pin must sit on its own country silhouette. The country outlines were
     projected when the dataset was built (a different scale and vertical offset
     than a plain equirectangular fit), so a lat/lon → x/y conversion drifted north
     and east of the drawn land — "US" over the Pacific, "EG" over the Sahara edge.
     The anchor below is read from the silhouette itself: the interior centroid of
     the country's largest ring (mainland), which is inside the shape by
     construction. Lat/lon is only the fallback when no outline exists. */
  const countryAnchorCache = new Map();
  const latLonPoint = (code) => {
    const raw = NEXUS_MARKET_COORDINATES[String(code || "").toUpperCase()];
    return raw ? [20 + (raw[0] + 180) / 360 * 960, 18 + (90 - raw[1]) / 180 * 464] : null;
  };
  const outlineAnchorOf = (code) => {
    const key = String(code || "").toUpperCase();
    const country = NEXUS_WORLD_COUNTRIES.find((item) => String(item.code || "").toUpperCase() === key);
    const lib = typeof window !== "undefined" ? window.NEXUS_COMMAND_MAP : null;
    if (!country?.d || !lib?.parsePathRings || !lib?.pointInRing) return null;
    let rings = [];
    try { rings = lib.parsePathRings(country.d); } catch (_) { return null; }
    let best = null;
    rings.forEach((ring) => {
      let area = 0;
      for (let i = 0, j = ring.length - 1; i < ring.length; j = i, i += 1) area += ring[j][0] * ring[i][1] - ring[i][0] * ring[j][1];
      area = Math.abs(area / 2);
      if (!best || area > best.area) best = { ring, area };
    });
    if (!best || best.area <= 0.02) return null;
    const xs = best.ring.map((point) => point[0]), ys = best.ring.map((point) => point[1]);
    const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
    const interior = [];
    const sample = (step) => {
      for (let y = minY + step / 2; y < maxY; y += step) {
        for (let x = minX + step / 2; x < maxX; x += step) {
          if (lib.pointInRing(x, y, best.ring)) interior.push([x, y]);
        }
      }
    };
    sample(Math.max(0.15, Math.min(3, Math.min(maxX - minX, maxY - minY) / 14)));
    if (!interior.length) sample(0.08);
    if (interior.length) {
      // The medoid (interior sample closest to the average) stays inside even for
      // concave outlines such as Norway or Vietnam, where a plain centroid can fall
      // into a neighbouring country.
      const meanX = interior.reduce((sum, point) => sum + point[0], 0) / interior.length;
      const meanY = interior.reduce((sum, point) => sum + point[1], 0) / interior.length;
      let best2 = interior[0], bestDistance = Infinity;
      interior.forEach((point) => {
        const distance = Math.hypot(point[0] - meanX, point[1] - meanY);
        if (distance < bestDistance) { bestDistance = distance; best2 = point; }
      });
      return { x: best2[0], y: best2[1] };
    }
    if (best.area > 20) return { x: (minX + maxX) / 2, y: (minY + maxY) / 2 };
    // Tiny islands: the vertex centroid is inside.
    return {
      x: best.ring.reduce((sum, point) => sum + point[0], 0) / best.ring.length,
      y: best.ring.reduce((sum, point) => sum + point[1], 0) / best.ring.length
    };
  };
  /* Cities/territories without their own outline in the dataset (Hong Kong,
     Singapore, Taiwan) inherit the projection correction measured on the nearest
     markets that do have one, instead of the raw equirectangular fit. */
  let outlineDeltaTable = null;
  const localProjectionDelta = (code) => {
    if (!outlineDeltaTable) {
      outlineDeltaTable = [];
      Object.keys(NEXUS_MARKET_COORDINATES).forEach((marketCode) => {
        const anchor = outlineAnchorOf(marketCode);
        const base = latLonPoint(marketCode);
        if (!anchor || !base) return;
        outlineDeltaTable.push({ code: marketCode, lon: NEXUS_MARKET_COORDINATES[marketCode][0], lat: NEXUS_MARKET_COORDINATES[marketCode][1], dx: anchor.x - base[0], dy: anchor.y - base[1] });
      });
    }
    const raw = NEXUS_MARKET_COORDINATES[code];
    if (!raw || outlineDeltaTable.length === 0) return [0, 0];
    const neighbours = outlineDeltaTable
      .filter((entry) => entry.code !== code)
      .map((entry) => ({ entry, distance: Math.hypot(entry.lon - raw[0], entry.lat - raw[1]) }))
      .sort((a, b) => a.distance - b.distance)
      .slice(0, 4);
    if (!neighbours.length) return [0, 0];
    const total = neighbours.reduce((sum, item) => sum + 1 / Math.max(1, item.distance), 0);
    return [
      neighbours.reduce((sum, item) => sum + item.entry.dx / Math.max(1, item.distance), 0) / total,
      neighbours.reduce((sum, item) => sum + item.entry.dy / Math.max(1, item.distance), 0) / total
    ];
  };
  const outlineAnchor = (code) => {
    const key = String(code || "").toUpperCase();
    if (countryAnchorCache.has(key)) return countryAnchorCache.get(key);
    let anchor = outlineAnchorOf(key);
    if (!anchor) {
      const base = latLonPoint(key);
      if (base) {
        const [dx, dy] = localProjectionDelta(key);
        anchor = { x: base[0] + dx, y: base[1] + dy };
      }
    }
    countryAnchorCache.set(key, anchor);
    return anchor;
  };
  const coordinateOf = (code) => {
    const key = String(code || "").toUpperCase();
    const anchor = outlineAnchor(key);
    return anchor ? [anchor.x, anchor.y] : null;
  };
  /* One placement pass for the origin/spread pills. It returns the boxes as well as
     the markup so the callout cards can avoid them (the Europe/Middle-East cluster
     is where a card used to land on top of a pill and hide the pins). */
  const topicLabelPlacements = (topics, activeKey, reservedBoxes = []) => {
    const focus = topics.find((topic) => topic.key === activeKey) || topics[0];
    if (!focus || !focus.origin) return { focus: null, placements: [] };
    const title = koreanTrendTitle(focus);
    const koFirst = activeLocale() === "ko" && title.translated;
    const topicText = shortTopic(koFirst ? title.ko : title.original, 12);
    const markets = [{ market: focus.origin, role: "origin", code: focus.origin.code }];
    focus.destinations.slice(0, 2).forEach((destination) => markets.push({ market: destination, role: "destination", code: destination.code }));
    const boxesOverlap = (a, b) => a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y;
    const occupied = Array.isArray(reservedBoxes) ? reservedBoxes.slice() : [];
    const placements = [];
    markets.forEach(({ market, role, code }) => {
      const point = coordinateOf(code);
      if (!point) return;
      const width = Math.min(200, 60 + topicText.length * 6.5);
      const height = 22;
      // Try above, below, right and left of the hub; the first candidate that does
      // not cover a pin, a country code label or another pill wins. Origin and
      // destination pills therefore never print on top of a market.
      const gap = 16;
      const candidates = role === "origin"
        ? [[point[0] - width / 2, point[1] - gap - height], [point[0] + gap, point[1] - height - 8], [point[0] - width - gap, point[1] - height - 8],
           [point[0] - width / 2, point[1] + gap], [point[0] + gap, point[1] + 6], [point[0] - width - gap, point[1] + 6]]
        : [[point[0] - width / 2, point[1] + gap], [point[0] - width / 2, point[1] - gap - height], [point[0] + gap, point[1] + 4],
           [point[0] - width - gap, point[1] + 4], [point[0] + gap, point[1] - height - 4], [point[0] - width - gap, point[1] - height - 4]];
      const fits = (candidate) => {
        const box = { x: candidate[0], y: candidate[1], w: width, h: height };
        if (box.x < 4 || box.y < 4 || box.x + box.w > 996 || box.y + box.h > 496) return null;
        return occupied.some((other) => boxesOverlap(box, other)) ? null : box;
      };
      let box = null;
      for (let index = 0; index < candidates.length && !box; index += 1) box = fits(candidates[index]);
      if (!box) {
        // No clear spot: choose the candidate with the fewest collisions so the pill
        // still points at its market instead of disappearing.
        let best = null;
        candidates.forEach((candidate) => {
          const candidateBox = { x: candidate[0], y: candidate[1], w: width, h: height };
          const collisions = occupied.filter((other) => boxesOverlap(candidateBox, other)).length;
          if (!best || collisions < best.collisions) best = { box: candidateBox, collisions };
        });
        box = best ? best.box : { x: point[0], y: point[1], w: width, h: height };
      }
      occupied.push(box);
      placements.push({
        market, role, code, topicText, point, box,
        left: Math.min(96, Math.max(1, box.x / 10)),
        top: Math.min(92, Math.max(1, box.y / 5)),
        title, koFirst
      });
    });
    return { focus, placements };
  };
  const topicLabelsMarkupFromLayout = ({ focus, placements }) => {
    if (!focus) return "";
    return placements.map(({ role, code, topicText, left, top, title, market }) => {
      const velocity = Number(market.velocity);
      const growth = Number.isFinite(velocity) && Math.abs(velocity) >= 0.5 ? `${velocity >= 0 ? "+" : ""}${velocity.toFixed(0)}%` : "";
      const score = Number(market.score);
      const badge = growth ? growth : (Number.isFinite(score) && score > 0 ? `◈${Math.round(score)}` : "");
      const direction = role === "origin" ? `${tr("발원")} → ${tr("확산")}` : `${tr("발원")} → ${tr("확산 도착")}`;
      const titleAttr = [direction, title.original, title.translated ? title.ko : "", focus.platform.label, growth ? `${tr("상승률")} ${growth}` : (badge ? `${tr("관측 신호 점수")} ${badge.replace("◈", "")}` : "")].filter(Boolean).join(" · ");
      // Compact pill badge: role arrow + market pin + market code + growth (or the
      // observed signal score) + topic. No flag emoji: on systems without flag
      // glyphs it renders as the two ISO letters and duplicated the code ("CO CO").
      return `<button type="button" class="ngi-topic-label is-${role}" data-topic-market="${esc(code)}" data-map-country="${esc(code)}" aria-label="${esc(`${market.name || code} · ${tr("시장 분석 보기")}`)}" style="left:${left.toFixed(1)}%;top:${top.toFixed(1)}%" title="${esc(titleAttr)}">
        <span class="ngi-topic-label-role" aria-hidden="true">${role === "origin" ? "◉" : "↗"}</span>
        <span class="ngi-topic-label-pin" aria-hidden="true"></span>
        <strong>${esc(localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === String(code).toUpperCase())) || market.name || code)}</strong>${badge ? `<b${growth ? "" : " class=\"is-score\""}>${esc(badge)}</b>` : ""}
        <span class="ngi-topic-label-topic" data-ko-source="${esc(translationKey(focus.topic))}" data-ko-mode="replace">${esc(topicText)}</span>
      </button>`;
    }).join("");
  };
  const topicLabelsMarkup = (topics, activeKey, reservedBoxes) => topicLabelsMarkupFromLayout(topicLabelPlacements(topics, activeKey, reservedBoxes));
  /* Post-render overlay layout, measured in real pixels.
     Pills are HTML (their size does not scale with the map) and cards are SVG, so
     the only reliable placement is to measure both after paint: place the pills
     around their hubs, then move each card to a free offset. Nothing is hidden —
     a label that cannot find a free spot stays at its least-colliding offset. */
  /* Wide desktop (>=1181px): the 2:1 map frame always spans the full width of
     the left map column (same width as the filter / 확산 트렌드 rows), so the map
     is the hero and no dark bars sit on either side of it. 2026-12-20 user
     feedback: "여전히 지도가 작아. 확산 트렌드 있는 곳까지 키워" — the frame width
     is no longer shrunk to keep the whole card inside the first screen; the map
     column simply scrolls if it is taller than the viewport.
     The wide right rail (Top Markets / market detail) is still capped to the
     viewport height so it scrolls inside its own panel instead of stretching the
     page. Cleared on narrow screens and the maximized map overlay. */
  const fitMapCardToViewport = (root) => {
    if (typeof window === "undefined") return;
    const card = root?.querySelector?.(".ngi-market-map");
    const frame = root?.querySelector?.(".ngi-map-frame");
    const side = root?.querySelector?.(".ngi-map-side");
    if (!card || !frame) return;
    frame.style.removeProperty("--ngi-map-fit-width");
    if (side) side.style.removeProperty("--ngi-side-max-height");
    if (!side) return;
    if (window.innerWidth < 1181 || card.classList.contains("is-map-expanded")) return;
    const sideRect = side.getBoundingClientRect();
    const sideOverflow = sideRect.bottom - window.innerHeight;
    if (sideOverflow > 1) {
      const capped = Math.max(240, Math.floor(sideRect.height - sideOverflow - 2));
      side.style.setProperty("--ngi-side-max-height", `${capped}px`);
    }
  };
  const layoutMapOverlays = (root) => {
    fitMapCardToViewport(root);
    const stage = root?.querySelector?.(".ngi-map-stage");
    if (!stage) return;
    const stageRect = stage.getBoundingClientRect();
    if (!stageRect.width || !stageRect.height) return;
    const scale = stageRect.width / 1000;
    const scaleY = stageRect.height / 500;
    const rectOf = (node) => {
      const r = node.getBoundingClientRect();
      return { x: r.left - stageRect.left, y: r.top - stageRect.top, w: r.width, h: r.height };
    };
    const overlaps = (a, b, pad = 3) => a.x + pad < b.x + b.w && a.x + a.w - pad > b.x && a.y + pad < b.y + b.h && a.y + a.h - pad > b.y;
    // The pin box includes its code label, so a pill or card never covers "FI" either.
    // Measure only the dot and the code text: the decorative pulse circle animates
    // its radius continuously, so a group bbox would make collision tests wobble.
    const dots = [...root.querySelectorAll(".ngi-map-point")].map((node) => {
      const dot = node.querySelector(".ngi-map-dot") || node;
      const text = node.querySelector("text");
      const parts = [dot, text].filter(Boolean).map(rectOf);
      let box = rectOf(node);
      if (parts.length) {
        const x = Math.min(...parts.map((part) => part.x));
        const y = Math.min(...parts.map((part) => part.y));
        const right = Math.max(...parts.map((part) => part.x + part.w));
        const bottom = Math.max(...parts.map((part) => part.y + part.h));
        box = { x, y, w: right - x, h: bottom - y };
      }
      return { code: node.dataset.mapCountry || "", box, dotBox: rectOf(dot) };
    });
    const pillBoxes = [];
    root.querySelectorAll(".ngi-topic-label").forEach((pill) => {
      const code = pill.dataset.topicMarket || "";
      const owner = dots.find((dot) => dot.code === code);
      if (!owner) return;
      /* Avoid the complete pin box (hub dot + code label) of EVERY market —
         including this pill's own market — so a pill never lands on "US"/"DK".
         Rings move further out until a free seat is found (the Europe cluster
         needs the 2nd–4th ring); the compass order follows the pill role. */
      const gap = 6;
      const isOrigin = pill.classList.contains("is-origin");
      const ownerBox = owner.box && owner.box.w ? owner.box : owner.dotBox;
      const ow = ownerBox.w, oh = ownerBox.h;
      const oLeft = ownerBox.x, oRight = ownerBox.x + ow;
      const oTop = ownerBox.y, oBottom = ownerBox.y + oh;
      const oCx = oLeft + ow / 2, oCy = oTop + oh / 2;
      const place = (w, h) => {
        const stepX = Math.round(w * 0.5) + gap;
        const stepY = h + gap;
        const compass = {
          N: (ring) => [oCx - w / 2, oTop - gap - h - stepY * ring],
          S: (ring) => [oCx - w / 2, oBottom + gap + stepY * ring],
          E: (ring) => [oRight + gap + stepX * ring, oCy - h / 2],
          W: (ring) => [oLeft - gap - w - stepX * ring, oCy - h / 2],
          NE: (ring) => [oRight + gap + stepX * ring, oTop - gap - h - stepY * ring],
          NW: (ring) => [oLeft - gap - w - stepX * ring, oTop - gap - h - stepY * ring],
          SE: (ring) => [oRight + gap + stepX * ring, oBottom + gap + stepY * ring],
          SW: (ring) => [oLeft - gap - w - stepX * ring, oBottom + gap + stepY * ring]
        };
        const order = isOrigin
          ? ["N", "NE", "NW", "E", "W", "S", "SE", "SW"]
          : ["S", "SE", "SW", "E", "W", "N", "NE", "NW"];
        const candidates = [];
        for (let ring = 0; ring < 6; ring += 1) order.forEach((dir) => candidates.push(compass[dir](ring)));
        const overlapsAnyPin = (box) => dots.some((dot) => overlaps(box, dot.box, 0));
        for (let index = 0; index < candidates.length; index += 1) {
          const box = { x: candidates[index][0], y: candidates[index][1], w, h };
          if (box.x < 2 || box.y < 2 || box.x + box.w > stageRect.width - 2 || box.y + box.h > stageRect.height - 2) continue;
          if (pillBoxes.some((other) => overlaps(box, other, 2))) continue;
          if (overlapsAnyPin(box)) continue;
          return box;
        }
        // No completely free seat: pick the in-bounds candidate with the fewest
        // collisions instead of snapping back onto the hub.
        let best = null;
        candidates.forEach((candidate) => {
          const box = { x: candidate[0], y: candidate[1], w, h };
          if (box.x < 2 || box.y < 2 || box.x + box.w > stageRect.width - 2 || box.y + box.h > stageRect.height - 2) return;
          const collisions = (overlapsAnyPin(box) ? 1 : 0)
            + pillBoxes.filter((other) => overlaps(box, other, 2)).length;
          if (!best || collisions < best.collisions) best = { box, collisions };
        });
        return best ? best.box : { x: oCx - w / 2, y: oTop - gap - h, w, h };
      };
      // Nearest position first; the compact variant only frees width, never moves the
      // pill away from its hub. On narrower maps (laptop widths) the compact pill is
      // used from the start: a 160px pill would cover half a dense continent cluster.
      if (stageRect.width < 860) pill.classList.add("is-compact");
      const pillSize = () => {
        const r = pill.getBoundingClientRect();
        // +2px safety margin: offsetWidth rounds down and font metrics can shift a
        // sub-pixel after the webfont settles.
        return { w: Math.ceil((r.width || pill.offsetWidth || 140)) + 2, h: Math.ceil((r.height || pill.offsetHeight || 20)) + 2 };
      };
      let size = pillSize();
      let chosen = place(size.w, size.h);
      if (!chosen || overlaps(chosen, ownerBox, 1) || dots.some((dot) => overlaps(chosen, dot.box, 0))) {
        // Dense cluster: drop the topic word and try the narrower pill.
        pill.classList.add("is-compact");
        size = pillSize();
        chosen = place(size.w, size.h) || chosen;
      }
      pill.style.left = `${chosen.x.toFixed(1)}px`;
      pill.style.top = `${chosen.y.toFixed(1)}px`;
      pillBoxes.push(chosen);
    });
    // Cards: keep them off the pills and off every pin. Offsets are rewritten in
    // view units on the card's own group, so the leader line follows.
    const pillViewBoxes = pillBoxes.map((box) => ({ x: box.x / scale, y: box.y / scaleY, w: box.w / scale, h: box.h / scaleY }));
    const pinViewBoxes = dots.map((dot) => ({ x: dot.box.x / scale, y: dot.box.y / scaleY, w: dot.box.w / scale, h: dot.box.h / scaleY, code: dot.code }));
    const cardBoxes = [];
    root.querySelectorAll(".ngi-map-callout").forEach((card) => {
      const rect = card.querySelector("rect");
      const inner = rect?.parentElement;
      if (!rect || !inner) return;
      const match = /translate\(([-\d.]+) ([-\d.]+)\)/.exec(card.getAttribute("transform") || "");
      if (!match) return;
      const anchor = [Number(match[1]), Number(match[2])];
      const width = Number(rect.getAttribute("width")) || 120;
      const height = Number(rect.getAttribute("height")) || 28;
      const code = card.dataset.mapCountry || "";
      /* Card offsets sit outside the full pin box (dot + code label) of every
         market, its own included, so "미국"/"영국" never covers "US"/"GB"/"IE". */
      const gapX = 30, gapY = 18;
      const choices = [];
      [0, 1, 2].forEach((ring) => {
        const dyUp = -(height + gapY + (height + gapY) * ring);
        const dyDown = 14 + gapY + (height + gapY) * ring;
        choices.push(
          [gapX + ring * 26, dyUp], [-(width + gapX + ring * 26), dyUp],
          [gapX + ring * 26, dyDown], [-(width + gapX + ring * 26), dyDown],
          [gapX + (width + gapX) * ring, -(height + gapY) * 0.5 - height / 2],
          [-(width + gapX) * (ring + 1), -(height + gapY) * 0.5 - height / 2]
        );
      });
      const clear = (offset) => {
        const box = { x: anchor[0] + offset[0], y: anchor[1] + offset[1], w: width, h: height };
        if (box.x < 2 || box.y < 2 || box.x + box.w > 998 || box.y + box.h > 498) return null;
        // Strict clearance (pad 0 = no shared pixels) against pills, other cards and
        // every market pin, including this card's own market.
        if (pillViewBoxes.some((other) => overlaps(box, other, 0))) return null;
        if (cardBoxes.some((other) => overlaps(box, other, 0))) return null;
        if (pinViewBoxes.some((pin) => overlaps(box, pin, 0))) return null;
        return box;
      };
      let offset = null;
      for (let index = 0; index < choices.length && !offset; index += 1) if (clear(choices[index])) offset = choices[index];
      if (!offset) {
        // No free spot in this cluster: the card is decorative, so it steps aside
        // rather than covering a pin. The market still has its pill, hub and label.
        card.style.display = "none";
        return;
      }
      inner.setAttribute("transform", `translate(${offset[0].toFixed(1)} ${offset[1].toFixed(1)})`);
      const leader = card.querySelector(".ngi-callout-leader");
      if (leader) {
        const elbowX = offset[0] > 0 ? offset[0] - 8 : offset[0] + width + 8;
        const elbowY = offset[1] > 0 ? offset[1] : offset[1] + height;
        leader.setAttribute("d", `M0 0L${elbowX.toFixed(1)} ${elbowY.toFixed(1)}`);
      }
      card.dataset.labelOffset = `${offset[0]},${offset[1]}`;
      cardBoxes.push({ x: anchor[0] + offset[0], y: anchor[1] + offset[1], w: width, h: height });
    });
  };

  const platformBadge = (platform, count) => `<span class="ngi-platform-badge" style="--platform-color:${platform.color}" title="${esc(platform.label)}"><i aria-hidden="true"></i>${esc(platform.label)}${count ? `<b>${number(count)}</b>` : ""}</span>`;

  // Natural Earth 1:50m admin-0 boundaries (224 ISO-coded countries/territories), projected to the
  // 1000x500 map box and simplified to ~0.12 map units so coastlines stay sharp when zoomed.
  const NEXUS_WORLD_COUNTRIES = [{"code":"ZW","name":"Zimbabwe","d":"M583.4 307.7L582.4 307.5L580.5 307.5L579.1 307.1L578.3 307.2L577.4 306.8L577.4 306.2L574.7 305.6L573.8 304.3L573.9 302.9L572.7 302.8L572.5 301.8L571.1 301.3L569.8 300.4L569.2 298.8L567.3 296.3L567.4 295.9L568.4 295.9L569.3 296.3L570.2 296.2L571.4 296.5L572.1 296.3L574.5 293.6L576.7 292.6L577.1 291.2L578.1 290.7L579.3 290.3L581.1 290.3L581.2 291.2L583.3 291.3L584.5 291.8L585.2 292.3L586.0 292.4L587.9 293.1L587.7 293.5L587.9 294.5L588.0 297.3L587.7 298.3L587.3 298.5L587.2 298.8L587.6 299.2L587.4 300.0L588.0 301.2L588.0 301.5L587.1 302.9L586.6 303.3L586.6 304.0L586.3 304.5L586.5 304.9Z"},{"code":"ZM","name":"Zambia","d":"M581.1 290.3L578.6 290.5L577.1 291.2L576.7 292.6L574.5 293.6L572.1 296.3L571.4 296.5L570.2 296.2L569.0 296.3L568.4 295.9L567.4 295.9L566.7 295.3L566.0 295.2L564.7 295.1L562.3 295.5L559.1 292.8L558.8 291.9L558.6 291.1L558.6 283.5L563.9 283.5L563.7 283.0L564.0 282.0L563.9 280.0L564.1 279.4L563.9 278.0L565.0 278.7L565.0 279.4L565.4 279.5L567.4 278.9L567.6 280.0L568.0 280.3L569.4 280.7L571.5 280.8L571.9 280.7L572.1 279.9L572.4 279.8L573.5 281.5L575.8 282.3L576.1 283.1L576.6 283.3L577.4 284.5L577.9 284.5L578.8 284.2L579.1 284.6L579.4 284.6L579.5 281.3L578.7 281.5L578.6 282.0L577.5 281.8L576.0 280.4L575.7 279.8L575.6 279.6L576.4 277.2L576.3 274.9L575.7 273.8L577.0 272.6L577.2 272.1L577.1 271.9L582.0 271.1L582.8 272.2L583.9 272.3L584.5 273.0L585.0 273.0L585.2 273.3L586.5 273.6L587.8 274.3L588.0 274.8L588.5 274.8L588.9 275.4L588.8 275.9L589.4 276.4L589.8 277.2L589.2 277.8L588.7 278.1L589.0 278.8L588.6 279.4L588.8 280.1L588.7 281.2L588.9 281.7L589.4 281.8L589.1 282.2L588.1 282.6L587.9 283.0L588.0 283.3L587.9 284.1L587.6 284.7L587.1 285.0L588.0 286.1L588.4 285.9L588.5 286.1L580.6 288.6Z"},{"code":"YE","name":"Yemen","d":"M641.6 207.1L640.2 207.5L639.5 208.0L639.1 208.9L639.2 209.6L637.6 210.5L631.6 212.3L630.8 212.7L629.8 213.8L628.7 213.9L628.0 213.8L626.4 214.8L624.8 215.3L621.8 215.6L621.0 216.3L620.4 216.5L620.1 217.0L619.3 217.1L619.0 217.0L618.3 217.3L617.3 217.5L616.4 217.1L616.0 217.3L615.9 216.9L615.3 215.8L615.4 214.7L614.9 213.9L614.5 211.5L614.3 211.0L613.8 210.7L613.9 210.5L614.1 210.6L614.1 210.5L613.9 209.6L614.2 208.7L614.1 207.8L615.1 207.0L615.0 206.3L615.1 205.6L615.3 205.5L615.2 205.3L615.6 204.9L616.1 204.9L616.6 205.2L617.1 205.3L617.7 205.2L620.4 205.1L621.4 205.4L623.5 205.6L624.6 205.5L625.3 206.3L625.7 206.3L626.5 205.9L626.9 205.0L628.5 203.2L631.2 202.0L638.6 201.0ZM614.0 214.7L613.8 214.8L614.0 214.5L614.1 214.5ZM614.1 214.0L613.9 213.9L614.0 213.7ZM643.4 217.4L644.5 217.4L645.4 217.6L644.3 218.1L643.3 218.2L642.2 217.7L642.8 217.2Z"},{"code":"VN","name":"Vietnam","d":"M777.5 223.2L777.4 224.1L776.9 223.3ZM787.9 194.6L787.5 194.6L786.4 195.1L786.3 195.7L785.8 196.0L784.5 195.9L784.7 196.5L784.1 197.1L784.0 197.7L783.1 198.5L782.6 198.6L781.7 201.1L782.4 202.3L784.0 203.7L783.9 204.3L783.7 204.3L787.6 207.9L788.1 207.9L788.7 208.5L789.5 209.8L790.2 210.4L790.9 212.1L791.5 214.3L791.4 214.5L791.3 214.3L791.4 215.8L791.8 216.6L791.9 217.5L791.6 217.1L791.3 217.4L791.5 218.1L791.2 218.0L791.4 219.2L791.2 219.1L791.2 219.8L791.0 220.1L790.8 220.1L790.6 220.8L790.2 220.8L788.7 221.8L788.3 221.9L788.0 222.4L786.0 223.2L785.6 222.9L785.4 222.5L785.2 223.2L784.6 222.8L784.3 223.0L784.6 223.1L784.7 223.5L783.9 223.5L784.8 223.9L784.3 224.6L783.0 223.7L784.0 224.7L784.2 225.1L783.7 225.4L782.2 224.2L783.1 225.3L783.1 225.8L781.3 226.6L780.9 227.3L780.3 227.8L779.4 227.8L779.7 227.5L779.5 227.3L779.6 225.2L779.7 224.7L780.3 224.4L780.1 224.0L779.5 223.7L779.1 223.8L778.5 223.2L778.8 222.9L779.6 222.8L780.1 222.4L780.1 221.9L780.8 222.0L781.1 221.8L782.0 221.7L782.3 222.0L783.1 222.2L783.1 221.5L782.3 220.9L782.3 220.0L782.7 219.7L783.7 219.9L783.8 219.2L784.5 219.1L785.9 218.3L786.4 218.4L786.7 218.1L786.8 217.7L786.6 216.4L786.9 215.4L786.2 213.6L786.3 213.0L786.8 212.2L786.6 211.4L787.1 210.7L785.8 209.3L786.4 208.9L786.4 208.6L785.1 207.8L784.9 207.4L784.6 207.6L784.4 207.5L784.1 207.1L784.0 206.3L781.8 204.3L781.2 203.2L780.3 202.6L780.4 201.9L779.2 201.5L777.0 200.2L777.5 199.8L777.4 199.3L778.9 199.4L779.8 198.4L779.6 197.9L779.2 197.9L779.0 197.5L778.3 197.3L778.9 196.8L777.6 196.0L776.4 196.6L774.9 196.1L774.3 195.2L774.5 194.1L774.2 193.8L774.0 194.1L773.8 194.1L773.6 193.5L772.3 192.3L773.3 191.4L774.6 192.1L775.5 191.3L776.0 191.8L776.3 191.3L777.2 191.9L777.7 191.2L778.3 191.5L779.2 191.2L779.5 190.9L779.6 190.4L780.7 189.8L781.5 190.5L782.2 190.9L783.1 190.8L783.4 191.1L784.1 190.9L784.7 191.3L784.1 192.0L784.1 192.4L784.4 192.7L784.4 193.3L785.3 193.5L786.3 194.3L787.4 194.2ZM784.3 227.6L784.2 227.6L784.4 227.4ZM785.0 196.3L784.7 196.2L784.8 196.1ZM786.9 195.3L786.4 195.6L786.6 195.2ZM786.7 196.1L786.4 196.1L786.8 195.8ZM785.4 196.5L785.1 196.3L785.5 196.3Z"},{"code":"VE","name":"Venezuela","d":"M337.8 226.4L337.5 226.5L337.8 226.3L338.0 226.3ZM329.7 221.3L329.8 221.6L329.6 221.9L328.3 221.7L328.8 221.4L329.3 221.6L329.6 221.2ZM326.1 221.9L325.6 221.8L325.9 221.7ZM337.3 227.1L337.2 227.2L337.1 226.9L337.6 226.6L337.7 226.9ZM340.0 228.0L340.4 228.7L339.9 229.2L339.0 229.8L338.6 229.9L338.1 230.6L338.4 231.1L338.3 231.4L339.1 231.6L339.1 231.9L338.1 232.6L336.9 232.7L336.8 233.0L337.0 234.0L336.3 234.7L338.2 236.7L338.3 237.4L337.3 238.3L336.6 238.4L335.9 238.9L334.3 239.4L333.6 239.3L332.8 239.6L332.6 240.5L332.4 240.7L332.1 240.7L331.1 239.8L329.3 239.9L328.8 239.4L327.8 239.3L327.2 239.0L327.5 239.7L328.7 240.8L328.7 241.7L329.3 243.1L329.2 243.5L331.0 243.8L330.9 244.3L330.8 244.5L329.3 245.0L328.8 246.1L326.6 247.0L325.4 248.2L325.2 248.2L325.3 247.8L324.9 247.5L323.2 248.1L321.7 246.8L320.8 243.8L319.7 242.8L319.0 242.8L319.1 242.5L320.5 241.2L319.6 240.0L319.1 238.4L319.1 236.4L320.1 234.7L320.0 234.1L319.0 233.8L317.4 234.1L316.2 234.0L315.3 234.3L314.9 234.2L313.0 232.1L311.4 231.7L310.3 232.0L308.0 231.9L307.4 231.0L306.9 230.9L306.7 230.6L306.8 229.5L307.0 229.2L307.0 228.6L306.2 227.8L305.9 226.5L305.4 226.5L305.2 226.1L304.4 226.3L305.3 224.8L305.7 223.0L306.2 222.1L306.8 221.3L307.3 221.1L308.1 219.9L309.8 219.4L309.4 219.8L308.1 220.2L308.4 221.2L309.0 221.6L308.7 221.7L309.1 222.5L308.9 223.1L307.7 224.7L308.6 225.9L308.8 226.6L309.2 226.7L310.0 226.4L310.4 225.9L310.5 225.0L309.3 222.8L309.2 222.2L309.4 222.1L309.4 221.7L312.7 220.7L313.1 220.3L313.9 220.4L313.8 219.9L312.8 220.0L312.6 219.4L312.8 218.8L313.3 218.6L313.7 218.9L314.0 219.9L314.3 220.4L315.4 220.3L316.5 220.5L317.6 221.2L317.9 222.0L317.9 222.4L318.3 223.0L323.3 222.6L323.7 222.7L323.8 223.0L324.4 223.6L326.3 224.0L327.1 224.0L328.8 223.0L330.0 222.9L328.7 222.8L328.5 222.6L335.0 222.3L333.7 222.8L332.2 222.9L332.8 223.5L332.7 224.1L333.2 223.7L333.8 224.8L334.1 224.5L334.3 224.7L334.3 224.3L334.5 224.3L335.4 225.2L335.3 224.7L335.7 224.7L335.8 224.5L336.5 225.2L337.3 225.4L337.9 225.9L337.3 226.4L336.7 227.8L335.7 227.8L336.5 228.3L337.9 227.9L338.7 228.0L339.1 227.8Z"},{"code":"VU","name":"Vanuatu","d":"M944.7 288.2L944.8 289.1L945.1 289.0L945.3 288.5L945.5 288.5L945.9 289.8L945.6 290.2L944.7 290.3L944.3 289.7L944.4 289.2L944.1 288.0L944.3 287.7ZM946.4 291.5L947.6 292.4L946.5 292.7L946.3 291.6L945.9 291.6L945.7 291.5L946.0 290.9ZM949.2 293.3L949.2 293.4L948.5 293.3L948.4 292.9L948.5 292.8ZM948.8 292.1L948.1 292.1L947.8 291.8L948.4 291.5ZM949.2 295.2L949.6 295.6L949.4 295.9L948.7 295.8L948.7 295.6L948.4 295.7L948.7 295.2ZM947.8 289.8L947.1 289.8L947.5 289.5L948.0 289.4ZM948.6 291.2L948.3 290.4L948.4 289.9L948.7 291.0ZM948.5 289.5L948.5 289.7L948.3 289.5L948.3 288.6ZM945.9 290.5L945.6 290.4L945.7 290.3L946.0 290.3ZM946.9 286.8L946.5 286.8L946.4 286.6L946.7 286.5L946.9 286.6ZM946.6 285.8L946.4 285.5L946.6 285.3L946.8 285.6ZM953.1 302.0L953.0 302.2L952.6 302.1L952.9 301.9ZM952.0 300.4L951.8 300.7L951.6 300.6L951.2 300.2L951.3 299.9L951.6 299.8L951.6 300.2ZM951.6 298.8L951.3 298.9L950.6 298.6L950.7 298.1L951.1 298.0Z"},{"code":"UZ","name":"Uzbekistan","d":"M689.2 141.1L689.4 141.0L689.9 141.3L689.0 141.7L688.8 141.9L687.1 142.8L687.2 143.0L687.9 143.2L688.5 143.2L689.0 143.7L690.4 144.0L690.5 143.4L690.9 143.5L691.1 142.9L691.7 143.8L692.4 143.9L692.5 144.2L693.0 144.2L693.8 144.6L695.0 144.8L693.6 145.5L693.1 145.4L693.0 145.9L692.3 145.8L691.9 146.2L691.2 146.5L690.1 146.1L688.3 146.3L687.7 145.8L688.7 145.0L687.7 144.2L687.4 144.6L685.9 145.2L685.1 144.8L684.6 145.4L684.8 146.0L684.6 146.1L684.7 146.4L683.0 146.5L683.9 146.7L683.5 146.8L683.6 147.1L683.0 147.3L682.7 148.0L680.6 147.9L679.8 148.3L679.6 148.9L680.4 149.1L680.5 149.5L681.7 149.7L681.5 150.3L681.6 150.8L682.3 151.5L682.1 152.0L680.8 153.4L680.7 154.2L680.0 153.9L679.2 154.0L678.9 153.8L678.2 153.7L677.4 153.7L677.4 152.6L677.7 152.2L677.5 152.0L675.9 151.4L675.0 151.4L671.5 149.5L671.1 149.6L670.0 149.1L666.6 147.0L666.3 146.0L665.6 145.1L665.1 144.1L664.0 143.6L663.3 143.8L661.2 143.7L660.2 143.3L660.4 142.8L660.2 142.4L660.5 142.2L659.8 141.8L660.0 141.2L659.6 141.0L658.3 140.9L657.8 140.4L657.0 140.3L656.2 139.7L655.9 140.0L655.4 140.0L655.1 140.1L655.9 141.0L654.7 140.5L654.2 141.2L652.8 141.4L651.9 142.1L652.0 143.1L652.3 143.4L652.0 143.6L649.3 143.5L649.3 134.0L656.1 132.6L662.7 135.6L663.1 136.1L665.3 137.9L668.6 137.5L671.8 137.7L673.1 137.3L674.7 138.4L675.5 139.5L676.3 139.2L676.0 141.7L677.3 141.7L677.9 143.8L681.2 143.8L681.6 144.2L681.5 144.8L682.4 145.3L682.9 145.3L682.9 144.6L684.4 143.2L686.9 142.2L687.8 141.5L688.2 141.6L688.6 141.3ZM689.9 147.2L689.4 147.2L689.5 146.9L689.3 146.5L689.9 146.8Z"},{"code":"UY","name":"Uruguay","d":"M357.7 337.0L356.6 338.6L355.6 339.4L353.6 340.0L351.5 339.6L350.0 340.0L348.4 339.4L347.5 338.8L345.7 338.8L344.3 337.4L344.2 336.9L344.4 335.5L344.7 335.4L345.1 335.0L344.8 333.7L345.0 333.1L344.8 332.3L345.4 331.5L345.2 331.2L345.8 329.5L345.7 328.9L346.3 327.9L347.4 328.1L347.7 327.7L348.4 327.6L350.5 329.3L350.7 330.1L351.2 330.0L351.7 329.5L352.9 330.6L354.4 331.2L355.4 332.1L356.6 332.6L357.1 333.5L358.3 334.4L357.2 335.5L357.2 336.8Z"},{"code":"FM","name":"Micronesia","d":"M868.4 225.5L868.2 225.7L868.4 225.3L868.6 225.4ZM922.2 232.4L921.8 232.5L921.7 232.1L922.1 232.1Z"},{"code":"MH","name":"Marshall Is.","d":"M956.3 231.6L957.0 231.7L956.6 231.8Z"},{"code":"MP","name":"N. Mariana Is.","d":"M888.6 201.6L888.5 201.7L888.4 201.5ZM887.4 213.5L887.2 213.6L887.1 213.5ZM888.7 211.0L888.5 211.0L888.6 210.8L888.9 210.6ZM888.4 211.4L888.3 211.5L888.2 211.3L888.4 211.2Z"},{"code":"VI","name":"U.S. Virgin Is.","d":"M327.3 204.1L327.8 204.2L327.0 204.4L327.0 204.2Z"},{"code":"GU","name":"Guam","d":"M886.0 215.8L885.7 215.7L885.7 215.4L886.2 214.9L886.4 214.9Z"},{"code":"AS","name":"American Samoa","d":"M44.7 287.0L44.5 286.9L45.2 286.8Z"},{"code":"PR","name":"Puerto Rico","d":"M323.7 202.5L325.0 202.6L325.0 203.0L324.1 203.7L320.8 203.6L320.9 203.0L320.6 202.7L320.9 202.3ZM325.5 203.3L325.1 203.2L325.7 203.2L325.9 203.3ZM319.0 203.4L318.9 203.3L319.1 203.3Z"},{"code":"US","name":"United States of America","d":"M146.0 104.3L145.5 104.2L145.8 103.6L146.5 104.2ZM145.9 105.0L145.2 104.7L145.6 104.5L146.3 104.5L146.3 104.8ZM141.8 99.9L141.4 100.0L140.9 99.7L141.3 99.6ZM113.0 94.5L112.6 94.5L113.0 94.3ZM114.5 95.8L114.8 95.5L115.4 95.3ZM105.3 95.2L104.6 95.2L105.1 94.9L105.6 95.1ZM94.6 94.4L94.8 94.0L94.9 94.1ZM72.5 107.4L72.4 107.6L72.0 107.4ZM74.6 107.8L74.6 108.1L74.3 108.0L74.5 107.7ZM56.8 111.5L56.7 111.4L57.1 111.2ZM30.6 116.4L30.1 116.4L30.2 116.2ZM42.8 86.0L44.3 86.1L45.5 85.8L46.3 86.0L46.6 86.3L47.9 86.6L50.1 86.8L49.7 87.2L48.4 87.2L47.5 87.7L47.2 87.3L44.4 86.5L42.3 86.7L41.8 86.4L42.0 85.8ZM57.0 94.3L58.1 94.5L58.1 95.2L58.4 95.6L57.1 95.7L56.9 95.9L54.3 95.3L53.5 94.8L55.1 94.8L55.2 94.6L56.1 94.3ZM92.3 100.9L92.3 101.1L93.5 100.9L93.4 101.3L94.1 101.6L93.6 101.9L92.2 101.8L92.0 101.9L92.6 101.9L92.9 102.2L90.0 102.9L90.3 103.2L89.4 103.6L89.1 103.5L89.9 103.1L89.1 103.0L89.2 102.8L88.7 102.7L88.3 102.8L88.7 102.8L88.8 103.1L88.4 103.3L87.5 102.2L87.9 101.6L89.0 101.4L90.2 102.3L89.8 101.4L90.2 101.4L89.6 101.0L89.8 100.8L90.1 100.8L90.7 101.2L91.4 101.0L91.5 100.7L91.4 100.6L91.6 100.6L92.4 100.8ZM153.3 105.9L152.9 106.5L153.2 107.5L152.8 108.2L151.8 108.8L151.1 108.7L150.5 107.8L151.3 107.4L151.1 107.3L150.9 106.3L150.3 105.7L150.6 105.4L148.6 106.0L148.1 106.8L147.7 106.8L147.4 106.3L148.4 105.2L149.2 105.1L148.3 105.0L147.9 104.7L147.5 104.6L147.0 104.0L146.7 104.0L146.7 103.7L145.9 103.3L145.8 102.9L144.1 102.6L144.2 102.2L143.6 101.4L143.9 101.3L145.0 101.6L143.9 100.9L144.8 100.8L143.8 100.7L143.4 100.9L142.6 100.3L142.5 99.7L143.0 99.2L142.1 99.9L140.6 99.3L140.0 98.5L139.6 98.3L139.0 96.8L138.7 97.1L138.9 97.4L138.7 97.4L139.0 97.7L139.8 99.6L139.8 99.9L139.2 99.8L138.5 99.4L137.6 99.5L137.7 99.0L137.2 98.4L137.8 98.2L137.3 98.2L136.9 97.8L137.0 98.4L136.7 98.5L135.8 98.1L134.7 97.9L134.8 98.1L134.5 98.2L135.7 98.4L136.2 98.7L136.0 98.9L136.7 98.9L137.2 99.3L137.1 99.6L136.1 99.6L135.7 99.9L133.2 99.0L131.9 98.1L130.6 97.6L130.6 97.5L127.3 96.6L128.0 96.1L127.8 95.7L128.0 95.5L128.5 95.7L128.6 96.3L128.7 95.8L129.4 95.8L128.2 95.3L126.9 95.8L125.5 96.1L122.9 95.6L123.2 95.3L122.9 95.0L122.8 95.3L122.2 95.4L118.8 95.1L115.6 95.3L115.8 95.1L115.5 94.9L113.6 94.5L114.2 93.6L112.7 94.4L110.9 94.1L111.5 93.7L110.3 93.6L110.0 93.4L109.1 93.5L109.6 93.2L109.1 93.1L109.0 92.8L109.9 92.5L109.6 92.4L107.0 93.0L106.5 92.8L105.8 93.1L105.3 92.8L106.0 92.2L105.2 92.5L104.4 92.6L104.3 92.7L104.8 92.7L104.4 93.1L103.8 93.3L104.6 93.5L104.6 93.8L103.6 94.1L105.0 93.9L105.4 94.1L104.8 94.3L104.8 94.9L104.4 95.0L104.2 95.4L102.0 95.3L101.6 95.1L101.1 95.9L100.8 95.5L100.5 95.7L100.6 96.0L100.0 95.9L100.1 96.1L99.5 96.5L98.4 96.5L98.2 96.8L97.5 97.3L96.8 97.1L96.9 97.3L95.4 97.4L94.8 97.2L95.0 96.9L96.3 96.6L97.2 95.9L96.1 96.2L95.3 96.1L95.1 95.9L95.4 95.4L96.3 94.6L96.5 94.1L96.4 93.5L98.8 92.7L99.7 92.9L102.5 93.1L99.9 92.3L101.8 91.5L101.5 91.5L100.8 91.5L100.1 92.0L98.5 92.0L97.5 92.2L95.4 93.0L95.3 93.4L93.9 94.0L94.0 94.3L93.7 94.5L92.9 94.7L91.9 94.6L92.9 95.0L92.9 95.3L92.6 95.5L91.4 95.7L91.9 95.9L91.8 96.1L91.0 96.2L90.9 96.0L90.3 96.2L90.4 96.3L90.0 96.6L89.1 97.0L88.9 97.5L90.9 98.0L91.1 98.2L90.8 98.5L89.7 99.0L89.1 99.5L88.6 99.7L88.8 99.7L88.7 100.1L86.6 100.4L86.3 100.8L85.1 101.2L84.6 101.6L82.8 102.1L82.7 102.2L82.9 102.5L82.3 103.0L80.2 103.6L79.8 104.0L78.6 104.1L78.5 104.2L78.9 104.3L77.6 104.5L77.2 104.8L77.6 104.9L77.9 105.1L77.4 105.4L77.1 105.2L76.6 105.7L74.6 106.1L74.2 106.6L74.2 106.1L73.9 106.1L72.0 106.8L70.9 106.9L70.2 107.2L69.4 107.2L69.6 106.8L70.1 106.8L69.3 106.6L68.9 106.8L68.7 107.2L67.8 107.9L67.0 108.1L66.7 107.7L66.3 107.6L66.3 108.1L66.2 108.2L65.7 108.3L65.0 108.1L65.0 108.4L64.4 108.6L64.6 107.9L65.6 107.7L67.6 106.4L68.8 105.9L70.1 105.6L70.2 105.8L70.9 105.7L70.7 105.9L71.2 106.3L71.4 106.0L72.6 106.1L71.9 105.6L72.5 104.8L76.2 103.4L76.3 103.5L76.9 103.6L76.9 103.0L77.8 102.3L79.1 101.7L80.1 101.8L79.5 101.3L79.7 100.4L79.9 100.1L80.8 100.0L80.0 99.8L79.9 99.4L81.4 98.6L81.2 98.5L81.8 97.6L81.0 98.2L78.2 98.9L77.3 98.3L77.5 97.9L78.5 98.0L77.5 97.7L76.9 98.1L76.5 98.0L76.6 98.2L76.4 98.6L76.6 99.4L76.1 99.4L74.2 98.1L73.5 98.4L72.4 97.8L71.2 98.2L70.0 98.4L69.7 98.8L67.6 98.8L68.7 98.4L68.6 97.9L68.9 97.6L68.3 97.7L68.1 97.5L67.9 97.2L68.3 96.8L68.5 96.4L67.4 94.9L66.9 94.6L67.6 93.7L68.1 93.6L67.6 93.6L66.2 94.6L66.6 94.8L66.5 95.4L64.7 95.7L62.9 95.8L62.3 95.6L62.3 95.3L60.9 94.6L59.8 94.3L59.9 94.0L59.1 93.9L60.5 93.0L61.8 93.3L62.0 93.5L61.7 93.8L62.7 93.4L63.4 93.8L64.2 93.4L62.9 93.1L63.8 93.0L63.3 92.8L62.7 93.1L59.7 92.9L59.5 92.8L60.3 92.5L59.3 92.3L59.1 92.2L59.3 92.0L59.0 92.2L59.0 92.5L58.5 92.5L58.2 92.0L57.7 91.9L57.6 91.7L57.9 91.5L57.7 91.4L57.1 91.4L56.9 91.1L57.8 91.0L57.1 90.7L58.4 90.5L58.1 90.3L58.1 89.9L59.5 89.0L60.0 88.8L60.6 88.9L60.4 88.7L61.1 88.3L60.6 88.6L60.4 88.1L60.5 87.8L60.9 87.5L61.6 87.5L61.3 87.3L61.6 87.0L62.8 87.0L63.7 87.3L63.4 87.6L64.0 87.3L64.6 87.5L66.3 86.9L67.2 86.2L68.1 86.4L69.3 86.4L70.0 86.3L70.9 85.9L71.3 85.5L70.7 84.4L70.1 84.0L69.4 83.9L69.6 83.7L70.8 83.5L71.1 83.3L71.0 83.0L70.3 82.6L69.4 83.0L68.6 82.9L67.1 83.4L66.1 84.0L65.8 84.1L65.7 83.7L64.8 83.3L64.5 83.5L65.2 83.7L64.9 83.9L63.4 83.5L61.9 83.5L60.1 83.9L57.0 83.5L56.0 83.1L56.2 82.6L54.9 82.0L55.9 82.0L56.1 81.8L56.9 81.7L53.6 81.4L52.0 81.0L51.8 80.7L52.2 80.5L52.2 80.7L53.6 80.2L54.5 80.2L56.3 79.5L58.3 79.5L58.5 79.4L57.8 79.2L57.9 79.0L61.4 78.3L63.6 78.4L62.9 78.4L63.3 78.5L62.9 78.9L62.9 79.1L62.6 79.3L63.5 79.7L68.2 79.8L69.5 79.1L70.6 79.4L70.3 79.0L68.2 78.8L68.3 78.6L67.5 78.1L66.6 77.8L66.4 77.6L67.0 77.4L68.0 77.8L67.9 78.1L68.2 78.4L69.1 78.7L70.3 78.6L71.6 78.9L72.7 78.8L72.6 78.4L72.4 78.3L71.0 78.1L69.6 78.4L68.4 78.1L68.3 77.8L69.0 77.3L68.7 77.2L67.0 77.2L66.9 77.0L66.4 77.2L63.9 77.0L63.4 76.8L62.3 75.7L59.0 74.6L55.2 73.8L56.3 73.6L56.8 72.7L56.8 72.4L61.9 72.3L63.9 71.7L64.9 71.1L65.1 70.6L65.5 70.2L68.3 68.7L68.6 68.9L67.8 69.1L70.7 68.8L73.0 68.0L73.4 68.1L73.0 68.3L73.3 68.4L73.1 68.7L73.7 68.8L73.8 68.3L75.0 68.2L74.0 68.2L73.1 67.9L74.2 67.5L75.2 67.3L75.5 67.3L75.1 67.5L75.3 67.6L78.9 67.3L82.7 65.9L82.9 66.0L82.5 66.1L82.7 66.2L84.9 66.5L85.1 66.7L84.5 67.0L83.6 67.2L84.1 67.4L85.1 67.3L86.2 66.7L86.8 66.8L87.5 67.0L87.2 67.3L88.8 67.5L91.4 67.2L93.9 67.4L94.0 67.5L93.5 67.7L93.4 67.9L94.2 68.1L95.3 68.1L94.8 68.4L96.7 68.5L98.2 68.2L99.3 68.4L100.3 68.2L101.9 68.3L103.5 68.5L104.1 68.7L105.0 68.6L106.1 69.0L111.1 69.1L112.8 69.5L114.3 69.6L118.1 69.3L119.4 69.5L122.9 70.4L124.0 70.5L124.0 94.6L125.3 94.8L125.5 94.6L126.7 94.9L127.5 94.5L129.1 94.4L128.8 95.1L130.1 95.6L130.3 95.9L133.1 97.3L133.4 97.9L133.3 98.1L133.5 98.2L135.2 97.5L135.8 97.5L136.1 97.2L136.1 96.7L136.7 96.5L136.5 96.4L138.7 95.9L139.9 96.4L139.8 96.8L140.2 97.2L141.5 97.7L141.9 98.2L143.1 98.7L144.3 99.4L144.2 99.6L147.4 102.6L147.1 102.9L147.9 103.0L147.7 103.4L148.4 103.6L148.5 104.1L149.1 104.1L151.4 104.8L152.1 105.1L152.2 105.3L153.1 105.4ZM64.1 108.3L64.3 108.7L65.1 109.1L64.4 108.9L63.8 109.2L62.5 109.2L61.1 109.8L60.5 109.7L60.3 109.4L61.4 108.5L61.9 108.5L63.2 108.1ZM144.5 106.8L144.6 106.9L143.6 107.5L143.6 107.2L143.4 106.9ZM149.8 108.0L150.0 108.5L149.5 108.5L149.5 108.2L149.1 108.2L149.1 107.6L149.6 107.7ZM147.7 105.4L147.6 105.8L147.0 105.8L146.8 105.5L146.2 105.4L146.1 105.1L147.0 104.4L147.8 105.0ZM150.7 107.0L150.4 107.5L150.2 107.7L149.5 107.5L149.5 107.2L148.6 107.8L148.4 107.3L148.9 106.7L149.0 106.1L149.9 105.8L150.7 106.3ZM144.4 103.1L145.3 103.2L145.4 103.9L145.2 104.0L144.5 103.5L144.9 104.1L144.9 104.4L144.0 104.5L143.6 104.4L143.5 103.6L142.7 103.0L143.0 102.9ZM145.7 108.5L146.4 108.5L146.1 109.0L145.8 109.0L145.0 108.3L144.7 107.8L144.2 107.7L144.2 107.4L144.5 107.4L145.1 107.7ZM109.6 94.2L110.4 94.3L109.1 94.6L108.8 94.3L109.2 94.1ZM106.0 95.8L105.7 95.9L105.8 95.6L107.1 94.9L107.5 94.4L108.1 94.6L106.7 95.6ZM106.2 94.2L106.0 94.8L105.7 94.7L105.9 94.1ZM105.5 93.2L105.0 93.2L105.2 93.0ZM92.0 102.7L91.2 103.1L91.0 102.9L91.2 102.6L92.2 102.6ZM93.4 99.2L93.0 99.1L93.7 98.9ZM85.2 106.1L84.7 106.1L85.1 105.8ZM87.5 104.5L87.3 104.6L87.4 104.4L88.1 104.2ZM88.8 104.3L88.5 104.2L89.0 104.1ZM71.5 107.4L71.9 107.2L71.8 107.4L72.0 107.7L71.2 107.8L71.1 107.4L71.4 107.2ZM67.2 108.6L66.8 108.4L67.3 108.3ZM66.5 109.8L66.0 109.8L65.8 109.5ZM73.7 107.9L72.7 108.4L72.9 107.9L73.6 107.5ZM57.8 110.6L57.2 110.7L57.1 110.4L57.6 110.3L58.2 110.5ZM58.5 110.4L58.3 110.1L58.4 110.1L58.9 110.3ZM70.9 99.0L70.5 99.0L70.3 98.8L71.4 98.4ZM39.4 94.2L40.3 94.3L40.7 94.6L39.6 94.5L38.5 94.1L38.9 93.8ZM46.2 102.6L46.0 102.7L45.6 102.5L46.4 102.4ZM47.5 113.8L47.4 113.9L46.7 113.8ZM44.7 114.5L44.5 114.4L44.8 114.2L45.1 114.2ZM40.1 115.3L39.7 115.3L40.1 115.0L40.5 115.1ZM47.3 104.0L48.1 104.1L47.6 104.2ZM29.9 116.5L29.7 116.6L29.6 116.4ZM30.6 115.9L30.2 115.8L30.5 115.7L30.7 115.9ZM27.6 116.7L26.2 116.7L27.3 116.5L27.6 116.1L27.8 116.2ZM976.2 116.2L975.9 116.0L976.2 116.0ZM978.5 117.6L978.1 117.6L976.4 116.9L977.1 116.9ZM963.3 115.0L962.4 114.9L963.4 114.7ZM140.1 102.2L141.0 103.8L140.8 105.1L140.1 104.3L140.3 103.9L140.0 103.9L139.6 103.8L139.6 103.5L139.1 103.5L139.2 103.2L139.5 103.0L139.1 102.9L138.8 102.4L138.2 103.0L137.8 103.0L138.0 102.8L137.8 102.3L138.3 102.2L138.8 101.7ZM140.9 100.1L142.0 100.1L142.5 100.5L143.1 101.5L142.1 100.4L141.8 100.4L141.9 100.6L142.8 101.6L142.9 102.2L142.4 102.3L141.5 102.9L141.1 102.8L141.0 102.6L141.4 101.8L140.9 101.4L140.6 100.3L140.2 99.6ZM138.1 99.9L138.4 100.1L138.2 100.4L138.4 100.5L139.1 100.2L140.1 100.4L140.1 101.0L139.1 101.1L140.1 101.2L140.3 101.5L140.2 101.8L138.5 101.3L138.2 102.0L137.6 101.9L137.1 101.3L135.8 100.6L136.0 100.2L136.5 99.9L136.9 100.2L137.1 100.0ZM143.8 104.8L144.8 104.8L145.1 105.1L145.1 105.4L146.4 105.9L147.5 107.0L146.6 106.7L146.3 107.0L146.9 107.0L147.6 107.4L147.4 107.6L148.1 107.7L147.9 108.9L147.5 108.9L147.1 108.5L146.5 108.3L146.3 107.9L146.1 107.9L146.1 108.1L145.9 108.1L145.0 107.4L145.4 107.2L145.1 106.9L145.2 106.7L144.5 106.7L143.5 106.2L143.8 106.1L144.2 106.2L144.7 105.8L144.3 105.6L143.4 105.7L143.9 105.3L143.7 105.1ZM142.7 103.5L143.1 103.6L143.4 104.0L143.1 104.1L142.8 105.3L142.2 105.4L142.0 105.1L142.1 104.6L142.4 104.5L141.9 104.1L141.6 103.8L141.7 103.5L142.3 103.2ZM93.6 99.6L93.8 99.4L94.7 99.7L94.4 100.1L94.0 99.8L93.8 100.0L93.8 100.1L93.2 100.2L93.1 100.1L92.8 100.3L92.2 100.5L91.0 100.3L92.1 99.7L92.6 99.8L92.4 99.4L93.0 99.3ZM52.1 112.5L51.3 112.8L50.7 113.3L49.1 113.8L49.9 113.3L50.2 112.8L51.0 112.6L50.9 112.3L51.2 112.1L51.8 111.9L52.5 112.1L52.4 112.4ZM55.7 111.1L56.0 111.1L56.3 110.8L56.7 111.0L55.9 111.5L56.4 111.5L56.4 111.6L55.3 112.2L53.3 112.7L52.5 112.5L54.3 112.0L54.6 111.6L55.2 111.7L55.4 111.5L54.4 111.3L54.6 110.9L55.5 110.8ZM37.2 115.6L38.6 115.8L36.4 115.8L36.0 115.6ZM34.2 115.9L32.5 115.9L35.2 115.4L35.3 115.3L34.8 115.1L35.5 114.9L36.0 115.1L35.5 115.4L35.7 115.6ZM29.1 116.3L29.5 116.4L29.5 116.6L28.1 117.0L28.3 116.5L28.7 116.4L28.8 116.0L29.2 116.1ZM25.7 116.9L25.2 116.8L25.4 116.6L24.8 116.3L25.5 116.2L26.3 116.4ZM979.3 116.2L978.8 116.2L978.7 116.0L979.0 115.9L979.4 116.0ZM973.1 116.3L972.9 116.4L972.7 116.2L973.4 115.9L973.5 115.7L973.8 115.7L973.6 116.1ZM960.8 113.3L961.6 113.4L962.5 113.8L961.2 114.0L960.0 113.5ZM85.1 201.0L84.9 201.1L84.3 200.8L84.3 200.0L83.9 199.1L84.5 198.4L84.3 198.0L84.4 197.7L86.1 198.5L86.5 199.1L87.2 199.7L86.5 200.2L85.8 200.4ZM80.8 195.3L82.1 195.5L81.7 195.7L80.6 195.6ZM82.7 196.0L83.3 196.0L84.0 196.5L83.7 196.8L82.9 196.9L82.7 196.4L82.2 196.1L82.2 195.8ZM79.2 194.7L79.4 194.7L79.6 195.1L79.5 195.1L78.7 194.9L78.7 195.1L78.4 195.0L77.9 194.4L78.8 194.1ZM75.0 193.5L74.8 193.6L74.4 193.5L73.9 193.2L74.5 192.7L75.1 192.7L75.2 193.0ZM72.9 193.7L72.7 193.8L72.7 193.6L73.2 193.3ZM81.7 196.5L81.4 196.5L81.2 196.1L81.7 196.1L81.8 196.3ZM300.8 134.0L309.3 134.0L309.8 133.3L310.3 133.3L310.7 133.1L311.0 133.3L311.2 133.0L311.5 132.9L311.5 132.6L312.5 131.7L312.7 130.8L313.2 130.3L313.3 129.6L315.4 127.7L315.9 127.7L315.9 128.1L316.2 128.3L318.0 128.0L319.2 128.6L319.2 132.1L320.2 132.4L320.1 133.3L320.5 133.6L321.0 133.6L321.0 134.3L321.4 134.4L320.8 134.8L320.4 134.8L319.6 135.1L319.1 135.1L318.9 135.4L318.5 135.6L318.3 135.3L317.7 135.4L317.5 135.3L317.2 135.9L316.5 135.7L316.8 135.4L316.5 135.4L316.6 135.1L316.1 135.5L315.6 136.5L314.6 136.8L314.5 136.6L314.3 136.9L314.3 136.6L314.1 137.0L313.9 136.8L313.8 137.2L313.2 137.0L312.6 137.4L312.8 137.5L311.9 138.3L311.1 139.6L311.4 140.0L311.7 140.1L311.1 140.3L310.5 140.9L311.4 141.1L311.7 141.6L311.6 141.8L312.2 142.4L312.5 142.4L313.3 142.2L313.0 141.7L312.7 141.6L313.0 141.5L313.4 141.8L313.5 142.6L311.6 142.9L311.5 142.5L310.2 143.0L310.1 142.7L310.3 142.4L309.9 142.6L309.6 142.3L309.7 142.5L309.3 143.3L305.5 143.6L303.8 144.3L302.7 145.0L303.0 144.2L302.7 143.7L302.9 144.5L302.0 145.5L302.0 145.7L302.7 145.9L302.5 147.4L302.4 147.0L302.0 147.9L301.6 148.1L301.5 148.5L301.1 148.7L300.5 149.5L300.1 149.6L300.3 149.1L299.6 148.9L298.6 148.2L298.9 147.4L299.6 147.2L299.8 146.9L298.9 147.3L298.4 147.8L299.0 149.2L299.8 150.0L299.5 150.5L299.8 150.6L299.9 150.9L299.1 151.9L298.4 153.2L297.8 153.5L297.5 154.2L297.4 153.6L298.2 152.2L297.7 152.1L297.9 151.8L297.5 151.6L297.7 151.1L297.2 151.3L296.6 150.9L296.6 150.5L297.3 150.4L296.8 150.1L296.4 150.2L296.5 149.9L296.9 149.8L296.7 149.6L296.5 149.7L296.5 149.4L296.8 149.5L297.0 149.3L296.8 149.3L296.7 149.0L297.1 148.5L297.7 148.5L297.3 148.4L297.7 148.1L297.4 148.2L297.4 148.0L297.2 148.0L297.1 148.4L296.8 148.5L296.7 148.3L296.6 148.6L296.5 148.4L296.2 148.9L295.8 148.8L296.2 149.1L296.1 149.4L295.8 149.3L296.0 149.6L296.0 150.7L296.3 151.1L295.8 150.9L295.5 150.5L295.6 150.7L296.2 151.4L296.4 151.8L295.3 151.4L295.0 151.0L295.0 151.3L294.7 150.9L294.0 151.0L294.1 150.6L294.6 150.0L294.6 149.8L294.5 150.0L294.0 150.5L293.9 151.1L294.5 151.1L294.9 151.5L295.9 151.8L296.6 152.3L296.4 152.9L296.0 152.9L294.8 151.8L294.4 151.6L295.9 152.9L296.5 153.1L296.4 153.3L296.7 153.5L296.6 153.7L296.3 153.6L296.1 153.9L295.3 153.3L295.7 153.8L296.5 154.2L296.6 154.5L296.3 154.6L295.7 154.1L294.0 153.8L295.5 154.2L296.0 154.9L296.7 154.7L297.3 154.8L298.0 156.6L298.6 157.7L298.1 156.9L297.5 155.5L297.4 156.0L297.8 156.9L296.9 156.5L296.9 156.8L296.6 156.7L296.7 156.9L296.3 156.9L295.8 157.2L295.5 157.0L295.4 156.6L295.4 157.3L297.1 157.3L297.1 158.0L297.3 157.9L297.4 157.5L297.7 157.3L298.0 157.6L297.9 158.1L296.9 158.9L296.0 158.8L295.8 158.4L295.4 158.7L294.6 158.4L296.0 159.1L295.7 159.6L295.3 159.8L294.5 159.4L294.7 159.7L295.3 159.9L296.1 159.8L296.4 159.9L296.2 160.2L295.4 160.5L294.3 160.5L293.9 160.8L293.6 160.5L293.7 161.0L292.7 161.6L292.2 162.5L292.1 161.9L292.0 162.6L290.9 162.6L289.8 163.1L289.0 163.9L288.8 164.3L288.7 163.9L288.6 164.6L287.8 164.9L287.7 165.2L287.2 165.5L286.8 165.4L286.8 165.8L285.7 166.2L285.0 166.2L285.4 166.4L285.1 166.8L284.9 166.5L284.8 166.6L284.5 166.4L284.8 167.0L284.4 167.2L284.2 167.7L283.7 167.8L283.8 168.1L283.5 168.3L283.5 168.5L283.3 168.7L283.5 168.7L283.0 169.2L283.2 169.4L282.8 169.8L282.6 170.6L283.3 173.2L284.3 175.1L285.3 176.6L285.1 177.1L285.4 178.1L285.0 177.4L285.0 176.5L284.8 176.9L284.8 176.3L284.4 175.9L284.7 176.8L286.5 180.9L286.3 183.4L286.2 183.3L285.7 184.7L285.4 185.0L283.7 185.2L283.6 184.8L284.2 184.9L283.7 184.6L283.0 183.4L282.1 183.0L281.7 181.9L281.4 181.7L281.8 181.2L281.2 181.6L281.2 180.7L281.3 180.5L280.9 180.6L280.9 180.8L280.6 180.7L279.4 179.1L280.3 178.2L279.5 177.9L279.7 178.4L279.4 178.6L279.1 178.2L279.6 176.6L279.6 175.5L277.9 174.1L276.8 172.9L275.9 172.4L275.2 172.5L275.0 172.9L272.5 173.5L272.2 173.3L272.2 173.1L272.5 173.3L272.4 173.0L271.5 172.4L271.7 172.4L271.6 172.2L271.7 171.9L271.2 172.2L269.5 171.6L270.3 171.6L270.0 171.4L267.5 171.8L268.0 171.6L268.0 171.2L267.8 171.4L267.5 171.3L267.3 171.8L266.7 171.9L266.8 171.7L266.3 172.0L265.3 172.1L265.9 171.9L265.3 170.9L265.0 171.7L262.9 171.6L261.8 171.8L261.1 172.2L259.7 171.7L259.4 171.7L259.1 172.0L258.9 172.3L259.5 172.6L260.7 172.2L260.9 172.4L260.5 172.6L261.0 172.9L261.3 172.5L261.6 172.5L261.7 173.1L260.7 173.6L261.3 174.2L262.2 174.4L262.6 174.7L262.3 175.2L262.0 175.0L261.7 175.3L261.7 175.1L261.5 174.7L260.6 174.4L260.3 174.1L259.6 173.9L259.9 174.4L259.7 174.8L259.4 175.0L259.0 174.5L258.4 174.5L258.0 174.9L256.6 174.5L256.9 174.4L256.7 173.8L256.5 173.9L256.0 173.8L255.5 173.3L255.1 173.3L255.0 173.1L254.3 173.4L254.4 173.7L254.0 173.8L252.9 173.7L251.5 173.2L249.8 173.4L249.6 173.2L249.9 172.8L249.8 172.7L249.5 173.1L249.6 173.5L249.1 173.5L247.3 174.3L247.9 173.8L247.3 173.8L247.4 173.3L247.0 173.5L246.6 173.4L247.0 174.3L245.9 175.3L243.4 176.6L244.0 176.2L243.0 176.1L242.8 176.3L242.3 176.0L242.6 176.6L242.9 176.6L242.2 176.9L241.9 176.7L241.8 177.3L240.9 177.5L241.0 177.7L241.2 177.6L241.1 177.9L240.9 178.1L240.2 178.2L240.6 178.7L240.2 179.6L239.3 179.2L239.5 179.7L240.0 179.8L239.9 180.5L240.2 181.7L241.0 182.9L240.9 183.1L240.4 183.3L239.2 182.9L237.9 182.7L235.7 181.8L235.4 181.0L234.8 180.3L234.7 179.0L232.5 177.0L232.4 176.5L231.3 174.8L229.7 173.3L227.1 173.0L226.0 173.6L225.6 174.7L225.1 175.1L224.6 175.2L221.6 173.8L221.0 173.0L220.8 172.3L220.2 171.2L216.9 168.9L216.1 168.1L211.4 168.1L211.4 169.2L203.9 169.3L193.8 166.2L194.1 165.7L187.7 166.1L187.6 165.8L187.4 165.8L187.1 164.7L186.8 164.2L185.1 163.1L184.2 163.0L184.3 162.7L184.0 162.3L182.3 162.1L182.0 161.7L181.1 161.3L178.7 161.1L178.3 160.9L178.2 159.5L177.7 159.2L177.6 158.7L176.6 158.0L175.0 156.3L174.9 155.7L175.2 155.3L175.2 155.0L175.0 154.8L174.2 154.6L173.6 154.1L173.3 153.2L173.3 152.6L173.5 152.6L173.9 153.1L174.5 153.4L173.6 152.1L173.8 152.0L175.9 151.9L174.6 151.7L174.3 151.9L173.6 151.7L173.4 151.8L173.4 152.5L173.3 152.5L172.2 151.9L172.0 152.1L172.1 151.5L172.3 151.7L172.2 151.5L171.7 150.9L170.1 149.7L169.8 148.5L169.9 148.1L169.8 147.5L168.5 146.2L168.3 145.6L168.8 144.9L169.1 143.1L168.7 142.3L168.8 141.8L168.4 141.4L168.3 140.2L167.9 139.6L168.4 138.3L168.8 138.1L168.6 138.1L168.9 137.4L169.5 132.5L169.4 130.9L171.4 131.0L170.8 130.7L169.1 130.7L169.2 129.9L169.5 130.3L169.6 129.7L169.1 129.5L169.0 129.2L169.8 128.9L169.0 128.8L169.0 129.0L168.3 127.1L167.6 126.3L167.4 125.3L169.4 125.8L171.6 125.9L172.1 126.1L172.6 125.9L172.9 126.6L172.6 126.9L172.5 126.8L171.6 127.8L172.2 127.8L171.8 127.8L171.9 127.6L173.2 126.5L173.3 126.9L172.9 127.3L173.2 127.7L173.1 128.1L172.8 128.0L172.6 128.3L172.5 128.0L171.9 128.5L172.8 128.6L173.7 127.9L173.6 126.8L174.0 126.2L173.6 125.8L173.6 126.0L173.3 125.9L173.3 125.7L173.6 125.5L172.9 125.1L173.3 125.0L173.3 124.5L173.2 124.3L172.8 124.2L172.6 123.7L246.2 123.7L246.3 122.7L247.1 122.9L247.2 123.7L247.7 124.4L249.2 124.6L250.1 124.9L251.0 124.7L252.0 124.7L253.3 125.1L253.6 125.6L254.2 125.4L254.7 125.5L256.0 126.1L257.6 125.7L258.0 126.0L259.8 126.0L260.3 126.3L261.5 126.3L264.3 125.5L273.7 129.1L273.9 129.8L274.5 130.2L275.6 130.0L275.8 130.8L276.1 131.2L277.0 131.1L277.4 131.4L277.1 131.9L279.9 133.1L281.0 137.7L280.2 139.0L279.9 140.1L278.5 141.0L278.3 141.4L278.3 141.8L278.6 142.2L279.5 142.6L280.2 142.6L283.3 141.2L286.0 140.8L289.2 139.7L289.6 139.4L289.3 139.1L289.2 138.4L288.9 138.0L289.7 137.7L295.1 137.5L296.1 136.4L296.9 135.8L297.7 135.5L299.5 134.3ZM306.6 144.3L306.5 144.5L306.6 144.5L307.2 144.2L308.3 144.2L304.8 145.2L302.9 145.4L303.1 145.2L302.6 145.4L302.6 145.2L303.0 144.8L303.8 144.5L306.3 144.3L307.3 143.9ZM318.2 135.7L317.8 135.7L317.8 135.9L317.6 135.8L317.9 135.4ZM302.2 145.5L302.0 145.6L302.2 145.3L302.5 145.2ZM312.0 143.3L311.1 143.4L311.7 143.1ZM310.0 143.0L309.7 143.1L310.0 142.6ZM313.4 143.6L312.7 143.6L313.2 143.5L313.2 143.3ZM298.5 159.2L298.2 159.2L298.6 159.1L298.7 157.8L298.8 158.6ZM281.2 181.8L280.9 181.8L280.8 181.6ZM285.6 185.2L285.1 185.7L285.7 184.8L286.0 184.7ZM255.2 174.0L254.6 173.7L255.0 173.6L255.3 173.8ZM240.4 179.6L240.5 179.1L241.2 178.3ZM240.9 182.6L240.3 180.9L240.3 179.9L240.4 180.9ZM184.4 165.4L184.1 165.3L183.8 164.9ZM179.9 162.6L179.6 162.6L179.3 162.3L179.8 162.3L180.0 162.4ZM180.3 162.2L181.2 162.3L180.5 162.4L180.3 162.4ZM184.4 163.9L184.5 164.1L184.1 164.1L183.8 163.7ZM172.6 124.5L172.3 124.6L172.3 124.7L172.0 124.6L172.3 124.4ZM172.0 125.0L171.6 125.0L171.6 124.7ZM173.1 125.9L173.3 126.2L173.3 126.1L173.7 126.3L173.6 126.5L173.2 126.3L173.0 125.9L172.7 125.7L173.0 125.3L173.2 125.4L172.8 125.7ZM282.9 170.2L282.8 170.8L282.7 170.4ZM282.5 186.6L282.3 186.6L282.5 186.4ZM262.1 172.4L261.8 172.5L262.2 172.2ZM273.6 173.6L273.0 173.6L274.0 173.4ZM173.6 127.8L173.3 127.9L173.4 127.6ZM173.3 127.3L173.1 127.2L173.2 127.0ZM172.5 125.2L172.2 125.1L172.2 124.9Z"},{"code":"GS","name":"South Georgia and the Islands","d":"M430.0 400.6L430.0 400.8L429.5 400.6L429.9 400.5ZM401.1 389.4L402.1 389.5L402.4 389.7L402.3 389.9L402.8 390.0L403.1 389.8L403.8 390.6L404.3 390.6L404.2 391.0L404.5 391.2L403.8 391.4L402.6 390.5L402.0 390.4L401.6 390.1L399.7 389.6L399.5 389.4L399.7 389.3L398.6 389.2L400.3 389.2Z"},{"code":"IO","name":"Br. Indian Ocean Ter.","d":"M693.3 269.0L693.1 269.2L692.9 268.7L693.2 269.1L693.2 268.6Z"},{"code":"SH","name":"Saint Helena","d":"M484.8 291.2L484.6 291.1L484.9 291.0ZM461.7 270.6L461.6 270.3L461.9 270.5Z"},{"code":"AI","name":"Anguilla","d":"M332.0 203.0L331.6 203.2L331.9 202.9Z"},{"code":"FK","name":"Falkland Islands","d":"M343.1 382.2L344.2 382.3L344.3 382.4L343.9 382.6L344.0 382.7L344.6 382.9L344.6 382.5L345.5 382.5L345.8 382.8L345.4 383.0L345.9 383.1L345.8 383.3L343.5 383.9L343.6 384.3L342.1 384.1L342.5 384.5L341.8 384.5L341.6 384.8L341.2 384.7L340.9 384.4L341.2 384.0L341.1 383.9L342.5 383.2L342.4 382.7ZM339.2 382.7L341.6 382.4L342.0 382.6L340.2 384.0L339.3 384.0L339.1 384.4L338.6 384.5L337.4 384.2L339.4 383.5L339.3 383.3L338.4 383.3L339.3 383.1L338.7 382.7L338.5 382.4ZM337.3 383.5L337.7 383.5L337.5 383.9L336.9 383.6ZM344.2 384.1L344.2 384.3L343.9 384.1ZM339.7 382.5L339.3 382.5L339.3 382.2L339.8 382.3ZM340.8 384.6L340.6 384.7L340.6 384.4Z"},{"code":"KY","name":"Cayman Is.","d":"M283.0 200.1L283.7 200.2L282.9 200.3L282.9 200.1Z"},{"code":"BM","name":"Bermuda","d":"M327.4 166.8L327.0 166.8L327.5 166.5Z"},{"code":"VG","name":"British Virgin Is.","d":"M328.3 202.4L328.2 202.3L328.5 202.3Z"},{"code":"TC","name":"Turks and Caicos Is.","d":"M308.9 193.9L308.4 193.7L308.9 193.7ZM308.3 193.7L308.0 193.4L308.2 193.4ZM307.1 193.7L307.6 193.8L307.1 193.9Z"},{"code":"MS","name":"Montserrat","d":"M334.3 206.8L334.3 207.0L334.1 207.0L334.2 206.7Z"},{"code":"JE","name":"Jersey","d":"M494.6 123.1L494.6 123.2L494.0 123.2L494.1 123.0Z"},{"code":"GG","name":"Guernsey","d":"M493.3 122.4L493.2 122.6L492.9 122.5Z"},{"code":"IM","name":"Isle of Man","d":"M488.2 110.3L487.7 110.6L487.2 110.6L487.5 110.2L488.2 109.8L488.4 110.1Z"},{"code":"GB","name":"United Kingdom","d":"M492.9 116.9L491.2 117.5L490.5 117.5L489.6 117.0L488.7 117.1L489.1 116.8L488.3 116.6L486.9 116.9L486.3 116.7L486.0 116.3L488.9 115.1L489.4 114.6L489.1 114.4L489.2 114.1L489.1 113.6L487.5 113.9L488.6 113.0L490.0 112.6L491.1 112.5L491.7 112.7L491.6 112.4L491.8 112.3L492.2 112.6L492.7 112.6L492.2 112.5L491.8 112.1L492.2 111.5L491.9 111.2L492.3 110.9L492.4 110.3L491.6 110.5L490.5 109.6L490.4 109.3L490.8 108.8L491.3 108.5L491.9 108.3L490.5 108.4L489.4 108.8L488.7 108.6L488.0 108.8L487.2 108.6L486.9 109.0L486.3 108.6L486.2 108.3L486.5 108.3L487.5 106.9L487.0 106.4L487.1 105.8L487.8 105.8L487.1 105.5L487.2 105.2L486.1 105.9L486.1 105.5L486.7 105.0L485.6 105.6L485.6 106.2L485.2 107.2L484.9 107.4L484.6 107.3L484.8 106.6L485.3 106.2L485.0 106.1L485.2 105.0L486.2 103.7L484.9 104.3L484.4 104.2L484.1 103.9L483.6 103.8L484.7 103.4L484.4 103.3L485.1 102.8L485.2 102.5L484.5 102.1L484.5 101.9L485.1 101.7L484.7 101.3L485.0 100.8L486.2 100.8L485.6 100.3L485.8 99.9L486.6 99.8L486.4 99.5L486.6 99.0L487.4 99.2L488.0 99.0L488.2 99.2L491.9 98.9L491.7 99.4L491.4 99.7L489.4 100.6L489.2 100.9L489.7 101.0L489.0 101.6L491.2 101.2L494.5 101.3L495.0 101.5L495.3 101.8L493.3 104.0L492.9 104.3L491.2 104.7L492.3 104.6L492.9 104.8L492.9 105.0L491.0 105.6L489.9 105.4L491.9 105.8L493.1 105.6L494.3 105.9L495.6 106.8L496.7 109.0L498.2 109.5L499.8 110.5L499.5 110.7L500.3 111.8L499.3 111.5L498.2 111.5L499.2 111.6L500.7 112.5L500.9 113.0L500.1 113.6L500.7 113.9L501.5 113.5L502.8 113.5L503.7 113.7L504.6 114.2L504.7 114.7L504.2 115.7L503.3 116.0L503.4 116.4L503.2 116.5L502.0 116.7L502.4 116.8L502.4 117.1L501.1 117.3L502.4 117.6L503.8 117.6L503.7 118.1L502.8 118.4L502.6 118.7L502.1 118.7L500.5 119.1L499.5 119.0L497.9 119.1L496.2 118.8L496.4 119.0L496.0 119.2L494.6 119.2L494.8 119.5L494.6 119.6L493.5 119.6L492.0 119.3L490.9 119.5L490.2 120.5L488.8 120.1L487.4 120.4L486.4 121.0L485.5 120.8L485.0 121.0L484.9 120.8L487.0 119.7L487.8 119.1L487.9 118.6L488.5 118.5L488.8 118.0L491.6 118.0L493.5 116.6ZM488.8 112.5L489.2 112.6L489.1 112.7L488.3 113.0L487.9 112.7L487.8 112.4L488.5 112.3ZM493.2 97.3L492.9 97.3L493.1 97.2L493.6 97.1ZM497.2 94.0L496.9 93.8L497.1 93.5L497.4 93.6ZM496.5 93.9L496.9 94.3L497.2 94.2L496.5 95.6L496.4 95.6L496.6 94.9L495.6 94.6L496.3 94.5L496.1 94.1L495.8 94.1L496.4 93.8L496.5 93.8ZM497.9 93.2L497.8 93.6L497.5 93.5L497.6 93.2ZM491.6 98.4L491.3 98.5L490.9 98.1L491.3 98.2ZM492.2 98.6L491.9 98.4L492.3 98.4ZM491.8 97.8L492.6 98.0L492.4 98.2L491.5 98.1L491.4 97.9L491.1 97.9L491.2 97.6L491.9 97.7ZM492.7 97.4L492.5 97.5L491.9 97.1L492.1 97.0ZM486.4 107.1L485.8 107.0L485.7 106.5L486.2 106.4ZM484.6 104.8L483.2 104.9L483.5 104.7L483.6 104.4L483.1 104.2L483.7 104.0L484.6 104.4ZM483.7 105.8L483.8 106.5L483.2 106.7L483.2 106.2L482.7 106.4L482.9 106.0ZM484.1 106.1L483.9 106.1L483.8 105.9L484.2 105.7L484.1 105.7L484.2 105.5L484.7 105.3ZM483.5 99.6L483.1 100.0L482.5 100.2L482.9 100.3L482.9 100.4L481.4 101.1L481.1 101.0L481.7 100.7L481.2 100.5L481.4 100.4L481.1 100.2L481.3 99.9L482.1 100.0L481.9 99.7L483.4 99.2ZM483.3 103.2L482.8 103.0L483.1 102.9ZM483.6 101.8L483.6 102.3L484.9 102.4L484.1 103.0L484.0 102.9L483.9 102.5L483.1 102.5L482.8 102.2L482.0 101.9L483.0 101.3L483.3 101.4ZM480.8 101.3L481.1 101.5L480.8 101.7L480.0 101.5ZM480.7 102.8L480.3 102.7L480.2 102.1L480.6 102.1ZM480.2 103.2L479.9 103.1L480.1 103.0ZM483.4 110.6L482.3 110.6L482.3 110.4L481.3 109.8L480.8 110.0L480.9 110.2L480.5 110.5L479.7 110.4L479.1 110.2L478.3 109.6L479.3 109.3L478.9 109.0L479.9 108.8L480.3 108.2L480.8 108.0L481.1 108.1L481.5 107.8L482.7 107.6L483.7 107.7L484.8 108.7L484.3 109.1L485.1 109.1L485.4 109.5L485.4 109.7L484.9 109.4L484.9 109.8L485.2 109.8L485.0 110.1L484.5 110.2L483.9 110.7ZM497.2 119.3L496.7 119.6L495.8 119.4L496.5 119.1Z"},{"code":"AE","name":"United Arab Emirates","d":"M650.1 183.9L650.3 184.1L650.4 185.6L649.5 186.2L649.3 185.9L649.3 185.7L649.1 185.6L648.8 185.9L648.7 187.5L649.1 187.6L649.3 188.0L647.9 188.3L648.0 188.8L647.2 190.6L647.2 191.5L647.0 191.7L640.1 190.9L637.5 187.8L637.6 187.3L637.8 187.5L638.0 187.5L638.1 187.9L638.4 188.2L639.3 188.1L640.4 187.7L643.7 187.9L645.1 187.4L646.0 186.0L649.2 183.5L649.5 182.8L649.8 182.9L649.7 183.8ZM650.1 184.9L650.0 184.8L649.9 185.0ZM642.2 187.5L641.8 187.4L642.4 187.1L642.5 187.2ZM643.8 187.7L643.0 187.7L643.6 187.5ZM645.2 187.0L644.9 186.9L645.1 186.8Z"},{"code":"UA","name":"Ukraine","d":"M601.9 128.6L600.1 128.7L599.6 129.1L598.8 129.2L598.1 129.6L597.5 129.5L596.7 129.7L595.5 129.8L593.5 131.2L594.1 130.7L593.9 130.3L593.5 130.7L592.9 130.9L593.0 131.5L593.3 132.1L593.2 132.1L592.8 132.0L592.8 131.7L592.5 131.5L591.9 131.5L591.6 131.3L590.2 130.9L589.8 130.9L589.6 131.2L589.1 131.3L588.5 131.0L586.6 131.2L584.9 130.7L584.7 130.6L585.3 130.5L585.4 130.3L584.1 130.0L586.3 130.2L586.9 129.8L586.3 130.0L585.5 129.8L585.2 129.4L585.2 128.9L584.7 128.3L585.1 129.0L585.0 129.7L584.1 129.7L584.2 129.4L583.7 129.8L582.1 130.0L581.8 130.7L580.6 131.8L579.0 132.1L578.9 132.5L579.1 132.6L579.2 133.3L578.4 132.9L576.8 133.2L576.7 133.4L575.9 133.2L575.2 132.8L576.0 132.7L576.0 132.3L576.6 131.8L576.6 131.6L577.2 131.3L577.4 131.0L577.2 130.2L577.8 130.1L577.9 130.4L578.1 130.2L579.0 130.4L579.2 130.3L579.6 130.5L580.3 130.3L579.8 130.0L579.8 129.6L579.7 129.3L578.9 128.9L578.8 128.1L577.7 127.6L577.9 126.8L577.7 126.4L577.1 126.4L576.7 126.0L576.1 125.9L575.9 126.0L575.4 125.7L573.5 125.0L572.6 125.3L571.6 125.3L571.0 125.6L570.1 125.7L569.8 126.3L567.9 126.5L566.4 127.0L565.3 126.4L564.5 126.5L562.4 126.3L561.7 126.0L561.0 126.4L560.7 126.0L560.2 125.9L559.6 125.6L559.3 125.2L559.0 125.2L559.0 124.8L559.5 124.5L560.1 123.5L560.9 123.6L560.5 123.2L560.6 122.9L560.4 122.3L560.5 122.1L563.2 120.1L563.9 120.1L564.2 119.7L563.9 119.1L564.3 118.9L563.1 117.7L563.0 117.0L563.9 117.0L565.0 116.3L569.1 116.2L572.4 116.6L572.8 117.0L573.8 117.1L573.9 117.3L574.3 117.0L575.2 117.0L576.3 117.1L576.6 117.4L577.6 116.9L578.3 117.5L580.4 117.3L580.9 117.7L581.5 117.9L581.7 117.6L581.4 117.0L581.6 116.8L582.6 115.8L584.2 115.7L585.7 115.8L586.1 115.7L586.5 115.2L587.5 115.3L588.4 115.1L590.0 115.1L590.5 115.3L591.0 116.0L591.7 116.5L591.7 116.7L591.0 116.8L591.4 117.7L591.2 117.9L592.6 118.1L593.5 118.0L593.8 118.4L594.2 118.4L594.5 119.2L594.4 119.7L594.9 120.2L596.3 120.1L596.8 120.4L597.7 120.6L599.8 120.1L600.5 120.8L601.5 121.3L602.0 121.0L603.8 121.6L604.5 121.5L604.8 121.8L606.1 122.2L606.9 122.2L607.0 123.0L606.4 123.5L605.8 123.7L606.0 123.9L606.7 124.1L606.1 124.2L605.7 124.7L606.2 124.9L606.4 125.3L606.3 125.5L606.6 125.6L606.1 126.6L603.7 126.6L603.0 127.1L602.3 127.3L601.9 128.0L602.1 128.1ZM585.4 130.9L584.2 130.8L584.0 130.5L584.4 130.7Z"},{"code":"UG","name":"Uganda","d":"M590.4 252.6L582.2 252.6L581.0 252.8L579.8 253.8L579.5 253.4L578.9 253.6L578.8 252.5L579.2 249.7L579.8 248.7L579.8 247.9L580.5 247.5L580.9 246.9L581.3 246.8L583.3 244.7L583.4 244.5L583.1 244.1L581.9 243.7L582.3 242.5L582.0 242.2L582.4 241.2L582.2 241.0L582.8 240.4L583.3 240.2L584.1 240.5L584.8 240.2L585.2 240.7L585.7 240.9L586.2 240.4L588.0 240.0L588.4 240.3L589.3 240.3L590.6 239.1L591.1 240.2L591.8 240.6L591.9 241.8L592.2 242.5L592.6 242.7L593.1 243.6L593.3 245.6L592.8 246.4L592.8 246.8L592.0 247.3L590.5 249.6Z"},{"code":"TM","name":"Turkmenistan","d":"M649.3 143.5L652.0 143.6L652.3 143.4L652.0 143.1L651.9 142.1L652.8 141.4L654.2 141.2L654.7 140.5L655.9 141.0L655.1 140.1L655.4 140.0L655.9 140.0L656.2 139.7L657.0 140.3L657.8 140.4L658.3 140.9L659.6 141.0L660.0 141.2L659.8 141.8L660.5 142.2L660.2 142.4L660.4 142.8L660.2 143.3L661.2 143.7L663.3 143.8L664.0 143.6L665.1 144.1L665.6 145.1L666.3 146.0L666.6 147.0L670.0 149.1L671.1 149.6L671.5 149.5L675.0 151.4L675.9 151.4L677.5 152.0L677.7 152.2L677.4 152.6L677.4 153.7L676.3 153.6L675.4 153.2L675.0 153.4L674.8 154.0L673.6 154.0L672.8 154.3L672.0 156.3L670.7 157.2L668.3 157.6L668.5 158.0L668.2 158.6L667.2 159.1L666.2 159.3L665.3 158.6L664.3 158.7L663.6 158.2L663.4 158.2L663.3 157.5L663.1 157.3L663.2 156.7L663.0 155.5L660.9 155.6L660.2 154.7L658.5 154.0L658.1 153.3L656.8 152.9L655.4 152.9L654.6 152.5L652.9 152.1L652.8 151.7L652.5 151.5L650.5 151.4L650.1 151.8L647.7 151.9L646.4 152.6L645.9 153.4L644.5 153.8L643.8 153.7L643.5 152.2L643.6 149.6L643.2 148.9L642.2 148.6L641.8 148.8L641.7 148.4L642.0 147.9L642.9 148.1L642.6 147.7L642.6 147.1L641.3 146.9L641.2 147.2L641.4 147.5L640.8 146.7L640.6 145.9L641.2 144.2L641.7 144.8L643.0 144.8L643.7 145.2L645.0 145.1L644.9 144.7L645.8 144.6L645.9 144.1L644.3 143.0L643.5 141.4L641.8 141.5L641.3 141.8L640.8 142.5L641.0 142.6L640.9 143.8L640.0 142.3L641.5 141.4L644.3 140.9L646.3 141.8L647.8 143.5Z"},{"code":"TR","name":"Turkey","d":"M569.3 146.5L568.5 146.5L569.1 146.3ZM610.7 143.0L611.5 143.2L611.8 143.0L613.2 143.2L613.6 142.8L614.1 142.9L615.2 143.8L615.8 143.9L616.4 144.5L616.6 145.0L616.2 145.6L616.6 146.5L616.4 146.6L617.2 146.8L618.4 146.9L619.5 147.8L618.9 147.5L618.5 147.7L618.4 148.4L617.4 148.5L617.8 149.1L617.8 149.6L618.1 149.9L618.1 151.0L618.5 151.2L617.9 152.3L618.8 152.7L618.9 153.5L619.5 153.9L619.4 154.3L618.9 154.2L618.1 154.7L617.6 153.8L616.5 154.0L614.1 153.7L613.0 154.3L612.5 153.9L610.7 154.4L608.5 154.4L606.7 155.1L605.0 155.4L603.4 155.4L602.5 155.0L601.8 154.9L599.8 155.5L598.8 155.5L598.5 155.2L597.8 155.1L597.4 156.0L597.7 156.6L597.0 156.8L596.9 157.2L596.3 157.6L595.7 157.4L595.9 157.2L595.5 156.4L596.5 155.5L596.5 155.1L596.1 154.9L594.8 155.7L594.4 155.7L592.5 155.1L589.9 156.7L587.5 157.1L586.3 156.7L585.4 155.8L583.6 155.1L581.7 155.0L581.2 156.5L580.6 156.4L579.2 156.8L577.9 156.4L577.4 155.4L577.3 155.4L576.8 155.5L575.5 155.1L575.2 155.4L574.7 155.6L574.9 155.3L573.7 155.5L573.2 155.4L574.7 155.1L575.3 154.5L572.7 154.7L572.8 154.3L573.4 154.2L573.4 154.0L572.6 153.6L572.2 152.9L572.6 152.8L572.6 152.1L570.1 151.3L570.4 151.1L570.3 150.4L570.5 150.4L570.9 150.6L571.1 151.2L571.3 151.0L571.6 151.1L572.4 150.9L571.8 150.8L571.4 150.2L572.0 149.8L571.5 149.6L571.6 149.2L571.2 148.7L571.7 148.0L569.6 148.3L569.8 146.9L570.2 146.8L571.3 145.9L572.8 145.7L573.3 146.1L573.9 146.0L574.3 145.9L574.0 145.6L574.3 145.6L574.6 145.6L574.6 145.9L577.4 145.9L577.5 145.8L576.8 145.5L577.2 145.3L579.6 144.9L578.3 144.8L577.6 144.5L577.5 144.3L577.7 143.7L579.8 143.9L580.9 143.8L582.2 144.1L583.3 144.0L583.9 143.5L586.2 142.4L588.8 141.7L592.7 141.8L593.4 141.6L593.7 141.7L593.7 142.0L594.1 142.4L594.8 142.7L596.1 142.6L596.5 143.2L597.1 143.6L598.1 143.4L598.8 143.8L602.3 144.5L605.1 144.0L606.2 144.4L607.4 144.4L609.6 143.6ZM574.7 141.8L574.6 142.1L575.2 142.9L577.5 143.7L577.2 144.3L576.7 144.4L575.1 144.1L574.5 144.3L573.3 144.4L572.7 145.1L571.4 145.6L569.9 146.7L570.0 146.1L571.4 145.3L569.6 145.3L569.4 145.0L570.2 144.4L570.2 143.7L571.0 143.3L570.9 142.8L570.2 142.5L570.2 142.3L570.7 142.2L571.0 141.8L572.7 141.5L573.4 141.9Z"},{"code":"TN","name":"Tunisia","d":"M530.7 164.5L530.5 165.9L530.8 166.2L530.7 166.4L528.9 167.3L527.9 168.2L527.4 168.3L527.0 168.9L527.4 170.2L527.2 170.6L526.4 171.7L525.4 172.1L524.1 167.3L522.2 166.1L521.6 164.8L520.6 164.2L520.0 162.8L520.0 162.1L522.0 160.5L522.4 159.3L522.0 157.7L522.3 156.3L521.9 155.9L522.9 155.1L522.9 154.8L523.5 154.6L524.4 154.1L525.8 153.7L526.2 153.8L526.1 154.1L526.2 154.3L526.4 154.2L526.3 154.0L527.2 154.1L527.2 154.5L527.6 155.0L527.4 155.2L527.8 155.3L528.2 154.9L529.5 154.4L529.7 154.9L528.8 155.9L528.1 156.4L527.9 156.7L528.2 157.5L529.3 158.1L529.4 158.9L529.7 159.2L528.5 160.6L527.0 161.6L526.8 162.2L527.5 163.1L527.9 163.2L528.6 163.2L528.6 163.6L529.1 163.6L529.2 163.3L529.6 163.5L529.7 164.0L530.0 164.1L529.9 164.3ZM530.1 160.4L529.7 160.6L530.0 160.2ZM529.2 163.1L528.6 163.0L528.7 162.6L529.4 162.8Z"},{"code":"TT","name":"Trinidad and Tobago","d":"M338.0 221.2L337.9 221.1L338.1 220.9L338.6 220.8ZM337.3 223.9L334.9 224.0L336.0 223.5L336.1 222.7L335.6 222.4L337.1 222.1L337.6 222.1L337.2 222.5L337.4 223.4Z"},{"code":"TO","name":"Tonga","d":"M32.9 304.6L33.1 304.5L32.9 304.8L32.4 304.4L32.5 304.3ZM36.1 298.0L36.0 298.2L35.8 298.1L36.1 297.9ZM33.6 304.9L33.6 305.3L33.4 305.0Z"},{"code":"TG","name":"Togo","d":"M502.4 221.7L502.1 222.4L502.0 223.2L503.5 224.2L503.7 225.9L504.3 226.7L504.3 232.0L504.1 232.0L504.3 233.0L504.7 233.8L503.2 234.3L502.6 233.7L502.0 233.4L501.4 232.3L501.7 231.0L501.4 230.8L501.3 230.5L501.6 230.1L501.6 228.8L501.8 228.6L501.0 227.4L501.3 227.2L501.4 225.8L501.1 225.5L500.6 225.6L500.9 225.2L500.7 225.1L500.9 225.0L501.0 223.5L499.8 222.4L500.0 221.6L499.8 221.3L501.3 221.8Z"},{"code":"TL","name":"East Timor","d":"M835.1 271.0L834.9 271.4L834.7 271.3ZM833.5 274.5L833.2 273.8L833.6 273.7L833.7 273.3L833.2 273.3L833.1 273.1L833.8 272.3L835.5 271.9L837.7 271.8L838.6 271.4L839.5 271.7L838.4 272.5L834.4 273.9ZM830.8 274.1L831.9 273.7L831.4 274.3L830.9 274.3Z"},{"code":"TH","name":"Thailand","d":"M773.6 219.9L773.6 220.2L773.4 220.1ZM773.1 219.1L772.8 219.1L772.7 218.7ZM762.4 229.6L762.1 230.0L762.2 228.9L762.5 229.2ZM767.0 197.6L767.0 197.8L767.5 197.4L768.1 198.0L768.1 198.2L767.7 199.1L768.0 199.6L768.7 199.7L769.2 199.4L769.9 199.6L770.1 201.1L769.5 202.5L769.7 203.2L769.1 204.7L769.2 204.8L769.8 204.9L771.2 203.9L771.4 203.5L772.3 203.1L773.5 203.7L773.8 204.1L774.8 203.5L775.1 203.0L775.4 202.9L775.4 202.5L777.2 202.8L778.5 204.4L779.3 205.0L779.5 205.4L779.3 206.5L779.5 207.6L780.1 208.3L781.1 208.8L781.1 209.2L781.7 209.6L781.3 210.7L781.5 211.5L781.3 212.5L780.2 213.3L779.9 213.0L779.4 212.8L777.3 213.0L776.3 212.8L775.2 213.1L774.4 213.6L773.5 215.0L772.9 215.1L773.3 217.3L774.0 218.0L774.0 218.8L774.5 219.8L773.6 218.5L773.4 218.8L772.7 218.1L772.6 218.2L771.6 217.4L771.3 217.3L770.5 217.5L769.1 217.4L769.2 215.4L768.3 215.0L767.3 215.2L766.7 215.6L766.6 215.9L766.9 216.4L766.6 217.3L766.6 218.6L765.7 220.5L765.3 221.9L764.4 223.4L764.4 224.9L764.8 225.7L764.7 226.1L765.1 226.2L766.2 226.1L766.6 227.9L767.0 228.3L767.1 228.1L767.4 228.7L768.1 231.4L767.8 231.2L767.7 230.6L767.4 230.5L767.5 230.1L767.4 230.0L767.1 230.1L767.1 230.4L767.8 231.5L768.2 231.5L769.4 232.3L770.7 232.3L771.5 233.3L772.3 233.9L771.7 235.0L771.1 235.1L770.8 234.8L770.0 235.1L769.6 235.5L769.3 235.1L769.5 234.6L769.5 233.9L769.0 233.9L768.7 233.3L767.6 233.1L767.4 232.8L767.1 232.8L767.0 233.4L765.9 232.3L765.9 231.7L765.5 231.4L765.6 231.0L765.0 231.0L764.7 230.4L764.5 230.1L764.2 230.1L764.1 229.7L763.4 229.2L763.2 228.7L762.9 228.5L762.3 228.9L762.0 228.3L762.0 227.4L763.3 223.3L763.4 222.5L764.5 221.4L765.6 219.6L765.1 217.7L764.6 217.2L764.3 216.4L764.5 215.9L764.4 214.6L763.8 213.8L762.9 213.0L761.9 211.4L761.8 210.8L762.8 210.4L762.9 208.6L763.5 208.3L763.7 207.8L763.6 207.7L763.1 207.9L762.5 206.2L760.6 204.1L760.6 203.8L760.4 202.9L759.9 202.7L759.7 202.3L760.7 202.1L760.5 201.2L760.8 200.7L760.8 199.8L761.4 199.1L762.3 199.2L763.8 199.0L764.2 198.2L764.9 198.2L765.3 198.1L765.2 197.5L765.9 197.6L766.4 197.4ZM766.9 225.3L766.8 225.6L766.6 225.7L766.5 225.4ZM765.8 233.2L765.6 233.0L765.7 232.7ZM762.9 229.5L762.7 229.1L762.9 229.2ZM762.2 226.7L762.0 226.7L762.1 226.4ZM764.2 230.4L764.3 230.7L764.1 230.5L764.1 230.3Z"},{"code":"TZ","name":"United Republic of Tanzania","d":"M605.3 265.9L605.5 266.5L605.3 266.6L604.5 265.9L604.5 265.3L604.8 264.7ZM606.3 262.6L606.3 263.5L606.0 264.0L605.7 263.8L605.8 262.7ZM587.8 274.3L586.5 273.6L585.2 273.3L585.1 273.1L584.5 273.0L584.1 272.5L583.6 272.2L582.6 272.0L582.2 271.6L580.6 268.1L579.2 267.1L578.8 266.3L578.6 265.5L579.0 264.8L578.2 262.6L578.4 261.5L579.2 261.5L579.9 261.1L581.1 259.3L582.2 258.3L582.1 257.7L581.2 257.5L581.1 257.3L581.3 256.9L581.1 256.8L581.4 256.3L582.2 256.0L582.3 255.5L582.2 254.0L581.4 253.1L581.4 252.7L582.2 252.6L590.6 252.6L600.4 257.9L600.5 258.4L600.3 259.0L604.6 262.1L603.5 265.6L603.7 266.3L604.8 267.6L605.3 267.7L605.5 268.1L604.8 269.4L604.8 270.1L604.9 270.0L605.1 270.1L605.2 270.7L604.8 271.8L605.3 272.8L605.2 273.1L605.7 273.7L605.7 274.3L606.1 275.6L605.9 275.8L606.9 276.2L607.9 277.0L606.6 277.9L604.9 278.7L603.5 278.9L602.6 279.4L601.8 279.1L601.1 279.1L600.6 279.9L599.7 280.2L598.6 279.8L597.8 280.1L596.8 280.2L595.8 279.5L595.4 279.5L594.8 279.9L593.2 279.8L593.0 279.4L592.7 279.2L592.3 278.6L592.4 277.8L592.2 276.4L592.1 275.9L591.5 275.1L590.7 274.5L590.5 274.9L590.4 274.9L589.1 274.8L588.9 274.5ZM605.9 270.6L605.6 270.5L606.4 269.7L606.2 270.4Z"},{"code":"TJ","name":"Tajikistan","d":"M680.7 154.2L680.8 153.4L682.1 152.0L682.3 151.5L681.6 150.8L681.5 150.3L681.7 149.7L680.5 149.5L680.4 149.1L679.6 148.9L679.8 148.3L680.6 147.9L682.6 148.1L682.9 147.8L683.0 147.3L683.6 147.1L683.5 146.8L683.9 146.7L683.0 146.5L684.7 146.4L684.6 146.1L684.8 146.0L684.6 145.4L685.0 144.9L685.9 145.2L687.4 144.6L687.7 144.2L688.7 145.0L687.7 145.9L688.1 146.1L688.3 146.3L689.2 146.3L689.2 146.4L688.4 146.7L688.0 147.0L687.9 146.8L686.6 146.4L685.4 146.6L685.3 147.1L684.8 147.0L684.7 147.1L684.6 147.5L684.8 148.1L688.0 148.0L688.8 148.4L690.6 147.9L690.7 148.2L691.3 148.4L691.4 148.8L692.1 148.6L692.6 148.9L693.0 148.6L693.5 148.5L695.0 148.5L696.4 148.3L696.3 148.9L696.8 149.5L696.5 149.8L696.8 150.5L697.4 150.7L697.7 150.3L698.1 150.3L699.5 150.9L699.4 151.5L699.8 152.6L699.7 153.1L700.3 153.6L699.7 154.0L699.1 153.6L698.3 153.5L696.7 154.0L696.3 153.9L696.6 153.5L695.7 153.4L694.4 153.9L693.8 154.5L693.0 154.7L691.5 155.4L691.1 155.4L690.7 155.0L690.5 154.3L690.9 152.3L690.1 152.3L690.2 151.6L690.0 151.3L689.0 150.9L688.3 151.2L687.2 152.2L687.3 152.9L687.2 153.1L685.3 153.2L685.1 153.6L685.1 154.1L684.8 154.3L683.8 153.8L681.5 154.8L681.2 154.7ZM688.5 147.3L688.2 147.4L688.0 147.2Z"},{"code":"TW","name":"Taiwan","d":"M822.7 191.7L822.4 192.3L822.2 193.5L822.0 193.4L821.5 192.4L820.8 191.9L820.2 190.5L820.4 189.0L822.8 185.5L824.2 184.8L824.9 185.3L825.1 185.6L824.9 186.0L824.9 186.8L824.3 188.0L823.7 190.3ZM815.8 186.8L815.8 187.1L815.5 187.0Z"},{"code":"SY","name":"Syria","d":"M595.7 157.4L596.4 157.6L596.5 157.4L596.9 157.2L597.0 156.8L597.7 156.6L597.4 156.0L597.8 155.1L598.5 155.2L598.8 155.5L599.8 155.5L601.8 154.9L602.5 155.0L603.4 155.4L605.0 155.4L606.7 155.1L608.5 154.4L610.7 154.4L612.5 153.9L613.0 154.3L611.4 155.7L610.4 155.9L610.1 156.2L610.0 157.0L610.3 158.1L609.9 159.0L609.9 160.4L609.3 161.2L603.4 164.0L598.2 166.7L597.0 166.5L595.4 165.6L595.7 165.1L595.4 164.1L596.1 163.4L595.8 163.2L595.9 163.0L596.2 162.8L597.0 162.8L596.7 162.5L597.6 161.8L597.3 161.2L596.9 161.1L597.2 160.8L597.0 160.7L595.9 160.7L595.7 159.9L595.8 159.2L595.7 158.7L595.4 158.3Z"},{"code":"CH","name":"Switzerland","d":"M525.4 127.5L525.7 127.6L525.3 128.7L526.3 128.8L527.0 129.2L527.6 128.9L527.9 129.1L527.8 130.0L526.9 129.9L526.8 130.2L527.0 130.8L526.8 130.8L526.5 130.5L525.4 130.6L525.1 130.2L524.8 130.1L524.7 130.7L524.0 131.4L524.1 131.7L523.9 131.9L523.4 131.4L523.5 131.2L522.6 130.8L522.5 130.3L521.6 130.7L521.7 131.0L520.8 131.6L520.1 131.5L518.8 131.7L518.1 131.0L518.2 130.7L518.0 130.4L517.1 130.3L516.6 130.6L516.7 130.8L516.5 130.9L515.9 131.0L516.3 130.7L516.3 130.4L516.2 130.3L516.4 129.8L517.1 129.5L517.2 129.0L517.8 128.8L518.5 128.2L518.7 128.0L518.4 127.8L518.8 127.6L519.4 127.7L520.3 127.3L522.5 127.3L522.8 127.2L522.4 127.1L522.9 126.8L523.7 127.2L524.5 127.1Z"},{"code":"SE","name":"Sweden","d":"M550.9 100.9L550.2 101.2L550.1 101.8L550.4 102.0L549.3 102.6L548.9 103.1L548.4 103.3L548.8 102.9L548.3 102.4L548.4 101.6L549.4 100.9L550.1 100.9L550.4 100.7ZM544.1 104.9L543.8 105.0L543.7 104.8L543.8 104.2L545.3 102.2L545.6 102.2ZM530.4 97.8L530.6 98.1L531.0 98.1L531.5 97.2L531.1 96.4L531.8 95.7L532.5 95.6L533.3 95.1L533.6 94.2L532.8 92.7L533.9 92.6L534.3 91.8L532.4 90.9L532.8 89.4L532.3 88.7L532.3 87.8L532.6 87.6L532.0 86.8L532.6 86.3L532.5 86.1L534.1 85.0L535.2 84.8L537.2 85.0L537.7 84.6L537.5 83.8L536.4 83.5L538.6 81.7L539.0 80.4L538.8 79.5L540.1 79.4L541.3 79.1L541.1 78.6L543.7 77.1L543.8 76.9L543.0 76.2L543.2 76.0L543.9 75.9L544.8 75.0L546.2 74.4L547.8 74.8L548.5 74.2L548.4 73.3L549.0 73.3L553.3 73.8L554.0 73.5L553.3 73.3L554.0 73.0L554.3 72.5L553.6 72.1L555.7 72.2L555.8 72.4L558.7 73.4L560.9 73.8L561.6 74.0L561.8 74.4L563.0 74.8L562.7 75.0L562.8 75.7L562.5 76.1L563.3 76.2L563.4 76.4L563.0 76.7L563.0 77.0L564.0 77.8L563.6 78.4L563.2 78.6L563.2 79.2L563.8 79.5L564.4 80.4L563.2 80.3L561.6 80.5L560.7 80.2L560.1 80.4L559.7 80.2L559.3 80.9L558.9 80.9L559.1 81.0L558.5 81.1L558.5 81.2L558.3 81.4L557.5 81.4L557.4 81.5L557.6 81.8L557.1 81.6L557.5 82.1L556.4 82.9L557.4 83.8L556.0 84.6L555.4 85.4L553.1 86.0L552.6 86.4L552.0 86.3L552.0 86.5L551.6 86.4L550.8 87.0L550.2 86.9L550.3 87.1L549.6 87.1L549.4 87.4L548.8 87.6L549.3 87.6L549.2 87.9L548.5 88.1L547.7 87.9L547.9 88.3L547.7 88.5L548.1 88.6L547.1 89.0L546.4 88.9L546.3 89.0L546.5 89.3L547.0 89.6L546.7 89.7L546.3 90.5L546.6 91.0L545.9 90.9L545.7 91.3L546.0 93.5L546.9 93.7L547.1 94.0L547.9 93.8L548.4 94.3L549.5 94.7L549.4 94.9L550.1 95.1L550.6 95.8L550.6 96.0L549.5 96.5L547.9 97.0L548.4 97.1L549.5 96.9L549.6 97.1L549.1 97.2L548.8 97.6L545.3 98.8L543.2 98.8L544.8 99.0L545.1 99.2L544.4 99.4L544.7 99.9L544.5 100.1L544.5 100.7L544.3 100.7L544.1 101.0L544.4 101.8L543.9 102.4L544.1 102.9L542.7 105.1L542.2 105.3L541.7 105.2L539.2 105.3L539.3 105.6L538.8 105.5L537.9 106.1L537.9 106.3L538.2 106.9L537.8 107.2L536.8 107.1L535.5 107.3L534.4 107.2L534.6 106.3L533.3 104.9L534.1 105.0L533.8 104.5L534.3 104.5L534.5 104.3L534.4 104.1L533.9 103.9L533.1 103.3L532.1 101.9L531.9 102.0L531.7 101.3L531.3 101.2L531.2 100.6L530.8 100.5L530.5 100.2L530.5 99.6L530.0 99.5L529.7 97.9L529.9 97.7ZM551.1 100.7L551.0 100.8L550.8 100.7L551.0 100.5L551.6 100.6ZM549.1 97.8L548.9 97.9L549.0 97.7L549.3 97.6ZM549.6 96.7L549.5 96.6L549.9 96.5Z"},{"code":"SZ","name":"eSwatini","d":"M585.2 316.9L585.5 317.1L585.6 319.2L585.3 319.1L585.2 320.4L583.9 320.4L582.8 319.9L582.4 319.1L582.1 319.0L582.1 318.2L582.9 317.0L583.7 316.4L585.0 317.0Z"},{"code":"SR","name":"Suriname","d":"M355.6 236.2L354.8 237.1L354.8 238.4L355.1 239.5L356.0 240.7L355.5 241.9L355.5 242.7L354.9 243.7L354.2 244.0L354.1 243.7L353.7 243.7L353.4 243.3L352.3 243.7L351.4 243.8L350.8 243.5L350.3 244.2L350.9 244.7L350.8 245.2L348.8 244.8L347.5 242.6L347.2 241.3L346.3 241.2L346.3 240.9L345.2 239.7L345.2 239.2L345.7 238.0L345.6 237.6L345.7 237.4L346.1 237.1L347.2 237.0L347.4 236.6L347.2 236.2L347.5 235.7L347.8 234.7L348.1 234.6L350.0 234.8L350.8 235.1L350.9 235.3L350.9 234.8L351.1 234.6L353.8 234.6L355.1 234.8L355.9 235.0L355.9 235.5Z"},{"code":"SS","name":"South Sudan","d":"M590.6 239.1L589.3 240.3L588.4 240.3L588.0 240.0L586.2 240.4L585.7 240.9L585.2 240.7L584.8 240.2L584.1 240.5L583.1 240.2L582.2 241.0L582.0 240.7L581.6 240.7L581.4 240.1L580.5 239.7L579.1 238.2L578.8 238.0L577.9 238.7L576.6 238.4L575.8 238.9L575.2 238.8L574.1 238.0L573.3 237.2L572.7 236.4L572.4 235.2L570.7 234.4L570.2 233.4L570.3 232.9L569.0 231.8L567.4 230.9L567.2 230.5L567.3 230.1L567.2 229.9L566.3 229.0L564.8 228.6L564.6 228.4L564.6 227.8L564.4 227.7L564.6 227.4L565.4 227.1L565.8 225.8L566.1 225.4L566.1 224.8L566.7 224.1L566.8 223.5L567.2 223.4L569.0 223.2L569.1 223.8L571.1 225.6L572.2 225.2L574.3 225.2L574.8 226.0L576.9 226.0L576.9 225.6L577.3 225.3L578.6 224.8L578.9 224.4L578.9 224.1L580.0 223.5L582.0 224.9L583.1 224.8L584.4 223.7L585.2 222.5L586.5 221.4L586.2 220.8L586.2 219.8L585.5 219.0L587.3 219.0L587.3 218.5L588.5 218.5L588.2 220.1L588.5 222.0L588.3 222.3L589.0 222.5L590.4 223.8L590.6 224.6L590.3 225.5L590.9 225.6L590.9 227.6L590.9 228.0L590.5 228.2L588.7 228.3L588.0 229.6L588.6 230.0L589.8 230.2L590.4 230.6L590.8 231.4L592.6 232.8L593.3 234.9L594.0 235.8Z"},{"code":"SD","name":"Sudan","d":"M590.9 225.6L590.3 225.5L590.6 224.6L590.4 223.8L589.0 222.5L588.3 222.3L588.5 222.0L588.2 220.1L588.5 218.5L587.3 218.5L587.3 219.0L585.5 219.0L586.2 219.8L586.2 220.8L586.5 221.4L585.2 222.5L584.4 223.7L583.1 224.8L582.0 224.9L580.0 223.5L578.9 224.1L578.9 224.4L578.6 224.8L577.3 225.3L576.9 225.6L576.9 226.0L574.8 226.0L574.3 225.2L572.2 225.2L571.1 225.6L569.1 223.8L569.0 223.2L568.8 223.1L566.8 223.5L566.7 224.1L566.1 224.8L566.1 225.4L565.8 225.8L565.4 227.1L564.6 227.4L564.4 227.7L563.1 227.5L562.8 227.3L562.6 226.5L563.0 225.9L563.1 224.7L562.2 223.2L561.0 221.9L561.1 220.8L560.2 220.1L560.2 219.1L559.9 218.9L559.6 217.4L558.5 217.3L558.2 217.0L558.6 216.2L559.3 215.6L559.0 214.4L560.1 213.5L559.7 212.5L560.5 212.0L560.7 211.3L561.2 210.9L561.2 210.0L561.6 209.5L563.9 209.5L563.9 198.5L566.6 198.4L566.6 193.3L583.2 193.3L583.7 192.8L584.0 192.9L583.8 193.3L598.3 193.3L598.5 194.4L599.4 195.6L599.4 195.8L599.1 195.6L599.0 195.9L599.3 197.0L599.2 198.1L599.3 199.5L599.9 201.5L600.6 201.8L601.9 203.0L602.1 202.9L603.0 203.6L602.0 204.7L600.1 205.3L599.8 206.0L598.7 206.0L598.4 207.1L598.4 208.0L597.1 211.0L597.4 213.2L597.0 214.9L596.4 216.2L596.3 217.1L595.1 217.5L593.6 219.5L593.2 220.9L593.2 222.0L592.7 222.3L592.2 222.0L591.6 222.5L591.4 222.9L591.5 223.7Z"},{"code":"LK","name":"Sri Lanka","d":"M713.3 225.2L713.1 225.2L713.0 224.9ZM713.0 226.7L713.1 226.9L712.7 226.5ZM713.3 224.7L714.0 224.7L715.2 225.9L716.5 227.7L716.6 228.1L717.0 228.3L717.1 229.0L718.3 231.2L718.3 232.2L717.7 233.4L716.8 234.0L715.3 234.6L714.0 234.5L713.6 234.1L713.0 232.4L712.6 228.9L712.7 228.6L712.7 229.3L712.8 229.2L713.1 227.1L713.6 226.3L713.6 225.3L714.5 225.6L714.0 225.2L713.5 225.1L713.2 224.9Z"},{"code":"ES","name":"Spain","d":"M504.3 150.3L503.7 150.2L503.8 150.1ZM508.4 147.4L509.1 147.5L509.2 147.7L508.7 148.5L508.2 148.7L507.5 148.5L507.2 148.1L506.7 148.2L506.3 148.0L507.7 147.1L508.5 147.0ZM511.4 147.3L510.3 147.0L510.3 146.7L511.3 146.8L511.5 147.1ZM503.9 149.7L503.8 149.8L503.3 149.7L503.6 149.3L504.3 149.2ZM495.2 138.1L495.4 138.4L496.2 138.5L496.1 139.0L496.2 139.1L496.5 138.9L498.0 139.3L498.4 139.7L499.2 139.6L499.9 140.0L501.7 140.0L501.9 139.6L503.6 140.0L503.9 140.6L504.5 140.4L505.3 140.8L505.9 140.6L507.1 140.9L507.7 140.6L508.6 140.6L508.8 141.0L508.4 141.1L508.4 141.3L508.6 141.5L508.7 141.9L505.6 143.6L502.8 144.2L501.9 144.8L502.4 145.0L501.6 145.3L499.1 148.1L499.5 149.3L500.5 150.1L498.6 151.2L497.8 152.6L498.1 153.0L496.5 153.2L495.6 153.6L494.4 155.2L493.5 155.1L492.6 155.4L488.4 155.3L487.5 155.9L486.2 156.1L485.7 156.9L485.0 157.1L483.9 156.7L483.4 156.1L483.3 155.7L483.0 155.6L482.9 155.3L483.4 154.8L482.9 155.1L481.6 154.1L481.7 153.9L481.4 154.1L480.3 154.2L480.0 153.1L480.1 152.7L480.8 152.0L481.3 151.9L481.4 151.6L481.0 151.6L480.4 150.9L480.6 150.2L481.2 149.7L481.3 149.3L480.9 149.1L480.4 148.3L479.9 147.8L481.0 147.7L481.4 147.4L481.6 146.8L481.2 146.5L481.8 146.0L481.8 144.9L481.5 144.3L483.4 142.9L483.2 142.7L482.6 142.6L482.4 141.9L480.9 141.8L480.3 142.2L478.9 142.0L478.3 142.2L478.1 142.0L478.3 141.7L478.0 141.4L476.4 141.9L476.3 141.5L476.8 141.0L476.5 141.0L476.7 140.7L476.5 140.5L476.5 140.1L475.9 140.2L476.2 139.7L475.4 139.2L475.5 138.7L476.3 138.3L477.7 138.1L478.0 138.0L478.0 137.7L479.5 137.2L481.2 137.7L484.4 137.5L487.9 138.1L490.4 137.8L491.9 138.2L492.3 138.0L493.8 138.3ZM456.4 176.8L456.2 177.4L455.6 177.8L454.9 176.9L457.0 176.3ZM463.4 175.5L463.0 175.6L463.1 175.2L464.1 174.6L464.1 175.2ZM462.1 177.4L461.8 177.7L461.4 177.6L462.0 177.3L462.7 176.0L463.0 175.9L463.1 176.3L462.9 177.2ZM458.9 177.4L458.8 178.3L458.3 178.4L457.8 178.1L457.8 177.8L458.2 177.4ZM454.2 177.8L453.8 177.5L454.0 177.3L454.4 177.5ZM452.3 178.3L452.0 178.7L451.6 178.4ZM452.4 176.6L452.0 175.9L452.2 175.6L452.5 175.6L452.7 176.0Z"},{"code":"KR","name":"South Korea","d":"M837.7 152.6L837.8 152.3L838.9 151.3L841.4 151.2L841.8 151.1L842.3 150.4L843.0 151.6L844.9 153.9L845.1 154.5L845.3 155.3L845.1 157.1L845.5 157.1L845.5 157.3L845.1 158.5L844.6 159.3L843.9 159.5L842.7 159.5L842.5 159.7L842.5 160.1L841.6 159.9L841.4 159.7L840.6 159.9L840.4 160.1L840.6 160.3L840.6 160.5L840.4 160.6L840.1 160.2L839.7 160.2L839.9 160.7L839.5 161.2L839.1 160.9L839.3 160.4L838.4 161.2L838.0 161.0L837.4 161.5L837.3 161.1L836.7 160.6L837.4 160.6L837.3 160.4L837.6 160.2L837.1 160.2L836.8 159.4L837.3 158.5L837.6 158.3L837.3 158.1L837.9 157.8L838.0 157.5L837.7 157.4L837.8 157.2L837.4 156.8L837.3 155.4L836.5 155.4L836.4 155.2L836.6 155.0L837.3 154.6L838.1 154.8L838.3 155.1L838.6 154.8L838.3 154.7L838.0 154.1L838.1 153.9L837.7 153.5L837.5 152.8ZM843.3 160.3L843.1 160.5L842.6 160.1L843.3 159.7ZM841.5 160.3L841.5 160.5L841.0 160.5L840.9 160.1L841.1 160.0ZM836.6 161.4L836.5 161.4L836.3 161.2L836.7 160.9L836.9 161.0L836.9 161.3ZM837.4 152.7L837.4 153.1L837.2 153.0L837.0 152.6L837.1 152.5ZM838.0 161.5L838.1 161.6L837.8 161.6L837.7 161.3ZM840.8 160.8L840.6 160.7L840.8 160.6ZM837.1 155.9L837.1 156.1L836.9 156.0L836.8 155.6ZM836.5 160.5L836.3 160.5L836.0 160.1L836.2 160.0ZM849.1 153.4L848.8 153.3L849.1 153.2ZM836.9 164.4L836.6 164.4L836.4 164.1L836.9 163.7L838.0 163.5L838.5 163.8L837.9 164.2Z"},{"code":"ZA","name":"South Africa","d":"M578.3 307.2L579.1 307.1L580.5 307.5L582.4 307.5L583.4 307.7L584.1 310.5L584.8 311.6L585.2 312.8L585.2 316.9L585.0 317.0L583.8 316.4L583.2 316.6L582.1 318.1L582.2 319.0L582.4 319.1L582.8 319.9L583.4 320.2L584.6 320.4L585.2 320.4L585.3 319.1L587.7 319.2L586.8 322.7L586.3 323.5L585.4 324.3L584.7 324.6L583.6 325.7L580.8 329.8L576.9 333.2L574.3 335.2L572.2 336.4L571.0 336.9L568.8 337.0L568.4 337.3L568.4 337.7L568.2 337.7L566.7 337.6L566.2 338.1L565.6 338.1L563.2 337.6L562.0 337.9L560.1 337.7L559.3 337.8L558.1 338.6L556.0 338.6L554.7 338.8L553.4 339.7L552.4 339.6L551.5 339.2L551.5 338.9L550.9 338.5L550.2 338.6L550.2 337.9L550.0 337.9L549.3 337.9L549.2 338.5L548.9 337.8L548.9 337.5L549.2 337.4L549.2 336.9L548.7 336.2L548.0 335.5L547.6 334.6L547.9 334.3L548.1 334.5L548.3 334.4L548.9 333.8L548.6 331.8L546.3 328.5L545.2 325.8L543.9 323.8L544.7 323.3L545.0 322.5L545.5 322.3L546.3 322.9L546.3 323.5L546.5 324.0L548.3 324.4L551.3 324.5L551.4 324.2L552.1 323.7L553.3 323.3L553.3 313.9L554.5 314.8L555.4 316.8L555.5 317.4L555.0 318.2L555.2 319.1L557.9 319.2L560.3 317.4L561.0 315.6L561.5 315.2L562.4 315.2L563.7 316.0L566.0 316.6L567.8 316.3L568.2 316.0L569.1 313.8L570.4 313.4L571.6 312.5L572.0 311.1L572.2 310.8L574.0 309.8L575.2 308.5L576.9 308.0L577.7 307.3ZM576.6 327.6L577.6 327.1L577.7 326.6L578.1 326.2L578.4 325.5L578.1 325.0L576.3 323.7L574.0 324.6L572.8 326.1L572.2 326.4L573.0 328.1L574.0 328.9L574.8 329.0L575.7 327.7ZM601.0 371.0L600.2 370.9L600.5 370.7L600.8 370.7L601.0 370.9Z"},{"code":"SO","name":"Somalia","d":"M610.8 254.4L610.7 254.1L609.3 252.2L609.3 242.7L610.2 241.7L612.1 239.3L614.1 238.9L615.0 238.0L616.2 237.5L617.3 237.2L619.8 237.3L623.8 233.3L627.9 229.4L630.5 225.6L630.5 221.0L633.6 220.3L634.6 219.8L635.0 219.2L635.4 219.1L636.7 219.5L636.2 220.8L636.4 222.5L636.1 223.1L636.5 223.0L636.5 222.8L637.0 223.0L637.0 223.2L636.6 223.1L635.8 223.4L635.5 225.7L633.6 228.9L632.9 229.5L632.5 230.7L631.3 232.5L630.8 234.1L627.9 238.4L622.8 243.6L618.2 246.4L615.9 248.4L611.9 252.5Z"},{"code":"SB","name":"Solomon Islands","d":"M925.8 271.9L925.5 271.9L925.5 271.7ZM945.1 280.1L944.8 280.1L944.7 279.9L944.9 279.8ZM943.0 277.7L942.4 278.0L942.1 277.8L942.7 277.5L943.1 277.6ZM928.2 280.4L927.8 280.5L927.4 280.1L926.7 279.8L926.6 279.6ZM930.8 274.8L930.8 275.2L930.4 275.0L930.3 274.1ZM924.5 273.5L924.1 273.4L924.3 273.2L924.6 273.3ZM927.1 273.2L927.8 273.6L927.4 273.6L926.9 273.4ZM920.7 271.2L921.1 271.9L920.9 272.2L920.2 271.8L920.2 271.3L919.5 271.5L919.2 271.3L920.0 270.5L920.3 270.6L920.4 271.2ZM921.9 272.7L921.7 272.6L921.9 272.4L922.0 272.7ZM921.6 272.4L921.4 272.6L921.2 272.5L921.1 272.1L921.3 271.9L921.6 272.0ZM919.7 272.5L919.2 272.1L919.7 271.7L919.6 272.3ZM917.8 270.4L917.4 269.9L917.5 269.5L918.2 269.9ZM917.6 271.1L917.4 270.8L917.5 270.5ZM919.1 270.9L918.8 270.9L918.6 270.7L918.7 270.3L919.2 270.5ZM915.6 268.3L915.1 268.3L915.3 268.0L915.6 268.2ZM926.0 273.9L926.6 274.3L927.6 274.3L928.3 274.7L928.9 275.4L928.4 275.6L926.1 275.2L925.6 274.4L925.7 274.0ZM926.3 272.0L923.9 270.7L922.9 270.0L922.6 269.4L923.3 269.6L924.3 270.4L925.2 270.7L926.2 271.5L926.1 271.7ZM920.0 268.9L919.8 269.1L918.9 268.9L917.3 267.4L917.2 267.1L917.6 267.1L918.7 267.8L919.2 268.5ZM928.7 271.4L929.3 272.2L929.2 272.7L929.8 273.1L930.3 274.8L929.0 273.6L928.7 273.1L928.4 272.2L928.6 272.0L928.2 271.6ZM931.2 276.8L932.3 276.9L933.0 277.9L931.7 277.7L930.8 277.2L930.6 276.7L930.1 276.6L930.1 276.3Z"},{"code":"SK","name":"Slovakia","d":"M560.1 123.5L559.5 124.5L559.0 124.8L559.0 125.3L557.9 125.4L557.2 124.8L554.6 124.9L554.2 125.5L553.2 125.9L552.3 125.7L551.9 126.0L550.1 126.3L549.9 126.8L547.0 126.8L545.6 126.2L545.0 125.3L545.7 124.1L547.4 124.0L548.2 123.5L548.4 123.0L549.6 122.4L550.5 122.4L550.6 122.7L551.1 122.7L551.8 122.1L552.3 122.6L552.7 122.7L552.8 123.2L553.5 123.2L553.8 122.9L554.3 122.7L555.9 122.9L556.2 122.6L556.9 122.6L558.4 122.8L558.7 123.1Z"},{"code":"SI","name":"Slovenia","d":"M544.0 130.1L543.5 130.0L543.3 130.2L543.3 130.5L541.7 130.9L541.6 131.1L541.8 131.3L541.7 131.8L540.7 132.1L540.9 132.3L540.8 132.5L540.9 132.8L540.6 132.9L539.4 132.8L538.9 132.3L538.3 132.8L537.3 132.7L537.0 132.9L536.3 132.8L536.2 132.7L537.0 132.4L536.2 131.9L536.3 131.5L536.0 131.5L536.4 131.0L535.7 130.7L536.5 130.1L538.8 130.4L539.7 129.9L542.6 129.7L542.6 129.4L542.9 129.2L543.4 129.2Z"},{"code":"SG","name":"Singapore","d":"M777.3 246.6L776.9 246.7L776.4 246.6L776.5 246.3L776.8 246.3Z"},{"code":"SL","name":"Sierra Leone","d":"M472.6 228.1L472.4 228.9L471.8 229.2L471.6 230.0L470.0 231.4L469.3 232.2L468.7 231.7L466.7 231.0L466.8 230.6L466.6 230.2L466.7 230.0L466.1 230.1L465.7 229.8L465.4 229.0L464.9 228.8L464.6 228.3L464.6 228.1L465.1 228.3L465.6 227.8L464.8 227.9L464.8 227.2L465.2 227.1L464.6 226.7L465.3 226.5L465.4 226.1L466.0 225.8L466.9 224.5L467.6 224.5L468.2 224.4L468.2 224.2L469.9 224.2L471.5 226.0L471.3 226.6L471.7 226.6L471.7 227.1L472.0 227.6L471.4 228.5L471.8 228.6L472.3 228.1ZM466.6 230.8L465.5 230.5L466.4 230.3L466.6 230.5Z"},{"code":"SC","name":"Seychelles","d":"M648.1 262.1L648.1 262.3L647.7 261.9L647.9 261.8Z"},{"code":"RS","name":"Republic of Serbia","d":"M557.0 134.4L558.4 134.9L558.9 135.2L560.0 134.8L560.6 135.0L560.0 135.3L560.1 135.6L560.5 136.0L560.3 136.4L559.8 136.6L559.7 137.1L560.1 138.0L561.3 138.7L560.5 139.5L559.9 139.6L559.8 140.1L560.1 140.5L559.8 140.9L557.5 141.1L557.4 140.9L558.0 140.0L557.0 139.8L557.1 139.6L555.5 138.5L555.0 138.6L555.0 139.1L554.6 139.3L554.6 139.5L554.3 139.6L554.0 139.3L552.3 138.7L551.3 138.0L551.3 137.6L551.9 137.7L552.0 137.5L551.3 136.7L552.1 136.6L552.2 136.5L551.0 135.6L551.6 134.3L550.7 134.2L550.9 134.2L550.8 133.6L551.0 133.5L551.7 133.5L550.7 133.0L550.8 132.7L550.4 132.5L550.5 132.3L550.2 131.8L550.8 131.4L551.4 131.4L552.1 131.0L553.9 131.1L555.2 132.1L555.4 132.1L555.5 132.8L557.3 133.6L556.9 134.0L557.4 134.3Z"},{"code":"SN","name":"Senegal","d":"M467.3 211.8L467.5 212.2L467.4 212.7L467.9 213.4L468.1 214.2L467.9 214.9L468.4 215.7L468.6 215.5L469.1 215.7L469.6 216.6L469.5 217.6L469.6 217.8L469.6 218.0L467.9 218.0L467.2 218.2L465.5 217.7L465.2 217.8L465.1 217.4L463.4 217.3L459.5 217.3L458.5 217.8L455.4 218.2L455.3 217.7L456.2 217.5L455.7 217.2L455.5 217.5L455.3 217.4L455.3 216.3L455.6 216.1L457.8 216.1L457.8 215.7L459.2 215.5L459.6 215.1L462.0 215.9L463.1 215.6L463.1 215.4L462.7 215.1L461.6 215.2L459.7 214.4L458.9 214.6L458.6 215.0L455.8 215.0L455.3 214.2L455.7 213.8L455.2 213.9L454.7 212.9L454.2 212.3L453.7 212.0L453.5 212.2L453.2 212.0L454.3 211.5L455.1 210.6L455.8 209.4L456.2 208.2L456.7 207.4L458.0 207.5L460.1 207.0L461.9 207.3L463.0 208.4L464.0 208.4L464.4 208.8L464.8 209.7L465.5 210.2L465.7 210.7Z"},{"code":"SA","name":"Saudi Arabia","d":"M598.4 184.6L597.4 184.0L597.4 183.8L598.5 184.5ZM612.0 206.9L612.2 206.9L612.2 206.7L612.5 206.9L612.4 207.3L612.2 207.0L611.7 207.0L611.4 206.6L611.6 206.5L611.6 206.2L611.9 206.3ZM638.6 201.0L630.8 202.1L628.5 203.2L626.9 205.0L626.5 205.9L625.7 206.3L625.3 206.3L624.6 205.5L623.5 205.6L621.4 205.4L620.4 205.1L617.7 205.2L617.1 205.3L615.8 204.8L615.2 205.3L615.3 205.5L615.1 205.6L615.0 206.3L615.1 207.0L614.1 207.8L613.9 206.9L613.0 205.9L612.8 205.1L611.3 203.9L609.9 201.9L609.6 200.8L608.7 199.1L606.9 197.8L605.9 197.4L604.7 195.9L604.2 195.1L604.4 194.5L604.0 193.6L604.3 192.3L604.2 191.8L602.6 188.9L601.1 187.7L600.1 187.4L599.1 186.0L599.4 185.7L599.1 184.8L598.5 183.9L598.0 183.6L597.8 182.9L597.4 182.7L596.7 181.4L593.8 177.7L592.6 177.5L592.3 177.7L593.2 174.3L596.2 174.7L597.3 174.0L598.0 173.0L599.9 172.7L600.4 171.8L601.3 171.4L598.6 168.8L603.9 167.5L604.4 167.2L607.7 167.7L612.2 169.9L619.2 174.7L626.5 175.3L627.1 176.4L629.2 176.4L630.2 178.1L630.1 178.5L631.3 179.1L631.1 179.3L631.7 179.9L632.1 180.0L633.7 181.3L633.4 181.2L633.4 181.6L633.9 182.2L633.7 182.7L633.4 182.7L633.5 183.1L635.6 186.4L635.9 186.7L637.1 186.7L636.8 187.3L637.5 187.4L637.6 187.9L640.1 190.9L646.9 191.7L647.2 191.5L648.4 193.3L646.6 198.5ZM597.6 183.7L597.5 183.7L597.6 183.4Z"},{"code":"ST","name":"São Tomé and Principe","d":"M519.8 246.0L519.5 245.9L519.8 245.6ZM517.8 249.7L517.4 249.8L517.2 249.4L517.4 249.1L517.8 249.0L518.0 249.4Z"},{"code":"SM","name":"San Marino","d":"M533.3 136.8L533.1 136.7L533.3 136.6Z"},{"code":"WS","name":"Samoa","d":"M40.4 284.7L40.9 285.3L40.7 285.6L39.9 285.6L39.3 284.8ZM42.8 286.2L41.6 286.1L41.2 285.7L41.7 285.6L42.4 285.8Z"},{"code":"VC","name":"St. Vin. and Gren.","d":"M336.9 216.1L336.6 215.9L336.6 215.7L337.0 215.6Z"},{"code":"LC","name":"Saint Lucia","d":"M337.6 214.4L337.5 214.6L337.1 214.3L337.6 213.7Z"},{"code":"KN","name":"St. Kitts and Nevis","d":"M333.2 205.9L333.0 205.8L333.0 205.7Z"},{"code":"RW","name":"Rwanda","d":"M578.9 253.6L579.5 253.4L579.8 253.8L581.0 252.8L581.4 252.8L581.4 253.1L582.2 254.0L582.3 255.5L582.2 256.0L581.5 256.2L581.1 256.0L580.3 256.2L579.8 256.0L579.6 257.0L579.2 257.2L578.4 257.2L578.1 256.9L577.6 256.7L577.4 257.0L577.1 256.9L577.0 256.3L577.7 255.7L577.7 254.7L578.3 253.9Z"},{"code":"RU","name":"Russia","d":"M865.8 108.0L865.5 108.4L864.6 108.3L865.3 108.0ZM901.6 97.9L901.3 97.8L901.8 97.5L901.9 97.6ZM820.7 61.6L819.4 61.7L819.0 61.5L819.9 61.4ZM832.1 59.6L831.6 59.4L832.4 59.5ZM783.4 48.4L782.7 48.4L782.8 48.3L783.6 48.2L783.9 48.1L784.6 48.2ZM786.4 50.9L786.1 50.8L786.3 50.6L787.1 50.8ZM760.2 52.5L759.8 52.6L759.5 52.3ZM758.3 53.6L758.0 53.6L758.2 53.2L758.8 53.3ZM767.0 44.8L766.4 44.8L766.5 44.6L766.8 44.5L767.5 44.6ZM704.7 60.7L702.9 60.5L703.3 60.4ZM720.6 59.0L719.5 58.9L720.1 58.8ZM726.0 58.1L725.9 58.2L725.0 58.1L726.3 57.9ZM731.1 56.7L732.3 56.8L731.8 57.1L730.4 57.1L730.0 56.9L730.2 56.8ZM658.2 40.4L656.3 40.3L657.5 40.2ZM20.5 72.3L23.0 72.8L23.9 73.2L23.3 73.0L23.5 73.3L25.1 73.6L25.3 73.9L25.2 74.0L25.9 73.8L24.7 73.3L26.6 74.0L26.3 74.1L26.4 74.1L27.2 74.1L32.4 75.5L32.7 76.1L32.3 76.4L33.3 76.2L33.7 76.4L33.5 77.0L33.9 77.5L33.9 77.8L33.5 78.3L34.7 78.5L34.9 79.0L35.8 78.6L36.0 78.9L35.8 79.3L36.6 78.7L35.4 78.2L36.0 77.9L35.8 77.4L34.5 77.1L36.9 76.9L38.2 77.1L37.8 77.4L37.7 77.7L38.0 77.7L38.2 77.6L38.2 77.3L39.9 77.4L38.6 77.1L41.9 77.5L43.0 78.1L45.3 79.0L45.1 79.2L45.9 79.1L46.2 79.3L46.0 79.4L47.3 79.5L47.4 79.7L47.1 79.9L46.2 79.8L45.2 80.2L45.2 80.8L44.9 80.8L42.9 80.4L43.9 81.0L43.5 81.2L41.6 81.2L40.2 80.7L39.2 80.7L40.4 81.2L40.2 81.3L40.7 81.3L40.5 81.7L39.6 81.8L40.6 81.9L40.8 82.3L39.8 82.7L38.5 82.8L39.2 83.0L38.9 83.2L38.9 83.4L40.0 83.6L40.3 83.9L39.4 84.0L38.9 83.7L38.9 84.1L38.2 84.3L37.7 84.1L37.8 83.6L37.1 84.1L36.7 84.1L34.5 83.2L32.2 82.9L31.1 82.4L31.1 81.8L30.4 81.2L27.8 80.9L26.7 81.1L24.2 81.2L23.9 80.9L24.0 80.5L23.2 80.2L22.8 79.8L23.3 79.8L23.8 79.4L23.9 78.8L23.0 79.4L22.4 79.3L22.3 78.9L21.8 79.1L21.8 79.4L21.0 79.5L20.8 79.4L20.6 80.1L20.7 80.4L21.7 80.8L21.7 81.1L20.8 82.0L20.0 82.3L20.0 72.2ZM848.5 141.0L848.1 140.4L848.2 140.1L847.8 139.9L849.5 139.4L850.0 138.2L849.8 137.3L850.0 136.4L849.3 134.4L850.5 134.0L851.6 133.2L851.9 133.4L854.5 133.9L855.0 133.7L855.2 132.7L855.8 132.4L856.0 131.7L857.0 130.8L857.0 130.1L857.9 128.5L857.8 128.1L858.8 127.6L859.3 127.0L858.8 126.2L859.1 125.6L858.1 125.3L856.9 125.6L855.9 126.0L855.1 126.0L853.9 126.4L853.3 127.0L849.2 127.0L848.6 126.2L848.8 125.4L848.1 124.7L848.3 124.3L848.1 124.0L847.2 124.0L845.3 122.7L844.2 122.7L843.5 122.5L843.2 122.1L841.3 122.2L840.1 121.6L840.0 121.2L840.2 120.6L839.6 120.2L839.5 119.3L838.5 118.3L838.1 117.2L837.4 116.1L836.9 115.0L836.0 114.4L836.1 114.0L835.3 113.7L835.1 113.3L833.5 112.9L832.8 113.0L829.6 112.0L826.2 112.1L822.6 112.6L820.3 113.9L820.2 114.3L821.7 114.5L822.0 115.7L821.8 116.0L820.2 117.0L818.5 119.3L817.8 120.1L818.3 120.4L818.0 120.9L815.9 121.5L814.3 122.4L812.7 122.1L809.9 121.1L808.6 121.4L807.8 121.4L806.0 120.5L804.8 120.4L802.9 121.1L801.8 121.6L801.5 122.1L800.8 122.3L796.9 122.8L795.2 123.3L791.3 122.8L789.6 122.9L787.9 122.0L787.8 121.2L786.0 121.1L784.6 120.3L783.2 120.3L781.0 119.9L778.6 120.3L777.5 120.7L775.5 120.6L772.8 119.6L772.8 119.3L772.6 119.0L772.3 117.6L770.4 117.4L767.9 116.7L766.5 116.6L763.7 115.7L763.0 116.5L762.3 116.7L761.9 117.2L761.4 117.4L760.9 118.4L761.4 119.4L762.1 119.7L762.0 120.3L761.3 121.1L760.2 121.3L759.6 121.8L759.2 121.8L758.6 121.4L756.8 121.4L756.2 121.1L755.4 121.1L754.7 121.3L753.6 121.3L753.1 121.0L752.3 121.0L751.6 120.5L751.3 119.7L748.3 119.6L747.8 119.1L747.0 119.3L746.3 118.9L745.8 119.3L744.8 119.3L743.8 119.9L742.7 120.0L741.7 120.5L740.1 120.9L739.9 121.2L739.1 121.4L739.1 121.8L738.4 122.1L738.0 122.1L737.6 122.4L737.1 122.3L736.9 122.5L735.2 122.5L735.0 123.0L734.6 123.2L733.1 123.5L731.0 122.2L731.3 121.9L731.1 121.7L729.8 122.4L727.3 122.1L726.7 121.4L726.6 121.0L724.9 120.5L723.9 119.1L722.3 118.5L720.7 118.8L720.0 119.2L717.2 119.2L717.0 118.6L716.2 118.6L716.3 118.0L715.3 117.8L714.5 118.1L714.5 118.7L713.3 119.1L711.9 117.3L707.6 112.7L704.0 110.7L703.8 110.4L704.4 110.4L704.9 109.7L701.2 110.6L701.0 110.9L700.6 111.1L699.6 111.2L698.5 111.7L698.3 112.1L697.9 111.9L697.0 111.8L695.8 112.2L695.4 111.8L695.5 111.6L696.5 111.0L696.4 110.6L695.3 110.9L694.4 110.5L693.7 110.5L693.6 110.8L693.2 110.9L693.0 110.5L692.5 110.0L692.0 110.3L690.2 110.4L689.6 110.3L689.5 110.1L689.7 109.9L689.8 109.3L689.1 107.9L688.6 107.4L687.2 107.8L685.3 107.3L683.9 107.2L682.7 107.7L681.9 107.8L682.0 108.1L681.7 108.3L676.6 109.1L674.6 109.2L674.0 109.5L673.6 109.9L671.9 109.8L665.1 110.9L663.3 110.7L662.6 111.8L664.1 112.0L663.3 112.2L663.2 112.6L664.4 112.8L665.4 113.1L665.6 113.4L665.3 113.5L662.8 113.4L662.1 114.2L662.7 115.1L661.8 115.6L661.1 115.6L660.1 116.1L661.0 116.5L661.2 116.9L663.6 117.4L664.1 117.7L664.2 117.9L663.7 118.9L662.5 119.3L661.1 119.4L660.2 118.9L659.5 119.6L658.7 119.8L658.5 119.5L657.0 119.3L655.6 118.4L654.2 118.3L653.7 118.7L653.2 118.8L652.0 118.4L651.0 118.6L650.6 118.5L649.7 118.9L649.5 119.3L648.5 119.6L647.6 119.4L645.7 118.5L645.5 118.7L645.7 119.4L645.5 119.7L645.3 119.6L645.1 119.1L644.4 118.4L642.2 117.3L640.2 117.3L639.3 116.7L637.6 117.3L636.9 117.3L636.4 116.9L635.5 116.7L634.2 117.7L632.0 118.3L631.5 118.9L630.2 119.6L629.7 119.5L630.2 121.1L630.0 121.3L628.9 121.5L627.2 120.1L626.5 120.2L626.1 120.6L626.0 121.1L625.3 121.5L625.0 121.9L624.8 122.7L625.4 123.3L624.5 124.2L624.3 124.8L624.4 125.2L625.5 125.7L625.6 126.4L626.1 126.9L626.6 126.8L628.4 127.0L630.6 129.4L630.4 129.6L629.5 129.5L629.3 129.6L629.4 129.9L631.3 130.7L629.8 131.2L629.9 131.7L629.3 131.6L628.4 132.1L627.2 132.2L627.0 132.5L626.6 132.2L626.7 132.7L626.4 132.9L625.6 134.5L625.3 134.3L624.6 135.1L624.7 135.5L625.4 135.7L626.2 136.3L626.6 137.7L626.8 137.0L627.1 136.9L626.7 137.8L626.6 139.1L629.0 141.9L629.5 142.1L629.0 142.8L628.1 143.1L627.6 143.8L626.7 143.7L626.0 143.5L625.9 143.1L624.7 142.2L624.2 142.2L624.1 142.1L622.5 141.6L621.7 141.2L621.9 140.5L621.7 140.4L620.9 140.4L620.4 140.0L619.7 139.8L619.4 140.1L619.1 139.8L618.7 139.8L616.9 140.3L616.6 140.1L616.8 139.8L614.0 138.7L610.9 138.6L608.4 137.8L607.1 137.7L606.6 138.1L603.2 135.8L601.8 135.5L600.9 134.8L600.0 134.8L599.2 134.1L597.7 133.7L597.7 133.5L598.5 133.3L597.9 133.0L598.1 132.9L599.2 133.3L600.4 133.0L600.3 132.5L601.2 131.4L601.4 131.3L601.5 131.6L601.8 131.2L602.6 131.2L601.5 130.4L601.1 130.4L600.7 129.8L601.9 129.6L602.7 129.7L602.5 129.3L604.7 128.7L604.5 128.2L603.1 128.5L602.8 128.5L603.4 128.2L602.9 128.2L601.9 128.6L602.1 128.1L601.9 128.0L602.1 127.4L603.0 127.1L603.5 126.7L606.1 126.6L606.6 125.6L606.3 125.5L606.4 125.3L606.2 124.9L605.7 124.7L606.1 124.2L606.7 124.1L606.0 123.9L605.8 123.7L606.4 123.5L607.0 123.0L606.9 122.2L606.1 122.2L604.8 121.8L604.5 121.5L603.8 121.6L602.0 121.0L601.5 121.3L600.5 120.8L599.8 120.1L597.7 120.6L596.8 120.4L596.3 120.1L594.9 120.2L594.4 119.7L594.5 119.2L594.2 118.4L593.8 118.4L593.5 118.0L592.6 118.1L591.2 117.9L591.4 117.7L591.0 116.8L591.7 116.7L591.7 116.5L591.0 116.0L590.5 115.3L590.0 115.1L588.4 115.1L587.5 115.3L586.5 115.2L586.1 115.7L585.7 115.8L584.7 115.7L584.2 115.2L584.3 114.5L584.1 114.2L584.2 114.0L583.4 113.3L583.8 112.9L585.7 113.1L587.2 112.5L587.2 112.3L586.6 112.0L586.5 111.6L584.7 111.3L584.9 110.7L583.7 110.3L582.9 109.5L583.1 109.2L582.1 108.8L582.2 108.4L582.6 108.1L582.2 107.4L582.4 107.2L582.4 106.8L580.6 106.0L579.8 106.0L578.6 106.5L578.3 106.2L578.4 105.9L578.1 105.7L577.4 105.6L576.8 105.8L576.2 105.4L575.4 105.5L575.1 105.3L575.1 104.6L574.4 103.5L573.7 103.5L574.2 102.3L572.9 101.6L573.4 101.0L574.1 100.8L573.3 99.9L573.4 99.4L573.2 98.5L574.0 97.8L574.4 97.2L575.1 96.9L574.7 96.7L574.8 95.9L575.6 96.1L576.0 95.7L577.2 95.8L577.7 95.3L580.3 95.7L580.5 95.4L579.3 94.8L577.5 94.8L576.4 94.4L576.0 93.9L576.3 94.1L576.4 93.8L576.0 93.6L574.1 94.0L578.0 92.0L583.2 88.9L584.1 87.8L583.1 87.1L580.0 85.7L580.6 85.5L581.4 84.8L581.3 84.4L580.3 84.1L580.0 83.7L580.3 83.4L580.3 83.1L579.4 82.9L578.9 82.5L579.5 82.1L579.5 81.9L579.0 81.8L579.5 81.0L579.2 80.8L580.3 80.7L580.2 80.4L579.7 79.6L577.5 77.6L578.0 77.0L579.8 75.9L580.0 75.6L578.3 74.6L576.5 74.2L575.9 73.5L576.7 72.5L575.8 72.4L577.6 72.0L578.4 71.4L580.0 71.1L580.4 70.8L580.4 70.5L582.3 70.7L582.5 70.6L582.3 70.1L584.1 70.3L584.8 70.0L585.3 70.0L585.3 69.7L588.0 70.3L588.0 70.5L587.8 70.6L585.8 70.4L585.6 70.5L586.3 70.9L588.0 70.9L587.9 71.2L589.2 71.0L588.9 71.7L588.4 72.0L589.2 71.8L589.8 71.3L593.4 71.6L594.1 71.4L595.6 71.6L600.6 72.9L602.5 73.8L603.6 73.9L605.5 74.5L606.2 74.6L606.0 74.3L606.2 74.3L607.7 75.1L609.2 75.4L609.7 76.6L610.3 76.7L609.8 77.7L608.1 78.7L606.9 79.1L603.1 79.7L601.1 79.6L598.6 79.2L594.7 78.8L592.9 78.3L592.0 78.4L591.7 78.3L591.9 78.2L588.4 77.7L587.6 77.2L587.8 77.1L585.1 76.9L586.7 77.3L586.6 77.5L587.6 78.0L588.5 78.1L588.6 78.5L589.7 78.7L589.0 79.0L591.0 79.3L592.5 80.0L592.8 80.2L592.7 80.5L592.3 81.1L591.8 81.4L592.8 82.5L592.9 83.0L593.2 83.1L593.0 83.2L593.0 83.6L593.4 83.9L594.5 84.1L595.1 84.0L596.4 84.5L597.0 85.0L599.8 85.5L601.2 85.2L601.5 84.8L601.2 84.2L600.6 84.0L599.2 84.0L597.5 83.0L597.4 82.6L598.1 82.5L598.4 82.0L599.0 81.9L600.1 82.2L601.4 82.8L602.4 82.8L606.0 83.5L606.3 83.2L606.8 83.0L607.9 83.0L607.4 82.4L606.1 81.5L606.0 81.3L606.2 80.9L607.5 80.5L608.5 80.0L610.6 79.5L612.6 78.5L613.6 78.8L615.3 78.8L616.4 79.2L616.1 79.5L616.9 79.5L617.6 79.8L617.6 79.3L618.6 78.1L618.5 77.4L618.1 77.0L616.8 76.6L617.9 74.7L617.9 74.1L617.8 73.9L615.6 73.0L617.5 73.3L620.2 73.2L622.4 73.5L624.5 74.8L624.5 75.1L621.4 75.3L619.7 76.2L619.8 76.4L621.5 76.8L622.4 77.6L624.0 77.8L627.1 77.4L627.8 76.1L627.7 75.8L630.2 75.5L630.3 75.4L629.9 75.0L630.0 75.0L631.1 75.0L635.2 73.9L638.7 73.3L639.4 73.5L639.2 73.7L639.7 73.8L640.6 73.5L640.1 73.2L639.6 73.1L643.5 72.1L645.3 72.2L643.5 72.4L643.9 72.5L643.4 73.1L643.8 73.3L643.8 73.6L642.2 73.8L642.0 74.0L643.9 74.1L645.3 74.0L645.9 74.2L646.3 74.2L646.5 73.7L647.8 73.2L649.4 73.0L652.3 73.3L655.1 72.4L655.3 72.6L655.6 72.3L657.5 72.1L657.6 72.4L658.3 72.8L657.6 73.1L657.6 73.6L659.3 73.8L659.8 73.5L659.7 72.9L661.3 72.8L662.5 72.2L662.3 71.8L661.8 71.8L660.5 70.6L662.4 69.9L669.0 70.4L671.2 70.8L673.1 71.3L673.1 71.5L678.7 72.5L680.6 73.4L682.3 73.9L682.7 73.8L683.5 73.2L684.4 72.3L682.8 72.2L681.6 71.5L681.3 70.9L680.3 70.6L678.8 70.3L678.4 70.7L678.1 70.2L678.5 69.5L678.9 69.5L679.3 69.3L679.1 69.0L679.4 67.7L679.0 67.4L677.9 67.4L677.8 67.2L678.3 66.8L677.7 66.8L678.4 66.2L680.1 65.9L682.1 65.2L683.0 64.4L684.1 62.7L685.0 61.9L685.9 61.9L685.7 62.1L686.0 62.1L690.7 62.0L694.2 62.6L694.0 63.5L693.5 64.4L692.7 65.2L691.8 65.6L691.6 65.8L692.2 66.2L693.6 66.6L693.9 67.1L693.9 68.4L693.3 68.8L693.6 70.1L693.6 70.9L693.4 71.7L693.5 72.2L694.2 72.6L696.1 73.2L696.2 73.5L695.0 74.2L695.1 74.8L694.8 75.3L693.6 75.8L691.6 77.3L691.1 77.4L690.3 77.4L690.8 77.9L690.8 78.1L688.6 78.5L687.7 78.3L688.5 77.9L687.4 78.1L686.3 77.7L684.0 77.8L684.5 78.4L686.6 78.8L687.6 79.0L690.3 78.9L692.2 79.2L692.9 79.0L693.1 78.4L696.8 77.3L697.5 76.2L699.4 75.3L699.3 74.5L698.4 73.6L698.9 72.8L700.3 72.5L703.9 72.2L706.0 73.5L706.0 74.9L705.8 75.3L707.4 75.8L710.5 75.8L706.9 75.4L706.8 74.7L707.1 74.2L708.0 74.0L707.1 72.4L702.7 71.5L701.1 71.5L699.5 71.9L697.3 71.8L696.7 71.6L697.0 71.1L696.2 70.3L696.2 70.1L696.9 69.1L698.2 68.1L696.2 66.4L694.9 65.8L696.5 64.8L700.0 64.0L700.2 63.7L700.2 63.0L699.4 62.3L700.4 62.2L701.0 62.3L701.6 62.9L701.6 63.2L702.0 63.6L701.1 64.4L700.7 64.5L700.7 64.9L701.3 65.3L701.2 65.6L700.7 65.9L700.9 66.1L702.0 66.3L704.6 66.5L705.1 66.6L705.3 66.5L706.9 66.5L708.9 67.2L710.7 67.1L710.9 67.0L709.3 66.9L708.6 66.3L706.6 66.2L703.8 65.6L703.5 65.4L702.8 64.6L705.0 64.3L706.8 64.8L708.5 64.6L708.6 64.5L708.0 64.2L706.6 64.2L706.4 64.1L706.5 64.0L707.9 63.6L709.3 63.4L711.8 63.4L715.4 64.2L715.6 64.5L717.8 65.1L721.6 65.1L722.0 65.3L721.3 65.8L719.5 66.3L719.3 67.0L719.6 67.5L719.1 68.0L719.3 68.5L719.4 68.2L720.2 67.3L721.0 67.1L721.4 67.2L721.4 68.1L720.5 69.0L721.0 69.3L721.5 69.3L721.7 69.2L721.5 68.8L722.7 68.7L723.1 68.5L723.3 68.1L722.9 67.6L721.7 66.7L722.8 65.6L722.8 65.2L721.9 64.7L720.4 64.6L719.5 64.2L718.9 63.7L716.3 63.4L715.5 63.1L715.1 62.6L715.6 62.0L714.7 61.6L714.5 61.2L714.4 60.9L714.9 60.6L714.9 60.4L726.0 59.9L727.2 60.0L728.3 59.7L731.7 59.5L732.1 59.7L728.8 60.7L728.8 61.0L731.1 61.5L729.3 60.9L729.1 60.8L729.2 60.6L730.3 60.4L732.3 60.2L733.5 59.7L732.6 59.6L730.9 58.6L729.3 58.4L730.4 58.1L731.7 58.4L732.6 58.3L730.5 57.7L728.8 57.6L729.0 57.3L729.5 57.4L729.9 57.1L731.1 57.5L731.6 57.4L733.1 56.8L733.2 56.6L731.8 56.5L732.0 56.2L733.8 56.3L740.5 55.1L743.9 55.0L750.9 54.3L751.1 54.2L749.1 54.3L748.5 54.2L747.7 54.3L747.6 54.1L747.9 53.9L748.3 54.0L748.7 53.8L749.7 53.9L752.2 53.7L754.9 53.7L756.2 53.9L755.1 54.4L757.4 54.1L757.6 54.1L757.3 54.4L759.6 54.0L760.0 54.1L760.5 53.9L763.1 53.5L766.1 54.0L765.6 54.5L765.2 54.6L765.4 54.6L766.3 54.3L766.2 53.7L763.5 52.8L763.7 52.8L768.9 52.7L770.9 53.0L771.2 52.8L769.1 52.7L769.6 52.3L769.1 52.0L769.3 51.5L773.6 50.2L777.4 49.6L781.9 50.2L782.8 50.5L781.0 50.9L777.9 51.2L781.7 51.3L781.9 51.5L782.2 51.5L785.2 51.4L786.5 51.7L784.4 52.6L783.7 52.6L783.8 52.8L787.3 52.7L787.7 52.6L788.1 52.2L788.5 52.2L796.3 52.2L798.5 52.7L798.9 52.9L798.5 53.1L799.5 53.0L800.3 53.1L800.8 53.8L800.4 54.0L801.6 53.7L801.7 53.6L801.3 53.5L802.1 53.4L802.8 54.4L803.6 54.3L803.3 54.8L802.8 55.2L802.6 55.2L802.7 55.1L802.4 54.9L799.9 54.5L801.2 55.2L802.0 55.1L803.3 55.5L803.0 55.9L801.1 56.6L792.9 58.4L793.1 58.6L792.8 58.8L790.9 59.2L788.5 60.0L786.1 60.2L784.5 61.0L783.2 61.0L781.8 61.9L780.4 62.4L781.9 62.2L783.9 61.5L787.3 61.4L790.9 60.8L791.5 60.6L792.9 60.6L795.4 60.0L795.6 59.9L795.3 59.8L793.6 60.0L792.6 59.9L792.4 59.8L793.0 59.4L794.0 59.2L796.1 59.4L796.3 59.1L797.5 59.2L796.6 59.3L797.1 59.7L799.1 60.0L800.8 59.9L801.2 59.7L800.9 59.3L801.4 59.5L802.4 60.2L801.8 60.6L802.6 60.9L802.6 61.7L801.7 62.3L802.2 62.7L803.1 62.8L801.9 62.3L802.8 61.7L802.8 61.2L803.7 60.9L802.8 60.7L802.7 60.5L804.2 60.3L806.2 60.3L807.6 60.0L815.9 60.3L817.2 60.6L815.9 60.6L815.7 60.9L815.8 61.2L819.3 61.9L824.7 61.9L826.8 62.1L827.3 62.1L826.7 61.9L826.7 61.8L828.4 61.9L829.7 61.3L828.9 60.7L828.8 60.4L829.1 60.2L830.1 60.2L830.7 60.0L832.1 59.9L835.0 60.5L834.9 60.7L836.7 60.4L836.9 60.5L836.8 60.8L837.5 61.0L838.8 60.4L840.6 60.6L842.1 61.0L842.0 61.1L842.9 61.1L843.7 61.3L843.8 61.5L844.3 61.5L842.9 62.1L844.0 62.2L844.7 62.6L842.4 63.0L844.8 63.3L845.1 63.6L845.1 64.0L844.8 64.2L843.8 64.2L840.6 63.3L843.8 65.0L844.3 64.9L844.3 64.5L844.6 64.6L845.2 65.1L843.6 65.3L844.4 65.4L846.0 66.7L848.1 67.3L848.7 67.1L849.4 67.6L850.0 67.6L850.8 67.2L852.1 66.3L852.0 66.1L852.6 65.3L853.7 64.6L854.1 65.0L855.0 65.4L856.5 65.9L859.2 66.0L861.5 65.4L862.9 65.4L865.6 65.9L867.8 66.6L867.9 66.5L867.6 66.4L868.8 66.1L867.8 66.0L868.6 65.4L869.4 65.5L870.1 65.4L871.2 65.8L873.3 65.7L872.5 65.2L872.6 64.7L871.6 64.5L872.4 64.4L872.9 64.0L873.8 63.9L872.3 63.8L871.1 64.0L871.0 63.6L872.3 63.1L874.5 63.1L876.2 62.9L876.0 62.8L875.9 62.6L875.1 62.2L875.5 62.1L878.8 62.5L882.7 62.6L890.0 63.3L890.0 63.5L886.1 63.4L884.5 63.7L885.3 63.9L886.8 63.7L891.6 63.6L890.9 64.1L889.6 64.5L889.3 64.5L889.9 64.0L888.7 63.8L888.4 64.2L888.7 64.3L888.7 64.6L886.8 64.6L886.9 64.8L886.6 65.0L887.2 65.2L889.5 64.9L892.7 63.6L895.7 63.6L898.7 64.0L899.9 64.4L900.0 64.7L897.5 64.9L897.1 65.1L897.2 65.2L898.7 65.3L900.2 65.7L901.6 65.6L901.8 65.8L900.3 66.4L902.6 66.0L904.2 66.2L905.6 66.9L904.7 67.0L906.7 67.4L910.1 67.3L915.7 66.7L919.9 66.8L923.2 67.1L924.9 67.5L926.4 68.3L926.7 68.8L925.9 69.9L926.2 70.1L929.1 70.6L929.4 71.9L930.2 72.2L930.2 72.4L929.7 73.0L928.9 73.3L929.6 73.3L930.3 72.6L930.8 72.4L930.6 71.6L930.8 71.2L932.4 70.6L935.2 70.3L937.2 70.2L938.7 70.6L944.9 70.8L947.0 70.2L947.6 70.3L948.4 70.6L948.8 71.4L951.5 71.9L952.3 72.7L954.8 72.6L956.0 72.0L956.0 71.8L954.9 70.6L953.8 70.5L954.7 69.9L954.6 69.3L960.2 69.6L962.1 70.0L962.5 69.7L966.1 69.9L969.1 69.8L971.8 70.5L976.9 71.1L977.2 71.4L978.1 71.5L980.0 72.2L980.0 82.3L978.5 82.9L976.1 83.5L974.0 83.2L972.5 82.4L971.7 82.2L970.2 82.3L972.1 82.4L972.6 82.8L972.2 83.0L969.5 82.5L968.7 82.8L965.5 83.3L968.5 83.0L969.5 82.7L970.0 82.8L970.3 83.2L969.7 83.5L970.7 83.3L971.6 83.4L973.1 83.1L973.2 83.9L973.8 84.2L974.8 84.5L975.3 84.1L975.7 84.3L975.9 84.7L975.9 85.0L976.4 85.1L976.6 85.9L975.8 86.0L976.6 86.3L976.5 86.6L976.8 86.5L976.8 86.2L977.1 86.7L978.4 87.2L978.4 87.4L978.0 87.6L978.3 87.9L978.7 88.0L978.9 88.4L977.8 89.0L977.7 89.4L974.7 88.8L972.8 88.6L972.9 88.2L972.1 88.2L971.9 88.5L972.4 88.7L971.2 88.9L970.2 89.3L965.9 90.3L965.4 90.6L964.4 90.7L963.5 91.0L963.0 90.9L961.7 91.7L961.0 91.5L960.8 91.6L961.1 92.0L960.6 91.9L960.2 92.3L959.7 92.3L959.7 92.6L955.0 94.2L954.3 95.4L953.3 95.2L952.3 94.2L951.3 93.8L948.4 93.9L945.9 94.3L943.4 95.7L943.2 95.7L943.0 95.4L943.6 94.1L940.2 95.1L940.2 95.5L939.9 95.7L939.4 95.7L938.7 95.2L938.3 95.2L937.6 95.6L937.7 95.4L936.7 95.3L935.6 95.9L935.4 97.1L934.9 97.6L934.5 97.6L934.6 97.9L933.2 98.7L932.4 99.3L931.9 100.3L932.1 100.7L933.1 101.1L933.0 101.2L933.4 100.7L933.7 100.6L935.3 101.0L935.2 101.4L934.1 102.1L934.0 102.4L934.1 103.6L934.5 103.8L935.4 103.9L935.6 105.0L934.8 105.5L934.2 105.5L933.7 105.0L934.8 104.3L933.8 104.4L933.3 104.6L933.4 105.0L932.2 105.4L931.3 106.9L931.4 107.7L932.2 108.5L932.3 108.9L931.0 109.5L930.1 109.5L929.7 109.3L928.7 109.4L926.9 110.3L926.3 111.4L926.5 112.0L926.4 112.4L926.7 113.0L925.6 112.8L923.9 113.3L923.3 113.6L922.8 113.2L922.6 113.3L922.5 113.5L923.0 113.7L922.6 114.3L922.6 115.0L921.6 116.4L918.0 118.6L917.8 117.9L917.4 117.6L917.0 114.6L916.3 113.7L914.8 107.7L915.2 105.5L916.0 103.9L918.3 102.3L918.6 101.9L918.5 101.5L918.1 101.1L918.2 101.1L919.9 101.0L920.4 100.4L922.1 100.5L922.5 100.1L924.6 99.1L925.6 98.4L926.3 97.6L931.3 94.9L932.2 94.1L934.6 93.3L935.6 93.3L936.6 93.0L936.1 92.7L937.3 91.9L937.3 91.7L936.8 91.6L937.0 91.1L937.4 90.9L937.5 90.1L937.9 89.4L938.9 89.0L940.6 89.2L940.6 89.0L941.1 89.0L941.1 88.9L939.4 88.7L938.4 88.4L935.6 88.8L935.3 89.0L935.5 89.2L935.1 89.5L935.0 90.0L934.7 90.5L934.7 90.7L935.4 91.0L934.9 91.3L934.7 91.4L934.3 90.9L933.0 91.0L929.4 92.9L928.7 93.4L927.1 93.7L927.7 92.7L926.1 92.9L926.5 92.4L926.4 92.0L927.3 91.1L927.5 90.5L925.5 90.9L924.5 90.4L921.5 90.8L919.9 90.7L918.9 91.0L917.8 91.5L917.7 92.1L916.1 92.8L915.2 93.6L913.3 94.4L912.2 95.1L911.8 95.6L911.4 95.8L911.4 96.2L911.1 96.5L911.4 96.7L912.2 96.5L913.3 96.8L913.8 97.0L913.8 97.4L912.5 97.5L911.9 97.4L910.7 97.7L909.9 97.3L909.0 97.4L908.7 97.7L908.2 97.7L907.5 98.1L906.2 97.8L905.6 98.1L903.5 98.2L903.0 97.7L904.0 97.5L905.3 97.5L906.0 97.3L905.8 97.2L904.8 97.1L903.6 96.5L902.8 96.4L902.2 96.7L901.3 96.6L901.8 96.5L898.5 95.9L897.5 96.3L897.9 96.7L896.8 96.5L896.6 96.8L896.7 96.9L897.2 97.0L897.1 97.2L896.6 97.2L896.0 97.2L895.4 96.8L894.3 96.9L893.4 97.2L890.8 96.7L890.1 97.3L889.5 97.5L888.7 96.9L888.1 96.8L881.8 97.0L879.5 97.5L878.7 97.9L877.6 98.8L876.0 99.4L875.2 99.9L874.5 101.0L873.3 101.3L872.0 102.1L871.2 102.4L869.8 103.2L867.2 105.3L863.9 106.7L863.1 107.3L861.4 107.9L860.7 108.4L860.6 108.6L860.7 108.9L862.3 109.3L864.8 109.2L864.9 109.6L864.5 111.0L864.6 111.3L864.8 111.4L865.0 111.2L865.7 111.3L866.0 110.7L865.6 110.5L865.7 110.3L866.3 110.1L867.1 110.1L866.2 110.5L867.6 110.9L866.0 112.0L867.9 111.8L868.7 111.5L869.0 111.0L869.4 110.9L869.5 111.3L868.7 112.0L869.2 112.0L869.9 111.1L869.9 110.2L869.8 110.0L871.5 110.3L872.6 110.1L873.8 110.7L874.3 111.3L875.2 111.8L877.0 112.6L877.1 112.9L876.5 113.3L875.6 113.2L876.7 113.8L876.7 114.5L876.4 114.8L877.3 115.5L877.0 116.2L875.8 116.9L874.7 119.0L874.6 119.7L874.8 120.8L875.0 120.9L874.6 121.3L874.7 122.2L874.2 123.5L874.3 123.8L873.9 124.3L873.6 125.2L871.7 126.6L870.7 127.9L869.6 128.7L868.9 130.0L867.2 131.9L864.8 133.6L863.0 135.3L862.3 135.6L861.3 137.0L860.3 137.8L857.4 139.3L855.1 139.9L853.9 139.5L852.8 139.5L852.8 138.3L852.1 138.8L851.6 138.9L852.0 138.4L851.8 138.4L851.3 138.6L849.8 140.1L848.6 140.0L848.9 140.4ZM626.5 41.6L629.2 41.7L629.8 41.9L629.8 42.1L628.1 42.1L627.2 41.8L626.1 42.2L623.0 42.6L622.6 42.3L619.7 42.2ZM634.1 41.4L635.5 41.4L637.9 42.0L635.9 42.4L632.9 42.5L632.2 42.8L630.2 42.9L629.8 43.0L630.6 43.1L630.6 43.4L629.6 43.3L629.0 43.5L627.3 43.6L627.0 43.5L627.9 43.2L627.7 43.2L625.3 43.3L624.4 43.0L627.7 42.4L630.9 42.4L631.2 42.3L631.1 41.9L631.3 41.7ZM680.7 53.5L663.6 55.9L661.9 56.5L660.7 56.6L660.6 56.7L661.3 56.9L660.2 57.3L659.3 57.3L659.4 57.5L659.1 57.7L658.0 57.5L657.4 58.0L656.1 58.0L656.0 58.0L656.4 58.5L656.3 58.7L655.8 58.9L654.0 59.2L654.3 59.6L654.0 59.8L652.8 59.7L653.4 60.1L652.4 60.5L651.9 60.9L651.0 61.0L648.1 60.9L646.7 60.7L644.8 60.9L644.4 60.6L644.5 60.4L643.4 59.8L645.7 59.3L647.6 58.2L649.7 58.0L648.4 57.8L648.2 57.6L649.1 57.2L650.7 56.8L649.3 56.7L648.9 56.4L649.1 56.2L650.9 56.4L651.7 56.0L651.6 55.8L653.6 55.8L654.1 55.4L654.9 55.1L654.8 55.0L657.0 54.5L660.1 54.1L660.7 53.8L662.5 53.9L662.8 53.8L662.8 53.5L663.2 53.4L667.9 53.5L671.9 53.1L675.3 52.6L676.2 52.2L678.2 51.7L680.4 51.5L682.6 51.7L683.8 52.3L683.6 52.5L683.7 52.6L681.8 53.4ZM647.5 61.0L650.5 61.3L649.8 61.7L649.7 62.3L648.6 62.4L648.3 62.9L647.7 63.0L647.6 63.3L648.0 63.8L647.5 64.6L647.9 64.7L648.9 65.7L650.5 66.7L653.7 67.7L652.4 68.0L650.4 67.7L650.0 67.7L650.8 68.0L650.5 68.1L649.7 67.9L648.8 68.0L648.5 67.8L646.8 67.8L645.7 67.6L645.6 67.8L643.3 67.5L642.4 67.3L643.0 67.2L642.9 66.8L644.4 66.7L643.0 66.1L642.4 66.1L642.2 65.9L642.4 65.6L638.5 65.8L637.6 65.5L637.2 65.0L637.2 64.6L637.6 64.2L638.4 64.0L639.3 64.1L640.3 63.6L641.1 62.7L640.5 62.6L640.1 62.4L641.1 62.1L642.3 62.0L642.0 61.9L641.8 61.6L642.0 61.4L646.1 60.8ZM757.4 41.0L758.0 41.3L761.0 41.8L761.0 42.0L759.0 42.2L758.7 42.4L759.8 42.9L759.1 43.2L752.2 43.5L749.7 43.8L744.4 43.1L744.1 42.9L747.5 42.2L748.7 41.7L747.0 41.7L749.0 41.1L752.9 40.8L753.8 40.5L755.5 40.5ZM760.5 43.4L761.4 43.7L760.3 44.2L760.2 44.4L760.4 44.4L761.5 44.0L762.3 44.1L762.9 43.6L764.8 43.7L766.8 44.4L766.1 44.7L765.8 45.5L764.1 45.6L766.2 46.1L766.4 46.3L766.5 46.5L765.2 46.8L760.1 46.8L758.2 46.4L755.5 46.4L754.7 46.1L753.4 46.2L752.4 46.0L751.3 45.3L748.2 45.1L753.3 43.5L754.1 43.7L754.7 43.5ZM774.4 45.7L773.1 46.8L774.5 46.2L776.8 46.0L777.6 46.3L778.5 46.4L778.5 46.7L779.0 46.8L780.4 46.8L780.8 47.2L780.8 47.6L779.3 48.1L774.7 48.3L774.1 48.4L769.9 48.4L766.9 49.0L764.8 48.8L766.7 48.1L767.8 47.0L769.2 46.9L769.0 46.6L769.4 46.3L769.5 46.0L770.8 45.7L770.9 45.5L771.5 45.4L772.0 45.7L772.7 45.7L772.5 45.4L773.1 45.2L774.8 45.5L774.9 45.6ZM873.5 54.5L874.4 54.6L874.8 55.0L875.5 55.0L875.9 54.9L876.0 54.2L877.3 53.7L880.5 54.4L881.8 54.6L883.2 54.4L887.6 55.3L886.1 55.6L885.9 55.7L886.4 56.0L884.1 56.6L881.8 56.4L880.9 56.0L880.5 55.5L880.6 55.3L881.3 55.0L881.2 54.8L879.5 54.9L878.9 55.0L879.2 55.7L880.3 56.3L881.7 56.7L879.9 57.1L878.6 56.7L874.0 57.1L872.5 56.8L871.5 57.5L870.9 57.6L868.2 57.2L865.4 56.1L865.3 55.7L866.1 55.8L865.9 55.2L866.1 54.7L867.2 54.7L866.7 54.3L867.0 54.1L870.2 53.6ZM891.5 55.7L893.3 55.5L895.8 55.6L896.0 55.7L895.9 56.0L896.2 56.1L900.3 56.1L901.4 56.4L902.2 56.3L901.5 56.9L899.6 57.2L895.5 57.2L889.7 56.2L890.5 55.2L891.3 55.4ZM977.0 67.4L976.8 67.4L976.4 67.0L976.5 66.7L978.8 65.8L980.0 65.6L980.0 67.0ZM880.7 109.8L881.3 110.4L881.1 111.3L881.9 112.6L882.2 113.5L882.2 114.4L881.8 115.1L881.8 116.1L882.2 117.0L882.5 117.3L883.5 120.4L884.9 123.2L885.8 124.0L885.9 124.6L885.4 124.0L884.1 123.0L883.3 122.9L881.6 123.2L880.2 126.1L880.2 126.9L880.7 127.7L881.2 128.0L881.9 129.4L882.6 129.5L882.9 130.5L882.5 131.3L882.1 130.0L880.2 129.6L879.8 130.0L878.9 131.6L878.6 131.4L878.2 130.3L878.8 128.5L878.6 127.3L879.2 126.2L879.0 125.5L878.3 124.3L879.0 122.2L879.1 120.6L878.8 119.5L879.2 118.5L879.2 118.0L878.7 117.2L877.9 116.6L878.2 116.5L877.8 116.1L877.8 115.3L878.3 113.9L878.2 112.5L879.0 112.1L879.5 112.3L880.1 112.2L880.2 112.0L880.0 111.9L880.5 111.6L880.5 111.1L879.6 110.1L880.1 110.1L880.5 109.7ZM23.0 65.5L24.4 65.6L26.7 66.4L25.8 66.8L22.2 67.1L20.0 67.0L20.0 65.6ZM595.5 82.0L595.6 82.2L595.4 82.5L594.7 82.1ZM613.9 78.1L613.2 77.9L613.7 77.9ZM641.1 66.0L641.8 66.4L641.5 66.9L641.7 67.0L641.4 67.1L640.6 66.5L639.3 66.1L640.6 66.1L640.6 65.9ZM928.6 67.4L928.0 67.4L927.8 67.2ZM930.6 72.4L930.6 72.1L929.7 71.8L929.8 71.3L929.6 71.1L930.7 70.5L931.0 70.6L931.0 70.8L930.3 71.2L930.4 71.9L930.7 72.2ZM907.7 53.8L906.8 53.7L907.5 53.6ZM897.7 52.4L895.7 52.4L896.6 52.2L898.4 52.1ZM867.9 65.7L867.2 65.9L865.5 65.6L867.5 65.5ZM787.2 48.6L786.6 48.8L783.8 48.6L786.7 48.4ZM799.9 52.5L800.4 52.8L800.1 52.9L798.6 52.5ZM757.4 53.4L757.6 53.4L757.6 53.5L756.9 53.5L756.8 53.8L754.2 53.5L754.3 53.3ZM756.8 51.4L755.6 51.6L754.1 51.5L757.4 51.0L757.5 51.2ZM738.7 51.0L737.7 50.9L738.1 50.7L739.0 50.7L739.1 50.9ZM699.1 62.1L697.6 61.8L697.9 61.5L698.4 61.5L699.9 61.7L699.3 61.7L699.1 61.9ZM701.3 60.6L700.9 60.7L701.0 60.6L701.5 60.4L702.8 60.4L702.2 60.6ZM722.8 59.1L720.8 59.0L721.7 58.9ZM679.6 70.8L679.4 71.0L678.7 70.9L679.2 70.7ZM677.5 68.2L677.1 68.0L677.2 67.6ZM686.7 78.6L686.3 78.6L685.3 78.0L686.9 78.1L687.0 78.4ZM633.5 43.6L632.1 43.4L634.0 43.2L634.2 43.3ZM637.1 43.9L633.6 43.8L635.8 43.5L636.7 43.7L636.6 43.8ZM635.3 41.1L634.7 41.1L634.3 40.9L635.7 40.8L635.9 40.9ZM647.9 43.1L646.6 43.1L647.3 42.9ZM645.1 42.6L644.7 42.7L643.5 42.6L643.7 42.4L643.7 42.2L645.1 42.4ZM659.2 43.9L657.1 43.8L657.2 43.7L658.8 43.5L659.5 43.6L659.8 43.8ZM656.3 41.1L657.1 41.6L656.4 41.8L654.5 41.7L652.6 41.2L654.8 40.9ZM634.0 71.7L634.1 71.9L633.9 72.0L633.6 71.8L632.3 72.5L630.4 72.8L629.2 72.6L628.7 72.0L628.9 71.4L629.1 71.2L630.5 70.8L631.3 70.8ZM669.0 42.0L666.7 41.7L668.3 41.3L670.9 41.2L671.5 40.7L673.8 40.8L674.4 41.1L674.5 41.4L672.1 41.8ZM654.6 43.5L652.9 43.4L652.5 42.8L652.0 42.6L652.2 42.5L655.9 42.6L658.0 42.9L655.7 43.0L655.4 43.0L655.3 43.3ZM665.8 41.6L665.9 41.7L665.5 42.2L662.8 42.7L660.7 42.5L659.1 42.7L658.1 42.3L658.4 41.9L659.2 41.6L661.3 41.7L664.3 41.5ZM663.0 41.3L660.2 41.2L661.6 41.0L663.9 40.9L664.2 41.1ZM642.7 43.3L640.4 43.3L639.2 43.1L641.8 42.7L643.6 43.1ZM652.2 42.9L652.3 43.3L652.2 43.5L652.0 43.6L648.6 43.5L649.4 43.3L649.4 42.9ZM654.2 39.8L656.2 40.1L654.3 40.3L654.7 40.5L653.2 40.9L651.5 40.6L650.7 40.7L648.6 40.7L647.9 40.4L649.8 40.4L652.2 39.8ZM645.9 40.9L650.6 41.2L653.9 41.7L650.2 42.1L645.8 41.9L644.2 41.7L644.1 41.5L645.0 41.4ZM669.7 39.6L665.6 39.4L669.9 39.4L670.1 39.5ZM655.5 39.4L654.5 39.4L655.0 39.1L658.4 39.1L658.3 39.2ZM747.2 44.6L745.7 44.6L743.7 44.2L742.9 43.8L743.8 43.7L745.8 43.7L750.1 44.0L749.6 44.3ZM744.2 40.8L743.3 41.0L739.9 40.9L739.7 40.8L743.0 40.7ZM876.0 59.2L874.4 59.4L873.8 59.2L873.6 58.8L874.1 58.6L875.9 58.6L876.3 58.8ZM879.2 59.5L882.3 60.4L882.6 60.6L882.5 61.2L877.6 61.0L875.1 60.7L873.1 60.9L872.5 60.7L874.3 60.6L876.2 59.6ZM862.5 55.6L861.2 55.7L861.9 54.5L863.1 55.1L862.6 55.3L862.7 55.5ZM863.2 59.5L863.0 59.5L861.0 58.6L862.8 59.0L863.4 59.3ZM867.8 108.0L868.5 108.1L867.3 109.1L866.6 108.5L866.0 108.8L866.9 107.7ZM951.2 70.6L948.9 70.4L947.4 70.0L948.2 69.6L949.0 69.5L951.7 69.9L951.8 70.1L951.6 70.1ZM936.4 98.9L935.9 99.2L935.8 99.0L936.6 98.4L936.7 97.9L938.9 97.3L939.1 98.0L939.0 98.2L938.1 98.3ZM944.4 108.6L944.4 109.0L943.3 108.4L942.6 107.7L942.0 107.5L942.5 107.3L943.4 107.4L943.3 107.8ZM912.8 122.9L912.3 122.9L912.3 122.7L912.9 122.0L913.1 122.1L912.8 122.5ZM917.1 119.4L916.4 119.2L917.2 118.9L917.3 119.2ZM915.8 120.3L914.4 121.0L914.0 120.9L913.9 120.4L915.1 120.1L915.7 119.3L916.3 119.1L916.3 119.7ZM910.9 124.2L910.6 124.3L911.0 123.9L911.3 124.0ZM915.1 119.0L914.8 119.0L914.6 118.8L915.0 118.8ZM908.3 126.9L908.0 127.0L908.2 126.8ZM905.3 129.1L904.8 129.4L904.6 129.2L905.0 129.2L906.1 128.5ZM899.2 132.3L898.5 132.5L899.1 131.8L900.8 130.9L901.5 130.9ZM896.3 133.2L895.4 133.4L894.4 134.0L893.8 134.1L892.6 135.2L891.7 135.5L892.7 134.4L894.4 133.4L894.5 133.0L894.8 133.3L895.5 133.3L896.7 132.6L896.9 133.1ZM891.2 137.2L891.0 137.2L891.0 137.1L891.5 136.9L891.7 137.1ZM889.9 135.3L890.3 135.5L890.8 135.4L890.7 135.6L889.6 135.9L889.1 136.3L888.2 137.0L888.1 137.4L887.8 137.3L887.9 136.9L888.7 136.4L889.6 135.3ZM802.4 58.2L802.0 58.5L800.8 59.0L798.9 58.8L797.3 58.3L798.3 58.3L798.9 57.8ZM703.3 44.7L706.9 45.1L704.4 45.1L704.4 45.0L703.1 44.9L702.8 44.7ZM713.4 41.6L710.6 41.6L711.2 41.3L712.8 41.3L714.5 41.4ZM688.5 61.6L686.8 61.7L686.5 61.6L686.7 61.2L686.7 60.9L687.6 60.6L689.4 60.5L691.0 61.2L691.0 61.4ZM707.0 63.6L705.0 63.6L706.3 62.9L707.3 62.8L708.7 63.0L709.0 63.2ZM712.0 62.5L710.3 62.5L709.7 62.2L711.1 61.6L712.1 62.0ZM719.1 55.6L719.3 55.8L718.8 55.8L718.6 56.0L717.3 55.7L717.9 55.5L718.5 55.6L718.4 55.4L718.7 55.3L719.1 55.3ZM661.2 69.7L661.2 70.3L659.3 70.3L658.9 70.2L658.7 69.9L657.2 69.8L655.9 68.9L656.8 68.4L657.5 68.4ZM555.9 107.5L554.9 108.3L555.7 108.5L556.5 108.4L556.6 107.5L557.0 107.5L558.9 108.1L560.2 108.1L560.9 108.6L560.5 109.3L560.7 109.9L552.3 109.6L553.0 109.2L553.3 108.4L554.7 108.2ZM589.6 131.2L589.8 130.9L590.2 130.9L591.6 131.3L591.9 131.5L592.5 131.5L592.8 131.7L592.8 132.0L593.3 132.1L594.6 133.2L595.6 133.0L596.0 133.0L596.5 132.8L597.5 133.0L597.0 133.8L595.7 134.0L595.1 133.7L594.6 133.7L593.6 134.5L592.6 134.5L591.9 134.7L590.9 135.5L590.0 135.5L589.2 135.2L589.6 134.2L589.5 133.7L587.8 133.1L587.0 133.2L586.7 133.0L589.8 131.6Z"},{"code":"RO","name":"Romania","d":"M575.2 132.8L575.9 133.2L576.7 133.4L576.8 133.2L578.4 132.9L579.2 133.3L578.8 134.4L577.5 134.6L577.6 134.1L577.3 134.0L577.0 134.2L577.1 134.5L576.8 135.1L577.0 135.1L576.4 135.8L576.4 136.6L576.2 137.2L575.3 137.2L574.8 137.0L574.4 136.6L573.1 136.5L572.2 136.1L569.9 136.6L568.9 137.2L568.0 137.4L561.9 136.9L561.1 137.0L561.0 136.7L561.4 136.4L560.5 135.9L560.0 135.5L560.1 135.2L560.6 135.0L560.0 134.8L558.9 135.2L558.4 134.9L557.0 134.4L557.4 134.3L556.9 134.0L557.3 133.6L555.5 132.8L555.4 132.1L555.2 132.1L554.0 131.1L555.0 131.1L555.4 130.8L556.3 130.7L558.7 127.8L558.7 127.5L559.4 127.0L560.3 126.9L561.7 126.0L562.4 126.3L564.5 126.5L565.5 126.4L566.4 127.0L567.9 126.5L569.8 126.3L570.1 125.7L571.2 125.6L571.9 125.9L573.6 128.0L574.9 128.9L575.3 129.8L574.9 131.5L575.1 132.3L574.9 132.5Z"},{"code":"QA","name":"Qatar","d":"M636.7 186.6L635.9 186.7L635.6 186.4L635.3 184.5L636.0 183.0L636.7 182.6L637.4 183.2L637.5 183.5L637.3 184.2L637.6 185.4L637.1 186.4Z"},{"code":"PT","name":"Portugal","d":"M454.2 165.3L455.5 165.6L455.1 165.8L454.6 165.8L454.1 165.5ZM476.6 141.9L478.0 141.4L478.3 141.7L478.1 142.0L478.3 142.2L478.9 142.0L480.3 142.2L480.9 141.8L482.4 141.9L482.6 142.6L483.2 142.7L483.4 142.9L481.5 144.3L481.8 144.9L481.8 146.0L481.2 146.5L481.6 146.8L481.4 147.4L481.0 147.7L479.9 147.8L480.4 148.3L480.9 149.1L481.3 149.3L481.2 149.7L480.6 150.2L480.4 150.9L481.0 151.6L481.4 151.6L481.3 151.9L480.8 152.0L480.1 152.7L480.0 153.1L480.3 154.2L479.1 154.6L477.1 154.3L476.0 154.5L476.5 153.5L476.6 152.7L476.3 152.2L476.5 151.6L476.3 150.9L476.9 151.0L476.5 150.7L475.4 150.9L475.3 150.4L475.9 150.1L476.2 149.5L476.6 149.3L476.1 149.4L475.6 150.1L474.7 150.2L475.0 148.6L475.6 148.1L476.4 146.6L476.3 146.2L476.8 144.9L476.9 144.1L476.5 142.9L476.7 142.5L476.3 142.3ZM433.3 154.7L432.8 154.6L433.1 154.6ZM417.0 148.4L416.6 148.5L416.6 148.2L417.0 148.2ZM427.8 150.4L427.2 150.3L427.0 150.1L427.7 150.0L427.9 150.1ZM423.6 150.7L423.1 150.5L423.5 150.4ZM424.9 150.9L425.2 151.0L424.7 151.1L424.1 151.0L423.9 150.7L424.3 150.6ZM431.6 152.5L432.8 152.5L432.7 152.7L432.2 152.8L431.4 152.7L431.1 152.3Z"},{"code":"PL","name":"Poland","d":"M562.9 117.2L563.1 117.7L564.3 118.9L563.9 119.1L564.2 119.7L563.9 120.1L563.2 120.1L560.5 122.1L560.4 122.3L560.6 122.9L560.5 123.2L560.9 123.5L560.8 123.6L558.7 123.1L558.4 122.8L557.7 122.6L556.2 122.6L555.6 122.9L554.3 122.7L553.8 122.9L553.5 123.2L552.7 123.2L552.7 122.7L552.3 122.6L551.8 122.1L551.1 122.7L550.6 122.7L550.5 122.4L550.2 122.4L550.2 122.1L549.6 121.7L549.5 121.4L548.1 121.0L547.6 121.2L547.0 120.8L546.9 120.7L547.3 120.5L547.2 120.3L546.4 120.5L545.0 120.0L545.3 120.5L544.4 120.8L543.2 120.0L543.8 119.6L543.4 119.4L542.7 119.5L540.9 119.0L540.7 118.6L540.0 118.5L540.0 118.8L539.5 118.9L540.0 117.9L539.7 117.3L539.3 117.2L539.3 116.8L538.9 116.4L539.3 115.7L538.8 115.0L539.0 114.6L537.7 113.7L538.4 112.9L538.0 111.5L538.9 111.7L538.8 111.3L537.9 111.0L543.2 110.1L544.2 109.4L548.2 108.6L548.9 108.6L550.0 109.0L549.2 108.9L549.8 109.7L550.6 109.9L552.3 109.6L561.1 109.8L562.5 110.4L562.9 111.8L563.7 113.3L563.7 114.1L562.4 114.6L561.8 115.2L563.1 115.9L563.0 116.4L562.8 116.7Z"},{"code":"PH","name":"Philippines","d":"M822.9 202.0L824.9 202.8L825.4 202.8L825.7 202.3L826.0 202.4L826.2 202.8L825.8 203.4L825.7 204.5L826.4 205.7L826.7 205.9L825.7 208.3L824.8 208.6L824.3 208.9L824.3 209.6L823.7 210.5L824.5 212.0L824.3 212.4L824.7 213.5L825.1 213.9L825.9 214.1L826.1 213.9L825.9 213.5L826.6 213.1L827.0 213.1L827.8 213.4L828.2 214.0L828.3 214.6L828.6 214.6L828.8 214.3L828.7 214.0L828.9 213.8L830.2 214.3L830.1 214.6L829.5 214.8L830.2 215.8L830.1 216.2L831.0 216.4L830.8 217.6L830.3 217.3L830.5 216.7L829.7 216.7L828.8 216.4L828.8 215.9L828.4 215.4L827.6 214.9L826.9 214.1L826.6 214.2L826.7 214.8L827.1 215.5L827.1 215.8L826.9 216.0L826.3 215.1L825.5 214.5L824.7 214.1L824.0 214.3L823.6 214.8L822.9 214.7L822.2 214.2L821.9 214.2L821.7 214.4L821.6 213.4L822.5 212.6L822.5 212.2L821.6 211.6L821.6 212.7L821.2 212.7L820.7 211.9L820.2 211.7L819.7 209.2L819.4 208.7L819.4 208.1L819.5 207.9L820.4 208.6L821.0 208.5L820.8 207.1L821.1 206.3L821.1 205.2L821.0 204.5L821.6 202.3L822.2 202.0ZM812.8 228.2L812.6 228.4L812.6 228.2L812.9 227.5L814.4 226.2L815.0 225.9L817.4 223.3L817.9 223.0L818.2 222.5L818.0 222.0L818.1 221.7L818.7 220.8L818.8 220.8L818.7 221.8L819.2 222.9L818.3 223.4L817.8 224.1L816.8 224.4L816.7 224.8L815.8 226.1L815.0 226.5L814.6 227.1ZM826.7 220.1L827.6 220.1L827.8 220.3L827.7 220.5L828.4 220.3L828.3 220.9L828.0 221.3L827.5 221.7L827.4 222.1L825.9 222.6L825.2 223.1L825.6 220.0L825.0 219.6L825.1 219.4L825.4 219.3ZM828.3 226.6L828.0 226.6L827.6 226.0L826.8 225.6L826.4 225.0L826.4 224.7L826.6 224.3L827.2 224.2L827.6 224.0L827.5 222.9L827.9 222.4L828.0 221.9L828.7 221.7L829.4 221.8L829.5 222.2L828.4 224.6L828.4 225.2L828.9 226.1ZM832.2 220.8L833.1 220.7L833.4 221.1L833.4 222.2L833.8 222.6L834.0 223.4L833.7 223.5L833.7 223.7L833.3 223.3L833.4 224.1L832.7 223.8L832.6 223.1L832.8 222.3L832.6 222.0L832.4 221.7L831.9 221.8L831.5 220.4L831.7 220.3ZM834.0 217.7L834.2 218.2L834.8 218.6L834.6 219.2L834.6 220.1L835.0 220.8L834.9 221.0L835.2 221.2L835.3 221.5L835.0 221.3L834.0 221.3L833.2 220.4L833.3 219.7L833.0 219.6L832.5 219.0L831.9 218.7L831.5 218.0L831.5 217.6ZM821.9 215.3L822.6 215.2L823.0 215.5L823.2 215.4L824.1 216.2L823.9 216.7L824.1 217.4L823.7 218.3L823.3 218.5L823.0 218.4L822.1 217.1L821.8 216.2L821.4 215.8L821.2 215.5L820.9 215.4L821.1 215.2ZM836.0 226.0L836.5 226.1L836.5 226.5L836.8 226.9L836.9 227.2L836.4 227.8L837.0 228.1L837.2 228.9L837.2 229.8L837.5 230.2L837.6 231.3L837.2 231.9L836.5 232.3L836.6 232.6L836.5 233.7L835.5 231.1L835.2 231.3L834.3 232.8L834.9 233.3L835.1 234.6L834.3 235.6L834.0 235.2L834.0 234.4L833.4 234.9L833.1 234.9L831.2 233.9L830.9 233.5L830.6 232.0L831.2 231.3L831.2 230.9L830.6 230.2L829.8 229.8L829.3 229.9L829.0 230.9L828.5 230.6L828.3 230.1L828.0 230.5L827.6 230.6L827.4 230.1L827.0 230.0L826.6 230.3L825.7 232.1L825.4 232.1L825.1 231.8L825.5 231.0L825.7 229.9L826.0 229.5L826.4 229.3L827.8 229.0L828.0 228.8L828.1 228.3L828.9 227.9L829.2 227.6L829.8 227.8L830.3 228.3L830.3 228.9L830.1 229.3L831.2 228.8L831.7 227.8L832.3 228.0L832.6 227.9L832.8 227.1L833.0 226.9L833.7 227.1L833.9 226.7L834.7 226.8L834.8 226.4L834.4 225.1L834.6 224.8L835.7 225.5ZM829.0 225.6L828.8 225.5L829.0 224.3L829.9 223.0L830.8 220.9L830.7 223.2L829.9 223.9L829.3 225.3ZM825.1 201.3L824.9 201.4L825.2 201.0L825.3 201.1ZM824.1 200.1L824.1 200.3L823.7 200.1ZM825.2 197.5L825.1 197.5L825.2 197.3L825.4 197.2ZM825.0 196.4L824.8 196.6L824.9 196.3ZM823.1 234.3L823.2 234.5L823.7 234.5L823.8 234.7L823.5 234.9L823.2 234.7L822.5 234.8L822.3 234.7L822.8 234.3ZM812.2 229.7L812.1 229.9L811.9 229.6L812.0 229.2L812.2 229.2ZM819.8 223.0L819.4 223.0L819.4 222.8L819.6 222.6L819.9 222.7L820.0 222.8ZM820.3 218.6L820.6 218.5L820.9 218.9L820.8 219.0L820.0 219.0L819.6 218.6L819.7 218.3ZM820.1 219.8L819.9 219.9L819.6 219.2L820.1 219.3ZM827.1 223.0L826.8 223.1L826.8 222.7L827.2 222.3L827.3 222.5ZM832.3 224.8L831.6 225.2L831.0 225.3L830.5 225.2L830.2 224.7L831.1 223.9L831.6 223.8L832.2 224.2ZM820.7 236.4L820.5 236.7L820.3 236.6L819.9 236.9L819.5 236.9L819.5 236.8L820.4 236.3ZM825.6 233.4L825.2 233.5L824.9 232.8L825.5 232.6L826.1 232.9L826.2 233.0ZM836.2 224.8L836.0 224.6L836.2 224.1L836.5 224.7ZM835.2 224.4L834.7 223.9L834.7 223.4L835.1 223.1ZM820.7 214.6L820.7 214.7L820.3 214.3ZM825.1 215.1L825.6 215.3L825.7 215.5L825.3 216.0L824.9 215.6L825.0 215.0ZM825.6 218.2L825.4 218.8L825.1 218.2L825.3 217.5L825.7 217.4ZM827.1 218.3L826.9 218.3L826.5 217.9L826.9 217.8L827.1 218.0ZM828.8 216.9L829.0 217.3L827.9 216.2L828.1 216.2ZM830.1 217.9L830.1 218.1L829.7 217.6L829.7 217.3ZM829.9 218.3L830.4 218.6L830.8 219.2L830.8 219.7L829.9 219.2L829.3 218.5L828.4 219.3L828.7 218.0L828.6 217.6L829.5 217.9ZM831.6 214.9L831.1 215.1L830.8 214.8L831.0 214.5L831.0 214.0L831.3 213.7L831.8 214.2ZM825.8 213.8L825.2 213.5L825.2 213.3ZM825.4 211.3L825.3 211.6L825.4 212.0L825.2 212.2L824.9 211.2ZM834.1 224.3L833.7 223.8L833.9 223.9ZM827.8 230.9L827.5 231.1L827.5 230.9ZM835.4 232.1L835.4 232.2L835.2 231.8L835.2 231.5L835.4 231.6ZM832.3 220.4L832.0 220.4L831.6 219.9L832.0 219.9ZM832.8 226.4L832.7 226.6L832.4 226.5L832.4 226.2L832.6 226.2ZM823.3 200.8L823.3 201.0L823.2 200.9L823.2 200.5ZM819.6 220.3L819.5 220.7L819.3 220.5ZM830.0 220.9L830.2 221.3L830.0 221.3ZM826.2 217.7L826.0 217.8L826.1 217.5ZM835.9 225.3L835.8 225.2L835.9 224.8ZM832.9 220.1L832.9 220.2L832.7 220.1L832.6 219.8ZM812.9 228.8L812.8 228.9L812.7 228.6ZM829.9 226.2L829.9 226.5L829.6 226.5L829.3 226.3L829.7 226.1Z"},{"code":"PE","name":"Peru","d":"M313.4 260.9L313.2 261.2L312.7 261.1L312.3 260.7L311.2 260.8L310.7 261.2L308.4 261.6L306.1 263.1L305.6 263.2L305.4 264.5L304.7 265.7L305.0 266.7L303.3 267.8L303.2 268.3L303.4 268.8L302.8 269.0L302.7 269.5L303.4 270.1L303.3 270.5L303.6 270.8L303.9 271.5L304.4 271.9L304.5 272.3L305.4 273.2L305.4 273.5L304.8 274.3L305.8 274.3L307.0 274.5L307.5 275.4L307.5 275.8L310.0 275.7L311.9 274.3L311.6 275.3L311.6 278.4L311.9 278.2L312.6 278.5L313.4 278.2L314.5 278.2L316.8 282.2L316.6 282.7L316.1 283.2L316.0 284.8L315.8 285.3L316.3 286.5L316.0 286.8L316.0 287.1L315.0 288.1L315.0 288.6L315.5 289.3L314.9 290.3L315.4 291.6L316.4 292.1L315.9 292.5L315.9 292.9L314.3 294.3L314.6 295.1L313.7 295.6L313.9 296.4L313.5 296.9L312.2 297.3L309.8 295.6L309.6 294.9L309.2 294.6L307.7 293.8L306.8 293.1L303.4 291.8L299.7 289.7L298.6 288.4L297.5 287.7L296.6 286.4L296.5 286.0L296.3 285.7L296.6 285.6L296.8 284.8L296.7 284.5L295.1 281.8L294.3 281.1L294.1 280.1L293.0 279.1L292.7 277.9L291.5 276.0L290.0 272.2L289.3 271.2L288.3 270.2L287.7 268.8L286.7 267.4L283.6 265.6L283.6 265.1L283.8 265.0L284.2 265.1L284.3 264.5L283.6 263.3L283.7 263.0L283.1 262.0L283.4 260.9L284.5 259.6L285.8 258.7L286.2 260.0L285.9 260.3L285.4 260.3L285.4 260.7L285.7 260.8L285.4 261.4L285.6 261.5L286.3 261.1L287.2 261.5L287.6 261.5L288.0 261.7L288.5 262.7L289.2 262.8L289.5 262.5L289.6 262.2L290.2 261.8L290.2 261.2L290.9 259.7L291.1 258.8L291.6 258.9L291.5 258.6L292.4 257.7L295.5 256.6L297.1 255.5L298.5 253.9L298.9 252.4L299.3 252.5L299.3 251.5L298.3 250.3L299.1 250.4L299.4 250.1L300.5 250.5L301.0 251.0L301.6 251.5L302.0 252.5L303.6 253.2L303.9 253.7L304.0 254.4L304.8 254.7L305.0 255.4L304.9 255.9L305.5 256.2L307.4 256.2L308.7 255.5L309.6 256.0L310.8 255.7L313.1 256.9L313.1 257.1L311.4 259.7L311.9 260.0L312.4 259.8Z"},{"code":"PY","name":"Paraguay","d":"M344.9 302.0L345.8 304.1L345.5 305.4L345.5 307.0L346.1 307.0L346.5 307.2L348.2 307.4L349.0 307.3L349.5 306.9L350.0 307.4L351.1 307.5L351.7 308.4L351.6 309.0L352.2 311.7L352.8 311.9L354.3 311.4L355.4 312.0L355.2 312.2L355.3 312.7L354.8 314.8L354.4 315.6L354.3 317.0L354.0 318.4L353.0 319.4L352.2 319.6L351.4 320.7L350.2 320.4L349.5 321.0L349.1 320.8L347.7 320.8L344.9 320.3L343.7 320.4L343.7 319.9L344.5 319.2L344.8 318.6L344.8 318.0L345.0 317.5L345.6 317.0L346.0 316.2L346.5 315.8L346.3 315.3L345.4 314.6L344.4 314.3L342.2 313.3L340.3 312.1L338.7 311.8L337.2 311.2L336.8 310.7L335.2 309.8L334.1 308.3L332.9 307.3L333.9 304.3L333.9 303.0L334.9 301.7L335.3 300.6L340.0 299.7L342.4 299.7L344.9 301.1Z"},{"code":"PG","name":"Papua New Guinea","d":"M907.9 262.3L907.7 262.5L907.3 262.0L907.1 260.7L906.1 259.2L905.0 258.8L902.8 257.3L902.0 257.1L902.2 257.0L902.2 256.6L903.3 257.4L905.4 258.4L908.0 260.6L908.4 261.2ZM905.1 261.1L905.6 260.9L906.4 261.2L906.3 262.4L906.0 262.8L905.4 262.9L905.3 263.1L905.7 263.8L905.5 264.1L905.0 264.3L904.0 264.3L903.8 264.8L903.3 265.3L901.3 266.1L899.1 266.2L898.4 265.7L897.6 265.8L896.6 265.1L895.7 264.9L895.6 264.6L895.6 264.3L895.8 264.1L897.3 264.1L898.3 264.4L899.6 264.2L899.9 264.0L900.2 262.9L900.5 263.1L900.2 263.7L900.5 264.2L902.4 264.0L903.5 262.8L904.5 262.6L904.4 262.0L904.1 261.1L904.2 260.8L904.9 260.9ZM875.9 273.5L875.9 267.8L875.6 267.4L875.9 266.4L875.9 256.7L876.3 256.7L880.1 258.3L882.7 258.8L884.2 259.8L885.3 259.9L886.9 261.2L887.6 261.3L888.7 262.4L888.7 263.9L892.1 265.3L893.0 265.3L893.5 265.6L894.1 266.3L894.3 267.2L893.9 267.3L892.3 267.3L891.9 267.6L892.5 269.0L893.9 270.3L895.0 270.9L895.3 272.1L895.9 272.4L896.2 273.3L897.9 273.3L898.0 273.7L897.9 274.2L898.0 274.5L900.0 275.0L899.4 275.3L899.7 275.8L901.0 276.3L902.3 276.4L901.7 276.6L901.2 276.6L901.3 276.9L901.7 277.1L900.9 277.5L900.0 277.3L899.3 276.7L894.0 276.0L893.5 275.6L893.1 274.9L892.0 274.2L891.8 273.8L891.9 273.4L891.6 273.4L891.0 273.1L889.4 270.8L886.6 270.1L886.3 269.7L885.4 269.5L885.1 269.8L884.4 270.0L883.7 269.8L883.1 269.2L883.8 270.5L883.6 270.5L883.7 270.7L883.6 270.7L882.7 270.6L883.0 271.1L881.6 271.4L880.1 271.5L879.9 271.4L879.6 271.1L879.2 271.1L879.5 271.1L879.9 271.6L880.8 271.5L881.6 271.8L882.3 272.6L882.3 273.1L880.4 274.0L879.3 273.6L877.7 273.7L877.1 273.6L876.4 273.8ZM894.7 265.0L894.1 264.5L894.1 264.2L894.8 264.5ZM889.4 262.2L889.2 262.3L889.0 262.0L889.3 261.7ZM907.1 258.1L907.1 258.3L906.8 258.0L907.0 257.8ZM905.6 257.6L905.5 257.7L905.2 257.4ZM899.4 254.0L899.1 254.1L898.8 253.8L898.9 253.5L899.3 253.7ZM902.9 275.8L903.5 275.7L903.3 276.3L902.6 276.0L902.1 275.0ZM900.9 274.5L900.3 274.1L900.6 273.7L900.9 273.9ZM903.0 272.5L903.0 272.7L902.8 272.5L902.9 272.1L902.7 272.0L903.0 271.7ZM911.4 279.3L911.0 279.5L910.7 279.3ZM882.9 271.9L882.2 271.6L882.9 271.6ZM892.5 264.0L892.0 263.7L892.3 263.4L892.6 263.5ZM892.2 255.1L893.2 255.2L892.6 255.6L891.3 255.5L890.8 255.7L890.8 255.5L891.1 255.1ZM901.2 256.9L900.4 256.9L899.9 256.4L900.6 256.1L901.1 256.4ZM901.4 274.1L902.1 274.3L902.3 274.5L902.4 274.9L901.2 274.8L901.4 274.6L901.2 274.1ZM907.0 273.1L907.5 273.1L907.9 273.4L907.9 273.7L907.3 273.6L906.7 273.2ZM909.4 279.6L910.0 279.9L909.5 280.0L909.0 279.8L909.0 279.6L908.8 279.7L908.9 279.6L908.5 279.2ZM882.9 272.3L882.6 272.2L881.9 271.7ZM905.2 257.3L905.2 257.0L905.4 257.2ZM902.4 277.2L902.4 277.4L902.1 277.3ZM909.8 260.6L909.6 260.6L909.8 260.4ZM915.9 267.2L915.8 267.5L915.3 267.7L914.3 267.3L913.9 266.8L913.9 266.3L913.4 266.0L912.7 265.3L912.6 264.0L913.6 264.5L914.6 265.8L915.5 266.4ZM912.4 264.0L912.1 263.2L912.4 262.9L912.6 263.5Z"},{"code":"PA","name":"Panama","d":"M293.7 227.7L293.4 228.1L294.1 229.4L293.7 229.8L293.7 230.1L293.2 230.5L292.6 230.2L292.7 230.6L292.3 231.4L291.5 230.6L290.9 229.2L291.2 229.1L291.3 228.7L291.6 228.4L292.6 229.0L292.0 228.5L291.7 228.1L291.4 228.4L290.9 228.1L290.9 228.5L290.6 227.8L289.1 226.8L288.0 226.9L287.5 227.2L287.2 227.7L287.3 227.8L285.4 228.8L285.4 229.2L286.5 230.2L286.6 230.7L284.9 231.4L284.3 231.2L283.8 229.6L283.6 229.8L283.5 230.2L283.3 230.3L282.7 230.1L282.1 229.0L280.9 228.9L280.7 228.6L279.5 228.5L279.0 228.7L279.0 229.2L278.6 228.5L279.0 228.2L278.9 227.5L279.4 227.0L278.8 226.6L278.8 225.6L279.2 225.3L279.6 225.5L279.8 225.3L280.3 225.7L280.4 226.3L280.8 226.3L280.7 226.7L281.1 227.0L281.9 226.9L281.6 226.4L282.5 227.2L283.1 227.4L284.4 227.1L285.2 226.6L286.3 226.3L287.8 225.3L289.0 225.4L289.5 225.7L290.7 225.8L291.8 226.2ZM289.6 228.7L289.4 228.3L289.6 228.2L289.8 228.5ZM282.4 231.1L281.7 230.8L281.8 230.4L282.1 230.4L282.1 230.9ZM280.7 225.8L280.7 225.9L280.5 225.7Z"},{"code":"PW","name":"Palau","d":"M858.9 231.0L858.8 231.0L858.7 230.6L859.1 230.1Z"},{"code":"PK","name":"Pakistan","d":"M704.7 158.1L705.5 159.5L705.3 159.8L704.3 160.5L702.8 160.6L701.9 161.1L698.1 160.4L697.2 160.7L696.8 161.4L697.3 161.7L697.1 162.2L698.0 162.5L697.3 163.1L697.7 163.6L697.3 164.4L698.1 165.0L698.3 165.5L699.1 165.6L699.2 166.2L700.0 166.3L700.9 166.8L700.7 167.1L698.8 168.0L698.7 168.3L698.9 168.9L698.7 169.6L699.0 170.0L698.2 170.4L697.1 171.5L697.2 172.1L696.8 172.4L695.7 172.8L695.3 173.8L694.4 175.2L692.9 175.9L691.7 177.9L688.8 178.6L688.5 178.4L688.3 178.0L687.7 177.8L687.1 178.2L686.4 179.2L685.4 180.1L685.4 181.1L687.1 181.7L686.9 183.2L687.4 183.7L688.4 183.8L688.4 184.5L689.5 186.4L689.3 186.7L689.5 187.1L688.6 187.5L688.2 187.4L688.1 187.1L688.0 187.1L686.9 187.4L686.7 187.6L686.1 187.7L685.5 187.4L683.5 187.5L683.4 187.3L683.3 188.2L682.1 188.3L681.6 188.8L681.0 188.4L680.9 188.6L680.4 188.6L680.4 188.3L680.2 188.4L680.0 188.3L679.5 187.7L679.1 186.2L677.9 185.9L677.9 185.0L677.4 184.3L676.9 184.0L676.3 184.3L677.2 184.4L672.7 184.8L672.4 185.1L670.8 184.5L670.5 184.7L669.5 184.6L669.3 185.0L667.1 184.9L666.2 185.2L665.9 185.0L665.1 185.2L664.2 185.1L664.4 183.6L664.7 183.4L664.9 182.4L665.7 182.0L666.0 182.1L666.5 181.5L668.4 181.3L668.8 180.0L668.4 179.7L667.4 179.8L667.5 179.1L667.4 177.2L666.8 177.2L666.3 176.8L665.0 176.4L664.3 175.8L663.5 174.3L662.2 173.0L666.6 174.2L669.5 174.0L670.9 174.2L671.7 173.8L673.6 173.8L676.6 173.0L676.8 172.7L676.6 172.4L676.9 170.6L678.2 169.4L679.9 169.5L680.6 169.2L680.2 168.8L681.8 168.0L682.5 168.1L682.9 168.0L683.7 168.5L684.7 167.7L684.6 166.4L685.1 165.8L685.3 164.9L686.5 164.6L687.4 164.2L687.4 164.0L687.0 163.3L686.3 162.6L686.4 162.3L686.7 162.2L688.4 162.5L689.5 162.2L689.6 161.4L689.2 161.0L691.0 159.3L690.8 159.0L690.9 158.4L690.5 157.6L689.8 157.1L691.0 156.1L691.4 156.1L692.4 155.4L693.7 155.1L695.0 155.0L696.7 154.9L697.4 155.1L698.9 154.5L699.7 154.7L700.4 154.7L700.9 154.8L701.1 155.3L701.8 155.3L702.4 155.7L702.6 156.2L702.4 157.1L702.9 157.2L703.1 157.6L704.1 157.5L704.2 157.8Z"},{"code":"OM","name":"Oman","d":"M656.6 197.9L656.4 197.9L656.4 197.6L657.0 196.7L657.2 197.1ZM641.6 207.1L638.6 201.0L646.6 198.5L648.4 193.3L647.2 191.5L647.2 190.9L648.0 188.8L647.9 188.3L649.3 188.0L649.1 187.6L648.7 187.5L648.9 185.8L649.3 185.7L649.3 185.9L649.5 186.2L650.4 185.6L651.0 186.9L652.3 188.2L655.5 189.1L656.2 189.1L656.7 189.4L658.5 191.6L659.5 192.0L659.5 192.7L658.3 194.6L657.1 195.6L655.9 197.4L655.2 197.4L655.3 196.9L655.1 196.9L654.3 197.8L653.9 199.3L654.2 201.0L652.5 201.3L651.5 201.7L651.1 202.1L650.8 203.2L650.4 203.6L647.9 204.0L647.3 204.7L647.4 205.4L646.8 206.1L646.1 206.3L645.5 206.1L644.2 206.2L643.0 206.8ZM650.1 183.9L649.7 183.8L649.8 182.9L649.5 182.8L650.3 182.1L650.5 182.1L650.4 182.7ZM650.1 184.9L649.9 185.0L650.0 184.8Z"},{"code":"NO","name":"Norway","d":"M555.0 72.0L553.6 72.1L554.3 72.5L554.0 73.0L553.3 73.3L554.0 73.5L553.3 73.8L548.8 73.3L548.4 73.3L548.5 74.2L547.8 74.8L546.2 74.4L544.8 75.0L544.2 75.7L543.2 76.0L543.0 76.2L543.8 76.9L543.7 77.1L541.1 78.6L541.3 79.1L540.1 79.4L538.8 79.5L539.0 80.4L538.6 81.7L536.4 83.5L537.5 83.8L537.7 84.4L537.5 84.8L537.2 85.0L535.2 84.8L534.1 85.0L532.5 86.1L532.6 86.3L532.0 86.8L532.6 87.6L532.3 87.8L532.3 88.7L532.8 89.4L532.4 90.9L534.3 91.8L533.9 92.6L532.8 92.7L533.6 94.2L533.3 95.1L532.5 95.6L531.8 95.7L531.1 96.4L531.5 97.2L531.0 98.1L530.6 98.1L530.3 97.6L528.9 97.4L528.4 96.9L528.3 95.9L528.1 96.1L528.2 96.4L527.7 96.6L527.8 97.2L527.1 97.9L526.2 98.0L525.5 97.6L525.9 97.9L525.8 98.0L524.8 98.3L525.1 98.4L524.9 98.6L521.8 100.1L519.9 100.4L518.7 100.4L518.3 100.1L518.0 100.3L517.6 100.2L517.8 99.8L516.1 99.5L515.2 99.1L514.7 98.6L515.0 97.9L516.3 98.2L517.0 97.9L516.3 98.0L515.7 97.7L515.9 97.4L515.9 97.1L517.1 96.5L514.3 97.5L513.8 97.5L513.7 97.3L514.1 96.3L514.6 96.1L515.4 96.2L516.6 95.8L515.6 95.9L515.3 95.7L516.2 95.1L516.4 94.7L517.4 94.3L517.5 94.4L517.4 94.9L517.9 94.3L518.7 94.0L516.4 94.4L515.7 95.2L513.7 96.3L513.6 96.0L513.9 95.1L515.2 95.0L514.1 94.8L513.7 94.2L515.1 93.6L514.0 93.9L513.6 93.7L513.5 93.5L513.4 92.7L518.1 92.4L518.8 92.9L518.8 92.5L520.3 92.2L519.7 92.2L519.6 92.0L519.8 91.6L519.5 91.8L519.4 92.3L519.1 92.3L517.8 92.2L517.6 92.0L517.3 92.4L517.0 92.4L514.5 92.5L513.6 92.3L513.4 92.1L513.3 91.6L514.2 91.5L513.1 90.9L513.1 90.5L514.6 90.4L516.0 90.7L517.9 90.5L514.0 90.3L513.6 90.1L513.7 89.8L514.3 89.8L514.8 89.4L515.8 89.1L516.2 89.3L517.5 89.1L517.8 89.0L516.4 89.1L516.9 88.6L518.6 88.6L520.2 88.8L520.5 88.7L520.1 88.6L520.1 88.4L521.6 88.3L518.0 88.3L518.5 87.8L520.2 87.3L521.6 87.4L523.0 88.0L521.8 87.2L522.1 86.9L523.0 86.7L522.9 86.5L522.3 86.3L522.9 86.1L523.6 85.9L524.4 86.1L524.2 86.3L524.4 86.4L524.9 86.1L525.9 86.0L526.7 86.6L527.6 86.4L528.7 86.4L528.5 86.2L528.6 86.0L530.3 85.5L529.8 85.3L530.5 85.0L529.5 85.1L529.1 85.2L529.5 85.4L529.2 85.6L526.8 86.3L526.5 86.3L526.0 85.8L525.6 85.8L525.6 85.6L528.2 83.9L530.7 83.1L531.0 82.9L530.8 82.9L530.1 83.1L530.3 82.7L530.6 82.5L532.4 82.0L532.8 82.2L534.0 81.9L534.4 81.6L533.1 82.0L532.4 81.7L532.3 81.5L533.8 80.1L534.8 80.0L534.1 79.6L536.5 79.4L537.4 79.1L535.0 79.3L534.8 78.8L535.2 78.2L536.3 77.8L537.2 77.8L536.4 77.5L537.6 77.0L541.1 76.8L538.5 76.6L539.9 75.8L541.1 76.1L541.6 76.4L541.5 76.1L541.8 75.9L540.7 75.7L540.6 75.6L540.9 75.4L540.8 75.3L539.6 75.6L539.4 75.5L539.5 75.2L540.4 74.8L541.7 74.8L540.8 74.5L542.7 74.1L543.0 74.6L543.5 75.0L543.4 74.7L543.7 74.5L543.4 74.3L543.2 73.9L543.7 73.7L545.2 73.8L546.8 73.6L546.5 73.5L544.2 73.5L544.0 73.3L544.4 73.1L546.4 72.7L547.2 71.9L548.3 71.7L548.2 71.3L548.7 70.9L549.7 71.3L550.3 71.3L550.4 71.3L549.6 70.9L550.6 70.7L551.2 70.2L552.5 70.1L552.4 71.0L553.2 70.0L554.2 69.7L554.4 69.9L554.2 70.5L553.5 71.2L553.6 71.3L554.6 70.7L555.3 70.8L554.8 70.3L554.8 69.9L555.0 69.8L556.4 69.8L556.7 69.5L557.2 69.5L558.6 70.0L558.1 69.4L556.9 69.0L559.3 68.8L559.5 68.9L560.5 68.6L561.2 68.8L561.5 69.3L562.3 69.6L562.4 69.5L562.1 69.3L562.3 68.9L565.1 67.7L564.7 67.4L565.8 67.0L567.4 67.4L567.8 67.2L568.7 67.4L567.4 68.1L567.1 68.7L566.7 69.0L566.8 69.3L567.2 69.2L570.7 67.2L571.1 67.1L571.3 67.4L570.8 67.8L571.1 67.9L570.9 68.5L572.0 68.2L572.5 67.6L573.5 67.5L572.6 67.1L573.6 66.7L575.7 67.0L575.5 67.4L574.4 67.8L575.4 67.8L575.2 68.1L575.2 68.9L576.3 67.6L576.9 67.3L577.6 67.3L579.3 67.9L580.2 67.7L580.6 68.0L580.6 68.2L581.6 68.2L582.5 68.5L582.5 68.8L580.7 69.2L576.7 69.2L576.8 69.3L578.9 69.6L579.2 70.2L580.2 70.3L580.6 69.9L581.1 70.3L581.3 70.1L582.3 70.1L582.5 70.6L582.3 70.7L580.5 70.5L580.2 71.0L578.4 71.4L577.9 71.9L577.2 72.1L576.9 71.8L576.9 71.7L578.2 70.9L577.7 70.4L575.8 70.0L574.0 69.4L572.3 69.8L570.7 69.8L569.5 70.4L568.7 71.4L568.7 72.2L567.3 72.6L566.9 73.1L566.5 73.2L563.6 72.6L563.2 72.9L562.2 73.0L559.8 72.9L559.5 72.5L557.6 71.4L556.2 71.6L556.3 71.9L556.2 72.0ZM513.2 92.5L512.8 92.5L512.9 92.3L513.1 92.2ZM513.6 94.5L513.6 94.8L513.3 94.8L513.2 94.2ZM579.9 70.1L579.3 70.1L579.6 69.8L580.1 70.0ZM531.9 80.8L531.4 80.8L531.7 80.6L532.0 80.7ZM522.6 85.9L522.1 85.8L523.5 85.6L523.4 85.8ZM521.6 86.7L520.8 86.5L521.5 86.4L521.7 86.5ZM562.5 67.5L561.5 68.0L560.9 68.2L559.6 68.2L558.7 67.9L561.2 67.7L561.9 67.5ZM568.2 66.6L569.7 66.9L568.2 67.1L567.5 66.8ZM563.0 68.1L563.0 68.4L562.1 68.8L561.1 68.6L561.4 68.3L562.8 68.0ZM564.0 68.1L563.5 68.2L563.1 68.0L563.1 67.8L563.4 67.6L563.9 67.8L564.2 67.9ZM537.0 74.0L537.7 74.1L536.7 74.4L535.8 74.5L535.3 74.7L535.2 74.5L536.1 74.1ZM534.6 75.0L534.2 75.2L534.6 74.7L535.0 74.6ZM540.6 72.3L541.1 72.7L540.9 73.0L540.6 73.1L539.7 73.1L539.3 73.0L538.7 73.1L538.3 72.9L538.8 72.6L539.5 72.7L539.7 72.4L540.1 72.4L540.1 72.1ZM552.7 69.0L553.6 69.3L552.7 69.4L552.3 68.9ZM555.4 69.3L554.4 69.2L555.1 69.0L555.5 69.0ZM551.3 69.4L552.3 69.5L552.2 69.6L551.6 70.0L550.7 70.2L550.1 70.6L548.7 70.8L548.2 70.6L548.6 70.5L548.9 70.2L549.8 70.1L549.8 69.8L550.8 69.5L551.0 68.9L551.2 68.9ZM533.4 80.1L533.1 80.0L533.5 79.9L534.1 79.9ZM533.1 79.8L532.9 79.8L533.2 79.4L533.7 79.4L533.5 79.7ZM530.0 82.8L528.6 82.8L529.4 82.5L529.7 82.5ZM546.7 70.6L548.0 70.8L548.2 71.1L547.8 71.3L547.9 71.6L546.6 71.6L545.6 72.1L544.8 72.0L545.3 71.8L545.3 71.2L546.3 71.1L546.3 71.0L545.9 70.9ZM542.0 73.3L542.8 73.0L543.1 72.5L543.5 72.5L543.9 72.6L544.1 72.9L544.1 73.1L542.6 73.7L541.2 73.9L540.7 73.7L539.0 74.2L538.0 74.2L538.0 74.0L538.9 73.7L540.3 73.6L541.1 73.1L541.5 72.5L541.2 72.3L541.3 72.0L542.6 71.4L543.0 71.4L543.0 71.6L542.2 72.1L542.5 72.8ZM476.1 67.4L475.7 67.4L477.8 66.6L478.7 66.5L478.7 66.7L478.7 66.9ZM551.3 58.2L550.9 58.3L550.1 58.0L551.2 57.9L551.4 58.1ZM571.7 47.3L570.6 47.1L570.4 46.9L570.9 46.8L572.0 47.1ZM586.7 43.5L584.0 43.5L589.7 43.2ZM557.6 47.4L558.8 47.4L559.5 48.3L561.3 48.3L562.5 48.5L561.7 48.7L561.6 49.0L563.2 49.3L564.6 49.2L566.4 49.6L564.3 49.8L563.3 50.3L561.6 50.5L560.8 50.8L559.8 50.7L560.0 50.6L559.8 50.4L560.5 50.1L555.8 50.3L555.7 50.1L556.5 49.9L556.9 49.5L557.7 49.1L556.1 48.8L555.4 48.3L554.7 48.1L554.8 47.9L553.9 47.7ZM555.7 43.1L557.5 43.2L559.4 43.7L559.8 43.3L559.9 42.7L561.4 42.6L562.2 42.7L561.6 43.3L563.2 43.2L565.1 42.9L568.9 43.3L571.6 43.4L572.4 43.6L572.5 44.0L569.3 44.8L568.4 45.3L566.0 45.4L563.9 45.9L561.1 45.8L560.5 45.5L561.0 45.3L555.6 45.3L553.1 45.0L552.5 44.8L552.7 44.8L554.6 44.7L555.4 44.4L550.5 44.5L548.9 44.1L548.7 44.0L550.3 43.7L547.8 43.4L550.1 43.3L551.6 43.5L552.1 43.4L551.6 43.3L551.1 42.9L552.7 43.2L552.8 42.9L552.3 42.6L554.3 42.7ZM544.8 44.0L545.9 43.9L547.6 44.3L547.9 44.5L547.2 45.0L547.3 45.1L547.1 45.4L549.1 44.8L550.2 45.3L550.2 45.6L549.8 45.7L550.9 46.0L552.7 46.0L553.0 46.2L553.6 46.2L553.8 46.0L555.0 46.1L555.4 46.2L554.7 46.4L557.0 47.0L552.5 47.4L551.1 48.0L550.6 48.3L550.7 48.7L549.2 48.9L549.0 49.8L548.6 50.2L547.6 50.2L547.0 50.5L545.7 51.4L546.0 51.6L545.3 52.0L545.5 52.4L544.5 52.6L541.5 51.8L540.3 51.3L538.3 50.9L537.5 50.5L537.3 50.2L538.3 50.0L539.2 50.2L539.8 49.7L545.4 49.5L545.1 49.2L537.6 49.5L536.8 49.3L536.5 48.9L537.2 48.7L538.2 48.9L538.0 48.7L541.9 48.3L541.8 48.2L542.1 48.1L545.3 48.0L545.8 47.9L544.6 47.9L543.9 47.6L544.8 47.2L542.5 47.7L541.1 47.7L540.7 47.4L541.0 46.9L540.0 47.3L539.2 47.1L538.6 47.2L538.7 47.4L538.5 47.7L539.0 47.9L537.6 48.2L535.1 48.3L531.4 47.1L531.3 46.8L531.6 46.8L530.3 46.5L532.7 46.6L533.1 46.5L532.0 46.3L531.7 46.0L532.2 45.7L531.9 45.6L530.9 45.6L531.0 45.8L530.7 46.0L529.9 46.0L528.6 45.0L528.8 44.7L528.5 44.4L529.0 44.3L529.7 44.5L530.0 44.3L531.2 44.2L532.8 44.5L532.6 44.3L532.7 44.3L534.0 44.4L536.5 44.1L537.1 44.2L537.1 44.4L536.7 44.5L534.8 44.6L533.5 44.9L535.6 44.9L535.7 45.1L537.2 45.5L537.5 45.4L537.4 44.8L538.9 44.3L539.6 44.4L542.0 45.9L543.6 46.4L542.3 45.0L542.2 44.5L542.9 44.1L542.9 43.8L543.3 43.7ZM530.0 47.4L530.0 47.5L531.5 47.8L532.3 48.3L529.7 47.7L528.3 47.0L528.2 46.6L529.2 46.8L529.7 47.1L529.5 47.2ZM550.0 43.0L549.4 43.1L548.4 43.0L548.8 42.9ZM577.5 46.6L579.1 46.6L578.2 46.7L574.4 46.7L576.0 46.4Z"},{"code":"KP","name":"North Korea","d":"M842.3 150.4L841.8 151.1L841.4 151.2L838.9 151.3L837.8 152.3L837.7 152.6L837.0 152.4L836.3 152.7L836.1 152.4L835.4 152.1L834.3 152.8L834.2 152.4L833.3 152.2L833.9 151.8L832.5 151.7L833.0 151.4L833.0 151.2L833.5 150.6L834.8 150.3L833.8 150.0L834.4 148.7L834.3 148.1L832.7 147.5L832.4 147.9L832.2 147.4L831.6 147.1L831.7 146.6L833.0 145.7L834.4 145.2L835.3 144.7L836.0 144.6L837.3 143.4L837.6 142.7L838.4 142.3L839.1 142.9L841.7 143.3L842.1 142.7L841.4 142.0L841.5 141.8L843.8 141.6L844.5 141.2L844.8 140.7L845.4 140.7L845.9 140.6L846.3 139.2L846.9 139.2L847.3 139.4L847.3 139.8L848.0 140.3L848.5 141.0L847.9 141.0L847.3 141.3L846.0 142.5L845.8 142.8L846.0 143.5L845.9 144.7L844.9 145.0L844.3 145.6L843.2 146.1L842.7 146.6L841.2 146.9L840.2 147.5L840.1 147.7L840.1 148.3L840.1 148.5L839.8 148.5L839.7 148.9L840.8 149.2ZM833.1 148.1L832.9 148.2L832.9 148.0L833.2 147.9Z"},{"code":"NG","name":"Nigeria","d":"M519.5 238.6L519.0 238.7L519.3 238.3L519.5 238.4ZM536.3 214.7L537.5 216.3L537.9 218.1L538.7 218.3L539.0 218.7L538.9 220.3L537.9 221.0L537.3 221.1L536.5 222.0L536.1 222.7L535.8 223.8L535.4 224.1L535.2 225.3L534.5 225.7L533.9 227.5L533.6 227.8L533.1 227.8L532.6 228.7L532.0 230.4L531.4 231.3L531.6 231.7L530.9 232.2L530.8 232.7L530.4 233.2L529.6 233.4L529.4 232.6L528.3 231.8L527.8 232.3L527.2 232.2L527.0 232.0L526.1 232.6L525.8 233.2L524.2 234.5L523.8 235.1L523.5 236.6L522.8 237.7L522.5 237.8L522.0 237.3L522.2 238.0L522.1 238.3L520.4 238.3L520.1 238.0L519.9 238.3L519.4 238.3L518.9 237.8L519.1 238.1L519.1 238.4L518.5 238.7L518.0 237.8L518.3 238.7L517.7 238.8L517.5 238.5L517.5 238.8L516.7 238.9L516.7 238.6L516.5 239.0L515.9 238.8L514.9 238.0L514.4 236.8L514.6 236.7L514.3 236.4L514.3 236.2L514.7 236.1L514.8 235.9L514.4 236.1L513.9 235.7L514.6 235.5L514.3 235.5L514.2 235.3L513.8 235.6L513.6 235.5L513.6 235.1L513.0 234.5L511.8 233.6L509.3 233.5L509.9 233.0L509.1 233.2L508.9 233.5L507.2 233.6L507.4 232.7L507.3 232.0L507.4 230.7L507.2 229.7L507.4 226.7L508.1 226.6L508.4 225.6L508.9 225.1L508.9 224.8L509.5 224.5L509.6 224.2L509.6 223.3L510.1 223.1L510.2 222.5L509.9 221.4L509.3 220.6L509.8 219.7L509.6 219.4L509.7 217.7L510.5 217.1L510.8 216.7L511.1 215.3L511.8 214.8L512.9 214.5L514.0 214.5L514.6 214.2L516.8 214.8L518.5 216.5L519.6 216.2L520.9 215.6L521.6 215.7L523.3 216.7L525.6 217.0L526.8 216.0L527.9 215.6L530.4 215.6L532.0 216.0L532.3 216.3L533.2 216.2L533.7 215.6L534.3 215.3L535.5 214.8Z"},{"code":"NE","name":"Niger","d":"M536.3 214.7L535.5 214.8L534.3 215.3L533.7 215.6L533.2 216.2L532.3 216.3L532.0 216.0L530.4 215.6L527.9 215.6L526.8 216.0L525.6 217.0L523.3 216.7L521.6 215.7L520.9 215.6L519.6 216.2L518.5 216.5L516.8 214.8L514.6 214.2L514.0 214.5L512.4 214.6L511.1 215.3L510.8 216.7L510.5 217.1L509.7 217.7L509.6 219.4L509.8 219.7L509.6 219.8L507.5 218.1L506.3 218.5L506.4 219.3L505.5 218.3L505.5 218.1L505.9 217.9L505.6 217.3L504.8 217.5L504.2 217.4L502.6 216.4L502.6 215.5L503.2 215.6L502.4 214.9L501.6 214.7L501.0 213.7L501.0 213.3L500.4 212.6L500.6 211.4L502.5 211.4L503.5 210.6L508.0 210.5L508.2 210.2L509.3 210.4L509.4 210.1L510.3 209.4L511.2 207.3L511.3 206.2L511.3 200.7L515.6 199.8L520.0 196.2L531.9 189.4L535.9 190.2L537.9 191.7L539.9 190.7L540.5 194.5L541.6 196.0L541.4 196.2L541.6 196.6L542.6 197.6L542.0 198.7L541.3 206.4L538.3 209.4L535.9 212.9Z"},{"code":"NI","name":"Nicaragua","d":"M278.2 211.4L277.9 211.8L277.7 211.6L277.6 211.8L277.9 212.0L278.2 213.0L277.6 213.9L277.2 215.7L277.3 218.0L277.0 217.9L277.1 217.2L276.7 217.8L276.9 218.3L276.9 219.0L276.6 218.9L276.5 219.4L276.8 219.5L276.9 220.0L276.4 220.9L276.6 221.6L277.0 221.9L276.8 222.2L276.2 222.3L275.6 222.2L275.1 221.7L274.1 221.5L273.6 221.8L271.8 221.2L271.3 221.5L270.8 220.8L269.4 219.7L268.7 218.7L266.2 216.7L266.4 216.4L267.0 216.7L268.1 216.4L268.2 215.9L268.8 215.7L268.7 214.5L269.8 214.5L270.6 213.8L271.4 214.3L271.5 214.0L272.9 213.0L272.9 212.6L273.2 212.3L273.4 212.0L273.7 211.8L274.3 212.2L274.8 212.3L277.0 211.7L277.2 211.4Z"},{"code":"NZ","name":"New Zealand","d":"M961.6 356.4L961.9 356.4L963.9 355.5L964.0 355.5L963.7 355.7L963.5 356.4L964.1 355.9L964.0 355.7L964.8 355.7L964.1 356.3L965.0 356.0L965.0 356.2L964.2 356.8L964.4 357.1L964.2 357.4L964.8 357.6L962.8 359.6L961.9 360.8L960.3 361.5L960.6 361.8L960.1 362.0L960.5 362.0L960.8 362.4L961.5 362.6L961.6 362.9L961.5 363.1L960.0 363.0L960.2 362.8L959.9 362.7L959.5 363.1L958.8 362.7L959.1 363.2L956.6 364.1L956.8 364.2L956.4 365.8L956.0 365.8L956.4 365.9L956.3 366.1L955.8 366.6L955.2 367.8L955.4 368.2L954.2 368.6L952.5 370.0L950.9 370.2L950.0 370.0L949.0 370.1L948.9 369.7L948.5 369.5L947.6 369.5L947.2 369.1L946.8 369.0L946.3 369.2L944.9 369.2L944.6 368.9L945.1 368.5L944.6 368.7L944.4 368.7L944.6 368.3L944.0 368.5L944.0 368.1L945.3 367.8L944.8 367.8L944.8 367.7L945.3 367.4L944.6 367.4L944.7 367.1L945.1 367.1L945.0 366.8L945.7 367.1L945.6 366.8L945.9 366.7L945.4 366.6L945.4 366.3L945.7 366.1L946.0 366.2L945.8 366.0L946.4 365.6L946.6 365.9L946.6 365.4L947.4 365.0L947.8 365.1L947.6 364.7L949.0 363.6L950.8 363.1L951.1 363.2L951.1 362.8L952.9 362.2L952.9 362.0L953.1 362.0L953.0 361.9L954.0 361.3L954.4 361.3L954.1 361.1L954.6 360.9L955.0 361.1L954.7 360.9L955.1 360.7L955.3 360.9L955.3 360.7L955.9 360.1L956.1 360.5L956.1 360.1L956.5 359.6L956.8 359.5L956.7 359.3L957.3 357.7L958.0 357.5L958.5 357.1L959.0 355.6L959.4 355.1L960.4 354.4L961.2 354.4L960.6 354.5L960.5 354.8L960.7 355.1L961.3 355.3ZM963.8 355.3L963.4 355.5L963.5 355.2L963.9 354.9ZM944.7 367.7L944.6 367.9L944.1 367.8L944.5 367.6ZM945.3 366.5L945.4 366.8L945.0 366.6ZM948.4 370.8L948.1 371.0L948.6 371.1L948.6 371.3L946.7 371.8L947.5 370.9L947.4 370.4L947.9 370.4ZM968.1 343.5L968.1 343.7L967.9 343.6L967.6 343.1L967.8 343.0ZM962.1 340.1L962.1 340.2L962.5 339.8L962.6 340.1L964.3 340.6L964.4 341.0L964.9 340.9L965.4 341.7L965.4 341.9L965.5 342.2L965.1 342.3L966.1 343.6L966.0 344.1L966.2 344.4L965.9 345.0L966.4 345.1L966.5 345.0L967.5 345.4L967.7 345.9L968.1 345.9L968.0 344.6L967.7 344.2L967.9 344.0L968.5 344.7L968.7 344.7L969.3 346.5L969.6 346.8L969.7 346.9L969.4 346.9L969.6 347.0L972.7 347.9L973.5 347.7L973.9 347.2L974.7 346.8L975.4 346.8L976.1 347.2L975.7 347.9L975.4 349.4L974.6 349.8L974.4 351.2L974.1 350.8L973.4 350.7L972.2 351.1L971.9 351.5L971.8 352.0L972.3 352.3L971.6 353.5L969.3 356.2L967.5 357.3L967.3 357.2L967.1 356.8L966.4 356.8L966.3 356.3L966.0 356.5L965.7 356.4L967.1 354.7L967.3 353.9L967.1 353.4L966.7 353.0L963.8 351.8L963.4 351.4L963.6 350.9L965.1 350.4L965.6 350.0L965.9 348.5L966.2 348.0L966.1 347.7L966.5 347.5L965.9 346.5L966.0 346.3L965.6 345.6L965.8 345.6L966.0 345.9L966.1 345.7L966.5 345.6L966.1 345.2L965.3 345.2L964.5 344.1L965.1 344.4L965.2 344.1L964.9 343.8L965.0 343.4L964.7 343.2L964.7 343.4L964.1 343.1L963.8 342.6L963.8 342.8L964.4 343.6L964.3 343.8L962.4 341.6L963.0 341.0L962.3 341.5L961.6 340.8L961.8 340.3L960.5 338.8L961.5 338.8L961.2 339.0ZM951.1 385.3L951.3 385.5L951.0 385.5L950.7 385.3ZM943.3 380.9L943.3 381.1L942.4 381.0L942.9 380.6L942.9 380.3L943.4 380.3L943.1 380.7ZM30.2 362.8L29.6 363.1L29.6 362.8L29.3 362.9L29.8 363.5L29.3 363.7L29.0 363.5L29.3 363.2L29.2 363.0L28.4 363.0L29.2 362.7ZM30.2 364.3L30.1 364.0L30.3 364.1Z"},{"code":"NU","name":"Niue","d":"M47.2 299.2L46.9 299.3L46.8 299.2L47.1 298.9Z"},{"code":"CK","name":"Cook Is.","d":"M74.0 304.8L73.8 304.7L74.0 304.6Z"},{"code":"NL","name":"Netherlands","d":"M516.0 119.2L515.3 119.2L515.0 118.9L515.3 118.7L515.5 118.1L514.6 117.8L513.9 117.8L513.4 117.3L512.9 117.5L512.7 117.3L512.4 117.4L512.0 117.3L511.7 117.6L509.6 117.4L509.2 117.1L510.0 117.0L511.4 117.3L510.7 117.0L511.2 117.0L510.5 116.4L512.0 115.2L512.7 113.5L513.5 113.5L514.3 113.1L514.8 112.7L515.7 112.4L518.2 112.2L518.6 112.5L519.2 112.7L519.2 113.4L518.8 114.3L518.0 114.3L517.8 114.6L518.7 114.9L518.7 115.3L517.9 115.7L518.1 116.0L518.0 116.2L516.9 116.4L516.4 116.3L515.9 116.5L516.5 117.4L516.2 118.0L516.3 118.2L515.6 118.5L516.1 118.8ZM511.3 117.5L510.4 118.0L509.5 117.8L509.2 117.9L508.9 117.6ZM513.0 113.2L512.8 113.4L512.6 113.3L513.0 112.9ZM510.5 116.6L510.9 116.9L510.5 116.9L509.9 116.7ZM318.1 218.7L318.0 219.0L317.7 218.3L318.1 218.5Z"},{"code":"AW","name":"Aruba","d":"M313.6 217.9L313.2 217.7L313.2 217.5Z"},{"code":"CW","name":"Curaçao","d":"M316.7 218.9L316.0 218.7L315.6 218.1Z"},{"code":"NP","name":"Nepal","d":"M735.0 178.2L735.1 178.5L734.6 180.1L735.1 180.9L734.8 181.9L734.7 182.0L733.1 181.9L732.8 182.0L732.2 181.9L732.0 181.5L731.2 181.9L729.4 181.3L728.8 181.4L728.4 180.8L727.2 181.0L727.0 180.8L725.8 180.3L725.6 179.6L724.2 179.1L723.5 179.4L722.5 179.2L722.1 179.4L720.6 179.1L720.5 178.7L719.9 178.7L718.6 178.0L718.3 178.2L716.8 177.4L716.5 177.0L714.9 176.1L714.4 176.2L713.5 175.6L714.0 174.7L714.2 173.8L715.0 172.8L715.8 172.2L716.5 172.6L717.1 171.8L718.3 171.7L718.8 171.8L719.3 172.5L720.9 173.5L721.7 173.7L722.9 174.8L723.8 174.5L724.3 174.7L724.6 175.5L726.1 176.4L727.1 176.3L727.0 177.0L728.5 177.1L729.3 178.1L729.7 177.5L730.4 178.0L731.0 177.6L732.4 178.2Z"},{"code":"NA","name":"Namibia","d":"M562.3 295.5L564.7 295.1L566.0 295.2L566.7 295.3L567.4 295.9L566.4 295.9L565.4 296.5L565.0 296.3L564.7 296.5L563.1 297.6L562.9 297.6L561.9 296.4L555.9 297.2L555.9 306.7L553.3 306.7L553.3 323.3L552.1 323.7L551.1 324.6L550.2 324.4L548.3 324.4L546.5 324.0L546.3 323.5L546.3 322.9L545.5 322.3L545.0 322.5L544.7 323.3L543.9 323.8L541.9 322.1L540.8 320.3L540.4 319.1L540.4 318.3L539.9 317.8L539.6 316.3L539.6 314.5L538.7 312.4L538.6 310.0L538.4 309.2L538.5 309.0L538.7 309.1L538.7 308.8L538.6 307.9L535.9 303.9L535.1 302.0L533.2 298.8L532.1 297.6L531.4 296.4L531.3 294.5L532.0 294.3L533.5 294.4L534.9 293.7L535.9 293.9L537.4 294.9L549.1 294.9L549.9 295.6L550.5 295.9L554.4 296.1L555.3 296.5L556.3 296.3L557.1 296.4Z"},{"code":"MZ","name":"Mozambique","d":"M583.4 307.7L586.5 304.9L586.3 304.5L586.6 304.0L586.6 303.3L587.1 302.9L588.0 301.5L588.0 301.2L587.4 300.0L587.6 299.2L587.2 298.8L587.3 298.5L587.7 298.3L588.0 297.3L587.9 294.5L587.7 293.5L587.9 293.1L586.0 292.4L585.2 292.3L584.5 291.8L583.3 291.3L581.1 291.2L581.0 290.0L580.6 288.6L588.5 286.1L589.7 287.6L591.7 287.2L592.0 287.6L592.1 289.0L592.1 289.4L591.3 291.0L591.7 291.5L591.8 291.9L593.5 293.4L593.5 294.0L594.1 294.1L594.1 293.3L593.8 292.7L594.3 291.7L595.3 291.4L595.7 288.4L595.6 287.8L594.0 285.8L593.1 284.9L592.4 284.8L592.2 284.4L591.6 281.4L592.3 280.0L594.8 279.9L595.4 279.5L595.8 279.5L596.8 280.2L597.8 280.1L598.6 279.8L599.7 280.2L600.6 279.9L601.1 279.1L601.8 279.1L602.6 279.4L603.5 278.9L604.9 278.7L606.6 277.9L607.9 277.0L608.3 277.5L608.0 277.8L608.3 277.9L607.7 279.2L608.1 280.9L608.0 282.2L608.2 282.6L608.1 283.1L607.8 283.5L608.2 283.5L608.3 286.4L608.6 286.6L608.4 287.5L608.7 287.2L608.9 287.9L608.3 289.0L608.4 289.3L608.2 289.9L607.0 291.2L606.6 291.8L606.1 292.0L606.3 292.4L604.6 293.3L604.2 293.8L601.7 294.4L600.0 295.3L598.5 296.4L597.1 298.4L596.9 298.4L596.7 298.3L596.6 298.6L596.3 298.6L595.6 299.0L593.2 301.1L592.4 300.8L592.7 301.1L592.5 302.8L593.3 303.6L593.7 305.2L594.0 305.8L594.2 307.7L594.4 307.9L594.6 307.0L594.8 307.5L594.6 308.4L594.9 309.2L594.3 311.3L594.8 311.4L594.6 312.0L594.0 313.0L593.3 313.5L588.9 315.1L587.9 315.7L587.4 316.1L586.9 317.0L587.6 317.7L587.9 317.2L587.7 319.2L585.6 319.2L585.5 317.1L585.2 316.9L585.1 316.4L585.3 316.1L585.3 313.1L584.8 311.6L584.1 310.5ZM592.4 281.0L592.1 281.0L592.3 281.1ZM592.6 281.2L592.7 281.0L592.5 281.0L592.4 281.2Z"},{"code":"MA","name":"Morocco","d":"M494.1 159.5L494.3 159.9L495.2 160.4L495.1 160.8L495.4 161.2L495.2 161.4L495.4 161.9L495.4 162.9L495.7 163.5L495.5 164.1L496.1 165.5L497.2 166.3L496.7 166.6L496.7 167.2L493.5 167.2L492.4 167.3L492.0 167.9L490.8 168.3L490.0 168.3L489.7 168.5L489.9 169.2L489.8 169.6L490.3 169.9L490.2 170.2L489.4 170.3L488.5 170.9L486.8 171.5L486.2 172.2L485.5 172.8L484.0 173.1L482.7 173.1L482.6 173.5L482.3 173.8L481.0 173.6L478.0 175.3L476.9 176.0L476.8 178.7L476.5 178.7L476.5 180.1L474.9 180.2L473.8 180.8L473.2 180.6L472.7 180.8L471.3 180.3L469.6 180.7L469.8 181.3L469.3 181.8L468.8 182.7L467.8 183.0L466.9 186.0L465.4 186.9L464.5 188.2L463.0 188.9L462.4 190.5L462.1 192.5L461.0 193.6L461.0 193.9L460.7 194.6L460.1 194.7L457.2 194.6L454.7 194.8L454.9 193.5L455.2 192.9L456.0 192.4L456.4 191.8L456.5 191.1L456.9 190.6L456.8 190.5L457.9 188.7L457.9 188.5L457.4 189.0L457.6 188.5L460.3 186.3L460.5 184.5L461.6 182.3L463.8 181.1L464.9 178.7L465.5 178.0L468.0 177.5L469.2 177.0L470.5 176.0L472.0 175.1L472.8 174.3L474.2 172.4L474.3 171.5L473.7 170.8L473.8 169.0L474.2 168.3L475.1 167.3L475.3 166.0L477.3 164.3L481.6 162.4L483.1 160.4L484.2 157.8L485.6 157.4L485.9 157.5L485.8 157.9L486.0 158.2L487.1 159.1L487.7 159.2L488.5 159.4L490.2 159.1L490.9 159.2L491.5 159.2L492.1 158.7L492.4 159.4Z"},{"code":"EH","name":"Western Sahara","d":"M476.5 178.7L476.8 178.7L476.8 183.0L468.0 183.0L467.9 189.5L466.3 190.0L465.2 190.7L464.9 191.2L465.3 195.0L454.8 195.0L454.5 196.4L454.4 196.2L454.7 194.8L457.2 194.6L460.1 194.7L460.7 194.6L461.0 193.9L461.0 193.6L462.1 192.5L462.4 190.5L463.0 188.9L464.5 188.2L465.4 186.9L466.9 186.0L467.8 183.0L468.8 182.7L469.3 181.8L469.8 181.3L469.6 180.7L471.3 180.3L472.7 180.8L473.2 180.6L473.8 180.8L474.9 180.2L476.5 180.1Z"},{"code":"ME","name":"Montenegro","d":"M551.2 137.8L551.3 138.0L552.3 138.7L553.2 138.9L554.3 139.5L553.8 139.8L553.5 139.8L553.5 140.3L553.2 140.4L552.8 140.5L552.6 140.1L552.4 140.1L551.4 141.3L551.6 141.6L551.6 142.1L550.4 141.1L549.7 140.8L549.7 140.6L549.4 140.6L549.2 140.4L549.5 140.1L549.2 139.7L549.2 139.2L549.7 139.1L549.8 138.6L550.3 138.3L550.7 138.4L550.5 137.8Z"},{"code":"MN","name":"Mongolia","d":"M734.2 123.3L735.0 123.0L735.2 122.5L736.9 122.5L737.1 122.3L737.6 122.4L738.0 122.1L738.4 122.1L739.1 121.8L739.1 121.4L739.9 121.2L740.1 120.9L741.7 120.5L742.7 120.0L743.8 119.9L744.8 119.3L745.8 119.3L746.3 118.9L747.0 119.3L747.8 119.1L748.3 119.6L751.3 119.7L751.6 120.5L752.3 121.0L753.1 121.0L753.6 121.3L754.7 121.3L755.4 121.1L756.2 121.1L756.8 121.4L758.6 121.4L759.2 121.8L759.6 121.8L760.2 121.3L761.3 121.1L762.0 120.3L762.1 119.7L761.4 119.4L760.9 118.4L761.4 117.4L761.9 117.2L762.3 116.7L763.0 116.5L763.7 115.7L766.5 116.6L767.9 116.7L770.4 117.4L772.3 117.6L772.6 119.0L772.8 119.3L772.8 119.6L775.5 120.6L777.5 120.7L778.6 120.3L781.0 119.9L783.2 120.3L784.6 120.3L786.0 121.1L787.8 121.2L787.9 122.0L789.6 122.9L791.3 122.8L795.2 123.3L796.9 122.8L800.8 122.3L801.5 122.1L801.8 121.6L802.9 121.1L804.8 120.4L806.0 120.5L807.8 121.4L808.6 121.4L809.7 121.1L810.3 121.2L811.2 121.6L809.4 124.3L808.9 124.8L808.8 125.6L808.1 125.9L808.3 126.6L809.1 127.1L809.9 126.6L811.4 126.6L812.2 126.8L812.9 127.2L814.0 126.3L816.0 126.3L816.7 126.9L817.6 127.2L817.8 127.5L819.2 128.5L819.7 129.2L819.7 129.5L819.2 129.9L817.8 129.8L816.9 129.5L816.6 129.6L814.9 129.7L814.0 130.1L813.2 129.9L812.9 130.5L811.6 130.4L810.8 130.7L809.9 131.7L809.9 132.1L808.5 132.8L805.5 133.0L805.1 133.5L804.2 134.1L802.9 134.7L800.6 134.3L799.8 133.8L798.4 133.8L797.7 134.4L797.1 135.6L798.2 136.7L798.5 137.3L797.5 137.9L796.0 138.3L794.4 139.7L791.6 140.6L788.5 140.6L784.7 141.0L780.5 142.4L780.0 142.8L778.7 142.6L778.7 142.1L776.6 142.4L774.9 141.7L772.4 141.3L771.9 141.2L771.1 140.4L770.7 140.3L766.6 140.0L765.2 140.3L759.2 139.7L757.0 139.9L756.8 139.3L755.6 138.4L754.7 136.7L754.2 136.5L754.3 135.9L753.5 135.9L752.6 135.7L749.4 134.1L744.2 133.8L742.8 133.4L742.3 133.5L741.8 132.6L741.9 132.1L742.7 131.3L742.4 130.7L742.7 130.0L742.3 129.0L741.9 128.8L741.3 128.1L740.9 127.2L740.3 126.9L740.1 126.6L739.4 126.7L738.6 126.2L737.5 126.3L736.2 125.7L736.0 125.3L734.6 124.8L734.8 124.4L734.0 124.0L734.3 123.7Z"},{"code":"MD","name":"Moldova","d":"M571.0 125.6L571.6 125.3L572.6 125.3L573.5 125.0L575.4 125.7L575.9 126.0L576.1 125.9L576.7 126.0L577.1 126.4L577.7 126.4L577.9 126.8L577.7 127.6L578.8 128.1L578.9 128.9L579.7 129.3L579.8 129.6L579.8 130.0L580.3 130.3L579.6 130.5L579.2 130.3L579.0 130.4L578.1 130.2L577.9 130.4L577.8 130.1L577.2 130.2L577.4 131.0L577.2 131.3L576.6 131.6L576.6 131.8L576.0 132.3L576.0 132.7L575.2 132.8L574.9 132.5L575.1 132.3L574.9 131.5L575.3 129.8L574.9 128.9L573.6 128.0L571.9 125.9Z"},{"code":"MX","name":"Mexico","d":"M187.7 166.1L194.1 165.7L193.8 166.2L203.9 169.3L211.4 169.2L211.4 168.1L216.1 168.1L216.9 168.9L220.2 171.2L220.8 172.3L221.0 173.0L221.6 173.8L224.6 175.2L225.1 175.1L225.6 174.7L226.0 173.6L226.4 173.3L227.3 173.0L229.5 173.2L231.3 174.8L232.4 176.5L232.5 177.0L234.7 179.0L234.8 180.3L235.4 181.0L235.7 181.8L237.9 182.7L239.2 182.9L240.3 183.3L240.9 183.1L240.9 183.6L240.0 185.5L239.6 187.1L239.3 190.9L239.1 192.0L239.3 193.0L239.8 193.8L240.5 194.4L240.2 195.2L240.3 194.4L239.3 193.2L239.6 194.3L240.0 194.6L240.8 196.6L242.8 198.8L243.2 200.1L244.6 201.5L244.2 201.5L245.0 201.8L244.8 201.6L246.2 201.8L247.2 202.3L247.9 203.1L248.1 203.2L248.8 203.1L250.5 202.5L252.3 202.4L252.8 202.0L253.5 201.9L254.7 201.8L255.0 202.0L254.9 202.2L255.9 202.4L256.6 202.0L256.4 201.5L256.4 201.3L256.1 201.5L256.2 201.3L257.5 200.6L258.0 200.1L258.2 199.1L258.7 198.6L258.7 197.0L259.1 195.8L260.5 195.2L263.0 194.8L264.1 194.4L265.3 194.3L267.3 194.7L267.5 194.5L267.0 194.4L267.7 194.3L268.5 194.8L268.6 195.5L268.2 196.4L266.9 197.8L266.8 198.8L266.2 199.4L266.3 199.6L266.9 199.5L266.7 199.9L266.2 200.1L266.3 200.4L266.7 200.3L266.0 202.4L265.6 202.9L265.2 202.2L265.3 201.7L265.1 201.4L264.5 202.4L263.9 202.5L263.2 203.7L262.9 203.8L262.5 203.6L262.3 203.7L262.2 204.1L257.4 204.1L257.4 205.5L256.2 205.5L258.1 206.9L258.3 207.4L258.9 207.7L258.8 208.6L255.4 208.6L254.1 210.6L254.5 211.1L254.2 211.4L254.2 212.1L254.0 212.5L251.6 210.2L249.6 208.6L248.3 208.0L248.2 208.2L249.3 208.7L247.6 208.2L247.7 207.9L247.2 208.0L247.2 207.8L246.9 207.7L246.6 208.0L247.2 208.2L246.3 208.3L245.4 208.8L243.4 209.5L242.6 209.7L240.8 209.0L239.3 208.8L238.3 208.2L237.3 208.0L236.6 207.4L234.2 206.9L233.3 206.4L231.1 205.7L229.1 204.5L228.2 203.7L226.1 203.4L224.2 202.8L222.9 201.5L220.2 200.2L218.7 198.5L218.2 197.5L218.6 197.2L219.3 197.0L219.1 196.5L218.6 196.4L219.4 195.6L219.4 194.6L218.8 194.3L218.3 193.3L218.3 192.4L217.9 191.7L216.3 190.2L214.8 188.4L212.6 186.9L213.3 187.2L213.3 186.9L212.1 186.5L211.3 185.3L211.6 185.5L211.9 185.4L210.1 184.6L209.9 184.2L209.3 184.3L209.2 184.1L209.6 183.7L208.8 184.0L208.3 183.7L208.2 182.9L208.8 182.2L209.0 182.3L208.6 181.6L208.0 181.1L207.3 181.2L206.8 180.2L205.9 180.0L205.4 179.6L205.0 178.7L205.3 178.2L203.7 177.9L200.9 175.2L200.7 174.5L200.3 174.3L200.2 173.9L199.4 172.7L199.1 171.9L198.5 171.0L198.4 170.0L198.6 169.9L198.5 169.6L197.0 169.2L197.0 168.9L196.6 168.7L196.1 168.5L196.0 168.7L195.6 168.8L193.5 167.8L193.9 168.4L193.6 169.7L194.3 171.4L194.3 172.3L195.0 173.1L196.7 174.3L197.2 175.0L197.3 175.4L197.6 175.4L197.8 175.7L198.1 175.8L198.4 176.5L199.0 176.7L199.4 178.3L200.5 179.1L200.8 179.9L201.3 180.2L201.7 181.2L202.1 181.5L201.8 181.0L201.9 180.7L202.5 181.2L203.1 182.7L203.2 183.5L203.6 184.1L203.9 184.2L204.3 185.2L204.8 185.9L204.7 186.6L204.9 187.3L205.7 187.9L206.0 187.2L207.2 188.3L207.5 189.0L208.2 189.5L208.0 190.3L207.1 190.9L206.7 191.0L205.7 189.2L205.0 188.8L202.2 186.7L201.9 186.7L201.7 186.4L201.1 186.0L201.0 185.4L201.1 184.1L200.9 183.2L200.3 182.4L199.6 182.2L198.6 181.5L198.3 181.1L198.3 180.5L197.9 180.9L197.1 181.1L196.4 180.5L194.8 179.8L194.6 179.3L193.4 178.5L193.2 178.2L194.5 178.4L195.2 178.1L195.2 178.4L195.8 178.7L195.5 178.3L195.6 178.0L195.3 178.0L195.9 176.7L195.6 176.3L193.5 174.3L191.5 173.3L191.2 172.8L191.2 171.9L190.7 171.6L190.5 170.6L189.9 170.2L189.8 169.6L188.9 168.6L188.7 168.2L189.0 168.1L189.0 167.9L188.4 167.5ZM268.2 197.7L268.0 197.7L267.9 197.5L268.1 197.2L268.6 197.0ZM216.0 194.3L215.9 194.5L215.7 194.4L215.6 194.1ZM204.2 201.7L203.8 201.6L204.0 201.4ZM205.2 185.5L205.2 185.8L205.1 185.8L204.8 185.3ZM198.3 175.1L197.3 174.5L197.1 174.2L197.1 173.8L197.6 174.0L197.7 174.4L198.1 174.5ZM192.9 177.6L192.4 177.6L192.7 176.9ZM200.8 175.2L200.6 175.8L200.0 175.6L200.2 174.7L200.6 174.6ZM184.7 175.4L184.6 175.5L184.3 175.0L184.4 174.8L184.5 174.8ZM255.5 201.9L255.2 201.9L255.9 201.6ZM207.2 187.7L207.0 187.6L207.0 187.2ZM203.7 182.9L203.4 183.4L203.5 182.9L203.8 182.8ZM202.1 187.1L202.1 187.2L201.3 186.8L201.7 186.7ZM201.2 186.7L200.5 186.1L200.9 184.8L200.8 186.0Z"},{"code":"MU","name":"Mauritius","d":"M653.7 302.8L653.0 302.9L652.8 302.7L653.1 302.0L653.8 301.5L654.1 302.1Z"},{"code":"MR","name":"Mauritania","d":"M456.3 199.2L456.2 199.5L456.1 199.2L456.4 198.8ZM467.3 211.8L465.7 210.7L465.5 210.2L464.8 209.7L464.2 208.6L464.0 208.4L463.0 208.4L462.4 207.7L461.2 207.1L460.0 207.0L458.0 207.5L456.7 207.4L456.2 208.2L455.9 209.2L456.1 207.2L457.1 204.8L457.2 203.0L456.8 201.0L456.0 200.1L456.5 199.7L456.1 199.8L456.6 199.0L456.8 197.9L456.2 196.8L455.9 196.6L455.8 196.9L455.7 196.8L455.0 195.6L454.7 195.8L454.5 196.4L454.8 195.0L465.3 195.0L464.9 191.2L465.2 190.7L466.3 190.0L467.9 189.5L468.0 183.0L476.8 183.0L476.8 179.7L487.1 185.6L482.4 185.6L485.0 207.3L485.7 208.0L485.3 210.1L475.5 210.1L475.1 210.0L475.1 209.6L474.9 209.7L474.8 210.2L473.5 210.4L471.5 210.2L470.8 210.9L469.3 209.7L468.6 210.2L468.2 211.6L467.7 212.0Z"},{"code":"MT","name":"Malta","d":"M538.8 157.6L538.5 157.7L538.3 157.5L538.3 157.3Z"},{"code":"ML","name":"Mali","d":"M469.6 218.0L469.5 217.6L469.6 216.6L469.0 215.5L468.6 215.5L468.4 215.7L467.9 214.9L468.1 214.2L467.9 213.4L467.4 212.7L467.5 212.2L467.3 211.8L467.7 212.0L468.2 211.6L468.6 210.2L469.3 209.7L470.8 210.9L471.5 210.2L473.5 210.4L474.8 210.2L474.9 209.7L475.1 209.6L475.1 210.0L475.5 210.1L485.3 210.1L485.7 208.0L485.0 207.3L482.4 185.6L487.1 185.6L503.1 195.6L503.1 196.3L504.3 197.0L504.7 197.6L505.9 197.8L506.4 198.3L508.3 198.8L508.5 199.0L508.7 200.0L508.3 200.6L508.7 201.0L511.3 200.7L511.3 206.2L511.2 207.3L510.3 209.4L509.4 210.1L509.3 210.4L508.2 210.2L508.0 210.5L503.5 210.6L502.5 211.4L500.8 211.4L500.6 211.6L499.4 211.2L498.9 211.3L498.2 211.2L495.5 212.6L494.7 212.7L494.4 213.5L493.4 213.2L493.1 213.3L492.3 214.0L492.1 214.8L491.3 214.8L491.2 215.8L490.6 216.0L489.5 215.5L489.2 215.5L488.5 216.2L488.7 217.0L488.1 217.3L488.2 218.2L487.5 218.9L486.4 219.2L485.9 219.5L486.0 220.7L485.7 221.3L485.4 221.5L485.4 222.2L485.3 223.1L484.4 223.2L483.9 223.7L483.4 223.5L483.5 223.2L483.3 222.4L482.9 222.5L482.9 222.8L482.3 222.5L482.2 223.3L481.5 223.3L481.3 223.9L480.4 223.6L480.0 223.1L479.6 223.1L479.2 223.6L478.7 223.8L478.6 223.4L478.0 223.0L477.8 221.7L477.4 221.5L476.9 221.6L477.6 220.7L476.5 219.9L476.5 219.3L476.0 218.2L475.7 217.9L474.9 217.9L475.0 218.4L474.2 218.7L474.1 219.0L472.6 218.5L472.1 218.7L471.4 219.3L470.8 218.5L469.9 219.0L469.3 218.6Z"},{"code":"MY","name":"Malaysia","d":"M767.0 233.4L767.1 232.8L767.4 232.8L767.6 233.1L768.7 233.3L769.0 233.9L769.5 233.9L769.5 234.6L769.3 235.1L769.6 235.5L770.0 235.1L770.8 234.8L771.1 235.1L771.4 235.1L772.3 233.9L772.7 234.0L773.4 234.9L774.9 236.1L775.9 238.0L775.6 240.3L775.9 240.9L775.8 242.4L776.1 242.8L776.8 243.3L777.9 245.6L778.1 246.2L778.0 246.4L777.6 246.4L777.3 245.8L777.3 246.2L776.5 246.3L775.9 246.6L775.6 246.0L773.9 245.2L773.5 244.7L772.4 244.2L770.1 242.6L770.3 242.2L770.1 241.6L768.6 239.8L768.8 239.6L768.3 238.7L768.3 238.0L767.6 235.6L767.6 234.6ZM813.5 239.2L812.3 238.8L810.7 238.7L809.4 238.9L809.0 238.8L808.5 239.2L808.2 239.8L808.2 241.1L807.9 242.2L807.3 242.2L807.0 242.5L806.9 243.2L807.1 243.5L806.1 244.2L806.2 244.9L805.4 246.3L805.0 246.1L803.7 246.3L803.0 246.8L801.4 246.3L801.2 246.0L799.9 246.0L799.2 246.3L798.9 247.1L798.2 247.4L796.3 247.3L794.7 247.8L792.6 246.1L792.1 245.2L792.3 244.8L792.6 245.2L793.0 245.5L794.3 245.6L795.1 246.0L796.6 246.4L796.1 246.0L796.7 244.7L796.5 244.1L796.6 243.7L797.2 243.9L797.2 243.2L797.7 242.7L800.6 242.1L801.5 241.7L803.8 239.1L804.0 238.2L804.5 238.3L804.9 239.0L805.1 239.0L805.5 239.6L805.7 239.6L806.1 239.3L806.2 238.7L806.0 237.8L806.7 237.4L807.0 238.7L807.5 238.7L807.0 237.4L807.7 237.3L808.1 236.9L808.2 236.6L807.9 236.5L807.8 236.0L808.3 235.6L808.6 235.7L809.0 235.5L809.7 234.2L810.7 233.2L811.4 232.0L811.6 232.4L811.4 233.0L811.8 232.8L812.3 232.0L812.7 232.2L812.8 232.8L813.7 233.3L813.9 233.8L813.6 234.0L813.7 234.5L813.3 234.8L814.2 234.7L814.7 234.4L815.0 234.9L814.5 235.1L814.6 235.3L815.6 235.0L816.0 235.2L816.3 235.6L818.0 236.2L818.0 236.6L817.7 236.9L816.5 237.2L815.4 237.1L815.2 237.6L816.2 238.4L816.1 238.7L814.7 239.0L813.9 238.8ZM777.9 243.0L777.7 242.9L777.8 242.6ZM767.4 236.4L767.2 236.4L767.3 235.9L767.6 236.1ZM766.3 233.3L766.4 233.6L766.0 233.9L765.7 233.5ZM812.4 231.5L812.2 231.7L812.2 231.3L812.7 231.0L812.7 231.4ZM770.2 242.3L770.0 242.3L770.2 242.1ZM797.0 243.8L796.8 243.7L796.9 242.9ZM814.4 239.2L813.7 239.3L813.9 239.0Z"},{"code":"MW","name":"Malawi","d":"M592.6 281.2L592.4 281.2L592.5 281.0L592.7 281.0ZM592.4 281.0L592.3 281.1L592.1 281.0ZM588.5 286.1L588.4 285.9L588.0 286.1L587.1 285.0L587.6 284.7L587.9 284.1L588.0 283.3L587.9 283.0L588.1 282.6L589.1 282.2L589.4 281.8L588.9 281.7L588.7 281.2L588.8 280.1L588.6 279.4L589.0 278.8L588.7 278.1L589.2 277.8L589.8 277.2L589.4 276.4L588.8 275.9L588.9 275.4L588.5 274.8L588.0 274.8L587.8 274.3L587.9 274.2L589.1 274.8L590.4 274.9L590.5 274.9L590.7 274.5L591.5 275.1L592.1 275.9L592.4 277.6L592.3 278.6L592.7 279.2L593.0 279.4L593.2 279.8L592.3 280.0L591.6 281.4L592.2 284.4L592.4 284.8L593.1 284.9L594.0 285.8L595.6 287.8L595.7 288.4L595.5 289.4L595.4 291.1L595.2 291.5L594.3 291.7L594.1 291.9L593.8 292.7L594.1 293.3L594.1 294.1L593.7 294.2L593.5 293.9L593.5 293.4L591.8 291.9L591.7 291.5L591.3 291.0L592.1 289.4L592.0 287.6L591.6 287.1L589.7 287.6Z"},{"code":"MG","name":"Madagascar","d":"M632.1 282.0L633.2 283.7L633.8 286.2L634.0 288.0L634.5 289.1L634.6 289.7L634.4 290.3L633.8 291.1L633.4 290.7L633.0 289.8L632.6 289.8L632.4 290.0L632.6 291.4L632.9 291.9L632.9 292.5L632.6 293.1L632.7 293.3L632.3 293.6L631.9 294.4L631.9 296.1L631.6 297.3L628.9 305.0L627.8 307.9L626.8 311.5L625.8 313.9L625.4 314.4L624.6 314.8L623.1 315.0L621.4 315.9L620.3 315.8L619.5 315.3L618.3 315.0L617.4 314.4L617.1 313.5L616.5 312.6L616.4 311.2L616.6 310.7L616.2 309.5L615.6 308.7L615.4 307.7L615.4 306.5L616.0 305.1L616.8 304.6L617.1 303.8L618.0 302.5L618.4 301.4L618.5 300.1L618.0 299.2L618.0 298.3L617.4 297.1L617.2 295.3L617.3 294.8L618.5 293.1L618.6 291.8L619.8 291.7L620.6 291.1L620.9 291.3L621.6 291.2L621.9 290.8L623.1 290.6L623.7 291.1L623.8 291.0L623.6 290.5L623.9 290.0L625.2 289.2L625.4 289.8L625.6 289.8L625.6 289.1L626.3 288.1L626.6 287.9L626.5 288.7L626.6 288.7L627.4 287.7L627.9 287.8L627.5 287.5L627.4 287.0L628.0 286.0L627.7 285.6L627.8 285.2L628.1 285.0L628.7 285.4L630.1 284.2L630.5 283.1L630.1 282.1L630.5 282.1L631.2 281.1L631.5 281.3ZM628.9 284.4L628.6 284.5L628.5 284.2L628.8 284.0ZM633.2 293.6L632.9 294.0L632.9 293.7L633.4 293.0Z"},{"code":"MK","name":"North Macedonia","d":"M557.5 141.1L559.3 140.8L560.8 141.7L561.3 142.4L561.1 143.4L560.8 143.5L560.6 143.9L560.3 143.9L558.6 144.0L557.5 144.6L555.3 144.6L554.6 143.6L554.5 143.0L554.7 142.8L554.8 142.1L555.3 142.1L555.4 141.6L556.2 141.3L556.8 141.5L557.0 141.2Z"},{"code":"LU","name":"Luxembourg","d":"M516.3 120.8L516.5 121.3L517.3 121.6L516.9 122.5L516.5 122.4L516.0 122.5L515.4 122.3L515.7 122.0L515.3 121.6L515.3 121.3L515.9 120.7Z"},{"code":"LT","name":"Lithuania","d":"M555.9 107.5L555.7 107.5L556.3 106.6ZM560.7 109.9L560.5 109.3L560.9 108.6L560.2 108.1L558.9 108.1L557.0 107.5L556.6 107.5L556.6 107.0L556.2 106.1L556.1 105.5L557.7 104.8L558.9 104.6L561.0 104.6L561.4 104.8L561.9 104.7L564.3 105.0L565.3 104.9L566.2 104.6L566.9 105.1L568.4 105.4L570.1 106.3L570.9 106.5L570.6 107.3L571.4 107.5L570.9 107.9L570.1 107.9L569.8 108.2L569.0 108.4L568.6 108.9L568.6 109.3L568.1 109.9L568.7 110.1L568.7 110.3L568.5 110.4L568.0 110.4L567.9 110.0L566.8 110.5L566.3 110.4L566.0 110.9L564.8 111.1L564.5 110.9L562.8 111.0L562.6 111.0L562.5 110.4L562.3 110.3L561.1 109.8Z"},{"code":"LI","name":"Liechtenstein","d":"M525.5 128.7L525.3 128.7L525.4 128.1Z"},{"code":"LY","name":"Libya","d":"M525.4 172.1L526.4 171.7L527.2 170.6L527.4 170.2L527.0 168.9L527.4 168.3L527.9 168.2L528.9 167.3L530.7 166.4L530.8 166.2L530.5 165.9L530.7 164.5L532.7 165.3L534.0 165.4L535.4 165.2L537.7 165.7L538.7 166.2L540.5 166.5L541.0 167.1L541.0 167.6L541.3 168.4L541.9 169.0L543.0 169.4L544.8 169.5L547.5 170.3L548.5 170.7L549.8 171.6L551.0 172.0L552.6 171.4L553.6 170.2L553.7 169.6L553.2 168.7L553.1 168.0L553.4 167.2L554.3 166.4L556.2 165.5L557.1 165.5L557.7 165.1L559.2 165.1L561.6 165.9L561.6 166.7L562.1 167.0L563.5 167.1L564.3 167.5L566.5 167.6L567.1 168.4L566.3 169.2L566.6 170.9L565.9 172.1L566.6 174.8L566.6 198.4L563.9 198.5L563.9 199.7L542.6 189.6L537.9 191.7L535.9 190.2L531.9 189.4L530.7 187.3L528.5 186.7L527.8 186.9L527.5 186.8L527.0 186.1L526.7 184.7L525.1 182.6L525.3 182.1L526.3 181.6L526.4 180.8L526.0 179.5L526.4 178.4L526.2 174.9L525.7 173.6L524.8 172.4Z"},{"code":"LR","name":"Liberia","d":"M469.3 232.2L470.0 231.4L471.6 230.0L471.8 229.2L472.4 228.9L472.6 228.1L472.9 228.0L473.2 228.3L473.9 228.0L474.0 228.2L474.2 228.2L474.6 228.5L475.0 230.1L474.8 230.9L475.3 231.0L475.7 231.4L476.3 231.3L476.8 230.3L477.1 230.2L477.5 230.6L477.9 231.8L477.8 232.5L477.1 233.2L477.9 233.7L479.0 233.9L479.2 234.6L480.1 234.9L480.2 236.3L479.8 236.9L479.8 237.6L479.9 238.8L478.0 238.2L475.6 237.0L472.6 234.3L471.2 233.7L471.1 233.3L469.9 232.8Z"},{"code":"LS","name":"Lesotho","d":"M576.6 327.6L575.7 327.7L574.8 329.0L574.0 328.9L573.0 328.1L572.2 326.4L572.8 326.1L574.0 324.6L576.3 323.7L578.1 325.0L578.4 325.5L578.1 326.2L577.7 326.6L577.6 327.1Z"},{"code":"LB","name":"Lebanon","d":"M595.9 160.7L597.0 160.7L597.2 160.8L596.9 161.1L597.3 161.2L597.6 161.8L596.7 162.5L597.0 162.8L596.1 162.9L595.8 163.2L596.1 163.5L594.9 164.3L594.8 164.3L594.6 164.6L593.6 164.7L595.0 162.3L595.1 161.7L595.9 160.9Z"},{"code":"LV","name":"Latvia","d":"M570.9 106.5L570.1 106.3L568.4 105.4L566.9 105.1L566.2 104.6L565.3 104.9L564.3 105.0L558.9 104.6L556.1 105.5L556.1 104.0L556.2 103.5L556.9 103.0L557.2 102.2L557.9 101.6L560.1 101.2L560.4 101.5L561.7 102.2L562.1 102.8L563.1 103.1L563.8 103.0L565.0 102.4L564.9 100.8L567.0 100.3L567.3 100.5L567.6 100.4L569.3 100.9L570.6 101.7L571.9 101.5L573.3 101.7L574.2 102.3L573.7 103.5L574.3 103.4L574.9 104.2L575.2 105.0L575.1 105.3L574.4 105.4L573.5 106.2L572.1 106.1Z"},{"code":"LA","name":"Laos","d":"M772.3 192.3L773.6 193.5L773.8 194.1L774.0 194.1L774.2 193.8L774.5 194.1L774.3 195.2L774.9 196.1L776.4 196.6L777.6 196.0L778.9 196.8L778.3 197.3L779.0 197.5L779.2 197.9L779.6 197.9L779.8 198.4L778.9 199.4L777.4 199.3L777.5 199.8L777.0 200.2L779.2 201.5L780.4 201.9L780.3 202.6L781.2 203.2L781.8 204.3L784.0 206.3L784.1 207.1L784.4 207.5L784.6 207.6L784.9 207.4L785.1 207.8L786.4 208.6L786.4 208.9L785.8 209.3L787.1 210.7L786.6 211.4L786.7 212.1L786.4 212.5L786.1 212.4L785.6 212.8L784.9 213.1L784.0 212.4L783.6 212.7L783.3 212.7L783.1 213.0L782.6 213.0L783.0 213.8L782.8 214.1L782.4 214.1L782.0 213.7L781.4 213.5L780.9 213.6L780.7 213.4L780.5 213.0L781.1 212.7L781.3 212.4L781.5 211.5L781.3 210.7L781.7 209.6L781.1 209.2L781.1 208.8L780.1 208.3L779.5 207.6L779.3 206.5L779.5 205.4L779.3 205.0L778.5 204.4L777.2 202.8L775.4 202.5L775.4 202.9L775.1 203.0L774.8 203.5L773.8 204.1L773.5 203.7L772.3 203.1L771.4 203.5L771.2 203.9L769.8 204.9L769.1 204.7L769.7 203.2L769.5 202.5L770.1 201.1L769.9 199.6L769.2 199.4L768.3 199.7L767.8 199.4L767.7 199.1L768.1 198.1L767.5 197.4L767.0 197.8L767.2 196.9L767.5 196.4L768.3 196.2L768.1 196.1L768.1 195.9L768.5 195.2L769.7 194.4L770.0 195.4L770.8 195.3L771.2 195.5L771.5 195.3L771.3 195.1L771.3 193.7L770.9 193.3L770.7 192.6L771.3 192.0L771.6 192.3L772.1 192.2Z"},{"code":"KG","name":"Kyrgyzstan","d":"M689.2 146.3L690.1 146.1L691.2 146.5L691.9 146.2L692.3 145.8L693.0 145.9L693.1 145.4L693.6 145.5L695.0 144.8L693.8 144.6L693.0 144.2L692.5 144.2L692.4 143.9L691.7 143.8L691.1 142.9L690.9 143.5L690.5 143.4L690.4 144.0L689.0 143.7L688.5 143.2L687.9 143.2L687.1 142.9L688.3 142.1L688.8 141.9L689.0 141.7L689.9 141.3L689.4 141.0L689.2 141.1L689.0 140.9L689.8 140.0L690.5 139.7L691.5 139.6L692.7 139.8L696.0 140.7L695.8 140.2L696.1 139.1L697.9 138.5L699.5 139.2L701.0 139.6L701.7 139.6L702.2 139.3L705.3 139.2L711.0 139.7L711.8 140.5L713.1 140.7L713.9 141.2L714.0 141.6L712.9 141.7L712.7 142.0L710.0 142.9L709.0 143.4L708.3 144.1L706.9 144.3L705.1 144.2L704.4 144.9L703.9 145.7L703.5 146.0L703.4 145.8L701.8 146.1L701.5 145.3L700.3 145.7L699.6 145.6L699.5 146.0L697.3 146.8L696.9 147.4L697.1 148.0L696.6 148.3L695.0 148.5L693.5 148.5L693.0 148.6L692.6 148.9L692.1 148.6L691.4 148.8L691.3 148.4L690.7 148.2L690.6 147.9L688.8 148.4L688.0 148.0L684.8 148.1L684.6 147.5L684.7 147.1L684.8 147.0L685.3 147.1L685.4 146.6L686.6 146.4L687.9 146.8L688.0 147.0ZM689.9 147.2L689.9 146.8L689.3 146.5L689.5 146.9L689.4 147.2ZM688.5 147.3L688.0 147.2L688.2 147.4Z"},{"code":"KW","name":"Kuwait","d":"M628.7 173.6L628.5 173.7L628.2 173.2L628.5 172.7L628.9 173.2ZM629.2 176.4L627.1 176.4L626.5 175.3L624.1 175.0L625.1 173.9L625.7 172.7L626.2 172.5L627.3 172.5L627.9 172.7L628.4 173.8L627.9 173.7L627.3 174.2L628.1 174.3Z"},{"code":"XK","name":"Kosovo","d":"M554.3 139.6L554.6 139.5L554.6 139.3L555.0 139.1L555.0 138.6L555.5 138.5L557.1 139.6L557.0 139.8L558.0 140.1L557.4 140.9L557.5 141.1L557.0 141.2L556.8 141.5L556.2 141.3L555.4 141.6L555.3 142.1L554.9 142.1L554.6 141.2L554.0 140.9L553.5 140.3L553.5 139.8Z"},{"code":"KI","name":"Kiribati","d":"M961.4 247.4L961.6 247.5L961.3 247.8ZM965.4 252.1L965.0 251.5L965.3 251.7ZM80.4 245.2L80.9 245.5L80.7 245.5L79.8 245.1L80.2 245.2L80.4 245.0L80.2 244.8L80.5 244.9ZM75.1 239.9L75.3 240.2L74.9 240.0Z"},{"code":"KE","name":"Kenya","d":"M609.3 255.6L609.3 255.4L609.7 255.3ZM590.4 252.6L590.5 249.6L592.0 247.3L592.8 246.8L592.8 246.4L593.2 245.8L593.3 245.4L593.1 243.6L592.6 242.7L592.2 242.5L591.9 241.8L591.8 240.6L591.1 240.2L590.6 239.1L594.0 235.8L594.2 236.2L594.6 236.0L595.3 236.2L595.5 236.7L595.4 237.6L596.1 238.5L598.4 238.6L601.6 240.6L605.3 241.1L606.2 240.1L608.7 239.0L609.7 239.8L611.7 239.7L610.2 241.7L609.2 242.7L609.3 252.2L610.7 254.1L610.8 254.4L610.0 255.0L609.3 255.0L609.2 255.3L609.0 255.2L609.1 255.9L608.4 256.5L607.7 256.6L607.3 256.9L607.0 258.4L606.3 259.2L606.0 260.3L605.0 261.9L604.5 262.1L600.8 259.5L600.3 259.0L600.5 258.4L600.4 257.9Z"},{"code":"KZ","name":"Kazakhstan","d":"M633.8 134.4L633.6 134.4L633.3 134.2L633.4 133.9L633.6 133.8L633.4 134.1ZM634.2 134.1L634.0 133.9L634.3 133.8ZM640.5 132.9L640.1 132.8L640.4 132.7ZM689.2 141.1L688.6 141.3L688.2 141.6L687.8 141.5L686.9 142.2L684.4 143.2L682.9 144.6L682.9 145.3L682.4 145.3L681.5 144.8L681.6 144.2L681.2 143.8L677.9 143.8L677.3 141.7L676.0 141.7L676.3 139.2L675.5 139.5L674.7 138.4L673.1 137.3L671.8 137.7L668.6 137.5L665.3 137.9L663.1 136.1L662.7 135.6L656.1 132.6L649.3 134.0L649.3 143.5L647.8 143.5L646.3 141.8L644.3 140.9L641.5 141.4L640.0 142.3L639.9 141.5L640.3 140.6L640.3 139.8L638.4 139.5L637.6 138.7L636.8 138.7L636.8 137.9L636.2 137.2L635.5 136.1L634.2 135.7L634.0 135.4L634.1 135.1L634.4 135.0L635.6 135.0L636.5 135.3L637.4 135.2L636.8 135.0L636.0 134.2L637.1 133.1L639.8 133.0L641.9 133.1L640.7 132.5L641.7 130.9L641.5 130.2L641.8 129.7L641.5 129.2L641.1 129.0L640.0 128.9L639.0 129.3L636.5 128.6L634.5 129.2L633.0 129.9L631.6 130.1L631.6 130.4L631.4 130.3L631.2 130.4L631.3 130.6L629.6 130.0L629.4 129.7L629.4 129.5L630.4 129.6L630.6 129.4L628.4 127.0L626.6 126.8L626.1 126.9L625.6 126.4L625.5 125.7L624.4 125.2L624.3 124.8L624.5 124.2L625.4 123.3L624.8 122.7L624.9 122.4L625.3 121.5L626.0 121.1L626.2 120.4L626.7 120.1L627.2 120.1L628.9 121.5L630.0 121.3L630.2 121.1L629.7 119.5L630.2 119.6L631.5 118.9L632.0 118.3L634.2 117.7L635.5 116.7L636.4 116.9L636.9 117.3L637.6 117.3L639.3 116.7L640.2 117.3L642.2 117.3L644.4 118.4L645.1 119.1L645.3 119.6L645.5 119.7L645.7 119.4L645.5 118.7L645.7 118.5L647.6 119.4L648.5 119.6L649.5 119.3L649.7 118.9L650.6 118.5L651.0 118.6L652.0 118.4L653.2 118.8L653.7 118.7L654.2 118.3L655.6 118.4L657.0 119.3L658.5 119.5L658.7 119.8L659.5 119.6L660.2 118.9L661.1 119.4L662.5 119.3L663.7 118.9L664.2 117.9L664.1 117.7L663.6 117.4L661.2 116.9L661.0 116.5L660.1 116.1L661.1 115.6L661.8 115.6L662.7 115.1L662.1 114.2L662.8 113.4L665.3 113.5L665.6 113.4L665.4 113.1L664.4 112.8L663.2 112.6L663.3 112.2L664.1 112.0L662.6 111.8L663.3 110.7L665.1 110.9L671.9 109.8L673.6 109.9L674.0 109.5L674.6 109.2L676.6 109.1L681.7 108.3L682.0 108.1L681.9 107.8L682.7 107.7L683.9 107.2L685.3 107.3L687.2 107.8L688.6 107.4L689.1 107.9L689.8 109.3L689.7 109.9L689.5 110.1L689.6 110.3L690.2 110.4L692.0 110.3L692.5 110.0L693.0 110.5L693.2 110.9L693.6 110.8L693.7 110.5L694.4 110.5L695.3 110.9L696.4 110.6L696.5 111.0L695.5 111.6L695.4 111.8L695.8 112.2L697.0 111.8L697.9 111.9L698.3 112.1L698.5 111.7L699.6 111.2L700.6 111.1L701.0 110.9L701.2 110.6L704.9 109.7L704.4 110.4L703.8 110.4L704.0 110.7L707.6 112.7L711.9 117.3L713.3 119.1L714.5 118.7L714.5 118.1L715.3 117.8L716.3 118.0L716.2 118.6L717.0 118.6L717.2 119.2L720.0 119.2L720.7 118.8L722.3 118.5L723.9 119.1L724.9 120.5L726.6 121.0L726.7 121.4L727.3 122.1L729.8 122.4L731.1 121.7L731.3 121.9L731.0 122.2L731.5 122.4L732.0 122.9L732.6 123.1L732.9 123.5L731.5 123.6L731.3 123.8L731.2 124.5L730.8 124.9L728.7 125.3L728.1 126.5L728.4 128.2L728.0 128.7L727.3 128.8L726.1 129.3L725.8 128.9L724.0 128.9L721.4 128.4L719.5 132.5L719.5 132.7L720.3 132.9L720.3 133.2L720.1 133.7L719.4 133.4L718.5 133.6L717.8 133.1L713.5 134.0L713.0 134.3L713.3 134.5L714.0 134.5L714.6 134.7L714.3 135.2L714.3 136.3L715.1 137.7L715.1 138.4L715.4 138.7L715.3 138.9L715.0 138.8L714.4 139.0L714.4 139.2L714.8 139.5L713.9 139.8L713.8 140.1L714.0 141.1L713.9 141.2L713.1 140.7L711.8 140.5L711.0 139.7L705.3 139.2L702.2 139.3L701.7 139.6L701.0 139.6L699.5 139.2L697.9 138.5L696.1 139.1L695.8 140.2L696.0 140.7L692.7 139.8L691.4 139.6L690.0 139.8L689.0 140.9Z"},{"code":"JO","name":"Jordan","d":"M595.4 165.6L597.0 166.5L598.2 166.7L603.4 164.0L604.2 166.2L604.0 166.3L604.1 166.7L604.7 166.6L604.8 166.9L603.9 167.5L598.6 168.8L601.3 171.4L600.4 171.8L599.9 172.7L598.0 173.0L597.3 174.0L596.0 174.8L593.2 174.3L593.7 172.3L593.7 171.6L594.5 169.7L594.4 169.5L594.8 168.1L594.9 165.9Z"},{"code":"JP","name":"Japan","d":"M855.7 156.7L855.3 156.7L855.2 156.4L855.5 156.3ZM868.9 152.5L868.6 152.5L868.9 152.1L868.7 152.1L868.7 151.8L869.3 151.2L869.2 151.8L869.5 151.9L869.3 152.3ZM859.8 161.6L859.5 161.8L859.1 161.6L860.0 161.0L859.7 161.3ZM848.3 172.0L847.9 172.0L847.7 171.7L848.0 171.5L848.4 171.7ZM849.2 171.6L849.0 171.7L849.0 171.5L849.5 170.5ZM846.9 166.9L846.6 166.9L846.7 166.8L846.7 166.2L847.1 166.1L847.2 166.6ZM844.7 162.0L844.6 162.1L844.5 162.0L844.6 161.5L844.9 161.6ZM845.0 161.4L845.0 161.6L844.7 161.4L844.9 160.8L845.2 160.6L845.3 161.0ZM843.1 165.5L843.6 165.5L843.7 165.8L843.2 166.0ZM847.7 166.4L847.3 166.3L847.9 166.2ZM876.2 133.1L876.1 133.3L875.9 132.8L876.2 132.8ZM876.8 133.7L876.4 133.5L876.7 133.4ZM872.0 141.5L871.8 141.2L872.2 141.1ZM858.3 161.1L858.0 161.3L857.8 161.0ZM871.9 160.5L871.7 160.6L871.7 160.4ZM844.2 165.3L844.0 165.1L844.3 164.6L844.5 165.0ZM845.3 164.4L845.0 164.5L845.2 164.1L845.5 164.0ZM846.1 163.0L845.8 163.0L845.9 162.7ZM853.5 162.1L853.2 162.1L853.4 161.9ZM852.7 162.5L853.2 162.6L853.0 162.7L852.6 162.7L852.6 162.5ZM883.5 136.3L885.9 136.8L887.7 135.7L887.0 136.9L887.0 137.4L887.6 138.4L888.0 138.4L888.5 138.2L888.9 138.2L888.0 138.7L887.6 138.7L886.5 139.2L884.5 139.2L883.9 139.5L882.5 140.7L882.0 141.7L878.3 140.2L877.1 140.3L876.0 140.9L875.2 140.3L874.6 140.3L874.3 140.6L874.2 141.0L874.7 141.4L875.3 141.4L876.4 142.2L876.0 142.4L875.1 142.2L874.1 143.1L873.4 143.1L873.3 142.8L873.6 142.0L873.5 141.6L872.9 141.0L873.0 140.2L874.5 139.3L874.6 139.0L874.4 138.4L874.6 138.3L875.5 138.6L876.4 138.7L877.0 138.4L877.1 137.5L877.7 136.5L878.0 135.3L878.1 134.7L877.6 133.6L877.8 133.0L878.5 132.7L881.0 134.9ZM849.8 163.4L850.3 163.5L850.9 163.3L851.2 163.4L851.2 163.6L850.8 164.2L851.7 164.3L851.6 164.6L851.9 164.8L851.8 165.0L852.0 165.2L851.1 166.3L850.2 169.0L849.5 169.0L849.6 169.4L848.5 170.0L848.8 169.4L848.5 168.6L848.8 168.5L848.7 168.3L848.4 168.2L848.1 168.6L848.1 169.0L848.4 169.4L848.2 169.6L847.2 169.3L847.1 169.0L847.5 168.9L847.5 168.5L847.2 168.1L847.2 167.3L847.7 166.9L848.4 165.9L848.0 165.8L848.2 165.6L848.1 165.4L847.7 164.7L847.3 164.5L847.0 164.7L847.1 165.3L847.5 165.3L847.6 165.7L846.8 165.5L846.0 166.0L846.2 165.6L845.8 165.3L845.8 164.8L846.2 165.2L846.6 165.3L846.4 164.9L845.5 164.3L845.6 164.0L846.3 164.1L846.2 163.8L847.6 163.3L848.0 162.8L848.6 162.5L849.2 162.7ZM858.3 161.7L859.0 161.8L859.1 162.7L859.3 162.8L858.3 163.4L857.8 164.3L857.2 163.8L856.4 163.6L855.4 164.0L854.6 165.3L854.1 165.6L853.7 165.5L853.9 165.2L853.3 165.1L853.1 164.8L853.4 164.2L853.1 164.1L853.1 163.8L852.1 164.1L853.7 163.2L854.1 162.4L854.5 162.1L855.2 162.5L856.2 162.3L856.4 162.0L856.3 161.7L857.2 161.5ZM876.6 143.4L877.2 143.3L877.1 145.0L877.2 145.3L878.1 146.1L878.6 147.4L878.6 148.4L878.4 149.2L877.8 149.5L877.5 150.1L877.2 151.0L876.3 151.2L875.9 151.7L875.8 152.2L876.1 153.4L876.0 154.3L875.3 155.3L874.9 156.6L875.0 157.0L875.7 157.9L875.0 158.1L874.6 158.5L874.3 159.3L873.1 160.0L872.9 160.0L872.9 159.0L873.6 158.3L873.3 158.1L872.9 158.1L872.4 158.7L872.7 159.1L872.5 159.4L871.9 159.0L871.3 159.1L871.0 159.4L870.9 160.2L870.2 160.8L870.0 160.6L870.1 159.8L870.4 159.7L869.9 159.5L869.5 159.6L868.5 160.8L866.8 160.6L865.5 160.9L866.1 160.5L866.1 160.4L865.4 160.4L865.2 160.2L865.2 160.5L865.0 160.5L865.1 159.7L864.8 159.6L864.5 159.8L864.1 160.6L865.0 161.2L864.9 161.5L863.5 161.9L862.4 163.5L861.9 163.7L861.2 163.5L860.3 162.3L860.3 161.6L860.8 161.3L861.1 160.8L860.1 160.7L859.3 160.4L858.0 160.5L857.2 161.0L855.9 161.2L855.0 161.6L853.8 161.7L853.1 161.4L852.8 161.5L852.4 162.8L851.3 162.2L850.0 162.5L849.5 162.3L849.1 162.4L849.0 161.7L849.3 161.3L850.3 161.3L852.7 159.7L853.9 158.7L854.5 158.5L855.4 158.3L855.7 158.6L857.3 158.5L860.5 157.9L860.7 157.9L860.6 158.3L860.9 158.4L861.8 158.5L862.4 158.2L862.9 157.8L862.7 157.2L862.8 156.9L864.5 155.3L864.6 154.1L864.9 153.6L866.2 153.3L866.2 153.5L865.1 154.3L865.3 154.6L865.4 155.0L866.0 155.3L866.7 154.7L868.9 154.1L869.7 153.4L870.4 152.4L871.6 151.8L872.1 150.7L872.8 149.8L873.5 147.9L873.3 147.3L872.6 147.1L873.1 146.8L873.4 146.2L873.1 145.5L873.2 145.2L874.1 144.7L874.2 143.9L874.4 143.7L875.0 143.8L875.1 144.6L875.3 144.7L875.8 144.5L876.3 144.6L876.6 144.3L876.7 143.8L875.5 144.0L875.5 143.7L875.8 143.0ZM831.4 186.8L831.3 187.2L831.0 187.2L830.9 187.0L831.2 187.0L831.5 186.6ZM830.4 187.4L829.8 187.3L830.1 187.1L830.5 187.2ZM834.5 186.2L834.1 186.2L834.1 185.9ZM842.0 181.3L841.0 181.8L841.1 182.1L840.8 182.3L840.8 182.6L840.4 182.7L840.6 181.9L841.2 181.4L841.1 181.2L841.6 181.3L842.0 180.7L842.2 180.9ZM844.0 178.5L843.7 178.5L843.8 178.1ZM845.2 177.3L845.0 177.5L844.4 177.2L845.8 176.5L845.9 176.7ZM844.9 177.6L844.6 177.6L844.5 177.3ZM872.9 164.8L872.7 164.6L873.0 164.7Z"},{"code":"JM","name":"Jamaica","d":"M294.0 202.4L294.9 202.6L296.4 203.2L296.8 203.8L295.9 203.9L295.1 203.7L294.8 204.0L294.3 203.9L294.1 204.3L293.7 204.0L292.6 203.9L291.9 203.2L291.2 203.0L291.1 202.7L291.4 202.4L292.3 202.3Z"},{"code":"IT","name":"Italy","d":"M518.7 131.6L519.0 131.7L520.1 131.5L520.8 131.6L521.7 131.0L521.6 130.7L522.5 130.3L522.6 130.8L523.5 131.2L523.4 131.4L523.9 131.9L524.1 131.8L524.0 131.4L524.7 130.7L524.8 130.1L525.1 130.2L525.4 130.6L526.5 130.5L526.9 130.8L527.1 130.8L526.8 130.2L526.9 129.9L527.8 130.0L527.9 129.2L529.3 129.4L530.0 128.9L531.4 128.9L532.5 128.6L532.4 129.0L533.0 129.6L536.5 130.1L535.7 130.7L536.4 131.0L536.0 131.5L536.3 131.5L536.2 131.9L537.0 132.4L536.6 132.5L536.8 132.4L536.3 132.0L535.9 132.2L535.2 132.0L534.7 132.4L532.7 132.9L532.6 133.4L533.4 134.1L533.0 134.5L532.7 134.4L532.7 134.7L533.1 136.0L533.8 136.6L536.2 137.7L537.4 140.0L538.8 141.1L540.4 141.9L543.1 142.0L543.1 142.4L542.4 142.7L542.4 143.0L545.6 144.2L547.9 145.2L549.2 146.3L549.3 146.6L549.0 147.1L548.9 147.3L548.2 147.1L547.6 146.2L546.4 146.0L545.8 145.6L545.1 145.7L544.5 146.5L544.1 147.5L544.3 147.8L544.9 148.0L545.6 148.5L545.8 149.5L545.6 149.7L545.2 149.6L544.3 150.0L544.1 151.0L543.4 151.4L542.8 152.2L541.9 152.2L541.7 151.6L542.2 151.3L542.5 150.3L543.2 150.1L543.2 149.6L543.0 149.4L542.7 148.6L541.8 146.9L540.8 146.7L539.9 146.3L539.9 145.7L539.4 145.2L538.2 145.3L538.6 145.0L538.2 144.8L537.5 144.8L536.6 143.7L535.3 143.6L534.9 143.7L533.7 143.1L532.2 141.9L531.5 141.5L531.0 141.0L530.1 140.6L529.6 140.7L529.8 140.6L529.8 140.4L528.6 139.3L528.0 139.2L528.1 138.6L527.5 137.8L527.3 137.0L526.8 136.5L524.8 135.8L523.4 135.5L522.8 135.7L521.3 136.9L520.0 137.2L520.0 136.9L520.5 136.4L520.4 136.2L519.5 136.2L518.4 135.7L518.2 135.3L518.7 134.7L518.6 134.4L518.0 134.2L517.7 133.8L517.8 133.6L518.9 133.4L519.1 133.0L518.1 132.1L518.1 131.9ZM533.3 136.8L533.3 136.6L533.1 136.7ZM527.7 139.5L527.8 139.9L527.0 139.7ZM541.5 151.5L540.6 152.6L540.3 153.4L540.8 154.5L540.3 155.0L540.3 155.4L538.7 155.1L538.0 154.5L536.8 154.3L534.5 153.2L533.7 153.1L533.2 152.5L533.5 151.9L534.0 151.6L534.4 152.0L535.1 151.6L535.4 151.6L536.8 152.1L538.7 151.9L539.4 151.6L540.3 151.7L541.3 151.3L541.7 151.4ZM525.7 144.6L526.1 145.6L525.7 146.2L525.9 146.8L525.5 149.0L524.2 148.9L523.9 149.6L523.1 149.7L522.4 148.9L522.4 148.2L522.8 147.3L522.4 147.1L522.6 146.1L521.8 145.2L521.9 144.5L522.9 144.7L523.5 144.4L524.6 143.6L525.6 144.3L525.5 144.5ZM522.6 149.3L522.5 149.5L522.3 149.2ZM522.1 144.2L521.9 144.3L522.0 144.1L522.3 144.0Z"},{"code":"IL","name":"Israel","d":"M595.6 163.9L595.4 164.2L595.7 165.1L595.4 165.6L594.9 165.9L594.8 166.5L593.8 166.1L593.5 166.3L593.2 167.1L593.2 168.0L593.9 168.2L593.2 168.5L593.0 169.1L594.5 168.9L594.5 169.7L593.7 171.6L593.7 172.3L593.1 174.0L591.3 169.6L592.1 168.7L591.9 168.6L592.5 167.8L593.6 164.7L594.4 164.7L594.8 164.3Z"},{"code":"PS","name":"Palestine","d":"M591.9 168.6L592.1 168.7L591.3 169.6L591.2 169.3ZM594.8 166.5L594.8 168.1L594.5 168.9L593.0 169.1L593.2 168.5L593.9 168.2L593.2 167.9L593.2 167.1L593.5 166.3L593.8 166.1Z"},{"code":"IE","name":"Ireland","d":"M473.5 111.0L472.6 110.9L473.3 110.8ZM480.8 108.0L480.3 108.2L479.9 108.8L478.9 109.0L479.3 109.3L478.3 109.6L479.1 110.2L479.7 110.4L480.5 110.5L480.9 110.2L480.8 110.0L481.3 109.8L482.3 110.4L482.3 110.6L483.5 110.7L483.1 111.0L483.6 111.9L483.6 112.4L483.9 113.6L483.4 114.6L482.8 115.1L483.1 115.3L481.6 115.5L481.4 115.3L481.3 115.5L479.9 115.7L479.7 116.0L478.5 116.4L477.6 116.2L477.8 116.5L477.6 116.7L475.2 117.2L473.8 117.3L474.5 116.8L473.0 117.0L474.4 116.3L473.1 116.5L472.4 116.5L472.3 116.3L473.6 115.6L472.3 115.6L472.4 115.4L473.0 115.2L473.9 115.3L473.6 114.9L474.3 114.5L476.6 114.2L476.0 114.0L475.5 114.3L474.5 114.3L473.6 114.5L474.8 113.8L475.0 113.6L474.8 113.5L475.2 113.1L476.2 112.8L474.6 112.8L474.3 112.5L473.7 112.5L473.9 112.4L473.1 112.3L473.2 112.1L473.0 112.0L474.1 111.8L473.6 111.7L473.6 111.5L474.5 111.3L474.5 111.1L473.6 111.2L473.7 110.6L473.5 110.6L473.4 110.3L473.1 110.4L473.2 110.1L474.5 110.0L475.2 110.0L475.6 110.3L476.0 110.1L477.2 110.2L477.0 109.9L478.1 109.5L478.3 109.1L477.4 109.2L476.6 109.0L477.7 108.5L477.6 108.2L477.9 107.8L479.3 107.7L479.3 107.6L479.6 107.6L479.8 107.9L479.6 108.3L480.1 108.1L480.0 107.6L480.5 107.5L480.4 107.3L480.5 107.3L481.4 107.6Z"},{"code":"IQ","name":"Iraq","d":"M613.0 154.3L614.1 153.7L616.5 154.0L617.6 153.8L618.1 154.7L618.9 154.2L619.3 154.2L619.7 155.1L620.1 155.4L620.1 156.0L620.6 156.3L621.0 157.2L621.5 157.3L622.1 157.7L623.4 157.8L622.7 158.2L622.6 158.5L623.0 158.9L623.0 159.4L621.8 160.3L621.7 160.9L621.3 160.9L621.2 161.3L621.4 161.8L621.1 162.4L622.0 163.4L622.3 163.4L622.3 163.7L622.7 163.9L623.1 164.3L622.9 164.7L623.0 165.0L623.7 165.1L625.7 166.3L626.3 166.4L626.7 167.1L627.5 168.0L627.1 169.1L627.1 170.1L628.0 170.1L628.0 171.5L628.9 171.9L629.2 172.6L629.5 172.8L628.4 172.6L627.9 172.7L627.1 172.4L625.9 172.6L624.1 175.0L619.2 174.7L612.2 169.9L607.7 167.7L604.4 167.2L604.8 166.9L604.7 166.6L604.1 166.7L604.0 166.3L604.2 166.2L603.4 164.0L609.3 161.2L609.9 160.4L609.9 159.0L610.3 158.1L610.0 157.0L610.1 156.2L610.4 155.9L611.4 155.7Z"},{"code":"IR","name":"Iran","d":"M649.8 180.6L649.2 181.2L648.9 181.1L647.8 181.5L647.5 181.3L648.7 180.9L648.7 180.5L649.1 180.6L649.9 180.4L650.1 180.5ZM643.8 153.7L644.5 153.8L645.9 153.4L646.4 152.6L647.7 151.9L650.1 151.8L650.5 151.4L652.5 151.5L652.8 151.7L652.9 152.1L654.6 152.5L655.4 152.9L656.8 152.9L658.1 153.3L658.5 154.0L660.2 154.7L660.9 155.6L663.0 155.5L663.1 155.7L663.2 156.9L663.1 157.3L663.3 157.5L663.4 158.5L663.2 159.0L662.9 159.1L663.1 159.5L662.9 160.1L662.5 160.7L661.9 161.0L662.4 161.5L661.7 161.6L661.3 162.1L661.3 163.1L661.5 163.4L662.4 163.6L661.5 164.6L662.2 166.9L662.2 168.8L664.4 169.1L664.7 169.4L664.8 170.3L662.2 173.0L663.5 174.3L664.3 175.8L665.0 176.4L666.3 176.8L666.8 177.2L667.4 177.2L667.5 179.1L667.3 179.7L668.4 179.7L668.8 180.1L668.6 180.2L668.7 180.7L668.4 181.3L666.5 181.5L666.0 182.1L665.7 182.0L664.9 182.4L664.7 183.4L664.4 183.6L664.2 185.0L663.8 185.3L661.8 184.8L661.4 184.4L661.1 184.8L659.0 184.5L658.5 184.3L657.5 184.5L656.8 184.1L655.2 184.0L654.5 183.8L654.1 183.9L654.0 183.7L652.9 183.5L652.3 182.0L652.1 180.9L651.3 180.1L650.3 179.9L649.6 180.0L648.4 180.5L647.8 181.0L647.5 181.0L646.4 181.5L645.7 181.7L644.7 181.2L643.2 181.1L642.5 180.5L640.5 179.6L639.9 178.8L638.7 178.3L637.6 178.2L636.7 177.5L636.2 176.0L635.6 175.6L635.7 175.1L635.1 174.9L635.1 174.2L633.8 172.9L633.5 172.2L632.1 172.6L630.7 171.8L630.8 171.6L631.3 171.6L631.3 171.4L630.7 171.4L630.8 171.5L630.4 171.8L630.3 172.5L629.5 172.8L629.2 172.6L628.9 171.9L628.0 171.5L628.0 170.1L627.1 170.1L627.1 169.1L627.5 168.0L626.7 167.1L626.3 166.4L625.7 166.3L623.7 165.1L623.0 165.0L622.9 164.7L623.1 164.3L622.7 163.9L622.3 163.7L622.3 163.4L622.0 163.4L621.1 162.4L621.4 161.8L621.2 161.3L621.3 160.9L621.7 160.9L621.8 160.3L623.0 159.4L623.0 158.9L622.6 158.5L622.7 158.2L623.4 157.8L622.1 157.7L621.5 157.3L621.0 157.2L620.6 156.3L620.2 156.1L620.1 155.4L619.7 155.1L619.4 154.3L619.5 153.9L618.9 153.5L618.9 152.8L617.9 152.4L618.5 151.2L618.1 151.0L618.1 149.9L617.8 149.6L617.8 149.1L617.4 148.5L618.4 148.4L618.5 147.7L618.9 147.5L619.5 147.8L620.4 148.8L621.3 149.5L623.1 149.8L624.1 149.7L626.2 148.4L627.4 147.8L628.0 147.7L628.9 148.4L628.3 148.8L628.8 149.4L628.0 149.8L629.6 151.0L630.3 150.9L630.5 152.0L630.9 152.9L631.7 153.3L633.7 153.6L634.8 154.6L636.3 155.3L638.0 155.6L639.2 155.6L643.4 154.8L643.8 154.8L643.1 155.0L643.9 155.1L644.1 154.9Z"},{"code":"ID","name":"Indonesia","d":"M760.0 246.2L761.2 247.5L760.9 248.5L760.5 248.5L760.3 247.9L759.7 247.6L759.5 246.9L758.9 246.3L759.3 246.3L759.6 246.0ZM764.4 254.6L763.5 254.2L762.9 253.1L763.1 252.5L763.8 252.5L764.7 254.2L764.7 254.5ZM811.0 272.2L810.7 272.7L810.9 272.9L810.0 273.0L809.0 272.7L809.5 272.5L809.5 271.7L810.4 271.1L811.3 271.5ZM807.9 271.0L808.5 271.7L807.6 272.2L807.1 272.8L806.8 272.1L806.2 271.7L805.6 271.6L805.2 271.1L805.3 270.9L806.5 271.1L807.1 270.8ZM782.8 254.3L783.6 256.4L784.8 256.6L784.6 256.9L784.3 257.5L784.4 257.9L782.7 257.3L782.4 256.8L782.5 256.4L782.1 255.6L781.5 255.4L780.9 255.5L780.4 255.3L780.5 254.9L781.0 254.7L781.0 254.3L781.2 254.1L781.6 253.9L781.9 254.5L782.0 254.3L781.9 254.0L782.4 253.9ZM828.5 261.7L828.5 262.4L828.3 262.2L828.1 262.2L827.9 263.2L828.4 263.5L828.5 263.7L827.9 263.9L827.5 264.6L827.1 264.6L826.9 264.1L827.4 263.4L827.6 261.9L827.9 261.5L828.2 261.3ZM827.1 263.6L826.8 263.9L826.4 263.8L826.2 263.9L826.1 263.7L826.4 263.1L826.3 262.3L827.2 261.9L827.4 262.7L827.0 263.2ZM788.8 240.5L788.3 240.5L788.6 240.2L788.2 240.1L788.0 239.7L788.7 239.1L789.0 239.7ZM788.6 257.7L788.4 258.1L788.1 258.3L787.6 258.0L787.5 258.1L787.0 258.3L786.8 257.5L787.1 256.6L787.6 256.5L788.6 257.0L788.8 257.3ZM861.0 251.7L862.4 251.9L863.7 252.8L863.1 253.1L862.4 253.0L862.0 252.1L861.7 252.3L861.2 252.0ZM861.3 254.1L865.0 254.6L863.3 254.9L861.3 254.3ZM848.8 250.0L850.1 250.4L850.2 250.7L850.0 250.9L849.2 250.9L848.5 250.2L848.3 250.2L848.4 250.4L849.1 250.9L849.1 251.1L848.7 251.1L848.5 250.8L848.1 250.9L848.0 250.7L847.3 250.5L847.6 250.2ZM842.5 244.7L842.1 244.8L841.9 244.1L842.2 243.6L842.9 243.3L843.2 243.6L843.0 244.3ZM841.7 254.3L840.2 254.5L839.7 254.1L839.9 253.7L840.4 253.4L841.1 253.7ZM836.1 256.3L835.9 256.2L835.6 255.4L835.8 255.1L836.0 255.2ZM836.1 254.6L836.9 254.7L835.9 254.9L834.5 255.0L834.4 254.8ZM833.3 254.4L833.8 254.4L833.9 254.6L834.2 254.7L834.2 254.8L833.4 255.0L832.9 254.9L831.8 255.2L831.5 254.8L831.8 254.3ZM850.2 270.6L849.6 270.6L849.7 269.8L850.0 269.3L851.0 268.3L851.3 268.6L851.1 268.7L851.2 269.2L851.0 269.7ZM838.1 269.8L838.2 269.9L837.5 270.1L837.3 270.5L836.1 270.3L835.5 270.6L835.9 269.8L836.6 269.9L837.6 269.5ZM832.2 271.0L832.3 271.1L833.5 271.1L833.7 271.2L833.7 271.5L831.9 271.8L831.6 271.6L831.7 271.3ZM849.3 253.4L848.8 253.2L848.5 252.5L849.4 252.4ZM757.3 236.5L758.2 236.4L760.1 236.6L761.1 237.4L761.3 238.0L762.0 238.6L762.0 239.2L762.2 239.4L763.1 239.9L763.4 240.3L766.0 241.8L768.1 244.4L769.0 245.0L768.9 244.2L769.5 244.2L770.1 244.8L770.6 245.6L771.4 245.8L772.1 246.3L772.6 247.4L773.0 247.8L774.5 248.3L774.8 248.7L774.7 248.9L773.5 249.4L774.4 249.3L775.6 248.7L775.9 248.8L776.5 249.3L776.8 249.9L775.8 250.5L775.7 250.9L776.0 251.2L775.8 251.5L776.1 251.9L776.6 252.3L777.9 252.7L778.3 252.7L778.7 254.7L779.6 255.4L779.5 255.8L779.1 256.3L779.1 256.7L779.9 256.1L781.1 256.1L781.6 256.4L782.8 258.0L782.8 258.3L782.4 258.8L782.3 259.3L782.5 259.9L782.2 260.7L782.4 262.9L782.0 265.0L781.6 265.0L780.9 264.3L780.2 264.8L779.0 264.2L779.2 265.2L778.9 265.2L776.9 263.1L773.4 260.7L772.3 259.3L770.9 258.2L769.0 255.8L768.9 255.0L768.0 253.3L767.5 252.1L766.3 250.8L765.8 249.9L764.4 249.1L763.5 246.1L762.9 245.2L760.5 243.9L760.2 242.7L759.7 242.3L758.6 240.8L758.1 240.4L757.2 240.2L754.5 237.5L753.9 236.4L754.1 235.6L755.3 235.6L756.4 236.4ZM827.4 272.2L824.4 272.9L824.2 272.7L823.8 272.7L823.5 273.0L822.8 273.0L821.5 272.7L820.3 272.6L819.8 272.8L819.5 272.4L819.7 271.7L821.6 271.2L823.9 272.1L825.2 271.8L826.2 272.2L827.6 271.4L827.8 271.2L827.4 271.1L827.6 270.9L827.9 271.0L828.0 271.5L827.5 271.9L827.6 272.1ZM820.0 274.2L820.6 274.5L820.8 274.9L821.5 275.1L822.1 275.7L822.1 276.1L821.2 276.5L820.4 276.3L819.8 275.7L818.9 275.2L817.4 274.9L817.2 274.5L817.8 274.2L819.5 274.2L819.8 274.0ZM815.3 271.4L816.3 271.3L816.6 271.7L816.7 271.5L817.1 271.4L817.7 272.3L817.5 272.5L816.9 272.5L816.7 272.5L816.9 272.8L815.8 272.8L815.7 272.4L815.2 272.8L813.4 273.2L812.2 273.5L811.4 273.2L811.6 272.0L812.4 271.6L813.5 271.7L814.1 272.5L814.6 272.5L815.3 272.1L814.2 271.5L814.0 271.0L814.5 270.9L815.0 270.9ZM833.0 247.4L831.8 248.8L830.0 249.2L828.7 249.2L828.0 248.7L822.7 248.9L821.5 248.6L820.9 248.8L820.5 249.3L820.0 250.5L820.2 251.4L820.6 252.2L821.4 252.7L821.8 253.5L822.8 253.6L823.1 253.5L824.2 252.1L824.6 252.4L825.3 252.4L826.1 252.0L827.7 251.9L827.5 251.7L828.5 251.5L829.0 251.7L829.2 252.0L829.0 252.6L828.6 252.6L828.1 252.2L827.7 252.3L826.0 254.0L825.0 254.4L824.4 254.9L823.7 254.7L823.6 254.8L823.6 255.0L824.2 255.5L824.7 255.8L825.6 257.1L826.1 257.5L826.4 258.3L826.2 258.4L826.0 259.3L826.9 260.0L827.2 260.5L827.6 260.5L827.7 261.3L827.3 261.2L827.3 261.4L825.6 261.7L825.4 262.5L824.2 262.3L824.0 261.8L824.3 260.6L823.5 260.1L822.4 259.1L822.8 258.2L822.8 257.1L822.3 256.8L821.7 256.9L820.7 257.6L821.2 259.6L821.0 260.5L821.1 261.9L820.7 263.3L821.1 264.4L819.9 264.4L819.2 264.7L818.8 264.5L818.3 264.0L818.3 263.7L818.9 261.7L819.0 260.4L818.6 259.6L818.6 259.1L818.3 258.9L817.3 259.1L817.0 258.8L816.8 258.1L817.0 257.5L816.8 257.0L817.6 256.4L817.8 255.5L818.2 255.0L818.2 253.6L818.7 252.3L819.2 251.8L819.6 252.2L819.3 250.2L819.6 249.9L819.5 249.4L819.8 248.9L820.7 247.5L821.1 247.8L821.6 247.8L822.3 246.8L822.9 246.6L823.7 246.8L824.2 247.2L826.5 247.4L827.6 247.8L828.2 247.6L830.5 247.8L832.1 246.8L832.3 246.4L832.8 246.2L833.3 245.6L833.8 245.8L834.0 246.1ZM786.3 265.5L787.1 266.0L788.9 266.2L789.4 266.7L789.8 267.5L791.5 267.7L792.0 267.6L794.5 267.9L794.9 267.5L795.2 266.8L795.6 266.6L795.9 266.6L796.5 267.2L797.4 267.1L798.9 267.8L800.1 267.9L800.4 268.6L800.8 268.8L800.8 269.5L801.4 269.7L802.7 269.9L804.2 269.7L805.1 270.1L805.0 271.7L805.6 272.5L805.2 272.5L804.7 272.2L803.8 272.1L802.0 271.4L800.5 271.7L797.4 271.4L795.0 271.0L793.4 270.3L791.4 269.9L790.0 269.8L789.2 270.1L788.6 270.1L786.1 269.3L783.9 269.0L783.8 268.7L784.1 268.2L782.5 267.7L780.7 267.6L780.7 267.3L781.0 267.2L781.0 267.4L781.3 267.5L781.7 266.7L782.1 266.6L782.3 265.8L782.9 265.2L784.9 265.7L785.4 265.5L785.5 265.2ZM792.3 244.8L792.1 245.1L792.4 245.8L794.7 247.8L796.3 247.3L798.2 247.4L798.9 247.1L799.2 246.3L799.9 246.0L801.2 246.0L801.4 246.3L803.0 246.8L803.7 246.3L805.0 246.1L805.4 246.3L806.2 244.9L806.1 244.2L807.1 243.5L806.9 243.2L807.0 242.5L807.3 242.2L807.9 242.2L808.2 241.1L808.2 239.8L808.5 239.2L809.0 238.8L809.4 238.9L810.0 238.8L810.4 238.9L810.7 238.7L812.3 238.8L813.5 239.2L813.2 239.5L814.1 240.5L813.7 240.6L813.4 240.4L813.2 240.6L812.1 240.7L812.9 241.2L812.9 241.8L813.6 242.1L813.7 242.4L813.5 242.4L813.9 242.6L813.7 242.7L814.1 242.9L814.8 244.0L814.8 244.3L814.1 244.8L814.9 245.6L816.4 246.6L817.3 247.5L817.0 247.7L816.1 247.9L815.2 247.7L814.4 247.2L814.6 247.7L814.0 248.1L813.4 249.4L813.2 250.8L813.5 252.0L812.6 252.4L811.8 253.2L811.5 253.1L811.3 252.7L811.3 253.4L810.1 254.6L810.5 254.6L810.5 255.0L810.5 255.3L810.2 255.5L810.7 255.7L810.8 255.9L810.7 256.5L810.2 256.6L810.2 256.7L810.3 256.6L810.2 257.5L809.9 257.7L809.8 257.6L810.0 258.1L809.5 258.6L809.2 259.3L805.8 260.7L805.7 260.6L805.4 258.7L805.2 259.0L804.9 258.9L804.9 258.3L804.6 258.7L804.2 258.5L803.9 258.7L803.2 258.9L803.0 258.8L803.0 258.2L802.2 258.4L801.4 257.6L801.3 258.2L800.7 258.6L800.3 258.8L799.4 258.6L798.3 259.2L798.2 257.9L797.9 257.4L797.7 257.7L797.0 257.6L795.8 257.9L795.5 257.7L795.7 257.5L795.2 257.8L794.9 257.5L794.0 257.6L793.6 255.2L793.2 254.8L793.4 253.9L793.3 253.3L792.8 252.6L791.4 252.1L791.7 251.6L791.1 251.3L791.0 251.0L791.2 250.0L791.4 249.9L790.5 249.1L790.4 247.6L790.6 247.1L791.0 246.8L790.7 246.8L790.9 246.1L791.7 245.0ZM840.6 247.8L841.0 247.9L841.2 247.3L841.8 247.0L841.9 246.4L843.2 245.9L843.2 247.1L842.1 247.7L842.0 248.1L843.0 248.6L843.2 249.1L843.7 249.4L842.5 249.0L841.3 248.8L841.0 249.2L841.3 250.6L842.0 251.9L842.5 252.3L841.5 251.8L841.0 251.1L840.5 250.6L840.6 249.3L840.1 248.4L840.3 247.8L839.8 247.1L840.4 245.2L841.4 244.3L841.0 245.3L841.4 245.6L841.4 246.6L840.4 247.4L840.4 247.6ZM846.0 257.4L846.6 257.7L847.7 257.7L848.2 258.1L848.5 258.7L848.7 258.8L849.0 259.2L848.8 259.9L846.3 258.6L845.4 258.6L845.2 258.9L843.9 258.6L843.9 258.4L843.6 258.3L843.0 258.9L842.7 258.9L841.7 258.1L841.1 259.0L841.0 258.3L841.9 257.4L844.0 257.3L844.5 257.6L845.3 257.2ZM838.3 258.0L838.7 258.2L839.3 258.9L839.3 259.4L838.5 259.7L837.8 259.9L837.1 259.6L836.5 259.2L836.1 258.7L836.1 258.2L836.2 258.0ZM833.1 273.1L833.2 273.3L833.7 273.3L833.6 273.7L833.2 273.8L833.5 274.5L833.2 274.9L831.8 276.2L831.1 276.3L830.3 276.7L829.7 276.6L829.6 276.3L829.9 276.0L829.6 275.7L829.9 274.8L830.8 274.1L831.0 274.3L831.5 274.3L831.9 273.7ZM859.3 264.7L859.3 265.9L859.0 266.4L858.5 266.3L857.7 265.6L858.1 265.5L858.2 265.0L857.9 264.7L858.2 264.7L858.7 264.0L859.0 264.0ZM858.8 266.6L858.2 267.7L857.9 267.8L857.6 267.6L857.6 266.7L857.9 266.7L857.7 266.6L857.6 266.0ZM869.4 271.3L868.8 271.7L867.1 271.6L868.0 269.7L868.8 269.2L869.5 269.0L870.1 269.1L870.6 269.8L870.1 270.8ZM875.9 256.7L875.9 266.4L875.6 267.4L875.9 267.8L875.9 273.5L873.3 271.1L873.6 270.4L873.2 270.9L871.7 271.1L871.3 270.6L871.2 270.8L870.4 271.2L870.3 271.0L870.9 269.6L870.0 268.7L871.1 268.5L870.3 268.4L869.6 267.9L870.3 267.7L869.2 266.4L868.8 265.3L869.0 265.1L868.5 265.0L868.9 264.6L868.2 264.7L868.2 264.1L866.1 262.7L865.9 262.9L864.3 262.4L862.6 261.7L860.5 261.5L859.3 260.8L859.1 260.5L859.2 260.2L859.7 260.2L858.0 260.2L857.7 259.8L857.3 259.8L856.5 259.0L856.5 258.4L856.9 257.9L856.5 258.0L856.4 258.7L856.0 258.8L856.1 259.1L855.7 260.1L855.3 260.5L854.4 260.5L854.0 259.5L854.3 259.2L854.0 258.5L852.9 257.7L852.1 257.5L851.9 257.2L852.6 256.9L853.9 257.2L854.8 256.4L855.2 256.3L856.5 256.8L856.7 256.3L857.1 256.2L857.1 255.9L856.8 255.9L857.1 255.4L856.6 255.6L854.6 255.9L852.8 255.8L852.1 255.1L851.8 254.0L850.1 253.6L849.3 253.7L849.8 253.0L850.0 252.2L851.5 251.8L852.3 251.2L853.1 250.9L854.3 251.1L855.9 251.9L857.3 251.9L857.6 252.2L857.5 252.6L858.0 253.5L857.6 254.4L857.9 256.0L858.6 257.3L858.6 256.7L859.0 256.5L859.2 257.6L859.6 257.5L859.7 258.3L860.1 258.6L860.7 258.7L861.3 258.6L862.3 257.7L862.7 257.0L863.3 256.7L863.7 255.9L865.5 255.4L865.8 255.2L865.7 254.7L867.5 253.8L869.7 254.6L872.8 256.1L875.0 256.3L875.3 256.7ZM870.4 271.6L869.6 271.6L869.5 271.4L870.1 271.1ZM771.2 244.6L771.4 245.0L771.3 245.4L770.7 245.5L770.4 244.8L771.0 244.5ZM773.1 247.4L773.0 247.5L772.7 247.2L772.7 246.4L773.2 246.8ZM773.3 246.2L773.3 246.6L772.2 246.1L772.1 245.9ZM774.7 248.1L773.3 247.8L773.4 247.2L773.5 247.1L774.7 247.8ZM775.1 247.8L774.9 247.8L773.9 247.3L773.9 247.0L774.7 247.2ZM775.4 248.6L775.0 248.6L775.2 248.2L775.5 248.4ZM775.9 248.3L775.6 248.0L775.7 247.8L776.0 248.1ZM777.4 247.0L777.7 247.0L777.5 247.4L777.2 247.2ZM778.9 246.9L779.1 247.3L778.9 247.9L778.5 247.5L778.5 247.3L778.0 247.4L778.0 247.2L778.3 247.0ZM779.4 250.5L779.6 250.4L780.0 250.7L779.8 250.8L779.2 250.5L778.8 250.6L778.5 250.5L778.8 250.0ZM778.6 250.9L778.9 251.2L778.3 251.7L778.0 251.2ZM776.6 250.9L775.9 250.9L776.1 250.6L776.6 250.7ZM792.6 253.0L791.9 253.3L791.9 252.5L792.6 252.7ZM803.6 268.3L803.1 268.3L802.6 268.6L801.7 268.6L800.7 268.4L800.6 268.2L801.0 267.8L803.9 267.7L804.2 268.0ZM859.9 252.9L859.6 252.9L859.5 252.5L859.7 252.4L860.0 252.7ZM839.3 251.3L839.0 251.3L839.0 250.7L839.4 250.7ZM840.2 250.8L840.5 251.2L840.3 251.6L840.4 251.8L840.9 251.9L840.9 252.2L840.7 252.3L840.3 252.0L839.9 252.1L839.9 251.7L839.5 251.3L839.5 250.9L839.9 251.0ZM854.5 265.2L854.3 265.4L854.5 264.6L855.0 263.7L855.0 264.4L854.6 264.8ZM854.2 265.1L854.0 265.3L853.8 265.2L853.7 264.5L854.0 264.6ZM842.1 259.5L841.3 259.7L841.1 259.5L842.0 259.1L842.2 259.1ZM838.2 239.6L837.9 239.5L838.2 239.0L837.9 238.8L838.0 238.3L838.3 238.5L838.5 238.9ZM835.1 241.1L834.7 241.1L834.6 240.4ZM849.0 271.4L848.7 271.5L849.4 270.9L849.8 271.0ZM846.2 270.5L845.9 270.7L845.6 270.4L845.6 270.1L846.2 270.2ZM840.9 270.9L841.7 271.1L841.4 271.3L840.9 271.1ZM847.6 254.4L847.8 255.1L847.3 255.3L846.4 255.1L846.0 254.8ZM773.0 264.1L772.8 264.1L772.3 263.7L772.5 263.6L773.0 263.8ZM767.8 258.2L767.9 258.6L767.6 258.3L767.6 258.0L767.2 257.7L767.2 257.2L767.9 257.7ZM767.2 257.1L767.0 257.3L766.7 257.3L766.6 256.5ZM766.2 256.0L765.6 255.8L765.4 255.6L765.5 255.2L765.8 255.3ZM762.6 251.4L762.2 251.4L762.5 250.6L762.2 250.0L762.4 250.0L762.8 250.7ZM757.2 243.9L755.5 243.2L755.2 242.7L755.5 242.5L755.7 242.6L757.1 243.5ZM825.4 264.0L825.3 264.1L824.8 263.5L825.1 263.1L825.4 263.3ZM828.6 253.0L828.6 253.6L829.2 253.2L829.5 253.4L829.4 253.7L829.0 253.9L828.7 253.7L828.5 254.2L828.3 254.0L828.5 253.8L828.4 253.4L827.7 254.1L827.5 253.7L827.8 253.0ZM825.0 251.0L825.0 251.3L824.4 251.4L824.7 251.0ZM821.4 266.2L821.3 266.7L821.2 265.9L821.3 264.9L821.5 265.4ZM807.7 268.0L807.3 267.9L807.3 267.7L808.1 267.8ZM810.1 260.0L809.6 260.5L809.4 259.5L809.6 258.6L810.1 258.4ZM827.9 278.1L827.5 278.1L827.6 277.7L828.2 277.6L829.0 277.0L829.1 277.5ZM831.4 271.5L831.1 272.0L830.8 272.0L830.7 271.8L830.5 271.8L830.7 271.4L831.0 271.6L831.3 271.1L831.5 271.2ZM830.5 271.3L830.1 271.4L829.5 272.1L828.6 272.0L829.3 271.5L829.0 271.3L829.6 271.4L830.1 271.1ZM828.8 271.5L828.1 271.6L828.6 271.2L828.9 271.3ZM775.8 247.3L775.8 247.4L775.6 247.4L775.5 247.2L775.7 247.1ZM776.9 247.9L776.6 247.9L776.7 247.7ZM778.0 247.9L777.8 247.9L777.6 247.6ZM783.4 241.9L783.4 242.0L783.2 241.7ZM782.0 242.6L781.8 242.1L782.2 242.3ZM790.4 242.5L790.1 242.6L790.4 242.3ZM790.5 254.2L790.2 254.3L790.1 254.0L790.6 254.0ZM786.6 257.5L786.4 257.5L786.5 257.3L786.7 257.3ZM785.0 257.7L784.6 257.6L785.1 257.6ZM805.1 268.4L804.9 268.5L804.8 268.3ZM800.6 265.0L800.2 265.0L800.5 264.8ZM780.7 267.1L780.3 267.1L780.7 266.8ZM759.6 244.6L759.0 244.3L759.4 244.3ZM754.3 235.0L754.1 235.1L753.9 234.8L754.3 234.9ZM829.6 254.4L829.3 254.3L829.4 253.9ZM828.6 260.6L828.2 260.9L827.9 260.4L828.6 260.3ZM830.3 255.0L830.1 255.1L830.1 254.8ZM828.4 254.7L828.2 254.9L828.3 254.6ZM818.6 272.5L818.4 272.5L818.5 271.7L818.8 272.0L818.5 272.4ZM817.5 271.2L817.4 271.1L817.6 271.0L817.7 271.1ZM808.3 272.6L807.9 272.5L808.2 272.3ZM813.7 239.3L814.4 239.2L814.5 239.5L814.0 239.7ZM813.8 241.5L813.5 241.4L813.5 241.2L813.8 241.2ZM829.7 263.6L829.6 263.8L829.4 263.6ZM822.1 268.4L821.7 268.3L821.7 268.1L822.1 268.2ZM813.5 271.6L813.3 271.5L813.3 271.1L813.8 271.0ZM810.5 258.9L810.4 259.4L810.2 259.1L810.4 258.8ZM839.7 248.0L839.5 248.0L839.4 247.8ZM858.3 255.5L858.3 255.2L858.5 255.3ZM849.1 252.0L848.9 252.2L847.7 252.4L848.0 252.1ZM848.3 251.4L847.9 251.3L848.3 251.1L848.5 251.2ZM839.9 250.0L839.7 250.0L839.8 249.6ZM839.8 248.3L839.7 248.4L839.7 248.1L839.8 248.1ZM839.5 252.0L839.1 252.0L839.2 251.6ZM843.3 259.1L843.2 259.3L843.0 259.3L842.9 259.1ZM842.8 259.2L842.4 259.4L842.5 259.1ZM834.4 243.2L834.4 242.8L834.5 242.9ZM852.0 268.6L851.9 268.7L851.3 268.3L851.8 268.3ZM843.1 268.5L842.7 268.4L843.0 268.2ZM839.8 269.7L839.6 269.7L839.7 269.4L839.9 269.4ZM829.1 276.6L828.9 276.6L828.9 276.5L829.2 276.1L829.3 276.3L829.1 276.4ZM825.0 277.3L824.5 277.2L825.2 276.9L825.3 277.1ZM859.1 267.4L859.0 267.3L859.3 267.1ZM841.3 257.6L841.2 257.8L840.9 257.7ZM840.3 258.5L840.0 258.5L840.1 258.4ZM827.9 272.0L827.9 272.2L827.7 272.0L828.0 271.8L828.4 271.8Z"},{"code":"IN","name":"India","d":"M681.8 188.5L682.4 188.3L683.3 188.2L683.4 187.3L683.5 187.5L685.5 187.4L686.1 187.7L686.7 187.6L686.9 187.4L688.0 187.1L688.1 187.1L688.2 187.4L688.6 187.5L689.5 187.1L689.3 186.7L689.5 186.4L688.4 184.5L688.4 183.8L687.4 183.7L686.9 183.2L687.1 181.7L685.4 181.1L685.4 180.1L686.4 179.2L687.1 178.2L687.7 177.8L688.3 178.0L688.5 178.4L688.8 178.6L691.7 177.9L692.9 175.9L694.4 175.2L695.3 173.8L695.7 172.8L696.8 172.4L697.2 172.1L697.1 171.5L698.2 170.4L699.0 170.0L698.7 169.6L698.9 168.9L698.7 168.3L698.8 168.0L700.9 167.0L700.6 166.6L699.2 166.2L699.1 165.6L698.3 165.5L698.1 165.0L697.3 164.4L697.7 163.6L697.3 163.1L698.0 162.5L697.1 162.2L697.3 161.7L696.8 161.4L697.2 160.7L698.1 160.4L701.9 161.1L702.8 160.6L704.3 160.5L705.3 159.8L705.5 159.5L707.5 158.5L708.1 158.5L708.0 159.1L708.9 160.8L709.8 161.0L710.6 161.6L710.6 161.8L709.9 162.3L710.1 163.6L711.0 164.5L710.9 164.8L711.2 165.1L711.3 166.2L710.5 166.6L709.9 166.0L709.0 166.2L709.3 167.0L710.0 167.6L709.8 168.2L710.1 168.5L709.9 168.9L710.0 169.3L711.0 169.1L712.0 170.1L712.8 170.2L713.7 170.6L713.8 171.2L715.2 171.6L716.0 172.2L715.6 172.3L714.4 173.4L713.5 175.7L714.4 176.2L714.9 176.1L718.3 178.2L718.6 178.0L719.9 178.7L720.5 178.7L720.6 179.1L722.1 179.4L722.5 179.2L723.5 179.4L724.2 179.1L725.6 179.6L725.8 180.3L727.3 181.0L728.2 180.8L728.5 181.0L728.8 181.4L729.4 181.3L731.2 181.9L732.0 181.5L732.2 181.9L732.8 182.0L734.3 181.9L734.7 182.0L735.1 181.1L734.6 180.1L735.0 178.0L736.2 177.6L736.8 177.8L736.9 178.2L736.7 179.1L737.0 179.6L736.6 179.9L737.0 180.5L737.7 180.9L738.2 180.8L739.4 181.2L740.3 181.0L740.9 180.7L742.0 181.0L743.4 180.9L743.8 180.7L744.5 180.9L745.3 180.8L745.5 180.6L745.3 180.1L745.6 179.7L745.3 179.2L744.6 179.3L744.3 179.0L744.4 178.4L745.3 178.5L746.8 178.1L747.2 177.9L747.0 177.7L747.2 177.4L748.1 177.0L748.7 176.2L750.0 175.9L750.7 175.3L752.3 174.4L752.7 174.8L754.4 175.1L754.7 174.7L756.1 174.1L756.6 174.6L756.9 174.6L756.3 175.0L756.4 175.4L757.2 175.1L757.5 175.9L756.8 176.8L757.0 176.9L757.6 176.6L758.1 176.9L758.9 176.9L759.5 177.3L759.6 178.0L758.3 178.9L758.9 180.1L758.5 180.1L758.0 179.5L756.5 179.7L753.7 181.4L753.5 182.1L753.7 182.9L753.2 183.8L752.2 184.7L752.1 185.0L752.6 185.4L751.4 187.3L751.0 188.5L749.8 188.1L749.3 188.2L748.9 188.0L749.1 189.0L749.0 190.4L748.8 190.6L748.4 190.6L748.2 191.4L748.4 192.7L747.8 193.3L747.3 192.9L746.9 193.3L746.6 191.5L746.3 190.9L746.0 188.9L745.1 188.9L745.2 189.4L744.7 190.0L744.7 190.6L744.3 190.8L744.0 190.6L743.8 190.2L743.7 190.2L743.6 190.5L743.5 190.4L743.1 189.2L743.3 188.3L743.6 187.9L745.0 187.6L745.2 187.2L745.6 187.1L745.9 185.9L746.5 185.9L746.6 185.7L745.5 185.1L741.2 185.1L739.6 184.8L739.5 183.1L739.1 182.4L738.9 182.5L738.8 183.0L738.3 183.0L737.8 182.7L737.4 181.9L737.1 182.0L737.3 182.3L736.9 182.3L736.5 182.2L736.3 181.9L735.7 181.5L735.8 182.0L735.1 182.8L734.9 183.3L736.0 184.2L736.7 184.3L737.2 184.9L736.8 185.1L735.9 185.1L735.5 185.9L735.1 185.8L734.7 186.5L735.1 186.9L736.6 187.4L736.5 188.1L736.2 189.0L736.6 189.6L736.6 190.1L737.1 190.2L736.9 190.6L737.5 192.6L737.4 193.5L737.2 193.4L737.5 194.2L737.1 194.2L737.0 193.9L736.7 194.4L736.5 194.0L736.6 193.3L736.4 193.0L736.2 194.2L735.9 194.3L735.4 193.9L735.3 194.3L735.0 194.2L734.8 194.1L735.2 192.9L734.5 192.3L734.6 192.6L735.1 193.0L734.5 193.7L733.8 194.2L732.3 194.6L731.6 195.3L731.9 196.6L731.3 197.6L730.7 198.0L730.3 198.4L730.0 198.3L730.2 198.5L729.9 198.7L728.2 199.2L728.0 199.2L728.2 199.1L728.0 198.7L727.3 199.1L727.1 199.5L727.7 199.3L727.8 199.4L726.1 200.7L724.3 202.8L723.1 203.4L721.9 204.6L719.6 205.9L719.4 206.3L719.6 206.7L719.4 207.3L718.0 207.9L716.8 207.9L715.9 209.4L715.5 209.4L715.4 209.1L715.1 209.0L714.1 209.5L713.5 211.1L713.8 212.7L713.6 213.4L714.2 215.2L713.8 214.6L713.5 214.9L714.2 215.6L713.9 217.3L713.0 219.1L712.7 220.2L712.8 220.5L712.5 220.8L712.8 220.8L712.9 221.1L712.9 223.4L711.5 223.6L711.4 224.1L710.5 225.3L710.5 225.6L710.7 225.9L711.8 226.3L710.6 226.1L709.1 226.5L708.5 227.1L708.2 228.4L706.7 229.2L705.5 228.6L704.1 227.1L703.5 225.6L703.3 224.4L703.6 224.7L703.7 225.4L703.9 225.4L703.6 224.4L703.2 224.0L703.2 223.7L701.9 220.7L701.4 219.8L700.5 218.9L699.9 217.6L699.4 216.3L699.1 214.8L698.4 212.6L697.2 211.1L696.8 210.3L697.2 210.3L696.7 209.9L696.9 209.6L696.5 209.5L695.6 207.6L695.1 204.6L694.3 201.9L694.7 201.0L694.6 200.6L694.2 201.1L694.1 200.8L694.2 200.3L694.6 200.3L694.1 200.1L694.1 199.7L693.8 198.9L694.4 196.7L694.2 195.6L693.8 195.4L693.7 194.9L694.0 194.7L693.6 194.7L695.0 193.9L693.4 194.1L693.6 193.6L693.9 193.4L693.4 193.4L693.5 192.9L694.2 192.7L692.5 192.6L692.8 192.8L692.7 193.1L692.1 193.7L692.6 194.0L692.7 194.5L692.0 195.5L689.4 196.5L688.6 196.5L688.0 196.3L686.8 195.4L684.5 193.3L683.9 192.5L684.1 192.2L684.7 192.6L687.1 191.8L688.0 190.7L688.0 190.5L687.6 190.9L687.0 190.8L685.8 191.3L684.6 191.1L683.0 190.2L682.4 189.2L683.4 188.5L682.0 189.2ZM750.4 232.4L750.2 232.6L749.8 231.9L749.8 231.5L750.3 231.4L750.5 232.0ZM750.0 231.0L749.7 231.3L749.6 231.1L749.8 230.9ZM748.4 228.7L748.2 228.7L748.3 228.5ZM749.2 229.7L749.0 229.7L748.9 229.4ZM749.4 229.2L749.3 229.3L749.3 228.8ZM747.4 226.4L747.2 226.4L747.4 226.2ZM746.7 222.8L746.3 222.8L746.3 222.3L746.7 221.9L746.9 222.4ZM747.2 220.7L746.9 220.6L747.0 220.3ZM747.3 220.3L747.1 220.3L746.8 219.4L747.1 218.6L747.4 218.5L747.3 217.7L747.6 215.6L747.8 215.2L748.2 215.1L748.2 215.5L748.0 215.6L748.2 215.9L747.7 216.6L747.9 216.9L748.0 217.7L747.6 217.9L747.7 218.5L747.3 219.1L747.5 219.4ZM748.0 219.0L748.2 219.3L747.9 219.1Z"},{"code":"IS","name":"Iceland","d":"M458.6 79.3L461.1 78.9L460.2 79.1L459.7 79.6L460.8 79.8L460.8 80.1L460.5 80.5L461.6 80.4L461.8 80.7L461.4 81.0L462.2 80.8L463.7 81.1L463.6 81.4L463.2 81.5L463.6 81.7L463.3 81.9L463.8 82.1L463.7 82.4L463.1 82.5L463.1 82.8L462.5 83.1L461.6 83.1L461.7 83.3L461.4 83.4L461.5 83.6L461.0 83.9L457.8 84.6L455.6 85.4L452.5 85.8L452.1 86.2L451.3 86.2L451.4 86.4L450.3 86.6L446.1 86.2L445.3 85.8L445.7 85.6L445.6 85.5L444.9 85.7L443.6 85.3L443.7 85.2L442.8 85.4L439.6 85.5L439.4 85.0L439.5 84.8L440.0 85.0L440.8 84.9L442.2 84.1L442.8 84.0L441.2 84.2L441.6 84.0L441.3 84.0L441.5 83.7L442.4 83.4L441.1 83.6L440.5 83.4L440.7 83.1L440.1 83.0L437.7 82.9L436.5 83.1L435.9 82.8L439.2 82.3L441.6 82.3L441.9 82.0L441.2 82.1L440.0 81.9L441.7 81.3L438.9 80.9L436.3 81.4L434.7 81.1L435.3 80.9L436.4 81.1L436.0 80.9L435.8 80.4L437.0 80.7L437.9 80.5L436.4 80.3L437.3 80.2L436.6 79.8L436.7 79.7L437.5 79.8L437.1 79.6L437.5 79.4L438.5 79.6L438.6 79.9L439.6 79.8L439.7 80.2L440.2 80.1L440.1 79.7L438.8 79.3L440.0 79.2L439.5 79.0L438.4 79.0L439.0 78.7L440.2 78.8L442.9 79.8L442.6 80.0L443.2 80.1L443.0 80.5L442.2 80.6L443.0 81.0L442.8 81.2L443.4 81.4L443.7 81.8L444.2 81.0L444.5 80.8L444.9 80.7L445.5 81.0L445.7 80.6L445.7 79.8L446.1 79.6L448.0 80.5L448.3 79.7L449.7 79.4L451.3 80.2L451.6 80.6L451.7 80.3L451.2 79.6L451.2 79.5L452.2 79.5L453.2 80.0L454.3 79.3L455.1 79.5L456.0 79.4L456.2 79.1L455.9 78.7L456.7 78.5L457.4 78.5Z"},{"code":"HU","name":"Hungary","d":"M559.0 125.2L559.3 125.2L559.6 125.6L560.2 125.9L560.7 126.0L561.0 126.4L560.3 126.9L559.4 127.0L558.7 127.5L558.7 127.8L557.8 128.7L557.3 129.6L556.9 129.9L556.7 130.4L556.1 130.8L555.6 130.8L555.0 131.1L554.0 131.1L552.3 131.0L551.4 131.4L549.8 131.7L549.2 132.0L547.9 132.0L546.2 131.4L545.0 130.5L544.0 130.1L543.4 129.2L542.9 129.2L543.9 128.8L543.8 127.8L544.3 127.7L544.5 127.5L544.4 127.3L543.8 127.1L544.2 126.9L544.8 127.1L545.5 127.0L545.4 126.7L545.7 126.3L546.2 126.3L547.4 126.9L549.9 126.8L550.1 126.3L551.9 126.0L552.3 125.7L553.2 125.9L554.2 125.5L554.6 124.9L557.2 124.8L557.9 125.4Z"},{"code":"HN","name":"Honduras","d":"M278.2 211.4L277.2 211.4L277.0 211.7L274.8 212.3L274.3 212.2L273.7 211.8L273.4 212.0L273.2 212.3L272.9 212.6L272.9 213.0L271.5 214.0L271.4 214.3L270.6 213.8L269.8 214.5L268.6 214.6L268.8 215.7L268.3 215.8L268.1 216.4L267.8 216.5L267.1 216.5L266.7 215.6L265.8 215.5L266.0 215.3L265.9 215.1L266.1 214.4L265.9 214.2L265.4 214.2L264.9 213.9L264.0 214.3L264.0 214.0L263.4 213.8L262.3 213.0L261.7 212.8L262.2 212.3L262.1 211.7L262.3 211.1L264.7 209.5L265.0 209.5L265.7 209.1L266.1 209.0L266.7 209.3L267.2 209.2L268.2 209.4L269.7 209.3L270.8 208.9L270.7 208.7L272.0 209.0L273.4 208.8L274.5 209.3L274.9 209.2L274.6 209.1L275.3 209.2L276.6 210.2L275.8 210.0L275.7 210.3L276.2 210.3L276.6 210.8L277.3 210.8L276.9 210.4L277.7 210.7ZM271.0 207.6L270.8 207.6L271.0 207.4Z"},{"code":"HT","name":"Haiti","d":"M308.6 199.2L308.8 199.8L308.7 200.3L308.9 200.6L308.5 201.1L308.7 201.7L308.4 202.0L308.0 202.1L308.6 202.7L308.6 203.5L307.8 203.0L305.7 203.2L304.3 203.0L303.3 203.1L303.0 203.5L301.4 202.6L301.6 202.0L302.1 201.9L305.9 202.5L306.4 202.2L307.0 202.1L307.1 201.9L305.8 200.8L306.0 200.7L306.1 199.9L305.2 199.4L304.3 199.3L304.2 199.2L304.5 198.8L305.7 198.6L307.4 199.1ZM305.9 201.6L305.8 201.8L305.1 201.6L304.6 201.3L304.6 201.1L305.1 201.2ZM306.2 198.3L306.3 198.5L305.4 198.3Z"},{"code":"GY","name":"Guyana","d":"M338.0 236.6L336.3 234.7L337.0 234.0L336.8 233.0L336.9 232.7L338.1 232.6L339.1 231.9L339.1 231.6L338.3 231.4L338.4 231.1L338.1 230.6L338.6 229.9L339.0 229.8L339.9 229.2L340.4 228.7L340.0 228.0L340.4 228.4L340.9 228.4L342.1 229.2L344.1 231.1L344.1 231.9L343.5 233.5L344.2 232.3L344.5 232.3L345.4 232.5L346.6 233.7L347.1 233.8L347.5 234.3L347.5 235.7L347.2 236.2L347.4 236.6L347.1 237.1L346.1 237.1L345.7 237.4L345.6 237.6L345.7 238.0L345.2 239.4L345.8 240.5L346.3 240.9L346.3 241.2L347.2 241.3L347.5 242.6L348.8 244.8L349.4 245.0L348.4 245.2L347.7 244.8L347.2 244.9L346.5 245.6L345.4 245.8L345.2 246.1L344.4 245.9L344.0 246.3L344.0 246.7L343.1 246.9L342.1 246.5L341.2 245.6L340.9 245.5L340.9 245.3L340.7 245.1L340.7 244.1L340.3 243.9L340.0 243.1L340.1 242.3L340.5 241.4L340.4 240.8L340.9 240.5L341.2 239.9L340.7 239.1L340.8 238.7L340.4 238.5L339.6 238.3L339.9 237.8L340.0 236.9L339.6 236.5Z"},{"code":"GW","name":"Guinea-Bissau","d":"M455.4 218.2L458.5 217.8L459.5 217.3L463.4 217.3L463.5 217.8L463.4 218.3L462.8 218.5L463.4 219.0L463.4 219.7L462.0 219.9L460.8 220.3L459.9 221.8L459.8 221.6L459.9 221.3L459.4 221.6L459.4 221.2L459.0 221.1L459.1 220.6L458.7 220.6L458.9 220.4L459.8 220.1L459.4 219.9L458.9 220.1L458.7 219.8L458.8 219.5L459.4 219.4L459.8 219.1L458.8 219.2L457.8 219.7L457.5 219.6L457.5 219.2L457.0 219.3L456.5 218.9L456.7 218.5L456.2 218.5ZM457.0 221.5L456.7 221.4L457.2 221.1ZM457.6 221.4L457.4 221.5L457.5 221.1ZM458.1 221.1L457.9 221.1L458.0 221.0L458.2 220.9ZM458.5 220.3L458.3 220.3L458.7 220.0ZM457.6 220.4L457.3 220.4L457.4 220.1ZM457.4 219.4L457.2 219.7L456.9 219.4Z"},{"code":"GN","name":"Guinea","d":"M472.6 228.1L472.3 228.1L471.8 228.6L471.4 228.5L472.0 227.6L471.7 227.1L471.7 226.6L471.3 226.6L471.5 226.0L470.1 224.3L468.2 224.2L468.2 224.4L467.6 224.5L466.9 224.5L466.0 225.8L465.4 226.1L465.3 226.5L464.6 226.7L464.6 226.4L464.2 225.7L463.8 225.4L463.5 225.4L463.5 224.4L463.1 224.5L462.8 224.3L462.5 223.9L461.5 223.6L461.0 222.8L461.1 222.2L460.9 222.4L460.6 221.8L460.3 221.7L460.0 222.1L459.9 221.8L460.8 220.3L462.0 219.9L463.4 219.7L463.4 219.0L462.8 218.6L463.4 218.3L463.4 217.3L465.1 217.4L465.2 217.8L465.5 217.7L466.9 218.2L469.6 218.0L469.3 218.6L469.9 219.0L470.8 218.5L471.4 219.3L472.1 218.7L472.6 218.5L474.1 219.0L474.2 218.7L475.0 218.4L474.9 217.9L475.7 217.9L476.0 218.2L476.5 219.3L476.5 219.9L477.6 220.7L476.9 221.6L477.4 221.5L477.8 221.7L478.0 223.0L478.7 223.5L478.7 223.8L478.3 224.3L478.3 225.5L478.6 225.8L478.9 225.7L478.9 226.3L479.3 226.6L478.8 226.9L478.8 227.3L479.4 227.7L479.5 228.3L478.1 228.1L478.0 228.7L478.5 228.9L478.6 229.2L478.1 230.4L477.4 230.5L476.9 230.2L476.3 231.3L475.7 231.4L475.3 231.0L474.8 230.9L475.0 230.1L474.6 228.5L473.9 228.0L473.2 228.3L472.9 228.0Z"},{"code":"GT","name":"Guatemala","d":"M254.0 212.5L254.2 212.1L254.2 211.4L254.5 211.1L254.1 210.6L255.4 208.6L258.8 208.6L258.9 207.7L258.3 207.4L258.1 206.9L256.2 205.5L257.4 205.5L257.4 204.1L262.2 204.1L262.0 209.0L262.9 209.0L263.7 209.4L263.9 209.1L263.7 208.9L264.7 209.5L262.2 211.2L262.1 211.7L262.2 212.3L261.7 212.8L261.1 212.9L261.2 213.3L259.9 214.2L259.7 214.6L258.4 214.1L256.3 213.9Z"},{"code":"GD","name":"Grenada","d":"M335.4 219.0L335.2 219.0L335.4 218.6L335.7 218.5L335.7 218.9Z"},{"code":"GR","name":"Greece","d":"M574.3 155.8L574.1 155.6L574.3 155.5ZM555.0 151.1L555.0 151.4L555.4 151.7L555.4 151.9L554.7 151.8L554.5 151.4L554.3 151.6L554.4 151.2L554.7 151.2L554.8 150.8ZM555.7 152.5L556.0 152.8L555.5 152.9L555.0 152.4L555.2 152.2ZM555.2 150.5L554.8 150.5L554.9 150.1L555.2 149.9ZM553.5 148.4L553.6 148.5L553.0 148.3L552.4 147.5L552.9 147.4L553.1 147.5L552.9 147.7L553.2 148.3ZM562.4 149.6L562.7 149.9L564.3 150.4L564.7 151.5L565.5 151.7L565.5 152.0L565.3 152.1L565.0 152.0L564.6 151.7L564.1 151.0L563.1 150.9L563.0 150.6L562.0 150.0L561.0 149.9L562.0 149.4ZM563.4 149.2L563.1 149.2L562.9 148.9ZM565.8 150.0L565.4 150.0L565.5 149.9L565.2 149.8L565.3 149.5ZM566.1 145.3L565.7 145.4L565.4 145.1L565.7 144.8L565.9 144.9ZM562.8 152.2L562.5 152.2L562.6 152.1ZM561.5 156.7L561.1 156.6L561.2 156.2L561.6 156.6ZM572.5 158.6L572.4 158.7L572.3 158.6L572.2 158.2L572.6 157.7L572.4 158.2L572.6 158.5ZM572.1 154.7L571.8 154.8L571.7 154.4ZM571.9 155.3L572.6 154.9L572.9 155.0ZM568.1 154.7L567.9 154.8L567.6 154.4L568.1 154.1L568.2 154.2ZM567.4 154.4L567.2 154.6L566.9 154.5L567.3 154.2ZM568.0 156.2L567.7 156.3L567.8 156.0ZM567.7 155.5L567.4 155.2L567.8 155.4ZM571.5 152.5L572.1 152.6L572.1 152.8L571.6 153.0L570.9 152.8ZM569.4 153.3L569.3 153.2L569.6 153.0L570.3 152.9ZM569.0 155.2L568.6 155.2L569.3 154.8L569.5 154.9ZM570.6 155.7L570.2 155.9L570.1 155.8L570.3 155.6ZM564.9 153.1L564.8 153.3L564.7 153.1L565.0 152.9ZM565.2 153.7L565.0 153.8L565.0 153.5L565.1 153.4L565.3 153.6ZM565.4 155.2L565.4 155.4L564.9 155.5L565.0 155.3ZM566.6 152.7L566.6 152.8L565.9 152.1L566.1 152.1L566.6 152.3ZM567.3 153.1L567.1 153.2L566.7 152.9ZM565.9 154.8L565.8 154.6L566.0 154.8ZM569.6 151.5L569.3 151.6L569.0 151.4L569.3 151.1L568.9 150.6L569.8 150.7ZM570.4 148.6L570.4 148.8L570.9 149.3L570.6 149.3L570.8 149.5L570.6 149.5L569.6 149.3L570.1 149.0L569.5 149.2L568.9 149.0L569.8 148.5ZM568.5 145.8L568.2 145.9L567.9 145.6L568.2 145.6ZM567.8 146.9L567.6 147.4L567.4 147.3L567.3 147.2L567.2 147.3L566.8 147.3L566.8 146.9L567.4 147.0L567.9 146.8ZM567.7 153.5L567.5 153.6L567.5 153.4L567.9 153.4ZM565.4 154.3L565.1 154.3L565.2 154.1L565.4 154.1ZM574.2 157.4L573.9 157.3L573.9 156.8L574.4 156.3L575.3 156.1L574.9 157.0ZM563.6 158.4L564.4 158.2L564.5 158.4L564.3 158.5L564.7 158.6L564.9 158.9L565.9 158.7L567.9 159.0L568.6 158.9L568.8 159.5L570.2 159.0L570.0 159.7L569.8 159.7L566.1 159.9L565.9 159.5L565.2 159.4L562.9 159.1L562.9 158.4L563.1 158.5L563.3 158.1ZM570.2 142.5L570.9 142.8L571.0 143.3L570.2 143.7L570.3 144.3L569.6 145.0L566.9 144.3L566.1 144.7L565.3 144.4L564.2 145.0L563.4 145.0L563.3 145.1L563.7 145.5L563.6 145.8L564.6 146.0L564.9 146.5L563.8 146.0L563.3 146.0L563.9 146.6L564.0 146.8L563.9 147.0L563.1 146.3L562.5 146.2L562.5 146.6L563.1 147.0L562.4 146.9L562.2 146.3L561.1 145.9L560.9 145.6L561.1 145.4L560.3 145.6L560.2 146.8L562.0 148.5L562.2 149.0L561.7 149.2L561.8 148.8L561.1 148.7L560.9 148.8L561.0 149.0L561.2 149.4L561.5 149.4L560.2 149.8L562.0 150.3L563.2 151.1L563.9 151.3L564.1 151.7L564.1 152.9L562.7 152.0L561.4 152.4L561.7 152.6L561.9 153.0L562.4 153.1L562.6 153.5L561.8 153.8L561.4 153.4L560.7 153.1L560.6 153.2L561.5 155.0L561.4 155.5L561.8 156.0L560.6 155.2L560.3 155.2L560.0 156.0L559.8 156.0L559.7 155.4L558.9 154.5L558.5 154.6L558.4 155.3L557.6 154.4L557.8 153.6L556.3 152.3L557.1 151.5L557.8 151.6L558.2 151.2L561.1 152.2L561.0 151.9L561.7 151.9L561.7 151.6L560.9 151.4L559.8 150.9L559.5 151.1L558.6 151.0L557.3 151.2L556.9 150.8L556.8 151.1L556.5 151.2L555.4 149.8L555.7 149.6L556.3 149.7L556.3 149.4L555.2 149.4L554.1 148.6L553.8 148.1L553.3 147.6L554.0 147.7L554.1 147.4L554.4 147.4L554.2 146.9L555.1 146.6L555.5 145.7L555.9 145.6L556.1 145.3L555.9 144.7L557.5 144.6L558.6 144.0L560.0 144.0L560.6 143.9L560.8 143.5L563.0 143.3L564.0 143.1L564.1 143.0L565.4 142.9L566.1 143.4L566.6 143.4L567.3 143.7L569.1 143.5L569.7 143.3L569.6 142.5Z"},{"code":"GH","name":"Ghana","d":"M499.8 221.3L500.0 221.6L499.8 222.5L501.0 223.5L500.9 225.0L500.7 225.1L500.9 225.2L500.6 225.6L501.1 225.5L501.4 225.8L501.3 227.2L501.0 227.4L501.8 228.5L501.6 229.0L501.6 230.1L501.3 230.5L501.4 230.8L501.7 231.0L501.4 232.3L502.0 233.4L502.6 233.7L503.2 234.3L502.5 235.0L500.7 235.2L497.9 236.5L496.0 237.0L494.7 237.7L493.6 237.3L491.7 236.9L492.5 236.7L492.7 236.0L492.6 235.6L492.0 235.3L491.4 233.4L491.4 232.5L492.0 231.4L492.6 229.6L493.3 228.8L493.1 227.3L492.7 226.7L492.9 226.1L492.6 224.9L492.6 223.6L492.6 223.1L492.2 222.7L492.5 221.6L497.2 221.6L498.3 221.8L499.2 221.2Z"},{"code":"DE","name":"Germany","d":"M525.4 127.5L524.5 127.1L523.7 127.2L522.9 126.8L522.4 127.1L522.9 127.2L522.5 127.3L520.2 127.3L520.3 125.9L520.9 124.6L521.7 124.0L521.7 123.8L520.3 123.5L519.9 123.3L518.8 123.4L518.4 123.2L518.0 123.3L517.4 122.7L516.9 122.5L517.3 121.6L516.7 121.4L516.3 120.9L516.5 120.5L517.0 120.3L516.9 119.9L516.5 119.8L516.6 119.6L516.0 119.2L516.1 118.8L515.6 118.5L516.3 118.2L516.2 118.0L516.5 117.4L515.9 116.5L516.4 116.3L516.9 116.4L518.0 116.2L518.1 116.0L517.9 115.7L518.7 115.3L518.7 114.9L517.8 114.6L518.0 114.3L518.7 114.3L519.1 113.5L519.2 112.7L518.8 112.4L519.2 111.7L521.4 111.6L521.8 112.0L521.6 112.2L522.0 112.2L522.2 111.8L522.6 112.1L522.7 112.4L522.7 111.4L523.0 111.1L524.5 111.2L525.6 111.8L526.1 111.9L524.8 111.2L523.9 111.0L523.7 110.8L523.8 110.1L523.1 110.0L523.1 109.8L523.9 109.6L523.9 109.4L523.2 108.8L523.1 108.5L524.7 108.7L525.6 108.6L526.7 109.1L526.7 109.3L526.3 109.6L527.0 109.5L527.2 109.7L527.6 109.7L528.6 110.0L529.4 109.8L529.5 110.1L529.4 110.3L528.8 110.6L529.1 110.8L530.4 110.9L531.5 110.4L532.3 110.4L533.5 109.6L534.7 109.7L535.9 110.4L536.6 110.4L537.0 111.2L538.0 111.5L538.4 112.9L537.7 113.7L539.0 114.6L538.8 115.0L539.3 115.7L538.9 116.4L539.3 116.8L539.3 117.2L539.8 117.4L540.0 117.9L539.9 118.3L539.4 119.0L539.0 118.9L538.8 118.5L538.2 118.4L538.0 118.5L538.3 118.8L536.2 119.3L534.5 120.1L533.5 120.1L532.7 120.6L532.4 120.3L532.2 120.4L532.6 120.9L533.4 121.4L533.0 121.8L533.7 122.5L536.7 124.2L536.8 124.8L536.5 124.9L536.0 124.8L535.7 125.3L534.0 126.0L534.5 126.5L534.4 127.0L534.8 127.2L534.7 127.6L534.2 127.4L533.8 127.1L533.3 127.2L532.6 127.0L532.5 127.2L531.2 127.3L529.4 127.8L529.0 127.5L527.8 127.4L527.7 127.9L527.2 128.1L527.2 127.9L526.6 127.5L526.0 127.4ZM536.6 109.8L536.6 110.1L536.0 109.9L535.6 110.2L535.1 109.9L535.1 109.4L535.8 109.0L536.4 109.4L536.2 109.6ZM537.9 110.9L537.9 111.1L537.1 111.1L536.9 110.5ZM530.1 109.7L529.4 109.6L529.6 109.4L530.0 109.5ZM522.2 108.8L522.1 108.5L522.4 108.1L522.5 108.1L522.3 108.5L523.0 108.5ZM522.9 109.0L522.4 109.0L522.7 108.8Z"},{"code":"GE","name":"Georgia","d":"M615.8 144.0L615.7 143.9L615.2 143.8L615.1 143.5L614.0 142.8L613.6 142.8L613.2 143.2L611.8 143.0L611.5 143.2L610.7 143.0L611.2 142.5L611.4 141.8L610.6 140.0L609.7 139.6L608.9 139.0L607.9 138.8L606.6 138.1L607.1 137.7L608.4 137.8L610.9 138.6L614.0 138.7L616.8 139.8L616.6 140.1L616.9 140.3L618.7 139.8L619.1 139.8L619.4 140.1L619.7 139.8L620.4 140.0L620.9 140.4L621.9 140.4L621.7 141.2L623.8 142.0L623.2 142.6L624.5 143.6L624.1 144.1L623.1 143.8L622.5 143.8L621.9 143.6L621.9 143.4L620.7 143.2L619.5 143.6L619.6 143.8L617.9 143.8Z"},{"code":"GM","name":"Gambia","d":"M455.8 215.0L458.6 215.0L458.9 214.6L459.7 214.4L461.6 215.2L462.7 215.1L463.1 215.4L463.1 215.6L462.0 215.9L459.6 215.1L459.2 215.5L457.8 215.7L457.8 216.1L455.6 216.1L455.3 216.3L455.1 215.6L455.5 215.3L455.8 215.7L456.2 215.8L456.8 215.8L456.9 215.5L458.9 215.3L457.0 215.3L456.4 215.6L456.2 215.6Z"},{"code":"GA","name":"Gabon","d":"M535.4 244.4L535.1 245.4L535.2 246.8L536.9 246.3L537.8 246.5L538.5 247.7L538.2 248.4L537.6 248.6L537.2 249.1L537.0 250.5L537.5 250.7L538.6 251.5L538.4 254.9L538.0 255.2L537.8 255.7L537.9 256.1L537.3 256.4L537.0 256.4L537.0 256.0L536.6 255.5L535.9 256.2L534.6 256.0L534.1 255.0L533.6 254.7L533.2 255.0L533.2 256.0L532.2 256.2L531.9 256.0L531.3 256.2L530.9 256.0L530.8 257.3L531.4 257.7L531.2 258.2L531.8 258.6L531.6 259.1L531.7 259.4L531.2 259.5L530.7 259.1L530.0 259.5L529.7 260.1L527.6 257.8L526.0 256.5L525.9 256.4L526.7 256.7L526.8 256.6L525.7 256.1L524.8 254.9L525.3 255.1L525.3 254.9L524.7 254.7L524.1 253.4L524.9 254.2L525.4 254.1L525.3 254.0L524.8 253.9L524.9 253.4L524.5 253.6L524.2 253.3L523.2 251.5L523.5 251.8L523.9 251.8L524.4 251.5L524.8 250.9L524.8 249.3L524.9 249.1L525.2 249.6L526.1 249.9L526.2 249.7L526.7 249.5L526.1 249.5L525.5 249.2L524.9 248.6L524.9 248.4L525.3 248.3L525.6 248.5L525.6 247.3L526.0 247.2L526.4 247.5L530.2 247.4L530.3 244.1L535.3 244.2Z"},{"code":"FR","name":"France","d":"M525.3 139.7L525.5 141.4L524.5 143.3L523.5 142.8L523.7 142.5L523.2 142.3L523.3 141.9L523.0 141.9L523.2 141.5L522.9 141.3L522.8 141.2L523.1 141.0L522.8 140.8L523.5 140.2L524.4 139.8L524.8 139.9L525.0 139.1L525.2 139.2ZM520.3 127.3L519.6 127.7L518.6 127.7L518.4 127.8L518.7 128.0L517.8 128.8L517.2 129.0L517.1 129.5L516.4 129.8L516.2 130.2L516.3 130.7L515.9 130.9L516.0 131.1L516.5 130.9L516.7 130.8L516.6 130.6L517.1 130.3L518.1 130.4L518.1 131.0L518.7 131.6L518.1 131.9L518.1 132.1L519.1 133.0L518.9 133.4L517.8 133.6L517.7 133.8L518.0 134.2L518.6 134.4L518.7 134.7L518.2 135.3L518.4 135.7L519.5 136.2L520.4 136.2L520.5 136.4L520.0 136.9L520.0 137.2L517.9 138.2L517.5 138.6L516.3 139.0L514.4 138.6L514.2 138.3L513.5 138.2L513.5 138.0L512.6 138.2L511.3 137.9L510.8 137.6L510.4 137.7L508.7 138.7L508.1 139.4L508.2 140.2L508.6 140.6L507.7 140.6L507.1 140.9L505.9 140.6L505.4 140.8L504.5 140.4L504.6 140.2L503.8 140.2L503.6 140.0L502.0 139.6L501.8 139.6L501.7 140.0L499.9 140.0L499.2 139.6L498.4 139.7L498.0 139.3L496.5 138.9L496.1 139.0L496.2 138.5L495.4 138.4L495.2 138.1L496.0 137.7L496.7 135.1L497.1 134.8L496.9 134.6L496.7 134.9L497.1 132.6L497.8 133.0L498.2 133.8L498.5 134.0L497.9 132.8L496.8 132.2L496.8 132.0L497.2 132.1L496.9 130.6L495.2 130.1L494.5 129.3L494.4 129.0L494.6 128.7L494.1 128.4L494.6 128.1L495.4 128.3L494.7 128.0L493.3 128.0L493.3 127.9L493.5 127.6L492.6 127.5L492.7 127.3L492.6 127.2L492.1 127.3L489.6 126.7L488.5 126.7L488.2 126.3L487.5 126.2L488.5 125.8L487.8 125.5L488.7 125.5L487.4 125.3L487.3 125.1L487.4 124.9L487.9 124.7L490.1 124.4L491.4 124.1L492.0 124.2L492.8 124.9L493.5 124.6L494.5 124.6L494.7 124.8L494.9 124.5L495.1 124.6L496.3 124.6L495.8 124.2L495.8 123.2L495.2 122.4L495.0 121.9L496.6 121.9L496.7 122.4L497.0 122.7L499.6 122.9L501.1 122.5L500.3 122.4L500.5 121.9L503.3 121.1L504.2 120.5L504.2 119.2L504.5 118.8L506.7 118.3L506.9 118.9L507.4 119.2L508.3 119.1L508.7 119.7L509.6 119.9L509.8 120.3L510.5 120.2L511.1 120.5L511.1 121.2L512.1 121.2L512.8 120.7L512.8 121.2L513.0 121.7L514.1 121.9L514.7 122.4L515.4 122.3L516.0 122.5L516.6 122.4L517.4 122.7L518.0 123.3L518.4 123.2L518.8 123.4L519.9 123.3L520.3 123.5L521.7 123.8L521.7 124.0L520.9 124.6L520.3 125.9L520.1 127.1ZM496.9 131.7L496.8 131.9L496.3 131.3ZM620.5 283.5L620.2 283.2L620.1 282.7L620.2 282.6L620.6 282.9ZM648.8 305.0L648.2 305.1L647.6 304.8L647.3 304.3L647.5 303.9L648.4 303.9L648.9 304.5ZM337.8 212.6L337.7 212.8L337.2 212.7L337.1 212.5L337.3 212.4L337.0 212.2L336.8 211.7L337.0 211.7L337.5 212.0ZM336.5 208.2L335.9 208.2L336.1 207.4L336.9 208.1ZM335.8 208.7L335.5 208.9L335.3 208.6L335.3 207.8L335.9 208.1ZM336.7 209.0L336.5 209.0L336.7 208.7ZM354.4 244.0L354.9 243.7L355.5 242.7L355.5 241.9L356.0 240.7L355.1 239.5L354.7 237.3L355.1 236.6L355.8 236.0L356.2 235.1L358.9 236.0L360.6 237.3L360.5 237.7L360.7 237.5L361.2 237.8L361.4 238.4L361.3 238.8L361.8 238.1L362.3 239.5L361.4 240.5L360.5 241.8L359.5 243.9L358.6 244.4L358.1 244.3L357.8 244.0L357.3 244.2L356.6 243.9L355.7 244.5Z"},{"code":"PM","name":"St. Pierre and Miquelon","d":"M350.3 129.5L350.0 129.4L350.3 129.3ZM350.0 129.3L349.6 129.3L349.8 129.1L349.7 128.6L349.9 128.7Z"},{"code":"PF","name":"Fr. Polynesia","d":"M100.5 295.2L100.3 295.2L100.3 295.0L100.6 295.1ZM96.2 293.5L96.0 293.5L96.1 293.2L96.4 293.5ZM101.8 295.6L102.2 295.7L102.2 296.0L101.8 295.7L101.1 295.7L101.0 295.3L101.7 295.2ZM129.3 275.0L129.8 275.1L129.1 275.4L128.9 275.2ZM129.2 275.6L129.0 275.8L129.0 275.6ZM130.3 277.1L130.2 276.9L130.3 277.0ZM126.5 273.0L126.1 273.0L126.0 272.7L126.5 272.7ZM126.5 274.3L126.3 274.1L126.5 274.0ZM124.5 296.0L124.5 295.8L125.0 295.6L124.6 295.8ZM127.9 273.0L127.7 273.1L127.7 272.9L128.0 272.9Z"},{"code":"NC","name":"New Caledonia","d":"M937.9 302.2L938.5 302.3L940.5 303.5L941.8 304.8L945.2 306.9L945.3 307.5L944.7 307.7L943.9 307.4L943.1 306.9L942.9 306.6L940.9 305.6L939.8 304.9L937.8 302.8L937.4 302.0ZM946.8 308.3L946.5 308.4L946.5 308.1ZM948.0 305.2L948.4 305.3L948.3 305.7L947.7 305.6L947.5 305.1L948.0 305.0ZM944.1 303.4L944.0 303.4L944.3 302.6L944.5 302.7ZM946.4 304.5L945.5 304.1L945.4 303.9L945.8 303.6L945.5 303.4L945.9 303.3L946.1 303.4L946.1 303.9L946.5 304.3Z"},{"code":"TF","name":"French Southern and Antarctic Lands","d":"M684.5 376.6L685.6 376.2L685.7 376.6L685.2 376.6L685.1 376.8L685.4 377.0L686.1 377.0L687.5 376.5L688.0 376.5L688.1 376.8L687.7 377.4L687.1 377.2L686.4 377.2L686.0 377.4L686.6 377.8L687.3 377.7L687.5 377.8L687.0 378.1L684.4 377.7L684.2 378.0L683.7 378.1L683.4 378.0L683.7 377.5L683.5 376.9L683.7 376.7L683.4 376.5L683.6 375.9L684.2 375.4L684.4 376.0L684.1 376.4ZM684.8 376.5L684.6 376.5L684.4 376.0L685.0 376.0L685.1 376.2ZM638.2 369.7L637.8 369.5L638.0 369.4Z"},{"code":"AX","name":"Aland","d":"M553.3 94.4L554.0 94.6L553.9 94.8L553.4 94.9L553.4 95.1L552.7 95.1L552.5 94.6L552.9 94.8L552.9 94.3ZM552.4 94.9L552.2 95.0L552.1 94.9L552.3 94.7Z"},{"code":"FI","name":"Finland","d":"M564.4 80.4L563.8 79.5L563.2 79.2L563.2 78.6L563.6 78.4L564.0 77.8L563.0 77.0L563.0 76.7L563.4 76.4L563.3 76.2L562.5 76.1L562.8 75.7L562.7 75.0L563.0 74.8L561.8 74.4L561.6 74.0L560.9 73.8L558.7 73.4L555.0 72.0L556.2 72.0L556.3 71.9L556.2 71.6L557.6 71.4L559.5 72.5L559.8 72.9L562.2 73.0L563.2 72.9L563.6 72.6L566.5 73.2L566.9 73.1L567.3 72.6L568.7 72.2L568.7 71.4L569.4 70.5L570.7 69.8L572.3 69.8L574.4 69.4L575.8 70.0L577.7 70.4L578.2 70.9L576.9 71.7L576.9 71.8L577.2 72.1L575.8 72.4L576.7 72.6L575.9 73.5L576.5 74.2L578.3 74.6L580.0 75.6L579.8 75.9L578.0 77.0L577.5 77.6L579.7 79.6L580.2 80.4L580.3 80.7L579.2 80.8L579.5 81.0L579.0 81.8L579.5 81.9L579.5 82.1L578.9 82.5L579.4 82.9L580.3 83.1L580.3 83.4L580.0 83.7L580.3 84.1L581.3 84.4L581.4 84.8L580.6 85.5L580.0 85.7L583.1 87.1L584.1 87.9L583.2 88.9L578.0 92.0L574.1 94.0L573.2 94.1L572.5 93.9L570.8 94.3L570.9 93.7L570.3 94.2L569.2 94.1L569.4 94.5L568.7 94.6L568.4 94.5L565.6 95.0L565.2 95.3L562.6 95.4L561.8 95.7L561.2 95.8L561.9 95.3L561.0 94.8L560.8 95.1L559.9 95.3L559.8 94.9L560.2 94.7L560.0 94.6L560.2 94.4L558.3 94.0L558.1 93.8L557.6 94.0L557.2 93.8L557.0 92.8L557.4 92.0L557.4 91.5L557.5 91.5L557.3 91.3L557.6 91.2L557.0 90.4L556.7 90.2L556.9 89.5L556.4 89.1L556.3 88.6L556.4 88.3L557.2 87.7L557.3 87.5L557.7 87.5L557.5 87.1L559.5 86.8L559.3 86.5L559.6 86.5L559.5 86.3L559.7 86.3L560.1 85.9L562.9 84.9L564.7 83.7L565.5 83.0L566.5 82.7L567.4 82.8L567.3 82.6L567.7 82.4L567.3 82.1L567.6 81.2L565.8 80.7L565.6 80.5L565.7 80.2L565.1 80.4ZM558.7 94.5L558.2 94.3L558.2 94.1ZM556.6 87.0L557.1 87.0L556.7 87.2L556.2 86.9ZM559.1 94.4L559.8 94.6L559.5 94.6L559.6 94.9L558.9 94.6ZM557.2 94.0L556.8 94.1L556.6 93.8L556.7 93.7ZM558.2 95.0L557.9 95.0L558.0 94.8L558.3 94.8ZM557.7 95.1L557.3 95.0L557.7 94.9ZM566.3 82.5L565.5 82.5L565.5 82.3L566.6 82.3Z"},{"code":"FJ","name":"Fiji","d":"M980.0 291.7L978.8 292.9L978.8 293.2L979.8 292.6L979.8 293.2L978.5 293.3L977.9 293.1L977.4 293.6L976.6 293.8L976.3 293.3L976.0 293.3L976.2 292.8L976.8 292.9L977.2 292.5L978.3 292.2L978.8 291.9ZM975.4 294.8L976.2 295.5L976.4 296.6L974.5 297.1L972.9 296.6L972.7 296.0L973.1 295.7L973.1 295.5L973.3 295.2L974.2 294.8L975.2 294.6ZM20.1 293.6L20.0 293.3L20.4 293.0L20.5 293.2ZM980.0 293.7L979.7 293.7L980.0 293.3ZM976.0 298.9L975.6 299.1L975.4 299.0L975.1 299.3L974.6 299.3L975.6 298.8ZM24.7 296.3L24.4 296.2L24.6 296.1ZM22.8 294.5L22.7 294.6L22.7 294.2L22.9 294.4ZM972.6 294.2L972.5 294.2L972.6 294.0L972.8 293.9ZM978.5 294.8L978.3 294.5L978.5 294.5ZM978.3 296.7L978.0 296.5L978.2 296.3ZM976.9 295.7L976.7 295.6L976.8 295.4ZM20.2 292.5L20.0 292.6L20.2 292.4Z"},{"code":"ET","name":"Ethiopia","d":"M594.0 235.8L593.3 234.9L592.6 232.8L590.8 231.4L590.4 230.6L589.8 230.2L588.2 229.8L588.0 229.5L588.7 228.3L590.5 228.2L590.9 227.9L590.9 225.5L591.5 223.7L591.4 222.9L591.8 222.2L592.2 222.0L592.7 222.3L593.2 222.0L593.2 220.9L593.6 219.5L595.1 217.5L596.3 217.2L596.4 216.2L597.0 214.9L597.4 213.2L598.2 213.1L598.7 213.2L599.4 212.7L600.2 213.5L601.0 211.7L601.9 212.2L602.5 212.8L603.5 212.7L604.2 212.3L604.5 212.7L605.4 212.5L606.4 212.8L607.0 212.7L608.9 213.6L610.3 215.2L611.4 216.0L611.9 216.8L612.4 217.1L613.0 217.9L611.4 219.9L611.5 221.7L611.9 221.8L613.5 221.4L614.5 221.6L613.8 222.7L614.2 223.7L615.2 224.5L616.0 225.8L616.3 225.9L617.3 226.8L625.3 229.4L627.9 229.4L623.8 233.3L619.8 237.3L617.3 237.2L616.2 237.5L615.0 238.0L614.3 238.9L612.1 239.3L611.7 239.7L609.7 239.8L608.7 239.0L606.2 240.1L605.3 241.1L601.6 240.6L598.4 238.6L596.1 238.5L595.4 237.6L595.5 236.7L595.3 236.2L594.6 236.0L594.2 236.2Z"},{"code":"EE","name":"Estonia","d":"M572.9 101.7L571.9 101.5L570.6 101.7L569.3 100.9L567.4 100.4L567.4 100.5L567.0 100.3L564.9 100.8L565.4 99.6L564.9 99.5L564.3 99.8L563.4 99.6L562.7 98.8L563.1 98.5L562.7 98.5L562.5 98.1L562.7 97.9L562.7 97.4L564.2 97.2L564.1 97.0L565.0 96.7L567.9 96.6L568.1 96.5L568.0 96.3L571.0 96.5L571.9 96.7L574.4 96.8L574.7 96.7L575.1 96.9L574.4 97.2L574.0 97.8L573.2 98.5L573.4 99.4L573.3 99.9L574.1 100.8L573.4 101.0ZM560.3 98.9L561.2 98.9L562.2 99.3L561.7 99.4L560.6 99.9L559.7 99.9L559.1 100.6L558.7 100.7L558.6 100.5L559.2 100.1L558.4 99.8L558.3 99.7L558.6 99.5L558.3 99.2L559.4 99.2L559.5 99.0ZM561.1 98.4L560.7 98.4L560.1 98.7L559.8 98.3L558.8 98.1L559.9 98.0L560.4 97.7L561.1 97.9L561.4 98.3ZM562.2 99.1L561.5 98.9L561.8 98.7L562.2 98.8Z"},{"code":"ER","name":"Eritrea","d":"M597.4 213.2L597.1 211.0L598.4 208.0L598.4 207.1L598.7 206.0L599.8 206.0L600.1 205.3L602.0 204.7L603.0 203.6L604.1 206.0L604.8 209.0L606.1 211.0L606.3 210.1L606.8 210.5L607.2 211.3L608.1 211.5L608.8 212.0L609.8 212.3L611.1 214.0L612.7 215.0L613.1 215.9L613.4 215.9L614.1 216.8L614.6 217.0L614.7 216.7L615.0 217.2L614.3 217.5L613.9 218.1L613.3 217.7L613.0 217.9L612.4 217.1L611.9 216.8L611.4 216.0L610.3 215.2L608.9 213.6L607.0 212.7L606.4 212.8L605.4 212.5L604.5 212.7L604.1 212.3L603.5 212.7L602.5 212.8L601.9 212.2L601.0 211.7L600.2 213.5L599.4 212.7L598.7 213.2L598.2 213.1ZM606.9 208.5L607.0 208.8L606.7 208.6ZM607.0 209.5L607.2 209.7L607.3 209.5L607.7 209.8L606.6 209.8L606.5 209.5L606.9 209.6L606.5 209.4L606.7 209.2L606.6 209.0L606.9 209.2Z"},{"code":"GQ","name":"Equatorial Guinea","d":"M523.3 240.3L523.8 240.3L523.9 240.6L523.2 241.7L522.6 241.6L522.6 241.1L522.9 241.0ZM530.2 244.4L530.2 247.4L526.4 247.5L526.0 247.2L525.6 247.3L525.0 247.1L526.2 245.0L526.1 244.1L526.6 244.4Z"},{"code":"SV","name":"El Salvador","d":"M261.7 212.8L262.3 213.0L263.4 213.8L264.0 214.0L264.0 214.3L264.9 213.9L265.4 214.2L266.0 214.3L265.9 215.1L266.0 215.2L265.8 215.5L265.8 215.8L265.5 216.0L264.9 216.1L263.5 215.8L264.0 216.0L261.9 215.3L260.5 215.0L259.7 214.6L259.9 214.2L261.2 213.3L261.1 212.9Z"},{"code":"EG","name":"Egypt","d":"M598.3 193.3L583.8 193.3L584.0 192.9L583.7 192.8L583.2 193.3L566.6 193.3L566.6 174.8L565.9 172.1L566.6 170.9L566.3 169.2L567.1 168.4L567.3 168.7L567.7 168.8L569.0 168.5L572.7 169.1L573.4 169.5L576.0 170.0L577.5 170.5L578.5 170.3L579.8 169.5L580.6 169.4L581.1 168.9L582.5 168.6L581.5 169.0L582.7 168.9L582.9 168.5L584.1 168.9L585.0 168.7L585.7 169.2L585.0 168.8L584.7 169.3L585.4 169.5L585.6 169.8L586.1 169.6L585.9 169.3L586.9 169.9L588.3 169.7L588.5 169.9L589.8 169.8L591.2 169.3L593.1 174.0L592.6 174.5L591.7 177.8L591.3 178.4L590.0 177.7L588.7 176.4L588.3 175.3L587.3 173.9L586.8 172.7L586.6 172.9L586.3 173.6L586.9 174.4L587.0 175.3L587.7 176.4L589.5 178.1L589.5 178.8L590.3 179.9L590.6 181.3L592.2 183.8L593.9 186.9L595.4 188.3L594.8 188.3L594.7 188.7L594.7 189.6L595.2 190.8L595.8 191.4L596.6 191.7Z"},{"code":"EC","name":"Ecuador","d":"M299.2 250.3L298.3 250.3L299.3 251.5L299.3 252.5L298.9 252.4L298.5 253.9L297.1 255.5L295.5 256.6L292.4 257.7L291.5 258.6L291.6 258.9L291.1 258.8L290.9 259.7L290.2 261.2L290.2 261.8L289.6 262.2L289.5 262.5L289.2 262.8L288.5 262.7L288.0 261.7L287.6 261.5L287.2 261.5L286.3 261.1L285.6 261.5L285.4 261.4L285.7 260.8L285.4 260.7L285.4 260.3L285.9 260.3L286.2 260.0L285.8 258.7L286.8 258.1L287.4 256.6L287.1 255.3L286.9 256.6L286.6 256.6L286.6 256.1L285.9 257.0L284.2 255.8L284.1 255.6L284.6 255.4L284.6 255.0L284.4 254.2L284.5 253.6L284.3 252.8L284.4 252.5L285.2 252.2L285.5 251.5L285.9 251.6L285.6 251.5L285.4 250.9L286.5 249.6L286.4 248.0L286.6 247.8L289.6 246.9L289.8 246.7L289.7 246.2L291.5 247.5L292.8 247.8L292.9 248.1L293.4 248.4L293.6 249.0L296.0 249.4L296.3 249.0L296.6 248.9L297.9 249.8ZM286.3 257.7L285.9 257.7L286.1 257.1L286.5 256.9L286.9 257.0L286.4 257.3ZM289.6 246.8L289.4 246.7L289.6 246.5ZM259.1 252.0L258.6 251.7L258.6 251.5L259.3 251.2L259.5 251.4L259.5 251.7ZM261.5 252.3L261.2 252.5L261.0 252.3L261.9 251.8ZM256.2 251.2L255.7 251.1L255.6 250.7L256.1 250.7L256.3 250.8ZM258.9 253.5L258.6 253.3L258.7 253.1L259.0 253.3ZM256.6 249.9L256.9 250.6L257.4 251.1L257.4 251.5L257.9 251.9L257.6 252.4L257.0 252.6L256.2 252.6L256.0 252.2L257.0 251.4L256.3 250.7L256.2 250.1L255.7 250.0L256.4 249.7ZM258.5 250.9L257.7 250.7L257.9 250.4L258.5 250.7Z"},{"code":"DO","name":"Dominican Republic","d":"M308.6 203.5L308.6 202.7L308.0 202.1L308.4 202.0L308.7 201.7L308.5 201.1L308.9 200.6L308.7 200.3L308.8 199.8L308.6 199.2L309.2 198.7L310.0 198.8L310.8 198.7L312.8 199.4L313.4 199.3L314.0 200.3L315.1 200.2L315.4 200.3L315.1 200.5L314.4 200.5L314.3 200.7L316.8 201.3L317.8 202.0L317.5 202.5L316.8 203.0L316.2 202.5L315.3 202.5L313.9 202.5L312.8 203.0L312.1 203.0L311.6 202.7L310.6 202.9L309.5 204.5L309.0 204.2Z"},{"code":"DM","name":"Dominica","d":"M336.6 210.7L336.3 210.7L336.1 209.7L336.6 210.0Z"},{"code":"DJ","name":"Djibouti","d":"M615.3 220.4L614.5 221.6L613.5 221.4L611.9 221.8L611.5 221.7L611.4 219.9L613.2 217.7L613.9 218.1L614.3 217.5L615.0 217.2L615.6 218.1L615.7 218.8L614.8 219.5L614.1 219.7L613.7 220.2L613.4 220.2L613.6 220.4L614.8 220.1Z"},{"code":"GL","name":"Greenland","d":"M420.1 34.6L431.2 35.4L414.7 35.8L414.6 36.1L420.1 35.8L428.0 35.9L433.0 35.6L434.7 36.4L439.9 36.6L442.2 36.9L442.6 37.1L442.4 37.2L438.4 37.8L421.1 38.2L420.3 38.5L420.5 38.7L421.2 38.8L425.8 38.5L432.9 38.6L434.4 38.9L435.2 39.4L437.3 39.2L438.4 38.6L443.1 38.4L443.7 38.8L443.6 39.4L443.4 39.6L442.1 40.3L438.5 41.4L438.1 41.6L438.1 41.7L438.4 41.8L439.1 41.4L444.3 40.5L447.7 39.6L448.7 39.6L448.9 39.9L453.5 40.2L457.0 39.2L458.8 39.0L462.0 39.1L466.8 39.4L469.5 40.0L465.0 41.0L461.5 41.2L462.1 41.5L461.3 41.8L455.3 42.3L457.5 42.7L456.0 43.1L451.8 43.3L448.2 43.1L446.3 43.7L446.2 44.1L446.5 44.4L448.4 44.5L448.6 44.6L448.2 45.5L448.9 45.5L449.4 45.9L447.4 46.2L446.5 46.8L445.0 46.9L443.6 47.2L444.1 47.5L442.0 49.5L442.1 49.7L442.5 49.8L443.0 49.7L444.4 49.2L448.0 49.7L448.5 49.9L448.1 50.1L446.2 49.7L444.9 49.9L445.4 50.4L448.5 50.9L450.8 50.8L451.2 51.2L451.1 51.7L450.4 52.1L445.4 51.7L444.2 51.8L442.4 52.3L440.4 52.0L439.7 52.3L441.7 52.6L442.0 53.1L442.7 53.4L444.3 53.3L446.4 53.5L447.0 53.8L446.8 54.1L448.0 54.7L448.3 55.4L448.3 55.9L447.9 56.2L447.2 56.3L446.1 55.9L445.4 55.9L444.3 56.3L442.3 56.6L440.7 56.4L442.1 56.8L444.0 56.5L444.6 56.9L444.5 57.2L443.9 57.6L444.4 57.6L445.0 57.4L445.6 56.7L446.7 56.7L447.9 57.6L448.6 57.8L448.7 58.0L448.6 58.4L447.6 58.6L446.0 58.5L446.1 58.7L443.7 59.0L441.5 58.6L442.0 58.0L441.4 57.8L441.5 58.1L441.4 58.2L440.4 58.5L440.8 58.7L440.4 59.1L441.4 59.3L445.7 59.6L445.3 60.6L445.0 60.6L442.5 60.7L440.4 61.1L438.0 60.8L436.6 60.4L435.6 59.9L434.2 60.3L431.9 59.6L433.9 60.5L430.5 61.2L427.3 60.7L429.2 61.2L428.7 61.4L426.5 61.5L427.1 61.6L427.5 61.5L432.3 61.1L433.2 60.8L435.6 60.8L441.2 62.0L441.3 62.8L441.1 63.4L440.6 63.5L440.7 63.8L440.6 64.1L435.8 63.1L435.0 62.6L434.3 61.7L428.9 62.6L429.6 62.7L433.8 62.1L434.3 62.9L434.1 63.1L432.8 63.4L433.0 63.5L434.5 63.3L440.0 64.6L440.3 65.0L441.4 65.1L440.0 65.7L440.1 66.0L440.2 66.3L440.5 65.9L441.4 65.7L442.0 65.7L442.2 66.4L442.2 67.3L442.6 68.2L441.5 68.4L440.3 68.4L440.2 67.3L439.9 67.5L439.7 68.3L439.5 68.4L437.8 68.4L436.1 67.9L435.3 66.9L434.5 66.4L431.0 65.5L427.8 65.4L427.6 65.4L427.7 65.6L431.1 65.7L431.5 66.0L431.6 66.3L431.4 66.5L428.8 67.1L424.3 67.0L425.4 67.2L425.1 67.8L422.5 68.4L423.9 68.3L425.3 68.5L429.0 68.4L429.3 68.5L429.1 68.6L426.5 69.2L426.3 69.5L427.0 69.6L427.9 69.0L431.9 68.6L436.9 69.2L440.6 69.2L440.8 69.3L440.6 69.5L438.6 69.8L438.4 69.9L438.5 70.1L436.4 70.2L436.8 70.5L436.7 70.6L435.2 70.6L435.4 70.9L435.2 71.0L432.8 71.5L433.1 71.7L431.9 72.0L431.5 72.4L429.4 73.0L422.0 73.9L420.4 73.9L419.5 74.2L418.1 74.1L418.4 74.4L417.4 74.6L416.2 74.4L413.8 73.6L414.2 74.0L413.7 74.2L414.3 74.5L414.2 74.7L411.7 75.6L410.7 76.3L410.6 76.6L409.1 78.0L408.6 78.3L408.2 78.2L407.6 78.7L406.2 79.2L405.6 79.2L404.4 78.7L405.0 79.5L403.0 80.3L403.0 80.0L402.6 79.8L402.2 80.4L401.5 80.4L401.2 80.2L400.5 80.4L400.2 80.8L399.3 80.9L398.8 80.8L398.7 80.6L399.2 80.2L399.2 79.9L400.6 79.1L398.2 78.9L399.3 79.2L398.7 79.5L398.3 80.1L397.3 79.8L398.1 80.3L398.1 80.6L397.0 80.8L392.9 81.0L394.5 81.6L394.3 81.7L392.7 82.3L391.6 82.2L390.4 82.2L390.4 82.4L390.8 82.8L391.6 82.7L392.8 83.8L392.1 84.1L391.5 84.2L391.5 84.3L391.2 84.5L389.1 84.3L390.6 84.7L391.7 84.7L391.6 85.2L391.9 85.7L391.3 86.0L391.3 86.2L390.5 86.3L390.5 86.5L390.3 86.7L390.4 86.9L389.6 87.4L388.4 87.4L387.5 87.1L387.7 87.3L389.0 87.7L388.2 88.3L385.5 88.3L387.6 88.7L387.1 89.8L387.6 90.1L387.7 90.5L386.4 90.9L387.1 91.0L387.1 91.2L386.3 92.6L386.1 93.4L385.2 94.0L382.9 93.8L384.8 94.3L385.0 95.2L384.5 95.5L382.8 95.3L383.6 95.7L382.9 95.8L382.4 95.8L382.5 95.5L381.6 95.5L381.5 95.3L382.0 94.9L382.2 94.7L382.1 94.6L381.0 95.3L379.0 94.8L379.0 94.4L380.1 94.2L380.6 93.6L379.0 94.2L377.2 93.7L377.0 93.3L377.7 92.5L377.7 92.2L377.3 92.5L375.8 92.9L375.0 93.2L372.5 93.2L372.7 93.5L372.5 93.5L371.5 93.4L371.4 93.3L371.5 93.1L372.6 92.8L371.0 92.7L370.9 92.3L369.5 92.0L369.2 91.4L368.6 91.2L368.8 91.0L368.3 90.5L369.8 90.0L369.0 89.9L368.4 90.2L367.7 90.2L367.6 89.8L367.9 89.6L365.8 89.0L366.0 88.7L365.9 88.3L367.2 87.5L365.6 88.1L362.7 85.9L362.6 85.6L362.8 85.3L362.5 85.0L366.0 84.5L365.4 84.5L365.5 84.2L362.6 84.8L362.1 84.5L363.4 83.6L364.4 83.6L364.4 83.4L364.8 83.3L365.7 83.3L366.2 83.8L366.6 83.9L366.3 83.2L365.3 83.0L364.1 81.9L364.7 83.0L363.4 83.4L363.6 83.0L363.3 83.1L362.0 84.3L361.5 84.5L361.1 84.0L361.1 83.3L360.6 82.0L360.1 81.9L359.9 81.6L362.3 80.6L363.8 80.4L362.1 80.6L360.4 81.3L359.9 81.3L359.3 80.9L358.1 80.9L358.0 80.5L358.4 79.9L357.6 79.7L361.2 78.6L363.4 77.6L358.6 79.3L357.0 79.5L357.0 78.8L357.6 78.2L358.6 77.7L360.3 77.6L356.8 77.3L356.3 76.9L356.5 76.2L360.0 75.3L365.0 75.9L363.5 75.5L364.3 75.3L364.1 75.2L362.0 75.4L360.4 75.1L358.7 75.3L357.5 75.8L356.7 75.9L357.1 75.1L357.7 74.8L358.3 74.2L362.4 74.6L363.4 73.9L363.4 73.6L362.8 73.7L362.3 74.0L360.8 74.1L359.3 73.9L357.6 73.9L358.6 73.1L359.7 72.9L362.3 73.3L363.6 73.2L364.5 72.7L363.3 72.8L363.8 71.8L365.9 71.7L365.2 71.5L363.8 71.6L364.3 71.1L364.5 70.4L365.7 70.1L365.3 69.7L365.8 69.5L363.7 69.4L362.7 69.6L360.7 69.4L358.6 68.8L356.0 68.5L354.6 67.8L355.6 67.4L359.2 67.6L362.6 68.4L364.1 68.6L364.8 68.5L363.1 68.0L363.3 67.4L361.9 67.0L363.9 67.0L363.0 66.7L358.6 66.5L358.4 66.2L359.0 65.8L361.9 65.2L360.8 65.4L359.6 65.2L358.2 65.6L357.5 65.5L357.4 65.3L358.3 64.9L357.8 64.9L357.5 64.4L356.8 64.0L356.5 63.6L356.9 63.5L356.2 63.6L357.4 64.7L356.6 65.2L355.9 65.3L356.2 65.6L356.1 65.8L354.2 66.0L352.4 65.9L351.7 65.6L351.5 65.2L352.5 64.1L353.8 63.5L353.6 63.4L352.5 63.9L351.8 63.9L351.6 63.8L351.6 63.6L352.5 63.5L351.7 63.2L353.5 62.9L354.0 62.6L354.0 62.2L353.1 61.8L352.6 62.0L351.6 61.8L351.5 61.5L352.4 61.3L352.6 61.0L352.1 60.6L351.4 60.8L351.0 60.5L350.4 60.4L350.8 59.9L351.1 59.9L350.1 58.9L349.4 58.8L347.4 58.9L348.8 58.7L349.0 58.5L348.8 58.1L350.0 57.9L348.3 57.5L347.5 56.9L345.8 56.6L344.7 55.9L343.8 55.8L344.7 55.4L344.0 54.9L336.8 53.7L332.7 53.4L331.2 53.2L329.8 53.5L328.5 53.3L325.7 53.8L324.3 53.5L322.8 53.7L321.4 53.5L321.1 53.6L321.2 53.7L322.2 54.1L321.8 54.2L317.8 53.9L314.7 53.1L316.4 52.6L318.4 52.4L314.2 52.2L313.6 52.0L314.1 51.5L311.7 52.0L310.3 51.3L311.7 51.0L316.1 51.0L317.1 50.6L318.3 50.5L321.5 50.6L323.0 50.8L322.8 50.5L323.3 50.2L323.2 50.1L321.8 49.7L319.5 50.2L317.0 50.0L315.1 50.3L311.9 49.7L313.0 49.3L309.9 49.4L307.6 49.0L305.8 48.4L306.4 48.2L306.1 48.0L306.7 47.7L308.9 47.3L310.9 47.3L316.0 46.7L316.2 46.7L315.9 46.5L317.7 46.3L324.5 45.9L325.9 45.2L327.2 43.8L328.9 43.5L328.2 43.4L324.5 43.7L321.8 43.6L320.8 43.2L321.3 42.7L328.0 41.2L330.1 41.1L331.9 41.5L331.4 41.0L332.0 40.7L336.2 40.9L336.9 40.5L337.1 40.2L336.7 39.4L336.8 39.3L338.8 38.8L341.9 38.9L349.0 40.3L342.0 38.6L346.1 38.2L351.9 38.0L354.5 37.7L356.0 37.9L356.9 38.2L357.1 38.5L357.2 39.5L358.6 39.0L358.9 38.5L358.4 38.3L358.4 38.0L358.6 37.8L359.3 37.8L364.3 38.9L367.9 38.8L365.6 38.3L364.2 37.6L364.0 37.4L366.6 37.4L369.7 37.6L380.7 39.2L381.2 39.0L381.0 38.4L381.2 38.0L382.0 37.7L381.8 37.4L378.5 36.7L386.3 36.7L388.3 36.9L389.7 36.7L380.6 36.3L377.0 36.4L376.1 36.2L376.9 35.9L378.9 36.0L385.3 35.4L389.9 35.8L392.4 35.2L396.2 35.6L398.3 36.0L398.8 35.6L397.2 35.4L396.7 35.1L399.4 34.8L401.9 34.8L402.4 34.7L409.8 34.7L412.0 34.5ZM359.4 69.7L361.2 70.1L361.6 70.6L361.0 70.9L357.1 71.5L355.5 71.1L356.9 70.9L356.5 70.7L354.0 70.6L353.5 70.3L353.9 69.7L355.1 69.7L353.9 69.4L353.8 69.2L354.1 68.9L355.0 68.7L357.9 69.0ZM364.0 70.7L363.4 70.7L363.1 69.9L363.7 69.8L364.9 69.9L364.2 70.2ZM357.2 66.9L356.1 66.6L357.1 66.2L357.5 66.6ZM353.3 62.4L351.8 62.9L350.1 62.5L352.8 62.2ZM308.9 50.7L306.7 50.5L306.8 50.4L308.0 50.3L309.5 50.5ZM380.4 38.4L375.3 37.7L373.7 37.1L373.9 36.9L376.3 36.8L380.2 37.4L380.7 37.6ZM432.2 67.2L432.3 67.4L432.1 67.5L432.4 67.8L432.3 67.9L430.1 68.4L429.1 68.1L425.2 68.3L425.5 68.0L426.1 67.7L426.1 67.2L426.4 67.2L429.0 67.3L431.1 66.9ZM450.2 39.0L449.2 39.1L447.7 38.6L447.7 38.4L448.5 38.3ZM453.0 44.2L451.9 44.5L450.2 44.5L449.2 44.4L449.0 44.2L449.3 43.9L452.0 43.6L453.4 43.7L453.6 43.9ZM449.3 49.0L449.0 49.1L448.5 48.5L448.5 48.0L449.5 47.8L449.5 48.4L449.6 48.6ZM450.4 54.0L450.1 54.0L449.1 53.0L449.2 52.3L450.0 52.4ZM452.0 55.6L452.3 56.1L453.3 56.3L453.6 56.6L450.2 56.7L449.6 56.5L449.7 55.8L450.3 55.7L450.8 55.8ZM452.1 49.9L451.6 49.9L451.4 49.8L451.5 49.7L452.3 49.3L452.8 49.3L453.0 49.5L452.7 49.7ZM401.3 81.1L400.8 81.1L400.7 80.7L401.2 80.6L401.5 80.7ZM376.6 93.3L376.3 93.6L375.2 93.3L376.8 92.9ZM362.2 67.4L360.9 67.2L361.4 67.0L362.3 67.3Z"},{"code":"FO","name":"Faroe Islands","d":"M482.3 90.7L482.2 90.8L481.6 90.4ZM482.1 91.6L481.6 91.4L481.5 91.1L482.0 91.3ZM480.8 89.8L481.2 90.0L480.9 90.1L480.2 89.8ZM482.3 89.6L482.3 89.9L481.8 89.9L482.1 90.3L481.3 89.9L480.9 89.4L481.4 89.4ZM482.9 89.5L482.8 89.7L482.5 89.6L482.5 89.3Z"},{"code":"DK","name":"Denmark","d":"M533.5 106.2L533.5 106.5L532.9 106.7L532.6 107.0L533.0 107.2L533.1 107.5L532.2 107.7L532.1 108.7L531.6 108.8L531.1 107.7L530.1 107.7L529.8 107.4L529.7 106.7L529.3 106.4L530.2 106.3L530.6 105.8L531.0 105.8L531.2 105.9L531.2 106.3L531.5 106.4L531.8 105.9L531.6 105.7L532.6 105.3L533.5 105.5L533.4 105.9ZM526.0 108.7L524.7 108.7L523.1 108.5L522.9 107.9L523.1 107.8L523.0 107.1L521.7 106.7L521.9 105.7L521.7 105.3L521.8 104.1L523.1 104.4L523.7 103.7L524.2 103.6L524.5 103.8L524.7 103.0L524.0 103.0L523.4 103.8L522.6 103.9L522.0 103.7L522.5 103.1L523.0 102.8L525.2 102.6L526.6 101.6L528.3 101.2L527.9 101.6L528.1 101.9L528.1 102.4L527.5 103.1L527.4 104.0L528.0 104.3L528.9 104.3L529.1 104.5L528.7 105.0L528.1 105.1L527.8 104.9L527.5 105.1L527.2 106.0L526.4 106.0L526.7 106.3L525.6 107.0L525.8 107.5L525.2 108.1L526.0 108.3ZM528.4 106.7L528.9 107.4L528.8 107.9L528.3 108.1L526.6 107.8L526.3 107.3L526.3 106.9ZM530.3 108.5L531.3 108.7L531.4 109.0L530.6 109.2L529.4 108.8L529.5 108.4ZM528.6 108.9L528.3 108.6L529.2 107.8ZM533.5 108.3L532.3 108.4L532.7 108.1ZM533.8 106.7L533.5 106.8L533.4 106.6L533.7 106.5ZM526.8 108.5L526.1 108.5L526.1 108.1L526.7 108.3ZM528.3 106.2L528.1 106.2L528.1 105.7L528.4 106.0ZM529.5 102.4L529.0 102.4L529.6 102.2L529.8 102.2ZM540.2 108.2L539.2 108.0L539.2 107.6L539.4 107.5L540.4 107.8Z"},{"code":"CZ","name":"Czechia","d":"M550.2 122.4L549.6 122.4L548.4 123.0L548.2 123.5L547.4 124.0L545.7 124.1L545.2 124.7L545.0 124.5L544.1 124.2L542.8 124.3L542.2 124.0L540.0 123.7L539.8 124.3L539.4 124.3L539.2 124.7L537.8 124.8L537.5 124.7L536.1 123.8L535.8 123.8L534.4 122.8L533.8 122.6L533.0 121.8L533.4 121.4L532.6 120.9L532.2 120.3L532.7 120.6L533.5 120.1L534.5 120.1L536.2 119.3L538.3 118.8L538.1 118.5L538.8 118.5L539.0 118.9L539.3 119.0L540.0 118.8L540.0 118.5L540.7 118.6L540.9 119.0L542.7 119.5L543.6 119.5L543.8 119.6L543.7 119.8L543.2 120.0L544.4 120.8L545.3 120.5L545.0 120.0L546.4 120.5L547.2 120.3L547.3 120.5L546.9 120.7L547.0 120.8L547.6 121.2L548.1 121.0L549.5 121.4L549.6 121.7L550.2 122.1Z"},{"code":"CY","name":"Cyprus","d":"M587.2 159.3L587.8 159.6L589.0 159.4L589.3 159.8L590.3 159.5L590.8 159.8L589.9 159.9L589.1 160.4L588.3 160.6L587.8 160.9L587.6 160.7L586.5 160.5L586.2 159.9L586.1 159.6L586.4 159.6Z"},{"code":"CU","name":"Cuba","d":"M281.8 190.3L283.3 190.3L283.6 190.6L284.9 190.4L285.7 190.9L287.1 191.0L287.1 191.2L288.6 192.2L290.2 192.3L293.0 193.8L293.3 193.8L293.1 193.6L293.3 193.6L294.3 194.2L293.7 194.3L294.0 194.6L294.4 194.3L295.1 194.8L295.0 195.0L295.4 194.9L297.1 195.5L298.1 195.6L298.4 195.9L298.2 196.1L298.4 196.3L298.0 196.4L298.1 196.6L300.3 196.8L301.3 197.5L302.2 197.7L302.3 198.0L302.0 198.2L301.0 198.3L299.7 198.7L299.6 198.4L299.2 198.7L296.9 198.5L292.8 198.8L293.2 198.2L294.4 197.4L294.1 196.8L291.7 196.5L290.7 195.7L290.5 194.8L290.1 194.3L288.4 194.4L286.0 193.6L285.4 193.0L285.3 193.1L283.9 193.1L283.5 192.6L283.2 193.0L281.7 192.7L281.1 192.3L282.1 192.0L282.1 191.8L281.8 191.6L279.4 191.5L277.7 192.7L276.3 192.9L275.9 193.4L274.7 193.9L274.7 193.5L273.8 193.7L273.7 193.6L275.1 193.1L275.0 192.3L275.9 191.6L278.0 190.8L281.1 190.2ZM292.9 193.4L292.8 193.5L292.2 193.1L293.0 193.1ZM291.9 192.6L291.3 192.2L291.6 192.2ZM290.3 191.9L291.1 191.9L291.2 192.1L290.5 192.1L290.2 192.0ZM292.3 193.0L291.9 192.8L292.0 192.5ZM279.8 194.4L278.8 194.7L278.2 194.3L278.7 194.3L278.4 193.8L278.7 193.4L279.4 193.6Z"},{"code":"HR","name":"Croatia","d":"M536.2 132.7L537.0 132.9L537.3 132.7L538.3 132.8L538.9 132.3L539.4 132.8L540.9 132.8L540.8 132.5L540.9 132.3L540.7 132.1L541.7 131.8L541.6 131.0L542.8 130.5L543.3 130.5L543.3 130.2L543.5 130.0L544.7 130.3L546.2 131.4L547.5 132.0L549.0 132.1L549.8 131.7L550.4 131.6L550.2 131.8L550.5 132.3L550.4 132.5L550.8 132.7L550.7 133.0L551.7 133.5L551.0 133.5L550.8 133.6L550.9 134.2L550.5 134.3L550.1 134.2L549.8 133.8L548.0 133.6L547.5 133.8L547.1 133.6L545.7 133.6L545.1 133.3L544.8 133.5L544.1 133.4L543.4 134.0L542.7 133.5L542.1 133.5L542.0 134.6L542.9 135.2L543.5 136.3L545.6 137.8L546.1 138.0L546.1 138.4L547.1 139.1L546.9 139.3L545.1 138.1L543.7 137.8L542.6 137.8L542.5 137.5L540.5 136.1L540.3 135.9L541.3 135.9L540.0 135.0L539.7 134.8L539.6 133.8L538.8 133.2L538.2 133.1L537.2 134.4L537.0 134.4L536.3 133.7L536.0 132.8ZM544.4 139.2L545.8 139.4L544.9 139.4ZM545.9 138.8L544.5 138.8L543.7 138.6ZM544.8 138.5L543.8 138.3L543.9 138.2L544.3 138.2L544.9 138.3L545.0 138.3ZM539.5 134.1L539.2 134.1L538.5 133.7L538.9 133.4ZM539.6 134.6L539.1 134.5L539.3 134.4ZM540.5 135.7L539.8 135.3L539.3 134.8ZM541.0 136.6L541.2 136.8L541.0 136.8L540.7 136.6ZM538.6 134.9L538.5 134.8L538.2 134.3L538.2 133.6L538.6 134.1ZM547.0 139.8L547.3 139.9L546.3 139.7ZM549.2 140.3L549.4 140.6L547.5 139.7L545.5 139.1L545.9 139.1L547.3 139.5L547.1 139.4L547.5 139.4Z"},{"code":"CI","name":"Ivory Coast","d":"M478.7 223.8L479.2 223.6L479.6 223.1L480.0 223.1L480.4 223.6L481.3 223.9L481.5 223.3L482.2 223.3L482.3 222.5L482.9 222.8L482.9 222.5L483.3 222.4L483.5 223.2L483.4 223.5L483.7 223.7L483.9 223.7L484.4 223.2L485.2 223.1L486.4 223.6L486.7 224.4L487.7 225.0L488.4 225.1L488.6 224.9L489.9 224.4L491.4 224.5L492.5 225.7L492.8 225.6L492.7 226.7L493.1 227.3L493.3 228.8L492.6 229.6L492.0 231.4L491.4 232.5L491.3 232.9L492.0 235.3L492.6 235.6L492.7 236.0L492.5 236.7L492.1 236.8L491.6 236.6L491.6 236.2L491.5 236.2L491.1 236.8L489.0 236.3L487.7 236.5L489.2 236.5L486.9 236.8L485.9 236.6L485.7 236.7L486.5 236.8L484.2 237.1L479.9 238.8L479.8 237.6L479.8 236.9L480.2 236.3L480.1 234.9L479.2 234.6L479.0 233.9L477.9 233.7L477.1 233.2L477.8 232.5L477.9 232.0L477.4 230.5L478.0 230.5L478.6 229.2L478.5 228.9L478.0 228.7L478.0 228.2L478.5 228.1L479.1 228.2L479.4 228.4L479.5 228.3L479.4 227.7L478.8 227.3L478.8 226.9L479.3 226.6L478.9 226.3L478.9 225.7L478.6 225.8L478.3 225.5L478.3 224.3Z"},{"code":"CR","name":"Costa Rica","d":"M279.8 225.3L279.6 225.5L279.2 225.3L278.8 225.6L278.8 226.6L279.4 227.0L278.9 227.5L279.0 228.2L278.6 228.5L279.0 229.2L278.3 228.5L278.2 227.9L277.9 227.7L277.4 227.6L277.9 228.1L277.9 228.3L277.1 228.1L276.7 227.8L277.0 227.3L277.0 226.7L276.7 226.4L275.4 225.6L274.4 225.3L274.1 224.5L273.3 223.9L272.6 223.6L272.9 224.2L273.4 224.4L273.6 224.7L273.0 225.3L272.5 224.7L271.7 224.5L271.1 223.5L271.6 222.3L270.9 221.9L271.8 221.2L273.6 221.8L274.1 221.5L275.1 221.7L275.6 222.2L276.2 222.3L276.8 222.2L277.0 221.9L277.7 223.4L279.3 225.1Z"},{"code":"CD","name":"Democratic Republic of the Congo","d":"M582.0 271.1L577.1 271.9L577.2 272.1L577.0 272.6L575.7 273.8L576.3 275.3L576.4 277.5L576.1 277.8L575.6 279.6L576.0 280.4L577.5 281.8L578.6 282.0L578.7 281.5L579.5 281.3L579.4 284.6L579.1 284.6L578.8 284.2L577.6 284.5L577.2 284.3L576.5 283.2L576.1 283.1L575.8 282.3L573.4 281.4L572.4 279.8L572.1 279.9L571.9 280.7L571.5 280.8L569.4 280.7L568.0 280.3L567.6 280.0L567.4 278.9L565.4 279.5L565.0 279.4L565.0 278.7L563.9 278.0L563.6 278.4L562.6 278.3L561.5 278.6L560.2 278.5L559.4 278.9L559.1 278.1L559.5 277.6L559.4 276.4L558.2 274.4L558.4 272.4L558.4 271.5L558.1 270.9L558.2 269.1L558.1 268.9L555.0 268.8L554.8 268.5L554.9 267.8L553.0 268.0L552.1 268.4L551.6 270.5L550.5 270.6L549.5 270.5L548.0 270.9L546.9 270.9L545.3 268.7L545.1 267.9L544.6 267.1L544.5 265.9L543.8 265.2L534.7 265.0L533.4 265.5L533.1 265.4L532.6 264.8L533.3 264.7L533.4 263.3L533.2 263.1L534.2 262.2L535.0 261.9L535.8 262.5L536.4 262.2L536.6 261.5L537.2 261.6L538.3 261.1L538.5 261.5L538.3 261.8L538.4 262.5L539.2 262.6L540.7 261.1L541.6 260.4L542.3 260.1L542.6 259.7L543.1 258.9L543.2 257.8L543.2 255.6L544.1 254.7L545.0 253.2L546.1 252.6L547.3 251.4L547.3 250.7L547.7 249.4L547.7 247.1L548.2 246.0L548.2 244.8L549.7 241.5L549.7 239.8L549.5 239.0L550.8 237.4L551.5 236.9L552.5 236.8L553.9 237.6L554.8 238.5L559.8 239.3L561.0 237.8L562.4 238.0L564.9 237.1L566.0 237.3L566.8 237.2L567.3 237.0L567.7 236.5L568.1 236.3L571.5 237.0L572.3 236.6L573.1 236.8L574.1 238.0L575.2 238.8L575.8 238.9L576.6 238.4L577.9 238.7L578.6 238.1L579.1 238.2L580.5 239.7L581.4 240.1L581.6 240.7L582.0 240.7L582.4 241.1L582.0 242.2L582.3 242.5L581.9 243.7L582.6 243.8L583.4 244.5L582.5 245.7L579.8 247.9L579.8 248.7L579.2 249.7L578.8 252.5L578.9 253.6L578.3 253.9L577.9 254.4L577.7 254.8L577.7 255.7L577.0 256.3L577.1 256.9L577.4 257.0L577.9 257.9L577.9 259.9L578.4 261.5L578.2 262.6L579.0 264.8L578.6 265.5L578.8 266.3L579.2 267.1L580.6 268.1Z"},{"code":"CG","name":"Republic of the Congo","d":"M529.7 260.1L530.0 259.5L530.7 259.1L531.2 259.5L531.7 259.4L531.6 259.1L531.8 258.6L531.2 258.2L531.4 257.7L530.8 257.3L530.9 256.0L531.3 256.2L531.9 256.0L532.2 256.2L533.2 256.0L533.2 255.0L533.6 254.7L534.1 255.0L534.6 256.0L535.9 256.2L536.6 255.5L537.0 256.0L537.0 256.4L537.3 256.4L537.9 256.1L537.8 255.7L538.0 255.2L538.4 254.9L538.6 251.5L537.5 250.7L537.0 250.5L537.2 249.1L537.6 248.6L538.2 248.4L538.5 247.7L537.8 246.5L536.9 246.3L535.2 246.8L535.1 245.4L535.4 244.4L538.9 244.3L539.7 244.8L540.4 244.8L540.9 245.0L542.0 245.1L542.8 245.7L543.0 245.6L542.9 244.6L543.9 242.7L543.9 241.8L544.3 241.0L546.5 240.5L548.4 241.0L549.3 240.7L549.6 241.0L549.7 241.5L548.2 244.8L548.2 246.0L547.7 247.1L547.7 249.4L547.3 250.7L547.3 251.4L546.1 252.6L545.0 253.2L544.1 254.7L543.2 255.6L543.2 257.8L543.1 258.9L542.3 260.1L541.4 260.5L539.2 262.6L538.4 262.5L538.3 261.8L538.5 261.5L538.3 261.1L537.2 261.6L536.6 261.5L536.4 262.2L535.8 262.5L534.1 261.4L533.0 261.9L532.0 262.9L531.5 262.3L531.4 261.8Z"},{"code":"KM","name":"Comoros","d":"M618.6 281.1L618.7 281.9L617.9 281.4L618.3 281.4ZM616.8 281.7L617.0 281.9L616.4 281.8L616.4 281.6ZM615.9 280.7L615.3 280.3L615.5 279.3L615.7 279.4Z"},{"code":"CO","name":"Colombia","d":"M309.8 219.4L308.1 219.9L307.3 221.1L306.8 221.3L306.2 222.1L305.7 223.0L305.3 224.8L304.4 226.3L305.2 226.1L305.4 226.5L305.9 226.5L306.2 227.8L307.0 228.6L307.0 229.2L306.8 229.5L306.7 230.6L306.9 230.9L307.4 231.0L308.0 231.9L310.3 232.0L311.4 231.7L313.0 232.1L314.9 234.2L315.3 234.3L316.2 234.0L317.4 234.1L319.0 233.8L320.0 234.1L320.1 234.7L319.1 236.4L319.1 238.4L319.6 240.0L320.5 241.2L319.1 242.5L319.0 242.8L319.7 242.8L320.8 243.8L321.6 246.5L321.7 246.8L321.1 246.9L321.0 245.6L320.3 244.5L319.9 244.7L319.2 245.4L318.8 245.5L318.1 244.9L318.0 245.2L318.2 245.6L314.6 245.4L313.7 245.6L313.7 247.3L315.2 247.3L315.6 247.8L315.6 248.3L315.2 248.4L314.7 248.1L313.2 248.5L313.1 250.4L314.3 251.3L314.4 252.0L314.9 253.1L313.4 260.9L312.4 259.8L311.9 260.0L311.4 259.7L313.1 257.1L313.1 256.9L310.8 255.7L309.6 256.0L308.7 255.5L307.4 256.2L305.5 256.2L304.9 255.9L305.0 255.4L304.8 254.7L304.0 254.4L303.9 253.7L303.6 253.2L302.0 252.5L301.6 251.5L300.5 250.5L300.1 250.5L299.6 250.1L299.2 250.3L297.9 249.8L296.6 248.9L296.3 249.0L296.0 249.4L293.6 249.0L293.4 248.4L292.9 248.1L292.8 247.8L292.5 247.9L291.2 247.3L290.2 246.7L289.3 245.8L289.9 245.2L290.5 245.4L290.4 243.9L290.9 243.6L291.8 243.5L292.3 243.0L292.5 243.0L292.9 242.6L292.8 242.2L293.2 242.1L293.7 241.4L294.5 239.9L294.0 240.0L293.9 239.5L293.7 239.8L293.5 239.5L293.6 239.1L293.3 239.1L293.7 238.7L293.9 237.8L293.7 236.3L293.2 235.7L294.0 235.1L293.4 234.1L293.7 233.0L293.5 232.8L293.3 232.7L292.3 231.4L292.7 230.6L292.6 230.2L293.2 230.5L293.7 230.1L293.7 229.8L294.1 229.4L293.4 228.1L293.6 227.7L295.1 229.1L294.9 229.5L295.2 229.6L295.3 228.6L294.9 227.9L296.6 226.8L297.3 225.9L298.3 225.6L298.4 225.4L298.2 224.9L298.6 223.7L298.1 223.9L298.8 222.6L300.4 221.4L301.8 221.7L301.3 222.0L301.6 222.2L302.3 220.8L304.5 220.9L306.1 219.8L307.3 219.4L307.6 218.6L308.8 218.0L309.3 218.0L310.0 218.2L310.3 218.9ZM291.7 243.4L291.5 243.4L291.5 243.2Z"},{"code":"CN","name":"China","d":"M815.2 186.9L815.1 187.0L814.9 186.8L814.9 186.7ZM825.0 168.8L824.1 168.7L823.2 168.0L823.9 168.1ZM826.1 172.8L825.4 172.6L825.3 172.3L826.1 172.5ZM826.4 172.9L826.3 173.0L826.2 172.8L826.4 172.8ZM819.5 184.4L819.2 184.4L819.3 183.9L819.6 184.0ZM794.4 195.6L794.7 195.7L794.8 195.8L794.7 195.9L794.1 195.9ZM823.3 177.6L823.0 177.7L823.0 177.5L823.2 177.3ZM800.8 194.3L800.6 194.1L800.8 193.9L801.0 193.9ZM800.4 194.2L800.1 194.3L800.4 194.0ZM787.9 194.6L787.4 194.2L786.3 194.3L785.3 193.5L784.4 193.3L784.4 192.7L784.1 192.4L784.1 192.0L784.7 191.3L784.1 190.9L783.4 191.1L783.1 190.8L782.2 190.9L781.5 190.5L780.7 189.8L779.6 190.4L779.5 190.9L779.2 191.2L778.3 191.5L777.7 191.2L777.2 191.9L776.3 191.3L776.0 191.8L775.5 191.3L774.6 192.1L773.3 191.4L772.3 192.3L772.1 192.2L771.6 192.3L771.2 192.0L770.7 192.6L770.9 193.3L771.3 193.7L771.3 195.1L771.5 195.3L771.3 195.5L770.8 195.3L770.0 195.4L769.5 193.9L768.3 194.7L767.1 194.6L766.9 194.2L766.5 193.9L766.4 193.2L764.5 192.9L764.9 192.0L765.0 191.2L765.4 190.8L765.1 190.5L763.6 190.2L763.6 189.1L763.1 188.4L763.6 187.8L762.9 188.0L761.9 187.8L760.5 188.4L760.2 188.4L760.6 187.5L760.4 187.2L760.1 186.9L760.1 186.5L760.2 186.1L760.6 185.9L760.6 185.5L760.9 184.9L761.4 184.8L761.7 184.1L762.2 184.0L762.6 183.5L763.1 183.3L762.8 182.8L763.2 182.5L763.3 181.2L763.1 178.9L762.5 178.7L762.1 179.0L761.6 177.5L760.4 176.5L760.1 176.5L759.5 177.3L758.9 176.9L758.1 176.9L757.6 176.6L757.0 176.9L756.8 176.8L757.5 175.9L757.2 175.1L756.4 175.4L756.3 175.0L756.9 174.6L756.6 174.6L756.1 174.1L754.7 174.7L754.4 175.1L752.7 174.8L752.3 174.4L750.7 175.3L750.0 175.9L748.7 176.2L748.3 176.8L747.1 177.6L747.1 178.0L745.3 178.5L744.4 178.4L744.4 178.0L743.4 177.6L742.7 177.9L741.9 177.6L740.9 177.6L740.9 177.2L739.7 177.1L738.6 177.7L737.2 179.2L737.0 179.6L736.7 179.1L736.9 178.2L736.8 177.8L736.3 177.6L735.0 178.0L735.0 178.2L733.7 178.3L732.4 178.2L731.0 177.6L730.4 178.0L729.7 177.5L729.3 178.1L728.5 177.1L727.0 177.0L727.1 176.3L726.1 176.4L724.6 175.5L724.3 174.7L723.8 174.5L722.9 174.8L721.7 173.7L720.9 173.5L719.3 172.5L718.8 171.8L717.7 171.7L717.1 171.8L716.7 172.4L716.3 172.6L716.0 172.1L715.2 171.6L713.8 171.2L713.7 170.6L712.8 170.2L712.2 170.2L711.7 169.9L711.0 169.1L710.0 169.3L709.9 168.9L710.1 168.5L709.8 168.2L710.0 167.6L709.3 167.0L709.0 166.2L709.9 166.0L710.5 166.6L711.3 166.2L711.2 165.1L710.9 164.8L711.0 164.5L710.1 163.6L709.9 162.3L710.6 161.8L710.6 161.6L709.8 161.0L708.8 160.7L708.0 159.1L708.1 158.5L706.5 158.6L705.6 158.4L704.4 157.9L704.1 157.5L703.1 157.7L702.9 157.2L702.4 157.1L702.6 156.2L702.2 155.5L701.8 155.3L701.1 155.3L700.9 154.8L698.8 154.6L698.3 154.3L699.3 153.9L699.7 154.0L700.3 153.6L699.7 153.1L699.8 152.6L699.4 151.5L699.6 151.0L699.3 150.7L698.1 150.3L697.7 150.3L697.4 150.7L696.8 150.5L696.5 149.8L696.8 149.5L696.3 148.9L696.4 148.3L697.1 148.0L696.9 147.4L697.3 146.8L699.5 146.0L699.6 145.6L700.3 145.7L701.5 145.3L701.8 146.1L703.4 145.8L703.5 146.0L703.9 145.7L704.4 144.9L705.1 144.2L706.9 144.3L708.3 144.1L709.0 143.4L710.0 142.9L712.7 142.0L712.9 141.7L714.0 141.6L714.0 141.0L713.8 140.0L714.0 139.7L714.8 139.5L714.4 139.2L714.4 139.0L715.0 138.8L715.3 138.9L715.4 138.7L715.1 138.4L715.1 137.7L714.3 136.3L714.3 135.2L714.6 134.7L714.0 134.5L713.3 134.5L713.0 134.3L713.5 134.0L717.8 133.1L718.5 133.6L719.4 133.4L720.1 133.7L720.3 133.2L720.3 132.9L719.5 132.7L719.5 132.5L721.4 128.4L724.0 128.9L725.8 128.9L726.1 129.3L727.3 128.8L728.0 128.7L728.4 128.2L728.1 126.5L728.5 125.5L728.9 125.2L730.8 124.9L731.2 124.5L731.3 123.7L732.1 123.4L733.1 123.5L734.2 123.3L734.3 123.7L734.0 124.0L734.8 124.4L734.6 124.8L736.0 125.3L736.2 125.7L737.5 126.3L738.6 126.2L739.4 126.7L740.1 126.6L740.3 126.9L740.8 127.1L741.3 128.1L741.9 128.8L742.3 129.0L742.7 130.0L742.4 130.7L742.7 131.3L741.9 132.1L741.8 132.6L742.3 133.5L742.8 133.4L744.2 133.8L749.4 134.1L752.6 135.7L753.5 135.9L754.3 135.9L754.2 136.5L754.7 136.7L755.6 138.4L756.8 139.3L757.0 139.9L759.2 139.7L765.2 140.3L766.6 140.0L770.7 140.3L771.1 140.4L771.9 141.2L772.4 141.3L774.9 141.7L776.6 142.4L778.7 142.1L778.7 142.6L780.0 142.8L780.5 142.4L784.7 141.0L788.5 140.6L791.8 140.6L794.4 139.7L796.0 138.3L797.5 137.9L798.5 137.3L798.2 136.7L797.1 135.6L797.7 134.4L798.4 133.8L799.8 133.8L800.6 134.3L802.9 134.7L804.2 134.1L805.1 133.5L805.5 133.0L808.5 132.8L809.9 132.1L809.9 131.7L810.8 130.7L811.6 130.4L812.9 130.5L813.2 129.9L814.0 130.1L814.9 129.7L816.6 129.6L816.9 129.5L818.2 129.8L819.2 129.9L819.6 129.7L819.7 129.2L819.2 128.5L817.8 127.5L817.6 127.2L816.7 126.9L816.0 126.3L814.0 126.3L812.9 127.2L812.2 126.8L811.4 126.6L809.9 126.6L809.1 127.1L808.3 126.6L808.1 125.9L808.8 125.6L808.9 124.8L809.4 124.3L811.2 121.6L812.7 122.1L814.3 122.4L815.9 121.5L818.0 120.9L818.3 120.4L817.8 120.1L818.5 119.3L820.2 117.0L821.4 116.3L822.0 115.7L821.7 114.5L820.2 114.3L820.3 113.9L822.6 112.6L828.8 111.9L830.0 112.1L832.8 113.0L833.5 112.9L835.1 113.3L835.3 113.7L836.1 114.0L836.0 114.4L836.9 115.0L837.4 116.1L838.1 117.2L838.5 118.3L839.5 119.3L839.6 120.2L840.2 120.6L840.0 121.2L840.1 121.6L841.3 122.2L843.2 122.1L843.5 122.5L844.2 122.7L845.3 122.7L847.2 124.0L848.1 124.0L848.3 124.3L848.1 124.7L848.8 125.4L848.6 126.2L849.2 127.0L853.3 127.0L853.9 126.4L854.7 126.1L855.9 126.0L856.9 125.6L858.1 125.3L859.1 125.6L858.8 126.2L859.3 127.0L858.8 127.6L857.8 128.1L857.9 128.5L857.0 130.1L857.0 130.8L856.0 131.7L855.8 132.4L855.2 132.7L855.0 133.7L854.5 133.9L851.9 133.4L851.6 133.2L850.5 134.0L849.3 134.4L850.0 136.4L849.8 137.3L850.0 138.2L849.5 139.4L847.8 139.9L848.2 140.1L848.1 140.4L847.3 139.8L847.3 139.4L846.4 139.2L845.9 140.6L845.4 140.7L844.8 140.7L844.5 141.2L843.8 141.6L841.5 141.8L841.4 142.0L842.1 142.7L841.7 143.3L839.1 142.9L838.5 142.3L837.9 142.5L837.6 142.7L837.3 143.4L836.0 144.6L835.3 144.7L834.4 145.2L833.0 145.7L831.7 146.6L831.4 147.1L830.9 147.3L830.0 147.3L829.7 147.2L829.5 147.4L827.6 147.9L826.2 148.5L825.3 149.3L824.5 149.5L824.4 149.8L823.1 150.2L823.0 149.7L824.5 149.2L824.3 148.9L824.8 148.5L823.4 148.5L823.4 148.1L824.0 147.8L824.0 147.3L824.8 147.0L826.0 145.6L825.7 145.1L825.0 144.7L824.9 144.4L824.6 144.7L823.1 144.6L822.1 145.4L821.3 146.3L818.9 147.1L818.4 147.5L817.9 148.4L817.3 149.0L816.3 149.0L815.5 149.3L814.8 148.9L814.1 149.1L813.5 150.3L813.7 151.0L814.7 151.6L816.1 151.8L816.8 151.7L817.2 151.9L817.6 152.8L817.3 153.0L817.2 153.8L818.1 154.3L819.4 154.2L819.7 154.0L819.7 153.7L820.8 153.0L820.7 152.9L822.0 152.5L824.4 153.4L825.2 153.5L825.5 153.3L826.2 153.6L827.1 153.6L826.9 153.8L826.9 154.2L826.5 154.4L826.7 154.8L826.2 155.1L825.8 154.7L825.2 154.7L822.8 155.6L822.2 155.6L822.4 156.1L821.9 156.1L821.7 156.9L821.0 157.1L820.9 156.6L820.5 156.7L820.3 156.9L820.8 157.2L820.1 157.6L818.5 159.0L817.8 160.2L817.9 160.4L818.3 160.4L820.7 161.6L821.3 163.3L822.3 164.9L822.3 165.8L823.6 166.4L823.9 167.1L824.9 167.8L825.0 168.3L824.7 168.3L823.6 167.9L822.6 167.8L822.1 167.4L821.4 167.2L820.1 167.7L820.5 167.8L821.3 167.5L821.9 167.6L822.1 168.0L824.4 169.3L824.9 169.9L825.0 170.3L823.8 170.6L822.7 171.2L822.4 171.7L821.2 171.7L820.5 172.0L821.3 171.9L821.7 172.3L823.4 171.9L824.5 172.7L825.6 173.0L824.0 174.0L825.0 173.6L825.2 174.0L825.1 174.9L824.6 174.6L824.1 174.6L823.9 174.9L824.5 175.4L824.1 175.4L824.4 175.6L823.9 176.2L824.3 177.1L824.0 177.0L823.4 177.2L823.2 176.9L823.1 177.0L822.6 177.7L822.0 177.8L822.2 178.1L821.6 178.9L821.6 179.3L820.7 180.1L820.1 181.3L819.7 181.4L819.5 180.8L819.2 181.1L818.9 181.0L819.0 181.4L819.4 181.6L819.7 182.1L818.6 182.8L817.7 182.7L818.2 183.1L819.0 183.0L818.8 184.0L819.0 184.5L817.8 184.4L817.8 184.6L818.1 185.0L817.3 185.0L817.1 185.7L816.4 186.0L816.6 186.2L816.4 186.5L815.5 186.7L814.9 186.5L814.7 186.9L814.2 186.9L814.3 187.1L814.7 187.2L814.8 187.5L814.2 188.1L814.0 188.1L813.7 188.6L813.2 188.5L813.0 189.2L812.8 188.9L812.2 189.2L811.8 189.0L811.6 189.5L811.0 189.8L811.2 190.0L810.8 190.2L810.6 190.9L810.0 190.8L809.8 191.0L808.9 191.2L808.4 191.1L808.0 191.4L807.2 191.2L806.3 191.7L806.0 191.7L805.7 191.3L805.5 191.9L804.9 191.8L804.0 192.0L803.5 191.7L803.0 191.1L803.0 190.4L802.7 190.4L802.5 190.6L802.5 190.9L802.2 190.9L802.8 191.8L802.8 192.7L801.7 193.1L801.6 192.8L801.2 193.5L800.8 193.4L800.2 193.9L799.6 193.3L799.7 193.8L799.5 194.0L798.5 193.7L798.3 194.0L798.1 194.0L797.6 194.4L796.9 194.6L796.0 194.5L796.0 194.8L795.4 194.9L794.8 195.3L794.6 195.3L794.4 195.0L794.3 195.4L793.7 196.0L793.8 196.2L794.3 196.3L794.2 196.7L794.7 197.1L794.5 197.5L794.3 197.7L793.7 197.8L793.0 197.5L793.2 197.3L793.0 197.1L792.4 196.1L792.5 195.5L792.7 195.0L793.1 194.9L793.1 194.6L792.7 194.4L792.5 194.5L792.2 194.1L792.1 194.5L791.1 194.8L790.9 194.7L790.9 194.3L790.1 194.2L789.6 193.9L789.6 193.5L789.3 193.5L789.3 194.2L788.9 194.1L788.7 194.4ZM795.7 198.5L796.0 199.3L795.5 199.6L795.0 200.3L794.5 201.7L793.5 202.3L793.5 202.4L792.8 202.6L792.5 202.9L792.1 203.0L789.9 202.2L789.7 201.3L789.8 200.2L791.4 199.1L791.1 199.0L791.4 198.7L793.8 198.3L794.9 198.5L795.1 198.1Z"},{"code":"HK","name":"Hong Kong","d":"M804.0 192.0L804.7 191.9L804.9 192.3L804.7 192.5L803.8 192.3L803.7 192.2ZM804.6 192.7L804.4 192.5L804.7 192.6ZM804.0 192.7L803.6 192.7L804.1 192.4Z"},{"code":"CL","name":"Chile","d":"M208.6 320.0L208.2 320.0L208.3 319.8L208.7 319.9ZM289.9 336.7L289.4 336.8L289.7 336.5ZM312.2 297.3L313.5 296.9L313.9 296.4L313.7 295.6L314.6 295.1L315.2 296.3L315.7 296.5L315.6 296.8L316.1 298.9L317.4 300.1L316.8 300.8L317.2 301.5L316.7 301.8L316.8 302.4L316.6 302.6L317.4 303.2L317.2 303.4L317.2 303.9L317.5 304.0L318.1 304.9L318.2 305.7L319.0 308.0L319.0 308.8L319.8 309.0L320.8 308.8L321.3 309.3L320.4 312.0L318.0 312.9L317.2 313.8L317.6 314.7L317.3 314.9L317.1 315.5L317.6 317.4L317.1 318.2L317.8 319.3L317.8 319.5L317.1 320.0L316.4 320.0L315.5 322.0L314.2 323.2L313.8 325.0L313.3 325.6L313.5 326.7L313.4 327.5L313.7 327.8L313.4 328.3L312.9 328.3L312.4 329.7L312.5 330.0L311.9 330.3L311.8 331.4L312.1 332.1L312.7 332.4L312.4 332.7L312.9 333.7L313.0 334.6L313.3 334.8L313.1 335.6L313.3 335.8L313.8 335.8L313.6 337.0L313.7 338.2L313.2 338.4L312.6 339.5L312.3 340.6L311.9 340.9L312.2 341.6L312.3 343.0L311.4 343.5L311.3 343.8L310.5 344.2L310.2 345.0L310.4 345.7L310.1 346.2L310.3 346.5L310.2 347.3L310.6 348.1L310.8 349.1L311.1 349.4L310.8 349.9L309.6 350.4L309.5 351.3L309.2 352.1L308.7 352.2L308.9 353.2L308.5 353.6L308.8 354.0L308.5 354.2L308.2 355.1L308.3 355.4L308.2 357.4L308.7 358.4L308.4 358.6L307.9 358.6L307.7 358.9L307.9 359.5L307.6 359.8L307.7 361.0L308.6 361.3L308.7 361.5L308.3 361.7L308.3 362.0L308.7 362.4L308.5 362.8L308.9 363.2L308.5 363.7L308.5 364.4L310.1 364.6L310.2 364.9L310.0 365.4L307.8 365.4L307.9 365.8L309.1 365.9L309.7 366.6L309.7 366.9L309.3 367.3L308.7 367.5L308.7 368.2L309.0 368.5L308.3 369.0L308.6 369.4L308.8 370.3L308.2 370.7L308.3 371.7L307.1 372.4L306.6 373.4L307.2 374.3L307.1 374.7L306.4 375.1L306.4 375.8L305.2 376.3L304.9 376.8L305.0 377.1L304.1 377.1L303.8 377.8L304.1 378.4L303.9 378.7L304.0 379.2L304.5 379.8L304.9 380.8L306.6 380.5L307.1 380.6L307.3 381.2L307.0 381.7L307.2 382.2L306.9 382.9L308.1 383.7L308.1 384.0L313.4 384.1L317.4 384.8L317.5 385.0L315.4 384.6L314.8 384.7L314.3 385.2L311.2 386.0L310.7 387.6L310.7 388.6L309.9 388.9L307.5 388.3L307.0 387.8L306.9 387.5L307.2 387.3L308.2 387.2L308.5 387.6L308.3 388.0L308.6 387.9L308.7 387.2L309.9 386.7L310.2 386.3L310.1 386.1L309.6 386.0L307.3 387.0L306.7 387.4L306.5 387.8L305.2 387.2L305.6 386.9L305.6 386.3L306.1 386.0L306.8 386.1L307.7 385.7L308.5 385.8L309.3 385.6L307.4 385.4L306.8 385.7L306.1 385.4L305.9 385.9L305.3 386.3L305.3 386.7L305.0 386.8L304.4 386.8L303.6 386.2L304.7 385.9L305.1 385.4L305.0 385.3L304.7 385.7L304.3 385.6L303.8 385.8L302.6 385.7L302.6 385.1L302.3 385.0L302.0 384.3L303.1 384.6L303.5 384.6L303.5 384.2L304.6 384.5L305.9 383.9L306.1 384.0L306.5 384.6L306.1 385.0L306.3 385.0L306.6 384.7L306.3 384.1L306.7 383.7L306.6 383.3L304.9 382.6L306.3 383.3L306.4 383.5L305.5 383.7L304.3 384.2L304.0 384.2L303.3 383.5L302.1 383.2L302.5 383.0L302.9 383.1L302.8 382.2L300.5 381.6L299.7 380.6L300.8 380.6L300.9 380.5L300.6 380.1L300.9 379.8L301.7 380.1L302.3 381.0L303.2 381.3L303.4 380.7L303.7 380.6L303.5 380.4L303.6 380.2L302.7 381.0L302.1 380.5L302.2 380.1L302.8 380.2L301.5 379.8L301.0 379.4L301.8 378.8L302.8 378.9L301.8 378.3L301.9 377.9L302.4 377.7L303.1 377.9L302.4 377.4L302.6 376.5L302.8 376.4L302.6 376.4L302.1 377.6L301.7 377.3L301.8 375.3L302.6 375.0L301.4 374.9L301.1 374.4L301.1 373.7L303.1 373.8L303.9 374.2L304.3 374.1L303.7 373.7L303.4 372.8L302.8 373.6L302.1 373.7L300.9 373.0L301.2 372.6L302.0 372.9L302.3 372.7L301.4 372.3L302.2 371.6L302.1 371.4L302.3 371.1L301.8 370.6L301.5 370.6L301.3 370.9L300.0 370.5L299.9 370.2L300.0 369.9L298.6 370.4L299.0 370.8L298.9 371.0L298.3 370.8L298.1 370.4L298.2 370.2L300.2 369.0L299.8 368.6L299.8 368.3L302.2 368.0L302.4 367.7L302.3 367.3L302.8 367.0L303.1 367.2L302.5 368.4L302.6 368.7L301.6 369.1L302.4 369.2L302.8 369.0L303.0 368.2L303.4 368.1L303.4 368.8L303.2 369.6L302.8 370.0L303.1 370.0L303.6 369.3L303.8 368.3L303.7 368.0L303.3 367.8L303.4 367.2L303.9 367.2L304.6 366.9L305.5 367.2L304.7 366.7L304.1 366.6L304.3 366.3L304.4 365.9L305.1 365.8L306.0 365.3L306.2 365.0L306.2 364.5L304.6 363.9L304.7 363.2L305.1 363.1L305.3 362.5L305.1 362.0L305.1 361.7L305.7 361.0L306.0 360.9L305.7 360.0L305.9 359.6L306.3 359.6L305.9 358.9L306.3 358.8L306.9 359.4L306.9 359.3L306.7 358.2L306.0 358.3L305.8 358.0L306.2 357.6L307.0 357.4L307.2 357.0L306.6 357.5L305.5 357.0L304.7 357.7L303.4 357.6L303.7 357.2L303.1 356.8L302.7 355.6L303.5 353.0L304.2 352.6L304.7 351.1L303.9 349.3L304.1 348.1L303.6 347.2L303.7 346.6L303.6 346.3L303.7 345.9L304.3 346.0L304.8 345.8L305.0 344.6L305.3 344.5L305.9 342.7L306.4 342.2L306.3 341.7L307.4 340.5L307.9 339.2L308.0 338.1L308.5 337.2L308.9 336.7L309.0 336.4L308.7 335.3L309.1 335.0L309.5 334.2L309.5 333.5L309.3 333.0L308.8 329.0L308.9 328.2L309.6 327.7L309.8 326.4L309.8 325.9L309.4 325.3L309.3 324.6L309.8 323.9L310.2 323.2L310.4 321.7L310.9 321.1L310.9 320.1L311.6 317.9L311.6 317.0L311.4 316.5L312.1 315.1L311.8 313.5L312.0 311.6L312.3 310.7L311.8 310.2L311.8 309.9L311.8 309.4L312.1 309.4L312.4 308.9L313.1 305.4L312.8 303.4L312.9 300.8L312.6 299.7L312.4 297.4ZM317.0 385.7L316.9 391.4L315.8 391.5L314.7 391.4L314.1 391.0L313.3 391.3L312.6 391.1L312.0 391.3L309.5 390.8L308.3 390.8L308.2 390.6L308.5 390.3L309.0 390.5L309.7 390.2L310.5 390.3L311.2 390.0L311.5 390.1L311.5 390.5L312.5 390.6L311.0 389.5L311.0 388.9L311.6 388.7L311.5 388.5L311.9 388.2L312.3 389.2L311.7 389.2L311.9 389.6L312.3 389.7L312.9 390.2L314.0 390.0L314.9 390.2L315.2 390.7L315.3 390.6L315.9 390.2L313.4 389.5L312.9 388.9L313.1 388.5L315.0 387.9L315.1 387.7L314.3 387.5L313.1 387.7L312.5 387.6L312.1 387.2L312.2 386.8L313.0 386.5L312.3 386.0L312.8 385.9L313.5 386.2L314.9 385.3L315.6 385.8L316.6 385.5ZM321.1 392.2L320.4 392.5L320.0 392.2L319.3 392.4L318.5 392.3L317.9 391.7L318.4 391.6L320.7 391.7ZM303.3 361.7L302.4 361.8L301.6 361.4L302.1 360.5L302.2 359.0L302.5 358.5L302.6 357.7L303.9 358.0L304.2 358.8L303.9 359.1L304.1 359.5L303.2 359.8L304.2 360.7L303.9 361.0L303.3 361.3ZM301.4 376.7L301.3 377.9L301.4 378.1L301.1 378.9L300.6 378.9L300.3 378.2L300.7 377.4L300.1 377.7L299.8 378.5L298.5 378.4L298.6 377.9L299.1 377.9L299.2 377.6L298.8 377.2L299.1 377.0L299.8 377.0L299.8 376.8L299.4 376.7L300.1 376.2L300.1 375.8L300.3 375.6L301.2 375.7ZM298.6 375.7L298.3 375.7L298.3 375.2L298.6 374.6L298.5 373.9L299.0 373.8L299.6 374.8L299.6 375.3ZM301.6 386.4L303.6 386.8L305.0 387.5L303.8 387.4L303.0 386.9L301.9 386.8L300.8 386.0L301.1 386.0ZM301.2 375.3L300.2 375.3L299.3 373.8L300.5 373.3L300.4 373.8L301.0 374.6ZM305.5 387.9L305.6 388.1L306.7 388.1L307.5 388.7L306.9 389.2L305.8 389.5L305.4 389.4L305.9 389.1L306.0 388.9L305.2 388.8L305.1 389.2L304.8 389.2L304.5 389.1L304.5 388.5L304.1 388.5L303.6 388.1L303.1 388.0L303.5 387.7L304.1 387.7L305.1 387.9L305.2 387.6ZM300.5 383.1L300.6 383.6L301.2 384.0L300.8 384.8L300.4 384.7L299.7 383.5L300.2 383.4L300.2 383.1ZM314.1 391.6L316.3 391.8L317.4 391.7L317.6 391.9L317.0 392.2L317.9 392.4L317.8 392.6L318.4 393.0L318.5 393.4L317.8 393.1L316.4 392.9L316.2 392.7L316.3 392.4L315.5 392.2L315.2 392.2L315.0 392.6L315.5 393.0L314.9 392.9L314.3 392.6L314.2 392.4L313.8 392.4L313.4 392.2L313.6 391.5ZM309.6 389.3L310.6 389.5L310.7 389.8L310.3 390.2L309.4 389.8L308.1 390.0L308.1 389.7L307.4 389.3L307.6 389.0L308.0 388.9ZM303.4 364.4L302.7 364.7L302.7 364.9L303.1 365.6L303.4 366.3L303.3 366.7L303.1 366.9L302.4 366.8L302.4 366.5L301.0 365.1L301.4 364.9L301.3 364.6L302.4 364.4L302.4 363.9L302.7 363.8L303.5 364.1ZM305.4 365.4L304.7 365.6L304.3 365.4L304.1 365.1L304.6 364.7L304.6 364.3L305.9 364.7ZM299.9 365.7L299.6 365.5L299.8 365.5ZM299.2 380.6L299.1 380.9L298.8 380.8L298.9 380.1L299.7 380.2L299.2 380.4ZM299.7 375.9L299.7 376.1L299.0 376.7L298.7 376.9L298.3 376.8L298.7 376.5L298.3 376.2L298.4 375.9L299.7 375.7ZM299.7 373.3L299.3 373.1L299.5 373.0L300.2 373.0ZM300.9 362.4L300.5 362.5L300.4 362.3L300.7 362.2ZM303.6 365.5L303.5 365.6L303.2 365.1L303.3 364.9L303.6 365.0ZM301.2 382.2L301.0 382.5L299.9 382.5L299.2 383.1L299.6 382.2L299.9 382.3L301.0 382.0ZM299.9 379.7L299.3 379.9L298.8 379.8L299.1 378.9L300.3 379.2L300.4 379.4ZM303.2 363.0L303.2 363.1L302.8 363.2L302.3 363.1L302.3 363.0ZM302.3 383.9L301.8 383.8L301.4 383.3L302.3 383.7ZM301.8 367.8L301.4 368.0L300.9 367.9L300.8 367.7L301.3 367.1L301.3 366.7L301.8 366.4L301.8 367.2L302.1 367.6ZM319.8 394.1L319.1 393.9L319.9 393.9ZM322.7 392.4L322.3 392.4L322.6 392.2L322.8 392.3ZM310.7 391.4L311.2 391.7L312.2 391.5L312.6 391.9L312.1 392.2L311.7 392.0L310.8 391.9L310.1 391.5L309.5 391.5L309.7 391.4ZM320.6 393.8L319.8 393.6L320.3 393.3Z"},{"code":"TD","name":"Chad","d":"M563.9 199.7L563.9 209.5L561.6 209.5L561.2 210.0L561.2 210.9L560.7 211.3L560.5 212.0L559.7 212.5L560.1 213.5L559.0 214.4L559.3 215.6L558.6 216.2L558.2 217.0L558.5 217.3L559.6 217.4L559.9 218.9L560.2 219.1L560.2 220.1L561.1 220.8L561.0 221.9L560.0 221.7L558.1 222.6L557.9 222.7L557.8 223.5L557.4 223.7L557.1 224.2L556.7 224.3L555.4 225.8L554.2 226.5L551.1 226.8L550.6 227.0L550.4 227.2L551.0 227.7L549.5 229.3L547.1 229.4L544.8 230.5L544.1 229.7L543.7 230.2L542.6 230.6L541.3 230.6L541.5 229.9L541.2 229.8L540.3 227.9L538.2 226.3L537.3 225.0L538.0 224.3L539.6 224.4L541.7 224.2L540.7 223.3L540.4 222.6L540.1 221.4L540.3 220.2L540.2 219.5L539.7 218.4L539.6 217.8L538.8 217.0L538.6 216.4L537.5 216.3L536.3 214.7L535.9 212.9L538.3 209.4L541.3 206.4L542.0 198.7L542.6 197.6L541.6 196.6L541.4 196.2L541.6 196.0L540.5 194.5L539.9 190.7L542.6 189.6Z"},{"code":"CF","name":"Central African Republic","d":"M564.4 227.7L564.6 227.8L564.6 228.4L564.8 228.6L566.3 229.0L567.2 229.9L567.3 230.1L567.2 230.5L567.4 230.9L569.0 231.8L570.3 232.9L570.2 233.4L570.7 234.4L572.4 235.2L572.7 236.4L573.1 236.8L572.2 236.6L571.5 237.0L568.1 236.3L567.7 236.5L567.3 237.0L566.8 237.2L566.0 237.3L564.9 237.1L562.4 238.0L561.0 237.8L559.8 239.3L554.8 238.5L553.9 237.6L552.8 236.9L552.0 236.8L550.8 237.4L550.2 238.3L549.6 238.8L549.6 241.0L549.3 240.7L548.4 241.0L546.6 240.5L544.3 241.0L543.9 241.8L543.9 242.7L543.2 244.1L542.8 242.5L542.4 242.0L542.1 241.9L540.3 240.1L540.1 239.6L540.4 239.6L540.2 239.0L539.3 238.1L539.0 236.6L538.8 236.4L539.0 234.9L538.7 234.7L538.5 234.3L539.3 233.8L540.6 231.4L541.3 230.6L542.6 230.6L543.7 230.2L544.1 229.7L544.8 230.5L547.1 229.4L549.5 229.3L551.0 227.7L550.4 227.1L551.1 226.8L554.2 226.5L555.0 226.0L556.7 224.3L557.1 224.2L557.4 223.7L557.8 223.5L557.9 222.7L558.8 222.1L560.0 221.7L561.0 221.9L562.2 223.2L563.1 224.7L563.0 225.9L562.6 226.5L562.8 227.3L563.1 227.5Z"},{"code":"CV","name":"Cabo Verde","d":"M432.9 206.3L432.5 206.3L432.4 205.9L433.2 205.7L433.4 205.9ZM437.5 211.3L437.3 211.5L436.8 211.4L436.6 211.1L436.7 210.5ZM433.6 206.6L433.1 206.6L433.5 206.4ZM438.9 208.1L439.5 208.3L439.4 208.6L439.1 208.8L438.8 208.6ZM435.2 211.7L434.8 211.8L434.7 211.4L435.1 211.3ZM435.8 207.2L435.9 207.3L435.4 207.2L435.1 207.5L434.9 207.2L435.0 207.0ZM439.0 207.1L438.9 207.2L438.7 206.9L438.8 206.6ZM438.2 211.0L438.0 210.9L438.1 210.5L438.3 210.6L438.4 210.9Z"},{"code":"CA","name":"Canada","d":"M146.3 110.5L146.5 110.6L147.2 110.5L147.6 110.9L147.5 111.2L146.6 111.7L147.5 111.6L147.7 111.2L147.6 110.7L148.9 110.4L148.3 111.5L148.1 112.6L147.1 112.9L146.0 112.6L146.2 112.4L146.8 112.5L145.7 112.1L145.2 111.4L145.1 110.8L145.2 110.4ZM148.7 112.9L148.9 113.1L149.0 113.6L148.1 113.7L149.5 114.1L149.1 114.5L149.5 114.9L150.0 114.9L149.8 115.2L150.3 115.2L150.4 115.4L150.1 115.6L147.6 113.9L147.3 113.5L147.6 113.4L146.5 113.0ZM160.8 119.5L165.4 120.3L166.8 121.8L167.1 122.3L169.3 123.1L169.8 123.5L170.7 124.8L170.9 124.5L171.2 125.1L170.5 125.4L167.0 124.6L166.3 124.2L167.1 123.6L167.2 123.1L166.9 123.7L165.4 123.9L164.5 123.5L164.9 123.2L164.4 123.0L164.1 123.0L164.2 122.7L162.5 122.6L162.6 122.2L163.6 122.0L162.6 121.8L162.2 121.4L161.6 121.3L161.0 121.4L160.7 120.8L160.4 121.0L160.1 120.7L159.0 120.8L159.1 120.4L158.8 120.2L158.9 120.0L159.6 119.9L160.0 120.1L159.9 119.7L160.1 119.6L159.3 119.5L159.4 119.7L158.5 119.8L157.7 119.3L157.9 119.1L158.9 118.9ZM153.3 105.9L153.1 105.4L152.2 105.3L152.1 105.1L151.4 104.8L149.1 104.1L148.5 104.1L148.4 103.6L147.7 103.4L147.9 103.0L147.1 102.9L147.4 102.6L144.2 99.6L144.3 99.4L143.1 98.7L141.9 98.2L141.5 97.7L140.2 97.2L139.8 96.8L139.9 96.4L138.7 95.9L136.5 96.4L136.7 96.5L136.1 96.7L136.1 97.2L135.8 97.5L135.2 97.5L133.5 98.2L133.3 98.1L133.4 97.9L133.1 97.3L130.3 95.9L130.1 95.6L128.8 95.1L129.1 94.4L127.5 94.5L126.7 94.9L125.5 94.6L125.3 94.8L124.0 94.6L124.0 70.5L126.7 70.5L128.8 70.8L132.3 71.9L135.4 72.4L137.0 72.4L139.3 72.9L138.8 72.5L137.6 72.3L137.5 72.2L138.5 72.1L137.6 71.8L138.2 71.3L139.2 71.3L139.6 70.9L141.4 70.9L141.3 70.7L141.6 70.4L143.0 70.8L142.2 71.5L144.9 71.0L145.6 70.5L146.9 70.4L146.5 70.3L146.7 70.2L147.6 70.3L149.5 69.8L150.3 69.8L151.6 69.2L153.5 69.3L154.2 69.1L154.6 69.3L154.3 69.6L151.1 70.5L148.2 70.8L147.1 71.3L146.2 71.5L144.3 72.4L144.3 72.7L144.8 72.8L145.0 72.8L144.5 72.5L146.5 72.5L146.6 72.4L146.0 72.3L146.1 71.9L148.2 71.4L148.6 71.0L149.8 71.0L149.8 71.2L150.5 71.0L150.7 71.6L152.0 70.7L153.0 70.3L156.3 69.6L156.2 69.9L155.6 70.1L155.9 70.3L156.4 70.2L157.6 69.7L157.9 69.3L159.5 68.9L158.7 68.8L158.6 68.7L158.7 68.6L158.2 68.5L158.3 68.2L158.7 68.1L160.7 68.8L162.2 70.1L163.3 70.7L165.3 71.2L166.2 71.0L165.7 70.5L166.1 70.0L166.5 70.0L167.3 69.6L166.7 69.5L167.9 69.2L168.1 69.3L168.1 69.8L168.2 70.2L169.0 70.4L168.0 71.0L168.4 71.2L170.6 71.1L171.4 70.7L171.9 70.0L174.5 70.0L177.4 70.4L179.6 71.2L183.0 71.5L185.1 72.0L187.4 72.4L190.5 72.6L190.0 72.2L191.2 72.2L193.3 72.5L194.9 73.0L196.1 73.7L195.7 74.0L194.0 74.0L193.0 74.4L192.9 74.7L192.2 75.0L193.0 75.2L196.3 75.5L200.0 75.5L204.0 75.3L206.5 74.7L207.7 75.4L209.2 75.5L209.7 76.2L210.1 75.8L210.4 75.7L212.0 76.6L212.2 76.9L212.0 77.0L210.7 77.1L214.0 78.8L212.8 78.0L212.7 77.4L213.0 77.3L214.2 77.6L213.7 77.1L213.9 77.0L213.2 76.6L212.9 76.0L212.1 75.5L212.1 75.2L212.6 75.0L212.7 74.8L212.5 74.6L216.2 74.2L216.3 73.9L217.5 73.6L218.0 73.2L217.5 73.1L216.1 73.4L215.7 73.8L213.0 73.9L212.7 74.0L212.9 74.2L212.7 74.3L211.3 74.3L210.1 73.9L211.2 73.1L213.5 72.9L216.9 72.3L218.2 72.6L218.6 72.9L219.0 73.6L220.9 74.1L220.9 74.3L221.4 74.5L222.9 74.6L224.1 74.4L225.8 75.1L227.1 75.4L229.2 75.5L232.1 75.1L236.2 75.4L237.6 75.2L236.8 74.8L236.7 74.6L237.0 74.5L238.9 75.5L240.1 75.7L240.9 75.4L240.8 75.1L239.4 74.8L238.2 74.9L237.3 74.4L237.7 74.4L236.9 73.8L238.1 73.9L239.2 73.7L238.9 73.4L240.2 73.4L241.4 74.1L242.9 73.9L242.1 74.6L244.1 74.1L243.5 75.4L243.0 76.0L243.6 76.6L244.7 76.5L244.6 76.8L245.2 76.7L245.6 76.9L245.5 77.3L244.6 77.4L242.9 77.2L244.3 78.0L244.6 78.3L244.7 78.1L243.9 77.4L245.6 77.4L246.0 76.6L245.4 75.7L244.9 75.4L245.4 74.7L247.3 74.5L249.5 73.5L250.8 73.1L250.3 73.1L250.2 72.4L249.7 72.1L249.2 72.7L248.1 72.8L247.7 72.6L247.8 72.4L249.1 71.8L248.7 71.7L248.7 71.3L250.3 71.1L249.8 71.5L250.0 71.6L250.9 71.2L250.6 71.1L250.6 70.9L248.6 71.0L247.6 70.5L247.1 70.6L244.1 70.1L242.5 69.0L242.5 68.7L243.2 68.2L244.3 68.1L244.0 68.0L244.3 67.8L243.3 67.9L242.5 67.5L242.7 66.8L242.6 66.7L242.9 66.5L242.8 66.4L243.8 65.9L245.2 66.1L245.6 65.7L244.5 65.6L244.4 65.4L246.1 64.6L247.7 64.4L248.5 65.0L250.0 65.1L250.0 65.3L251.9 66.1L252.3 66.8L252.0 67.4L253.7 67.9L254.5 68.6L254.5 68.8L255.3 68.7L255.8 69.1L255.0 69.2L253.8 68.9L253.3 69.3L254.7 69.5L252.3 70.4L253.8 70.4L254.9 70.8L256.8 70.5L256.2 70.8L258.9 71.0L258.2 71.0L257.6 71.4L256.7 71.4L258.0 71.9L258.7 72.4L258.5 73.5L259.3 74.0L260.3 73.4L260.9 72.1L261.9 71.5L262.5 71.4L265.2 72.6L265.8 73.6L265.8 73.9L265.4 74.1L264.7 73.8L264.4 74.0L264.5 74.8L264.8 75.3L266.7 76.4L267.0 76.8L269.2 76.0L269.6 75.2L270.8 74.5L271.4 73.6L271.5 73.0L272.0 72.7L273.7 72.7L273.0 72.5L273.7 71.9L272.3 71.5L272.2 70.7L272.0 70.5L272.1 70.1L272.0 70.0L275.1 70.0L276.9 70.3L280.3 70.5L280.0 70.8L279.3 70.9L280.5 71.1L280.7 71.5L281.5 71.4L283.0 71.7L283.1 71.8L281.4 72.4L283.0 72.5L283.3 72.8L283.2 73.0L281.6 73.5L280.8 73.4L279.9 73.6L280.7 74.3L281.3 74.2L281.1 74.7L281.2 74.9L283.2 76.0L283.2 76.4L282.8 77.1L281.5 77.4L280.6 78.0L277.6 78.9L277.1 78.9L276.0 78.0L275.1 77.9L275.0 77.7L275.3 77.7L274.6 77.4L273.7 77.2L273.0 77.5L274.0 77.5L275.4 78.1L276.5 79.1L276.5 79.3L276.3 79.3L275.2 79.1L274.7 79.4L274.3 79.3L273.1 79.0L271.7 78.4L268.8 78.5L268.7 78.8L268.8 78.9L270.4 79.3L270.8 79.6L267.8 81.3L266.8 81.6L265.4 81.5L263.3 80.7L260.7 80.0L260.1 80.0L260.3 80.2L256.2 80.0L257.2 80.3L257.2 80.1L257.4 80.1L260.2 80.4L262.7 81.5L267.9 81.9L267.9 82.3L267.3 82.9L265.1 84.5L263.2 85.0L262.1 84.7L262.3 85.1L261.0 84.9L260.5 84.6L259.9 84.7L260.4 85.1L259.6 85.1L260.0 85.5L259.6 85.8L257.8 86.1L254.9 85.6L254.7 85.5L253.8 85.6L250.1 84.6L250.4 84.9L250.2 85.2L250.5 85.4L251.3 85.4L251.0 85.2L254.2 85.8L253.4 86.2L255.1 85.8L258.1 86.8L258.1 87.4L257.9 87.7L256.1 88.1L254.6 88.0L253.7 88.1L253.9 88.3L254.8 88.7L253.2 88.8L252.6 89.2L253.3 89.7L251.5 89.2L252.3 89.6L251.8 89.8L252.0 89.9L251.8 90.0L251.1 90.1L251.3 90.3L251.1 90.4L250.4 90.3L251.2 90.8L249.6 91.5L249.6 91.9L249.1 92.0L249.2 92.4L248.0 93.8L247.3 94.0L247.6 94.3L247.2 95.5L247.2 97.2L247.0 97.7L246.8 97.7L248.6 98.6L248.4 99.7L249.0 98.6L251.5 98.6L253.5 102.2L253.0 103.0L252.5 103.3L253.4 103.0L253.9 102.9L253.7 103.1L257.0 102.4L258.4 102.5L260.6 103.1L263.1 103.5L265.1 104.4L266.7 105.6L271.5 106.7L272.8 107.3L272.4 108.0L273.2 107.5L276.2 107.4L278.7 107.6L280.3 108.0L280.7 108.7L280.2 110.2L281.0 111.3L280.9 112.7L280.6 113.3L282.4 114.8L282.4 115.1L281.8 115.4L282.8 115.4L284.9 116.6L285.5 117.5L284.4 118.2L285.4 117.7L286.4 117.8L287.1 118.1L288.4 119.1L287.4 118.2L287.5 117.6L288.0 117.1L288.5 116.9L289.2 117.3L289.6 118.0L289.7 117.5L290.0 117.3L289.4 116.5L290.8 115.3L290.6 115.2L290.5 114.7L290.0 114.3L290.1 113.7L289.6 113.3L289.1 111.7L289.2 111.3L289.5 111.2L289.1 111.0L289.3 110.8L288.7 110.5L288.9 110.4L288.4 110.1L287.4 109.1L290.7 108.2L292.6 107.5L295.3 105.7L295.7 105.1L295.9 104.4L295.8 102.6L295.0 101.1L294.2 100.4L293.2 99.9L290.7 98.8L290.9 98.2L292.6 96.9L292.4 96.7L292.7 96.4L292.7 96.2L293.7 96.4L293.4 96.1L293.8 95.9L293.7 95.5L293.9 95.3L293.1 95.1L293.5 95.0L292.8 94.2L293.3 93.9L292.6 93.7L293.1 93.2L291.5 93.2L292.6 92.3L292.7 91.6L293.3 91.3L291.9 90.6L291.6 89.9L291.6 89.5L292.3 89.1L293.7 88.7L297.8 89.4L298.2 89.5L297.9 89.7L299.1 89.4L301.0 89.9L300.8 89.7L300.9 89.6L303.5 89.0L305.6 89.9L306.2 89.9L306.3 90.1L305.9 90.6L306.7 90.4L307.4 90.6L307.9 91.0L307.4 91.2L308.4 91.0L309.0 91.2L309.0 91.3L308.4 91.6L308.9 91.7L308.7 91.9L309.5 92.3L311.4 92.6L312.6 92.6L313.4 93.1L314.1 93.0L314.3 92.6L314.7 92.7L314.9 93.2L314.3 93.6L314.0 94.1L314.0 94.5L314.3 94.8L314.2 95.1L311.6 95.3L314.0 95.5L314.5 96.2L314.2 96.7L314.2 97.0L315.1 97.1L314.8 97.4L314.9 97.7L314.6 98.2L314.3 98.4L313.9 98.0L313.7 98.3L312.9 98.5L313.9 98.7L315.3 98.2L316.8 98.2L317.7 98.6L318.1 99.2L317.7 100.1L315.9 100.7L317.6 100.4L318.2 99.5L318.6 99.2L319.0 99.7L318.5 100.1L319.3 99.4L319.5 100.5L319.8 99.9L322.1 99.2L323.0 98.4L323.8 98.8L324.0 99.4L324.2 99.0L323.9 98.4L324.4 98.3L324.2 98.1L324.8 98.0L324.7 97.8L325.6 97.8L325.1 97.6L324.8 97.4L325.0 97.4L325.3 97.0L325.6 97.1L325.4 96.7L326.6 96.9L325.6 96.5L325.4 96.2L325.5 95.9L326.6 95.9L326.2 95.8L326.2 95.6L327.2 94.5L328.0 94.6L328.2 94.9L327.3 95.3L328.6 95.2L328.8 95.4L328.7 96.0L329.2 95.8L330.0 96.6L329.5 96.9L329.9 97.0L329.9 97.2L330.6 97.1L330.9 97.4L330.3 97.7L329.4 97.8L331.3 97.7L331.2 97.8L331.4 98.1L331.2 98.3L331.9 98.2L332.3 98.8L330.6 99.6L331.4 99.3L331.6 99.4L333.1 99.3L332.5 100.0L331.3 100.5L333.4 100.1L333.9 100.6L334.8 100.7L334.9 100.8L334.7 101.1L334.8 101.3L334.8 101.5L333.3 101.8L334.9 102.0L335.1 102.1L334.7 102.4L335.7 102.6L336.4 103.0L336.3 103.9L334.5 103.8L333.7 103.7L333.9 103.5L333.3 103.6L335.4 104.3L334.6 104.5L334.8 104.6L336.2 104.7L335.4 104.9L335.4 105.0L336.4 105.1L336.5 105.5L336.1 105.7L336.8 105.8L337.1 106.0L338.0 105.8L338.5 106.3L338.7 106.1L339.1 106.2L338.9 106.5L339.5 107.0L338.4 108.1L339.4 107.6L340.6 107.4L340.8 107.7L341.5 107.8L340.4 108.7L342.0 107.7L342.7 107.8L343.3 108.6L344.3 108.8L345.4 108.5L345.8 108.9L346.9 109.3L346.1 109.8L344.9 109.9L344.2 110.2L343.6 110.7L342.9 110.7L341.3 111.2L340.5 111.2L339.8 111.5L339.6 111.8L338.9 111.7L339.7 112.1L339.2 112.4L339.3 112.5L339.1 112.7L343.6 110.9L345.5 110.6L344.5 110.5L344.4 110.4L344.5 110.3L346.9 110.4L347.6 111.3L346.6 111.8L347.1 112.2L348.4 111.5L349.3 111.4L350.8 112.2L351.2 112.8L351.0 113.4L351.1 113.7L351.0 114.1L351.2 114.3L349.8 114.6L351.3 114.7L351.5 114.9L351.3 115.0L350.6 114.9L351.5 115.5L350.6 116.1L348.1 117.4L346.8 117.3L345.1 117.7L344.0 117.8L342.2 119.1L339.8 120.5L337.8 120.5L335.4 120.8L334.9 120.5L332.8 120.3L331.4 120.5L329.7 120.3L326.0 120.3L322.7 120.6L321.5 121.1L320.3 122.8L317.9 123.2L318.1 123.3L317.2 123.5L316.2 124.1L315.0 125.3L314.2 125.8L310.6 125.1L313.4 125.7L313.9 126.0L313.3 126.9L312.1 127.8L311.5 128.5L310.0 129.4L307.5 130.0L306.2 130.7L305.4 130.9L304.1 132.1L303.4 132.2L302.6 132.7L301.8 132.6L302.7 132.9L302.7 133.1L298.9 134.6L296.1 136.4L295.1 137.5L289.7 137.7L288.9 138.0L289.2 138.4L289.3 139.1L289.6 139.4L289.2 139.7L286.0 140.8L283.3 141.2L280.2 142.6L279.5 142.6L278.6 142.2L278.3 141.8L278.3 141.4L278.5 141.0L279.9 140.1L280.2 139.0L281.0 137.7L279.9 133.1L277.1 131.9L277.4 131.4L277.0 131.1L276.1 131.2L275.8 130.8L275.6 130.0L274.5 130.2L273.9 129.8L273.7 129.1L264.3 125.5L261.5 126.3L260.3 126.3L259.8 126.0L258.0 126.0L257.6 125.7L256.0 126.1L254.7 125.5L254.2 125.4L253.6 125.6L253.3 125.1L252.0 124.7L251.0 124.7L250.1 124.9L249.2 124.6L247.7 124.4L247.2 123.7L247.1 122.9L246.3 122.7L246.2 123.7L172.6 123.7L172.2 123.5L171.8 123.7L171.8 123.4L171.5 123.4L171.4 123.0L172.1 122.9L172.3 122.7L172.0 122.9L171.3 122.8L171.5 121.9L171.1 122.2L171.1 122.5L170.6 122.7L169.6 122.4L169.3 122.1L169.4 121.8L169.8 122.2L170.4 121.9L170.0 122.0L169.7 121.8L169.6 121.2L169.9 120.9L169.8 120.7L169.5 120.6L169.7 120.9L169.4 121.4L168.6 121.7L168.0 121.6L167.2 121.1L166.5 120.0L167.0 119.5L167.0 118.9L166.5 119.8L165.4 119.8L165.2 119.4L165.0 119.9L163.7 119.8L162.8 119.6L164.3 119.3L162.6 119.4L163.0 119.0L162.6 118.9L162.6 118.4L162.3 118.8L161.2 118.9L160.4 118.7L159.4 118.1L159.5 117.6L160.2 117.0L162.2 116.7L160.4 116.7L159.4 117.3L159.0 116.5L159.4 116.0L159.0 116.0L159.2 115.5L160.7 114.9L162.1 115.8L161.5 115.2L160.8 114.8L160.8 114.6L161.5 114.1L161.3 113.8L161.2 114.3L159.9 115.0L159.1 115.3L158.4 116.5L157.7 115.5L158.6 115.1L158.5 114.8L158.8 114.6L157.9 115.0L158.5 113.6L157.7 113.8L157.5 113.7L157.3 113.0L156.9 112.7L155.8 112.4L155.5 112.0L155.9 111.6L156.4 111.6L156.3 111.9L157.2 112.3L158.3 112.3L158.9 112.7L158.1 112.1L157.3 112.1L156.9 111.9L156.6 111.5L157.2 111.2L156.8 111.0L156.1 111.2L155.4 111.7L155.3 112.3L154.5 112.7L153.8 112.3L153.6 112.0L152.4 111.5L153.1 110.9L153.2 110.5L154.3 110.2L153.1 110.3L152.2 109.7L152.4 109.1L154.5 107.0L154.1 107.1L153.9 106.8L153.8 107.4L153.2 108.1L153.1 107.9L153.4 107.3L153.1 106.4ZM207.2 47.3L208.4 47.7L208.4 48.0L208.0 48.1L205.6 48.2L203.5 47.9L202.6 48.2L201.0 48.0L198.2 48.2L197.9 48.1L199.1 47.7L202.1 47.5L204.3 47.0L205.6 47.0ZM205.4 48.7L207.7 48.8L207.3 49.0L204.4 49.4L206.2 49.5L206.4 49.7L206.1 50.2L204.8 50.4L200.3 50.6L198.2 50.1L198.1 50.0L198.3 49.9L197.9 49.4L198.2 49.2L200.5 48.9ZM191.9 50.6L192.0 50.8L189.8 51.2L191.2 51.7L190.0 51.8L190.8 52.3L190.1 52.5L188.0 52.7L187.9 53.1L187.4 53.4L186.7 53.4L185.4 53.0L185.4 52.6L185.9 52.1L185.7 52.0L184.5 52.2L184.1 52.7L183.2 52.8L183.7 53.1L182.7 53.7L182.2 53.8L181.1 53.2L180.9 53.4L181.0 53.7L180.7 53.8L181.3 54.1L180.2 54.5L178.9 54.5L177.7 53.6L177.3 54.0L176.8 54.1L174.9 54.0L173.6 54.2L173.0 54.1L173.2 53.9L173.1 53.7L172.3 53.7L173.5 53.1L175.8 52.9L182.4 50.7L185.3 50.5L188.4 50.6L188.8 50.5L187.9 50.3L189.3 50.1ZM211.2 53.9L212.4 53.9L212.7 54.1L211.9 54.6L214.1 54.4L214.5 54.5L214.9 54.9L215.0 54.6L215.5 54.6L215.0 54.3L215.5 54.0L216.3 53.9L218.3 54.2L218.7 54.9L217.4 56.3L214.5 56.9L212.5 56.7L210.7 56.8L209.8 56.5L208.0 57.0L205.6 57.1L204.2 57.6L199.9 58.2L196.9 58.1L195.3 57.7L195.0 57.5L195.2 57.4L199.1 56.7L202.2 56.6L203.8 56.2L203.9 56.1L203.8 56.0L200.8 56.3L199.7 56.1L198.8 56.4L196.8 56.5L196.4 56.4L196.4 56.0L197.4 55.6L196.3 55.7L196.0 55.5L195.6 56.0L194.6 56.0L195.0 56.2L194.8 56.4L193.3 56.7L192.2 56.4L191.4 56.7L189.4 56.2L188.0 56.3L186.7 56.1L186.4 56.0L187.3 55.5L190.5 55.4L193.0 54.9L189.5 55.2L187.6 55.0L188.5 54.7L193.4 54.4L189.8 54.4L188.9 54.2L189.2 54.0L189.1 53.8L190.1 53.6L193.9 53.6L191.1 53.4L191.3 53.1L191.8 53.0L193.3 52.8L195.5 52.9L195.8 53.3L196.5 53.6L198.2 53.4L199.5 53.6L201.7 54.2L201.2 54.5L202.5 54.5L203.3 55.1L203.9 55.3L209.1 55.4L209.6 55.2L209.5 54.9L207.0 54.3L208.1 54.0L208.2 53.8L206.1 53.3L205.8 53.1L208.4 52.1L209.8 52.0L210.8 52.2L210.3 52.6L210.6 53.0L211.5 53.2L211.7 53.5L211.0 53.8ZM194.6 62.9L197.1 62.7L197.3 62.6L197.4 62.3L197.9 62.0L199.3 61.9L203.3 62.6L203.1 62.9L201.6 63.5L202.2 63.6L203.2 63.2L203.3 63.2L203.3 63.5L203.6 63.5L204.6 63.0L206.1 62.7L206.1 62.4L205.2 62.2L204.8 62.0L204.9 61.8L206.6 61.9L210.0 63.0L211.5 65.1L212.5 65.4L213.7 64.9L213.7 64.7L213.9 64.7L212.8 64.0L211.4 61.4L212.2 61.3L211.8 61.1L211.9 60.9L214.4 61.3L214.8 61.1L216.0 61.3L217.8 61.8L218.9 62.4L219.4 63.3L220.3 64.5L221.6 65.5L221.7 66.0L221.2 66.6L221.3 66.8L223.8 67.9L225.1 68.2L225.3 68.2L225.2 67.9L228.0 68.8L228.9 68.8L229.2 69.2L230.4 69.2L230.7 69.5L230.9 70.0L230.8 70.3L230.6 70.4L229.8 70.3L229.4 69.9L228.9 70.3L227.4 70.0L226.4 70.3L226.6 70.5L226.3 70.7L224.2 70.4L225.2 70.9L225.0 71.6L226.8 70.9L227.6 70.9L228.1 71.0L227.8 71.3L227.9 71.5L228.6 71.7L228.4 72.1L225.6 72.6L219.7 72.3L219.5 72.2L219.9 71.9L217.0 71.7L216.4 71.6L216.2 71.1L215.6 71.0L213.5 72.1L211.0 72.3L208.1 73.0L198.3 73.4L197.0 72.5L197.1 72.2L196.8 71.6L191.7 71.4L189.3 71.0L187.7 70.1L187.5 69.4L189.2 69.1L194.4 68.8L199.6 69.0L202.3 68.8L201.0 68.4L196.6 67.8L190.7 68.0L186.4 67.9L184.6 67.3L184.3 67.1L184.6 66.9L185.8 66.6L191.0 66.0L190.5 65.9L190.7 65.8L192.5 65.7L191.8 65.6L185.5 66.0L184.7 65.8L186.0 65.3L183.8 65.3L182.7 65.0L182.8 64.4L184.8 63.7L184.0 63.3L184.3 63.0L186.5 62.3L189.1 61.7L194.3 60.9L195.2 61.0L195.7 61.2L195.9 61.9ZM180.7 59.0L182.1 58.7L182.4 59.2L183.9 58.6L186.6 58.6L191.6 60.1L192.3 60.5L191.9 60.7L182.5 62.7L181.3 63.6L179.5 63.9L178.8 65.4L178.3 65.7L176.1 66.0L175.3 65.8L174.2 66.3L171.7 66.7L171.0 66.4L170.2 65.7L169.3 65.2L165.9 64.5L164.4 64.5L164.6 64.0L165.1 63.9L165.0 63.7L166.7 62.9L166.6 62.7L166.7 62.2L167.8 62.0L167.2 61.7L167.2 61.5L169.9 59.8L168.8 59.5L167.5 58.3L176.0 57.8L181.2 58.6ZM314.7 36.0L322.9 36.2L321.8 36.5L317.4 36.9L320.3 36.9L324.7 36.5L325.9 36.6L326.7 36.3L328.0 36.6L330.3 36.5L330.7 36.6L330.3 36.8L331.8 37.2L331.3 37.5L333.4 37.3L335.5 37.4L336.5 37.6L336.8 37.7L336.6 37.9L334.2 38.5L330.4 39.0L322.3 39.6L321.6 39.9L316.8 40.4L317.8 40.5L324.7 39.9L327.3 39.9L327.1 40.1L317.0 42.0L314.5 42.8L313.0 42.8L311.4 42.4L312.8 43.1L312.6 43.2L307.9 43.5L311.8 43.5L311.3 43.8L309.7 44.0L310.4 44.2L309.6 44.4L306.8 44.6L301.6 44.1L300.9 44.2L301.2 44.3L304.1 44.4L304.8 44.8L304.4 45.1L298.7 45.3L294.9 45.0L298.4 45.7L301.4 45.8L301.2 46.2L299.4 46.3L297.6 46.1L290.4 46.2L292.3 46.5L296.7 46.3L301.5 47.1L301.2 47.3L300.3 47.5L296.2 47.6L299.5 48.1L297.4 49.0L292.0 49.1L291.8 49.3L291.8 50.2L290.7 50.6L285.1 50.7L282.2 50.2L283.3 50.6L281.2 50.7L281.8 51.0L283.7 50.8L286.1 51.1L288.0 51.0L288.4 51.1L288.6 51.3L288.5 51.6L288.7 51.7L289.9 51.8L291.2 51.6L292.0 51.9L292.0 52.1L291.2 52.6L288.0 53.3L284.8 53.6L284.0 53.5L284.4 53.1L284.1 52.9L282.1 52.8L279.9 52.2L280.6 52.6L280.7 52.9L276.3 52.9L275.4 52.3L275.3 53.2L273.0 53.3L270.4 53.0L269.5 52.6L268.9 53.1L267.1 52.9L266.7 52.6L266.7 53.1L264.3 53.0L264.0 52.1L263.7 52.4L263.9 53.0L261.1 52.8L261.3 52.0L264.3 51.2L268.5 51.0L266.4 50.5L265.5 50.0L265.1 49.7L266.0 49.4L268.0 49.2L269.6 49.4L271.8 50.3L274.0 50.6L277.0 50.4L279.6 49.2L279.7 49.0L279.5 49.0L277.5 49.9L276.6 50.1L274.7 50.1L273.7 50.2L272.6 50.1L272.6 49.5L271.9 49.1L274.4 48.4L275.4 48.5L273.6 48.3L273.9 47.6L273.3 48.1L271.8 48.7L270.1 48.7L270.9 48.0L268.2 48.6L266.5 48.5L266.7 47.9L268.5 46.9L273.3 46.6L277.9 46.9L278.7 46.8L280.9 46.7L282.0 46.4L280.2 46.6L274.9 46.4L274.5 46.2L275.0 46.0L277.1 46.2L275.5 45.8L272.6 44.6L270.6 44.5L269.5 44.2L269.0 43.5L269.3 43.1L269.8 43.0L276.7 43.2L282.2 44.6L285.4 44.8L286.3 44.6L284.0 44.6L279.5 43.3L278.7 42.9L284.1 42.6L291.0 41.8L295.0 41.5L290.1 41.3L291.2 40.8L295.0 40.1L292.1 40.3L290.0 40.8L288.8 40.9L287.3 41.6L284.0 42.1L279.0 42.3L280.7 41.8L277.6 41.9L275.4 42.4L272.9 42.4L269.2 42.2L269.1 42.1L269.5 41.9L272.7 41.2L277.9 40.8L271.3 41.1L267.1 42.1L266.1 42.1L262.5 41.6L262.0 41.4L262.2 41.4L269.4 41.1L273.5 40.5L267.3 41.0L261.0 41.1L260.1 40.9L260.1 40.8L262.1 40.6L260.9 40.4L263.7 39.9L266.4 39.8L264.1 39.7L259.2 40.2L258.4 40.1L258.5 40.0L260.5 39.6L258.3 39.5L256.6 39.7L255.5 39.6L257.5 39.1L261.7 38.8L265.2 38.4L268.0 38.7L269.0 38.5L271.6 38.7L273.2 38.7L269.0 38.1L273.6 37.5L277.1 37.8L279.6 38.4L280.5 38.4L279.3 38.1L279.9 38.0L288.2 39.0L286.3 38.5L282.8 38.1L280.1 37.6L282.2 37.3L281.0 37.0L284.4 37.1L283.5 36.7L284.0 36.6L290.0 36.9L287.1 36.5L286.3 36.3L287.0 36.2L293.4 36.3L297.3 37.2L298.5 37.1L298.3 37.0L294.3 36.0L301.6 36.0L304.6 36.6L306.2 36.8L304.2 36.3L304.5 36.0L305.8 35.8L308.0 35.8L310.8 36.3L309.5 36.0L310.4 35.8L313.4 35.7ZM245.4 49.5L250.4 49.5L251.7 49.8L251.1 49.9L250.5 50.3L244.0 50.3L243.3 50.0L243.5 49.7ZM250.6 56.6L250.8 57.0L250.5 57.5L247.9 57.6L245.9 57.2L244.4 57.1L242.4 56.6L243.0 56.1L243.5 56.0L243.7 55.7L244.1 55.5L247.0 55.0L248.2 55.1L249.6 55.6L250.7 56.3ZM233.3 59.4L235.6 59.9L239.5 59.5L241.0 59.8L241.3 60.1L239.7 60.5L240.4 60.6L240.7 60.7L240.6 60.8L239.2 61.1L237.7 61.7L237.5 61.9L239.6 61.8L240.5 62.0L240.3 62.2L241.1 62.4L241.0 62.8L242.6 62.6L242.8 63.0L242.7 63.3L241.9 63.6L242.4 63.9L242.0 64.3L242.3 64.5L242.4 64.8L239.8 65.4L238.2 65.3L237.9 65.1L237.8 64.8L237.4 65.0L238.0 65.5L238.1 65.8L236.9 66.2L235.6 66.0L234.0 65.0L231.7 64.0L230.1 63.6L228.7 63.6L228.1 63.1L226.2 62.5L226.1 62.4L226.5 61.9L227.5 61.6L228.2 61.7L229.9 62.5L232.0 62.4L232.3 61.9L233.0 62.1L233.1 61.9L232.7 61.6L231.9 61.5L231.9 61.3L232.4 61.1L233.8 61.3L232.4 60.9L231.0 61.1L229.3 60.6L230.7 60.3L231.9 60.7L231.7 60.3L230.8 60.0L230.8 59.8L232.0 59.6L233.4 59.8L233.6 59.6L232.7 59.5ZM273.5 81.8L274.7 81.3L275.8 81.9L277.4 82.1L278.1 82.5L281.2 83.4L281.9 83.9L282.2 84.5L282.2 84.6L281.6 85.0L284.5 84.8L285.1 85.2L284.9 85.3L286.0 85.5L283.9 86.4L280.3 85.8L280.1 85.2L278.6 85.0L278.5 84.6L277.9 84.7L277.1 84.9L276.7 85.5L275.2 86.1L274.3 86.8L272.3 87.3L272.0 87.2L271.3 85.8L267.6 86.1L267.5 85.9L268.2 85.3L270.0 84.7L269.7 83.6L270.2 82.4L270.5 81.1L271.2 80.3L271.9 80.1L272.7 80.4L273.1 80.8L272.7 81.1L273.2 81.3ZM239.5 52.9L239.4 53.2L239.9 53.6L239.9 53.8L239.6 54.1L239.7 54.5L239.0 54.7L240.2 54.9L240.4 55.6L239.6 55.4L239.0 55.6L239.1 56.0L239.6 56.3L239.2 56.4L238.5 56.2L238.7 56.5L235.1 56.5L234.3 56.7L232.6 56.6L232.0 56.2L232.9 56.0L231.4 55.8L231.4 55.6L235.5 54.9L226.6 55.3L225.9 55.1L227.3 54.7L227.6 54.4L230.0 54.7L230.7 54.6L229.9 54.6L229.3 54.3L229.5 54.1L228.5 54.0L228.4 53.8L229.2 53.5L227.6 53.4L228.6 52.9L229.8 53.0L230.5 53.5L233.7 54.3L234.2 54.2L233.0 53.8L234.6 53.7L232.2 53.5L233.4 53.3L231.1 53.0L231.0 52.9L231.1 52.7L233.8 52.5L235.5 52.9L236.3 52.9L235.9 52.5L236.8 52.3ZM224.2 45.5L225.6 45.8L226.3 46.1L226.1 46.4L226.5 46.7L227.0 46.3L228.8 46.2L230.6 46.5L230.3 46.9L232.2 46.8L233.3 47.1L234.4 47.5L233.7 47.8L234.0 48.2L235.6 48.6L236.0 48.9L235.6 49.3L233.5 49.5L231.8 49.2L230.5 48.4L227.8 48.2L226.4 48.3L225.9 48.1L226.0 48.0L222.8 48.3L220.6 48.0L220.0 47.7L220.2 47.5L223.8 47.5L224.0 47.4L223.8 47.3L222.6 47.3L224.3 47.0L222.2 46.9L223.0 46.6L222.3 46.4L220.3 46.9L220.1 46.7L220.7 46.3L218.5 46.2L218.5 45.9L218.8 45.6ZM255.0 40.9L256.6 41.6L258.2 42.0L258.3 42.2L260.4 42.5L262.0 42.5L262.3 42.6L262.1 42.7L262.3 42.8L262.1 43.1L263.0 43.3L264.8 43.5L264.3 43.2L263.7 43.1L263.6 42.8L263.9 42.7L266.2 42.8L266.3 43.3L265.5 43.5L267.5 43.7L268.1 44.1L267.6 44.6L267.2 44.9L269.8 44.7L270.6 45.1L271.6 44.8L273.2 45.6L268.1 46.4L267.8 46.7L266.4 47.2L265.5 47.0L265.5 46.6L265.8 46.3L265.2 46.4L264.9 46.5L264.9 47.0L264.7 47.2L265.3 47.3L265.4 47.5L264.9 47.7L263.4 47.4L263.7 47.9L263.1 48.5L262.4 48.4L259.9 47.4L259.8 47.5L261.0 48.2L261.3 48.5L259.2 48.1L258.3 48.1L259.1 48.5L258.4 48.5L254.9 48.3L252.9 47.9L252.4 47.7L252.7 47.7L255.0 47.5L251.3 47.4L250.3 47.0L251.6 46.9L249.6 46.7L248.9 46.4L252.4 46.0L253.2 45.6L256.5 45.4L254.0 45.4L252.5 45.2L249.5 45.6L249.0 45.5L249.5 45.4L249.0 45.3L246.4 45.6L244.7 45.3L244.9 45.0L247.9 44.6L248.3 44.5L244.4 44.6L242.8 44.2L241.9 43.4L247.6 43.7L247.8 43.4L248.6 43.3L245.6 43.4L244.9 43.2L243.9 43.2L242.9 43.0L243.7 42.8L245.2 42.8L243.6 42.4L243.6 42.0L244.2 41.9L246.1 42.0L247.0 42.3L249.5 42.3L245.3 41.6L245.9 41.2L246.7 41.1L251.2 40.9L251.4 40.8L250.9 40.7L248.8 40.6L248.7 40.4L248.9 40.3L251.9 40.3L254.1 40.6ZM248.5 51.7L249.8 51.7L251.4 52.1L251.5 52.4L250.6 52.9L252.0 52.5L256.5 52.3L258.6 52.8L256.3 52.8L256.2 52.9L261.9 53.3L262.0 53.5L261.6 53.6L256.2 53.5L259.3 54.0L260.8 54.5L261.9 54.6L262.1 54.7L262.0 54.9L260.9 55.2L261.9 55.2L262.9 55.5L263.2 55.4L263.1 55.1L263.6 55.0L264.8 55.3L266.1 55.2L266.6 55.4L267.3 55.1L268.5 55.4L270.8 55.6L270.9 55.5L270.5 55.4L270.7 55.3L274.4 55.0L276.2 54.6L278.0 54.7L280.9 54.5L283.3 54.7L284.0 55.0L285.8 55.0L286.3 55.2L286.0 55.4L287.6 55.5L288.0 56.0L285.6 56.6L287.6 56.6L288.3 56.9L286.8 57.1L285.7 56.9L286.3 57.2L285.9 57.7L283.4 57.8L281.5 58.0L278.9 57.8L278.4 57.5L278.4 57.1L277.3 56.9L277.8 57.3L277.2 57.7L274.9 57.9L273.2 57.7L273.0 57.9L272.2 57.7L271.2 58.0L268.7 57.8L268.9 58.0L268.6 58.0L264.2 58.0L263.8 57.8L264.4 57.2L263.9 57.1L263.1 57.5L262.8 57.2L262.2 57.3L262.1 57.6L261.2 57.8L258.5 57.7L257.4 57.4L257.7 57.1L257.0 57.3L257.0 57.6L255.9 57.6L254.8 57.2L254.2 56.5L254.5 56.3L253.6 55.9L253.6 55.6L254.5 55.0L254.2 54.5L251.8 53.2L250.2 53.4L245.9 53.4L243.9 52.8L244.9 52.6L244.1 52.6L241.7 52.2L241.7 52.0L242.9 52.0L241.9 51.8L241.8 51.7L242.0 51.6L244.4 51.3ZM243.5 47.6L245.2 47.6L246.9 47.9L247.0 48.0L245.8 48.4L246.8 48.7L246.1 49.0L241.4 49.4L241.2 49.3L241.3 49.2L239.6 48.7L241.5 48.5L239.1 48.3L238.5 48.1L237.8 47.7L238.5 47.5L237.8 47.0L238.1 46.9L240.3 46.9L242.7 47.2ZM251.5 58.8L254.1 59.3L257.1 59.2L258.8 59.5L259.1 59.6L259.0 59.7L256.7 61.0L255.9 61.2L256.2 61.3L256.1 61.4L254.4 62.5L248.8 62.4L249.9 62.7L250.6 63.1L250.5 63.3L249.7 63.7L249.2 64.3L246.2 64.3L246.0 63.1L245.1 62.1L245.0 60.0L245.6 59.9L247.5 60.1L246.3 59.6L246.3 59.3L246.7 59.1ZM240.2 70.5L240.7 70.4L243.2 71.2L244.7 72.4L245.1 72.6L245.7 72.4L246.0 72.6L242.4 73.5L240.1 73.3L238.0 72.8L237.8 72.5L236.8 72.6L236.3 72.3L235.8 72.5L234.8 72.3L234.5 72.0L234.8 71.8L236.2 71.7L237.5 71.3L237.2 70.9L237.5 70.9L237.2 70.7L238.6 71.0L237.9 70.5L238.1 70.1L239.2 69.9L240.2 70.2ZM337.1 131.6L337.7 131.5L337.2 131.7L337.4 131.8L337.1 132.1L337.2 132.2L338.0 132.1L338.8 131.5L338.0 131.5L338.5 131.3L338.7 130.9L339.2 130.6L339.4 130.9L340.4 131.0L340.2 131.4L340.5 131.5L339.0 132.3L338.2 132.5L336.6 132.5L336.1 132.2L336.0 131.6L336.2 131.0L337.7 129.4L338.7 128.8L338.9 128.8L339.1 129.4L338.7 130.7L338.5 131.0ZM321.0 133.6L320.4 133.6L320.1 133.3L320.2 132.4L319.2 132.1L319.2 128.6L318.0 128.0L316.2 128.3L315.9 128.1L315.9 127.7L315.4 127.7L313.3 129.6L313.2 130.3L312.7 130.8L312.5 131.7L311.5 132.6L311.5 132.9L311.2 133.0L311.0 133.3L310.7 133.1L310.3 133.3L309.8 133.3L309.3 134.0L300.8 134.0L303.8 132.9L304.9 131.4L307.7 130.0L310.0 129.5L311.9 128.8L314.7 126.4L316.5 125.3L318.0 124.7L322.4 123.4L325.3 123.0L327.1 123.2L328.6 123.9L328.8 124.2L328.0 124.1L328.7 124.5L328.4 125.2L327.6 125.3L327.1 125.8L326.0 126.2L324.2 125.8L323.8 126.0L322.8 126.0L322.1 126.2L323.0 126.1L324.4 126.5L325.0 127.1L326.7 126.7L326.5 126.8L327.5 127.0L327.1 127.4L326.9 127.9L325.8 128.6L327.1 128.7L326.9 129.1L327.2 129.6L327.4 129.7L327.6 130.5L327.9 130.8L329.6 131.0L329.8 131.1L329.2 131.4L330.1 131.8L330.6 131.7L331.2 132.1L332.8 132.1L332.7 132.3L333.4 132.4L334.8 131.8L335.3 132.3L336.0 132.2L336.4 132.5L336.6 132.9L336.1 133.1L337.2 133.2L331.2 134.9L330.4 134.8L330.5 135.2L330.4 135.3L329.8 135.3L329.3 134.9L329.1 135.3L328.9 135.1L328.6 135.2L328.4 135.4L328.6 135.7L327.0 136.9L326.4 137.3L326.0 137.3L325.8 137.4L325.7 137.7L325.4 137.8L324.7 137.7L324.3 137.1L324.1 137.1L323.9 137.2L323.7 137.1L323.5 136.2L323.7 135.6L324.4 135.1L323.6 135.5L323.8 135.3L325.0 134.8L325.3 134.6L324.7 134.8L324.9 134.6L326.9 133.7L328.1 133.3L328.1 133.1L328.5 133.2L328.4 133.6L329.0 133.9L328.8 133.6L329.1 133.4L331.0 133.1L327.7 132.9L327.3 133.2L327.0 133.1L327.1 132.8L328.5 131.8L328.0 131.9L327.6 131.6L327.8 131.9L327.3 132.4L324.3 133.4L323.7 133.2L323.9 132.9L323.5 133.1L323.6 133.4L322.8 133.8L322.6 133.6L321.7 133.8L321.6 133.6ZM352.1 117.2L351.8 117.5L350.6 117.7L350.7 118.0L351.2 118.0L351.2 118.4L348.7 121.1L348.4 121.7L348.5 122.1L350.2 120.8L350.3 120.9L350.2 121.3L350.9 121.1L352.0 121.2L350.3 122.1L351.0 122.0L351.0 122.2L350.4 122.5L351.2 122.4L351.5 122.6L352.3 122.4L352.4 122.7L352.7 122.4L352.8 122.6L352.4 123.5L352.9 123.1L353.4 123.0L354.7 122.3L354.8 122.8L355.2 122.6L356.1 122.5L357.0 122.9L357.1 123.3L355.6 124.2L356.4 124.2L356.1 124.4L356.8 124.6L356.5 124.9L355.7 125.3L358.6 124.6L358.3 125.2L357.0 125.7L357.1 126.0L356.3 126.2L357.0 126.2L356.4 126.8L356.6 127.2L356.9 127.2L357.9 126.3L358.9 125.9L359.0 126.0L358.3 127.0L358.2 127.5L358.3 127.7L358.8 127.4L359.2 126.9L359.4 126.9L359.6 127.4L358.5 129.7L358.2 129.8L357.8 129.6L357.1 129.8L357.1 128.5L356.0 129.3L355.5 129.2L356.4 127.7L356.0 126.9L355.5 126.6L354.7 127.8L354.5 127.9L354.7 127.4L354.3 127.8L353.7 127.9L352.5 129.1L351.2 129.2L350.8 129.0L350.9 128.8L352.0 128.4L352.8 127.7L353.9 127.1L352.4 127.1L352.2 127.6L351.8 127.6L350.3 127.5L351.0 127.3L351.0 126.7L350.3 126.8L350.0 127.1L348.6 127.4L344.4 127.1L344.4 127.0L342.8 127.3L342.0 127.2L341.8 126.4L344.5 124.9L342.2 124.8L343.1 124.3L342.9 124.6L343.4 124.7L344.3 123.5L345.4 123.7L345.1 123.5L345.4 123.1L344.8 123.0L344.8 122.7L345.3 122.3L345.9 122.4L345.5 121.9L346.8 119.8L347.1 119.6L347.5 119.5L347.2 119.3L347.9 118.9L347.9 118.5L348.5 118.2L348.8 117.7L350.6 117.1L351.5 117.3L351.6 117.0ZM269.1 66.9L271.6 66.6L273.1 66.6L273.3 66.6L273.2 66.8L273.4 66.9L273.8 66.9L274.2 65.7L274.1 65.4L272.4 65.2L270.9 64.4L272.5 63.8L275.2 64.3L273.8 63.6L274.3 63.4L272.4 63.3L271.7 62.8L271.6 62.5L271.8 62.2L272.6 61.9L275.3 62.3L272.1 61.6L273.3 61.0L274.9 60.6L276.6 60.7L276.3 60.5L277.6 60.2L279.6 59.9L282.4 60.0L283.1 60.3L283.6 61.0L285.1 61.5L285.1 62.0L285.9 62.4L283.4 63.6L285.0 63.2L284.2 63.9L284.8 64.1L284.2 64.2L284.2 64.6L286.2 63.9L287.0 63.9L286.4 63.5L287.1 63.2L287.8 63.6L288.5 63.4L289.3 63.7L289.3 64.3L290.4 64.7L289.7 64.1L289.8 63.7L290.1 63.5L293.3 63.9L291.2 63.5L290.7 63.2L290.9 62.9L292.7 62.5L295.0 62.5L296.8 62.9L298.1 62.9L299.7 63.4L299.9 63.8L298.6 64.4L297.5 65.1L298.4 64.6L299.6 64.2L300.8 64.2L302.0 64.3L302.1 64.6L301.8 64.8L299.5 65.1L300.8 65.2L300.5 65.5L300.4 65.9L300.0 66.4L300.6 66.1L301.4 65.3L303.0 65.0L303.4 65.1L302.1 65.9L303.4 65.5L304.9 66.2L304.5 65.7L304.6 65.6L305.6 65.2L309.0 65.6L310.0 66.0L310.1 66.4L309.3 66.7L308.2 66.7L306.3 67.4L307.2 67.4L308.0 66.9L308.7 66.9L309.7 67.0L311.1 66.7L311.5 66.8L311.6 67.2L311.3 67.5L308.3 68.4L308.7 68.5L309.5 68.1L309.9 68.3L309.5 69.2L310.7 68.1L311.8 67.7L313.5 67.4L315.6 67.6L317.5 68.0L317.7 68.3L316.6 68.7L314.1 69.1L313.2 69.4L316.6 69.0L316.7 69.2L316.0 69.6L316.7 69.7L318.1 69.3L317.8 69.1L318.5 68.7L320.4 69.5L320.9 70.1L320.6 70.3L318.6 70.1L317.7 70.5L316.4 70.5L315.3 70.8L317.3 70.6L318.9 70.9L320.7 70.9L322.2 71.4L322.2 71.6L321.9 71.7L319.7 71.7L318.8 71.5L317.0 71.6L315.9 71.9L317.6 71.7L319.1 72.0L319.3 72.0L319.3 72.3L319.0 72.7L315.1 72.5L318.1 72.9L318.8 73.4L322.0 73.5L321.2 73.9L321.8 74.2L321.5 74.5L322.1 74.4L322.2 74.6L322.3 74.2L323.4 74.0L323.3 74.6L322.6 75.1L322.8 75.1L324.2 74.5L324.1 74.8L324.4 74.9L325.3 74.8L325.2 75.3L325.6 75.5L325.6 75.0L326.9 74.6L327.1 74.7L326.6 75.0L326.5 75.2L326.6 75.3L327.6 75.1L328.9 75.7L329.3 75.6L329.7 75.8L329.1 76.0L329.3 76.4L327.5 76.4L328.4 76.6L329.8 76.6L330.4 76.3L331.9 76.7L331.3 77.2L330.1 77.7L332.1 77.4L333.7 77.5L334.3 77.2L336.5 78.2L335.9 78.4L334.9 78.1L334.3 78.2L335.6 78.6L335.8 78.8L335.0 79.1L333.2 78.8L333.6 79.1L333.2 79.3L334.7 79.8L333.0 79.8L333.5 80.0L333.6 80.3L332.9 80.8L331.5 80.8L330.8 80.2L330.9 80.6L330.3 80.7L331.1 80.9L331.0 81.9L330.4 82.6L329.6 82.2L328.9 82.3L328.4 82.0L328.6 81.4L327.9 82.1L326.4 81.2L325.6 80.5L326.2 80.0L327.1 79.8L328.1 79.0L327.6 79.1L326.7 79.7L324.5 79.9L324.3 79.8L324.4 79.6L324.9 79.3L323.8 79.5L322.7 79.1L321.9 78.4L321.4 78.2L321.4 78.5L321.1 78.5L320.5 78.4L320.8 78.8L320.7 79.1L319.0 78.7L319.5 79.2L320.8 79.8L320.4 80.0L319.1 80.0L317.4 79.2L316.7 79.4L318.1 79.7L318.0 80.0L318.2 80.2L319.0 80.5L318.8 81.0L319.8 80.8L321.0 81.3L320.4 81.6L321.2 81.8L321.4 82.2L321.8 82.3L322.1 82.9L322.3 82.4L323.4 82.8L323.2 83.0L323.4 83.2L324.2 82.7L325.5 83.1L325.9 83.4L325.3 83.7L326.2 83.7L326.5 83.9L326.1 84.2L325.1 84.3L325.7 84.4L326.3 84.8L326.2 84.9L327.5 85.0L327.2 85.2L327.8 85.3L328.2 85.8L327.8 85.8L328.0 86.9L327.6 87.0L326.8 86.1L326.2 85.6L326.7 86.7L326.5 86.9L327.5 87.8L326.2 87.8L326.5 88.4L326.4 88.6L323.4 87.3L323.4 87.6L322.9 87.5L322.3 86.9L322.3 87.4L322.1 87.4L321.3 86.8L320.6 86.7L319.0 85.7L319.3 86.5L317.3 85.7L316.2 85.8L318.3 87.2L319.5 87.4L319.4 87.6L322.3 88.6L323.3 89.4L324.1 89.6L323.6 89.9L323.8 90.4L323.1 90.5L320.2 89.8L317.0 89.5L315.7 89.1L314.4 88.2L312.7 88.2L310.4 87.6L310.8 87.3L309.7 87.4L308.0 86.5L309.0 86.5L309.7 86.1L308.4 85.7L307.2 85.7L307.5 85.3L306.7 85.5L306.2 85.0L304.1 84.0L304.6 83.5L302.9 83.5L302.8 83.8L302.5 83.9L302.3 83.5L301.4 83.4L300.8 82.9L300.2 83.0L301.0 83.6L300.8 83.7L299.8 83.8L298.1 83.7L298.0 84.0L295.1 84.4L292.6 84.1L291.9 83.7L291.5 83.3L291.7 82.6L292.3 82.3L293.7 81.9L293.4 81.5L293.8 81.3L297.8 81.9L298.6 82.3L298.4 82.7L298.8 82.9L299.0 82.4L297.9 81.7L299.6 81.7L300.0 81.5L301.3 81.5L302.7 81.1L303.9 81.2L303.3 80.5L301.9 79.8L301.6 79.4L305.2 78.0L305.9 77.2L307.0 76.9L307.4 76.6L306.1 75.2L304.5 74.0L304.6 73.8L303.6 74.0L303.1 73.8L303.0 73.6L303.2 73.2L303.1 72.9L302.4 72.9L302.7 73.3L301.9 73.3L300.9 72.9L300.8 72.6L300.3 72.6L300.7 72.4L300.1 72.2L300.8 72.0L300.4 72.0L299.4 72.4L298.6 72.3L296.7 72.8L295.8 72.9L295.8 72.1L297.5 72.1L298.3 71.6L297.9 71.3L296.1 70.9L296.0 70.6L296.7 70.4L296.0 70.4L295.4 70.7L294.4 70.5L295.0 70.1L293.1 70.0L292.6 68.9L291.2 69.0L289.2 68.0L288.3 68.5L289.5 68.8L289.9 69.3L289.8 69.5L288.0 69.8L282.5 69.3L282.3 69.3L284.2 69.9L284.4 70.1L284.2 70.2L282.5 69.7L280.5 70.0L278.3 69.5L276.4 69.7L272.2 69.3L271.3 69.5L269.8 69.2L269.3 68.7L269.6 68.4L268.8 68.5L267.7 68.5L267.5 68.5L267.8 68.7L266.4 68.7L265.8 68.9L263.1 68.2L262.1 67.6L261.5 66.8L265.7 67.1L267.6 66.9L265.7 66.4L262.5 66.2L260.4 65.7L259.9 64.5L260.9 63.9L260.4 63.8L260.4 63.3L261.7 62.3L262.1 61.5L263.3 61.0L263.5 60.8L266.1 60.0L269.6 59.6L273.3 59.8L273.4 60.0L270.4 61.2L269.0 62.2L268.9 62.4L269.8 63.2L269.8 64.1L270.1 64.7L273.3 66.1ZM335.2 123.4L334.1 123.5L331.9 123.1L330.5 122.7L329.9 122.1L328.0 121.4L329.0 121.3L332.4 121.9L335.2 123.0L335.5 123.3ZM329.8 130.2L330.2 130.0L331.7 130.3L334.2 130.2L334.6 130.3L333.3 130.9L333.2 131.3L333.4 131.4L333.2 131.5L332.5 131.5L332.3 131.2L331.9 131.3L332.3 131.1L331.8 130.8L332.1 130.6L331.3 130.9L331.6 130.9L331.4 131.0L330.3 130.8L329.9 130.5L330.0 130.4L329.0 130.3L329.0 129.9L328.3 129.8L328.4 129.4L329.4 128.7L329.4 129.1L329.1 129.4L329.6 129.8L329.6 130.1ZM281.3 87.7L281.4 88.0L281.0 88.5L278.6 89.6L277.7 89.6L276.8 89.8L276.2 89.1L277.7 87.8ZM287.9 89.1L288.6 89.7L288.5 90.1L287.6 91.1L287.2 91.2L286.0 90.6L286.0 89.9L286.6 89.3ZM298.2 73.9L299.6 74.1L299.8 74.3L299.7 74.8L299.7 75.9L298.9 76.3L297.2 76.6L294.8 76.6L294.2 76.2L293.9 75.5L294.3 74.8L295.5 74.1ZM287.9 60.1L291.2 60.1L294.1 60.5L294.7 60.9L296.6 61.6L296.5 61.8L297.1 62.1L296.3 62.3L291.2 62.1L288.5 62.4L287.1 62.3L286.7 62.1L286.2 61.2L284.6 61.0L284.5 60.7L284.7 60.6L284.4 60.3L284.4 60.0L285.6 59.8ZM284.7 114.0L283.7 113.9L281.2 113.2L281.7 112.9L283.6 112.8L284.6 113.6ZM289.8 105.3L289.6 105.3L289.9 104.7L290.2 104.5L290.2 105.0ZM289.5 105.0L288.9 105.9L288.6 105.8L289.0 105.3L288.8 105.1L288.0 106.0L287.3 106.1L288.0 105.4L287.9 105.3L286.9 106.0L286.6 105.9L288.0 104.8L288.1 104.3L288.2 104.5L287.9 105.2L288.3 104.9L288.6 104.1L289.4 104.6ZM286.7 105.1L286.4 105.1L286.5 104.9L287.8 104.4L287.5 104.8ZM260.4 50.8L259.4 51.0L257.4 50.7L256.9 50.5L256.8 50.1L257.8 49.8L259.5 50.0L260.7 50.4L260.8 50.7ZM221.2 51.1L219.4 51.0L217.2 49.6L218.4 49.6L219.2 49.9L220.1 50.4L221.2 50.6L221.5 50.9ZM236.6 43.8L236.6 44.3L236.1 44.5L234.6 44.1L233.3 44.1L233.0 43.8L233.2 43.5L234.1 43.4L236.0 43.5ZM219.2 62.0L217.1 61.3L216.9 61.0L214.8 60.5L215.7 60.0L218.6 59.8L219.7 59.9L220.9 60.2L221.2 60.4L221.0 61.0ZM227.4 54.1L228.0 54.2L226.5 54.7L224.5 54.7L225.2 54.3L223.3 54.4L222.7 54.3L223.2 54.0L221.6 53.8L221.7 53.6L222.6 53.5L226.1 53.3L226.4 53.4L226.7 53.8ZM222.6 52.6L223.4 52.5L225.2 53.0L224.1 53.2L221.7 53.2L221.1 52.5L222.5 52.4L222.8 52.4ZM184.5 55.2L183.2 55.3L181.6 55.1L183.7 54.3L186.3 53.8L186.7 53.9L186.3 54.2ZM196.4 49.6L194.4 49.5L193.3 49.0L195.1 48.7L195.3 48.9L197.0 49.4ZM150.9 109.6L150.9 109.2L151.3 109.2ZM150.6 116.1L150.4 115.9L150.4 115.6L150.6 115.7ZM152.7 110.9L152.3 111.2L151.7 111.0L151.6 111.2L151.4 111.0L152.1 110.6ZM153.7 112.9L152.0 112.0L152.3 111.8L153.5 112.3L154.0 112.7ZM151.8 108.8L152.8 108.2L152.8 108.4L152.4 108.7ZM157.2 113.5L157.3 114.6L156.9 115.2L156.7 114.0L156.3 114.2L155.5 113.4L155.9 112.7L157.0 113.1ZM163.8 122.8L163.8 123.0L163.4 122.9L163.4 122.7ZM168.9 122.3L167.6 121.7L168.2 121.8ZM162.3 122.1L161.5 121.8L161.5 121.5L162.0 121.5ZM166.2 120.9L165.7 120.3L165.9 120.0L166.4 120.4ZM156.2 114.6L156.1 114.8L155.6 114.4L155.3 113.9L156.0 114.2ZM158.9 117.3L158.4 117.2L158.3 116.9L158.7 116.7ZM157.7 114.9L157.5 115.0L157.5 114.2L157.7 113.9L158.0 113.9ZM155.6 113.1L155.1 113.0L155.4 112.5ZM170.8 124.3L170.6 124.3L170.4 123.9L170.8 124.0ZM340.6 136.7L339.7 136.7L340.7 136.6ZM337.4 132.7L337.1 132.6L337.6 132.5ZM334.9 128.1L335.3 128.2L334.6 128.2L334.9 127.7L335.9 127.2L336.3 127.2L335.5 127.6ZM328.0 126.6L327.5 126.9L327.6 126.6ZM328.1 126.4L327.8 126.5L328.0 126.2ZM322.0 134.8L321.6 135.0L321.9 134.5L322.0 134.5ZM303.8 132.8L302.8 132.9L304.1 132.2ZM303.5 132.5L303.0 132.5L303.8 132.2ZM310.6 129.2L310.4 129.1L311.1 128.9ZM351.9 119.3L351.7 119.3L351.7 119.1L352.1 119.1ZM354.5 122.2L353.9 122.4L353.7 122.2ZM352.4 116.2L352.3 116.1L352.6 116.0ZM355.8 121.8L356.1 122.0L355.2 122.2L355.3 121.9ZM355.4 127.7L355.1 127.7L355.7 127.2ZM327.1 88.7L328.0 88.8L328.2 88.9L327.9 89.2L327.1 89.1L326.8 89.0ZM318.0 94.7L317.7 94.7L317.7 94.5L318.3 93.9L318.7 93.9L319.1 94.2L318.9 94.5ZM312.4 88.8L311.3 88.6L310.7 88.1L310.1 87.9L312.2 88.3L312.6 88.7ZM327.1 91.8L325.6 91.3L325.5 91.1L327.2 91.0L327.5 91.2L327.5 91.5ZM326.6 90.5L327.1 90.8L326.2 90.7L326.1 90.4ZM315.6 97.8L315.1 98.0L315.2 97.5L315.5 97.5ZM328.2 94.4L328.2 94.6L327.4 94.4L327.1 94.0L327.6 94.0ZM337.3 105.5L336.8 105.5L337.1 105.3L337.4 105.4ZM335.4 101.6L335.6 101.7L335.6 102.0L335.2 102.0L334.6 101.7ZM318.9 70.7L318.1 70.5L319.1 70.4L319.3 70.5ZM332.8 77.1L332.3 77.1L333.0 76.8L333.6 76.8ZM289.2 54.3L289.2 54.4L288.4 54.5L287.5 54.4L289.3 53.7L289.7 53.8ZM287.0 103.6L286.8 103.5L287.1 103.5ZM287.4 101.7L287.2 101.9L287.1 101.8L287.4 101.5ZM288.0 104.0L287.8 104.0L287.8 103.6L288.0 103.7ZM288.3 116.1L287.6 115.9L288.6 115.7ZM166.7 121.0L166.7 120.6L166.9 120.9ZM303.7 75.3L301.4 75.2L300.7 74.7L301.7 74.5L304.0 74.7L304.2 75.2ZM292.3 86.4L292.8 86.5L293.2 87.0L292.2 87.3L290.6 86.5ZM247.9 54.7L247.3 54.7L246.9 54.3L248.0 54.1L248.5 54.6ZM285.9 96.3L285.9 96.2L286.2 96.1ZM286.5 95.9L286.2 95.9L286.4 95.7L286.9 95.7ZM241.9 62.0L241.1 61.8L241.1 61.6L241.7 61.3L242.3 61.6L242.3 61.8ZM240.4 57.9L239.6 58.0L239.3 57.9L240.2 57.6L240.6 57.8ZM237.9 59.6L236.1 59.7L234.9 59.5L239.2 58.9L239.6 59.1L239.3 59.2ZM259.5 71.1L259.5 71.2L259.2 71.5L258.7 71.2ZM258.7 71.6L258.0 71.3L258.4 71.2ZM300.3 73.8L299.2 73.5L298.9 73.2L299.2 72.9L300.0 73.0L300.5 73.5ZM290.6 93.5L290.2 93.5L290.4 93.3L291.4 93.2ZM289.4 74.2L288.9 74.1L288.9 73.8L289.7 73.9L289.8 74.0ZM295.5 86.6L294.9 86.6L293.7 86.1L294.3 85.8L295.6 86.3ZM288.2 70.1L288.4 70.3L287.9 70.5L286.5 70.5L286.7 70.8L284.5 70.4L285.5 70.1L286.3 70.2ZM291.9 70.3L292.1 70.5L291.9 70.6L289.7 70.9L290.5 70.5L291.5 70.2ZM278.3 79.1L278.8 79.2L278.5 79.4L278.1 79.2L278.1 79.0ZM288.8 72.5L288.4 72.5L288.3 72.3L290.2 71.5L290.3 71.2L291.1 71.1L291.4 71.3L289.7 72.4ZM294.7 71.8L293.8 71.6L293.7 71.4L293.8 71.1L295.5 71.2ZM268.2 69.3L269.2 69.4L269.3 69.5L268.7 69.6L267.1 69.3L267.7 69.2ZM276.7 80.4L278.0 80.6L277.8 80.8L277.0 80.6L276.6 80.7L276.8 80.5L276.5 80.4L275.7 80.5L275.6 80.1L274.8 79.6L274.9 79.5L276.6 80.0L276.8 80.1L276.6 80.3ZM269.1 75.4L268.3 75.1L268.4 74.7L268.1 74.5L268.8 73.9L269.5 74.2L269.6 75.0ZM274.2 81.0L273.9 81.0L273.1 80.5L272.9 79.8L273.5 79.8L274.0 80.2L274.4 80.7ZM251.9 90.6L251.5 90.4L251.8 90.3L252.0 90.5ZM230.1 52.6L229.0 52.5L230.8 52.2L232.6 52.2ZM225.3 48.6L224.6 48.5L225.6 48.2L225.9 48.4ZM228.8 49.7L227.0 49.6L226.7 49.3L229.0 49.2L230.2 49.4L230.7 49.6ZM260.7 52.8L259.6 52.7L258.5 52.1L260.1 51.9L260.8 52.2L260.5 52.5ZM243.8 55.4L242.8 55.4L241.7 55.7L241.3 55.5L243.0 55.0L244.1 55.2ZM245.8 57.9L244.4 57.7L245.3 57.6ZM177.1 54.7L176.7 54.7L177.6 54.3L177.5 54.6ZM197.2 52.2L193.8 52.0L196.3 51.8L197.3 52.0ZM222.3 56.6L221.0 56.5L220.3 56.3L221.4 55.6L222.5 55.6L223.2 55.8L223.6 56.2ZM232.8 72.6L232.3 72.8L231.7 72.7L231.7 72.2L232.5 72.1L232.9 72.4ZM233.3 72.1L233.3 72.3L233.0 72.2L232.7 72.0L232.9 71.8ZM232.5 68.3L231.7 68.1L231.5 67.9L232.6 68.0ZM245.3 70.7L245.7 70.8L245.3 71.2L244.7 71.2L244.9 71.0L244.6 70.7L244.3 71.2L244.0 71.1L244.1 70.8L244.3 70.6ZM230.2 71.1L230.0 71.1L229.9 71.0L230.1 70.9L229.7 70.7L230.6 70.9ZM228.4 73.2L227.2 73.0L228.0 72.6L228.5 72.7L228.7 72.8ZM221.2 73.7L219.9 73.3L221.1 73.3L221.5 73.5ZM212.3 76.3L212.1 76.5L211.6 76.2L211.7 75.7L212.0 75.7ZM208.9 74.8L209.4 74.8L209.6 75.0ZM211.8 77.3L212.5 77.3L212.1 77.7ZM208.5 74.7L208.0 74.6L208.1 74.5ZM129.2 70.6L128.6 70.6L129.1 70.5L129.7 70.6Z"},{"code":"CM","name":"Cameroon","d":"M522.8 237.7L523.5 236.6L524.0 234.7L525.8 233.2L526.1 232.6L527.0 232.0L527.2 232.2L528.0 232.2L528.3 231.8L529.4 232.6L529.6 233.4L530.0 233.4L530.6 233.0L530.9 232.2L531.6 231.7L531.4 231.3L532.0 230.4L532.6 228.7L533.1 227.8L533.6 227.8L534.1 227.3L534.5 225.7L535.2 225.3L535.4 224.1L535.8 223.8L536.1 222.7L536.5 222.0L537.3 221.1L538.8 220.4L539.0 218.7L538.7 218.3L537.9 218.1L537.5 216.3L538.6 216.4L538.8 217.0L539.6 217.8L539.7 218.4L540.2 219.5L540.3 220.2L540.1 221.4L540.4 222.6L540.7 223.3L541.7 224.2L539.6 224.4L538.0 224.3L537.3 225.0L538.2 226.3L540.3 227.9L541.2 229.8L541.5 230.1L541.0 231.0L540.6 231.4L539.4 233.7L538.5 234.4L539.0 234.9L538.8 236.4L539.0 236.6L539.2 238.0L540.2 239.0L540.4 239.5L540.1 239.6L540.2 239.8L542.1 241.9L542.4 242.0L542.8 242.5L543.2 244.1L542.9 244.8L543.0 245.6L542.8 245.7L541.6 245.0L539.7 244.8L538.9 244.3L535.4 244.4L535.3 244.2L530.8 244.1L530.3 244.1L530.2 244.4L526.6 244.4L526.1 244.1L526.5 242.1L526.4 241.6L525.8 240.9L526.0 240.7L525.7 240.7L525.5 240.2L525.7 240.0L526.0 240.1L525.7 239.8L525.8 239.5L525.3 239.5L525.1 239.9L524.0 239.5L523.8 238.3L523.1 238.0L523.2 238.3L522.9 238.3Z"},{"code":"KH","name":"Cambodia","d":"M774.8 220.9L774.6 220.9L774.7 220.7ZM775.5 222.4L775.4 222.5L775.3 222.2ZM786.7 212.1L786.2 213.6L786.9 215.4L786.6 216.4L786.8 218.0L786.4 218.4L785.9 218.3L785.1 218.9L783.8 219.2L783.7 219.9L782.7 219.7L782.3 220.0L782.3 220.9L783.1 221.5L783.1 222.2L782.3 222.0L782.0 221.7L781.1 221.8L780.8 222.0L780.1 221.9L780.1 222.4L779.6 222.8L778.8 222.9L778.5 223.2L778.0 222.8L777.2 222.7L777.0 222.5L776.4 222.9L776.2 222.8L776.1 222.5L776.5 222.3L776.6 221.9L776.4 221.5L776.1 221.3L775.6 221.8L775.1 221.9L774.9 221.1L775.0 220.5L774.0 218.8L774.0 218.0L773.3 217.3L772.9 215.1L773.5 215.0L774.7 213.3L776.1 212.8L777.3 213.0L779.4 212.8L779.9 213.0L780.1 213.3L780.5 213.0L780.9 213.6L781.4 213.5L782.0 213.7L782.4 214.1L782.8 214.1L783.0 213.8L782.6 213.0L783.1 213.0L783.3 212.7L783.6 212.7L784.0 212.4L784.8 213.0L785.2 213.1L786.1 212.4L786.4 212.5Z"},{"code":"MM","name":"Myanmar","d":"M767.0 197.6L766.4 197.4L765.9 197.6L765.2 197.5L765.3 198.1L764.9 198.2L764.2 198.2L763.8 199.0L762.3 199.2L761.4 199.1L760.8 199.8L760.8 200.7L760.5 201.2L760.7 202.1L759.7 202.3L759.9 202.7L760.4 202.9L760.6 203.8L760.6 204.1L762.5 206.2L763.1 207.9L763.6 207.7L763.7 207.8L763.5 208.3L762.9 208.6L762.8 210.4L761.8 210.8L761.9 211.4L762.9 213.0L763.8 213.8L764.4 214.6L764.5 215.9L764.3 216.4L764.6 217.2L765.1 217.7L765.6 219.6L764.5 221.4L763.4 222.5L763.2 223.7L762.8 224.1L762.6 222.5L763.1 221.7L763.3 220.1L763.7 219.8L763.5 219.6L763.0 219.7L763.2 218.5L762.9 218.4L763.1 218.2L762.9 216.1L762.0 214.6L761.9 214.0L761.7 214.8L761.6 214.7L761.6 213.5L761.1 212.2L761.4 212.2L760.8 211.7L760.6 209.1L760.2 208.7L760.4 207.6L760.6 207.3L759.7 207.4L759.2 206.5L759.2 205.9L758.3 205.1L758.4 206.1L758.0 206.9L757.7 207.3L757.1 207.5L756.8 207.2L756.7 206.8L756.5 206.8L756.9 207.6L755.4 208.3L755.1 208.8L754.4 209.5L754.1 209.4L754.3 208.5L753.8 209.2L753.2 209.2L753.0 208.3L752.8 208.8L752.4 209.0L752.5 207.4L752.4 207.9L751.8 208.5L751.3 208.7L751.4 207.4L752.2 205.4L752.2 204.7L751.8 203.1L751.1 201.7L751.3 201.7L750.9 201.3L750.8 200.3L750.5 200.6L750.5 201.3L749.9 201.0L749.3 200.1L749.5 200.0L750.2 200.4L750.7 199.9L749.6 199.0L749.9 198.7L748.7 198.3L748.4 198.3L748.5 198.7L748.3 198.8L748.0 198.3L748.3 198.0L748.0 198.0L748.2 197.5L747.7 198.1L747.4 197.9L747.7 197.6L747.6 197.4L747.2 197.0L747.3 197.7L746.3 196.6L745.8 195.1L746.2 194.7L746.9 195.2L746.9 193.3L747.2 193.0L747.9 193.3L748.1 192.8L748.4 192.7L748.2 191.4L748.4 190.6L748.9 190.5L749.0 189.8L749.1 189.0L748.9 188.0L749.3 188.2L749.8 188.1L751.0 188.5L751.4 187.3L752.6 185.4L752.1 185.0L752.2 184.7L753.2 183.8L753.7 182.9L753.5 182.1L753.7 181.4L756.5 179.7L758.0 179.5L758.5 180.1L758.9 180.1L758.3 178.9L759.6 178.0L759.5 177.3L760.3 176.5L761.6 177.5L762.1 179.0L762.5 178.7L763.1 178.9L763.3 181.2L763.2 182.5L762.8 182.8L763.1 183.3L762.6 183.5L762.2 184.0L761.7 184.1L761.4 184.8L760.9 184.9L760.6 185.5L760.6 185.9L760.2 186.1L760.1 186.9L760.4 187.2L760.6 187.5L760.2 188.4L760.5 188.4L761.9 187.8L762.9 188.0L763.6 187.8L763.1 188.4L763.6 189.1L763.6 190.2L765.1 190.5L765.4 190.8L765.0 191.2L764.5 193.0L766.4 193.2L766.5 193.9L766.9 194.2L767.0 194.5L767.2 194.7L768.3 194.7L768.9 194.2L769.7 194.0L769.5 194.7L768.7 195.1L768.1 195.9L768.1 196.1L768.3 196.2L767.3 196.6ZM761.9 221.8L762.1 222.3L761.7 221.9L761.5 221.9ZM761.8 224.4L761.6 224.5L761.7 224.3L762.1 224.1ZM762.7 219.3L762.6 218.8L763.0 219.2ZM762.8 219.7L762.7 220.3L762.5 220.2L762.3 219.6L762.7 219.6ZM762.4 217.5L762.6 217.8L762.2 218.2L762.2 217.3ZM761.7 218.7L761.4 218.5L761.5 218.3ZM751.9 208.9L751.8 209.1L751.7 208.8L752.3 208.2L752.2 208.7ZM760.2 208.1L759.9 208.0L759.9 207.6L760.1 207.5L760.3 207.6ZM749.8 201.8L749.3 201.4L750.0 201.4ZM749.3 198.7L749.4 199.1L749.1 198.8L749.1 198.6ZM749.9 199.6L750.5 199.9L750.4 200.2L750.0 200.2L749.7 199.7ZM762.8 221.7L762.6 221.7L762.7 221.4ZM761.5 219.9L761.6 220.0L761.4 219.9L761.4 219.4ZM761.5 218.1L761.3 218.3L761.2 218.2ZM762.2 216.2L762.2 216.7L762.0 216.2L762.0 216.0ZM752.8 209.2L752.6 209.2L752.9 208.9ZM748.0 198.6L748.1 198.9L747.9 198.8L747.8 198.2Z"},{"code":"BI","name":"Burundi","d":"M581.5 256.2L581.1 256.8L581.3 256.9L581.2 257.4L582.1 257.7L582.1 258.4L581.7 258.6L581.7 258.8L581.1 259.3L579.9 261.1L579.2 261.5L578.4 261.5L577.9 259.9L577.9 257.9L577.4 257.2L577.5 256.7L578.1 256.9L578.4 257.2L579.2 257.2L579.6 257.0L579.8 256.0L580.3 256.2L581.1 256.0Z"},{"code":"BF","name":"Burkina Faso","d":"M502.4 221.7L501.3 221.8L499.2 221.2L498.3 221.8L497.2 221.6L492.5 221.6L492.2 222.7L492.6 223.2L492.6 224.9L492.8 225.6L492.6 225.7L491.4 224.5L489.9 224.4L488.6 224.9L488.4 225.1L487.7 225.0L486.7 224.4L486.4 223.6L485.6 223.4L485.3 223.1L485.4 222.2L485.4 221.5L485.7 221.3L486.0 220.7L485.9 219.5L486.4 219.2L487.5 218.9L488.2 218.2L488.1 217.3L488.7 217.0L488.5 216.2L488.9 215.7L489.5 215.5L490.6 216.0L491.2 215.8L491.3 214.8L492.1 214.8L492.3 214.0L493.1 213.3L493.4 213.2L494.4 213.5L494.7 212.7L495.5 212.6L498.2 211.2L498.9 211.3L499.4 211.2L500.6 211.6L500.4 212.6L501.0 213.3L500.9 213.6L501.1 214.0L501.6 214.7L502.4 214.9L503.2 215.6L502.6 215.5L502.6 216.4L504.2 217.4L504.8 217.5L505.5 217.2L505.9 217.7L505.9 218.0L505.5 218.1L506.4 219.3L506.1 219.9L505.3 220.6L503.8 220.5L503.5 220.9L503.1 221.0L502.9 221.4Z"},{"code":"BG","name":"Bulgaria","d":"M574.7 141.8L573.4 141.9L572.7 141.5L571.0 141.8L570.2 142.5L569.6 142.4L569.5 142.6L569.7 143.3L569.1 143.5L567.3 143.7L566.6 143.4L566.1 143.4L565.3 142.9L564.1 143.0L564.0 143.1L563.0 143.3L561.1 143.4L561.3 142.4L560.9 141.7L559.6 140.9L560.1 140.6L559.8 140.1L559.9 139.6L560.5 139.5L561.3 138.7L560.0 137.8L559.7 137.1L559.7 136.7L560.3 136.4L560.5 136.0L561.4 136.4L561.0 136.7L561.1 137.0L561.9 136.9L568.0 137.4L568.9 137.2L569.9 136.6L572.2 136.1L573.1 136.5L574.4 136.6L574.8 137.0L575.3 137.2L576.2 137.2L576.2 137.9L575.9 138.2L575.0 138.1L574.5 138.7L574.4 139.8L573.3 140.5L573.9 140.8Z"},{"code":"BN","name":"Brunei","d":"M807.0 237.4L807.4 238.1L807.4 238.8L807.0 238.7L806.8 238.2L806.7 237.4ZM806.7 237.4L806.0 237.8L806.2 238.7L806.1 239.3L805.7 239.6L805.5 239.6L805.1 239.0L804.9 239.0L804.6 238.5L804.2 238.2L805.1 238.0L806.7 237.1L806.8 237.1Z"},{"code":"BR","name":"Brazil","d":"M321.7 246.8L323.1 248.0L323.8 248.0L324.8 247.5L325.3 247.8L325.2 248.2L325.4 248.2L326.4 247.1L327.4 246.8L328.0 246.3L328.8 246.1L329.3 245.0L330.8 244.4L331.0 243.8L329.2 243.5L329.3 243.1L328.7 241.7L328.7 240.8L327.5 239.7L327.2 239.0L327.8 239.3L328.8 239.4L329.3 239.9L331.1 239.8L332.1 240.7L332.4 240.7L332.6 240.5L332.8 239.6L333.6 239.3L334.3 239.4L335.1 239.2L335.9 238.9L336.6 238.4L337.3 238.3L338.3 237.4L338.3 236.9L338.0 236.6L338.3 236.5L339.6 236.5L340.0 236.9L339.9 237.8L339.6 238.3L340.4 238.5L340.8 238.7L340.7 239.1L341.2 239.9L340.9 240.5L340.4 240.8L340.5 241.4L340.1 242.3L340.0 243.1L340.3 243.9L340.7 244.1L340.7 245.1L340.9 245.3L340.9 245.5L341.2 245.6L342.1 246.5L342.8 246.6L343.0 246.9L344.0 246.7L344.0 246.3L344.4 245.9L345.2 246.1L345.4 245.8L346.4 245.6L347.0 245.0L347.7 244.8L348.4 245.2L349.4 245.0L350.8 245.2L350.9 244.7L350.3 244.2L350.8 243.5L351.4 243.8L352.3 243.7L353.4 243.3L353.7 243.7L354.1 243.7L354.2 244.0L355.7 244.5L356.6 243.9L357.3 244.2L357.8 244.0L358.1 244.3L358.8 244.4L359.6 243.7L360.5 241.8L361.4 240.5L362.3 239.5L362.5 238.9L362.8 238.9L363.4 239.4L363.8 240.5L364.0 242.1L364.9 244.3L364.8 244.5L365.0 244.6L365.4 245.3L366.8 245.7L367.0 246.3L366.9 247.0L365.9 247.8L364.7 249.4L363.2 250.2L362.9 251.0L362.1 252.0L362.1 252.6L361.5 253.0L361.4 253.5L360.7 253.5L359.6 254.0L360.5 254.0L360.8 254.2L361.5 254.1L364.3 252.4L364.4 252.7L364.2 252.9L364.9 254.2L364.8 254.5L365.6 255.2L366.7 254.7L367.4 255.0L368.5 254.5L367.6 256.8L368.1 256.5L368.8 254.9L369.4 254.7L370.1 253.8L370.4 253.8L370.8 254.2L370.8 253.9L371.1 253.8L370.8 253.6L370.9 253.2L370.8 253.0L371.7 251.9L371.9 251.8L372.1 252.0L372.5 251.7L372.8 251.9L373.2 251.7L373.6 252.0L373.5 251.7L374.0 251.7L374.3 251.9L375.2 252.0L375.7 252.5L376.7 252.7L376.8 252.8L377.2 252.8L378.3 253.5L378.8 253.5L379.1 254.4L379.8 253.8L380.7 254.5L380.6 254.6L380.9 254.5L381.2 255.3L380.6 255.8L380.9 256.1L381.1 255.7L381.5 255.6L381.6 256.1L381.3 256.2L381.1 256.6L380.7 258.3L381.5 257.6L381.8 256.5L382.1 256.4L382.4 256.4L382.1 257.1L382.2 257.2L382.8 256.7L384.1 256.4L384.3 256.1L385.5 256.4L387.3 257.2L388.3 257.1L389.4 257.5L392.1 257.2L393.4 257.4L396.0 258.7L396.8 259.4L397.4 259.6L398.5 260.9L399.7 261.8L400.5 262.1L400.9 262.7L402.4 263.1L404.1 263.0L405.2 263.2L405.6 263.5L406.0 264.3L407.2 268.8L407.0 270.0L407.1 270.5L406.8 271.7L406.2 273.0L405.1 274.6L404.6 275.0L404.3 275.0L404.3 275.4L402.9 277.0L401.5 277.9L401.1 278.5L400.8 278.5L400.9 278.8L400.5 279.3L400.4 279.4L400.4 279.0L399.5 281.2L398.0 283.1L397.6 283.4L397.3 283.4L397.3 282.9L396.8 282.5L396.7 282.9L396.4 283.0L396.6 283.3L395.8 285.0L396.0 285.1L395.9 286.2L396.0 286.3L396.2 286.2L395.8 287.8L396.3 290.9L395.5 294.3L395.6 295.6L394.7 296.4L394.3 297.1L394.0 298.0L394.1 299.7L393.9 300.5L393.3 300.9L392.3 303.0L391.2 303.9L390.8 304.7L390.5 305.4L390.7 306.7L388.8 307.5L388.1 308.2L388.2 308.7L387.9 309.2L385.4 309.2L385.1 309.0L385.2 308.7L384.9 308.6L384.7 308.8L384.7 309.3L382.9 309.6L382.7 309.4L383.5 309.3L383.0 309.1L382.3 309.3L381.0 309.4L380.9 309.8L381.1 310.0L380.1 310.3L379.1 310.8L378.8 311.4L377.4 311.3L375.0 312.5L374.3 313.1L372.0 314.5L372.2 314.6L372.2 314.9L371.5 315.5L371.5 315.2L370.9 315.1L370.7 315.6L370.0 315.4L370.2 315.7L370.9 316.0L370.5 316.5L370.2 316.6L370.5 316.9L370.3 317.5L370.0 317.7L370.3 318.1L370.2 318.8L370.5 320.1L370.3 321.0L370.3 322.4L369.9 323.7L368.6 324.4L367.3 325.7L366.6 326.8L365.9 328.4L364.2 330.6L361.2 332.8L361.2 332.1L361.6 332.1L362.2 331.9L363.3 331.1L363.5 330.8L363.6 330.2L364.1 330.2L364.2 329.7L364.8 329.1L364.8 328.4L365.1 328.5L365.2 328.0L363.9 328.3L363.9 328.0L363.5 327.9L363.2 327.4L363.2 328.0L363.6 328.3L363.2 328.9L363.2 329.3L363.0 329.1L362.6 330.2L361.4 330.9L360.8 332.2L361.0 332.9L360.4 333.6L359.6 335.4L357.7 337.0L357.2 336.8L357.2 335.5L358.3 334.4L357.1 333.5L356.6 332.6L355.4 332.1L354.4 331.2L352.9 330.6L351.7 329.5L351.2 330.0L350.7 330.1L350.5 329.3L348.4 327.6L347.7 327.7L347.4 328.1L346.5 328.0L346.4 327.8L347.4 326.8L348.2 326.3L351.0 323.1L351.5 323.2L351.4 322.7L353.1 321.8L353.8 321.0L355.1 320.7L355.6 320.3L356.4 319.9L356.8 319.3L356.7 319.0L356.9 317.6L356.3 316.2L356.0 315.9L355.6 315.8L354.8 316.1L354.4 315.9L354.4 315.6L354.8 314.8L355.3 312.7L355.2 312.2L355.4 312.0L354.3 311.4L352.8 311.9L352.2 311.7L351.6 309.0L351.7 308.4L351.2 307.6L350.0 307.4L349.5 306.9L349.0 307.3L348.2 307.4L346.5 307.2L346.1 307.0L345.7 307.1L345.4 306.8L345.8 304.1L344.9 302.0L345.7 301.5L345.0 300.9L345.9 299.2L346.1 299.1L345.9 298.8L346.5 297.1L346.7 297.0L345.8 295.1L345.4 295.1L344.3 294.4L344.1 293.1L344.4 292.5L344.4 292.0L339.5 291.9L339.4 289.9L338.4 288.9L339.3 288.9L339.2 287.7L338.7 286.6L338.9 286.1L338.6 285.5L337.1 284.8L335.2 284.9L334.4 283.9L332.6 283.5L332.0 283.0L331.8 282.7L331.1 282.7L330.2 282.2L329.5 282.3L328.2 282.1L328.0 281.6L326.7 280.9L326.4 280.3L326.2 280.3L326.2 280.0L325.6 279.0L325.8 278.4L325.5 277.1L325.9 276.2L325.8 275.4L325.6 275.0L325.2 275.3L324.2 275.2L322.5 275.5L321.0 276.5L320.2 276.8L319.4 277.5L318.5 277.6L317.8 278.3L317.0 278.6L315.4 278.2L313.4 278.2L312.4 278.5L311.9 278.2L311.6 278.4L311.6 275.3L311.9 274.3L310.0 275.7L307.5 275.8L307.5 275.4L307.0 274.5L305.8 274.3L304.8 274.3L305.4 273.5L305.4 273.2L304.5 272.3L304.4 271.9L303.9 271.5L303.6 270.8L303.3 270.5L303.4 270.1L302.7 269.5L302.8 269.0L303.4 268.8L303.2 268.3L303.3 267.8L305.0 266.7L304.7 265.7L305.4 264.5L305.6 263.2L306.1 263.1L308.4 261.6L310.7 261.2L311.2 260.8L312.3 260.7L312.7 261.1L313.4 261.1L314.9 253.1L314.4 252.0L314.3 251.3L313.1 250.4L313.2 248.5L314.7 248.1L315.2 248.4L315.6 248.3L315.6 247.8L315.2 247.3L313.7 247.3L313.7 245.6L314.6 245.4L318.2 245.6L318.0 245.2L318.1 244.9L318.8 245.5L319.2 245.4L319.9 244.7L320.3 244.5L321.0 245.6L321.1 246.9ZM367.7 250.6L369.0 250.4L371.0 250.8L370.7 251.7L370.5 251.8L370.5 252.3L369.8 253.2L369.8 253.6L369.2 253.9L368.9 253.6L368.7 254.1L368.0 253.9L367.8 254.4L367.2 254.6L366.5 254.4L365.3 254.6L365.1 254.4L364.6 253.2L364.7 252.9L365.1 252.8L364.8 252.8L364.5 252.3L364.9 250.7L366.0 250.3ZM382.3 309.7L381.7 309.7L382.0 309.5ZM370.4 318.1L370.2 317.8L370.6 317.5L370.7 317.6ZM379.3 311.6L379.3 311.7L378.8 311.6L379.2 311.2ZM381.3 257.6L381.1 257.8L381.1 257.2L381.4 257.0ZM396.7 283.8L396.6 283.7L396.9 283.2L397.1 283.5ZM396.3 284.7L396.1 284.9L395.9 284.7L396.2 284.5ZM380.3 253.4L379.9 253.5L380.1 253.3ZM367.4 249.3L367.5 249.4L366.9 250.1L365.8 249.9L365.9 249.4ZM365.9 245.0L365.5 245.1L365.4 244.5L365.8 244.5ZM364.9 250.3L364.2 250.8L363.9 250.6L364.0 250.3L364.4 250.1L364.9 250.1ZM368.1 250.3L367.1 250.2L368.0 249.8L368.3 250.0ZM365.5 249.6L365.5 250.0L365.0 249.9L365.0 249.5L365.5 249.2L365.7 248.5L365.8 249.3ZM366.3 249.0L366.0 249.1L365.9 248.7L366.5 248.4L366.6 248.7ZM361.8 253.7L361.5 253.7L362.2 252.8L362.2 252.2L362.5 251.7L363.3 251.4L363.6 251.7L363.3 252.6ZM370.7 321.6L370.5 321.7L370.6 321.1L370.9 320.6L371.0 320.8Z"},{"code":"BW","name":"Botswana","d":"M567.4 295.9L567.3 296.3L569.2 298.8L569.8 300.4L571.1 301.3L572.5 301.8L572.7 302.8L573.9 302.9L573.8 304.3L574.7 305.6L577.4 306.2L577.4 306.8L578.3 307.2L577.7 307.3L576.9 308.0L575.2 308.5L574.0 309.8L572.2 310.8L572.0 311.1L571.6 312.5L570.4 313.4L569.1 313.8L568.2 316.0L567.8 316.3L566.0 316.6L564.9 316.4L564.5 316.1L563.7 316.0L562.4 315.2L561.7 315.2L561.0 315.6L560.3 317.4L557.9 319.2L555.2 319.1L555.0 318.2L555.5 317.4L555.4 316.8L554.5 314.8L553.3 313.9L553.3 306.7L555.9 306.7L555.9 297.2L561.9 296.4L562.9 297.6L564.7 296.5L565.0 296.3L565.4 296.5L566.4 295.9Z"},{"code":"BA","name":"Bosnia and Herzegovina","d":"M551.6 134.3L551.0 135.6L552.2 136.5L552.1 136.6L551.3 136.7L552.0 137.3L551.9 137.6L550.5 137.8L550.7 138.4L550.3 138.3L549.8 138.6L549.7 139.1L549.2 139.2L549.5 140.1L549.2 140.3L547.5 139.4L546.9 139.3L547.1 139.1L546.1 138.4L546.1 138.0L545.6 137.8L543.5 136.3L542.9 135.2L542.0 134.6L542.2 133.5L542.7 133.5L543.4 134.0L544.1 133.4L544.8 133.5L545.1 133.3L545.7 133.6L547.1 133.6L547.5 133.8L548.0 133.6L549.8 133.8L550.2 134.3Z"},{"code":"BO","name":"Bolivia","d":"M314.6 295.1L314.3 294.3L315.9 292.9L315.9 292.5L316.4 292.1L315.4 291.6L314.9 290.3L315.5 289.3L315.0 288.6L315.0 288.1L316.0 287.1L316.0 286.8L316.3 286.5L315.8 285.3L316.0 284.8L316.1 283.2L316.6 282.7L316.8 282.2L314.5 278.2L316.4 278.4L316.7 278.7L317.0 278.6L317.8 278.3L318.5 277.6L319.4 277.5L320.2 276.8L321.0 276.5L322.5 275.5L324.2 275.2L325.2 275.3L325.6 275.0L325.8 275.4L325.9 276.2L325.5 277.1L325.8 278.4L325.6 279.0L326.2 280.0L326.2 280.3L326.4 280.3L326.7 280.9L328.0 281.6L328.2 282.1L329.5 282.3L330.2 282.2L331.1 282.7L331.8 282.7L332.0 283.0L332.6 283.5L334.4 283.9L335.2 284.9L337.1 284.8L338.6 285.5L338.9 286.1L338.7 286.6L339.2 287.7L339.3 288.9L338.4 288.9L339.4 289.9L339.5 291.9L344.4 292.0L344.4 292.5L344.1 293.1L344.3 294.4L345.4 295.1L345.8 295.1L346.7 297.0L346.5 297.1L345.9 298.8L346.1 299.1L345.9 299.2L345.0 300.9L345.7 301.5L345.1 301.9L344.9 302.0L344.9 301.1L342.4 299.7L340.0 299.7L335.3 300.6L334.9 301.7L333.9 303.0L333.9 304.3L332.9 307.3L332.4 306.7L329.5 306.8L328.6 308.3L328.5 308.8L327.7 307.3L326.7 307.0L324.6 307.0L323.4 306.2L323.0 307.0L322.1 307.3L321.9 307.8L321.2 308.1L320.8 308.8L319.4 309.0L319.0 308.8L319.0 308.0L318.2 305.7L318.1 304.9L317.5 304.0L317.2 303.9L317.2 303.4L317.4 303.2L316.6 302.6L316.8 302.4L316.7 301.8L317.2 301.5L316.8 300.8L317.4 300.0L316.1 298.9L315.6 296.8L315.7 296.5L315.2 296.3Z"},{"code":"BT","name":"Bhutan","d":"M744.4 178.4L744.3 179.0L744.6 179.3L745.3 179.2L745.6 179.7L745.3 180.1L745.5 180.6L745.3 180.8L744.5 180.9L743.8 180.7L743.4 180.9L742.0 181.0L740.9 180.7L740.3 181.0L739.4 181.2L738.2 180.8L737.4 180.7L737.0 180.5L736.6 179.9L738.6 177.7L739.9 177.0L740.9 177.2L740.9 177.6L741.9 177.6L742.7 177.9L743.4 177.6L744.4 178.0Z"},{"code":"BJ","name":"Benin","d":"M504.3 234.0L504.7 233.8L504.3 233.0L504.1 232.0L504.3 232.0L504.3 226.7L503.7 225.9L503.5 224.2L502.1 223.3L502.1 222.4L502.4 221.7L502.9 221.4L503.1 221.0L503.5 220.9L503.8 220.5L505.3 220.6L506.3 219.5L506.4 219.1L506.3 218.5L507.5 218.1L509.6 219.8L509.3 220.6L509.9 221.4L510.2 222.7L510.1 223.1L509.7 223.2L509.5 223.5L509.7 223.8L509.5 224.5L508.9 224.7L508.9 225.1L508.4 225.6L508.1 226.6L507.4 226.7L507.2 229.7L507.4 230.7L507.3 232.0L507.4 232.7L507.2 233.6Z"},{"code":"BZ","name":"Belize","d":"M262.2 204.1L262.3 203.7L262.5 203.6L262.9 203.8L263.2 203.7L264.1 202.4L264.5 202.4L264.4 202.7L265.0 202.7L265.1 203.0L264.6 204.6L264.8 204.8L264.6 205.4L264.5 207.1L263.8 208.0L263.5 208.1L263.0 208.7L262.9 209.0L262.0 209.0ZM265.7 205.1L265.5 205.4L265.6 205.1L265.8 204.8Z"},{"code":"BE","name":"Belgium","d":"M511.3 117.5L511.7 117.6L512.0 117.3L512.4 117.4L512.7 117.3L512.9 117.5L513.4 117.3L513.9 117.8L514.6 117.8L515.5 118.2L515.0 118.9L515.3 119.2L516.0 119.2L516.6 119.6L516.5 119.8L516.9 119.9L517.0 120.3L516.5 120.5L516.3 120.8L515.9 120.7L515.3 121.3L515.3 121.6L515.7 122.0L515.5 122.3L514.7 122.4L514.1 121.9L513.0 121.7L512.8 121.2L512.8 120.7L512.1 121.2L511.1 121.2L511.1 120.5L510.5 120.2L509.8 120.3L509.6 119.9L508.7 119.7L508.3 119.1L507.6 119.3L506.9 118.9L506.7 118.3L508.6 117.6L508.9 117.6L509.2 117.9L509.5 117.8L510.4 118.0Z"},{"code":"BY","name":"Belarus","d":"M584.7 115.7L582.9 115.8L582.0 116.2L581.4 117.0L581.7 117.6L581.5 117.9L580.9 117.7L580.4 117.3L578.3 117.5L577.6 116.9L576.6 117.4L576.3 117.1L575.2 117.0L574.3 117.0L573.9 117.3L573.8 117.1L572.8 117.0L572.4 116.6L568.8 116.2L565.0 116.3L563.9 117.0L563.2 116.9L563.0 117.0L562.9 117.2L562.8 116.7L563.0 116.4L563.1 115.9L561.8 115.2L562.4 114.6L563.6 114.2L563.8 114.0L563.6 113.1L562.6 111.0L564.5 110.9L564.8 111.1L566.0 110.9L566.3 110.4L566.8 110.5L567.9 110.0L568.0 110.4L568.7 110.4L568.7 110.1L568.1 109.9L568.6 109.3L568.6 108.9L569.0 108.4L569.8 108.2L570.1 107.9L570.9 107.9L571.4 107.5L570.6 107.3L570.9 106.5L572.1 106.1L573.5 106.2L574.4 105.4L575.0 105.3L575.4 105.5L576.2 105.4L576.8 105.8L577.4 105.6L578.3 105.8L578.3 106.2L578.6 106.5L579.8 106.0L580.6 106.0L582.4 106.8L582.4 107.2L582.2 107.4L582.6 108.1L582.2 108.4L582.1 108.8L583.1 109.2L582.9 109.5L583.7 110.3L584.9 110.7L584.7 111.3L586.5 111.6L586.6 112.0L587.2 112.3L587.2 112.5L585.7 113.1L583.8 112.9L583.4 113.3L584.2 114.0L584.1 114.2L584.3 114.5L584.2 115.2Z"},{"code":"BB","name":"Barbados","d":"M341.4 216.3L341.0 216.2L340.9 215.7L341.5 216.1Z"},{"code":"BD","name":"Bangladesh","d":"M737.5 193.0L736.9 190.6L737.1 190.2L736.6 190.1L736.6 189.6L736.2 189.0L736.5 188.1L736.6 187.4L735.1 186.9L734.7 186.5L735.1 185.8L735.5 185.9L735.9 185.1L736.8 185.1L737.2 184.9L736.7 184.3L736.0 184.2L734.9 183.3L735.1 182.8L735.8 182.0L735.7 181.5L736.3 181.9L736.5 182.2L736.9 182.3L737.3 182.3L737.1 182.0L737.4 181.9L737.8 182.7L738.3 183.0L738.8 183.0L738.9 182.5L739.1 182.4L739.5 183.1L739.6 184.8L741.2 185.1L745.5 185.1L746.6 185.7L746.5 185.9L745.9 185.9L745.6 187.1L745.2 187.2L745.0 187.6L743.6 187.9L743.3 188.3L743.1 189.0L743.5 190.4L743.6 190.5L743.7 190.2L743.8 190.2L744.0 190.6L744.3 190.8L744.7 190.6L744.7 190.0L745.2 189.4L745.1 188.9L746.0 188.9L746.3 190.9L746.6 191.5L747.0 195.1L746.8 195.2L746.2 194.7L745.9 194.9L745.8 195.3L746.2 196.4L745.5 195.4L745.4 194.1L744.9 192.7L745.0 192.4L744.8 192.5L743.9 191.0L743.2 191.6L742.5 191.7L741.8 190.6L741.6 189.2L741.5 189.6L740.7 189.5L741.6 190.0L741.6 190.4L741.2 190.6L741.5 191.0L741.2 191.0L741.2 191.4L741.6 192.4L740.6 193.7L740.2 193.6L740.6 192.9L739.9 193.2L739.8 193.0L739.7 192.5L740.0 192.1L739.7 192.3L739.5 193.3L738.8 193.9L738.6 192.6L738.7 193.5L738.3 194.0L738.0 194.0L737.6 193.6ZM743.1 192.8L742.8 193.0L742.9 191.9L743.1 192.6ZM744.2 192.3L743.9 192.3L743.8 192.1L743.9 191.7ZM742.1 193.1L741.4 193.1L741.8 192.4L741.3 191.1L741.8 191.2L742.3 192.0ZM745.0 193.7L744.9 193.9L744.9 193.8L744.9 193.5ZM745.2 194.6L745.0 194.5L745.0 194.0L745.2 194.0Z"},{"code":"BH","name":"Bahrain","d":"M635.0 183.3L634.9 183.5L634.6 183.1L634.6 182.4L634.9 182.4Z"},{"code":"BS","name":"The Bahamas","d":"M292.9 187.5L292.7 187.7L292.8 187.8L293.0 187.6L293.2 187.8L293.3 188.5L293.1 188.8L292.6 188.8L292.4 188.0L292.0 187.6ZM294.1 183.2L293.6 182.9L294.0 182.6L294.0 181.5L293.3 180.8L292.2 180.6L293.2 180.6L294.5 181.6L294.6 182.1L294.2 182.4ZM305.3 195.4L304.9 195.9L303.5 195.9L303.5 195.6L303.9 195.4L304.7 195.5L305.2 195.1ZM292.7 186.3L292.7 186.9L291.9 187.4L291.6 186.9L291.3 186.9L290.8 186.5L291.1 186.6L291.4 186.4L291.2 186.2L291.5 185.8L291.4 185.1L291.6 185.0L292.1 185.3ZM290.7 181.1L292.1 181.1L292.2 181.2L290.0 181.7L289.4 181.2L289.9 181.5L290.3 181.3L290.4 180.9ZM293.7 185.5L293.2 185.5L293.8 185.3L293.9 185.4ZM302.5 191.4L302.4 191.6L301.9 191.5L301.8 191.1ZM301.5 188.0L301.2 188.2L301.3 187.9ZM302.1 192.7L301.9 192.8L302.0 192.7L302.9 191.9L302.8 191.4L303.1 191.4L303.1 191.9ZM295.6 184.3L297.0 185.2L296.9 186.5L296.5 186.0L296.8 186.0L296.9 185.2L296.3 184.7L295.7 184.4L295.3 184.5L295.4 184.1ZM298.2 189.6L297.2 189.2L297.3 189.0ZM300.4 191.0L300.1 190.5L299.4 190.3L299.7 190.0L299.2 189.0L299.8 190.3L300.4 190.7ZM299.2 187.6L299.2 187.7L298.7 187.8L298.9 187.4L298.1 186.4L298.3 186.4ZM305.2 192.2L306.0 192.4L304.9 192.3L305.0 192.1ZM305.6 194.6L305.2 194.7L305.2 194.5L305.3 194.4Z"},{"code":"AZ","name":"Azerbaijan","d":"M619.5 147.8L619.4 147.7L620.1 147.5L620.5 148.0L621.2 148.2L622.1 148.1L622.0 148.5L622.6 148.8L622.5 149.0L623.0 149.8L621.3 149.5L620.4 148.8ZM630.3 150.9L629.6 151.0L628.0 149.8L628.8 149.4L628.3 148.8L628.9 148.4L628.0 147.7L626.6 148.2L624.0 149.7L624.0 149.3L623.7 149.0L624.2 148.9L623.6 148.4L623.9 148.2L624.0 148.0L623.2 147.9L621.5 146.9L622.4 146.8L622.6 146.3L621.2 145.5L621.0 145.2L621.6 144.7L621.1 144.3L620.2 144.1L620.5 143.9L620.0 143.6L620.7 143.2L621.9 143.4L621.9 143.6L622.5 143.8L623.1 143.8L624.1 144.1L624.5 143.6L623.2 142.6L623.8 142.0L624.2 142.2L624.7 142.2L625.7 143.0L626.2 143.6L627.4 143.8L628.1 143.1L629.0 142.8L629.5 142.1L629.8 142.3L631.9 144.8L632.7 145.4L633.8 145.6L634.3 146.2L633.1 146.1L632.1 146.4L631.5 147.9L631.6 148.6L631.4 148.7L631.1 149.4L631.0 149.5L630.7 149.1L630.3 149.9Z"},{"code":"AT","name":"Austria","d":"M525.4 128.1L525.7 127.6L525.4 127.5L526.0 127.4L527.2 127.9L527.2 128.1L527.7 127.9L527.8 127.4L529.0 127.5L529.4 127.8L531.2 127.3L532.5 127.2L532.6 127.0L533.3 127.2L533.8 127.1L534.2 127.4L534.7 127.6L534.8 127.2L534.4 127.0L534.5 126.5L534.0 126.1L534.2 125.9L535.7 125.3L536.0 124.8L536.6 124.9L536.8 124.3L537.5 124.7L539.2 124.7L539.4 124.3L539.8 124.3L540.0 123.7L542.2 124.0L542.8 124.3L544.1 124.2L545.0 124.5L545.2 124.7L545.0 125.3L545.7 126.3L545.4 126.7L545.5 127.0L544.8 127.1L544.2 126.9L543.8 127.1L544.4 127.3L544.5 127.5L544.3 127.7L543.8 127.8L543.9 128.8L542.8 129.2L542.6 129.7L539.7 129.9L538.8 130.4L533.3 129.7L532.4 129.0L532.5 128.6L531.4 128.9L530.0 128.9L529.1 129.4L527.9 129.2L527.6 128.9L527.0 129.2L525.5 128.7Z"},{"code":"AU","name":"Australia","d":"M881.8 280.8L881.6 281.7L882.0 282.0L882.4 282.6L882.9 284.7L882.8 285.4L883.4 287.0L883.9 287.3L885.3 286.7L885.7 287.4L887.4 288.5L887.4 289.9L887.9 291.4L887.8 292.3L888.7 293.5L889.1 293.6L889.1 294.0L889.7 295.5L889.4 297.1L890.2 297.8L890.1 298.6L890.4 298.9L891.2 299.5L892.0 299.6L892.4 300.0L893.1 300.0L894.0 301.0L896.3 301.9L896.7 302.3L897.0 302.8L896.6 302.8L896.5 303.1L897.9 304.5L898.2 305.4L898.5 305.6L898.7 306.8L899.2 307.8L899.5 307.7L899.9 308.1L899.8 307.5L900.1 307.1L901.4 308.2L901.7 307.7L902.0 308.2L902.2 310.5L903.1 311.3L904.0 311.9L904.9 312.2L905.7 313.4L906.6 313.9L907.1 315.0L907.8 315.6L907.8 316.2L908.4 316.9L908.2 317.8L908.4 319.6L908.3 320.1L909.5 322.8L909.6 323.9L909.6 324.4L908.9 325.5L908.7 327.1L908.1 328.8L908.1 329.7L907.9 331.0L907.4 331.9L906.8 332.6L906.6 333.6L905.9 334.2L905.7 334.2L905.8 334.4L904.8 334.8L904.0 336.0L903.8 336.4L903.4 336.6L903.4 337.5L903.0 337.7L903.3 337.7L902.6 338.4L902.3 338.9L902.1 340.3L901.9 340.3L901.8 340.7L901.5 340.8L900.5 342.4L899.9 345.0L899.8 346.7L898.6 347.4L895.4 347.5L894.3 347.8L893.1 348.5L891.6 349.7L889.9 349.8L890.2 350.3L890.6 350.1L890.6 350.7L890.4 350.9L889.8 350.2L889.2 350.3L888.8 349.7L888.3 349.6L887.7 349.3L888.1 349.0L887.9 348.6L887.4 348.6L887.2 348.9L886.6 349.2L885.9 348.8L886.4 348.8L887.0 348.2L886.4 347.7L885.1 348.3L885.8 348.5L884.3 349.1L882.8 350.1L879.9 349.0L879.2 349.0L877.9 348.7L877.6 349.0L877.1 348.9L876.0 348.2L875.0 348.0L874.4 347.7L872.8 346.0L872.6 345.5L873.0 344.5L872.6 343.8L871.9 342.8L870.6 341.7L871.1 341.6L871.4 341.8L871.4 341.2L871.2 341.1L869.4 341.9L868.5 341.8L869.1 341.1L869.4 340.3L869.3 339.6L868.2 338.1L867.8 338.8L867.2 340.6L865.0 340.8L865.4 340.0L866.4 340.0L866.6 339.2L866.7 338.1L867.1 337.3L867.8 336.6L867.6 335.6L868.0 335.3L867.8 334.5L867.4 334.0L867.4 334.6L866.5 335.6L866.0 336.7L863.8 337.7L862.4 339.3L862.6 340.2L862.1 339.9L861.7 340.1L860.9 339.3L860.3 339.2L860.6 338.9L861.2 339.1L860.6 337.5L859.7 336.7L859.3 335.7L858.1 335.5L857.6 334.4L857.9 334.4L858.0 333.9L856.4 333.0L855.2 333.0L854.0 332.4L852.6 332.5L851.3 331.7L849.7 331.2L848.8 331.5L847.0 331.4L843.9 331.7L841.5 332.7L839.5 333.2L835.8 333.3L832.7 334.8L831.3 335.1L830.3 336.6L829.4 337.4L828.6 337.6L828.2 337.4L827.4 337.4L825.7 337.6L825.5 337.3L823.7 337.2L819.6 337.6L819.0 337.9L818.5 338.6L817.1 338.9L815.0 340.2L814.3 340.4L813.6 340.5L810.7 340.2L809.3 339.7L808.2 338.7L807.4 338.4L807.0 338.5L806.7 338.3L806.7 336.4L807.2 336.7L807.6 336.7L808.0 336.4L808.5 335.6L808.3 334.2L808.6 334.0L808.6 333.5L808.5 331.7L806.9 328.8L806.6 327.4L806.6 325.9L806.3 325.1L805.7 324.4L805.4 323.6L804.4 322.4L804.1 320.5L801.8 317.5L802.2 317.7L802.3 317.2L802.9 318.5L803.3 318.6L803.6 318.3L803.6 317.9L802.9 317.3L802.4 316.3L802.5 316.0L803.2 316.6L803.3 317.4L803.4 317.4L803.6 317.1L804.0 317.9L804.2 318.0L804.6 317.8L804.6 316.6L802.4 313.0L802.6 311.5L803.4 310.4L803.5 309.1L803.2 308.4L804.1 306.4L804.3 306.3L804.4 306.5L804.2 307.2L804.4 307.5L804.4 308.0L805.0 307.6L805.9 306.3L807.9 305.4L809.4 304.2L811.2 303.2L812.4 303.2L813.1 303.4L815.2 302.5L816.7 302.2L817.6 301.5L818.9 301.7L821.2 301.1L822.7 300.5L823.6 299.8L824.9 297.6L826.3 296.7L826.3 296.5L826.0 296.3L825.7 295.2L825.8 294.6L826.0 294.2L827.3 293.3L827.8 292.4L827.9 292.4L828.4 293.5L829.5 295.2L829.6 293.9L830.2 294.1L830.3 293.6L829.3 292.5L829.7 292.3L829.6 291.8L829.9 291.7L830.3 292.2L830.8 291.9L831.5 292.2L832.7 292.3L831.7 292.0L831.8 291.6L832.2 291.5L832.4 290.9L832.3 290.8L832.0 291.2L831.7 290.6L831.8 289.9L832.2 289.9L832.5 289.4L833.5 289.8L833.5 289.5L833.1 289.5L832.9 289.1L833.4 288.7L834.3 289.0L834.4 288.7L834.0 288.5L833.8 287.9L834.1 287.6L834.9 287.3L835.0 286.8L835.2 286.8L835.1 287.5L835.3 287.2L835.5 287.3L835.7 287.7L836.1 287.4L836.3 286.4L836.1 286.0L836.5 286.1L836.7 286.5L837.1 286.1L837.5 286.5L838.1 286.0L838.1 285.5L838.4 285.4L839.9 286.2L841.9 288.0L841.5 289.5L841.7 289.2L842.0 289.4L841.8 288.8L842.4 288.2L842.9 288.1L844.2 288.4L844.6 289.1L844.7 288.3L845.2 288.5L845.7 289.0L845.7 288.3L846.3 288.2L845.6 287.8L845.9 287.5L845.0 287.1L845.2 286.6L845.9 286.0L846.2 285.0L847.0 284.7L847.4 284.3L847.0 283.9L847.1 283.4L847.5 283.2L847.7 282.7L848.3 282.6L848.3 282.0L848.6 282.0L849.0 282.4L849.0 281.9L849.4 281.8L849.4 281.5L849.9 281.4L850.1 281.1L850.5 281.6L851.7 281.5L852.2 281.7L852.7 281.4L853.1 281.7L853.4 281.3L853.9 281.3L853.7 281.0L853.8 280.0L853.3 279.6L852.2 279.6L851.5 279.1L851.9 278.8L852.4 279.2L852.7 278.9L852.9 278.9L853.8 279.7L854.3 279.4L854.6 279.4L855.2 280.2L856.1 280.5L857.1 280.5L858.4 281.1L859.3 280.9L860.1 281.4L860.6 281.5L862.5 280.5L862.2 280.8L862.4 280.9L861.9 281.5L862.7 281.4L862.9 282.0L863.4 282.1L863.5 281.7L863.4 281.3L863.8 280.8L864.1 280.8L864.3 281.3L864.6 281.5L865.1 281.6L865.2 281.8L864.1 283.0L864.3 283.5L863.9 284.1L863.5 283.9L862.5 284.3L862.5 285.9L862.4 286.5L861.1 288.0L861.2 288.5L863.2 289.7L863.4 290.1L864.2 290.5L864.5 290.4L864.5 290.8L864.8 291.0L865.3 290.9L867.2 291.8L868.7 293.1L870.7 293.6L871.3 294.7L873.4 295.6L874.7 295.4L875.5 294.9L875.9 293.9L876.6 292.9L877.1 291.4L877.2 290.2L877.7 288.8L877.4 287.3L877.6 286.5L877.3 285.6L877.7 284.2L877.6 283.4L878.1 282.9L878.5 283.0L878.3 282.4L877.8 282.2L877.8 281.8L878.3 280.9L878.6 281.1L879.1 278.2L879.5 278.1L879.9 277.6L880.3 277.7L880.1 278.0L880.6 278.4L880.9 279.1L881.0 280.5ZM908.2 316.4L908.0 316.3L907.9 315.9L908.1 314.9L908.6 314.5L908.6 314.2L908.4 314.0L908.7 313.7L908.9 314.6ZM872.0 292.7L871.6 293.0L871.1 293.1L871.4 292.4L872.3 292.3L872.5 292.6ZM864.6 285.6L864.8 285.7L864.9 285.4L865.0 285.5L864.7 286.3L864.8 286.5L865.2 286.6L865.1 286.8L863.6 286.6L863.8 286.4L863.8 285.7L864.4 285.3ZM847.9 280.1L848.3 280.5L846.8 280.4L846.9 280.1L847.2 280.1L847.1 279.6L847.5 279.2ZM848.3 279.3L849.4 279.2L850.0 278.8L850.8 279.5L850.6 279.9L850.4 279.9L849.2 280.7L848.0 279.9L847.6 278.9L847.8 278.8ZM801.8 317.2L801.8 317.3L801.2 316.5L801.2 315.8ZM866.9 342.1L867.8 342.1L868.3 342.4L867.1 342.5L866.9 342.9L866.5 343.0L865.9 342.8L865.7 342.9L864.7 342.9L864.1 342.5L864.4 342.2L866.2 341.7L866.9 341.8L867.0 341.9ZM888.0 348.9L887.4 349.0L887.5 348.8ZM887.5 349.2L887.6 349.4L887.0 349.3L887.2 349.1ZM897.4 302.3L897.2 302.3L897.3 302.0ZM897.2 301.9L897.0 301.9L897.2 301.7ZM903.1 310.6L903.3 310.7L903.5 311.1L903.3 311.3L902.8 310.7L902.8 310.5ZM901.4 307.5L901.2 307.5L901.3 307.3ZM899.8 307.2L899.7 307.1L899.8 306.8ZM909.4 320.7L909.1 321.4L909.2 320.6ZM909.2 320.4L909.0 320.0L909.2 319.7ZM879.4 277.6L879.2 277.7L879.0 277.4L879.2 277.3ZM879.6 276.3L879.4 276.4L879.2 276.3L879.5 276.1ZM879.1 276.2L878.9 276.1L879.1 275.9ZM890.1 297.0L890.2 297.4L890.1 297.6L889.6 297.0ZM864.3 279.3L864.1 279.4L864.7 278.4L864.6 278.9ZM863.6 279.9L863.1 280.1L863.4 279.8L863.9 279.6ZM865.6 290.7L865.5 290.8L865.2 290.5L865.4 290.2ZM864.2 290.3L864.0 290.3L864.1 290.1L864.3 290.1ZM871.9 294.1L871.8 294.1L872.0 293.8L872.2 294.1ZM863.3 285.6L863.0 285.6L863.2 285.2ZM853.6 279.1L853.3 278.5L853.5 278.3ZM833.9 287.6L833.7 287.7L833.6 287.6L833.8 287.3ZM832.3 289.7L832.1 289.8L832.1 289.4ZM807.9 303.6L807.5 303.7L807.8 303.3ZM886.8 355.1L887.4 355.1L888.9 355.8L890.2 356.1L891.3 355.9L891.6 356.1L891.6 355.8L892.0 355.7L893.2 355.7L893.7 355.3L894.3 355.4L894.6 355.1L895.2 355.3L895.4 355.6L895.6 358.8L895.4 358.9L895.4 358.6L895.2 358.4L895.2 358.2L894.7 358.9L894.4 360.0L894.6 361.2L894.1 361.4L893.7 360.9L894.1 360.9L894.1 360.7L893.5 360.4L893.4 360.8L893.2 360.9L892.8 360.3L892.9 360.7L892.7 361.4L892.5 361.5L892.0 361.2L892.2 361.6L891.7 362.4L890.8 362.2L889.4 362.3L889.3 361.8L889.9 361.7L889.0 361.6L888.0 360.7L887.4 359.7L887.2 358.9L887.9 359.5L888.0 359.2L887.5 358.6L887.3 358.8L887.3 358.3L886.0 356.7L885.7 355.6L885.9 354.8ZM883.8 353.4L883.6 352.9L883.7 352.3L884.0 352.0L884.2 352.2L884.4 353.0ZM894.7 352.5L895.5 353.1L895.3 353.4L895.5 353.6L894.9 353.8L894.4 353.1L894.3 352.9L894.0 352.8L894.5 352.4ZM892.9 361.9L892.8 362.1L892.4 362.1L892.3 362.0L892.8 361.6ZM894.9 360.1L894.7 360.1L894.9 359.8L895.1 359.9ZM893.2 361.5L892.8 361.3L892.9 361.1ZM886.1 354.4L886.0 354.6L885.9 354.4L886.1 354.2ZM895.5 353.9L895.9 354.2L895.7 354.4L894.7 354.1ZM895.3 354.4L895.2 354.6L895.0 354.5ZM923.7 391.0L923.7 390.5L923.9 390.4Z"},{"code":"HM","name":"Heard Island and McDonald Islands","d":"M696.6 387.0L695.9 387.1L695.3 386.6L696.9 386.9Z"},{"code":"AM","name":"Armenia","d":"M619.4 147.7L618.1 146.8L617.3 146.9L616.4 146.6L616.6 146.5L616.2 145.6L616.6 145.0L616.4 144.5L615.8 144.0L617.9 143.8L619.6 143.8L619.5 143.6L620.0 143.6L620.5 143.9L620.2 144.1L621.1 144.3L621.6 144.7L621.0 145.2L621.5 145.8L622.6 146.3L622.6 146.4L622.4 146.8L621.5 146.9L623.2 147.9L624.0 148.0L623.9 148.2L623.6 148.4L624.2 148.9L623.7 149.0L624.0 149.3L624.0 149.7L623.0 149.8L622.5 149.0L622.6 148.8L622.0 148.5L622.0 148.0L621.2 148.2L620.4 148.0L620.1 147.5Z"},{"code":"AR","name":"Argentina","d":"M346.4 327.8L345.7 328.9L345.8 329.5L345.2 331.2L345.4 331.5L344.8 332.3L345.0 333.1L344.7 333.9L344.9 335.0L344.7 335.3L344.2 335.4L343.9 336.8L344.3 338.1L343.9 338.4L344.6 339.4L346.5 340.3L347.5 341.2L347.6 341.5L347.1 342.1L347.0 342.5L347.3 343.2L347.8 343.6L348.8 343.8L348.9 344.7L348.7 345.3L346.9 347.3L346.5 348.2L344.9 349.1L340.5 350.1L337.0 350.5L335.1 350.4L333.8 350.0L333.9 351.2L334.5 351.5L334.2 351.5L334.5 351.7L334.3 352.7L333.9 352.8L333.6 353.6L333.6 354.3L334.0 354.9L333.6 355.4L332.1 356.0L330.3 356.1L327.1 355.2L327.2 355.1L327.0 355.0L326.5 355.2L326.3 356.0L326.6 357.2L326.5 358.2L326.7 358.5L327.9 358.9L327.8 359.3L328.2 359.4L329.1 359.3L329.2 359.0L328.7 358.8L329.9 358.6L330.3 359.0L330.4 360.1L330.2 360.3L329.2 360.5L329.0 360.5L328.5 359.7L328.0 359.6L326.7 360.0L326.6 360.2L328.5 360.8L327.1 361.3L326.0 362.3L325.9 362.9L326.0 363.5L325.8 363.8L326.0 364.1L325.7 364.7L324.9 365.1L324.8 365.5L325.1 365.7L325.0 366.0L323.5 365.9L322.4 366.5L321.5 366.7L319.7 368.7L320.0 369.7L321.9 371.2L324.4 371.6L324.7 372.0L324.6 372.6L324.3 373.0L323.4 373.3L324.2 373.3L324.5 373.6L323.0 374.6L321.2 375.4L320.1 376.2L319.5 376.9L319.2 378.5L318.9 378.8L318.0 379.2L317.4 378.8L316.9 378.3L316.9 378.7L316.1 378.9L317.1 378.9L317.5 379.3L316.2 379.9L315.8 380.4L315.6 381.1L315.0 381.5L315.5 381.5L315.8 382.2L315.8 382.9L314.8 383.0L316.1 383.2L317.6 384.8L317.5 385.0L317.4 384.8L313.4 384.1L308.1 384.0L308.1 383.7L306.9 382.9L307.2 382.2L307.0 381.7L307.3 381.2L307.1 380.6L306.6 380.5L304.9 380.8L304.5 379.8L304.0 379.2L303.9 378.7L304.1 378.4L303.8 377.8L304.1 377.1L305.0 377.1L304.9 376.8L305.2 376.3L306.4 375.8L306.4 375.1L307.1 374.7L307.2 374.3L306.6 373.4L307.1 372.4L308.3 371.7L308.2 370.7L308.8 370.3L308.6 369.4L308.3 369.0L309.0 368.5L308.7 368.2L308.7 367.5L309.3 367.3L309.7 366.9L309.7 366.6L309.1 365.9L307.9 365.8L307.8 365.4L310.0 365.4L310.2 364.9L310.1 364.6L308.5 364.4L308.5 363.7L308.9 363.2L308.5 362.8L308.7 362.4L308.3 362.0L308.3 361.7L308.7 361.5L308.6 361.3L307.9 361.1L307.6 360.8L307.6 359.8L307.9 359.5L307.7 358.9L307.9 358.6L308.4 358.6L308.7 358.4L308.2 357.4L308.3 355.4L308.2 354.9L308.8 354.1L308.5 353.6L308.9 353.2L308.7 352.2L309.2 352.1L309.5 351.3L309.6 350.4L310.8 349.9L311.0 349.5L310.8 349.1L310.6 348.1L310.2 347.3L310.3 346.5L310.1 346.2L310.4 345.7L310.2 345.0L310.5 344.2L311.3 343.8L311.4 343.5L312.3 343.0L312.2 341.6L311.9 340.9L312.3 340.6L312.6 339.5L313.2 338.4L313.7 338.2L313.6 337.0L313.8 335.8L313.3 335.8L313.1 335.6L313.3 334.8L313.0 334.6L312.9 333.7L312.4 332.9L312.4 332.6L312.7 332.4L312.1 332.1L311.8 331.4L311.9 330.7L311.9 330.3L312.5 330.0L312.4 329.7L312.9 328.3L313.4 328.3L313.7 327.8L313.4 327.5L313.5 326.7L313.3 325.6L313.8 325.0L314.2 323.2L315.5 322.0L316.4 320.0L317.1 320.0L317.8 319.5L317.8 319.3L317.1 318.2L317.6 317.4L317.1 315.7L317.2 315.1L317.6 314.7L317.2 314.0L317.3 313.5L318.0 312.9L320.4 312.0L321.3 309.3L320.8 308.8L321.2 308.1L321.9 307.8L322.1 307.3L323.0 307.0L323.4 306.2L324.6 307.0L326.7 307.0L327.7 307.3L328.5 308.8L328.6 308.3L329.5 306.8L332.4 306.7L333.0 307.5L334.1 308.3L334.9 309.4L336.8 310.7L337.2 311.2L338.7 311.8L340.3 312.1L342.2 313.3L344.4 314.3L345.4 314.6L346.3 315.3L346.5 315.8L346.0 316.2L345.6 317.0L345.0 317.5L344.8 318.0L344.8 318.6L344.5 319.2L343.7 319.9L343.7 320.4L344.9 320.3L347.7 320.8L349.1 320.8L349.5 321.0L350.2 320.4L351.4 320.7L352.2 319.6L353.0 319.4L353.8 318.7L354.2 317.8L354.4 315.9L354.8 316.1L355.6 315.8L356.0 315.9L356.3 316.2L356.9 317.6L356.7 319.0L356.8 319.3L356.4 319.9L355.6 320.3L355.1 320.7L353.8 321.0L353.1 321.8L351.4 322.7L351.5 323.2L351.0 323.1L348.2 326.3L347.4 326.8ZM316.9 391.4L317.0 385.7L317.8 386.4L318.0 386.8L317.8 386.7L317.5 386.8L317.3 387.1L317.4 387.3L318.2 387.4L318.6 388.1L320.5 389.3L323.4 390.6L324.7 390.9L326.2 390.9L325.7 391.5L325.4 391.6L324.1 391.6L322.6 391.9L321.0 391.5L318.1 391.3ZM327.9 391.0L329.8 391.1L329.4 391.3L328.5 391.3L327.6 391.5L327.3 391.3ZM335.0 351.0L335.0 351.1L334.9 351.1L334.4 350.8Z"},{"code":"AG","name":"Antigua and Barb.","d":"M335.4 206.1L335.0 206.1L335.0 205.9L335.2 205.7L335.5 205.9ZM335.3 204.7L335.1 204.6L335.0 204.4L335.3 204.5Z"},{"code":"AO","name":"Angola","d":"M534.9 261.9L534.2 262.2L533.2 263.1L533.4 263.3L533.3 264.7L532.6 264.8L532.4 264.5L532.5 263.7L532.0 262.9L533.0 261.9L534.1 261.4ZM563.9 278.0L564.1 279.4L563.9 280.0L564.0 282.0L563.7 283.0L563.9 283.5L558.6 283.5L558.6 291.1L558.8 291.9L559.1 292.8L562.3 295.5L557.1 296.4L556.3 296.3L555.3 296.5L554.4 296.1L550.5 295.9L549.9 295.6L549.1 294.9L537.4 294.9L535.9 293.9L534.9 293.7L533.5 294.4L532.0 294.3L531.3 294.5L531.5 293.1L531.3 290.8L532.0 290.0L533.5 284.6L534.4 283.6L534.6 282.9L535.8 282.3L536.3 281.7L536.8 280.5L536.9 278.5L536.6 277.4L535.6 275.8L534.7 273.3L534.8 273.0L534.9 272.9L534.8 273.2L535.6 272.4L535.7 271.6L534.3 268.6L534.2 267.9L533.4 267.0L532.8 265.7L535.2 265.1L543.8 265.2L544.5 265.9L544.6 267.1L545.1 267.9L545.3 268.7L546.9 270.9L548.0 270.9L549.5 270.5L550.5 270.6L551.6 270.5L552.1 268.4L553.0 268.0L554.9 267.8L554.8 268.5L555.0 268.8L558.1 268.9L558.2 269.1L558.1 270.9L558.4 271.5L558.4 272.4L558.2 274.4L559.4 276.4L559.5 277.6L559.1 278.1L559.3 278.7L559.5 278.9L560.2 278.5L561.5 278.6L562.6 278.3L563.6 278.4Z"},{"code":"AD","name":"Andorra","d":"M504.5 140.4L503.9 140.6L503.8 140.3L504.2 140.1L504.6 140.2Z"},{"code":"DZ","name":"Algeria","d":"M522.9 154.8L522.9 155.1L521.9 155.9L522.3 156.3L522.0 157.7L522.4 159.3L522.0 160.5L520.0 162.1L520.0 162.8L520.6 164.2L521.6 164.8L522.2 166.1L524.1 167.3L525.4 172.1L524.8 172.4L525.7 173.6L526.1 174.8L526.4 178.4L526.0 179.5L526.4 180.8L526.4 181.4L526.3 181.6L525.3 182.1L525.1 182.6L526.7 184.7L526.7 185.4L527.3 186.6L527.7 186.9L528.5 186.7L530.7 187.3L531.9 189.4L520.0 196.2L515.6 199.8L509.1 201.1L508.7 201.0L508.3 200.6L508.7 200.0L508.5 199.0L508.3 198.8L506.4 198.3L505.9 197.8L504.7 197.6L504.3 197.0L503.1 196.3L503.1 195.6L488.0 186.1L476.8 179.7L476.9 176.0L478.0 175.3L481.0 173.6L482.3 173.8L482.6 173.5L482.7 173.1L484.0 173.1L485.5 172.8L486.2 172.2L486.8 171.5L488.5 170.9L489.4 170.3L490.2 170.2L490.3 169.9L489.8 169.6L489.9 169.2L489.7 168.5L490.0 168.3L490.8 168.3L492.0 167.9L492.4 167.3L493.5 167.2L496.7 167.2L496.7 166.6L497.2 166.3L496.1 165.5L495.5 164.1L495.7 163.5L495.4 162.9L495.4 161.9L495.2 161.4L495.4 161.2L495.1 160.8L495.2 160.4L494.3 159.9L494.1 159.5L494.9 159.5L495.5 159.3L497.1 158.3L498.9 157.6L499.9 157.6L500.8 156.8L503.4 155.9L506.9 155.7L507.9 155.2L509.4 155.2L510.1 154.9L512.7 154.9L514.1 155.5L516.2 155.0L517.3 154.4L518.5 154.8L519.3 154.7L519.2 154.4L521.1 155.0Z"},{"code":"AL","name":"Albania","d":"M551.6 142.1L551.6 141.6L551.4 141.3L552.5 140.1L552.8 140.5L553.5 140.3L554.0 140.9L554.7 141.3L554.9 141.9L554.7 142.8L554.5 143.0L554.6 143.6L555.2 144.5L555.8 144.6L556.1 145.3L555.9 145.6L555.5 145.7L555.1 146.6L554.2 146.9L554.4 147.4L553.9 147.8L553.3 147.6L552.9 146.8L552.0 146.3L551.5 145.8L551.9 145.8L551.6 145.2L551.9 144.5L551.8 143.2L552.2 142.7L552.2 142.3Z"},{"code":"AF","name":"Afghanistan","d":"M677.4 153.7L678.9 153.8L679.5 154.1L680.0 153.9L680.5 154.0L680.9 154.5L681.5 154.8L683.8 153.8L684.8 154.3L685.1 154.1L685.1 153.6L685.3 153.2L687.2 153.1L687.3 152.9L687.2 152.2L688.3 151.2L689.0 150.9L690.0 151.3L690.2 151.6L690.1 152.3L690.9 152.3L690.5 154.3L690.7 155.0L691.1 155.4L691.5 155.4L693.0 154.7L693.8 154.5L694.4 153.9L695.7 153.4L696.6 153.5L696.4 154.0L698.3 153.5L699.1 153.6L699.7 154.0L699.3 153.9L698.3 154.2L698.8 154.6L697.4 155.1L696.7 154.9L695.0 155.0L692.7 155.3L691.4 156.1L691.0 156.1L690.0 156.9L689.8 157.1L690.4 157.5L690.9 158.4L690.8 159.0L691.0 159.3L689.2 161.0L689.6 161.4L689.5 162.2L688.4 162.5L686.7 162.2L686.4 162.3L686.3 162.6L687.0 163.3L687.4 164.0L687.4 164.2L686.5 164.6L685.3 164.9L685.1 165.8L684.6 166.4L684.7 167.7L683.7 168.5L682.9 168.0L682.5 168.1L681.8 168.0L680.2 168.8L680.6 169.2L679.9 169.5L678.2 169.4L676.9 170.6L676.6 172.4L676.8 172.7L676.5 173.1L673.6 173.8L671.7 173.8L670.9 174.2L669.5 174.0L666.6 174.2L662.2 173.0L664.8 170.3L664.7 169.4L664.4 169.1L662.2 168.8L662.2 166.9L661.5 164.8L661.5 164.6L662.4 163.6L661.4 163.3L661.3 162.1L661.7 161.6L662.4 161.5L661.9 161.0L662.5 160.7L662.9 160.1L663.1 159.5L662.9 159.1L663.2 159.0L663.4 158.2L663.6 158.2L664.3 158.7L665.3 158.6L666.2 159.3L667.2 159.1L668.2 158.6L668.5 158.0L668.3 157.6L670.7 157.2L672.0 156.3L672.8 154.3L673.6 154.0L674.8 154.0L675.0 153.4L675.4 153.2L676.3 153.6Z"}];

  const NEXUS_MARKET_COORDINATES = {
      US:[-98,39],CA:[-106,57],MX:[-102,23],BR:[-52,-10],AR:[-64,-34],CL:[-71,-33],CO:[-74,4],
      GB:[-3,55],IE:[-8,53],FR:[2,46],DE:[10,51],ES:[-4,40],IT:[12,42],NL:[5,52],BE:[4,51],CH:[8,47],AT:[14,47],DK:[9,56],NO:[8,62],SE:[15,62],FI:[26,64],PL:[19,52],PT:[-8,39],TR:[35,39],IL:[35,31],
      ZA:[25,-29],NG:[8,9],EG:[30,26],AE:[54,24],SA:[45,24],IN:[79,22],PK:[69,30],BD:[90,24],
      JP:[138,37],KR:[128,36],TW:[121,24],HK:[114,22],SG:[104,1],MY:[102,4],TH:[101,15],VN:[108,16],PH:[122,12],ID:[118,-2],KE:[38,0],
      AU:[134,-25],NZ:[174,-41]
    };

  function render(root, data, onSelect, pipeline = {}, selectedRegion = "", onRegionSelect, onFetchNewsEvidence, mapRoot = root) {
    /* Revenue chip / include-news state is attached to the live root by mount().
       Keeping it on the root (not an extra render argument) preserves the
       long-standing render() call sites used by tests and incremental repaints. */
    const viewOptions = (mapRoot && mapRoot.__nexusViewOptions) || root.__nexusViewOptions || {};
    // The KR 검색·쇼핑 curated fallback is a displayable observation (flagged
    // curated_fallback=true so the UI labels it 폴백). Normalize only its display
    // status so the existing freshness filters keep including it; stale rows are
    // untouched and never become fresh.
    const hotExtra = (() => {
      const base = Array.isArray(data.trends) ? data.trends : [];
      const extra = root.__ngiHotExtraRows instanceof Map ? [...root.__ngiHotExtraRows.values()].flat() : [];
      if (!extra.length) return base;
      const keyOf = (t) => `${t?.region || t?.country_code || ""}|${t?.source_name || t?.source || ""}|${String(t?.topic || "").trim().toLowerCase()}`;
      const seen = new Set(base.map(keyOf));
      return base.concat(extra.filter((t) => { const k = keyOf(t); if (!t || seen.has(k)) return false; seen.add(k); return true; }));
    })();
    const allTrends = hotExtra.map((trend) => {
      if (!trend || typeof trend !== "object") return trend;
      let next = String(trend.source_status || "").trim().toLowerCase() === "fallback"
        ? { ...trend, source_status: "success", curated_fallback: true }
        : trend;
      // Honest display: a growth % is valid only for a measured metric API series
      // (e.g. YouTube public video views). RSS approximate traffic, Hacker News
      // points and the curated fallback are observations, so their growth_pct is
      // kept out of every growth slot and surfaced only as a "미연동" fact tag.
      if (next.velocity_pct !== null && next.velocity_pct !== undefined && !hasVerifiedVelocityMetric(next)) {
        next = { ...next, velocity_pct: null, velocity_unverified_pct: next.velocity_pct, velocity_unverified: true };
      }
      return next;
    });
    const includeNews = Boolean(viewOptions.includeNews);
    const activeRevenueCategory = String(viewOptions.revenueCategory || "");
    const activeChannelPurpose = ["video", "blog"].includes(String(viewOptions.channelPurpose || "")) ? String(viewOptions.channelPurpose) : "";
    const opportunityOnly = Boolean(viewOptions.opportunityOnly);
    const categoryKeyOf = (trend) => activeChannelPurpose === "blog" ? blogCategoryOf(trend).key : shortsCategoryOf(trend).key;
    const filterCategories = activeChannelPurpose === "blog" ? BLOG_CATEGORIES : REVENUE_CATEGORIES;
    root.dataset.ngiRevenueCategory = activeRevenueCategory;
    root.dataset.ngiIncludeNews = String(includeNews);
    root.dataset.ngiChannelPurpose = activeChannelPurpose;
    root.dataset.ngiOpportunityOnly = String(opportunityOnly);
    // Politics/crime/disaster news is hidden by default; the include-news toggle
    // restores it. The revenue chip narrows every panel to one of six verticals.
    const newsFilteredTrends = includeNews ? allTrends : allTrends.filter((trend) => !trend.revenue_excluded);
    const purposeFilteredTrends = activeChannelPurpose
      ? newsFilteredTrends.filter((trend) => channelPurposeOf(trend) === activeChannelPurpose)
      : newsFilteredTrends;
    const revenueFilteredTrends = activeRevenueCategory
      ? newsFilteredTrends.filter((trend) => categoryKeyOf(trend) === activeRevenueCategory)
      : newsFilteredTrends;
    /* 💰 제휴 적합 / 🎬 쇼츠 적합 — "수익형만" toggle narrows the snapshot to
       trends that carry a monetisation badge (news never does). */
    const opportunityFilteredTrends = opportunityOnly
      ? revenueFilteredTrends.filter((trend) => isMonetizableTrend(trend))
      : revenueFilteredTrends;
    const trends = activeChannelPurpose
      ? opportunityFilteredTrends.filter((trend) => channelPurposeOf(trend) === activeChannelPurpose)
      : opportunityFilteredTrends;
    // Keep historical signals visible in the evidence list, but never count them as
    // current market momentum or live map vocabulary.
    const freshTrends = trends.filter(isFreshSignal);
    const selectedMarketTrends = selectedRegion
      ? trends.filter((trend) => String(trend.country_code || trend.region || "").trim().toUpperCase() === selectedRegion)
      : [];
    const selectedMarketFreshTrends = selectedMarketTrends.filter(isFreshSignal);
    /* The right market panel lists the market's own Top 10 (and the full returned
       list once the "최신 신호" card is pressed). */
    const MARKET_TOP_LIMIT = 10;
    const selectedMarketMomentum = selectedMarketFreshTrends.map((trend) => ({ ...trend, _velocity: signalCount(trend.velocity_pct) })).filter((trend) => trend._velocity !== null);
    const selectedMarketRising = selectedMarketMomentum.filter((trend) => trend._velocity > 0).length;
    const selectedMarketFalling = selectedMarketMomentum.filter((trend) => trend._velocity < 0).length;
    const selectedMarketSources = new Set(selectedMarketFreshTrends.map((trend) => String(trend.source_name || trend.source || "").trim()).filter(Boolean)).size;
    const selectedMarketCategories = new Map();
    selectedMarketFreshTrends.forEach((trend) => { const category = String(trend.category || "").trim() || tr("카테고리 미분류"); selectedMarketCategories.set(category, (selectedMarketCategories.get(category) || 0) + 1); });
    const selectedMarketLeadingCategory = [...selectedMarketCategories.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))[0]?.[0] || tr("카테고리 미분류");
    const selectedMarketLeaders = selectedMarketMomentum.slice().sort((a, b) => Math.abs(b._velocity) - Math.abs(a._velocity)).slice(0, 3);
    const selectedMarketLeaderMax = Math.max(1, ...selectedMarketLeaders.map((trend) => Math.abs(trend._velocity)));
    const selectedMarketAnalysisMarkup = selectedRegion ? `<section class="ngi-market-analysis" aria-label="${esc(tr("시장 변화 분석"))}">
      <div class="ngi-market-analysis-head"><strong>${esc(tr("시장 변화 분석"))}</strong><span>${esc(tr("변화율 측정"))} ${number(selectedMarketMomentum.length)} / ${number(selectedMarketFreshTrends.length)}</span></div>
      <div class="ngi-market-analysis-grid"><div><small>${esc(tr("상승 신호"))}</small><strong>${number(selectedMarketRising)}</strong></div><div><small>${esc(tr("하락 신호"))}</small><strong>${number(selectedMarketFalling)}</strong></div><div><small>${esc(tr("주요 카테고리"))}</small><strong>${esc(selectedMarketLeadingCategory)}</strong></div><div><small>${esc(tr("관측 출처 수"))}</small><strong>${number(selectedMarketSources)}</strong></div></div>
      <p>${esc(tr("변화율이 실제 제공된 신호만 집계합니다."))}</p>
      <div class="ngi-market-leaders"><strong>${esc(tr("시장 내 주요 변화 신호"))}</strong>${selectedMarketLeaders.length ? selectedMarketLeaders.map((trend) => { const width = Math.max(3, Math.min(100, Math.abs(trend._velocity) / selectedMarketLeaderMax * 100)); const direction = trend._velocity > 0 ? "is-rising" : trend._velocity < 0 ? "is-falling" : "is-flat"; const label = trend._velocity > 0 ? tr("상승") : trend._velocity < 0 ? tr("하락") : tr("유지"); return `<article class="${direction}"><div>${trendTitleMarkup({ topic: trend.topic || tr("제목 미확인") })}<span>${esc(label)} · ${pct(trend._velocity)}</span></div><i><em style="width:${width.toFixed(1)}%"></em></i></article>`; }).join("") : `<span class="ngi-market-analysis-empty">${esc(tr("변화율 자료 미제공"))}</span>`}</div>
    </section>` : "";
    const coverage = Array.isArray(data.country_coverage) ? data.country_coverage : [];
    const crossMarket = Array.isArray(data.cross_market_topics) ? data.cross_market_topics : [];
    const crossLanguage = Array.isArray(data.cross_language_topics) ? data.cross_language_topics : [];
    const topicFocus = buildTopicFocus(freshTrends.length ? freshTrends : trends);
    lastTopicFocus = topicFocus;
    try {
      const serverTopics = (Array.isArray(data.cross_market_topics) ? data.cross_market_topics : []).map((entry) => {
        const byCode = new Map();
        (Array.isArray(entry?.market_evidence) ? entry.market_evidence : []).forEach((evidence) => {
          const code = String(evidence?.region || "").toUpperCase();
          if (!code) return;
          const at = Date.parse(evidence?.recorded_at || evidence?.observed_at || "");
          const prev = byCode.get(code);
          byCode.set(code, { code, at: Number.isFinite(at) ? Math.min(prev?.at ?? Infinity, at) : (prev?.at ?? null) });
        });
        return { title: String(entry?.topic || "").slice(0, 60), markets: [...byCode.values()].map((m) => ({ code: m.code, at: Number.isFinite(m.at) ? m.at : null, xy: NEXUS_MARKET_COORDINATES[m.code] || null })) };
      }).filter((topic) => topic.title && topic.markets.length >= 2).slice(0, 6);
      const focusTopics = topicFocus.filter((topic) => topic.marketCount >= 2).slice(0, 6).map((topic) => ({
        title: String(topic.topic || "").slice(0, 60),
        markets: topic.markets.map((market) => ({ code: market.code, at: Number.isFinite(market.observedAt) ? market.observedAt : null, xy: NEXUS_MARKET_COORDINATES[market.code] || null }))
      }));
      const merged = [...serverTopics];
      focusTopics.forEach((topic) => { if (!merged.some((m) => m.title === topic.title) && merged.length < 6) merged.push(topic); });
      document.dispatchEvent(new CustomEvent("nexus:topic-focus", { detail: { topics: merged } }));
    } catch (error) { /* replay panel is optional */ }
    const focusTopic = topicFocus.find((topic) => topic.key === activeTopicKey) || topicFocus[0] || null;
    const identityCandidates = Array.isArray(data.identity_candidates) ? data.identity_candidates : [];
    const canonicalIdentityAvailable = data.canonical_identity_metadata_available !== false;
    const categories = Array.isArray(data.category_summary) ? data.category_summary : [];
    const scanCandidate = data.fallback_scan || data.scan;
    const scan = scanCandidate && typeof scanCandidate === "object" ? scanCandidate : {};
    const sourceSummary = scan.source_summary && typeof scan.source_summary === "object" ? scan.source_summary : {};
    const sourceEntries = Object.entries(sourceSummary).filter(([, details]) => details && typeof details === "object");
    const failedSourceEntries = sourceEntries.filter(([, details]) => details.status === "failed");
    const fallbackScannedRegions = Array.isArray(data.fallback_scanned_regions) ? data.fallback_scanned_regions : [];
    const fallbackRegions = Array.isArray(data.fallback_regions) ? data.fallback_regions : [];
    const fallbackRegionNote = fallbackScannedRegions.length ? `<p class="ngi-disclaimer">${esc(tr("이번 요청에서 검사한 시장"))}:  ${fallbackScannedRegions.map(esc).join(" · ")}${fallbackRegions.length ? ` · ${esc(tr("대체 수집 대상"))}:  ${fallbackRegions.map(esc).join(" · ")}` : ""}</p>` : "";

    /* Sections that measured nothing collapse to one status line instead of a
       large empty card, so the expert view keeps its density. */
    const compactStateLine = (label, text) => `<p class="ngi-state-line" data-compact-state><span>${esc(tr(label))}</span><em>${esc(tr(text))}</em></p>`;
    const intelPanel = (cls, kicker, heading, countText, rows, emptyText) => `<article class="ngi-intel-panel ${cls}${rows ? "" : " is-compact"}"><div class="ngi-panel-heading"><div><span class="ngi-kicker">${esc(tr(kicker))}</span><h3>${esc(tr(heading))}</h3></div><span>${countText}</span></div>
        ${rows || `<p class="ngi-panel-empty is-compact">${esc(tr(emptyText))}</p>`}</article>`;
    const sourceHealthPanel = (sourceEntries.length || scan.status) ? `<section class="ngi-section" aria-label="${esc(tr("수집 소스 상태"))}">
      <div class="ngi-section-head"><div><span class="ngi-kicker">${esc(tr("수집 소스 상태"))}</span><h3>${esc(tr("공개 피드 수집 상태"))}</h3></div>
        <span class="ngi-health-state ngi-health-${esc(scan.status || "unknown")}">${esc(scan.status || "상태 미확인")}</span></div>
      <div class="ngi-health-metrics"><div><small>${esc(tr("성공 소스"))}</small><strong>${number(scan.successful_sources ?? sourceEntries.filter(([, item]) => item.status === "success").length)}</strong></div>
        <div><small>${esc(tr("실패 소스"))}</small><strong>${number(scan.failed_sources ?? failedSourceEntries.length)}</strong></div>
        <div><small>${esc(tr("수집 신호"))}</small><strong>${number(scan.item_count ?? trends.length)}</strong></div></div>
      ${fallbackRegionNote}\n      ${failedSourceEntries.length ? `<div class="ngi-health-failures" role="status"><strong>${esc(tr("확인 필요한 소스"))}</strong>${failedSourceEntries.map(([name, item]) => `<span><b>${esc(name)}</b> · ${esc(item.region || "지역 미확인")} · ${esc(item.error || "수집 실패")}</span>`).join("")}</div>` : '<p class="ngi-disclaimer">이번 수집 기록에 등록된 피드 실패가 없습니다. 이는 소스의 상시 가용성을 보장하지 않습니다.</p>'}
    </section>` : compactStateLine("공개 피드 수집 상태", "이번 수집 기록에 등록된 소스 상태가 없습니다");
    const timeline = (Array.isArray(data.global_timeseries) ? data.global_timeseries : [])
      .filter((point) => point && /^\d{4}-\d{2}-\d{2}$/.test(String(point.date || ""))
        && Number.isFinite(Number(point.observation_count)) && Number(point.observation_count) >= 0)
      .slice(-14);
    const replayRows = (Array.isArray(data.market_timeseries) ? data.market_timeseries : [])
      .filter((point) => point && /^\d{4}-\d{2}-\d{2}$/.test(String(point.date || ""))
        && /^[A-Z]{2}$/.test(String(point.region || "").toUpperCase())
        && Number.isFinite(Number(point.observation_count)) && Number(point.observation_count) > 0)
      .slice(-5000);
    const replayDays = [...new Set(replayRows.map((point) => point.date))].sort().slice(-14);
    const replayByDate = new Map(replayDays.map((date) => [date, replayRows
      .filter((point) => point.date === date)
      .sort((a, b) => Number(b.observation_count) - Number(a.observation_count) || String(a.region).localeCompare(String(b.region)))]));
    /* One-line observation bar: the day scrubber and its per-market recap sit under
       the map without pushing the map + market panel off the first screen. */
    const replayMarkup = replayDays.length ? `<div class="ngi-replay ngi-map-controls" data-market-replay aria-label="${esc(tr("시장 관측 이력 재생"))} · ${esc(tr("날짜별 관측 기록 재생"))}" title="${esc(tr("저장된 일별 관측만 표시합니다. 미수집 날짜·시장은 0으로 보간하지 않습니다."))}">
      <div class="ngi-map-control-row">
        <button type="button" class="ngi-replay-toggle" data-replay-toggle aria-pressed="false">${esc(tr("재생"))}</button>
        <div class="ngi-control-range"><span class="ngi-control-calendar" aria-hidden="true">▦</span><output data-replay-date>${esc(replayDays[replayDays.length - 1])}</output><span class="ngi-control-span">${esc(replayDays[0])} ~ ${esc(replayDays[replayDays.length - 1])}</span></div>
        <div class="ngi-control-scrubber"><input type="range" min="0" max="${replayDays.length - 1}" value="${replayDays.length - 1}" step="1" data-replay-day aria-label="${esc(tr("시장 관측 날짜 선택"))}"/><div class="ngi-replay-scale"><span>${esc(replayDays[0])}</span><span>${esc(replayDays[replayDays.length - 1])}</span></div></div>
        <label class="ngi-control-speed">${esc(tr("속도"))} <select data-replay-speed aria-label="${esc(tr("재생 속도"))}"><option value="1">1x</option><option value="2">2x</option><option value="4">4x</option></select></label>
        <button type="button" class="ngi-live-toggle" data-live-view aria-pressed="false"><i aria-hidden="true"></i>${esc(tr("실시간 보기"))}</button>
      </div>
      <details class="ngi-replay-detail"><summary>${esc(tr("날짜별 관측 기록 재생"))}</summary><div class="ngi-replay-summary" data-replay-summary aria-live="polite"></div></details>
    </div>` : `<div class="ngi-replay-empty">${esc(tr("시장별 날짜 관측 이력이 없어 재생할 데이터가 없습니다."))}</div>`;
    const timelineChart = timeline.length ? (() => {
      const width = 720, top = 18, bottom = 142, height = bottom - top;
      const maxValue = Math.max(1, ...timeline.map((point) => Number(point.observation_count)));
      const x = (index) => timeline.length === 1 ? width / 2 : index * width / (timeline.length - 1);
      const y = (point) => bottom - Number(point.observation_count) / maxValue * height;
      const coordinates = timeline.map((point, index) => ({ x: x(index), y: y(point), point }));
      const line = coordinates.map((point, index) => `${index ? "L" : "M"}${point.x.toFixed(1)} ${point.y.toFixed(1)}`).join(" ");
      return `<svg class="ngi-timeline-svg" viewBox="0 0 720 190" role="img" aria-label="${esc(tr("날짜별 전체 시장 관측 건수"))}">
        <line x1="0" y1="18" x2="720" y2="18" class="ngi-chart-grid"/><line x1="0" y1="80" x2="720" y2="80" class="ngi-chart-grid"/><line x1="0" y1="142" x2="720" y2="142" class="ngi-chart-grid"/>
        <polygon points="${coordinates.map((point) => `${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(" ")} 720,142 0,142" class="ngi-timeline-area"/>
        <path d="${line}" class="ngi-timeline-line"/>
        ${coordinates.map(({x:cx,y:cy,point}) => `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="4" class="ngi-timeline-dot"><title>${esc(point.date)} · ${countLabel(point.observation_count, "개 관측")}</title></circle>`).join("")}
        ${[0, Math.floor((timeline.length - 1) / 2), timeline.length - 1].filter((index, position, values) => values.indexOf(index) === position).map((index) => `<text x="${x(index).toFixed(1)}" y="174" text-anchor="${index === 0 ? "start" : index === timeline.length - 1 ? "end" : "middle"}" class="ngi-chart-label">${esc(timeline[index].date.slice(5))}</text>`).join("")}
      </svg>`;
    })() : `<div class="ngi-empty">${esc(tr("실제 관측 이력이 쌓이면 날짜별 글로벌 추이가 표시됩니다. 아직 그래프를 만들 관측 데이터가 없습니다."))}</div>`;
    const global = data.global_summary || {};
    const visibleTrendCount = trends.length;
    const total = Number(global.display_signal_count ?? global.observed_signal_count ?? visibleTrendCount);
    const countries = Number(global.display_market_count ?? global.observed_market_count ?? new Set(trends.map((t) => t.country_code).filter(Boolean)).size);
    const configured = Number(global.configured_market_count ?? coverage.length);
    const freshMarkets = global.fresh_observed_market_count == null ? null : Number(global.fresh_observed_market_count);
    const staleOnlyMarkets = global.stale_only_market_count == null ? null : Number(global.stale_only_market_count);
    const sources = Number(global.display_source_count ?? global.observed_source_count ?? new Set(trends.map((t) => t.source).filter(Boolean)).size);
    const coveragePct = global.display_coverage_pct ?? global.coverage_pct;
    const cards = trends.map((trend, index) => {
      const shortsExcluded = trend.content_category === "public_interest"
        || trend.shorts_recommendation_status === "excluded_public_interest";
      const actionLabel = shortsExcluded
        ? shortsEvidenceStatusLabel("excluded_public_interest")
        : tr("1차 승인 요청");
      const url = safeUrl(trend.source_url);
      const delta = Number(trend.velocity_pct);
      const direction = Number.isFinite(delta) ? (delta >= 0 ? "up" : "down") : "flat";
      const opportunity = opportunityOf(trend);
      const monetizable = Boolean(opportunity.affiliate_fit || opportunity.shorts_fit);
      const velocityPerHour = trendViewsPerHour(trend);
      const velocityRounded = velocityPerHour === null ? null : Math.round(velocityPerHour * 100) / 100;
      return `<article class="ngi-trend${monetizable ? " is-monetizable" : ""}" data-index="${index}" data-opportunity="${monetizable ? esc(opportunity.recommended_format) : "general"}">
        <div class="ngi-trend-top"><span class="ngi-country">${esc(trend.country_code || "전 세계")}</span>${platformBadge(classifyTrendPlatform(trend))}<span class="ngi-source">${esc(trend.source || "출처 미확인")}</span></div>
        <h3>${trendTitleMarkup({ ...trend, topic: trend.topic || "제목 미확인" })}</h3>
        ${monetizable ? `<div class="ngi-opportunity" data-opportunity-card="${esc(opportunity.recommended_format)}">${opportunityBadgeMarkup(trend)} ${opportunityFormatMarkup(trend)}<p class="ngi-opportunity-reason" data-opportunity-reason>${esc(tr(opportunity.opportunity_reason))}</p></div>` : ""}
        ${trend.outlier_eligible === true && Number.isFinite(Number(trend.outlier_ratio)) ? `<span class="ngi-fact-tag is-metric" data-outlier-badge title="${esc(tr("조회수 ÷ 채널 구독자 수"))}">Outlier ${number(Math.round(Number(trend.outlier_ratio) * 100) / 100)}x</span>` : ""}${velocityRounded === null ? "" : `<span class="ngi-fact-tag is-velocity" data-velocity-badge data-velocity-value="${velocityRounded}" title="${esc(tr("조회수 ÷ 게시 후 경과 시간(최소 1시간)"))}">${esc(number(velocityRounded))} v/h</span>`}
        <div class="ngi-interest-meta"><span class="ngi-interest-category">${esc(shortsInterestCategoryLabel(trend.content_category || "unclassified"))}</span><span class="ngi-interest-status">${esc(shortsEvidenceStatusLabel(trend.shorts_recommendation_status || "review_required"))}</span></div>
        <p class="ngi-interest-reason">${esc(trend.shorts_recommendation_reason || tr("관심 분야와 영상 성과 근거를 확인해야 합니다."))}</p>
        <p>${esc(trend.category || "카테고리 미분류")} · ${esc(trend.source_status || "출처 상태 미확인")}${trend.stale ? " · 이전 관측" : ""}</p>
        <div class="ngi-signal"><strong>${number(trend.source_score)}</strong><span>${esc(trend.source_score_label || "출처 점수")} · 순위 ${number(trend.source_rank)}</span><b class="ngi-${direction}">${pct(trend.velocity_pct)}</b></div>
        <div class="ngi-card-actions"><button type="button" data-select="${index}" ${shortsExcluded ? "disabled" : ""} aria-label="${esc(actionLabel)}: ${esc(trend.topic || tr("트렌드"))}">${esc(actionLabel)}</button>${url ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">출처 ↗</a>` : ""}</div>
      </article>`;
    }).join("");
    const coverageByRegion = new Map(coverage.map((country) => [String(country.region || "").toUpperCase(), country]));
    const selectedScan = data.fallback_scan || data.scan || {};
    const selectedSourceEntries = Object.entries(selectedScan.source_summary && typeof selectedScan.source_summary === "object" ? selectedScan.source_summary : {})
      .filter(([, item]) => item && typeof item === "object"
        && String(item.region || "").trim().toUpperCase() === selectedRegion);
    const selectedSourceMarkup = selectedSourceEntries.map(([name, item]) => {
      const state = item.status === "success" ? "success" : item.status === "failed" ? "failed" : "unknown";
      const label = state === "success" ? tr("수집 성공") : state === "failed" ? tr("수집 실패") : tr("상태 미확인");
      const count = Number.isFinite(Number(item.item_count)) ? Math.max(0, Number(item.item_count)) : null;
      return `<div class="ngi-market-source-row"><span class="ngi-source-state is-${state}"></span><strong>${esc(name)}</strong><small>${esc(label)}${count === null ? "" : " · " + countLabel(count, "개 신호")}</small></div>`;
    }).join("");
    const googleTrendEntries = selectedSourceEntries.filter(([name]) => /google.*trends/i.test(name));
    const googleSuccessCount = googleTrendEntries.filter(([, item]) => item.status === "success").length;
    const googleFailedCount = googleTrendEntries.filter(([, item]) => item.status === "failed").length;
    const googleSignalCount = googleTrendEntries.reduce((sum, [, item]) => sum + Math.max(0, Number(item.item_count) || 0), 0);
    const googleTrendStatus = googleTrendEntries.length
      ? tr("Google Trends 실행 결과").replace("{success}", String(googleSuccessCount)).replace("{failed}", String(googleFailedCount)).replace("{signals}", String(googleSignalCount))
      : tr("이번 실행 기록 없음");
    const naverGateEnabled = data.naver_datalab_enabled === true;
    const selectedScanTimestamp = selectedScan.completed_at || selectedScan.updated_at || null;
    const selectedScanTimeMarkup = selectedScanTimestamp
      ? `<small class="ngi-market-source-time">${esc(tr("최근 수집 확인"))}: ${esc(recordedTimeLabel(selectedScanTimestamp))}</small>`
      : `<small class="ngi-market-source-time">${esc(tr("수집 확인 시각 미제공"))}</small>`;
    const krShopping = data.kr_search_shopping && typeof data.kr_search_shopping === "object" ? data.kr_search_shopping : null;
    const krShoppingSources = krShopping && krShopping.sources && typeof krShopping.sources === "object" ? Object.values(krShopping.sources).filter((item) => item && typeof item === "object") : [];
    const krShoppingStatusMarkup = krShoppingSources.length ? `<div class="ngi-kr-shopping-sources" data-kr-search-shopping-status>${krShoppingSources.map((source) => {
      const status = String(source.status || "unknown");
      const stateLabel = status === "success" ? tr("실시간 검색") : status === "fallback" ? tr("큐레이션 폴백") : tr("수집 실패");
      const count = Number.isFinite(Number(source.item_count)) ? ` · ${countLabel(Number(source.item_count), "개 신호")}` : "";
      return `<div class="ngi-market-provider-row is-kr-search-shopping"><strong>${esc(source.name || tr("KR 검색·쇼핑"))}</strong><small class="is-${esc(status)}">${esc(stateLabel)}${count}</small></div>`;
    }).join("")}</div>` : "";
    const selectedProviderStatusMarkup = selectedRegion ? `<section class="ngi-market-source-status" aria-label="${esc(tr("선택 시장별 수집 소스 상태"))}">
      <div class="ngi-market-source-heading"><strong>${esc(tr("시장별 소스 상태"))}</strong><small>${esc(tr("이번 API 응답에 포함된 실행 기록만 표시합니다."))}</small>${selectedScanTimeMarkup}</div>
      ${selectedSourceMarkup || `<p>${esc(tr("선택 시장의 이번 실행별 소스 상태 기록이 없습니다."))}</p>`}
      <div class="ngi-market-provider-row"><strong>Google Trends</strong><small>${esc(googleTrendStatus)}</small></div>
      ${krShoppingStatusMarkup}
      <div class="ngi-market-provider-row"><strong>NAVER DataLab</strong><small data-naver-provider-status>${esc(tr(naverGateEnabled ? "기능 활성 · 요청 시 인증 및 월간 예산 확인" : "기능 비활성 · 관리자 설정 필요"))}</small></div>
      <div class="ngi-market-provider-row"><strong>${esc(tr("썸트렌드 (Sometrend)"))}</strong><small>${esc(tr("상업 라이선스 미확인 · 자동 수집 제외"))}</small></div>
      <div class="ngi-market-provider-row"><strong>retailDB</strong><small>${esc(tr("유료 데이터 제공 · 자동 수집 제외"))}</small></div>
      <p class="ngi-disclaimer">${esc(tr("기능 활성은 실제 수집 성공을 뜻하지 않습니다. NAVER 조회는 사용자가 직접 실행할 때만 요청됩니다."))}</p>
    </section>` : "";

    const mapPoints = Object.entries(NEXUS_MARKET_COORDINATES).map(([code, coordinates]) => {
      const country = coverageByRegion.get(code);
      const anchor = outlineAnchor(code) || { x: 20 + (coordinates[0] + 180) / 360 * 960, y: 18 + (90 - coordinates[1]) / 180 * 464 };
      const x = anchor.x;
      const y = anchor.y;
      const status = country ? (country.coverage_status || "not_observed") : "not_configured";
      const knownName = localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === code)) || country?.name || code;
      return { code, name: knownName, x, y, status, signals: signalCount(country?.fresh_signal_count), observations: signalCount(country?.observation_count) };
    });
    const wordCloudItems = selectedRegion ? selectedMarketFreshTrends : freshTrends;
    const globalWordStats = collectTrendWords(wordCloudItems).slice(0, 24);
    const placedWordBoxes = [];
    const globalWordMarkup = globalWordStats.map((word, index) => {
      let weightedX = 0, weightedY = 0, totalWeight = 0;
      word.marketCounts.forEach((count, code) => {
        const anchor = coordinateOf(code); if (!anchor) return;
        const weight = Math.max(1, count);
        weightedX += anchor[0] * weight;
        weightedY += anchor[1] * weight; totalWeight += weight;
      });
      const centerX = totalWeight ? weightedX / totalWeight : 500, centerY = totalWeight ? weightedY / totalWeight : 250;
      const fontSize = Math.round(Math.min(27, Math.max(12, 12 + Math.log2(word.count + 1) * 3.4)));
      const boxWidth = Math.min(220, Math.max(54, [...word.term].length * fontSize * 0.66 + 24)), boxHeight = fontSize + 18;
      let position = { x: centerX, y: centerY };
      for (let attempt = 0; attempt < 120; attempt += 1) {
        const radius = attempt === 0 ? 0 : 18 + Math.ceil(attempt / 6) * 18, angle = index * 2.399963 + attempt * 2.399963;
        const candidate = { x: Math.max(48, Math.min(952, centerX + Math.cos(angle) * radius)), y: Math.max(58, Math.min(458, centerY + Math.sin(angle) * radius)) };
        const overlapsWord = placedWordBoxes.some((box) => Math.abs(candidate.x - box.x) < (boxWidth + box.width) / 2 + 9 && Math.abs(candidate.y - box.y) < (boxHeight + box.height) / 2 + 7);
        // Keep interactive labels away from the configured country hit targets so a word
        // never blocks the map control underneath it (especially dense East Asia markers).
        const overlapsCountryTarget = mapPoints.some((point) => Math.hypot(candidate.x - point.x, candidate.y - point.y) < Math.max(42, boxWidth / 2 + 22));
        position = candidate; if (!overlapsWord && !overlapsCountryTarget) break;
      }
      placedWordBoxes.push({ ...position, width: boxWidth, height: boxHeight });
      const marketClass = word.marketCount >= 4 ? "is-global" : word.marketCount >= 2 ? "is-multi" : "is-local";
      const selectedClass = selectedRegion && word.marketCodes.includes(selectedRegion) ? " is-selected-market" : "";
      return `<button type="button" class="ngi-map-word ${marketClass}${selectedClass}" data-map-word="${esc(word.term)}" data-map-visual-word="${esc(word.term)}" data-word-market-codes="${esc(word.marketCodes.join(","))}" aria-pressed="false" style="--word-size:${fontSize}px;--word-delay:${(index % 9) * 0.13}s" title="${esc(word.term)} · ${countLabel(word.count, "개 관측")} · ${countLabel(word.marketCount, "개 국가")}"><strong>${esc(word.term)}</strong><small>${countLabel(word.count, "개 관측")} · ${countLabel(word.marketCount, "개국")}</small></button>`;
    }).join("");
    const marketWordSource = selectedRegion ? selectedMarketFreshTrends : freshTrends;
    const marketWordStats = collectTrendWords(marketWordSource).slice(0, 8);
    const marketWordMarkup = marketWordStats.length ? marketWordStats.map((word) => `<button type="button" class="ngi-market-word" data-map-word="${esc(word.term)}" title="${esc(word.term)} · ${countLabel(word.count, "개 관측")}">${esc(word.term)} <small>${number(word.count)}</small></button>`).join("") : `<span class="ngi-market-words-empty">${esc(tr("아직 수집된 트렌드 단어가 없습니다."))}</span>`;
    // Design layer: the command header, the market rail and the bottom trend cards
    // read only fields the API already returns. A value the API omits stays "—".
    const selectedCountry = selectedRegion ? NEXUS_WORLD_COUNTRIES.find((item) => item.code === selectedRegion) : null;
    const selectedCoverage = coverageByRegion.get(selectedRegion);
    const selectedMarketConfiguredSources = signalCount(selectedCoverage?.configured_source_count);
    const selectedMarketSuccessfulSources = signalCount(selectedCoverage?.successful_source_count);
    const marketMatchConfidence = selectedMarketConfiguredSources
      ? Math.min(100, selectedMarketSuccessfulSources / selectedMarketConfiguredSources * 100) : null;
    const momentumValues = selectedMarketMomentum.map((trend) => trend._velocity);
    const marketMomentum = momentumValues.length ? momentumValues.reduce((sum, value) => sum + value, 0) / momentumValues.length : null;
    const responseValues = selectedMarketFreshTrends.map((trend) => Number(trend.source_score)).filter((value) => Number.isFinite(value));
    const marketResponse = responseValues.length ? responseValues.reduce((sum, value) => sum + value, 0) / responseValues.length : null;
    const percentText = (value) => value === null || value === undefined || !Number.isFinite(Number(value)) ? "—" : `${Number(value).toFixed(1)}%`;
    const selectedMarketDailyRows = replayRows.filter((row) => String(row.region || "").toUpperCase() === selectedRegion).slice(-7);
    const sparklineValues = selectedMarketDailyRows.map((row) => Math.max(0, Number(row.observation_count) || 0));
    const sparklineMax = Math.max(1, ...sparklineValues);
    const sparklineMarkup = sparklineValues.length
      ? `<span class="ngi-kpi-spark" aria-hidden="true">${sparklineValues.map((value) => `<i style="height:${Math.max(12, Math.round(value / sparklineMax * 100))}%"></i>`).join("")}</span>`
      : `<span class="ngi-kpi-spark is-empty" aria-hidden="true"><i></i><i></i><i></i><i></i></span>`;
    const detailMarketName = selectedRegion
      ? (localizedCountryName(selectedCountry) || selectedCoverage?.name || selectedRegion)
      : tr("시장 선택 대기");
    const detailCoverageStatus = selectedCoverage ? (selectedCoverage.coverage_status || "not_observed") : "not_configured";
    const detailStateLabel = selectedRegion
      ? tr(({ observed: "관찰 중", stale_only: "과거 신호", scanned_no_signals: "신호 없음", source_failed: "수집 실패", not_observed: "미관측", not_configured: "수집 대상 미설정" })[detailCoverageStatus] || "상태 미확인")
      : tr("관측 대기");
    /* Selected-market brief at the top of the right panel: observed signal count,
       freshness of the newest observation and a monetisation summary. Values come
       only from the loaded snapshot. */
    const selectedMarketMonetizableTrends = selectedMarketFreshTrends.filter((trend) => isMonetizableTrend(trend));
    const selectedMarketAffiliateTrends = selectedMarketFreshTrends.filter((trend) => opportunityOf(trend).affiliate_fit);
    const selectedMarketShortsTrends = selectedMarketFreshTrends.filter((trend) => opportunityOf(trend).shorts_fit);
    const selectedMarketLatestAt = selectedMarketTrends
      .map((trend) => trend.observed_at || trend.recorded_at || trend.created_at || "")
      .filter(Boolean)
      .sort((a, b) => (Date.parse(b) || 0) - (Date.parse(a) || 0))[0] || null;
    const selectedMarketLatestLabel = (() => {
      if (!selectedMarketLatestAt) return tr("관측 시각 미제공");
      const parsed = new Date(selectedMarketLatestAt);
      if (Number.isNaN(parsed.getTime())) return String(selectedMarketLatestAt).slice(0, 16);
      try {
        return new Intl.DateTimeFormat(activeLocale(), { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }).format(parsed);
      } catch (_) { return String(selectedMarketLatestAt).slice(0, 16); }
    })();
    const selectedMarketBriefMarkup = selectedRegion ? `<div class="ngi-market-brief" data-market-brief aria-label="${esc(tr("선택 시장 핵심 요약"))}">
        <div class="ngi-brief-item"><small>${esc(tr("관측 신호"))}</small><strong>${number(selectedMarketFreshTrends.length)}${esc(tr("건"))}</strong><span>${esc(tr("이력 관측"))} ${number(selectedCoverage?.observation_count ?? selectedMarketTrends.length)}</span></div>
        <div class="ngi-brief-item"><small>${esc(tr("최신성"))}</small><strong>${esc(selectedMarketLatestLabel)}</strong><span>${esc(detailStateLabel)}</span></div>
        <div class="ngi-brief-item is-money"><small>${esc(tr("수익 기회"))}</small><strong>${number(selectedMarketMonetizableTrends.length)}${esc(tr("건"))}</strong><span>💰 ${esc(tr("제휴"))} ${number(selectedMarketAffiliateTrends.length)} · 🎬 ${esc(tr("쇼츠"))} ${number(selectedMarketShortsTrends.length)}</span></div>
      </div>` : "";
    const marketSignalTimeline = selectedMarketTrends.slice(0, MARKET_TOP_LIMIT).map((trend) => {
      const observedAt = trend.observed_at || trend.recorded_at || null;
      const sourceLabel = trend.source_name || trend.source || tr("출처 미확인");
      const score = Number(trend.source_score);
      const meta = Number.isFinite(score) ? `${sourceLabel} · ${tr("출처 점수")} ${number(score)}` : sourceLabel;
      return `<li><time>${esc(observedAt ? recordedTimeLabel(observedAt) : tr("관측 시각 미제공"))}</time><div>${trendTitleMarkup(trend)}<small>${esc(meta)}</small></div></li>`;
    }).join("");
    const signalTimelineMarkup = `<section class="ngi-signal-timeline" aria-label="${esc(tr("트렌드 신호 타임라인"))}">
        <div class="ngi-signal-timeline-head"><strong>${esc(tr("트렌드 신호 타임라인"))}</strong><span>${countLabel(selectedMarketTrends.length, "개 신호")}</span></div>
        <ol>${marketSignalTimeline || `<li class="ngi-signal-timeline-empty">${esc(tr("이 시장에서 반환된 트렌드 신호가 없습니다."))}</li>`}</ol>
      </section>`;
    const detailKpiMarkup = `<div class="ngi-detail-kpis" aria-label="${esc(tr("핵심 지표"))}">
        <div class="ngi-detail-kpi"><small>${esc(tr("매칭 신뢰도"))}</small><strong>${percentText(marketMatchConfidence)}</strong>${sparklineMarkup}<span>${esc(tr("수집 성공"))} ${number(selectedMarketSuccessfulSources)}/${number(selectedMarketConfiguredSources)}</span></div>
        <div class="ngi-detail-kpi"><small>${esc(tr("확산 모멘텀"))}</small><strong>${marketMomentum === null ? "—" : pct(marketMomentum)}</strong>${sparklineMarkup}<span>${esc(tr("변화율 측정"))} ${number(selectedMarketMomentum.length)} / ${number(selectedMarketFreshTrends.length)}</span></div>
        <div class="ngi-detail-kpi"><small>${esc(tr("시장 반응도"))}</small><strong>${marketResponse === null ? "—" : Number(marketResponse).toFixed(1)}</strong>${sparklineMarkup}<span>${esc(tr("출처 점수"))}</span></div>
      </div>`;
    const insightSentence = tr("이 시장의 최신 관측 신호 {count}건과 상승 {rising}건 · 하락 {falling}건을 확인했습니다. 주요 카테고리는 {category}이며, 평균 변화율은 {momentum}입니다.")
      .replace("{count}", number(selectedMarketFreshTrends.length))
      .replace("{rising}", number(selectedMarketRising))
      .replace("{falling}", number(selectedMarketFalling))
      .replace("{category}", String(selectedMarketLeadingCategory))
      .replace("{momentum}", marketMomentum === null ? tr("자료 미제공") : pct(marketMomentum));
    const marketInsightMarkup = `<section class="ngi-market-insight" aria-label="${esc(tr("인사이트"))}">
        <strong>💡 ${esc(tr("인사이트"))}</strong>
        <p>${esc(selectedRegion ? insightSentence : tr("지도에서 국가를 선택하면 시장 인사이트가 표시됩니다."))}</p>
      </section>`;
    const designHeaderMarkup = `<header class="ngi-header">
        <div class="ngi-header-title"><span class="ngi-header-pulse" aria-hidden="true"></span>
          <div><span class="ngi-kicker">NEXUS / 글로벌 트렌드 인텔리전스</span><h2>${esc(tr("글로벌 트렌드 확산 지도"))}</h2><p>${esc(tr("전 세계 트렌드의 실시간 확산 경로와 시장 반응을 확인하세요."))}</p></div>
        </div>
        <div class="ngi-header-actions">
          <span class="ngi-header-chip">${esc(tr("AI 기반 트렌드 분석"))}</span>
          <span class="ngi-live"><i aria-hidden="true"></i>${esc(tr("실시간 업데이트"))} · ${esc(data.as_of || "관측 시각 없음 · 데이터 대기 중")}</span>
        </div>
      </header>`;
    // Callout cards: strongest observed markets only, spaced so cards never overlap
    // in dense regions (Europe / East Asia). Cards are decorative; the hub dot and
    // the country shape remain the interactive controls.
    // Markets already carrying an origin/spread pill do not get a second card: the
    // pill says which trend started there, the card would only repeat the market.
    const focusMarketCodes = new Set();
    if (focusTopic) {
      if (focusTopic.origin) focusMarketCodes.add(String(focusTopic.origin.code || "").toUpperCase());
      (focusTopic.destinations || []).slice(0, 2).forEach((market) => focusMarketCodes.add(String(market.code || "").toUpperCase()));
    }
    const calloutCandidates = mapPoints
      .filter((point) => (point.status === "observed" || point.status === "stale_only") && Number.isFinite(Number(point.signals)))
      .filter((point) => !focusMarketCodes.has(String(point.code || "").toUpperCase()))
      .sort((a, b) => Number(b.signals) - Number(a.signals));
    /* Card placement: a card is only drawn where it fits. The occupied list keeps
       the origin/spread pills, every country code label and the map edges clear, so
       a card can never land on a pin in the dense Europe / Middle East cluster. */
    const occupiedBoxes = [];
    const boxesOverlap = (a, b) => a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y;
    const reserveBox = (box) => occupiedBoxes.push(box);
    const fitsOnMap = (box) => box.x >= 4 && box.y >= 4 && box.x + box.w <= 996 && box.y + box.h <= 496 && !occupiedBoxes.some((other) => boxesOverlap(box, other));
    lastPinBoxes = mapPoints.map((point) => ({ x: point.x - 16, y: point.y - 16, w: 48, h: 26 }));
    lastPinBoxes.forEach(reserveBox);
    const pillLayout = topicLabelPlacements(topicFocus, activeTopicKey, lastPinBoxes);
    pillLayout.placements.forEach((placement) => reserveBox(placement.box));
    const calloutMarkets = [];
    const calloutLimit = 2;
    calloutCandidates.forEach((point) => {
      if (calloutMarkets.length >= calloutLimit) return;
      if (calloutMarkets.some((placed) => Math.hypot(placed.x - point.x, placed.y - point.y) < 150)) return;
      calloutMarkets.push(point);
    });
    let calloutMarkup = calloutMarkets.map((point) => {
      const market = coverageByRegion.get(point.code);
      const observedAt = market?.latest_observed_at || market?.latest_recorded_at || null;
      const timeLabel = observedAt ? new Intl.DateTimeFormat(activeLocale(), { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }).format(new Date(observedAt)) : tr("관측 시각 미제공");
      const statusText = point.status === "observed" ? tr("발견") : tr("확산");
      // Compact map callouts: small pill cards so the neon dot matrix and the
      // spread arcs stay visible instead of being covered by labels.
      const metaText = `${statusText} · ${timeLabel}`;
      /* Card width follows the longer of the market name and the status/meta line
         at the larger (12px-class) readability font, so text never spills out. */
      const nameWidth = [...point.name].length * 13;
      const metaWidth = [...metaText].length * 6.1;
      const width = Math.max(124, Math.min(196, 34 + Math.max(nameWidth, metaWidth)));
      const cardHeight = 34;
      // Candidate offsets around the market, closest first; the first one that does
      // not cover a pill, a country code or another card wins. Gaps leave the full
      // pin (hub dot + code label) clear, including this card's own market.
      const candidates = [
        { offsetX: 30, offsetY: -(cardHeight + 14) }, { offsetX: -(width + 30), offsetY: -(cardHeight + 14) },
        { offsetX: 30, offsetY: 18 }, { offsetX: -(width + 30), offsetY: 18 },
        { offsetX: 30, offsetY: -(cardHeight * 2 + 22) }, { offsetX: -(width + 30), offsetY: -(cardHeight * 2 + 22) },
        { offsetX: 30, offsetY: cardHeight + 20 }, { offsetX: -(width + 30), offsetY: cardHeight + 20 }
      ];
      const chosen = candidates.find((candidate) => fitsOnMap({ x: point.x + candidate.offsetX, y: point.y + candidate.offsetY, w: width, h: cardHeight })) || null;
      if (!chosen) return "";
      reserveBox({ x: point.x + chosen.offsetX, y: point.y + chosen.offsetY, w: width, h: cardHeight });
      const { offsetX, offsetY } = chosen;
      const elbowX = offsetX > 0 ? offsetX - 8 : offsetX + width + 8;
      const elbowY = offsetY > 0 ? offsetY : offsetY + cardHeight;
      // The callout card is also a map control: pressing it selects its market in
      // the right-hand analysis panel instead of swallowing the click.
      return `<g class="ngi-map-callout" transform="translate(${point.x.toFixed(1)} ${point.y.toFixed(1)})" data-map-country="${esc(point.code)}" role="button" tabindex="0" aria-label="${esc(point.name)} · ${esc(tr("시장 분석 보기"))}"><path class="ngi-callout-leader" d="M0 0L${elbowX.toFixed(1)} ${elbowY.toFixed(1)}"/><g transform="translate(${offsetX.toFixed(1)} ${offsetY})"><rect width="${width}" height="${cardHeight}" rx="9"></rect><text class="ngi-callout-flag" x="8" y="22">${flagEmoji(point.code)}</text><text class="ngi-callout-name" x="29" y="15">${esc(point.name)}</text><text class="ngi-callout-meta" x="29" y="28">${esc(metaText)}</text></g></g>`;
    }).join("");
    const estimatedRoutePairs = [];
    crossMarket.slice(0, 4).forEach((item) => {
      const codes = [...new Set((Array.isArray(item.regions) ? item.regions : [])
        .map((code) => String(code || "").trim().toUpperCase())
        .filter((code) => /^[A-Z]{2}$/.test(code) && NEXUS_MARKET_COORDINATES[code]))];
      if (codes.length < 2) return;
      const ordered = codes.slice().sort((a, b) => NEXUS_MARKET_COORDINATES[a][0] - NEXUS_MARKET_COORDINATES[b][0]);
      ordered.slice(1).forEach((code, index) => estimatedRoutePairs.push({ topic: item.topic, from: ordered[index], to: code }));
    });
    /* Estimated dotted routes are NOT drawn by default: co-observation pairs without
       directional evidence used to look like a measured spread path. Only the
       observed shared-topic arcs (same topic captured in several markets) stay. */
    const estimatedRoutesVisible = false;
    const estimatedRoutesMarkup = estimatedRoutesVisible ? estimatedRoutePairs.slice(0, 4).map((route, index) => {
      const from = coordinateOf(route.from), to = coordinateOf(route.to);
      if (!from || !to) return "";
      const x1 = from[0], y1 = from[1];
      const x2 = to[0], y2 = to[1];
      const bend = Math.max(-40, Math.min(40, (x2 - x1) * 0.1));
      const title = `${route.topic} · ${tr("추정 경로")} · ${tr("동일 주제 공통 관측이며 전파 경로가 아닙니다")}`;
      return `<path class="ngi-map-estimated-route" data-estimated-route-order="${index + 1}" style="--ngi-estimated-delay:${index * 240}ms" d="M${x1.toFixed(1)} ${y1.toFixed(1)} Q${((x1 + x2) / 2).toFixed(1)} ${((y1 + y2) / 2 - bend).toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}"><title>${esc(title)}</title></path>`;
    }).join("") : "";
    // Hashtag bubbles float over open water near the markets that produced the
    // keyword, so they never cover a country hit target or a callout card.
    const mapBubbleSlots = [[150, 130], [300, 330], [430, 402], [560, 432], [690, 420], [830, 402], [930, 250], [250, 70]];
    const bubbleClearance = mapBubbleSlots.map((slot) => Math.min(...mapPoints.map((point) => Math.hypot(point.x - slot[0], point.y - slot[1]))));
    const freeBubbleSlots = mapBubbleSlots
      .map((slot, slotIndex) => ({ slot, slotIndex, clearance: bubbleClearance[slotIndex] }))
      .sort((a, b) => b.clearance - a.clearance)
      .slice(0, 3);
    const usedBubbleSlots = new Set();
    // Repeated keywords first: a single mention is not a "leading hashtag".
    const bubbleCandidates = globalWordStats.filter((word) => word.count >= 2);
    const mapBubbleWords = (bubbleCandidates.length ? bubbleCandidates : globalWordStats).slice(0, 3);
    const mapBubbleMarkup = `<div class="ngi-map-bubbles">${mapBubbleWords.map((word, index) => {
      let weightedX = 0, weightedY = 0, totalWeight = 0;
      word.marketCounts.forEach((count, code) => {
        const anchor = coordinateOf(code); if (!anchor) return;
        const weight = Math.max(1, count);
        weightedX += anchor[0] * weight;
        weightedY += anchor[1] * weight; totalWeight += weight;
      });
      const centerX = totalWeight ? weightedX / totalWeight : 500, centerY = totalWeight ? weightedY / totalWeight : 250;
      const ranked = freeBubbleSlots
        .map((entry) => ({ entry, distance: Math.hypot(entry.slot[0] - centerX, entry.slot[1] - centerY) + (usedBubbleSlots.has(entry.slotIndex) ? 4000 : 0) }))
        .sort((a, b) => a.distance - b.distance);
      const slotIndex = ranked[0]?.entry.slotIndex ?? index;
      usedBubbleSlots.add(slotIndex);
      const slot = mapBubbleSlots[slotIndex] || [500, 250];
      return `<button type="button" class="ngi-map-bubble tone-${index % 3}" data-map-word="${esc(word.term)}" data-map-visual-word="${esc(word.term)}" data-word-market-codes="${esc(word.marketCodes.join(","))}" aria-pressed="false" style="left:${(slot[0] / 10).toFixed(1)}%;top:${(slot[1] / 5).toFixed(1)}%" title="${esc(word.term)} · ${countLabel(word.count, "개 관측")}">#${esc(word.term)}</button>`;
    }).join("")}</div>`;
    const routeLegendMarkup = `<div class="ngi-route-legend"><span class="is-confirmed"><i aria-hidden="true"></i>${esc(tr("다국가 동시 포착 연결"))}</span><span class="is-width">${esc(tr("굵기 = 공유 주제 수"))}</span><span class="is-arrow">${esc(tr("화살표 = 먼저 관측 → 나중 관측"))}</span><span class="is-hint">${esc(tr("선에 마우스를 올리면 공유 주제"))}</span><span class="is-not-causal">${esc(tr("전파 인과 아님"))}</span></div>`;
    const marketSeries = (() => {
      const totals = new Map();
      replayRows.forEach((row) => {
        const code = String(row.region || "").toUpperCase(); if (!code) return;
        totals.set(code, (totals.get(code) || 0) + Math.max(0, Number(row.observation_count) || 0));
      });
      const palette = ["#5fd0ff", "#a78bfa", "#f6c26b", "#48e0b4", "#f472b6"];
      return [...totals.entries()].sort((a, b) => b[1] - a[1]).slice(0, 5).map(([code], index) => ({
        code,
        color: palette[index % palette.length],
        name: localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === code)) || coverageByRegion.get(code)?.name || code,
        totals: replayDays.map((date) => {
          const row = replayRows.find((item) => String(item.region || "").toUpperCase() === code && item.date === date);
          return row ? Math.max(0, Number(row.observation_count) || 0) : null;
        })
      }));
    })();
    const trendChartMarkup = marketSeries.length ? (() => {
      const width = 720, top = 16, bottom = 150, height = bottom - top;
      const cumulative = marketSeries.map((series) => { let running = 0; return series.totals.map((value) => { if (value !== null) running += value; return running; }); });
      const maxCumulative = Math.max(1, ...cumulative.flat());
      const x = (index) => replayDays.length <= 1 ? width / 2 : index * width / (replayDays.length - 1);
      const y = (value) => bottom - value / maxCumulative * height;
      const seriesMarkup = cumulative.map((values, index) => `<path d="${values.map((value, position) => `${position ? "L" : "M"}${x(position).toFixed(1)} ${y(value).toFixed(1)}`).join(" ")}" class="ngi-timeline-line ngi-trend-series" style="stroke:${marketSeries[index].color}"/>`).join("");
      const legend = `<div class="ngi-trend-legend">${marketSeries.map((series) => `<span style="--series-color:${series.color}">${esc(series.name)}</span>`).join("")}</div>`;
      const labels = [0, Math.floor((replayDays.length - 1) / 2), replayDays.length - 1]
        .filter((index, position, values) => values.indexOf(index) === position)
        .map((index) => `<text x="${x(index).toFixed(1)}" y="176" text-anchor="${index === 0 ? "start" : index === replayDays.length - 1 ? "end" : "middle"}" class="ngi-chart-label">${esc(String(replayDays[index]).slice(5))}</text>`).join("");
      return `<div class="ngi-trend-chart-wrap"><svg class="ngi-timeline-svg ngi-trend-chart" viewBox="0 0 720 190" role="img" aria-label="${esc(tr("날짜별 전체 시장 관측 건수"))}"><line x1="0" y1="16" x2="720" y2="16" class="ngi-chart-grid"/><line x1="0" y1="83" x2="720" y2="83" class="ngi-chart-grid"/><line x1="0" y1="150" x2="720" y2="150" class="ngi-chart-grid"/>${seriesMarkup}${labels}</svg>${legend}<p class="ngi-disclaimer">${esc(tr("국가별 누적 관측 건수입니다. 조회수나 인기도 점수가 아닙니다."))}</p></div>`;
    })() : timelineChart;
    const keywordSource = selectedRegion ? selectedMarketFreshTrends : freshTrends;
    const keywordStats = collectTrendWords(keywordSource).slice(0, 6);
    const keywordGrowth = (word) => {
      const values = [...word.trendIndexes].map((index) => Number(keywordSource[index]?.velocity_pct)).filter((value) => Number.isFinite(value));
      return values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : null;
    };
    const keywordPills = keywordStats.map((word, index) => {
      const growth = keywordGrowth(word);
      const badge = growth === null
        ? `<em>${countLabel(word.count, "개 관측")}</em>`
        : `<em>${growth >= 0 ? "▲" : "▼"} ${Math.abs(growth).toFixed(1)}%</em>`;
      return `<button type="button" class="ngi-keyword-pill tone-${index % 3}" data-map-word="${esc(word.term)}" data-map-visual-word="${esc(word.term)}" data-word-market-codes="${esc(word.marketCodes.join(","))}" aria-pressed="false"><span>#${esc(word.term)}</span>${badge}</button>`;
    }).join("");
    const keywordTrendMarkup = `<section class="ngi-section ngi-keyword-trends" aria-label="${esc(tr("주요 키워드 트렌드"))}">
        <div class="ngi-section-head"><div><span class="ngi-kicker">${esc(tr("키워드 신호"))}</span><h3>${esc(tr("주요 키워드 트렌드"))}</h3></div><span>${countLabel(keywordStats.length, "개 키워드")}</span></div>
        <div class="ngi-keyword-pills">${keywordPills || `<span class="ngi-keyword-empty">${esc(tr("아직 수집된 트렌드 단어가 없습니다."))}</span>`}</div>
        <p class="ngi-disclaimer">${esc(tr("수집된 트렌드 제목에서 추출한 키워드입니다. 배지는 실제 제공된 변화율의 평균입니다."))}</p>
      </section>`;

    const selectedMarketTopicRows = selectedRegion ? (() => {
      const rows = new Map();
      const countryNameOf = (code) => localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === String(code || "").toUpperCase())) || String(code || "").toUpperCase();
      selectedMarketTrends.forEach((trend) => {
        const key = normalizeTopic(trend.topic);
        if (!key) return;
        const entry = rows.get(key) || { key, topic: String(trend.topic || "").trim(), platform: classifyTrendPlatform(trend), velocity: null, sources: new Set(), rank: null, trend, spreadRegions: new Set(), score: null, priority: -1000 };
        const velocity = Number(trend.velocity_pct);
        if (Number.isFinite(velocity)) entry.velocity = entry.velocity === null ? velocity : Math.max(entry.velocity, velocity);
        const score = Number(trend.source_score);
        if (Number.isFinite(score)) entry.score = entry.score === null ? score : Math.max(entry.score, score);
        /* Keep the highest-priority observation of a duplicate topic, so a YouTube or
           monetisable row is not hidden behind a plain search/news duplicate. */
        const priority = trendPriorityScore(trend, crossMarket);
        if (priority > entry.priority) { entry.priority = priority; entry.trend = trend; }
        entry.sources.add(String(trend.source_name || trend.source || "").trim());
        rows.set(key, entry);
      });
      topicFocus.forEach((topic) => {
        const entry = rows.get(topic.key);
        if (entry) entry.rank = topic.marketCount;
      });
      // Countries where the same topic was also observed — the origin→spread list.
      crossMarket.forEach((item) => {
        const entry = rows.get(normalizeTopic(item.topic));
        if (!entry) return;
        const regions = [...new Set((Array.isArray(item.regions) ? item.regions : []).map((code) => String(code || "").toUpperCase()))];
        if (!regions.includes(selectedRegion)) return;
        regions.filter((code) => code !== selectedRegion).forEach((code) => entry.spreadRegions.add(code));
        entry.rank = Math.max(entry.rank || 0, regions.length);
      });
      /* Top list: creator-first priority (YouTube/video signal, monetisable, viral)
         first, then spread breadth, measured growth and source score. */
      return [...rows.values()].sort((a, b) => (Number(b.priority) - Number(a.priority))
        || (b.spreadRegions.size - a.spreadRegions.size)
        || (Number(b.velocity ?? -Infinity) - Number(a.velocity ?? -Infinity))
        || (Number(b.score ?? -Infinity) - Number(a.score ?? -Infinity))
        || String(a.topic).localeCompare(String(b.topic)));
    })() : [];
    const selectedMarketHasKrShopping = selectedMarketTopicRows.some((row) => row.trend?.kr_search_shopping === true);
    /* Keep the widest-spread topic first, then interleave short-form video rows
       with blog rows so YouTube/TikTok/Instagram signals are never buried under
       KR 검색·쇼핑 blog keywords. The panel shows the market's Top 10 by default
       and the full returned list when expanded from the "최신 신호" card. */
    const selectedMarketOrderedRows = (() => {
      const list = selectedMarketTopicRows;
      if (list.length <= 1) return list.slice();
      const videoRows = list.filter((row) => channelPurposeOf(row.trend) === "video");
      if (!videoRows.length) return list.slice();
      const out = [];
      const first = list[0];
      out.push(first);
      const videoQueue = videoRows.filter((row) => row !== first);
      const restQueue = list.filter((row) => row !== first && channelPurposeOf(row.trend) !== "video");
      while (videoQueue.length || restQueue.length) {
        if (restQueue.length) out.push(restQueue.shift());
        if (videoQueue.length) out.push(videoQueue.shift());
      }
      return out;
    })();
    const selectedMarketTopRows = selectedMarketOrderedRows.slice(0, MARKET_TOP_LIMIT);
    const selectedMarketHasVideo = selectedMarketTopRows.some((row) => channelPurposeOf(row.trend) === "video");
    const selectedMarketTrendCount = Math.min(MARKET_TOP_LIMIT, selectedMarketOrderedRows.length);
    /* ---- Selected-market Top 10 drill-down ----------------------------------------
       Every row is an accordion: clicking the row (or its 자세히 toggle) opens, in place,
       ① the safe original link, ② a Korean context sentence, ③ the other markets where
       the same topic was observed, ④ the affiliate / Shorts monetisation points and
       ⑤ one-click magazine-blog / Shorts studio hand-offs. */
    const drillOpenKeys = (mapRoot && mapRoot.__nexusDrillOpen instanceof Set) ? mapRoot.__nexusDrillOpen : new Set();
    const drillCountryName = (code) => localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === String(code || "").toUpperCase())) || String(code || "").toUpperCase() || tr("글로벌");
    const buildRowContext = (row) => {
      const declared = String(row.trend?.summary_ko || row.trend?.summary || row.trend?.description || row.trend?.context_ko || "").trim();
      if (declared) return declared;
      const bits = [];
      const observedAt = row.trend?.observed_at || row.trend?.recorded_at;
      if (observedAt) bits.push(recordedTimeLabel(observedAt));
      bits.push(`${row.platform.label} ${tr("신호")}`);
      const rank = Number(row.trend?.source_rank);
      if (Number.isFinite(rank) && rank > 0) bits.push(`${tr("출처 순위")} ${number(rank)}${tr("위")}`);
      const score = Number(row.trend?.source_score);
      if (Number.isFinite(score)) bits.push(`${tr("출처 점수")} ${number(score)}`);
      const category = revenueCategoryOf(row.trend);
      let sentence = tr("{market}에서 {bits}로 포착된 {category} 주제입니다.")
        .replace("{market}", detailMarketName)
        .replace("{bits}", bits.join(" · "))
        .replace("{category}", tr(category.label));
      if (row.spreadRegions.size) {
        const names = [...row.spreadRegions].slice(0, 4).map(drillCountryName).join(", ");
        sentence += " " + tr("같은 주제가 {countries}에서도 함께 관측됐습니다.").replace("{countries}", names + (row.spreadRegions.size > 4 ? " " + tr("외") : ""));
      }
      if (isMeaningfulGrowth(row.velocity)) sentence += " " + tr("실측 변화율은 {velocity}입니다.").replace("{velocity}", pct(row.velocity));
      if (row.trend?.curated_fallback) sentence += " " + tr("외부 실시간 조회가 비어 있을 때 제공하는 NEXUS 큐레이션 글감입니다.");
      return sentence;
    };
    const selectedTrendStudioMarkup = selectedMarketOrderedRows.length ? `<section class="ngi-market-trends-sns" data-country-spread-list aria-label="${esc(tr("이 나라에서 퍼지는 트렌드"))}" id="ngi-market-spread-list">
      <div class="ngi-market-platforms-head"><strong>${esc(tr("이 나라에서 퍼지는 트렌드 Top"))}</strong><span data-market-trends-count data-market-trends-total="${selectedMarketOrderedRows.length}">${countLabel(selectedMarketTrendCount, "개 트렌드")}</span></div>
      ${selectedMarketHasKrShopping ? `<p class="ngi-kr-source-note" data-kr-search-shopping-note>${esc(tr("KR 검색·쇼핑 소스가 포함되어 있습니다. 블로그 글감으로 바로 스튜디오 제작에 넘길 수 있습니다."))}</p>` : ""}
      ${selectedMarketHasVideo ? `<p class="ngi-video-source-note" data-shortform-source-note>${esc(tr("유튜브·틱톡·인스타그램 숏폼 신호는 🎬 영상 쇼츠 포맷으로, 검색·쇼핑 신호는 📝 블로그 글감으로 스튜디오에 넘길 수 있습니다."))}</p>` : ""}
      <p class="ngi-drill-hint" data-drill-hint>${esc(tr("항목을 누르면 원문 링크·한국어 요약·함께 뜨는 나라·수익 포인트와 원클릭 제작 버튼이 펼쳐집니다."))}</p>
      <ol class="ngi-market-trend-rows">${selectedMarketOrderedRows.map((row, index) => {
        const meta = revenueCategoryOf(row.trend);
        const spread = [...row.spreadRegions];
        const spreadMarkup = spread.length
          ? `<span class="ngi-spread-countries" title="${esc(spread.map((code) => localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === code)) || code).join(", "))}">${spread.slice(0, 4).map((code) => `<i>${flagEmoji(code)} ${esc(code)}</i>`).join("")}${spread.length > 4 ? `<em>+${spread.length - 4}</em>` : ""}</span>`
          : `<span class="ngi-spread-countries is-empty">${esc(tr("확산 관측 없음"))}</span>`;
        const purpose = channelPurposeOf(row.trend);
        const rowTitle = trendTitleMarkup(row.trend || { topic: row.topic }, { strongClass: "ngi-market-trend-title" });
        const overflowAttr = index >= MARKET_TOP_LIMIT ? " data-market-row-overflow hidden" : "";
        const rowKey = `${selectedRegion}:${normalizeTopic(row.topic)}`;
        const isOpen = drillOpenKeys.has(rowKey);
        const panelId = `ngi-drill-${selectedRegion}-${index}`;
        const rowOpp = opportunityOf(row.trend);
        const rowUrl = safeUrl(row.trend?.source_url);
        const rowSourceName = String(row.trend?.source_name || row.trend?.source || tr("출처 미확인"));
        const rowEvidence = [row.platform.label, rowSourceName, Number.isFinite(Number(row.trend?.source_rank)) && Number(row.trend?.source_rank) > 0 ? `${tr("출처 순위")} ${number(row.trend.source_rank)}` : "", spread.length ? `${spread.length}${tr("개국 동시 포착")}` : ""].filter(Boolean).join(" · ");
        const moneyList = [];
        if (rowOpp.affiliate_fit) moneyList.push(`<li><b>💰 ${esc(tr("제휴"))}</b> ${esc(tr("구매 의도 키워드가 있어 비교·추천 글에 제휴 링크를 붙이기 좋습니다."))}</li>`);
        if (rowOpp.shorts_fit) moneyList.push(`<li><b>🎬 ${esc(tr("쇼츠"))}</b> ${esc(tr("첫 2초 후킹과 바이럴 요소가 있어 15~30초 숏폼 대본으로 만들기 좋습니다."))}</li>`);
        const moneyMarkup = (rowOpp.affiliate_fit || rowOpp.shorts_fit)
          ? `<div class="ngi-drill-money-badges">${opportunityBadgeMarkup(row.trend, { className: "ngi-opportunity-inline" })}${opportunityFormatMarkup(row.trend)}</div><ul class="ngi-drill-money-list">${moneyList.join("")}</ul>${opportunityReasonMarkup(row.trend, "ngi-drill-reason")}`
          : `<p class="ngi-drill-muted">${esc(tr("현재 제휴·쇼츠 적합 신호가 약합니다. 정보성 콘텐츠나 시리즈 소재로 검토하세요."))}</p>`;
        const spreadDetailMarkup = spread.length
          ? `<div class="ngi-drill-spread-list">${spread.slice(0, 8).map((code) => `<button type="button" class="ngi-drill-spread-chip" data-spread-target="${esc(code)}">${flagEmoji(code)} ${esc(drillCountryName(code))}</button>`).join("")}${spread.length > 8 ? `<span class="ngi-drill-more">+${spread.length - 8}</span>` : ""}</div>`
          : `<p class="ngi-drill-muted">${esc(tr("다른 국가에서의 동시 포착은 아직 관측되지 않았습니다."))}</p>`;
        const sourceMarkup = rowUrl
          ? `<a class="ngi-drill-source-link" data-drill-source href="${esc(rowUrl)}" target="_blank" rel="noopener noreferrer">${esc(tr("원문 기사·영상 바로 열기"))} ↗<small>${esc(rowSourceName)}</small></a>`
          : `<p class="ngi-drill-muted" data-drill-source-empty>${esc(tr("원문 링크가 제공되지 않았습니다."))} · ${esc(rowSourceName)}</p>`;
        const drillPanel = `<div class="ngi-drill-panel" id="${esc(panelId)}" data-drill-panel${isOpen ? "" : " hidden"}>
          <div class="ngi-drill-grid">
            <section class="ngi-drill-block is-source"><h5><span aria-hidden="true">①</span> ${esc(tr("원문 바로 열기"))}</h5>${sourceMarkup}</section>
            <section class="ngi-drill-block is-summary"><h5><span aria-hidden="true">②</span> ${esc(tr("한국어 핵심 요약·맥락"))}</h5><p>${esc(buildRowContext(row))}</p></section>
            <section class="ngi-drill-block is-spread"><h5><span aria-hidden="true">③</span> ${esc(tr("함께 뜨는 나라"))}</h5>${spreadDetailMarkup}</section>
            <section class="ngi-drill-block is-money"><h5><span aria-hidden="true">④</span> ${esc(tr("왜 수익이 되나"))}</h5>${moneyMarkup}</section>
          </div>
          <div class="ngi-drill-actions" aria-label="${esc(tr("원클릭 제작"))}">
            <button type="button" class="ngi-drill-cta is-blog" data-studio-draft="${esc(row.topic)}" data-studio-platform="${esc(row.platform.label)}" data-studio-region="${esc(selectedRegion)}" data-studio-category="${esc(row.trend?.revenue_category || row.trend?.category || "")}" data-studio-source="${esc(row.trend?.source_name || row.trend?.source || "")}" data-studio-url="${esc(row.trend?.source_url || "")}" data-studio-format="blog" data-studio-evidence="${esc(rowEvidence)}">📝 ${esc(tr("블로그 매거진 제작"))}</button>
            <button type="button" class="ngi-drill-cta is-video" data-studio-draft="${esc(row.topic)}" data-studio-platform="${esc(row.platform.label)}" data-studio-region="${esc(selectedRegion)}" data-studio-category="${esc(row.trend?.revenue_category || row.trend?.category || "")}" data-studio-source="${esc(row.trend?.source_name || row.trend?.source || "")}" data-studio-url="${esc(row.trend?.source_url || "")}" data-studio-format="video" data-studio-evidence="${esc(rowEvidence)}">🎬 ${esc(tr("쇼츠 제작"))}</button>
            ${rowUrl ? `<a class="ngi-drill-open" href="${esc(rowUrl)}" target="_blank" rel="noopener noreferrer">${esc(tr("원문 열기"))} ↗</a>` : ""}
          </div>
        </div>`;
        return `<li class="ngi-market-trend-row" data-country-spread-row data-drill-row="${esc(rowKey)}" data-drill-open="${isOpen ? "true" : "false"}" data-channel-purpose="${esc(purpose)}"${overflowAttr}>
        <span class="ngi-spread-rank" aria-hidden="true">${index + 1}</span>
        <label class="ngi-trend-check"><input type="checkbox" data-trend-select="market" data-trend-topic="${esc(row.topic || "")}" data-trend-platform="${esc(row.platform.label)}" data-trend-region="${esc(selectedRegion)}" data-trend-category="${esc(row.trend?.revenue_category || row.trend?.category || "")}" data-trend-source="${esc(row.trend?.source_name || row.trend?.source || "")}" data-trend-url="${esc(row.trend?.source_url || "")}" data-trend-format="${esc(studioFormatOf(row.trend))}" aria-label="${esc(tr("선택"))}: ${esc(row.topic || "")}"><span aria-hidden="true"></span></label>
        <div class="ngi-market-trend-main"><span class="ngi-platform-badge" style="--platform-color:${row.platform.color}"><i aria-hidden="true"></i>${esc(row.platform.label)}</span><span class="ngi-revenue-badge" data-revenue-badge="${esc(meta.key)}">${esc(meta.emoji)} ${esc(tr(meta.label))}</span>${channelBadgeMarkup(row.trend)}${opportunityBadgeMarkup(row.trend, { className: "ngi-opportunity-inline" })}${row.trend?.curated_fallback ? `<span class="ngi-fallback-badge" title="${esc(tr("외부 실시간 조회 실패 시에도 글감을 제공하는 NEXUS 큐레이션"))}">${esc(tr("폴백"))}</span>` : ""}${rowTitle}${opportunityReasonMarkup(row.trend, "ngi-opportunity-reason-inline")}</div>
        <div class="ngi-market-trend-meta"><span class="ngi-spread-meta"><small>${esc(tr("확산 국가"))}</small>${spreadMarkup}</span>${isMeaningfulGrowth(row.velocity) ? `<b title="${esc(tr("실측 시계열 변화율"))}" class="${row.velocity >= 0 ? "is-up" : "is-down"}">${row.velocity >= 0 ? "▲" : "▼"} ${Math.abs(row.velocity).toFixed(0)}%</b>` : `<span class="ngi-fact-tags">${factTagsMarkup(row.trend, crossMarket)}</span>`}<button type="button" class="ngi-drill-toggle" data-drill-toggle aria-expanded="${isOpen ? "true" : "false"}" aria-controls="${esc(panelId)}"><span data-drill-toggle-label>${esc(tr(isOpen ? "접기" : "자세히"))}</span><span class="ngi-drill-chevron" aria-hidden="true">${isOpen ? "⌃" : "⌄"}</span></button><button type="button" class="ngi-trend-studio" data-studio-draft="${esc(row.topic)}" data-studio-platform="${esc(row.platform.label)}" data-studio-region="${esc(selectedRegion)}" data-studio-category="${esc(row.trend?.revenue_category || row.trend?.category || "")}" data-studio-source="${esc(row.trend?.source_name || row.trend?.source || "")}" data-studio-url="${esc(row.trend?.source_url || "")}"${studioFormatOf(row.trend) === "blog" ? ` data-studio-format="blog"` : ` data-studio-format="video"`}>${esc(tr("스튜디오 제작"))} →</button></div>
        ${drillPanel}
      </li>`;
      }).join("")}</ol>
      <div class="ngi-trend-batch-row"><button type="button" class="ngi-trend-batch" data-trend-batch hidden>${esc(tr("선택한"))} <b>0</b>${esc(tr("건 스튜디오 제작"))} →</button></div>
    </section>` : "";
    const selectedMarketPlatformMix = platformMix(selectedMarketTrends);
    const spreadTargets = (() => {
      if (!selectedRegion) return [];
      const targets = new Map();
      crossMarket.forEach((item) => {
        const regions = [...new Set((Array.isArray(item.regions) ? item.regions : []).map((code) => String(code || "").toUpperCase()))];
        if (!regions.includes(selectedRegion)) return;
        regions.filter((code) => code !== selectedRegion).forEach((code) => {
          const entry = targets.get(code) || { code, topics: new Set(), marketCount: Number(item.market_count) || regions.length };
          entry.topics.add(String(item.topic || "").trim());
          entry.marketCount = Math.max(entry.marketCount, Number(item.market_count) || regions.length);
          targets.set(code, entry);
        });
      });
      return [...targets.values()].sort((a, b) => b.topics.size - a.topics.size || a.code.localeCompare(b.code)).slice(0, 6);
    })();
    const selectedPlatformMarkup = selectedRegion && selectedMarketPlatformMix.length ? `<section class="ngi-market-platforms" aria-label="${esc(tr("SNS 플랫폼별 신호"))}">
      <div class="ngi-market-platforms-head"><strong>${esc(tr("SNS 플랫폼별 신호"))}</strong><span>${countLabel(selectedMarketTrends.length, "개 신호")}</span></div>
      <div class="ngi-platform-bars">${selectedMarketPlatformMix.map(({ platform, count }) => {
        const share = Math.round(count / Math.max(1, selectedMarketTrends.length) * 100);
        return `<div class="ngi-platform-row"><span class="ngi-platform-badge" style="--platform-color:${platform.color}"><i aria-hidden="true"></i>${esc(platform.label)}</span><i class="ngi-platform-track"><em style="width:${Math.max(6, share)}%;background:${platform.color}"></em></i><b>${number(count)}</b></div>`;
      }).join("")}</div>
      <p class="ngi-disclaimer">${esc(tr("출처 이름·URL로 분류한 플랫폼별 관측 수입니다. 검색·뉴스 수집은 SNS와 분리해 표시합니다."))}</p>
    </section>` : "";
    const spreadTargetsMarkup = selectedRegion ? `<section class="ngi-market-spread" aria-label="${esc(tr("확산 대상 국가"))}">
      <div class="ngi-market-platforms-head"><strong>${esc(tr("확산 대상 국가"))}</strong><span>${countLabel(spreadTargets.length, "개국")}</span></div>
      ${spreadTargets.length ? `<div class="ngi-spread-targets">${spreadTargets.map((target) => `<button type="button" class="ngi-spread-target" data-spread-target="${esc(target.code)}" title="${esc([...target.topics].slice(0, 2).join(" · "))}"><span>${flagEmoji(target.code)}</span><b>${esc(localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === target.code)) || target.code)}</b><small>${countLabel(target.topics.size, "개 공통 주제")}</small></button>`).join("")}</div>`
        : `<p class="ngi-empty">${esc(tr("이 시장과 공통으로 관측된 다른 국가 신호가 아직 없습니다."))}</p>`}
      <p class="ngi-disclaimer">${esc(tr("동일 주제가 함께 관측된 시장입니다. 관측 순서만으로 전파 인과관계를 뜻하지 않습니다."))}</p>
    </section>` : "";
    const platformLegendMarkup = (() => {
      const mix = platformMix(freshTrends);
      if (!mix.length) return "";
      return `<div class="ngi-platform-legend" aria-label="${esc(tr("SNS 플랫폼 분포"))}"><span class="ngi-platform-legend-label">${esc(tr("분석 채널"))}</span>${mix.map(({ platform, count }) => platformBadge(platform, count)).join("")}</div>`;
    })();
    const miniSparkline = (values, tone = "mint", width = 84, height = 24) => {
      const lib = window.NEXUS_COMMAND_MAP;
      const series = lib && typeof lib.sparkline === "function" ? lib.sparkline(values, width, height) : { empty: true };
      if (series.empty) return `<svg class="ngi-mini-spark is-empty" viewBox="0 0 ${width} ${height}" aria-hidden="true"><path class="ngi-mini-spark-base" d="M0 ${height - 5}H${width}"/></svg>`;
      const last = series.points[series.points.length - 1] || [0, 0];
      return `<svg class="ngi-mini-spark tone-${tone}" viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" aria-hidden="true"><path class="ngi-mini-spark-area" d="${series.area}"/><path class="ngi-mini-spark-line" d="${series.points.map((point, index) => `${index ? "L" : "M"}${point[0]} ${point[1]}`).join(" ")}"/><circle class="ngi-mini-spark-dot" cx="${last[0]}" cy="${last[1]}" r="1.9"/></svg>`;
    };
    const marketNameOf = (code) => localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === String(code || "").toUpperCase()))
      || coverageByRegion.get(String(code || "").toUpperCase())?.name || String(code || "").toUpperCase();
    const marketSeriesFor = (code) => (Array.isArray(marketSeries) ? marketSeries.find((series) => series.code === String(code || "").toUpperCase()) : null);

    // ---- Top Markets rail (Top 10 아코디언: 기본 1~5위 + 전체 펼치기) --------
    const topMarketsExpanded = Boolean((mapRoot || root).__nexusTopMarketsExpanded);
    const topMarkets = coverage
      .filter((country) => country && ["observed", "stale_only"].includes(String(country.coverage_status || "")))
      .map((country) => {
        const code = String(country.region || "").toUpperCase();
        const marketTrends = trends.filter((trend) => String(trend.country_code || trend.region || "").toUpperCase() === code);
        const ranked = marketTrends.slice().sort((a, b) => (trendPriorityScore(b, crossMarket) - trendPriorityScore(a, crossMarket))
          || (Number(b.velocity_pct) || 0) - (Number(a.velocity_pct) || 0)
          || (Number(b.source_score) || 0) - (Number(a.source_score) || 0));
        const velocities = marketTrends.map((trend) => Number(trend.velocity_pct)).filter((value) => Number.isFinite(value));
        const signals = signalCount(country.signal_count);
        const priority = marketTrends.reduce((best, trend) => Math.max(best, trendPriorityScore(trend, crossMarket)), -1000);
        return {
          code,
          name: country.name || marketNameOf(code),
          signals,
          priority,
          velocity: velocities.length ? Math.max(...velocities) : null,
          topic: ranked[0]?.topic || "",
          platform: ranked.length ? classifyTrendPlatform(ranked[0]) : null
        };
      })
      .sort((a, b) => (Number(b.priority) - Number(a.priority)) || (b.signals ?? -1) - (a.signals ?? -1) || a.code.localeCompare(b.code))
      .slice(0, 10);
    const railWords = collectTrendWords(freshTrends.length ? freshTrends : trends).slice(0, 5);
    const topMarketsMarkup = `<section class="ngi-top-markets" aria-label="${esc(tr("상위 시장"))}">
        <div class="ngi-rail-head"><div><span class="ngi-kicker">${esc(tr("시장 순위"))}</span><strong>${esc(tr("Top Markets"))}</strong></div><span>${esc(tr("관측 신호"))}</span></div>
        ${topMarkets.length ? `<ol class="ngi-top-market-list" id="ngi-top-market-list">${topMarkets.map((market, index) => `<li${index >= 5 ? (topMarketsExpanded ? " data-top-market-extra" : " data-top-market-extra hidden") : ""}>
          <button type="button" class="ngi-top-market${selectedRegion === market.code ? " is-selected" : ""}" data-map-country="${esc(market.code)}" aria-expanded="${selectedRegion === market.code ? "true" : "false"}" aria-label="${esc(market.name)} · ${esc(tr("시장 분석 보기"))}">
            <span class="ngi-top-rank" aria-hidden="true">${index + 1}</span>
            <span class="ngi-top-main"><span class="ngi-top-name"><i aria-hidden="true">${flagEmoji(market.code)}</i>${esc(shortTopic(market.name, 15))}</span>
              <span class="ngi-top-topic"${market.topic ? ` data-ko-source="${esc(translationKey(market.topic))}" data-ko-mode="replace"` : ""}>${market.topic ? esc(shortTopic(market.topic, 20)) : esc(tr("관측 주제 미제공"))}</span></span>
            <span class="ngi-top-values"><b>${number(market.signals)}</b>${isMeaningfulGrowth(market.velocity) ? `<em class="${market.velocity >= 0 ? "is-up" : "is-down"}">${market.velocity >= 0 ? "▲" : "▼"} ${Math.abs(market.velocity).toFixed(1)}%</em>` : `<em class="is-flat" title="${esc(tr("변화율 미제공"))}">—</em>`}</span>
            <span class="ngi-top-chevron" aria-hidden="true">›</span>
          </button></li>`).join("")}</ol>` : `<p class="ngi-rail-empty">${esc(tr("아직 관측된 시장 신호가 없습니다."))}</p>`}
        ${topMarkets.length > 5 ? `<button type="button" class="ngi-top-markets-toggle" data-top-markets-toggle aria-expanded="${topMarketsExpanded ? "true" : "false"}" aria-controls="ngi-top-market-list"><span data-top-markets-toggle-label>${esc(tr(topMarketsExpanded ? "Top 5만 보기" : "Top 10 전체 펼치기"))}</span><span class="ngi-top-markets-chevron" aria-hidden="true">${topMarketsExpanded ? "⌃" : "⌄"}</span></button>` : ""}
        <p class="ngi-rail-note">${esc(tr("관측 신호 기준"))}</p>
        ${railWords.length ? `<div class="ngi-rail-words"><div class="ngi-rail-words-head"><strong>${esc(tr("주요 키워드"))}</strong><span>${countLabel(railWords.length, "개 키워드")}</span></div><div class="ngi-market-word-list">${railWords.map((word) => `<button type="button" class="ngi-market-word" data-map-word="${esc(word.term)}" data-map-visual-word="${esc(word.term)}" data-word-market-codes="${esc(word.marketCodes.join(","))}" aria-pressed="false" title="${esc(word.term)} · ${countLabel(word.count, "개 관측")}"><span>#${esc(word.term)}</span></button>`).join("")}</div><p class="ngi-word-insight" data-word-insight role="status" aria-live="polite"></p></div>` : ""}
      </section>`;

    const countryShapes = NEXUS_WORLD_COUNTRIES.map((country) => {
      const market = coverageByRegion.get(country.code);
      const rawStatus = market ? (market.coverage_status || "not_observed") : "not_configured";
      const status = ["observed", "stale_only", "scanned_no_signals", "source_failed", "not_observed", "not_configured"].includes(rawStatus)
        ? rawStatus : "not_observed";
      const signals = signalCount(market?.signal_count);
      const observations = signalCount(market?.observation_count);
      const name = localizedCountryName(country) || market?.name || country.code;
      const selected = country.code === selectedRegion;
      return `<path class="ngi-country-shape is-${esc(status)}${selected ? " is-selected" : ""}" d="${country.d}" data-map-country="${esc(country.code)}" role="button" tabindex="0" aria-pressed="${selected}" aria-label="${esc(name)}"><title>${esc(name)}</title></path>`;
    }).join("");
    /* Revenue-category filter chips sit at the top-left of the market map. They
       filter every panel from the already-loaded response (no refetch for a chip);
       the include-news toggle refetches with include_news=true so excluded rows
       can be shown again without changing the default revenue-first view. */
    const revenueChipCounts = new Map();
    let opportunityCount = 0;
    allTrends.forEach((trend) => {
      if (!includeNews && trend.revenue_excluded) return;
      if (opportunityOnly && !isMonetizableTrend(trend)) return;
      if (activeChannelPurpose && channelPurposeOf(trend) !== activeChannelPurpose) return;
      if (isMonetizableTrend(trend)) opportunityCount += 1;
      const key = categoryKeyOf(trend);
      revenueChipCounts.set(key, (revenueChipCounts.get(key) || 0) + 1);
    });
    const revenueFilterMarkup = `<div class="ngi-revenue-filter" data-revenue-filter data-category-scope="${activeChannelPurpose === "blog" ? "blog" : "shorts"}" role="group" aria-label="${esc(tr(activeChannelPurpose === "blog" ? "블로그 카테고리 필터" : "수익 카테고리 필터"))}">
        <details class="ngi-revenue-more" data-revenue-more><summary>${esc(tr("카테고리"))}: <b>${esc(activeRevenueCategory ? tr((filterCategories.find((item) => item.key === activeRevenueCategory) || {}).label || "전체") : tr("전체"))}</b></summary>
        <div class="ngi-revenue-chips">
          <button type="button" class="ngi-revenue-chip${activeRevenueCategory ? "" : " is-active"}" data-revenue-category="" aria-pressed="${activeRevenueCategory ? "false" : "true"}">${esc(tr("전체"))}</button>
          ${filterCategories.map((item) => {
            const active = activeRevenueCategory === item.key;
            const count = revenueChipCounts.get(item.key) || 0;
            return `<button type="button" class="ngi-revenue-chip${active ? " is-active" : ""}" data-revenue-category="${esc(item.key)}" aria-pressed="${active ? "true" : "false"}" title="${esc(tr(item.description))}"><span aria-hidden="true">${esc(item.emoji)}</span> ${esc(tr(item.label))} <b>${number(count)}</b></button>`;
          }).join("")}
        </div></details>
        <div class="ngi-revenue-tools">
          <span class="ngi-revenue-count" aria-live="polite">${countLabel(trends.length, "개 신호")}</span>
          <button type="button" class="ngi-opportunity-toggle${opportunityOnly ? " is-active" : ""}" data-revenue-opportunity-toggle aria-pressed="${opportunityOnly ? "true" : "false"}" title="${esc(tr("💰 제휴 적합 · 🎬 쇼츠 적합 등 수익화 가능 트렌드만 표시합니다"))}">💰 ${esc(tr("수익형만"))} <b>${number(opportunityCount)}</b></button>
          <button type="button" class="ngi-news-toggle${includeNews ? " is-active" : ""}" data-revenue-news-toggle aria-pressed="${includeNews ? "true" : "false"}" title="${esc(tr("정치·사건·재난 등 비수익 시사 뉴스를 포함해 표시합니다"))}">${esc(tr("시사·뉴스 포함"))}</button>
          ${activeRevenueCategory || opportunityOnly ? `<button type="button" class="ngi-filter-reset" data-revenue-reset>${esc(tr("필터 초기화"))}</button>` : ""}
        </div>
      </div>`;
    /* Channel-purpose filter: short-form video (YouTube · TikTok · Instagram) and
       blog (KR 검색·쇼핑) trends are shown side by side and can be narrowed here
       without a refetch, so blog keywords never hide the short-form signals. */
    const channelPurposeCounts = { video: 0, blog: 0, search: 0 };
    allTrends.forEach((trend) => {
      if (!includeNews && trend.revenue_excluded) return;
      if (opportunityOnly && !isMonetizableTrend(trend)) return;
      if (activeRevenueCategory && (trend.revenue_category || "other") !== activeRevenueCategory) return;
      channelPurposeCounts[channelPurposeOf(trend)] += 1;
    });
    const channelFilterMarkup = `<div class="ngi-channel-filter" data-channel-filter role="tablist" aria-label="${esc(tr("콘텐츠 채널 필터"))}">
        <span class="ngi-channel-filter-label">${esc(tr("콘텐츠 채널"))}</span>
        <button type="button" class="ngi-channel-chip${!activeChannelPurpose ? " is-active" : ""}" data-channel-purpose="" role="tab" aria-selected="${!activeChannelPurpose}">${esc(tr("전체"))}</button>
        <button type="button" class="ngi-channel-chip is-video${activeChannelPurpose === "video" ? " is-active" : ""}" data-channel-purpose="video" role="tab" aria-selected="${activeChannelPurpose === "video"}">🎬 ${esc(tr("영상(유튜브·틱톡)"))}${channelPurposeCounts.video ? `<b>${number(channelPurposeCounts.video)}</b>` : ""}</button>
        <button type="button" class="ngi-channel-chip is-blog${activeChannelPurpose === "blog" ? " is-active" : ""}" data-channel-purpose="blog" role="tab" aria-selected="${activeChannelPurpose === "blog"}">📝 ${esc(tr("블로그(검색·쇼핑)"))}${channelPurposeCounts.blog ? `<b>${number(channelPurposeCounts.blog)}</b>` : ""}</button>
      </div>`;
    const mapMarkup = `<section class="ngi-section ngi-market-map" aria-label="${esc(tr("세계 시장 지도"))}">
      <div class="ngi-section-head"><div><span class="ngi-kicker">${esc(tr("글로벌 시장 지도"))}</span><h3>${esc(tr("글로벌 트렌드 확산 지도"))}</h3><p class="ngi-disclaimer">${esc(tr("국가별 신호와 근거가 확인된 전파 경로를 표시합니다. 키워드 분석은 지도와 분리해 아래에서 확인할 수 있습니다."))}</p></div><div class="ngi-section-actions"><span>${countLabel(NEXUS_WORLD_COUNTRIES.length, "개 국가 경계")} · ${countLabel(mapPoints.length, "개 수집 대상 시장")}</span><span class="ngi-refresh-status" data-refresh-status role="status" aria-live="polite" hidden></span><button type="button" class="ngi-refresh" data-intelligence-refresh aria-label="${esc(tr("데이터 새로고침"))}" title="${esc(tr("데이터 새로고침"))}"><span class="ngi-refresh-icon" aria-hidden="true">⟳</span></button><button type="button" class="ngi-map-expand" data-map-expand aria-pressed="false" aria-label="${esc(tr("지도 크게 보기"))}" title="${esc(tr("지도 크게 보기"))}"><span aria-hidden="true">⤢</span>${esc(tr("크게 보기"))}</button></div><button type="button" class="ngi-map-collapse" data-map-collapse aria-label="${esc(tr("지도 크게 보기 닫기"))}" title="${esc(tr("지도 크게 보기 닫기"))}" hidden><span aria-hidden="true">✕</span>${esc(tr("닫기"))}</button></div>
      <div class="ngi-loading ngi-loading-state" data-inline-loading role="status" aria-live="polite" aria-busy="true"><span class="ngi-loading-label" data-i18n="글로벌 트렌드 데이터를 불러오는 중…">${esc(tr("글로벌 트렌드 데이터를 불러오는 중…"))}</span><div class="ngi-loading-skeleton" aria-hidden="true"><span></span><span></span><span></span><span></span></div></div>
      <div class="ngi-map-layout"><div class="ngi-map-column"><div class="ngi-filter-bar">${channelFilterMarkup}${revenueFilterMarkup}</div>${topicChipsMarkup(topicFocus, activeTopicKey)}<div class="ngi-map-frame"><div class="ngi-map-stage"><canvas class="ngi-dot-map" data-dot-map aria-hidden="true"></canvas><svg class="ngi-world-map" viewBox="0 0 1000 500" preserveAspectRatio="none" role="group" aria-label="${esc(tr("세계 시장 지도"))}">
        <defs><radialGradient id="ngi-map-hub-glow"><stop offset="0" stop-color="#6fe3ff" stop-opacity=".55"/><stop offset=".55" stop-color="#3ba7ff" stop-opacity=".16"/><stop offset="1" stop-color="#3ba7ff" stop-opacity="0"/></radialGradient><radialGradient id="ngi-map-ocean"><stop offset="0" stop-color="#0d2b4d"/><stop offset=".62" stop-color="#071a30"/><stop offset="1" stop-color="#040d19"/></radialGradient><filter id="ngi-map-soft-glow" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="9"/></filter><pattern id="ngi-map-grid" width="50" height="50" patternUnits="userSpaceOnUse"><path d="M50 0H0V50" class="ngi-map-gridline" fill="none"/></pattern><linearGradient id="ngi-map-land" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#244968"/><stop offset="1" stop-color="#10283e"/></linearGradient><marker id="ngi-map-route-arrow" markerWidth="7" markerHeight="7" refX="5" refY="3" orient="auto"><path d="M0 0L6 3L0 6Z" fill="#63d9ff"/></marker></defs>
        <rect width="1000" height="500" fill="none"/><rect width="1000" height="500" fill="url(#ngi-map-grid)"/>
        <g class="ngi-graticule"><path d="M0 125H1000M0 250H1000M0 375H1000M250 0V500M500 0V500M750 0V500"/></g>
        <g class="ngi-country-shapes" fill-rule="evenodd">${countryShapes}</g>
        <g class="ngi-map-hubs" aria-hidden="true">${calloutMarkets.map((point) => `<circle cx="${point.x.toFixed(1)}" cy="${point.y.toFixed(1)}" r="34" fill="url(#ngi-map-hub-glow)"/>`).join("")}</g>
        <g class="ngi-map-estimated-routes" data-map-estimated-routes aria-hidden="true">${estimatedRoutesMarkup}</g>
        <g class="ngi-map-callouts">${calloutMarkup}</g>
        <g class="ngi-map-points">${mapPoints.map((point) => `<g class="ngi-map-point is-${esc(point.status)}${point.code === selectedRegion ? " is-selected" : ""}" data-map-country="${esc(point.code)}" role="button" tabindex="0" aria-pressed="${point.code === selectedRegion}" aria-label="${esc(point.name)}" transform="translate(${point.x.toFixed(1)} ${point.y.toFixed(1)})"><circle class="ngi-map-hit" r="17" aria-hidden="true"/><circle class="ngi-map-pulse" r="13"/><circle class="ngi-map-dot" r="6"/><text x="10" y="-9">${esc(localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === String(point.code).toUpperCase())) || point.name || point.code)}</text><title>${esc(point.name)}</title></g>`).join("")}</g><g class="ngi-map-propagation-routes" data-map-propagation-routes></g>
        <text class="ngi-map-label" x="115" y="275">${esc(tr("아메리카"))}</text><text class="ngi-map-label" x="475" y="55">${esc(tr("유럽·아프리카"))}</text><text class="ngi-map-label" x="770" y="300">${esc(tr("아시아·태평양"))}</text>
      </svg><div class="ngi-map-replay-overlay" data-map-replay-overlay aria-live="polite"><span>${esc(tr("관측 이력 재생 대기"))}</span><strong>—</strong><small>${esc(tr("날짜를 선택하면 해당 날짜에 관측된 시장이 지도에서 강조됩니다."))}</small></div><canvas class="ngi-globe-map" data-globe-map aria-label="${esc(tr("지구본 지도"))}"></canvas><div class="ngi-topic-labels" data-topic-labels>${topicLabelsMarkupFromLayout(pillLayout)}</div></div>${mapBubbleMarkup}${routeLegendMarkup}${platformLegendMarkup}<div class="ngi-map-zoom" role="group" aria-label="${esc(tr("지도 확대·축소"))}"><button type="button" data-map-zoom="in" aria-label="${esc(tr("확대"))}" title="${esc(tr("확대"))}">+</button><button type="button" data-map-zoom="out" aria-label="${esc(tr("축소"))}" title="${esc(tr("축소"))}">−</button><button type="button" data-map-zoom="reset" aria-label="${esc(tr("원래 배율로"))}" title="${esc(tr("원래 배율로"))}">↺</button></div><div class="ngi-map-projection" role="group" aria-label="${esc(tr("지도 보기 방식"))}"><button type="button" data-map-projection="flat" aria-pressed="true">${esc(tr("평면"))}</button><button type="button" data-map-projection="globe" aria-pressed="false">${esc(tr("지구본"))}</button><button type="button" data-globe-autorotate aria-pressed="true" title="${esc(tr("지구본 자동 회전 켜기/끄기"))}">${esc(tr("자동 회전"))}</button></div></div>
        <div class="ngi-map-legend"><span class="is-observed">${esc(tr("최신 신호 관측"))}</span><span class="is-stale">${esc(tr("과거 신호만 있음"))}</span><span class="is-scanned">${esc(tr("수집 완료 · 신호 없음"))}</span><span class="is-failed">${esc(tr("수집 실패"))}</span><span class="is-idle">${esc(tr("수집 대상 미설정"))}</span><span class="is-not-observed">${esc(tr("수집 대상 · 아직 미관측"))}</span></div>
        <p class="ngi-map-honesty" data-map-honesty-note>${esc(tr("연결선은 같은 주제가 여러 국가에서 동시에 포착된 관계입니다(전파 인과 아님). 상승률(%)은 실측 시계열 API가 연결된 경우에만 표시하며, 그 외에는 실시간 포착·출처 순위·동시 포착 국가 수를 표시합니다."))}</p>
      </div>
      <div class="ngi-map-side${selectedRegion ? " has-detail" : " is-idle"}">
      <!--NGI_PIPELINE_SLOT-->
      <section class="ngi-spread-focus" data-spread-focus aria-live="polite" hidden></section>
      <div class="ngi-side-top" data-side-top${selectedRegion ? " hidden" : ""}>${topMarketsMarkup}</div>
      <aside class="ngi-kpi-panel" id="ngi-kpi-panel" data-kpi-panel aria-live="polite" hidden></aside>
      <aside class="ngi-map-detail${selectedRegion ? "" : " is-idle"}" data-map-detail aria-live="polite">
        <div class="ngi-detail-topbar"><button type="button" class="ngi-detail-back" data-market-back><span aria-hidden="true">←</span> ${esc(tr("Top Markets로 돌아가기"))}</button><span class="ngi-detail-topbar-title">${esc(tr("시장 분석"))} · ${esc(detailMarketName)}</span></div>
        <div class="ngi-map-detail-head"><span class="ngi-detail-flag" aria-hidden="true">${flagEmoji(selectedRegion)}</span><div class="ngi-detail-identity"><span class="ngi-kicker">${esc(tr("시장 분석"))}</span><strong>${esc(detailMarketName)}</strong><span class="ngi-detail-state is-${esc(detailCoverageStatus)}${selectedRegion ? "" : " is-idle"}">${esc(detailStateLabel)}</span></div><button type="button" class="ngi-detail-globe" data-detail-focus="${esc(selectedRegion)}" ${selectedRegion ? "" : "disabled"} aria-label="${esc(tr("지도에서 국가 보기"))}" title="${esc(tr("지도에서 국가 보기"))}">◎</button></div>
        ${selectedMarketBriefMarkup}
        <div class="ngi-detail-tabs" role="tablist" aria-label="${esc(tr("시장 분석"))}">
          <button type="button" role="tab" class="is-active" data-detail-tab="country" aria-selected="true">${esc(tr("국가 분석"))}</button>
          <button type="button" role="tab" data-detail-tab="trend" aria-selected="false">${esc(tr("트렌드 상세"))}</button>
          <button type="button" role="tab" data-detail-tab="insight" aria-selected="false">${esc(tr("시장 인사이트"))}</button>
        </div>
        <div class="ngi-detail-body" data-detail-body>
          <div class="ngi-detail-track" data-detail-track>
          <section class="ngi-detail-pane is-country" data-detail-pane="country" role="tabpanel" aria-hidden="false">
            <p class="ngi-map-detail-summary" data-map-summary>${esc(selectedRegion ? tr('선택 시장의 수집 현황을 불러왔습니다.') : tr('지도에서 국가를 선택하면 수집 상태와 해당 시장의 트렌드를 이 패널에서 확인할 수 있습니다.'))}</p>
            <div class="ngi-map-detail-metrics">
            <button type="button" class="ngi-metric-button" data-market-signals-btn aria-expanded="false"${selectedRegion ? ' aria-controls="ngi-market-spread-list"' : ""} title="${esc(tr("최신 신호 전체 보기"))}"><small>${esc(tr("최신 신호"))}</small><strong>${number(coverage.find((item) => String(item.region || '').toUpperCase() === selectedRegion)?.fresh_signal_count ?? (selectedRegion ? selectedMarketFreshTrends.length : null))}</strong></button>
            <div><small>${esc(tr("이력 관측"))}</small><strong>${number(coverage.find((item) => String(item.region || '').toUpperCase() === selectedRegion)?.observation_count)}</strong></div>
            <div><small>${esc(tr("수집 소스"))}</small><strong>${number(coverage.find((item) => String(item.region || '').toUpperCase() === selectedRegion)?.successful_source_count)}</strong></div>
            </div>
            ${selectedTrendStudioMarkup}
            ${detailKpiMarkup}
            ${selectedPlatformMarkup}
            ${spreadTargetsMarkup}
            ${signalTimelineMarkup}
            <section class="ngi-market-words" aria-label="${esc(tr("국가별 트렌드 단어"))}"><div class="ngi-market-words-head"><strong>${esc(tr(selectedRegion ? "국가별 주요 단어" : "전 세계 주요 단어"))}</strong><span>${countLabel(marketWordStats.length, "개 단어")}</span></div><div class="ngi-market-word-list">${marketWordMarkup}</div></section>
            <div class="ngi-word-insight" ${selectedRegion ? 'data-word-insight role="status" aria-live="polite"' : 'role="status" aria-live="polite"'}>${esc(tr("단어를 선택하면 관련 트렌드와 국가를 확인할 수 있습니다."))}</div>
            ${selectedRegion ? `<section class="ngi-naver-panel" aria-label="${esc(tr("NAVER 검색 트렌드 비교"))}">
            <div class="ngi-naver-panel-head"><div><strong data-i18n="NAVER 검색 트렌드 비교">NAVER 검색 트렌드 비교</strong><small data-i18n="선택 국가에서 실제 관측된 상위 트렌드를 검색어로 비교합니다.">선택 국가에서 실제 관측된 상위 트렌드를 검색어로 비교합니다.</small></div>
            <button type="button" class="ngi-naver-query" data-naver-datalab ${naverGateEnabled && selectedMarketFreshTrends.length ? "" : "disabled"} data-i18n="NAVER 데이터 조회">NAVER 데이터 조회</button></div>
            <div class="ngi-naver-results" data-naver-results role="status" aria-live="polite"><span data-i18n="${selectedMarketFreshTrends.length ? "조회하면 최근 30일의 검색 관심도 상대지수를 표시합니다." : "비교할 최신 관측 트렌드가 없어 조회할 수 없습니다."}">${esc(tr(selectedMarketFreshTrends.length ? "조회하면 최근 30일의 검색 관심도 상대지수를 표시합니다." : "비교할 최신 관측 트렌드가 없어 조회할 수 없습니다."))}</span></div>
            <p class="ngi-disclaimer" data-i18n="NAVER 상대지수는 키워드 그룹별 최고값을 100으로 정규화하며, 다른 플랫폼 지표와 직접 비교할 수 없습니다. 조회 결과는 저장되지 않습니다.">NAVER 상대지수는 키워드 그룹별 최고값을 100으로 정규화하며, 다른 플랫폼 지표와 직접 비교할 수 없습니다. 조회 결과는 저장되지 않습니다.</p>
            </section>` : ""}
          </section>
          <section class="ngi-detail-pane is-trend" data-detail-pane="trend" role="tabpanel" aria-hidden="true">
            <div class="ngi-map-detail-trends">${selectedRegion ? (selectedMarketTrends.map((trend, index) => `<article${index >= MARKET_TOP_LIMIT ? " data-market-row-overflow hidden" : ""}><div class="ngi-detail-trend-title">${trendTitleMarkup(trend)}</div><span>${esc(trend.source || '출처 미확인')} · ${pct(trend.velocity_pct)}</span></article>`).join('') || `<p>${esc(tr("선택 시장에서 반환된 트렌드 신호가 없습니다."))}</p>`) : `<p>${esc(tr("국가를 선택하면 해당 시장의 주요 트렌드가 표시됩니다."))}</p>`}</div>
            <p class="ngi-disclaimer">${esc(tr("트렌드를 선택하면 지도와 전파 분석에서 관측 근거를 함께 확인할 수 있습니다."))}</p>
          </section>
          <section class="ngi-detail-pane is-insight" data-detail-pane="insight" role="tabpanel" aria-hidden="true">
            ${marketInsightMarkup}
            ${selectedMarketAnalysisMarkup}
            ${selectedProviderStatusMarkup}
          </section>
          </div>
        </div>
      </aside>
      </div></div>
    </section>`;
    const wordAnalyticsMarkup = `<section class="ngi-section ngi-word-analytics" aria-label="${esc(tr("실제 관측 키워드 분석"))}">
      <div class="ngi-section-head"><div><span class="ngi-kicker">${esc(tr("실제 관측 키워드 데이터"))}</span><h3>${esc(tr("실제 관측 키워드 분석"))}</h3><p class="ngi-disclaimer">${esc(tr("수집된 트렌드 제목에서 추출한 키워드입니다. 크기는 관측 트렌드 수, 국가 수는 해당 키워드가 관측된 시장 수를 나타냅니다."))}</p></div><span>${countLabel(globalWordStats.length, "개 키워드")}</span></div>
      <div class="ngi-word-analytics-layout">
        <div class="ngi-map-word-cloud" data-map-word-cloud aria-label="${esc(tr(selectedRegion ? "선택 국가 트렌드 단어 구름" : "전 세계 트렌드 단어 구름"))}">${globalWordMarkup || `<div class="ngi-word-cloud-empty">${esc(tr("아직 수집된 트렌드 단어가 없습니다."))}</div>`}</div>
        <aside class="ngi-word-ranking"><strong>${esc(tr("관측 빈도 상위 키워드"))}</strong>${globalWordStats.slice(0,8).map((word,index)=>`<div class="ngi-word-rank"><span>${String(index+1).padStart(2,"0")}</span><b>${esc(word.term)}</b><i><em style="width:${Math.max(4,word.count/Math.max(1,globalWordStats[0]?.count||1)*100).toFixed(1)}%"></em></i><small>${countLabel(word.count, "개 관측")} · ${countLabel(word.marketCount, "개국")}</small></div>`).join("") || `<p class="ngi-panel-empty">${esc(tr("분석할 실제 키워드 데이터가 없습니다."))}</p>`}</aside>
      </div>
    </section>`;
    const jobs = Array.isArray(pipeline.jobs) ? pipeline.jobs : [];
    const overview = pipeline.overview && typeof pipeline.overview === "object" ? pipeline.overview : {};
    const renderQueue = pipeline.renderQueue && typeof pipeline.renderQueue === "object" ? pipeline.renderQueue : null;
    const approvals = Array.isArray(pipeline.trendApprovals) ? pipeline.trendApprovals : [];
    const pendingDiscovery = approvals.filter((item) => item.status === "pending").length;
    const pendingReview = jobs.filter((job) => job.stage === "review_pending" && job.approval_status === "pending").length;
    const publishedJobs = jobs.filter((job) => job.stage === "published").length;
    const failedJobs = jobs.filter((job) => ["failed", "error"].includes(String(job.stage || "").toLowerCase())).length;
    const productionJobs = jobs.filter((job) => !["review_pending", "published", "failed", "error", "cancelled"].includes(String(job.stage || "").toLowerCase())).length;
    const pipelineStages = [
      [tr("탐색"),tr("트렌드 승인 대기"),pendingDiscovery,"discovery"],
      [tr("제작"),tr("제작 진행 / 대기"),productionJobs,"production"],
      [tr("검토"),tr("최종 검토 대기"),pendingReview,"review"],
      [tr("게시"),tr("게시 완료"),Math.max(publishedJobs, Number(overview.published_count || 0)),"published"]
    ];
    const recentJobs = jobs.slice(0,4).map((job) => {
      const stage = String(job.stage || "unknown");
      const title = job.title || job.topic || tr("제목 미정");
      const statusLabel = stage === "review_pending" ? tr("최종 검토 대기") : stage === "published" ? tr("게시 완료") : stage === "failed" ? tr("실패") : stage === "queued" ? tr("제작 대기") : tr(stage);
      const created = job.created_at ? new Date(job.created_at) : null;
      const createdLabel = created && !isNaN(created) ? created.toLocaleString("ko-KR", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }) : "";
      return `<div class="ngi-pipeline-job"><span class="ngi-job-state state-${esc(stage)}"></span><div><strong>${esc(title)}</strong><small>${esc(statusLabel)}${createdLabel ? ` · ${esc(createdLabel)}` : ""}</small></div></div>`;
    }).join("");
    const jobStageOf = (job) => String(job?.stage || "").toLowerCase();
    const jobApprovalOf = (job) => String(job?.approval_status || "").toLowerCase();
    const totalJobs = Math.max(Number(overview.job_count ?? jobs.length) || 0, jobs.length);
    /* The pipeline header reports the full job total while only the newest four
       rows fit here; label both numbers so the list never looks short. */
    const recentJobsNote = `${esc(tr("최근 작업"))} ${number(Math.min(4, jobs.length))} / ${esc(tr("전체"))} ${number(totalJobs)}`;
    const reachedCreate = jobs.filter((job) => ["generating", "rendering", "rendered", "review_pending", "approved", "uploading", "published"].includes(jobStageOf(job))).length;
    const reachedReview = jobs.filter((job) => ["review_pending", "approved", "uploading", "published"].includes(jobStageOf(job))).length;
    const approvedJobs = jobs.filter((job) => jobApprovalOf(job) === "approved" || ["approved", "uploading", "published"].includes(jobStageOf(job))).length;
    const publishedTotal = Math.max(publishedJobs, Number(overview.published_count) || 0);
    const overviewStages = [
      { key: tr("발견"), slug: "discover", count: approvals.length, hint: tr("트렌드 승인 요청") },
      { key: tr("기획"), slug: "plan", count: totalJobs, hint: tr("등록된 제작 작업") },
      { key: tr("제작"), slug: "create", count: reachedCreate, hint: tr("렌더·생성 진행") },
      { key: tr("검토"), slug: "review", count: reachedReview, hint: tr("최종 검토 도달") },
      { key: tr("승인"), slug: "approve", count: approvedJobs, hint: tr("승인 완료") },
      { key: tr("게시"), slug: "publish", count: publishedTotal, hint: tr("게시 완료") }
    ];
    const stagePercent = (count) => totalJobs ? Math.max(0, Math.min(100, Math.round(count / totalJobs * 100))) : 0;
    const overallProgress = totalJobs ? Math.max(0, Math.min(100, Math.round(publishedTotal / totalJobs * 100))) : 0;
    const overviewWave = (timeline.length ? timeline.map((point) => Math.max(0, Number(point.observation_count) || 0)) : []);
    const pipelineMarkup = `<section class="ngi-section ngi-pipeline" aria-label="${esc(tr("전체 작업 진행 현황"))}"${totalJobs === 0 && approvals.length === 0 && publishedTotal === 0 && failedJobs === 0 ? " hidden" : ""}>
      <div class="ngi-section-head"><div><span class="ngi-kicker">${esc(tr("작업 진행 관리"))} · ${esc(tr("전체 작업 진행 현황"))}</span><h3>${esc(tr("제작 파이프라인"))}</h3><p class="ngi-disclaimer">${esc(tr("워크스페이스 작업 API와 승인 목록 기준"))}</p></div><span>${countLabel(overview.job_count ?? jobs.length, "개 작업")}</span></div>
      <div class="ngi-pipeline-flow">${overviewStages.map((stage, index) => `<div class="ngi-pipeline-stage stage-${stage.slug}"><span class="ngi-stage-icon" aria-hidden="true">${["◎","✦","▶","✓","✔","↥"][index]}</span><small>${esc(stage.key)}</small><strong>${number(stage.count)}</strong><span>${esc(stage.hint)} · ${stagePercent(stage.count)}%</span></div>${index < 5 ? '<i class="ngi-pipeline-arrow" aria-hidden="true">›</i>' : ""}`).join("")}</div>
      <div class="ngi-pipeline-bottleneck"><strong>${esc(tr("현재 병목"))}</strong><span>${esc(pendingReview >= pendingDiscovery ? tr("검토 대기") : tr("트렌드 승인 대기"))} ${number(Math.max(pendingReview, pendingDiscovery))}${tr("건")}</span><button type="button" class="ngi-approval-link" data-pipeline-resolve>${esc(tr("해결하기"))} →</button></div>
      <div class="ngi-pipeline-footer"><span>${esc(tr("수집·제작 실패"))} <b>${number(failedJobs)}</b></span><span>${esc(tr("검수 대기"))} <b>${number(pendingReview)}</b></span><span>${esc(tr("승인 요청"))} <b>${number(pendingDiscovery)}</b></span><button type="button" class="ngi-approval-link" data-open-operations>${esc(tr("승인·전결 관리"))} ↗</button></div>
      ${renderQueue && renderQueue.stalled ? `<div class="ngi-pipeline-stalled" role="status" data-render-queue-stalled><strong>${esc(tr("렌더 워커 미가동"))}</strong><span>${esc(tr("제작 대기"))} ${number(renderQueue.queued_count || 0)}${esc(tr("건"))} · ${esc(tr("가장 오래된 대기"))} ${number(renderQueue.oldest_waiting_minutes || 0)}${esc(tr("분"))}${renderQueue.last_render_event_at ? ` · ${esc(tr("마지막 렌더 기록"))} ${esc(recordedTimeLabel(renderQueue.last_render_event_at))}` : ` · ${esc(tr("렌더 기록 없음"))}`}</span>${renderQueue.action_hint ? `<small>${esc(renderQueue.action_hint)}</small>` : ""}</div>` : ""}
      ${recentJobs ? `<div class="ngi-pipeline-recent-head">${recentJobsNote}</div>` : ""}
      <div class="ngi-pipeline-recent">${recentJobs || `<p class="ngi-empty">${esc(tr("연결된 제작 작업이 없습니다. 트렌드를 선택해 제작 흐름을 시작하세요."))}</p>`}</div>
    </section>`;
    /* ------------------------------------------------------------ 시안 1 chrome --
       The approved artwork keeps four surfaces on the first screen: the ranked
       Top Markets rail inside the map card, the Pipeline Overview gauge beside it,
       and below the fold a Trending / Pipeline / Activity strip. Everything below is
       measured from the API response only: no stage count or growth rate is invented. */

    // ---- Pipeline Overview gauge (도넛 + 6단계 + 네온 웨이브) -----------------
    /* Next actions fill the right rail below the gauge so the wide-screen
       Pipeline Overview column matches the map card instead of leaving a blank
       column: each row jumps to the screen that resolves it. */
    const nextActionRows = [];
    if (pendingDiscovery > 0) nextActionRows.push({ label: `${tr("트렌드 승인 대기")} ${number(pendingDiscovery)}${tr("건")}`, hint: `${tr("승인 화면에서 확인")} →` });
    if (pendingReview > 0) nextActionRows.push({ label: `${tr("최종 검토 대기")} ${number(pendingReview)}${tr("건")}`, hint: `${tr("미리보기 후 승인")} →` });
    if (failedJobs > 0) nextActionRows.push({ label: `${tr("수집·제작 실패")} ${number(failedJobs)}${tr("건")}`, hint: `${tr("실패 항목 확인")} →` });
    const nextActionsMarkup = nextActionRows.length
      ? `<ul class="ngi-rail-next-list">${nextActionRows.map((row) => `<li><button type="button" class="ngi-rail-next-item" data-rail-operations><strong>${esc(row.label)}</strong><span>${esc(row.hint)}</span></button></li>`).join("")}</ul>`
      : `<p class="ngi-rail-empty">${esc(tr("지금 처리할 작업이 없습니다."))}</p>`;
    const donutRadius = 34, donutCircumference = 2 * Math.PI * donutRadius;
    const pipelineIsEmpty = totalJobs === 0 && approvals.length === 0 && pendingReview === 0 && publishedTotal === 0 && failedJobs === 0;
    /* Always start folded: the one-line summary bar keeps active work visible without
       the empty 0% gauge taking the market panel's first screen. */
    const pipelineOpen = (mapRoot && typeof mapRoot.__nexusPipelineOpen === "boolean") ? mapRoot.__nexusPipelineOpen : false;
    const pipelineSummaryText = pipelineIsEmpty ? tr("진행 중 작업 없음") : `${tr("진행 중")} ${number(totalJobs)}${tr("건")}`;
    const pipelineOverviewMarkup = `<aside class="ngi-pipeline-overview${pipelineIsEmpty ? " is-empty" : ""}${pipelineOpen ? " is-open" : ""}" data-pipeline-overview aria-label="${esc(tr("파이프라인 개요"))}">
        <div class="ngi-pipeline-bar">
          <button type="button" class="ngi-pipeline-toggle" data-pipeline-toggle aria-expanded="${pipelineOpen ? "true" : "false"}" aria-controls="ngi-pipeline-body">
            <span class="ngi-pipeline-dot" aria-hidden="true"></span>
            <span class="ngi-kicker">${esc(tr("파이프라인"))}</span>
            <strong>${esc(tr("Pipeline Overview"))}</strong>
            <span class="ngi-pipeline-summary">${esc(pipelineSummaryText)}</span>
            <span class="ngi-pipeline-chevron" aria-hidden="true">${pipelineOpen ? "⌃" : "⌄"}</span>
          </button>
          <button type="button" class="ngi-rail-link" data-rail-operations>${esc(tr("전체 보기"))} ↗</button>
        </div>
        <div class="ngi-pipeline-body" id="ngi-pipeline-body" data-pipeline-body${pipelineOpen ? "" : " hidden"}>
        <div class="ngi-gauge-row">
          <div class="ngi-gauge" role="img" aria-label="${esc(tr("전체 파이프라인 진행률"))} ${overallProgress}%">
            <svg viewBox="0 0 88 88" aria-hidden="true"><circle class="ngi-gauge-track" cx="44" cy="44" r="${donutRadius}"/><circle class="ngi-gauge-value" cx="44" cy="44" r="${donutRadius}" stroke-dasharray="${donutCircumference.toFixed(1)}" stroke-dashoffset="${(donutCircumference * (1 - overallProgress / 100)).toFixed(1)}"/></svg>
            <span><b>${overallProgress}%</b><small>${esc(tr("전체 진행률"))}</small></span>
          </div>
          <ul class="ngi-gauge-stages">${overviewStages.map((stage) => `<li class="is-${stage.slug}"><span class="ngi-gauge-dot" aria-hidden="true"></span><span class="ngi-gauge-name">${esc(stage.key)}</span><b>${totalJobs || stage.count ? `${stagePercent(stage.count)}%` : "—"}</b><small>${number(stage.count)}</small></li>`).join("")}</ul>
        </div>
        <div class="ngi-gauge-wave" aria-hidden="true">${miniSparkline(overviewWave, "mint", 240, 42)}</div>
        <p class="ngi-rail-note">${esc(tr("작업·승인 API 기준 단계별 도달 수입니다. 게시 완료 비율을 전체 진행률로 표시합니다."))}</p>
        <div class="ngi-rail-stats" aria-label="${esc(tr("작업 요약"))}">
          <div title="${esc(tr("전체 작업"))}"><small>${esc(tr("전체"))}</small><b>${number(totalJobs)}</b></div>
          <div title="${esc(tr("승인 대기"))}"><small>${esc(tr("승인"))}</small><b>${number(approvals.length)}</b></div>
          <div title="${esc(tr("검토 대기"))}"><small>${esc(tr("검토"))}</small><b>${number(pendingReview)}</b></div>
          <div title="${esc(tr("게시 완료"))}"><small>${esc(tr("게시"))}</small><b>${number(publishedTotal)}</b></div>
        </div>
        <div class="ngi-rail-next" data-rail-next>
          <div class="ngi-rail-subhead"><strong>${esc(tr("다음 작업"))}</strong></div>
          ${nextActionsMarkup}
        </div>
        <div class="ngi-rail-recent" data-rail-recent>
          <div class="ngi-rail-subhead"><strong>${esc(tr("최근 작업"))}</strong><span>${number(Math.min(4, jobs.length))} / ${number(totalJobs)}</span></div>
          ${recentJobs ? `<div class="ngi-pipeline-recent">${recentJobs}</div>` : `<p class="ngi-rail-empty">${esc(tr("연결된 제작 작업이 없습니다."))}</p>`}
        </div>
        <button type="button" class="ngi-rail-foot-link" data-rail-operations>${esc(tr("작업 보드 전체 보기"))} →</button>
        </div>
      </aside>`;
    const mapMarkupWithPipeline = mapMarkup.replace("<!--NGI_PIPELINE_SLOT-->", pipelineOverviewMarkup);

    // ---- Trending Opportunities (전체 제목 + 플랫폼 + 실측 근거 + 제작 버튼) --
    /* Rank by observed facts only (shared-market capture count, source score, source
       rank) and keep a short-form video row beside blog rows so YouTube / TikTok /
       Instagram signals are not crowded out by 검색·쇼핑 blog keywords. */
    const trendingCandidates = (freshTrends.length ? freshTrends : trends).slice()
      .sort((a, b) => (trendPriorityScore(b, crossMarket) - trendPriorityScore(a, crossMarket))
        || (crossMarketCountOf(b, crossMarket) - crossMarketCountOf(a, crossMarket))
        || ((Number(b.source_score) || 0) - (Number(a.source_score) || 0))
        || ((Number(a.source_rank) || 99) - (Number(b.source_rank) || 99)))
      .reduce((rows, trend) => {
        const key = normalizeTopic(trend.topic);
        if (!key || rows.some((row) => row.key === key)) return rows;
        rows.push({ key, trend });
        return rows;
      }, []);
    /* 2026-12-27: every list row (전체 목록 / 수익 기회 / 작업·활동) opens the same
       way - the original source when we have its URL, otherwise a web search for it. */
    const sourceLinkMarkup = (trend) => {
      const url = safeUrl(trend && trend.source_url);
      if (url) return `<a class="ngi-src-link" data-source-open href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(tr("원문 보기"))} ↗</a>`;
      const query = [trend && trend.topic, trend && (trend.source_name || trend.source)].filter(Boolean).join(" ");
      if (!query) return "";
      return `<a class="ngi-src-link is-search" data-source-search href="https://www.google.com/search?q=${encodeURIComponent(query)}" target="_blank" rel="noopener noreferrer" title="${esc(tr("원문 주소가 없어 검색으로 연결합니다"))}">${esc(tr("검색으로 찾기"))} ↗</a>`;
    };
    const trendingRows = (() => {
      const limit = 10;
      const picked = [];
      const push = (row) => { if (row && !picked.includes(row) && picked.length < limit) picked.push(row); };
      push(trendingCandidates[0]);
      ["video", "blog"].forEach((purpose) => {
        if (!picked.some((row) => channelPurposeOf(row.trend) === purpose)) {
          push(trendingCandidates.find((row) => channelPurposeOf(row.trend) === purpose));
        }
      });
      trendingCandidates.forEach(push);
      return picked;
    })();
    const trendEvidenceLine = (trend) => {
      const parts = [];
      const platform = classifyTrendPlatform(trend);
      const rank = Number(trend.source_rank);
      const sourceName = trend.source_name || trend.source || "";
      parts.push(platform.id === "search" ? tr("검색·뉴스 신호")
        : platform.id === "search_shopping" ? tr("검색·쇼핑 신호 · 블로그 글감")
          : `${platform.label} ${tr("숏폼 영상 신호")}`);
      if (sourceName) parts.push(Number.isFinite(rank) && rank > 0 ? `${sourceName} ${rank}${tr("위")}` : sourceName);
      const sharedMarkets = crossMarketCountOf(trend, crossMarket);
      if (sharedMarkets >= 2) parts.push(`${sharedMarkets}${tr("개국 동시 포착")}`);
      return parts.filter(Boolean).join(" · ");
    };
    const trendingMarkup = `<section class="ngi-section ngi-trending" aria-label="${esc(tr("상승 기회"))}">
        <div class="ngi-section-head"><div><span class="ngi-kicker">${esc(tr("실시간 포착 신호"))}</span><h3>${esc(tr("Trending Opportunities"))}</h3></div><span>${countLabel(trendingRows.length, "개 트렌드")}</span></div>
        ${trendingRows.length ? `<ol class="ngi-trending-list">${trendingRows.map(({ trend }, index) => {
          const platform = classifyTrendPlatform(trend);
          const velocity = Number(trend.velocity_pct);
          const purpose = channelPurposeOf(trend);
          const series = marketSeriesFor(trend.country_code);
          return `<li class="ngi-trending-item" data-trend-topic="${esc(trend.topic || "")}" data-trend-platform="${esc(platform.label)}" data-trend-region="${esc(String(trend.country_code || "").toUpperCase())}" data-trend-category="${esc(trend.content_category || trend.category || "")}" data-trend-source="${esc(trend.source_name || trend.source || "")}" data-trend-url="${esc(trend.source_url || "")}" data-channel-purpose="${esc(purpose)}">
            <label class="ngi-trend-check"><input type="checkbox" data-trend-select="${index}" data-trend-topic="${esc(trend.topic || "")}" data-trend-platform="${esc(platform.label)}" data-trend-region="${esc(String(trend.country_code || "").toUpperCase())}" data-trend-category="${esc(trend.content_category || trend.category || "")}" data-trend-source="${esc(trend.source_name || trend.source || "")}" data-trend-url="${esc(trend.source_url || "")}" data-trend-format="${esc(studioFormatOf(trend))}" aria-label="${esc(tr("선택"))}: ${esc(trend.topic || "")}"><span aria-hidden="true"></span></label>
            <span class="ngi-trending-rank" aria-hidden="true">${index + 1}</span>
            <div class="ngi-trending-body">
              <div class="ngi-trending-title">${trendTitleMarkup(trend)}${compactTrendChipsMarkup(trend, platform)}</div>
              <p class="ngi-trending-why">${esc(trendEvidenceLine(trend))}</p>
              <div class="ngi-trending-foot">
                <span class="ngi-trending-market">${flagEmoji(trend.country_code)} ${esc(marketNameOf(trend.country_code))}</span>
                ${isMeaningfulGrowth(velocity) ? `<em title="${esc(tr("실측 시계열 변화율"))}" class="${velocity >= 0 ? "is-up" : "is-down"}">${velocity >= 0 ? "▲" : "▼"} ${Math.abs(velocity).toFixed(1)}%</em>` : ""}
                ${series ? miniSparkline(series.totals.map((value) => value === null ? 0 : value), "mint", 76, 22) : ""}
                ${sourceLinkMarkup(trend)}
                <button type="button" class="ngi-trending-studio" data-studio-draft="${esc(trend.topic || "")}" data-studio-platform="${esc(platform.label)}" data-studio-region="${esc(String(trend.country_code || "").toUpperCase())}" data-studio-category="${esc(trend.content_category || trend.revenue_category || trend.category || "")}" data-studio-source="${esc(trend.source_name || trend.source || "")}" data-studio-url="${esc(trend.source_url || "")}" data-studio-format="${esc(studioFormatOf(trend))}" data-studio-evidence="${esc(trendEvidenceLine(trend))}">${esc(tr("스튜디오 제작"))} →</button>
              </div>
            </div>
          </li>`;
        }).join("")}</ol>` : `<p class="ngi-state-line" data-compact-state><span>${esc(tr("상승 기회"))}</span><em>${esc(tr("표시할 트렌드 신호가 없습니다."))}</em></p>`}
        <div class="ngi-trend-batch-row"><button type="button" class="ngi-trend-batch" data-trend-batch hidden>${esc(tr("선택한"))} <b>0</b>${esc(tr("건 스튜디오 제작"))} →</button></div>
        <p class="ngi-rail-note">${esc(tr("제목·플랫폼·출처 순위는 수집된 원본 신호 그대로이며, 상승률(%)은 실측 시계열 API가 연결된 경우에만 표시합니다."))}</p>
      </section>`;

    // ---- Recent Activity (작업·승인·발행 등록 기록) ---------------------------
    /* 2026-12-21 first-screen tidy: the same title arrived twice from jobs,
       publish reports or pending approvals — show each title once. */
    const seenActivityTitles = new Set();
    const activityIsUnique = (value) => {
      const key = String(value || "").trim().toLocaleLowerCase();
      if (!key) return true;
      if (seenActivityTitles.has(key)) return false;
      seenActivityTitles.add(key);
      return true;
    };
    const jobActivityRows = jobs.slice()
      .sort((a, b) => String(b.created_at || b.updated_at || "").localeCompare(String(a.created_at || a.updated_at || "")))
      .filter((job) => activityIsUnique(job.title || job.topic || tr("제목 미정")))
      .slice(0, 4)
      .map((job) => {
        const stage = jobStageOf(job);
        const approval = jobApprovalOf(job);
        const published = stage === "published";
        const failed = ["failed", "error"].includes(stage);
        const review = stage === "review_pending";
        const icon = published ? "✓" : failed ? "!" : review ? "↑" : "◆";
        const tone = published ? "is-green" : failed ? "is-rose" : review ? "is-amber" : "is-cyan";
        const label = published ? tr("게시 완료") : failed ? tr("실패 · 확인 필요") : review ? tr("검토 대기") : stage === "generating" ? tr("영상 제작 중") : stage === "queued" ? tr("제작 대기") : (approval === "approved" ? tr("승인 완료") : tr("진행 중"));
        const when = job.updated_at || job.created_at;
        return `<li class="ngi-activity-row"><span class="ngi-activity-icon ${tone}" aria-hidden="true">${icon}</span><div><strong>${esc(job.title || job.topic || tr("제목 미정"))}</strong><small>${esc(label)}${when ? ` · ${esc(recordedTimeLabel(when))}` : ""}${safeUrl(job.source_url || job.url || job.video_url || job.output_url) ? ` · <a class="ngi-src-link" data-source-open href="${esc(safeUrl(job.source_url || job.url || job.video_url || job.output_url))}" target="_blank" rel="noopener noreferrer">${esc(tr("원문 보기"))} ↗</a>` : ""}</small></div></li>`;
      }).join("");
    /* Naver/Tistory registration status reported by the home-PC watcher:
       draft_saved / published / failed + channel + editor link. */
    const publishReports = (Array.isArray(pipeline.publishReports) ? pipeline.publishReports : ((mapRoot && Array.isArray(mapRoot.__nexusPublishReports)) ? mapRoot.__nexusPublishReports : (Array.isArray(root.__nexusPublishReports) ? root.__nexusPublishReports : [])))
      .filter((report) => report && typeof report === "object");
    const publishActivityRows = publishReports.filter((report) => activityIsUnique(report.title || tr("제목 미정"))).slice(0, 4).map((report) => {
      const status = String(report.status || "").toLowerCase();
      const icon = status === "published" ? "✓" : status === "failed" ? "!" : status === "draft_saved" ? "✎" : "◆";
      const tone = status === "published" ? "is-green" : status === "failed" ? "is-rose" : "is-amber";
      const url = safeUrl(report.editor_url);
      const when = report.saved_at || report.created_at;
      const detail = [publishChannelLabel(report.channel), publishStatusLabel(status)].filter(Boolean).join(" · ");
      return `<li class="ngi-activity-row is-publish" data-publish-report-status="${esc(status)}" data-publish-report-channel="${esc(report.channel || "")}"><span class="ngi-activity-icon ${tone}" aria-hidden="true">${icon}</span><div><strong>${esc(report.title || tr("제목 미정"))}</strong><small>${esc(detail)}${when ? ` · ${esc(recordedTimeLabel(when))}` : ""}${report.error ? ` · ${esc(String(report.error).slice(0, 80))}` : ""}${url ? ` · <a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(tr("에디터 열기"))} ↗</a>` : ""}</small></div></li>`;
    }).join("");
    const publishSummaryMarkup = publishReports.length ? `<div class="ngi-activity-publish-summary" data-publish-report-summary>${["draft_saved", "published", "failed"].map((status) => `<span class="is-${status}">${esc(publishStatusLabel(status))} <b>${publishReports.filter((report) => String(report.status || "").toLowerCase() === status).length}</b></span>`).join("")}</div>` : "";
    const pendingActivity = approvals.filter((item) => item.status === "pending" && activityIsUnique(item.topic || tr("트렌드 승인 요청"))).slice(0, 2).map((item) =>
      `<li class="ngi-activity-row"><span class="ngi-activity-icon is-amber" aria-hidden="true">↑</span><div><strong>${esc(item.topic || tr("트렌드 승인 요청"))}</strong><small>${esc(tr("트렌드 1차 승인 대기"))}${item.region ? ` · ${esc(String(item.region).toUpperCase())}` : ""}${safeUrl(item.source_url) ? ` · <a class="ngi-src-link" data-source-open href="${esc(safeUrl(item.source_url))}" target="_blank" rel="noopener noreferrer">${esc(tr("원문 보기"))} ↗</a>` : ""}</small></div></li>`).join("");
    const activityRows = jobActivityRows + publishActivityRows;
    const activityMarkup = `<section class="ngi-section ngi-activity" aria-label="${esc(tr("최근 활동"))}"${jobs.length === 0 && approvals.length === 0 && publishReports.length === 0 ? " hidden" : ""}>
        <div class="ngi-section-head"><div><span class="ngi-kicker">${esc(tr("작업 기록"))}</span><h3>${esc(tr("Recent Activity"))}</h3></div><span class="ngi-live"><i aria-hidden="true"></i>${esc(tr("실시간"))}</span></div>
        ${publishSummaryMarkup}
        ${activityRows || pendingActivity ? `<ul class="ngi-activity-list">${activityRows}${pendingActivity}</ul>` : `<p class="ngi-state-line" data-compact-state><span>${esc(tr("최근 활동"))}</span><em>${esc(tr("연결된 제작 작업이나 승인 기록이 없습니다."))}</em></p>`}
      </section>`;

    const countryCards = coverage.map((country) => {
      const status = country.coverage_status || "not_observed";
      const statusClass = status === "observed" ? "is-observed" : status === "stale_only" ? "is-stale" : status === "source_failed" ? "is-failed" : "is-idle";
      return `<article class="ngi-market ${statusClass}">
        <div class="ngi-market-head"><strong>${esc(country.name || country.region)}</strong><span>${esc(country.region)}</span></div>
        <b class="ngi-market-count">${number(signalCount(country.signal_count))} <small>${esc(tr(" 신호"))}</small></b>
        <div class="ngi-market-meta"><span>${number(signalCount(country.fresh_signal_count))} ${esc(tr("신규 신호"))} / ${number(signalCount(country.signal_count))} ${esc(tr("전체 신호"))}</span><span>${number(signalCount(country.stale_signal_count))} ${esc(tr("이전 신호"))}</span><span>${number(signalCount(country.successful_source_count))}/${number(signalCount(country.configured_source_count))} ${esc(tr("수집 출처"))}</span></div>
        <small class="ngi-market-status">${coverageLabel(status)}</small><small class="ngi-market-observed-at">${country.latest_observed_at ? `${esc(tr("실제 신호 관측"))}: ${esc(recordedTimeLabel(country.latest_observed_at))}` : country.latest_recorded_at ? `${esc(tr(country.latest_timestamp_basis === "scan_completed_at" ? "수집 완료 시각" : "신호 저장 시각"))}: ${esc(recordedTimeLabel(country.latest_recorded_at))}` : esc(tr("실제 신호 관측 시각 미제공"))}</small>
      </article>`;
    }).join("");
    const overlapCards = crossMarket.slice(0, 8).map((item) => {
      const evidence = Array.isArray(item.market_evidence) ? item.market_evidence : [];
      const evidenceLinks = evidence.map((entry) => {
        const url = safeUrl(entry.source_url);
        const label = [entry.region, entry.source_name || "출처 미확인"].filter(Boolean).join(" · ");
        const timestampBasisLabel = entry.timestamp_basis === "source_observed_at"
          ? tr("출처 관측 시각") : tr("신호 저장 시각 · 출처 관측 시각 미제공");
        const timestampLabel = recordedTimeLabel(entry.recorded_at);
        const evidenceId = typeof entry.evidence_id === "string" && entry.evidence_id.trim() ? entry.evidence_id.trim() : "";
        const evidenceIdMarkup = evidenceId ? `<small title="Immutable observation evidence identifier">ID: ${esc(evidenceId)}</small>` : "";
        const timestampMarkup = `<small>${esc(timestampBasisLabel)} · ${esc(timestampLabel)}</small>${evidenceIdMarkup}`;
        return url
          ? `<div class="ngi-overlap-source"><a href="${esc(url)}" target="_blank" rel="noopener noreferrer" aria-label="관측 출처 열기: ${esc(label)}">${esc(label)} ↗</a>${timestampMarkup}</div>`
          : `<div class="ngi-overlap-source"><span>${esc(label)} · 링크 미제공</span>${timestampMarkup}</div>`;
      }).join("");
      const marketMetrics = item.market_metrics && typeof item.market_metrics === "object" ? item.market_metrics : {};
      const byMarket = marketMetrics.by_market && typeof marketMetrics.by_market === "object" ? marketMetrics.by_market : {};
      const metricMarkup = Object.entries(byMarket).map(([region, metric]) => {
        const count = Number(metric?.observation_count);
        const countLabel = Number.isFinite(count) ? `${number(count)}회 관측` : "관측 횟수 미제공";
        const firstLabel = metric?.first_observed_at ? recordedTimeLabel(metric.first_observed_at) : "최초 시각 미확인";
        return `<small class="ngi-market-observation-metric">${esc(region)} · ${esc(countLabel)} · 최초 ${esc(firstLabel)}</small>`;
      }).join("");
      const gap = marketMetrics.first_observation_gap;
      const gapStatus = marketMetrics.first_observation_gap_status;
      const comparableGap = gapStatus === "comparable_timestamp_basis"
        && gap && ["source_observed_at", "signal_record_created_at"].includes(gap.basis)
        && Number.isFinite(Number(gap.elapsed_hours));
      const gapMarkup = comparableGap
        ? `<small class="ngi-observation-gap">${esc(gap.earlier_market)} → ${esc(gap.later_market)} · 최초 관측 차이 ${number(gap.elapsed_hours)}시간 · ${gap.basis === "source_observed_at" ? "출처 관측 시각 기준" : "NEXUS 저장 시각 기준"} (기술적 순서, 인과관계 아님)</small>`
        : gapStatus === "mixed_or_missing_timestamp_basis"
          ? `<small class="ngi-observation-gap is-unavailable">${esc(tr("시간 기준이 서로 다르거나 누락되어 시장 간 시간 차이를 계산하지 않습니다."))}</small>`
          : gapStatus === "insufficient_markets"
            ? `<small class="ngi-observation-gap is-unavailable">${esc(tr("비교 가능한 시장 관측 기록이 2개 미만입니다."))}</small>` : "";
      const metricPanel = metricMarkup || gapMarkup ? `<div class="ngi-market-metrics" aria-label="시장별 관측 시간 분석">${metricMarkup}${gapMarkup}</div>` : "";
      return `<article class="ngi-overlap"><button type="button" class="ngi-overlap-select" data-cross-topic="${esc(item.topic)}" aria-label="공통 관측 트렌드 선택: ${esc(item.topic)}">${trendTitleMarkup({ topic: item.topic })}<span>${countLabel(item.market_count, "개 시장")} · ${countLabel(item.source_count, "개 출처")}</span><small>${(Array.isArray(item.regions) ? item.regions : []).map(esc).join(" · ")}</small>${Array.isArray(item.markets_without_source_evidence) && item.markets_without_source_evidence.length ? `<small data-i18n="시장 목록 중 일부는 출처별 근거가 없습니다.">시장 목록 중 일부는 출처별 근거가 없습니다.</small>` : ""}</button>${metricPanel}<div class="ngi-overlap-evidence" aria-label="시장별 관측 출처">${evidenceLinks || '<span>시장별 출처 근거 미제공</span>'}</div></article>`;
    }).join("");
    const crossMarketMarkup = `<section class="ngi-section ngi-cross-market" aria-label="${esc(tr("국가 간 공통 관측 트렌드"))}" data-i18n-aria-label="국가 간 공통 관측 트렌드">
      <div class="ngi-section-head"><div><span class="ngi-kicker" data-i18n="글로벌 상승 신호">글로벌 상승 신호</span><h3 data-i18n="국가 간 공통 관측 트렌드">국가 간 공통 관측 트렌드</h3><p class="ngi-disclaimer" data-i18n="동일 제목의 다중 국가 관측입니다. 동시 관측만으로 국가 간 전파 경로나 인과관계가 입증되지는 않습니다.">동일 제목의 다중 국가 관측입니다. 동시 관측만으로 국가 간 전파 경로나 인과관계가 입증되지는 않습니다.</p></div></div>
      <div class="ngi-overlap-grid">${overlapCards || compactStateLine("국가 간 공통 관측 트렌드", "여러 국가에서 공통으로 관측된 트렌드가 아직 없습니다.")}</div>
    </section>`;
    const crossLanguageCards = crossLanguage.slice(0, 8).map((item) => {
      const evidence = Array.isArray(item.market_evidence) ? item.market_evidence : [];
      const links = evidence.map((entry) => {
        const url = safeUrl(entry.source_url);
        const title = [entry.region, entry.topic].filter(Boolean).join(" · ");
        const isSourceObservation = entry.timestamp_basis === "source_observed_at";
        const timestampBasisLabel = entry.timestamp_basis === "source_observed_at"
          ? tr("출처 관측 시각")
          : entry.timestamp_basis === "signal_record_created_at"
            ? tr("신호 저장 시각 · 출처 관측 시각 미제공") : "혼합 시간 기준";
        const timestampMarkup = entry.recorded_at
          ? `<small>${esc(timestampBasisLabel)} · ${esc(recordedTimeLabel(entry.recorded_at))}</small>` : "";
        const evidenceId = typeof entry.evidence_id === "string" && entry.evidence_id.trim() ? entry.evidence_id.trim() : "";
        const evidenceIdMarkup = evidenceId ? `<small title="Immutable observation evidence identifier">ID: ${esc(evidenceId)}</small>` : "";
        const sourceMarkup = url ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(title)} ↗</a>`
          : `<span>${esc(title)} · 링크 미제공</span>`;
        return `<div class="ngi-overlap-source">${sourceMarkup}${timestampMarkup}${evidenceIdMarkup}</div>`;
      }).join("");
      return `<article class="ngi-overlap ngi-multilingual"><button type="button" class="ngi-overlap-select" data-canonical-topic="${esc(item.canonical_topic_id)}" aria-label="검증된 다국어 주제 선택: ${esc(item.canonical_topic_label)}"><strong>${esc(item.canonical_topic_label)}</strong><span>${(Array.isArray(item.languages) ? item.languages : []).map(esc).join(" · ")}</span><small>${countLabel(item.market_count, "개 시장")} · ${countLabel(item.source_count, "개 출처")}</small></button><div class="ngi-overlap-evidence" aria-label="언어별 원문 관측">${links || '<span>원문 근거 미제공</span>'}</div><small class="ngi-identity-method">검증 방식: ${esc(item.match_method)} · 동일 엔티티 식별이며 전파 인과관계가 아닙니다</small></article>`;
    }).join("");
    const crossLanguageMarkup = `<section class="ngi-section ngi-cross-language" aria-label="${esc(tr("다국어 동일 주제 분석"))}" data-i18n-aria-label="다국어 동일 주제 분석">
      <div class="ngi-section-head"><div><span class="ngi-kicker" data-i18n="표준 주제 식별 분석">표준 주제 식별 분석</span><h3 data-i18n="다국어 동일 주제 분석">다국어 동일 주제 분석</h3><p class="ngi-disclaimer" data-i18n="명시적 canonical ID와 근거가 있는 항목만 묶습니다. 번역 유사도나 동시 유행만으로는 자동 통합하지 않습니다.">명시적 canonical ID와 근거가 있는 항목만 묶습니다. 번역 유사도나 동시 유행만으로는 자동 통합하지 않습니다.</p></div></div>
      <div class="ngi-overlap-grid">${crossLanguageCards || compactStateLine("다국어 동일 주제 분석", canonicalIdentityAvailable ? "검증된 다국어 주제 연결 근거가 아직 없습니다." : "다국어 식별 메타데이터 스키마가 아직 활성화되지 않았습니다. 기존 국가별 관측은 계속 표시됩니다.")}</div>
    </section>`;
    const identityCandidateCards = identityCandidates.slice(0, 8).map((candidate) => {
      const evidence = Array.isArray(candidate.evidence) ? candidate.evidence : [];
      const sources = evidence.map((entry) => {
        const url = safeUrl(entry.source_url);
        const label = [entry.region, entry.language, entry.topic].filter(Boolean).join(" · ");
        return url ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`
          : `<span>${esc(label)} · 링크 미제공</span>`;
      }).join("");
      return `<article class="ngi-identity-candidate"><div class="ngi-identity-candidate-head"><span>사람 검토 필요</span><small>${esc(candidate.candidate_status || "pending_human_review")}</small></div><strong>${(Array.isArray(candidate.shared_entity_anchors) ? candidate.shared_entity_anchors : []).map(esc).join(" · ")}</strong><p>${esc(candidate.interpretation || "공통 엔티티 문자열이 발견된 검토 후보입니다. 동일 주제 또는 전파를 증명하지 않습니다.")}</p><div class="ngi-identity-candidate-evidence">${sources}</div></article>`;
    }).join("");
    const identityCandidateMarkup = identityCandidates.length ? `<section class="ngi-section ngi-identity-candidate-section" aria-label="${esc(tr("다국어 엔티티 검토 후보"))}"><div class="ngi-section-head"><div><span class="ngi-kicker">주제 식별 후보</span><h3>다국어 엔티티 검토 후보</h3><p class="ngi-disclaimer">공통 고유명사 기반의 조사 후보입니다. 검토 전까지 canonical ID를 부여하지 않으며 전파 증거로 취급하지 않습니다.</p></div><span>${countLabel(data.identity_candidate_count ?? identityCandidates.length, "개 검토 대기 후보")}</span></div><div class="ngi-identity-candidate-grid">${identityCandidateCards}</div></section>` : "";
    const maxCategorySignals = Math.max(1, ...categories.map((item) => Number(item.signal_count) || 0));
    const regionalLeaders = coverage
      .filter((item) => item && Number.isFinite(Number(item.signal_count)) && Number(item.signal_count) > 0)
      .slice().sort((a, b) => Number(b.signal_count) - Number(a.signal_count)).slice(0, 6);
    const regionalMax = Math.max(1, ...regionalLeaders.map((item) => Number(item.signal_count) || 0));
    const regionalRows = regionalLeaders.map((item) => {
      const count = Number(item.signal_count) || 0;
      const width = Math.max(0, Math.min(100, count / regionalMax * 100));
      return `<div class="ngi-region-row"><div><strong>${esc(item.name || item.region)}</strong><span>${esc(item.region || "")}</span></div><b>${number(count)}</b><i><em style="width:${width.toFixed(1)}%"></em></i></div>`;
    }).join("");
    const sourceRows = sourceEntries.slice(0, 7).map(([name, item]) => {
      const status = item.status === "success" ? "success" : item.status === "failed" ? "failed" : "unknown";
      const label = status === "success" ? "수집 성공" : status === "failed" ? "수집 실패" : "상태 미확인";
      return `<div class="ngi-source-row"><span class="ngi-source-state is-${status}"></span><strong>${esc(name)}</strong><small>${esc(item.region || "GLOBAL")} · ${label}</small></div>`;
    }).join("");
    const signalHighlights = trends.slice(0, 6).map((item, index) =>
      `<article class="ngi-signal-row"><span>${String(index + 1).padStart(2, "0")}</span><div>${trendTitleMarkup({ ...item, topic: item.topic || "제목 미확인" })}<small>${esc(item.country_code || item.region || "GLOBAL")} · ${esc(item.source_name || "출처 미확인")}</small></div><b>${esc(item.category || "미분류")}</b></article>`
    ).join("");
    const trendPropagationPanel = `<section class="ngi-section ngi-propagation" aria-label="${esc(tr("선택 트렌드 글로벌 전파 분석"))}" data-propagation-panel aria-live="polite">
      <div class="ngi-section-head"><div><span class="ngi-kicker">${esc(tr("트렌드 확산 분석"))}</span><h3>${esc(tr("선택 트렌드 글로벌 전파 분석"))}</h3></div><span class="ngi-propagation-state">${esc(tr("트렌드 선택 대기"))}</span></div>
      <p class="ngi-disclaimer">${esc(tr("트렌드를 선택하면 실제 관측 시장과 출처를 연결합니다. 시간 순서와 전파 근거가 확인되지 않은 시장 간 방향성은 임의로 그리지 않습니다."))}</p>
      <div class="ngi-propagation-empty">${esc(tr("트렌드 카드를 선택해 글로벌 전파 분석을 시작하세요."))}</div>
    </section>`;
    const intelligencePanels = `<section class="ngi-intelligence-panels" aria-label="${esc(tr("글로벌 인텔리전스 분석"))}">
      ${intelPanel("ngi-intel-regions", "지역별 신호", "지역별 주요 관측", countLabel(regionalLeaders.length, "개 시장"), regionalRows, "실제 관측된 지역 데이터가 아직 없습니다.")}
      ${intelPanel("ngi-intel-sources", "출처 네트워크", "수집 피드 상태", countLabel(sourceEntries.length, "개 수집 피드"), sourceRows, "확인된 소스 상태가 없습니다.")}
      ${intelPanel("ngi-intel-signals", "발견된 주제", "수집된 주요 신호", countLabel(trends.length, "개 표시"), signalHighlights, "실제 수집된 트렌드 신호가 아직 없습니다.")}
    </section>`;
    const categoryRows = categories.slice(0, 8).map((item) => {
      const count = Number(item.signal_count) || 0;
      const width = Math.max(0, Math.min(100, count / maxCategorySignals * 100));
      return `<div class="ngi-category"><div class="ngi-category-top"><strong>${esc(item.category === "Unclassified" ? "미분류" : item.category)}</strong><span>${countLabel(count, "개 신호")} · ${countLabel(item.market_count, "개 시장")}</span></div><div class="ngi-category-track"><i style="width:${width.toFixed(1)}%"></i></div></div>`;
    }).join("");
    /* The summary reports measured counts only, so the collapsed row never claims a
       panel number that the response did not produce. */
    const detailSummaryMeta = `${countLabel(trends.length, "개 신호")} · ${countLabel(categories.length, "개 카테고리")} · ${countLabel(sources, "개 관측 출처")}`;
    const categorySection = categoryRows
      ? `<section class="ngi-section" aria-label="${esc(tr("카테고리별 신호 분포"))}" data-i18n-aria-label="카테고리별 신호 분포"><div class="ngi-section-head"><div><span class="ngi-kicker" data-i18n="콘텐츠 카테고리 분포">${esc(tr("콘텐츠 카테고리 분포"))}</span><h3 data-i18n="카테고리별 신호 분포">${esc(tr("카테고리별 신호 분포"))}</h3></div><span>${esc(tr("상위"))} ${countLabel(Math.min(8, categories.length), "개 카테고리")}</span></div><div class="ngi-category-grid">${categoryRows}</div></section>`
      : compactStateLine("카테고리별 신호 분포", "집계된 카테고리 신호가 없습니다");
    const trendListSection = `<div class="ngi-trend-panel">
        <div class="ngi-section-head ngi-trend-heading"><div><span class="ngi-kicker">${esc(tr("출처 기반 트렌드 탐색"))}</span><h3>${esc(tr("수집된 트렌드 신호"))}</h3></div><span>${countLabel(total, "개 신호")}</span></div>
        <div class="ngi-toolbar"><label>${esc(tr("정렬"))} <select data-sort="outlier"><option value="">${esc(tr("기본 순서"))}</option><option value="outlier">${esc(tr("Outlier 높은 순"))}</option><option value="velocity">${esc(tr("초반 폭발 순 (views/hr)"))}</option></select></label><label><input type="checkbox" data-filter="no-topic"> ${esc(tr("자동 음원(- Topic) 제외"))}</label><label>${esc(tr("게시 시간"))} <select data-filter="freshness"><option value="">${esc(tr("전체"))}</option><option value="24h">${esc(tr("24시간 이내"))}</option><option value="48h">${esc(tr("48시간 이내"))}</option><option value="7d">${esc(tr("7일 이내"))}</option></select></label><label>${esc(tr("최소 조회수"))} <select data-filter="min-views"><option value="">${esc(tr("전체"))}</option><option value="5000">5,000+</option><option value="50000">50,000+</option><option value="100000">100,000+</option></select></label>${multiMarkup("country", tr("국가"), tr("전체 국가"), [...new Set([...trends.map(t=>t.country_code), ...coverage.map(country => country.region)].filter(Boolean).map(code => String(code).toUpperCase()))].sort().map(c=>[c,c]))}${multiMarkup("category", tr("카테고리"), tr("전체 카테고리"), [...new Set(trends.map(t=>t.category).filter(Boolean))].sort().map(c=>[c,c]))}${multiMarkup("interest", tr("관심 분야"), tr("전체 관심 분야"), [...new Set(trends.map(t=>t.content_category || "unclassified"))].sort().map(c=>[c, shortsInterestCategoryLabel(c)]))}${multiMarkup("shorts", tr("Shorts 검증"), tr("전체 검증 상태"), [...new Set(trends.map(t=>t.shorts_recommendation_status || "review_required"))].sort().map(status=>[status, shortsEvidenceStatusLabel(status)]))}<span class="ngi-filter-summary" aria-live="polite"></span><button type="button" class="ngi-filter-reset" data-reset hidden>${esc(tr("필터 초기화"))}</button></div>
        <div class="ngi-trend-stats" data-filter-stats aria-live="polite"></div>
        <div class="ngi-grid">${cards || compactStateLine("수집된 트렌드 신호", "표시할 트렌드 데이터가 없습니다. 수집된 실제 소스가 연결되면 이곳에 표시됩니다.")}<div class="ngi-filter-empty" role="status" hidden>${esc(tr("조건에 맞는 트렌드가 없습니다. 필터를 변경하거나 초기화하세요."))}</div></div>
        <footer class="ngi-foot">${esc(tr("국가별 미관측은 트렌드 부재를 의미하지 않습니다. 출처별 점수와 순위는 서로 다른 소스 간 직접 비교하지 않습니다."))}</footer>
      </div>`;
    const quickActionMarkup = `<section class="ngi-section ngi-quick" aria-label="${esc(tr("빠른 실행"))}">
      <div class="ngi-section-head"><div><span class="ngi-kicker">${esc(tr("빠른 실행"))}</span><h3>${esc(tr("다음 작업"))}</h3></div></div>
      <div class="ngi-quick-grid">
        <button type="button" class="ngi-quick-action" data-quick-view="studio"><span aria-hidden="true">✦</span><strong>${esc(tr("AI 스튜디오에서 제작"))}</strong></button>
        <button type="button" class="ngi-quick-action" data-quick-view="review"><span aria-hidden="true">✓</span><strong>${esc(tr("최종 검토 승인"))}</strong></button>
        <button type="button" class="ngi-quick-action" data-quick-view="discovery"><span aria-hidden="true">⌁</span><strong>${esc(tr("국가별 탐색"))}</strong></button>
        <button type="button" class="ngi-quick-action" data-quick-view="analytics"><span aria-hidden="true">◫</span><strong>${esc(tr("성과 분석"))}</strong></button>
        <button type="button" class="ngi-quick-action" data-quick-detail><span aria-hidden="true">▤</span><strong>${esc(tr("상세 분석 펼치기"))}</strong></button>
      </div>
      <p class="ngi-disclaimer">${esc(tr("선택한 시장과 트렌드는 제작·승인 흐름으로 이어집니다."))}</p>
    </section>`;

    const kpiSparkSeries = (() => {
      const hasTimeline = timeline.length > 0;
      const pickReplay = (reducer) => replayDays.map((date) => reducer(replayByDate.get(date) || []));
      const signals = hasTimeline
        ? timeline.map((point) => Math.max(0, Number(point.observation_count) || 0))
        : pickReplay((rows) => rows.reduce((sum, row) => sum + Math.max(0, Number(row.observation_count) || 0), 0));
      const markets = hasTimeline && timeline.some((point) => Number.isFinite(Number(point.market_count)))
        ? timeline.map((point) => Math.max(0, Number(point.market_count) || 0))
        : pickReplay((rows) => new Set(rows.map((row) => String(row.region || "").toUpperCase()).filter(Boolean)).size);
      const sources = hasTimeline && timeline.some((point) => Number.isFinite(Number(point.source_count)))
        ? timeline.map((point) => Math.max(0, Number(point.source_count) || 0))
        : null;
      const coverage = configured ? markets.map((value) => Math.min(100, value / configured * 100)) : null;
      return { signals, markets, sources, coverage };
    })();
    /* ----------------------------------------------------- collected feed ---
       "수집 현황" shows what was actually collected: honest per-source counts
       (YouTube / TikTok / Instagram / 검색·쇼핑 / 검색·뉴스) with explicit 0건·미연결
       chips for sources without an API key, and the full collected trend feed with
       Korean title / original title, country, source, observed time and a one-click
       studio hand-off. Always visible; the list can be collapsed with one click. */
    const collectedOpen = root.dataset.ngiCollectedOpen !== "false";
    const apiInventory = new Map((Array.isArray(data.source_inventory) ? data.source_inventory : [])
      .filter((item) => item && typeof item === "object")
      .map((item) => [String(item.id || ""), item]));
    const sourceCountMap = new Map();
    allTrends.forEach((trend) => {
      if (!trend || typeof trend !== "object") return;
      const id = sourceBucketDef(trend).id;
      sourceCountMap.set(id, (sourceCountMap.get(id) || 0) + 1);
    });
    const sourceInventory = SOURCE_BUCKET_DEFS.filter((def) =>
      (def.id !== "x" || (sourceCountMap.get("x") || 0) > 0 || apiInventory.has("x"))
      && (def.id !== "community" || (sourceCountMap.get("community") || 0) > 0 || apiInventory.has("community"))
    )
      .map((def) => {
        const apiItem = apiInventory.get(def.id) || {};
        const count = sourceCountMap.get(def.id) || 0;
        const connected = typeof apiItem.connected === "boolean"
          ? apiItem.connected
          : (def.id === "search_news" || count > 0);
        const status = count > 0 ? "collected" : (connected ? "empty" : "not_connected");
        const note = String(apiItem.note || (connected ? SOURCE_DEFAULT_NOTE[def.id] || "" : SOURCE_DEFAULT_NOTE[def.id] || ""));
        return { ...def, count, connected, status, note, apiLabel: apiItem.label ? String(apiItem.label) : def.label };
      });
    const shortsCategoryCounts = REVENUE_CATEGORIES.map((item) => ({
      ...item,
      count: allTrends.filter((trend) => trend && typeof trend === "object" && channelPurposeOf(trend) === "video" && shortsCategoryOf(trend).key === item.key).length
    }));
    const collectedFilter = String(root.dataset.ngiCollectedFilter || "");
    const collectedRowKeys = (trend) => {
      const bucket = sourceBucketDef(trend);
      const cat = channelPurposeOf(trend) === "video" ? shortsCategoryOf(trend).key : "";
      return { source: bucket.id, cat };
    };
    const collectedRowVisible = (keys) => !collectedFilter
      || (collectedFilter.startsWith("source:") && keys.source === collectedFilter.slice(7))
      || (collectedFilter.startsWith("cat:") && keys.cat === collectedFilter.slice(4));
    const shortsCategoryChipMarkup = shortsCategoryCounts.map((item) => `<button type="button" class="ngi-shorts-cat-chip${item.count ? " is-present" : ""}${collectedFilter === `cat:${item.key}` ? " is-active" : ""}" data-collected-filter="cat:${esc(item.key)}" aria-pressed="${collectedFilter === `cat:${item.key}`}" ${item.count ? "" : "disabled"} data-shorts-category-chip="${esc(item.key)}" data-shorts-category-count="${item.count}" title="${esc(tr(item.description))}"><span aria-hidden="true">${esc(item.emoji)}</span> <b>${esc(tr(item.label))}</b><em>${number(item.count)}${esc(tr("건"))}</em></button>`).join("");
    const sourceChipMarkup = sourceInventory.map((item) => {
      const statusClass = item.status === "collected" ? "is-collected" : item.status === "empty" ? "is-connected-empty" : "is-unconnected";
      const countText = item.status === "collected"
        ? `${number(item.count)}${tr("건")}`
        : item.status === "empty"
          ? `0${tr("건")} · ${tr("수집됨(항목 없음)")}`
          : `0${tr("건")} · ${tr("미연결")}`;
      const titleText = `${item.apiLabel} · ${item.status === "not_connected" ? tr("미연결") : tr("수집 소스")} · ${item.note}`;
      return `<button type="button" class="ngi-source-chip ${statusClass}${collectedFilter === `source:${item.id}` ? " is-active" : ""}" data-collected-filter="source:${esc(item.id)}" aria-pressed="${collectedFilter === `source:${item.id}`}" ${item.count ? "" : "disabled"} data-source-chip="${esc(item.id)}" data-source-count="${item.count}" data-source-connected="${item.connected}" data-source-status="${esc(item.status)}" title="${esc(titleText)}"><b>${esc(item.apiLabel)}</b><em>${esc(countText)}</em></button>`;
    }).join("");
    const collectedRows = trends
      .map((trend, index) => ({ trend, index }))
      .sort((a, b) => (trendPriorityScore(b.trend, crossMarket) - trendPriorityScore(a.trend, crossMarket))
        || (Date.parse(b.trend.observed_at || b.trend.created_at || "") || 0) - (Date.parse(a.trend.observed_at || a.trend.created_at || "") || 0));
    const collectedRowMarkup = (trend, index) => {
      const platform = classifyTrendPlatform(trend);
      const bucket = sourceBucketDef(trend);
      const purpose = channelPurposeOf(trend);
      const code = String(trend.country_code || trend.region || "").trim().toUpperCase();
      const evidence = trendEvidenceLine(trend);
      const opportunity = opportunityOf(trend);
      const monetizable = Boolean(opportunity.affiliate_fit || opportunity.shorts_fit);
      const feedCheck = `<label class="ngi-trend-check ngi-collected-check" title="${esc(tr("이 트렌드 선택"))}"><input type="checkbox" data-trend-select="feed-${index}" data-trend-topic="${esc(trend.topic || "")}" data-trend-platform="${esc(platform.label)}" data-trend-region="${esc(code)}" data-trend-category="${esc(trend.content_category || trend.category || "")}" data-trend-source="${esc(trend.source_name || trend.source || "")}" data-trend-url="${esc(trend.source_url || "")}" data-trend-format="${esc(studioFormatOf(trend))}" aria-label="${esc(tr("이 트렌드 선택"))}"><span aria-hidden="true"></span></label>`;
      const rowKeys = collectedRowKeys(trend);
      return `<li class="ngi-collected-row" data-collected-row${collectedRowVisible(rowKeys) ? "" : " hidden"} data-shorts-category="${esc(rowKeys.cat)}" data-collected-source="${esc(bucket.id)}" data-channel-purpose="${esc(purpose)}" data-opportunity="${monetizable ? esc(opportunity.recommended_format) : "general"}" data-trend-topic="${esc(trend.topic || "")}" data-trend-region="${esc(code)}" data-trend-platform="${esc(platform.label)}" data-trend-source="${esc(trend.source_name || trend.source || "")}">
        ${feedCheck}<span class="ngi-collected-rank" aria-hidden="true">${index + 1}</span>
        <div class="ngi-collected-main">
          <div class="ngi-collected-title">${trendTitleMarkup(trend)}${compactTrendChipsMarkup(trend, platform)}</div>
          <div class="ngi-collected-meta"><span class="ngi-collected-country">${flagEmoji(code)} ${esc(code ? marketNameOf(code) || code : tr("글로벌"))}</span><span class="ngi-collected-source">${esc(trend.source_name || trend.source || tr("출처 미확인"))}</span><span class="ngi-collected-time">${esc(recordedTimeLabel(trend.observed_at || trend.created_at))}</span></div>
        </div>
        ${sourceLinkMarkup(trend)}
        <button type="button" class="ngi-collected-studio" data-studio-draft="${esc(trend.topic || "")}" data-studio-platform="${esc(platform.label)}" data-studio-region="${esc(code)}" data-studio-category="${esc(trend.content_category || trend.revenue_category || trend.category || "")}" data-studio-source="${esc(trend.source_name || trend.source || "")}" data-studio-url="${esc(trend.source_url || "")}" data-studio-format="${esc(studioFormatOf(trend))}" data-studio-evidence="${esc(evidence)}">${esc(tr("스튜디오 제작"))} →</button>
      </li>`;
    };
    const collectedListMarkup = collectedRows.length
      ? `<div class="ngi-trend-batch-row ngi-collected-batch-row"><span class="ngi-collected-batch-hint">${esc(tr("체크한 트렌드를 한 번에 제작으로 넘길 수 있어요."))}</span><button type="button" class="ngi-trend-batch" data-trend-batch hidden>${esc(tr("선택한"))} <b>0</b>${esc(tr("건 스튜디오 제작"))} →</button></div><ol class="ngi-collected-list">${collectedRows.map(({ trend, index }) => collectedRowMarkup(trend, index)).join("")}</ol>`
      : `<p class="ngi-collected-empty" data-collected-empty>${esc(tr("현재 조건에서 취합된 트렌드가 없습니다. 소스별 수집 현황은 위 칩에서 확인할 수 있습니다."))}</p>`;
    const collectedFeedMarkup = `<section class="ngi-section ngi-collected" data-collected-feed aria-label="${esc(tr("수집 현황과 취합된 트렌드 전체 보기"))}">
      <div class="ngi-collected-head">
        <div class="ngi-collected-heading"><span class="ngi-kicker">${esc(tr("수집 현황"))}</span><h3>${esc(tr("취합된 트렌드 전체 보기"))}</h3><p class="ngi-disclaimer">${esc(tr("실제 수집된 신호"))} <b data-collected-total>${number(trends.length)}</b>${esc(tr("건"))}${trends.length !== allTrends.length ? ` <span>/ ${esc(tr("전체 수집"))} ${number(allTrends.length)}${esc(tr("건"))}</span>` : ""} · ${esc(tr("소스별 건수"))}</p></div>
        <button type="button" class="ngi-collected-toggle${collectedOpen ? " is-open" : ""}" data-collected-toggle aria-expanded="${collectedOpen}" aria-controls="ngi-collected-list">📋 ${esc(tr("취합된 트렌드 전체 보기"))} <b>${number(trends.length)}${esc(tr("건"))}</b> <span class="ngi-collected-chevron" aria-hidden="true">${collectedOpen ? "⌃" : "⌄"}</span></button>
      </div>
      <div class="ngi-collected-filterbar" data-collected-filterbar${collectedFilter ? "" : " hidden"}><span>${esc(tr("필터 적용 중"))}: <b data-collected-shown>${number(collectedRows.filter(({ trend }) => collectedRowVisible(collectedRowKeys(trend))).length)}</b>${esc(tr("건"))}</span><button type="button" class="ngi-filter-reset" data-collected-filter="">${esc(tr("전체 보기"))}</button></div>
      <div class="ngi-collected-sources" data-collected-sources role="list" aria-label="${esc(tr("소스별 수집 건수"))}">${sourceChipMarkup}</div>
      <div class="ngi-collected-categories" data-collected-categories aria-label="${esc(tr("숏폼 카테고리별 수집 건수"))}"><span class="ngi-collected-categories-label">${esc(tr("숏폼 카테고리"))}</span>${shortsCategoryChipMarkup}</div>
      <div class="ngi-collected-body" id="ngi-collected-list" data-collected-body${collectedOpen ? "" : " hidden"}>${collectedListMarkup}</div>
    </section>`;
    const kpiDeltaMarkup = (values) => {
      const list = (Array.isArray(values) ? values : []).map((value) => Number(value)).filter((value) => Number.isFinite(value));
      if (list.length < 2) return "";
      const previous = list[list.length - 2];
      const latest = list[list.length - 1];
      if (!previous) return "";
      const change = (latest - previous) / Math.abs(previous) * 100;
      const direction = change >= 0 ? "up" : "down";
      const glyph = change >= 0 ? "▲" : "▼";
      return `<span class="ngi-kpi-delta is-${direction}">${glyph} ${Math.abs(change).toFixed(1)}%</span>`;
    };
    const kpiSparklineMarkup = (values, tone) => {
      const lib = window.NEXUS_COMMAND_MAP;
      const series = lib && typeof lib.sparkline === "function" ? lib.sparkline(values, 96, 28) : { empty: true };
      if (series.empty) return `<svg class="ngi-kpi-sparkline is-empty" viewBox="0 0 96 28" aria-hidden="true"><path class="ngi-kpi-spark-baseline" d="M0 22H96"/></svg>`;
      const last = series.points[series.points.length - 1] || [0, 0];
      return `<svg class="ngi-kpi-sparkline tone-${tone}" viewBox="0 0 96 28" preserveAspectRatio="none" aria-hidden="true"><defs><linearGradient id="ngi-kpi-area-${tone}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${tone === "violet" ? "#a78bfa" : tone === "mint" ? "#5eead4" : tone === "amber" ? "#f6c26b" : "#5fd0ff"}" stop-opacity=".55"/><stop offset="1" stop-color="${tone === "violet" ? "#a78bfa" : tone === "mint" ? "#5eead4" : tone === "amber" ? "#f6c26b" : "#5fd0ff"}" stop-opacity="0"/></linearGradient></defs><path class="ngi-kpi-spark-area" d="${series.area}"/><path class="ngi-kpi-spark-glow" d="${series.line}"/><path class="ngi-kpi-spark-line" d="${series.line}"/><circle class="ngi-kpi-spark-dot" cx="${last[0]}" cy="${last[1]}" r="2.2"/></svg>`;
    };
    /* ------------------------------------------------- KPI drill-down (2026-12-20)
       The four KPI chips are buttons: each one opens its own detail panel in the
       right-hand rail (counts, breakdowns, the 46-market list, source status and
       collection coverage). Everything is built from the loaded snapshot — no
       extra request, and a market row selects that country on the map. */
    const kpiBar = (value, max) => {
      const width = max > 0 ? Math.max(2, Math.min(100, Math.round((Number(value) || 0) / max * 100))) : 0;
      return `<span class="ngi-kpi-bar" aria-hidden="true"><i style="width:${width}%"></i></span>`;
    };
    const kpiStatRows = (items, maxValue) => items.map((item) => `<div class="ngi-kpi-stat-row"><span class="ngi-kpi-stat-label">${item.emoji ? `<span aria-hidden="true">${esc(item.emoji)}</span> ` : ""}${esc(item.label)}</span>${kpiBar(item.count, maxValue)}<b>${number(item.count)}</b></div>`).join("");
    const kpiSummaryGrid = (items) => `<div class="ngi-kpi-summary-grid">${items.map((item) => `<div><small>${esc(item.label)}</small><strong>${esc(String(item.value))}</strong></div>`).join("")}</div>`;
    const kpiChannelDist = [
      { key: "video", emoji: "🎬", label: tr("영상(유튜브·틱톡)"), count: 0 },
      { key: "blog", emoji: "📝", label: tr("블로그(검색·쇼핑)"), count: 0 },
      { key: "search", emoji: "🔎", label: tr("검색·뉴스·커뮤니티"), count: 0 }
    ];
    const kpiChannelByKey = Object.fromEntries(kpiChannelDist.map((item) => [item.key, item]));
    const kpiCategoryMap = new Map();
    let kpiMonetizableCount = 0;
    let kpiExcludedNewsCount = 0;
    allTrends.forEach((trend) => {
      if (!trend || typeof trend !== "object") return;
      if (isMonetizableTrend(trend)) kpiMonetizableCount += 1;
      if (trend.revenue_excluded === true) kpiExcludedNewsCount += 1;
      const purpose = channelPurposeOf(trend);
      if (kpiChannelByKey[purpose]) kpiChannelByKey[purpose].count += 1;
      const meta = revenueCategoryOf(trend) || {};
      const key = meta.key || "other";
      const prev = kpiCategoryMap.get(key) || { key, label: meta.label || tr("기타"), emoji: meta.emoji || "🗂️", count: 0 };
      prev.count += 1;
      kpiCategoryMap.set(key, prev);
    });
    const kpiCategoryDist = [...kpiCategoryMap.values()].sort((a, b) => b.count - a.count).slice(0, 6);
    const kpiChannelMax = Math.max(1, ...kpiChannelDist.map((item) => item.count));
    const kpiCategoryMax = Math.max(1, ...kpiCategoryDist.map((item) => item.count));
    const kpiTopSignalRows = (Array.isArray(trendingRows) ? trendingRows : []).slice(0, 5).map(({ trend }, index) => {
      const platform = classifyTrendPlatform(trend);
      const code = String(trend.country_code || trend.region || "").toUpperCase();
      const title = koreanTrendTitle(trend);
      const titleText = activeLocale() === "ko" && title.translated ? title.ko : title.original;
      const sourceLabel = platform.label || tr("출처 미확인");
      return `<button type="button" class="ngi-kpi-top-row" data-kpi-trending-jump data-kpi-trending-topic="${esc(trend.topic || "")}" title="${esc(titleText || trend.topic || "")}"><span class="ngi-kpi-top-rank" aria-hidden="true">${index + 1}</span><span class="ngi-kpi-top-main"><strong>${esc(titleText || trend.topic || tr("제목 미확인"))}</strong><small>${code ? `${flagEmoji(code)} ${esc(marketNameOf(code) || code)}` : esc(tr("글로벌"))} · ${esc(sourceLabel)}</small></span><span class="ngi-kpi-top-go" aria-hidden="true">›</span></button>`;
    }).join("");
    const kpiMarketStateLabel = (status) => tr(({ observed: "관찰 중", stale_only: "과거 신호", scanned_no_signals: "신호 없음", source_failed: "수집 실패", not_observed: "미관측", not_configured: "수집 대상 미설정" })[status] || "관측 대기");
    const kpiMarketRows = mapPoints.map((point) => ({
      code: point.code, name: point.name, status: point.status,
      signals: Number(point.signals) || 0, observations: Number(point.observations) || 0
    })).sort((a, b) => (b.signals - a.signals) || (b.observations - a.observations) || a.name.localeCompare(b.name, "ko"));
    const kpiMarketRowsMarkup = kpiMarketRows.map((item) => `<button type="button" class="ngi-kpi-market is-${esc(item.status)}" data-map-country="${esc(item.code)}" title="${esc(`${item.name} · ${kpiMarketStateLabel(item.status)} · ${countLabel(item.signals, "개 신호")}`)}"><span class="ngi-kpi-market-flag" aria-hidden="true">${flagEmoji(item.code)}</span><strong>${esc(item.name)}</strong><em>${number(item.signals)}</em><i class="ngi-kpi-state-dot" aria-hidden="true"></i></button>`).join("");
    const kpiPlatformDist = platformMix(allTrends).slice(0, 10).map((item) => ({ label: item.platform.label, count: item.count }));
    const kpiPlatformMax = Math.max(1, ...kpiPlatformDist.map((item) => item.count));
    const kpiSourceStateLabel = (status) => status === "collected" ? tr("수집 중") : status === "empty" ? tr("연결됨 · 항목 없음") : tr("미연결");
    const kpiSourceRows = sourceInventory.map((item) => `<div class="ngi-kpi-source-row is-${esc(item.status)}"><span class="ngi-kpi-source-name"><b>${esc(item.apiLabel)}</b><small>${esc(item.note)}</small></span><span class="ngi-kpi-source-state">${esc(kpiSourceStateLabel(item.status))}</span><em>${item.status === "collected" ? countLabel(item.count, "건") : countLabel(0, "건")}</em></div>`).join("");
    const kpiScan = data.scan && typeof data.scan === "object" ? data.scan : {};
    const kpiFallbackScan = data.fallback_scan && typeof data.fallback_scan === "object" ? data.fallback_scan : null;
    const kpiScanStatusRaw = String(kpiScan.status || "").trim().toLowerCase();
    const kpiScanOk = !kpiFallbackScan && kpiScanStatusRaw === "success";
    const kpiScanState = kpiFallbackScan ? tr("폴백 스캔 사용") : kpiScanStatusRaw === "success" ? tr("정상") : kpiScanStatusRaw === "failed" ? tr("실패") : (kpiScanStatusRaw ? tr("확인 중") : tr("상태 미확인"));
    const kpiAsOfValue = data.as_of || kpiScan.completed_at || (kpiFallbackScan && kpiFallbackScan.completed_at) || null;
    const kpiAsOfLabel = kpiAsOfValue ? recordedTimeLabel(kpiAsOfValue) : tr("시각 미제공");
    const kpiActiveSources = sourceInventory.filter((item) => item.count > 0).length;
    const kpiDisconnectedSources = sourceInventory.filter((item) => item.status === "not_connected").length;
    const kpiDetails = {
      signals: {
        tone: "cyan", icon: "◎", title: tr("발견 신호"),
        sub: `${countLabel(allTrends.length, "개 수집 신호")} · ${countLabel(trends.length, "개 표시")}`,
        body: `${kpiSummaryGrid([
            { label: tr("전체 수집"), value: number(allTrends.length) },
            { label: tr("현재 표시"), value: number(trends.length) },
            { label: tr("수익형"), value: number(kpiMonetizableCount) }
          ])}
          <section class="ngi-kpi-section"><h4>${esc(tr("채널별 분포"))}</h4>${kpiStatRows(kpiChannelDist, kpiChannelMax)}</section>
          <section class="ngi-kpi-section"><h4>${esc(tr("카테고리별 분포"))}</h4>${kpiStatRows(kpiCategoryDist, kpiCategoryMax)}</section>
          <section class="ngi-kpi-section"><h4>${esc(tr("상위 신호 바로가기"))}</h4><div class="ngi-kpi-top-list">${kpiTopSignalRows || `<p class="ngi-kpi-note">${esc(tr("표시할 신호가 없습니다."))}</p>`}</div>
          <button type="button" class="ngi-kpi-jump" data-kpi-trending-jump>${esc(tr("Trending Opportunities 전체 보기"))} →</button></section>
          <p class="ngi-kpi-note">${esc(`${tr("시사·뉴스 제외")} ${number(kpiExcludedNewsCount)}${tr("건")} · ${tr("수집 시점 기준 집계")}`)}</p>`
      },
      markets: {
        tone: "violet", icon: "◍", title: tr("관측 시장"),
        sub: `${number(countries)} / ${number(configured)} ${tr("시장 관측")} · ${pct(coveragePct)}`,
        body: `${kpiSummaryGrid([
            { label: tr("관측 시장"), value: `${number(countries)} / ${number(configured)}` },
            { label: tr("최신 신호"), value: freshMarkets === null ? "—" : number(freshMarkets) },
            { label: tr("과거 신호만"), value: staleOnlyMarkets === null ? "—" : number(staleOnlyMarkets) }
          ])}
          <section class="ngi-kpi-section"><h4>${esc(tr("수집 대상 시장 목록"))} · ${number(kpiMarketRows.length)}</h4><div class="ngi-kpi-market-grid">${kpiMarketRowsMarkup}</div>
          <p class="ngi-kpi-note">${esc(tr("시장을 클릭하면 지도에서 바로 선택하고 시장 분석을 엽니다."))}</p></section>`
      },
      sources: {
        tone: "mint", icon: "⬡", title: tr("관측 출처"),
        sub: `${countLabel(sources, "개 출처")} · ${countLabel(allTrends.length, "개 신호")}`,
        body: `${kpiSummaryGrid([
            { label: tr("관측 출처"), value: number(sources) },
            { label: tr("수집 소스"), value: number(kpiActiveSources) },
            { label: tr("미연결 소스"), value: number(kpiDisconnectedSources) }
          ])}
          <section class="ngi-kpi-section"><h4>${esc(tr("소스별 수집 상태"))}</h4><div class="ngi-kpi-source-list">${kpiSourceRows}</div></section>
          <section class="ngi-kpi-section"><h4>${esc(tr("플랫폼별 신호 분포"))}</h4>${kpiStatRows(kpiPlatformDist, kpiPlatformMax)}</section>`
      },
      coverage: {
        tone: "amber", icon: "▤", title: tr("시장 수집 범위"),
        sub: `${pct(coveragePct)} · ${number(countries)} / ${number(configured)} ${tr("시장")}`,
        body: `${kpiSummaryGrid([
            { label: tr("커버리지"), value: pct(coveragePct) },
            { label: tr("관측 시장"), value: `${number(countries)} / ${number(configured)}` },
            { label: tr("스캔 상태"), value: kpiScanState }
          ])}
          <section class="ngi-kpi-section"><h4>${esc(tr("수집 현황"))}</h4>
          <div class="ngi-kpi-kv-list">
            <div class="ngi-kpi-kv"><span>${esc(tr("마지막 수집 시각"))}</span><b>${esc(kpiAsOfLabel)}</b></div>
            <div class="ngi-kpi-kv"><span>${esc(tr("수집 주기"))}</span><b>${esc(tr("6시간 간격 자동 수집"))}</b></div>
            <div class="ngi-kpi-kv"><span>${esc(tr("수집 상태"))}</span><b class="${kpiScanOk ? "is-ok" : "is-warn"}">${esc(kpiScanState)}</b></div>
            <div class="ngi-kpi-kv"><span>${esc(tr("최신 신호 시장"))}</span><b>${freshMarkets === null ? "—" : number(freshMarkets)}</b></div>
            <div class="ngi-kpi-kv"><span>${esc(tr("과거 신호만"))}</span><b>${staleOnlyMarkets === null ? "—" : number(staleOnlyMarkets)}</b></div>
            <div class="ngi-kpi-kv"><span>${esc(tr("수집 신호"))}</span><b>${number(total)}</b></div>
          </div>
          <div class="ngi-kpi-coverage-bar" aria-hidden="true"><i style="width:${Math.max(0, Math.min(100, Number(coveragePct) || 0))}%"></i></div>
          </section>
          <p class="ngi-kpi-note">${esc(tr("커버리지 = 신호가 관측된 수집 대상 시장 ÷ 전체 수집 대상 시장. GitHub Actions 공개 트렌드 수집기가 6시간마다 실행됩니다."))}</p>`
      }
    };
    const kpiMarkup = `<div class="ngi-kpis">
      <button type="button" class="ngi-kpi-card tone-cyan" data-kpi-detail="signals" aria-expanded="false" aria-controls="ngi-kpi-panel" title="${esc(tr("발견 신호 상세 보기"))}"><span class="ngi-kpi-icon" aria-hidden="true">◎</span><small>${esc(tr("발견 신호"))}</small><strong>${number(total)}</strong><span class="ngi-kpi-open" aria-hidden="true">›</span>${kpiSparklineMarkup(kpiSparkSeries.signals, "cyan")}</button>
      <button type="button" class="ngi-kpi-card tone-violet" data-kpi-detail="markets" aria-expanded="false" aria-controls="ngi-kpi-panel" title="${esc(tr("관측 시장 상세 보기"))}"><span class="ngi-kpi-icon" aria-hidden="true">◍</span><small>${esc(tr("관측 시장"))}</small><strong>${number(countries)} <em>/ ${number(configured)}</em></strong><small class="ngi-kpi-detail">${esc(tr("최신 신호"))} ${number(freshMarkets)} · ${esc(tr("과거 신호만"))} ${number(staleOnlyMarkets)}</small><span class="ngi-kpi-open" aria-hidden="true">›</span>${kpiSparklineMarkup(kpiSparkSeries.markets, "violet")}</button>
      <button type="button" class="ngi-kpi-card tone-mint" data-kpi-detail="sources" aria-expanded="false" aria-controls="ngi-kpi-panel" title="${esc(tr("관측 출처 상세 보기"))}"><span class="ngi-kpi-icon" aria-hidden="true">⬡</span><small>${esc(tr("관측 출처"))}</small><strong>${number(sources)}</strong><span class="ngi-kpi-open" aria-hidden="true">›</span>${kpiSparklineMarkup(kpiSparkSeries.sources, "mint")}</button>
      <button type="button" class="ngi-kpi-card tone-amber" data-kpi-detail="coverage" aria-expanded="false" aria-controls="ngi-kpi-panel" title="${esc(tr("시장 수집 범위 상세 보기"))}"><span class="ngi-kpi-icon" aria-hidden="true">▤</span><small>${esc(tr("시장 수집 범위"))}</small><strong>${pct(coveragePct)}</strong><span class="ngi-kpi-open" aria-hidden="true">›</span>${kpiSparklineMarkup(kpiSparkSeries.coverage, "amber")}</button>
    </div>`;
    const applyKpiDetailView = (kind) => {
      const detailData = kpiDetails[kind];
      const panel = root.querySelector("[data-kpi-panel]");
      if (!detailData || !panel) return;
      root.querySelectorAll("[data-kpi-detail]").forEach((chip) => {
        const active = chip.dataset.kpiDetail === kind;
        chip.classList.toggle("is-kpi-active", active);
        chip.setAttribute("aria-expanded", String(active));
      });
      root.dataset.kpiDetail = kind;
      root.querySelector("[data-side-top]")?.setAttribute("hidden", "");
      root.querySelector("[data-map-detail]")?.setAttribute("hidden", "");
      const side = root.querySelector(".ngi-map-side");
      side?.classList.add("has-kpi");
      side?.classList.remove("is-idle");
      panel.dataset.kpiKind = kind;
      panel.innerHTML = `<div class="ngi-kpi-panel-head"><button type="button" class="ngi-kpi-back" data-kpi-close><span aria-hidden="true">←</span> ${esc(tr("Top Markets로 돌아가기"))}</button><span class="ngi-kpi-panel-kicker">${esc(tr("지표 상세"))}</span></div>
        <div class="ngi-kpi-panel-title tone-${detailData.tone}"><span class="ngi-kpi-panel-icon" aria-hidden="true">${esc(detailData.icon)}</span><div><strong>${esc(detailData.title)}</strong><small>${esc(detailData.sub)}</small></div></div>
        <div class="ngi-kpi-panel-body">${detailData.body}</div>`;
      panel.hidden = false;
      window.NEXUS_I18N?.apply(panel);
    };
    const closeKpiDetailView = () => {
      delete root.dataset.kpiDetail;
      root.querySelectorAll("[data-kpi-detail]").forEach((chip) => { chip.classList.remove("is-kpi-active"); chip.setAttribute("aria-expanded", "false"); });
      const panel = root.querySelector("[data-kpi-panel]");
      if (panel) { panel.hidden = true; panel.innerHTML = ""; panel.removeAttribute("data-kpi-kind"); }
      const side = root.querySelector(".ngi-map-side");
      side?.classList.remove("has-kpi");
      const detail = root.querySelector("[data-map-detail]");
      if (!detail) return;
      detail.removeAttribute("hidden");
      const region = String(root.querySelector(".ngi-map-point.is-selected")?.dataset.mapCountry || root.__nexusCurrentRegion || "").trim().toUpperCase();
      const sideTop = root.querySelector("[data-side-top]");
      detail.classList.toggle("is-idle", !region);
      if (region) { side?.classList.add("has-detail"); sideTop?.setAttribute("hidden", ""); }
      else { side?.classList.remove("has-detail"); side?.classList.add("is-idle"); sideTop?.removeAttribute("hidden"); }
    };
    const toggleKpiDetailView = (kind) => {
      if (!kpiDetails[kind]) return;
      const panel = root.querySelector("[data-kpi-panel]");
      if (root.dataset.kpiDetail === kind && panel && !panel.hidden) { closeKpiDetailView(); return; }
      applyKpiDetailView(kind);
    };
    root.__nexusKpiToggle = toggleKpiDetailView;
    root.__nexusKpiClose = closeKpiDetailView;
    root.__nexusKpiReopen = () => { const kind = root.dataset.kpiDetail; if (kind && kpiDetails[kind]) applyKpiDetailView(kind); };

    const ngiTabKeys = ["hot", "map", "sim", "dash", "feed", "trending", "ops"];
    const activeNgTab = ngiTabKeys.includes(String(root.dataset.ngiTab || "")) ? String(root.dataset.ngiTab) : "map";
    const dashboardMarkup = (() => {
      const todayLocal = (() => { const d = new Date(); const p = (n) => String(n).padStart(2, "0"); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`; })();
      const DEFAULT_FILTER = { q: "", inc: "", exc: "", from: todayLocal, to: todayLocal, country: "", off: [], gran: "day", hide: [], tab: "volume", win: "24" };
      const readFilter = () => { try { return { ...DEFAULT_FILTER, ...JSON.parse(root.dataset.ngdFilter || "{}") }; } catch (_) { return { ...DEFAULT_FILTER }; } };
      const trendDate = (trend) => { const raw = String(trend?.observed_at || trend?.created_at || ""); const ms = Date.parse(raw); if (raw.length > 10 && Number.isFinite(ms)) { const d = new Date(ms); const p = (n) => String(n).padStart(2, "0"); return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`; } return raw.slice(0, 10); };
      const trendCountry = (trend) => String(trend?.country_code || trend?.region || "").trim().toUpperCase();
      const words = (text) => String(text || "").split(/[,，]/).map((w) => w.trim().toLowerCase()).filter(Boolean);
      const PALETTE = ["#6c4cf1", "#34c38f", "#f5a524", "#ef5da8", "#3b9cf5", "#9a9fb2", "#14b8a6", "#a3a3a3"];
      const matches = (trend, f) => {
        const topic = String(trend?.topic || "").toLowerCase();
        if (f.off.includes(sourceBucketDef(trend).id)) return false;
        if (f.country && trendCountry(trend) !== f.country) return false;
        if (f.q && !topic.includes(String(f.q).trim().toLowerCase())) return false;
        if (words(f.inc).some((w) => !topic.includes(w))) return false;
        if (words(f.exc).some((w) => topic.includes(w))) return false;
        if (f.from || f.to) { const d = trendDate(trend); if (!d || (f.from && d < f.from) || (f.to && d > f.to)) return false; }
        return true;
      };
      const groupKey = (date, gran) => {
        if (gran === "month") return date.slice(0, 7);
        if (gran === "week") { const d = new Date(date + "T00:00:00Z"); const wd = (d.getUTCDay() + 6) % 7; d.setUTCDate(d.getUTCDate() - wd); return d.toISOString().slice(0, 10); }
        return date;
      };
      const spark = (values, peakIdx) => {
        if (!values.length) return "";
        const w = 200, h = 38, max = Math.max(1, ...values);
        const x = (i) => values.length === 1 ? w / 2 : i * w / (values.length - 1);
        const y = (v) => h - 4 - v / max * (h - 10);
        return `<svg class="ngd-spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true"><polyline points="${values.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ")}" fill="none" stroke="#7c5cf5" stroke-width="1.8" stroke-linejoin="round"/>${peakIdx >= 0 ? `<circle cx="${x(peakIdx).toFixed(1)}" cy="${y(values[peakIdx]).toFixed(1)}" r="3.2" fill="#6c4cf1"/>` : ""}</svg>`;
      };
      const diverge = (values, avg) => {
        if (!values.length) return "";
        const w = 200, h = 38, mid = h / 2, dev = Math.max(1, ...values.map((v) => Math.abs(v - avg)));
        const bw = Math.max(2, w / values.length - 1.5);
        return `<svg class="ngd-spark" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true">${values.map((v, i) => { const hh = Math.abs(v - avg) / dev * (mid - 2); return `<rect x="${(i * w / values.length).toFixed(1)}" y="${(v >= avg ? mid - hh : mid).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(1, hh).toFixed(1)}" fill="${v >= avg ? "#34c38f" : "#cfcde0"}"/>`; }).join("")}</svg>`;
      };
      const bar = (rank, name, count, max, extra, setKey) => {
        const label = setKey ? `<button type="button" class="ngd-ch-name ngd-set" data-ngd-set="${esc(setKey)}">${name}</button>` : `<span class="ngd-ch-name">${name}</span>`;
        return `<li class="ngd-ch"><span class="ngd-ch-rank">${rank}</span>${label}<span class="ngd-ch-bar"><i style="width:${(count / max * 100).toFixed(1)}%"></i></span><b>${extra || number(count)}</b></li>`;
      };
      const allBuckets = [...new Map(trends.map((trend) => { const d = sourceBucketDef(trend); return [d.id, d]; })).values()];
      const colorOf = (id) => PALETTE[Math.max(0, allBuckets.findIndex((d) => d.id === id)) % PALETTE.length];
      const buildBody = (f) => {
        if (f.tab === "related" || f.tab === "boxes" || f.tab === "lookup") f = { ...f, tab: "volume" };
        const rows = trends.filter((trend) => matches(trend, f));
        const total = rows.length;
        const TABS = [["volume", tr("언급량")], ["channels", tr("채널별 반응")], ["posts", tr("원문")]];
        const tabsNav = `<div class="ngd-tabs" role="tablist">${TABS.map(([key, label]) => `<button type="button" role="tab" class="ngd-tab${f.tab === key ? " is-active" : ""}${key === "lookup" ? " is-lookup" : ""}" aria-selected="${f.tab === key}" data-ngd-act="tab:${key}">${esc(label)}</button>`).join("")}</div>`;
        const empty = `<p class="ngd-empty">${esc(tr("조건에 맞는 수집 데이터가 없습니다."))}</p>`;
        if (!total) return `${tabsNav}<div class="ngd-card ngd-card-wide">${empty}<small class="ngd-note">${esc(tr("조회 결과"))} 0 / ${number(trends.length)}</small></div>`;
        const kwMap = new Map();
        rows.forEach((trend) => { (typeof tokenizeTrendTopic === "function" ? tokenizeTrendTopic(trend?.topic) : []).forEach((word) => { if (String(word).length > 1) kwMap.set(word, (kwMap.get(word) || 0) + 1); }); });
        const keywords = [...kwMap.entries()].sort((a, b) => b[1] - a[1]);
        const bucketCount = new Map();
        rows.forEach((trend) => { const id = sourceBucketDef(trend).id; bucketCount.set(id, (bucketCount.get(id) || 0) + 1); });
        const buckets = allBuckets.filter((d) => bucketCount.has(d.id)).map((d) => ({ ...d, count: bucketCount.get(d.id) })).sort((a, b) => b.count - a.count);
        /* per-day series (gaps filled) for the KPI mini charts */
        const dayCount = new Map();
        rows.forEach((trend) => { const d = trendDate(trend); if (d) dayCount.set(d, (dayCount.get(d) || 0) + 1); });
        const dayKeys = [...dayCount.keys()].sort();
        let dayVals = [], dayLabels = [];
        if (dayKeys.length) {
          const t0 = Date.parse(dayKeys[0] + "T00:00:00Z"), t1 = Date.parse(dayKeys[dayKeys.length - 1] + "T00:00:00Z");
          for (let t = t0, n = 0; t <= t1 && n < 120; t += 86400000, n += 1) { const k = new Date(t).toISOString().slice(0, 10); dayLabels.push(k); dayVals.push(dayCount.get(k) || 0); }
        }
        const dayTotal = dayVals.reduce((a, b) => a + b, 0);
        const avg = dayVals.length ? dayTotal / dayVals.length : 0;
        const peakIdx = dayVals.reduce((best, v, i) => (best < 0 || v > dayVals[best] ? i : best), -1);
        const above = dayVals.filter((v) => v > avg).length, below = dayVals.filter((v) => v < avg).length;
        const KPI = (label, value, sub, visual) => `<div class="ngd-kpi"><span class="ngd-kpi-label">${esc(label)}</span><strong class="ngd-kpi-value">${value}</strong>${sub ? `<span class="ngd-kpi-sub">${sub}</span>` : ""}${visual ? `<div class="ngd-kpi-visual">${visual}</div>` : ""}</div>`;
        const pct = (n) => `${Math.round(n / Math.max(1, total) * 100)}%`;
        const topBuckets = buckets.slice(0, 3).map((b) => `<div class="ngd-mini-row"><span>${esc(b.label)}</span><i style="--w:${(b.count / Math.max(1, total) * 100).toFixed(1)}%;--c:${colorOf(b.id)}"></i><em>${pct(b.count)}</em></div>`).join("");
        const topKw = keywords.slice(0, 3).map(([word, count]) => `<div class="ngd-mini-row"><span>${esc(word)}</span><i style="--w:${(count / keywords[0][1] * 100).toFixed(1)}%;--c:#7c5cf5"></i><em>${number(count)}</em></div>`).join("");
        const kpis = `<div class="ngd-kpis">
          ${KPI(tr("총 언급량"), `${number(total)}${esc(tr("건"))}`, esc(`${number(trends.length)}${tr("건")} ${tr("중")}`), spark(dayVals, -1))}
          ${KPI(tr("피크일"), peakIdx >= 0 ? esc(dayLabels[peakIdx]) : "—", peakIdx >= 0 ? esc(`${number(dayVals[peakIdx])}${tr("건")} · ${tr("평균의")} ${(avg ? dayVals[peakIdx] / avg : 0).toFixed(1)}${tr("배")}`) : "", spark(dayVals, peakIdx))}
          ${KPI(tr("일평균"), `${number(Math.round(avg * 10) / 10)}${esc(tr("건"))}`, esc(`${tr("평균 위")} ${above}${tr("일")} · ${tr("아래")} ${below}${tr("일")}`), diverge(dayVals, avg))}
          ${KPI(tr("최다 언급 채널"), buckets[0] ? esc(buckets[0].label) : "—", buckets[0] ? esc(`${number(buckets[0].count)}${tr("건")} · ${tr("전체의")} ${pct(buckets[0].count)}`) : "", topBuckets)}
          ${KPI(tr("키워드 볼륨"), keywords[0] ? esc(keywords[0][0]) : "—", keywords[0] ? esc(`${number(keywords[0][1])}${tr("건")}`) : "", topKw)}
        </div>`;
        const channelPills = `<ul class="ngd-chpills">${buckets.map((b) => `<li style="--c:${colorOf(b.id)}"><i></i><span>${esc(b.label)}</span><b>${number(b.count)} · ${(b.count / total * 100).toFixed(1)}%</b></li>`).join("")}</ul>`;
        /* multi-line chart by channel, grouped by day / week / month */
        const seriesMap = new Map(); const periodSet = new Set();
        rows.forEach((trend) => { const d = trendDate(trend); if (!d) return; const k = groupKey(d, f.gran); periodSet.add(k); const id = sourceBucketDef(trend).id; const m = seriesMap.get(id) || new Map(); m.set(k, (m.get(k) || 0) + 1); seriesMap.set(id, m); });
        const periods = [...periodSet].sort();
        const shownBuckets = buckets.filter((b) => !f.hide.includes(b.id));
        const maxY = Math.max(1, ...shownBuckets.flatMap((b) => periods.map((p) => (seriesMap.get(b.id) || new Map()).get(p) || 0)));
        const W = 720, T = 14, B = 150, H = B - T, L = 34;
        const xAt = (i) => L + (periods.length === 1 ? (W - L) / 2 : i * (W - L) / (periods.length - 1));
        const yAt = (v) => B - v / maxY * H;
        const ticks = [0, 1, 2, 3].map((i) => Math.round(maxY * i / 3));
        const labelIdx = [...new Set([0, Math.floor((periods.length - 1) / 3), Math.floor((periods.length - 1) * 2 / 3), periods.length - 1])];
        const lines = shownBuckets.map((b) => { const m = seriesMap.get(b.id) || new Map(); const pts = periods.map((p, i) => `${xAt(i).toFixed(1)},${yAt(m.get(p) || 0).toFixed(1)}`); return `<polyline points="${pts.join(" ")}" fill="none" stroke="${colorOf(b.id)}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>${periods.map((p, i) => `<circle cx="${xAt(i).toFixed(1)}" cy="${yAt(m.get(p) || 0).toFixed(1)}" r="3" fill="#fff" stroke="${colorOf(b.id)}" stroke-width="2"><title>${esc(b.label)} · ${esc(p)} · ${number(m.get(p) || 0)}</title></circle>`).join("")}`; }).join("");
        const chart = periods.length ? `<svg class="ngd-chart" viewBox="0 0 ${W} 186" role="img" aria-label="${esc(tr("언급량 추이"))}">${ticks.map((tv) => `<line x1="${L}" y1="${yAt(tv).toFixed(1)}" x2="${W}" y2="${yAt(tv).toFixed(1)}" class="ngd-grid"/><text x="0" y="${(yAt(tv) + 4).toFixed(1)}" class="ngd-axis">${number(tv)}</text>`).join("")}${lines}${labelIdx.map((i) => `<text x="${xAt(i).toFixed(1)}" y="174" text-anchor="${i === 0 ? "start" : i === periods.length - 1 ? "end" : "middle"}" class="ngd-axis">${esc(f.gran === "month" ? periods[i] : periods[i].slice(5))}</text>`).join("")}</svg>` : `<p class="ngd-empty">${esc(tr("이력 대기 중"))}</p>`;
        const grans = [["day", tr("일별")], ["week", tr("주별")], ["month", tr("월별")]];
        const legend = `<div class="ngd-legendrow">${buckets.map((b) => `<label><input type="checkbox" data-ngd-hide="${esc(b.id)}"${f.hide.includes(b.id) ? "" : " checked"}><i style="background:${colorOf(b.id)}"></i>${esc(b.label)} <b>${number(b.count)}${esc(tr("건"))}</b></label>`).join("")}</div>`;
        const trendCard = `<section class="ngd-card ngd-trendcard"><div class="ngd-card-head"><h3>${esc(tr("언급량 추이"))}</h3><div class="ngd-seg">${grans.map(([key, label]) => `<button type="button" class="${f.gran === key ? "is-active" : ""}" data-ngd-act="gran:${key}">${esc(label)}</button>`).join("")}</div></div><p class="ngd-summary">${esc(tr("총 언급량"))} <b>${number(total)}${esc(tr("건"))}</b>${peakIdx >= 0 ? ` · ${esc(tr("피크일"))} ${esc(dayLabels[peakIdx])} (${number(dayVals[peakIdx])}${esc(tr("건"))})` : ""}</p>${chart}${legend}</section>`;
        if (f.tab === "volume") return `${tabsNav}${kpis}<div class="ngd-split"><section class="ngd-card"><h3>${esc(tr("채널별 언급량"))}</h3>${channelPills}</section>${trendCard}</div>`;
        const countryMap = new Map();
        rows.forEach((trend) => { const code = trendCountry(trend); if (code) countryMap.set(code, (countryMap.get(code) || 0) + 1); });
        const countries = [...countryMap.entries()].sort((a, b) => b[1] - a[1]);
        if (f.tab === "boxes") {
          /* 화제 박스: one box = one collected item, size = how far it spread (views, else the source's own score),
             compared only inside its own source. Items without a number stay small and say so; nothing is invented. */
          const koUnits = String(document.documentElement.lang || "ko").toLowerCase().startsWith("ko");
          const compact = (n) => {
            const v = Number(n);
            if (!Number.isFinite(v)) return "—";
            if (koUnits) { if (v >= 1e8) return `${(v / 1e8).toFixed(1)}억`; if (v >= 1e4) return `${(v / 1e4).toFixed(v >= 1e5 ? 0 : 1)}만`; return number(v); }
            if (v >= 1e9) return `${(v / 1e9).toFixed(1)}B`; if (v >= 1e6) return `${(v / 1e6).toFixed(1)}M`; if (v >= 1e3) return `${(v / 1e3).toFixed(v >= 1e4 ? 0 : 1)}K`; return number(v);
          };
          const ageHoursOf = (trend) => {
            const direct = trendAgeHours(trend);
            if (direct !== null) return direct;
            const ms = Date.parse(trend?.observed_at || trend?.created_at || "");
            return Number.isFinite(ms) ? Math.max(0, (Date.now() - ms) / 3600000) : null;
          };
          const winHours = f.win === "all" ? 0 : (Number(f.win) || 48);
          let pool = rows;
          let fellBack = false;
          if (winHours) { const inWin = rows.filter((trend) => { const h = ageHoursOf(trend); return h !== null && h <= winHours; }); if (inWin.length) pool = inWin; else fellBack = true; }
          const measured = pool.map((trend) => {
            const views = trendViewsCount(trend);
            const score = Number(trend?.source_score);
            const kind = views !== null ? "views" : (Number.isFinite(score) && score > 0 ? "score" : "none");
            const raw = kind === "views" ? views : (kind === "score" ? score : null);
            return { trend, kind, raw, bucket: sourceBucketDef(trend).id };
          });
          const maxOf = new Map();
          measured.forEach((m) => { if (m.raw === null) return; const key = `${m.bucket}|${m.kind}`; const v = m.kind === "views" ? Math.log10(1 + m.raw) : m.raw; maxOf.set(key, Math.max(maxOf.get(key) || 0, v)); });
          measured.forEach((m) => {
            if (m.raw === null) { m.w = 0.05; return; }
            const v = m.kind === "views" ? Math.log10(1 + m.raw) : m.raw;
            const peak = maxOf.get(`${m.bucket}|${m.kind}`) || 1;
            m.w = 0.1 + 0.9 * Math.min(1, v / peak);
          });
          const shown = measured.slice().sort((a, b) => b.w - a.w).slice(0, 30);
          const totalW = Math.max(1e-6, shown.reduce((sum, m) => sum + m.w, 0));
          const VW = 100, VH = 54;
          shown.forEach((m) => { m.a = m.w / totalW * VW * VH; });
          const placed = [];
          { let rest = shown.slice(); let x = 0, y = 0, w = VW, h = VH;
            const worst = (row, side) => { const sum = row.reduce((acc, m) => acc + m.a, 0); const mx = Math.max(...row.map((m) => m.a)); const mn = Math.min(...row.map((m) => m.a)); return Math.max(side * side * mx / (sum * sum), sum * sum / (side * side * mn)); };
            while (rest.length) {
              const side = Math.min(w, h); const row = [rest[0]]; let k = 1;
              while (k < rest.length && worst(row.concat(rest[k]), side) <= worst(row, side)) { row.push(rest[k]); k += 1; }
              const sum = row.reduce((acc, m) => acc + m.a, 0);
              if (w >= h) { const rw = sum / h; let cy = y; row.forEach((m) => { const ih = m.a / rw; placed.push({ m, x, y: cy, w: rw, h: ih }); cy += ih; }); x += rw; w -= rw; }
              else { const rh = sum / w; let cx = x; row.forEach((m) => { const iw = m.a / rh; placed.push({ m, x: cx, y, w: iw, h: rh }); cx += iw; }); y += rh; h -= rh; }
              rest = rest.slice(k);
            } }
          const normTopic = (value) => String(value || "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
          const sourcesOfTopic = new Map();
          trends.forEach((trend) => { const key = normTopic(trend.topic); if (!key) return; const set = sourcesOfTopic.get(key) || new Set(); set.add(String(trend.source_name || trend.source || "").trim().toLowerCase() || "?"); sourcesOfTopic.set(key, set); });
          const evidenceOf = (m) => {
            const trend = m.trend;
            const checks = [
              [Boolean(safeUrl(trend.source_url)), tr("원문 주소가 있음")],
              [m.kind !== "none", tr("조회수·점수 수치가 있음")],
              [(sourcesOfTopic.get(normTopic(trend.topic)) || new Set()).size >= 2, tr("둘 이상의 출처에서 관측됨")],
              [(trend.outlier_eligible === true && Number(trend.outlier_ratio) >= 3) || isMeaningfulGrowth(Number(trend.velocity_pct)), tr("평소보다 크게 터짐(Outlier·급상승)")]
            ];
            return { got: checks.filter((c) => c[0]).length, total: checks.length, lines: checks.map((c) => `${c[0] ? "✓" : "✗"} ${c[1]}`) };
          };
          const picked = root.__ngdSel instanceof Set ? root.__ngdSel : new Set();
          const pickBox = (trend, extra) => { const idx = trends.indexOf(trend); return idx < 0 ? "" : `<label class="ngd-pick${extra || ""}" title="${esc(tr("여러 개를 골라 한 번에 제작 요청"))}"><input type="checkbox" data-ngd-pick="${idx}"${picked.has(idx) ? " checked" : ""} aria-label="${esc(tr("선택"))}"></label>`; };
          const valueText = (m) => m.kind === "views" ? `${tr("조회수")} ${compact(m.raw)}` : (m.kind === "score" ? `${esc(m.trend.source_score_label || tr("출처 점수"))} ${number(m.raw)}` : tr("집계 없음"));
          const outlierTag = (trend) => trend.outlier_eligible === true && Number.isFinite(Number(trend.outlier_ratio)) ? `<em class="ngd-tm-out">×${number(Math.round(Number(trend.outlier_ratio) * 10) / 10)}</em>` : "";
          const agoText = (trend) => { const h = ageHoursOf(trend); if (h === null) return ""; return h < 48 ? `${Math.max(1, Math.round(h))}${tr("시간 전")}` : `${Math.round(h / 24)}${tr("일 전")}`; };
          const openLink = (trend) => { const url = safeUrl(trend.source_url); const href = url || `https://www.google.com/search?q=${encodeURIComponent(String(trend.topic || ""))}`; return `<a class="ngd-tm-open" href="${esc(href)}" target="_blank" rel="noopener noreferrer" aria-label="${esc(tr("원문 보기"))}">↗</a>`; };
          const boxes = placed.map(({ m, x, y, w, h }) => {
            const trend = m.trend; const area = w * h;
            const cls = area < 40 ? " is-xs" : (area < 140 ? " is-sm" : "");
            const fs = Math.max(11, Math.min(22, 10 + Math.sqrt(area) * 0.55)).toFixed(1);
            const name = String(trend.topic || "");
            return `<div class="ngd-tm-box${cls}${m.kind === "none" ? " is-none" : ""}" style="left:${x.toFixed(2)}%;top:${(y / VH * 100).toFixed(2)}%;width:${w.toFixed(2)}%;height:${(h / VH * 100).toFixed(2)}%;--c:${colorOf(m.bucket)};--fs:${fs}px" title="${esc(`${name}\n${valueText(m).replace(/<[^>]+>/g, "")}\n${tr("근거")} ${evidenceOf(m).got}/${evidenceOf(m).total}`)}"><div class="ngd-tm-in">${cls.includes("is-xs") ? "" : pickBox(trend, " is-box")}<strong>${esc(shortTopic(name, 40))}</strong><span class="ngd-tm-val">${valueText(m)}${outlierTag(trend)}</span><small>${esc(sourceBucketDef(trend).label)}${agoText(trend) ? ` · ${esc(agoText(trend))}` : ""}</small>${openLink(trend)}</div></div>`;
          }).join("");
          const wins = [["24", tr("최근 24시간")], ["48", tr("최근 48시간")], ["168", tr("최근 7일")], ["all", tr("전체 기간")]];
          const listRows = shown.slice(0, 10).map((m, i) => { const trend = m.trend; const idx = trends.indexOf(trend); return `<li class="ngd-post">${pickBox(trend)}<span class="ngd-ch-rank">${i + 1}</span><span class="ngd-dot-ch" style="background:${colorOf(m.bucket)}"></span><div class="ngd-post-main"><strong>${esc(shortTopic(String(trend.topic || ""), 60))}</strong><small>${esc(sourceBucketDef(trend).label)} · ${valueText(m)}${agoText(trend) ? ` · ${esc(agoText(trend))}` : ""}</small><small class="ngd-evid" title="${esc(evidenceOf(m).lines.join("\n"))}">${esc(tr("근거"))} ${evidenceOf(m).got}/${evidenceOf(m).total} · ${esc(evidenceOf(m).lines.map((line) => line.replace(/^✓ |^✗ /, (mk) => mk)).filter((line) => line.startsWith("✓")).map((line) => line.slice(2)).join(" · ") || tr("근거 부족"))}</small></div>${idx >= 0 ? `<button type="button" class="btn primary sm ngd-make" data-ngd-make="${idx}">${esc(tr("제작 승인 요청"))}</button>` : ""}${sourceLinkMarkup(trend)}</li>`; }).join("");
          return `${tabsNav}<section class="ngd-card ngd-card-wide"><div class="ngd-card-head"><h3>${esc(tr("화제 박스"))} <small class="ngd-note">${number(shown.length)} / ${number(pool.length)}${esc(tr("건"))}</small></h3><div class="ngd-seg">${wins.map(([key, label]) => `<button type="button" class="${String(f.win || "48") === key ? "is-active" : ""}" data-ngd-act="win:${key}">${esc(label)}</button>`).join("")}</div></div>${fellBack ? `<p class="ngd-note">${esc(tr("선택한 기간에 항목이 없어 전체 기간을 보여줍니다."))}</p>` : ""}<div class="ngd-tm" role="img" aria-label="${esc(tr("화제 박스"))}">${boxes}</div><p class="ngd-note">${esc(tr("박스 크기는 조회수(없으면 출처 점수)를 같은 출처 안에서 비교한 값입니다. 숫자가 없는 항목은 작게 표시합니다."))}</p></section><section class="ngd-card ngd-card-wide"><div class="ngd-card-head"><h3>${esc(tr("상위 화제"))}</h3><div class="ngd-bulk" data-ngd-bulk><span data-ngd-bulk-count>${picked.size ? `${number(picked.size)}${esc(tr("개 선택"))}` : esc(tr("제작할 항목을 골라 주세요"))}</span><button type="button" class="btn sm" data-ngd-bulk-all>${esc(tr("상위 10개 선택"))}</button><button type="button" class="btn sm" data-ngd-bulk-clear>${esc(tr("선택 해제"))}</button><button type="button" class="btn primary sm" data-ngd-bulk-run${picked.size ? "" : " disabled"}>${esc(tr("선택 항목 제작 승인 요청"))}</button></div></div><p class="ngd-note">${esc(tr("근거는 참고용입니다. 제작 요청은 승인 대기로 들어가고, 검토하는 사람이 맞다고 하면 제작으로 넘어갑니다."))}</p><p class="ngd-note" data-ngd-bulk-status aria-live="polite"></p><ul class="ngd-posts">${listRows}</ul></section>`;
        }
        if (f.tab === "channels") {
          const KINDS = [["video", tr("영상(유튜브·틱톡)"), "#6c4cf1"], ["blog", tr("블로그(검색·쇼핑)"), "#a79bea"], ["search", tr("검색·뉴스"), "#d8d2f7"]];
          const kindCount = { video: 0, blog: 0, search: 0 };
          rows.forEach((trend) => { const k = channelPurposeOf(trend); kindCount[k] = (kindCount[k] || 0) + 1; });
          const kinds = KINDS.map(([key, label, color]) => ({ key, label, color, count: kindCount[key] || 0 }));
          const kt = Math.max(1, kinds.reduce((s, k) => s + k.count, 0));
          let acc = 0;
          const donut = `<svg class="ngd-donut" viewBox="0 0 120 120" role="img" aria-label="${esc(tr("콘텐츠 유형 비중"))}"><circle cx="60" cy="60" r="44" fill="none" stroke="#f0effa" stroke-width="18"/>${kinds.filter((k) => k.count).map((k) => { const frac = k.count / kt; const seg = `<circle cx="60" cy="60" r="44" fill="none" stroke="${k.color}" stroke-width="18" stroke-dasharray="${(frac * 276.46).toFixed(2)} 276.46" stroke-dashoffset="${(-acc * 276.46).toFixed(2)}" transform="rotate(-90 60 60)"><title>${esc(k.label)} ${number(k.count)}</title></circle>`; acc += frac; return seg; }).join("")}<text x="60" y="64" text-anchor="middle" class="ngd-donut-num">${number(total)}</text></svg>`;
          const dlegend = `<ul class="ngd-legend">${kinds.map((k) => `<li><i style="background:${k.color}"></i>${esc(k.label)}<b>${number(k.count)} · ${Math.round(k.count / kt * 100)}%</b></li>`).join("")}</ul>`;
          const stackRows = countries.slice(0, 6).map(([code]) => { const mix = { video: 0, blog: 0, search: 0 }; rows.filter((trend) => trendCountry(trend) === code).forEach((trend) => { mix[channelPurposeOf(trend)] = (mix[channelPurposeOf(trend)] || 0) + 1; }); const sum = Math.max(1, mix.video + mix.blog + mix.search); return `<li class="ngd-stack"><button type="button" class="ngd-set ngd-stack-name" data-ngd-set="country:${esc(code)}">${flagEmoji(code)} ${esc(marketNameOf(code) || code)}</button><span class="ngd-stack-bar">${KINDS.map(([key, label, color]) => mix[key] ? `<i style="width:${(mix[key] / sum * 100).toFixed(1)}%;background:${color}" title="${esc(label)} ${number(mix[key])}"></i>` : "").join("")}</span><b>${number(sum)}</b></li>`; }).join("");
          const cRows = countries.slice(0, 8).map(([code, count], i) => bar(i + 1, `${flagEmoji(code)} ${esc(marketNameOf(code) || code)}`, count, countries[0][1], "", `country:${code}`)).join("");
          const movers = rows.filter((trend) => isMeaningfulGrowth(Number(trend?.velocity_pct))).slice().sort((a, b) => Number(b.velocity_pct) - Number(a.velocity_pct)).slice(0, 5);
          const moverRows = movers.map((trend, i) => bar(i + 1, esc(shortTopic(String(trend.topic || ""), 26)), Math.abs(Number(trend.velocity_pct)), Math.max(1, Math.abs(Number(movers[0].velocity_pct))), `${Number(trend.velocity_pct) >= 0 ? "▲" : "▼"} ${Math.abs(Number(trend.velocity_pct)).toFixed(1)}%`)).join("");
          return `${tabsNav}<div class="ngd-grid-3"><section class="ngd-card"><h3>${esc(tr("콘텐츠 유형 비중"))}</h3><div class="ngd-donut-wrap">${donut}${dlegend}</div></section><section class="ngd-card"><h3>${esc(tr("국가별 수집량"))}</h3><ol class="ngd-chlist">${cRows || empty}</ol></section><section class="ngd-card"><h3>${esc(tr("국가별 유형 구성"))}</h3><ul class="ngd-stacks">${stackRows || empty}</ul></section></div><section class="ngd-card ngd-card-wide"><h3>${esc(tr("급상승 TOP 5"))}</h3><ol class="ngd-chlist">${moverRows || `<li class="ngd-empty">${esc(tr("상승률은 실측 시계열이 연결된 경우에만 표시합니다."))}</li>`}</ol></section>`;
        }
        /* posts */
        const latest = rows.slice().sort((a, b) => (Date.parse(b?.observed_at || b?.created_at || "") || 0) - (Date.parse(a?.observed_at || a?.created_at || "") || 0)).slice(0, 30);
        const latestRows = latest.map((trend) => { const def = sourceBucketDef(trend); return `<li class="ngd-post"><span class="ngd-dot-ch" style="background:${colorOf(def.id)}" title="${esc(def.label)}"></span><div class="ngd-post-main"><strong>${esc(String(trend.topic || tr("제목 미정")))}</strong><small>${esc(def.label)} · ${esc(trend.source_name || trend.source || tr("출처 미확인"))} · ${esc(recordedTimeLabel(trend.observed_at || trend.created_at))}${trendCountry(trend) ? ` · ${flagEmoji(trendCountry(trend))} ${esc(marketNameOf(trendCountry(trend)) || trendCountry(trend))}` : ""}</small></div>${sourceLinkMarkup(trend)}</li>`; }).join("");
        return `${tabsNav}<section class="ngd-card ngd-card-wide"><h3>${esc(tr("원문"))} <small class="ngd-note">${number(Math.min(30, total))} / ${number(total)}${esc(tr("건"))}</small></h3><ul class="ngd-posts">${latestRows}</ul></section>`;
      };
      root.__ngdBuild = buildBody;
      root.__ngdTrendsRef = trends;
      const f0 = readFilter();
      const countryOpts = [["", tr("전체 국가")], ...[...new Set(trends.map(trendCountry).filter(Boolean))].map((code) => [code, `${flagEmoji(code)} ${marketNameOf(code) || code}`])];
      const optionsOf = (pairs, current) => pairs.map(([value, label]) => `<option value="${esc(value)}"${String(value) === String(current) ? " selected" : ""}>${esc(label)}</option>`).join("");
      const presets = [["1", tr("오늘")], ["7", tr("최근 7일")], ["30", tr("1개월")], ["90", tr("3개월")], ["all", tr("전체 기간")]];
      const condition = `<section class="ngd-condition" data-ngd-filterbar aria-label="${esc(tr("수집 데이터 필터"))}">
        <div class="ngd-cond-row">
          <label class="ngd-chip-input is-primary"><span>${esc(tr("주제어"))}</span><input type="search" data-ngd-field="q" value="${esc(f0.q)}" placeholder="${esc(tr("키워드 검색"))}"></label>
          <label class="ngd-chip-input"><span>${esc(tr("포함어"))}</span><input type="text" data-ngd-field="inc" value="${esc(f0.inc)}" placeholder="${esc(tr("없음"))}"></label>
          <label class="ngd-chip-input"><span>${esc(tr("제외어"))}</span><input type="text" data-ngd-field="exc" value="${esc(f0.exc)}" placeholder="${esc(tr("없음"))}"></label>
          <select data-ngd-field="country" aria-label="${esc(tr("국가"))}">${optionsOf(countryOpts, f0.country)}</select>
          <button type="button" class="ngi-filter-reset ngd-reset" data-ngd-reset>${esc(tr("분석 조건 초기화"))}</button>
        </div>
        <div class="ngd-cond-row">
          <input type="date" data-ngd-field="from" value="${esc(f0.from)}" aria-label="${esc(tr("시작일"))}"><span class="ngd-tilde">~</span><input type="date" data-ngd-field="to" value="${esc(f0.to)}" aria-label="${esc(tr("종료일"))}">
          <div class="ngd-seg">${presets.map(([key, label]) => `<button type="button" data-ngd-act="preset:${key}">${esc(label)}</button>`).join("")}</div>
        </div>
        <div class="ngd-cond-row ngd-runrow">
          <div class="ngd-seg">${[["day", tr("일별")], ["week", tr("주별")], ["month", tr("월별")]].map(([key, label]) => `<button type="button" data-ngd-gran-pend="${key}" class="${f0.gran === key ? "is-on" : ""}">${esc(label)}</button>`).join("")}</div>
          <label class="ngd-switch ngd-local"><span>${esc(tr("오늘 가져온 데이터만 분석"))}</span><input type="checkbox" data-ngd-local><i></i></label>
          <button type="button" class="ngd-hot-run ngd-run" data-ngd-run>${esc(tr("조회"))}</button>
        </div>
        <div class="ngd-cond-row ngd-switches">${allBuckets.map((b) => `<label class="ngd-switch"><span>${esc(b.label)}</span><input type="checkbox" data-ngd-ch="${esc(b.id)}"${f0.off.includes(b.id) ? "" : " checked"}><i style="--c:${colorOf(b.id)}"></i></label>`).join("")}</div>
      </section>`;
      return `<div class="ngd" data-ngd>
        <div class="ngd-title"><h2>${esc(tr("통합 분석"))}</h2><p>${esc(tr("수집된 트렌드의 언급량·연관어·채널 반응을 한 화면에서 확인합니다."))}</p></div>
        ${condition}
        <div class="ngd-hist" data-ngd-hist${root.__ngdHistHtml ? "" : " hidden"}>${root.__ngdHistHtml || ""}</div>
        <div class="ngd-body" data-ngd-body>${buildBody(f0)}</div>
      </div>`;
    })();
    /* 화제 — the first screen: what is actually going viral right now (global or per country, Top 5/10). */
    const hotState = () => ({ n: root.dataset.ngiHotN === "5" ? 5 : 10, c: String(root.dataset.ngiHotC || ""), h: [6, 12, 24, 48].includes(Number(root.dataset.ngiHotH)) ? Number(root.dataset.ngiHotH) : 0 });
    const prodCtl = (t, btn) => {
        const norm = (s) => String(s || "").toLowerCase().replace(/\s+/g, " ").trim();
        const key = norm(t.topic);
        if (!key) return "";
        const region = String(t.country_code || "GLOBAL").toUpperCase();
        const job = jobs.find((j) => norm(j.topic) === key || norm(j.title) === key);
        const approval = approvals.find((a) => norm(a.topic) === key && String(a.region || "GLOBAL").toUpperCase() === region) || approvals.find((a) => norm(a.topic) === key);
        let label = "", tone = "", keep = "";
        if (job) {
          const stage = String(job.stage || "").toLowerCase();
          const ap = String(job.approval_status || "").toLowerCase();
          if (ap === "rejected" || stage === "cancelled") { label = tr("반려"); tone = "rej"; }
          else if (stage === "published" || stage === "uploaded") { label = tr("배포됨"); tone = "done"; }
          else if (stage === "review_pending") { label = tr("배포 승인 대기"); tone = "wait"; }
          else if (stage === "production_approval_pending") { label = tr("제작 승인 대기"); tone = "wait"; }
          else { label = tr("제작 중"); tone = "run"; }
        } else if (approval) {
          const st = String(approval.status || "").toLowerCase();
          if (st === "rejected") { label = tr("반려"); tone = "rej"; keep = "retry"; }
          else if (st === "approved") { label = tr("의뢰됨"); tone = "run"; keep = "continue"; }
          else { label = tr("승인 대기"); tone = "wait"; }
        }
        if (!label) return btn;
        const badge = `<span class="ngd-prod is-${tone}" role="status">${esc(label)}</span>`;
        if (keep === "continue") return badge + btn.replace(/>[^<]*<\/button>/, `>${esc(tr("Studio로 이어가기"))}</button>`);
        if (keep === "retry") return badge + btn;
        return badge;
      };
      const hotMarkup = () => {
      const st = hotState();
      const cc = (trend) => String(trend?.country_code || trend?.region || "").trim().toUpperCase();
      const hoursOf = (trend) => { const d = trendAgeHours(trend); if (d !== null) return d; const ms = Date.parse(trend?.observed_at || trend?.created_at || ""); return Number.isFinite(ms) ? Math.max(0, (Date.now() - ms) / 3600000) : null; };
      const counts = new Map();
      trends.forEach((trend) => { const c = cc(trend); if (c) counts.set(c, (counts.get(c) || 0) + 1); });
      const countryList = [...counts.entries()].sort((a, b) => (b[0] === "GLOBAL") - (a[0] === "GLOBAL") || b[1] - a[1]).slice(0, 9);
      let pool = trends.filter((trend) => (!st.c || cc(trend) === st.c) && !isCuratedTrend(trend));
      const curatedSkipped = trends.filter((trend) => (!st.c || cc(trend) === st.c) && isCuratedTrend(trend)).length;
      const within = (limit) => pool.filter((trend) => { const h = hoursOf(trend); return h !== null && h <= limit; });
      const fresh24 = within(24);
      const fresh = st.h ? within(st.h) : (fresh24.length ? fresh24 : within(48));
      const freshHours = st.h || (fresh24.length ? 24 : 48);
      const usedFresh = fresh.length > 0;
      if (usedFresh) pool = fresh;
      const measured = pool.map((trend) => {
        const views = trendViewsCount(trend);
        const score = Number(trend?.source_score);
        const kind = views !== null ? "views" : (Number.isFinite(score) && score > 0 ? "score" : "none");
        const raw = kind === "views" ? views : (kind === "score" ? score : null);
        const bucket = sourceBucketDef(trend).id;
        return { trend, kind, raw, bucket };
      });
      const peak = new Map();
      measured.forEach((m) => { if (m.raw === null) return; const k = `${m.bucket}|${m.kind}`; const v = m.kind === "views" ? Math.log10(1 + m.raw) : m.raw; peak.set(k, Math.max(peak.get(k) || 0, v)); });
      measured.forEach((m) => { if (m.raw === null) { m.w = 0; return; } const v = m.kind === "views" ? Math.log10(1 + m.raw) : m.raw; m.w = Math.min(1, v / (peak.get(`${m.bucket}|${m.kind}`) || 1)) + (Number(m.trend.outlier_ratio) >= 3 ? 0.25 : 0); });
      const sortedAll = measured.slice().sort((a, b) => b.w - a.w);
      const top = sortedAll.slice(0, st.n);
      const cloudList = sortedAll.slice(0, Math.max(st.n, 36));
      const norm = (value) => String(value || "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
      /* 확산 지도 — what is spreading where. Everything below is read from the collected rows:
         bubble size = relative strength (within each source family), line = the same topic seen in more
         than one country, ordered by when each country first showed it. No value is invented. */
      const hotWeigh = (list) => {
        const ms = list.map((trend) => { const views = trendViewsCount(trend); const score = Number(trend?.source_score); const kind = views !== null ? "views" : (Number.isFinite(score) && score > 0 ? "score" : "none"); const raw = kind === "views" ? views : (kind === "score" ? score : null); return { trend, kind, raw, bucket: sourceBucketDef(trend).id }; });
        const pk = new Map();
        ms.forEach((m) => { if (m.raw === null) return; const k = `${m.bucket}|${m.kind}`; const v = m.kind === "views" ? Math.log10(1 + m.raw) : m.raw; pk.set(k, Math.max(pk.get(k) || 0, v)); });
        ms.forEach((m) => { if (m.raw === null) { m.w = 0; return; } const v = m.kind === "views" ? Math.log10(1 + m.raw) : m.raw; m.w = Math.min(1, v / (pk.get(`${m.bucket}|${m.kind}`) || 1)) + (Number(m.trend.outlier_ratio) >= 3 ? 0.25 : 0); });
        return ms;
      };
      const winH = st.h || freshHours;
      const spreadM = hotWeigh(trends.filter((t) => { if (isCuratedTrend(t)) return false; const h = hoursOf(t); return h !== null && h <= winH; }));
      const isSurge = (t) => Number(t?.outlier_ratio) >= 3 || (Number(t?.velocity_pct) > 0 && isMeaningfulGrowth(Number(t?.velocity_pct)));
      const byCountry = new Map();
      const groups = new Map();
      spreadM.forEach((m) => {
        const c = cc(m.trend); if (!c || c === "GLOBAL" || !latLonPoint(c)) return;
        const o = byCountry.get(c) || { c, sum: 0, n: 0, hot: false };
        o.sum += m.w; o.n += 1; if (isSurge(m.trend)) o.hot = true; byCountry.set(c, o);
        const k = norm(m.trend.topic); if (!k) return;
        const g = groups.get(k) || { topic: m.trend.topic, w: 0, seen: new Map() };
        g.w += m.w; const h = hoursOf(m.trend) || 0; const prev = g.seen.get(c); if (prev === undefined || h > prev) g.seen.set(c, h); groups.set(k, g);
      });
      /* Server-computed cross-market topics (normalized exact title seen in 2+ markets, from the
         observation history) feed the spread model so arcs do not depend on the ranked slice. */
      (Array.isArray(data?.cross_market_topics) ? data.cross_market_topics : []).forEach((xt) => {
        const k = norm(xt?.topic); if (!k) return;
        const seen = new Map();
        (Array.isArray(xt.market_evidence) ? xt.market_evidence : []).forEach((ev) => {
          const c = String(ev?.region || "").toUpperCase(); if (!c || c === "GLOBAL" || !latLonPoint(c)) return;
          const ms = Date.parse(ev?.recorded_at || ""); const h = Number.isFinite(ms) ? Math.max(0, (Date.now() - ms) / 3600000) : 0;
          const prev = seen.get(c); if (prev === undefined || h > prev) seen.set(c, h);
        });
        if (seen.size < 2) return;
        const g = groups.get(k) || { topic: xt.topic, w: 0, seen: new Map() };
        seen.forEach((h, c) => {
          const prev = g.seen.get(c); if (prev === undefined || h > prev) g.seen.set(c, h);
          if (!byCountry.has(c)) byCountry.set(c, { c, sum: 0.15, n: 0, hot: false });
        });
        g.w += seen.size; groups.set(k, g);
      });
      const stateOf = (m) => {
        const t = m.trend;
        if (m.kind === "none") return ["is-measuring", tr("측정 중")];
        if (isSurge(t)) return ["is-surge", tr("급상승")];
        if ((groups.get(norm(t.topic))?.seen.size || 0) >= 2) return ["is-spread", tr("다국가 확산")];
        return ["is-steady", tr("관측")];
      };
      const stateBadge = (m) => { const sv = stateOf(m); return `<span class="ngd-state ${sv[0]}">${esc(sv[1])}</span>`; };
      const spreadMarkup = (() => {
        const nodes = [...byCountry.values()].sort((a, b) => b.sum - a.sum);
        if (!nodes.length) return `<p class="ngd-empty">${esc(tr("지도에 올릴 국가별 신호가 아직 없습니다."))}</p>`;
        const maxSum = Math.max(1e-6, ...nodes.map((n) => n.sum));
        const calm = typeof window !== "undefined" && window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        const arcs = []; const seenArc = new Set();
        [...groups.values()].filter((g) => g.seen.size >= 2).sort((a, b) => b.w - a.w).slice(0, 12).forEach((g) => {
          const order = [...g.seen.entries()].sort((a, b) => b[1] - a[1]).map((e) => e[0]);
          for (let i = 0; i + 1 < order.length && arcs.length < 18; i += 1) { const key = `${order[i]}>${order[i + 1]}`; if (seenArc.has(key)) continue; seenArc.add(key); arcs.push({ a: order[i], b: order[i + 1], topic: g.topic }); }
        });
        const pt = (c) => latLonPoint(c);
        const arcMarkup = arcs.map((arc, i) => {
          const [x1, y1] = pt(arc.a), [x2, y2] = pt(arc.b);
          const dist = Math.hypot(x2 - x1, y2 - y1); const d = `M${x1.toFixed(1)} ${y1.toFixed(1)}Q${((x1 + x2) / 2).toFixed(1)} ${(((y1 + y2) / 2) - Math.min(90, dist * 0.28)).toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}`;
          return `<path class="sp-arc" d="${d}"><title>${esc(String(arc.topic || ""))}</title></path>${calm ? "" : `<circle class="sp-pulse" r="3.2"><animateMotion dur="${(2.6 + (i % 5) * 0.35).toFixed(2)}s" begin="${((i % 6) * 0.45).toFixed(2)}s" repeatCount="indefinite" path="${d}"/></circle>`}`;
        }).join("");
        const nodeMarkup = nodes.map((n, i) => {
          const [x, y] = pt(n.c); const r = 5 + 20 * Math.sqrt(n.sum / maxSum); const sel = st.c === n.c;
          const nm = marketNameOf(n.c) || n.c;
          return `<g class="sp-node${n.hot ? " is-hot" : ""}${sel ? " is-sel" : ""}" data-hot-c="${sel ? "" : esc(n.c)}" role="button" tabindex="0" aria-label="${esc(nm)}" transform="translate(${x.toFixed(1)} ${y.toFixed(1)})"><title>${esc(nm)} · ${esc(String(n.n))}</title>${calm ? "" : `<circle class="sp-ring" r="${r.toFixed(1)}" style="animation-delay:${((i % 7) * 0.3).toFixed(1)}s"/>`}<circle class="sp-dot" r="${r.toFixed(1)}"/>${i < 12 || sel ? `<text class="sp-lbl" y="${(-r - 4).toFixed(1)}" text-anchor="middle">${esc(nm)}</text>` : ""}</g>`;
        }).join("");
        const land = NEXUS_WORLD_COUNTRIES.map((c) => `<path d="${c.d}"/>`).join("");
        return `<div class="ngd-spread" data-hot-spread><svg viewBox="0 0 1000 500" role="img" aria-label="${esc(tr("나라별 화제 확산 지도"))}"><g class="sp-land">${land}</g><g class="sp-arcs">${arcMarkup}</g><g class="sp-nodes">${nodeMarkup}</g></svg><p class="ngd-spread-note">${esc(tr("원 크기 = 관측된 화제의 상대 세기, 붉은 원 = 급상승 신호, 선 = 같은 주제가 여러 나라에서 관측된 순서(먼저 → 나중). 수집이 하루 몇 차례라 시간 차이는 대략적입니다."))} ${esc(String(arcs.length))}${esc(tr("개 이동 경로"))}</p></div>`;
      })();
      const srcOf = new Map();
      trends.forEach((trend) => { const k = norm(trend.topic); if (!k) return; const set = srcOf.get(k) || new Set(); set.add(String(trend.source_name || trend.source || "").trim().toLowerCase() || "?"); srcOf.set(k, set); });
      const evid = (m) => { const t = m.trend; const checks = [Boolean(safeUrl(t.source_url)), m.kind !== "none", (srcOf.get(norm(t.topic)) || new Set()).size >= 2, (t.outlier_eligible === true && Number(t.outlier_ratio) >= 3) || isMeaningfulGrowth(Number(t.velocity_pct))]; return checks.filter(Boolean).length; };
      const compactNum = (n) => { const v = Number(n); if (!Number.isFinite(v)) return "—"; if (v >= 1e8) return `${(v / 1e8).toFixed(1)}억`; if (v >= 1e4) return `${(v / 1e4).toFixed(v >= 1e5 ? 0 : 1)}만`; return number(v); };
      const picked = root.__ngdSel instanceof Set ? root.__ngdSel : new Set();
      const evidLines = (m) => { const t = m.trend; return [
        [Boolean(safeUrl(t.source_url)), tr("원문 주소가 있음")],
        [m.kind !== "none", tr("조회수·점수 수치가 있음")],
        [(srcOf.get(norm(t.topic)) || new Set()).size >= 2, tr("둘 이상의 출처에서 관측됨")],
        [(t.outlier_eligible === true && Number(t.outlier_ratio) >= 3) || isMeaningfulGrowth(Number(t.velocity_pct)), tr("평소보다 크게 터짐(Outlier·급상승)")]
      ].map((c) => `<li class="${c[0] ? "is-ok" : "is-no"}">${c[0] ? "✓" : "✗"} ${esc(c[1])}</li>`).join(""); };
      const HOT_PAL = ["#6c4cf1", "#0f9d75", "#d9822b", "#d6458f", "#2f7fd8", "#6b7280"];
      const bucketIds = [...new Set(cloudList.map((m) => m.bucket))];
      const topMax = Math.max(1e-6, ...cloudList.map((m) => m.w));
      const cloud = cloudList.map((m, i) => {
        const t = m.trend; const idx = trends.indexOf(t); if (idx < 0) return "";
        const rel = Math.min(1, m.w / topMax);
        const fs = (14 + 34 * Math.pow(rel, 1.4)).toFixed(1);
        const num = m.kind === "views" ? `${tr("조회수")} ${compactNum(m.raw)}` : (m.kind === "score" ? `${esc(t.source_score_label || tr("출처 점수"))} ${number(m.raw)}` : "");
        return `<button type="button" class="ngd-cloud-word${i === 0 ? " is-active" : ""}${picked.has(idx) ? " is-picked" : ""}${m.kind === "none" ? " is-none" : ""}" data-hot-spot="${i}" data-idx="${idx}" data-rel="${rel.toFixed(3)}" style="--c:${HOT_PAL[Math.max(0, bucketIds.indexOf(m.bucket)) % HOT_PAL.length]};opacity:${(0.62 + 0.38 * rel).toFixed(2)}" title="${esc(String(t.topic || ""))}"><b>${esc(shortTopic(String(t.topic || ""), 30))}</b>${num ? `<small>${num}</small>` : ""}</button>`;
      }).join("");
      const linkMarkup = (t) => {
        const k = norm(t.topic); if (!k) return "";
        const rows = trends.filter((x) => !isCuratedTrend(x) && norm(x.topic) === k);
        const byC = new Map();
        rows.forEach((x) => {
          const c = cc(x) || "?"; const h = hoursOf(x);
          const o = byC.get(c) || { c, h: null, views: null };
          if (h !== null && (o.h === null || h > o.h)) o.h = h;
          const v = trendViewsCount(x); if (v !== null) o.views = Math.max(o.views || 0, v);
          byC.set(c, o);
        });
        (groups.get(k)?.seen || new Map()).forEach((h, c) => { if (!byC.has(c)) byC.set(c, { c, h, views: null }); });
        const list = [...byC.values()].sort((a, b) => (b.h ?? -1) - (a.h ?? -1));
        const srcs = [...new Set(rows.map((x) => String(x.source_name || x.source || "").trim()).filter(Boolean))];
        const agoOf = (h) => h === null ? "" : (h < 48 ? `${Math.max(1, Math.round(h))}${tr("시간 전")}` : `${Math.round(h / 24)}${tr("일 전")}`);
        const path = list.map((o) => `<li><button type="button" class="ngd-link-c" data-hot-go="map" data-cc="${esc(o.c)}">${flagEmoji(o.c)} ${esc(marketNameOf(o.c) || o.c)}</button>${o.h === null ? "" : `<small>${esc(agoOf(o.h))}</small>`}${o.views !== null ? `<small>${esc(tr("조회수"))} ${esc(compactNum(o.views))}</small>` : ""}</li>`).join("");
        const hs = list.map((o) => o.h).filter((h) => h !== null);
        const vs = list.map((o) => o.views).filter((v) => v !== null);
        const judge = [
          `${list.length}${tr("개국 관측")}`,
          hs.length ? `${tr("최초 관측")} ${agoOf(Math.max(...hs))}` : "",
          vs.length ? `${tr("최대 조회수")} ${compactNum(Math.max(...vs))}` : `${tr("조회수")} ${tr("측정 중")}`,
          `${tr("출처")} ${srcs.length}${tr("곳")}`,
        ].filter(Boolean).join(" · ");
        return `<div class="ngd-link"><strong>${esc(tr("연결 정보"))}</strong><p class="ngd-link-judge">${esc(tr("제작 판단"))}: ${esc(judge)}</p><ol class="ngd-link-path">${path}</ol><p class="ngd-link-src">${esc(tr("출처"))}: ${esc(srcs.join(", ") || "—")}</p><div class="ngd-link-go"><button type="button" class="ngd-chip" data-hot-go="map" data-cc="${esc(cc(t))}">${esc(tr("지도에서 보기"))}</button><button type="button" class="ngd-chip" data-hot-go="dash" data-q="${esc(String(t.topic || ""))}" data-cc="${esc(cc(t))}">${esc(tr("수집 대시보드에서 보기"))}</button></div></div>`;
      };
      const heroes = top.map((m, i) => {
        const t = m.trend; const idx = trends.indexOf(t);
        const rawUrl = safeUrl(t.source_url);
        const href = rawUrl || `https://www.google.com/search?q=${encodeURIComponent(String(t.topic || ""))}`;
        const big = m.kind === "views" ? compactNum(m.raw) : (m.kind === "score" ? number(m.raw) : "—");
        const bigLabel = m.kind === "views" ? tr("조회수") : (m.kind === "score" ? (t.source_score_label || tr("출처 점수")) : tr("집계 수치 없음"));
        const h = hoursOf(t); const ago = h === null ? "" : (h < 48 ? `${Math.max(1, Math.round(h))}${tr("시간 전")}` : `${Math.round(h / 24)}${tr("일 전")}`);
        const out = t.outlier_eligible === true && Number.isFinite(Number(t.outlier_ratio)) ? `<em class="ngd-hero-out">×${number(Math.round(Number(t.outlier_ratio) * 10) / 10)} ${esc(tr("평소 대비"))}</em>` : "";
        const meta = `${stateBadge(m)} ${cc(t) ? `${flagEmoji(cc(t))} ${esc(marketNameOf(cc(t)) || cc(t))} · ` : ""}${esc(String(t.source_name || t.source || "—"))} · ${esc(sourceBucketDef(t).label || "")}${ago ? ` · ${esc(ago)}` : ""}`;
        return `<article class="ngd-hero"><div class="ngd-hero-top"><span class="ngd-hero-rank">#${i + 1}<small> / ${top.length}</small></span><span class="ngd-hero-step"><button type="button" data-hot-step="-1" aria-label="${esc(tr("이전"))}">‹</button><button type="button" data-hot-step="1" aria-label="${esc(tr("다음"))}">›</button></span></div><h4 class="ngd-hero-title" data-ko-original="${esc(String(t.topic || ""))}">${esc(shortTopic(String(t.topic || ""), 90))}</h4><div class="ngd-hero-num"><b>${esc(big)}</b><span>${esc(bigLabel)}</span>${out}</div><p class="ngd-hero-meta">${meta}</p><ul class="ngd-hero-evid">${evidLines(m)}</ul>${linkMarkup(t)}<div class="ngd-hero-actions"><a class="ngd-hero-open" href="${esc(href)}" target="_blank" rel="noopener noreferrer">${esc(rawUrl ? tr("원문 보기") : tr("검색으로 확인"))} ↗</a>${prodCtl(t, `<button type="button" class="ngd-make" data-ngd-make="${idx}">${esc(tr("제작 승인 요청"))}</button>`)}<label class="ngd-hero-pick"><input type="checkbox" data-ngd-pick="${idx}"${picked.has(idx) ? " checked" : ""}><span>${esc(tr("선택"))}</span></label></div></article>`;
      });
      root.__ngiHotHeroes = heroes;
      root.__ngiHotAutoN = top.length;
      root.dataset.ngiHotSpot = "0";
      const rowOf = (m, i) => {
        const t = m.trend; const idx = trends.indexOf(t);
        const url = safeUrl(t.source_url) || `https://www.google.com/search?q=${encodeURIComponent(String(t.topic || ""))}`;
        const val = m.kind === "views" ? `${tr("조회수")} ${compactNum(m.raw)}` : (m.kind === "score" ? `${esc(t.source_score_label || tr("출처 점수"))} ${number(m.raw)}` : tr("집계 없음"));
        const h = hoursOf(t); const ago = h === null ? "" : (h < 48 ? `${Math.max(1, Math.round(h))}${tr("시간 전")}` : `${Math.round(h / 24)}${tr("일 전")}`);
        const e = evid(m);
        return `<li class="ngd-post"><label class="ngd-pick"><input type="checkbox" data-ngd-pick="${idx}"${picked.has(idx) ? " checked" : ""} aria-label="${esc(tr("선택"))}"></label><span class="ngd-ch-rank">${i + 1}</span>${stateBadge(m)}<div class="ngd-post-main"><strong data-ko-original="${esc(String(t.topic || ""))}">${esc(shortTopic(String(t.topic || ""), 40))}</strong><small>${cc(t) ? `${flagEmoji(cc(t))} ${esc(marketNameOf(cc(t)) || cc(t))} · ` : ""}${esc(sourceBucketDef(t).label || "")}${ago ? ` · ${esc(ago)}` : ""} · ${val}</small></div><button type="button" class="ngd-evid is-${e}" data-ngd-evid aria-expanded="false" title="${esc(tr("근거 자세히"))}">${esc(tr("근거"))} ${e}/4 ▾</button>${prodCtl(t, `<button type="button" class="ngd-make" data-ngd-make="${idx}">${esc(tr("제작 승인 요청"))}</button>`)}<a class="ngd-tm-open" href="${esc(url)}" target="_blank" rel="noopener noreferrer" aria-label="${esc(tr("원문 보기"))}">${esc(tr("원문 보기"))} ↗</a><div class="ngd-evid-detail" hidden><p><b>${esc(tr("출처"))}</b> ${esc(String(t.source_name || t.source || "—"))} · ${val}${ago ? ` · ${esc(ago)}` : ""}</p><ul>${evidLines(m)}</ul></div></li>`;
      };
      const rows = top.map(rowOf).join("");
      const countryGroups = st.c ? [] : (() => {
        const g = new Map();
        sortedAll.forEach((m) => { const c = cc(m.trend) || "?"; const a = g.get(c) || []; a.push(m); g.set(c, a); });
        return [...g.entries()].map(([c, list]) => { const l = list.slice(0, st.n); return { c, list: l, sum: l.reduce((x, m) => x + m.w, 0) }; }).sort((a, b) => b.sum - a.sum);
      })();
      const groupsMarkup = countryGroups.map((g, gi) => `<details class="ngd-cty"${gi < 2 ? " open" : ""}><summary>${flagEmoji(g.c)} ${esc(marketNameOf(g.c) || g.c)} <small>${g.list.length}/${st.n}</small>${g.list.length < st.n && g.c !== "GLOBAL" && g.c !== "?" ? `<button type="button" class="ngd-link-c ngd-more" data-hot-more="${esc(g.c)}">${esc(tr("이 나라 Top 더 불러오기"))}</button>` : ""}</summary><ol class="ngd-posts">${g.list.map((m, i) => rowOf(m, i)).join("")}</ol></details>`).join("");
      if (!root.__ngiHotQueriedAt) root.__ngiHotQueriedAt = new Date();
      const qAt = root.__ngiHotQueriedAt; const qLabel = `${String(qAt.getHours()).padStart(2, "0")}:${String(qAt.getMinutes()).padStart(2, "0")}`;
      const chip = (attr, val, label, on) => `<button type="button" class="ngd-chip${on ? " is-on" : ""}" ${attr}="${esc(val)}">${label}</button>`;
      const countryChips = chip("data-hot-c", "", esc(tr("전체")), !st.c) + countryList.map(([c]) => chip("data-hot-c", c, `${flagEmoji(c)} ${esc(marketNameOf(c) || c)}`, st.c === c)).join("");
      const timeChips = chip("data-hot-h", "0", esc(tr("자동")), !st.h) + [6, 12, 24, 48].map((h) => chip("data-hot-h", String(h), `${h}${esc(tr("시간"))}`, st.h === h)).join("");
      const scopeLabel = st.c ? (marketNameOf(st.c) || st.c) : tr("전체");
      return `<section class="ngd-card ngd-card-wide ngi-hot"><div class="ngd-card-head"><h3>${esc(tr("지금 가장 화제"))} <small class="ngd-note">${esc(scopeLabel)} · Top ${st.n} · ${qLabel} ${esc(tr("조회"))}${usedFresh ? ` · ${esc(freshHours === 24 ? tr("최근 24시간") : (freshHours === 48 ? tr("최근 48시간") : `${freshHours}${tr("시간")}`))}` : ""}</small></h3><div class="ngd-seg">${chip("data-hot-n", "5", "Top 5", st.n === 5)}${chip("data-hot-n", "10", "Top 10", st.n === 10)}</div></div><p class="ngd-note ngi-hot-help">${esc(tr("지금까지 수집한 신호 중 가장 많이 퍼지는 주제입니다. 조회수(없으면 출처 점수) 순서이고, 나라와 시간 범위를 바꿔 볼 수 있습니다. 항목을 체크하고 맨 아래 ‘선택 항목 제작 승인 요청’을 누르면 제작으로 넘어갑니다."))}</p><div class="ngd-seg ngi-hot-scope">${countryChips}</div><div class="ngi-hot-bar"><div class="ngd-seg ngi-hot-time"><span class="ngd-note">${esc(tr("시간 범위"))}</span>${timeChips}</div><button type="button" class="ngd-hot-run" data-hot-run>${esc(tr("조회"))}</button></div>${spreadMarkup}${cloud ? `<div class="ngd-hero-wrap" data-hot-hero>${heroes[0] || ""}</div><p class="ngd-cloud-note">${curatedSkipped ? ` ${esc(tr("측정되지 않은 큐레이션 항목은 제외했습니다"))} (${curatedSkipped})` : ""}</p>` : ""}${st.c ? (rows ? `<ol class="ngd-posts">${rows}</ol>` : `<p class="ngd-empty">${esc(tr("집계 없음"))}</p>`) : (groupsMarkup || `<p class="ngd-empty">${esc(tr("집계 없음"))}</p>`)}<div class="ngd-bulk"><span data-ngd-bulk-count>${picked.size ? `${picked.size}${esc(tr("개 선택"))}` : esc(tr("제작할 항목을 골라 주세요"))}</span><button type="button" class="ngd-chip" data-ngd-bulk-all>${esc(tr("상위 10 전체 선택"))}</button><button type="button" class="ngd-chip" data-ngd-bulk-clear>${esc(tr("선택 해제"))}</button><button type="button" class="ngd-make" data-ngd-bulk-run${picked.size ? "" : " disabled"}>${esc(tr("선택 항목 제작 승인 요청"))}</button><span data-ngd-bulk-status role="status"></span></div></section>`;
    };
    const ngiCloudLayout = (box) => {
      const W = Math.floor(box.clientWidth); if (W < 80) return;
      const words = [...box.querySelectorAll(".ngd-cloud-word")];
      if (box.dataset.laidW === String(W) && box.dataset.laidN === String(words.length)) return;
      const H = Math.round(Math.max(260, Math.min(500, W * 0.46))); box.style.height = H + "px";
      const maxFs = Math.max(24, Math.min(46, W * 0.04)), minFs = W < 520 ? 10 : 11;
      const placed = [];
      const hit = (x, y, w, h) => placed.some((p) => x < p.x + p.w + 6 && x + w + 6 > p.x && y < p.y + p.h + 3 && y + h + 3 > p.y);
      words.slice().sort((a, b) => Number(b.dataset.rel) - Number(a.dataset.rel)).forEach((el) => {
        const rel = Number(el.dataset.rel || 0);
        let fs = minFs + (maxFs - minFs) * Math.pow(rel, 1.7); let ok = false;
        el.hidden = false;
        for (let attempt = 0; attempt < 6 && !ok && fs >= 9.5; attempt += 1, fs *= 0.88) {
          el.style.fontSize = fs.toFixed(1) + "px"; el.style.maxWidth = Math.round(W * 0.36) + "px";
          const w = el.offsetWidth, h = el.offsetHeight; if (w > W - 8) continue;
          let ang = 0;
          for (let guard = 0; guard < 24000; guard += 1) {
            const r = 2.2 * ang;
            if (r > W * 0.62) break;
            const x = Math.round(W / 2 - w / 2 + r * Math.cos(ang) * 2.1), y = Math.round(H / 2 - h / 2 + r * Math.sin(ang));
            ang += Math.max(0.03, 6 / (r + 10));
            if (x < 2 || y < 2 || x + w > W - 2 || y + h > H - 2) continue;
            if (hit(x, y, w, h)) continue;
            placed.push({ x, y, w, h }); el.style.left = x + "px"; el.style.top = y + "px"; ok = true; break;
          }
        }
        if (!ok) el.hidden = true;
      });
      box.dataset.laid = "1"; box.dataset.laidW = String(W); box.dataset.laidN = String(words.length);
    };
    if (!root.__ngiCloudObs && typeof ResizeObserver === "function") {
      const ro = new ResizeObserver((entries) => entries.forEach((entry) => ngiCloudLayout(entry.target)));
      const scan = () => root.querySelectorAll(".ngd-cloud:not([data-ro])").forEach((box) => { box.setAttribute("data-ro", "1"); ro.observe(box); ngiCloudLayout(box); });
      root.__ngiCloudObs = new MutationObserver(() => requestAnimationFrame(scan));
      root.__ngiCloudObs.observe(root, { childList: true, subtree: true });
      requestAnimationFrame(scan);
    }
    root.__ngiHotMark = () => { const set = root.__ngdSel instanceof Set ? root.__ngdSel : new Set(); root.querySelectorAll(".ngd-cloud-word").forEach((w) => w.classList.toggle("is-picked", set.has(Number(w.dataset.idx)))); root.querySelectorAll("[data-hot-hero] [data-ngd-pick]").forEach((el) => { el.checked = set.has(Number(el.getAttribute("data-ngd-pick"))); }); };
    root.__ngiHotShow = (i, manual) => {
      const hs = root.__ngiHotHeroes || []; const wrap = root.querySelector("[data-hot-hero]"); if (!hs.length || !wrap) return;
      const n = ((i % hs.length) + hs.length) % hs.length; root.dataset.ngiHotSpot = String(n);
      wrap.innerHTML = hs[n]; window.NEXUS_I18N?.apply?.(wrap);
      root.querySelectorAll(".ngd-cloud-word").forEach((w) => w.classList.toggle("is-active", Number(w.dataset.hotSpot) === n));
      root.__ngiHotMark();
      if (manual) root.__ngiHotPausedUntil = Date.now() + 20000;
    };
    if (!root.__ngiHotTimer) {
      root.__ngiHotTimer = setInterval(() => {
        const hs = root.__ngiHotHeroes || []; if (hs.length < 2 || document.hidden) return;
        if (!root.querySelector('[data-ngi-pane="hot"]:not([hidden]) [data-hot-hero]')) return;
        if (Date.now() < (root.__ngiHotPausedUntil || 0) || root.querySelector(".ngd-hero-wrap:hover")) return;
        root.__ngiHotShow((Number(root.dataset.ngiHotSpot || 0) + 1) % Math.max(1, Number(root.__ngiHotAutoN || hs.length)), false);
      }, 6500);
      root.addEventListener("change", (event) => { if (event.target?.matches?.("[data-ngd-pick]")) setTimeout(() => root.__ngiHotMark?.(), 0); });
    }
          root.__ngiHotQuery = async () => {
        const pend = root.__ngiHotPend || {};
        if ("n" in pend) root.dataset.ngiHotN = pend.n;
        if ("c" in pend) root.dataset.ngiHotC = pend.c;
        if ("h" in pend) root.dataset.ngiHotH = pend.h;
        root.__ngiHotPend = null;
        root.__ngiHotQueriedAt = new Date();
        root.__ngiHotRender?.();
        const c = String(root.dataset.ngiHotC || "").toUpperCase();
        if (c && c !== "GLOBAL" && typeof root.__nexusFetchRegion === "function") {
          const seq = (root.__ngiHotSeq = (root.__ngiHotSeq || 0) + 1);
          const btn = root.querySelector("[data-hot-run]"); if (btn) btn.disabled = true;
          try {
            const payload = await root.__nexusFetchRegion(c);
            const rows = (Array.isArray(payload?.trends) ? payload.trends : []).filter((t) => String(t?.region || t?.country_code || "").toUpperCase() === c);
            if (seq === root.__ngiHotSeq) { (root.__ngiHotExtraRows instanceof Map ? root.__ngiHotExtraRows : (root.__ngiHotExtraRows = new Map())).set(c, rows); }
          } catch (_) {}
          if (btn) btn.disabled = false;
        }
        try { root.__nexusRefreshIntelligence?.(); } catch (_) {}
      };
      root.__ngiHotRender = () => { const pane = root.querySelector('[data-ngi-pane="hot"]'); if (!pane) return; root.__ngiHotPend = null; pane.innerHTML = hotMarkup(); window.NEXUS_I18N?.apply?.(pane); };
    const ngiPaneAttrs = (key) => `data-ngi-pane="${key}"${activeNgTab === key ? "" : " hidden"}`;
    const ngiTabAttrs = (key) => `data-ngi-tab="${key}" aria-selected="${activeNgTab === key ? "true" : "false"}" class="ngi-subtab${activeNgTab === key ? " is-active" : ""}"`;
    const ngiMoreOpen = window.__ngiMoreTabs === true;
    root.innerHTML = `
      <section class="ngi-shell" aria-label="글로벌 트렌드 인텔리전스 대시보드" data-ngi-active-tab="${activeNgTab}">
        ${designHeaderMarkup}
        ${kpiMarkup}
        <!-- Tabs sit above every pane (map included) so switching never moves them. -->
        <nav class="ngi-subtabs${ngiMoreOpen ? " is-more-open" : ""}" role="tablist" aria-label="${esc(tr("01 발견 보기 전환"))}" data-ngi-subtabs>
          <button type="button" role="tab" ${ngiTabAttrs("map")}>${esc(tr("지도 보기"))}</button>
          <button type="button" role="tab" ${ngiTabAttrs("sim")}>${esc(tr("시뮬레이션"))}</button>
          <button type="button" role="tab" ${ngiTabAttrs("hot")}>${esc(tr("화제"))}</button>
          <button type="button" role="tab" ${ngiTabAttrs("dash")}>${esc(tr("수집 대시보드"))}</button>
          <button type="button" role="tab" ${ngiTabAttrs("feed")}>${esc(tr("전체 목록"))} <b>${number(trends.length)}</b></button>
          <button type="button" role="tab" ${ngiTabAttrs("trending")}>${esc(tr("수익 기회"))} <b>${number(trendingRows.length)}</b></button>
          <button type="button" role="tab" ${ngiTabAttrs("ops")}>${esc(tr("작업·활동"))}</button>
          <button type="button" class="ngi-subtab ngi-subtab-more" data-ngi-more aria-expanded="${ngiMoreOpen ? "true" : "false"}">${esc(tr("더 보기"))}</button>
        </nav>
        <div class="ngi-pane ngi-pane-hot" ${ngiPaneAttrs("hot")}>${hotMarkup()}</div>
        <div class="ngi-command" ${ngiPaneAttrs("map")}>
          <div class="ngi-map-intelligence">${mapMarkupWithPipeline}</div>
        </div>
        <div class="ngi-pane ngi-pane-sim" ${ngiPaneAttrs("sim")}></div>
        <div class="ngi-pane ngi-pane-dash" ${ngiPaneAttrs("dash")}>${dashboardMarkup}</div>
        <div class="ngi-pane ngi-pane-feed" ${ngiPaneAttrs("feed")}>${collectedFeedMarkup}</div>
        <div class="ngi-pane ngi-trend-pane" ${ngiPaneAttrs("trending")}>
          ${trendingMarkup}
          ${quickActionMarkup}
        </div>
        <div class="ngi-ops-row">
          <div class="ngi-ops-pane" ${ngiPaneAttrs("ops")}>
            ${pipelineMarkup}
            ${activityMarkup}
          </div>
        </div>
        <details class="ngi-intel-drawer" data-intel-drawer>
          <summary class="ngi-intel-summary" data-intel-toggle>
            <span class="ngi-intel-summary-main"><span class="ngi-kicker">${esc(tr("인텔리전스 상세 분석"))}</span><strong>${esc(tr("인텔리전스 상세 분석 펼치기"))}</strong></span>
            <span class="ngi-intel-summary-meta">${detailSummaryMeta}</span>
            <span class="ngi-intel-chevron" aria-hidden="true">⌄</span>
          </summary>
          <div class="ngi-drawer-body">
            <div class="ngi-intel-group" data-intel-group="keywords" aria-label="${esc(tr("키워드·언어 분석"))}">
              <h4 class="ngi-intel-group-title"><span aria-hidden="true">1</span>${esc(tr("키워드·언어 분석"))}</h4>
              ${wordAnalyticsMarkup}
              ${crossMarketMarkup}${crossLanguageMarkup}${identityCandidateMarkup}
            </div>
            <div class="ngi-intel-group" data-intel-group="markets" aria-label="${esc(tr("시장·소스 관측"))}">
              <h4 class="ngi-intel-group-title"><span aria-hidden="true">2</span>${esc(tr("시장·소스 관측"))}</h4>
              ${trendPropagationPanel}${intelligencePanels}${sourceHealthPanel}
            </div>
            <div class="ngi-intel-group" data-intel-group="signals" aria-label="${esc(tr("카테고리·신호 목록"))}">
              <h4 class="ngi-intel-group-title"><span aria-hidden="true">3</span>${esc(tr("카테고리·신호 목록"))}</h4>
              ${categorySection}
              ${trendListSection}
            </div>
            <div class="ngi-intel-group" data-intel-group="trend-monitoring" aria-label="${esc(tr("확산 추이·관측 이력"))}">
              <h4 class="ngi-intel-group-title"><span aria-hidden="true">4</span>${esc(tr("확산 추이·관측 이력"))}</h4>
              <div class="ngi-intel-replay">${replayMarkup}</div>
              <div class="ngi-command-row">
              <section class="ngi-section ngi-timeline" aria-label="${esc(tr("날짜별 전체 시장 관측 건수"))}" data-i18n-aria-label="날짜별 전체 시장 관측 건수">
                <div class="ngi-section-head"><div><span class="ngi-kicker" data-i18n="글로벌 신호 변화">${esc(tr("글로벌 신호 변화"))} · ${esc(tr("글로벌 관측 추이"))}</span><h3 data-i18n="트렌드 확산 추이">${esc(tr("트렌드 확산 추이"))}</h3><p class="ngi-disclaimer" data-i18n="실제 저장된 시장별 관측 건수의 합계이며, 조회수나 인기도 점수가 아닙니다.">${esc(tr("실제 저장된 시장별 관측 건수의 합계이며, 조회수나 인기도 점수가 아닙니다."))}</p></div>
                  <span>${timeline.length ? `${number(timeline.length)}${esc(tr("일 관측 이력"))}` : esc(tr("이력 대기 중"))}</span></div>
                ${trendChartMarkup}
              </section>
                ${keywordTrendMarkup}
              </div>
            </div>
          </div>
        </details>
      </section>`;
    if (root.dataset.kpiDetail) root.__nexusKpiReopen?.();
    root.querySelector("[data-ngi-more]")?.addEventListener("click", (event) => {
      const open = window.__ngiMoreTabs !== true;
      window.__ngiMoreTabs = open;
      const nav = event.currentTarget.closest("[data-ngi-subtabs]");
      nav?.classList.toggle("is-more-open", open);
      event.currentTarget.setAttribute("aria-expanded", open ? "true" : "false");
    });
    root.__nexusSetTab = (tab) => {
      const next = ngiTabKeys.includes(String(tab || "")) ? String(tab) : "map";
      root.dataset.ngiTab = next;
      const shell = root.querySelector(".ngi-shell");
      if (shell) shell.dataset.ngiActiveTab = next;
      root.querySelectorAll("[data-ngi-tab]").forEach((button) => {
        const on = button.dataset.ngiTab === next;
        button.classList.toggle("is-active", on);
        button.setAttribute("aria-selected", String(on));
      });
      root.querySelectorAll("[data-ngi-pane]").forEach((pane) => { pane.hidden = pane.dataset.ngiPane !== next; });
      /* No scrollIntoView here: jumping to the pane made a tab click land the
         page somewhere else ("수익 기회 클릭하면 포커스가 이상해"). The click
         handler keeps the tab bar where the user clicked it instead. */
      return next;
    };

    /* Multi-select → one studio hand-off. Every trend checkbox in the dashboard
       (Trending Opportunities and the selected-market rows) feeds one batch action;
       the queue write itself happens in the workspace, next to the studio form. */
    const syncTrendBatch = () => {
      /* The same trend can be ticked in Top10 and in the full list: count it once. */
      const seenPicks = new Set();
      const checked = [...root.querySelectorAll("[data-trend-select]")].filter((input) => {
        if (!input.checked || !input.dataset.trendTopic) return false;
        const pickKey = `${input.dataset.trendTopic}|${input.dataset.trendRegion || ""}`;
        if (seenPicks.has(pickKey)) return false;
        seenPicks.add(pickKey);
        return true;
      });
      root.querySelectorAll("[data-trend-batch]").forEach((button) => {
        button.hidden = checked.length === 0;
        const count = button.querySelector("b");
        if (count) count.textContent = String(checked.length);
        button.setAttribute("aria-label", `${tr("선택한")} ${checked.length}${tr("건 스튜디오 제작")}`);
      });
      return checked;
    };
    const queueSelectedTrends = () => {
      const items = syncTrendBatch().map((input) => ({
        topic: input.dataset.trendTopic || "",
        platform: input.dataset.trendPlatform || "",
        region: input.dataset.trendRegion || "",
        category: input.dataset.trendCategory || "",
        sourceName: input.dataset.trendSource || "",
        sourceUrl: input.dataset.trendUrl || "",
        format: input.dataset.trendFormat || ""
      })).filter((item) => item.topic);
      if (!items.length) return;
      root.dispatchEvent(new CustomEvent("nexus:studio-queue", { bubbles: true, detail: { items } }));
    };
    if (!root.dataset.ngiTrendBatchBound) {
      root.dataset.ngiTrendBatchBound = "true";
      root.addEventListener("change", (event) => {
        if (event.target instanceof Element && event.target.matches("[data-trend-select]")) syncTrendBatch();
      });
      root.addEventListener("click", (event) => {
        const batch = event.target instanceof Element ? event.target.closest("[data-trend-batch]") : null;
        if (!batch) return;
        event.preventDefault();
        queueSelectedTrends();
      });
    }
    syncTrendBatch();

    /* Spread evidence panel (click on a moving arc or a hub dot). It reports only what
       the observation record carries: the full trend title, the SNS platform, the
       origin→destination path, the measured signal evidence, and the one-click studio
       hand-off that carries topic, platform, target market and the evidence line. */
    function showSpreadFocus(trend, route = {}) {
      const panel = root.querySelector("[data-spread-focus]");
      if (!panel || !trend) return null;
      const platform = classifyTrendPlatform(trend);
      const { ko, original, translated } = koreanTrendTitle(trend);
      const koreanFirst = activeLocale() === "ko" && translated;
      const velocity = trend.velocity_pct === null || trend.velocity_pct === undefined || trend.velocity_pct === "" ? Number.NaN : Number(trend.velocity_pct);
      const fromCode = String(route.from || trend.country_code || "").toUpperCase();
      const purpose = channelPurposeOf(trend);
      const toCode = String(route.to || "").toUpperCase();
      const originLabel = fromCode ? `${flagEmoji(fromCode)} ${marketNameOf(fromCode)}` : tr("발원 시장 미확인");
      const targetLabel = toCode ? `${flagEmoji(toCode)} ${marketNameOf(toCode)}` : "";
      const shared = crossMarket.find((item) => normalizeTopic(item.topic) === normalizeTopic(trend.topic));
      const marketsObserved = shared ? Number(shared.market_count) || 0 : 1;
      const evidenceBits = [
        Number.isFinite(Number(trend.source_score)) ? `${tr("출처 점수")} ${number(trend.source_score)}` : "",
        Number.isFinite(Number(trend.source_rank)) ? `${tr("출처 순위")} ${number(trend.source_rank)}` : "",
        Number.isFinite(velocity) ? `${tr("실측 변화율")} ${pct(velocity)}` : tr("실측 시계열 API 미연동 · 상승률 미표시"),
        marketsObserved >= 2 ? `${marketsObserved}${tr("개국 동시 포착")}` : "",
        (trend.source_name || trend.source) ? `${trend.source_name || trend.source}` : ""
      ].filter(Boolean);
      const summary = `${platform.id === "search" ? tr("검색·뉴스") : platform.label} ${tr("신호")} · ${countLabel(marketsObserved, "개 시장 관측")}${Number.isFinite(velocity) ? ` · ${pct(velocity)}` : ""}`;
      const evidenceText = `${originLabel}${targetLabel ? ` → ${targetLabel}` : ""} · ${platform.label} · ${evidenceBits.join(" · ")}`;
      const spreadTitleSourceAttr = original && activeLocale() === "ko" ? ` data-ko-source="${esc(translationKey(original))}" data-ko-mode="line"` : "";
      panel.innerHTML = `<div class="ngi-spread-head"><span class="ngi-kicker">${esc(tr("확산 중인 트렌드"))}</span><span class="ngi-live"><i aria-hidden="true"></i>${esc(tr("실시간 신호"))}</span></div>
        <div class="ngi-spread-title">${koreanFirst ? `<strong>${esc(ko)}</strong><em lang="en">${esc(original)}</em>` : `<strong title="${esc(original)}"${spreadTitleSourceAttr}>${esc(original)}</strong>`}</div>
        <div class="ngi-spread-badges"><span class="ngi-platform-badge" style="--platform-color:${platform.color}"><i aria-hidden="true"></i>${esc(platform.label)}</span>${channelBadgeMarkup(trend)}<span class="ngi-spread-category">${esc(shortsInterestCategoryLabel(trend.content_category || "unclassified"))}</span>${Number.isFinite(velocity) ? `<b class="${velocity >= 0 ? "is-up" : "is-down"}">${velocity >= 0 ? "▲" : "▼"} ${Math.abs(velocity).toFixed(1)}%</b>` : ""}</div>
        <div class="ngi-spread-route"><span>${esc(tr("발원"))}</span><strong>${esc(originLabel)}</strong>${targetLabel ? `<i aria-hidden="true">→</i><span>${esc(tr("확산"))}</span><strong>${esc(targetLabel)}</strong>` : `<i aria-hidden="true">→</i><span>${esc(tr("확산 대상"))}</span><strong>${esc(tr("다중 시장"))}</strong>`}</div>
        <ul class="ngi-spread-evidence">${evidenceBits.map((bit) => `<li>${esc(bit)}</li>`).join("")}</ul>
        <p class="ngi-spread-summary">${esc(summary)}</p>
        <button type="button" class="ngi-spread-studio" data-studio-draft="${esc(trend.topic || "")}" data-studio-platform="${esc(platform.label)}" data-studio-region="${esc(fromCode)}" data-studio-category="${esc(trend.content_category || trend.revenue_category || trend.category || "")}" data-studio-source="${esc(trend.source_name || trend.source || "")}" data-studio-url="${esc(trend.source_url || "")}" data-studio-format="${esc(studioFormatOf(trend))}" data-studio-evidence="${esc(evidenceText)}">${esc(tr("이 트렌드로 스튜디오 제작"))} →</button>
        <p class="ngi-rail-note">${esc(tr("확산 선·허브·국가를 누르면 이 패널에 해당 트렌드의 근거가 표시됩니다."))}</p>`;
      panel.hidden = false;
      applyTitleTranslations(panel);
      window.NEXUS_I18N?.apply(panel);
      // A title that is not translated yet is requested right away so the card
      // shows its Korean reading without waiting for the background queue.
      if (!koreanFirst) ensureTitleTranslation(root, trend);
      panel.scrollIntoView?.({ block: "nearest" });
      return trend;
    }
    /* One entry point for every map clue (arc line, origin/destination hub, country
       callout): resolve the observed trend behind the clue and open its evidence. */
    const focusTrendFromClue = (hit) => {
      const from = String(hit?.from || hit?.code || "").toUpperCase();
      const to = String(hit?.to || "").toUpperCase();
      const topicKey = normalizeTopic(hit?.topic);
      const inMarkets = (trend) => [from, to].filter(Boolean).includes(String(trend.country_code || trend.region || "").toUpperCase());
      const byTopic = trends.find((trend) => topicKey && normalizeTopic(trend.topic) === topicKey && inMarkets(trend));
      const byMarket = trends.filter(inMarkets).slice().sort((a, b) => (Number(b.velocity_pct) || 0) - (Number(a.velocity_pct) || 0))[0];
      return byTopic || byMarket || null;
    };
    const handleClue = (hit) => {
      const trend = focusTrendFromClue(hit);
      const clueCode = String(hit?.from || hit?.code || "").toUpperCase();
      /* A hub tap is also a country selection: KR and other small markets are mostly
         reached through their neon hub dot, so the right panel must open that market
         as well as surface the tapped trend evidence. */
      if (hit?.kind === "hub" && clueCode) {
        onRegionSelect?.(clueCode);
        if (trend) showSpreadFocus(trend, { from: clueCode, to: "" });
        return;
      }
      if (!trend) {
        if (clueCode) onRegionSelect?.(clueCode);
        return;
      }
      /* The right-hand spread panel is the answer for a map clue. Selecting a trend card
         also files a trend-approval request; a map click must not create one, so the
         clue path stops at the evidence panel and its explicit studio hand-off. */
      showSpreadFocus(trend, { from: String(hit?.from || hit?.code || "").toUpperCase(), to: String(hit?.to || "").toUpperCase() });
    };

    const dotCanvas = root.querySelector("[data-dot-map]");
    if (dotCanvas && window.NEXUS_COMMAND_MAP?.mountCanvas) {
      const commandMap = window.NEXUS_COMMAND_MAP;
      // Interior anchors (not bounding-box centres) so a selected country without a
      // configured market still glows on its own land.
      const centers = typeof commandMap.countryAnchors === "function"
        ? commandMap.countryAnchors(NEXUS_WORLD_COUNTRIES)
        : commandMap.countryCenters(NEXUS_WORLD_COUNTRIES);
      const statusByCode = {};
      mapPoints.forEach((point) => { statusByCode[String(point.code).toUpperCase()] = point.status; });
      if (selectedRegion) statusByCode[selectedRegion] = "selected";
      commandMap.mountCanvas(dotCanvas, {
        countries: NEXUS_WORLD_COUNTRIES,
        points: mapPoints,
        extraPoints: centers,
        crossMarket,
        trends,
        selectedRegion: selectedRegion || "",
        statusByCode,
        platformByTopic: dominantPlatformByTopic(trends),
      activeTopic: activeTopicKey,
        activeTopic: activeTopicKey,
        arcs: commandMap.buildArcs({ points: mapPoints, crossMarket, trends, selectedRegion: selectedRegion || "", extraPoints: centers, platformByTopic: dominantPlatformByTopic(trends) }),
        onHit: handleClue,
        nameOf: (code) => localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === code)) || code,
        tr
      });
      /* 평면 / 지구본: the globe reuses the same points, arcs and selection. A country
         picked on the globe goes through the same click path as the flat map. */
      const globeCanvas = root.querySelector("[data-globe-map]");
      if (globeCanvas && typeof commandMap.mountGlobe === "function") {
        commandMap.mountGlobe(globeCanvas, {
          countries: NEXUS_WORLD_COUNTRIES,
          points: mapPoints,
          extraPoints: centers,
          crossMarket,
          trends,
          platformByTopic: dominantPlatformByTopic(trends),
          selectedRegion: selectedRegion || "",
          activeTopic: activeTopicKey,
          arcs: commandMap.buildArcs({ points: mapPoints, crossMarket, trends, selectedRegion: selectedRegion || "", extraPoints: centers, platformByTopic: dominantPlatformByTopic(trends) }),
          onHit: handleClue,
          onSelect: (code) => {
            const key = String(code || "").toUpperCase();
            if (!key) return;
            const target = [...root.querySelectorAll(".ngi-world-map [data-map-country]")].find((node) => String(node.dataset.mapCountry || "").toUpperCase() === key);
            target?.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
          },
          nameOf: (code) => localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === code)) || code,
          onAutoRotateChange: (on) => syncGlobeAutoRotateButton(root, on),
          tr
        });
      }
      applyMapProjection(root);
    }

    // Non-blocking: any title the server could not translate is fetched now and
    // written into the cards, chips and pills as it arrives. The selected market's
    // own titles go to the front of the queue so its panel translates immediately.
    const selectedMarketPriorityTitles = selectedRegion
      ? [...new Set([...selectedMarketFreshTrends, ...selectedMarketTrends].map((trend) => String(trend?.topic || trend?.title || "").trim()).filter(Boolean))]
      : [];
    requestTitleTranslations(mapRoot || root, data, { priorityTitles: selectedMarketPriorityTitles, priority: Boolean(selectedRegion) });
    // Measured overlay layout: pills and cards never land on a pin or on each other.
    /* The first frame can be measured before webfonts and the flex/grid rows settle
       (the wide-screen rail and the map frame resize each other), so run again on
       the next frames, when fonts are ready, and whenever the map stage resizes. */
    if (typeof window !== "undefined") {
      const runOverlayLayout = () => layoutMapOverlays(root);
      window.requestAnimationFrame(runOverlayLayout);
      window.setTimeout(runOverlayLayout, 120);
      window.setTimeout(runOverlayLayout, 420);
      try { document.fonts?.ready?.then(runOverlayLayout); } catch (_) {}
      if (!root.__nexusMapLayoutBound) {
        root.__nexusMapLayoutBound = true;
        window.addEventListener("resize", () => {
          window.clearTimeout(root.__nexusMapLayoutTimer);
          root.__nexusMapLayoutTimer = window.setTimeout(runOverlayLayout, 120);
        });
      }
      try {
        if (typeof ResizeObserver !== "undefined") {
          const stage = root.querySelector(".ngi-map-stage");
          if (stage) {
            if (root.__nexusMapResizeObserver) root.__nexusMapResizeObserver.disconnect();
            root.__nexusMapResizeObserver = new ResizeObserver(() => {
              window.clearTimeout(root.__nexusMapLayoutTimer);
              root.__nexusMapLayoutTimer = window.setTimeout(runOverlayLayout, 80);
            });
            root.__nexusMapResizeObserver.observe(stage);
          }
        }
      } catch (_) {}
    }

    root.querySelectorAll("[data-map-word]").forEach((button) => {
      button.addEventListener("click", () => {
        const dashboard = button.closest(".ngi-shell") || root;
        const term = String(button.dataset.mapWord || "");
        const wordSourceTrends = selectedRegion ? selectedMarketFreshTrends : freshTrends;
        const related = wordSourceTrends.filter((trend) => tokenizeTrendTopic(trend.topic).includes(term));
        const relatedCodes = related.map((trend) => String(trend.country_code || trend.region || "").trim().toUpperCase());
        // Fall back to the markets the chip itself was built from (data-word-market-codes)
        // when the fresh-signal filter finds no rows, so the map still shows where it came from.
        const chipCodes = String(button.dataset.wordMarketCodes || "").split(",").map((code) => code.trim().toUpperCase());
        const marketCodes = [...new Set((relatedCodes.length ? relatedCodes : chipCodes).filter(Boolean))];
        // Every click must visibly respond on the map itself: matching markets are
        // ringed, the rest dim, and a result line (or "결과 없음") appears over the map.
        // A second click on the same word clears the highlight.
        const mapStage = dashboard.querySelector(".ngi-map-stage");
        const clearWordFocus = () => {
          delete dashboard.dataset.wordFocus;
          dashboard.querySelectorAll(".ngi-map-point.is-word-match, .ngi-map-point.is-word-dim").forEach((point) => point.classList.remove("is-word-match", "is-word-dim"));
          dashboard.querySelectorAll("[data-word-result]").forEach((node) => node.remove());
          dashboard.querySelectorAll("[data-map-word]").forEach((node) => { node.classList.remove("is-selected"); node.setAttribute("aria-pressed", "false"); });
        };
        if (dashboard.dataset.wordFocus === term) { clearWordFocus(); return; }
        dashboard.dataset.wordFocus = term;
        dashboard.querySelectorAll(".ngi-map-point[data-map-country]").forEach((point) => {
          const hit = marketCodes.includes(String(point.dataset.mapCountry || "").toUpperCase());
          point.classList.toggle("is-word-match", hit);
          point.classList.toggle("is-word-dim", !hit && marketCodes.length > 0);
        });
        if (mapStage) {
          let result = mapStage.querySelector("[data-word-result]");
          if (!result) { result = document.createElement("div"); result.className = "ngi-word-result"; result.dataset.wordResult = ""; result.setAttribute("role", "status"); result.setAttribute("aria-live", "polite"); mapStage.appendChild(result); }
          const names = marketCodes.map((code) => localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === code)) || code);
          result.classList.toggle("is-empty", !marketCodes.length);
          result.innerHTML = `<strong>#${esc(term)}</strong><span>${marketCodes.length ? `${related.length ? esc(countLabel(related.length, "개 관측")) + " · " : ""}${esc(countLabel(marketCodes.length, "개 국가"))}: ${names.slice(0, 6).map(esc).join(" · ")}${names.length > 6 ? " …" : ""}` : esc(tr("결과 없음 · 이 단어가 나온 최신 관측이 없습니다"))}</span><button type="button" class="ngi-word-result-close" aria-label="${esc(tr("닫기"))}">✕</button>`;
          result.querySelector(".ngi-word-result-close")?.addEventListener("click", (event) => { event.stopPropagation(); clearWordFocus(); });
        }
        dashboard.querySelectorAll("[data-map-word]").forEach((node) => { const selected = node === button; node.classList.toggle("is-selected", selected); node.setAttribute("aria-pressed", String(selected)); });
        const wordInsight = dashboard.querySelector("[data-word-insight]");
        if (wordInsight) {
          const marketNames = marketCodes.map((code) => localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === code)) || code);
          const titles = [...new Set(related.map((trend) => String(trend.topic || "").trim()).filter(Boolean))].slice(0, 3);
          wordInsight.innerHTML = `<strong>${esc(term)}</strong><span>${countLabel(related.length, "개 관측")} · ${countLabel(marketCodes.length, "개 국가")}</span><small>${marketNames.map(esc).join(" · ") || esc(tr("국가 정보 미제공"))}</small><p>${titles.map(esc).join(" / ") || esc(tr("연관 트렌드 정보가 없습니다."))}</p>`;
          window.NEXUS_I18N?.apply(wordInsight);
        }
        // A word-cloud selection must surface its underlying evidence in the intelligence
        // detail panel, not stop at a decorative count summary.
        if (related.length) showPropagation(related[0]);
        else {
          const panel = dashboard.querySelector("[data-propagation-panel]");
          if (panel) panel.innerHTML = `<div class="ngi-section-head"><div><span class="ngi-kicker">${esc(tr("선택 단어"))}</span><h3>${esc(term)}</h3></div></div><div class="ngi-propagation-empty">${esc(tr("이 단어와 연결된 개별 관측 신호가 없습니다."))}</div>`;
        }
      });
    });
    const countryFilter = root.querySelector('[data-filter="country"]');
    const categoryFilter = root.querySelector('[data-filter="category"]');
    const interestFilter = root.querySelector('[data-filter="interest"]');
    const shortsFilter = root.querySelector('[data-filter="shorts"]');
    const filterSummary = root.querySelector(".ngi-filter-summary");
    const resetFilters = root.querySelector("[data-reset]");
    const filterEmpty = root.querySelector(".ngi-filter-empty");
    const outlierSort = root.querySelector('[data-sort="outlier"]');
    const noTopicFilter = root.querySelector('[data-filter="no-topic"]');
    const freshnessFilter = root.querySelector('[data-filter="freshness"]');
    const minViewsFilter = root.querySelector('[data-filter="min-views"]');
    const trendStatsStrip = root.querySelector("[data-filter-stats]");
    const rateNumber = (value) => new Intl.NumberFormat(activeLocale(), { maximumFractionDigits: 1 }).format(Number(value));
    const paintTrendStats = (visibleItems) => {
      if (!trendStatsStrip) return;
      const summary = summarizeTrendMetrics(visibleItems);
      const outlierText = summary.averageOutlier === null ? "—" : `${summary.averageOutlier.toFixed(1)}x`;
      const velocityText = summary.maxVelocity === null ? "—" : `${rateNumber(Math.round(summary.maxVelocity))} views/hr`;
      trendStatsStrip.dataset.visible = String(summary.visible);
      trendStatsStrip.dataset.total = String(trends.length);
      trendStatsStrip.innerHTML = `<span data-stat="visible" data-visible="${summary.visible}" data-total="${trends.length}">${esc(tr("표시"))} <b>${number(summary.visible)}</b> / ${esc(tr("전체"))} <b>${number(trends.length)}</b>${esc(tr("건"))}</span>`
        + `<span data-stat="freshness" data-value="${summary.within24h}">${esc(tr("24h 이내"))} <b>${number(summary.within24h)}</b>${esc(tr("건"))}</span>`
        + `<span data-stat="outlier" data-value="${summary.averageOutlier === null ? "" : summary.averageOutlier.toFixed(2)}">${esc(tr("평균 Outlier"))} <b>${esc(outlierText)}</b></span>`
        + `<span data-stat="velocity" data-value="${summary.maxVelocity === null ? "" : Math.round(summary.maxVelocity * 100) / 100}">${esc(tr("최고 속도"))} <b>${esc(velocityText)}</b></span>`;
    };
    const applySort = () => {
      // Ineligible or unmeasured signals keep their original order after scored ones.
      const score = (card) => {
        const item = trends[Number(card.dataset.index)];
        if (outlierSort.value === "outlier") return item.outlier_eligible === true ? Number(item.outlier_ratio) || 0 : -1;
        if (outlierSort.value === "velocity") {
          const velocity = trendViewsPerHour(item);
          return velocity === null ? -1 : velocity;
        }
        return -1;
      };
      [...root.querySelectorAll(".ngi-trend")]
        .sort((a, b) => score(b) - score(a) || Number(a.dataset.index) - Number(b.dataset.index))
        .forEach((card) => card.parentNode.insertBefore(card, filterEmpty));
    };
    const applyFilters = () => {
      const countries = multiSelected(countryFilter);
      const categories = multiSelected(categoryFilter);
      const interests = multiSelected(interestFilter);
      const shortsStatuses = multiSelected(shortsFilter);
      const noTopic = noTopicFilter.checked;
      const freshness = freshnessFilter ? freshnessFilter.value : "";
      const minViews = minViewsFilter ? minViewsFilter.value : "";
      const nowMs = Date.now();
      let visible = 0;
      const visibleItems = [];
      root.querySelectorAll(".ngi-trend").forEach((card) => {
        const item = trends[Number(card.dataset.index)];
        card.hidden = Boolean((countries.length && !countries.includes(item.country_code)) || (categories.length && !categories.includes(item.category))
          || (interests.length && !interests.includes(item.content_category || "unclassified"))
          || (shortsStatuses.length && !shortsStatuses.includes(item.shorts_recommendation_status || "review_required"))
          || (noTopic && item.is_auto_music_topic === true)
          || (freshness && !trendMatchesFreshness(item, freshness, nowMs))
          || (minViews && !trendMatchesMinViews(item, minViews)));
        if (!card.hidden) { visible += 1; visibleItems.push(item); }
      });
      filterSummary.textContent = `${countLabel(visible, "개 표시")} / ${tr("조회된")} ${number(trends.length)} ${tr("개")} · ${tr("전체 관측")} ${number(total)} ${tr("개")}`;
      paintTrendStats(visibleItems);
      resetFilters.hidden = !countries.length && !categories.length && !interests.length && !shortsStatuses.length && !noTopic && !freshness && !minViews && !outlierSort.value;
      filterEmpty.hidden = trends.length === 0 || visible > 0;
    };
    root.__nexusApplyTrendFilters = applyFilters;
    const onMultiFilterChange = (box) => () => { multiLabel(box); applyFilters(); };
    countryFilter.addEventListener("change", onMultiFilterChange(countryFilter));
    categoryFilter.addEventListener("change", onMultiFilterChange(categoryFilter));
    interestFilter.addEventListener("change", onMultiFilterChange(interestFilter));
    shortsFilter.addEventListener("change", onMultiFilterChange(shortsFilter));
    noTopicFilter.addEventListener("change", applyFilters);
    freshnessFilter?.addEventListener("change", applyFilters);
    minViewsFilter?.addEventListener("change", applyFilters);
    outlierSort.addEventListener("change", () => { applySort(); applyFilters(); });
    if (!root.dataset.ngiMultiFilterBound) {
      root.dataset.ngiMultiFilterBound = "true";
      root.addEventListener("click", (event) => {
        const action = event.target.closest?.("[data-multi-all], [data-multi-none]");
        if (!action) return;
        const box = action.closest(".ngi-multi");
        if (!box) return;
        event.preventDefault();
        multiSetAll(box, action.hasAttribute("data-multi-all"));
        root.__nexusApplyTrendFilters?.();
      });
    }
    resetFilters.addEventListener("click", () => {
      multiSetAll(countryFilter, true);
      multiSetAll(categoryFilter, true);
      multiSetAll(interestFilter, true);
      multiSetAll(shortsFilter, true);
      noTopicFilter.checked = false;
      if (freshnessFilter) freshnessFilter.value = "";
      if (minViewsFilter) minViewsFilter.value = "";
      outlierSort.value = "";
      applySort();
      applyFilters();
      onRegionSelect?.("");
    });
    applyFilters();
    if (!root.dataset.ngiDesignControlsBound) {
      root.dataset.ngiDesignControlsBound = "true";
      root.addEventListener("click", (event) => {
        const ngiTabButton = event.target.closest("button[data-ngi-tab]");
        if (ngiTabButton) {
          event.preventDefault();
          /* Keep the tab bar under the pointer: the map pane above it can
             appear/disappear, so shift the scroll by however far the bar moved. */
          const bar = ngiTabButton.closest(".ngi-subtabs");
          const before = bar ? bar.getBoundingClientRect().top : null;
          root.__nexusSetTab?.(String(ngiTabButton.dataset.ngiTab || "map"));
          if (bar && before !== null) {
            const delta = bar.getBoundingClientRect().top - before;
            if (Math.abs(delta) > 1) {
              let scroller = bar.parentElement;
              while (scroller && scroller !== document.body && !(scroller.scrollHeight > scroller.clientHeight + 2 && /(auto|scroll)/.test(getComputedStyle(scroller).overflowY))) scroller = scroller.parentElement;
              if (!scroller || scroller === document.body) scroller = document.scrollingElement || document.documentElement;
              scroller.scrollTop += delta;
            }
          }
          ngiTabButton.focus({ preventScroll: true });
          return;
        }
        /* The root itself carries data-kpi-detail while a panel is open, so a bare
           [data-kpi-detail] lookup matched the root for every click inside the
           panel and toggled it closed. Only the KPI card buttons may toggle. */
        const kpiChip = event.target.closest("button.ngi-kpi-card[data-kpi-detail]");
        if (kpiChip) {
          event.preventDefault();
          const curTab = root.querySelector(".ngi-shell")?.dataset.ngiActiveTab;
          if (curTab && curTab !== "map") { root.__nexusSetTab?.("map"); if (root.dataset.kpiDetail === String(kpiChip.dataset.kpiDetail || "")) { root.__nexusKpiReopen?.(); return; } }
          root.__nexusKpiToggle?.(String(kpiChip.dataset.kpiDetail || ""));
          return;
        }
        const spotBtn = event.target.closest("[data-hot-spot], [data-hot-step]");
        if (spotBtn) { const cur = Number(root.dataset.ngiHotSpot || 0); root.__ngiHotShow(spotBtn.hasAttribute("data-hot-spot") ? Number(spotBtn.getAttribute("data-hot-spot")) : cur + Number(spotBtn.getAttribute("data-hot-step")), true); return; }
        const evBtn = event.target.closest("[data-ngd-evid]");
        if (evBtn) { const det = evBtn.closest("li")?.querySelector(".ngd-evid-detail"); if (det) { det.hidden = !det.hidden; evBtn.setAttribute("aria-expanded", String(!det.hidden)); } return; }
        const runBtn = event.target.closest("[data-hot-run]");
        if (runBtn) { root.__ngiHotQuery?.(); return; }
        const moreBtn = event.target.closest("[data-hot-more]");
        if (moreBtn) { root.__ngiHotPend = { ...(root.__ngiHotPend || {}), c: String(moreBtn.getAttribute("data-hot-more") || "") }; root.__ngiHotQuery?.(); return; }
        const goBtn = event.target.closest("[data-hot-go]");
        if (goBtn) {
          const kind = goBtn.getAttribute("data-hot-go");
          if (kind === "map") {
            root.querySelector('[data-ngi-tab="map"]')?.click();
            const c = String(goBtn.getAttribute("data-cc") || "").toUpperCase();
            if (c && c !== "GLOBAL" && c !== "?") setTimeout(() => root.querySelector(`[data-map-country="${c}"]`)?.dispatchEvent(new MouseEvent("click", { bubbles: true })), 200);
          } else if (kind === "dash") {
            root.querySelector('[data-ngi-tab="dash"]')?.click();
            /* Like a "분석하기" deep link: fill the conditions and run the query right away. */
            const ymd = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
            const setField = (name, value) => { const el = root.querySelector(`[data-ngd-field="${name}"]`); if (el) el.value = value; };
            setField("q", goBtn.getAttribute("data-q") || "");
            setField("from", ymd(new Date(Date.now() - 6 * 86400000)));
            setField("to", ymd(new Date()));
            const cSel = root.querySelector('[data-ngd-field="country"]'); const wantC = String(goBtn.getAttribute("data-cc") || "").toUpperCase();
            if (cSel) cSel.value = [...cSel.options].some((o) => o.value === wantC) ? wantC : "";
            const localBox = root.querySelector("[data-ngd-local]"); if (localBox) localBox.checked = false;
            root.querySelector("[data-ngd-run]")?.click();
          }
          return;
        }
        const hotBtn = event.target.closest("[data-hot-n], [data-hot-c], [data-hot-h]");
        if (hotBtn && hotBtn.classList.contains("ngd-chip")) {
          /* chips only stage a choice; the 조회 button on the right applies it */
          const attr = hotBtn.hasAttribute("data-hot-n") ? "data-hot-n" : (hotBtn.hasAttribute("data-hot-h") ? "data-hot-h" : "data-hot-c");
          const pend = root.__ngiHotPend = root.__ngiHotPend || {};
          pend[attr.slice(9)] = String(hotBtn.getAttribute(attr) || "");
          hotBtn.parentElement.querySelectorAll(`[${attr}]`).forEach((b) => b.classList.toggle("is-on", b === hotBtn));
          root.querySelector("[data-hot-run]")?.classList.add("is-dirty");
          return;
        }
        if (hotBtn) {
          if (hotBtn.hasAttribute("data-hot-n")) root.dataset.ngiHotN = String(hotBtn.getAttribute("data-hot-n"));
          else if (hotBtn.hasAttribute("data-hot-h")) root.dataset.ngiHotH = String(hotBtn.getAttribute("data-hot-h"));
          else root.dataset.ngiHotC = String(hotBtn.getAttribute("data-hot-c") || "");
          root.__ngiHotRender?.();
          return;
        }
        if (event.target.closest("[data-kpi-close]")) {
          root.__nexusKpiClose?.();
          return;
        }
        const kpiSummaryCell = event.target.closest("[data-kpi-panel] .ngi-kpi-summary-grid > div");
        if (kpiSummaryCell) {
          /* Clicking a summary figure jumps to the breakdown below it. */
          const panelBody = kpiSummaryCell.closest(".ngi-kpi-panel-body");
          const section = panelBody?.querySelector(".ngi-kpi-section");
          panelBody?.querySelectorAll(".ngi-kpi-summary-grid > div.is-focus").forEach((cell) => cell.classList.remove("is-focus"));
          kpiSummaryCell.classList.add("is-focus");
          if (section) {
            section.scrollIntoView({ behavior: "smooth", block: "nearest" });
            section.classList.remove("is-flash");
            void section.offsetWidth;
            section.classList.add("is-flash");
          }
          return;
        }
        const kpiTrendingJump = event.target.closest("[data-kpi-trending-jump]");
        if (kpiTrendingJump) {
          const topic = String(kpiTrendingJump.dataset.kpiTrendingTopic || "");
          root.__nexusKpiClose?.();
          root.__nexusSetTab?.("trending");
          const trending = root.querySelector(".ngi-trending");
          trending?.scrollIntoView({ behavior: "smooth", block: "start" });
          if (topic) {
            const target = [...root.querySelectorAll(".ngi-trending-item")].find((node) => node.dataset.trendTopic === topic);
            if (target) {
              target.classList.add("is-kpi-flash");
              window.setTimeout(() => target.classList.remove("is-kpi-flash"), 2400);
            }
          }
          return;
        }
        const revenueChip = event.target.closest("[data-revenue-category]");
        if (revenueChip) {
          root.__nexusRevenueFilter?.({ category: String(revenueChip.dataset.revenueCategory || "") });
          return;
        }
        if (event.target.closest("[data-revenue-opportunity-toggle]")) {
          const next = root.dataset.ngiOpportunityOnly !== "true";
          root.__nexusRevenueFilter?.({ opportunityOnly: next });
          return;
        }
        if (event.target.closest("[data-revenue-news-toggle]")) {
          const next = root.dataset.ngiIncludeNews !== "true";
          root.__nexusRevenueFilter?.({ includeNews: next });
          return;
        }
        if (event.target.closest("[data-revenue-reset]")) {
          root.__nexusRevenueFilter?.({ category: "", opportunityOnly: false });
          return;
        }
        const collectedChip = event.target.closest("[data-collected-filter]");
        if (collectedChip && !collectedChip.disabled) {
          const current = String(root.dataset.ngiCollectedFilter || "");
          const wanted = String(collectedChip.getAttribute("data-collected-filter") || "");
          const next = wanted === current ? "" : wanted;
          root.dataset.ngiCollectedFilter = next;
          let shown = 0;
          root.querySelectorAll("[data-collected-row]").forEach((row) => {
            const ok = !next
              || (next.startsWith("source:") && row.getAttribute("data-collected-source") === next.slice(7))
              || (next.startsWith("cat:") && row.getAttribute("data-shorts-category") === next.slice(4));
            row.hidden = !ok;
            if (ok) shown += 1;
          });
          root.querySelectorAll("[data-collected-filter]").forEach((chip) => {
            const on = Boolean(next) && chip.getAttribute("data-collected-filter") === next;
            chip.classList.toggle("is-active", on);
            chip.setAttribute("aria-pressed", String(on));
          });
          const bar = root.querySelector("[data-collected-filterbar]");
          if (bar) bar.hidden = !next;
          const shownEl = root.querySelector("[data-collected-shown]");
          if (shownEl) shownEl.textContent = String(shown);
          return;
        }
        const collectedToggle = event.target.closest("[data-collected-toggle]");
        if (collectedToggle) {
          const body = root.querySelector("[data-collected-body]");
          const open = collectedToggle.getAttribute("aria-expanded") !== "true";
          root.dataset.ngiCollectedOpen = open ? "true" : "false";
          collectedToggle.setAttribute("aria-expanded", String(open));
          collectedToggle.classList.toggle("is-open", open);
          const chevron = collectedToggle.querySelector(".ngi-collected-chevron");
          if (chevron) chevron.textContent = open ? "⌃" : "⌄";
          if (body) body.hidden = !open;
          return;
        }
        const channelChip = event.target.closest(".ngi-channel-chip[data-channel-purpose]");
        if (channelChip) {
          root.__nexusChannelPurpose?.(String(channelChip.dataset.channelPurpose || ""));
          return;
        }
        const drillToggle = event.target.closest("[data-drill-toggle]");
        const drillRow = event.target.closest("[data-drill-row]");
        if (drillRow && (drillToggle || !event.target.closest("button, a, input, label, select, textarea"))) {
          const open = drillRow.dataset.drillOpen !== "true";
          const panel = drillRow.querySelector("[data-drill-panel]");
          const toggle = drillRow.querySelector("[data-drill-toggle]");
          drillRow.dataset.drillOpen = String(open);
          if (panel) panel.hidden = !open;
          if (toggle) {
            toggle.setAttribute("aria-expanded", String(open));
            const label = toggle.querySelector("[data-drill-toggle-label]");
            if (label) label.textContent = tr(open ? "접기" : "자세히");
            const chevron = toggle.querySelector(".ngi-drill-chevron");
            if (chevron) chevron.textContent = open ? "⌃" : "⌄";
          }
          const stateRoot = mapRoot || root;
          if (!(stateRoot.__nexusDrillOpen instanceof Set)) stateRoot.__nexusDrillOpen = new Set();
          const key = drillRow.dataset.drillRow || "";
          if (key) { if (open) stateRoot.__nexusDrillOpen.add(key); else stateRoot.__nexusDrillOpen.delete(key); }
          return;
        }
        const chip = event.target.closest("[data-topic-focus]");
        if (chip) { applyTopicFocus(root, chip.dataset.topicFocus || ""); return; }
        const studioDraft = event.target.closest("[data-studio-draft]");
        if (studioDraft) {
          /* One rule for every 스튜디오 제작 button: the card button and the batch
             button both save to the topic queue, add the request to the board with
             its format, and open the matching workbench (blog → block editor). */
          try {
            root.dispatchEvent(new CustomEvent("nexus:studio-queue", { bubbles: true, detail: {
              items: [{
                topic: studioDraft.dataset.studioDraft || "",
                platform: studioDraft.dataset.studioPlatform || "",
                region: studioDraft.dataset.studioRegion || "",
                category: studioDraft.dataset.studioCategory || "",
                sourceName: studioDraft.dataset.studioSource || "",
                sourceUrl: studioDraft.dataset.studioUrl || "",
                evidence: studioDraft.dataset.studioEvidence || "",
                format: studioDraft.dataset.studioFormat || ""
              }]
            } }));
          } catch (_) {}
          return;
        }
        const tab = event.target.closest("[data-detail-tab]");
        if (tab) {
          const detail = tab.closest("[data-map-detail]");
          const tabs = detail ? [...detail.querySelectorAll("[data-detail-tab]")] : [];
          const index = Math.max(0, tabs.indexOf(tab));
          tabs.forEach((node, position) => {
            node.classList.toggle("is-active", position === index);
            node.setAttribute("aria-selected", String(position === index));
          });
          detail?.querySelector("[data-detail-body]")?.style.setProperty("--ngi-detail-index", String(index));
          detail?.querySelectorAll("[data-detail-pane]").forEach((pane, position) => {
            pane.setAttribute("aria-hidden", String(position !== index));
          });
          return;
        }
        const marketSignalsBtn = event.target.closest("[data-market-signals-btn]");
        if (marketSignalsBtn) {
          const detail = marketSignalsBtn.closest("[data-map-detail]");
          if (detail) {
            const expanded = detail.dataset.marketSignalsExpanded !== "true";
            detail.dataset.marketSignalsExpanded = String(expanded);
            marketSignalsBtn.setAttribute("aria-expanded", String(expanded));
            detail.querySelectorAll("[data-market-row-overflow]").forEach((row) => { row.hidden = !expanded; });
            const countNode = detail.querySelector("[data-market-trends-count]");
            const total = Number(countNode?.dataset.marketTrendsTotal || 0);
            if (countNode && total) {
              countNode.textContent = countLabel(expanded ? total : Math.min(MARKET_TOP_LIMIT, total), "개 트렌드");
            }
            detail.classList.toggle("is-signals-expanded", expanded);
            if (expanded) detail.querySelector("[data-country-spread-list]")?.scrollIntoView?.({ block: "nearest" });
          }
          return;
        }
        if (event.target.closest("[data-intelligence-refresh]")) {
          // Keep the selected market: re-run the module's own fetch instead of a
          // full workspace reload, which would remount and drop the selection.
          if (typeof root.__nexusRefreshIntelligence === "function") root.__nexusRefreshIntelligence();
          else root.dispatchEvent(new CustomEvent("nexus:refresh-intelligence", { bubbles: true }));
          return;
        }
        const spread = event.target.closest("[data-spread-target]");
        if (spread) {
          const code = String(spread.dataset.spreadTarget || "").toUpperCase();
          if (code) { onRegionSelect?.(code); }
          return;
        }
        const projectionButton = event.target.closest("[data-map-projection]");
        if (projectionButton) {
          applyMapProjection(root, projectionButton.dataset.mapProjection === "globe" ? "globe" : "flat");
          return;
        }
        const autoRotateButton = event.target.closest("[data-globe-autorotate]");
        if (autoRotateButton) {
          const globeHandle = root.querySelector("[data-globe-map]")?.__nexusGlobeHandle;
          if (globeHandle && typeof globeHandle.toggleAutoRotate === "function") {
            const on = globeHandle.toggleAutoRotate();
            syncGlobeAutoRotateButton(root, on);
          }
          return;
        }
        const zoomButton = event.target.closest("[data-map-zoom]");
        if (zoomButton) {
          const handle = mapProjection() === "globe"
            ? root.querySelector("[data-globe-map]")?.__nexusGlobeHandle
            : root.querySelector("[data-dot-map]")?.__nexusMapHandle;
          const action = zoomButton.dataset.mapZoom;
          if (action === "in") handle?.zoomIn?.();
          else if (action === "out") handle?.zoomOut?.();
          else handle?.zoomReset?.();
          zoomButton.blur?.();
          return;
        }
        const mapSizeToggle = event.target.closest("[data-map-expand], [data-map-collapse]");
        if (mapSizeToggle) {
          const alreadyExpanded = Boolean(root.querySelector(".ngi-market-map.is-map-expanded"));
          setMapExpanded(mapSizeToggle.hasAttribute("data-map-collapse") ? false : !alreadyExpanded);
          return;
        }
        const pipelineToggle = event.target.closest("[data-pipeline-toggle]");
        if (pipelineToggle) {
          const overview = pipelineToggle.closest("[data-pipeline-overview]");
          const body = overview?.querySelector("[data-pipeline-body]");
          const open = pipelineToggle.getAttribute("aria-expanded") !== "true";
          pipelineToggle.setAttribute("aria-expanded", String(open));
          overview?.classList.toggle("is-open", open);
          if (body) body.hidden = !open;
          const chevron = pipelineToggle.querySelector(".ngi-pipeline-chevron");
          if (chevron) chevron.textContent = open ? "⌃" : "⌄";
          root.__nexusPipelineOpen = open;
          return;
        }
        const topMarketsToggle = event.target.closest("[data-top-markets-toggle]");
        if (topMarketsToggle) {
          const open = topMarketsToggle.getAttribute("aria-expanded") !== "true";
          root.__nexusTopMarketsExpanded = open;
          const section = topMarketsToggle.closest(".ngi-top-markets");
          section?.querySelectorAll("[data-top-market-extra]").forEach((row) => { row.hidden = !open; });
          topMarketsToggle.setAttribute("aria-expanded", String(open));
          const label = topMarketsToggle.querySelector("[data-top-markets-toggle-label]");
          if (label) label.textContent = tr(open ? "Top 5만 보기" : "Top 10 전체 펼치기");
          const chevron = topMarketsToggle.querySelector(".ngi-top-markets-chevron");
          if (chevron) chevron.textContent = open ? "⌃" : "⌄";
          return;
        }
        if (event.target.closest("[data-market-back]")) {
          onRegionSelect?.("");
          return;
        }
        const focus = event.target.closest("[data-detail-focus]");
        if (focus && !focus.disabled) {
          const code = String(focus.dataset.detailFocus || "").trim().toUpperCase();
          if (!code) return;
          const marker = root.querySelector(`.ngi-map-point[data-map-country="${code}"]`);
          /* The dots are SVG <g> nodes: SVGElement has no click(), so dispatch a real event. */
          if (marker) { marker.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true })); return; }
          /* No hub dot (country outside the configured markets): focus its outline — center the
             flat map on the country anchor, or turn the globe to it, and bring the map into view. */
          const shape = root.querySelector(`.ngi-world-map path.ngi-country-shape[data-map-country="${code}"]`);
          if (!shape) return;
          if (mapProjection() === "globe") {
            const globeHandle = root.querySelector("[data-globe-map]")?.__nexusGlobeHandle;
            globeHandle?.stopAutoRotate?.();
            syncGlobeAutoRotateButton(root, false);
            globeHandle?.select?.(code);
          } else {
            root.querySelector("[data-dot-map]")?.__nexusMapHandle?.focus?.(code);
          }
          root.querySelector(".ngi-map-frame")?.scrollIntoView?.({ block: "center", behavior: "smooth" });
        }
      });
    }
    /* "크게 보기": the same map section is lifted into a viewport-filling overlay, so
       the canvas, topic chips, origin→spread labels and the selected-market panel all
       stay live (no remount). The dot canvas re-renders at the new size and ESC or the
       close button returns to the one-screen layout. */
    let mapExpandReturnFocus = null;
    const setMapExpanded = (expanded) => {
      const mapSection = root.querySelector(".ngi-market-map");
      if (!mapSection) return;
      const on = Boolean(expanded);
      mapSection.classList.toggle("is-map-expanded", on);
      root.classList.toggle("ngi-map-expanded", on);
      document.body.classList.toggle("ngi-map-expanded", on);
      const expandButton = root.querySelector("[data-map-expand]");
      if (expandButton) {
        expandButton.setAttribute("aria-pressed", String(on));
        expandButton.innerHTML = on
          ? `<span aria-hidden="true">\u2199</span>${esc(tr("\uc6d0\ub798 \ud06c\uae30\ub85c"))}`
          : `<span aria-hidden="true">\u2922</span>${esc(tr("\ud06c\uac8c \ubcf4\uae30"))}`;
        expandButton.setAttribute("aria-label", tr(on ? "원래 크기로" : "지도 크게 보기"));
        expandButton.setAttribute("title", tr(on ? "원래 크기로" : "지도 크게 보기"));
      }
      const collapseButton = root.querySelector("[data-map-collapse]");
      if (collapseButton) {
        collapseButton.hidden = !on;
        if (on) collapseButton.focus({ preventScroll: true });
      }
      if (!on) {
        mapExpandReturnFocus?.focus?.({ preventScroll: true });
        mapExpandReturnFocus = null;
      } else {
        mapExpandReturnFocus = document.activeElement;
      }
      const dotCanvas = root.querySelector("[data-dot-map]");
      window.requestAnimationFrame(() => {
        window.requestAnimationFrame(() => {
          if (typeof dotCanvas?.__nexusMapHandle?.resize === "function") dotCanvas.__nexusMapHandle.resize();
          else dotCanvas?.__nexusMapHandle?.select?.(currentRegion || "");
          layoutMapOverlays(root);
        });
      });
    };
    if (!document.__nexusMapExpandBound) {
      document.__nexusMapExpandBound = true;
      document.addEventListener("keydown", (event) => {
        if (event.key !== "Escape") return;
        const expandedMap = document.querySelector("#global-intelligence-root .ngi-market-map.is-map-expanded");
        if (!expandedMap) return;
        event.preventDefault();
        expandedMap.querySelector("[data-map-collapse]")?.click();
      });
    }
    const replayControl = root.querySelector("[data-replay-day]");
    const replayDate = root.querySelector("[data-replay-date]");
    const replaySummary = root.querySelector("[data-replay-summary]");
    const replayToggle = root.querySelector("[data-replay-toggle]");
    const replaySpeed = root.querySelector("[data-replay-speed]");
    const replayOverlay = root.querySelector("[data-map-replay-overlay]");
    let replayTimer = null;
    const stopMarketReplay = () => { if (replayTimer !== null) window.clearInterval(replayTimer); replayTimer = null; if (replayToggle) { replayToggle.textContent = tr("재생"); replayToggle.setAttribute("aria-pressed", "false"); } };
    // The map shell survives dashboard rerenders. Keep its one-time listener pointed
    // at the newest replay controller instead of retaining a stale render closure.
    mapRoot.__nexusStopMarketReplay = stopMarketReplay;
    if (!mapRoot.dataset.marketReplaySelectionBound) {
      mapRoot.dataset.marketReplaySelectionBound = "true";
      mapRoot.addEventListener("nexus:market-selection", () => mapRoot.__nexusStopMarketReplay?.());
    }
    const renderReplayDay = (index) => {
      if (!replayControl || !replayDate || !replaySummary) return;
      const date = replayDays[Math.max(0, Math.min(replayDays.length - 1, Number(index) || 0))];
      const rows = replayByDate.get(date) || [];
      replayDate.textContent = date;
      const replayTotal = rows.reduce((sum, row) => sum + Number(row.observation_count), 0);
      if (replayOverlay) replayOverlay.innerHTML = `<span>${esc(tr("선택 날짜 관측"))}</span><strong>${esc(date)}</strong><small>${esc(`${countLabel(replayTotal, "개 관측")} · ${countLabel(rows.length, "개 시장")}`)}</small>`;
      replaySummary.innerHTML = rows.length
        ? `<span class="ngi-replay-total">${`${countLabel(rows.reduce((sum, row) => sum + Number(row.observation_count), 0), "개 관측")} · ${countLabel(rows.length, "개 시장")}`}</span><div>${rows.map((row) => {
            const code = String(row.region).toUpperCase();
            const marketName = localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === code)) || coverageByRegion.get(code)?.name || code;
            const comparable = row.comparison_status === "comparable_adjacent_day" && Number.isFinite(Number(row.day_over_day_change_pct));
            const basisLabel = row.timestamp_basis === "source_observed_at" ? tr("출처 관측 시각")
              : row.timestamp_basis === "signal_record_created_at" ? tr("NEXUS 저장 시각") : tr("혼합 시간 기준");
            const changeMarkup = comparable ? `<em>${esc(tr("전일 대비"))} ${esc(pct(row.day_over_day_change_pct))}</em>`
              : row.comparison_status === "incomparable_timestamp_basis" || row.comparison_status === "mixed_or_missing_timestamp_basis"
                ? `<em>${esc(tr("시간 기준 불일치"))}</em>` : `<em>${esc(tr("비교 기준 없음"))}</em>`;
            return `<button type="button" data-replay-region="${esc(code)}"><strong>${esc(marketName)}</strong><span>${esc(code)} · ${countLabel(row.observation_count, "개 관측")} · ${esc(basisLabel)}</span>${changeMarkup}</button>`;
          }).join("")}</div>`
        : `<span class="ngi-replay-total">${esc(tr("이 날짜에 저장된 시장별 관측이 없습니다."))}</span>`;
      root.querySelectorAll(".ngi-map-point.is-replay-active").forEach((point) => point.classList.remove("is-replay-active"));
      rows.forEach((row) => root.querySelector(`.ngi-map-point[data-map-country="${String(row.region).toUpperCase()}"]`)?.classList.add("is-replay-active"));
      replaySummary.querySelectorAll("[data-replay-region]").forEach((button) => button.addEventListener("click", () => onRegionSelect?.(button.dataset.replayRegion)));
    };
    replayControl?.addEventListener("input", () => { stopMarketReplay(); renderReplayDay(replayControl.value); });
    replayToggle?.addEventListener("click", () => {
      if (replayTimer !== null) { stopMarketReplay(); return; }
      if (!replayControl || replayDays.length < 2) return;
      if (Number(replayControl.value) >= replayDays.length - 1) replayControl.value = "0";
      renderReplayDay(replayControl.value);
      replayToggle.textContent = tr("일시정지"); replayToggle.setAttribute("aria-pressed", "true");
      const tick = () => { const next = Number(replayControl.value) + 1; if (next >= replayDays.length) { stopMarketReplay(); return; } replayControl.value = String(next); renderReplayDay(next); };
      replayTimer = window.setInterval(tick, 1400 / Math.max(1, Number(replaySpeed?.value) || 1));
    });
    replaySpeed?.addEventListener("change", () => { if (replayTimer !== null) { stopMarketReplay(); replayToggle?.click(); } });
    if (replayControl) renderReplayDay(replayControl.value);
    const liveViewToggle = root.querySelector("[data-live-view]");
    liveViewToggle?.addEventListener("click", () => {
      const next = liveViewToggle.getAttribute("aria-pressed") !== "true";
      liveViewToggle.setAttribute("aria-pressed", String(next));
      if (!next) return;
      if (replayControl && replayDays.length) {
        stopMarketReplay();
        replayControl.value = String(replayDays.length - 1);
        renderReplayDay(replayControl.value);
      }
    });
    const propagationPanel = root.querySelector("[data-propagation-panel]");
    const showPropagation = (trend) => {
      if (!propagationPanel || !trend) return;
      // A trend switch replaces this panel; stop the previous replay before its DOM is detached.
      propagationPanel.__nexusStopEvidenceReplay?.();
      const topic = String(trend.topic || "").trim();
      const marketCandidate = String(trend.country_code || trend.region || "").trim().toUpperCase();
      // Only ISO-3166 alpha-2 codes may drive map selection; free-form region labels are not coordinates.
      const marketCode = /^[A-Z]{2}$/.test(marketCandidate) ? marketCandidate : "";
      const shared = crossMarket.find((item) => normalizeTopic(item.topic) === normalizeTopic(topic));
      const canonical = trend.canonical_topic_id
        ? crossLanguage.find((item) => item.canonical_topic_id === trend.canonical_topic_id)
        : null;
      const canonicalEvidence = canonical && Array.isArray(canonical.market_evidence) ? canonical.market_evidence : [];
      const multilingualPanel = canonical ? `<section class="ngi-multilingual-evidence" aria-label="Verified cross-language identity">
        <div><span class="ngi-kicker">검증된 표준 주제</span><strong>${esc(canonical.canonical_topic_label)}</strong><small>${(Array.isArray(canonical.languages) ? canonical.languages : []).map(esc).join(" · ")} · ${countLabel(canonical.market_count, "개 시장")}</small></div>
        <p>동일 canonical ID와 검증 근거로 연결된 현지어 관측입니다. 이는 엔티티 동일성 근거이며 국가 간 전파 순서를 뜻하지 않습니다.</p>
        ${canonicalEvidence.map((entry) => {
          const url = safeUrl(entry.source_url);
          const evidenceUrl = safeUrl(entry.match_evidence_url);
          const title = [entry.region, entry.language, entry.topic].filter(Boolean).join(" · ");
          return `<article><span>${esc(title)}</span><small>${esc(entry.match_method)} · ${esc(entry.match_evidence || "근거 설명 미제공")}</small>${url ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">관측 출처 ↗</a>` : ""}${evidenceUrl ? `<a href="${esc(evidenceUrl)}" target="_blank" rel="noopener noreferrer">식별 근거 ↗</a>` : ""}</article>`;
        }).join("")}
      </section>` : "";
      const matchMethod = shared?.match_method === "normalized_exact_title" ? "정규화 제목 일치" : "매칭 방식 미확인";
      const regions = [...new Set((Array.isArray(shared?.regions) ? shared.regions : [])
        .map((code) => String(code || "").trim().toUpperCase()).filter((code) => /^[A-Z]{2}$/.test(code)))];
      const marketsWithoutEvidence = [...new Set((Array.isArray(shared?.markets_without_source_evidence) ? shared.markets_without_source_evidence : [])
        .map((code) => String(code || "").trim().toUpperCase()).filter((code) => /^[A-Z]{2}$/.test(code)))];
      const marketsWithoutEvidenceLabel = marketsWithoutEvidence.map((code) =>
        localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === code)) || code
      ).join(" · ");
      const marketNames = regions.map((code) => {
        const market = coverageByRegion.get(code);
        const rawSignals = market?.signal_count;
        const signals = rawSignals === null || rawSignals === undefined || rawSignals === "" || !Number.isFinite(Number(rawSignals))
          ? null : Number(rawSignals);
        return { code, name: localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === code)) || market?.name || code,
          status: market?.coverage_status || null, signals };
      });
      const hasMultiMarketObservation = marketNames.length > 1;
      const rawEvidenceTimeline = (Array.isArray(shared?.market_evidence) ? shared.market_evidence : [])
        .map((entry) => ({ ...entry, _time: Date.parse(entry.recorded_at || "") }))
        .sort((a, b) => {
          // Provider-observed timestamps and NEXUS record-created timestamps are
          // separate clocks. Group by basis before sorting; never interleave them
          // into a single apparent cross-market chronology.
          const clockOrder = (basis) => basis === "source_observed_at" ? 0
            : basis === "signal_record_created_at" ? 1 : 2;
          const aBasis = clockOrder(a.timestamp_basis);
          const bBasis = clockOrder(b.timestamp_basis);
          if (aBasis !== bBasis) return aBasis - bBasis;
          const aValid = Number.isFinite(a._time), bValid = Number.isFinite(b._time);
          if (aValid !== bValid) return aValid ? -1 : 1;
          if (aValid && a._time !== b._time) return a._time - b._time;
          return String(a.region || "").localeCompare(String(b.region || ""));
        });

      // A timestamp sequence is not a relationship. Draw a directional arc only when
      // the API supplies an explicit, source-backed relationship with immutable evidence IDs.
      const selectedEvidenceIds = new Set();
      const selectedEvidenceMarkets = new Set();
      const selectedEvidenceMarketsById = new Map();
      for (const entry of (Array.isArray(shared?.market_evidence) ? shared.market_evidence : [])) {
        const evidenceId = typeof entry?.evidence_id === "string" ? entry.evidence_id.trim() : "";
        const marketCode = String(entry?.region || "").trim().toUpperCase();
        if (!evidenceId || !/^[A-Z]{2}$/.test(marketCode)) continue;
        selectedEvidenceIds.add(evidenceId);
        selectedEvidenceMarkets.add(marketCode);
        if (!selectedEvidenceMarketsById.has(evidenceId)) selectedEvidenceMarketsById.set(evidenceId, new Set());
        selectedEvidenceMarketsById.get(evidenceId).add(marketCode);
      }
      // Relationship rows are workspace-wide; only show one on this trend when its
      // immutable evidence IDs overlap this trend's own market observations and both
      // endpoints are represented in that same evidence set.
      const supportedRelationships = (Array.isArray(data.relationships) ? data.relationships : [])
        .filter((relationship) => {
          const from = String(relationship?.from_market || "").trim().toUpperCase();
          const to = String(relationship?.to_market || "").trim().toUpperCase();
          const evidenceIds = Array.isArray(relationship?.evidence_ids)
            ? relationship.evidence_ids.filter((id) => typeof id === "string" && id.trim()) : [];
          const evidenceMatchesSelectedTrend = evidenceIds.length >= 2 && evidenceIds.every((id) => selectedEvidenceIds.has(id));
          // The relationship's own immutable evidence IDs must cover both endpoint
          // markets; unrelated evidence from the second market cannot complete a route.
          const evidenceCoversBothEndpoints = evidenceIds.some((id) => selectedEvidenceMarketsById.get(id)?.has(from))
            && evidenceIds.some((id) => selectedEvidenceMarketsById.get(id)?.has(to));
          return from !== to && NEXUS_MARKET_COORDINATES[from] && NEXUS_MARKET_COORDINATES[to]
            && selectedEvidenceMarkets.has(from) && selectedEvidenceMarkets.has(to)
            && evidenceMatchesSelectedTrend && evidenceCoversBothEndpoints
            && ["source_link", "documented_association"].includes(relationship?.kind)
            && relationship?.status === "observed_relationship" && evidenceIds.length >= 2;
        });
      const routeMarkup = supportedRelationships.map((relationship, routeIndex) => {
        const fromCode = String(relationship.from_market).trim().toUpperCase();
        const toCode = String(relationship.to_market).trim().toUpperCase();
        const from = coordinateOf(fromCode), to = coordinateOf(toCode);
        if (!from || !to) return "";
        const x1 = from[0], y1 = from[1];
        const x2 = to[0], y2 = to[1];
        const bend = Math.max(-34, Math.min(34, (x2 - x1) * 0.08));
        const isDirectedSourceLink = relationship.kind === "source_link";
        const title = isDirectedSourceLink
          ? `${fromCode} → ${toCode} · ${tr("출처 연결")} · ${countLabel(relationship.evidence_ids.length, "개 근거")}`
          : `${fromCode} — ${toCode} · ${tr("문서화된 연관 관계")} · ${countLabel(relationship.evidence_ids.length, "개 근거")}`;
        const revealDelay = Math.min(routeIndex * 180, 1800);
        const directionMarker = isDirectedSourceLink ? ' marker-end="url(#ngi-map-route-arrow)"' : "";
        const routeId = `ngi-evidence-route-${routeIndex + 1}`;
        const routePath = `M${x1.toFixed(1)} ${y1.toFixed(1)} Q${((x1+x2)/2).toFixed(1)} ${((y1+y2)/2-bend).toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}`;
        const particleMarkup = isDirectedSourceLink
          ? `<g class="ngi-propagation-particle" aria-hidden="true"><circle r="3.2"><animateMotion dur="4s" begin="${revealDelay}ms" repeatCount="indefinite" rotate="auto"><mpath href="#${routeId}"></mpath></animateMotion></circle></g>`
          : "";
        return `<path id="${routeId}" class="ngi-propagation-route is-evidence-backed" data-relationship-kind="${esc(relationship.kind)}" data-route-order="${routeIndex + 1}" data-evidence-count="${relationship.evidence_ids.length}" pathLength="1" tabindex="0" focusable="true" role="img" aria-label="${esc(title)}" style="--ngi-route-delay:${revealDelay}ms" d="${routePath}"${directionMarker}><title>${esc(title)}</title></path>${particleMarkup}`;
      }).join("");
      const routeLayer = root.querySelector(".ngi-market-map [data-map-propagation-routes]");
      if (routeLayer) routeLayer.innerHTML = routeMarkup;
      const routeSummary = supportedRelationships.length
        ? tr("지도 연결선은 명시적 출처 연결과 근거 ID가 확인된 관계만 표시합니다.")
        : tr("국가 간 연결 근거가 없어 지도에 전파 경로를 그리지 않습니다. 관측 타임라인은 별도로 확인할 수 있습니다.");
      const relationshipEvidenceMarkup = supportedRelationships.map((relationship) => {
        const fromCode = String(relationship.from_market).trim().toUpperCase();
        const toCode = String(relationship.to_market).trim().toUpperCase();
        const fromName = localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === fromCode)) || fromCode;
        const toName = localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === toCode)) || toCode;
        const evidenceUrl = safeUrl(relationship.evidence_url);
        const evidenceIds = relationship.evidence_ids.map((id) => esc(id)).join(" · ");
        const isDirectedSourceLink = relationship.kind === "source_link";
        const relationGlyph = isDirectedSourceLink ? "→" : "—";
        const kindLabel = isDirectedSourceLink ? tr("출처 문서의 직접 연결") : tr("문서에 명시된 시장 연관성");
        return `<article class="ngi-route-evidence"><div><strong>${esc(fromName)} (${esc(fromCode)}) ${relationGlyph} ${esc(toName)} (${esc(toCode)})</strong><small>${esc(kindLabel)} · ${countLabel(relationship.evidence_ids.length, "개 관측 근거")}</small><small class="ngi-route-evidence-ids">${evidenceIds}</small></div>${evidenceUrl ? `<a href="${esc(evidenceUrl)}" target="_blank" rel="noopener noreferrer">${esc(tr("관계 근거 문서 ↗"))}</a>` : `<span>${esc(tr("근거 링크 미제공"))}</span>`}</article>`;
      }).join("");
      const relationshipEvidencePanel = relationshipEvidenceMarkup
        ? `<section class="ngi-route-evidence-list"><div class="ngi-evidence-heading"><strong>${esc(tr("지도 연결선의 출처 근거"))}</strong><span>${countLabel(supportedRelationships.length, "개 관계")}</span></div><small>${esc(tr("이 연결은 문서에 기록된 시장 간 관계이며, 실제 확산이나 인과관계를 증명하지 않습니다."))}</small>${relationshipEvidenceMarkup}</section>`
        : `<section class="ngi-route-evidence-list is-empty" role="status"><div class="ngi-evidence-heading"><strong>${esc(tr("검증된 시장 관계"))}</strong><span>0${esc(tr("개 관계"))}</span></div><p>${esc(tr("아직 검토·등록된 시장 간 관계가 없습니다."))}</p><small>${esc(tr("출처 문서의 직접 연결 또는 문서화된 관계와 관측 근거 ID가 확인된 경우에만 지도 연결선을 표시합니다. 동일 제목이나 시간순 관측만으로 관계를 만들지 않습니다."))}</small></section>`;
            const relationshipPanelTarget = root.querySelector(".ngi-market-map [data-map-relationship-evidence]");
      if (relationshipPanelTarget) relationshipPanelTarget.innerHTML = relationshipEvidencePanel;
      const earliestEvidenceTime = rawEvidenceTimeline.find((entry) =>
        entry.timestamp_basis === "source_observed_at" && Number.isFinite(entry._time))?._time ?? null;
      const firstObservedByMarket = new Set();
      const evidenceTimeline = rawEvidenceTimeline.map((entry, index) => {
        const code = String(entry.region || "").trim().toUpperCase();
        const marketName = localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === code)) || coverageByRegion.get(code)?.name || code || tr("시장 미확인");
        const sourceName = entry.source_name || tr("출처 미확인");
        const isSourceObservation = entry.timestamp_basis === "source_observed_at" && Number.isFinite(entry._time);
        const timestampBasisLabel = isSourceObservation
          ? tr("출처 관측 시각")
          : entry.timestamp_basis === "signal_record_created_at"
            ? tr("신호 저장 시각 · 출처 관측 시각 미제공")
            : tr("혼합 시간 기준 · 관측 시각 비교 불가");
        const recordedAt = entry.recorded_at || "";
        const sourceUrl = safeUrl(entry.source_url);
        const firstInMarket = isSourceObservation && !firstObservedByMarket.has(code);
        if (isSourceObservation) firstObservedByMarket.add(code);
        const isEarliestRecord = isSourceObservation && entry._time === earliestEvidenceTime;
        const elapsedMinutes = isSourceObservation && earliestEvidenceTime !== null
          ? Math.max(0, Math.round((entry._time - earliestEvidenceTime) / 60000)) : null;
        const sequenceLabel = !isSourceObservation ? tr("저장 시각만 확인 · 출처 관측 순서 미확인")
          : isEarliestRecord ? tr("시간상 가장 이른 출처 관측")
            : firstInMarket ? tr("이 시장의 첫 출처 관측") : tr("추가 출처 관측");
        const elapsedLabel = elapsedMinutes === null ? "" : elapsedMinutes < 60
          ? ` · ${tr("기준 기록 이후 ")}${countLabel(elapsedMinutes, "분")}`
          : ` · ${tr("기준 기록 이후 ")}${countLabel((elapsedMinutes / 60).toFixed(1), "시간")}`;
        return `<article class="ngi-evidence-event${firstInMarket ? " is-market-first" : ""}${isEarliestRecord ? " is-earliest-record" : ""}" data-evidence-index="${index}" data-evidence-region="${esc(code)}"><time datetime="${esc(recordedAt)}">${esc(recordedTimeLabel(recordedAt))}</time><div><strong>${esc(marketName)} · ${esc(code)}${isEarliestRecord ? "<em class=\"ngi-earliest-label\"> · " + esc(tr("최초 관측")) + "</em>" : ""}</strong><small>${esc(sourceName)} · ${esc(timestampBasisLabel)} · ${esc(sequenceLabel)}${esc(elapsedLabel)}</small></div>${sourceUrl ? `<a href="${esc(sourceUrl)}" target="_blank" rel="noopener noreferrer">${esc(tr("근거 ↗"))}</a>` : "<span class=\"ngi-evidence-no-link\">" + esc(tr("링크 미제공")) + "</span>"}</article>`;
      }).join("");
      const nodes = marketNames.map((market) => {
        const coverageText = market.status ? coverageLabel(market.status) : tr("커버리지 미확인");
        const signalText = market.signals === null ? tr("수치 미제공") : number(market.signals) + " " + tr("신호");
        return `<article class="ngi-propagation-node"><span>${esc(market.code)}</span><strong>${esc(market.name)}</strong><small>${esc(coverageText)} · ${esc(signalText)}</small></article>`;
      }).join("");
      const originName = localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === marketCode)) || coverageByRegion.get(marketCode)?.name || marketCode || tr("시장 미확인");
      propagationPanel.innerHTML = `<div class="ngi-section-head"><div><span class="ngi-kicker"><span>${esc(tr("선택 트렌드"))}</span><span> / ${esc(marketCode || tr("전체"))}</span></span><h3>${trendTitleMarkup({ ...trend, topic: topic || tr("제목 미확인") })}</h3></div><span class="ngi-propagation-state">${hasMultiMarketObservation ? tr("다중 시장 공통 관측") : tr("단일 시장 관측")}</span></div>
        <div class="ngi-propagation-origin"><span class="ngi-origin-pulse"></span><div><small>${esc(tr("관측 신호 · 최초 발원 확정 아님"))}</small><strong>${esc(originName)}</strong><span>${esc(trend.source || trend.source_name || tr("출처 미확인"))} · ${esc(trend.observed_at || tr("관측 시각 미제공"))} · ${esc(({success:tr("수집 성공"),failed:tr("수집 실패"),unknown:tr("상태 미확인")})[trend.source_status] || tr("상태 미확인"))}</span></div></div>
        <p class="ngi-propagation-match">${esc(tr("시장 간 매칭 기준"))}: ${esc(matchMethod)} · ${esc(tr("의미 기반 주제 군집이나 전파 인과관계가 아닙니다."))}</p><p class="ngi-disclaimer">${esc(routeSummary)}</p>
        ${relationshipEvidencePanel}
        ${multilingualPanel}
        ${marketsWithoutEvidence.length ? `<p class="ngi-disclaimer"><strong data-i18n="개별 출처 근거 미확인 시장">개별 출처 근거 미확인 시장</strong>: ${esc(marketsWithoutEvidenceLabel)}</p>` : ""}
        ${hasMultiMarketObservation ? `<div class="ngi-propagation-network" aria-label="${esc(tr("동일 주제가 관측된 시장"))}">${nodes}</div><p class="ngi-disclaimer">${esc(tr("동일 제목(공백·대소문자 정규화)이 "))}${number(marketNames.length)}${esc(tr("개 시장에서 관측되었습니다. 이는 어휘 기반 공통 관측 현황이며, 국가 간 전파 순서·인과관계 또는 의미상 동일 주제를 입증하지 않습니다."))}</p>${evidenceTimeline ? `<div class="ngi-evidence-timeline" aria-label="${esc(tr("시간순 출처 관측"))}"><div class="ngi-evidence-heading"><strong>${esc(tr("관측 기록 타임라인"))}</strong><span>${esc(tr("시계 기준별 그룹 · 기준 내 시간순 · 전파 경로 아님"))}</span></div><div class="ngi-evidence-replay" data-evidence-replay><div class="ngi-evidence-replay-head"><strong>${esc(tr("관측 순서 탐색"))}</strong><span>${esc(tr("저장된 기록 "))}${number(rawEvidenceTimeline.length)}${esc(tr("건 · 전파 경로 아님"))}</span></div><div class="ngi-evidence-replay-controls"><button type="button" data-evidence-play ${rawEvidenceTimeline.length < 2 ? "disabled" : ""} aria-pressed="false">${esc(tr("재생"))}</button><label>${esc(tr("속도"))} <select data-evidence-speed aria-label="${esc(tr("속도"))}"><option value="1">1x</option><option value="2">2x</option><option value="4">4x</option></select></label><button type="button" data-evidence-prev disabled>${esc(tr("이전"))}</button><input type="range" min="0" max="${Math.max(0, rawEvidenceTimeline.length - 1)}" step="1" value="0" data-evidence-scrubber aria-label="${esc(tr("관측 기록 순서 선택"))}"><button type="button" data-evidence-next ${rawEvidenceTimeline.length < 2 ? "disabled" : ""}>${esc(tr("다음"))}</button><output data-evidence-position>1 / ${number(rawEvidenceTimeline.length)}</output></div><p data-evidence-context aria-live="polite">${esc(tr("첫 번째 기록을 선택했습니다. 순서는 관측 시각의 정렬이며 전파 경로를 의미하지 않습니다."))}</p></div>${evidenceTimeline}</div>` : ""}` : `<div class="ngi-propagation-empty">${esc(tr("현재 자료에서는 이 주제의 다중 시장 관측 관계가 확인되지 않았습니다. 다른 시장의 데이터가 없다는 뜻은 아니며, 확인 가능한 근거가 부족합니다."))}</div>`}
        <div class="ngi-propagation-actions"><button type="button" data-propagation-focus="${esc(marketCode)}" ${marketCode ? "" : "disabled"}>${esc(tr("관측 시장 지도에서 보기"))}</button>${data.gdelt_evidence_enabled ? `<button type="button" data-gdelt-evidence>${esc(tr("선택 트렌드 뉴스 근거 조회 · 최근 7일"))}</button>` : ""}<span>${esc(tr("관측 사실과 전파 가설을 분리해 표시합니다."))}</span></div>${data.gdelt_evidence_enabled ? '<div class="ngi-gdelt-evidence" data-gdelt-results aria-live="polite"></div>' : ""}`;
      applyTitleTranslations(propagationPanel);
      ensureTitleTranslation(root, trend);
      let focusMarketCode = marketCode;
      const evidenceReplay = propagationPanel.querySelector("[data-evidence-replay]");
      if (evidenceReplay) {
        const events = [...propagationPanel.querySelectorAll("[data-evidence-index]")];
        const scrubber = evidenceReplay.querySelector("[data-evidence-scrubber]");
        const position = evidenceReplay.querySelector("[data-evidence-position]");
        const context = evidenceReplay.querySelector("[data-evidence-context]");
        const previous = evidenceReplay.querySelector("[data-evidence-prev]");
        const next = evidenceReplay.querySelector("[data-evidence-next]");
        const play = evidenceReplay.querySelector("[data-evidence-play]");
        const speed = evidenceReplay.querySelector("[data-evidence-speed]");
        let replayTimer = null;
        const stopReplay = () => {
          if (replayTimer !== null) window.clearInterval(replayTimer);
          replayTimer = null;
          if (play) { play.textContent = tr("재생"); play.setAttribute("aria-pressed", "false"); }
        };
        propagationPanel.__nexusStopEvidenceReplay = stopReplay;
        const renderEvidenceStep = (requestedIndex) => {
          const index = Math.max(0, Math.min(events.length - 1, Number(requestedIndex) || 0));
          const active = events[index];
          if (!active) return;
          scrubber.value = String(index);
          events.forEach((entry, entryIndex) => {
            const selected = entryIndex === index;
            entry.classList.toggle("is-replay-active", selected);
            entry.setAttribute("aria-current", selected ? "step" : "false");
          });
          const code = String(active.dataset.evidenceRegion || "").toUpperCase();
          focusMarketCode = /^[A-Z]{2}$/.test(code) ? code : marketCode;
          const focusButton = propagationPanel.querySelector("[data-propagation-focus]");
          if (focusButton) focusButton.disabled = !focusMarketCode;
          mapRoot.querySelectorAll(".ngi-map-point.is-evidence-active").forEach((point) => point.classList.remove("is-evidence-active"));
          if (/^[A-Z]{2}$/.test(code)) {
            mapRoot.querySelector(`.ngi-map-point[data-map-country="${code}"]`)?.classList.add("is-evidence-active");
          }
          position.textContent = `${index + 1} / ${events.length}`;
          const time = active.querySelector("time")?.textContent || tr("기록 시각 미제공");
          const market = active.querySelector("strong")?.textContent || tr("시장 미확인");
          context.textContent = `${market} · ${time} · ${tr("관측 기록")} ${index + 1}/${events.length}. ${tr("시간순 재생은 전파 경로를 뜻하지 않습니다.")}`;
          previous.disabled = index === 0;
          next.disabled = index === events.length - 1;
        };
        scrubber?.addEventListener("input", () => { stopReplay(); renderEvidenceStep(scrubber.value); });
        previous?.addEventListener("click", () => { stopReplay(); renderEvidenceStep(Number(scrubber.value) - 1); });
        next?.addEventListener("click", () => { stopReplay(); renderEvidenceStep(Number(scrubber.value) + 1); });
        play?.addEventListener("click", () => {
          if (replayTimer !== null) { stopReplay(); return; }
          if (Number(scrubber.value) >= events.length - 1) renderEvidenceStep(0);
          play.textContent = tr("일시정지");
          play.setAttribute("aria-pressed", "true");
          const intervalMs = () => 1000 / Math.max(1, Math.min(4, Number(speed?.value) || 1));
          replayTimer = window.setInterval(() => {
            const current = Number(scrubber.value) || 0;
            if (current >= events.length - 1) { stopReplay(); return; }
            renderEvidenceStep(current + 1);
            if (Number(scrubber.value) >= events.length - 1) stopReplay();
          }, intervalMs());
        });
        speed?.addEventListener("change", () => {
          if (replayTimer === null) return;
          stopReplay();
          play?.click();
        });
        renderEvidenceStep(0);
      }
      propagationPanel.querySelector("[data-propagation-focus]")?.addEventListener("click", () => {
        if (focusMarketCode) onRegionSelect?.(focusMarketCode);
      });
      propagationPanel.querySelector("[data-gdelt-evidence]")?.addEventListener("click", async (event) => {
        const button = event.currentTarget;
        const results = propagationPanel.querySelector("[data-gdelt-results]");
        if (!results || typeof onFetchNewsEvidence !== "function" || button.disabled) return;
        const translate = (copy) => window.NEXUS_I18N?.translate?.(copy) || copy;
        const requestToken = String((Number(results.dataset.requestToken) || 0) + 1);
        results.dataset.requestToken = requestToken;
        button.disabled = true;
        button.setAttribute("aria-busy", "true");
        button.dataset.i18n = "뉴스 근거 조회 중…";
        button.textContent = translate("뉴스 근거 조회 중…");
        results.dataset.i18n = "GDELT 뉴스 출처를 조회하고 있습니다. 요청 간격 제한이 적용됩니다.";
        results.textContent = translate(results.dataset.i18n);
        try {
          const payload = await onFetchNewsEvidence(trend);
          if (!results.isConnected || results.dataset.requestToken !== requestToken) return;
          const entries = Array.isArray(payload.items) ? payload.items : [];
          if (!entries.length) {
            results.dataset.i18n = "선택한 기간에 확인 가능한 뉴스 기사 근거가 없습니다.";
            results.textContent = translate(results.dataset.i18n);
            return;
          }
          delete results.dataset.i18n;
          results.innerHTML = entries.map((entry) => {
            const url = safeUrl(entry.source_url);
            return `<article class="ngi-gdelt-item"><div><strong>${esc(entry.title || translate("제목 미확인"))}</strong><small>${esc(entry.source_country || translate("출처 국가 미제공"))} · ${esc(entry.language || translate("언어 미제공"))} · ${esc(entry.seen_at || translate("관측 시각 미제공"))}</small></div>${url ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(translate("원문 ↗"))}</a>` : `<span>${esc(translate("원문 링크 미제공"))}</span>`}</article>`;
          }).join("") + `<p class="ngi-disclaimer">${esc(translate("기사 언급 근거이며, 트렌드 발원·인기도·국가 간 전파 인과관계를 증명하지 않습니다. 결과는 저장되지 않았습니다."))}</p>`;
        } catch (error) {
          if (!results.isConnected || results.dataset.requestToken !== requestToken) return;
          const message = error?.message || "뉴스 근거를 조회하지 못했습니다.";
          results.dataset.i18n = message;
          results.textContent = translate(message);
        } finally {
          if (results.isConnected && results.dataset.requestToken === requestToken) {
            button.disabled = false;
            button.removeAttribute("aria-busy");
            button.dataset.i18n = "다시 조회 · 최근 7일";
            button.textContent = translate(button.dataset.i18n);
          }
        }
      });
    };
    root.__ngiSelectHandler = (trend, options) => { if (options && options.bulk) return onSelect?.(trend, options); showPropagation(trend); return onSelect?.(trend); };
    root.querySelectorAll("[data-select]").forEach((el) => el.addEventListener("click", () => {
      const trend = trends[Number(el.dataset.select)];
      showPropagation(trend);
      onSelect?.(trend);
    }));
    root.querySelectorAll("[data-canonical-topic]").forEach((el) => {
      el.addEventListener("click", () => {
        const id = el.getAttribute("data-canonical-topic");
        const relatedTrend = trends.find((item) => item.canonical_topic_id === id);
        el.disabled = !relatedTrend;
        if (relatedTrend) { showPropagation(relatedTrend); onSelect?.(relatedTrend); }
        else el.title = "현재 표시된 신호 목록에서 이 canonical ID의 개별 관측을 찾을 수 없습니다.";
      });
    });
    root.querySelectorAll("[data-cross-topic]").forEach((el) => {
      const relatedTrend = trends.find((trend) => normalizeTopic(trend.topic) === normalizeTopic(el.dataset.crossTopic));
      el.disabled = !relatedTrend;
      if (relatedTrend) el.addEventListener("click", () => {
        showPropagation(relatedTrend);
        onSelect?.(relatedTrend);
      });
      else el.title = "승인 요청에 필요한 개별 출처 신호가 아직 없습니다.";
    });
  }

  /* Within one open page session the loaded snapshot stays on screen: country
     clicks and tab switches render from it instantly with zero re-requests.
     Server collection runs on its own cadence, so the only times the browser
     asks the server again are a new page open or an explicit refresh press. */
  const INTELLIGENCE_CACHE_MAX_CHARS = 1500000;
  const intelligenceCacheKey = (workspaceId) => "nexus-intelligence-snapshot:v1:" + workspaceId;
  const intelligenceRegionCacheKey = (workspaceId, region = "") => intelligenceCacheKey(workspaceId) + (String(region || "").trim() ? ":" + String(region).toUpperCase() : "");
  const sessionGlobalSnapshots = new Map();
  const sessionRegionPayloads = new Map();
  const readIntelligenceCache = (workspaceId, region = "") => {
    try {
      const raw = window.sessionStorage.getItem(intelligenceRegionCacheKey(workspaceId, region));
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (!parsed || !parsed.payload) return null;
      return parsed;
    } catch (_) { return null; }
  };
  const writeIntelligenceCache = (workspaceId, payload, region = "") => {
    try {
      const serialized = JSON.stringify({ savedAt: Date.now(), payload });
      if (serialized.length <= INTELLIGENCE_CACHE_MAX_CHARS) window.sessionStorage.setItem(intelligenceRegionCacheKey(workspaceId, region), serialized);
    } catch (_) { /* storage full or disabled: keep the live response only */ }
  };
  /* The dashboard paints with this measured-but-empty snapshot before the first
     network answer (and whenever a fetch times out), so the map, KPI strip and
     panels are visible immediately instead of a blocking skeleton. */
  const emptyIntelligenceSnapshot = (pipelineData = {}) => ({
    as_of: null,
    trends: [],
    country_coverage: [],
    global_summary: { configured_market_count: 46, observed_market_count: 0, observed_signal_count: 0, observed_source_count: 0, coverage_pct: null },
    cross_market_topics: [],
    cross_language_topics: [],
    identity_candidates: [],
    category_summary: [],
    global_timeseries: [],
    market_timeseries: [],
    relationships: [],
    scan: { status: "pending", item_count: 0 },
    fallback_scan: null, fallback_scanned_regions: [], fallback_regions: [],
    pipeline: pipelineData || {}
  });
  const INTELLIGENCE_TIMEOUT_MS = 30000;
  const fetchWithDeadline = async (url, init = {}, timeoutMs = INTELLIGENCE_TIMEOUT_MS) => {
    if (typeof AbortController === "undefined") return fetch(url, init);
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), Math.max(800, Number(timeoutMs) || INTELLIGENCE_TIMEOUT_MS));
    try {
      return await fetch(url, { ...init, signal: controller.signal });
    } catch (error) {
      if (controller.signal.aborted) throw new Error("응답이 지연되어 요청을 중단했습니다.");
      throw error;
    } finally { window.clearTimeout(timer); }
  };

  async function mount({ root, workspaceId, accessToken: initialAccessToken, apiBase = "", onSelect, onNavigate, pipeline = {}, sampleData = null, forceRefresh = false }) {
    if (!root || !workspaceId || !initialAccessToken) throw new Error("root, workspaceId and accessToken are required");
    let accessToken = initialAccessToken;
    const baseUrl = apiBase + "/api/hosted/workspaces/" + encodeURIComponent(workspaceId) + "/intelligence";
    // Background title translation endpoint for this mount (see requestTitleTranslations).
    resetTitleTranslationQueue();
    applyRefreshedAccessToken = (next) => { accessToken = next; };
    translationContext = { url: apiBase + "/api/hosted/workspaces/" + encodeURIComponent(workspaceId) + "/translate", accessToken };
    const selectTrend = (trend, options) => {
      if (!(options && options.bulk)) root.dispatchEvent(new CustomEvent("nexus:trend-selected", { bubbles: true, detail: { trend } }));
      if (typeof onSelect === "function") return onSelect(trend, options);
      return undefined;
    };
    let requestSequence = 0;
    let currentRegion = "", currentData = null, lastGlobalPayload = null;
    let cacheBypassed = Boolean(forceRefresh);
    const regionCache = sessionRegionPayloads.get(workspaceId) || new Map();
    sessionRegionPayloads.set(workspaceId, regionCache);
    root.__nexusRegionCache = regionCache;
    /* Non-blocking refresh feedback shared by the ⟳ button, the status chip beside it
       and the slim inline strip above the map. Nothing here covers the dashboard or
       the map: it reports an in-flight fetch, then the completion time or a delay note. */
    let refreshFeedback = { state: "idle", asOf: "" };
    const applyRefreshFeedback = (state, info = {}) => {
      refreshFeedback = { state, asOf: info.asOf ? String(info.asOf) : "" };
      const loading = state === "loading";
      root.querySelectorAll("[data-intelligence-refresh]").forEach((button) => {
        button.classList.toggle("is-loading", loading);
        button.setAttribute("aria-busy", loading ? "true" : "false");
      });
      let statusText = "";
      if (state === "loading") statusText = window.NEXUS_I18N?.translate?.("불러오는 중…") || "불러오는 중…";
      else if (state === "done") statusText = (window.NEXUS_I18N?.translate?.("동기화 완료") || "동기화 완료") + (refreshFeedback.asOf ? " · " + recordedTimeLabel(refreshFeedback.asOf) : "");
      else if (state === "warn") statusText = window.NEXUS_I18N?.translate?.("동기화 지연 · 표시 중인 화면 유지") || "동기화 지연 · 표시 중인 화면 유지";
      root.querySelectorAll("[data-refresh-status]").forEach((status) => {
        status.hidden = !statusText;
        status.textContent = statusText;
        if (statusText) status.dataset.state = state; else delete status.dataset.state;
      });
      const inline = root.querySelector("[data-inline-loading]");
      if (inline) {
        inline.classList.toggle("is-refreshing", loading);
        inline.setAttribute("aria-busy", loading ? "true" : "false");
        const label = inline.querySelector(".ngi-loading-label");
        if (label) {
          const source = "글로벌 트렌드 데이터를 불러오는 중…";
          label.textContent = window.NEXUS_I18N?.translate?.(source) || source;
        }
      }
    };
    root.__nexusSetRefreshState = (state, info) => applyRefreshFeedback(state, info || {});
    /* Revenue-category chip + include-news toggle state for this mounted dashboard.
       category changes repaint from the loaded payload; the news toggle refetches
       with include_news=true so exduded news rows can be shown again. */
    const revenueFilterState = { revenueCategory: "", includeNews: false };
    revenueFilterState.opportunityOnly = false;
    revenueFilterState.channelPurpose = "";
    const fetchIntelligence = async (region) => {
      const url = new URL(baseUrl, window.location.origin);
      if (region) url.searchParams.set("region", region);
      if (revenueFilterState.includeNews) url.searchParams.set("include_news", "true");
      if (sampleData && typeof sampleData === "object") return sampleData;
      cacheBypassed = false;
      let response = null;
      for (let attempt = 0; attempt < 2; attempt += 1) {
        try {
          response = await fetchWithDeadline(url.toString(), { credentials: "include", headers: { Accept: "application/json", Authorization: "Bearer " + accessToken } });
          break;
        } catch (error) {
          const transient = error?.name === "AbortError" || error?.name === "TimeoutError" || error instanceof TypeError || String(error?.message || "").includes("지연");
          if (attempt === 0 && transient) { await new Promise((resolve) => window.setTimeout(resolve, 400)); continue; }
          throw error;
        }
      }
      if (!response) throw new Error("응답이 지연되어 요청을 중단했습니다.");
      if (!response.ok) {
        let message = "Intelligence API returned " + response.status;
        try {
          const payload = await response.json();
          const detail = typeof payload?.detail === "string" ? payload.detail : "";
          const safe = new Set(["Workspace access denied by Supabase RLS","Requested workspace data was not found","Workspace data conflicts with an existing record","Supabase rejected the workspace data request","Supabase data service is temporarily unavailable"]);
          if (safe.has(detail)) message = detail;
        } catch (_) {}
        throw new Error(message);
      }
      const payload = await response.json();
      if (!region) writeIntelligenceCache(workspaceId, payload);
      return payload;
    };
    root.__nexusFetchRegion = (code) => fetchIntelligence(String(code || "").trim().toUpperCase());
    const notifySync = (text, state = "ok") => {
      try { root.dispatchEvent(new CustomEvent("nexus:intelligence-sync", { bubbles: true, detail: { text, state } })); } catch (_) {}
    };
    const newsEvidenceBase = apiBase + "/api/hosted/workspaces/" + encodeURIComponent(workspaceId) + "/intelligence";
    const fetchNewsEvidence = async (trend) => {
      const url = new URL(newsEvidenceBase + "/news-evidence", window.location.origin);
      url.searchParams.set("query", String(trend?.topic || ""));
      url.searchParams.set("timespan", "7d");
      url.searchParams.set("limit", "30");
      const response = await fetch(url.toString(), { credentials: "include", headers: { Accept: "application/json", Authorization: "Bearer " + accessToken } });
      if (!response.ok) throw new Error(response.status === 404 ? "뉴스 근거 조회가 비활성화되어 있습니다." : response.status === 403 ? "이 작업공간의 뉴스 근거 조회 권한을 확인할 수 없습니다." : "뉴스 근거 조회에 실패했습니다. 잠시 후 다시 시도해 주세요.");
      return response.json();
    };
    const fetchEvidence = fetchNewsEvidence;
    const paint = (payload, region) => {
      render(root, payload, selectTrend, pipeline, region, (nextRegion) => load(nextRegion), fetchNewsEvidence);
      window.NEXUS_I18N?.apply(root);
      bindEarlyControls();
    };
    /* Country selection / "← Top Markets" repaints only the wide right panel
       (Top Markets + pipeline bar + market detail) from the in-memory snapshot.
       The map stays mounted and no request or loading box is created. */
    const applyRegionView = (data, normalizedRegion) => {
      const detached = document.createElement("div");
      render(detached, data, selectTrend, pipeline, normalizedRegion, (nextRegion) => load(nextRegion), fetchEvidence, root);
      const nextSide = detached.querySelector(".ngi-map-side");
      const liveSide = root.querySelector(".ngi-map-side");
      const nextDetail = detached.querySelector("[data-map-detail]");
      if (liveSide) { liveSide.classList.toggle("has-detail", Boolean(normalizedRegion)); liveSide.classList.toggle("is-idle", !normalizedRegion); liveSide.classList.remove("has-kpi"); }
      delete root.dataset.kpiDetail;
      root.querySelectorAll("[data-kpi-detail]").forEach((chip) => { chip.classList.remove("is-kpi-active"); chip.setAttribute("aria-expanded", "false"); });
      if (nextSide && liveSide) liveSide.replaceWith(nextSide);
      if (nextDetail) nextDetail.removeAttribute("aria-busy");
      const nextWordCloud = detached.querySelector("[data-map-word-cloud]");
      const liveWordCloud = root.querySelector("[data-map-word-cloud]");
      if (nextWordCloud && liveWordCloud) liveWordCloud.replaceWith(nextWordCloud);
      const nextPropagationPanel = detached.querySelector("[data-propagation-panel]");
      const livePropagationPanel = root.querySelector("[data-propagation-panel]");
      if (nextPropagationPanel && livePropagationPanel) livePropagationPanel.replaceWith(nextPropagationPanel);
      root.querySelectorAll("[data-map-country]").forEach((point) => {
        const selected = String(point.dataset.mapCountry || "").toUpperCase() === normalizedRegion;
        point.classList.toggle("is-selected", selected);
        point.setAttribute("aria-pressed", String(selected));
      });
      root.querySelectorAll("[data-word-market-codes]").forEach((word) => {
        word.classList.toggle("is-selected-market", String(word.dataset.wordMarketCodes || "").split(",").includes(normalizedRegion));
      });
      root.querySelector("[data-dot-map]")?.__nexusMapHandle?.select?.(normalizedRegion);
      root.querySelector("[data-globe-map]")?.__nexusGlobeHandle?.select?.(normalizedRegion);
      applyTitleTranslations(root);
      window.NEXUS_I18N?.apply(root);
      root.dataset.ngiLiveBound = "true";
      if (typeof window !== "undefined") {
        window.requestAnimationFrame(() => layoutMapOverlays(root));
        window.setTimeout(() => layoutMapOverlays(root), 120);
      }
    };
    /* Revenue-category chip + include-news toggle state is read by render()
       through root.__nexusViewOptions getters so the render() call sites stay
       unchanged. A chip click repaints from the loaded payload; toggling news
       refetches with include_news=true. */
    root.__nexusViewOptions = {
      get revenueCategory() { return revenueFilterState.revenueCategory; },
      get includeNews() { return revenueFilterState.includeNews; },
      get opportunityOnly() { return revenueFilterState.opportunityOnly; },
      get channelPurpose() { return revenueFilterState.channelPurpose; },
      onRevenueFilter: (next) => root.__nexusRevenueFilter?.(next)
    };
    /* Channel-purpose tabs (전체 / 🎬 영상 / 📝 블로그) repaint from the loaded
       payload exactly like the revenue chips: no refetch, no lost selection. */
    root.__nexusChannelPurpose = (purpose) => {
      const next = ["video", "blog"].includes(String(purpose || "")) ? String(purpose) : "";
      if (next === revenueFilterState.channelPurpose) return;
      revenueFilterState.channelPurpose = next;
      revenueFilterState.revenueCategory = "";
      /* The selected country is read from the live DOM so a remount between the
         click and this repaint cannot lose the open market panel. */
      const selectedCode = String(root.querySelector(".ngi-map-point.is-selected")?.dataset.mapCountry || currentRegion || "").toUpperCase();
      const source = currentData || sessionGlobalSnapshots.get(workspaceId) || readIntelligenceCache(workspaceId)?.payload || null;
      if (!source) return;
      paint(source, selectedCode);
    };
    root.__nexusRevenueFilter = (patchState = {}) => {
      if (typeof patchState.category === "string") revenueFilterState.revenueCategory = patchState.category;
      if (typeof patchState.opportunityOnly === "boolean") revenueFilterState.opportunityOnly = patchState.opportunityOnly;
      const includeNewsChanged = typeof patchState.includeNews === "boolean" && patchState.includeNews !== revenueFilterState.includeNews;
      if (typeof patchState.includeNews === "boolean") revenueFilterState.includeNews = patchState.includeNews;
      /* Read the open market from the live DOM (plus the last region payload kept
         on root) so a chip repaint never drops the selected country panel. */
      const selectedCode = String(root.querySelector(".ngi-map-point.is-selected")?.dataset.mapCountry || currentRegion || "").toUpperCase();
      /* include_news changes the whole snapshot (trend cards + map + panels), so it
         must go through the full-page render path (initial: true), not the
         region-only detail refresh path that load(region) normally takes. */
      if (includeNewsChanged) { void load(selectedCode, { skipCache: true, initial: true }); return; }
      const source = currentData || sessionGlobalSnapshots.get(workspaceId) || readIntelligenceCache(workspaceId)?.payload || null;
      if (!source) return;
      paint(source, selectedCode);
    };
    /* A country outside the configured collector markets has no API market of its own.
       Selecting it must never request collector data, but it must still invalidate any
       older in-flight market request and paint the "outside coverage" detail. Every
       selection route (pointer, keyboard, delegated early handler) runs through this
       one function so requestSequence is bumped on each of them and a late
       configured-market response can never override the newer selection. */
    const selectUnconfiguredMarket = (inputCode) => {
      const code = String(inputCode || "").trim().toUpperCase();
      if (!code) return;
      root.dispatchEvent(new CustomEvent("nexus:market-selection", { detail: { region: code } }));
      const country = NEXUS_WORLD_COUNTRIES.find((item) => item.code === code);
      wakeMapSide();
      requestSequence += 1; // this branch bypasses load(); invalidate older market responses here
      currentRegion = code;
      root.__nexusCurrentRegion = code;
      root.querySelector("[data-side-top]")?.setAttribute("hidden", "");
      const side = root.querySelector(".ngi-map-side");
      side?.classList.add("has-detail"); side?.classList.remove("is-idle");
      // This branch bypasses load() because no API market is configured;
      // still clear the independent trend-list filter to avoid stale selection.
      const countryFilter = root.querySelector('[data-filter="country"]');
      if (countryFilter) {
        multiSetValues(countryFilter, multiInputs(countryFilter).some((option) => option.value === code) ? [code] : []);
        root.__nexusApplyTrendFilters?.();
      }
      root.querySelectorAll(".ngi-country-shape").forEach((shape) => { const selected = shape.dataset.mapCountry === code; shape.classList.toggle("is-selected", selected); shape.setAttribute("aria-pressed", String(selected)); });
      root.querySelectorAll(".ngi-map-point").forEach((marker) => { const selected = marker.dataset.mapCountry === code; marker.classList.toggle("is-selected", selected); marker.setAttribute("aria-pressed", String(selected)); });
      root.querySelector("[data-dot-map]")?.__nexusMapHandle?.select?.(code);
      root.querySelector("[data-globe-map]")?.__nexusGlobeHandle?.select?.(code);
      root.querySelectorAll("[data-word-market-codes]").forEach((word) => {
        word.classList.toggle("is-selected-market", String(word.dataset.wordMarketCodes || "").split(",").includes(code));
      });
      const detail = root.querySelector("[data-map-detail]");
      if (detail) {
        const heading = detail.querySelector(".ngi-map-detail-head strong"); const summary = detail.querySelector("[data-map-summary]");
        const metrics = detail.querySelector(".ngi-map-detail-metrics"); const trends = detail.querySelector(".ngi-map-detail-trends"); const analysis = detail.querySelector(".ngi-market-analysis");
        if (heading) heading.textContent = localizedCountryName(country) || code;
        const topbarTitle = detail.querySelector(".ngi-detail-topbar-title");
        if (topbarTitle) topbarTitle.textContent = tr("시장 분석") + " · " + (localizedCountryName(country) || code);
        const unconfiguredSummary = "현재 구성된 수집 대상 시장에 포함되지 않았습니다. 국가 경계만 표시하며 수집 신호를 추정하지 않습니다.";
        const noMarketData = "이 국가의 수집 데이터가 구성되어 있지 않습니다.";
        if (summary) { summary.dataset.i18n = unconfiguredSummary; summary.textContent = tr(unconfiguredSummary); }
        /* Nothing from the previously selected market may stay on screen: flag, state
           badge, brief KPIs and its "Top trends" list are reset for this country. */
        const flag = detail.querySelector(".ngi-detail-flag");
        if (flag) flag.textContent = flagEmoji(code);
        const globeButton = detail.querySelector(".ngi-detail-globe");
        if (globeButton) { globeButton.dataset.detailFocus = code; globeButton.disabled = false; }
        const stateBadge = detail.querySelector(".ngi-detail-state");
        if (stateBadge) { stateBadge.className = "ngi-detail-state is-unconfigured"; stateBadge.dataset.i18n = "수집 대상 아님"; stateBadge.textContent = tr("수집 대상 아님"); }
        detail.querySelectorAll("[data-market-brief], .ngi-detail-kpis, .ngi-market-platforms, .ngi-market-spread, .ngi-signal-timeline, .ngi-market-insight").forEach((node) => node.remove());
        const noTrendsHere = "이 나라는 수집된 트렌드가 없어요.";
        detail.querySelectorAll("[data-country-spread-list]").forEach((node) => {
          node.outerHTML = `<section class="ngi-market-trends-sns is-empty" data-country-spread-list><p class="ngi-market-empty" data-i18n="${esc(noTrendsHere)}">${esc(tr(noTrendsHere))}</p></section>`;
        });
        if (metrics) metrics.innerHTML = `<div><small data-i18n="최신 신호">${esc(tr("최신 신호"))}</small><strong>—</strong></div><div><small data-i18n="이력 관측">${esc(tr("이력 관측"))}</small><strong>—</strong></div><div><small data-i18n="수집 소스">${esc(tr("수집 소스"))}</small><strong>—</strong></div>`;
        if (trends) trends.innerHTML = `<p data-i18n="${esc(noMarketData)}">${esc(tr(noMarketData))}</p>`;
        if (analysis) analysis.innerHTML = `<p data-i18n="${esc(noMarketData)}">${esc(tr(noMarketData))}</p>`;
        const marketWords = detail.querySelector(".ngi-market-word-list");
        const marketWordsHeading = detail.querySelector(".ngi-market-words-head strong");
        const marketWordsCount = detail.querySelector(".ngi-market-words-head span");
        const wordInsight = detail.querySelector("[data-word-insight]");
        const noWords = "이 국가의 수집 데이터가 구성되어 있지 않습니다.";
        if (marketWords) marketWords.innerHTML = `<span class="ngi-market-words-empty" data-i18n="${esc(noWords)}">${esc(tr(noWords))}</span>`;
        if (marketWordsHeading) { marketWordsHeading.dataset.i18n = "국가별 주요 단어"; marketWordsHeading.textContent = tr("국가별 주요 단어"); }
        if (marketWordsCount) marketWordsCount.textContent = countLabel(0, "개 단어");
        if (wordInsight) { wordInsight.dataset.i18n = noWords; wordInsight.textContent = tr(noWords); }
        const naverResults = detail.querySelector("[data-naver-results]");
        const naverButton = detail.querySelector("[data-naver-datalab]");
        const noNaverData = "비교할 실제 관측 트렌드가 없어 조회할 수 없습니다.";
        if (naverButton) naverButton.disabled = true;
        if (naverResults) { naverResults.innerHTML = `<span data-i18n="${esc(noNaverData)}">${esc(tr(noNaverData))}</span>`; }
        detail.querySelector(".ngi-detail-loading")?.remove(); detail.querySelector(".ngi-detail-error")?.remove(); detail.removeAttribute("aria-busy"); window.NEXUS_I18N?.apply(detail);
      }
    };
    /* 확산 트렌드 chip → primary country: the same two selection branches as a map
       click (configured market repaints the right-hand analysis panel from the
       session snapshot; any other country paints its coverage notice). */
    root.__nexusSelectCountry = (inputCode) => {
      const code = String(inputCode || "").trim().toUpperCase();
      if (!/^[A-Z]{2}$/.test(code)) return false;
      if (NEXUS_MARKET_COORDINATES[code]) { void load(code); return true; }
      selectUnconfiguredMarket(code);
      return true;
    };
    /* Before the first live answer arrives the dashboard is already interactive for the
       two controls that matter (quick actions and map selection). The full wiring
       replaces this delegated handler once the live render lands. */
    const bindEarlyControls = () => {
      if (root.dataset.ngiEarlyBound === "true") return;
      root.dataset.ngiEarlyBound = "true";
      root.addEventListener("keydown", (event) => {
        if (event.key !== "Enter" && event.key !== " ") return;
        const target = event.target.closest?.("[data-map-country]");
        if (!target || target.closest("[data-map-detail], .ngi-intel-drawer, [data-propagation-panel]")) return;
        const code = String(target.dataset.mapCountry || "").toUpperCase();
        if (!code) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        // Configured markets load collector data; unconfigured ones invalidate any older
        // request and paint their coverage notice without requesting anything.
        if (NEXUS_MARKET_COORDINATES[code]) load(code);
        else selectUnconfiguredMarket(code);
      });
      root.addEventListener("click", (event) => {
        const quick = event.target.closest("[data-quick-view]");
        if (quick && !quick.disabled) { onNavigate?.(quick.dataset.quickView); return; }
        if (event.target.closest("[data-quick-detail]")) {
          const drawer = root.querySelector("[data-intel-drawer]");
          if (drawer) { drawer.open = true; drawer.scrollIntoView({ block: "start" }); }
          return;
        }
        if (event.target.closest("[data-open-operations], [data-rail-operations], [data-pipeline-resolve]")) { onNavigate?.("operations"); return; }
        const country = event.target.closest("[data-map-country]");
        if (country) {
          const code = String(country.dataset.mapCountry || "").toUpperCase();
          if (code && !country.closest("[data-map-detail], .ngi-intel-drawer, [data-propagation-panel]")) {
            event.stopImmediatePropagation();
            if (NEXUS_MARKET_COORDINATES[code]) load(code);
            else selectUnconfiguredMarket(code);
            return;
          }
        }
      });
    };
    /* Selecting a market wakes the rail: the idle panel hidden behind Top Markets has
       to come back so its inline loading feedback and analysis are visible. */
    const wakeMapSide = () => {
      root.querySelector(".ngi-map-side")?.classList.remove("is-idle");
      root.querySelector("[data-map-detail]")?.classList.remove("is-idle");
    };
    const localSnapshotFor = (code) => {
      const memorySnapshot = sessionGlobalSnapshots.get(workspaceId) || null;
      const cachedSnapshot = readIntelligenceCache(workspaceId)?.payload || null;
      const regionPayload = code ? (regionCache.get(code) || null) : null;
      return regionPayload || currentData || memorySnapshot || cachedSnapshot || null;
    };
    const load = async (region = "", options = {}) => {
      const normalizedRegion = String(region || "").trim().toUpperCase();
      const samplePayload = sampleData && typeof sampleData === "object" ? sampleData : null;
      const existingShell = root.querySelector(".ngi-shell");
      const globalReload = Boolean(options.initial) || Boolean(options.refreshGlobal) || !existingShell;
      wakeMapSide();
      root.dispatchEvent(new CustomEvent("nexus:market-selection", { detail: { region: normalizedRegion } }));
      currentRegion = normalizedRegion;
      root.__nexusCurrentRegion = normalizedRegion;
      // Keep the independent trend-list filter aligned with map-driven selection.
      // A country without a configured market option clears the filter instead of
      // leaving a stale country selected beside the new map detail.
      const countryFilter = root.querySelector('[data-filter="country"]');
      if (countryFilter) {
        multiSetValues(countryFilter, normalizedRegion && multiInputs(countryFilter).some((option) => option.value === normalizedRegion)
          ? [normalizedRegion] : []);
        root.__nexusApplyTrendFilters?.();
      }

      /* Country click / "← Top Markets": render from the snapshot already loaded
         this session. Zero server calls, zero loading box; the map stays mounted. */
      if (!globalReload) {
        const snapshot = samplePayload || localSnapshotFor(normalizedRegion);
        const payload = snapshot || emptyIntelligenceSnapshot(pipeline);
        if (snapshot && !samplePayload) {
          currentData = snapshot;
          root.__nexusCurrentData = snapshot;
          if (normalizedRegion) regionCache.set(normalizedRegion, snapshot);
        }
        applyRegionView(payload, normalizedRegion);
        return payload;
      }

      const requestId = ++requestSequence;
      const forceLiveFetch = Boolean(options.skipCache) || Boolean(options.refreshGlobal) || cacheBypassed || Boolean(forceRefresh);
      const memorySnapshot = sessionGlobalSnapshots.get(workspaceId) || null;

      /* Same open page session and no refresh press: keep the snapshot as-is. */
      if (memorySnapshot && !forceLiveFetch && !samplePayload) {
        currentData = memorySnapshot;
        lastGlobalPayload = memorySnapshot;
        root.__nexusCurrentData = memorySnapshot;
        render(root, memorySnapshot, selectTrend, pipeline, normalizedRegion, (nextRegion) => load(nextRegion), fetchEvidence);
        window.NEXUS_I18N?.apply(root);
        bindEarlyControls();
        root.dataset.ngiLiveBound = "true";
        notifySync("저장된 인텔리전스 화면을 즉시 표시했습니다.", "ok");
        applyRefreshFeedback("idle");
        return memorySnapshot;
      }
      if (samplePayload) {
        currentData = samplePayload;
        lastGlobalPayload = samplePayload;
        root.__nexusCurrentData = samplePayload;
        render(root, samplePayload, selectTrend, pipeline, normalizedRegion, (nextRegion) => load(nextRegion), fetchEvidence);
        window.NEXUS_I18N?.apply(root);
        bindEarlyControls();
        root.dataset.ngiLiveBound = "true";
        applyRefreshFeedback("idle");
        return samplePayload;
      }

      const keepPainted = Boolean(options.keepPainted) && Boolean(existingShell);
      const cachedSnapshot = forceLiveFetch ? null : readIntelligenceCache(workspaceId);
      if (keepPainted) {
        /* A manual refresh keeps the painted dashboard and map on screen; only the
           non-blocking loading indicators change until the live answer lands. */
        notifySync("동기화 중…", "warn");
        applyRefreshFeedback("loading");
      } else {
        /* New page open (or retry): paint the last verified snapshot immediately
           when one exists, otherwise the measured empty shell, then fetch live. */
        const initialPayload = cachedSnapshot ? cachedSnapshot.payload : (memorySnapshot || emptyIntelligenceSnapshot(pipeline));
        if (cachedSnapshot) { currentData = cachedSnapshot.payload; root.__nexusCurrentData = cachedSnapshot.payload; }
        else if (memorySnapshot) { currentData = memorySnapshot; root.__nexusCurrentData = memorySnapshot; }
        render(root, initialPayload, selectTrend, pipeline, normalizedRegion || currentRegion, (nextRegion) => load(nextRegion), fetchEvidence);
        window.NEXUS_I18N?.apply(root);
        bindEarlyControls();
        root.dataset.ngiLiveBound = "true";
        notifySync("동기화 중…", "warn");
        applyRefreshFeedback("loading");
      }
      try {
        /* Always the workspace-wide snapshot: 46 markets and their signals arrive
           together so later country selections are served locally. */
        const data = await fetchIntelligence("");
        if (requestId !== requestSequence) return data;
        if (!Array.isArray(data.trends)) throw new Error("Invalid intelligence response");
        currentData = data;
        lastGlobalPayload = data;
        root.__nexusCurrentData = data;
        sessionGlobalSnapshots.set(workspaceId, data);
        window.__nexusLastGlobalPayload = data;
        if (forceLiveFetch) regionCache.clear();
        const selection = currentRegion || normalizedRegion;
        if (selection) regionCache.set(selection, data);
        render(root, data, selectTrend, pipeline, selection, (nextRegion) => load(nextRegion), fetchEvidence);
        window.NEXUS_I18N?.apply(root);
        bindEarlyControls();
        root.dataset.ngiLiveBound = "true";
        root.querySelector("[data-open-operations]")?.addEventListener("click", () => onNavigate?.("operations"));
        /* Quick actions reuse the workspace router, so the first screen ends in the next real task. */
        root.querySelectorAll("[data-quick-view]").forEach((button) => button.addEventListener("click", () => { if (button.disabled) return; onNavigate?.(button.dataset.quickView); }));
        root.querySelector("[data-quick-detail]")?.addEventListener("click", () => {
          const drawer = root.querySelector("[data-intel-drawer]");
          if (!drawer) return;
          drawer.open = true;
          drawer.scrollIntoView({ block: "start" });
          drawer.querySelector("summary")?.focus({ preventScroll: true });
        });
        const configuredMarkets = new Set(Object.keys(NEXUS_MARKET_COORDINATES));
        root.querySelectorAll("[data-map-country]").forEach((point) => {
          const selectCountry = (event) => {
            event?.stopPropagation?.();
            const code = String(point.dataset.mapCountry || "").toUpperCase();
            if (!configuredMarkets.has(code)) { selectUnconfiguredMarket(code); return; }
            load(code);
          };
          point.addEventListener("click", selectCountry);
          point.addEventListener("keydown", (event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); event.stopPropagation(); selectCountry(event); } });
        });
        applyRefreshFeedback("done", { asOf: data.as_of || "" });
        notifySync("동기화 완료", "ok");
        const liveStatus = root.querySelector(".ngi-header .ngi-live");
        if (liveStatus && data.as_of) liveStatus.innerHTML = `<i aria-hidden="true"></i>${esc(tr("실시간 업데이트"))} · ${esc(data.as_of)}`;
        return data;
      } catch (error) {
        if (requestId !== requestSequence) return null;
        /* Keep the already painted dashboard or cached snapshot on a slow/failed sync. */
        notifySync("실시간 동기화 지연 · 표시 중인 화면 유지", "warn");
        applyRefreshFeedback("warn");
        const errorBox = document.createElement("div");
        errorBox.className = "ngi-error";
        errorBox.setAttribute("role", "alert");
        const heading = document.createElement("strong");
        heading.setAttribute("data-i18n", "트렌드 데이터를 불러오지 못했습니다.");
        heading.textContent = window.NEXUS_I18N?.translate?.("트렌드 데이터를 불러오지 못했습니다.") || "트렌드 데이터를 불러오지 못했습니다.";
        const message = document.createElement("p");
        message.textContent = error.message;
        const retry = document.createElement("button");
        retry.type = "button";
        retry.setAttribute("data-retry", "");
        retry.setAttribute("data-i18n", "다시 시도");
        retry.textContent = window.NEXUS_I18N?.translate?.("다시 시도") || "다시 시도";
        retry.addEventListener("click", () => load(normalizedRegion, { initial: true }));
        errorBox.append(heading, message, retry);
        if (root.querySelector(".ngi-shell")) {
          /* The dashboard is already on screen: surface the delay as one inline
             strip above the map instead of tearing the whole first screen down. */
          errorBox.className = "ngi-sync-notice";
          const map = root.querySelector(".ngi-market-map");
          if (map && !map.querySelector(".ngi-sync-notice")) map.prepend(errorBox);
        } else {
          root.replaceChildren(errorBox);
        }
        window.NEXUS_I18N?.apply(errorBox);
        throw error;
      }
    };
    root.__nexusRefreshIntelligence = () => { cacheBypassed = true; const liveRegion = String(root.__nexusCurrentRegion ?? currentRegion ?? "").toUpperCase(); try { window.sessionStorage.removeItem(intelligenceCacheKey(workspaceId)); } catch (_) {} try { window.sessionStorage.removeItem(intelligenceRegionCacheKey(workspaceId, liveRegion)); } catch (_) {} notifySync("동기화 중…", "warn"); return load(liveRegion, { initial: true, skipCache: true, keepPainted: true, refresh: true }).catch(() => null); };
    /* 수집 대시보드: 수집 데이터 필터(이미 받은 데이터만 다시 계산) + 직접 조회(NAVER DataLab, 저장 안 함) */
    root.__ngdCtx = { baseUrl, accessToken, data: () => currentData };
    if (!root.__ngdBound) { root.__ngdBound = true;
    /* 통합 분석: 수집 데이터 필터(이미 받은 데이터만 다시 계산) + 직접 조회(NAVER DataLab, 저장 안 함) */
    const NGD_DEFAULT = (() => { const d = new Date(); const p = (n) => String(n).padStart(2, "0"); const t = `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`; return { q: "", inc: "", exc: "", from: t, to: t, country: "", off: [], gran: "day", hide: [], tab: "volume", win: "24" }; })();
    const ngdRead = () => { try { return { ...NGD_DEFAULT, ...JSON.parse(root.dataset.ngdFilter || "{}") }; } catch (_) { return { ...NGD_DEFAULT }; } };
    const ngdApply = (filter) => {
      root.dataset.ngdFilter = JSON.stringify(filter);
      const body = root.querySelector("[data-ngd-body]");
      if (body && typeof root.__ngdBuild === "function") { body.innerHTML = root.__ngdBuild({ ...NGD_DEFAULT, ...filter }); window.NEXUS_I18N?.apply?.(body); }
      const bar = root.querySelector("[data-ngd-filterbar]");
      if (bar) bar.hidden = false;
    };
    const ngdFromDom = () => {
      const f = { ...ngdRead() };
      root.querySelectorAll("[data-ngd-field]").forEach((el) => { f[el.getAttribute("data-ngd-field")] = String(el.value || "").trim(); });
      f.off = [...root.querySelectorAll("[data-ngd-ch]")].filter((el) => !el.checked).map((el) => el.getAttribute("data-ngd-ch"));
      return f;
    };
    const ngdPad = (n) => String(n).padStart(2, "0");
    const ngdYmd = (d) => `${d.getFullYear()}-${ngdPad(d.getMonth() + 1)}-${ngdPad(d.getDate())}`;
    const ngdTt = (copy) => window.NEXUS_I18N?.translate?.(copy) || copy;
    const ngdSetHist = (html) => {
      root.__ngdHistHtml = html;
      const box = root.querySelector("[data-ngd-hist]");
      if (box) { box.innerHTML = html; box.hidden = !html; window.NEXUS_I18N?.apply?.(box); }
    };
    const ngdMarkDirty = (on) => root.querySelectorAll("[data-ngd-run]").forEach((b) => b.classList.toggle("is-dirty", on));
    const ngdHistMarkup = (res, asIndex) => {
      const series = Array.isArray(res?.series) ? res.series : [];
      const num = (n) => (n === null || n === undefined ? "\u2014" : Number(n).toLocaleString());
      const peakTotal = Number(res?.peak?.total) || 0;
      const avgLabel = { day: ngdTt("일평균"), week: ngdTt("주평균"), month: ngdTt("월평균") }[res?.granularity] || ngdTt("일평균");
      const top = res?.top_source;
      const topShare = top && res.total_observations ? Math.round((top.count / res.total_observations) * 100) : null;
      const cards = `<div class="ngd-hist-cards">
        <div class="ngd-hist-card"><small>${esc(ngdTt("총 수집 관측 건수"))}</small><b>${esc(num(res?.total_observations))}</b></div>
        <div class="ngd-hist-card"><small>${esc(ngdTt("피크 구간"))}</small><b>${esc(res?.peak?.bucket || "\u2014")}</b><span>${esc(res?.peak ? num(res.peak.total) : "")}</span></div>
        <div class="ngd-hist-card"><small>${esc(avgLabel)}</small><b>${esc(num(res?.average_per_bucket))}</b></div>
        <div class="ngd-hist-card"><small>${esc(ngdTt("최다 출처"))}</small><b>${esc(top?.name || "\u2014")}</b><span>${top ? esc(num(top.count)) + (topShare !== null ? " \u00b7 " + topShare + "%" : "") : ""}</span></div>
      </div>`;
      const W = 800, H = 200, padL = 46, padB = 24, padT = 10;
      const n = Math.max(1, series.length); const bw = (W - padL) / n; const ymax = asIndex ? 100 : Math.max(1, peakTotal);
      const bars = series.map((pt, i) => {
        const x = padL + i * bw + bw * 0.15; const w = Math.max(1, bw * 0.7);
        if (pt.total === null || pt.total === undefined) return `<g><title>${esc(pt.bucket)} \u00b7 ${esc(ngdTt("알 수 없음(수집 없음)"))}</title><line class="hb-unk" x1="${x.toFixed(1)}" x2="${(x + w).toFixed(1)}" y1="${H - padB}" y2="${H - padB}"/></g>`;
        const v = asIndex && peakTotal ? (pt.total / peakTotal) * 100 : pt.total; const h = Math.max(1, ((H - padB - padT) * v) / ymax);
        return `<g><title>${esc(pt.bucket)} \u00b7 ${esc(num(pt.total))}${asIndex ? " (" + Math.round(v) + ")" : ""}</title><rect class="hb-bar" x="${x.toFixed(1)}" y="${(H - padB - h).toFixed(1)}" width="${w.toFixed(1)}" height="${h.toFixed(1)}" rx="2"/></g>`;
      }).join("");
      const pick = [0, Math.floor((series.length - 1) / 2), series.length - 1].filter((v, i, a) => series.length && a.indexOf(v) === i);
      const xl = pick.map((i) => `<text class="hb-lab" x="${(padL + i * bw + bw / 2).toFixed(1)}" y="${H - 6}" text-anchor="middle">${esc(String(series[i].bucket).slice(5))}</text>`).join("");
      const chart = series.length ? `<svg class="ngd-hist-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(ngdTt("수집 관측 건수"))}"><text class="hb-lab" x="${padL - 6}" y="${padT + 8}" text-anchor="end">${esc(asIndex ? "100" : num(ymax))}</text><text class="hb-lab" x="${padL - 6}" y="${H - padB}" text-anchor="end">0</text><line class="hb-axis" x1="${padL}" x2="${W}" y1="${H - padB}" y2="${H - padB}"/>${bars}${xl}</svg>` : "";
      const totals = Object.entries(res?.source_totals || {}).slice(0, 6);
      const sum = Number(res?.total_observations) || 0;
      const srcList = totals.length ? `<ul class="ngd-hist-src">${totals.map(([name, c]) => `<li><span>${esc(name)}</span><b>${esc(num(c))}</b>${sum ? `<small>${Math.round((c / sum) * 100)}%</small>` : ""}</li>`).join("")}</ul>` : "";
      const warn = res?.truncated ? `<p class="ngd-hist-note is-err">${esc(ngdTt("조회 건수가 많아 일부만 집계했습니다."))}</p>` : "";
      return `<div class="ngd-hist-head"><strong>${esc(ngdTt("수집 관측 건수"))}</strong><span>${esc(res?.from || "")} ~ ${esc(res?.to || "")}</span><label class="ngd-switch"><span>${esc(ngdTt("지수로 보기(피크=100)"))}</span><input type="checkbox" data-ngd-idx${asIndex ? " checked" : ""}><i></i></label></div>${cards}${chart}${srcList}${warn}<p class="ngd-hist-note">${esc(ngdTt("언급량이 아니라 우리가 수집한 신호(행) 수입니다. 수집이 없던 구간은 0이 아니라 '알 수 없음'입니다."))}</p>`;
    };
    const ngdRun = async () => {
      const f = ngdFromDom();
      const pend = root.querySelector("[data-ngd-gran-pend].is-on"); if (pend) f.gran = pend.getAttribute("data-ngd-gran-pend");
      const local = !!root.querySelector("[data-ngd-local]")?.checked;
      ngdMarkDirty(false);
      if (local) {
        const t = ngdYmd(new Date()); f.from = t; f.to = t;
        root.querySelectorAll('[data-ngd-field="from"], [data-ngd-field="to"]').forEach((el) => { el.value = t; });
        ngdApply(f);
        ngdSetHist(`<p class="ngd-hist-note">${esc(ngdTt("오늘 가져온 데이터만 분석 중입니다. 서버를 다시 부르지 않습니다."))}</p>`);
        return;
      }
      ngdApply(f);
      if (sampleData && typeof sampleData === "object") { ngdSetHist(`<p class="ngd-hist-note">${esc(ngdTt("샘플 데이터에서는 서버 조회를 하지 않습니다."))}</p>`); return; }
      const to = f.to || ngdYmd(new Date());
      const floor = ngdYmd(new Date(new Date(to + "T00:00:00").getTime() - 91 * 86400000));
      const from = (!f.from || f.from < floor) ? floor : f.from;
      const seq = (root.__ngdRunSeq = (root.__ngdRunSeq || 0) + 1);
      ngdSetHist(`<p class="ngd-hist-note">${esc(ngdTt("서버에서 조회 중…"))}</p>`);
      try {
        const url = new URL(baseUrl + "/history", window.location.origin);
        url.searchParams.set("from", from); url.searchParams.set("to", to); url.searchParams.set("granularity", f.gran || "day");
        if (/^[A-Za-z]{2,8}$/.test(String(f.country || ""))) url.searchParams.set("region", String(f.country).toUpperCase());
        if (f.q) url.searchParams.set("q", f.q);
        const resp = await fetchWithDeadline(url.toString(), { credentials: "include", headers: { Accept: "application/json", Authorization: "Bearer " + accessToken } });
        if (!resp.ok) throw new Error("history " + resp.status);
        const res = await resp.json();
        if (seq !== root.__ngdRunSeq) return;
        root.__ngdHist = { res };
        ngdSetHist(ngdHistMarkup(res, false));
      } catch (_) {
        if (seq === root.__ngdRunSeq) ngdSetHist(`<p class="ngd-hist-note is-err">${esc(ngdTt("조회하지 못했습니다. 잠시 뒤 다시 시도해 주세요."))}</p>`);
      }
    };
    root.addEventListener("input", (event) => {
      const t = event.target;
      if (!t.closest) return;
      if (t.closest("[data-ngd-idx]")) { if (root.__ngdHist?.res) ngdSetHist(ngdHistMarkup(root.__ngdHist.res, !!t.checked)); return; }
      if (t.closest("[data-ngd-field], [data-ngd-ch], [data-ngd-local]")) { ngdMarkDirty(true); return; }
      const pick = t.closest("[data-ngd-pick]");
      if (pick) {
        const set = root.__ngdSel instanceof Set ? root.__ngdSel : (root.__ngdSel = new Set());
        const idx = Number(pick.getAttribute("data-ngd-pick"));
        if (pick.checked) set.add(idx); else set.delete(idx);
        root.querySelectorAll(`[data-ngd-pick="${idx}"]`).forEach((el) => { el.checked = pick.checked; });
        const label = null; root.querySelectorAll("[data-ngd-bulk-count]").forEach((lab) => { lab.textContent = (root.__ngdSel instanceof Set && root.__ngdSel.size) ? `${root.__ngdSel.size}${(window.NEXUS_I18N?.translate?.("개 선택") || "개 선택")}` : (window.NEXUS_I18N?.translate?.("제작할 항목을 골라 주세요") || "제작할 항목을 골라 주세요"); });
        const tt = (copy) => window.NEXUS_I18N?.translate?.(copy) || copy;
        if (label) label.textContent = set.size ? `${set.size}${tt("개 선택")}` : tt("제작할 항목을 골라 주세요");
        root.querySelectorAll("[data-ngd-bulk-run]").forEach((run) => { run.disabled = !set.size; });
        return;
      }
      const hide = t.closest("[data-ngd-hide]");
      if (hide) {
        const f = ngdRead(); const id = hide.getAttribute("data-ngd-hide");
        f.hide = hide.checked ? f.hide.filter((x) => x !== id) : [...new Set([...f.hide, id])];
        ngdApply(f); return;
      }
      if (t.closest("[data-ngd-lookup-form] [name=q]")) root.__ngdLookupQuery = String(t.value || "");
    });
    root.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && event.target?.closest?.("[data-ngd-field]")) { event.preventDefault(); ngdRun(); }
    });
    root.addEventListener("click", (event) => {
      if (event.target.closest("[data-ngd-run]")) { ngdRun(); return; }
      const granBtn = event.target.closest("[data-ngd-gran-pend]");
      if (granBtn) {
        granBtn.parentElement.querySelectorAll("[data-ngd-gran-pend]").forEach((b) => b.classList.toggle("is-on", b === granBtn));
        ngdMarkDirty(true);
        return;
      }
      if (event.target.closest("[data-ngd-reset]")) {
        root.querySelectorAll("[data-ngd-field]").forEach((el) => { el.value = ""; });
        root.querySelectorAll("[data-ngd-ch]").forEach((el) => { el.checked = true; });
        root.querySelectorAll("[data-ngd-local]").forEach((el) => { el.checked = false; });
        ngdApply({ ...NGD_DEFAULT, tab: ngdRead().tab });
        ngdSetHist(""); ngdMarkDirty(false);
        return;
      }
      const act = event.target.closest("[data-ngd-act]");
      if (act) {
        const spec = String(act.getAttribute("data-ngd-act") || "");
        const at = spec.indexOf(":"); const kind = spec.slice(0, at); const value = spec.slice(at + 1);
        const f = ngdFromDom();
        if (kind === "tab") f.tab = value;
        else if (kind === "gran") f.gran = value;
        else if (kind === "win") f.win = value;
        else if (kind === "preset") {
          const from = root.querySelector('[data-ngd-field="from"]'), to = root.querySelector('[data-ngd-field="to"]');
          if (value === "all") { f.from = ""; f.to = ""; } else { const now = new Date(); f.to = ngdYmd(now); f.from = ngdYmd(new Date(now.getFullYear(), now.getMonth(), now.getDate() - (Number(value) - 1))); }
          if (from) from.value = f.from; if (to) to.value = f.to;
          ngdMarkDirty(true);
          return;
        }
        ngdApply(f);
        return;
      }
      const syncPicks = () => {
        const set = root.__ngdSel instanceof Set ? root.__ngdSel : (root.__ngdSel = new Set());
        root.querySelectorAll("[data-ngd-pick]").forEach((el) => { el.checked = set.has(Number(el.getAttribute("data-ngd-pick"))); });
        const label = null; root.querySelectorAll("[data-ngd-bulk-count]").forEach((lab) => { lab.textContent = (root.__ngdSel instanceof Set && root.__ngdSel.size) ? `${root.__ngdSel.size}${(window.NEXUS_I18N?.translate?.("개 선택") || "개 선택")}` : (window.NEXUS_I18N?.translate?.("제작할 항목을 골라 주세요") || "제작할 항목을 골라 주세요"); });
        const t = (copy) => window.NEXUS_I18N?.translate?.(copy) || copy;
        if (label) label.textContent = set.size ? `${set.size}${t("개 선택")}` : t("제작할 항목을 골라 주세요");
        root.querySelectorAll("[data-ngd-bulk-run]").forEach((run) => { run.disabled = !set.size; });
      };
      if (event.target.closest("[data-ngd-bulk-clear]")) { root.__ngdSel = new Set(); syncPicks(); return; }
      if (event.target.closest("[data-ngd-bulk-all]")) {
        const set = root.__ngdSel instanceof Set ? root.__ngdSel : (root.__ngdSel = new Set());
        root.querySelectorAll(".ngd-posts [data-ngd-pick]").forEach((el) => set.add(Number(el.getAttribute("data-ngd-pick"))));
        syncPicks(); return;
      }
      const bulkRun = event.target.closest("[data-ngd-bulk-run]");
      if (bulkRun) {
        const ids = [...(root.__ngdSel instanceof Set ? root.__ngdSel : [])].slice(0, 10);
        if (!ids.length || typeof root.__ngiSelectHandler !== "function") return;
        const t = (copy) => window.NEXUS_I18N?.translate?.(copy) || copy;
        const status = (bulkRun.closest("[data-ngi-pane]") || root).querySelector("[data-ngd-bulk-status]");
        bulkRun.disabled = true;
        (async () => {
          let pending = 0, approved = 0, failed = 0, lastError = "";
          for (let i = 0; i < ids.length; i += 1) {
            const trend = Array.isArray(root.__ngdTrendsRef) ? root.__ngdTrendsRef[ids[i]] : null;
            if (!trend) { failed += 1; continue; }
            if (status) status.textContent = `${i + 1}/${ids.length} ${t("요청 중…")}`;
            let result = null;
            try { result = await root.__ngiSelectHandler(trend, { bulk: true, last: i === ids.length - 1 }); } catch (error) { result = { ok: false, error: String(error && error.message || error) }; }
            if (result && result.ok) { if (result.status === "approved") approved += 1; else pending += 1; } else { failed += 1; if (result && result.error) lastError = result.error; }
          }
          if (status) status.textContent = `${t("요청 결과")}: ${t("승인 대기")} ${pending} · ${t("바로 승인됨")} ${approved} · ${t("실패")} ${failed}${lastError ? ` (${lastError})` : ""}${approved ? ` — ${t("승인된 항목은 다시 선택하면 Studio로 넘어갑니다.")}` : ""}`;
          if (!failed) root.__ngdSel = new Set();
          syncPicks();
        })();
        return;
      }
      const make = event.target.closest("[data-ngd-make]");
      if (make) {
        const picked = Array.isArray(root.__ngdTrendsRef) ? root.__ngdTrendsRef[Number(make.getAttribute("data-ngd-make"))] : null;
        if (picked && !picked.topic_ko) {
          try { const kt = koreanTrendTitle(picked); if (kt && kt.translated && kt.ko) picked.topic_ko = kt.ko; } catch (_) {}
        }
        if (picked && typeof root.__ngiSelectHandler === "function") root.__ngiSelectHandler(picked);
        return;
      }
      const setter = event.target.closest("[data-ngd-set]");
      if (setter) {
        const spec = String(setter.getAttribute("data-ngd-set") || "");
        const at = spec.indexOf(":");
        const field = root.querySelector(`[data-ngd-field="${spec.slice(0, at)}"]`);
        if (!field) return;
        const value = spec.slice(at + 1);
        field.value = String(field.value) === value ? "" : value;
        ngdApply(ngdFromDom());
        return;
      }
      const fill = event.target.closest("[data-ngd-lookup-fill]");
      if (fill) {
        const input = root.querySelector("[data-ngd-lookup-form] [name=q]");
        const topics = [...new Set((Array.isArray(root.__ngdCtx.data()?.trends) ? root.__ngdCtx.data().trends : []).map((item) => String(item.topic || "").trim()).filter(Boolean))].slice(0, 3);
        if (input) { input.value = topics.join(", "); root.__ngdLookupQuery = input.value; }
      }
    });
    root.addEventListener("submit", async (event) => {
      const form = event.target.closest && event.target.closest("[data-ngd-lookup-form]");
      if (!form) return;
      event.preventDefault();
      const translate = (copy) => window.NEXUS_I18N?.translate?.(copy) || copy;
      const escHtml = (value) => String(value).replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
      const out = root.querySelector("[data-ngd-lookup-result]");
      const submit = form.querySelector("[type=submit]");
      const keywords = [...new Set(String(form.elements.q.value || "").split(/[,，]/).map((word) => word.trim().slice(0, 100)).filter(Boolean))].slice(0, 5);
      root.__ngdLookupQuery = String(form.elements.q.value || "");
      if (!keywords.length) { out.textContent = translate("조회할 검색어를 입력하세요."); return; }
      const days = Math.max(1, Math.min(365, Number(form.elements.days.value) || 30));
      const pad = (n) => String(n).padStart(2, "0");
      const ymd = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
      const now = new Date();
      submit.disabled = true;
      out.textContent = translate("NAVER 검색 관심도를 조회하고 있습니다.");
      try {
        const response = await fetch(root.__ngdCtx.baseUrl + "/naver-datalab", {
          method: "POST", credentials: "include",
          headers: { Accept: "application/json", "Content-Type": "application/json", Authorization: "Bearer " + root.__ngdCtx.accessToken },
          body: JSON.stringify({
            keyword_groups: keywords.map((keyword) => ({ groupName: keyword, keywords: [keyword] })),
            start_date: ymd(new Date(now.getFullYear(), now.getMonth(), now.getDate() - (days - 1))), end_date: ymd(now), time_unit: "date"
          })
        });
        if (!response.ok) {
          const status = response.status;
          throw new Error(status === 404 ? "NAVER DataLab 조회가 비활성화되어 있습니다." :
            status === 503 ? "NAVER 조회 설정 또는 월간 사용 예산을 확인할 수 없습니다." :
            status === 422 ? "검색어 또는 조회 기간이 NAVER 요청 기준에 맞지 않습니다." :
            "NAVER 검색 관심도 조회에 실패했습니다. 잠시 후 다시 시도해 주세요.");
        }
        const payload = await response.json();
        const groups = (Array.isArray(payload.results) ? payload.results : []).filter((group) => Array.isArray(group.data) && group.data.length);
        let html;
        if (!groups.length) html = `<p class="ngd-empty">${escHtml(translate("선택한 검색어의 NAVER 관측 결과가 없습니다."))}</p>`;
        else {
          const colors = ["#6c4cf1", "#f59e0b", "#10b981", "#ef4444", "#3b82f6"];
          const periods = [...new Set(groups.flatMap((group) => group.data.map((point) => String(point.period || ""))))].sort();
          const w = 720, top = 16, bottom = 150, h = bottom - top;
          const x = (i) => periods.length === 1 ? w / 2 : i * w / (periods.length - 1);
          const lines = groups.map((group, gi) => {
            const byPeriod = new Map(group.data.map((point) => [String(point.period || ""), Math.max(0, Math.min(100, Number(point.ratio) || 0))]));
            const pts = periods.map((p, i) => byPeriod.has(p) ? `${x(i).toFixed(1)},${(bottom - byPeriod.get(p) / 100 * h).toFixed(1)}` : null).filter(Boolean);
            return `<polyline points="${pts.join(" ")}" fill="none" stroke="${colors[gi % colors.length]}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>`;
          }).join("");
          const xl = [0, Math.floor((periods.length - 1) / 2), periods.length - 1].filter((v, i, a) => a.indexOf(v) === i);
          const svg = `<svg class="ngd-chart" viewBox="0 0 ${w} 190" role="img">${[16, 83, 150].map((gy) => `<line x1="0" y1="${gy}" x2="${w}" y2="${gy}" class="ngd-grid"/>`).join("")}${lines}${xl.map((i) => `<text x="${x(i).toFixed(1)}" y="176" text-anchor="${i === 0 ? "start" : i === periods.length - 1 ? "end" : "middle"}" class="ngd-axis">${escHtml(periods[i].slice(5))}</text>`).join("")}</svg>`;
          const legend = groups.map((group, gi) => {
            const values = group.data.map((point) => Number(point.ratio) || 0);
            const last = values[values.length - 1], avg = values.reduce((a, b) => a + b, 0) / values.length;
            return `<li><i style="background:${colors[gi % colors.length]}"></i><span>${escHtml(group.title || keywords[gi] || "")}</span><b>${last.toFixed(1)}</b><small>${escHtml(translate("평균"))} ${avg.toFixed(1)}</small></li>`;
          }).join("");
          html = `${svg}<ul class="ngd-legend ngd-legend-wide">${legend}</ul><p class="ngd-note">${escHtml(translate("각 검색어 그룹의 최고 관심도를 100으로 표시한 상대지수입니다. 결과는 저장되지 않았습니다."))}</p>`;
        }
        root.__ngdLookupHtml = html;
        out.innerHTML = html;
      } catch (error) {
        out.textContent = translate(error.message);
      } finally {
        submit.disabled = false;
      }
    });
    } /* end once-per-root dashboard bindings */
    root.addEventListener("click", async (event) => {
      const button = event.target.closest("[data-naver-datalab]");
      if (!button || button.disabled) return;
      const region = currentRegion;
      const detail = button.closest("[data-map-detail]");
      const results = detail?.querySelector("[data-naver-results]");
      if (!region || !results || !currentData) return;
      const sourceTopics = [...new Set((Array.isArray(currentData.trends) ? currentData.trends : [])
        .filter((item) => String(item.country_code || item.region || "").toUpperCase() === region && isFreshSignal(item))
        .map((item) => String(item.topic || "").trim()).filter(Boolean))].slice(0, 5);
      if (!sourceTopics.length) return;
      const translate = (copy) => window.NEXUS_I18N?.translate?.(copy) || copy;
      const today = new Date();
      const localCalendarDate = (date) => [
        date.getFullYear(),
        String(date.getMonth() + 1).padStart(2, "0"),
        String(date.getDate()).padStart(2, "0")
      ].join("-");
      const endDate = localCalendarDate(today);
      const start = new Date(today.getFullYear(), today.getMonth(), today.getDate() - 29);
      const startDate = localCalendarDate(start);
      button.disabled = true;
      button.setAttribute("aria-busy", "true");
      button.textContent = translate("NAVER 조회 중…");
      results.textContent = translate("NAVER 검색 관심도를 조회하고 있습니다.");
      const providerStatus = detail?.querySelector("[data-naver-provider-status]");
      if (providerStatus) providerStatus.textContent = translate("NAVER 요청 진행 중");
      try {
        const response = await fetch(baseUrl + "/naver-datalab", {
          method: "POST", credentials: "include",
          headers: { Accept: "application/json", "Content-Type": "application/json", Authorization: "Bearer " + accessToken },
          body: JSON.stringify({
            keyword_groups: sourceTopics.map((topic) => { const keyword = topic.slice(0, 100).trim(); return { groupName: keyword, keywords: [keyword] }; }),
            start_date: startDate, end_date: endDate, time_unit: "date"
          })
        });
        if (!response.ok) {
          const status = response.status;
          throw new Error(status === 404 ? "NAVER DataLab 조회가 비활성화되어 있습니다." :
            status === 503 ? "NAVER 조회 설정 또는 월간 사용 예산을 확인할 수 없습니다." :
            status === 422 ? "검색어 또는 조회 기간이 NAVER 요청 기준에 맞지 않습니다." :
            "NAVER 검색 관심도 조회에 실패했습니다. 잠시 후 다시 시도해 주세요.");
        }
        const payload = await response.json();
        if (!results.isConnected || currentRegion !== region) return;
        const groups = Array.isArray(payload.results) ? payload.results : [];
        if (providerStatus) providerStatus.textContent = translate(groups.length ? "NAVER 조회 성공" : "NAVER 조회 완료 · 관측값 없음").replace("{count}", String(groups.length));
        results.replaceChildren();
        if (!groups.length) {
          results.textContent = translate("선택한 검색어의 NAVER 관측 결과가 없습니다.");
        } else {
          groups.forEach((group) => {
            const card = document.createElement("article");
            card.className = "ngi-naver-result";
            const heading = document.createElement("strong");
            heading.textContent = group.title || translate("검색어 그룹");
            card.appendChild(heading);
            const points = Array.isArray(group.data) ? group.data.slice(-8) : [];
            if (!points.length) {
              const empty = document.createElement("small");
              empty.textContent = translate("표시할 일별 관측값이 없습니다.");
              card.appendChild(empty);
            }
            points.forEach((point) => {
              const row = document.createElement("div");
              row.className = "ngi-naver-point";
              const label = document.createElement("span");
              label.textContent = String(point.period || "");
              const track = document.createElement("i");
              const bar = document.createElement("em");
              const ratio = Math.max(0, Math.min(100, Number(point.ratio) || 0));
              bar.style.width = ratio.toFixed(1) + "%";
              track.appendChild(bar);
              const value = document.createElement("b");
              value.textContent = ratio.toFixed(1);
              row.append(label, track, value);
              card.appendChild(row);
            });
            results.appendChild(card);
          });
        }
        const note = document.createElement("small");
        note.className = "ngi-naver-normalization";
        note.textContent = translate("각 검색어 그룹의 최고 관심도를 100으로 표시한 상대지수입니다. 결과는 저장되지 않았습니다.");
        results.appendChild(note);
      } catch (error) {
        if (results.isConnected && currentRegion === region) {
          results.textContent = translate(error?.message || "NAVER 검색 관심도 조회에 실패했습니다.");
          if (providerStatus) providerStatus.textContent = translate("NAVER 조회 실패");
        }
      } finally {
        // A request started for a previous market must not re-enable the
        // persistent button after the user has selected another market.
        if (button.isConnected && currentRegion === region) {
          button.disabled = false;
          button.removeAttribute("aria-busy");
          button.textContent = translate("NAVER 데이터 조회");
        }
      }
    });
    document.addEventListener("nexus:localechange", () => {
      applyRefreshFeedback(refreshFeedback.state, { asOf: refreshFeedback.asOf });
      root.querySelectorAll("h3[data-i18n], .ngi-kicker[data-i18n], .ngi-disclaimer[data-i18n]").forEach((node) => {
        const sourceText = node.dataset.i18n || "";
        if (sourceText) node.textContent = window.NEXUS_I18N?.translate?.(sourceText) || sourceText;
      });
      root.querySelectorAll("[data-i18n-aria-label]").forEach((node) => {
        const sourceLabel = node.dataset.i18nAriaLabel || "";
        if (sourceLabel) node.setAttribute("aria-label", window.NEXUS_I18N?.translate?.(sourceLabel) || sourceLabel);
      });
      root.querySelectorAll(".ngi-detail-loading[data-i18n], .ngi-loading-label[data-i18n], [data-gdelt-evidence][data-i18n]").forEach((status) => {
        const sourceLabel = status.dataset.i18n || status.textContent;
        status.textContent = window.NEXUS_I18N?.translate?.(sourceLabel) || sourceLabel;
      });
      root.querySelectorAll("[data-map-country]").forEach((node) => {
        const code = String(node.dataset.mapCountry || "").toUpperCase();
        const label = localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === code));
        const title = node.querySelector("title");
        if (title && label) title.textContent = label;
        if (node.hasAttribute("aria-label") && label) {
          node.setAttribute("aria-label", node.classList.contains("ngi-map-callout") ? label + " · " + (window.NEXUS_I18N?.translate?.("시장 분석 보기") || "시장 분석 보기") : label);
        }
      });
      const liveRegion = String(root.__nexusCurrentRegion ?? currentRegion ?? "").toUpperCase();
      const liveData = root.__nexusCurrentData || currentData;
      if (liveData && !root.querySelector('[data-map-detail][aria-busy="true"]')) {
        const detached = document.createElement("div");
        render(detached, liveData, selectTrend, pipeline, liveRegion, () => {}, async () => ({ items: [] }), root);
        const nextDetail = detached.querySelector("[data-map-detail]");
        const liveDetail = root.querySelector("[data-map-detail]");
        const nextWordCloud = detached.querySelector("[data-map-word-cloud]");
        const liveWordCloud = root.querySelector("[data-map-word-cloud]");
        const nextPropagationPanel = detached.querySelector("[data-propagation-panel]");
        const livePropagationPanel = root.querySelector("[data-propagation-panel]");
        if (nextDetail && liveDetail) {
          liveDetail.replaceWith(nextDetail);
          window.NEXUS_I18N?.apply(nextDetail);
        }
        if (nextWordCloud && liveWordCloud) liveWordCloud.replaceWith(nextWordCloud);
        if (nextPropagationPanel && livePropagationPanel) livePropagationPanel.replaceWith(nextPropagationPanel);
        applyTitleTranslations(root);
      } else if (liveRegion) {
        const heading = root.querySelector(".ngi-map-detail-head strong");
        const label = localizedCountryName(NEXUS_WORLD_COUNTRIES.find((item) => item.code === liveRegion));
        if (heading && label) heading.textContent = label;
      }
      window.NEXUS_I18N?.apply(root);
    });
    return load("", { initial: true });
  }
  const setAccessToken = (token) => {
    const next = String(token || "").trim();
    if (!next) return;
    applyRefreshedAccessToken?.(next);
    if (translationContext) translationContext.accessToken = next;
  };
  window.NexusGlobalIntelligence = { mount, render, setAccessToken };
  window.NEXUS_TREND_FILTER_METRICS = {
    FRESHNESS_WINDOWS: TREND_FRESHNESS_WINDOWS,
    MIN_VIEW_OPTIONS: TREND_MIN_VIEW_OPTIONS,
    trendPublishedMs, trendViewsCount, trendAgeHours, trendViewsPerHour,
    trendMatchesFreshness, trendMatchesMinViews, trendOutlierScore, summarizeTrendMetrics
  };
  window.NEXUS_REVENUE_OPPORTUNITY = { classify: opportunityOf, isMonetizable: isMonetizableTrend, badgeMarkup: opportunityBadgeMarkup };
})();