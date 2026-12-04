"""SQLite persistence for provider-neutral delivery sessions.

No provider calls or credential storage occur here. Callers own the connection and
transaction lifecycle; transitions use compare-and-swap to prevent stale workers
from overwriting a newer session state.
"""

from __future__ import annotations

import base64
import binascii
import json
import sqlite3
from datetime import datetime, timezone

from platform_delivery_state import STATES


class DeliverySessionConflict(RuntimeError):
    """Raised when a session already exists or a stale state update loses a race."""


def initialize_delivery_session_schema(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS platform_delivery_sessions (
            idempotency_key TEXT PRIMARY KEY,
            job_id TEXT NOT NULL,
            platform TEXT NOT NULL,
            destination_id TEXT NOT NULL,
            media_sha256 TEXT NOT NULL,
            state TEXT NOT NULL,
            session_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_delivery_sessions_job "
        "ON platform_delivery_sessions(job_id, platform, destination_id)"
    )


def _validate_session(session: dict) -> None:
    if not isinstance(session, dict):
        raise ValueError("delivery_session_must_be_object")
    if session.get("state") not in STATES:
        raise ValueError("delivery_session_state_invalid")
    for key in ("idempotency_key", "job_id", "platform", "destination_id", "media_sha256"):
        if not isinstance(session.get(key), str) or not session[key].strip():
            raise ValueError(f"delivery_session_{key}_required")


def create_delivery_session(connection: sqlite3.Connection, session: dict) -> dict:
    """Insert once by idempotency key; duplicate creation returns existing row."""
    _validate_session(session)
    now = datetime.now(timezone.utc).isoformat()
    payload = json.dumps(session, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    try:
        connection.execute(
            """INSERT INTO platform_delivery_sessions
               (idempotency_key, job_id, platform, destination_id, media_sha256,
                state, session_json, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                session["idempotency_key"],
                session["job_id"],
                session["platform"],
                session["destination_id"],
                session["media_sha256"],
                session["state"],
                payload,
                now,
                now,
            ),
        )
        connection.commit()
    except sqlite3.IntegrityError:
        connection.rollback()
        existing = get_delivery_session(connection, session["idempotency_key"])
        if existing is None:
            raise
        # A key collision with different immutable identity must never alias sessions.
        for field in ("job_id", "platform", "destination_id", "media_sha256"):
            if existing[field] != session[field]:
                raise DeliverySessionConflict("idempotency_key_identity_mismatch")
        return existing
    return get_delivery_session(connection, session["idempotency_key"])


def get_delivery_session(connection: sqlite3.Connection, idempotency_key: str) -> dict | None:
    row = connection.execute(
        "SELECT session_json FROM platform_delivery_sessions WHERE idempotency_key = ?",
        (idempotency_key,),
    ).fetchone()
    if row is None:
        return None
    raw = row["session_json"] if isinstance(row, sqlite3.Row) else row[0]
    return json.loads(raw)


def _encode_delivery_cursor(created_at: str, idempotency_key: str, state: str | None) -> str:
    payload = json.dumps(
        {"v": 1, "created_at": created_at, "idempotency_key": idempotency_key, "state": state},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def _decode_delivery_cursor(cursor: str, state: str | None) -> tuple[str, str]:
    if not isinstance(cursor, str) or not cursor or len(cursor) > 2048:
        raise ValueError("delivery_session_cursor_invalid")
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        payload = json.loads(base64.b64decode(padded, altchars=b"-_", validate=True))
    except (ValueError, TypeError, binascii.Error, json.JSONDecodeError):
        raise ValueError("delivery_session_cursor_invalid") from None
    if (
        not isinstance(payload, dict)
        or payload.get("v") != 1
        or payload.get("state") != state
        or not isinstance(payload.get("created_at"), str)
        or not payload["created_at"]
        or not isinstance(payload.get("idempotency_key"), str)
        or not payload["idempotency_key"]
    ):
        raise ValueError("delivery_session_cursor_invalid")
    return payload["created_at"], payload["idempotency_key"]


def list_delivery_sessions(
    connection: sqlite3.Connection, *, state: str | None = None, limit: int = 50, cursor: str | None = None
) -> dict:
    """Return one keyset-paginated page; cursor is bound to its optional state filter."""
    if state is not None and state not in STATES:
        raise ValueError("delivery_session_state_invalid")
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100:
        raise ValueError("delivery_session_limit_invalid")
    params: list = []
    clauses: list[str] = []
    if state is not None:
        clauses.append("state = ?")
        params.append(state)
    if cursor is not None:
        created_at, idempotency_key = _decode_delivery_cursor(cursor, state)
        clauses.append("(created_at < ? OR (created_at = ? AND idempotency_key < ?))")
        params.extend((created_at, created_at, idempotency_key))
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    rows = connection.execute(
        "SELECT session_json, created_at, idempotency_key FROM platform_delivery_sessions"
        + where
        + " ORDER BY created_at DESC, idempotency_key DESC LIMIT ?",
        (*params, limit + 1),
    ).fetchall()
    has_more = len(rows) > limit
    page = rows[:limit]
    items = [json.loads(row["session_json"] if isinstance(row, sqlite3.Row) else row[0]) for row in page]
    next_cursor = None
    if has_more and page:
        last = page[-1]
        created = last["created_at"] if isinstance(last, sqlite3.Row) else last[1]
        key = last["idempotency_key"] if isinstance(last, sqlite3.Row) else last[2]
        next_cursor = _encode_delivery_cursor(created, key, state)
    return {"items": items, "next_cursor": next_cursor}


def count_delivery_sessions_by_state(connection: sqlite3.Connection) -> dict[str, int]:
    """Return a complete state-count snapshot using one read-only aggregate query."""
    rows = connection.execute(
        "SELECT state, COUNT(*) AS session_count FROM platform_delivery_sessions GROUP BY state"
    ).fetchall()
    counts = {state: 0 for state in STATES}
    for row in rows:
        state = row["state"] if isinstance(row, sqlite3.Row) else row[0]
        count = row["session_count"] if isinstance(row, sqlite3.Row) else row[1]
        if state in counts:
            counts[state] = int(count)
    return counts


def update_delivery_session(connection: sqlite3.Connection, session: dict, *, expected_state: str) -> dict:
    """Persist a transition only if stored state matches expected_state."""
    _validate_session(session)
    if expected_state not in STATES:
        raise ValueError("expected_delivery_state_invalid")
    if session["state"] == expected_state:
        raise ValueError("delivery_state_must_change")
    now = datetime.now(timezone.utc).isoformat()
    payload = json.dumps(session, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    cursor = connection.execute(
        """UPDATE platform_delivery_sessions
           SET state = ?, session_json = ?, updated_at = ?
           WHERE idempotency_key = ? AND state = ?""",
        (session["state"], payload, now, session["idempotency_key"], expected_state),
    )
    if cursor.rowcount != 1:
        connection.rollback()
        raise DeliverySessionConflict("delivery_session_state_conflict_or_missing")
    connection.commit()
    return get_delivery_session(connection, session["idempotency_key"])
