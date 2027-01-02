"""Minimal Supabase PostgREST client that always uses the verified end-user JWT.

No service-role or secret key is loaded by this module. Database RLS remains the
source of truth for workspace access and role permissions.
"""
from __future__ import annotations

import logging
import os
import re
from typing import Mapping
from urllib.parse import quote

import requests

from hosted_auth import public_auth_config


logger = logging.getLogger(__name__)


def _postgrest_error_code(response) -> str | None:
    """Return only the stable PostgREST code; never retain provider error text."""
    try:
        payload = response.json()
    except (ValueError, TypeError, AttributeError):
        return None
    if not isinstance(payload, dict):
        return None
    code = payload.get("code")
    if isinstance(code, str) and re.fullmatch(r"[A-Z0-9]{4,10}", code):
        return code
    return None


class SupabaseRestError(RuntimeError):
    def __init__(self, status_code: int, message: str, *, provider_code=None, table=None, operation=None):
        super().__init__(message)
        self.status_code = status_code
        self.public_message = message
        self.provider_code = provider_code
        self.table = table
        self.operation = operation


_ALLOWED_RPCS = {"transfer_workspace_ownership", "is_account_deletion_tombstoned", "create_hosted_shorts_job", "create_hosted_shorts_job_batch", "create_hosted_shorts_job_with_studio_settings", "review_hosted_shorts_job", "save_hosted_shorts_job_studio_settings", "load_hosted_studio_project", "save_hosted_studio_project", "register_hosted_studio_asset", "delete_hosted_studio_asset", "review_workspace_trend_approval", "review_workspace_production_approval", "revoke_workspace_approval_delegation", "create_hosted_shorts_job_revision", "retry_failed_shorts_job_platform_variant", "auto_approve_workspace_trend", "auto_approve_workspace_production", "lipsync_order_approve", "lipsync_order_reject", "lipsync_order_cancel", "get_public_trend_video_map", "get_public_trend_simulation", "get_public_trend_expert_points", "get_public_trend_candidates", "get_global_first_topics", "workspace_invite_create", "accept_workspace_invites", "workspace_member_list"}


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
    "shorts_job_studio_settings",
    "workspace_approval_delegations",
    "workspace_approval_events",
    "workspace_approval_policies",
    "workspace_auto_approval_rules",
    "workspace_production_approvals",
    "production_requests",
    "workspace_trend_approvals",
    "public_trend_signals",
    "public_trend_scans",
    "public_trend_signal_observations",
    "public_trend_market_relationships",
    "naver_blog_drafts",
    "publish_reports",
    "blog_editor_docs",
    "coupang_link_requests",
    "workspace_api_keys",
    "workspace_invites",
    "workspace_auto_make",
}


