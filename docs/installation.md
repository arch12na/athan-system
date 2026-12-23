# Installation

Athan System is a self-hosted prayer-time notifier. It calculates the five daily prayer
times (plus sunrise/sunset) for your location, serves a web dashboard, and casts the athan
audio to a Chromecast/Google Home speaker group at each prayer time. There is no database:
all state lives in a single JSON settings file.

Two installation methods are supported:

| Method | Best for | Docs |
| ------ | -------- | ---- |
| Docker Compose (recommended) | Linux servers / NAS boxes | [docker.md](docker.md) |
| Bare-metal Python | Development, non-Docker hosts | This page |

For deployment details see [configuration.md](configuration.md), and for common problems
see [troubleshooting.md](troubleshooting.md).

---

## Prerequisites

- A Chromecast or Google Home speaker (or speaker group) on the **same LAN** as the server.
- Python 3.11 (bare-metal) or Docker with the Compose plugin (container).
- `ffmpeg` installed on the host **only if** you want the built-in YouTube download feature
  (see the disclaimer in [faq.md](faq.md)).
- Network access for Chromecast discovery (mDNS/SSDP) between the server and your speaker.

The application listens on port **62011** by default. Make sure it is reachable from your
speaker group, because the server serves the audio file to the cast device over HTTP at
`http://<server-ip>:62011/static/audio/<file>`.

---

## Bare-metal installation

1. Clone the repository and enter the project directory:

   ```bash
   git clone https://github.com/arch12na/athan-system athan-system
   cd athan-system
   ```

2. (Recommended) Create a virtual environment:

   ```bash
   python3.11 -m venv venv
   source venv/bin/activate
   ```

3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

   The pinned dependencies are Flask, pychromecast, pytz, APScheduler, yt-dlp, psutil and
   hijridate (see [architecture.md](architecture.md) for what each does). `ffmpeg` is not a
   Python package — install it through your system package manager if you need YouTube
   downloads.

4. Start the application:

   ```bash
   python athan_controller.py
   ```

   The controller creates `athan_settings.json` (defaults) and the `logs/` and
   `static/audio/` directories on first run if they do not exist.

5. Open the dashboard:

   ```
   http://localhost:62011
   ```

> **Port note:** from v1.1 onward the port is read from the `PORT` environment variable
> (default `62011`). The original v1.0 release had port `8080` hardcoded; if you are running
> v1.0 scripts, the dashboard is at `http://localhost:8080`. See
> [upgrading.md](upgrading.md).

> **Environment:** `LOG_LEVEL` (default `INFO`) and `LOG_TO_FILE` (default `true`) control
> application logging to `logs/athan.log` and stdout. See
> [configuration.md](configuration.md#environment-variables).

---

## Docker quick start

1. Clone the repository and enter the project directory:

   ```bash
   git clone https://github.com/arch12na/athan-system athan-system
   cd athan-system
   ```

2. Review the shipped configuration file `athan_settings_v13.json` and set your location,
   timezone, cast group name and calculation method (see
   [configuration.md](configuration.md)).

3. Build and start the container:

   ```bash
   docker compose up -d --build
   ```

4. Open the dashboard:

   ```
   http://localhost:62011
   ```

The shipped `docker-compose.yml` uses **host networking**. This is deliberate: Chromecast
discovery relies on mDNS/SSDP, which does not work through Docker's NAT'd bridge network.
The trade-off is that the app is exposed on all host interfaces on the LAN **without
authentication** — restrict access with your firewall as described in
[../SECURITY.md](../SECURITY.md) and [docker.md](docker.md).

Logs are written to `./logs_v13/` on the host (`logs/athan.log` and `logs/health.log`, both
rotating at 10 MB with 5 backups), and audio files you upload are persisted in
`./static_v13/audio/`.

---

## First-run setup

1. **Settings** — in the web UI, set your location (use the built-in coordinate lookup),
   timezone, calculation method, and the name of your Chromecast/Google Home speaker group.
2. **Audio library** — no audio is bundled. Either upload your own athan files
   (mp3/wav/m4a/aac/ogg; 500 MB total audio cap — web uploads above 16 MB are rejected
   by the server's global request-size limit, see
   [troubleshooting.md](troubleshooting.md#upload-rejected)) or use the YouTube download
   feature (see the terms-of-service disclaimer in [faq.md](faq.md)).
3. **Connection test** — use the UI's connection test to confirm the server can find your
   speaker group and list available cast groups.
4. **Play a test athan** — trigger a test playback and verify audio comes out of the
   speaker. If it is silent or low, check the volume settings described in
   [troubleshooting.md](troubleshooting.md#audio-plays-silent-or-very-low).
5. **Prayer times** — confirm the displayed times match your local mosque's schedule. Note
   the known accuracy caveats (Dhuhr uses a corrected solar-noon baseline with no safety
   margin; Maghrib is sunset plus 3 minutes) in [faq.md](faq.md#how-accurate-are-the-prayer-times).

---

## Uninstalling

- **Docker:** `docker compose down` (your settings, audio and logs persist in the mounted
  `*_v13` paths on the host; remove those directories manually if you want a full clean).
- **Bare-metal:** stop the process and remove the project directory, including
  `athan_settings.json`, `logs/` and `static/audio/` if you want a full clean.

## Next steps

- [configuration.md](configuration.md) — settings file schema and environment variables
- [docker.md](docker.md) — the Dockerfile and Compose file explained
- [architecture.md](architecture.md) — how the application fits together
- [troubleshooting.md](troubleshooting.md) — diagnosis for common issues
- [../README.md](../README.md) — project overview