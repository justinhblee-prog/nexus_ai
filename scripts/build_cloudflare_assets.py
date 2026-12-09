"""Build a minimal static asset bundle for the Cloudflare Workers frontend.

Only the hosted workspace shell, account page, and first-party frontend modules
are copied. The legacy local-operator dashboard and Python/media runtime are
intentionally excluded from the public static asset bundle.
"""
from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "dist" / "cloudflare"
REQUIRED_FILES = ("workspace.html", "signup.html")
FRONTEND_DIR = ROOT / "frontend"


def build() -> None:
    missing = [name for name in REQUIRED_FILES if not (ROOT / name).is_file()]
    if missing:
        raise SystemExit(f"Cloudflare asset build missing required files: {', '.join(missing)}")
    if not FRONTEND_DIR.is_dir():
        raise SystemExit("Cloudflare asset build requires the frontend/ directory.")

    dist_root = OUTPUT.parent
    if dist_root.exists() and dist_root.is_symlink():
        raise SystemExit("Refusing to replace a symlinked dist directory.")
    if OUTPUT.exists():
        if OUTPUT.is_symlink():
            raise SystemExit("Refusing to replace a symlinked Cloudflare output directory.")
        shutil.rmtree(OUTPUT)
    OUTPUT.mkdir(parents=True, exist_ok=True)

    for name in REQUIRED_FILES:
        shutil.copy2(ROOT / name, OUTPUT / name)
    # Workers Static Assets serves index.html directly at the root path. This
    # keeps the normal static-asset path out of the Worker invocation quota.
    shutil.copy2(ROOT / "workspace.html", OUTPUT / "index.html")
    shutil.copytree(FRONTEND_DIR, OUTPUT / "frontend", dirs_exist_ok=True)
    (OUTPUT / "_headers").write_text(
        "/\n"
        "  Cache-Control: no-store\n"
        "/*.html\n"
        "  Cache-Control: no-store\n"
        "/*\n"
        "  X-Content-Type-Options: nosniff\n"
        "  X-Frame-Options: DENY\n"
        "  Referrer-Policy: strict-origin-when-cross-origin\n",
        encoding="utf-8",
    )

    expected = [OUTPUT / name for name in (*REQUIRED_FILES, "index.html", "_headers")]
    if not all(path.is_file() for path in expected):
        raise SystemExit("Cloudflare asset build did not produce the required HTML entrypoints.")
    if not (OUTPUT / "frontend" / "global-intelligence.js").is_file():
        raise SystemExit("Cloudflare asset build omitted Global Intelligence JavaScript.")
    headers_text = (OUTPUT / "_headers").read_text(encoding="utf-8")
    if (
        "\\n" in headers_text
        or not headers_text.startswith("/\\n  Cache-Control: no-store\\n")
        or "/*.html\\n  Cache-Control: no-store\\n" not in headers_text
    ):
        raise SystemExit("Cloudflare _headers file must contain newline-delimited no-store HTML rules.")
    print(f"Cloudflare static assets ready: {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    build()
