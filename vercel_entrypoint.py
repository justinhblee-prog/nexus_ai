"""Vercel FastAPI entrypoint for the authenticated hosted studio.

The Streamlit desktop app remains in app.py. Vercel is explicitly routed to this
ASGI entrypoint and always runs in hosted-auth mode; local operator APIs stay
disabled on the public deployment.
"""

import os

os.environ["NEXUS_HOSTED_AUTH_ENABLED"] = "true"

from api_server import app  # noqa: E402
from internal_youtube_upload import register_internal_youtube_upload  # noqa: E402

# Secret-authenticated one-shot upload trigger for the Actions dispatch
# workflow; registered here so its gate runs before hosted-auth checks.
register_internal_youtube_upload(app)
