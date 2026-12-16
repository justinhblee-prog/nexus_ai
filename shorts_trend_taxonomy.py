"""Interest-first taxonomy for Shorts discovery.

This classifier labels topics; it never claims that a search/news signal proves
Shorts popularity. Video-performance evidence is required for recommendation.
"""
from __future__ import annotations

import re
from typing import Any

# Conservative multilingual terms. Unknown or ambiguous phrases remain reviewable.
_CATEGORY_TERMS = {
    "animals_nature": (
        "cat", "cats", "dog", "dogs", "puppy", "kitten", "wildlife", "animal",
        "pet care", "pet grooming", "pet training", "pet adoption", "pet food", "pet health",
        "cute pets", "pets compilation", "pet vlog", "pet rescue", "dog training", "cat care",
        "동물", "고양이", "강아지", "반려견", "반려묘", "반려동물", "반려동물 케어", "반려견 훈련", "반려묘 돌봄", "야생동물", "자연",
        "猫", "犬", "子犬", "子猫", "動物", "ペットケア", "ペットのお世話", "犬のしつけ", "猫の飼い方", "野生動物", "自然",
    ),
    "food_cooking": (
        "recipe", "cooking", "food", "먹방", "요리", "레시피", "맛집", "디저트",
        "커피", "라면", "김밥", "치킨", "베이킹",
        "料理", "レシピ", "グルメ", "食べ物", "スイーツ", "コーヒー", "ラーメン",
    ),
    "beauty_fashion": (
        "makeup", "beauty", "skincare", "fashion", "outfit", "hairstyle",
        "메이크업", "뷰티", "화장품", "패션", "코디", "헤어스타일",
        "メイク", "美容", "スキンケア", "ファッション", "コーデ", "ヘアスタイル",
    ),
    "technology_ai": (
        "artificial intelligence", "ai", "chatgpt", "gpt", "robot", "robotics",
        "technology", "tech gadget", "smartphone", "인공지능", "챗지피티", "로봇",
        "신기술", "스마트폰",
        "人工知能", "生成AI", "チャットGPT", "ロボット", "テクノロジー", "スマートフォン",
    ),
    "travel_lifestyle": (
        "travel", "여행", "hotel", "cafe", "lifestyle", "daily life", "vlog", "camping", "interior",
        "home organization", "room makeover", "desk setup", "cleaning routine",
        "fitness", "workout", "exercise routine", "yoga", "pilates", "gym routine", "gardening", "plant care",
        "일상", "브이로그", "캠핑", "인테리어", "집꾸미기", "정리정돈", "청소 루틴", "방 꾸미기", "홈카페", "운동 루틴",
        "홈트", "헬스", "운동", "요가", "필라테스", "스트레칭", "가드닝", "식물 키우기",
        "旅行", "旅", "ホテル", "カフェ", "ライフスタイル", "日常", "Vlog", "キャンプ", "インテリア",
        "収納", "片付け", "掃除", "部屋づくり", "デスク周り", "ルーティン", "筋トレ", "運動", "ヨガ", "ピラティス", "ストレッチ", "ガーデニング", "植物の育て方",
    ),
    "sports_gaming": (
        "football", "basketball", "baseball", "soccer", "tennis", "volleyball",
        "badminton", "table tennis", "golf", "swimming", "surfing", "skateboarding",
        "skiing", "snowboarding", "cycling", "running", "track and field", "athletics",
        "marathon", "boxing", "martial arts", "wrestling", "fishing", "chess", "board game",
        "motorsport", "formula 1", "formula one", "f1", "gaming", "game", "video game", "gameplay",
        "speedrun", "speedruns", "puzzle game", "puzzle games",
        "roblox", "fortnite", "esports", "스포츠", "축구", "야구", "농구", "테니스",
        "배구", "배드민턴", "탁구", "골프", "수영", "서핑", "스케이트보드", "스키",
        "달리기", "육상", "복싱", "격투기", "레슬링", "낚시", "체스", "보드게임", "퍼즐 게임",
        "스노보드", "사이클", "마라톤", "모터스포츠", "포뮬러원", "게임", "게임 플레이",
        "마인크래프트", "로블록스", "포트나이트", "이스포츠",
        "スポーツ", "サッカー", "野球", "バスケ", "テニス", "バレーボール",
        "バドミントン", "卓球", "ゴルフ", "水泳", "サーフィン", "スケートボード",
        "スキー", "スノーボード", "サイクリング", "ランニング", "陸上競技", "ボクシング",
        "格闘技", "レスリング", "釣り", "チェス", "ボードゲーム", "パズルゲーム", "マラソン", "モータースポーツ",
        "フォーミュラ1", "ゲーム", "ゲームプレイ", "マインクラフト", "ロブロックス",
        "フォートナイト", "eスポーツ",
    ),
    "knowledge_discovery": (
        "science", "space", "history", "fact", "discovery", "experiment",
        "study", "study tips", "productivity", "programming", "coding", "tutorial", "how to",
        "diy", "crafts", "handmade", "crochet", "knitting", "woodworking", "art tutorial",
        "photography", "photo editing", "drawing", "painting", "watercolor", "sketching", "calligraphy",
        "guitar tutorial", "piano practice", "instrument lesson", "music tutorial",
        "과학", "우주", "역사", "상식", "퀴즈", "실험", "발견", "공부법", "공부 팁", "생산성",
        "언어 학습", "코딩 강좌", "사용법", "튜토리얼", "DIY", "공예", "수공예", "뜨개질", "코바늘", "목공", "만들기",
        "사진 촬영", "사진 편집", "그림 그리기", "수채화", "드로잉", "캘리그라피", "기타 강좌", "피아노 연습", "악기 레슨",
        "科学", "宇宙", "歴史", "雑学", "クイズ", "実験", "発見", "勉強法", "学習", "生産性",
        "語学学習", "プログラミング", "使い方", "チュートリアル", "手作り", "編み物", "かぎ針編み", "木工", "DIY", "工作",
        "写真撮影", "写真編集", "絵を描く", "水彩画", "スケッチ", "書道", "ギター練習", "ピアノ練習", "楽器レッスン",
    ),
    "movies_anime_tv": (
        "movie", "movies", "film", "cinema", "tv show", "television", "drama", "k-drama",
        "anime", "manga", "webtoon", "comic", "comics", "book review", "novel",
        "streaming series", "movie review", "drama review", "netflix", "disney plus",
        "영화", "영화 리뷰", "드라마", "드라마 리뷰", "애니메이션", "애니", "웹툰", "만화",
        "웹소설", "예능", "넷플릭스", "시리즈", "영화 추천", "드라마 추천",
        "映画", "映画レビュー", "ドラマ", "ドラマレビュー", "アニメ", "漫画", "マンガ",
        "ウェブトゥーン", "韓国ドラマ", "映画鑑賞", "配信シリーズ", "Netflix",
    ),
    "music_audio": (
        "music", "song", "songs", "music video", "music videos", "album", "soundtrack",
        "cover song", "singing", "karaoke", "remix", "music production", "beat making",
        "hip hop", "rap music", "live music", "music festival", "instrumental music",
        "beatboxing", "dj set",
        "음악", "노래", "노래 커버", "커버곡", "뮤직비디오", "발라드", "힙합",
        "노래방", "작곡", "편곡", "악기 연주", "음원", "보컬", "비트박스",
        "音楽", "カバー曲", "歌ってみた", "歌唱", "カラオケ", "作曲", "編曲", "楽曲",
        "音楽制作", "ミュージックビデオ", "ヒップホップ", "J-POP", "音源",
        "ボーカル", "ライブ音楽", "演奏", "ビートボックス",
    ),
    "people_culture": (
        "celebrity", "actor", "singer", "k-pop", "concert", "연예인",
        "아이돌", "가수", "배우", "케이팝", "문화",
        "芸能人", "アイドル", "歌手", "俳優", "K-POP", "文化", "コンサート",
    ),
    "products_shopping": (
        "product review", "unboxing", "shopping", "deal", "gadget review",
        "제품 리뷰", "언박싱", "쇼핑", "가성비", "추천템", "구매",
        "商品レビュー", "開封", "買い物", "ショッピング", "おすすめ商品", "購入",
    ),
    "entertainment": (
        "meme", "funny", "comedy", "prank", "challenge", "dance", "viral trend",
        "밈", "웃긴", "코미디", "몰카", "챌린지", "댄스", "반전", "asmr", "에이에스엠알",
        "satisfying", "oddly satisfying", "daily routine",
        "힐링 영상", "만족 영상", "리액션", "반응 영상",
        "ミーム", "面白い", "お笑い", "ドッキリ", "チャレンジ", "ダンス", "流行", "ASMR",
        "気持ちいい", "すっきり",
        "癒やし動画", "リアクション", "気持ちいい動画",
    ),
    "family_parenting": (
        "parenting", "parenthood", "newborn", "baby care", "toddler", "kids activities",
        "family vlog", "pregnancy", "parenting tips",
        "육아", "육아 브이로그", "신생아", "아기 돌보기", "아이 놀이", "가족 브이로그", "임신", "육아 팁",
        "子育て", "育児", "新生児", "赤ちゃんのお世話", "子どもの遊び", "家族Vlog", "妊娠", "育児のコツ",
    ),
    "business_finance": (
        "personal finance", "budgeting", "saving money", "investing basics", "small business",
        "entrepreneurship", "side hustle", "career advice", "job interview", "resume tips",
        "재테크", "가계부", "절약", "저축", "투자 기초", "소상공인", "창업", "부업", "취업 팁", "면접 준비", "이력서",
        "家計管理", "節約", "貯金", "投資の基礎", "個人事業", "起業", "副業", "キャリア相談", "面接対策", "履歴書",
    ),
    "automotive": (
        "car review", "car maintenance", "cars", "motorcycle", "motorbike",
        "electric vehicle", "ev review", "driving tips", "car detailing",
        "자동차", "차량 리뷰", "자동차 정비", "오토바이", "전기차", "운전 팁", "세차",
        "車レビュー", "車の整備", "自動車", "バイク", "電気自動車", "運転のコツ", "洗車",
    ),
}

