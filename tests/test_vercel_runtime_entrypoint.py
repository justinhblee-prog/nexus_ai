from pathlib import Path
import tomllib


ROOT = Path(__file__).resolve().parents[1]


def test_root_main_uses_authenticated_vercel_entrypoint():
    main_source = (ROOT / "main.py").read_text(encoding="utf-8")
    hosted_entrypoint = (ROOT / "vercel_entrypoint.py").read_text(encoding="utf-8")

    assert "from vercel_entrypoint import app" in main_source
    assert 'os.environ["NEXUS_HOSTED_AUTH_ENABLED"] = "true"' in hosted_entrypoint
    assert hosted_entrypoint.index('os.environ["NEXUS_HOSTED_AUTH_ENABLED"] = "true"') < hosted_entrypoint.index("from api_server import app")


def test_pyproject_declares_vercel_asgi_entrypoint():
    with (ROOT / "pyproject.toml").open("rb") as project_file:
        config = tomllib.load(project_file)

    assert config["tool"]["vercel"]["entrypoint"] == "main:app"


def test_pyproject_installs_edge_tts_for_hosted_voice_preview():
    """Vercel installs from pyproject.toml, so hosted imports must be declared there."""
    with (ROOT / "pyproject.toml").open("rb") as project_file:
        config = tomllib.load(project_file)

    dependencies = [dep.split(">")[0].split("<")[0].split("=")[0].strip().lower() for dep in config["project"]["dependencies"]]
    assert "edge-tts" in dependencies
    api = (ROOT / "api_server.py").read_text(encoding="utf-8")
    assert "import edge_tts" in api


try:
    from unittest_compat import load_tests_for
except ImportError:  # imported as tests.<module> from the repository root
    from tests.unittest_compat import load_tests_for
load_tests = load_tests_for(globals())
