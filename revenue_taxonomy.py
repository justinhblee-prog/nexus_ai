"""Monetizable content-vertical taxonomy for NEXUS trend discovery.

The dashboard is built for creators who turn trends into video and blog
content.  Five short-form (YouTube · TikTok · Instagram) verticals drive the
filter chips (2026-12-18 confirmed):

    AI·테크, 코미디·밈, 리빙·꿀템, 패션·뷰티, 펫·키즈

Food/lifestyle topics are folded into 리빙·꿀템 (생활·자취·가전 30초 리뷰), and the
legacy ``food_life`` key is no longer emitted. Blog/search-shopping rows are mapped
in the UI to 리빙·가전 / 패션·뷰티 / 꿀템 비교.

Politics, crime, disasters and breaking-news topics are labelled as
non-revenue news and excluded from the default intelligence response.  The
caller can still ask for them with ``include_news=True``; nothing is deleted
from the pipeline, only annotated and filtered at the response layer.

Classification is deterministic keyword matching (Korean / English / Japanese
/ Chinese) and never claims popularity or performance.
"""
from __future__ import annotations

import re
from typing import Any, Iterable

REVENUE_CATEGORIES: tuple[dict[str, str], ...] = (
    {
        "key": "fashion_beauty",
        "label": "패션·뷰티",
        "english_label": "Fashion & Beauty",
        "emoji": "👗",
        "description": "시즌템, 코디, 하울",
    },
    {
        "key": "living_appliance",
        "label": "리빙·꿀템",
        "english_label": "Living Finds",
        "emoji": "🏠",
        "description": "생활·자취·가전 30초 리뷰",
    },
    {
        "key": "ai_tech",
        "label": "AI·테크",
        "english_label": "AI & Tech",
        "emoji": "🤖",
        "description": "신기한 가젯, AI 툴·영상",
    },
    {
        "key": "comedy_meme",
        "label": "코미디·밈",
        "english_label": "Comedy & Memes",
        "emoji": "😂",
        "description": "유행 챌린지, 일상 공감",
    },
    {
        "key": "kids_pet",
        "label": "펫·키즈",
        "english_label": "Pets & Kids",
        "emoji": "🧸",
        "description": "반려동물·육아·가족 공감",
    },
)
# food/lifestyle keywords are folded into 리빙·꿀템 so the five short-form
# categories stay exhaustive; the legacy food_life key is never emitted.
REVENUE_CATEGORY_KEYS: tuple[str, ...] = tuple(item["key"] for item in REVENUE_CATEGORIES)
REVENUE_CATEGORY_LABELS: dict[str, str] = {item["key"]: item["label"] for item in REVENUE_CATEGORIES}
REVENUE_CATEGORY_BY_LABEL: dict[str, str] = {
    item["label"]: item["key"] for item in REVENUE_CATEGORIES
}
REVENUE_CATEGORY_BY_ENGLISH: dict[str, str] = {
    item["english_label"].casefold(): item["key"] for item in REVENUE_CATEGORIES
}
NEWS_CATEGORY_KEY = "news"
NEWS_CATEGORY_LABEL = "시사·뉴스"
OTHER_CATEGORY_KEY = "other"
OTHER_CATEGORY_LABEL = "기타"

