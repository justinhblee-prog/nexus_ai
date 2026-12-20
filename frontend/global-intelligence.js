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
  const number = (value) => value === null || value === undefined || value === "" ? "—" : Number.isFinite(Number(value))
    ? new Intl.NumberFormat(activeLocale(), { notation: "compact", maximumFractionDigits: 1 }).format(Number(value))
    : "—";
  const countLabel = (value, unitKey) => `${number(value)}${activeLocale() === "en" ? " " : ""}${tr(unitKey)}`;
  const signalCount = (value) => value === null || value === undefined || value === "" || !Number.isFinite(Number(value)) ? null : Number(value);
  const isFreshSignal = (trend) => trend?.stale !== true && String(trend?.source_status || "").trim().toLowerCase() === "success";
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
        <strong>${esc(code)}</strong>${badge ? `<b${growth ? "" : " class=\"is-score\""}>${esc(badge)}</b>` : ""}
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

  // Natural Earth country boundaries (178 ISO-coded countries/territories), sourced from datasets/geo-countries.
  const NEXUS_WORLD_COUNTRIES = [{"code":"ID","name":"Indonesia","d":"M845.7 311.8L847.7 311.4L843.0 315.7L845.7 311.8ZM826.6 267.6L827.3 269.1L825.1 269.5L830.6 278.1L827.5 277.7L822.1 293.3L818.5 295.2L817.7 292.0L806.3 291.3L802.6 280.3L803.7 275.0L807.1 278.6L818.2 276.6L821.8 266.8L826.6 267.6ZM891.6 290.0L891.6 311.5L889.3 307.5L885.9 308.8L885.2 305.2L886.8 305.1L884.9 304.3L886.6 304.5L883.5 299.3L872.1 294.1L871.8 291.1L869.2 294.9L866.6 290.6L872.1 288.4L867.5 288.9L863.7 286.1L867.8 282.5L872.2 283.8L872.8 289.3L875.9 292.6L882.9 286.2L891.6 290.0ZM805.3 307.3L792.3 303.8L794.6 300.8L802.6 304.1L808.4 302.6L817.7 307.1L818.4 310.3L805.3 307.3ZM832.9 284.3L832.3 281.3L835.6 277.0L844.2 278.6L847.7 275.8L845.3 280.1L833.8 280.6L835.2 286.0L842.9 283.9L836.9 287.4L841.4 295.9L837.7 297.1L835.0 290.3L834.6 300.0L832.6 300.3L829.9 290.6L832.9 284.3ZM780.4 275.3L786.0 279.1L784.8 280.8L788.2 280.5L787.1 283.7L789.9 284.8L790.4 290.6L791.3 288.9L794.5 291.3L793.7 300.9L790.4 301.0L784.2 294.6L774.4 275.6L764.5 262.9L770.9 264.0L780.4 275.3ZM835.5 314.4L830.4 313.0L835.5 314.4ZM824.0 308.8L821.8 310.6L824.0 308.8ZM831.1 309.9L824.2 311.1L828.6 310.0L827.5 308.1L831.1 309.9ZM841.7 308.8L832.8 310.3L841.7 308.8ZM821.2 308.8L819.8 310.7L817.9 308.3L821.2 308.8ZM823.1 293.7L823.0 292.0L823.1 293.7ZM775.8 286.8L774.1 284.6L775.8 286.8ZM786.2 278.7L784.6 277.7L786.2 278.7ZM786.5 278.3L785.1 278.0L786.5 278.3ZM784.7 276.9L783.4 276.0L784.7 276.9ZM768.0 273.4L765.8 272.0L768.0 273.4ZM842.8 316.4L841.2 317.4L842.8 316.4ZM844.2 308.6L842.3 309.6L844.2 308.6ZM847.6 308.6L845.4 309.2L847.6 308.6ZM852.3 307.0L849.4 307.9L852.3 307.0ZM885.9 306.3L882.3 309.3L885.9 306.3ZM865.8 305.3L864.2 307.9L865.8 305.3ZM816.8 304.3L813.0 304.7L816.8 304.3ZM873.6 303.1L872.5 301.8L873.6 303.1ZM834.9 301.0L834.7 302.8L834.9 301.0ZM874.3 301.8L873.6 299.4L874.3 301.8ZM870.0 299.0L869.0 301.2L870.0 299.0ZM841.1 297.7L839.7 299.2L841.1 297.7ZM842.1 298.7L840.7 300.1L841.8 295.9L842.1 298.7ZM853.4 292.9L850.0 292.1L853.4 292.9ZM863.5 293.2L855.1 291.9L859.8 290.6L863.5 293.2ZM800.8 290.8L798.9 292.1L799.1 289.9L800.8 290.8ZM850.9 287.4L848.2 287.5L850.9 287.4ZM862.2 287.6L860.3 287.6L862.2 287.6ZM848.1 287.3L845.4 287.6L848.1 287.3ZM880.1 287.2L876.2 286.7L880.1 287.2ZM796.6 289.9L795.9 291.7L792.0 287.9L794.2 286.3L796.6 289.9ZM856.0 286.7L853.8 286.8L856.0 286.7ZM843.1 285.6L841.1 286.2L843.1 285.6ZM863.7 284.0L862.2 284.5L863.7 284.0ZM878.8 285.0L876.0 283.5L878.8 285.0ZM855.2 283.9L853.7 282.5L855.2 283.9ZM864.7 282.2L861.7 282.0L864.7 282.2ZM772.0 278.1L769.6 276.7L772.0 278.1ZM854.6 282.1L855.7 274.1L854.5 278.3L857.6 276.2L856.1 278.8L858.1 280.7L855.3 279.9L856.8 284.4L854.6 282.1ZM857.5 273.2L856.3 274.8L857.5 273.2Z"},{"code":"MY","name":"Malaysia","d":"M783.5 260.7L787.4 265.5L789.7 276.9L783.0 273.5L779.7 268.5L778.2 259.2L780.9 262.7L783.5 260.7ZM819.9 265.1L824.4 258.1L827.0 260.0L826.3 262.0L831.3 263.7L828.2 265.2L829.3 266.9L821.8 266.8L818.2 276.6L807.1 278.6L804.6 276.1L809.4 276.9L809.6 272.4L813.9 270.9L816.6 266.2L818.4 268.1L819.5 265.1L820.4 267.1L819.9 265.1Z"},{"code":"CL","name":"Chile","d":"M306.9 339.3L311.4 356.9L313.9 357.5L309.5 363.4L310.2 370.9L306.5 375.4L304.1 384.6L306.0 394.7L302.2 403.3L303.2 409.1L300.8 412.5L299.6 422.4L300.4 428.3L302.4 428.9L299.8 429.6L301.9 431.2L300.9 435.9L295.6 445.3L300.1 453.4L309.9 454.5L303.2 455.9L302.0 459.8L298.7 458.2L301.7 455.9L299.0 458.6L296.4 457.3L301.2 455.4L295.3 455.9L295.2 453.6L298.5 455.0L298.7 452.8L294.7 452.3L293.7 450.0L295.7 448.2L294.3 449.6L292.5 447.5L294.8 447.9L293.4 446.7L294.9 443.7L293.1 443.7L294.7 441.6L292.7 440.4L296.6 440.3L292.4 439.3L294.3 439.0L294.1 436.4L289.7 435.8L293.4 433.0L295.2 435.4L298.3 428.7L296.4 427.5L299.2 418.4L295.8 419.8L294.6 417.3L296.6 411.9L295.3 405.0L301.0 392.4L305.4 352.3L304.5 342.1L306.9 339.3ZM309.3 462.8L300.0 461.8L308.3 461.7L305.1 459.6L307.4 458.0L304.2 457.9L307.2 455.0L309.4 455.6L309.3 462.8ZM311.1 465.5L305.5 463.9L309.9 463.2L308.2 463.6L311.1 465.5ZM311.4 464.3L310.1 463.2L313.7 463.8L311.4 464.3ZM304.7 463.7L302.7 463.3L304.7 463.7ZM305.8 463.4L307.9 463.3L305.8 463.4ZM301.0 460.4L302.8 461.0L301.0 460.4ZM304.3 458.9L303.3 460.5L304.3 458.9ZM298.5 460.4L295.5 458.9L298.5 460.4ZM296.6 457.9L292.4 456.0L296.6 457.9ZM293.4 450.1L291.8 450.0L293.4 450.1ZM293.6 449.7L292.6 448.5L293.6 449.7ZM291.1 446.1L292.9 442.6L293.1 446.7L292.6 444.7L291.1 446.1ZM293.1 442.2L291.6 441.9L293.1 442.2ZM291.3 442.5L290.1 440.5L291.3 442.5ZM290.9 440.4L292.4 440.6L290.9 440.4ZM293.3 440.1L295.0 439.9L293.3 440.1ZM295.2 431.1L293.7 430.7L295.2 431.1ZM296.2 429.0L298.0 428.8L296.2 429.0ZM293.5 424.7L295.7 419.8L295.8 424.1L293.5 424.7Z"},{"code":"BO","name":"Bolivia","d":"M306.9 339.3L309.2 322.8L306.7 317.6L318.3 313.4L319.4 321.1L332.0 327.1L332.9 335.2L337.9 335.3L340.4 341.8L338.4 348.1L335.9 345.2L328.5 346.4L326.0 355.0L322.4 354.2L321.3 357.1L316.0 353.5L311.7 357.1L306.9 339.3Z"},{"code":"PE","name":"Peru","d":"M306.9 339.3L304.5 342.1L289.1 329.9L280.6 308.6L274.6 301.4L275.5 293.8L277.0 292.7L276.4 296.1L280.4 298.0L282.4 292.6L290.1 286.5L289.9 281.7L297.4 289.4L305.4 290.4L303.5 293.9L305.6 295.7L297.5 298.4L294.4 306.4L299.5 314.5L304.1 312.6L303.8 317.8L306.7 317.6L309.2 322.8L306.9 339.3Z"},{"code":"AR","name":"Argentina","d":"M313.4 356.9L316.0 353.5L321.3 357.1L322.4 354.2L325.5 354.2L330.5 360.2L339.6 364.7L337.2 371.8L345.1 372.2L348.3 366.0L350.9 368.3L350.5 371.3L339.2 382.5L337.3 394.9L342.6 402.5L340.1 407.6L326.7 409.8L325.8 417.2L319.1 416.6L319.4 420.7L322.9 420.7L323.3 422.9L319.6 422.6L321.4 423.7L318.5 425.9L318.0 430.1L312.3 433.6L317.4 437.6L315.6 439.8L317.3 440.1L311.4 446.9L308.3 446.9L310.1 447.4L306.6 452.3L309.9 454.8L300.1 453.4L299.2 449.0L296.7 449.4L295.6 446.7L300.9 435.9L301.9 431.2L299.8 429.6L302.4 428.9L300.4 428.3L299.6 422.4L300.8 412.5L303.2 409.1L302.2 403.3L306.0 394.7L304.0 385.0L306.5 375.4L310.2 370.9L309.5 363.4L312.9 360.8L313.4 356.9ZM309.3 462.7L309.4 455.6L312.3 459.8L319.1 462.3L309.3 462.7ZM322.5 462.6L320.1 462.9L322.5 462.6Z"},{"code":"CY","name":"Cyprus","d":"M593.6 165.6L589.6 165.3L593.6 165.6Z"},{"code":"IN","name":"India","d":"M716.1 163.9L721.1 172.9L717.7 173.6L718.7 177.7L725.0 181.4L722.3 185.9L729.9 190.4L744.4 194.1L746.1 188.3L747.5 192.6L755.2 192.7L754.3 189.2L766.9 184.2L770.5 188.7L769.8 191.7L764.2 193.3L761.5 202.4L759.2 201.7L758.0 208.7L756.3 202.9L754.4 205.4L753.2 203.2L756.9 198.9L749.5 197.7L749.0 194.6L745.5 193.3L744.7 195.9L747.2 197.7L744.5 199.8L746.5 201.0L747.5 209.8L746.3 207.9L745.2 210.0L744.2 207.1L740.1 215.2L723.0 229.4L721.8 247.3L719.2 250.0L720.7 251.1L715.3 254.6L704.0 228.2L702.5 207.7L696.5 212.8L691.5 207.6L695.8 204.9L693.3 206.0L690.1 203.8L691.2 202.3L689.3 203.2L691.0 200.8L697.5 200.6L693.2 191.6L695.4 188.7L699.7 188.8L709.3 174.6L705.6 171.5L705.3 166.7L710.5 167.1L716.1 163.9ZM758.5 237.4L757.5 243.3L758.5 237.4Z"},{"code":"CN","name":"China","d":"M719.2 170.9L716.8 163.9L706.6 158.5L708.8 157.6L707.9 154.1L705.0 153.6L704.5 150.8L707.9 147.3L712.0 147.8L722.9 142.2L724.4 138.5L721.8 132.7L729.3 132.0L730.6 125.1L737.5 125.6L738.1 121.3L741.3 118.8L751.0 123.6L752.4 131.8L765.0 134.8L767.7 139.9L791.6 143.7L806.7 139.8L810.9 136.7L809.4 134.4L811.0 132.1L815.6 133.3L826.1 127.2L832.9 126.9L829.3 122.6L820.9 122.0L824.1 116.4L831.4 115.6L835.5 108.9L833.4 106.7L835.8 105.0L848.9 105.7L854.3 116.6L863.0 119.6L864.0 123.5L874.2 121.6L869.7 132.1L863.7 132.9L864.7 137.8L862.6 140.6L860.8 139.0L855.7 142.4L856.0 144.4L851.9 143.2L836.6 153.2L839.7 147.3L838.5 145.7L827.0 151.9L831.0 158.3L835.4 156.1L840.8 157.5L831.1 165.5L838.7 176.3L832.3 174.3L838.8 178.8L833.7 181.4L839.2 182.4L836.5 185.9L837.9 187.6L834.9 188.3L833.7 193.2L832.1 192.8L833.2 194.1L830.8 194.8L832.4 197.4L823.6 205.4L816.4 207.1L815.0 204.9L815.2 208.0L806.6 210.4L806.3 214.3L804.4 209.4L798.2 209.9L796.6 205.9L792.5 204.0L788.8 206.9L782.5 207.0L782.7 211.4L778.2 210.4L775.4 208.0L774.6 201.4L770.9 202.1L774.1 195.8L774.1 190.1L771.3 187.0L767.5 187.3L767.1 184.2L762.8 184.3L755.4 189.6L750.6 187.5L747.1 191.0L746.1 188.3L738.8 189.1L728.0 181.0L725.3 182.0L718.7 177.7L717.7 173.6L721.2 173.0L719.2 170.9ZM808.4 216.2L804.7 221.1L801.9 220.1L803.5 215.5L808.4 216.2ZM838.5 176.7L836.6 176.2L838.5 176.7Z"},{"code":"IL","name":"Israel","d":"M595.1 178.1L599.5 170.8L597.1 174.8L596.9 177.6L598.5 177.1L597.0 183.8L595.1 178.1Z"},{"code":"PS","name":"Palestine","d":"M597.2 175.6L598.8 174.2L598.5 177.1L596.9 177.6L597.2 175.6Z"},{"code":"LB","name":"Lebanon","d":"M597.5 171.8L601.2 166.7L597.5 171.8Z"},{"code":"ET","name":"Ethiopia","d":"M594.6 250.1L601.5 234.2L604.3 234.7L605.3 232.1L613.4 234.7L617.7 240.1L616.0 245.0L619.2 245.0L622.2 251.6L633.3 254.9L624.8 265.1L613.2 267.2L609.7 270.1L599.8 266.5L591.6 255.2L594.7 253.1L594.6 250.1Z"},{"code":"SS","name":"South Sudan","d":"M599.8 266.1L597.9 264.9L589.4 269.8L584.9 269.4L582.0 266.0L578.8 267.2L567.2 252.5L571.7 246.9L574.0 250.0L580.1 250.5L583.4 247.4L586.6 249.1L590.1 244.7L589.1 241.7L592.2 241.0L594.8 252.8L591.6 255.2L599.8 266.1Z"},{"code":"SO","name":"Somalia","d":"M629.1 259.7L635.9 250.1L635.9 244.1L642.5 242.2L642.8 247.0L633.2 266.6L615.4 287.0L613.8 272.0L629.1 259.7Z"},{"code":"KE","name":"Kenya","d":"M599.2 266.1L609.7 270.1L613.2 267.2L616.3 268.2L613.8 272.1L615.4 287.0L609.4 296.7L594.2 284.7L597.2 275.0L594.4 267.4L599.2 266.1Z"},{"code":"MW","name":"Malawi","d":"M597.1 319.7L596.0 325.5L599.7 330.7L597.9 338.1L595.1 334.0L595.8 329.6L590.7 326.4L593.5 316.4L591.5 312.5L595.3 313.6L597.1 319.7Z"},{"code":"TZ","name":"United Republic of Tanzania","d":"M591.4 312.5L586.0 309.7L582.0 302.1L581.7 296.1L585.6 291.9L584.7 284.9L594.4 284.7L604.6 291.5L608.9 296.9L607.7 301.4L609.9 304.6L610.3 314.6L612.3 316.1L604.1 320.2L597.1 319.7L595.3 313.6L591.4 312.5ZM609.8 302.3L609.2 300.3L609.8 302.3ZM610.1 299.3L610.7 297.6L610.1 299.3Z"},{"code":"SY","name":"Syria","d":"M599.3 173.0L601.7 168.2L599.2 163.6L601.8 159.5L617.6 158.1L614.7 161.0L613.8 167.5L602.3 174.4L599.3 173.0Z"},{"code":"FR","name":"France","d":"M349.7 274.4L348.3 273.7L350.2 262.4L356.5 267.6L353.6 273.5L349.7 274.4ZM507.0 112.3L522.8 119.3L516.5 128.4L518.9 127.7L519.1 134.5L521.4 135.5L517.2 138.9L511.0 137.2L507.4 141.2L496.0 138.9L497.0 130.5L498.6 132.4L496.9 128.1L486.8 120.8L496.2 120.4L494.6 116.8L501.1 117.7L507.0 112.3ZM331.1 233.5L329.9 232.2L331.1 233.5ZM655.0 351.2L653.4 351.0L655.0 351.2ZM523.8 141.7L526.3 139.1L525.6 144.4L523.8 141.7Z"},{"code":"SR","name":"Suriname","d":"M349.8 270.4L348.5 273.6L342.6 274.7L339.1 265.4L341.8 261.5L349.9 262.0L349.8 270.4Z"},{"code":"GY","name":"Guyana","d":"M343.1 275.0L336.6 277.5L334.0 275.2L334.2 266.9L329.5 261.7L333.3 253.0L337.5 257.0L337.0 260.3L338.0 258.6L341.2 261.2L338.7 267.6L343.1 275.0Z"},{"code":"KR","name":"South Korea","d":"M856.6 153.5L859.6 163.8L851.4 167.9L852.4 162.0L850.4 159.7L852.9 158.9L851.5 156.4L856.6 153.5ZM852.6 170.6L850.4 171.1L852.6 170.6Z"},{"code":"KP","name":"North Korea","d":"M856.6 153.5L848.2 156.7L846.3 155.2L849.0 153.5L848.5 150.4L845.5 148.6L851.9 143.2L856.0 144.4L855.7 142.4L861.4 139.1L863.1 141.4L860.3 146.2L854.2 149.9L856.6 153.5Z"},{"code":"MA","name":"Morocco","d":"M475.5 189.8L475.6 191.6L468.4 192.4L459.0 210.2L452.7 210.5L459.8 194.7L471.5 184.4L474.3 173.5L481.0 168.7L483.5 162.9L495.1 166.4L496.6 175.2L489.8 176.6L489.9 179.7L484.6 183.6L478.7 184.1L475.5 189.8Z"},{"code":"EH","name":"Western Sahara","d":"M475.5 189.8L475.9 195.3L466.6 195.3L466.6 203.7L463.5 205.8L463.8 210.8L452.9 210.8L452.6 212.6L452.7 210.5L459.0 210.2L468.4 192.4L475.6 191.6L475.5 189.8Z"},{"code":"CR","name":"Costa Rica","d":"M267.5 245.2L270.7 249.8L269.7 254.8L261.5 247.5L262.2 244.3L267.5 245.2Z"},{"code":"NI","name":"Nicaragua","d":"M261.9 244.7L256.5 238.4L264.2 232.3L269.1 231.7L267.6 245.6L261.9 244.7Z"},{"code":"CG","name":"Republic of the Congo","d":"M551.7 269.9L549.3 283.1L545.0 288.6L544.2 294.3L540.8 297.6L540.0 295.5L533.4 298.0L530.9 294.4L533.1 293.4L532.1 289.1L535.1 287.4L539.1 289.7L540.1 287.0L538.4 282.1L540.2 278.4L536.5 277.2L536.9 274.2L544.6 275.9L546.1 269.8L551.7 269.9Z"},{"code":"CD","name":"Democratic Republic of the Congo","d":"M551.7 269.9L553.9 264.4L562.0 267.7L571.0 263.6L578.8 267.2L582.3 266.0L585.8 269.7L586.9 274.4L583.2 278.6L580.2 289.7L582.0 302.3L585.4 308.5L578.8 312.1L578.8 319.6L580.7 322.4L582.8 321.6L582.7 325.9L575.5 319.7L561.8 318.6L560.5 305.5L554.2 304.6L553.8 307.9L548.9 308.2L546.0 300.9L534.0 300.7L536.4 296.5L540.0 295.5L540.8 297.6L544.2 294.3L545.0 288.6L549.3 283.1L551.7 269.9Z"},{"code":"BT","name":"Bhutan","d":"M751.3 188.5L754.5 188.9L755.8 192.4L746.8 192.2L748.8 188.2L751.3 188.5Z"},{"code":"UA","name":"Ukraine","d":"M588.2 108.9L593.9 108.1L598.9 114.7L611.4 117.2L611.1 121.6L606.0 125.7L597.7 127.4L597.2 130.0L588.3 128.2L590.7 127.0L588.2 124.9L588.6 127.0L582.3 129.7L582.4 131.7L578.3 130.9L580.4 127.6L583.7 127.7L580.9 122.6L576.6 120.9L569.2 123.4L561.5 121.1L567.0 114.1L565.6 110.5L584.8 111.8L588.2 108.9Z"},{"code":"BY","name":"Belarus","d":"M565.6 110.8L565.2 102.8L571.6 102.1L573.9 97.0L578.1 95.5L585.8 97.3L585.5 100.0L590.9 104.5L587.2 105.3L588.2 108.9L584.9 111.8L565.6 110.8Z"},{"code":"NA","name":"Namibia","d":"M545.8 376.0L542.5 371.8L540.3 356.0L532.7 338.5L557.8 341.1L569.5 339.6L565.6 342.5L558.3 342.0L558.3 354.1L555.5 354.2L555.5 375.5L550.5 377.1L547.4 374.2L545.8 376.0Z"},{"code":"ZA","name":"South Africa","d":"M555.5 363.3L557.5 370.4L560.2 370.3L564.0 365.1L570.7 366.5L580.7 354.9L586.5 355.3L588.9 366.2L585.6 370.1L591.3 370.8L583.5 384.8L575.3 392.4L554.6 396.5L550.9 394.5L550.8 387.0L545.7 376.1L547.4 374.2L550.5 377.1L555.5 375.5L555.5 363.3ZM580.5 377.1L577.1 377.1L575.0 379.6L576.0 381.7L581.0 380.4L580.5 377.1Z"},{"code":"OM","name":"Oman","d":"M655.8 195.1L656.9 194.1L655.8 195.1ZM656.6 198.7L666.1 207.8L660.7 214.3L660.6 218.5L652.9 225.1L647.5 226.3L644.4 218.5L652.7 215.2L654.0 202.1L656.6 198.7ZM663.6 213.1L662.9 214.6L663.6 213.1Z"},{"code":"UZ","name":"Uzbekistan","d":"M697.1 148.2L695.7 145.6L692.7 146.4L690.3 150.5L687.3 150.7L689.9 154.9L688.3 158.3L684.8 157.7L685.1 155.6L662.7 139.7L658.4 144.8L655.5 144.6L655.5 132.4L662.7 130.6L672.3 137.4L680.3 136.7L683.6 139.1L685.4 145.1L690.2 147.0L697.3 141.4L694.9 143.9L703.2 146.2L697.1 148.2Z"},{"code":"KZ","name":"Kazakhstan","d":"M742.6 118.9L738.1 121.3L737.5 125.6L730.6 125.1L729.3 132.0L721.8 132.7L724.4 138.5L722.9 141.7L706.1 138.2L704.2 141.0L697.9 139.9L690.2 147.0L685.4 145.1L683.6 139.1L680.3 136.7L672.3 137.4L662.7 130.6L655.5 132.4L655.5 144.6L650.3 141.2L645.7 143.2L646.5 140.0L642.4 138.5L639.5 133.8L643.2 134.0L641.6 132.9L642.8 131.1L647.9 131.3L647.4 126.1L636.7 128.0L629.1 121.1L631.4 114.9L635.5 116.1L634.9 113.8L641.0 110.0L648.4 110.9L651.4 114.1L670.5 113.3L670.8 111.1L666.6 109.4L672.5 106.0L669.4 102.8L691.5 97.9L696.7 98.3L697.7 102.3L704.8 102.4L703.9 104.5L713.6 101.1L712.5 102.6L722.3 113.3L731.8 112.6L742.6 118.9ZM676.1 130.5L677.7 129.0L675.7 127.8L674.5 129.3L676.1 130.5Z"},{"code":"TJ","name":"Tajikistan","d":"M697.1 148.2L692.5 150.5L704.5 150.8L708.8 157.6L699.0 159.9L697.1 154.0L692.6 158.5L688.3 158.6L689.9 154.9L687.5 150.5L695.5 145.5L697.1 148.2Z"},{"code":"LT","name":"Lithuania","d":"M573.9 97.1L571.6 102.1L565.6 103.0L558.5 95.8L569.1 94.5L573.9 97.1Z"},{"code":"BR","name":"Brazil","d":"M340.0 381.3L350.5 371.3L350.9 368.3L348.3 366.0L349.3 361.0L346.1 360.7L344.8 355.2L338.9 354.5L340.4 341.7L337.9 335.3L332.9 335.2L332.0 327.1L319.5 321.1L318.3 313.4L309.4 318.2L303.8 317.8L304.1 312.6L299.5 314.5L294.4 306.4L297.5 298.4L305.6 295.6L307.2 285.3L305.4 279.4L308.0 279.2L306.0 275.7L312.7 274.3L313.6 277.5L318.1 279.2L324.0 273.9L320.0 267.2L325.3 269.6L332.7 263.9L334.6 268.3L334.0 275.2L336.6 277.5L344.6 275.2L344.5 273.0L352.9 274.2L356.9 266.7L361.4 277.5L353.6 286.7L358.8 284.4L358.8 287.9L362.7 287.3L362.0 290.2L366.6 283.6L369.9 283.7L376.1 287.2L375.6 292.3L379.4 289.1L388.9 290.8L396.7 297.6L401.4 298.4L403.4 305.1L401.9 311.8L393.6 324.2L391.9 323.5L391.3 339.9L386.1 354.3L383.3 357.5L376.6 357.3L364.6 365.3L364.6 375.8L355.3 387.9L359.5 382.2L357.5 380.7L351.7 393.1L350.7 387.5L340.0 381.3ZM357.8 283.4L355.7 286.2L357.8 283.4ZM365.4 283.3L363.3 286.7L358.9 286.1L360.1 281.7L365.4 283.3ZM361.0 280.4L362.4 280.2L361.0 280.4ZM368.0 363.1L366.9 364.3L368.0 363.1Z"},{"code":"UY","name":"Uruguay","d":"M340.0 381.3L352.4 389.7L350.7 395.2L344.0 397.0L338.3 394.4L340.0 381.3Z"},{"code":"MN","name":"Mongolia","d":"M824.1 116.4L821.0 122.8L829.1 122.5L833.0 126.9L826.1 127.2L815.6 133.3L811.0 132.1L809.4 134.4L810.9 136.7L806.7 139.8L791.6 143.7L767.7 139.9L765.0 134.8L752.4 131.8L751.0 123.6L743.7 119.5L756.6 113.0L770.4 116.7L774.7 108.8L783.5 111.3L786.9 115.2L796.3 114.8L801.5 118.1L807.6 118.7L817.5 114.9L824.1 116.4Z"},{"code":"RU","name":"Russia","d":"M743.9 118.6L736.7 117.2L731.8 112.6L722.3 113.3L712.5 102.6L713.6 101.1L703.9 104.5L704.8 102.4L697.7 102.3L696.7 98.3L691.5 97.9L669.4 102.8L672.5 106.0L666.6 109.4L670.8 111.1L670.5 113.3L651.4 114.1L648.4 110.9L641.0 110.0L634.9 113.8L635.5 116.1L631.9 114.5L629.1 121.1L637.0 128.2L631.6 129.9L629.7 134.0L634.9 142.9L633.0 145.0L625.3 140.0L611.0 137.7L601.6 131.8L607.1 129.0L604.8 126.9L609.4 125.4L606.1 124.7L610.4 123.0L611.5 117.3L598.9 114.7L593.9 108.1L588.2 108.9L586.8 105.9L590.9 104.5L585.5 100.0L585.9 97.4L578.6 95.8L576.7 93.2L577.8 83.6L584.0 82.8L577.2 81.0L587.7 73.1L583.3 70.4L584.9 68.8L580.7 59.9L583.4 57.3L578.9 53.3L589.0 49.8L593.1 51.5L591.7 53.1L599.6 52.3L614.0 57.3L614.4 60.2L607.1 62.7L588.5 59.1L596.8 63.2L595.3 64.9L596.5 67.7L604.3 70.2L605.6 68.5L601.2 66.5L612.5 67.7L610.4 64.4L617.2 61.1L622.7 63.3L623.7 59.9L621.6 58.7L623.4 56.1L620.3 54.1L629.3 55.8L624.8 58.4L628.9 60.4L636.4 57.5L635.0 56.5L649.7 53.1L651.6 53.0L647.8 55.4L663.6 53.0L665.8 55.2L669.4 53.3L667.1 51.1L669.2 50.1L689.7 55.7L692.3 53.1L685.5 51.0L687.0 47.1L685.1 46.2L692.6 39.9L698.8 40.0L702.3 40.7L699.5 44.8L702.3 46.8L701.6 53.2L704.6 54.8L698.8 60.7L691.6 60.2L700.2 62.1L707.6 57.3L707.3 53.7L712.7 53.0L714.8 54.5L714.1 57.0L719.6 57.7L715.3 57.1L717.1 55.4L715.7 53.3L704.9 52.4L706.4 47.4L702.8 44.9L708.3 42.6L707.6 40.3L710.3 41.2L709.1 45.1L713.7 46.1L719.8 46.3L711.1 43.3L718.0 41.7L731.3 43.9L728.0 47.8L730.3 46.3L730.9 49.4L732.7 48.1L730.9 46.0L732.3 44.3L724.2 41.2L723.6 37.8L741.9 36.8L738.3 38.1L741.1 39.7L738.5 38.3L743.5 36.8L738.2 34.3L743.9 33.0L741.7 32.6L761.6 30.0L757.9 29.9L760.2 29.4L776.6 30.5L774.5 28.2L784.0 28.5L780.2 26.9L789.7 24.0L795.3 25.3L789.3 26.2L798.6 26.7L795.6 28.1L808.6 27.3L816.4 30.3L812.0 30.3L815.9 31.7L791.9 40.5L808.1 37.4L804.3 37.2L805.6 36.4L813.5 36.4L814.4 40.6L816.9 41.0L814.3 40.3L816.8 38.6L815.2 38.1L840.9 40.3L845.5 37.1L859.6 39.6L855.3 40.8L859.7 42.6L854.6 41.6L864.0 47.2L868.7 43.2L874.1 45.5L889.0 44.8L887.0 43.2L889.4 42.3L886.4 42.2L890.9 40.1L908.1 42.0L902.5 44.1L915.6 42.5L916.9 43.4L913.4 44.1L923.7 47.0L942.3 46.9L944.7 48.6L943.8 50.4L947.2 51.1L948.4 53.0L946.7 54.5L949.2 51.3L955.6 50.4L966.1 50.4L974.0 53.8L975.4 52.8L972.7 50.9L973.6 49.2L1000.0 53.0L1000.0 66.0L984.6 67.2L993.0 67.0L998.8 74.1L991.6 73.3L973.0 83.0L970.0 80.7L954.5 82.6L950.0 89.1L953.7 90.3L952.2 93.5L953.8 95.4L951.2 94.7L950.4 100.1L944.6 102.0L944.6 105.6L940.1 105.8L939.7 109.3L935.2 113.0L932.1 98.4L935.4 90.3L939.8 89.5L954.9 79.8L955.9 75.3L960.1 74.6L953.9 74.2L953.7 77.3L945.0 80.8L945.4 76.3L936.2 77.3L928.4 83.2L931.1 85.5L920.4 86.6L923.1 85.4L914.9 83.5L913.7 85.3L897.7 84.8L891.4 88.1L875.5 99.9L880.1 100.5L879.9 103.4L882.6 101.6L881.5 104.2L888.2 101.6L892.8 104.9L890.9 105.6L893.2 108.7L890.8 111.5L889.4 121.0L875.4 137.4L869.9 140.1L866.2 137.9L862.2 140.0L864.7 137.8L863.7 132.9L869.7 132.1L874.2 121.6L863.8 123.5L863.0 119.6L854.3 116.6L850.2 106.7L843.4 104.1L833.4 106.7L835.3 109.3L831.4 115.6L827.4 117.5L817.5 114.9L807.6 118.7L801.5 118.1L796.3 114.8L786.9 115.2L783.5 111.3L774.8 108.8L770.4 116.7L756.6 113.0L743.9 118.6ZM563.2 101.4L554.5 101.1L559.4 98.4L563.2 101.4ZM593.4 128.7L601.8 131.3L593.7 134.4L590.2 131.1L593.4 128.7ZM0.0 66.0L0.0 53.0L13.2 57.4L15.4 62.0L17.5 61.4L15.0 59.4L17.6 59.2L28.8 62.7L19.8 63.9L22.0 66.0L19.1 68.7L11.0 64.7L4.3 64.6L2.8 62.7L4.2 61.6L0.9 62.3L2.1 64.4L0.0 66.0ZM1000.0 44.6L999.5 46.6L996.2 46.2L1000.0 44.6ZM0.0 46.4L0.7 44.4L7.1 45.6L0.0 46.4ZM895.9 101.6L902.1 120.4L897.9 117.9L896.0 123.3L899.0 127.9L896.2 126.7L894.7 129.4L895.2 112.2L893.4 108.2L895.9 101.6ZM694.8 61.1L692.0 60.3L694.8 61.1ZM642.5 54.6L641.1 55.0L642.5 54.6ZM948.6 52.9L947.5 51.4L948.6 52.9ZM642.8 43.7L648.1 39.0L656.8 39.0L653.4 43.3L660.1 47.2L648.7 47.0L649.9 44.8L642.8 43.7ZM853.9 38.0L855.7 38.1L853.9 38.0ZM741.4 37.4L740.0 37.8L741.4 37.4ZM763.9 28.9L762.3 29.1L763.9 28.9ZM658.3 34.1L654.8 32.8L669.7 28.9L691.8 27.4L661.6 34.5L663.1 35.6L657.1 36.8L660.0 37.5L657.6 38.9L649.0 37.2L658.3 34.1ZM756.4 18.4L755.0 18.5L756.4 18.4ZM753.8 18.3L752.2 18.0L753.8 18.3ZM906.9 134.3L904.0 136.6L906.9 134.3ZM913.3 131.0L907.9 134.2L913.3 131.0ZM917.6 128.4L915.1 130.5L917.6 128.4ZM922.8 125.4L921.4 126.4L922.8 125.4ZM933.7 113.8L931.2 115.6L933.7 113.8ZM966.8 100.8L965.1 99.8L966.8 100.8ZM881.0 98.9L879.6 99.6L881.0 98.9ZM883.5 99.1L881.2 100.0L883.5 99.1ZM963.0 100.1L960.4 98.3L963.0 100.1ZM957.5 86.1L953.9 87.6L957.5 86.1ZM664.6 52.4L663.2 51.8L664.6 52.4ZM639.8 52.5L633.9 53.3L635.9 51.3L639.8 52.5ZM970.7 50.2L966.0 50.2L970.7 50.2ZM668.2 50.3L662.3 48.8L668.2 50.3ZM647.9 45.6L645.0 45.3L647.9 45.6ZM883.1 44.5L880.5 44.6L883.1 44.5ZM717.4 41.2L713.5 41.9L717.4 41.2ZM857.9 40.9L855.8 40.9L857.9 40.9ZM856.4 40.3L859.5 40.3L856.4 40.3ZM721.0 40.5L718.3 40.2L721.0 40.5ZM707.6 39.4L705.8 39.6L707.6 39.4ZM834.1 39.4L832.3 39.3L834.1 39.4ZM713.0 39.1L711.5 39.0L713.0 39.1ZM699.1 39.0L694.1 39.6L699.1 39.0ZM713.2 38.2L711.3 38.0L713.2 38.2ZM710.9 38.0L709.2 38.4L710.9 38.0ZM898.5 38.7L888.2 38.3L894.6 36.7L898.5 38.7ZM732.0 36.0L730.0 36.1L732.0 36.0ZM878.5 36.6L876.0 35.6L878.5 36.6ZM891.9 35.9L889.3 36.2L891.9 35.9ZM815.0 34.9L809.6 35.4L815.0 34.9ZM741.7 33.1L739.5 33.4L741.7 33.1ZM728.4 31.9L726.4 31.9L728.4 31.9ZM919.0 32.6L905.8 32.3L919.0 32.6ZM877.8 31.4L876.3 31.9L877.8 31.4ZM728.1 30.2L726.5 30.0L728.1 30.2ZM731.3 29.9L728.5 29.9L731.3 29.9ZM903.8 31.3L900.0 33.0L895.4 30.7L899.2 33.3L886.5 34.3L880.2 31.9L886.2 29.0L903.8 31.3ZM768.5 28.9L764.6 29.1L768.5 28.9ZM811.0 27.8L813.1 28.1L811.0 27.8ZM768.0 27.5L766.4 27.8L768.0 27.5ZM914.9 27.3L912.3 27.7L914.9 27.3ZM768.1 25.8L764.5 26.5L768.1 25.8ZM749.1 25.6L747.6 25.8L749.1 25.6ZM799.3 25.4L797.8 25.7L799.3 25.4ZM799.2 22.7L795.5 22.7L799.2 22.7ZM795.9 22.3L794.4 22.4L795.9 22.3ZM792.8 21.2L775.7 23.0L784.2 18.4L786.5 18.8L784.4 20.4L792.8 21.2ZM715.6 18.1L711.3 17.7L715.6 18.1ZM760.1 16.8L752.4 16.3L760.1 16.8ZM642.6 16.7L639.0 16.6L642.6 16.7ZM777.5 19.7L757.9 18.0L771.1 16.0L772.5 16.4L770.0 17.5L777.8 17.1L775.1 18.9L777.5 19.7ZM639.1 16.3L637.6 16.0L639.1 16.3ZM655.0 14.4L658.2 14.3L655.0 14.4ZM629.7 14.8L624.6 14.5L635.5 14.4L629.7 14.8ZM672.8 13.9L664.5 14.4L672.8 13.9ZM661.5 14.0L664.0 13.8L661.5 14.0ZM654.9 14.0L649.9 13.8L654.9 14.0ZM643.6 14.1L629.5 15.6L643.6 14.1ZM721.7 13.3L723.4 13.4L719.4 13.8L721.7 13.3ZM662.9 13.1L660.7 13.1L662.9 13.1ZM659.3 13.6L655.8 12.9L661.9 13.5L659.3 13.6ZM651.6 13.3L660.3 13.9L651.6 13.3ZM640.2 13.0L641.6 12.9L640.2 13.0ZM754.3 12.7L749.7 12.7L754.3 12.7ZM771.5 14.1L754.0 15.5L764.2 12.3L771.5 14.1ZM659.1 11.8L657.6 11.7L662.7 11.9L659.1 11.8ZM673.6 11.1L677.2 11.1L673.6 11.1ZM661.9 10.9L665.1 10.5L661.9 10.9ZM663.9 16.6L666.5 16.6L663.9 16.6ZM654.8 16.2L658.8 15.9L654.8 16.2ZM646.2 15.9L649.6 15.7L646.2 15.9ZM659.8 16.1L658.2 15.0L664.7 15.5L659.8 16.1ZM649.4 15.0L651.3 15.0L649.4 15.0ZM667.4 13.1L671.4 12.9L667.4 13.1ZM674.4 13.6L681.8 13.5L674.4 13.6ZM659.3 12.6L661.3 12.5L659.3 12.6ZM654.6 12.6L660.8 12.3L654.6 12.6ZM662.7 12.2L665.0 12.1L662.7 12.2ZM612.4 67.6L610.6 67.3L612.4 67.6ZM663.4 16.8L661.8 16.8L663.4 16.8ZM654.2 15.5L652.6 15.7L654.2 15.5ZM665.9 12.6L663.9 12.6L665.9 12.6ZM668.2 12.3L666.2 12.3L668.2 12.3ZM731.4 47.0L730.7 48.4L731.4 47.0Z"},{"code":"CZ","name":"Czechia","d":"M541.1 113.0L552.3 117.5L539.8 120.6L533.6 115.1L541.1 113.0Z"},{"code":"DE","name":"Germany","d":"M538.4 119.9L535.4 122.1L536.1 124.3L521.1 123.9L522.8 119.3L517.6 117.7L516.5 109.9L519.5 108.5L520.1 103.7L527.3 104.1L524.1 99.7L530.3 102.7L538.1 102.0L541.5 112.3L533.5 114.8L538.4 119.9ZM539.5 102.8L538.2 102.1L539.5 102.8ZM538.1 101.3L536.4 101.5L538.1 101.3Z"},{"code":"EE","name":"Estonia","d":"M567.5 89.8L565.2 85.4L578.3 84.8L576.0 90.9L567.5 89.8ZM564.5 87.7L560.7 88.4L564.5 87.7ZM561.9 86.4L564.0 86.6L561.9 86.4Z"},{"code":"LV","name":"Latvia","d":"M576.0 90.9L578.4 95.1L576.6 96.7L558.3 95.2L562.5 90.2L565.8 92.8L569.7 89.2L576.0 90.9Z"},{"code":"NO","name":"Norway","d":"M557.3 52.8L546.6 56.6L540.4 62.5L537.9 67.6L539.3 69.0L533.8 70.8L533.8 77.0L535.8 78.3L532.4 86.3L529.7 83.1L522.6 89.0L515.2 86.9L518.2 84.2L514.4 84.3L519.7 81.1L515.9 82.8L513.9 79.3L521.4 78.7L514.4 79.1L516.1 77.9L513.9 77.0L518.9 76.5L514.1 75.5L520.0 75.8L517.4 74.2L530.3 71.3L531.9 69.4L526.5 70.3L535.9 65.2L534.0 65.4L536.6 63.4L535.2 62.7L539.3 61.8L536.2 62.3L537.6 59.8L543.7 59.0L539.8 58.8L544.2 57.7L541.0 56.9L549.6 55.0L545.7 54.6L550.4 51.4L561.4 50.5L559.9 48.6L564.8 49.8L568.5 46.4L572.0 46.8L569.5 49.4L576.8 45.9L579.3 46.4L576.8 47.6L578.6 47.3L577.8 49.4L580.0 46.8L586.3 48.7L579.5 49.1L585.9 50.7L580.7 52.9L581.0 50.8L577.4 49.4L572.2 50.7L569.2 54.4L557.3 52.8ZM539.0 55.4L537.4 56.0L539.0 55.4ZM525.4 70.9L523.0 71.3L525.4 70.9ZM541.7 55.1L539.4 55.8L541.7 55.1ZM545.9 53.9L541.6 55.4L545.9 53.9ZM540.0 54.1L542.7 53.5L540.0 54.1ZM543.1 53.3L544.9 52.0L543.1 53.3ZM550.2 51.5L546.6 52.7L550.2 51.5ZM552.8 50.2L550.0 51.0L552.8 50.2ZM554.5 49.6L552.0 49.8L554.5 49.6ZM563.7 48.6L562.1 48.6L563.7 48.6ZM565.7 48.0L563.5 48.3L565.7 48.0ZM562.3 48.0L565.2 47.0L562.3 48.0ZM572.6 46.2L570.3 46.3L572.6 46.2ZM477.9 45.8L474.7 46.8L477.9 45.8ZM570.8 27.4L569.3 28.3L570.8 27.4ZM567.8 23.7L557.9 24.7L560.3 22.5L567.8 23.7ZM558.4 22.4L556.0 21.6L561.9 22.3L558.4 22.4ZM575.1 20.9L573.3 20.6L575.1 20.9ZM533.7 22.4L529.1 20.2L533.7 22.4ZM581.8 20.2L577.3 20.4L581.8 20.2ZM555.8 19.5L557.9 19.7L555.8 19.5ZM556.1 21.1L545.4 27.9L538.6 24.7L547.2 23.4L537.7 23.0L548.0 21.7L542.7 20.4L536.1 22.5L531.5 20.0L534.7 20.2L533.7 18.9L529.7 18.1L538.3 16.9L534.6 18.0L539.0 19.0L540.4 17.2L545.7 20.2L543.5 17.3L545.3 16.3L559.8 20.4L556.1 21.1ZM591.9 15.8L593.4 15.8L587.4 16.2L591.9 15.8ZM575.5 16.3L566.8 19.2L549.4 16.1L575.5 16.3Z"},{"code":"SE","name":"Sweden","d":"M557.3 52.8L565.7 56.4L567.1 63.5L560.5 63.8L557.4 70.2L549.1 72.8L547.7 80.5L553.0 83.6L544.9 87.3L547.1 87.8L544.0 95.7L535.6 98.0L535.9 94.2L530.9 86.2L535.8 78.3L533.8 77.0L533.3 71.9L539.3 69.0L537.9 67.6L540.4 62.5L544.9 57.9L557.3 52.8ZM547.6 91.6L545.6 95.3L547.6 91.6ZM552.9 89.8L550.4 92.9L552.9 89.8Z"},{"code":"FI","name":"Finland","d":"M580.4 52.9L579.6 55.6L583.4 57.3L580.7 59.9L584.9 68.8L583.3 70.4L587.7 73.1L586.8 74.5L577.0 81.2L563.6 83.4L564.1 81.6L559.5 80.8L559.7 72.1L570.7 66.3L565.8 62.0L565.7 56.4L557.3 52.8L569.2 54.4L572.2 50.7L577.4 49.4L581.0 50.8L580.4 52.9Z"},{"code":"VN","name":"Vietnam","d":"M798.7 232.7L798.4 228.2L788.5 217.5L791.5 215.2L790.6 213.0L786.4 212.3L784.6 206.0L788.8 206.9L792.5 204.0L800.0 210.3L796.2 211.8L793.4 218.5L802.6 230.9L804.1 238.6L802.8 243.8L796.5 246.0L796.3 248.8L794.8 247.5L796.0 249.6L793.9 248.2L795.0 250.4L790.9 252.9L792.0 248.4L790.1 246.9L794.9 245.7L793.9 242.9L798.7 240.5L798.7 232.7Z"},{"code":"KH","name":"Cambodia","d":"M798.7 232.7L798.7 240.4L793.9 242.9L794.9 245.7L786.5 245.4L784.2 237.4L785.9 234.4L794.6 235.3L798.7 232.7Z"},{"code":"LU","name":"Luxembourg","d":"M517.0 115.5L517.6 117.7L517.0 115.5Z"},{"code":"AE","name":"United Arab Emirates","d":"M656.3 196.5L653.1 206.5L646.0 205.4L643.3 201.6L649.7 201.7L656.3 196.5Z"},{"code":"BE","name":"Belgium","d":"M507.0 112.3L514.0 111.0L517.7 114.8L515.2 117.5L507.0 112.3Z"},{"code":"GE","name":"Georgia","d":"M615.4 141.0L611.3 137.3L625.4 140.0L629.7 144.8L616.1 144.3L615.4 141.0Z"},{"code":"MK","name":"North Macedonia","d":"M557.1 142.8L561.9 141.1L563.9 143.3L558.2 146.2L557.1 142.8Z"},{"code":"AL","name":"Albania","d":"M557.1 142.8L558.4 146.8L556.1 150.2L553.6 147.6L553.5 141.7L554.7 140.2L557.1 142.8Z"},{"code":"AZ","name":"Azerbaijan","d":"M625.0 144.7L629.2 145.5L629.0 142.7L632.9 145.0L634.9 142.9L640.0 148.2L637.5 148.5L635.0 154.3L633.3 149.9L629.2 152.7L625.0 144.7ZM628.2 152.7L624.4 149.9L628.2 152.7Z"},{"code":"TR","name":"Turkey","d":"M620.7 145.3L621.3 148.6L624.5 150.2L622.3 151.0L624.4 158.4L601.8 159.5L600.4 162.8L600.1 159.1L591.1 162.1L585.2 159.3L582.4 161.8L576.1 160.0L578.7 158.8L575.7 159.0L575.7 155.6L572.9 154.7L575.5 154.1L574.8 150.4L572.4 150.6L574.3 147.6L580.7 147.7L583.2 146.5L581.0 144.9L586.8 145.4L592.6 142.3L606.5 145.9L618.5 143.7L620.7 145.3ZM577.8 142.4L580.5 145.6L572.7 148.8L574.5 147.0L572.4 146.8L573.2 143.0L577.8 142.4Z"},{"code":"ES","name":"Spain","d":"M495.0 137.8L509.0 142.5L502.0 146.3L499.1 150.6L500.7 153.1L494.1 159.8L484.4 162.2L479.4 158.3L480.6 152.2L479.0 150.0L482.8 143.8L475.3 142.7L474.4 138.5L478.7 136.4L495.0 137.8ZM454.4 188.2L453.0 187.5L455.2 186.8L454.4 188.2ZM461.2 186.3L459.7 188.5L461.2 186.3ZM462.5 184.6L461.5 185.8L462.5 184.6ZM509.3 149.7L506.5 150.4L509.3 149.7ZM512.0 149.2L510.6 148.9L512.0 149.2Z"},{"code":"LA","name":"Laos","d":"M783.7 207.2L786.5 212.3L790.6 213.0L791.5 215.2L788.5 217.5L798.4 228.2L798.4 233.2L792.4 234.4L793.4 229.5L788.8 220.7L780.2 223.2L781.3 216.7L778.1 214.0L781.0 210.0L782.7 211.4L782.0 207.7L783.7 207.2Z"},{"code":"KG","name":"Kyrgyzstan","d":"M722.8 141.7L712.0 147.8L707.9 147.3L705.1 150.7L692.3 149.8L703.2 146.3L694.9 143.9L698.3 139.7L704.2 141.0L706.1 138.2L722.8 141.7Z"},{"code":"AM","name":"Armenia","d":"M625.0 144.7L629.2 152.7L621.3 148.6L620.7 145.3L625.0 144.7Z"},{"code":"DK","name":"Denmark","d":"M524.1 99.7L522.7 93.8L527.5 92.5L522.9 93.3L529.6 90.2L527.2 93.9L530.3 94.9L526.5 97.0L527.1 99.9L524.1 99.7ZM532.9 100.2L530.6 100.0L532.9 100.2ZM529.6 99.1L526.9 97.7L529.6 99.1ZM533.4 99.7L530.2 96.9L535.1 95.9L533.4 99.7Z"},{"code":"LY","name":"Libya","d":"M532.0 171.5L542.2 174.1L543.8 177.5L552.9 181.2L555.8 179.0L555.8 174.9L560.1 172.3L569.5 175.6L569.4 215.2L566.6 216.8L544.4 203.8L539.5 206.5L528.5 200.0L526.0 194.8L527.6 189.1L525.8 181.7L532.0 171.5Z"},{"code":"TN","name":"Tunisia","d":"M532.0 171.5L526.4 181.3L520.8 169.3L523.9 159.1L530.7 158.6L529.1 161.8L531.0 164.8L527.8 168.3L532.0 171.5Z"},{"code":"RO","name":"Romania","d":"M563.5 122.7L574.8 121.8L578.4 126.9L578.0 130.4L582.3 132.9L580.2 132.6L579.4 136.6L563.6 136.3L556.2 128.7L563.5 122.7Z"},{"code":"HU","name":"Hungary","d":"M563.5 122.7L558.5 128.3L551.1 130.0L544.7 126.2L547.7 122.4L559.5 120.6L563.5 122.7Z"},{"code":"SK","name":"Slovakia","d":"M562.6 118.9L561.4 121.2L551.9 123.2L546.8 121.3L554.0 117.2L562.6 118.9Z"},{"code":"PL","name":"Poland","d":"M552.3 117.5L541.1 113.0L539.4 102.9L550.4 99.8L565.1 102.1L566.5 106.8L564.3 108.3L567.0 114.1L563.0 117.3L563.5 119.2L552.3 117.5Z"},{"code":"IE","name":"Ireland","d":"M479.9 99.1L477.3 101.1L483.0 102.6L482.4 108.6L471.8 110.6L473.4 109.6L470.9 108.6L475.7 107.0L472.4 107.4L475.3 105.2L471.7 104.6L473.4 103.1L471.9 101.8L479.9 99.1Z"},{"code":"GB","name":"United Kingdom","d":"M479.9 99.1L483.1 98.6L484.9 101.1L477.3 101.1L479.9 99.1ZM492.6 110.5L485.2 109.7L489.0 107.4L486.8 106.6L488.4 105.2L492.5 104.8L489.9 100.9L491.6 99.4L485.7 99.7L486.8 95.3L483.9 98.3L486.1 93.6L482.7 93.6L486.1 87.3L491.6 87.3L488.2 91.0L494.9 90.7L490.8 94.8L492.8 95.1L489.3 95.6L494.1 96.3L499.8 102.2L500.4 104.0L498.0 103.6L500.6 104.5L500.0 106.3L504.9 107.2L501.1 111.1L504.0 111.3L502.7 112.8L484.2 115.7L492.6 110.5ZM484.2 94.6L482.3 94.9L484.2 94.6ZM481.8 91.5L484.3 91.8L481.8 91.5ZM480.7 90.2L482.7 87.7L480.7 90.2ZM492.4 86.2L490.6 86.0L492.4 86.2ZM497.0 81.4L496.5 83.2L495.3 81.8L497.0 81.4Z"},{"code":"GR","name":"Greece","d":"M558.2 146.2L574.0 144.3L572.4 146.5L565.9 146.5L566.6 149.1L562.7 147.4L564.8 151.7L562.6 152.7L566.9 155.0L563.1 157.0L564.4 160.8L560.3 159.5L558.6 156.0L564.5 155.1L558.8 154.6L555.6 150.0L558.2 146.2ZM573.1 164.5L565.3 164.5L573.1 164.5ZM578.4 160.8L577.0 162.5L578.4 160.8ZM568.3 155.1L563.4 152.8L568.3 155.1ZM573.9 152.1L571.8 151.5L573.9 152.1ZM555.8 150.8L554.5 149.8L555.8 150.8Z"},{"code":"ZM","name":"Zambia","d":"M591.4 312.5L593.5 316.4L590.7 326.4L592.2 327.8L583.9 331.0L584.5 333.1L580.4 334.2L574.2 341.2L564.9 339.8L561.4 336.1L561.1 324.4L566.7 324.4L566.6 317.4L572.2 320.8L575.5 319.7L582.7 325.9L582.8 321.6L580.7 322.4L578.8 319.5L580.2 309.5L585.4 308.5L591.4 312.5Z"},{"code":"SL","name":"Sierra Leone","d":"M471.4 253.3L468.1 258.5L463.1 251.4L468.8 248.3L471.4 253.3Z"},{"code":"GN","name":"Guinea","d":"M463.1 251.4L458.1 245.4L461.9 242.6L461.9 239.4L470.2 242.0L474.3 240.0L478.7 253.7L474.7 257.6L472.9 253.0L470.2 253.9L468.9 248.3L463.1 251.4Z"},{"code":"LR","name":"Liberia","d":"M468.1 258.5L472.9 253.0L473.6 257.0L476.2 255.9L476.1 259.9L479.3 262.0L479.1 267.0L468.1 258.5Z"},{"code":"CF","name":"Central African Republic","d":"M563.5 245.2L565.3 252.5L570.0 255.3L576.2 264.6L571.0 263.6L562.0 267.7L553.9 264.4L551.7 269.9L546.2 269.7L544.9 273.9L540.3 263.9L542.3 257.4L551.6 254.7L552.8 251.6L563.5 245.2Z"},{"code":"SD","name":"Sudan","d":"M563.5 245.2L560.6 239.0L563.6 229.9L566.6 229.3L566.6 215.2L569.4 215.2L569.4 208.6L602.5 208.6L604.0 218.9L607.2 221.7L602.7 224.9L600.3 239.3L594.6 250.1L592.1 245.8L592.2 241.0L589.1 241.7L590.1 244.7L586.6 249.1L583.4 247.4L580.1 250.5L574.0 250.0L571.7 246.9L567.0 252.6L565.3 252.5L563.5 245.2Z"},{"code":"DJ","name":"Djibouti","d":"M620.1 243.4L616.0 245.0L617.9 239.9L620.4 240.0L618.1 243.1L620.1 243.4Z"},{"code":"ER","name":"Eritrea","d":"M619.8 239.3L617.7 240.1L611.4 233.5L605.3 232.1L604.3 234.7L601.5 234.2L602.7 224.9L607.2 221.8L610.3 231.4L619.8 239.3ZM612.2 229.6L611.0 228.8L612.2 229.6Z"},{"code":"AT","name":"Austria","d":"M547.1 120.5L545.8 125.8L540.4 127.9L526.4 124.9L536.1 124.3L535.4 122.1L541.6 119.1L547.1 120.5Z"},{"code":"IQ","name":"Iraq","d":"M624.4 158.4L625.9 162.2L628.7 162.9L626.1 168.9L631.7 174.1L634.9 182.2L631.1 182.0L629.3 185.1L624.1 184.7L608.7 175.1L607.7 170.9L613.8 167.5L614.7 161.0L618.7 157.7L624.4 158.4Z"},{"code":"IT","name":"Italy","d":"M519.5 129.4L523.3 127.6L525.0 129.7L525.8 127.5L533.8 125.5L538.1 127.4L538.5 130.5L533.8 131.4L534.4 134.9L551.1 149.6L547.2 147.3L545.8 149.7L547.7 152.4L543.6 155.7L545.1 152.8L543.4 148.7L530.9 141.0L528.0 135.6L524.3 134.3L520.8 136.4L518.3 132.1L519.5 129.4ZM543.1 154.6L541.9 160.0L534.5 156.3L543.1 154.6ZM527.2 147.1L526.6 151.8L524.0 152.7L522.8 145.8L525.6 144.8L527.2 147.1Z"},{"code":"CH","name":"Switzerland","d":"M529.0 126.2L525.0 129.7L523.3 127.6L516.6 128.7L519.4 124.2L523.8 123.1L529.0 126.2Z"},{"code":"IR","name":"Iran","d":"M624.5 150.2L628.1 152.7L633.3 149.9L636.5 156.8L644.2 160.3L658.8 154.7L669.9 160.1L668.2 171.9L668.9 177.1L671.7 178.7L669.0 182.5L674.3 187.9L675.5 193.2L671.8 194.6L670.6 198.4L661.3 196.8L657.8 191.5L649.2 193.0L642.8 188.9L639.1 181.4L634.6 182.1L631.7 174.1L626.1 168.9L628.7 162.9L625.9 162.2L622.8 155.9L622.3 151.0L624.5 150.2ZM656.1 192.0L653.6 193.5L656.1 192.0Z"},{"code":"NL","name":"Netherlands","d":"M520.0 105.1L518.9 109.4L516.5 109.9L516.7 113.4L509.6 110.8L511.9 111.1L510.7 109.9L513.2 106.0L520.0 105.1ZM509.3 111.3L511.7 111.3L509.3 111.3Z"},{"code":"CI","name":"Ivory Coast","d":"M477.8 247.7L482.6 245.9L492.5 250.0L490.9 259.5L492.3 264.3L479.0 266.9L479.3 262.0L476.1 259.9L477.1 253.4L478.7 253.7L477.8 247.7Z"},{"code":"RS","name":"Republic of Serbia","d":"M556.2 128.7L559.4 133.1L563.2 133.8L562.3 141.3L553.3 137.4L554.5 135.6L552.4 129.6L556.2 128.7Z"},{"code":"ML","name":"Mali","d":"M465.9 232.5L468.0 229.6L469.7 231.4L484.7 230.1L481.7 198.6L486.6 198.6L508.9 215.8L509.1 218.5L511.7 218.0L509.7 230.6L498.0 231.5L490.4 237.8L488.9 236.7L483.3 247.6L482.6 245.9L477.8 247.7L474.6 240.1L468.5 241.6L465.9 232.5Z"},{"code":"SN","name":"Senegal","d":"M465.9 232.5L468.4 240.3L453.5 240.6L457.2 238.9L453.5 239.8L453.6 237.8L461.6 236.9L454.0 236.4L454.5 234.5L451.3 232.5L454.7 226.7L458.4 226.1L465.9 232.5Z"},{"code":"NG","name":"Nigeria","d":"M510.0 242.7L511.5 236.8L515.3 235.4L526.6 239.0L537.8 236.0L540.7 241.1L531.6 260.0L528.2 258.2L523.7 265.8L517.0 267.2L514.7 261.8L507.5 260.3L510.0 242.7Z"},{"code":"BJ","name":"Benin","d":"M510.0 242.7L507.5 260.3L504.5 260.8L504.4 251.4L502.2 246.0L506.9 240.7L510.0 242.7Z"},{"code":"AO","name":"Angola","d":"M536.3 296.7L533.9 300.5L533.9 297.2L536.3 296.7ZM566.6 317.4L566.7 324.4L561.1 324.4L561.1 334.9L564.9 339.8L532.7 338.4L534.8 325.8L538.5 318.2L534.1 301.6L545.9 300.9L548.9 308.2L553.8 307.9L554.2 304.6L560.5 305.5L561.8 318.6L566.6 317.4Z"},{"code":"HR","name":"Croatia","d":"M545.9 127.4L553.9 131.7L543.9 131.8L549.0 139.2L544.3 137.4L540.5 131.4L537.8 131.9L545.9 127.4ZM551.2 140.5L547.2 138.9L551.2 140.5ZM547.6 139.1L546.2 139.1L547.6 139.1ZM546.4 138.6L547.8 138.6L546.4 138.6ZM540.3 133.5L539.8 131.8L540.3 133.5Z"},{"code":"SI","name":"Slovenia","d":"M537.9 130.9L538.1 127.4L545.8 127.3L542.6 130.9L537.9 130.9Z"},{"code":"QA","name":"Qatar","d":"M641.1 199.5L642.4 194.8L643.4 198.5L641.1 199.5Z"},{"code":"SA","name":"Saudi Arabia","d":"M641.1 199.5L646.0 205.4L653.3 206.2L654.5 208.6L652.7 215.2L636.2 219.9L631.0 225.3L620.6 223.4L618.9 227.2L608.8 211.5L606.8 202.6L596.0 188.3L597.1 184.2L600.2 184.7L605.5 180.4L602.7 177.1L612.1 175.7L624.1 184.7L634.7 187.0L641.1 199.5Z"},{"code":"BW","name":"Botswana","d":"M570.2 340.3L577.8 352.7L581.5 354.8L575.4 359.3L570.7 366.5L564.0 365.1L561.3 369.5L557.5 370.4L555.5 354.2L558.3 354.1L558.3 342.0L570.2 340.3Z"},{"code":"ZW","name":"Zimbabwe","d":"M570.2 340.3L575.1 340.8L580.4 334.2L584.4 333.1L591.6 336.6L591.7 347.7L586.9 355.5L581.5 354.8L577.8 352.7L570.2 340.3Z"},{"code":"PK","name":"Pakistan","d":"M711.1 160.7L713.9 165.6L704.9 167.5L705.6 171.5L709.3 174.6L707.4 178.5L699.7 188.8L695.4 188.7L693.2 191.6L697.4 200.6L687.9 202.6L684.4 196.5L671.5 198.5L671.8 194.6L675.9 191.6L669.0 182.5L683.9 182.6L685.3 178.1L692.5 175.7L695.3 171.1L694.1 168.8L697.4 168.6L698.9 160.7L707.4 158.7L711.1 160.7Z"},{"code":"BG","name":"Bulgaria","d":"M573.1 143.3L563.7 144.5L562.2 135.7L579.4 136.6L576.3 140.8L577.8 142.4L573.1 143.3Z"},{"code":"TH","name":"Thailand","d":"M785.9 242.8L780.2 239.5L780.5 236.7L777.7 237.3L775.4 249.0L779.0 257.6L783.5 260.7L780.9 262.7L772.8 253.1L776.8 242.3L772.7 231.4L774.7 227.2L770.4 220.0L772.3 215.8L778.7 213.9L779.1 216.7L781.3 216.7L780.3 223.2L787.2 220.3L791.1 223.7L793.1 233.2L784.3 236.5L785.9 242.8Z"},{"code":"HT","name":"Haiti","d":"M300.7 216.1L300.6 221.7L293.1 220.4L299.0 220.0L296.1 215.8L300.7 216.1Z"},{"code":"DO","name":"Dominican Republic","d":"M300.7 216.1L305.7 216.2L310.2 219.9L303.6 220.4L301.6 223.1L300.7 216.1Z"},{"code":"TD","name":"Chad","d":"M539.1 238.1L537.4 233.6L543.0 225.5L544.4 214.1L541.6 205.3L544.4 203.8L566.6 216.8L566.6 229.3L563.6 229.9L560.6 239.0L563.7 244.7L556.8 251.1L543.0 256.5L538.7 249.5L543.6 248.3L539.1 238.1Z"},{"code":"KW","name":"Kuwait","d":"M633.2 182.1L634.5 186.9L629.3 185.1L633.2 182.1Z"},{"code":"SV","name":"El Salvador","d":"M249.7 235.9L251.7 233.6L256.4 235.6L255.8 237.8L249.7 235.9Z"},{"code":"GT","name":"Guatemala","d":"M251.8 233.7L249.7 235.9L243.8 233.2L245.2 228.2L248.8 228.1L246.0 224.3L247.3 222.4L252.3 222.4L252.1 228.8L254.9 229.3L251.8 233.7Z"},{"code":"TL","name":"East Timor","d":"M847.0 311.0L853.6 309.2L847.4 312.8L847.0 311.0Z"},{"code":"BN","name":"Brunei","d":"M819.9 265.1L820.4 267.1L819.9 265.1ZM819.4 265.2L818.4 268.1L816.7 266.1L819.4 265.2Z"},{"code":"DZ","name":"Algeria","d":"M486.6 198.6L475.9 191.1L475.9 186.4L484.6 183.6L492.0 175.2L496.6 175.2L493.8 165.2L503.7 160.4L523.9 159.1L520.8 169.2L525.1 175.2L527.3 185.0L526.0 194.8L533.2 203.5L516.1 217.0L509.3 218.6L508.9 215.8L486.6 198.6Z"},{"code":"MZ","name":"Mozambique","d":"M589.2 370.2L586.9 355.6L591.7 347.7L591.6 336.6L584.5 334.3L583.9 331.0L592.2 327.8L595.4 329.0L595.1 334.0L598.0 338.1L599.7 330.7L596.0 325.5L596.2 319.7L604.1 320.2L612.5 316.1L612.7 332.7L596.0 346.2L598.6 361.2L591.3 365.9L591.4 370.2L589.2 370.2Z"},{"code":"SZ","name":"eSwatini","d":"M588.7 367.3L588.8 371.8L586.5 371.4L586.4 367.2L588.7 367.3Z"},{"code":"BI","name":"Burundi","d":"M584.9 289.3L585.6 292.1L581.7 296.1L580.6 290.1L584.9 289.3Z"},{"code":"RW","name":"Rwanda","d":"M580.6 290.4L581.5 286.4L584.6 284.9L585.7 289.1L580.6 290.4Z"},{"code":"MM","name":"Myanmar","d":"M757.2 208.6L764.2 193.3L769.8 191.7L771.9 187.5L774.1 190.1L774.1 195.7L770.9 202.1L774.6 201.4L775.4 208.0L781.0 209.8L778.1 214.1L772.3 215.8L770.4 220.0L774.7 227.2L772.7 231.4L776.8 242.3L773.7 248.3L774.7 242.7L771.5 226.6L769.1 223.6L765.0 229.3L762.7 228.6L763.1 226.7L761.8 228.5L762.5 221.6L760.4 215.4L756.6 212.9L757.2 208.6Z"},{"code":"BD","name":"Bangladesh","d":"M757.2 208.6L756.5 212.7L755.3 207.1L752.6 206.6L751.7 203.2L751.5 207.9L747.8 209.7L746.5 201.0L744.5 199.8L747.2 197.7L744.7 195.9L745.5 193.2L749.0 194.6L749.5 197.7L756.9 198.9L753.1 202.9L754.4 205.4L756.3 202.9L757.2 208.6ZM752.2 206.9L751.8 208.6L752.2 206.9Z"},{"code":"AF","name":"Afghanistan","d":"M707.1 158.8L697.8 161.8L697.4 168.6L694.1 168.8L695.3 171.1L692.5 175.7L685.3 178.1L683.9 182.6L669.0 182.5L671.7 178.7L668.9 177.1L668.2 171.9L670.2 163.5L674.1 164.7L682.7 157.0L692.5 158.5L697.1 154.0L699.0 159.9L703.6 157.4L707.1 158.8Z"},{"code":"ME","name":"Montenegro","d":"M551.4 141.0L552.7 137.2L556.5 139.4L553.8 142.8L551.4 141.0Z"},{"code":"BA","name":"Bosnia and Herzegovina","d":"M549.0 139.4L543.9 131.8L553.8 132.8L554.1 137.2L551.4 140.5L549.0 139.4Z"},{"code":"UG","name":"Uganda","d":"M584.6 284.9L582.2 286.0L583.2 278.6L586.9 274.4L586.0 269.2L594.5 267.5L597.2 275.0L594.2 284.7L584.6 284.9Z"},{"code":"CU","name":"Cuba","d":"M291.4 215.5L284.1 215.7L285.6 213.1L272.6 206.3L264.0 209.0L268.8 205.2L276.1 204.7L294.1 214.4L291.4 215.5ZM270.6 209.8L268.9 209.8L270.6 209.8Z"},{"code":"HN","name":"Honduras","d":"M251.8 233.7L256.7 228.6L263.9 228.5L269.1 231.7L264.2 232.3L258.2 238.4L251.8 233.7Z"},{"code":"EC","name":"Ecuador","d":"M281.0 276.6L290.9 281.7L291.0 284.6L282.4 292.6L280.4 298.0L276.4 296.0L278.4 288.0L277.1 290.4L275.0 288.6L277.6 278.7L281.0 276.6ZM247.7 283.8L246.0 284.7L245.8 281.0L247.7 283.8Z"},{"code":"CO","name":"Colombia","d":"M281.0 276.6L286.0 268.4L283.6 257.4L284.9 252.8L286.8 255.1L290.9 245.6L302.1 240.5L296.1 251.0L300.0 258.2L312.6 260.9L311.5 272.1L314.2 276.9L312.7 274.3L306.0 275.7L308.0 279.2L305.4 279.4L307.2 285.3L305.7 295.4L303.5 293.9L305.3 290.1L297.4 289.4L292.2 281.9L281.0 276.6Z"},{"code":"PY","name":"Paraguay","d":"M326.0 355.0L328.5 346.4L335.9 345.2L338.4 347.0L338.9 354.5L344.8 355.2L346.1 360.7L349.3 361.0L347.8 369.6L343.3 372.7L337.2 371.8L339.6 364.7L326.0 355.0Z"},{"code":"PT","name":"Portugal","d":"M480.3 152.8L479.4 158.4L475.0 158.8L475.7 152.0L473.6 152.9L476.0 142.2L482.8 143.8L479.0 150.0L480.3 152.8ZM430.0 156.0L428.2 156.1L430.0 156.0Z"},{"code":"MD","name":"Moldova","d":"M573.9 121.6L580.9 122.6L583.7 127.7L580.4 127.6L578.3 130.9L578.0 125.9L573.9 121.6Z"},{"code":"TM","name":"Turkmenistan","d":"M670.2 163.5L669.9 160.1L658.8 154.7L649.8 157.8L650.0 152.6L646.5 147.4L647.0 145.4L652.1 145.5L649.5 141.9L647.1 142.4L646.9 145.5L645.7 143.2L650.3 141.2L654.1 144.8L658.4 144.8L662.7 139.7L685.1 155.8L674.1 164.7L670.2 163.5Z"},{"code":"JO","name":"Jordan","d":"M598.9 173.2L602.2 174.4L607.7 170.9L609.1 174.6L602.7 177.1L605.5 180.4L600.0 184.8L597.1 184.2L598.9 173.2Z"},{"code":"NP","name":"Nepal","d":"M744.8 189.2L744.6 194.0L740.9 193.9L722.3 185.7L726.7 180.7L738.8 189.0L744.8 189.2Z"},{"code":"LS","name":"Lesotho","d":"M580.5 377.1L581.0 380.4L576.0 381.7L575.0 379.6L577.1 377.1L580.5 377.1Z"},{"code":"CM","name":"Cameroon","d":"M531.5 274.2L527.3 273.9L527.1 267.7L523.6 266.4L524.6 262.1L528.2 258.2L531.3 260.1L533.0 257.9L540.6 243.2L540.1 238.1L543.6 248.3L538.7 249.4L543.2 255.6L540.0 261.4L544.9 275.7L531.5 274.2Z"},{"code":"GA","name":"Gabon","d":"M536.9 274.2L536.5 277.2L540.2 278.4L538.4 282.1L540.0 287.6L539.1 289.7L535.1 287.4L532.1 289.1L533.1 293.4L530.9 294.4L524.2 283.3L527.8 280.8L526.6 278.0L531.5 278.1L531.5 273.8L536.9 274.2Z"},{"code":"NE","name":"Niger","d":"M510.0 242.7L502.7 238.2L500.4 233.2L510.7 229.5L511.7 218.0L516.1 217.0L533.2 203.5L539.5 206.5L541.6 205.3L544.4 214.1L543.0 225.4L537.4 233.6L537.8 236.0L526.6 239.0L513.4 235.8L510.0 242.7Z"},{"code":"BF","name":"Burkina Faso","d":"M506.6 242.0L502.7 245.1L492.1 245.0L492.3 250.3L484.7 246.9L488.0 237.8L498.0 231.5L500.6 232.0L506.6 242.0Z"},{"code":"TG","name":"Togo","d":"M499.5 244.5L502.5 245.0L503.7 248.4L504.5 260.8L501.4 258.8L499.5 244.5Z"},{"code":"GH","name":"Ghana","d":"M499.5 244.5L503.3 261.2L494.5 265.6L491.3 264.5L492.1 245.0L499.5 244.5Z"},{"code":"GW","name":"Guinea-Bissau","d":"M461.9 239.4L461.9 242.6L458.1 245.2L456.8 242.5L458.3 241.7L453.5 240.6L461.9 239.4Z"},{"code":"US","name":"United States of America","d":"M159.0 119.2L235.7 117.9L245.6 122.3L254.5 121.5L270.7 131.3L271.8 137.1L269.0 142.2L270.4 143.4L280.5 139.7L281.2 137.0L286.6 137.0L291.9 132.4L303.1 131.6L307.7 124.3L311.6 125.5L314.0 133.0L304.8 136.9L302.6 141.3L305.7 143.4L294.5 144.7L293.3 151.1L291.8 152.5L290.1 150.2L291.6 148.9L290.0 150.1L291.5 154.2L289.0 158.5L289.9 155.7L287.8 152.8L289.4 150.3L287.2 151.4L288.0 155.4L285.9 152.6L288.1 158.7L285.3 157.8L288.9 159.1L290.2 162.9L289.0 159.8L289.5 161.9L286.9 161.1L289.7 162.8L286.0 163.7L287.9 165.9L275.4 173.7L273.6 177.5L277.7 192.6L276.7 198.0L273.0 195.6L267.6 182.3L262.9 183.1L262.3 181.0L255.5 181.3L255.5 179.6L248.9 181.3L251.8 181.9L251.6 185.6L244.9 182.6L236.0 182.9L228.4 190.4L229.5 195.8L224.7 193.9L218.3 182.8L212.8 185.3L204.5 176.3L191.5 177.7L181.3 173.1L174.7 173.7L170.8 168.8L164.9 167.0L159.7 157.1L162.7 155.6L158.3 155.6L154.4 147.5L155.5 128.3L157.8 128.5L155.3 128.2L153.5 121.2L159.0 122.0L159.1 125.5L160.6 122.4L159.0 119.2ZM108.3 50.8L108.3 81.8L113.7 81.6L118.1 86.4L124.3 83.8L133.8 94.0L138.7 95.7L137.9 99.6L136.3 99.9L137.6 98.2L136.0 98.9L136.1 95.6L132.9 97.4L134.8 95.3L129.0 92.1L130.2 89.9L125.7 88.1L124.0 84.5L124.7 88.6L119.3 85.9L122.1 88.1L120.4 88.6L111.5 84.3L114.2 83.4L112.4 82.6L99.3 82.7L98.3 80.4L89.6 78.5L86.9 80.1L89.1 81.2L87.7 82.9L77.8 85.1L80.6 83.5L78.1 83.6L79.5 80.3L86.0 79.9L83.1 78.9L84.9 77.7L74.8 81.8L76.2 82.5L71.5 85.6L74.3 86.5L59.9 96.0L46.3 99.9L62.7 91.1L64.5 85.6L60.5 87.4L59.6 85.5L58.7 88.1L54.6 85.8L49.5 87.2L51.2 85.7L48.7 81.8L50.3 80.4L44.2 83.3L40.5 80.9L45.7 79.7L38.3 77.5L43.3 72.1L52.6 70.9L51.3 68.2L53.4 67.1L38.4 67.6L36.2 65.6L38.8 65.4L33.0 64.0L43.7 60.9L52.7 62.3L48.7 59.7L54.9 61.5L36.6 55.1L65.4 45.0L67.9 45.8L66.7 47.1L108.3 50.8ZM131.4 100.3L130.0 98.5L131.4 100.3ZM136.2 97.4L133.8 97.8L136.2 97.4ZM131.8 95.0L133.0 96.2L131.8 95.0ZM133.4 99.9L130.0 98.4L128.8 94.8L133.4 99.9ZM128.1 94.4L127.4 96.0L126.7 93.2L128.1 94.4ZM128.0 92.4L130.7 93.9L128.0 92.4ZM75.3 92.1L73.9 92.4L75.3 92.1ZM126.1 93.5L125.9 95.4L123.1 91.5L126.1 93.5ZM77.3 90.6L72.3 93.5L70.0 91.5L77.3 90.6ZM73.8 89.2L75.3 89.4L73.8 89.2ZM122.6 91.4L121.2 88.7L125.2 89.3L122.5 89.4L125.5 91.0L122.6 91.4ZM126.8 92.4L125.1 88.0L128.4 90.7L126.9 89.1L126.8 92.4ZM77.9 88.3L74.4 88.8L77.9 88.3ZM91.4 81.8L89.1 83.4L91.4 81.8ZM93.9 81.4L92.4 81.5L93.9 81.4ZM95.1 80.7L93.5 81.2L95.1 80.7ZM230.0 194.4L229.5 191.3L230.0 194.4ZM230.3 189.3L229.5 191.2L230.3 189.3ZM276.7 189.6L277.3 191.4L276.7 189.6ZM232.1 187.4L231.0 188.5L232.1 187.4ZM259.2 180.7L257.5 181.0L259.2 180.7ZM290.3 163.2L289.6 164.9L290.3 163.2ZM300.2 145.4L294.3 146.9L300.2 145.4ZM160.1 122.6L159.3 121.2L160.1 122.6ZM8.0 109.5L6.4 110.2L8.0 109.5ZM9.9 109.9L8.4 110.6L9.9 109.9ZM19.1 108.9L16.5 108.8L19.1 108.9ZM16.5 108.4L12.9 109.2L16.5 108.4ZM33.7 104.6L30.2 106.5L33.7 104.6ZM38.1 103.5L33.7 104.9L38.1 103.5ZM69.7 216.6L67.0 218.4L67.0 214.3L69.7 216.6ZM66.7 212.5L64.7 212.1L66.7 212.5ZM64.6 211.3L63.0 211.5L64.6 211.3ZM61.9 210.7L60.3 210.0L61.9 210.7ZM57.5 208.1L56.1 208.5L57.5 208.1ZM998.3 111.2L996.2 110.4L998.3 111.2ZM981.6 106.5L979.1 106.2L981.6 106.5ZM47.0 100.3L41.8 100.7L47.0 100.3ZM40.0 82.9L34.9 82.0L40.0 82.9ZM21.4 81.6L19.3 81.1L21.4 81.6ZM31.3 71.9L22.6 71.1L31.3 71.9ZM38.1 62.2L36.7 62.7L38.1 62.2ZM42.3 61.1L40.8 61.4L42.3 61.1Z"},{"code":"CA","name":"Canada","d":"M235.7 117.9L158.1 119.2L156.0 115.3L152.6 114.8L153.3 112.8L150.8 114.4L149.2 113.8L151.0 112.2L145.1 112.0L148.3 110.2L144.8 110.3L148.1 109.3L147.3 106.5L143.4 108.3L144.4 106.2L141.7 104.1L144.8 105.2L142.8 102.5L140.9 104.7L138.6 102.8L140.3 101.8L137.5 101.4L140.3 97.7L138.5 99.3L138.7 95.7L133.8 94.0L124.9 84.2L118.1 86.4L113.7 81.6L108.3 81.8L108.3 50.8L124.6 54.1L122.3 52.2L140.5 49.3L129.2 53.5L130.8 54.0L145.8 48.9L144.5 47.7L151.5 51.9L154.4 49.1L154.4 51.8L162.1 50.4L183.6 55.0L180.2 56.9L194.3 56.3L202.1 61.7L200.3 56.0L206.5 54.2L197.7 55.4L204.9 53.1L216.1 57.3L230.0 57.5L225.8 55.0L233.6 55.3L232.0 58.0L235.2 59.6L232.1 59.4L234.3 60.7L234.8 56.1L240.6 54.2L237.1 53.8L240.4 51.3L231.9 49.2L233.9 47.9L231.9 45.4L237.2 43.5L235.5 43.2L245.8 49.1L241.9 50.7L249.1 51.5L246.0 51.8L249.2 55.5L251.9 52.1L255.5 53.6L254.5 56.4L256.9 59.2L265.2 52.9L262.3 50.1L271.5 50.8L268.6 51.2L274.2 52.6L270.4 54.8L273.6 59.6L267.9 61.7L264.1 59.4L267.5 62.2L258.9 61.2L261.5 62.4L257.3 65.1L245.8 63.1L258.5 65.7L249.4 70.8L239.5 68.9L248.3 72.6L241.0 74.9L242.3 75.4L236.7 81.1L237.9 88.6L241.1 86.9L243.3 91.5L242.0 93.0L253.1 93.2L262.7 99.3L271.3 98.8L272.5 108.6L276.1 110.2L275.0 112.4L279.6 113.5L278.6 111.2L281.0 112.0L282.2 108.4L278.4 100.4L287.5 94.5L286.3 89.9L281.8 87.3L285.6 82.6L282.8 80.1L284.8 77.7L282.9 75.2L295.4 74.5L301.2 78.9L307.3 79.7L306.1 82.8L302.7 82.5L306.8 83.2L307.1 86.4L304.8 86.8L310.6 87.6L307.3 90.1L311.1 87.5L311.9 89.6L315.6 86.6L316.5 88.3L319.5 84.8L318.1 83.4L321.2 81.9L319.9 82.8L323.9 85.1L322.1 86.0L325.4 87.1L323.4 88.4L326.2 87.8L324.1 89.4L326.5 88.8L328.1 90.6L326.3 91.0L329.6 92.4L326.2 93.4L332.4 96.7L331.4 99.3L340.7 100.7L330.8 103.6L333.0 105.0L340.4 102.0L340.6 104.5L344.5 104.1L345.1 107.2L343.1 107.3L345.5 108.5L333.0 115.2L315.4 115.0L306.5 122.0L302.6 121.0L306.3 122.1L286.7 136.9L281.2 137.0L280.5 139.7L271.0 143.4L269.0 142.2L271.8 137.1L270.7 131.4L266.4 127.4L254.6 121.5L245.6 122.3L235.7 117.9ZM313.4 131.8L311.6 125.5L307.7 124.3L303.1 131.6L292.5 132.4L308.8 121.3L317.9 118.3L321.7 120.7L314.3 122.5L320.0 123.1L318.4 125.5L320.7 128.4L330.6 131.5L321.4 133.9L318.1 137.5L316.2 134.3L324.0 131.2L319.6 131.3L321.5 129.9L320.1 128.8L313.4 131.8ZM353.8 124.0L351.2 127.1L351.2 125.1L349.5 126.4L349.8 122.9L345.2 126.3L348.1 123.6L335.0 122.8L344.7 110.5L342.1 117.4L344.1 115.3L346.2 119.0L351.4 118.2L349.5 121.2L352.8 120.6L350.2 123.0L353.0 121.9L352.1 123.9L353.8 124.0ZM146.6 107.8L144.7 109.3L146.6 107.8ZM135.8 108.7L131.8 105.4L133.9 105.1L135.8 108.7ZM142.2 106.9L141.4 104.9L142.2 106.9ZM139.6 105.2L137.5 103.8L139.6 105.2ZM138.2 103.0L140.8 105.1L138.2 103.0ZM131.7 105.2L130.4 102.1L132.9 102.6L132.0 104.0L134.3 102.1L131.7 105.2ZM209.7 54.6L208.1 54.5L209.7 54.6ZM217.5 53.7L215.7 54.0L217.5 53.7ZM233.5 51.6L235.1 51.3L233.5 51.6ZM235.5 53.4L223.3 52.9L228.0 50.0L235.5 53.4ZM219.8 50.3L212.5 50.7L217.3 52.4L214.0 53.6L203.9 51.3L185.4 54.8L184.6 52.3L173.8 49.7L190.3 48.6L173.4 47.6L171.1 46.4L180.4 44.6L169.1 43.8L181.7 38.5L183.4 39.3L181.8 41.2L191.1 40.6L189.6 42.3L195.5 40.0L200.7 44.3L202.1 43.4L199.2 39.3L203.1 38.7L207.3 40.4L209.5 46.1L219.8 50.3ZM297.4 60.5L299.5 58.7L297.2 55.5L292.2 52.7L287.2 54.0L290.0 52.2L281.0 47.6L278.9 48.3L281.1 50.1L261.7 49.7L253.0 47.9L251.2 46.0L258.3 46.4L249.7 43.3L253.6 38.3L263.6 37.0L259.1 40.6L264.3 45.4L258.8 46.4L264.4 46.6L264.9 44.1L261.0 43.0L266.2 43.0L262.0 40.1L266.8 40.5L262.6 39.4L273.5 37.4L277.1 40.6L273.9 42.2L276.4 41.4L275.0 43.4L278.3 41.4L284.0 43.9L280.9 42.3L286.1 42.6L281.8 41.6L284.4 40.5L291.1 41.4L287.7 43.5L293.8 42.8L290.5 44.6L295.5 43.8L293.6 45.0L296.2 46.4L298.5 44.1L302.5 45.4L298.4 47.6L303.8 46.1L300.1 48.3L302.3 47.9L301.3 49.6L305.8 46.7L304.2 48.1L310.1 47.7L304.2 50.2L311.6 48.8L313.6 50.6L305.5 51.2L314.5 51.8L307.2 53.4L314.8 54.8L311.5 55.3L316.9 55.7L316.6 57.5L320.1 56.3L318.9 57.5L322.5 58.6L320.3 59.6L329.8 60.8L325.3 61.8L327.9 62.8L324.8 62.5L326.0 64.3L323.6 63.1L323.5 66.5L318.0 63.7L321.2 61.7L308.8 62.3L320.4 69.4L320.7 72.0L318.6 70.1L320.5 73.1L319.0 74.3L308.4 70.3L316.5 76.6L301.7 72.6L299.6 71.3L302.1 70.8L296.4 67.3L287.0 68.9L282.5 67.2L285.0 64.6L290.8 67.1L289.0 65.1L295.9 64.7L293.1 62.4L297.4 60.5ZM179.7 38.0L158.9 46.1L150.3 43.2L156.2 37.2L153.5 35.3L173.8 35.6L179.7 38.0ZM153.7 116.7L155.2 117.5L153.7 116.7ZM157.4 120.8L152.5 120.1L153.3 118.4L151.1 119.3L143.3 113.3L151.5 114.7L157.4 120.8ZM311.4 81.1L309.9 82.1L311.4 81.1ZM319.9 78.3L318.1 77.4L319.9 78.3ZM279.8 75.2L277.1 76.6L279.8 75.2ZM321.2 74.4L319.5 74.6L321.2 74.4ZM294.4 73.9L292.6 73.8L294.4 73.9ZM304.9 74.1L302.1 73.2L304.9 74.1ZM271.7 72.9L266.8 74.7L271.7 72.9ZM284.6 71.9L281.8 71.3L284.6 71.9ZM287.0 71.2L284.9 70.6L287.0 71.2ZM319.8 70.2L321.1 70.4L319.8 70.2ZM277.3 70.3L269.2 68.9L263.1 72.4L261.9 70.3L257.7 70.6L260.6 69.2L262.5 63.1L277.3 70.3ZM263.9 62.9L265.1 64.1L263.9 62.9ZM265.4 62.6L268.9 63.9L265.4 62.6ZM326.6 59.0L325.3 59.4L326.6 59.0ZM296.2 56.8L292.3 56.2L296.2 56.8ZM259.5 55.3L259.2 57.2L259.5 55.3ZM291.6 55.7L290.0 58.6L285.2 57.2L291.6 55.7ZM292.1 54.9L290.6 54.3L292.1 54.9ZM280.3 53.4L282.7 52.0L280.3 53.4ZM287.0 51.6L285.0 52.1L287.0 51.6ZM282.2 50.8L280.9 51.4L282.2 50.8ZM277.9 50.9L275.5 50.7L279.6 50.6L277.9 50.9ZM258.1 49.7L259.8 49.6L258.1 49.7ZM301.4 46.3L299.4 46.6L301.4 46.3ZM230.4 39.3L231.8 39.6L230.4 39.3ZM199.8 37.8L201.2 37.7L199.8 37.8ZM209.2 37.6L207.5 40.2L202.7 38.1L209.2 37.6ZM275.3 37.7L288.7 40.0L279.0 40.5L275.3 37.7ZM232.4 41.5L225.8 45.4L214.6 40.3L222.9 39.0L217.7 38.1L221.1 38.3L219.8 37.0L228.4 36.7L230.7 37.5L226.5 40.1L232.4 41.5ZM224.3 36.9L228.8 36.2L224.3 36.9ZM249.2 36.7L244.2 40.6L238.0 40.5L240.4 41.5L238.7 43.1L235.5 43.1L234.1 39.7L236.9 36.1L249.2 36.7ZM235.1 34.5L233.7 34.5L235.1 34.5ZM212.1 32.4L208.5 32.6L212.1 32.4ZM240.5 33.3L231.6 33.1L236.4 31.0L240.5 33.3ZM231.7 31.7L233.6 31.2L231.7 31.7ZM214.2 30.6L212.8 30.6L216.7 30.0L214.2 30.6ZM215.1 29.8L211.2 30.0L215.1 29.8ZM172.8 30.1L168.3 31.1L172.8 30.1ZM280.8 29.4L278.5 30.2L280.8 29.4ZM211.6 29.7L209.8 29.3L215.2 29.3L211.6 29.7ZM210.0 28.2L213.9 28.4L210.0 28.2ZM229.4 31.4L223.2 33.2L220.0 31.9L225.3 30.8L214.2 31.1L219.7 30.4L216.6 28.4L222.4 30.2L223.8 29.3L219.5 28.1L226.5 27.5L229.4 31.4ZM219.0 27.9L217.5 27.8L221.5 27.3L219.0 27.9ZM250.9 27.4L248.3 27.3L250.9 27.4ZM207.2 30.9L187.7 35.0L182.1 34.2L191.9 32.3L173.1 32.2L180.5 30.8L174.3 31.1L181.0 30.2L175.7 30.0L180.9 28.1L197.5 31.5L193.3 28.5L197.8 26.9L199.9 30.5L207.2 30.9ZM181.0 27.3L184.9 27.2L181.0 27.3ZM279.0 33.1L245.8 34.3L241.5 28.6L230.7 27.3L247.4 27.7L245.7 28.1L252.2 29.0L245.5 28.9L249.5 29.6L246.9 30.3L253.0 31.7L274.7 30.5L279.0 33.1ZM168.6 29.1L158.2 29.5L169.0 25.4L179.5 25.5L174.6 28.8L172.6 27.1L168.6 29.1ZM250.9 25.3L246.6 24.6L250.9 25.3ZM210.0 25.8L205.3 24.1L210.0 25.8ZM241.0 24.3L232.4 24.5L241.0 24.3ZM215.4 24.0L219.6 24.0L215.4 24.0ZM184.2 23.6L180.2 23.3L184.2 23.6ZM195.5 22.9L188.9 25.4L185.2 23.8L195.5 22.9ZM196.5 21.7L185.2 22.1L196.5 21.7ZM230.8 23.9L226.8 20.6L236.6 22.0L230.8 23.9ZM206.6 19.5L217.6 19.6L225.1 22.9L209.8 22.3L208.2 21.5L213.0 20.7L206.6 19.5ZM221.8 16.6L226.0 17.2L221.8 16.6ZM233.7 14.4L236.2 14.4L233.7 14.4ZM231.6 16.4L237.8 16.6L231.4 15.4L239.5 14.8L234.6 13.8L241.0 12.0L264.1 19.0L255.1 19.9L253.3 22.6L244.4 22.5L241.7 21.6L245.4 21.3L238.1 19.9L249.0 19.0L235.5 18.9L233.9 18.3L238.1 17.3L231.6 16.4ZM330.3 8.8L307.5 10.9L315.0 11.5L305.0 12.6L321.0 11.6L298.8 15.8L304.2 16.3L302.4 17.2L283.2 18.7L293.2 19.7L280.8 19.6L292.7 21.2L287.1 21.4L291.6 22.1L282.7 23.2L284.1 24.5L281.4 25.4L272.4 24.2L284.1 27.1L274.8 29.4L270.2 27.1L271.8 28.3L250.9 27.9L259.4 25.9L254.9 23.6L265.4 25.5L271.3 22.9L264.6 24.8L262.8 23.7L265.8 23.5L262.0 23.4L266.6 22.6L264.0 22.5L265.0 21.2L256.8 22.7L258.5 20.8L273.7 19.7L264.6 19.7L268.4 19.7L259.7 15.5L276.1 18.0L278.5 17.5L268.9 15.5L283.2 14.7L277.9 14.5L287.5 13.7L280.7 13.6L286.8 11.8L263.6 14.9L259.0 14.6L271.2 12.6L256.4 14.4L251.5 13.5L264.6 12.3L250.5 13.2L249.0 12.7L257.6 11.6L244.6 11.1L265.0 10.3L258.7 9.2L264.7 8.3L279.9 10.5L270.2 8.6L281.9 7.7L277.3 6.8L290.6 7.9L285.7 6.5L330.3 8.8ZM277.8 95.3L279.0 94.2L277.8 95.3ZM295.8 130.1L294.5 130.9L295.8 130.1ZM333.1 129.8L329.0 129.0L332.2 125.7L330.1 130.1L332.5 128.0L333.1 129.8ZM327.8 127.6L325.7 129.3L321.1 126.8L327.8 127.6ZM321.3 116.6L328.7 118.7L321.3 116.6ZM275.7 106.2L272.0 105.9L275.7 106.2ZM279.8 99.6L278.4 100.0L279.8 99.6ZM279.0 95.9L277.7 96.3L280.0 93.7L279.0 95.9Z"},{"code":"MX","name":"Mexico","d":"M230.2 195.4L228.1 206.6L233.7 219.4L245.9 220.3L249.1 211.8L258.8 210.4L256.0 221.1L255.5 218.9L253.1 222.2L247.3 222.4L246.0 224.3L248.8 228.1L245.2 228.2L243.8 233.2L238.5 227.7L228.4 228.5L208.4 217.3L206.1 206.4L196.1 196.5L197.0 194.3L188.4 185.5L185.9 178.1L180.5 175.5L181.9 182.2L195.9 203.4L194.4 205.6L188.6 199.4L185.7 192.1L180.5 189.5L183.5 189.8L183.1 187.0L178.6 182.9L174.7 173.7L181.3 173.1L191.6 177.7L204.4 176.2L212.8 185.3L218.3 182.8L224.7 193.9L230.2 195.4ZM188.6 199.9L188.5 197.7L188.6 199.9ZM185.7 185.2L184.5 183.6L185.7 185.2Z"},{"code":"BZ","name":"Belize","d":"M252.2 227.1L252.4 222.0L254.7 220.2L254.6 226.7L252.9 228.8L252.2 227.1Z"},{"code":"PA","name":"Panama","d":"M270.6 249.7L274.2 252.3L280.6 249.7L285.7 255.1L283.6 257.4L282.1 254.7L284.1 254.5L280.4 251.2L275.4 257.5L274.9 255.2L269.7 254.8L270.6 249.7Z"},{"code":"VE","name":"Venezuela","d":"M333.3 253.0L329.5 261.7L331.6 265.2L325.3 269.6L320.0 267.2L324.0 273.9L317.9 279.2L311.5 272.1L312.6 260.9L300.0 258.2L296.1 250.9L301.8 242.1L299.7 248.9L302.1 251.1L301.2 245.6L306.1 243.5L305.5 241.0L310.8 246.7L319.2 248.1L328.2 245.8L325.0 247.9L330.9 250.1L328.9 253.1L333.3 253.0ZM322.6 244.5L321.1 245.1L322.6 244.5Z"},{"code":"PG","name":"Papua New Guinea","d":"M891.6 290.0L901.4 294.0L904.9 299.5L909.8 301.2L908.9 306.1L918.6 316.4L910.3 314.8L905.8 308.1L901.5 306.2L894.9 308.6L898.3 310.4L896.3 312.3L891.6 311.5L891.6 290.0ZM927.1 319.7L925.6 318.8L927.1 319.7ZM925.0 311.6L923.3 311.1L925.0 311.6ZM933.1 303.4L929.7 299.4L933.1 303.4ZM923.4 295.8L922.5 299.4L918.0 302.1L912.0 300.2L917.0 298.0L919.2 299.5L920.9 295.2L923.4 295.8ZM925.4 295.5L924.7 297.4L918.9 289.8L925.4 295.5ZM918.0 289.8L916.6 289.5L918.0 289.8ZM909.5 287.9L907.0 288.5L909.5 287.9Z"},{"code":"EG","name":"Egypt","d":"M595.5 179.1L596.9 183.8L595.2 189.6L589.8 183.4L599.4 202.3L599.2 205.5L602.5 208.6L569.4 208.6L569.7 176.7L595.5 179.1Z"},{"code":"YE","name":"Yemen","d":"M644.4 218.5L647.5 226.3L645.1 229.7L620.7 239.4L618.4 230.9L620.3 223.6L631.0 225.3L636.2 219.9L644.4 218.5ZM651.3 239.9L648.1 239.9L651.3 239.9Z"},{"code":"MR","name":"Mauritania","d":"M475.9 191.1L486.6 198.6L481.7 198.6L484.7 230.1L469.7 231.4L468.0 229.6L466.5 232.6L460.0 226.2L454.8 226.7L454.0 229.0L455.5 221.3L452.9 210.8L463.8 210.8L463.5 205.8L466.6 203.7L466.6 195.3L475.9 195.3L475.9 191.1Z"},{"code":"GQ","name":"Equatorial Guinea","d":"M527.2 273.6L531.5 274.2L531.5 278.1L526.1 277.7L527.2 273.6ZM524.8 269.0L523.5 270.5L524.8 269.0Z"},{"code":"GM","name":"Gambia","d":"M453.5 238.1L458.1 235.6L461.6 236.9L453.5 238.1Z"},{"code":"AU","name":"Australia","d":"M865.4 386.0L850.0 388.2L843.1 393.7L833.3 393.7L827.6 397.6L822.2 396.7L819.5 394.7L821.4 386.6L814.3 368.0L816.3 369.2L815.3 365.8L817.3 368.5L815.0 362.2L816.5 354.0L817.6 355.8L824.4 349.4L836.5 346.0L841.4 335.7L843.3 339.6L843.3 334.9L847.0 335.7L845.5 332.8L847.7 332.7L850.2 327.4L853.9 327.5L855.6 332.7L857.0 330.2L860.4 331.7L859.4 328.8L862.7 322.4L868.8 321.5L866.6 318.2L875.6 322.1L877.5 320.3L877.9 322.6L879.4 320.8L880.5 322.2L876.3 330.9L890.3 339.7L896.0 316.8L899.4 329.1L903.7 330.8L906.5 344.1L913.3 348.4L915.7 355.8L918.5 355.4L918.9 359.2L925.6 367.2L926.8 376.3L925.2 384.3L920.1 392.4L916.6 405.5L906.7 411.0L901.9 408.3L902.6 406.7L898.7 410.0L892.8 408.5L888.3 404.8L887.1 398.5L883.6 399.3L883.6 394.4L882.6 397.7L880.1 398.1L883.1 392.7L882.7 389.0L877.7 397.3L872.6 388.8L865.4 386.0ZM911.1 424.5L909.1 423.0L908.1 425.7L905.6 425.6L901.9 416.0L911.7 416.6L911.1 424.5ZM883.7 399.9L879.3 400.3L883.7 399.9ZM814.5 367.7L813.8 365.7L814.5 367.7ZM926.0 364.1L925.2 366.8L926.0 364.1ZM888.2 335.8L886.5 336.8L888.2 335.8ZM880.4 328.3L878.9 327.1L880.4 328.3ZM862.6 320.1L861.2 320.4L862.6 320.1ZM865.4 319.2L863.8 320.9L862.1 318.5L865.4 319.2Z"},{"code":"GL","name":"Greenland","d":"M386.5 65.9L387.9 68.3L384.5 68.6L387.4 70.5L380.1 73.6L382.9 74.8L380.6 74.4L383.0 76.1L379.9 78.3L381.6 79.1L378.9 79.0L381.3 80.5L377.2 80.6L380.3 82.4L374.5 82.5L376.5 80.9L372.6 81.0L374.3 79.8L371.7 80.3L374.4 78.8L372.0 79.7L373.0 78.4L366.0 80.0L366.9 78.4L362.7 76.7L364.3 75.9L360.2 74.5L361.9 72.6L360.0 73.5L360.9 72.1L358.1 71.7L360.3 71.5L357.7 71.4L359.7 70.6L356.5 69.5L361.0 68.9L356.2 68.9L362.3 68.4L361.1 66.7L358.4 65.5L359.3 67.0L355.1 68.7L357.7 66.1L354.0 65.1L359.6 63.8L351.5 63.0L361.1 59.6L351.5 62.6L354.9 60.1L350.1 59.3L361.3 57.3L350.8 57.8L355.4 56.4L351.9 55.7L360.7 56.4L351.7 55.2L360.5 53.1L358.0 52.3L360.5 49.5L348.2 47.5L359.6 48.5L354.9 45.9L356.5 45.1L354.0 45.8L357.3 44.7L352.8 45.0L356.5 43.9L350.4 41.9L350.2 44.9L345.8 44.9L348.9 42.3L345.4 41.5L349.2 41.4L345.3 39.5L347.0 38.5L344.1 35.5L340.8 36.1L344.0 34.8L337.8 30.7L309.9 29.5L306.6 28.5L311.2 27.5L301.7 26.4L316.5 24.8L297.1 22.6L317.3 19.4L322.8 16.0L312.5 15.5L330.3 12.8L329.3 10.8L331.9 10.2L342.9 12.1L334.8 9.9L348.8 8.7L351.5 11.6L362.7 10.2L358.0 8.2L375.9 10.7L376.2 9.0L382.5 9.2L372.9 7.4L389.6 8.6L369.7 6.7L379.5 6.9L373.9 6.1L392.7 7.5L391.3 6.7L397.6 6.1L392.0 5.2L414.9 4.6L428.8 5.6L401.1 6.9L440.8 7.9L408.9 10.6L441.5 10.2L433.7 14.6L445.3 10.9L468.4 11.7L442.1 14.7L456.2 15.2L444.0 16.2L447.6 19.1L441.7 20.6L439.0 24.2L446.9 24.2L441.9 24.8L448.5 25.6L448.6 27.3L436.8 27.5L446.3 30.7L445.6 32.6L438.2 30.9L443.0 32.6L437.7 32.6L447.3 34.8L437.6 35.4L439.4 37.6L443.7 36.8L442.9 38.2L428.6 36.6L431.4 38.0L423.0 39.3L430.4 39.4L423.9 40.2L439.2 43.9L437.6 45.5L439.5 44.7L438.0 46.1L440.3 47.9L435.2 48.2L420.5 42.6L424.1 44.0L420.9 44.5L429.4 45.4L418.8 48.2L438.4 49.4L418.4 55.6L409.8 54.2L411.0 56.5L403.6 61.8L396.7 63.6L394.9 61.4L393.8 64.1L386.5 65.9ZM358.9 67.8L357.4 68.7L358.9 67.8ZM380.1 82.5L377.4 82.3L380.1 82.5ZM367.4 80.2L366.0 80.1L367.4 80.2ZM385.7 71.9L383.7 71.3L385.7 71.9ZM388.5 67.9L386.5 66.5L388.5 67.9ZM396.0 63.6L394.5 63.9L396.0 63.6ZM354.6 54.1L352.4 54.4L354.6 54.1ZM357.7 49.9L359.3 50.2L357.7 49.9ZM353.0 51.8L347.2 50.6L349.1 48.6L356.0 50.8L353.0 51.8ZM350.3 46.1L351.7 45.9L350.3 46.1ZM354.2 45.5L352.3 45.3L354.2 45.5ZM352.0 44.6L353.4 44.2L352.0 44.6ZM347.1 42.0L345.3 42.4L347.1 42.0ZM345.2 41.0L347.3 40.3L345.2 41.0ZM345.5 39.6L347.0 39.9L345.5 39.6ZM344.4 37.8L345.9 38.3L344.4 37.8ZM344.1 37.0L342.3 36.8L344.1 37.0ZM343.0 34.8L340.1 34.8L343.0 34.8ZM307.0 27.8L305.5 27.9L307.0 27.8ZM301.2 25.2L298.4 25.1L301.2 25.2ZM304.6 25.1L301.9 25.0L304.6 25.1ZM352.0 9.4L357.8 9.9L352.0 9.4ZM376.3 8.6L367.4 7.9L376.3 8.6ZM367.1 7.3L365.5 7.1L367.1 7.3ZM390.5 6.3L387.4 6.1L390.5 6.3ZM388.6 6.4L384.8 6.1L388.6 6.4ZM392.1 6.0L387.0 5.6L392.1 6.0ZM423.0 47.2L424.3 46.7L423.0 47.2ZM429.7 47.2L421.8 48.1L429.7 47.2ZM439.0 41.6L432.0 40.3L439.0 41.6ZM431.1 40.0L429.7 40.2L431.1 40.0ZM439.1 40.6L431.7 39.9L439.1 40.6ZM431.9 39.6L428.6 39.1L436.4 39.2L431.9 39.6ZM443.5 35.6L438.9 35.6L443.5 35.6ZM445.0 33.5L442.6 33.7L445.0 33.5ZM451.9 32.7L447.4 32.0L451.9 32.7ZM448.5 29.6L447.0 27.4L448.5 29.6ZM446.3 23.6L443.1 23.3L446.3 23.6ZM447.9 16.6L452.1 16.5L446.1 17.1L447.9 16.6ZM445.8 16.5L448.0 16.1L445.8 16.5ZM450.7 11.3L449.2 10.9L450.7 11.3ZM445.9 10.1L448.2 10.5L445.9 10.1Z"},{"code":"FJ","name":"Fiji","d":"M1000.0 334.8L999.8 336.9L995.8 337.0L1000.0 334.8ZM995.6 344.1L994.3 344.7L995.6 344.1ZM996.4 340.9L992.4 340.8L995.0 338.7L996.4 340.9Z"},{"code":"NZ","name":"New Zealand","d":"M967.2 437.1L965.3 437.9L967.2 437.1ZM979.9 424.7L980.8 426.6L976.0 428.0L971.4 435.5L962.4 433.6L980.1 415.5L980.8 418.1L984.2 417.8L979.9 424.7ZM991.5 412.5L988.8 417.9L985.0 418.1L986.6 414.2L982.7 411.5L985.0 409.9L986.0 404.2L979.7 395.3L984.3 397.9L985.2 403.6L987.8 404.7L987.6 402.2L992.0 407.2L996.0 406.1L994.2 411.3L991.5 412.5Z"},{"code":"NC","name":"New Caledonia","d":"M964.0 355.0L955.5 347.9L964.0 355.0Z"},{"code":"MG","name":"Madagascar","d":"M622.9 348.8L623.5 335.0L629.1 334.2L633.3 330.2L633.1 326.4L635.5 325.7L636.9 320.9L640.2 332.5L637.9 332.8L638.4 337.1L630.5 364.4L625.5 366.1L622.3 364.1L620.1 355.1L622.9 348.8Z"},{"code":"PH","name":"Philippines","d":"M851.6 257.2L850.6 260.6L849.1 257.4L848.3 262.9L845.0 260.8L843.6 255.5L838.6 258.0L842.8 252.5L843.5 255.0L848.7 251.5L848.5 248.9L851.6 257.2ZM839.7 220.5L840.4 224.8L837.2 230.8L838.7 235.1L844.3 235.7L844.6 239.9L840.4 235.2L840.5 237.8L835.1 235.7L836.0 232.9L833.0 230.3L834.9 220.1L839.7 220.5ZM846.0 248.7L843.9 249.1L846.0 248.7ZM849.2 248.6L849.0 246.8L849.2 248.6ZM843.3 245.5L841.8 251.5L840.0 248.8L843.3 245.5ZM844.6 245.5L842.6 250.2L844.6 245.5ZM832.4 246.4L825.5 253.8L831.9 243.6L832.4 246.4ZM848.0 247.2L845.3 243.2L848.0 247.2ZM842.1 243.4L838.7 246.8L838.6 242.0L842.1 243.4ZM834.3 241.6L833.0 240.6L834.3 241.6ZM849.2 244.5L845.2 239.8L848.0 240.0L849.2 244.5ZM844.6 242.3L842.1 241.9L842.3 239.7L844.6 242.3ZM839.2 239.4L838.9 241.3L839.2 239.4ZM837.6 239.3L836.4 240.8L834.2 236.7L837.6 239.3ZM837.2 261.5L835.8 261.6L837.2 261.5Z"},{"code":"LK","name":"Sri Lanka","d":"M727.4 257.9L725.9 260.8L722.5 261.1L721.4 254.2L722.4 249.6L723.9 250.1L722.1 248.9L727.4 257.9Z"},{"code":"BS","name":"The Bahamas","d":"M295.4 211.7L297.2 210.8L295.4 211.7ZM294.5 206.4L293.7 208.0L294.5 206.4ZM292.1 205.3L290.7 203.0L292.1 205.3ZM290.8 201.2L289.6 199.6L290.8 201.2ZM282.4 199.7L283.2 198.0L284.1 200.3L282.4 199.7ZM288.4 198.1L288.4 199.8L286.8 196.8L288.4 198.1ZM281.7 193.5L283.6 192.7L281.7 193.5ZM283.9 192.3L285.5 195.7L283.9 192.3Z"},{"code":"JP","name":"Japan","d":"M865.7 173.9L862.9 178.7L863.3 176.4L861.4 177.4L862.8 172.8L860.4 173.6L859.9 170.9L863.9 168.9L866.9 172.3L865.7 173.9ZM874.1 169.4L869.5 173.1L866.7 171.0L872.0 167.6L874.1 169.4ZM870.6 167.4L863.6 169.0L869.7 163.5L878.0 163.3L880.0 157.7L881.5 157.2L881.4 159.7L884.9 157.6L888.9 151.2L888.5 147.0L892.9 144.2L894.6 150.7L891.6 155.0L889.9 164.9L888.2 165.7L888.2 163.4L885.7 166.9L885.6 165.1L884.0 166.9L880.1 165.3L877.1 170.7L875.2 169.2L876.1 166.5L870.6 167.4ZM904.9 137.8L897.9 142.6L890.3 140.4L892.2 143.0L889.5 144.3L888.2 141.3L889.9 138.0L892.8 138.0L894.2 130.7L899.2 135.3L903.7 134.6L904.9 137.8ZM856.5 192.7L854.6 195.0L856.5 192.7ZM860.3 187.2L858.7 187.9L860.3 187.2ZM864.0 179.3L863.5 180.9L864.0 179.3Z"},{"code":"IS","name":"Iceland","d":"M459.5 61.6L457.8 62.5L462.2 64.5L461.6 66.9L448.0 71.5L437.0 70.1L440.2 67.4L433.2 66.6L439.7 64.7L431.8 64.5L437.9 63.2L436.2 61.4L440.7 62.9L441.4 65.7L443.3 62.6L449.8 64.1L449.2 62.3L459.5 61.6Z"},{"code":"TF","name":"French Southern and Antarctic Lands","d":"M696.0 444.2L691.0 445.8L691.7 442.4L696.0 444.2Z"},{"code":"TT","name":"Trinidad and Tobago","d":"M330.5 246.0L328.0 248.1L330.5 246.0Z"},{"code":"PR","name":"Puerto Rico","d":"M317.7 220.9L313.1 220.6L317.7 220.9Z"},{"code":"JM","name":"Jamaica","d":"M288.2 221.8L282.3 220.9L288.2 221.8Z"},{"code":"HM","name":"Heard Island and McDonald Islands","d":"M704.8 457.2L703.4 456.8L704.8 457.2Z"},{"code":"MU","name":"Mauritius","d":"M660.5 348.3L659.2 349.1L660.5 348.3Z"},{"code":"AX","name":"Aland","d":"M556.1 82.0L554.6 81.9L556.1 82.0Z"},{"code":"FO","name":"Faroe Islands","d":"M479.9 75.6L481.4 76.3L479.9 75.6ZM480.4 75.2L481.8 75.7L480.4 75.2Z"},{"code":"WS","name":"Samoa","d":"M21.7 326.4L20.0 326.1L21.7 326.4ZM23.4 327.6L22.0 327.3L23.4 327.6Z"},{"code":"SB","name":"Solomon Islands","d":"M945.8 320.2L944.4 319.5L945.8 320.2ZM951.0 317.2L948.1 315.2L951.0 317.2ZM946.7 313.9L943.4 312.2L946.7 313.9ZM948.2 313.2L946.1 308.9L948.2 313.2ZM938.3 309.7L937.3 307.8L938.3 309.7ZM944.1 309.6L940.1 306.3L944.1 309.6ZM937.6 305.7L934.6 303.3L937.6 305.7Z"},{"code":"GS","name":"South Georgia and the Islands","d":"M400.3 462.4L394.4 460.2L400.3 462.4Z"},{"code":"FK","name":"Falkland Islands","d":"M334.4 452.7L330.5 453.7L333.1 452.5L331.5 451.4L335.5 451.6L334.4 452.7ZM339.4 452.5L334.1 453.9L336.2 451.0L339.4 452.5Z"},{"code":"VU","name":"Vanuatu","d":"M966.1 335.7L964.4 334.0L966.1 335.7ZM964.3 332.8L962.7 329.9L964.3 332.8Z"}];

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
    const allTrends = (Array.isArray(data.trends) ? data.trends : []).map((trend) => {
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
      return `<article class="ngi-trend${monetizable ? " is-monetizable" : ""}" data-index="${index}" data-opportunity="${monetizable ? esc(opportunity.recommended_format) : "general"}">
        <div class="ngi-trend-top"><span class="ngi-country">${esc(trend.country_code || "전 세계")}</span>${platformBadge(classifyTrendPlatform(trend))}<span class="ngi-source">${esc(trend.source || "출처 미확인")}</span></div>
        <h3>${trendTitleMarkup({ ...trend, topic: trend.topic || "제목 미확인" })}</h3>
        ${monetizable ? `<div class="ngi-opportunity" data-opportunity-card="${esc(opportunity.recommended_format)}">${opportunityBadgeMarkup(trend)} ${opportunityFormatMarkup(trend)}<p class="ngi-opportunity-reason" data-opportunity-reason>${esc(tr(opportunity.opportunity_reason))}</p></div>` : ""}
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
    const routeLegendMarkup = `<div class="ngi-route-legend"><span class="is-confirmed"><i aria-hidden="true"></i>${esc(tr("다국가 동시 포착 연결"))}</span><span class="is-not-causal">${esc(tr("전파 인과 아님"))}</span></div>`;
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
            <button type="button" class="ngi-drill-cta is-blog" data-studio-draft="${esc(row.topic)}" data-studio-platform="${esc(row.platform.label)}" data-studio-region="${esc(selectedRegion)}" data-studio-format="blog" data-studio-evidence="${esc(rowEvidence)}">📝 ${esc(tr("블로그 매거진 제작"))}</button>
            <button type="button" class="ngi-drill-cta is-video" data-studio-draft="${esc(row.topic)}" data-studio-platform="${esc(row.platform.label)}" data-studio-region="${esc(selectedRegion)}" data-studio-format="video" data-studio-evidence="${esc(rowEvidence)}">🎬 ${esc(tr("쇼츠 제작"))}</button>
            ${rowUrl ? `<a class="ngi-drill-open" href="${esc(rowUrl)}" target="_blank" rel="noopener noreferrer">${esc(tr("원문 열기"))} ↗</a>` : ""}
          </div>
        </div>`;
        return `<li class="ngi-market-trend-row" data-country-spread-row data-drill-row="${esc(rowKey)}" data-drill-open="${isOpen ? "true" : "false"}" data-channel-purpose="${esc(purpose)}"${overflowAttr}>
        <span class="ngi-spread-rank" aria-hidden="true">${index + 1}</span>
        <label class="ngi-trend-check"><input type="checkbox" data-trend-select="market" data-trend-topic="${esc(row.topic || "")}" data-trend-platform="${esc(row.platform.label)}" data-trend-region="${esc(selectedRegion)}" data-trend-category="${esc(row.trend?.revenue_category || row.trend?.category || "")}" data-trend-source="${esc(row.trend?.source_name || row.trend?.source || "")}" data-trend-url="${esc(row.trend?.source_url || "")}" data-trend-format="${esc(studioFormatOf(row.trend))}" aria-label="${esc(tr("선택"))}: ${esc(row.topic || "")}"><span aria-hidden="true"></span></label>
        <div class="ngi-market-trend-main"><span class="ngi-platform-badge" style="--platform-color:${row.platform.color}"><i aria-hidden="true"></i>${esc(row.platform.label)}</span><span class="ngi-revenue-badge" data-revenue-badge="${esc(meta.key)}">${esc(meta.emoji)} ${esc(tr(meta.label))}</span>${channelBadgeMarkup(row.trend)}${opportunityBadgeMarkup(row.trend, { className: "ngi-opportunity-inline" })}${row.trend?.curated_fallback ? `<span class="ngi-fallback-badge" title="${esc(tr("외부 실시간 조회 실패 시에도 글감을 제공하는 NEXUS 큐레이션"))}">${esc(tr("폴백"))}</span>` : ""}${rowTitle}${opportunityReasonMarkup(row.trend, "ngi-opportunity-reason-inline")}</div>
        <div class="ngi-market-trend-meta"><span class="ngi-spread-meta"><small>${esc(tr("확산 국가"))}</small>${spreadMarkup}</span>${isMeaningfulGrowth(row.velocity) ? `<b title="${esc(tr("실측 시계열 변화율"))}" class="${row.velocity >= 0 ? "is-up" : "is-down"}">${row.velocity >= 0 ? "▲" : "▼"} ${Math.abs(row.velocity).toFixed(0)}%</b>` : `<span class="ngi-fact-tags">${factTagsMarkup(row.trend, crossMarket)}</span>`}<button type="button" class="ngi-drill-toggle" data-drill-toggle aria-expanded="${isOpen ? "true" : "false"}" aria-controls="${esc(panelId)}"><span data-drill-toggle-label>${esc(tr(isOpen ? "접기" : "자세히"))}</span><span class="ngi-drill-chevron" aria-hidden="true">${isOpen ? "⌃" : "⌄"}</span></button><button type="button" class="ngi-trend-studio" data-studio-draft="${esc(row.topic)}" data-studio-platform="${esc(row.platform.label)}" data-studio-region="${esc(selectedRegion)}"${studioFormatOf(row.trend) === "blog" ? ` data-studio-format="blog"` : ` data-studio-format="video"`}>${esc(tr("스튜디오 제작"))} →</button></div>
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
        <div class="ngi-revenue-chips">
          <button type="button" class="ngi-revenue-chip${activeRevenueCategory ? "" : " is-active"}" data-revenue-category="" aria-pressed="${activeRevenueCategory ? "false" : "true"}">${esc(tr("전체"))}</button>
          ${filterCategories.map((item) => {
            const active = activeRevenueCategory === item.key;
            const count = revenueChipCounts.get(item.key) || 0;
            return `<button type="button" class="ngi-revenue-chip${active ? " is-active" : ""}" data-revenue-category="${esc(item.key)}" aria-pressed="${active ? "true" : "false"}" title="${esc(tr(item.description))}"><span aria-hidden="true">${esc(item.emoji)}</span> ${esc(tr(item.label))} <b>${number(count)}</b></button>`;
          }).join("")}
        </div>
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
        <g class="ngi-map-points">${mapPoints.map((point) => `<g class="ngi-map-point is-${esc(point.status)}${point.code === selectedRegion ? " is-selected" : ""}" data-map-country="${esc(point.code)}" role="button" tabindex="0" aria-pressed="${point.code === selectedRegion}" aria-label="${esc(point.name)}" transform="translate(${point.x.toFixed(1)} ${point.y.toFixed(1)})"><circle class="ngi-map-hit" r="17" aria-hidden="true"/><circle class="ngi-map-pulse" r="13"/><circle class="ngi-map-dot" r="6"/><text x="10" y="-9">${esc(point.code)}</text><title>${esc(point.name)}</title></g>`).join("")}</g><g class="ngi-map-propagation-routes" data-map-propagation-routes></g>
        <text class="ngi-map-label" x="115" y="275">${esc(tr("아메리카"))}</text><text class="ngi-map-label" x="475" y="55">${esc(tr("유럽·아프리카"))}</text><text class="ngi-map-label" x="770" y="300">${esc(tr("아시아·태평양"))}</text>
      </svg><div class="ngi-map-replay-overlay" data-map-replay-overlay aria-live="polite"><span>${esc(tr("관측 이력 재생 대기"))}</span><strong>—</strong><small>${esc(tr("날짜를 선택하면 해당 날짜에 관측된 시장이 지도에서 강조됩니다."))}</small></div><div class="ngi-topic-labels" data-topic-labels>${topicLabelsMarkupFromLayout(pillLayout)}</div></div>${mapBubbleMarkup}${routeLegendMarkup}${platformLegendMarkup}<div class="ngi-map-zoom" role="group" aria-label="${esc(tr("지도 확대·축소"))}"><button type="button" data-map-zoom="in" aria-label="${esc(tr("확대"))}" title="${esc(tr("확대"))}">+</button><button type="button" data-map-zoom="out" aria-label="${esc(tr("축소"))}" title="${esc(tr("축소"))}">−</button><button type="button" data-map-zoom="reset" aria-label="${esc(tr("원래 배율로"))}" title="${esc(tr("원래 배율로"))}">↺</button></div></div>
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
      return `<div class="ngi-pipeline-job"><span class="ngi-job-state state-${esc(stage)}"></span><div><strong>${esc(title)}</strong><small>${esc(statusLabel)}</small></div></div>`;
    }).join("");
    const jobStageOf = (job) => String(job?.stage || "").toLowerCase();
    const jobApprovalOf = (job) => String(job?.approval_status || "").toLowerCase();
    const totalJobs = Math.max(Number(overview.job_count ?? jobs.length) || 0, jobs.length);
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
      <div class="ngi-section-head"><div><span class="ngi-kicker">${esc(tr("작업 진행 관리"))} · ${esc(tr("전체 작업 진행 현황"))}</span><h3>${esc(tr("Production Pipeline"))}</h3><p class="ngi-disclaimer">${esc(tr("워크스페이스 작업 API와 승인 목록 기준"))}</p></div><span>${countLabel(overview.job_count ?? jobs.length, "개 작업")}</span></div>
      <div class="ngi-pipeline-flow">${overviewStages.map((stage, index) => `<div class="ngi-pipeline-stage stage-${stage.slug}"><span class="ngi-stage-icon" aria-hidden="true">${["◎","✦","▶","✓","✔","↥"][index]}</span><small>${esc(["Discover","Plan","Create","Review","Approve","Publish"][index])}</small><strong>${number(stage.count)}</strong><span>${esc(stage.key)} · ${stagePercent(stage.count)}%</span></div>${index < 5 ? '<i class="ngi-pipeline-arrow" aria-hidden="true">›</i>' : ""}`).join("")}</div>
      <div class="ngi-pipeline-bottleneck"><strong>${esc(tr("현재 병목"))}</strong><span>${esc(pendingReview >= pendingDiscovery ? tr("검토 대기") : tr("트렌드 승인 대기"))} ${number(Math.max(pendingReview, pendingDiscovery))}${tr("건")}</span><button type="button" class="ngi-approval-link" data-pipeline-resolve>${esc(tr("해결하기"))} →</button></div>
      <div class="ngi-pipeline-footer"><span>${esc(tr("수집·제작 실패"))} <b>${number(failedJobs)}</b></span><span>${esc(tr("검수 대기"))} <b>${number(pendingReview)}</b></span><span>${esc(tr("승인 요청"))} <b>${number(pendingDiscovery)}</b></span><button type="button" class="ngi-approval-link" data-open-operations>${esc(tr("승인·전결 관리"))} ↗</button></div>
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
          <div class="ngi-rail-subhead"><strong>${esc(tr("최근 작업"))}</strong><span>${countLabel(jobs.length, "건")}</span></div>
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
      const categoryLabel = shortsInterestCategoryLabel(trend.content_category || "unclassified");
      if (categoryLabel) parts.push(categoryLabel);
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
              <div class="ngi-trending-title">${trendTitleMarkup(trend)}<span class="ngi-platform-badge" style="--platform-color:${platform.color}"><i aria-hidden="true"></i>${esc(platform.label)}</span>${channelBadgeMarkup(trend)}${opportunityBadgeMarkup(trend, { className: "ngi-opportunity-inline" })}</div>
              <p class="ngi-trending-why">${esc(trendEvidenceLine(trend))}</p>
              ${isMonetizableTrend(trend) ? `<p class="ngi-trending-opportunity">${opportunityFormatMarkup(trend)} ${opportunityReasonMarkup(trend)}</p>` : ""}
              <div class="ngi-trending-foot">
                <span class="ngi-trending-market">${flagEmoji(trend.country_code)} ${esc(marketNameOf(trend.country_code))}</span>
                ${isMeaningfulGrowth(velocity) ? `<em title="${esc(tr("실측 시계열 변화율"))}" class="${velocity >= 0 ? "is-up" : "is-down"}">${velocity >= 0 ? "▲" : "▼"} ${Math.abs(velocity).toFixed(1)}%</em>` : `<span class="ngi-fact-tags">${factTagsMarkup(trend, crossMarket)}</span>`}
                ${series ? miniSparkline(series.totals.map((value) => value === null ? 0 : value), "mint", 76, 22) : ""}
                <button type="button" class="ngi-trending-studio" data-studio-draft="${esc(trend.topic || "")}" data-studio-platform="${esc(platform.label)}" data-studio-region="${esc(String(trend.country_code || "").toUpperCase())}" data-studio-format="${esc(studioFormatOf(trend))}" data-studio-evidence="${esc(trendEvidenceLine(trend))}">${esc(tr("스튜디오 제작"))} →</button>
              </div>
            </div>
          </li>`;
        }).join("")}</ol>` : `<p class="ngi-state-line" data-compact-state><span>${esc(tr("상승 기회"))}</span><em>${esc(tr("표시할 트렌드 신호가 없습니다."))}</em></p>`}
        <div class="ngi-trend-batch-row"><button type="button" class="ngi-trend-batch" data-trend-batch hidden>${esc(tr("선택한"))} <b>0</b>${esc(tr("건 스튜디오 제작"))} →</button></div>
        <p class="ngi-rail-note">${esc(tr("제목·플랫폼·출처 순위는 수집된 원본 신호 그대로이며, 상승률(%)은 실측 시계열 API가 연결된 경우에만 표시합니다."))}</p>
      </section>`;

    // ---- Recent Activity (작업·승인·발행 등록 기록) ---------------------------
    const jobActivityRows = jobs.slice()
      .sort((a, b) => String(b.created_at || b.updated_at || "").localeCompare(String(a.created_at || a.updated_at || "")))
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
        return `<li class="ngi-activity-row"><span class="ngi-activity-icon ${tone}" aria-hidden="true">${icon}</span><div><strong>${esc(job.title || job.topic || tr("제목 미정"))}</strong><small>${esc(label)}${when ? ` · ${esc(recordedTimeLabel(when))}` : ""}</small></div></li>`;
      }).join("");
    /* Naver/Tistory registration status reported by the home-PC watcher:
       draft_saved / published / failed + channel + editor link. */
    const publishReports = (Array.isArray(pipeline.publishReports) ? pipeline.publishReports : ((mapRoot && Array.isArray(mapRoot.__nexusPublishReports)) ? mapRoot.__nexusPublishReports : (Array.isArray(root.__nexusPublishReports) ? root.__nexusPublishReports : [])))
      .filter((report) => report && typeof report === "object");
    const publishActivityRows = publishReports.slice(0, 4).map((report) => {
      const status = String(report.status || "").toLowerCase();
      const icon = status === "published" ? "✓" : status === "failed" ? "!" : status === "draft_saved" ? "✎" : "◆";
      const tone = status === "published" ? "is-green" : status === "failed" ? "is-rose" : "is-amber";
      const url = safeUrl(report.editor_url);
      const when = report.saved_at || report.created_at;
      const detail = [publishChannelLabel(report.channel), publishStatusLabel(status)].filter(Boolean).join(" · ");
      return `<li class="ngi-activity-row is-publish" data-publish-report-status="${esc(status)}" data-publish-report-channel="${esc(report.channel || "")}"><span class="ngi-activity-icon ${tone}" aria-hidden="true">${icon}</span><div><strong>${esc(report.title || tr("제목 미정"))}</strong><small>${esc(detail)}${when ? ` · ${esc(recordedTimeLabel(when))}` : ""}${report.error ? ` · ${esc(String(report.error).slice(0, 80))}` : ""}${url ? ` · <a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(tr("에디터 열기"))} ↗</a>` : ""}</small></div></li>`;
    }).join("");
    const publishSummaryMarkup = publishReports.length ? `<div class="ngi-activity-publish-summary" data-publish-report-summary>${["draft_saved", "published", "failed"].map((status) => `<span class="is-${status}">${esc(publishStatusLabel(status))} <b>${publishReports.filter((report) => String(report.status || "").toLowerCase() === status).length}</b></span>`).join("")}</div>` : "";
    const pendingActivity = approvals.filter((item) => item.status === "pending").slice(0, 2).map((item) =>
      `<li class="ngi-activity-row"><span class="ngi-activity-icon is-amber" aria-hidden="true">↑</span><div><strong>${esc(item.topic || tr("트렌드 승인 요청"))}</strong><small>${esc(tr("트렌드 1차 승인 대기"))}${item.region ? ` · ${esc(String(item.region).toUpperCase())}` : ""}</small></div></li>`).join("");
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
      ${intelPanel("ngi-intel-sources", "출처 네트워크", "수집 소스 상태", countLabel(sourceEntries.length, "개 출처"), sourceRows, "확인된 소스 상태가 없습니다.")}
      ${intelPanel("ngi-intel-signals", "발견된 주제", "수집된 주요 신호", countLabel(trends.length, "개 표시"), signalHighlights, "실제 수집된 트렌드 신호가 아직 없습니다.")}
    </section>`;
    const categoryRows = categories.slice(0, 8).map((item) => {
      const count = Number(item.signal_count) || 0;
      const width = Math.max(0, Math.min(100, count / maxCategorySignals * 100));
      return `<div class="ngi-category"><div class="ngi-category-top"><strong>${esc(item.category === "Unclassified" ? "미분류" : item.category)}</strong><span>${countLabel(count, "개 신호")} · ${countLabel(item.market_count, "개 시장")}</span></div><div class="ngi-category-track"><i style="width:${width.toFixed(1)}%"></i></div></div>`;
    }).join("");
    /* The summary reports measured counts only, so the collapsed row never claims a
       panel number that the response did not produce. */
    const detailSummaryMeta = `${countLabel(trends.length, "개 신호")} · ${countLabel(categories.length, "개 카테고리")} · ${countLabel(sourceEntries.length, "개 출처")}`;
    const categorySection = categoryRows
      ? `<section class="ngi-section" aria-label="${esc(tr("카테고리별 신호 분포"))}" data-i18n-aria-label="카테고리별 신호 분포"><div class="ngi-section-head"><div><span class="ngi-kicker" data-i18n="콘텐츠 카테고리 분포">${esc(tr("콘텐츠 카테고리 분포"))}</span><h3 data-i18n="카테고리별 신호 분포">${esc(tr("카테고리별 신호 분포"))}</h3></div><span>${esc(tr("상위"))} ${countLabel(Math.min(8, categories.length), "개 카테고리")}</span></div><div class="ngi-category-grid">${categoryRows}</div></section>`
      : compactStateLine("카테고리별 신호 분포", "집계된 카테고리 신호가 없습니다");
    const trendListSection = `<div class="ngi-trend-panel">
        <div class="ngi-section-head ngi-trend-heading"><div><span class="ngi-kicker">${esc(tr("출처 기반 트렌드 탐색"))}</span><h3>${esc(tr("수집된 트렌드 신호"))}</h3></div><span>${countLabel(total, "개 신호")}</span></div>
        <div class="ngi-toolbar"><label>${esc(tr("국가"))} <select data-filter="country"><option value="">${esc(tr("전체 국가"))}</option>${[...new Set([...trends.map(t=>t.country_code), ...coverage.map(country => country.region)].filter(Boolean).map(code => String(code).toUpperCase()))].sort().map(c=>`<option value="${esc(c)}"${c === selectedRegion ? " selected" : ""}>${esc(c)}</option>`).join("")}</select></label><label>${esc(tr("카테고리"))} <select data-filter="category"><option value="">${esc(tr("전체 카테고리"))}</option>${[...new Set(trends.map(t=>t.category).filter(Boolean))].sort().map(c=>`<option value="${esc(c)}">${esc(c)}</option>`).join("")}</select></label><label>${esc(tr("관심 분야"))} <select data-filter="interest"><option value="">${esc(tr("전체 관심 분야"))}</option>${[...new Set(trends.map(t=>t.content_category || "unclassified"))].sort().map(c=>`<option value="${esc(c)}">${esc(shortsInterestCategoryLabel(c))}</option>`).join("")}</select></label><label>${esc(tr("Shorts 검증"))} <select data-filter="shorts"><option value="">${esc(tr("전체 검증 상태"))}</option>${[...new Set(trends.map(t=>t.shorts_recommendation_status || "review_required"))].sort().map(status=>`<option value="${esc(status)}">${esc(shortsEvidenceStatusLabel(status))}</option>`).join("")}</select></label><span class="ngi-filter-summary" aria-live="polite"></span><button type="button" class="ngi-filter-reset" data-reset hidden>${esc(tr("필터 초기화"))}</button></div>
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
    const shortsCategoryChipMarkup = shortsCategoryCounts.map((item) => `<span class="ngi-shorts-cat-chip${item.count ? " is-present" : ""}" data-shorts-category-chip="${esc(item.key)}" data-shorts-category-count="${item.count}" title="${esc(tr(item.description))}"><span aria-hidden="true">${esc(item.emoji)}</span> <b>${esc(tr(item.label))}</b><em>${number(item.count)}${esc(tr("건"))}</em></span>`).join("");
    const sourceChipMarkup = sourceInventory.map((item) => {
      const statusClass = item.status === "collected" ? "is-collected" : item.status === "empty" ? "is-connected-empty" : "is-unconnected";
      const countText = item.status === "collected"
        ? `${number(item.count)}${tr("건")}`
        : item.status === "empty"
          ? `0${tr("건")} · ${tr("수집됨(항목 없음)")}`
          : `0${tr("건")} · ${tr("미연결")}`;
      const titleText = `${item.apiLabel} · ${item.status === "not_connected" ? tr("미연결") : tr("수집 소스")} · ${item.note}`;
      return `<span class="ngi-source-chip ${statusClass}" data-source-chip="${esc(item.id)}" data-source-count="${item.count}" data-source-connected="${item.connected}" data-source-status="${esc(item.status)}" title="${esc(titleText)}"><b>${esc(item.apiLabel)}</b><em>${esc(countText)}</em></span>`;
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
      return `<li class="ngi-collected-row" data-collected-row data-collected-source="${esc(bucket.id)}" data-channel-purpose="${esc(purpose)}" data-opportunity="${monetizable ? esc(opportunity.recommended_format) : "general"}" data-trend-topic="${esc(trend.topic || "")}" data-trend-region="${esc(code)}" data-trend-platform="${esc(platform.label)}" data-trend-source="${esc(trend.source_name || trend.source || "")}">
        <span class="ngi-collected-rank" aria-hidden="true">${index + 1}</span>
        <div class="ngi-collected-main">
          <div class="ngi-collected-title">${trendTitleMarkup(trend)}<span class="ngi-platform-badge" style="--platform-color:${platform.color}"><i aria-hidden="true"></i>${esc(platform.label)}</span>${channelBadgeMarkup(trend)}${revenueBadgeMarkup(trend)}${opportunityBadgeMarkup(trend, { className: "ngi-opportunity-inline" })}</div>
          ${monetizable ? `<div class="ngi-collected-opportunity" data-opportunity-line>${opportunityFormatMarkup(trend)}${opportunityReasonMarkup(trend)}</div>` : ""}
          <div class="ngi-collected-meta"><span class="ngi-collected-country">${flagEmoji(code)} ${esc(code ? marketNameOf(code) || code : tr("글로벌"))}</span><span class="ngi-collected-source">${esc(trend.source_name || trend.source || tr("출처 미확인"))}</span><span class="ngi-collected-time">${esc(recordedTimeLabel(trend.observed_at || trend.created_at))}</span><span class="ngi-fact-tags">${factTagsMarkup(trend, crossMarket)}</span></div>
        </div>
        <button type="button" class="ngi-collected-studio" data-studio-draft="${esc(trend.topic || "")}" data-studio-platform="${esc(platform.label)}" data-studio-region="${esc(code)}" data-studio-format="${esc(studioFormatOf(trend))}" data-studio-evidence="${esc(evidence)}">${esc(tr("스튜디오 제작"))} →</button>
      </li>`;
    };
    const collectedListMarkup = collectedRows.length
      ? `<ol class="ngi-collected-list">${collectedRows.map(({ trend, index }) => collectedRowMarkup(trend, index)).join("")}</ol>`
      : `<p class="ngi-collected-empty" data-collected-empty>${esc(tr("현재 조건에서 취합된 트렌드가 없습니다. 소스별 수집 현황은 위 칩에서 확인할 수 있습니다."))}</p>`;
    const collectedFeedMarkup = `<section class="ngi-section ngi-collected" data-collected-feed aria-label="${esc(tr("수집 현황과 취합된 트렌드 전체 보기"))}">
      <div class="ngi-collected-head">
        <div class="ngi-collected-heading"><span class="ngi-kicker">${esc(tr("수집 현황"))}</span><h3>${esc(tr("취합된 트렌드 전체 보기"))}</h3><p class="ngi-disclaimer">${esc(tr("실제 수집된 신호"))} <b data-collected-total>${number(trends.length)}</b>${esc(tr("건"))}${trends.length !== allTrends.length ? ` <span>/ ${esc(tr("전체 수집"))} ${number(allTrends.length)}${esc(tr("건"))}</span>` : ""} · ${esc(tr("소스별 건수"))}</p></div>
        <button type="button" class="ngi-collected-toggle${collectedOpen ? " is-open" : ""}" data-collected-toggle aria-expanded="${collectedOpen}" aria-controls="ngi-collected-list">📋 ${esc(tr("취합된 트렌드 전체 보기"))} <b>${number(trends.length)}${esc(tr("건"))}</b> <span class="ngi-collected-chevron" aria-hidden="true">${collectedOpen ? "⌃" : "⌄"}</span></button>
      </div>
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
      <button type="button" class="ngi-kpi-card tone-cyan" data-kpi-detail="signals" aria-expanded="false" aria-controls="ngi-kpi-panel" title="${esc(tr("발견 신호 상세 보기"))}"><span class="ngi-kpi-icon" aria-hidden="true">◎</span><small>${esc(tr("발견 신호"))}</small><strong>${number(total)}</strong>${kpiDeltaMarkup(kpiSparkSeries.signals)}<span class="ngi-kpi-open" aria-hidden="true">›</span>${kpiSparklineMarkup(kpiSparkSeries.signals, "cyan")}</button>
      <button type="button" class="ngi-kpi-card tone-violet" data-kpi-detail="markets" aria-expanded="false" aria-controls="ngi-kpi-panel" title="${esc(tr("관측 시장 상세 보기"))}"><span class="ngi-kpi-icon" aria-hidden="true">◍</span><small>${esc(tr("관측 시장"))}</small><strong>${number(countries)} <em>/ ${number(configured)}</em></strong>${kpiDeltaMarkup(kpiSparkSeries.markets)}<small class="ngi-kpi-detail">${esc(tr("최신 신호"))} ${number(freshMarkets)} · ${esc(tr("과거 신호만"))} ${number(staleOnlyMarkets)}</small><span class="ngi-kpi-open" aria-hidden="true">›</span>${kpiSparklineMarkup(kpiSparkSeries.markets, "violet")}</button>
      <button type="button" class="ngi-kpi-card tone-mint" data-kpi-detail="sources" aria-expanded="false" aria-controls="ngi-kpi-panel" title="${esc(tr("관측 출처 상세 보기"))}"><span class="ngi-kpi-icon" aria-hidden="true">⬡</span><small>${esc(tr("관측 출처"))}</small><strong>${number(sources)}</strong>${kpiDeltaMarkup(kpiSparkSeries.sources)}<span class="ngi-kpi-open" aria-hidden="true">›</span>${kpiSparklineMarkup(kpiSparkSeries.sources, "mint")}</button>
      <button type="button" class="ngi-kpi-card tone-amber" data-kpi-detail="coverage" aria-expanded="false" aria-controls="ngi-kpi-panel" title="${esc(tr("시장 수집 범위 상세 보기"))}"><span class="ngi-kpi-icon" aria-hidden="true">▤</span><small>${esc(tr("시장 수집 범위"))}</small><strong>${pct(coveragePct)}</strong>${kpiDeltaMarkup(kpiSparkSeries.coverage)}<span class="ngi-kpi-open" aria-hidden="true">›</span>${kpiSparklineMarkup(kpiSparkSeries.coverage, "amber")}</button>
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

    root.innerHTML = `
      <section class="ngi-shell" aria-label="글로벌 트렌드 인텔리전스 대시보드">
        ${designHeaderMarkup}
        ${kpiMarkup}
        <div class="ngi-command">
          <div class="ngi-map-intelligence">${mapMarkupWithPipeline}</div>
        </div>
        ${collectedFeedMarkup}
        <div class="ngi-ops-row">
          ${trendingMarkup}
          ${pipelineMarkup}
          ${activityMarkup}
          ${quickActionMarkup}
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

    /* Multi-select → one studio hand-off. Every trend checkbox in the dashboard
       (Trending Opportunities and the selected-market rows) feeds one batch action;
       the queue write itself happens in the workspace, next to the studio form. */
    const syncTrendBatch = () => {
      const checked = [...root.querySelectorAll("[data-trend-select]")].filter((input) => input.checked && input.dataset.trendTopic);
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
        sourceUrl: input.dataset.trendUrl || ""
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
        <button type="button" class="ngi-spread-studio" data-studio-draft="${esc(trend.topic || "")}" data-studio-platform="${esc(platform.label)}" data-studio-region="${esc(fromCode)}" data-studio-format="${esc(studioFormatOf(trend))}" data-studio-evidence="${esc(evidenceText)}">${esc(tr("이 트렌드로 스튜디오 제작"))} →</button>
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
        onHit: handleClue
      });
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
        const marketCodes = [...new Set(related.map((trend) => String(trend.country_code || trend.region || "").trim().toUpperCase()).filter(Boolean))];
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
    const applyFilters = () => {
      const country = countryFilter.value;
      const category = categoryFilter.value;
      const interest = interestFilter.value;
      const shortsStatus = shortsFilter.value;
      let visible = 0;
      root.querySelectorAll(".ngi-trend").forEach((card) => {
        const item = trends[Number(card.dataset.index)];
        card.hidden = Boolean((country && item.country_code !== country) || (category && item.category !== category)
          || (interest && (item.content_category || "unclassified") !== interest)
          || (shortsStatus && (item.shorts_recommendation_status || "review_required") !== shortsStatus));
        if (!card.hidden) visible += 1;
      });
      filterSummary.textContent = `${countLabel(visible, "개 표시")} / ${tr("조회된")} ${number(trends.length)} ${tr("개")} · ${tr("전체 관측")} ${number(total)} ${tr("개")}`;
      resetFilters.hidden = !country && !category && !interest && !shortsStatus;
      filterEmpty.hidden = trends.length === 0 || visible > 0;
    };
    root.__nexusApplyTrendFilters = applyFilters;
    countryFilter.addEventListener("change", () => { applyFilters(); onRegionSelect?.(countryFilter.value); });
    categoryFilter.addEventListener("change", applyFilters);
    interestFilter.addEventListener("change", applyFilters);
    shortsFilter.addEventListener("change", applyFilters);
    resetFilters.addEventListener("click", () => {
      countryFilter.value = "";
      categoryFilter.value = "";
      interestFilter.value = "";
      shortsFilter.value = "";
      applyFilters();
      onRegionSelect?.("");
    });
    applyFilters();
    if (!root.dataset.ngiDesignControlsBound) {
      root.dataset.ngiDesignControlsBound = "true";
      root.addEventListener("click", (event) => {
        const kpiChip = event.target.closest("[data-kpi-detail]");
        if (kpiChip) {
          event.preventDefault();
          root.__nexusKpiToggle?.(String(kpiChip.dataset.kpiDetail || ""));
          return;
        }
        if (event.target.closest("[data-kpi-close]")) {
          root.__nexusKpiClose?.();
          return;
        }
        const kpiTrendingJump = event.target.closest("[data-kpi-trending-jump]");
        if (kpiTrendingJump) {
          const topic = String(kpiTrendingJump.dataset.kpiTrendingTopic || "");
          root.__nexusKpiClose?.();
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
          try {
            root.dispatchEvent(new CustomEvent("nexus:studio-draft", { bubbles: true, detail: {
              topic: studioDraft.dataset.studioDraft || "",
              platform: studioDraft.dataset.studioPlatform || "",
              region: studioDraft.dataset.studioRegion || "",
              evidence: studioDraft.dataset.studioEvidence || "",
              format: studioDraft.dataset.studioFormat || ""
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
        const zoomButton = event.target.closest("[data-map-zoom]");
        if (zoomButton) {
          const handle = root.querySelector("[data-dot-map]")?.__nexusMapHandle;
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
          const marker = code ? root.querySelector(`.ngi-map-point[data-map-country="${code}"]`) : null;
          if (marker) marker.click();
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
    const selectTrend = (trend) => {
      root.dispatchEvent(new CustomEvent("nexus:trend-selected", { bubbles: true, detail: { trend } }));
      if (typeof onSelect === "function") onSelect(trend);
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
      else if (state === "done") statusText = (window.NEXUS_I18N?.translate?.("동기화 완료") || "동기화 완료") + (refreshFeedback.asOf ? " · " + refreshFeedback.asOf : "");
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
        countryFilter.value = [...countryFilter.options].some((option) => option.value === code) ? code : "";
        root.__nexusApplyTrendFilters?.();
      }
      root.querySelectorAll(".ngi-country-shape").forEach((shape) => { const selected = shape.dataset.mapCountry === code; shape.classList.toggle("is-selected", selected); shape.setAttribute("aria-pressed", String(selected)); });
      root.querySelectorAll(".ngi-map-point").forEach((marker) => { const selected = marker.dataset.mapCountry === code; marker.classList.toggle("is-selected", selected); marker.setAttribute("aria-pressed", String(selected)); });
      root.querySelector("[data-dot-map]")?.__nexusMapHandle?.select?.(code);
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
        countryFilter.value = normalizedRegion && [...countryFilter.options].some((option) => option.value === normalizedRegion)
          ? normalizedRegion : "";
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
  window.NEXUS_REVENUE_OPPORTUNITY = { classify: opportunityOf, isMonetizable: isMonetizableTrend, badgeMarkup: opportunityBadgeMarkup };
})();