class SupabaseRestClient:
    def __init__(
        self,
        access_token: str,
        env: Mapping[str, str] | None = None,
        http_request=None,
    ):
        if not access_token or not access_token.strip():
            raise ValueError("A verified user access token is required")
        values = os.environ if env is None else env
        config = public_auth_config(values)
        self.base_url = config["supabase_url"].rstrip("/")
        self.publishable_key = config["publishable_key"]
        self.access_token = access_token.strip()
        self.http_request = http_request or requests.request

    def _request(self, method: str, table: str, params=None, payload=None, prefer: str | None = None):
        if table not in _ALLOWED_TABLES:
            raise ValueError("Unsupported Supabase table")
        url = f"{self.base_url}/rest/v1/{quote(table, safe='')}"
        headers = {
            "apikey": self.publishable_key,
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json",
        }
        if payload is not None:
            headers["Content-Type"] = "application/json"
            headers["Prefer"] = prefer or "return=representation"
        elif prefer:
            headers["Prefer"] = prefer
        try:
            response = self.http_request(
                method,
                url,
                params=params,
                json=payload,
                headers=headers,
                timeout=8,
            )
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
            provider_code = _postgrest_error_code(response)
            logger.warning("Supabase PostgREST request rejected status=%s operation=%s table=%s provider_code=%s", response.status_code, method.upper(), table, provider_code or "unavailable")
            raise SupabaseRestError(response.status_code, message, provider_code=provider_code, table=table, operation=method.upper())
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
        headers = {
            "apikey": self.publishable_key,
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json",
            "Prefer": "count=exact",
            "Range-Unit": "items",
            "Range": "0-0",
        }
        try:
            response = self.http_request(
                "HEAD",
                url,
                params=params,
                headers=headers,
                timeout=8,
            )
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
            provider_code = _postgrest_error_code(response)
            logger.warning("Supabase PostgREST request rejected status=%s operation=HEAD table=%s provider_code=%s", response.status_code, table, provider_code or "unavailable")
            raise SupabaseRestError(response.status_code, message, provider_code=provider_code, table=table, operation="HEAD")
        content_range = response.headers.get("Content-Range") or response.headers.get("content-range") or ""
        match = re.fullmatch(r"(?:\d+-\d+|\*)/(\d+|\*)", content_range.strip())
        if not match or match.group(1) == "*":
            raise SupabaseRestError(502, "Supabase did not return an exact row count")
        return int(match.group(1))

    def insert(self, table: str, payload: dict, params: dict | None = None, prefer: str | None = None):
        return self._request("POST", table, params=params, payload=payload, prefer=prefer)

    def delete(self, table: str, params: dict):
        return self._request("DELETE", table, params=params)

    def update(self, table: str, params: dict, payload: dict, select_params: str | None = None, prefer: str | None = None):
        query = dict(params or {})
        if select_params:
            query["select"] = select_params
        return self._request("PATCH", table, params=query or None, payload=payload, prefer=prefer)


    def rpc(self, name: str, payload: dict):
        if name not in _ALLOWED_RPCS:
            raise ValueError("Unsupported Supabase RPC")
        url = f"{self.base_url}/rest/v1/rpc/{quote(name, safe='')}"
        headers = {
            "apikey": self.publishable_key,
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        try:
            response = self.http_request(
                "POST",
                url,
                json=payload,
                headers=headers,
                timeout=8,
            )
        except requests.RequestException as exc:
            raise SupabaseRestError(502, "Supabase data service is temporarily unavailable") from exc
        if response.status_code == 204:
            return None
        if not 200 <= response.status_code < 300:
            if response.status_code in (401, 403):
                message = "Workspace access denied by Supabase RLS"
            elif response.status_code == 404:
                message = "Requested workspace operation was not found"
            elif response.status_code == 409:
                message = "Workspace operation conflicts with current membership"
            elif 400 <= response.status_code < 500:
                message = "Supabase rejected the workspace operation"
            else:
                message = "Supabase data service is temporarily unavailable"
            provider_code = _postgrest_error_code(response)
            logger.warning("Supabase PostgREST request rejected status=%s operation=RPC:%s provider_code=%s", response.status_code, name, provider_code or "unavailable")
            raise SupabaseRestError(response.status_code, message, provider_code=provider_code, table=f"rpc:{name}", operation="POST")
        try:
            return response.json()
        except ValueError:
            return None


_API_KEY_RPCS = {
    "coupang_targets_by_api_key",
    "coupang_link_report_by_api_key",
    "naver_blog_manifest_by_api_key",
    "publish_report_create_by_api_key",
    "publish_reports_by_api_key",
    "lipsync_orders_by_api_key",
    "lipsync_order_claim_by_api_key",
    "lipsync_upload_target_by_api_key",
    "lipsync_order_result_by_api_key",
    "lipsync_order_fail_by_api_key",
    "lipsync_approved_by_api_key",
    "lipsync_mark_published_by_api_key",
}


class SupabaseAnonRpcClient:
    """Publishable-key client limited to the X-Api-Key watcher RPCs.

    It never sends an Authorization header. The database resolves the hashed API
    key inside a SECURITY DEFINER function scoped to one workspace, so a leaked
    publishable key alone cannot read or write any workspace table.
    """

    def __init__(
        self,
        env: Mapping[str, str] | None = None,
        http_request=None,
    ):
        values = os.environ if env is None else env
        config = public_auth_config(values)
        self.base_url = config["supabase_url"].rstrip("/")
        self.publishable_key = config["publishable_key"]
        self.http_request = http_request or requests.request

    def rpc(self, name: str, payload: dict):
        if name not in _API_KEY_RPCS:
            raise ValueError("Unsupported Supabase API-key RPC")
        url = f"{self.base_url}/rest/v1/rpc/{quote(name, safe='')}"
        headers = {
            "apikey": self.publishable_key,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        try:
            response = self.http_request(
                "POST",
                url,
                json=payload,
                headers=headers,
                timeout=8,
            )
        except requests.RequestException as exc:
            raise SupabaseRestError(502, "Supabase data service is temporarily unavailable") from exc
        if response.status_code == 204:
            return None
        if not 200 <= response.status_code < 300:
            if response.status_code in (401, 403):
                message = "Watcher API key was rejected"
            elif response.status_code == 404:
                message = "Requested workspace operation was not found"
            elif response.status_code == 409:
                message = "Workspace operation conflicts with current state"
            elif 400 <= response.status_code < 500:
                message = "Supabase rejected the workspace operation"
            else:
                message = "Supabase data service is temporarily unavailable"
            provider_code = _postgrest_error_code(response)
            logger.warning("Supabase PostgREST request rejected status=%s operation=RPC:%s provider_code=%s", response.status_code, name, provider_code or "unavailable")
            raise SupabaseRestError(response.status_code, message, provider_code=provider_code, table=f"rpc:{name}", operation="POST")
        try:
            return response.json()
        except ValueError:
            return None

    def _forbidden(self, *_args, **_kwargs):
        raise ValueError("API-key client only reaches the Coupang watcher RPCs")

    select = _forbidden
    count = _forbidden
    insert = _forbidden
    update = _forbidden
    delete = _forbidden