# Keyword pools are intentionally broad enough to classify real feed titles
# while never deciding popularity.  Short ambiguous words (e.g. "ai") are
# matched with ASCII word boundaries by ``_contains_term``.
_CATEGORY_TERMS: dict[str, tuple[str, ...]] = {
    "fashion_beauty": (
        # Korean
        "패션", "뷰티", "화장품", "스킨케어", "메이크업", "코디", "옷장", "신발", "스니커즈",
        "가방", "액세서리", "향수", "헤어", "네일", "경량패딩", "패딩", "다운재킷", "니트",
        "가디건", "코트", "비니", "머플러", "목도리", "장갑", "부츠", "어그", "발열조끼",
        "야상", "트렌치코트", "청바지", "와이드팬츠", "레깅스", "운동화", "크록스", "올리브영",
        "무신사", "스타일링", "헤어스타일", "염색약", "립스틱", "쿠션팩트", "선크림", "마스크팩",
        "다이소 뷰티", "겨울 코트", "겨울옷", "방한", "핸드크림", "바디로션",
        # English
        "fashion", "beauty", "makeup", "skincare", "skin care", "cosmetics", "outfit", "ootd",
        "sneakers", "perfume", "fragrance", "hairstyle", "nail art", "lipstick", "cushion",
        "eyewear", "sunglasses", "puffer jacket", "down jacket", "beanie", "scarf", "boots",
        "winter coat", "knitwear", "cardigan", "style tips", "sephora", "fashion week",
        # Japanese
        "ファッション", "美容", "化粧", "コスメ", "スキンケア", "メイク", "ネイル", "ヘアスタイル",
        "ダウンジャケット", "ニット", "ブーツ", "マフラー", "香水", "リップ",
        # Chinese
        "时尚", "美妆", "护肤", "羽绒服", "围巾", "口红",
    ),
    "living_appliance": (
        # Korean
        "가전", "가습기", "공기청정기", "제습기", "청소기", "무선청소기", "로봇청소기", "세탁기",
        "건조기", "냉장고", "에어컨", "히터", "온풍기", "전기요금", "인테리어", "가구", "침구",
        "이불", "전기장판", "전기요", "커튼", "수납", "정리정돈", "청소", "주방용품", "에어프라이어",
        "커피머신", "조명", "무드등", "가스레인지", "식기세척기", "전자레인지", "밥솥", "정수기",
        "비데", "공기", "홈인테리어", "집꾸미기", "방꾸미기", "리모델링", "수납장", "책상", "의자",
        "매트리스", "베개", "담요", "전신거울", "행거", "빨래건조대", "가습", "제습", "난방",
        # English
        "appliance", "appliances", "humidifier", "air purifier", "dehumidifier", "vacuum",
        "robot vacuum", "refrigerator", "washing machine", "clothes dryer", "microwave",
        "air fryer", "coffee machine", "interior", "home decor", "furniture", "bedding",
        "mattress", "pillow", "storage", "organizer", "lighting", "lamp", "home office",
        "kitchen gadget", "electric blanket", "heater", "water purifier",
        # Japanese
        "家電", "加湿器", "空気清浄機", "掃除機", "冷蔵庫", "洗濯機", "エアコン", "インテリア",
        "家具", "布団", "収納", "照明", "こたつ", "炊飯器", "電子レンジ",
        # Chinese
        "家电", "加湿器", "空气净化器", "吸尘器", "冰箱", "洗衣机", "家居", "收纳",
    ),
    "ai_tech": (
        # Korean
        "ai", "인공지능", "챗지피티", "챗gpt", "gpt", "클로드", "제미나이", "로봇", "스마트폰",
        "아이폰", "갤럭시", "노트북", "태블릿", "스마트워치", "ai안경", "ai 안경", "스마트글래스",
        "반도체", "칩", "5g", "6g", "앱", "소프트웨어", "드론", "전기차", "테슬라", "자율주행",
        "생성형", "프롬프트", "챗봇", "빅데이터", "클라우드", "보안", "해킹", "게임기", "콘솔",
        "플레이스테이션", "닌텐도", "스위치", "이어폰", "에어팟", "버즈", "헤드폰", "스피커",
        "모니터", "키보드", "마우스", "태블릿pc", "스마트홈", "iot", "워치", "스마트링",
        # English
        "artificial intelligence", "chatgpt", "openai", "claude", "gemini", "copilot",
        "llm", "robot", "robotics", "smartphone", "iphone", "galaxy", "laptop", "tablet",
        "smartwatch", "ai glasses", "smart glasses", "gadget", "chip", "semiconductor",
        "software", "app", "drone", "ev", "electric vehicle", "tesla", "autonomous",
        "prompt", "chatbot", "cloud", "cybersecurity", "console", "playstation", "nintendo",
        "earbuds", "airpods", "headphones", "speaker", "monitor", "keyboard", "tech",
        # Japanese
        "人工知能", "chatgpt", "チャットgpt", "ロボット", "スマホ", "スマートフォン", "ノートpc",
        "パソコン", "タブレット", "スマートウォッチ", "aiグラス", "ガジェット", "ドローン",
        "半導体", "イヤホン", "ヘッドホン", "モニター", "キーボード",
        # Chinese
        "人工智能", "手机", "笔记本", "平板", "智能手表", "ai眼镜", "无人机", "半导体",
    ),
    "comedy_meme": (
        # Korean
        "밈", "코미디", "예능", "개그", "웃긴", "챌린지", "댄스", "리액션", "패러디", "숏폼",
        "틱톡", "유튜브", "인스타", "크리에이터", "웹툰", "애니", "애니메이션", "드라마", "영화",
        "게임", "아이돌", "k-pop", "케이팝", "연예", "스트리밍", "가수", "콘서트", "밴드", "음원",
        "넷플릭스", "디즈니", "유튜버", "먹방", "브이로그", "숏드라마", "밈코드", "짤",
        "인터넷 방송", "버추얼", "버튜버", "이스포츠", "e스포츠", "마인크래프트", "로블록스",
        # English
        "meme", "memes", "comedy", "funny", "prank", "challenge", "dance", "reaction",
        "parody", "tiktok", "youtube", "influencer", "creator", "webtoon", "anime", "manga",
        "drama", "movie", "film", "netflix", "disney", "idol", "kpop", "k-pop", "concert",
        "streaming", "gaming", "esports", "esport", "minecraft", "roblox", "shorts",
        "stand up", "sitcom", "variety show",
        # Japanese
        "ミーム", "お笑い", "面白い", "ドッキリ", "チャレンジ", "ダンス", "リアクション",
        "アニメ", "漫画", "ドラマ", "映画", "アイドル", "ゲーム", "配信", "ユーチューバー",
        # Chinese
        "梗", "搞笑", "综艺", "短视频", "动漫", "电影", "电视剧", "游戏", "网红",
    ),
    "kids_pet": (
        # Korean
        "유아", "키즈", "아동", "아기", "신생아", "육아", "장난감", "어린이", "초등학생",
        "유치원", "어린이집", "태교", "임신", "출산", "기저귀", "분유", "유모차", "카시트",
        "아기옷", "아동복", "키즈카페", "레고", "블록", "인형", "보드게임", "어린이 책",
        "학습지", "교육", "반려견", "반려묘", "반려동물", "강아지", "고양이", "펫", "애견",
        "애묘", "동물", "야생동물", "사료", "간식", "펫용품", "강아지 옷", "고양이 옷",
        "캣타워", "고양이 화장실", "배변패드", "목줄", "하네스",
        # English
        "kids", "kid", "baby", "babies", "toddler", "newborn", "parenting", "toy", "toys",
        "lego", "doll", "kids cafe", "daycare", "kindergarten", "stroller", "diaper",
        "formula", "pet", "pets", "dog", "dogs", "puppy", "cat", "cats", "kitten", "animal",
        "animals", "pet food", "pet care", "cat tower", "aquarium", "hamster", "rabbit",
        # Japanese
        "育児", "赤ちゃん", "子ども", "キッズ", "おもちゃ", "玩具", "レゴ", "ベビーカー",
        "オムツ", "ペット", "犬", "猫", "子犬", "子猫", "動物", "ペットフード",
        # Chinese
        "育儿", "宝宝", "儿童", "玩具", "宠物", "狗狗", "猫咪", "动物",
    ),
    "food_life": (
        # Korean
        "푸드", "음식", "요리", "레시피", "먹방", "맛집", "카페", "디저트", "커피", "치킨",
        "라면", "김밥", "빵", "베이킹", "케이크", "편의점", "신상", "할인", "쇼핑", "여행",
        "호텔", "캠핑", "운동", "헬스", "홈트", "요가", "필라테스", "다이어트", "건강", "수면",
        "생활", "꿀팁", "가성비", "추천템", "제품 리뷰", "언박싱", "홈카페", "와인", "맥주",
        "소주", "전통주", "떡볶이", "분식", "초밥", "스테이크", "파스타", "샐러드", "도시락",
        "크리스마스 케이크", "연말 파티", "겨울 여행", "스키장", "온천", "해외여행", "제주도",
        "비타민", "영양제", "유산균", "홍삼", "피부관리", "마사지", "명상", "루틴", "미니멀라이프",
        "살림", "생활용품", "다이소", "쿠팡", "네이버 쇼핑",
        # English
        "food", "recipe", "cooking", "restaurant", "cafe", "dessert", "coffee", "bakery",
        "baking", "convenience store", "shopping", "deal", "sale", "travel", "hotel",
        "camping", "fitness", "workout", "yoga", "pilates", "diet", "health", "sleep",
        "lifestyle", "life hack", "holiday", "christmas cake", "party food", "winter travel",
        "vitamin", "supplement", "skincare routine", "wellness", "routine",
        # Japanese
        "料理", "レシピ", "グルメ", "食べ物", "カフェ", "スイーツ", "コーヒー", "パン",
        "コンビニ", "ショッピング", "旅行", "ホテル", "キャンプ", "運動", "筋トレ", "ダイエット",
        "健康", "睡眠", "ライフハック", "クリスマスケーキ",
        # Chinese
        "美食", "食谱", "料理", "咖啡", "甜点", "购物", "旅行", "健身", "减肥", "健康", "生活",
    ),
}

