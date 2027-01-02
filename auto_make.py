"""AI topic selection: after each collection, hand the best few found videos to the home PC.

The owner switches this on and sets how many per day. This module only chooses; the database function decides how many
may still be ordered today and refuses repeats, and a person gives the final approval of every finished video.

A video is chosen only when
  - no data expert objects and at least one growth expert agrees (trend_experts: result "pick" or "near"),
  - it is still on a chart and at most 48 hours old,
  - it is not about a death, accident, disaster, politics or a greeting (category and title),
  - film, entertainment and comedy are allowed only as short clips flagged for a person's check
    (review_flag + clip_rules: a 3-7 second key cut, narration and subtitles, source credit, unlisted pre-test),
  - nothing similar was ordered recently, and one run does not fill the day with a single category.
A video that is spreading fast (spread_velocity: speeding up or many new related uploads, in more than one country)
may also be chosen without the experts' pick. A song is chosen only that way and only as an explainer under the song
rules (review_flag + SONG_RULES: no original audio or re-upload, narration and subtitles, a 3-7 second cut with credit,
unlisted pre-test), because the song itself is someone else's work.
"""
from __future__ import annotations

import logging
import os
import re

from trend_experts import REACH_YES, analyse, topic_words

logger = logging.getLogger(__name__)
MAX_AGE_HOURS = 48
# sport, news and causes: they need the original footage or a news desk
SKIP_CATEGORIES = frozenset({"스포츠", "뉴스", "공익", ""})
# a song is someone else's work: it is made only as an explainer about a fast-spreading song, under SONG_RULES
MUSIC_CATEGORY = "음악"
SONG_RULES = (
    "노래 화제: 원곡 재업로드·전체 음원 사용 금지",
    "해설형만: 왜 뜨는지·어디서 퍼지는지 멘트와 자막 중심",
    "짧은 인용: 핵심 컷 3~7초, 원본 주소·제목 표기",
    "비공개 선테스트: 유튜브 비공개 업로드로 Content ID 통과 확인 뒤 공개",
)
# compilations and full-audio uploads cannot be explained without playing the song
_SONG_BLOCK = re.compile(r"full album|playlist|\b1 ?hour\b|\bloop\b|1시간|연속 ?듣기|모음|노래모음|작업용|플레이리스트", re.I)
# film, entertainment and comedy: allowed only as a short key cut with narration, subtitles, a source credit and an
# unlisted pre-test; every such order carries review_flag=True and clip_rules so a person checks it before release
CLIP_CATEGORIES = frozenset({"영화·애니", "연예·방송", "코미디"})
_CLIP = re.compile(
    r"movie|\bclips?\b|\bfilms?\b|pel[ií]cula|\bcine\b|\bscenes?\b|\bepisode\b|\bseason\b|\bdrama\b|\bseries\b|\banime\b|netflix|disney|marvel|"
    r"comedy|sitcom|funny|\bgags?\b|variety show|"
    r"영화|드라마|예능|연예|개그|코미디|명장면|시트콤|"
    r"シーン|映画|アニメ|ドラマ|バラエティ|お笑い|ภาพยนตร์|ละคร|فيلم|مسلسل|फिल्म", re.I)
CLIP_RULES = (
    "짧은 클립: 핵심 컷 3~7초만 사용",
    "멘트 합성: 해설·리액션 음성과 자막 중심",
    "출처 표기: 원본 영상 주소·제목 표기",
    "비공개 선테스트: 유튜브 비공개 업로드로 Content ID 통과 확인 뒤 공개",
)
_ROUTINE = re.compile(r"new ?year|happy 20\d\d|새해|año nuevo|christmas|크리스마스|giveaway|subscribe", re.I)
_HASHTAG = re.compile(r"#\S+")
_CARE = re.compile(
    r"\bdead\b|\bdeath\b|\bdies\b|\bkill|\bmurder|\bwar\b|\bbomb|shoot|\bgun\b|suicid|\brape|\bsex|\bnude|accident|\bcrash|funeral|\brip\b|"
    r"election|president|minister|\btrump\b|\bputin\b|muert|asesin|guerra|accidente|disaster|earthquake|\bflood|typhoon|wildfire|"
    r"사망|살인|전쟁|사고|자살|선거|대통령|재난|화재|지진|태풍|홍수|死亡|殺|戦争|事故|선정", re.I)