_PUBLIC_INTEREST_TERMS = (
    "murder", "homicide", "killed", "killings", "mass shooting", "terror attack",
    "war crime", "crime", "criminal", "assault", "rape", "kidnapping", "bombing", "fatal crash",
    "earthquake", "tsunami", "disaster", "breaking news", "election results",
    "살인", "살해", "총격", "테러", "전쟁 범죄", "범죄", "폭행", "성폭력", "납치",
    "폭탄", "사망 사고", "지진", "쓰나미", "재난", "속보", "선거 결과",
    "殺人", "殺害", "銃撃", "テロ", "犯罪", "暴行", "誘拐", "爆発", "地震", "津波", "災害", "速報", "選挙結果",
)

_LABELS = {
    "entertainment": "Entertainment",
    "animals_nature": "Animals & Nature",
    "food_cooking": "Food & Cooking",
    "beauty_fashion": "Beauty & Fashion",
    "technology_ai": "Technology & AI",
    "travel_lifestyle": "Travel & Lifestyle",
    "sports_gaming": "Sports & Gaming",
    "knowledge_discovery": "Knowledge & Discovery",
    "movies_anime_tv": "Movies, Anime & TV",
    "music_audio": "Music & Audio",
    "people_culture": "People & Culture",
    "products_shopping": "Products & Shopping",
    "family_parenting": "Family & Parenting",
    "business_finance": "Business & Finance",
    "automotive": "Automotive",
    "public_interest": "Public Interest",
    "unclassified": "Unclassified",
}


