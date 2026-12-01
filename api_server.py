import os, time, sqlite3, threading, logging, hmac, hashlib, secrets, json, shutil, tempfile
from datetime import datetime
from fastapi import FastAPI, BackgroundTasks, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
import video_maker, trend_radar, youtube_analytics, yt_uploader
from audit_log import safe_record_event as record_event, list_events, get_ops_metrics
from video_qa import validate_video
from script_templates import split_manual_script
from factuality_evidence import build_claim_evidence_ledger, validate_source_record
from review_workflow import claim_upload, upload_result_stage
from platform_delivery_store import (
    DeliverySessionConflict,
    create_delivery_session,
    count_delivery_sessions_by_state,
    get_delivery_session,
    initialize_delivery_session_schema,
    list_delivery_sessions,
    update_delivery_session,
)
from platform_delivery_state import advance_delivery_session, new_delivery_session

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("nexus.api")

app = FastAPI(title="NEXUS STUDIO PRO API")
# Browser sessions are signed server-side and stored in HttpOnly cookies.
API_PASSWORD = os.getenv('NEXUS_API_PASSWORD', '')
SESSION_SECRET = os.getenv('NEXUS_SESSION_SECRET', '')
SESSION_COOKIE_NAME = 'nexus_session'
SESSION_TTL_SECONDS = 12 * 60 * 60

def auth_is_configured() -> bool:
    return len(API_PASSWORD) >= 12 and len(SESSION_SECRET) >= 32


def auth_is_required() -> bool:
    """Authentication is enabled unless an operator explicitly disables it."""
    configured = os.getenv("NEXUS_AUTH_ENABLED", "true")
    return configured.strip().lower() in ("1", "true", "yes", "on")

def create_session_cookie(now: int | None = None) -> str:
    if not auth_is_configured():
        raise RuntimeError('API session secrets are not configured')
    issued = int(time.time() if now is None else now)
    payload = f'{issued + SESSION_TTL_SECONDS}.{secrets.token_urlsafe(18)}'
    signature = hmac.new(SESSION_SECRET.encode('utf-8'), payload.encode('utf-8'), hashlib.sha256).hexdigest()
    return f'{payload}.{signature}'