NAMES = {
    "KR": "한국", "US": "미국", "JP": "일본", "GB": "영국", "CA": "캐나다", "AU": "호주", "DE": "독일", "FR": "프랑스", "ES": "스페인",
    "IT": "이탈리아", "BR": "브라질", "MX": "멕시코", "IN": "인도", "ID": "인도네시아", "AE": "아랍에미리트", "AR": "아르헨티나", "AT": "오스트리아",
    "BD": "방글라데시", "BE": "벨기에", "CH": "스위스", "CL": "칠레", "CO": "콜롬비아", "DK": "덴마크", "EG": "이집트", "FI": "핀란드",
    "HK": "홍콩", "IE": "아일랜드", "IL": "이스라엘", "KE": "케냐", "MY": "말레이시아", "NG": "나이지리아", "NL": "네덜란드", "NO": "노르웨이",
    "NZ": "뉴질랜드", "PH": "필리핀", "PK": "파키스탄", "PL": "폴란드", "PT": "포르투갈", "SA": "사우디아라비아", "SE": "스웨덴", "SG": "싱가포르",
    "TH": "태국", "TR": "튀르키예", "TW": "대만", "VN": "베트남", "ZA": "남아프리카",
}
_RESULT = {"pick": 2, "near": 1}
_WHY = {"spread": "확산: 지금 속도가 전보다 {ratio}배입니다.", "channel": "채널: {channel}", "korea": "한국 시장: {spread}개국에 떴고 한국 차트에는 없습니다."}


def plain_title(title):
    """The title without its hashtags: what a viewer reads and what is worth translating."""
    return re.sub(r"\s+", " ", _HASHTAG.sub(" ", str(title))).strip()


def is_song(item):
    return item.get("kind") == "music" or str(item.get("category") or "") == MUSIC_CATEGORY


def song_allowed(item):
    """A song passes only when it is not a compilation or full-audio upload; it is then made as an explainer."""
    return not _SONG_BLOCK.search(str(item.get("title") or ""))


def needs_clip_review(category, title):
    """Film, entertainment and comedy (by category or title) are kept only as short clips flagged for a person."""
    return str(category or "") in CLIP_CATEGORIES or bool(_CLIP.search(str(title or "")))


def reasons(opinion):
    """Plain sentences for the approval screen, only from votes that say yes."""
    votes, facts = dict(zip(("spread", "channel", "korea", "make"), opinion["votes"])), opinion["facts"]
    out = []
    for name, text in _WHY.items():
        if votes[name] == "yes":
            reach = facts.get("reach") or 0
            channel = f"조회수가 구독자의 {reach:,.0f}배입니다." if reach >= REACH_YES else f"같은 소재가 다른 채널 {facts.get('channels')}곳에서도 떴습니다."
            out.append(text.format(ratio=facts.get("ratio"), spread=facts.get("spread"), channel=channel))
    if votes["make"] == "yes":
        out.append(f"제작: {facts.get('make')}입니다.")
    return out


def choose(items, opinions, taken=(), limit=3, spread=None):
    """Best first. ``taken`` holds titles and addresses of recent orders; ``spread`` maps video ids that are
    spreading fast (spread_velocity.is_candidate) to their search result."""
    spread = spread or {}
    used_urls = {t for t in taken if str(t).startswith("https://")}
    used_words = [topic_words(t) for t in taken if not str(t).startswith("https://")]
    ranked = []
    for item in items or []:
        opinion = opinions.get(item.get("id"))
        fast = spread.get(item.get("id"))
        picked = bool(opinion and opinion["result"] in _RESULT and "no" not in opinion["votes"])
        song = is_song(item)
        if song and not (fast and song_allowed(item)):
            continue  # a song only as a fast-spreading explainer
        if not song and item.get("kind") != "video":
            continue
        if not (picked or fast):
            continue
        if (item.get("category") in SKIP_CATEGORIES or item["age_hours"] > MAX_AGE_HOURS or item["url"] in used_urls
                or not any(market.get("active") for market in item.get("markets") or [])
                or _CARE.search(item["title"])):
            continue
        plain = plain_title(item["title"])
        words = topic_words(plain)
        if len(words) < 2 or len(plain) < 12 or _ROUTINE.search(item["title"]) or any(len(words & old) >= 2 for old in used_words):
            continue
        opinion = opinion or {"result": "spread", "votes": ["unknown"] * 4, "facts": {}}
        rank = max(_RESULT.get(opinion["result"], 0), 2 if fast else 0)
        ranked.append(((rank, bool(fast), opinion["votes"].count("yes"), item.get("rate_per_hour") or 0),
                       item, {**opinion, "spread": fast}, words))
    ranked.sort(key=lambda row: row[0], reverse=True)
    chosen, categories = [], set()
    for fresh_only in (True, False):  # one per category first, then fill up
        for _, item, opinion, words in ranked:
            if len(chosen) >= limit:
                break
            if item["id"] in {c[0]["id"] for c in chosen} or (fresh_only and item["category"] in categories) or any(len(words & c[2]) >= 2 for c in chosen):
                continue
            categories.add(item["category"])
            chosen.append((item, opinion, words))
    return [(item, opinion) for item, opinion, _ in chosen]