def _contains_term(text: str, term: str) -> bool:
    term = term.casefold().strip()
    if not term:
        return False
    if re.fullmatch(r"[a-z0-9 ]+", term):
        return re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text) is not None
    return term in text


def _contains_public_interest_term(text: str) -> bool:
    """Avoid treating common figurative Korean wording as a crime/news topic."""
    for term in _PUBLIC_INTEREST_TERMS:
        if term == "살인" and re.search(r"살인적(?:인)?", text):
            continue
        if _contains_term(text, term):
            return True
    return False


def classify_shorts_topic(topic: Any, *, has_video_performance_evidence: bool = False,
                          video_format_verified: bool = False) -> dict[str, Any]:
    """Return a cautious category and a recommendation gate for one topic."""
    text = str(topic or "").strip().casefold()
    if not text:
        category = "unclassified"
    elif _contains_public_interest_term(text):
        category = "public_interest"
    else:
        category = next(
            (name for name, terms in _CATEGORY_TERMS.items()
             if any(_contains_term(text, term) for term in terms)),
            "unclassified",
        )

    if category == "public_interest":
        status = "excluded_public_interest"
        eligible = False
        reason = "공익·사건성 이슈로 일반 Shorts 소재 추천에서 제외"
    elif category == "unclassified":
        status = "review_required"
        eligible = False
        reason = "콘텐츠 성격을 확인할 근거가 부족함"
    elif has_video_performance_evidence and video_format_verified:
        status = "performance_evidence_available"
        eligible = True
        reason = "Shorts 형식과 영상 성과 근거 확인됨"
    elif has_video_performance_evidence:
        status = "short_form_candidate_format_unverified"
        eligible = False
        reason = "짧은 영상의 성과는 확인됐지만 Shorts 형식 검증이 필요함"
    else:
        status = "candidate_requires_video_evidence"
        eligible = False
        reason = "관심 주제 후보이며 실제 영상 성과 확인이 필요함"

    return {
        "content_category": category,
        "content_category_label": _LABELS[category],
        "shorts_recommendation_status": status,
        "shorts_recommendation_eligible": eligible,
        "shorts_recommendation_reason": reason,
        "video_performance_evidence": bool(has_video_performance_evidence),
        "video_format_verified": bool(video_format_verified),
    }
