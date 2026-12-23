# Upgrading

Athan System has no database — all configuration is a single JSON settings file — which
makes upgrades simple, but it also means **your settings live in one file you must not
lose**.

## Before you upgrade (always)

1. **Back up your data directory.** As of v1.3.2 everything persistent lives in one
   directory (`./data/` in Docker, `/var/lib/athan-system` natively): settings, audio and
   logs. Copy it somewhere safe, or for Docker simply copy the `./data/` directory.
2. **If you are coming from v1.3.1 or older**, your data is still in the legacy locations
   (`athan_settings_v13.json`, `logs_v13/`, `static_v13/audio/` for Docker;
   `athan_settings.json`, `static/audio/`, `logs/` for older bare-metal runs). The
   migration utility described under **v1.3.1 → v1.3.2** below moves them for you.
3. **Read the version-specific notes below** for the transition you are crossing.

## Version transitions

### v1.0 → v1.1

- **Default port changed: 8080 → 62011.** v1.0 hardcoded port 8080; v1.1 reads the `PORT`
  environment variable (default `62011`). If you had bookmarks, firewall rules or speaker
  configurations pointing at 8080, either set `PORT=8080` or update them.
- v1.1 is the first Dockerized release (Dockerfile + docker-compose with bridge
  networking). Bare-metal runs are still supported.
- The v1-only shell scripts (`install.sh`, `start.sh`, `uninstall.sh`) and the separate
  `windows/` package are gone; deployment is Docker- or manual-Python-focused from here on.
- No settings-schema change.

### v1.1 → v1.2

- **Compose switched from bridge to host networking** (`network_mode: host`, no `ports:`
  mapping) so Chromecast mDNS/SSDP discovery works. Re-deploying v1.2 changes how the port
  is bound on the host — see the exposure warning in [docker.md](docker.md).
- **Version-isolated mounts introduced:** the container now uses `athan_settings_v12.json`,
  `logs_v12/` and `static_v12/audio/` on the host. If you are carrying an existing
  settings file or audio library over, copy them into the new `_v12` locations (or keep
  using the unsuffixed files for bare-metal runs).
- **New setting: `athan_volume`** (0–100, default 50), enforced on the cast device before
  every playback. If you upgrade an older settings file, add the key or set it once from
  the UI.
- New web UI ("Midnight Gold Liquid Glass" theme); no user action needed.

### v1.2 → v1.3

- **Mounts renamed again to `_v13`**: `athan_settings_v13.json`, `logs_v13/`,
  `static_v13/audio/`. Carry your settings file and audio directory over to the new paths
  when upgrading a Docker deployment.
- **New dependency: `hijridate`** (Hijri calendar conversion for the date card). Installed
  automatically via `requirements.txt` / image rebuild.
- New UI features: Horizon Countdown Hero and the Gregorian/Hijri date card.
- Bare-metal runs on v1.3+ expect `athan_settings.json` next to the controller; if it is
  missing the app creates a fresh defaults file — restore your backup instead.

### v1.3 → v1.3.1

- **Settings gain a `_version` marker** (`"_version": "v1.3.1"`). It is informational;
  older settings files without it still work.
- **New environment variables:** `LOG_LEVEL` (default `INFO`) and `LOG_TO_FILE` (default
  `true`). Application logs now also go to `logs/athan.log` (10 MB × 5 rotation) alongside
  `logs/health.log`.
