"""Google Web OAuth helpers for YouTube channel linking."""
from __future__ import annotations

import base64
import hashlib
import os
import secrets
from dataclasses import dataclass
from typing import Callable, Mapping
from urllib.parse import parse_qs, urlencode, urlparse

import requests


YOUTUBE_SCOPES = (
    "openid",
    "email",
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
)


class GoogleOAuthError(RuntimeError):
    pass


class GoogleOAuthReauthRequired(GoogleOAuthError):
    pass


@dataclass(frozen=True)
class GoogleOAuthConfig:
    client_id: str
    client_secret: str
    redirect_uri: str
    app_url: str

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None):
        values = os.environ if env is None else env
        client_id = values.get("NEXUS_GOOGLE_OAUTH_CLIENT_ID", "").strip()
        client_secret = values.get("NEXUS_GOOGLE_OAUTH_CLIENT_SECRET", "").strip()
        redirect_uri = values.get("NEXUS_GOOGLE_OAUTH_REDIRECT_URI", "").strip()
        app_url = values.get("NEXUS_HOSTED_APP_URL", "").strip().rstrip("/")
        if not client_id or not client_secret:
            raise GoogleOAuthError("Google Web OAuth client configuration is missing")
        if not redirect_uri.startswith("https://") or not app_url.startswith("https://"):
            raise GoogleOAuthError("Google OAuth callback and hosted app URLs must use HTTPS")
        parsed_redirect = urlparse(redirect_uri)
        parsed_app = urlparse(app_url)
        try:
            # Access .port as well: urllib raises for malformed ports even when
            # the hostname itself looks valid.
            _ = parsed_redirect.port, parsed_app.port
        except ValueError as exc:
            raise GoogleOAuthError("Google OAuth URLs contain an invalid port") from exc
        if (
            parsed_redirect.scheme != "https"
            or not parsed_redirect.hostname
            or parsed_redirect.username is not None
            or parsed_redirect.password is not None
            or parsed_redirect.path != "/api/hosted/youtube/callback"
            or parsed_redirect.query
            or parsed_redirect.fragment
        ):
            raise GoogleOAuthError("Google OAuth redirect URI must be a valid HTTPS NEXUS callback endpoint")
        if (
            parsed_app.scheme != "https"
            or not parsed_app.hostname
            or parsed_app.username is not None
            or parsed_app.password is not None
            or parsed_app.path
            or parsed_app.query
            or parsed_app.fragment
        ):
            raise GoogleOAuthError("NEXUS_HOSTED_APP_URL must be a valid HTTPS origin without a path")
        return cls(client_id, client_secret, redirect_uri, app_url)

    def authorization_url(self, state: str, code_challenge: str) -> str:
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": " ".join(YOUTUBE_SCOPES),
            "access_type": "offline",
            "prompt": "consent",
            "include_granted_scopes": "true",
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)

    def exchange_code(self, code: str, code_verifier: str, http_post: Callable = requests.post) -> dict:
        try:
            response = http_post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "code": code,
                    "code_verifier": code_verifier,
                    "redirect_uri": self.redirect_uri,
                    "grant_type": "authorization_code",
                },
                timeout=10,
            )
        except requests.RequestException as exc:
            raise GoogleOAuthError("Google token service is temporarily unavailable") from exc
        if response.status_code != 200:
            raise GoogleOAuthError("Google rejected the OAuth authorization code")
        try:
            payload = response.json()
        except ValueError as exc:
            raise GoogleOAuthError("Google returned an invalid token response") from exc
        if not isinstance(payload, dict) or not isinstance(payload.get("access_token"), str) or not payload["access_token"].strip():
            raise GoogleOAuthError("Google returned an invalid token response")
        return payload

    def fetch_account(self, access_token: str, http_get: Callable = requests.get) -> dict:
        try:
            response = http_get(
                "https://openidconnect.googleapis.com/v1/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=10,
            )
        except requests.RequestException as exc:
            raise GoogleOAuthError("Google account identity service is temporarily unavailable") from exc
        if response.status_code != 200:
            raise GoogleOAuthError("Google account identity could not be verified")
        try:
            account = response.json()
        except ValueError as exc:
            raise GoogleOAuthError("Google returned an invalid account response") from exc
        if not isinstance(account, dict) or not isinstance(account.get("sub"), str) or not account["sub"].strip():
            raise GoogleOAuthError("Google returned an invalid account identity")
        email = account.get("email", "")
        name = account.get("name", "")
        if not isinstance(email, str) or not isinstance(name, str):
            raise GoogleOAuthError("Google returned invalid account profile fields")
        return {"account_id": account["sub"], "email": email, "name": name}

    def fetch_channels(self, access_token: str, http_get: Callable = requests.get) -> list[dict]:
        try:
            response = http_get(
                "https://youtube.googleapis.com/youtube/v3/channels",
                params={"part": "id,snippet", "mine": "true", "maxResults": "50"},
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=10,
            )
        except requests.RequestException as exc:
            raise GoogleOAuthError("YouTube channel service is temporarily unavailable") from exc
        if response.status_code != 200:
            raise GoogleOAuthError("YouTube channel identity could not be verified")
        try:
            payload = response.json()
        except ValueError as exc:
            raise GoogleOAuthError("YouTube returned an invalid channel response") from exc
        if not isinstance(payload, dict) or not isinstance(payload.get("items", []), list):
            raise GoogleOAuthError("YouTube returned an invalid channel inventory")
        channels = []
        for item in payload.get("items", []):
            if not isinstance(item, dict):
                continue
            channel_id = item.get("id")
            snippet = item.get("snippet")
            title = snippet.get("title") if isinstance(snippet, dict) else None
            if isinstance(channel_id, str) and channel_id.strip() and isinstance(title, str) and title.strip():
                channels.append({"channel_id": channel_id, "title": title})
        if not channels:
            raise GoogleOAuthError("No YouTube channel is available for this Google account")
        return channels

    def refresh_access_token(self, refresh_token: str, http_post: Callable = requests.post) -> str:
        try:
            response = http_post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                },
                timeout=10,
            )
        except requests.RequestException as exc:
            raise GoogleOAuthError("Google token refresh service is temporarily unavailable") from exc
        try:
            payload = response.json()
        except ValueError as exc:
            raise GoogleOAuthError("Google returned an invalid refreshed token response") from exc
        if not isinstance(payload, dict):
            raise GoogleOAuthError("Google returned an invalid refreshed token response")
        if response.status_code != 200:
            if payload.get("error") == "invalid_grant":
                raise GoogleOAuthReauthRequired("Google refresh token must be reauthorized")
            raise GoogleOAuthError("Google rejected the stored refresh token")
        access_token = payload.get("access_token")
        if not isinstance(access_token, str) or not access_token.strip():
            raise GoogleOAuthError("Google did not return a valid refreshed access token")
        return access_token

    def upload_private_video(
        self,
        access_token: str,
        content: bytes,
        title: str,
        description: str,
        expected_channel_id: str,
        http_post: Callable = requests.post,
        http_put: Callable = requests.put,
    ) -> dict:
        # The job is bound to a workspace channel selected from Google's verified
        # channel inventory. Multiple Brand/managed channels are safe when the exact
        # selected provider ID is present exactly once; never infer or substitute one.
        channels = self.fetch_channels(access_token)
        matches = [
            channel for channel in channels
            if channel.get("channel_id") == expected_channel_id
        ]
        if not expected_channel_id or len(matches) != 1:
            raise GoogleOAuthError("The selected YouTube channel is not uniquely available to this Google account")
        metadata = {
            "snippet": {
                "title": (title or "NEXUS Shorts")[:100],
                "description": ((description or "")[:4500] + "\n\n#Shorts")[:5000],
                "categoryId": "22",
                "tags": ["Shorts", "NEXUSStudioPro"],
            },
            "status": {
                "privacyStatus": "private",
                "selfDeclaredMadeForKids": False,
            },
        }
        init_url = "https://www.googleapis.com/upload/youtube/v3/videos"
        try:
            init_response = http_post(
                init_url,
                params={"uploadType": "resumable", "part": "snippet,status"},
                json=metadata,
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json; charset=UTF-8",
                    "X-Upload-Content-Length": str(len(content)),
                    "X-Upload-Content-Type": "video/mp4",
                },
                timeout=15,
            )
        except requests.RequestException as exc:
            raise GoogleOAuthError("YouTube upload session could not be created") from exc
        if init_response.status_code not in (200, 201):
            raise GoogleOAuthError("YouTube rejected the private upload request")
        upload_url = init_response.headers.get("Location")
        try:
            parsed_upload_url = urlparse(upload_url or "")
            upload_port = parsed_upload_url.port
        except ValueError:
            parsed_upload_url = None
            upload_port = None
        if (
            parsed_upload_url is None
            or parsed_upload_url.scheme != "https"
            or parsed_upload_url.hostname != "www.googleapis.com"
            or parsed_upload_url.username is not None
            or parsed_upload_url.password is not None
            or upload_port not in (None, 443)
            or parsed_upload_url.path != "/upload/youtube/v3/videos"
            or parsed_upload_url.fragment
        ):
            raise GoogleOAuthError("YouTube did not return a trusted resumable upload URL")
        try:
            upload_query = parse_qs(parsed_upload_url.query, strict_parsing=True)
        except ValueError as exc:
            raise GoogleOAuthError("YouTube returned an invalid resumable upload URL") from exc
        upload_ids = upload_query.get("upload_id", [])
        if set(upload_query) != {"upload_id"} or len(upload_ids) != 1 or not upload_ids[0]:
            raise GoogleOAuthError("YouTube returned an invalid resumable upload session identifier")
        try:
            upload_response = http_put(
                upload_url,
                data=content,
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "video/mp4",
                    "Content-Length": str(len(content)),
                },
                timeout=120,
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            raise GoogleOAuthError("YouTube media transfer failed") from exc
        if upload_response.status_code not in (200, 201):
            raise GoogleOAuthError("YouTube did not complete the private upload")
        try:
            uploaded = upload_response.json()
        except ValueError as exc:
            raise GoogleOAuthError("YouTube returned an invalid upload response") from exc
        if not isinstance(uploaded, dict):
            raise GoogleOAuthError("YouTube returned an invalid upload response")
        snippet = uploaded.get("snippet")
        status = uploaded.get("status")
        video_id = uploaded.get("id")
        channel_id = snippet.get("channelId") if isinstance(snippet, dict) else None
        privacy_status = status.get("privacyStatus") if isinstance(status, dict) else None
        if not video_id or channel_id != expected_channel_id or privacy_status != "private":
            raise GoogleOAuthError("YouTube upload channel or private visibility verification failed")
        return {
            "video_id": video_id,
            "channel_id": channel_id,
            "privacy_status": privacy_status,
        }

    def revoke_refresh_token(self, refresh_token: str, http_post: Callable = requests.post):
        try:
            response = http_post(
                "https://oauth2.googleapis.com/revoke",
                params={"token": refresh_token},
                timeout=10,
            )
        except requests.RequestException as exc:
            raise GoogleOAuthError("Google token revocation service is temporarily unavailable") from exc
        if response.status_code != 200:
            # Google's revocation endpoint documents 400 as an error response.
            # It does not distinguish an already-revoked token from malformed or
            # otherwise invalid input, so never treat it as proof of revocation.
            raise GoogleOAuthError("Google did not confirm token revocation")


def create_pkce_pair():
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return verifier, challenge


def create_oauth_state():
    state = secrets.token_urlsafe(32)
    state_hash = hashlib.sha256(state.encode("utf-8")).hexdigest()
    return state, state_hash
