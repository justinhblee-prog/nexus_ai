#!/usr/bin/env python3
"""Dispatch one approved YouTube upload job from GitHub Actions.

Downloads the media file, stores it in the private ``nexus-shorts`` Supabase
bucket, inserts an explicitly approved ``shorts_jobs`` row, then asks the
hosted Vercel API (which holds the Google OAuth client and token-encryption
key) to run the upload worker once. No secret is printed; the Supabase secret
is only sent to the configured Supabase project and, as a bearer token, to
the configured app origin after its health endpoint answers as NEXUS.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone

MAX_UPLOAD_BYTES = 100 * 1024 * 1024
STORAGE_BUCKET = "nexus-shorts"
RUN_ONCE_PATH = "/api/internal/youtube-upload/run-once"
_WORKSPACE_RE = re.compile(r"^wsp_[0-9a-fA-F-]{36}$")
_PRIVACY_VALUES = ("private", "unlisted", "public")


class DispatchError(RuntimeError):
    pass


def supabase_headers(key: str, *, content_type: str | None = None) -> dict[str, str]:
    """Mirror supabase_admin: opaque sb_secret_* keys go in apikey only."""
    headers = {"apikey": key, "Accept": "application/json"}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    if content_type:
        headers["Content-Type"] = content_type
    return headers


def build_storage_key(workspace_id: str, job_id: str) -> str:
    if not _WORKSPACE_RE.fullmatch(workspace_id or ""):
        raise DispatchError(f"workspace_id 형식이 올바르지 않습니다: {workspace_id!r}")
    uuid.UUID(str(job_id))  # raises ValueError on a malformed job id
    return f"{workspace_id}/{job_id}/{secrets.token_hex(16)}.mp4"


def build_job_payload(*, job_id, workspace_id, channel, title, description,
                      storage_key, privacy_status, now_iso):
    if privacy_status not in _PRIVACY_VALUES:
        raise DispatchError(f"privacy_status 값이 올바르지 않습니다: {privacy_status!r}")
    creator = channel.get("created_by")
    if not creator:
        raise DispatchError("채널 행에 created_by가 없어 승인 잡을 만들 수 없습니다")
    return {
        "job_id": job_id,
        "workspace_id": workspace_id,
        "channel_id": channel["channel_id"],
        "created_by": creator,
        "topic": title,
        "title": title,
        "script": description,
        "output_storage_key": storage_key,
        "stage": "approved",
        "approval_status": "approved",
        "privacy_status": privacy_status,
        "approved_by": creator,
        "approved_at": now_iso,
    }


def _request(opener, method, url, *, headers=None, data=None, timeout=60):
    request = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with opener(request, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()
    except urllib.error.URLError as exc:
        raise DispatchError(f"{method} {urllib.parse.urlparse(url).netloc} 연결 실패: {exc.reason}") from exc


def _json_body(status, body, what):
    if not 200 <= status < 300:
        raise DispatchError(f"{what} 실패 (HTTP {status}): {body[:500].decode('utf-8', 'replace')}")
    try:
        return json.loads(body or b"null")
    except ValueError as exc:
        raise DispatchError(f"{what} 응답이 JSON이 아닙니다") from exc


def download_media(opener, file_url):
    if not file_url.startswith("https://"):
        raise DispatchError("file_url은 https 주소여야 합니다")
    request = urllib.request.Request(file_url, headers={"User-Agent": "nexus-youtube-dispatch"})
    try:
        with opener(request, timeout=180) as response:
            chunks, total = [], 0
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise DispatchError(f"파일이 업로드 한도({MAX_UPLOAD_BYTES} bytes)를 넘습니다")
                chunks.append(chunk)
    except urllib.error.HTTPError as exc:
        raise DispatchError(f"파일 다운로드 실패 (HTTP {exc.code})") from exc
    except urllib.error.URLError as exc:
        raise DispatchError(f"파일 다운로드 연결 실패: {exc.reason}") from exc
    content = b"".join(chunks)
    if len(content) < 12 or content[4:8] != b"ftyp":
        raise DispatchError("다운로드한 파일이 MP4(ftyp)가 아닙니다")
    return content


class Supabase:
    def __init__(self, base_url, key, opener):
        self.base_url = base_url.rstrip("/")
        self.key = key
        self.opener = opener

    def rest(self, method, path, *, params=None, payload=None, prefer=None):
        url = f"{self.base_url}/rest/v1/{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        headers = supabase_headers(self.key, content_type="application/json" if payload is not None else None)
        if prefer:
            headers["Prefer"] = prefer
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        status, body = _request(self.opener, method, url, headers=headers, data=data)
        return _json_body(status, body, f"Supabase {method} {path}")

    def upload_storage(self, storage_key, content):
        url = f"{self.base_url}/storage/v1/object/{STORAGE_BUCKET}/{urllib.parse.quote(storage_key, safe='/')}"
        headers = supabase_headers(self.key, content_type="video/mp4")
        headers["x-upsert"] = "false"
        status, body = _request(self.opener, "POST", url, headers=headers, data=content, timeout=180)
        _json_body(status, body, "Supabase Storage 업로드")

    def delete_storage(self, storage_key):
        url = f"{self.base_url}/storage/v1/object/{STORAGE_BUCKET}"
        headers = supabase_headers(self.key, content_type="application/json")
        _request(self.opener, "DELETE", url, headers=headers,
                 data=json.dumps({"prefixes": [storage_key]}).encode("utf-8"))


def find_connected_channel(supabase, channel_name):
    rows = supabase.rest("GET", "shorts_channels", params={
        "select": "channel_id,workspace_id,connection_id,provider_channel_id,display_name,created_by",
        "display_name": f"eq.{channel_name}",
        "platform": "eq.youtube",
        "is_active": "eq.true",
    }) or []
    rows = [row for row in rows if row.get("connection_id")]
    if not rows:
        raise DispatchError(f"연결된 유튜브 채널 '{channel_name}'을(를) 찾지 못했습니다")
    connected = []
    for row in rows:
        connections = supabase.rest("GET", "youtube_connections", params={
            "select": "connection_id,status",
            "workspace_id": f"eq.{row['workspace_id']}",
            "connection_id": f"eq.{row['connection_id']}",
            "status": "eq.connected",
        }) or []
        if connections:
            connected.append(row)
    if len(connected) != 1:
        raise DispatchError(
            f"채널 '{channel_name}'의 connected 행이 {len(connected)}개입니다. 정확히 1개여야 합니다")
    return connected[0]


def call_run_once(opener, app_url, bearer_candidates):
    """Probe health first so the secret never goes to an unverified origin."""
    status, body = _request(opener, "GET", f"{app_url}/api/health", timeout=30)
    health = _json_body(status, body, "앱 health 확인")
    if not isinstance(health, dict) or health.get("status") != "ok":
        raise DispatchError("앱 health 응답이 NEXUS 형식이 아닙니다. app_url을 확인하세요")
    last_status = None
    for candidate in bearer_candidates:
        status, body = _request(
            opener, "POST", f"{app_url}{RUN_ONCE_PATH}",
            headers={"Authorization": f"Bearer {candidate}", "Content-Type": "application/json"},
            data=b"{}", timeout=290)
        if status == 401:
            last_status = status
            continue
        return _json_body(status, body, "업로드 run-once 호출")
    raise DispatchError(
        f"run-once 인증 실패 (HTTP {last_status}): Actions secret과 Vercel 환경변수의 "
        "NEXUS_SUPABASE_SECRET_KEY/SERVICE_ROLE_KEY 값이 서로 다릅니다")


def main(env=None, opener=urllib.request.urlopen):
    env = os.environ if env is None else env
    file_url = (env.get("FILE_URL") or "").strip()
    title = (env.get("TITLE") or "").strip()
    description = env.get("DESCRIPTION") or ""
    channel_name = (env.get("CHANNEL_NAME") or "JTRENDS").strip()
    privacy_status = (env.get("PRIVACY_STATUS") or "public").strip()
    app_url = (env.get("APP_URL") or "").strip().rstrip("/")
    supabase_url = (env.get("NEXUS_SUPABASE_URL") or "").strip().rstrip("/")
    secret_key = (env.get("NEXUS_SUPABASE_SECRET_KEY") or "").strip()
    service_role_key = (env.get("NEXUS_SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    supabase_key = secret_key or service_role_key
    if not file_url or not title:
        raise DispatchError("file_url과 title 입력이 필요합니다")
    if len(title) > 100:
        raise DispatchError("유튜브 제목은 100자를 넘을 수 없습니다")
    if len(description) > 5000:
        raise DispatchError("유튜브 설명은 5000자를 넘을 수 없습니다")
    if not supabase_url.startswith("https://") or not supabase_key:
        raise DispatchError("NEXUS_SUPABASE_URL과 Supabase secret Actions secret이 필요합니다")
    if not app_url.startswith("https://"):
        raise DispatchError("app_url은 https 주소여야 합니다")

    content = download_media(opener, file_url)
    print(f"downloaded_bytes={len(content)}")
    supabase = Supabase(supabase_url, supabase_key, opener)
    channel = find_connected_channel(supabase, channel_name)
    workspace_id = channel["workspace_id"]
    job_id = str(uuid.uuid4())
    storage_key = build_storage_key(workspace_id, job_id)
    supabase.upload_storage(storage_key, content)
    print(f"storage_key={storage_key}")
    payload = build_job_payload(
        job_id=job_id, workspace_id=workspace_id, channel=channel, title=title,
        description=description, storage_key=storage_key, privacy_status=privacy_status,
        now_iso=datetime.now(timezone.utc).isoformat())
    try:
        supabase.rest("POST", "shorts_jobs", payload=payload, prefer="return=representation")
    except DispatchError:
        supabase.delete_storage(storage_key)
        raise
    print(f"job_id={job_id} workspace_id={workspace_id} privacy_status={privacy_status}")

    bearer_candidates = [key for key in dict.fromkeys([secret_key, service_role_key]) if key]
    for attempt in range(1, 6):
        result = call_run_once(opener, app_url, bearer_candidates)
        print(f"run_once_attempt={attempt} claimed={result.get('claimed')}")
        rows = supabase.rest("GET", "shorts_jobs", params={
            "select": "job_id,stage,privacy_status,provider_video_id,uploaded_at",
            "job_id": f"eq.{job_id}",
        }) or []
        job = rows[0] if rows else {}
        print(f"job_stage={job.get('stage')} provider_video_id={job.get('provider_video_id')}")
        if job.get("stage") == "published" and job.get("provider_video_id"):
            youtube_url = f"https://www.youtube.com/watch?v={job['provider_video_id']}"
            print(f"youtube_url={youtube_url}")
            summary = env.get("GITHUB_STEP_SUMMARY")
            if summary:
                with open(summary, "a", encoding="utf-8") as handle:
                    handle.write(f"## 유튜브 업로드 완료 ({job.get('privacy_status')})\n\n{youtube_url}\n")
            return 0
        if job.get("stage") == "failed":
            raise DispatchError("업로드 잡이 failed 상태입니다. shorts_job_events의 upload.failed를 확인하세요")
        if not result.get("claimed"):
            raise DispatchError("업로드 워커가 잡을 가져가지 않았습니다 (일일 한도 또는 자격 조건 확인)")
        time.sleep(2)
    raise DispatchError("run-once를 5회 호출해도 이 잡이 published가 되지 않았습니다 (앞선 승인 잡이 먼저 처리됐을 수 있음)")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except DispatchError as exc:
        print(f"::error::{exc}", file=sys.stderr)
        sys.exit(1)