- **New health fields:** `/api/health` now reports disk space (80/90/95% thresholds) and
  audio storage; the audio directory is capped at 500 MB total and the upload endpoint
  checks a 50 MB per-file limit (a global 16 MB request-size limit applies to web
  uploads — see [troubleshooting.md](troubleshooting.md#upload-rejected)).
- Docker: container renamed `athan-system-v131`; compose adds `LOG_LEVEL=INFO` and
  json-file log rotation (10 MB × 3). No breaking changes identified.
- Frontend: the nighttime moon graphic was replaced with a full moon (visual only).

### v1.3.1 → v1.3.2

This is a **maintenance and structure release**; the biggest change is where data lives.

- **Unified data directory.** All runtime state moved from version-suffixed paths to a
  single configurable directory (`ATHAN_DATA_DIR`, default `./data/`):
  `data/settings/athan_settings.json`, `data/audio/`, `data/logs/`. The directories are
  created automatically on first startup.
- **Docker compose now uses one bind mount:** `./data:/app/data` replaces the three
  version-suffixed mounts. Legacy host paths are no longer visible inside the container —
  run the migration utility (below) before starting v1.3.2 for the first time.
- **Repository restructured:** the backend is now `app/athan_controller.py` (templates and
  static assets under `app/`); documentation lives in `docs/`; helper scripts in `scripts/`.
- **Native Linux installation is now first-class:** `scripts/install.sh` sets up a
  system-wide install with a dedicated service account and systemd unit (see
  [bare-metal.md](bare-metal.md)).
- **Audio URL changed:** files are served at `/audio/<file>` instead of
  `/static/audio/<file>`. Nothing to do — the app generates the URLs speakers use — but
  any custom integrations you wrote against the old URL need updating.
- **Upload limit fixed:** the effective web-upload ceiling is now the advertised 50 MB per
  file (v1.3.1 silently capped it at 16 MB). See
  [troubleshooting.md](troubleshooting.md#upload-rejected).
- **Scheduling precision:** prayer jobs are scheduled at second precision instead of
  minute-truncated times.
- **Migration utility:** `scripts/migrate.py` (stdlib-only, safe to inspect) moves legacy
  settings/audio/logs into the new layout with backup, dry-run and idempotency.

#### Migrating from v1.3.1 or older

From the repository checkout of the new version:

```bash
# 1. Preview what would be migrated (makes no changes)
python3 scripts/migrate.py --source /path/to/old/install --dry-run

# 2. Migrate for real (backs up the data dir first, never overwrites silently)
python3 scripts/migrate.py --source /path/to/old/install

# 3. Start v1.3.2 (Docker: docker compose up -d --build; native: scripts/update.sh)
```

`--source` is the old project directory (or, in Docker, a directory containing the old
host-side paths). The utility copies — it never moves or deletes originals; you can remove
the old files yourself once you are confident. If a settings file already exists in the
destination it refuses (exit code 1) unless you pass `--force-settings`; if it finds
conflicting settings candidates it exits 2 and asks you to choose with `--settings`.
Full details: [scripts/README.md](../scripts/README.md).

## Upgrade procedure (Docker)

```bash
# 1. If coming from v1.3.1 or older, migrate legacy data into ./data first
python3 scripts/migrate.py --source . --dry-run   # preview
python3 scripts/migrate.py --source .             # run (backups created automatically)

# 2. Pull the new version, then:
docker compose down
docker compose up -d --build

# 3. Verify
docker compose ps
curl -s http://localhost:62011/api/health
```

For a fresh v1.3.2 deployment your data lives in the single `./data/` directory — copy it
to back up, and it survives `docker compose down`.

## Upgrade procedure (native)

```bash
cd /path/to/athan-system-checkout
git fetch --tags
sudo bash scripts/update.sh v1.3.2   # backs up data + code, auto-rolls back on failure
```

If your existing native install predates v1.3.2 (settings file next to the controller,
audio in `static/audio/`), run `python3 scripts/migrate.py --source /old/install/dir`
with `ATHAN_DATA_DIR=/var/lib/athan-system` first.

## After upgrading

- Open the dashboard and confirm your location, timezone and cast group are intact.
- Run the UI's connection test and a test playback.
- Check `data/logs/athan.log` (or `journalctl -u athan-system`) for errors on startup.
- If something is wrong, restore from the migration/update backup and re-check the notes above.

For problems after an upgrade see [troubleshooting.md](troubleshooting.md), and for what
changed in each release see the project `CHANGELOG.md`.