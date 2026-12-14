"""Opt-in, ephemeral NAVER API HUB Search Trend client.

This module intentionally does not persist, cache, rank, or normalize provider
ratios. Callers must supply a durable monthly budget guard before any request.
"""
from __future__ import annotations

import math
import os
from datetime import date, datetime, timedelta, timezone
from typing import Callable

import requests

NAVER_SEARCH_TREND_URL = "https://naverapihub.apigw.ntruss.com/search-trend/v1/search"
NAVER_SOURCE_URL = "https://api.ncloud-docs.com/docs/en/naver-api-hub-search-trend"
NAVER_REQUEST_TIMEOUT = 8
NAVER_MAX_GROUPS = 5
NAVER_MAX_KEYWORDS_PER_GROUP = 20
NAVER_PROVIDER_MONTHLY_LIMIT = 50_000
NAVER_DEFAULT_MONTHLY_BUDGET = 1_000
NAVER_MAX_RESPONSE_RESULTS = NAVER_MAX_GROUPS
NAVER_MAX_POINTS_PER_RESULT = 5_000


class NaverDataLabError(RuntimeError):
    """Safe-to-display provider error without credential material."""


def _validate_groups(keyword_groups: list[dict]) -> list[dict]:
    if not isinstance(keyword_groups, list) or not 1 <= len(keyword_groups) <= NAVER_MAX_GROUPS:
        raise ValueError("keyword_groups must contain between 1 and 5 groups")
    normalized = []
    for group in keyword_groups:
        if not isinstance(group, dict):
            raise ValueError("each keyword group must be an object")
        raw_name = group.get("groupName")
        name = raw_name.strip() if isinstance(raw_name, str) else ""
        keywords = group.get("keywords")
        if (
            not name
            or len(name) > 100
            or any(ord(char) < 32 or ord(char) == 127 for char in name)
            or not isinstance(keywords, list)
            or not 1 <= len(keywords) <= NAVER_MAX_KEYWORDS_PER_GROUP
        ):
            raise ValueError("each group requires a clean name of at most 100 characters and 1 to 20 keywords")
        clean_keywords = []
        for keyword in keywords:
            value = keyword.strip() if isinstance(keyword, str) else ""
            if (
                not value
                or len(value) > 100
                or any(ord(char) < 32 or ord(char) == 127 for char in value)
            ):
                raise ValueError("keywords must be clean, non-empty strings of at most 100 characters")
            clean_keywords.append(value)
        normalized.append({"groupName": name, "keywords": clean_keywords})
    return normalized


