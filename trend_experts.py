"""Four data experts. Each one answers a different question from different evidence, without any AI model.

  spread   확산       Is it speeding up or cooling down?          recent speed against the speed before
  channel  채널       Is it the topic, or only this channel?      views per subscriber, other channels on the topic
  korea    한국 시장  Did it travel, and is Korea still open?     countries, Korean chart, Korean videos on the topic
  make     제작       Can this workspace make it?                 category and length

A vote is "yes", "no", "mixed" or "unknown". Missing evidence is "unknown", never a guess.
Votes are not averaged: a "no" from 제작 excludes the video whatever the others say.

Scoring: only 확산 and 채널 can be checked against the original video's views a day later. Whether
the Korean gap was real and whether our version works can only be seen from our own published
videos, so 한국 시장 and 제작 have no score here.

The thresholds are starting points chosen before looking at results, not tuned to the history.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime

from hosted_spread_map import content_kind

EXPERTS = ("spread", "channel", "korea", "make")
SCORED = ("spread", "channel")
GOALS = {"x2": None, "100000": 100000, "500000": 500000}
MAX_NOW = 2500
TOPIC_MAX_SHARE = 0.01  # a word in more than 1% of titles says nothing about a topic
REGION_MAX_SHARE = 0.03
# Views per subscriber. On 2027-01-01 a quarter of the 4,160 stored videos were below 1.6, half below 7.9 and a
# third above 22.8. "yes" is about the top third and "no" the bottom quarter; outcomes were not looked at.
REACH_YES, REACH_NO = 20.0, 1.5
_GENERIC = frozenset(
    "shorts short viral video videos trending fyp foryou foryoupage youtube youtubeshorts shortvideo shortsvideo ytshorts "
    "shortsfeed reels tiktok funny comedy vlog new official full part episode ep the and for with this that you your from "
    "how what why when was are not but his her she him they will can get que los las una por con para del como der die das "
    "und ist les des une pour dans 쇼츠 영상 유튜브 구독 좋아요 일상 브이로그 shortvideos explore status live day 2026 2027".split())
_HANGUL = re.compile(r"[가-힣]")
# What the current tools make well: narrated explanation with a presenter, images and captions.
_MAKE_YES = {"26": "설명형으로 만들 수 있는 분야", "27": "설명형으로 만들 수 있는 분야", "28": "설명형으로 만들 수 있는 분야"}
_MAKE_NO = {"10": "음악 자체가 내용", "17": "경기 영상이 필요", "25": "뉴스·시사"}
_MAKE_MIXED = {"15": "실제 동물 영상이 필요할 수 있음", "20": "게임 화면이 필요할 수 있음", "1": "원작 장면이 필요할 수 있음",
               "19": "현장 영상이 필요할 수 있음", "2": "실물 영상이 필요할 수 있음"}


def _ts(value):
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp() if value else None
    except ValueError:
        return None


def topic_words(title):
    """Words that could name a topic. A hashtag and the same plain word are one word."""
    text = unicodedata.normalize("NFKC", str(title or "")).casefold()
    # letters, digits and combining marks stay together: Hindi or Thai vowel signs are marks, not separators
    words = set("".join(c if unicodedata.category(c)[0] in "LNM" else " " for c in text).split())
    return {word for word in words if len(word) >= 2 and not word.isdigit() and word not in _GENERIC
            and (len(word) >= 3 or not word.isascii())}


class Topics:
    """Other videos that share at least two rare title words. Same words, not same meaning: a topic told in
    another language or with other words is missed, so the count is a lower bound."""

    def __init__(self, points):
        self.points = points
        words = [topic_words(point["t"]) for point in points]
        share = Counter(word for group in words for word in group)
        limit = max(8, int(len(points) * TOPIC_MAX_SHARE))
        # "mein" or "para" is rare in the world but ordinary in one country, so each country has its own check too
        titles, local = Counter(point.get("r") for point in points), defaultdict(Counter)
        for point, group in zip(points, words):
            local[point.get("r")].update(group)
        ordinary = {word for region, counts in local.items() if titles[region] >= 40
                    for word, count in counts.items() if count > max(2, titles[region] * REGION_MAX_SHARE)}
        self.words = [{word for word in group if 2 <= share[word] <= limit and word not in ordinary} for group in words]
        self.index = defaultdict(list)
        for place, group in enumerate(self.words):
            for word in group:
                self.index[word].append(place)

    def others(self, place, until=None):
        """(videos, known channels, Korean-title videos) on the same topic, first seen by ``until``."""
        shared = Counter(other for word in self.words[place] for other in self.index[word] if other != place)
        mine = self.points[place].get("ch")
        videos, channels, korean = 0, set(), 0
        for other, count in shared.items():
            point = self.points[other]
            if count < 2 or (until is not None and (_ts(point.get("t0")) or 0) > until) or (mine and point.get("ch") == mine):
                continue
            videos += 1
            if point.get("ch"):
                channels.add(point["ch"])
            korean += bool(_HANGUL.search(str(point["t"] or "")))
        return videos, len(channels), korean


def judge(point, at, views, before_at, before_views, topic):
    """Votes and the numbers behind them at one moment. ``topic`` is the answer of Topics.others."""
    published, votes, facts = _ts(point.get("p")), {}, {}
    gap = (at - before_at) / 3600 if at and before_at else 0
    age_before = (before_at - published) / 3600 if before_at and published else 0
    if gap >= 1 and age_before >= 0.5 and before_views:
        recent, earlier = max(0, views - before_views) / gap, before_views / age_before
        ratio = recent / earlier
        facts.update(ratio=round(ratio, 2), recent=round(recent))
        votes["spread"] = "yes" if ratio >= 1 else "no" if ratio < 0.4 else "mixed"
    else:
        votes["spread"] = "unknown"

    same, channels, korean = topic
    subs = point.get("s")
    reach = views / subs if subs else None
    facts.update(reach=round(reach, 2) if reach is not None else None, same=same, channels=channels)
    if (reach is not None and reach >= REACH_YES) or channels >= 3:
        votes["channel"] = "yes"
    elif reach is None:
        votes["channel"] = "unknown"
    else:
        votes["channel"] = "no" if reach < REACH_NO and same < 2 else "mixed"

    on_chart = bool(point.get("kr")) and (_ts(point["kr"]) or 0) <= at
    spread = point.get("n") or 1
    facts.update(kr=on_chart, korean=korean, spread=spread)
    native = bool(_HANGUL.search(str(point.get("t") or "")))
    votes["korea"] = "no" if on_chart or native else "yes" if spread >= 3 and not korean else "mixed"
    facts["native"] = native

    category, seconds = str(point.get("c") or ""), point.get("d")
    if category in _MAKE_NO:
        votes["make"], facts["make"] = "no", _MAKE_NO[category]
    elif category in _MAKE_YES:
        votes["make"], facts["make"] = ("mixed", "길이가 3분을 넘음") if seconds and seconds > 180 else ("yes", _MAKE_YES[category])
    elif category in _MAKE_MIXED:
        votes["make"], facts["make"] = "mixed", _MAKE_MIXED[category]
    elif category:
        votes["make"], facts["make"] = "mixed", "출연자나 상황에 기대는 영상일 수 있음"
    else:
        votes["make"], facts["make"] = "unknown", "분야를 모름"
    facts["seconds"] = seconds
    return votes, facts


def conclude(votes):
    """pick = both growth experts agree, near = one does and nobody objects, split, drop, thin. Never an average."""
    if votes["make"] == "no":
        return "drop"
    if votes["spread"] == "unknown":  # seen once: nobody can say yet whether it is still growing
        return "thin"
    growth = [votes["spread"], votes["channel"]]
    if "yes" in growth and "no" in growth:
        return "split"
    if "no" in growth or votes["korea"] == "no":
        return "split" if "yes" in growth else "drop"
    return "pick" if growth == ["yes", "yes"] else "near" if "yes" in growth else "thin"


def scoreboard(judged):
    """How often the videos behind each vote reached each goal a day later. Unmeasured ones are counted apart."""
    board = {}
    for goal, gain in GOALS.items():
        def hit(now, later, gain=gain):
            return later >= 2 * now if gain is None else later - now >= gain
        table = {"all": [0, 0, 0]}
        for votes, now, later in judged:
            keys = ["all"] + [f"{name}:{votes[name]}" for name in SCORED] + [f"result:{conclude(votes)}"]
            for key in keys:
                row = table.setdefault(key, [0, 0, 0])  # hits, measured, all
                row[2] += 1
                if later is not None:
                    row[1] += 1
                    row[0] += hit(now, later)
        board[goal] = table
    return board


def analyse(payload):
    """Votes on today's videos and the record of the same votes in the past."""
    payload = payload if isinstance(payload, dict) else {}
    points = [p for p in payload.get("points") or []
              if content_kind(p.get("t"), bool(p.get("m")) or str(p.get("c") or "") == "10") == "video"]
    topics, last = Topics(points), _ts(payload.get("last_run"))
    judged, now = [], {}
    for place, point in enumerate(points):
        at, before = _ts(point.get("t1")), _ts(point.get("t0"))
        if at and point.get("v1"):
            votes, _ = judge(point, at, point["v1"], before, point.get("v0"), topics.others(place, at))
            judged.append((votes, point["v1"], point.get("later")))
    latest = [(place, point) for place, point in enumerate(points) if last and _ts(point.get("tl")) == last]
    speed = lambda point: point["vl"] / max(1, (last - (_ts(point.get("p")) or last)) / 3600)  # noqa: E731
    for place, point in sorted(latest, key=lambda pair: -speed(pair[1]))[:MAX_NOW]:
        votes, facts = judge(point, last, point["vl"], _ts(point.get("tp")), point.get("vp"), topics.others(place))
        now[point["id"]] = {"votes": [votes[name] for name in EXPERTS], "result": conclude(votes), "facts": facts}
    return {"experts": list(EXPERTS), "scored": list(SCORED), "last_run": payload.get("last_run"),
            "now": now, "board": scoreboard(judged), "judged": len(judged),
            "measured": sum(later is not None for _, _, later in judged)}
