"""Credential-free delivery preflight plans for platforms without live adapters.

This module describes official API request stages but never performs network I/O,
reads credentials, uploads media, or publishes. It is a contract/preflight layer only.
"""
import ipaddress
from urllib.parse import urlparse


PLANS = {
    "Instagram Reels": {
        "provider": "Meta Graph API",
        "required_permissions": ["instagram_content_publish", "pages_show_list"],
        "stages": ["create_reel_container", "poll_container_status", "publish_container"],
        "publish_endpoint_template": "/{ig_user_id}/media_publish",
        "requires_public_https_video_url": True,
    },
    "Facebook Reels": {
        "provider": "Meta Graph API",
        "required_permissions": ["pages_show_list", "pages_read_engagement", "pages_manage_posts"],
        "stages": ["start_video_reels_upload", "transfer_video_bytes", "finish_video_reels_upload"],
        "publish_endpoint_template": "/{page_id}/video_reels",
        "requires_public_https_video_url": False,
    },
    "LinkedIn": {
        "provider": "LinkedIn REST API",
        "required_permissions": ["w_member_social_or_w_organization_social"],
        "stages": ["initialize_video_upload", "transfer_video_bytes", "finalize_video_upload", "create_post"],
        "publish_endpoint_template": "/rest/posts",
        "requires_public_https_video_url": False,
    },
}


def _https_url(value):
    try:
        parsed = urlparse(value or "")
        host = parsed.hostname
        if parsed.scheme != "https" or not host or parsed.username or parsed.password:
            return False
        normalized_host = host.rstrip(".").lower()
        if normalized_host == "localhost" or normalized_host.endswith((".localhost", ".local", ".internal")):
            return False
        try:
            address = ipaddress.ip_address(normalized_host)
        except ValueError:
            # DNS resolution is intentionally not performed by this pure preflight.
            # Public reachability remains an account-level E2E check.
            return "." in normalized_host and not normalized_host.endswith(".test")
        return address.is_global
    except (TypeError, ValueError):
        return False


def evaluate_delivery_readiness(plan, *, granted_permissions=(),
                                  destination_verified=False,
                                  owner_approved=False,
                                  approval_reference=None):
    """Evaluate evidence completeness without reading tokens or authorizing delivery.

    This is deliberately a readiness checklist, not an executable authorization
    decision. Provider-side permission and destination checks still require E2E.
    """
    if not isinstance(plan, dict) or plan.get("platform") not in PLANS:
        raise ValueError("valid_delivery_preflight_plan_required")
    if not isinstance(granted_permissions, (list, tuple, set)) or not all(
        isinstance(item, str) and item.strip() for item in granted_permissions
    ):
        raise ValueError("granted_permissions_must_be_nonempty_strings")
    if approval_reference is not None and (
        not isinstance(approval_reference, str) or not approval_reference.strip()
    ):
        raise ValueError("approval_reference_must_be_nonempty")
    required = set(plan.get("required_permissions") or [])
    granted = set(granted_permissions)
    missing = sorted(required - granted)
    blockers = []
    if missing:
        blockers.append("required_permissions_not_confirmed")
    if destination_verified is not True:
        blockers.append("destination_ownership_not_verified")
    if owner_approved is not True:
        blockers.append("explicit_owner_approval_missing")
    if not approval_reference:
        blockers.append("approval_reference_missing")
    return {
        "platform": plan["platform"],
        "required_permissions": sorted(required),
        "confirmed_permissions": sorted(required & granted),
        "missing_permissions": missing,
        "destination_verified": destination_verified is True,
        "owner_approved": owner_approved is True,
        "approval_reference_present": bool(approval_reference),
        "readiness_checks_passed": not blockers,
        "blockers": blockers,
        "provider_e2e_required": True,
        "network_request_performed": False,
        "upload_authorized": False,
        "publish_authorized": False,
        "status": "evidence_checklist_only_not_provider_authorization",
    }


def build_delivery_preflight(platform, *, title, caption, media_path,
                             destination_id, api_version=None,
                             media_url=None, human_approved=False):
    """Return a non-executable plan; human_approved never authorizes this helper to publish."""
    if platform not in PLANS:
        raise ValueError(f"unsupported_delivery_platform:{platform}")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title_required")
    if not isinstance(caption, str) or not caption.strip():
        raise ValueError("caption_required")
    if not isinstance(media_path, str) or not media_path.strip():
        raise ValueError("media_path_required")
    if not isinstance(destination_id, str) or not destination_id.strip():
        raise ValueError("destination_id_required")

    plan = PLANS[platform]
    if platform in ("Instagram Reels", "Facebook Reels", "LinkedIn") and not api_version:
        raise ValueError("api_version_required")
    if platform == "Instagram Reels" and not _https_url(media_url):
        raise ValueError("instagram_requires_public_https_video_url")
    if platform == "LinkedIn" and not (
        destination_id.startswith("urn:li:person:")
        or destination_id.startswith("urn:li:organization:")
    ):
        raise ValueError("linkedin_author_must_be_member_or_organization_urn")

    return {
        "platform": platform,
        "provider": plan["provider"],
        "api_version": api_version,
        "destination_id": destination_id,
        "stages": list(plan["stages"]),
        "required_permissions": list(plan["required_permissions"]),
        "publish_endpoint_template": plan["publish_endpoint_template"],
        "media_path": media_path,
        "media_url": media_url if plan["requires_public_https_video_url"] else None,
        "title": title.strip(),
        "caption": caption.strip(),
        "requires_public_https_video_url": plan["requires_public_https_video_url"],
        "human_approval_received": bool(human_approved),
        "network_request_performed": False,
        "upload_authorized": False,
        "publish_authorized": False,
        "status": "preflight_only_credentials_and_provider_e2e_required",
    }
