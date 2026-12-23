# Installation

Athan System is a self-hosted prayer-time notifier. It calculates the five daily prayer
times (plus sunrise/sunset) for your location, serves a web dashboard, and casts the athan
audio to a Chromecast/Google Home speaker group at each prayer time. There is no database:
all state lives in a single JSON settings file inside the unified data directory (v1.3.2+).

Two installation methods are supported:

| Method | Best for | Docs |
| ------ | -------- | ---- |
| Docker Compose (recommended) | Linux servers / NAS boxes, quickest setup | [docker.md](docker.md) |
| Native Linux (systemd, no Docker) | Servers, mini PCs, Raspberry Pi; first-class since v1.3.2 | [bare-metal.md](bare-metal.md) |

For deployment details see [configuration.md](configuration.md), and for common problems
see [troubleshooting.md](troubleshooting.md).

---

## Choosing a method

- **Use Docker** if you already run Docker, or want the fastest setup and easy
  updates (`git pull && docker compose up -d --build`).
- **Use the native install** if you prefer systemd services and standard Linux
  locations (`/opt/athan-system`, `/var/lib/athan-system`), or cannot run Docker.
  The one-command installer (`sudo bash scripts/install.sh`) handles everything:
  packages, virtual environment, service account, systemd unit, and a health check.

Either way the requirements are the same: a Chromecast or Google Home speaker (or speaker
group) on the **same LAN** as the server; network access for Chromecast discovery
(mDNS/SSDP); Python **3.10–3.12** (native install — the Docker image uses 3.11); and
`ffmpeg` **only if** you want the built-in YouTube download feature (see the disclaimer in
[faq.md](faq.md)).

The application listens on port **62011** by default. Make sure it is reachable from your
speaker group, because the server serves the audio file to the cast device over HTTP at
`http://<server-ip>:62011/audio/<file>`.

---

## Native installation (summary)

On a fresh Ubuntu/Debian/Raspberry Pi OS (Bookworm) system:

```bash
sudo apt update
sudo apt install -y git
git clone https://github.com/arch12na/athan-system.git
cd athan-system
sudo bash scripts/install.sh
```

Then open `http://<server-ip>:62011`. The installer creates a dedicated unprivileged
`athan` account, a virtual environment in `/opt/athan-system/.venv`, persistent data in
`/var/lib/athan-system`, and installs/enables/starts the `athan-system` systemd service.
It is safe to re-run and does not change firewall or network settings.

Full step-by-step details, the manual installation procedure, and service management:
[bare-metal.md](bare-metal.md).

> **Port note:** from v1.1 onward the port is read from the `PORT` environment variable
> (default `62011`). The original v1.0 release had port `8080` hardcoded. See
> [upgrading.md](upgrading.md).

> **Environment:** `LOG_LEVEL` (default `INFO`) and `LOG_TO_FILE` (default `true`) control
> application logging to `logs/athan.log` in the data directory and stdout. See
> [configuration.md](configuration.md#environment-variables).

---

## Docker quick start

1. Clone the repository and enter the project directory:

   ```bash
   git clone https://github.com/arch12na/athan-system.git
   cd athan-system
   ```

2. Build and start the container (the app creates its data directory automatically):

   ```bash
   docker compose up -d --build
   ```

3. Verify and open the dashboard:

   ```bash
   docker compose ps
   curl http://localhost:62011/api/health
   ```

   Then open `http://localhost:62011`.

The shipped `docker-compose.yml` uses **host networking**. This is deliberate: Chromecast
discovery relies on mDNS/SSDP, which does not work through Docker's NAT'd bridge network.
The trade-off is that the app is exposed on all host interfaces on the LAN **without
authentication** — restrict access with your firewall as described in
[../SECURITY.md](../SECURITY.md) and [docker.md](docker.md).

All runtime data lives in `./data/` on the host: `data/settings/athan_settings.json`,
`data/audio/`, and `data/logs/` (`athan.log` and `health.log`, both rotating at 10 MB
with backups). Backing up `./data/` backs up everything.

---

## First-run setup

1. **Settings** — in the web UI, set your location (use the built-in coordinate lookup),
   timezone, calculation method, and the name of your Chromecast/Google Home speaker group.
2. **Audio library** — no audio is bundled. Either upload your own athan files
   (mp3/wav/m4a/aac/ogg; 50 MB per file, 500 MB total audio cap) or use the YouTube
   download feature (see the terms-of-service disclaimer in [faq.md](faq.md)).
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

- **Docker:** `docker compose down` (your settings, audio and logs persist in `./data/`;
  remove that directory manually if you want a full clean).
- **Native:** `sudo bash scripts/uninstall.sh` removes the service and `/opt/athan-system`
  but **keeps** `/var/lib/athan-system` and `/etc/athan-system` (settings, audio, logs,
  environment config). Add `--purge-data` (requires typing `DELETE` at the prompt) to
  delete the data and config directories too.

## Next steps

- [bare-metal.md](bare-metal.md) — native Linux installation in detail
- [docker.md](docker.md) — the Dockerfile and Compose file explained
- [configuration.md](configuration.md) — settings file schema and environment variables
- [architecture.md](architecture.md) — how the application fits together
- [troubleshooting.md](troubleshooting.md) — diagnosis for common issues
- [../README.md](../README.md) — project overview