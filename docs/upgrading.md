# Upgrading

Athan System has no database — all configuration is a single JSON settings file — which
makes upgrades simple, but it also means **your settings live in one file you must not
lose**.

## Before you upgrade (always)

1. **Back up the settings file.**
   - Docker: copy `athan_settings_v13.json` (v1.3/v1.3.1) to a safe location.
   - Bare-metal: copy `athan_settings.json` from next to `athan_controller.py`.
2. **Note your audio library.** Uploaded/downloaded athan files persist in the mounted
   audio directory (`static_v13/audio/` in Docker, `static/audio/` bare-metal) and survive
   container rebuilds — but back them up if they are hard to replace.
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

## Upgrade procedure (Docker)

```bash
# 1. Back up settings
cp athan_settings_v13.json athan_settings_v13.json.bak

# 2. Pull the new version (checkout the tag / copy new files), then:
docker compose down
docker compose up -d --build

# 3. Verify
docker compose ps
curl -s http://localhost:62011/api/health
```

Your settings, audio and logs persist through `docker compose down` because they are
bind-mounted on the host.

## Upgrade procedure (bare-metal)

```bash
cp athan_settings.json athan_settings.json.bak
git pull                      # or copy the new release files
pip install -r requirements.txt
python athan_controller.py
```

## After upgrading

- Open the dashboard and confirm your location, timezone and cast group are intact.
- Run the UI's connection test and a test playback.
- Check `logs/athan.log` for errors on startup.
- If something is wrong, restore your settings backup and re-check the notes above.

For problems after an upgrade see [troubleshooting.md](troubleshooting.md), and for what
changed in each release see the project `CHANGELOG.md`.