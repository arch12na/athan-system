# Docker deployment

Docker has been the recommended deployment method since v1.1. This page explains the
Dockerfile and `docker-compose.yml` **as shipped in v1.3.1**, line by line, and the
reasoning behind the choices. For a quick start see [installation.md](installation.md).

## Dockerfile

The image is built from `python:3.11-slim`:

```dockerfile
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

RUN apt-get update && apt-get install -y \
    ffmpeg \
    libsm6 \
    libxext6 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt
COPY . /app/

EXPOSE 62011
CMD ["python", "athan_controller.py"]
```

- `ffmpeg` — required by yt-dlp for the YouTube audio download feature.
- `libsm6` / `libxext6` — system libraries needed by pychromecast's dependency stack
  (per the Dockerfile's own comment).
- `EXPOSE 62011` is documentation only; with host networking the port is bound directly on
  the host anyway.

`.dockerignore` excludes virtual environments, logs, `__pycache__`, IDE files and `*.log`
from the build context.

## docker-compose.yml (as shipped)

```yaml
services:
  athan:
    container_name: athan-system-v131
    build: .
    restart: unless-stopped
    network_mode: host
    volumes:
      - ./athan_settings_v13.json:/app/athan_settings.json
      - ./logs_v13:/app/logs
      - ./static_v13/audio:/app/static/audio
    environment:
      - PORT=62011
      - LOG_LEVEL=INFO
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
```

| Item | Value | Why |
| ---- | ----- | --- |
| Container name | `athan-system-v131` | Unique name so multiple versions could coexist on one host. |
| `network_mode` | `host` | Required for Chromecast discovery — see below. |
| Restart policy | `unless-stopped` | The container (and therefore the app) comes back after host reboots. |
| Settings mount | `./athan_settings_v13.json` → `/app/athan_settings.json` | The controller hardcodes the unsuffixed path; the suffix lets several versions keep separate settings on the same host. |
| Logs mount | `./logs_v13` → `/app/logs` | `athan.log` and `health.log` persist across rebuilds. |
| Audio mount | `./static_v13/audio` → `/app/static/audio` | Uploaded/downloaded athan files survive container recreation. |
| `PORT` | `62011` | The app's HTTP port (dashboard, API, audio serving). |
| `LOG_LEVEL` | `INFO` | Verbosity of the `athan` logger (v1.3.1). |
| Log rotation | json-file, 10 MB × 3 | Caps container stdout/stderr log growth. |

### Why the suffixed filenames?

The controller has **hardcoded, unsuffixed paths**: it always reads
`/app/athan_settings.json`, always writes audio to `/app/static/audio/` and logs to
`/app/logs/`. No code path anywhere reads a `_v13`-suffixed file. The suffixed names exist
only on the host side of the bind mounts, so that a user could run several versions of the
app side by side on one machine (e.g. `athan_settings_v12.json` for v1.2,
`athan_settings_v13.json` for v1.3/v1.3.1) without the instances overwriting each other's
state. If you run a single instance, the suffix is just a naming convention — keep it.

## Why host networking?

Chromecast/Google Home discovery uses **mDNS and SSDP**, multicast protocols that depend on
the host's network interfaces. Docker's default bridge network NATs the container behind a
virtual subnet, and multicast discovery does not traverse it — the app would find zero
cast devices even when speakers are present.

`network_mode: host` puts the container directly on the host's network stack, so mDNS/SSDP
works and the port is bound on all host interfaces. This was introduced in v1.2 (v1.1 used
bridge networking with an explicit port mapping).

### Security implication — read this

Host networking means the app is **exposed on your LAN without authentication**. Anyone
who can reach port 62011 can read your settings (including your location) and control
playback. This is by design for a trusted home network, and it matches the scope
description in [../SECURITY.md](../SECURITY.md):

- Do **not** expose port 62011 to the internet (no port forwarding).
- If your network is not trusted, restrict access with host firewall rules, or place the
  app behind an authenticating reverse proxy on a network you control.

Because the app serves the audio file to the cast device over
`http://<server-ip>:62011/static/audio/<file>`, the server's LAN IP must be reachable from
the speaker on port 62011. Host firewall rules should allow that traffic within the LAN
while blocking it from other networks.

## Running it

```bash
docker compose up -d --build     # build and start
docker compose logs -f           # follow application logs
docker compose ps                # container status
docker compose down              # stop and remove the container
```

Then open `http://localhost:62011` (or `http://<server-ip>:62011` from another machine on
the LAN).

`docker compose down` removes the container but **not** your data: settings, logs and audio
live in the bind-mounted `athan_settings_v13.json`, `logs_v13/` and `static_v13/audio/` on
the host. Back up `athan_settings_v13.json` before upgrades — see
[upgrading.md](upgrading.md).

## Changing the port or log level

Edit the `environment:` block in `docker-compose.yml` (`PORT`, `LOG_LEVEL`) and recreate
the container:

```bash
docker compose up -d
```

With host networking there is no `ports:` mapping to change — the `PORT` value is the port
the app binds on the host directly. Remember the cast device fetches audio from that same
port.

## Next steps

- [configuration.md](configuration.md) — settings file and environment variables
- [troubleshooting.md](troubleshooting.md) — discovery, firewall and volume issues
- [../SECURITY.md](../SECURITY.md) — supported versions and exposure guidance