def fetch_naver_datalab_trends(
    keyword_groups: list[dict],
    *,
    start_date: str,
    end_date: str,
    time_unit: str = "date",
    budget_guard: Callable[[str, int], bool] | None = None,
    session=requests,
) -> dict:
    """Fetch a single ephemeral snapshot; never store or cache the returned ratios.

    budget_guard receives the UTC YYYY-MM month and configured local monthly
    request budget. It must atomically reserve one request in durable shared
    storage and return False when the budget is exhausted.
    """
    if os.getenv("NEXUS_NAVER_DATALAB_ENABLED", "").strip().lower() not in {"true", "1", "yes", "on"}:
        raise NaverDataLabError("NAVER DataLab adapter is disabled")
    client_id = os.getenv("NEXUS_NAVER_DATALAB_CLIENT_ID", "").strip()
    client_secret = os.getenv("NEXUS_NAVER_DATALAB_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        raise NaverDataLabError("NAVER API HUB credentials are not configured")
    if budget_guard is None:
        raise NaverDataLabError("A durable monthly request-budget guard is required")

    try:
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)
    except (TypeError, ValueError) as exc:
        raise ValueError("dates must use YYYY-MM-DD") from exc
    today = datetime.now(timezone.utc).date()
    if (
        start.isoformat() != start_date
        or end.isoformat() != end_date
        or start < date(2016, 1, 1)
        or end < start
        or end > today + timedelta(days=1)
        or (end - start).days > 365
    ):
        raise ValueError("NAVER Search Trend date range must be valid, non-future, and at most 366 calendar days")
    if time_unit not in {"date", "week", "month"}:
        raise ValueError("time_unit must be date, week, or month")

    groups = _validate_groups(keyword_groups)
    try:
        budget = int(os.getenv("NEXUS_NAVER_DATALAB_MONTHLY_BUDGET", str(NAVER_DEFAULT_MONTHLY_BUDGET)))
    except ValueError as exc:
        raise NaverDataLabError("NAVER monthly request budget is invalid") from exc
    if not 1 <= budget <= NAVER_PROVIDER_MONTHLY_LIMIT:
        raise NaverDataLabError("NAVER monthly request budget is outside the allowed range")

    month = datetime.now(timezone.utc).strftime("%Y-%m")
    try:
        reserved = budget_guard(month, budget)
    except Exception:
        raise NaverDataLabError("NAVER monthly request budget could not be reserved") from None
    if reserved is not True:
        raise NaverDataLabError("NAVER monthly request budget exhausted")

    payload = {
        "startDate": start.isoformat(),
        "endDate": end.isoformat(),
        "timeUnit": time_unit,
        "keywordGroups": groups,
    }
    headers = {
        "X-NCP-APIGW-API-KEY-ID": client_id,
        "X-NCP-APIGW-API-KEY": client_secret,
        "Content-Type": "application/json",
    }
    try:
        response = session.post(
            NAVER_SEARCH_TREND_URL,
            headers=headers,
            json=payload,
            timeout=NAVER_REQUEST_TIMEOUT,
            allow_redirects=False,
        )
        # The API key is carried in custom headers; never forward it to a redirect target.
        if 300 <= response.status_code < 400:
            raise NaverDataLabError("NAVER API HUB returned an unexpected redirect")
        if response.status_code == 429:
            raise NaverDataLabError("NAVER API HUB rate limit reached")
        response.raise_for_status()
        body = response.json()
    except NaverDataLabError:
        raise
    except requests.RequestException as exc:
        status = getattr(getattr(exc, "response", None), "status_code", None)
        if status in (401, 403):
            raise NaverDataLabError("NAVER API HUB rejected the configured credentials or API permission") from None
        raise NaverDataLabError("NAVER API HUB request failed") from None
    except (ValueError, TypeError) as exc:
        raise NaverDataLabError("NAVER API HUB returned an invalid response") from None

    results = body.get("results") if isinstance(body, dict) else None
    if not isinstance(results, list) or len(results) > min(NAVER_MAX_RESPONSE_RESULTS, len(groups)):
        raise NaverDataLabError("NAVER API HUB response did not contain valid trend results")
    safe_results = []
    for result in results:
        if (
            not isinstance(result, dict)
            or not isinstance(result.get("data"), list)
            or len(result["data"]) > NAVER_MAX_POINTS_PER_RESULT
        ):
            raise NaverDataLabError("NAVER API HUB returned an invalid trend result")
        raw_keywords = result.get("keywords")
        if (
            not isinstance(raw_keywords, list)
            or len(raw_keywords) > NAVER_MAX_KEYWORDS_PER_GROUP
            or any(
                not isinstance(value, str)
                or not value
                or len(value) > 100
                or any(ord(char) < 32 or ord(char) == 127 for char in value)
                for value in raw_keywords
            )
        ):
            raise NaverDataLabError("NAVER API HUB returned invalid keyword metadata")
        raw_title = result.get("title", "")
        if (
            not isinstance(raw_title, str)
            or len(raw_title) > 100
            or any(ord(char) < 32 or ord(char) == 127 for char in raw_title)
        ):
            raise NaverDataLabError("NAVER API HUB returned invalid trend title")
        points = []
        for point in result["data"]:
            if not isinstance(point, dict):
                continue
            period, ratio = point.get("period"), point.get("ratio")
            if (
                not isinstance(period, str)
                or not period
                or len(period) > 32
                or not isinstance(ratio, (int, float))
                or isinstance(ratio, bool)
            ):
                continue
            try:
                numeric_ratio = float(ratio)
            except (OverflowError, ValueError):
                continue
            if not math.isfinite(numeric_ratio) or not 0 <= numeric_ratio <= 100:
                continue
            points.append({"period": period, "ratio": numeric_ratio})
        safe_results.append({
            "title": raw_title,
            "keywords": raw_keywords,
            "data": points,
            "metric_label": "NAVER Search Trend relative ratio",
            "normalization_scope": "each keyword group independently; peak=100",
        })
    return {
        "source": "NAVER DataLab Search Trend",
        "source_url": NAVER_SOURCE_URL,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "time_unit": time_unit,
        "results": safe_results,
        "storage_policy": "ephemeral_only_no_persistence_or_cache",
    }


def fetch_naver_datalab_trends_with_supabase_budget(
    keyword_groups: list[dict],
    *,
    start_date: str,
    end_date: str,
    time_unit: str = "date",
    session=requests,
    admin_client=None,
) -> dict:
    """Use the server-only Supabase service client as the durable budget guard."""
    if os.getenv("NEXUS_NAVER_DATALAB_ENABLED", "").strip().lower() not in {"true", "1", "yes", "on"}:
        raise NaverDataLabError("NAVER DataLab adapter is disabled")
    def reserve(month: str, budget: int) -> bool:
        nonlocal admin_client
        if admin_client is None:
            try:
                from supabase_admin import SupabaseAdminRestClient

                admin_client = SupabaseAdminRestClient()
            except Exception:
                raise RuntimeError("durable budget client unavailable") from None
        return admin_client.reserve_naver_search_trend_request(month, budget)

    return fetch_naver_datalab_trends(
        keyword_groups,
        start_date=start_date,
        end_date=end_date,
        time_unit=time_unit,
        budget_guard=reserve,
        session=session,
    )
