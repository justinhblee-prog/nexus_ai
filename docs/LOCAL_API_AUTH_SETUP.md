# Local access policy and first-run setup

## Recommended Windows first run

Use the authenticated setup script before starting the local runtime:

\`\`\`powershell
Copy-Item .env.example .env
pwsh -File .\scripts\setup-local-nexus.ps1
pwsh -File .\scripts/setup-local-nexus.ps1 -Start
pwsh -File .\scripts/verify-local-nexus.ps1
\`\`\`

The checked-in \`.env.example\` intentionally leaves \`NEXUS_API_PASSWORD\` and \`NEXUS_SESSION_SECRET\` blank and sets \`NEXUS_AUTH_ENABLED=true\`. The setup script:

- Prompts for an operator password with PowerShell \`SecureString\`; it requires at least 12 characters from the supported character set and rejects common placeholder values.
- Generates an independent session secret with Python's \`secrets.token_urlsafe(48)\` if the setting is missing, too short, blank or a recognized placeholder.
- Replaces the existing key in \`.env\` instead of appending duplicate settings, and never prints password or session-secret values.
- Keeps the service ports bound to loopback by default: FastAPI \`28503\`, Streamlit \`28502\`. Override only when those local ports are already occupied.

Do not start the authenticated template before running setup: blank credentials are intentionally not usable. The setup command validates Docker Compose configuration and does not remove existing containers, volumes, databases, generated videos or OAuth tokens.

## Manual Compose fallback

If \`NEXUS_AUTH_ENABLED\` is omitted entirely and Compose is started manually, the Compose fallback is passwordless (\`false\`). This is only acceptable for isolated loopback development: ports must remain bound to \`127.0.0.1\`, and the service must not be exposed to a LAN or public network. The recommended setup above always enables the operator login.

## Authenticated request behavior

When authentication is enabled, FastAPI requires a signed 12-hour HttpOnly/SameSite=Strict session cookie for protected API and \`/output/*\` media. Streamlit uses the same operator password in a separate server-side session. Invalid or missing credentials fail closed before protected operations or data initialization.

Keep \`NEXUS_COOKIE_SECURE=false\` for localhost HTTP. Set it to \`true\` only when serving the app behind HTTPS. Do not expose operator passwords, session secrets, OAuth tokens, Supabase admin keys or encryption keys in chat, logs, screenshots or committed files.

## Verification and recovery

\`\`\`powershell
pwsh -File .\scripts/verify-local-nexus.ps1
\`\`\`

The verification script checks Docker Engine, configured auth status, unauthenticated API/media rejection, Streamlit health, Python tests, real MP4 render integration and read-only feed connectivity. Provider OAuth, YouTube private upload and sustained 30-output/day throughput are separate acceptance checks; this script does not perform public uploads.

# Local access policy

NEXUS STUDIO PRO is passwordless by default for a local-only deployment. FastAPI and Streamlit open directly without an operator login.

## Default local mode

- `NEXUS_AUTH_ENABLED=false` is the default when the variable is omitted.
- Docker Compose binds the service ports to `127.0.0.1` only: FastAPI `28503`, Streamlit `28502`.
- Do not expose these ports to a LAN or public network.
- Existing `.env` password and session-secret values are preserved; they are ignored while authentication is disabled.
- The browser session-status endpoint reports `required=false`; the UI starts without a login overlay.

## Optional authenticated mode

Set the following values in the repository-local `.env`:

```dotenv
NEXUS_AUTH_ENABLED=true
NEXUS_API_PASSWORD=<unique password of at least 12 characters>
NEXUS_SESSION_SECRET=<independent random secret of at least 32 characters>
NEXUS_COOKIE_SECURE=false
```

Use `NEXUS_COOKIE_SECURE=true` only behind HTTPS. FastAPI then requires a signed 12-hour HttpOnly/SameSite=Strict session cookie for API and `/output/*` media. Streamlit uses the same password in a separate server-side session. Invalid or missing credentials fail closed before protected operations or data initialization.

## Windows PowerShell setup and verification

```powershell
pwsh -File .\\scripts\\setup-local-nexus.ps1
pwsh -File .\\scripts\\setup-local-nexus.ps1 -Start
pwsh -File .\\scripts\\verify-local-nexus.ps1
```

The setup script preserves existing `.env` entries and does not print secrets. Inspect existing containers and ports before startup; do not remove the legacy runtime, volumes, database, generated videos, or OAuth tokens.

## Security boundary

Passwordless mode is intended only for loopback-bound local development. Keep Docker host bindings on `127.0.0.1`; do not deploy this mode to a network-accessible host. Cross-origin mutation checks remain enabled. Uploads still require explicit human approval and remain private by default.
