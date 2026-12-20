"""Resolve an ephemeral Instagram access token for hosted Reels publishing.

Instagram issues a long-lived (~60 day) access token instead of a refresh
token. The encrypted token lives in the provider-bound credential slot. When it
is older than the refresh window it is refreshed and the rotated token is
persisted before use; a failed refresh of a still-valid token is non-fatal.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from instagram_oauth import INSTAGRAM_PUBLISH_SCOPE, InstagramOAuthReauthRequired, normalize_instagram_scopes


# Refresh once fewer than 50 of the ~60 days remain (token is then >24h old).
REFRESH_WHEN_REMAINING = timedelta(days=50)
EXPIRY_SAFETY_MARGIN = timedelta(minutes=10)


class InstagramHostedCredentialError(RuntimeError):
    pass


def _parse_time(value):
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    return None


def _mark_reauth(admin, connection_id, workspace_id):
    try:
        admin.update_connection(str(connection_id), workspace_id, {"status": "reauth_required"})
    except Exception:
        pass


def resolve_instagram_access_token(
    admin,
    connection_id: str,
    workspace_id: str,
    oauth_config,
    *,
    decrypt_token,
    encrypt_token,
    now=None,
    http_get=None,
) -> dict:
    credential = admin.get_credential(str(connection_id))
    if not isinstance(credential, dict):
        raise InstagramHostedCredentialError("Instagram credential is unavailable")
    if credential.get("workspace_id") != workspace_id:
        raise InstagramHostedCredentialError("Instagram credential workspace does not match")
    if (credential.get("encryption_provider") or "") != "instagram":
        raise InstagramHostedCredentialError("Instagram credential encryption context is invalid")
    scopes = normalize_instagram_scopes(credential.get("scopes"))
    if INSTAGRAM_PUBLISH_SCOPE not in scopes:
        raise InstagramHostedCredentialError("Instagram content publish permission is required")

    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    expires_at = _parse_time(credential.get("token_expires_at"))
    if expires_at is None or expires_at <= current + EXPIRY_SAFETY_MARGIN:
        _mark_reauth(admin, connection_id, workspace_id)
        raise InstagramHostedCredentialError("Instagram access token expired; reauthorization is required")

    try:
        access_token = decrypt_token(
            credential["encrypted_refresh_token_hex"],
            credential["encryption_key_version"],
            provider="instagram",
        )
    except Exception as exc:
        raise InstagramHostedCredentialError("Instagram credential could not be decrypted") from exc

    if expires_at - current < REFRESH_WHEN_REMAINING:
        kwargs = {"http_get": http_get} if http_get is not None else {}
        try:
            refreshed = oauth_config.refresh_long_lived_token(access_token, **kwargs)
        except InstagramOAuthReauthRequired as exc:
            _mark_reauth(admin, connection_id, workspace_id)
            raise InstagramHostedCredentialError("Instagram grant was revoked; reauthorization is required") from exc
        except Exception:
            refreshed = None  # The current token is still valid; try again next time.
        if refreshed:
            new_expiry = (current + timedelta(seconds=int(refreshed["expires_in"]))).isoformat()
            try:
                encrypted = encrypt_token(refreshed["access_token"], provider="instagram")
                persisted = admin.upsert_credential(
                    str(connection_id), workspace_id,
                    encrypted["ciphertext_hex"], encrypted["key_version"],
                    scopes, new_expiry, provider="instagram",
                )
            except Exception:
                persisted = False
            if persisted is not False:
                access_token = refreshed["access_token"]
                expires_at = _parse_time(new_expiry)
            # If persistence failed, keep using the stored (still valid) token so
            # the database never points at a token we did not record.

    return {
        "access_token": access_token,
        "granted_scopes": scopes,
        "token_expires_at": expires_at.isoformat() if expires_at else None,
        "credential_provider": "instagram",
    }
