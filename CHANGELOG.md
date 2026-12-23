# Changelog

All notable changes to Athan System are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

> **Note on this changelog:** earlier development snapshots of this project carried
> internal working changelogs whose version numbering did not match the released tags
> (they contained draft entries for versions that were never released as part of this
> history). This changelog was rebuilt from the actual source differences between the
> five released versions, and release dates are omitted because they could not be
> independently verified. Each released version's own historical `CHANGELOG.md`, as
> shipped, is preserved in its tagged commit.

## [1.3.1]

### Added
- Structured application logging: an `athan` logger with a rotating `logs/athan.log`
  (plus stdout); all `print()` calls replaced by a `_log()` helper.
- `LOG_LEVEL` and `LOG_TO_FILE` environment variables for configuring log behavior.
- Health checks for disk space (80/90/95% thresholds) and audio-storage usage
  (`check_disk_space()`, `check_audio_storage()`); `/api/health` now reports `disk`
  and `audio_storage` objects.
- Audio storage limits enforced on upload and download: 50 MB per file, 500 MB total.
  (Note: a global 16 MB request-size limit also applies to web uploads, so files above
  16 MB are rejected by the framework before the 50 MB endpoint check runs.)
- Docker Compose: JSON-file log rotation (10 MB × 3) and explicit `LOG_LEVEL=INFO`.

### Changed
- Nighttime graphic in the Horizon Hero replaced: the crescent moon is now a
  platinum-silver full moon with craters, sharing the sun's celestial-position code.
- Removed mobile `border-radius` overrides on the horizon and date cards so corners
  are uniform.
- Settings file gains a `_version` marker (`"v1.3.1"`).
- README documents logging configuration and environment variables.

## [1.3.0]

### Added
- `GET /api/horizon-data` endpoint: day/night state, sunrise/sunset timestamps, next
  prayer, countdown (seconds and `HH:MM:SS`), day/night progress, prayer timeline,
  and Gregorian + Hijri dates.
- Horizon Countdown Hero in the web UI: a semicircular SVG arc showing the sun by day
  and moon by night, with a live countdown to the next prayer and a prayer timeline.
- Dual Gregorian/Hijri date card, using the new `hijridate` dependency.
- Version-isolated Docker mounts (`athan_settings_v13.json`, `logs_v13`,
  `static_v13/audio`); container name `athan-system-v13`.

### Changed
- `hijridate==2.3.0` added to requirements (import guarded, so the app still runs
  without it).

### Removed
- Stale development leftovers: root `athan_settings.json` (old schema),
  `HEALTH_MONITORING.md`, and previous-version log/static directories.

## [1.2.0]

### Added
- `athan_volume` setting (0–100, default 50) with `_enforce_volume()`: the configured
  volume is enforced on the cast device before every playback (up to 3 retries with
  verification).
- Thread safety: `CAST_LOCK` and `SETTINGS_LOCK` protect Chromecast connections and
  settings writes.
- Atomic settings saves (temporary file + `os.replace`, with a bind-mount fallback).
- Rotating health log (`logs/health.log`, 10 MB × 5).
- Complete "Midnight Gold Liquid Glass" UI redesign; new `static/logo.svg` and
  `static/favicon.svg`.
- Host networking in Docker Compose (required for Chromecast mDNS/SSDP discovery) and
  version-isolated mounts (`athan_settings_v12.json`, `logs_v12`, `static_v12/audio`);
  container name `athan-system-v12`.

### Changed
- YouTube audio downloads: browser-like HTTP headers and an HLS (m3u8) extractor
  preference, fixing frequent HTTP 403 / "page needs reload" failures.
- `get_server_ip()` fallback chain improved for containerized deployments.
- `/api/test-connection` returns a sanitized response (HTTP 200 with
  `success: false`) instead of leaking raw cast status objects.
- Bare `except:` clauses in cast paths narrowed to `except Exception:`; inline imports
  hoisted to module level.

### Removed
- Dead code: `create_self_signed_cert()` and `setup_local_domain()` (~100 lines).

## [1.1.0]

### Added
- Docker support: `Dockerfile` (python:3.11-slim with ffmpeg, libsm6, libxext6),
  `docker-compose.yml`, and `.dockerignore`.
- `PORT` environment variable; the web port is now configurable with a default of
  62011.
- Import stubs (`try`/`except ImportError`) for all third-party dependencies so the
  module can be imported in test environments without them installed.

### Changed
- Default web port for Docker deployments: 8080 → 62011. Bare-metal users relying on
  8080 should set `PORT=8080`.

## [1.0.0]

### Added
- Initial release.
- Self-contained astronomical prayer-time calculation (five daily prayers plus
  sunrise/sunset) with multiple calculation methods, served by a single-file Flask
  application with a web dashboard.
- Athan playback on Chromecast/Google Home speaker groups (discovery by device name,
  HTTP audio streaming from the server).
- Audio management: user upload with an extension whitelist, or download from YouTube
  via yt-dlp + ffmpeg; per-prayer file selection including random selection.
- Daily prayer scheduling with APScheduler; health monitoring with automatic restart.
- A `windows/` installation package (an earlier, simpler snapshot of the controller)
  and shell installers.

[1.3.1]: https://github.com/arch12na/athan-system/releases/tag/v1.3.1
[1.3.0]: https://github.com/arch12na/athan-system/releases/tag/v1.3.0
[1.2.0]: https://github.com/arch12na/athan-system/releases/tag/v1.2.0
[1.1.0]: https://github.com/arch12na/athan-system/releases/tag/v1.1.0
[1.0.0]: https://github.com/arch12na/athan-system/releases/tag/v1.0.0