_CATEGORY_TERMS["living_appliance"] = _CATEGORY_TERMS["living_appliance"] + _CATEGORY_TERMS.pop("food_life")

# Strong public-interest markers.  A trend matching any of these is treated as
# non-revenue news regardless of which commercial keyword it also contains.
_NEWS_TERMS: tuple[str, ...] = (
    # Korean
    "정치", "선거", "대통령", "국회", "국정", "여당", "야당", "탄핵", "계엄", "시위", "집회",
    "전쟁", "테러", "사건", "사고", "범죄", "살인", "강도", "마약", "성범죄", "구속", "체포",
    "기소", "재판", "판결", "검찰", "경찰", "수사", "화재", "산불", "지진", "태풍", "홍수",
    "폭우", "폭설", "참사", "재난", "속보", "긴급", "당선", "출구조사", "개표", "장관",
    "청문회", "의원", "법안", "정부", "외교", "북한", "미사일", "휴전", "정상회담", "총리",
    "대선", "총선", "지방선거", "국민의힘", "더불어민주당", "법원", "구속영장", "압수수색",
    "사망", "부상", "실종", "추락", "충돌", "폭발", "화산", "쓰나미", "전염병", "감염병",
    # English
    "politics", "political", "election", "elections", "president", "senator", "congress",
    "parliament", "government", "minister", "impeachment", "protest", "riot", "war",
    "missile", "terror", "terrorism", "terrorist", "shooting", "gunman", "murder",
    "homicide", "arrest", "arrested", "indicted", "indictment", "trial", "verdict",
    "prosecutor", "police", "crime", "criminal", "scandal", "disaster", "earthquake",
    "flood", "wildfire", "hurricane", "typhoon", "crash", "accident", "death toll",
    "breaking news", "coup", "martial law", "sanctions", "summit", "diplomatic", "nato",
    "stabbing", "bombing", "explosion", "evacuation", "outbreak", "pandemic",
    # Japanese
    "政治", "選挙", "大統領", "国会", "政府", "首相", "弾劾", "デモ", "戦争", "テロ",
    "事件", "事故", "犯罪", "殺人", "逮捕", "起訴", "裁判", "検察", "警察", "火災", "地震",
    "津波", "台風", "豪雨", "災害", "速報", "緊急", "当選", "開票", "法案", "首相選出",
    # Chinese
    "政治", "选举", "大选", "总统", "国会", "政府", "战争", "恐怖", "犯罪", "杀人", "地震",
    "台风", "洪水", "火灾", "灾难", "突发", "快讯", "逮捕", "起诉", "法院", "判决", "丑闻",
)
_NEWS_FALSE_POSITIVE_GUARDS: tuple[tuple[str, str], ...] = (
    ("사고", "사고력"),
    ("사고", "사고방식"),
    ("사고", "사고 싶"),
    ("정치", "정치적 올바름"),
    ("사건", "사건기"),
    ("trial", "free trial"),
    ("war", "ward"),
    ("police", "policeman"),
)