def _session_cookie_claims(cookie: str | None, now: int | None = None):
    if not auth_is_configured() or not cookie:
        return None
    try:
        expires_text, nonce, signature = cookie.split('.', 2)
        expires = int(expires_text)
        current = int(time.time() if now is None else now)
        if expires <= current or expires > current + SESSION_TTL_SECONDS + 60 or not nonce:
            return None
        payload = f'{expires_text}.{nonce}'
        expected = hmac.new(SESSION_SECRET.encode('utf-8'), payload.encode('utf-8'), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            return None
        return expires, nonce
    except (TypeError, ValueError):
        return None


def revoke_session_cookie(cookie: str | None, now: int | None = None) -> bool:
    """Persist revocation of a valid session nonce until its signed expiry."""
    claims = _session_cookie_claims(cookie, now=now)
    if claims is None:
        return False
    expires, nonce = claims
    current = int(time.time() if now is None else now)
    db = get_db()
    try:
        db.execute(
            "INSERT OR REPLACE INTO revoked_sessions (nonce, expires_at, revoked_at) VALUES (?, ?, ?)",
            (nonce, expires, current),
        )
        db.execute("DELETE FROM revoked_sessions WHERE expires_at <= ?", (current,))
        db.commit()
        return True
    finally:
        db.close()


def verify_session_cookie(cookie: str | None, now: int | None = None) -> bool:
    claims = _session_cookie_claims(cookie, now=now)
    if claims is None:
        return False
    expires, nonce = claims
    current = int(time.time() if now is None else now)
    db = None
    try:
        # Include connection creation in the fail-closed boundary: SQLite can
        # fail before a connection object is returned (e.g. disk/permission errors).
        db = get_db()
        row = db.execute(
            "SELECT 1 FROM revoked_sessions WHERE nonce=? AND expires_at>?",
            (nonce, current),
        ).fetchone()
        return row is None
    except sqlite3.Error:
        # Authentication fails closed if revocation state cannot be checked.
        return False
    finally:
        if db is not None:
            db.close()

# The compose file binds host ports to loopback; CORS is limited to local UI origins.
LOCAL_UI_ORIGINS = {
    # Container-internal defaults (8502/8503) and isolated host-published ports.
    "http://127.0.0.1:8502", "http://localhost:8502",
    "http://127.0.0.1:8503", "http://localhost:8503",
    "http://127.0.0.1:28502", "http://localhost:28502",
    "http://127.0.0.1:28503", "http://localhost:28503",
}
app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(LOCAL_UI_ORIGINS),
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

@app.middleware("http")
async def enforce_local_origin_and_session(request, call_next):
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD", "OPTIONS") and origin and origin not in LOCAL_UI_ORIGINS:
        return JSONResponse(status_code=403, content={"detail": "Cross-origin mutation rejected"})
    path = request.url.path
    public_paths = {"/api/session/status", "/api/session/login", "/api/session/logout"}
    protected = (path.startswith("/api/") and path not in public_paths) or path.startswith("/output/")
    if protected and auth_is_required():
        if not auth_is_configured():
            return JSONResponse(status_code=503, content={"detail": "Set NEXUS_API_PASSWORD and NEXUS_SESSION_SECRET to enable API authentication."})
        if not verify_session_cookie(request.cookies.get(SESSION_COOKIE_NAME)):
            return JSONResponse(status_code=401, content={"detail": "Authentication required"})
    return await call_next(request)

os.makedirs("export", exist_ok=True)
os.makedirs("output", exist_ok=True)
app.mount("/output", StaticFiles(directory="output"), name="output")

RADAR_INTERVAL_SEC = 300
AUTO_PRODUCE_ENABLED = True

def get_db():
    os.makedirs("data", exist_ok=True)
    conn = sqlite3.connect("data/studio_data.db", check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn

def init_app_db():
    """Create the core application tables without overwriting existing user data."""
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS revoked_sessions (
            nonce TEXT PRIMARY KEY,
            expires_at INTEGER NOT NULL,
            revoked_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_revoked_sessions_expiry ON revoked_sessions(expires_at);
        CREATE TABLE IF NOT EXISTS channels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            platform TEXT NOT NULL DEFAULT 'YouTube',
            yt_id TEXT NOT NULL DEFAULT '',
            persona TEXT NOT NULL DEFAULT '전문가 톤',
            subs INTEGER NOT NULL DEFAULT 0,
            views INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS pipeline_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel_name TEXT NOT NULL,
            title TEXT NOT NULL,
            script TEXT NOT NULL DEFAULT '',
            video_path TEXT NOT NULL DEFAULT '',
            stage TEXT NOT NULL DEFAULT '최종컨펌 대기',
            youtube_video_id TEXT,
            privacy_status TEXT,
            qa_json TEXT NOT NULL DEFAULT '{}',
            source_context_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_pipeline_jobs_created
            ON pipeline_jobs(id DESC);

        CREATE TABLE IF NOT EXISTS topic_queue (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            idempotency_key TEXT NOT NULL UNIQUE,
            channel_name TEXT,
            topic TEXT NOT NULL,
            source TEXT NOT NULL DEFAULT 'api',
            status TEXT NOT NULL DEFAULT 'pending',
            attempts INTEGER NOT NULL DEFAULT 0,
            available_at INTEGER NOT NULL,
            lease_until INTEGER,
            lease_token TEXT,
            title_override TEXT,
            script_override TEXT,
            source_context_json TEXT NOT NULL DEFAULT '{}',
            target_job_id INTEGER,
            last_error TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_topic_queue_claim
            ON topic_queue(status, available_at, lease_until, id);
        CREATE TABLE IF NOT EXISTS scheduler_runs (
            schedule_key TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0,
            lease_until INTEGER,
            lease_token TEXT,
            last_error TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS auto_produced_topics (
            topic TEXT PRIMARY KEY,
            created_at TEXT NOT NULL
        );
    """)
    queue_columns = {row["name"] for row in db.execute("PRAGMA table_info(topic_queue)")}
    if "lease_token" not in queue_columns:
        db.execute("ALTER TABLE topic_queue ADD COLUMN lease_token TEXT")
    if "title_override" not in queue_columns:
        db.execute("ALTER TABLE topic_queue ADD COLUMN title_override TEXT")
    if "script_override" not in queue_columns:
        db.execute("ALTER TABLE topic_queue ADD COLUMN script_override TEXT")
    if "source_context_json" not in queue_columns:
        db.execute("ALTER TABLE topic_queue ADD COLUMN source_context_json TEXT NOT NULL DEFAULT '{}'")
    if "target_job_id" not in queue_columns:
        db.execute("ALTER TABLE topic_queue ADD COLUMN target_job_id INTEGER")
    scheduler_columns = {row["name"] for row in db.execute("PRAGMA table_info(scheduler_runs)")}
    if "lease_token" not in scheduler_columns:
        db.execute("ALTER TABLE scheduler_runs ADD COLUMN lease_token TEXT")
    pipeline_columns = {row["name"] for row in db.execute("PRAGMA table_info(pipeline_jobs)")}
    if "youtube_video_id" not in pipeline_columns:
        db.execute("ALTER TABLE pipeline_jobs ADD COLUMN youtube_video_id TEXT")
    if "privacy_status" not in pipeline_columns:
        db.execute("ALTER TABLE pipeline_jobs ADD COLUMN privacy_status TEXT")
    if "qa_json" not in pipeline_columns:
        db.execute("ALTER TABLE pipeline_jobs ADD COLUMN qa_json TEXT NOT NULL DEFAULT '{}'")
    if "source_context_json" not in pipeline_columns:
        db.execute("ALTER TABLE pipeline_jobs ADD COLUMN source_context_json TEXT NOT NULL DEFAULT '{}'")
    db.executescript("INSERT OR IGNORE INTO channels (name, platform, yt_id, persona) VALUES\n        ('Brain Glitch', 'YouTube', '', '심리 전문가 톤'),\n        ('Silent Signals', 'YouTube', '', '인간관계 전문가 톤'),\n        ('Unseen Truth', 'YouTube', '', '팩트체크 전문가 톤'),\n        ('Dark Files Global', 'YouTube', '', '미스터리 다큐 톤'),\n        ('99% Missed', 'YouTube', '', '생활 정보 전문가 톤'),\n        ('Money Glitch', 'YouTube', '', '경제 분석가 톤'),\n        ('Secret Vault 24', 'YouTube', '', '자산·습관 전문가 톤'),\n        ('Future Leak', 'YouTube', '', 'AI·기술 분석가 톤'),\n        ('30Sec Shift', 'YouTube', '', '건강 정보 전문가 톤'),\n        ('Why Nobody Tells', 'YouTube', '', '지식 큐레이터 톤');")
    initialize_delivery_session_schema(db)
    db.commit()
    db.close()

def get_oa_key():
    db = get_db()
    try:
        r = db.execute("SELECT value FROM settings WHERE key='oa'").fetchone()
        return r["value"] if r else ""
    finally:
        db.close()

def run_make_video(ch_name: str, persona: str, topic: str, queue_id: int | None = None,
                   lease_token: str | None = None, script_override: str | None = None,
                   title_override: str | None = None, target_job_id: int | None = None,
                   source_context: dict | None = None):
    if not topic or not topic.strip():
        raise ValueError("topic must not be empty")
    if target_job_id is not None and queue_id is None:
        raise ValueError("target_job_id requires a claimed queue item")
    started = time.monotonic()
    record_event("render.started", entity_type="render", payload={"channel": ch_name, "topic_length": len(topic)})
    try:
        if script_override is None:
            mp4, title, script = video_maker.render_pro_short(
                ch_name, persona, topic, get_oa_key(), source_context=source_context
            )
        else:
            mp4, title, script = video_maker.render_pro_short(
                ch_name, persona, topic, get_oa_key(),
                script_override=script_override, title_override=title_override,
                source_context=source_context,
            )
        qa = validate_video(mp4)
        try:
            factuality_sentences = split_manual_script(script)
        except (TypeError, ValueError):
            factuality_sentences = [line.strip() for line in str(script or "").splitlines() if line.strip()]
        source_records = [source_context] if isinstance(source_context, dict) else []
        qa["factuality_review"] = build_claim_evidence_ledger(
            factuality_sentences, sources=source_records
        )
        if source_records:
            qa["source_context"] = source_records[0]
        record_event("qa.passed" if qa["ok"] else "qa.failed", entity_type="render",
                     payload={"channel": ch_name, "checks": qa["checks"], "errors": qa["errors"]})
        if not qa["ok"]:
            raise RuntimeError("Video QA failed: " + ", ".join(qa["errors"]))
        db = get_db()
        try:
            if queue_id is not None:
                if not lease_token:
                    raise RuntimeError("Queue lease token is required to commit a queued render")
                db.execute("BEGIN IMMEDIATE")
                lease = db.execute(
                    """SELECT topic, source, target_job_id FROM topic_queue
                       WHERE id=? AND status='running' AND lease_token=? AND lease_until>?""",
                    (queue_id, lease_token, int(time.time())),
                ).fetchone()
                if not lease:
                    db.rollback()
                    raise RuntimeError("Queue lease was lost before the render result could be committed")
            if target_job_id is not None:
                if lease["target_job_id"] != target_job_id:
                    db.rollback()
                    raise RuntimeError("Regeneration target does not match the claimed queue item")
                updated = db.execute(
                    """UPDATE pipeline_jobs SET title=?, script=?, video_path=?, qa_json=?,
                       source_context_json=?, stage='최종컨펌 대기',
                       youtube_video_id=NULL, privacy_status=NULL
                       WHERE id=? AND channel_name=? AND stage='재제작 대기'""",
                    (title, script, mp4, json.dumps(qa, ensure_ascii=False),
                     json.dumps(source_context or {}, ensure_ascii=False), target_job_id, ch_name),
                )
                if updated.rowcount != 1:
                    db.rollback()
                    raise RuntimeError("Regeneration target is no longer awaiting a replacement render")
                job_id = target_job_id
            else:
                if queue_id is not None and lease["target_job_id"] is not None:
                    db.rollback()
                    raise RuntimeError("Queued regeneration target was not supplied to the renderer")
                cur = db.execute("INSERT INTO pipeline_jobs (channel_name, title, script, video_path, qa_json, source_context_json, stage, created_at) VALUES (?,?,?,?,?,?,?,?)",
                                 (ch_name, title, script, mp4, json.dumps(qa, ensure_ascii=False),
                                  json.dumps(source_context or {}, ensure_ascii=False), "최종컨펌 대기", datetime.now().strftime("%Y-%m-%d %H:%M")))
                job_id = cur.lastrowid
            if queue_id is not None:
                finished = db.execute(
                    """UPDATE topic_queue SET status='completed', lease_until=NULL, lease_token=NULL,
                       last_error=NULL, updated_at=?
                       WHERE id=? AND status='running' AND lease_token=? AND lease_until>?""",
                    (datetime.now().isoformat(timespec="seconds"), queue_id, lease_token, int(time.time())),
                )
                if finished.rowcount != 1:
                    db.rollback()
                    raise RuntimeError("Queue lease ownership changed before render commit")
                if lease["source"] == "daily_radar":
                    db.execute(
                        "INSERT OR IGNORE INTO auto_produced_topics (topic, created_at) VALUES (?, ?)",
                        (lease["topic"], datetime.now().isoformat(timespec="seconds")),
                    )
            db.commit()
        finally:
            db.close()
        record_event("render.completed", entity_type="pipeline_job", entity_id=job_id,
                     payload={"channel": ch_name, "elapsed_seconds": round(time.monotonic() - started, 3)})
        if queue_id is not None:
            record_event("queue.completed", entity_type="topic_queue", entity_id=queue_id,
                         payload={"status": "completed", "pipeline_job_id": job_id})
        return job_id
    except Exception as exc:
        record_event("render.failed", entity_type="render",
                     payload={"channel": ch_name, "error_type": type(exc).__name__,
                              "elapsed_seconds": round(time.monotonic() - started, 3)})
        raise

def auto_produce_top_trends(count=3):
    """Queue fresh daily source-ranked picks durably; the queue worker performs the renders."""
    daily_scan = trend_radar.get_scan_status("daily")
    if not daily_scan or daily_scan.get("status") == "failed":
        return 0
    fresh_sources = sorted(
        name for name, details in (daily_scan.get("source_summary") or {}).items()
        if details.get("status") == "success"
    )
    if not fresh_sources:
        return 0
    radar_db = trend_radar.init_radar_db()
    radar_db.row_factory = sqlite3.Row
    try:
        channels = {row["name"]: row["persona"] for row in radar_db.execute("SELECT name, persona FROM channels")}
    finally:
        radar_db.close()

    db = get_db()
    try:
        produced = {row[0] for row in db.execute("SELECT topic FROM auto_produced_topics")}
        queued = {row[0] for row in db.execute(
            "SELECT topic FROM topic_queue WHERE source='daily_radar' AND status IN ('pending','running')"
        )}
    finally:
        db.close()

    # Source-local rank is comparable only within its own feed. Rotate by rank and region
    # rather than inventing a cross-source "viral" score or global top-ten.
    radar_db = trend_radar.init_radar_db()
    radar_db.row_factory = sqlite3.Row
    try:
        placeholders = ",".join("?" for _ in fresh_sources)
        top_rows = [dict(row) for row in radar_db.execute(
            f"""SELECT * FROM trend_recommendations
                WHERE period_type='daily' AND source_name IN ({placeholders})
                ORDER BY source_rank ASC,
                  CASE region WHEN 'KR' THEN 0 WHEN 'US' THEN 1 WHEN 'JP' THEN 2 ELSE 3 END,
                  source_name ASC""",
            fresh_sources,
        ).fetchall()]
    finally:
        radar_db.close()

    date_key = datetime.now().strftime("%Y-%m-%d")
    queued_count = 0
    for trend in top_rows:
        if queued_count >= count:
            break
        topic = trend["topic"]
        channel = trend["matched_channel"]
        if topic in produced or topic in queued:
            continue
        if channel not in channels:
            logger.warning("Skipping trend with unknown channel: %s", channel)
            continue
        source_context = None
        excerpt = trend.get("source_excerpt")
        source_url = trend.get("source_url")
        if isinstance(excerpt, str) and len(excerpt.strip()) >= 20 and isinstance(source_url, str) and source_url.startswith("https://"):
            source_context = {
                "source_id": hashlib.sha256(source_url.encode("utf-8")).hexdigest()[:24],
                "title": topic,
                "source_name": trend.get("source_name"),
                "url": source_url,
                "retrieved_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                "published_at": trend.get("published_at"),
                "excerpt": excerpt[:4000],
            }
        added = enqueue_topic(
            f"{channel} | {topic}",
            source="daily_radar",
            idempotency_key=f"daily-radar:{date_key}:{topic}",
            source_context=source_context,
        )
        if added:
            queued.add(topic)
            queued_count += 1
    return queued_count


def enqueue_topic(topic_line: str, source: str = "api", idempotency_key: str | None = None,
                  source_context: dict | None = None):
    """Persist one topic per channel so retries cannot duplicate earlier channel renders."""
    import uuid
    raw = topic_line.strip()
    if not raw:
        return 0
    validated_source = validate_source_record(source_context) if source_context is not None else None
    source_context_json = json.dumps(validated_source or {}, ensure_ascii=False)
    channel_name = None
    topic = raw
    if "|" in raw:
        channel_name, topic = [part.strip() for part in raw.split("|", 1)]
        if not channel_name or not topic:
            raise ValueError("queue lines must be 'channel | topic' or 'topic'")
    db = get_db()
    try:
        # Serialize the active-topic check and insert to prevent concurrent double-enqueue.
        db.execute("BEGIN IMMEDIATE")
        if channel_name is None:
            channels = [row["name"] for row in db.execute("SELECT name FROM channels ORDER BY id")]
            if not channels:
                raise RuntimeError("No channels are configured")
        else:
            channels = [channel_name]
        now = int(time.time())
        stamp = datetime.now().isoformat(timespec="seconds")
        added = 0
        for name in channels:
            # Repeated UI clicks must not create concurrent copies of the same channel/topic.
            active = db.execute(
                """SELECT 1 FROM topic_queue
                   WHERE channel_name=? AND topic=? AND status IN ('pending', 'running')
                   LIMIT 1""",
                (name, topic),
            ).fetchone()
            if active:
                continue
            key = f"{idempotency_key or uuid.uuid4().hex}:{name}"
            cur = db.execute(
                """INSERT OR IGNORE INTO topic_queue
                   (idempotency_key, channel_name, topic, source, status, attempts,
                    available_at, source_context_json, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'pending', 0, ?, ?, ?, ?)""",
                (key, name, topic, source, now, source_context_json, stamp, stamp),
            )
            added += max(0, cur.rowcount)
        db.commit()
        if added:
            record_event("queue.enqueued", entity_type="topic_queue",
                         payload={"source": source, "channel_count": added})
        return added
    finally:
        db.close()

def claim_next_topic(lease_seconds: int = 900):
    """Atomically claim one pending or expired lease so concurrent workers cannot double-run it."""
    now = int(time.time())
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            """UPDATE pipeline_jobs SET stage='재제작 실패'
               WHERE stage='재제작 대기' AND id IN (
                   SELECT target_job_id FROM topic_queue
                   WHERE status='running' AND lease_until < ? AND attempts >= 3
                     AND target_job_id IS NOT NULL
               )""",
            (now,),
        )
        db.execute(
            """UPDATE topic_queue SET status='failed', lease_until=NULL, lease_token=NULL,
               last_error=COALESCE(last_error, 'Worker lease expired after maximum attempts'),
               updated_at=?
               WHERE status='running' AND lease_until < ? AND attempts >= 3""",
            (datetime.now().isoformat(timespec="seconds"), now),
        )
        row = db.execute(
            """SELECT * FROM topic_queue
               WHERE available_at <= ? AND attempts < 3
                 AND (status='pending' OR (status='running' AND lease_until < ?))
               ORDER BY id LIMIT 1""",
            (now, now),
        ).fetchone()
        if not row:
            db.commit()
            return None
        lease_token = secrets.token_urlsafe(24)
        db.execute(
            """UPDATE topic_queue SET status='running', attempts=attempts+1,
               lease_until=?, lease_token=?, updated_at=? WHERE id=?""",
            (now + lease_seconds, lease_token, datetime.now().isoformat(timespec="seconds"), row["id"]),
        )
        claimed = dict(row)
        claimed["attempts"] += 1
        claimed["lease_token"] = lease_token
        db.commit()
        record_event("queue.claimed", entity_type="topic_queue", entity_id=claimed["id"],
                     payload={"channel": claimed["channel_name"], "attempt": claimed["attempts"]})
        return claimed
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

def renew_topic_lease(queue_id: int, lease_token: str, lease_seconds: int = 900) -> bool:
    """Extend a running job only when the caller still owns an unexpired fencing token."""
    if not lease_token or lease_seconds < 1:
        return False
    db = get_db()
    try:
        now = int(time.time())
        cur = db.execute(
            """UPDATE topic_queue SET lease_until=?, updated_at=?
               WHERE id=? AND status='running' AND lease_token=? AND lease_until>?""",
            (now + lease_seconds, datetime.now().isoformat(timespec="seconds"),
             queue_id, lease_token, now),
        )
        db.commit()
        return cur.rowcount == 1
    finally:
        db.close()


def _topic_lease_heartbeat(queue_id: int, lease_token: str, stop_event: threading.Event,
                           lease_seconds: int = 900):
    interval = max(1, lease_seconds // 3)
    while not stop_event.wait(interval):
        try:
            if not renew_topic_lease(queue_id, lease_token, lease_seconds):
                logger.warning("Queue lease ownership lost for item %s", queue_id)
                return
        except Exception:
            logger.exception("Could not renew queue lease for item %s", queue_id)


def finish_topic(queue_id: int, lease_token: str, error: str | None = None, max_attempts: int = 3):
    """Finish only the current lease owner; stale workers cannot overwrite a newer attempt."""
    if not lease_token:
        return False
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT attempts, topic, source, target_job_id FROM topic_queue WHERE id=? AND status='running' AND lease_token=? AND lease_until>?",
            (queue_id, lease_token, int(time.time())),
        ).fetchone()
        if not row:
            db.rollback()
            return False
        now = int(time.time())
        stamp = datetime.now().isoformat(timespec="seconds")
        if error is None:
            db.execute(
                "UPDATE topic_queue SET status='completed', lease_until=NULL, lease_token=NULL, last_error=NULL, updated_at=? WHERE id=? AND lease_token=?",
                (stamp, queue_id, lease_token),
            )
        elif row["attempts"] >= max_attempts:
            db.execute(
                "UPDATE topic_queue SET status='failed', lease_until=NULL, lease_token=NULL, last_error=?, updated_at=? WHERE id=? AND lease_token=?",
                (error[:2000], stamp, queue_id, lease_token),
            )
            if row["target_job_id"] is not None:
                db.execute(
                    "UPDATE pipeline_jobs SET stage='재제작 실패' WHERE id=? AND stage='재제작 대기'",
                    (row["target_job_id"],),
                )
        else:
            delay = min(3600, 30 * (2 ** max(0, row["attempts"] - 1)))
            db.execute(
                """UPDATE topic_queue SET status='pending', lease_until=NULL, lease_token=NULL,
                   available_at=?, last_error=?, updated_at=? WHERE id=? AND lease_token=?""",
                (now + delay, error[:2000], stamp, queue_id, lease_token),
            )
        if error is None and row["source"] == "daily_radar":
            db.execute(
                "INSERT OR IGNORE INTO auto_produced_topics (topic, created_at) VALUES (?, ?)",
                (row["topic"], stamp),
            )
        db.commit()
        if error is None:
            event_type = "queue.completed"
            payload = {"status": "completed"}
        elif row["attempts"] >= max_attempts:
            event_type = "queue.failed"
            payload = {"status": "failed", "error_type": "processing_error"}
        else:
            event_type = "queue.retry_scheduled"
            payload = {"status": "pending", "attempt": row["attempts"]}
        record_event(event_type, entity_type="topic_queue", entity_id=queue_id, payload=payload)
        if error is not None and row["attempts"] >= max_attempts and row["target_job_id"] is not None:
            record_event("review.regeneration_failed", entity_type="pipeline_job",
                         entity_id=row["target_job_id"],
                         payload={"queue_id": queue_id, "error_type": "render_error"})
        return True
    finally:
        db.close()

def import_legacy_topics_file():
    """Import the legacy OneDrive topics.txt without losing content on worker crashes."""
    path = "topics.txt"
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as handle:
        snapshot = handle.read()
    lines = [line.strip() for line in snapshot.splitlines() if line.strip()]
    if not lines:
        return
    import hashlib
    digest = hashlib.sha256(snapshot.encode("utf-8")).hexdigest()
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        stamp = datetime.now().isoformat(timespec="seconds")
        channels = [row["name"] for row in db.execute("SELECT name FROM channels ORDER BY id")]
        added = 0
        for index, line in enumerate(lines):
            key = hashlib.sha256(f"{digest}:{index}:{line}".encode("utf-8")).hexdigest()
            channel_name, topic = (line.split("|", 1) if "|" in line else (None, line))
            channel_name = channel_name.strip() if channel_name else None
            topic = topic.strip()
            targets = [channel_name] if channel_name else channels
            for target in targets:
                if topic and target:
                    cursor = db.execute(
                        """INSERT OR IGNORE INTO topic_queue
                           (idempotency_key, channel_name, topic, source, status, attempts,
                            available_at, created_at, updated_at)
                           VALUES (?, ?, ?, 'topics.txt', 'pending', 0, ?, ?, ?)""",
                        (f"{key}:{target}", target, topic, int(time.time()), stamp, stamp),
                    )
                    added += max(0, cursor.rowcount)
        db.commit()
        if added:
            record_event("queue.enqueued", entity_type="topic_queue",
                         payload={"source": "topics.txt", "channel_count": added})
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    # Clear only if no external edit occurred after the snapshot was read.
    with open(path, "r", encoding="utf-8") as handle:
        current = handle.read()
    if current == snapshot:
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("")

def configured_queue_worker_count():
    """Bound local render concurrency to protect CPU/memory while allowing parallel jobs."""
    try:
        requested = int(os.getenv("NEXUS_QUEUE_WORKERS", "1"))
    except (TypeError, ValueError):
        requested = 1
    return max(1, min(requested, 4))


def watch_legacy_topics_loop():
    """Keep the legacy OneDrive text-file bridge single-writer and separate from render workers."""
    while True:
        try:
            import_legacy_topics_file()
        except Exception:
            logger.exception("Legacy topics bridge failed")
        time.sleep(5)


def watch_topics_loop(worker_id: int = 1):
    """One durable queue consumer; SQLite leases fence competing worker threads/instances."""
    logger.info("Queue worker %s started", worker_id)
    while True:
        item = None
        try:
            item = claim_next_topic()
            if item:
                db = get_db()
                try:
                    channel = db.execute("SELECT * FROM channels WHERE name=?", (item["channel_name"],)).fetchone()
                    if not channel:
                        raise ValueError(f"Unknown channel: {item['channel_name']}")
                    heartbeat_stop = threading.Event()
                    heartbeat = threading.Thread(
                        target=_topic_lease_heartbeat,
                        args=(item["id"], item["lease_token"], heartbeat_stop),
                        daemon=True,
                    )
                    heartbeat.start()
                    try:
                        run_make_video(channel["name"], channel["persona"], item["topic"],
                           queue_id=item["id"], lease_token=item["lease_token"],
                           script_override=item.get("script_override"),
                           title_override=item.get("title_override"),
                           target_job_id=item.get("target_job_id"),
                           source_context=json.loads(item.get("source_context_json") or "{}") or None)
                    finally:
                        heartbeat_stop.set()
                        heartbeat.join(timeout=2)
                finally:
                    db.close()
        except Exception as exc:
            logger.exception("Topic queue worker %s failed", worker_id)
            if "item" in locals() and item:
                try:
                    finish_topic(item["id"], item["lease_token"], str(exc))
                except Exception:
                    logger.exception("Could not update failed queue item")
        time.sleep(2)


def claim_daily_schedule(schedule_key: str, lease_seconds: int = 21600, max_attempts: int = 3):
    """Persistently claim one daily production run and return its fencing token."""
    now = int(time.time())
    stamp = datetime.now().isoformat(timespec="seconds")
    lease_token = secrets.token_urlsafe(24)
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM scheduler_runs WHERE schedule_key=?", (schedule_key,)).fetchone()
        if row and row["status"] == "completed":
            db.commit()
            return None
        if row and row["status"] == "running" and row["lease_until"] and row["lease_until"] > now:
            db.commit()
            return None
        if row and row["attempts"] >= max_attempts:
            db.execute(
                "UPDATE scheduler_runs SET status='failed', lease_until=NULL, lease_token=NULL, updated_at=? WHERE schedule_key=?",
                (stamp, schedule_key),
            )
            db.commit()
            return None
        if row:
            db.execute(
                """UPDATE scheduler_runs SET status='running', attempts=attempts+1,
                   lease_until=?, lease_token=?, last_error=NULL, updated_at=? WHERE schedule_key=?""",
                (now + lease_seconds, lease_token, stamp, schedule_key),
            )
        else:
            db.execute(
                """INSERT INTO scheduler_runs
                   (schedule_key, status, attempts, lease_until, lease_token, created_at, updated_at)
                   VALUES (?, 'running', 1, ?, ?, ?, ?)""",
                (schedule_key, now + lease_seconds, lease_token, stamp, stamp),
            )
        db.commit()
        record_event("scheduler.started", entity_type="scheduler_run", entity_id=schedule_key,
                     payload={"attempt": (row["attempts"] + 1) if row else 1})
        return lease_token
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

def finish_daily_schedule(schedule_key: str, lease_token: str, error: str | None = None):
    """Finish only the currently leased scheduler attempt."""
    if not lease_token:
        return False
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT attempts FROM scheduler_runs WHERE schedule_key=? AND status='running' AND lease_token=? AND lease_until>?",
            (schedule_key, lease_token, int(time.time())),
        ).fetchone()
        if not row:
            db.rollback()
            return False
        stamp = datetime.now().isoformat(timespec="seconds")
        if error is None:
            db.execute(
                "UPDATE scheduler_runs SET status='completed', lease_until=NULL, lease_token=NULL, last_error=NULL, updated_at=? WHERE schedule_key=? AND lease_token=?",
                (stamp, schedule_key, lease_token),
            )
        else:
            db.execute(
                "UPDATE scheduler_runs SET status='failed', lease_until=NULL, lease_token=NULL, last_error=?, updated_at=? WHERE schedule_key=? AND lease_token=?",
                (error[:2000], stamp, schedule_key, lease_token),
            )
        db.commit()
        record_event("scheduler.failed" if error else "scheduler.completed",
                     entity_type="scheduler_run", entity_id=schedule_key,
                     payload={"error_type": "scheduler_error"} if error else {"status": "completed"})
        return True
    finally:
        db.close()

def auto_radar_and_scheduler_loop():
    time.sleep(5)
    while True:
        try:
            trend_radar.scan_global_trends("daily")
            trend_radar.scan_global_trends("weekly")
            now = datetime.now()
            today_str = now.strftime("%Y-%m-%d")
            schedule_token = claim_daily_schedule(today_str) if AUTO_PRODUCE_ENABLED and now.hour >= 8 else None
            if schedule_token:
                try:
                    auto_produce_top_trends(count=3)
                    finish_daily_schedule(today_str, schedule_token)
                except Exception as exc:
                    finish_daily_schedule(today_str, schedule_token, str(exc))
                    raise
        except Exception:
            logger.exception("Radar scheduler failed")
        time.sleep(RADAR_INTERVAL_SEC)

@app.on_event("startup")
def startup_event():
    init_app_db()
    recovery = reconcile_pending_delivery_sessions()
    logger.info(
        "Delivery-session startup reconciliation checked=%s invalidated=%s",
        recovery["checked"], recovery["invalidated"],
    )
    radar_db = trend_radar.init_radar_db()
    radar_db.close()
    threading.Thread(
        target=watch_legacy_topics_loop, daemon=True, name="nexus-legacy-topics-bridge"
    ).start()
    worker_count = configured_queue_worker_count()
    for worker_id in range(1, worker_count + 1):
        threading.Thread(
            target=watch_topics_loop, args=(worker_id,), daemon=True,
            name=f"nexus-queue-worker-{worker_id}",
        ).start()
    logger.info("Started %s durable queue worker(s)", worker_count)
    threading.Thread(
        target=auto_radar_and_scheduler_loop, daemon=True, name="nexus-radar-scheduler"
    ).start()

class LoginReq(BaseModel):
    password: str

class CreateReq(BaseModel):
    channel_name: str
    topic: str

class QueueReq(BaseModel):
    topics_text: str

class BulkDelReq(BaseModel):
    job_ids: list[int]

class UpdateJobReq(BaseModel):
    title: str
    script: str

class RejectReq(BaseModel):
    note: str = ""

class ClaimReviewDecision(BaseModel):
    sentence_index: int
    decision: str
    source_ids: list[str] = Field(default_factory=list)
    note: str = ""

class FactualityReviewReq(BaseModel):
    reviewer: str
    decisions: list[ClaimReviewDecision]

class UploadReconciliationReq(BaseModel):
    outcome: str
    owner_confirmed: bool = False
    video_id: str | None = None
    privacy_status: str = "unknown"

class DeliverySessionCreateReq(BaseModel):
    job_id: int = Field(gt=0)
    platform: str
    destination_id: str = Field(min_length=1, max_length=256)

@app.get("/")
def serve_home():
    if os.path.exists("index.html"):
        return FileResponse("index.html")
    return {"status": "OK"}

@app.get("/api/session/status")
def session_status(request: Request):
    required = auth_is_required()
    authenticated = (not required) or verify_session_cookie(request.cookies.get(SESSION_COOKIE_NAME))
    return {"configured": auth_is_configured(), "authenticated": authenticated, "required": required}

def session_cookie_is_secure(request: Request) -> bool:
    """Use Secure cookies automatically on HTTPS while preserving local HTTP development."""
    configured = os.getenv("NEXUS_COOKIE_SECURE", "auto").strip().lower()
    if configured == "auto":
        return request.url.scheme == "https"
    return configured in ("1", "true", "yes", "on")


@app.post("/api/session/login")
def session_login(req: LoginReq, request: Request):
    if not auth_is_configured():
        raise HTTPException(status_code=503, detail="서버 설정에 NEXUS_API_PASSWORD(12자 이상)와 NEXUS_SESSION_SECRET(32자 이상)을 지정해야 합니다.")
    if not hmac.compare_digest(req.password, API_PASSWORD):
        raise HTTPException(status_code=401, detail="비밀번호가 올바르지 않습니다.")
    response = JSONResponse({"ok": True})
    response.set_cookie(key=SESSION_COOKIE_NAME, value=create_session_cookie(), max_age=SESSION_TTL_SECONDS, httponly=True, secure=session_cookie_is_secure(request), samesite="strict", path="/")
    return response

@app.post("/api/session/logout")
def session_logout(request: Request):
    cookie = request.cookies.get(SESSION_COOKIE_NAME)
    if cookie and _session_cookie_claims(cookie) is not None:
        try:
            revoke_session_cookie(cookie)
        except sqlite3.Error:
            raise HTTPException(status_code=503, detail="세션 폐기 상태를 저장할 수 없어 로그아웃을 완료하지 못했습니다.")
    response = JSONResponse({"ok": True})
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/", httponly=True, secure=session_cookie_is_secure(request), samesite="strict")
    return response
@app.get("/api/events")
def get_events(limit: int = 50, event_type: str | None = None):
    if limit < 1 or limit > 200:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 200")
    return {"items": list_events(limit=limit, event_type=event_type)}

@app.get("/api/analytics/summary")
def analytics_summary(refresh: bool = False):
    db = get_db()
    try:
        total_jobs = db.execute("SELECT COUNT(*) FROM pipeline_jobs").fetchone()[0]
        channel_names = [row[0] for row in db.execute("SELECT name FROM channels ORDER BY name").fetchall()]
        by_stage = {
            row[0]: row[1] for row in db.execute(
                "SELECT stage, COUNT(*) FROM pipeline_jobs GROUP BY stage"
            ).fetchall()
        }
        by_channel = [
            dict(row) for row in db.execute(
                """SELECT channel_name, COUNT(*) AS jobs_total,
                          SUM(CASE WHEN stage='최종컨펌 대기' THEN 1 ELSE 0 END) AS review_pending,
                          SUM(CASE WHEN stage='업로드 완료(비공개)' THEN 1 ELSE 0 END) AS uploaded_private,
                          SUM(CASE WHEN youtube_video_id IS NOT NULL AND youtube_video_id != '' THEN 1 ELSE 0 END) AS provider_video_ids
                   FROM pipeline_jobs GROUP BY channel_name ORDER BY jobs_total DESC, channel_name"""
            ).fetchall()
        ]
        publishing = {
            "private_uploads": by_stage.get("업로드 완료(비공개)", 0),
            "upload_in_progress": by_stage.get("업로드 진행 중", 0),
            "privacy_unverified": by_stage.get("업로드 상태 확인 필요", 0),
            "regeneration_pending": by_stage.get("재제작 대기", 0),
            "regeneration_failed": by_stage.get("재제작 실패", 0),
        }
    finally:
        db.close()
    daily_scan = trend_radar.get_scan_status("daily")
    weekly_scan = trend_radar.get_scan_status("weekly")
    source_health = trend_radar.get_source_health()
    platform_metrics = youtube_analytics.get_platform_metrics(channel_names, force_refresh=refresh)
    return {
        "production": {"jobs_total": total_jobs, "by_stage": by_stage, "by_channel": by_channel},
        "publishing": publishing,
        "discovery": {
            "daily_scan": daily_scan,
            "weekly_scan": weekly_scan,
            "source_health": source_health,
            "global_ranking_available": False,
        },
        "platform_metrics": platform_metrics,
    }


@app.get("/api/ops/metrics")
def ops_metrics():
    return get_ops_metrics()

@app.get("/api/overview")
def overview():
    db = get_db()
    try:
        chs = [dict(r) for r in db.execute("SELECT * FROM channels").fetchall()]
        jobs = [dict(r) for r in db.execute("SELECT * FROM pipeline_jobs ORDER BY id DESC").fetchall()]
    finally:
        db.close()
    queue_db = get_db()
    try:
        pending = queue_db.execute(
            "SELECT channel_name, topic FROM topic_queue WHERE status IN ('pending','running') ORDER BY id"
        ).fetchall()
    finally:
        queue_db.close()
    q_txt = "\\n".join(
        (f"{row['channel_name']} | " if row["channel_name"] else "") + row["topic"]
        for row in pending
    )
    return {"channels": chs, "jobs": jobs, "topics_text": q_txt, "auto_produce": AUTO_PRODUCE_ENABLED,
            "queue_pending": len(pending)}

@app.get("/api/radar/{period}")
def get_radar(period: str = "daily"):
    if period not in ("daily", "weekly"):
        raise HTTPException(status_code=400, detail="period must be daily or weekly")
    conn = trend_radar.init_radar_db()
    conn.row_factory = sqlite3.Row
    try:
        rows = [dict(r) for r in conn.execute(
            """SELECT * FROM trend_recommendations WHERE period_type=?
               ORDER BY region, source_name, source_rank""",
            (period,),
        ).fetchall()]
    finally:
        conn.close()
    scan = trend_radar.get_scan_status(period)
    source_health = trend_radar.get_source_health()
    source_summary = (scan or {}).get("source_summary") or {}
    for row in rows:
        source_state = source_summary.get(row.get("source_name"), {})
        row["source_status"] = source_state.get("status", "unknown")
        row["source_error"] = source_state.get("error")
        row["source_is_stale"] = row["source_status"] != "success"
    data_status = "not_scanned" if not scan else (
        "fresh" if scan["status"] == "success" else ("partial" if scan["status"] == "partial" else "stale")
    )
    return {
        "period": period,
        "items": rows,
        "scan": scan,
        "source_health": source_health,
        "data_status": data_status,
        "global_ranking_available": False,
        "ranking_note": "Source-local order only; cross-source popularity is not comparable.",
    }

@app.post("/api/radar/scan/{period}")
def run_radar_scan(period: str = "daily"):
    if period not in ("daily", "weekly"):
        raise HTTPException(status_code=400, detail="period must be daily or weekly")
    items = trend_radar.scan_global_trends(period)
    scan = trend_radar.get_scan_status(period)
    return {
        "ok": bool(scan and scan["status"] in ("success", "partial")),
        "fetched_count": len(items),
        "scan": scan,
        "msg": f"Discovery scan finished: {len(items)} source-attributed items",
    }

@app.post("/api/radar/auto-produce-now")
def trigger_auto_produce(bg: BackgroundTasks):
    bg.add_task(auto_produce_top_trends, 3)
    return {"ok": True, "msg": "지역별 원천 순위 후보 최대 3건을 제작 큐에 등록합니다."}

@app.post("/api/radar/toggle-auto/{enabled}")
def toggle_auto_produce(enabled: int):
    global AUTO_PRODUCE_ENABLED
    AUTO_PRODUCE_ENABLED = bool(enabled)
    return {"ok": True, "enabled": AUTO_PRODUCE_ENABLED, "msg": "자동 제작 설정 변경 완료"}

@app.post("/api/radar/interval/{minutes}")
def set_radar_interval(minutes: int):
    global RADAR_INTERVAL_SEC
    if minutes < 1 or minutes > 1440:
        raise HTTPException(status_code=400, detail="minutes must be between 1 and 1440")
    RADAR_INTERVAL_SEC = minutes * 60
    return {"ok": True, "msg": f"자동 수집 주기가 {minutes}분으로 변경되었습니다."}

@app.post("/api/create")
def create_single(req: CreateReq):
    if not req.channel_name.strip() or not req.topic.strip():
        raise HTTPException(status_code=400, detail="channel_name and topic are required")
    db = get_db()
    try:
        ch = db.execute("SELECT * FROM channels WHERE name=?", (req.channel_name,)).fetchone()
    finally:
        db.close()
    if not ch:
        raise HTTPException(status_code=404, detail="Unknown channel")
    queued = enqueue_topic(f"{req.channel_name} | {req.topic}", source="api_create")
    return {"ok": True, "queued": queued, "msg": f"[{req.channel_name}] 제작 요청을 내구성 큐에 등록했습니다."}

@app.post("/api/create-all")
def create_all():
    db = get_db()
    try:
        channels = db.execute("SELECT * FROM channels").fetchall()
    finally:
        db.close()
    queued = 0
    for ch in channels:
        queued += enqueue_topic(
            f"{ch['name']} | 오늘의 글로벌 핵심 트렌드",
            source="api_create_all",
        )
    return {"ok": True, "queued": queued, "msg": f"전 채널 제작 요청 {queued}건을 내구성 큐에 등록했습니다."}

@app.post("/api/queue")
def save_queue(req: QueueReq):
    topics_text = req.topics_text or ""
    if len(topics_text) > 20000:
        raise HTTPException(status_code=413, detail="Queue payload exceeds 20,000 characters")
    lines = [line.strip() for line in topics_text.splitlines() if line.strip()]
    if len(lines) > 100:
        raise HTTPException(status_code=400, detail="A single queue request may contain at most 100 topics")
    db = get_db()
    try:
        known_channels = {row["name"] for row in db.execute("SELECT name FROM channels")}
    finally:
        db.close()
    for line in lines:
        if "|" in line:
            channel_name, topic = [part.strip() for part in line.split("|", 1)]
            if not channel_name or not topic:
                raise HTTPException(status_code=400, detail="Queue lines must be 'channel | topic' or 'topic'")
            if channel_name not in known_channels:
                raise HTTPException(status_code=400, detail=f"Unknown channel: {channel_name}")
        if len(line) > 2000:
            raise HTTPException(status_code=400, detail="Each topic must be 2,000 characters or fewer")
    try:
        added = sum(enqueue_topic(line, source="api") for line in lines)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "queued": added, "msg": f"{added}건을 채널별 내구성 제작 큐에 등록했습니다."}

def _upload_result_metadata(ok: bool, message: str):
    """Extract only the provider-confirmed video ID and privacy state from the upload adapter result."""
    if ok:
        marker = "영상 ID: "
        video_id = message.split(marker, 1)[1].split()[0] if marker in message else None
        return video_id, "private" if video_id else "unknown"
    if message.startswith("UPLOAD_CREATED_PRIVACY_UNVERIFIED:"):
        parts = message.split(":", 2)
        video_id = parts[1] if len(parts) > 1 and parts[1] != "unknown" else None
        reported_privacy = parts[2] if len(parts) > 2 else "unknown"
        privacy = reported_privacy if reported_privacy in ("private", "public", "unlisted", "unknown") else "unknown"
        return video_id, privacy
    if message.startswith("UPLOAD_RESULT_UNCERTAIN:"):
        return None, "unknown"
    return None, None


@app.post("/api/approve/{job_id}")
def _sha256_file(path: str) -> str | None:
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as media:
            for chunk in iter(lambda: media.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError:
        return None
    return digest.hexdigest()


def _snapshot_verified_media(path: str, expected_fingerprint: str) -> str | None:
    """Copy the verified artifact to a private snapshot so later source changes cannot race upload."""
    snapshot_path = None
    try:
        descriptor, snapshot_path = tempfile.mkstemp(
            prefix="nexus-upload-", suffix=".mp4"
        )
        digest = hashlib.sha256()
        with os.fdopen(descriptor, "wb") as target, open(path, "rb") as source:
            while True:
                chunk = source.read(1024 * 1024)
                if not chunk:
                    break
                target.write(chunk)
                digest.update(chunk)
            target.flush()
            os.fsync(target.fileno())
        if not hmac.compare_digest(expected_fingerprint, digest.hexdigest()):
            os.unlink(snapshot_path)
            return None
        return snapshot_path
    except Exception:
        if snapshot_path:
            try:
                os.unlink(snapshot_path)
            except OSError:
                pass
        # Fail closed for missing source, disk-full, permission and snapshot I/O errors.
        return None


def reconcile_pending_delivery_sessions():
    """On startup, invalidate plans whose job or immutable local media no longer exists."""
    db = get_db()
    checked = 0
    invalidated = 0
    try:
        output_root = os.path.realpath("output")
        cursor = None
        while True:
            page = list_delivery_sessions(
                db, state="planned", limit=100, cursor=cursor
            )
            for session in page["items"]:
                checked += 1
                try:
                    job_id = int(session["job_id"])
                except (TypeError, ValueError):
                    job_id = -1
                job = db.execute(
                    "SELECT video_path FROM pipeline_jobs WHERE id=?", (job_id,)
                ).fetchone() if job_id > 0 else None
                media_path = os.path.realpath(job["video_path"]) if job else ""
                try:
                    inside_output = bool(media_path) and os.path.commonpath(
                        [output_root, media_path]
                    ) == output_root
                except ValueError:
                    inside_output = False
                actual_sha256 = (
                    _sha256_file(media_path)
                    if inside_output and os.path.isfile(media_path) else None
                )
                if actual_sha256 and hmac.compare_digest(
                    session["media_sha256"], actual_sha256
                ):
                    continue
                failed = advance_delivery_session(
                    session, "failed",
                    evidence="startup_reconciliation_job_or_media_missing_or_changed",
                    error_code="media_missing_or_changed",
                )
                update_delivery_session(db, failed, expected_state="planned")
                invalidated += 1
                record_event(
                    "delivery.plan_invalidated", entity_type="pipeline_job",
                    entity_id=job_id if job_id > 0 else None,
                    payload={"reason": "media_missing_or_changed"},
                )
            cursor = page["next_cursor"]
            if not cursor:
                break
        return {"checked": checked, "invalidated": invalidated}
    finally:
        db.close()


@app.post("/api/delivery-sessions")
def create_platform_delivery_session(req: DeliverySessionCreateReq):
    """Create an immutable local delivery plan; this endpoint never contacts a provider."""
    allowed_platforms = {
        "YouTube Shorts", "TikTok", "Instagram Reels", "Facebook Reels", "LinkedIn"
    }
    platform = (req.platform or "").strip()
    destination_id = (req.destination_id or "").strip()
    if platform not in allowed_platforms or not destination_id:
        raise HTTPException(status_code=400, detail="지원하지 않는 플랫폼 또는 목적지 식별자입니다.")
    db = get_db()
    try:
        job = db.execute("SELECT id, stage, video_path FROM pipeline_jobs WHERE id=?", (req.job_id,)).fetchone()
        if not job:
            raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
        if job["stage"] != "최종컨펌 대기":
            raise HTTPException(status_code=409, detail="최종 검수 대기 상태의 작업만 전달 계획을 만들 수 있습니다.")
        output_root = os.path.realpath("output")
        media_path = os.path.realpath(job["video_path"])
        try:
            inside_output = os.path.commonpath([output_root, media_path]) == output_root
        except ValueError:
            inside_output = False
        if not inside_output or not os.path.isfile(media_path):
            raise HTTPException(status_code=400, detail="output 폴더 안의 실제 영상 파일만 계획할 수 있습니다.")
        media_sha256 = _sha256_file(media_path)
        if not media_sha256:
            raise HTTPException(status_code=409, detail="영상 파일 지문을 계산할 수 없어 전달 계획을 차단했습니다.")
        session = new_delivery_session(
            job_id=str(req.job_id), platform=platform,
            destination_id=destination_id, media_sha256=media_sha256,
        )
        try:
            stored = create_delivery_session(db, session)
        except DeliverySessionConflict as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        record_event("delivery.plan_created", entity_type="pipeline_job", entity_id=req.job_id,
                     payload={"platform": platform, "state": stored["state"]})
        return {"ok": True, "session": stored, "network_request_performed": False,
                "upload_authorized": False, "publish_authorized": False}
    finally:
        db.close()


@app.get("/api/delivery-sessions")
def list_platform_delivery_sessions(state: str | None = None, limit: int = 50,
                                    cursor: str | None = None):
    """Return one bounded authenticated keyset-paginated page of delivery plans."""
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=400, detail="limit은 1~100 범위여야 합니다.")
    db = get_db()
    try:
        try:
            page = list_delivery_sessions(db, state=state, limit=limit, cursor=cursor)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="유효하지 않은 전달 세션 필터 또는 커서입니다.") from exc
        return {
            "items": page["items"],
            "count": len(page["items"]),
            "state_filter": state,
            "limit": limit,
            "next_cursor": page["next_cursor"],
            "network_request_performed": False,
            "upload_authorized": False,
            "publish_authorized": False,
        }
    finally:
        db.close()


@app.get("/api/delivery-sessions/summary")
def summarize_platform_delivery_sessions():
    """Return read-only aggregate counts for every delivery state."""
    db = get_db()
    try:
        counts = count_delivery_sessions_by_state(db)
        return {
            "counts_by_state": counts,
            "total": sum(counts.values()),
            "network_request_performed": False,
            "upload_authorized": False,
            "publish_authorized": False,
        }
    finally:
        db.close()


@app.get("/api/delivery-sessions/{idempotency_key}")
def read_platform_delivery_session(idempotency_key: str):
    if not idempotency_key or len(idempotency_key) != 64:
        raise HTTPException(status_code=400, detail="유효하지 않은 전달 세션 키입니다.")
    db = get_db()
    try:
        session = get_delivery_session(db, idempotency_key)
        if session is None:
            raise HTTPException(status_code=404, detail="전달 세션을 찾을 수 없습니다.")
        return {"session": session}
    finally:
        db.close()


def approve_job(job_id: int):
    db = get_db()
    try:
        jb = db.execute("SELECT * FROM pipeline_jobs WHERE id=?", (job_id,)).fetchone()
    finally:
        db.close()
    if not jb:
        raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
    if jb["stage"] != "최종컨펌 대기":
        raise HTTPException(status_code=409, detail="이미 처리됐거나 업로드 상태 확인이 필요한 작업입니다.")
    try:
        existing_qa = json.loads(jb["qa_json"] or "{}")
    except (TypeError, ValueError):
        existing_qa = {}
    factuality = existing_qa.get("factuality_review") or {}
    if factuality.get("claim_count", 0) and not factuality.get("factuality_verified"):
        raise HTTPException(
            status_code=409,
            detail="대본의 모든 사실성 claim에 출처를 연결하고 검수자가 검증 완료 처리해야 비공개 업로드를 승인할 수 있습니다.",
        )
    output_root = os.path.realpath("output")
    video_path = os.path.realpath(jb["video_path"])
    try:
        inside_output = os.path.commonpath([output_root, video_path]) == output_root
    except ValueError:
        inside_output = False
    if not inside_output or not os.path.isfile(video_path):
        raise HTTPException(status_code=400, detail="output 폴더 안의 실제 영상 파일만 업로드할 수 있습니다.")
    qa = validate_video(video_path)
    try:
        previous_qa = json.loads(jb["qa_json"] or "{}")
    except (TypeError, ValueError):
        previous_qa = {}
    for key in ("factuality_review", "source_context"):
        if key in previous_qa and key not in qa:
            qa[key] = previous_qa[key]
    try:
        stored_source = json.loads(jb["source_context_json"] or "{}")
    except (TypeError, ValueError):
        stored_source = {}
    if stored_source:
        qa["source_context"] = stored_source
    if not qa.get("ok"):
        record_event("upload.blocked_qa", entity_type="pipeline_job", entity_id=job_id,
                     payload={"errors": qa.get("errors", [])})
        raise HTTPException(status_code=409, detail="업로드 직전 영상 품질검사에 실패했습니다.")
    db = get_db()
    try:
        db.execute(
            "UPDATE pipeline_jobs SET qa_json=? WHERE id=? AND stage='최종컨펌 대기'",
            (json.dumps(qa, ensure_ascii=False), job_id),
        )
        if not claim_upload(db, job_id):
            raise HTTPException(status_code=409, detail="다른 요청에서 이미 검수 또는 업로드를 처리하고 있습니다.")
        db.commit()
    finally:
        db.close()
    expected_fingerprint = (qa.get("metadata") or {}).get("sha256")
    upload_snapshot = (
        _snapshot_verified_media(video_path, expected_fingerprint)
        if expected_fingerprint else None
    )
    if not upload_snapshot:
        db = get_db()
        try:
            db.execute(
                "UPDATE pipeline_jobs SET stage='최종컨펌 대기' WHERE id=? AND stage='업로드 진행 중'",
                (job_id,),
            )
            db.commit()
        finally:
            db.close()
        record_event("upload.blocked_artifact_changed", entity_type="pipeline_job", entity_id=job_id,
                     payload={"expected_sha256": expected_fingerprint or "missing",
                              "snapshot_sha256": expected_fingerprint or "unavailable"})
        raise HTTPException(status_code=409, detail="품질검사 이후 영상 파일이 변경되었거나 지문 검증이 불가능하여 업로드를 차단했습니다.")

    if qa.get("warnings"):
        record_event("upload.qa_warnings", entity_type="pipeline_job", entity_id=job_id,
                     payload={"warnings": qa.get("warnings", [])})
    record_event("review.approved", entity_type="pipeline_job", entity_id=job_id,
                 payload={"channel": jb["channel_name"], "approval_source": "api"})
    try:
        ok, msg = yt_uploader.upload_to_youtube(
            jb["channel_name"], upload_snapshot, jb["title"], jb["script"]
        )
    except Exception as exc:
        # The provider may have accepted the request before the connection failed.
        # Never reset to review-pending and risk an accidental duplicate upload.
        db = get_db()
        try:
            db.execute(
                "UPDATE pipeline_jobs SET stage='업로드 상태 확인 필요', privacy_status='unknown' "
                "WHERE id=? AND stage='업로드 진행 중'",
                (job_id,),
            )
            db.commit()
        finally:
            db.close()
        record_event(
            "upload.privacy_unverified", entity_type="pipeline_job", entity_id=job_id,
            payload={"channel": jb["channel_name"], "video_id": None,
                     "privacy_status": "unknown", "error_type": type(exc).__name__},
        )
        return {
            "ok": False,
            "msg": f"UPLOAD_RESULT_UNCERTAIN:{type(exc).__name__}",
            "video_id": None,
            "privacy_status": "unknown",
        }
    finally:
        try:
            os.unlink(upload_snapshot)
        except OSError:
            logger.warning("Unable to remove temporary verified upload snapshot for job %s", job_id)
    privacy_unverified = msg.startswith("UPLOAD_CREATED_PRIVACY_UNVERIFIED:") or msg.startswith("UPLOAD_RESULT_UNCERTAIN:")
    video_id, privacy_status = _upload_result_metadata(ok, msg)
    if ok and (not video_id or privacy_status != "private"):
        ok = False
        privacy_unverified = True
        privacy_status = privacy_status or "unknown"
        msg = f"UPLOAD_CREATED_PRIVACY_UNVERIFIED:{video_id or 'unknown'}:{privacy_status}"
    event_type = "upload.completed" if ok else ("upload.privacy_unverified" if privacy_unverified else "upload.failed")
    record_event(event_type, entity_type="pipeline_job", entity_id=job_id,
                 payload={"channel": jb["channel_name"], "video_id": video_id,
                          "privacy_status": privacy_status})
    db = get_db()
    try:
        db.execute(
            "UPDATE pipeline_jobs SET stage=?, youtube_video_id=?, privacy_status=? WHERE id=?",
            (upload_result_stage(ok, privacy_unverified), video_id, privacy_status, job_id),
        )
        db.commit()
    finally:
        db.close()
    return {"ok": ok, "msg": msg, "video_id": video_id, "privacy_status": privacy_status}

@app.post("/api/upload-reconciliation/{job_id}")
def reconcile_upload(job_id: int, req: UploadReconciliationReq):
    """Record an operator's explicit YouTube Studio verification; never contacts the provider."""
    if req.owner_confirmed is not True:
        raise HTTPException(status_code=400, detail="YouTube Studio 확인 후 owner_confirmed=true로 명시해야 합니다.")
    outcome = (req.outcome or "").strip().lower()
    video_id = (req.video_id or "").strip()
    privacy = (req.privacy_status or "unknown").strip().lower()
    if outcome not in ("not_created", "created"):
        raise HTTPException(status_code=400, detail="outcome must be not_created or created")
    if outcome == "not_created":
        if video_id or privacy != "unknown":
            raise HTTPException(status_code=400, detail="미생성 확인에는 video_id를 넣지 말고 privacy_status=unknown을 사용해야 합니다.")
        next_stage = "최종컨펌 대기"
        next_video_id = None
        next_privacy = None
    else:
        if not video_id or len(video_id) > 256 or any(ord(ch) < 33 for ch in video_id):
            raise HTTPException(status_code=400, detail="생성된 영상의 유효한 video_id가 필요합니다.")
        if privacy not in ("private", "public", "unlisted", "unknown"):
            raise HTTPException(status_code=400, detail="privacy_status must be private, public, unlisted, or unknown")
        next_stage = "업로드 완료(비공개)" if privacy == "private" else "업로드 상태 확인 필요"
        next_video_id = video_id
        next_privacy = privacy
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        job = db.execute(
            "SELECT channel_name, stage FROM pipeline_jobs WHERE id=?", (job_id,)
        ).fetchone()
        if not job:
            raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
        if job["stage"] != "업로드 상태 확인 필요":
            raise HTTPException(status_code=409, detail="업로드 결과 확인이 필요한 작업만 조정할 수 있습니다.")
        cur = db.execute(
            """UPDATE pipeline_jobs
               SET stage=?, youtube_video_id=?, privacy_status=?
               WHERE id=? AND stage='업로드 상태 확인 필요'""",
            (next_stage, next_video_id, next_privacy, job_id),
        )
        if cur.rowcount != 1:
            raise HTTPException(status_code=409, detail="작업 상태가 변경되어 결과를 기록하지 못했습니다.")
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    record_event(
        "upload.reconciled",
        entity_type="pipeline_job",
        entity_id=job_id,
        payload={"channel": job["channel_name"], "outcome": outcome,
                 "video_id": next_video_id, "privacy_status": next_privacy,
                 "owner_confirmed": True, "source": "manual_youtube_studio_check"},
    )
    return {"ok": True, "stage": next_stage, "video_id": next_video_id,
            "privacy_status": next_privacy, "msg": (
                "YouTube Studio에서 업로드 미생성을 확인했습니다. 최종 승인 대기 상태로 되돌렸습니다."
                if outcome == "not_created" else
                ("비공개 업로드 확인을 기록했습니다." if privacy == "private"
                 else "영상 생성은 기록했지만 비공개 상태가 확인되지 않아 추가 확인 상태를 유지합니다.")
            )}


def reviewer_session_fingerprint(cookie: str | None) -> str:
    """Return a non-reversible, session-scoped reviewer identifier for audit records."""
    if not verify_session_cookie(cookie):
        raise HTTPException(status_code=401, detail="검수자 인증 세션이 필요합니다.")
    return hmac.new(
        SESSION_SECRET.encode("utf-8"),
        ("nexus-reviewer-session:" + cookie).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


@app.post("/api/review/{job_id}/factuality")
def review_factuality(job_id: int, req: FactualityReviewReq, request: Request):
    session_cookie = request.cookies.get(SESSION_COOKIE_NAME)
    reviewer_session_id = reviewer_session_fingerprint(session_cookie)
    reviewer = (req.reviewer or "").strip()
    if not reviewer or len(reviewer) > 200:
        raise HTTPException(status_code=400, detail="검수자 이름은 1~200자여야 합니다.")
    if not req.decisions:
        raise HTTPException(status_code=400, detail="최소 한 개 이상의 문장 검수 결과가 필요합니다.")
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        job = db.execute(
            "SELECT stage, qa_json, source_context_json FROM pipeline_jobs WHERE id=?",
            (job_id,),
        ).fetchone()
        if not job:
            raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
        if job["stage"] != "최종컨펌 대기":
            raise HTTPException(status_code=409, detail="최종 검수 대기 작업만 사실성 검수를 기록할 수 있습니다.")
        try:
            qa = json.loads(job["qa_json"] or "{}")
            source_context = json.loads(job["source_context_json"] or "{}")
        except (TypeError, ValueError):
            raise HTTPException(status_code=409, detail="검수 근거 데이터가 손상되었습니다.")
        ledger = qa.get("factuality_review") or {}
        claims = ledger.get("claims") or []
        if not claims:
            raise HTTPException(status_code=409, detail="검수할 대본 문장 ledger가 없습니다.")
        source_records = {}
        for claim in claims:
            for source in claim.get("evidence_sources", []):
                if isinstance(source, dict) and source.get("source_id"):
                    source_records[source["source_id"]] = source
        if isinstance(source_context, dict) and source_context.get("source_id"):
            source_records[source_context["source_id"]] = source_context
        decisions = {}
        for item in req.decisions:
            index = item.sentence_index
            if index < 1 or index > len(claims) or str(index) in decisions:
                raise HTTPException(status_code=400, detail="문장 번호가 잘못되었거나 중복되었습니다.")
            if item.decision not in {"verified", "unsupported", "needs_review"}:
                raise HTTPException(status_code=400, detail="허용되지 않은 사실성 검수 결정입니다.")
            if len(item.note or "") > 1000:
                raise HTTPException(status_code=400, detail="검수 메모는 1000자 이하여야 합니다.")
            decisions[str(index)] = {
                "decision": item.decision,
                "reviewer": reviewer,
                "reviewer_session_id": reviewer_session_id,
                "reviewer_auth_method": "signed_session_cookie",
                "reviewed_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                "note": item.note,
            }
        source_ids_by_claim = {}
        for item in req.decisions:
            source_ids_by_claim[str(item.sentence_index)] = item.source_ids
        rebuilt = build_claim_evidence_ledger(
            [item.get("claim_text", "") for item in claims],
            sources=list(source_records.values()),
            source_ids_by_claim=source_ids_by_claim,
            reviewer_decisions=decisions,
        )
        qa["factuality_review"] = rebuilt
        cur = db.execute(
            "UPDATE pipeline_jobs SET qa_json=? WHERE id=? AND stage='최종컨펌 대기'",
            (json.dumps(qa, ensure_ascii=False), job_id),
        )
        if cur.rowcount != 1:
            raise HTTPException(status_code=409, detail="검수 상태가 변경되었습니다. 새로고침 후 다시 시도해 주세요.")
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    record_event(
        "review.factuality_updated",
        entity_type="pipeline_job",
        entity_id=job_id,
        payload={"reviewer": reviewer, "reviewer_session_id": reviewer_session_id,
                 "reviewer_auth_method": "signed_session_cookie",
                 "decisions_recorded": len(decisions),
                 "verified_claims": rebuilt["verified_claim_count"],
                 "claim_count": rebuilt["claim_count"]},
    )
    return {"ok": True, "factuality_review": rebuilt}


@app.post("/api/reject/{job_id}")
def reject_job(job_id: int, req: RejectReq):
    note = (req.note or "").strip()
    if len(note) > 2000:
        raise HTTPException(status_code=400, detail="반려 사유는 2000자 이하여야 합니다.")
    db = get_db()
    try:
        job = db.execute("SELECT stage, channel_name, source_context_json FROM pipeline_jobs WHERE id=?", (job_id,)).fetchone()
        if not job:
            raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
        if job["stage"] != "최종컨펌 대기":
            raise HTTPException(status_code=409, detail="검수 대기 상태의 작업만 반려할 수 있습니다.")
        cur = db.execute("UPDATE pipeline_jobs SET stage='반려(수정 필요)' WHERE id=? AND stage='최종컨펌 대기'", (job_id,))
        if cur.rowcount != 1:
            raise HTTPException(status_code=409, detail="다른 요청에서 이미 검수 또는 업로드를 처리하고 있습니다.")
        db.commit()
    finally:
        db.close()
    record_event("review.rejected", entity_type="pipeline_job", entity_id=job_id,
                 payload={"channel": job["channel_name"], "note": note, "source": "browser_studio"})
    return {"ok": True, "msg": "반려 및 수정 요청이 기록되었습니다."}

def enqueue_job_regeneration(job_id: int, title: str, script: str):
    """Atomically move an editable review job to regeneration and enqueue its exact revision."""
    sentences = split_manual_script(script)
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        job = db.execute(
            "SELECT stage, channel_name, source_context_json FROM pipeline_jobs WHERE id=?", (job_id,)
        ).fetchone()
        if not job:
            raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
        allowed_stages = ("최종컨펌 대기", "반려(수정 필요)", "재제작 실패")
        if job["stage"] not in allowed_stages:
            raise HTTPException(status_code=409, detail="검수 대기, 반려 또는 재제작 실패 상태의 작업만 수정할 수 있습니다.")
        cur = db.execute(
            "UPDATE pipeline_jobs SET stage='재제작 대기' WHERE id=? AND stage=?",
            (job_id, job["stage"]),
        )
        if cur.rowcount != 1:
            raise HTTPException(status_code=409, detail="작업 상태가 변경되어 재제작을 등록하지 못했습니다.")
        stamp = datetime.now().isoformat(timespec="seconds")
        queue_key = f"review-edit:{job_id}:{secrets.token_urlsafe(12)}"
        queued = db.execute(
            """INSERT INTO topic_queue
               (idempotency_key, channel_name, topic, source, status, attempts, available_at,
                title_override, script_override, source_context_json, target_job_id, created_at, updated_at)
               VALUES (?, ?, ?, 'review_regeneration', 'pending', 0, ?, ?, ?, ?, ?, ?, ?)""",
            (queue_key, job["channel_name"], title, int(time.time()), title, script,
             job["source_context_json"] or "{}", job_id, stamp, stamp),
        )
        queue_id = queued.lastrowid
        db.commit()
        record_event("review.regeneration_queued", entity_type="pipeline_job", entity_id=job_id,
                     payload={"channel": job["channel_name"], "queue_id": queue_id,
                              "sentence_count": len(sentences)})
        return queue_id
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@app.put("/api/jobs/{job_id}")
def update_job(job_id: int, req: UpdateJobReq):
    title = (req.title or "").strip()
    script = (req.script or "").strip()
    title = " ".join(title.split())
    if not title or len(title) > 100:
        raise HTTPException(status_code=400, detail="title must contain 1 to 100 characters")
    if len(script) > 20000:
        raise HTTPException(status_code=400, detail="script exceeds the 20,000 character limit")
    try:
        queue_id = enqueue_job_regeneration(job_id, title, script)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "queued": True, "queue_id": queue_id,
            "msg": "수정한 대본으로 재제작을 등록했습니다. 새 영상의 품질검수 후 다시 최종 승인을 요청합니다."}

@app.post("/api/jobs/bulk-delete")
def bulk_delete_jobs(req: BulkDelReq):
    job_ids = sorted(set(req.job_ids or []))
    if not job_ids:
        return {"ok": False, "deleted": 0, "skipped": 0, "msg": "선택된 항목이 없습니다."}
    if len(job_ids) > 100 or any(job_id < 1 for job_id in job_ids):
        raise HTTPException(status_code=400, detail="Select at most 100 valid job IDs")
    db = get_db()
    try:
        placeholders = ",".join("?" for _ in job_ids)
        cur = db.execute(
            f"DELETE FROM pipeline_jobs WHERE id IN ({placeholders}) AND stage NOT IN ('업로드 진행 중','재제작 대기')",
            job_ids,
        )
        db.commit()
        deleted = cur.rowcount
        skipped = len(job_ids) - deleted
        return {"ok": True, "deleted": deleted, "skipped": skipped,
                "msg": f"{deleted}건 삭제, 진행 중인 작업 {skipped}건은 보호했습니다."}
    finally:
        db.close()

@app.delete("/api/jobs/{job_id}")
def delete_job(job_id: int):
    db = get_db()
    try:
        job = db.execute("SELECT stage FROM pipeline_jobs WHERE id=?", (job_id,)).fetchone()
        if not job:
            raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
        if job["stage"] in ("업로드 진행 중", "재제작 대기"):
            raise HTTPException(status_code=409, detail="업로드 또는 재제작이 진행 중인 작업은 삭제할 수 없습니다.")
        cur = db.execute("DELETE FROM pipeline_jobs WHERE id=? AND stage NOT IN ('업로드 진행 중','재제작 대기')", (job_id,))
        db.commit()
        if cur.rowcount != 1:
            raise HTTPException(status_code=409, detail="작업 상태가 변경되어 삭제하지 못했습니다.")
        return {"ok": True, "msg": "삭제 완료"}
    finally:
        db.close()
