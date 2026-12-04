# Python development and verification

The hosted Python quality gate uses Python 3.12, matching the repository's
declared runtime floor. Do not install the local GPU/TTS requirements into a
different interpreter or replace the CUDA-matched PyTorch packages used by the
local Qwen3-TTS environment.

The formatter is configured with a 300-character line ceiling with magic-trailing-comma wrapping disabled because several
existing source-contract tests assert long expressions directly. New code should
still prefer concise lines and focused functions.

## Development tools

Install the isolated development tool set with:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python -m pip check
```

`requirements-dev.txt` includes the runtime requirements and adds Ruff,
pytest, and pytest-cov. It is intended for development/CI, not as a replacement
for the dedicated CUDA/TTS environment.

## Verification

Run from the repository root:

```powershell
ruff check --fix .
ruff format .
ruff check .
ruff format --check .
python -m compileall -q .
$env:PYTHONPATH = (Get-Location).Path
pytest -v --cov=api_server --cov=app --cov=hosted_intelligence --cov=supabase_rest --cov-report=term-missing --cov-report=xml
```

The CI workflow runs the non-mutating lint/format checks, Python compilation,
dependency consistency check, and test/coverage command. Pytest coverage is
reported as an artifact; the initial complete pytest run measured 71% across
the configured modules. Formatting changes
are applied by a branch-scoped workflow and committed back to this PR branch;
CI then checks the committed result. FastAPI entrypoint tests also exercise the
ASGI lifespan context and assert that hosted startup exits before local database
initialization, reconciliation, or local worker startup.

## Scope and safety

- Keep application code, tests, and workflows in the repository's existing
  layout; do not create a parallel `app/` package just to satisfy a template.
- Keep type hints and explicit error handling in new or changed functions.
- Add tests for normal behavior and relevant error/edge cases.
- Preserve the CUDA-specific local TTS dependency lock; do not blindly install
  generic requirements over the isolated GPU environment.
- Never place credentials, tokens, or private keys in source, tests, or logs.
- Treat remote CI and local GPU/device E2E as separate verification claims.