def _contains_term(text: str, term: str) -> bool:
    term = term.casefold().strip()
    if not term:
        return False
    if re.fullmatch(r"[a-z0-9 ]+", term):
        return re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text) is not None
    return term in text


def _contains_news_term(text: str) -> str | None:
    for term in _NEWS_TERMS:
        if _contains_term(text, term):
            guarded = False
            for guard_term, guard_phrase in _NEWS_FALSE_POSITIVE_GUARDS:
                if guard_term == term and guard_phrase in text:
                    guarded = True
                    break
            if not guarded:
                return term
    return None


# Monetisation-opportunity signals layered on top of the vertical taxonomy.
# "수익형(블로그 제휴 / 쇼츠 바이럴)" separates purchase-intent and short-form
# viral topics from plain news/sports headlines so the dashboard can surface
# opportunity cards and hand them straight to production.
OPPORTUNITY_BADGES: tuple[dict[str, str], ...] = (
    {"key": "affiliate", "emoji": "💰", "label": "제휴 적합", "format": "blog_affiliate", "format_label": "블로그 제휴"},
    {"key": "shorts", "emoji": "🎬", "label": "쇼츠 적합", "format": "shorts_viral", "format_label": "쇼츠 바이럴"},
)
OPPORTUNITY_FORMAT_LABELS: dict[str, str] = {
    "both": "블로그 제휴 + 쇼츠 바이럴",
    "blog_affiliate": "블로그 제휴",
    "shorts_viral": "쇼츠 바이럴",
    "none": "",
}
_AFFILIATE_INTENT_TERMS: tuple[str, ...] = (
    # Korean — purchase intent and product categories
    "추천", "비교", "후기", "가성비", "최저가", "할인", "특가", "순위", "베스트", "리뷰", "언박싱", "쇼핑",
    "가격", "스펙", "구매", "신상", "코디", "스타일링", "하울", "착용", "실사용", "장단점", "꿀템", "필수템",
    "패션", "뷰티", "화장품", "스킨케어", "메이크업", "향수", "립스틱", "쿠션팩트", "패딩", "경량패딩", "코트",
    "니트", "가디건", "비니", "스니커즈", "운동화", "가방", "부츠", "목도리", "장갑", "가전", "가습기",
    "공기청정기", "제습기", "청소기", "로봇청소기", "에어프라이어", "커피머신", "무드등", "조명", "인테리어",
    "가구", "침구", "이불", "매트리스", "노트북", "스마트폰", "스마트워치", "이어폰", "헤드폰", "모니터",
    "키보드", "마우스", "아이폰", "갤럭시", "안경", "스마트글래스", "드론", "스피커", "태블릿",
    # English
    "review", "best", "deal", "deals", "sale", "price", "comparison", "vs", "unboxing", "outfit", "ootd",
    "skincare", "fashion", "beauty", "gadget", "gadgets", "shopping", "buying guide", "haul", "styling",
    "recommendation", "recommended", "top picks", "coupon", "discount", "worth it",
    # Japanese / Chinese
    "おすすめ", "比較", "レビュー", "口コミ", "コーデ", "ファッション", "美容", "家電", "推荐", "测评", "对比",
    "穿搭", "好物",
)
_SHORTS_VIRAL_TERMS: tuple[str, ...] = (
    # Korean — immediate short-form hooks / satisfying / viral formats
    "챌린지", "밈", "반전", "핫플", "꿀팁", "레시피", "먹방", "브이로그", "루틴", "리액션", "asmr", "몰카",
    "코미디", "웃긴", "예능", "아이돌", "댄스", "커버곡", "영화", "드라마", "애니", "게임", "게임플레이",
    "동물", "강아지", "고양이", "반려동물", "육아", "아기", "키즈", "여행", "캠핑", "집꾸미기", "정리정돈",
    "요리", "디저트", "홈카페", "메이크업", "헤어스타일", "네일", "운동", "홈트", "요가", "필라테스",
    "가드닝", "쇼츠", "숏폼", "바이럴", "신기한", "놀라운", "꿀조합", "초간단", "3초", "30초", "만족", "힐링",
    # English
    "viral", "challenge", "meme", "memes", "funny", "prank", "dance", "recipe", "asmr", "satisfying",
    "routine", "vlog", "tips", "hack", "hacks", "haul", "makeup", "hairstyle", "outfit", "workout",
    "fitness", "travel", "camping", "pets", "cute", "baby", "kids", "movie", "drama", "anime", "music",
    "song", "game", "gameplay", "unboxing", "gadget", "gadgets", "satisfying video",
    # Japanese / Chinese
    "チャレンジ", "レシピ", "かわいい", "挑戦", "舞蹈", "美食", "萌宠", "おすすめ",
)
_AFFILIATE_CATEGORY_KEYS = frozenset({"fashion_beauty", "living_appliance"})
_SHORTS_CATEGORY_KEYS = frozenset({"fashion_beauty", "living_appliance", "ai_tech", "comedy_meme", "kids_pet"})


