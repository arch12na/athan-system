# Architecture

Athan System is deliberately a **single-file Flask application** plus one Jinja2
single-page template. There is no database, no message queue and no build step for the
frontend — everything runs inside one Python process.

```
app/athan_controller.py    # entire backend (single file)
app/templates/index.html   # single-page web UI ("Midnight Gold Liquid Glass")
app/static/                # web assets (css/js)
data/                      # persistent state, created on first startup:
  settings/athan_settings.json   # all settings (JSON)
  audio/                        # uploaded & downloaded athan files
  logs/                         # athan.log, health.log (rotating)
```

The data location is controlled by the `ATHAN_DATA_DIR` environment variable
(project root `./data/` by default; `/var/lib/athan-system` for the native install,
`./data` mounted into the container for Docker).

## Module responsibilities

Although it is one file, the controller is organized into clear sections:

| Component | Responsibility |
| --------- | -------------- |
| Config block | Path setup (`DATA_DIR` from `ATHAN_DATA_DIR`, `SETTINGS_FILE`, `AUDIO_DIR`, `LOGS_DIR` under it), `PORT` env, `LOG_LEVEL`/`LOG_TO_FILE` env, audio limits (50 MB/file, 500 MB total), logging setup. All third-party imports are wrapped in try/ImportError stubs so the module stays importable without dependencies. |
| `PrayerTimeCalculator` | Self-contained astronomical prayer-time math: Julian day, solar position/declination/equation of time, hour-angle method for sunrise/sunset (−0.8333°) and Fajr/Isha (per-method angles), Shafi Asr, Dhuhr = 12:00 solar-noon baseline corrected for longitude/equation of time (no safety margin), Maghrib = sunset + 3 min, polar fallbacks. No external prayer-time library. |
| Settings persistence | Loads `athan_settings.json` at startup; `save_settings()` writes atomically (temp file + `os.replace`, with a bind-mount fallback) under `SETTINGS_LOCK`. |
| Scheduler | APScheduler `BackgroundScheduler`; one job per enabled prayer per day, built from freshly calculated times; times are recalculated and re-scheduled daily. "Notification" means casting audio — there is no browser-push system. |
| Cast playback | Chromecast discovery by user-configured device-group name (`pychromecast`), 5-minute connection cache with 10-minute cleanup, volume enforcement before every cast (0–100, 3 retries + verification), then `play_media()` of the file's HTTP URL on the device. Per-prayer file selection supports `"random"`. |
| Audio management | Uploads (extension whitelist, `secure_filename`, size limits), deletion, YouTube download via yt-dlp + ffmpeg (browser-like headers, m3u8 preference, total-size pre-check). |
| Health monitor | Background checks (memory, open files, uptime, disk, audio storage) with automatic self-restart; `/api/health` reports live status. |
| Web layer | Flask routes for the SPA and a small JSON REST API; CSP headers set on responses. |

## Concurrency model

Two module-level locks protect the shared mutable state, because APScheduler jobs and
Flask request threads run concurrently in the same process:

- **`CAST_LOCK`** — guards the Chromecast connection cache (insert/lookup/delete).
- **`SETTINGS_LOCK`** — guards reads and atomic writes of the in-memory settings object
  (playback reads volume/prayer flags under the lock, never from a stale cache).

Scheduling itself is delegated entirely to APScheduler; the app never runs its own timer
thread for prayer events.

## REST API

15 routes in v1.3.1:

