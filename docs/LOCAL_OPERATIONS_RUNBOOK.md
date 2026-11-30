# NEXUS STUDIO PRO — Windows local operations runbook

This runbook covers the repository's local Docker studio, the native Windows content-batch runner, verification, and recovery. Commands assume PowerShell 7 from the repository root. Never commit `.env`, OAuth tokens, generated media, or database backups.

## 1. First-time local setup

Requirements:
- Windows 11 and Docker Desktop with the Linux container engine running
- Python 3.13 and Git
- FFmpeg and ffprobe on PATH for native batch production
- Ollama running locally with the configured model already installed
- NVIDIA driver plus an FFmpeg build exposing `h264_nvenc` for NVENC; otherwise `auto` uses CPU fallback

Create the local environment and start the studio:

```powershell
.\scripts\setup-local-nexus.ps1 -Start
```

The setup script creates or validates `.env`, prompts for a unique operator password without echoing it (including when the copied example placeholder is present), generates a fresh session secret when the example placeholder is present, requires authentication, validates port values and Compose, builds and starts the service, and waits for health. It does not print secret values.

The safe defaults in `.env.example` are:
- `NEXUS_AUTH_ENABLED=true`
- `NEXUS_COOKIE_SECURE=false` for localhost HTTP only
- Streamlit host port `28502`; API host port `28503`
- one queue worker and `NEXUS_VIDEO_ENCODER=auto`

If a port is already occupied, change only the relevant host-port value in the untracked `.env`, then rerun `docker compose config --quiet` and `docker compose up -d --build`. Keep the published ports bound to loopback; do not expose them directly to the public internet. When deployed behind HTTPS, set `NEXUS_COOKIE_SECURE=true` and configure the reverse proxy and trusted access boundary separately.

## 2. Start, stop, and inspect services

```powershell
# Start or rebuild
docker compose up -d --build

# Stop without deleting data
docker compose stop

# Start stopped containers
docker compose start

# Restart
docker compose restart

# Current container and health state
docker compose ps

# Recent logs
docker compose logs --tail 200 shorts-center

# Follow logs
docker compose logs -f --tail 200 shorts-center

# Validate Compose configuration without starting services
docker compose config --quiet
```

Local browser endpoints (unless overridden in `.env`):
- Streamlit studio: `http://127.0.0.1:28502`
- FastAPI API: `http://127.0.0.1:28503`
- API session status: `http://127.0.0.1:28503/api/session/status`

Do not use `docker compose down -v` for routine stopping or troubleshooting. The `-v` option can delete persistent volumes. The project bind-mounts the repository into `/app`; generated files and database state remain in the repository's local folders.

## 3. Runtime verification

After starting the stack:

```powershell
.\scripts\verify-local-nexus.ps1
```

This checks Docker state, required session authentication, rejection of unauthenticated API/media requests, Streamlit health, the container unit-test suite, the MP4 render integration test, and feed connectivity. Feed outages are reported separately from core runtime verification.

The verification script does not prove that the owner's Google/YouTube account can upload a new video. OAuth connection and any final private-upload action remain account-specific operator checks. Never interpret a green CI run as a successful local GPU, Ollama, TTS, OAuth, or provider upload test.

## 4. Native local content production (13 originals + 17 adaptations)

Run the full batch from the Windows host, not inside the API container. Set the local Ollama endpoint and installed model in the current PowerShell session:

```powershell
$env:NEXUS_OLLAMA_BASE_URL = "http://127.0.0.1:11434"
$env:NEXUS_OLLAMA_MODEL = "qwen2.5:7b"  # change only to a model already installed locally
ollama list
ffmpeg -version
ffprobe -version

python scripts/run-content-batch.py --execute --allow-cloud-tts --output-dir output/content-batch-30-YYYYMMDD
```

The runner requires local Ollama and ffprobe. The explicit `--allow-cloud-tts` flag acknowledges that the current Edge TTS/gTTS adapters send script text to external TTS services. Do not use this flag if that disclosure is not acceptable. Keep `NEXUS_ALLOW_PAID_OPENAI` and `NEXUS_ALLOW_PAID_IMAGE_API` unset or set to `0`; the runner refuses execution when either paid-provider flag is enabled.