def _matched_terms(text: str, terms: tuple[str, ...], limit: int = 2) -> list[str]:
    matches: list[str] = []
    for term in terms:
        if _contains_term(text, term):
            matches.append(term)
            if len(matches) >= limit:
                break
    return matches


def classify_revenue_opportunity(topic: Any, category: str = "") -> dict[str, Any]:
    """Return monetisation-opportunity flags, badges and a one-line reason.

    Plain politics/crime/disaster news is explicitly excluded (no badge).
    Generic sports headlines carry neither purchase intent nor short-form viral
    signals, so they stay badge-less too.  Everything else is labelled only from
    deterministic keyword/category evidence.
    """
    text = str(topic or "").strip().casefold()
    category = str(category or "").strip()
    if not text:
        text = category.casefold()
    news_term = _contains_news_term(text) if text else None
    if news_term:
        return {
            "affiliate_fit": False,
            "shorts_fit": False,
            "recommended_format": "none",
            "recommended_format_label": "",
            "opportunity_badges": [],
            "opportunity_reason": "비수익 시사 뉴스 — 수익형 후보에서 제외",
        }
    if not category:
        for key in REVENUE_CATEGORY_KEYS:
            if any(_contains_term(text, term) for term in _CATEGORY_TERMS[key]):
                category = key
                break
    affiliate_matches = _matched_terms(text, _AFFILIATE_INTENT_TERMS)
    shorts_matches = _matched_terms(text, _SHORTS_VIRAL_TERMS)
    affiliate_fit = bool(affiliate_matches) or category in _AFFILIATE_CATEGORY_KEYS
    shorts_fit = bool(shorts_matches) or category in _SHORTS_CATEGORY_KEYS
    category_label = REVENUE_CATEGORY_LABELS.get(category, OTHER_CATEGORY_LABEL if category == OTHER_CATEGORY_KEY else "")
    reasons: list[str] = []
    if affiliate_fit:
        detail = "·".join(affiliate_matches) if affiliate_matches else category_label
        reasons.append("구매 의도(" + detail + ") → 블로그 제휴 비교·추천에 적합")
    if shorts_fit:
        detail = "·".join(shorts_matches) if shorts_matches else category_label
        reasons.append("숏폼 신호(" + detail + ") → 첫 2초 후킹 쇼츠에 적합")
    badges = []
    if affiliate_fit:
        badges.append(dict(OPPORTUNITY_BADGES[0]))
    if shorts_fit:
        badges.append(dict(OPPORTUNITY_BADGES[1]))
    if affiliate_fit and shorts_fit:
        recommended = "both"
        reason = "블로그 제휴 + 쇼츠 바이럴 모두 적합 · " + " / ".join(reasons)
    elif affiliate_fit:
        recommended = "blog_affiliate"
        reason = reasons[0]
    elif shorts_fit:
        recommended = "shorts_viral"
        reason = reasons[0]
    else:
        recommended = "none"
        reason = "수익형 신호 약함 — 구매 의도·바이럴 요소 미감지"
    return {
        "affiliate_fit": affiliate_fit,
        "shorts_fit": shorts_fit,
        "recommended_format": recommended,
        "recommended_format_label": OPPORTUNITY_FORMAT_LABELS.get(recommended, ""),
        "opportunity_badges": badges,
        "opportunity_reason": reason[:160],
    }


