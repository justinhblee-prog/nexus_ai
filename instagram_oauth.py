"""Server-side Instagram API with Instagram Login (Business Login) OAuth adapter.

Instagram professional (Business or Creator) accounts authorize NEXUS with the
``instagram_business_basic`` and ``instagram_business_content_publish`` scopes.
Instagram issues no refresh token: the short-lived token is exchanged for a
long-lived (about 60 day) access token, which is stored encrypted in the same
credential slot other providers use for refresh tokens and is refreshed before
it expires. Tokens, codes, and provider response bodies are never logged.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Callable, Mapping
from urllib.parse import urlencode, urlparse

import requests


INSTAGRAM_SCOPES = ("instagram_business_basic", "instagram_business_content_publish")
INSTAGRAM_PUBLISH_SCOPE = "instagram_business_content_publish"
INSTAGRAM_AUTHORIZE_URL = "https://www.instagram.com/oauth/authorize"
INSTAGRAM_TOKEN_URL = "https://api.instagram.com/oauth/access_token"
INSTAGRAM_GRAPH_HOST = "https://graph.instagram.com"
DEFAULT_GRAPH_VERSION = "v25.0"
DEFAULT_LONG_LIVED_SECONDS = 60 * 24 * 60 * 60
INSTAGRAM_CALLBACK_PATH = "/api/hosted/instagram/callback"


class InstagramOAuthError(RuntimeError):
    pass


class InstagramOAuthReauthRequired(InstagramOAuthError):
    pass


def _truthy(value: str | None) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def normalize_instagram_scopes(value) -> list[str]:
    if isinstance(value, str):
        items = value.replace(",", " ").split()
    elif isinstance(value, (list, tuple, set)):
        items = [str(item) for item in value]
    else:
        items = []
    return sorted({item.strip() for item in items if item and item.strip()})


@dataclass(frozen=True)
class InstagramOAuthConfig:
    app_id: str
    app_secret: str
    redirect_uri: str
    app_url: str
    publish_enabled: bool = False
    graph_version: str = DEFAULT_GRAPH_VERSION

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None):
        values = os.environ if env is None else env
        app_id = values.get("NEXUS_INSTAGRAM_APP_ID", "").strip()
        app_secret = values.get("NEXUS_INSTAGRAM_APP_SECRET", "").strip()
        redirect_uri = values.get("NEXUS_INSTAGRAM_OAUTH_REDIRECT_URI", "").strip()
        app_url = values.get("NEXUS_HOSTED_APP_URL", "").strip().rstrip("/")
        graph_version = values.get("NEXUS_INSTAGRAM_GRAPH_VERSION", DEFAULT_GRAPH_VERSION).strip() or DEFAULT_GRAPH_VERSION
        if not app_id or not app_secret:
            raise InstagramOAuthError("Instagram app credentials are missing")
        if not re.fullmatch(r"[0-9]{5,32}", app_id):
            raise InstagramOAuthError("Instagram app ID is invalid")
        if not redirect_uri.startswith("https://") or not app_url.startswith("https://"):
            raise InstagramOAuthError("Instagram OAuth callback and hosted app URLs must use HTTPS")
        parsed_redirect = urlparse(redirect_uri)
        if parsed_redirect.path != INSTAGRAM_CALLBACK_PATH or parsed_redirect.query or parsed_redirect.fragment:
            raise InstagramOAuthError("Instagram redirect URI must be the exact NEXUS callback endpoint")
        parsed_app = urlparse(app_url)
        if parsed_app.path or parsed_app.query or parsed_app.fragment:
            raise InstagramOAuthError("NEXUS_HOSTED_APP_URL must be an origin without a path")
        if not re.fullmatch(r"v[0-9]{1,3}\.[0-9]", graph_version):
            raise InstagramOAuthError("Instagram Graph API version is invalid")
        publish_enabled = _truthy(values.get("NEXUS_INSTAGRAM_PUBLISH_ENABLED", "false"))
        return cls(app_id, app_secret, redirect_uri, app_url, publish_enabled, graph_version)

    @property
    def graph_base(self) -> str:
        return f"{INSTAGRAM_GRAPH_HOST}/{self.graph_version}"

    def authorization_url(self, state: str) -> str:
        params = {
            "client_id": self.app_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": ",".join(INSTAGRAM_SCOPES),
            "state": state,
            "enable_fb_login": "0",
            "force_authentication": "1",
        }
        return INSTAGRAM_AUTHORIZE_URL + "?" + urlencode(params)

    @staticmethod
    def _json(response, action: str) -> dict:
        try:
            payload = response.json()
        except ValueError as exc:
            raise InstagramOAuthError(f"Instagram returned an invalid {action} response") from exc
        if not isinstance(payload, dict):
            raise InstagramOAuthError(f"Instagram returned an invalid {action} response")
        return payload

    @staticmethod
    def _is_auth_error(payload: dict) -> bool:
        error = payload.get("error")
        if isinstance(error, dict):
            # 190 = invalid/expired OAuth token, OAuthException = revoked grant.
            return error.get("code") == 190 or error.get("type") == "OAuthException"
        return payload.get("error_type") == "OAuthException"

    def exchange_code(self, code: str, http_post: Callable = requests.post) -> dict:
        """Exchange an authorization code for a short-lived token and app-scoped user ID."""
        if not isinstance(code, str) or not code.strip():
            raise InstagramOAuthError("Instagram authorization code is missing")
        try:
            response = http_post(
                INSTAGRAM_TOKEN_URL,
                data={
                    "client_id": self.app_id,
                    "client_secret": self.app_secret,
                    "grant_type": "authorization_code",
                    "redirect_uri": self.redirect_uri,
                    "code": code.strip(),
                },
                timeout=10,
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            raise InstagramOAuthError("Instagram token service is temporarily unavailable") from exc
        payload = self._json(response, "token")
        # The endpoint has returned both a flat object and a {"data": [...]} envelope.
        data = payload.get("data")
        if isinstance(data, list) and data and isinstance(data[0], dict):
            payload = {**data[0]}
        if response.status_code != 200 or payload.get("error") or payload.get("error_type"):
            if self._is_auth_error(payload) or response.status_code == 400:
                raise InstagramOAuthReauthRequired("Instagram authorization code is expired or already used")
            raise InstagramOAuthError("Instagram rejected the OAuth authorization code")
        if not payload.get("access_token") or not payload.get("user_id"):
            raise InstagramOAuthError("Instagram token response is missing required credentials")
        return {
            "access_token": str(payload["access_token"]),
            "user_id": str(payload["user_id"]),
            "scopes": normalize_instagram_scopes(payload.get("permissions")),
        }

    def _long_lived(self, endpoint: str, params: dict, action: str, http_get: Callable) -> dict:
        try:
            response = http_get(
                f"{INSTAGRAM_GRAPH_HOST}/{endpoint}",
                params=params,
                timeout=10,
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            raise InstagramOAuthError(f"Instagram {action} service is temporarily unavailable") from exc
        payload = self._json(response, action)
        if response.status_code != 200 or payload.get("error"):
            if self._is_auth_error(payload):
                raise InstagramOAuthReauthRequired(f"Instagram {action} requires reauthorization")
            raise InstagramOAuthError(f"Instagram rejected the {action} request")
        token = payload.get("access_token")
        if not isinstance(token, str) or not token.strip():
            raise InstagramOAuthError(f"Instagram {action} did not return an access token")
        try:
            expires_in = int(payload.get("expires_in") or DEFAULT_LONG_LIVED_SECONDS)
        except (TypeError, ValueError):
            expires_in = DEFAULT_LONG_LIVED_SECONDS
        return {"access_token": token.strip(), "expires_in": max(60, expires_in)}

    def exchange_long_lived_token(self, short_lived_token: str, http_get: Callable = requests.get) -> dict:
        return self._long_lived(
            "access_token",
            {
                "grant_type": "ig_exchange_token",
                "client_secret": self.app_secret,
                "access_token": short_lived_token,
            },
            "long-lived token exchange",
            http_get,
        )

    def refresh_long_lived_token(self, long_lived_token: str, http_get: Callable = requests.get) -> dict:
        """Refresh a long-lived token that is at least 24 hours old and not expired."""
        return self._long_lived(
            "refresh_access_token",
            {"grant_type": "ig_refresh_token", "access_token": long_lived_token},
            "token refresh",
            http_get,
        )

    def fetch_account(self, access_token: str, http_get: Callable = requests.get) -> dict:
        """Return the professional account ID used by the content publishing endpoints."""
        try:
            response = http_get(
                f"{self.graph_base}/me",
                params={"fields": "user_id,username,account_type", "access_token": access_token},
                timeout=10,
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            raise InstagramOAuthError("Instagram profile service is temporarily unavailable") from exc
        payload = self._json(response, "profile")
        if response.status_code != 200 or payload.get("error"):
            if self._is_auth_error(payload):
                raise InstagramOAuthReauthRequired("Instagram profile requires reauthorization")
            raise InstagramOAuthError("Instagram account identity could not be verified")
        account_id = str(payload.get("user_id") or "").strip()
        if not re.fullmatch(r"[0-9]{1,32}", account_id):
            raise InstagramOAuthError("Instagram professional account ID is missing")
        account_type = str(payload.get("account_type") or "").upper()
        if account_type and account_type not in {"BUSINESS", "MEDIA_CREATOR", "CREATOR"}:
            raise InstagramOAuthError("Instagram publishing requires a professional (Business or Creator) account")
        username = str(payload.get("username") or "").strip()[:80]
        return {
            "account_id": account_id,
            "username": username,
            "display_name": ("@" + username) if username else "Instagram account",
            "account_type": account_type or None,
        }
