# OCI candidate runbook — persistent trend collector (not deployed)

**Status:** preparation only. No OCI tenancy, VM, volume, firewall rule, registry, secret, or deployment has been created.
**Architecture:** Cloudflare serves the frontend; a non-Vercel Python API is required; the local Windows/NVIDIA engine remains responsible for inference and rendering. OCI A1 is only a candidate pending the user's account/home-region/capacity approval.
**Safety:** do not enable collectors, upload workers, or publishing workers until the acceptance gates below pass. YouTube remains private-first and human approval remains mandatory.

## Environment contract

Use [`oci-hosted-runtime-environment-contract.md`](oci-hosted-runtime-environment-contract.md) for the exact API, worker, Supabase, Google OAuth, token-vault, and Cloudflare Worker variable contract. It contains names and safe defaults only; never commit real secret values. Keep the trend worker and on-demand fallback disabled until their separate acceptance gates pass.

## Runtime split

- `nexus-api`: `uvicorn main:app --host 0.0.0.0 --port 8503`; authenticated hosted API, no local SQLite startup or media rendering.
- `nexus-trend-worker`: `python hosted_trend_worker.py`; opt-in collector that scans configured public feeds and writes source-attributed signals to Supabase.
- Only the trend worker needs the persistent SQLite volume. The hosted API intentionally skips local SQLite startup and must not be coupled to this database mount. The worker's `NEXUS_TREND_RADAR_DB_PATH` must point to `/var/lib/nexus/data/studio_data.db`.
- Do not run two trend workers against the same SQLite file. Keep the worker disabled until explicitly enabled after validation.

## Persistent storage contract

1. Provision a dedicated OCI block volume only after the account, home region, Always Free eligibility, and available capacity are confirmed. Do not select a paid shape or expand beyond the Always Free allowance.
2. Attach and mount it on the VM at `/var/lib/nexus/data`; configure OS-level mount persistence before starting containers.
3. The trend-worker container runs as UID/GID `10001:10001`. The mount directory must be writable by that identity (for example, host-side ownership `10001:10001`, mode `0750`). Never solve a permission error by running the worker as root or making the directory world-writable.
4. Keep SQLite on a local block filesystem, not an object-store mount or network filesystem. Keep the database, WAL, and SHM files together on that same mounted filesystem.
5. Confirm free disk headroom and inode availability. Alert before the volume is full; do not silently delete observations to make space.

Example host preparation (run only after the user authorizes OCI provisioning):

```sh
sudo install -d -o 10001 -g 10001 -m 0750 /var/lib/nexus/data
findmnt /var/lib/nexus/data
```

The mount itself must already be backed by the approved block volume; an ordinary root-disk directory is not an acceptable substitute for persistent storage.

## Container launch shape (illustrative; not executed)

Build or obtain the reviewed ARM64 image artifact for both services. Supply secrets through a root-readable environment file or secret manager; never put secret values in shell history, source control, image layers, or logs.

```sh
docker run -d --name nexus-api --restart unless-stopped \
  --user 10001:10001 \
  --env-file /etc/nexus/api.env \
  -p 127.0.0.1:8503:8503 \
  nexus-api:reviewed-arm64

docker run -d --name nexus-trend-worker --restart unless-stopped \
  --user 10001:10001 \
  --mount type=bind,src=/var/lib/nexus/data,dst=/var/lib/nexus/data \
  --env-file /etc/nexus/trend-worker.env \
  -e NEXUS_TREND_RADAR_DB_PATH=/var/lib/nexus/data/studio_data.db \
  -e NEXUS_TREND_WORKER_ENABLED=false \
  nexus-api:reviewed-arm64 python hosted_trend_worker.py
```

The API listener must remain loopback-bound behind a separately reviewed TLS reverse proxy / Cloudflare origin path. Do not expose port 8503 directly to the Internet. The example worker is intentionally disabled; changing it to `true` is a separate operational approval after the collector gates pass.

## Backup and restore procedure

- Stop the trend worker before a filesystem-level cold copy. For an online backup, use Python's SQLite `Connection.backup()` API to a temporary file on a separate backup destination, then run `PRAGMA integrity_check` against the completed copy.
- Preserve file permissions, timestamps, schema version, and the complete SQLite database. Do not copy only the main `.db` file while a live WAL database is active.
- Encrypt backups at rest and restrict access. Do not place database backups in the public repository or public object bucket.
- Test restore into a separate empty directory and run `PRAGMA integrity_check`, schema/table checks, and a read-only collector persistence smoke test before any cutover.
- Define retention and recovery-point/recovery-time targets before Production. No backup schedule or restore guarantee exists yet.

Example integrity check:

```sh
python - <<'PY'
import sqlite3
path = "/var/lib/nexus/data/studio_data.db"
db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
try:
    print(db.execute("PRAGMA integrity_check").fetchone()[0])
finally:
    db.close()
PY
```

Expected result: `ok`.

## Acceptance gates before enabling the worker

- [ ] ARM64 image build passes on the exact reviewed commit; image digest is recorded.
- [ ] API and worker run as UID/GID 10001; health endpoint returns locally without canonical-host redirect.
- [ ] Persistent volume survives VM/container restart and is mounted at the configured path in the trend-worker container.
- [ ] SQLite integrity check passes before and after a restart; WAL behavior is verified.
- [ ] A backup is restored into a separate directory and passes integrity/schema checks.
- [ ] A test collector run uses the test/staging Supabase project and writes only expected public trend signal/history rows.
- [ ] Failed/partial source scans do not erase valid prior signals or fabricate observation history.
- [ ] Only one worker instance is active for the SQLite file; restart/retry behavior is verified.
- [ ] Supabase service key is server-side only, secret rotation is documented, and logs contain no credentials or OAuth tokens.
- [ ] Cloudflare Preview uses a verified non-Vercel API origin and matching canonical app origin.
- [ ] Before enabling YouTube OAuth, compare the exact `NEXUS_GOOGLE_OAUTH_REDIRECT_URI` with the Authorized redirect URIs registered for the existing Google OAuth Web client. If the Cloudflare callback is not already registered, obtain the user's explicit approval before adding it in Google Cloud Console and setting the matching server environment value. Do not route callbacks through Vercel or assume an old-host URI works on Cloudflare.
- [ ] Complete a non-production OAuth round trip: state/PKCE validation, callback, token exchange, encrypted token persistence, and return to the same Cloudflare app origin. Keep YouTube connect disabled until this passes.
- [ ] Cloudflare API routes remain fail-closed until the above checks pass.

## Rollback

1. Stop and disable the trend worker first.
2. Keep the last known-good volume and encrypted backup untouched.
3. Revert the API origin configuration to fail-closed; do not route traffic to Vercel.
4. Do not delete or overwrite the database during rollback. Restore only into a separate path and validate before switching mounts.
5. No Production cutover, DNS change, Supabase live mutation, provider-console change, or public publishing is authorized by this runbook.