| Route | Methods | Purpose |
| ----- | ------- | ------- |
| `/` | GET | Web dashboard (Jinja2 SPA). |
| `/api/settings` | GET, POST | Read / update settings (volume clamped 0–100 on write). |
| `/api/prayer-times` | GET | Today's calculated prayer times. |
| `/api/horizon-data` | GET | Horizon Countdown Hero data: day/night state, sunrise/sunset, next prayer, countdown, progress, timeline, Gregorian + Hijri dates (since v1.3). |
| `/api/play-athan` | POST | Trigger a test playback for a prayer. |
| `/api/test-connection` | GET | Probe the configured cast group; sanitized response (HTTP 200 with `success:false` on failure). |
| `/api/available-casts` | GET | List discovered Chromecast/Google Home device groups. |
| `/api/audio-files` | GET | List files in the audio directory. |
| `/api/upload-audio` | POST | Upload an audio file (whitelist + size limits). |
| `/api/lookup-coordinates` | POST | Geocode a place name to latitude/longitude (optional `timezonefinder` with web-API fallback). |
| `/api/download-youtube` | POST | Download audio from a YouTube URL via yt-dlp. |
| `/api/volume` | POST | Set playback volume. |
| `/api/delete-audio` | DELETE | Delete an audio file. |
| `/api/health` | GET | Health status: memory, disk, audio storage, limits. |
| `/favicon.ico` | GET | Favicon. |

## Data flow

```
                +---------------------------------------------------+
                |              athan_controller.py                  |
                |                                                   |
  Browser ─────►| Flask routes ──► settings (SETTINGS_LOCK)         |
  (dashboard)   |     │                 │                           |
                |     │                 ▼                           |
                |     │      data/settings/athan_settings.json ◄ atomic save |
                |     │                                             |
                |     │   APScheduler ── prayer job ──► play_athan()|
                |     │                                    │        |
                |     │        mDNS/SSDP discovery         ▼        |
                |     │        (host network) ◄── pychromecast      |
                |     │                                    │        |
                |     │                          set volume, then   |
                |     └────────────────────────► play_media(URL)    |
                +----------------────────────────┬──────────────────+
                                                 │ HTTP fetch
  data/audio/<file>   ◄── app serves ────────────┤
                                                 ▼
                                  Chromecast / Google Home speaker
```

1. The browser talks to the Flask API on port 62011.
2. At each prayer time an APScheduler job calls `play_athan()`.
3. The app finds the configured speaker group, enforces `athan_volume`, and tells the
   speaker to fetch `http://<server-ip>:62011/audio/<file>` — **the speaker pulls
   the audio from the server**, which is why the server must be reachable on the LAN at
   that port.
4. Settings changes are persisted atomically to the JSON file.

## Dependencies

| Package | Purpose |
| ------- | ------- |
| Flask | Web server, routing, JSON API, SPA rendering. |
| pychromecast | Chromecast/Google Home discovery and media control. |
| pytz | Timezone handling for calculation and scheduling. |
| APScheduler | Daily prayer-job scheduling in the background. |
| yt-dlp | YouTube audio downloads (requires system `ffmpeg`). |
| psutil | Health monitor: process memory and open-file counts. |
| hijridate | Gregorian → Hijri date conversion for the date card (added in v1.3). |

Note: `timezonefinder` is an *optional* runtime import used by coordinate lookup, with a
web-API fallback; it is not a pinned dependency. `werkzeug` (used for `secure_filename`)
arrives transitively with Flask.

## Known limitations

- **Dhuhr uses a 12:00 solar-noon baseline** corrected for longitude and the equation of
  time, with no safety margin; Maghrib uses a sunset + 3 minutes convention. Both are approximations — see
  [faq.md](faq.md#how-accurate-are-the-prayer-times).
- **Single location per instance** — one settings file drives everything.
- **No authentication** — the interface is designed for a trusted LAN
  ([../SECURITY.md](../SECURITY.md)).
- **Host networking is required in Docker** for cast discovery, which binds the port on
  all host interfaces ([docker.md](docker.md)).

## Next steps

- [configuration.md](configuration.md) — settings schema reference
- [troubleshooting.md](troubleshooting.md) — how these components fail in practice
- [../README.md](../README.md) — project overview
- [../CONTRIBUTING.md](../.github/CONTRIBUTING.md) — how to propose changes