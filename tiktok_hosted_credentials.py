"""Safe, ephemeral TikTok access-token resolution for hosted inbox delivery.

The helper refreshes on demand and never persists access tokens. Refresh-token
rotation is persisted before an access token is returned to a caller.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone


class TikTokHostedCredentialError(RuntimeError):
    pass


def _scopes(value):
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    if isinstance(value, (list, tuple, set)):
        return sorted({str(item).strip() for item in value if str(item).strip()})
    return []


def resolve_tiktok_inbox_access_token(
    admin,
    connection_id: str,
    workspace_id: str,
    oauth_config,
    *,
    decrypt_token,
    encrypt_token,
    now=None,
    http_post=None,
) -> dict:
    """Refresh a TikTok grant, persist token rotation, and return an ephemeral token.

    Existing rows may use the historical YouTube AAD context. After successful
    refresh, even an unchanged refresh token is re-encrypted with TikTok AAD.
    """
    credential = admin.get_credential(str(connection_id))
    if not isinstance(credential, dict):
        raise TikTokHostedCredentialError("TikTok credential is unavailable")
    if credential.get("workspace_id") != workspace_id:
        raise TikTokHostedCredentialError("TikTok credential workspace does not match")
    encryption_provider = credential.get("encryption_provider") or "youtube"
    if encryption_provider not in {"youtube", "tiktok"}:
        raise TikTokHostedCredentialError("TikTok credential encryption context is invalid")

    scopes = _scopes(credential.get("scopes"))
    if "video.upload" not in scopes:
        raise TikTokHostedCredentialError("TikTok video.upload authorization is required")

    try:
        refresh_token = decrypt_token(
            credential["encrypted_refresh_token_hex"],
            credential["encryption_key_version"],
            provider=encryption_provider,
        )
        kwargs = {"http_post": http_post} if http_post is not None else {}
        try:
            token_data = oauth_config.refresh_access_token(refresh_token, **kwargs)
        except Exception as refresh_error:
            try:
                admin.update_connection(
                    str(connection_id), workspace_id, {"status": "reauth_required"}
                )
            except Exception:
                pass
            raise TikTokHostedCredentialError(
                "TikTok refresh outcome is uncertain; reauthorization is required"
            ) from refresh_error
        try:
            access_token = token_data.get("access_token")
            if not isinstance(access_token, str) or not access_token.strip():
                raise ValueError("access_token_missing")
            returned_scopes = _scopes(token_data.get("scope"))
            effective_scopes = returned_scopes if returned_scopes else scopes
            rotated_refresh = token_data.get("refresh_token") or refresh_token
            encrypted = encrypt_token(rotated_refresh, provider="tiktok")
            refresh_expires_in = max(60, int(token_data.get("refresh_expires_in") or 15552000))
            current = now or datetime.now(timezone.utc)
            if current.tzinfo is None:
                current = current.replace(tzinfo=timezone.utc)
            expires_at = (current + timedelta(seconds=refresh_expires_in)).isoformat()
        except Exception as preparation_error:
            try:
                admin.update_connection(
                    str(connection_id), workspace_id, {"status": "reauth_required"}
                )
            except Exception:
                pass
            raise TikTokHostedCredentialError(
                "TikTok refreshed credentials could not be safely persisted; reauthorization is required"
            ) from preparation_error

        try:
            persisted = admin.upsert_credential(
                str(connection_id),
                workspace_id,
                encrypted["ciphertext_hex"],
                encrypted["key_version"],
                effective_scopes,
                expires_at,
                provider="tiktok",
            )
        except Exception as persistence_error:
            try:
                admin.update_connection(
                    str(connection_id), workspace_id, {"status": "reauth_required"}
                )
            except Exception:
                pass
            raise TikTokHostedCredentialError(
                "TikTok refresh-token rotation was uncertain; reauthorization is required"
            ) from persistence_error
        if persisted is False:
            try:
                admin.update_connection(
                    str(connection_id), workspace_id, {"status": "reauth_required"}
                )
            except Exception:
                pass
            raise TikTokHostedCredentialError(
                "TikTok refresh-token rotation was not persisted; reauthorization is required"
            )
        if "video.upload" not in effective_scopes:
            raise TikTokHostedCredentialError("TikTok video.upload authorization is no longer available")

        return {
            "access_token": access_token,
            "granted_scopes": effective_scopes,
            "access_token_expires_in": max(0, int(token_data.get("expires_in") or 0)),
            "credential_provider": "tiktok",
        }
    except TikTokHostedCredentialError:
        raise
    except Exception as exc:
        # Never expose provider response bodies, credentials, or tokens in errors.
        raise TikTokHostedCredentialError(
            "TikTok credential refresh or durable rotation failed"
        ) from exc
