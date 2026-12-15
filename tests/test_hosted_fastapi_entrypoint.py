from pathlib import Path
import os
import subprocess
import sys
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


class HostedFastApiEntrypointTests(unittest.TestCase):
    def test_hosted_api_uses_authenticated_vercel_entrypoint_without_replacing_streamlit_app(self):
        entrypoint = (ROOT / "main.py").read_text(encoding="utf-8")
        hosted_entrypoint = (ROOT / "vercel_entrypoint.py").read_text(encoding="utf-8")
        config = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        streamlit_app = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn("from vercel_entrypoint import app", entrypoint)
        self.assertIn('os.environ["NEXUS_HOSTED_AUTH_ENABLED"] = "true"', hosted_entrypoint)
        self.assertLess(hosted_entrypoint.index('os.environ["NEXUS_HOSTED_AUTH_ENABLED"] = "true"'), hosted_entrypoint.index("from api_server import app"))
        self.assertIn("[tool.vercel]", config.lower())
        self.assertIn('entrypoint = "main:app"', config)
        self.assertIn('"fastapi>=0.115.0"', config)
        self.assertIn('"requests>=2.32.0"', config)
        self.assertIn('"PyJWT[crypto]>=2.10.1,<3.0.0"', config)
        self.assertIn('"cryptography>=44.0.0,<47.0.0"', config)
        self.assertIn('"google-auth>=2.29.0"', config)
        self.assertIn('"google-auth-oauthlib>=1.2.1"', config)
        self.assertIn('"google-api-python-client>=2.140.0"', config)
        self.assertIn("import streamlit as st", streamlit_app)
        api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        self.assertIn('@app.get("/signup")', api)
        self.assertIn('return RedirectResponse(url="/signup", status_code=307)', api)

    def test_healthcheck_uses_a_dedicated_non_sensitive_liveness_route(self):
        api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        self.assertIn('@app.get("/healthz")', api)
        self.assertIn('@app.get("/api/health")', api)
        self.assertIn('path != "/healthz" and not path.startswith("/api/")', api)
        self.assertIn('path == "/api/health" and request.method == "GET"', api)
        self.assertIn('return {"status": "ok"}', api)

    def test_youtube_oauth_callback_rejects_state_created_for_another_provider(self):
        api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        callback_start = api.index("@app.get(\"/api/hosted/youtube/callback\")")
        callback_end = api.index("\n\n@app.post(\"/api/hosted/workspaces/{workspace_id}/youtube/{connection_id}/disconnect\")", callback_start)
        callback = api[callback_start:callback_end]
        self.assertIn('state_data.get("provider") != "youtube"', callback)
        self.assertLess(callback.index('state_data.get("provider") != "youtube"'), callback.index("GoogleOAuthConfig.from_env()"))

    def test_youtube_connect_route_is_owner_admin_only_and_uses_one_time_pkce_state(self):
        api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        route_start = api.index('@app.post("/api/hosted/workspaces/{workspace_id}/youtube/connect")')
        route_end = api.index('\n\n@app.post("/api/hosted/workspaces/{workspace_id}/tiktok/connect")', route_start)
        route = api[route_start:route_end]
        self.assertIn('item.get("role") in {"owner", "admin"}', route)
        self.assertIn('user["user_id"]', route)
        self.assertIn('state, state_hash = create_oauth_state()', route)
        self.assertIn('verifier, challenge = create_pkce_pair()', route)
        self.assertIn('admin.store_oauth_state(', route)
        self.assertIn('state_hash, user["user_id"], workspace_id, config.redirect_uri', route)
        self.assertIn('return {"authorization_url": config.authorization_url(state, challenge)}', route)
        self.assertNotIn("NEXUS_GOOGLE_OAUTH_CLIENT_SECRET", route)

    def test_hosted_and_legacy_ui_routes_resolve_files_independent_of_process_cwd(self):
        with patch.dict(os.environ, {"NEXUS_HOSTED_AUTH_ENABLED": "true"}):
            import api_server

        original_cwd = Path.cwd()
        try:
            os.chdir(Path(__file__).resolve().parent)
            with patch.object(api_server, "is_hosted_auth_enabled", return_value=True):
                hosted_response = api_server.serve_home()
            with patch.object(api_server, "is_hosted_auth_enabled", return_value=False):
                legacy_response = api_server.serve_home()
            signup_response = api_server.signup_page()
        finally:
            os.chdir(original_cwd)

        app_dir = Path(api_server.__file__).resolve().parent
        self.assertEqual(Path(hosted_response.path), app_dir / "workspace.html")
        self.assertEqual(Path(legacy_response.path), app_dir / "index.html")
        self.assertEqual(Path(signup_response.path), app_dir / "signup.html")
        self.assertTrue(Path(hosted_response.path).is_file())
        self.assertTrue(Path(legacy_response.path).is_file())
        self.assertTrue(Path(signup_response.path).is_file())

    def test_standard_entrypoint_imports_and_exposes_hosted_routes(self):
        script = """
import main
paths = {route.path for route in main.app.routes}
required = {"/", "/signup", "/api/hosted/auth-config"}
assert required.issubset(paths), sorted(paths)
assert "/signup" in main.app.openapi()["paths"]
print("hosted FastAPI entrypoint import passed")
"""
        env = {**os.environ, "NEXUS_HOSTED_AUTH_ENABLED": "false"}
        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("hosted FastAPI entrypoint import passed", result.stdout)

    def test_hosted_startup_skips_local_sqlite_and_output_directory_writes(self):
        api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        startup_start = api.index('@app.on_event("startup")')
        startup_end = api.index("\nclass LoginReq", startup_start)
        startup = api[startup_start:startup_end]
        self.assertLess(startup.index("if is_hosted_auth_enabled():"), startup.index("init_app_db()"))
        self.assertIn("return", startup[startup.index("if is_hosted_auth_enabled():"):])
        output_start = api.index("# Local filesystem output is used only")
        output_end = api.index("\nRADAR_INTERVAL_SEC", output_start)
        output_setup = api[output_start:output_end]
        self.assertIn("if not is_hosted_auth_enabled():", output_setup)
        self.assertIn('app.mount("/output"', output_setup)

    def test_hosted_workers_remain_opt_in(self):
        compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        self.assertIn('NEXUS_HOSTED_WORKER_ENABLED: ${NEXUS_HOSTED_WORKER_ENABLED:-false}', compose)
        self.assertIn('NEXUS_HOSTED_UPLOAD_ENABLED: ${NEXUS_HOSTED_UPLOAD_ENABLED:-false}', compose)

    def test_hosted_runtime_skips_local_media_and_analytics_imports(self):
        api = (ROOT / "api_server.py").read_text(encoding="utf-8")
        self.assertIn("if is_hosted_auth_enabled():", api)
        hosted_start = api.index("if is_hosted_auth_enabled():")
        local_import = api.index("import video_maker, trend_radar, youtube_analytics, yt_uploader", hosted_start)
        self.assertLess(hosted_start, local_import)
        hosted_branch = api[hosted_start:local_import]
        self.assertIn("import trend_radar", hosted_branch)
        self.assertIn("trend_radar.DB_PATH", hosted_branch)
        self.assertIn('trend_radar.DB_PATH = os.getenv("NEXUS_TREND_RADAR_DB_PATH", "data/studio_data.db")', hosted_branch)
        self.assertNotIn("video_maker", hosted_branch)
        self.assertNotIn("youtube_analytics", hosted_branch)
        self.assertNotIn("yt_uploader", hosted_branch)


if __name__ == "__main__":
    unittest.main()
