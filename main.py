"""Platform-neutral ASGI entrypoint for the hosted NEXUS workspace.

The local Streamlit application remains in app.py. Python-capable hosted
runtimes should start this module; hosted authentication is mandatory here.
"""
import os

os.environ["NEXUS_HOSTED_AUTH_ENABLED"] = "true"

from api_server import app  # noqa: E402

__all__ = ["app"]
