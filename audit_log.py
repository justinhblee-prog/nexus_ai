"""Append-only operational events and lightweight SQLite metrics for NEXUS."""

import json
import os
import sqlite3
import uuid
from datetime import datetime, timedelta


def _connect(db_path):
    parent = os.path.dirname(os.path.abspath(db_path))
    os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=30000")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS audit_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT NOT NULL UNIQUE,
            event_type TEXT NOT NULL,
            entity_type TEXT NOT NULL DEFAULT 'system',
            entity_id TEXT,
            occurred_at TEXT NOT NULL,
            correlation_id TEXT,
            payload_json TEXT NOT NULL DEFAULT '{}'
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_events_time ON audit_events(occurred_at DESC, id DESC)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_events_type ON audit_events(event_type, occurred_at DESC)")
    return conn


_SENSITIVE_PAYLOAD_KEYS = {
    "token",
    "accesstoken",
    "refreshtoken",
    "idtoken",
    "authorization",
    "authorizationheader",
    "authheader",
    "password",
    "clientsecret",
    "secret",
    "apikey",
    "encryptionkey",
    "cookie",
    "setcookie",
    "sessioncookie",
    "sessionid",
    "codeverifier",
    "privatekey",
    "jwt",
    "signingkey",
    "oauthstate",
    "oauthcode",
    "csrfsecret",
}


def _is_sensitive_payload_key(key):
    normalized = "".join(char.lower() for char in str(key) if char.isalnum())
    if normalized in _SENSITIVE_PAYLOAD_KEYS:
        return True
    return normalized.endswith(
        (
            "token",
            "secret",
            "secretkey",
            "apikey",
            "accesskey",
            "accesskeyid",
            "rolekey",
            "cookie",
            "password",
            "credential",
            "privatekey",
        )
    ) or normalized.startswith(
        ("password", "credential", "privatekey", "secretkey", "secretvalue", "secretcredential", "secretaccesskey")
    )


def _redact_string_value(value):
    """Remove common inline credential forms from free-form audit text."""
    import re

    # Redact complete auth credentials before generic key/value matching.
    value = re.sub(
        r"(?i)(\b(?:Bearer|Basic)\s+)\S+",
        r"\1[REDACTED]",
        value,
    )
    value = re.sub(
        r"""(?i)(\b(?:access[_-]?token|refresh[_-]?token|id[_-]?token|api[_-]?key|client[_-]?secret|password|code[_-]?verifier|authorization)\b\s*[:=]\s*)(["']?)([^\s,;&"'<>]+)""",
        lambda match: match.group(1) + match.group(2) + "[REDACTED]",
        value,
    )
    return value


def _redact_payload(value):
    """Recursively redact credential-bearing payload keys before persistence."""
    if isinstance(value, dict):
        safe = {}
        for key, item in value.items():
            if _is_sensitive_payload_key(key):
                safe[str(key)] = "[REDACTED]"
            else:
                safe[str(key)] = _redact_payload(item)
        return safe
    if isinstance(value, (list, tuple)):
        return [_redact_payload(item) for item in value]
    if isinstance(value, str):
        return _redact_string_value(value)
    return value


