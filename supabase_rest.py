"""Minimal Supabase PostgREST client that always uses the verified end-user JWT.

No service-role or secret key is loaded by this module. Database RLS remains the
source of truth for workspace access and role permissions.
"""

from __future__ import annotations

import os
import re
from typing import Mapping
from urllib.parse import quote

import requests

from hosted_auth import public_auth_config


class SupabaseRestError(RuntimeError):
    def __init__(self, status_code: int, message: str, error_code: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.public_message = message
        self.error_code = error_code if isinstance(error_code, str) and re.fullmatch(r"[A-Z0-9]{3,16}", error_code) else None


_ALLOWED_RPCS = {"transfer_workspace_ownership", "is_account_deletion_tombstoned", "create_hosted_shorts_job", "create_hosted_shorts_job_batch", "review_hosted_shorts_job", "save_hosted_shorts_job_studio_settings", "load_hosted_studio_project", "save_hosted_studio_project"}


_ALLOWED_TABLES = {
    "workspaces",
    "workspace_members",
    "youtube_connections",
    "shorts_channels",
    "shorts_jobs",
    "shorts_job_events",
    "shorts_analytics_snapshots",
    "shorts_assets",
    "shorts_job_platform_variants",
    "shorts_production_batches",
    "shorts_job_schedules",
    "shorts_topic_queue",
    "workspace_preferences",
    "public_trend_signals",
    "public_trend_scans",
    "public_trend_signal_observations",
    "shorts_job_studio_settings",
    "workspace_approval_delegations",
    "workspace_approval_events",
    "workspace_approval_policies",
    "workspace_production_approvals",
    "workspace_trend_approvals",
}


class SupabaseRestClient:
    def __init__(self, access_token: str, env: Mapping[str, str] | None = None, http_request=None):
        if not access_token or not access_token.strip():
            raise ValueError("A verified user access token is required")
        values = os.environ if env is None else env
        config = public_auth_config(values)
        self.base_url = config["supabase_url"].rstrip("/")
        self.publishable_key = config["publishable_key"]
        self.access_token = access_token.strip()
        self.http_request = http_request or requests.request

    def _request(self, method: str, table: str, params=None, payload=None):
        if table not in _ALLOWED_TABLES:
            raise ValueError("Unsupported Supabase table")
        url = f"{self.base_url}/rest/v1/{quote(table, safe='')}"
        headers = {"apikey": self.publishable_key, "Authorization": f"Bearer {self.access_token}", "Accept": "application/json"}
        if payload is not None:
            headers["Content-Type"] = "application/json"
            headers["Prefer"] = "return=representation"
        try:
            response = self.http_request(method, url, params=params, json=payload, headers=headers, timeout=8)
        except requests.RequestException as exc:
            raise SupabaseRestError(502, "Supabase data service is temporarily unavailable") from exc

        if response.status_code == 204:
            return None
        if not 200 <= response.status_code < 300:
            if response.status_code in (401, 403):
                message = "Workspace access denied by Supabase RLS"
            elif response.status_code == 404:
                message = "Requested workspace data was not found"
            elif response.status_code == 409:
                message = "Workspace data conflicts with an existing record"
            elif 400 <= response.status_code < 500:
                message = "Supabase rejected the workspace data request"
            else:
                message = "Supabase data service is temporarily unavailable"
            error_code = None
            try:
                error_payload = response.json()
                candidate_code = error_payload.get("code") if isinstance(error_payload, dict) else None
                if isinstance(candidate_code, str) and re.fullmatch(r"[A-Z0-9]{3,16}", candidate_code):
                    error_code = candidate_code
            except (ValueError, TypeError, AttributeError):
                pass
            raise SupabaseRestError(response.status_code, message, error_code=error_code)
        try:
            return response.json()
        except ValueError:
            return None

    def select(self, table: str, params: dict):
        return self._request("GET", table, params=params)

    def count(self, table: str, params: dict) -> int:
        """Return an exact RLS-filtered row count without downloading row data."""
        if table not in _ALLOWED_TABLES:
            raise ValueError("Unsupported Supabase table")
        url = f"{self.base_url}/rest/v1/{quote(table, safe='')}"
        headers = {"apikey": self.publishable_key, "Authorization": f"Bearer {self.access_token}", "Accept": "application/json", "Prefer": "count=exact", "Range-Unit": "items", "Range": "0-0"}
        try:
            response = self.http_request("HEAD", url, params=params, headers=headers, timeout=8)
        except requests.RequestException as exc:
            raise SupabaseRestError(502, "Supabase data service is temporarily unavailable") from exc
        if not 200 <= response.status_code < 300:
            if response.status_code in (401, 403):
                message = "Workspace access denied by Supabase RLS"
            elif response.status_code == 404:
                message = "Requested workspace data was not found"
            elif 400 <= response.status_code < 500:
                message = "Supabase rejected the workspace data request"
            else:
                message = "Supabase data service is temporarily unavailable"
            raise SupabaseRestError(response.status_code, message)
        content_range = response.headers.get("Content-Range") or response.headers.get("content-range") or ""
        match = re.fullmatch(r"(?:\d+-\d+|\*)/(\d+|\*)", content_range.strip())
        if not match or match.group(1) == "*":
            raise SupabaseRestError(502, "Supabase did not return an exact row count")
        return int(match.group(1))

    def insert(self, table: str, payload: dict):
        return self._request("POST", table, payload=payload)

    def delete(self, table: str, params: dict):
        return self._request("DELETE", table, params=params)

    def update(self, table: str, params: dict, payload: dict):
        return self._request("PATCH", table, params=params, payload=payload)

    def rpc(self, name: str, payload: dict):
        if name not in _ALLOWED_RPCS:
            raise ValueError("Unsupported Supabase RPC")
        url = f"{self.base_url}/rest/v1/rpc/{quote(name, safe='')}"
        headers = {"apikey": self.publishable_key, "Authorization": f"Bearer {self.access_token}", "Accept": "application/json", "Content-Type": "application/json"}
        try:
            response = self.http_request("POST", url, json=payload, headers=headers, timeout=8)
        except requests.RequestException as exc:
            raise SupabaseRestError(502, "Supabase data service is temporarily unavailable") from exc
        if response.status_code == 204:
            return None
        if not 200 <= response.status_code < 300:
            detail = {}
            if name in {"load_hosted_studio_project", "save_hosted_studio_project"}:
                try:
                    candidate = response.json()
                    detail = candidate if isinstance(candidate, dict) else {}
                except ValueError:
                    detail = {}
            code = detail.get("code")
            if code == "40001":
                message = "Studio project revision conflict"
            elif code == "P0002":
                message = "Workspace job not found"
            elif code == "42501" or response.status_code in (401, 403):
                message = "Workspace access denied by Supabase RLS"
            elif code == "55000":
                message = "Studio project is locked after rendering starts"
            elif code == "22023":
                message = "Studio project payload is invalid"
            elif response.status_code == 404:
                message = "Requested workspace operation was not found"
            elif response.status_code == 409:
                message = "Workspace operation conflicts with current membership"
            elif 400 <= response.status_code < 500:
                message = "Supabase rejected the workspace operation"
            else:
                message = "Supabase data service is temporarily unavailable"
            raise SupabaseRestError(response.status_code, message)
        try:
            return response.json()
        except ValueError:
            return None
