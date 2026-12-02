# Local access policy and first-run setup

## Recommended Windows first run

Use the authenticated setup script before starting the local runtime:

    Copy-Item .env.example .env
    pwsh -File ./scripts/setup-local-nexus.ps1
    pwsh -File ./scripts/setup-local-nexus.ps1 -Start
    pwsh -File ./scripts/verify-local-nexus.ps1

The checked-in .env.example intentionally leaves NEXUS_API_PASSWORD and NEXUS_SESSION_SECRET blank and sets NEXUS_AUTH_ENABLED=true. The setup script:

- Prompts for an operator password with PowerShell SecureString; it requires at least 12 characters from the supported character set and rejects common placeholder values.
- Generates an independent session secret with Python secrets.token_urlsafe(48) if the setting is missing, too short, blank or a recognized placeholder.
- Replaces the existing key in .env instead of appending duplicate settings, and never prints password or session-secret values.
- Keeps the service ports bound to loopback by default: FastAPI 28503, Streamlit 28502. Override only when those local ports are already occupied.

Do not start the authenticated template before running setup: blank credentials are intentionally not usable. The setup command validates Docker Compose configuration and does not remove existing containers, volumes, databases, generated videos or OAuth tokens.

## Manual Compose fallback

If NEXUS_AUTH_ENABLED is omitted entirely and Compose is started manually, the Compose fallback is passwordless (false). This is only acceptable for isolated loopback development: ports must remain bound to 127.0.0.1, and the service must not be exposed to a LAN or public network. The recommended setup above always enables the operator login.

## Authenticated request behavior

When authentication is enabled, FastAPI requires a signed 12-hour HttpOnly/SameSite=Strict session cookie for protected API and /output/* media. Streamlit uses the same operator password in a separate server-side session. Invalid or missing credentials fail closed before protected operations or data initialization.

Keep NEXUS_COOKIE_SECURE=false for localhost HTTP. Set it to true only when serving the app behind HTTPS. Do not expose operator passwords, session secrets, OAuth tokens, Supabase admin keys or encryption keys in chat, logs, screenshots or committed files.

## External TTS consent gate

External narration sends script text to Microsoft Edge TTS and may fall back to Google TTS. Keep `NEXUS_EXTERNAL_TTS_ENABLED=false` by default. The hosted render worker claims no jobs and the renderer refuses to start unless the operator explicitly enables this setting. The hosted voice-preview API additionally requires a per-request `external_tts_consent=true` acknowledgement from the UI; the checkbox explains the text transfer. Local batch scripts require `--allow-cloud-tts` and pass explicit per-run renderer permission; the legacy content-batch CLI scopes its environment override to that process only. Neither changes persistent server configuration.

## Verification and recovery

    pwsh -File ./scripts/verify-local-nexus.ps1

The verification script checks Docker Engine, configured auth status, unauthenticated API/media rejection, Streamlit health, Python tests, real MP4 render integration and read-only feed connectivity. Provider OAuth, YouTube private upload and sustained 30-output/day throughput are separate acceptance checks; this script does not perform public uploads.