def classify_revenue_topic(topic: Any) -> dict[str, Any]:
    """Classify one trend title into the five short-form verticals or news/other."""
    text = str(topic or "").strip().casefold()
    news_term = _contains_news_term(text) if text else None
    if news_term:
        return {
            "revenue_category": NEWS_CATEGORY_KEY,
            "revenue_category_label": NEWS_CATEGORY_LABEL,
            "revenue_category_emoji": "📰",
            "revenue_excluded": True,
            "revenue_exclusion_reason": f"정치·사건·재난 등 비수익 시사 뉴스 (감지: {news_term})",
            "revenue_exclusion_term": news_term,
            **classify_revenue_opportunity(topic, NEWS_CATEGORY_KEY),
        }
    for key in REVENUE_CATEGORY_KEYS:
        if any(_contains_term(text, term) for term in _CATEGORY_TERMS[key]):
            meta = next(item for item in REVENUE_CATEGORIES if item["key"] == key)
            return {
                "revenue_category": key,
                "revenue_category_label": meta["label"],
                "revenue_category_emoji": meta["emoji"],
                "revenue_excluded": False,
                "revenue_exclusion_reason": None,
                "revenue_exclusion_term": None,
                **classify_revenue_opportunity(topic, key),
            }
    return {
        "revenue_category": OTHER_CATEGORY_KEY,
        "revenue_category_label": OTHER_CATEGORY_LABEL,
        "revenue_category_emoji": "🗂️",
        "revenue_excluded": False,
        "revenue_exclusion_reason": None,
        "revenue_exclusion_term": None,
        **classify_revenue_opportunity(topic, OTHER_CATEGORY_KEY),
    }