def record_event(
    event_type,
    entity_type="system",
    entity_id=None,
    payload=None,
    correlation_id=None,
    db_path="data/studio_data.db",
    occurred_at=None,
):
    """Persist one event. Callers must never pass passwords, tokens, or API keys."""
    if not isinstance(event_type, str) or not event_type.strip():
        raise ValueError("event_type is required")
    safe_payload = payload if isinstance(payload, dict) else {}
    encoded = json.dumps(_redact_payload(safe_payload), ensure_ascii=False, sort_keys=True, default=str)
    conn = _connect(db_path)
    try:
        cursor = conn.execute(
            """INSERT INTO audit_events
               (event_id, event_type, entity_type, entity_id, occurred_at, correlation_id, payload_json)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                str(uuid.uuid4()),
                event_type.strip(),
                entity_type or "system",
                None if entity_id is None else str(entity_id),
                occurred_at or datetime.now().isoformat(timespec="seconds"),
                correlation_id,
                encoded,
            ),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def list_events(db_path="data/studio_data.db", limit=50, event_type=None):
    limit = max(1, min(int(limit), 200))
    conn = _connect(db_path)
    try:
        if event_type:
            rows = conn.execute(
                "SELECT * FROM audit_events WHERE event_type=? ORDER BY id DESC LIMIT ?",
                (event_type, limit),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM audit_events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["payload"] = json.loads(item.pop("payload_json") or "{}")
            result.append(item)
        return result
    finally:
        conn.close()


def get_ops_metrics(db_path="data/studio_data.db", now=None):
    """Return counts only; no credentials or user content are included."""
    conn = _connect(db_path)
    try:
        tables = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}

        def grouped(table, column):
            if table not in tables:
                return {}
            return {row[0]: row[1] for row in conn.execute(f"SELECT {column}, COUNT(*) FROM {table} GROUP BY {column}")}

        current = now or datetime.now()
        cutoff = (current - timedelta(hours=24)).isoformat(timespec="seconds")
        recent_events = conn.execute("SELECT COUNT(*) FROM audit_events WHERE occurred_at >= ?", (cutoff,)).fetchone()[
            0
        ]
        latest = conn.execute("SELECT event_type, occurred_at FROM audit_events ORDER BY id DESC LIMIT 1").fetchone()
        sources = []
        if "source_health" in tables:
            sources = [
                dict(row)
                for row in conn.execute(
                    """SELECT source_name, region, last_attempt_at, last_success_at, last_status,
                          item_count, consecutive_failures, last_error
                   FROM source_health ORDER BY region, source_name"""
                ).fetchall()
            ]
            # Source adapters may return provider exceptions containing inline
            # credentials or signed URLs. Metrics are exposed by the local ops API,
            # so sanitize diagnostic text at the read boundary as well as at audit write.
            for source in sources:
                if source.get("last_error") is not None:
                    source["last_error"] = _redact_string_value(str(source["last_error"]))
        source_summary = {}
        for source in sources:
            source_summary[source["last_status"]] = source_summary.get(source["last_status"], 0) + 1
        radar_scans = {}
        if "radar_scans" in tables:
            for period in ("daily", "weekly"):
                scan = conn.execute(
                    """SELECT period_type, started_at, completed_at, status, item_count,
                              successful_sources, failed_sources
                       FROM radar_scans WHERE period_type=? ORDER BY id DESC LIMIT 1""",
                    (period,),
                ).fetchone()
                radar_scans[period] = dict(scan) if scan else None
        oldest_pending = None
        if "topic_queue" in tables:
            queue_columns = {row[1] for row in conn.execute("PRAGMA table_info(topic_queue)")}
            if "created_at" in queue_columns:
                row = conn.execute("SELECT MIN(created_at) FROM topic_queue WHERE status='pending'").fetchone()
                oldest_pending = row[0] if row else None
        return {
            "queue_by_status": grouped("topic_queue", "status"),
            "scheduler_by_status": grouped("scheduler_runs", "status"),
            "pipeline_by_stage": grouped("pipeline_jobs", "stage"),
            "source_health_summary": source_summary,
            "sources": sources,
            "radar_scans": radar_scans,
            "oldest_pending_queue_created_at": oldest_pending,
            "events_last_24h": recent_events,
            "latest_event": dict(latest) if latest else None,
        }
    finally:
        conn.close()


def safe_record_event(*args, **kwargs):
    """Audit failures must not change queue, render, scheduler, or upload outcomes."""
    import logging

    try:
        return record_event(*args, **kwargs)
    except Exception:
        logging.getLogger("nexus.audit").exception("Could not persist operational audit event")
        return None
