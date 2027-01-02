"""Opt-in collector that publishes source-attributed public trends to Supabase."""
from __future__ import annotations

import json
import logging
import os
import sqlite3
import time
from datetime import datetime, timezone

import rising_candidates
import trend_radar
import youtube_category_discovery
from hosted_intelligence import normalize_source_url
from trend_identity import normalize_topic_identity
from supabase_admin import SupabaseAdminError, SupabaseAdminRestClient

logger = logging.getLogger("nexus.hosted_trend_worker")
# Gathering-overhaul collection fields carried end to end (SQLite -> Supabase
# signals/observations -> dashboard/generation/Top 10). Keep in sync with
# trend_radar.COLLECTION_FIELD_COLUMNS and the Supabase migration.
COLLECTION_FIELDS = (
    "velocity_score", "search_track", "track", "format",
    "duration_seconds", "published_at", "views",
    "subscriber_count", "outlier_ratio", "is_auto_music_topic", "outlier_eligible", "category_id",
)
# SQLite stores booleans as 0/1; Supabase columns are real boolean, so the
# payload converts them back instead of sending an integer.
BOOLEAN_COLLECTION_FIELDS = ("is_auto_music_topic", "outlier_eligible")


# Newest columns first: a database that lacks only these keeps the older ones.
NEWEST_COLLECTION_FIELDS = ("category_id",)


def _write_batch(admin, method_name, batch):
    """Call one idempotent write, retrying a single time on a server-side error."""
    try:
        getattr(admin, method_name)(batch)
    except SupabaseAdminError as exc:
        if exc.status_code < 500:
            raise
        logger.warning(
            "%s failed (status=%s code=%s); retrying once.",
            method_name, exc.provider_status, exc.provider_code,
        )
        time.sleep(WRITE_RETRY_SECONDS)
        getattr(admin, method_name)(batch)


def _upsert_with_collection_fallback(admin, method_name, batch):
    """Write one batch, tolerating a pre-migration Supabase schema.

    During a staged rollout new collection columns may not exist yet;
    PostgREST then rejects the whole batch (400). Retry without the newest
    columns first, then without every collection column, and surface any
    other failure.
    """
    dropped_sets = ((), NEWEST_COLLECTION_FIELDS, COLLECTION_FIELDS)
    for index, dropped in enumerate(dropped_sets):
        try:
            _write_batch(admin, method_name, [
                {key: value for key, value in row.items() if key not in dropped}
                for row in batch
            ])
            return
        except SupabaseAdminError as exc:
            if exc.status_code != 400 or index == len(dropped_sets) - 1 or not any(
                field in row for row in batch for field in COLLECTION_FIELDS
            ):
                raise
            logger.warning(
                "Collection-field columns unavailable; retrying %s without %s.",
                method_name, ", ".join(dropped_sets[index + 1]),
            )


def _unique_signal_rows(rows):
    """Keep the first (best ranked) row per current-signal conflict key.

    Two videos can share a title within one source and market. PostgREST
    rejects a whole upsert batch that touches the same key twice.
    """
    unique = {}
    for row in rows:
        unique.setdefault((row["region"], row["source_name"], row["topic"]), row)
    return list(unique.values())


BATCH_SIZE = 50
WRITE_RETRY_SECONDS = 3
# Morning retry slots (06:05 / 06:35 KST) skip collection when the latest daily
# row in Supabase was written within this window, so the extra cron slots
# cannot double-spend YouTube quota.
DEFAULT_FRESHNESS_GUARD_MINUTES = 75
# The radar currently scans 46 markets and multiple feeds per market. Keep the
# hosted sync bounded, but do not silently truncate a normal full scan at 500.
MAX_SCAN_ROWS = 5000
OBSERVATION_REGIONS = frozenset(region for region, *_ in trend_radar.MARKET_REGIONS)


def _chunks(items, size=BATCH_SIZE):
    for start in range(0, len(items), size):
        yield items[start:start + size]