def order_item(item, opinion, title_ko, names):
    """The same measured facts a person's click would send, plus who chose it and why."""
    codes = [market["code"] for market in item["markets"]]
    many = len(item["route"]) > 1
    label = lambda group: [names.get(code, code) for code in group]  # noqa: E731
    auto = {
        "title": item["title"][:300], "title_ko": (title_ko or "")[:300], "category": item["category"][:60], "url": item["url"],
        "age_hours": item["age_hours"], "views": item["views"] or 0, "rate_per_hour": round(item.get("rate_per_hour") or 0),
        "first": label(item["route"][0]["markets"][:3]) if many else [],
        "then": label([code for step in item["route"][1:] for code in step["markets"]][:4]) if many else [],
        "markets": [] if many else label(codes[:5]), "countries": len(codes), "in_korea": "KR" in codes or "KR" in item.get("charts", []),
        "by": "ai", "why": reasons(opinion)[:4],
    }
    if opinion.get("spread"):
        from spread_velocity import reasons as spread_reasons
        auto["why"] = (spread_reasons(opinion["spread"]) + auto["why"])[:6]
    if is_song(item):
        # the song rules come first and replace the clip rules: no original audio, an explainer only
        auto["category"] = MUSIC_CATEGORY
        auto["review_flag"] = True
        auto["clip_rules"] = list(SONG_RULES)
    elif needs_clip_review(item.get("category"), item.get("title")):
        auto["review_flag"] = True
        auto["clip_rules"] = list(CLIP_RULES)
    return {"title": (title_ko or plain_title(item["title"]))[:200], "auto": auto}


def fast_spreading(items, now=None, env=None):
    """{video id: search result} for seeds spreading fast enough to make; empty when switched off or without a key."""
    import spread_velocity as sv

    env = os.environ if env is None else env
    key = str(env.get("NEXUS_YOUTUBE_DATA_API_KEY") or "").strip()
    if not sv.enabled(env) or not key:
        return {}
    try:
        results, spent = sv.spread_search(items, key=key, now=now, budget=sv.run_budget(env))
    except Exception as exc:  # noqa: BLE001 - the ordinary picks still go ahead
        logger.warning("spread search skipped (%s)", type(exc).__name__)
        return {}
    by_id = {item["id"]: item for item in items or []}
    fast = {vid: result for vid, result in results.items() if sv.is_candidate(by_id.get(vid, {}), result)}
    logger.info("spread search: %s seeds, %s units, %s fast", len(results), spent, len(fast))
    return fast


def run(admin, now=None):
    """Called by the collector after a saved run. Returns how many orders were placed."""
    plans = [p for p in admin.rpc("list_auto_make_plans", {}) or [] if int(p.get("remaining") or 0) > 0]
    if not plans:
        return 0
    from hosted_spread_map import build_spread_map, wide_rows
    from hosted_translation import translate_texts

    rows, scans = wide_rows(admin.rpc("get_public_trend_video_map", {}))
    items = build_spread_map(rows, now, scans)["items"]
    opinions = analyse(admin.rpc("get_public_trend_expert_points", {"p_source": "wide", "p_days": 14}))["now"]
    spread = fast_spreading(items, now)
    placed = 0
    for plan in plans:
        # a few spares: the database skips what it already knows
        chosen = choose(items, opinions, plan.get("recent") or [], int(plan["remaining"]) + 2, spread=spread)
        korean = {t["source"]: t.get("text") for t in translate_texts([plain_title(item["title"]) for item, _ in chosen], "ko", budget_seconds=6) if t.get("translated")}
        orders = [order_item(item, opinion, korean.get(plain_title(item["title"])[:240]), NAMES) for item, opinion in chosen]
        count = int(admin.rpc("place_auto_make_orders", {"p_workspace_id": plan["workspace_id"], "p_items": orders}) or 0) if orders else 0
        logger.info("auto make: %s candidates, %s ordered", len(orders), count)
        placed += count
    return placed