The fixed workload is 13 independent originals plus 17 platform adaptations. A successful run writes:
- MP4 artifacts under the selected output directory
- `content-batch-checkpoint.json` for interruption recovery
- `content-batch-report.json` with per-output QA, stage timings, platform metadata, and editorial diagnostics
- `.content-batch.lock` to prevent concurrent writers in the same output directory

Resume only the same interrupted batch, using exactly the same directory and workload:

```powershell
python scripts/run-content-batch.py --execute --allow-cloud-tts --output-dir output/content-batch-30-YYYYMMDD --resume
```

Use a new `--output-dir` for every fresh run. Do not delete the checkpoint to bypass an identity or integrity error; investigate the report and choose a new directory if the prior run cannot be safely resumed.

Editorial diagnostics identify opening-hook patterns, closing action cues, and sentence-length outliers. They are prompts for human review, not a factuality checker or semantic originality proof. The report explicitly marks factuality and semantic originality as unverified. Review the actual video, script, claims, audio, subtitles, and platform-specific edit before approval.

## 5. Synthetic encoder benchmark

To isolate encoding performance from generation and TTS:

```powershell
python scripts/benchmark-render-throughput.py --execute --count 30 --encoder auto
```

Use `--encoder h264_nvenc` to require NVIDIA encoding or `--encoder libx264` to force CPU encoding. This synthetic benchmark uses test-pattern video and does not establish end-to-end daily content capacity.

## 6. Backup and recovery

Important local state includes:
- `data/studio_data.db` — pipeline jobs, queues, channels, settings, and review state
- `output/` — generated MP4 files, batch checkpoints, and reports
- `tokens/` — provider OAuth credentials; treat as highly sensitive
- `.env` — operator password and session secret; never commit or send in chat

Create a SQLite-consistent database backup using SQLite's online backup API:

```powershell
New-Item -ItemType Directory -Force .\backups | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
python -c "import sqlite3; src=sqlite3.connect('data/studio_data.db'); dst=sqlite3.connect('backups/studio_data-$stamp.db'); src.backup(dst); dst.close(); src.close()"
if ($LASTEXITCODE -ne 0) { throw "SQLite backup failed" }
```

Back up the matching `output/` artifacts and the `.env` / `tokens/` data separately to an encrypted, access-controlled offline destination. Do not upload these files to a public repository, issue, or chat. Keep database and output backups from the same recovery point where possible.

Restore procedure:
1. Stop the service with `docker compose stop`.
2. Preserve the current `data/`, `output/`, `tokens/`, and `.env` folders before changing anything.
3. Restore the selected SQLite backup to `data/studio_data.db`; restore the matching output artifacts and protected token/environment files from the same recovery point.
4. Start with `docker compose up -d`.
5. Run `.\scripts\verify-local-nexus.ps1` and inspect the latest logs.
6. Confirm the pipeline queue, review states, and generated media before resuming production.

Never restore untrusted token files or a database/output set from mismatched dates without first preserving the current state.

## 7. Upload and publication safety

- YouTube upload is private-only and requires the normal final human approval.
- If a provider response is uncertain, the job remains in `업로드 상태 확인 필요`; do not retry until YouTube Studio has been checked. The reconciliation panel records the operator's explicit finding and never calls the provider.
- TikTok's adapter only transfers a reviewed MP4 to Creator Inbox, requires `video.upload` scope and explicit per-transfer owner consent, and does not Direct Post. The creator must finish the post in TikTok.
- Instagram Reels, Facebook Reels, and LinkedIn remain manual-review-only until their supported adapters and account permissions are implemented.
- Platform quotas, account eligibility, review requirements, and provider API policies can constrain daily throughput. NEXUS does not bypass them.
- No batch-generation command uploads or publicly publishes the batch.

## 8. Incident checklist

If a service is unhealthy:
1. Run `docker compose ps` and inspect `docker compose logs --tail 200 shorts-center`.
2. Verify Docker Desktop is running and the host ports in `.env` are free.
3. Run `docker compose config --quiet`; do not print or paste `.env` values.
4. Run the verification script and isolate the first failing check.
5. Preserve logs, database, checkpoint, and output artifacts before attempting repair.
6. Do not delete volumes, reset the database, or overwrite a worktree to make the dashboard appear healthy.

For a failed batch, inspect `content-batch-report.json` and the checkpoint. Resume with `--resume` only when the checkpoint identity and artifact fingerprints validate. Otherwise start a new output directory and retain the failed run for diagnosis.