def persist_period(admin, period_type: str, db_path: str | None = None) -> int:
    if period_type not in ("daily", "weekly"):
        raise ValueError("period_type must be daily or weekly")
    path = db_path or trend_radar.DB_PATH
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        recommendation_columns = {
            row[1] for row in conn.execute("PRAGMA table_info(trend_recommendations)")
        }
        identity_columns = (
            "canonical_topic_id", "canonical_topic_label", "canonical_topic_language",
            "canonical_topic_match_method", "canonical_topic_evidence", "canonical_topic_evidence_url",
        )
        identity_projection = ", ".join(
            column if column in recommendation_columns else f"NULL AS {column}"
            for column in identity_columns
        )
        # Older local databases predate the collection columns; project NULL
        # instead of failing the whole sync.
        collection_projection = ", ".join(
            column if column in recommendation_columns else f"NULL AS {column}"
            for column in COLLECTION_FIELDS
        )
        rows = [dict(row) for row in conn.execute(
            f"""SELECT region, rank_no, topic, source_name, source_url,
                       source_score, source_score_label, growth_pct, viral_score,
                       ai_reason, created_at, {identity_projection}, {collection_projection}
                FROM trend_recommendations WHERE period_type=?
                ORDER BY rank_no, region, source_name, created_at DESC LIMIT ?""",
            (period_type, MAX_SCAN_ROWS),
        ).fetchall()]
        scan_row = conn.execute(
            """SELECT status, started_at, completed_at, item_count,
                      successful_sources, failed_sources, source_summary_json
               FROM radar_scans WHERE period_type=?
               ORDER BY started_at DESC, id DESC LIMIT 1""",
            (period_type,),
        ).fetchone()
    finally:
        conn.close()

    try:
        import json
        source_summary = json.loads(scan_row["source_summary_json"] or "{}") if scan_row else {}
    except (TypeError, ValueError):
        source_summary = {}
    successful_sources = {
        name for name, details in source_summary.items()
        if scan_row and scan_row["status"] in ("success", "partial")
        and isinstance(details, dict) and details.get("status") == "success"
    }
    observed_at = (scan_row["completed_at"] if scan_row else None)

    payload = []
    for row in rows:
        topic = str(row.get("topic") or "").strip()
        source_name = str(row.get("source_name") or "").strip()
        if not topic or not source_name:
            continue
        source_url = normalize_source_url(str(row.get("source_url") or "")) or None
        # The shared public-trend schema deliberately accepts HTTPS links only.
        # Do not let an otherwise valid HTTP provider URL reject the whole batch.
        if source_url and not source_url.startswith("https://"):
            source_url = None
        identity = normalize_topic_identity(row)
        collection_values = {field: row.get(field) for field in COLLECTION_FIELDS}
        for field in BOOLEAN_COLLECTION_FIELDS:
            if collection_values[field] is not None:
                collection_values[field] = bool(collection_values[field])
        payload.append({
            **(identity or {}),
            "period_type": period_type,
            "region": str(row.get("region") or "UN"),
            "rank_no": max(1, int(row.get("rank_no") or 1)),
            "topic": topic[:500],
            "source_name": source_name[:120],
            "source_url": source_url,
            "source_score": row.get("source_score"),
            "source_score_label": row.get("source_score_label"),
            "growth_pct": row.get("growth_pct"),
            "viral_score": row.get("viral_score"),
            "ai_reason": row.get("ai_reason"),
            "created_at": row.get("created_at"),
            **collection_values,
        })
    payload = _unique_signal_rows(payload)
    for batch in _chunks(payload):
        _upsert_with_collection_fallback(admin, "upsert_public_trend_signals", batch)

    observation_payload = [
        {
            "period_type": period_type,
            "region": item["region"],
            "topic": item["topic"],
            "source_name": item["source_name"],
            "source_url": item["source_url"],
            "source_score": item["source_score"],
            "source_score_label": item["source_score_label"],
            "source_rank": item["rank_no"],
            "observed_at": observed_at or item.get("created_at"),
            **{key: item[key] for key in (
                "canonical_topic_id", "canonical_topic_label", "canonical_topic_language",
                "canonical_topic_match_method", "canonical_topic_evidence", "canonical_topic_evidence_url",
            ) if item.get(key) is not None},
            **{field: item.get(field) for field in COLLECTION_FIELDS},
        }
        for item in payload
        if item["source_name"] in successful_sources
        and item["region"] in OBSERVATION_REGIONS
        and (observed_at or item.get("created_at"))
    ]
    for batch in _chunks(observation_payload):
        try:
            _upsert_with_collection_fallback(
                admin, "insert_public_trend_observations", batch
            )
        except SupabaseAdminError as exc:
            # Current signals remain useful during a staged history-table rollout.
            if exc.status_code != 404:
                raise
            logger.warning(
                "Trend observation table is unavailable; keeping current signals without fabricated history."
            )
            break

    if scan_row:
        if scan_row["status"] in ("success", "partial") and scan_row["started_at"]:
            for source_name in sorted(successful_sources):
                admin.delete_stale_public_trend_signals(
                    period_type, source_name, scan_row["started_at"]
                )
        admin.upsert_public_trend_scan({
            "period_type": period_type,
            "status": scan_row["status"],
            "started_at": scan_row["started_at"],
            "completed_at": scan_row["completed_at"],
            "item_count": int(scan_row["item_count"] or 0),
            "successful_sources": int(scan_row["successful_sources"] or 0),
            "failed_sources": int(scan_row["failed_sources"] or 0),
            "source_summary": source_summary,
            # PostgREST merge-upsert does not apply the column default on conflict.
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
    return len(payload)


def _parse_iso_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def is_daily_collection_fresh(admin, *, now=None, max_age_minutes=None,
                              period_type: str = "daily") -> bool:
    """True when Supabase already has a daily row within the guard window.

    Reads the newest ``public_trend_signals.created_at`` for ``period_type``
    through the admin REST client.  Any lookup failure (missing table, network)
    is treated as "not fresh" so a scheduled run still collects instead of
    silently skipping.
    """
    if max_age_minutes is None:
        try:
            max_age_minutes = int(str(os.getenv("NEXUS_TREND_FRESHNESS_MINUTES") or "").strip()
                                  or DEFAULT_FRESHNESS_GUARD_MINUTES)
        except (TypeError, ValueError):
            max_age_minutes = DEFAULT_FRESHNESS_GUARD_MINUTES
    if max_age_minutes <= 0:
        max_age_minutes = DEFAULT_FRESHNESS_GUARD_MINUTES
    try:
        latest = admin.latest_public_trend_signal_created_at(period_type)
    except Exception as exc:  # noqa: BLE001 - freshness check must never block collection
        logger.warning("Trend freshness check unavailable (%s); continuing with collection.", type(exc).__name__)
        return False
    created_at = _parse_iso_timestamp(latest)
    if created_at is None:
        return False
    instant = now or datetime.now(timezone.utc)
    if instant.tzinfo is None or instant.utcoffset() is None:
        instant = instant.replace(tzinfo=timezone.utc)
    return (instant - created_at).total_seconds() < max_age_minutes * 60


def failed_source_names(db_path: str) -> list[str]:
    """Failed source names from the latest daily/weekly scan summaries (SQLite)."""
    failed: list[str] = []
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    except sqlite3.Error:
        return failed
    try:
        for period in ("daily", "weekly"):
            row = conn.execute(
                """SELECT source_summary_json FROM radar_scans WHERE period_type=?
                   ORDER BY started_at DESC, id DESC LIMIT 1""",
                (period,),
            ).fetchone()
            if not row or not row[0]:
                continue
            try:
                summary = json.loads(row[0])
            except (TypeError, ValueError):
                continue
            if not isinstance(summary, dict):
                continue
            for name, details in summary.items():
                if isinstance(details, dict) and details.get("status") == "failed" and name not in failed:
                    failed.append(str(name))
    except sqlite3.Error:
        return failed
    finally:
        conn.close()
    return failed


def _warn_failed_sources(db_path: str) -> list[str]:
    """Surface source failures as a GitHub Actions ::warning annotation."""
    failed = failed_source_names(db_path)
    if failed:
        print(
            f"::warning title=NEXUS collector source failures::"
            f"{len(failed)} sources failed: {', '.join(failed[:12])}"
        )
    return failed


def _quota_reset() -> None:
    try:
        import youtube_shorts_discovery
        youtube_shorts_discovery.quota_reset()
    except Exception:  # the meter must never affect collection
        logger.debug("quota meter reset skipped", exc_info=True)


def _emit_quota_report() -> None:
    try:
        import youtube_shorts_discovery
        youtube_shorts_discovery.emit_quota_report()
    except Exception:  # the meter must never affect collection
        logger.debug("quota meter report skipped", exc_info=True)


def persist_candidates(admin, stamp, chart_videos) -> int:
    """Sample videos that are not on a chart yet and measure the earlier ones again. Never fails the cycle.

    A failure names its stage (plan/collect/measure/save) and the counts gathered so far:
    a bare "not saved" warning hid why the rising table stayed at zero for days.
    """
    if not rising_candidates.enabled():
        print("Rising candidates: skipped (NEXUS_YOUTUBE_CANDIDATES_ENABLED is not true)")
        return 0
    stage, counts = "plan", {}
    try:
        plan = admin.plan_public_trend_candidates(stamp)
        stage = "collect"
        rows, baselines, counts = rising_candidates.collect(
            [code for code, *_ in trend_radar.MARKET_REGIONS], plan["channels"], known={video["video_id"] for video in chart_videos},
            rotation=int(plan.get("rotation") or 0), searches=int(plan.get("searches") or 0))
        stage = "measure"
        measured = {row["video_id"]: row["views"] for row in youtube_category_discovery.recheck_videos(plan["measure"])}
        stage = "save"
        # Print the funnel before saving, so a save failure still shows what was collected.
        print("Rising candidates collected: " + json.dumps(
            {**counts, "measured": len(measured), "measure_asked": len(plan["measure"])}, ensure_ascii=False))
        added = admin.save_public_trend_candidates(stamp, counts, rows, measured, list(baselines))
        print("Rising candidates: " + json.dumps({**counts, "added": added, "measured": len(measured), "measure_asked": len(plan["measure"])}, ensure_ascii=False))
        return int(added or 0)
    except Exception as exc:  # noqa: BLE001
        print(f"::warning title=NEXUS rising candidates::not saved stage={stage} ({type(exc).__name__} "
              f"status={getattr(exc, 'provider_status', None)} code={getattr(exc, 'provider_code', None)} "
              f"candidates={counts.get('candidates')} search_errors={counts.get('search_errors')})")
        return 0


def persist_wide_videos(admin, *, now=None) -> int:
    """Read the category charts of every country and store one row per video for this run.

    A failure is reported but never fails the cycle: the topic scan above is already saved.
    """
    run_at = (now or datetime.now(timezone.utc)).replace(microsecond=0)
    stamp = run_at.isoformat()
    if not youtube_category_discovery.wide_discovery_enabled():
        # Rising candidates sample what is NOT on a chart; they must not depend on the
        # wide chart scan being enabled or succeeding (that coupling kept them at zero).
        persist_candidates(admin, stamp, [])
        return 0
    videos = []
    try:
        videos, regions, funnel = youtube_category_discovery.collect_wide_videos(
            [code for code, *_ in trend_radar.MARKET_REGIONS], now=run_at)
        print("Wide discovery: " + json.dumps(funnel, ensure_ascii=False))
        if not videos:
            raise RuntimeError("no_videos")
        # one more look at videos that left every chart, so that the simulation does not count survivors only
        try:
            listed = {video["video_id"] for video in videos}
            gone = [value for value in admin.list_public_trend_videos_to_recheck(stamp) if value not in listed]
            again = youtube_category_discovery.recheck_videos(gone)
            funnel = {**funnel, "rechecked": len(again), "recheck_asked": len(gone)}
        except Exception as exc:  # noqa: BLE001 - the charts themselves must still be saved
            again = []
            print(f"::warning title=NEXUS recheck::skipped ({type(exc).__name__})")
        saved = True
        try:
            admin.insert_public_trend_video_run(
                {"run_at": stamp, "regions": regions, "video_count": len(videos), "funnel": funnel},
                [{"run_at": stamp, **video} for video in videos + again])
        except Exception as exc:  # noqa: BLE001 - candidates below must still run
            saved = False
            print(f"::warning title=NEXUS wide discovery::not saved ({type(exc).__name__} "
                  f"status={getattr(exc, 'provider_status', None)} code={getattr(exc, 'provider_code', None)})")
        if saved:
            try:  # a purge backlog or timeout must not block candidate collection
                admin.purge_public_trend_video_runs(youtube_category_discovery.KEEP_DAYS)
            except Exception as exc:  # noqa: BLE001
                print(f"::warning title=NEXUS wide purge::skipped ({type(exc).__name__} "
                      f"status={getattr(exc, 'provider_status', None)} code={getattr(exc, 'provider_code', None)})")
        persist_candidates(admin, stamp, videos)
        return len(videos) if saved else 0
    except Exception as exc:  # noqa: BLE001
        print(f"::warning title=NEXUS wide discovery::not saved ({type(exc).__name__} "
              f"status={getattr(exc, 'provider_status', None)} code={getattr(exc, 'provider_code', None)})")
        # Even when the chart scan itself failed, sample rising candidates with the
        # chart ids we do have (possibly none); save filters chart history in the DB.
        persist_candidates(admin, stamp, videos)
        return 0


def run_once(admin=None, scanner=None, db_path: str | None = None) -> dict:
    configured_path = db_path or os.getenv("NEXUS_TREND_RADAR_DB_PATH") or trend_radar.DB_PATH
    trend_radar.DB_PATH = configured_path
    os.environ["NEXUS_TREND_RADAR_DB_PATH"] = configured_path
    os.makedirs(os.path.dirname(os.path.abspath(configured_path)), exist_ok=True)
    if scanner is None:
        scanner = trend_radar.scan_global_trends
    if admin is None:
        admin = SupabaseAdminRestClient()
    result = {}
    cycle_errors = []
    _quota_reset()
    # 2027-01-02: the weekly pass stored a 1:1 copy of the same live feeds (1,081 of
    # 1,105 weekly rows were duplicates of daily rows), so only the daily snapshot is
    # collected and stored; the weekly view reads that snapshot (read_shared_trends).
    for period in ("daily",):
        try:
            scanner(period)
        except Exception as exc:
            # The scanner normally records its failed scan in SQLite before
            # re-raising. Publish that health record, but keep the cycle failed
            # so the outer worker loop retries rather than silently accepting it.
            cycle_errors.append((period, "scan", exc))
            logger.warning("Trend scan failed for %s (%s)", period, type(exc).__name__)
        try:
            result[period] = persist_period(admin, period, trend_radar.DB_PATH)
        except Exception as exc:
            cycle_errors.append((period, "persistence", exc))
            logger.warning(
                "Trend persistence failed for %s (%s status=%s code=%s)", period,
                type(exc).__name__, getattr(exc, "provider_status", None),
                getattr(exc, "provider_code", None),
            )
    wide = persist_wide_videos(admin)
    if wide:
        result["wide_videos"] = wide
        try:  # the AI's own orders follow fresh records; a failure never fails the collection
            import auto_make
            result["auto_orders"] = auto_make.run(admin)
        except Exception as exc:  # noqa: BLE001
            print(f"::warning title=NEXUS auto make::skipped ({type(exc).__name__} code={getattr(exc, 'provider_code', None)})")
    _emit_quota_report()
    _warn_failed_sources(configured_path)
    if cycle_errors:
        failed_periods = ", ".join(f"{period} {stage}" for period, stage, _ in cycle_errors)
        raise RuntimeError(f"Trend collection cycle failed: {failed_periods}") from cycle_errors[0][2]
    return result


def _require_persistent_storage() -> str:
    configured_path = os.getenv("NEXUS_TREND_RADAR_DB_PATH", "").strip()
    if not configured_path or not os.path.isabs(configured_path):
        raise RuntimeError("Hosted trend worker requires an absolute NEXUS_TREND_RADAR_DB_PATH on a mounted persistent volume.")
    database_path = os.path.abspath(configured_path)
    parent = os.path.dirname(database_path)
    if not os.path.isdir(parent) or not os.path.ismount(parent):
        raise RuntimeError("Hosted trend worker storage path is not a mounted volume; refusing ephemeral container storage.")
    if not os.access(parent, os.W_OK | os.X_OK):
        raise RuntimeError("Hosted trend worker persistent volume is not writable by the worker user.")
    if os.path.exists(database_path) and not os.access(database_path, os.R_OK | os.W_OK):
        raise RuntimeError("Hosted trend worker database is not readable and writable by the worker user.")
    return database_path


def run_worker():
    if os.getenv("NEXUS_TREND_WORKER_ENABLED", "false").strip().lower() not in {"1", "true", "yes", "on"}:
        logger.info("Hosted trend worker is disabled; no collection or writes will occur.")
        return
    _require_persistent_storage()
    try:
        poll_seconds = max(3600, min(86400, int(os.getenv("NEXUS_TREND_WORKER_POLL_SECONDS", "21600"))))
    except ValueError:
        poll_seconds = 21600
    admin = SupabaseAdminRestClient()
    logger.info("Hosted public trend collector started.")
    while True:
        try:
            logger.info("Persisted trend scan counts: %s", run_once(admin=admin))
        except KeyboardInterrupt:
            logger.info("Hosted public trend collector stopped.")
            return
        except Exception as exc:
            logger.warning("Hosted trend collection failed (%s)", type(exc).__name__)
        time.sleep(poll_seconds)


if __name__ == "__main__":
    logging.basicConfig(level=os.getenv("NEXUS_LOG_LEVEL", "INFO").upper())
    try:
        run_worker()
    except SupabaseAdminError as exc:
        logger.error("Hosted trend worker configuration is invalid (%s)", type(exc).__name__)