def annotate_trend_item(item: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of one trend dict with revenue classification fields."""
    if not isinstance(item, dict):
        return item
    annotated = dict(item)
    annotated.update(classify_revenue_topic(item.get("topic")))
    return annotated


def filter_trend_items(
    items: Iterable[dict[str, Any]],
    *,
    include_news: bool = False,
    revenue_category: str = "",
    opportunity_only: bool = False,
) -> list[dict[str, Any]]:
    """Annotate, then drop non-revenue news unless explicitly allowed.

    ``opportunity_only`` keeps only trends carrying a monetisation badge
    (💰 제휴 적합 or 🎬 쇼츠 적합).  News rows never carry a badge, so the
    opportunity filter and the default news exclusion stay consistent.
    """
    result = []
    category = str(revenue_category or "").strip()
    for item in items or []:
        if not isinstance(item, dict):
            continue
        annotated = annotate_trend_item(item)
        if not include_news and annotated.get("revenue_excluded"):
            continue
        if category and annotated.get("revenue_category") != category:
            continue
        if opportunity_only and not (annotated.get("affiliate_fit") or annotated.get("shorts_fit")):
            continue
        result.append(annotated)
    return result


def revenue_summary(items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Count annotated items per revenue category (6 verticals + other/news)."""
    buckets: dict[str, dict[str, Any]] = {}
    for item in items or []:
        if not isinstance(item, dict):
            continue
        key = str(item.get("revenue_category") or OTHER_CATEGORY_KEY)
        bucket = buckets.setdefault(key, {
            "category": key,
            "label": REVENUE_CATEGORY_LABELS.get(
                key,
                NEWS_CATEGORY_LABEL if key == NEWS_CATEGORY_KEY else OTHER_CATEGORY_LABEL,
            ),
            "signal_count": 0,
            "market_count": 0,
            "regions": set(),
        })
        bucket["signal_count"] += 1
        region = str(item.get("country_code") or item.get("region") or "").strip().upper()
        if region:
            bucket["regions"].add(region)
    order = {key: index for index, key in enumerate(REVENUE_CATEGORY_KEYS)}
    rows = []
    for bucket in buckets.values():
        bucket["market_count"] = len(bucket["regions"])
        bucket["regions"] = sorted(bucket["regions"])
        rows.append(bucket)
    rows.sort(key=lambda row: (
        order.get(row["category"], 100),
        -row["signal_count"],
        row["category"],
    ))
    return rows


def revenue_category_catalog() -> list[dict[str, str]]:
    """Serializable catalog for the API/UI chips."""
    return [dict(item) for item in REVENUE_CATEGORIES]
