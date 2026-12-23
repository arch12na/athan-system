# Configuration

Athan System keeps **all** of its state in a single JSON settings file. There is no
database. The controller hardcodes the path `athan_settings.json` next to
`athan_controller.py`; in Docker, the shipped compose file bind-mounts
`athan_settings_v13.json` onto that path (see [docker.md](docker.md)).

Settings are written back atomically (write to a temporary file, then rename into place)
and guarded by a lock, so a crash mid-write cannot corrupt the file. The first run creates
a defaults file if none exists; most users edit settings through the web UI instead of by
hand.

## Settings file schema

Example (all values below are examples — replace them with your own):

```json
{
  "_version": "v1.3.1",
  "enabled_prayers": {
    "fajr": false,
    "dhuhr": true,
    "asr": true,
    "maghrib": true,
    "isha": true
  },
  "cast_name": "Athan Speaker Group",
  "timezone": "America/New_York",
  "location": {
    "latitude": 40.7128,
    "longitude": -74.0060,
    "city": "New York",
    "country": "United States",
    "state": "NY"
  },
  "calculation_method": "ISNA",
  "athan_files": {
    "fajr": "random",
    "dhuhr": "random",
    "asr": "random",
    "maghrib": "random",
    "isha": "random"
  },
  "athan_volume": 15
}
```

| Key | Type | Meaning |
| --- | ---- | ------- |
| `_version` | string | Settings-schema marker added in v1.3.1 (`"v1.3.1"`). |
| `enabled_prayers` | object | Five booleans. A prayer is only scheduled and cast when its flag is `true`. |
| `cast_name` | string | Name of the Chromecast/Google Home **device group** the athan is cast to. Must match the group name exactly; the UI lists the groups it discovers. |
| `timezone` | string | IANA timezone name (e.g. `America/New_York`). Used for prayer-time calculation and scheduling. |
| `location.latitude` / `location.longitude` | number | WGS-84 coordinates. The UI's coordinate lookup can fill these in from a place name (geocoding, with a web-API fallback). |
| `location.city` / `location.country` / `location.state` | string | Descriptive location fields. |
| `calculation_method` | string | One of the six supported authorities, see below. |
| `athan_files` | object | Per-prayer audio file name, or `"random"` to pick a random file from the audio directory each time. |
| `athan_volume` | number | Volume (0–100) enforced on the cast device before every playback, with retries and verification. Default 50. |

## Calculation methods

The prayer times are computed locally by self-contained astronomical formulas
(`PrayerTimeCalculator`) — no external prayer-time service is contacted. Each method
defines the sun-depression angles used for Fajr and Isha:

| Method | Fajr angle | Isha angle |
| ------ | ---------- | ---------- |
| `ISNA` (Islamic Society of North America) | 15° | 15° |
| `Muslim_World_League` | 18° | 17° |
| `Egyptian` | 19.5° | 17.5° |
| `Karachi` (University of Islamic Sciences) | 18° | 18° |
| `Tehran` | 17.7° | 14° |
| `Jafari` | 16° | 14° |

Common conventions in every method:

- **Sunrise/sunset** use the standard −0.8333° sun angle (accounting for refraction).
- **Dhuhr uses a solar-noon baseline.** The math starts Dhuhr at 12:00 and applies the
  longitude/timezone/equation-of-time correction, so it approximates true solar transit
  without any safety margin (ikhtiyati). Expect a possible error of a minute or so.
- **Maghrib = sunset + 3 minutes.**
- **Asr** uses the Shafi school (shadow factor).
- Polar-region fallbacks exist for extreme latitudes.

Which method to choose is a local-convention question — see
[faq.md](faq.md#which-calculation-method-should-i-choose).

## Environment variables

| Variable | Default | Since | Purpose |
| -------- | ------- | ----- | ------- |
| `PORT` | `62011` | v1.1 | HTTP port for the dashboard, API and audio serving. (v1.0 had port 8080 hardcoded.) |
| `LOG_LEVEL` | `INFO` | v1.3.1 | Level for the `athan` application logger (`DEBUG`, `INFO`, `WARNING`, `ERROR`). |
| `LOG_TO_FILE` | `true` | v1.3.1 | When truthy, application logs are also written to `logs/athan.log` in addition to stdout. |

Example bare-metal run with overrides:

```bash
PORT=62011 LOG_LEVEL=DEBUG python athan_controller.py
```

## Log files

| File | Rotation | Since |
| ---- | -------- | ----- |
| `logs/athan.log` | 10 MB × 5 backups | v1.3.1 |
| `logs/health.log` | 10 MB × 5 backups | v1.2 |

In Docker, `logs/` is bind-mounted to `./logs_v13/` on the host, and the container's
json-file log driver rotates at 10 MB × 3 files (see [docker.md](docker.md)).

## Audio storage limits (v1.3.1)

- **50 MB** maximum per uploaded file (endpoint check).
- **500 MB** maximum total size of the audio directory.
- Allowed extensions: `mp3`, `wav`, `m4a`, `aac`, `ogg`.

Uploads that exceed a single-file limit are rejected with HTTP 400; uploads that would push
the directory over the total limit are rejected with HTTP 413. The same total is checked
before starting a YouTube download, and the health monitor reports audio-directory usage.

> **Caveat (v1.3.1):** the application also sets a global Flask request-size limit
> (`MAX_CONTENT_LENGTH`) of 16 MB, so web uploads larger than 16 MB are rejected with a
> 413 before the 50 MB endpoint check runs. The effective web-upload ceiling is 16 MB;
> the YouTube-download path is not subject to the request-size limit.

## Health-monitor limits

The built-in health monitor runs every 5 minutes and can restart the application when
limits are exceeded:

| Check | Limit / thresholds |
| ----- | ------------------ |
| Memory | 500 MB resident set size |
| Open file descriptors | 900 |
| Uptime | Disabled by default (unlimited) |
| Disk space (v1.3.1) | Warning at 80%, unhealthy at ≥90%, critical at ≥95% |
| Audio storage (v1.3.1) | Unhealthy above 500 MB total |

Live status is available at `GET /api/health`. See
[troubleshooting.md](troubleshooting.md#the-app-restarts-itself-health-monitor) if the
service restarts unexpectedly.

## Multiple instances

One settings file per instance. To run Athan System for a second location, run a second
instance (for example a second container) with its own settings file and port. See
[faq.md](faq.md#can-i-run-multiple-locations).

## Next steps

- [docker.md](docker.md) — how the container maps these files into the app
- [upgrading.md](upgrading.md) — settings migration across versions
- [../SECURITY.md](../SECURITY.md) — never commit personal location data
- [../CONTRIBUTING.md](../CONTRIBUTING.md) — configuration examples in issues/PRs must use placeholder values