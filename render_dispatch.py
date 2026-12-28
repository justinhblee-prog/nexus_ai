"""Ask GitHub Actions to start the Shorts render worker right after a job is queued.

The scheduled drain (cron) is delayed by GitHub for hours. When a repository-scoped
token is configured, a queued job triggers one bounded workflow_dispatch instead.
No token configured, or any failure, is a silent no-op: the scheduled drain remains
the fallback and nothing about the request changes.
"""
import json
import logging
import os
import re
import urllib.request

logger = logging.getLogger(__name__)

_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_WORKFLOW_FILE = "nexus-shorts-render-worker.yml"


def request_render_worker(workspace_id, opener=urllib.request.urlopen, environ=None):
    """Return "requested", "unconfigured" or "failed". Never raises."""
    env = os.environ if environ is None else environ
    token = str(env.get("NEXUS_RENDER_DISPATCH_TOKEN") or "").strip()
    if not token:
        return "unconfigured"
    repo = str(env.get("NEXUS_RENDER_DISPATCH_REPO") or "justinhblee-prog/nexus_ai").strip()
    ref = str(env.get("NEXUS_RENDER_DISPATCH_REF") or "main").strip()
    if not _REPO_RE.match(repo) or not re.match(r"^[A-Za-z0-9_./-]+$", ref):
        return "failed"
    if not re.match(r"^wsp_[A-Za-z0-9_-]+$", str(workspace_id or "")):
        return "failed"
    url = f"https://api.github.com/repos/{repo}/actions/workflows/{_WORKFLOW_FILE}/dispatches"
    body = json.dumps({
        "ref": ref,
        "inputs": {"confirm_live_write": "true", "workspace_id": str(workspace_id), "max_jobs": "4"},
    }).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "nexus-render-dispatch",
        },
    )
    try:
        with opener(request, timeout=5) as response:
            status = getattr(response, "status", 204)
        return "requested" if int(status) in (200, 201, 202, 204) else "failed"
    except Exception:
        logger.warning("render_worker_dispatch_failed", exc_info=True)
        return "failed"
