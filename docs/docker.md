# Docker deployment

Docker has been the recommended deployment method since v1.1. This page explains the
Dockerfile and `docker-compose.yml` **as shipped in v1.3.2**, line by line, and the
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

# Application code lives under /app/app so the default data directory
# resolves to /app/data, which docker-compose mounts.
COPY app/ /app/app/

RUN mkdir -p /app/data

EXPOSE 62011
CMD ["python", "app/athan_controller.py"]
```

- `ffmpeg` — required by yt-dlp for the YouTube audio download feature.
- `libsm6` / `libxext6` — system libraries needed by pychromecast's dependency stack.
- Since v1.3.2 only the application code (`app/`) is copied into the image — no
  documentation, tests, scripts or personal data. The data directory is created empty and
  is expected to be bind-mounted; nothing persistent is ever baked into the image.
- `EXPOSE 62011` is documentation only; with host networking the port is bound directly on
  the host anyway.

`.dockerignore` excludes the data directory, docs, tests, scripts, `.git`, caches and logs
from the build context.

## docker-compose.yml (as shipped)

```yaml
services:
  athan:
    container_name: athan-system
    build: .
    restart: unless-stopped
    network_mode: host
    volumes:
      - ./data:/app/data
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
| Container name | `athan-system` | Stable name for logs and management. |
| `network_mode` | `host` | Required for Chromecast discovery — see below. |
| Restart policy | `unless-stopped` | The container (and therefore the app) comes back after host reboots. |
| Data mount | `./data` → `/app/data` | **One** mount holds everything persistent: `data/settings/`, `data/audio/`, `data/logs/`. Backing up one directory backs up the app. |
| `PORT` | `62011` | The app's HTTP port (dashboard, API, audio serving). |
| `LOG_LEVEL` | `INFO` | Verbosity of the `athan` logger. |
| Log rotation | json-file, 10 MB × 3 | Caps container stdout/stderr log growth. |

Since v1.3.2 the version-suffixed mounts of earlier releases
(`athan_settings_v13.json`, `logs_v13/`, `static_v13/audio/`) are **gone**: all runtime
state lives under a single `data/` directory, and the application creates it (with
`settings/`, `audio/` and `logs/` subdirectories) automatically on first start. If you
upgrade from v1.3.1 or older, carry your old data over with the migration utility — see
[upgrading.md](upgrading.md).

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
`http://<server-ip>:62011/audio/<file>`, the server's LAN IP must be reachable from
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
live in the bind-mounted `./data/` directory on the host. Back it up before upgrades — see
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