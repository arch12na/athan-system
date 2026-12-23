# Athan System

[![CI](https://github.com/arch12na/athan-system/actions/workflows/ci.yml/badge.svg)](https://github.com/arch12na/athan-system/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/arch12na/athan-system)](https://github.com/arch12na/athan-system/releases)
[![Python 3.10–3.12](https://img.shields.io/badge/python-3.10%20--%203.12-blue.svg)](https://www.python.org/downloads/)
[![Docker](https://img.shields.io/badge/docker-ready-blue.svg)](docs/docker.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Athan System is a self-hosted Islamic prayer time calculator with Google
Home / Chromecast integration. It computes the five daily prayer times for
your location and automatically plays the call to prayer (athan) on your
speakers. Everything runs on your own machine — no cloud services, no
accounts.

> This project was created with the assistance of AI, with the intent of
> helping the Muslim community maintain daily prayers using modern,
> self-hosted technology.

## Screenshots

| Dashboard | Settings |
|---|---|
| ![Dashboard — horizon countdown, Hijri date and today's prayer times](docs/screenshots/dashboard.png) | ![Settings — location, calculation method, audio and speaker configuration](docs/screenshots/settings.png) |

| Mobile | Nighttime |
|---|---|
| ![Mobile dashboard](docs/screenshots/mobile.png) | ![Nighttime dashboard — moon and night sky path with countdown to Fajr](docs/screenshots/night.png) |

## Features

- **Automatic prayer times** — self-contained astronomical calculation
  (no internet required at runtime): ISNA, Muslim World League, Egyptian,
  Karachi, Tehran and Jafari methods, with timezone and DST handling.
- **Athan playback on Google Home / Chromecast** — devices are discovered
  on your local network by name; volume is enforced before every playback;
  per-prayer audio selection, including a random mode.
- **Your own audio** — upload MP3/WAV/M4A/AAC/OGG files (up to 50 MB each,
  500 MB total) or download audio from YouTube (yt-dlp + ffmpeg).
- **Horizon countdown dashboard** — day/night visualization with a live
  countdown to the next prayer, prayer timeline, and Gregorian + Hijri
  dates. Dark "Midnight Gold" theme, responsive down to phone width.
- **Two ways to install** — Docker Compose, or a native Linux install with
  systemd (no Docker required).
- **One directory of persistent data** — settings, audio and logs all live
  under a single data directory; back up that one directory and you have
  backed up the whole application.
- **Health monitoring** — memory, disk and audio-storage checks with
  automatic recovery, rotating logs.

> **Accuracy note:** prayer times are computed locally with astronomical
> formulas. Dhuhr starts from a 12:00 solar-noon baseline corrected for
> longitude and the equation of time (no safety margin is added), and
> Maghrib is fixed at sunset + 3 minutes — these are approximations. Please
> verify against your local mosque's timetable.

> **No audio is bundled** with this project. Downloading audio from YouTube
> may violate YouTube's Terms of Service and/or copyright law in your
> jurisdiction. You are responsible for the audio you add; the preferred
> option is recordings you own or have the right to use.

## Contents

- [Requirements](#requirements)
- [Installation](#installation)
  - [Method 1: Docker Compose (recommended)](#method-1-docker-compose-recommended)
  - [Method 2: Native Linux install (no Docker)](#method-2-native-linux-install-no-docker)
  - [Upgrading from v1.3.1 or older](#upgrading-from-v131-or-older)
- [Initial configuration](#initial-configuration)
- [Updating](#updating)
- [Backup and restore](#backup-and-restore)
- [Troubleshooting](#troubleshooting)
- [Documentation](#documentation)
- [Contributing](#contributing)
- [Security](#security)
- [License](#license)
- [Acknowledgments](#acknowledgments)

## Requirements

- **Operating system:** Linux (tested with Debian 12 and Ubuntu; Docker also
  works on Docker-capable systems including Raspberry Pi OS).
- **Docker method:** Docker Engine with the Compose plugin
  ([official installation instructions](https://docs.docker.com/engine/install/)).
- **Native method:** Ubuntu 22.04+/Debian 12+/Raspberry Pi OS (Bookworm),
  Python **3.10–3.12**, and `ffmpeg` (only needed for YouTube downloads).
  Python 3.13+ is not supported yet (a pinned dependency has no wheels for
  it).
- **Network:** the server and your Chromecast/Google Home devices must be on
  the **same local network**. The app has no authentication — see
  [Security](#security).

## Installation

### Method 1: Docker Compose (recommended)

**1. Install Docker** (skip if already installed) — follow the
[official Docker installation guide](https://docs.docker.com/engine/install/)
for your distribution, then verify:

```bash
docker --version
docker compose version
```

**2. Download and start Athan System:**

```bash
git clone https://github.com/arch12na/athan-system.git
cd athan-system
docker compose up -d --build
```

**3. Verify it is running:**

```bash
docker compose ps                # status should be "running"
docker compose logs -f           # application logs (Ctrl+C to stop viewing)
curl http://localhost:62011/api/health
```

**4. Open the dashboard** at `http://localhost:62011` — or from another
device, `http://<server-ip>:62011` (find the server IP with
`hostname -I | awk '{print $1}'`).

**Common commands:**

```bash
docker compose stop              # stop
docker compose start             # start again
docker compose restart           # restart
docker compose down              # stop and remove the container
docker compose pull && docker compose up -d --build   # update (see Updating)
```

Your settings, audio and logs are stored in the `data/` directory next to
`docker-compose.yml` and survive updates and restarts.

> The compose file uses **host networking** so Chromecast devices can be
> discovered via mDNS/SSDP.

### Method 2: Native Linux install (no Docker)

Docker is **not required**. On a fresh Ubuntu/Debian system (install git if
needed), the whole installation is:

```bash
sudo apt update
sudo apt install -y git
git clone https://github.com/arch12na/athan-system.git
cd athan-system
sudo bash scripts/install.sh
```

The installer installs system packages and `ffmpeg`, creates a dedicated
unprivileged `athan-system` service account, sets up a Python virtual environment
in `/opt/athan-system`, stores persistent data in `/var/lib/athan-system`,
installs and enables a systemd service, and verifies the application is
healthy. It is safe to re-run. It does not open firewall ports or change
network settings.

<details>
<summary><b>Manual installation (every step, for those who prefer not to run the installer)</b></summary>

Requires Python 3.10–3.12 (`python3 -V`; on newer Ubuntu releases install
`python3.11` or `python3.12` first, e.g. from deadsnakes, and use it below).
These commands mirror exactly what `scripts/install.sh` does:

```bash
# 1. System packages (Debian 12 / Ubuntu 22.04+)
sudo apt update
sudo apt install -y python3 python3-venv ffmpeg curl git

# 2. Dedicated unprivileged service account (no login, no home)
sudo useradd --system --no-create-home --shell /usr/sbin/nologin athan-system

# 3. Application code in /opt (root-owned; read-only at runtime)
sudo git clone https://github.com/arch12na/athan-system.git /opt/athan-system
sudo chown -R root:athan-system /opt/athan-system

# 4. Python virtual environment + dependencies (venv's own pip; never sudo pip)
sudo -u athan-system python3 -m venv /opt/athan-system/.venv
sudo -u athan-system /opt/athan-system/.venv/bin/pip install -r /opt/athan-system/requirements.txt

# 5. Persistent data directory (owned by the service account)
sudo mkdir -p /var/lib/athan-system
sudo chown -R athan-system:athan-system /var/lib/athan-system

# 6. Environment configuration (created only if absent)
sudo mkdir -p /etc/athan-system
if [ ! -f /etc/athan-system/athan-system.env ]; then
  sudo tee /etc/athan-system/athan-system.env >/dev/null <<'EOF'
ATHAN_DATA_DIR=/var/lib/athan-system
PORT=62011
LOG_LEVEL=INFO
LOG_TO_FILE=true
EOF
fi
sudo chown root:athan-system /etc/athan-system/athan-system.env
sudo chmod 640 /etc/athan-system/athan-system.env

# 7. systemd service (the repo ships a template)
sudo cp /opt/athan-system/scripts/athan-system.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now athan-system
```

Verify with `systemctl status athan-system` and
`curl http://localhost:62011/api/health`.

</details>

**Service management:**

```bash
sudo systemctl status athan-system       # status
sudo systemctl start athan-system        # start
sudo systemctl stop athan-system         # stop
sudo systemctl restart athan-system      # restart
sudo systemctl disable athan-system      # disable startup at boot
sudo systemctl enable athan-system       # re-enable startup at boot
sudo journalctl -u athan-system -f       # live logs
```

The dashboard is at `http://localhost:62011` (or `http://<server-ip>:62011`
from other devices; find the IP with `hostname -I | awk '{print $1}'`).

**Uninstall:**

```bash
sudo bash scripts/uninstall.sh             # removes service + /opt, KEEPS your data
sudo bash scripts/uninstall.sh --purge-data  # also deletes data + config (asks for confirmation)
```

### Upgrading from v1.3.1 or older

Versions up to v1.3.1 stored settings and audio in version-specific files
and directories. v1.3.2 unifies them under `data/`. Your existing data is
**not lost** — migrate it with the included utility (a backup is created
automatically, and a dry-run mode previews everything first):

```bash
python3 scripts/migrate.py --source /path/to/your/old/install --dry-run
python3 scripts/migrate.py --source /path/to/your/old/install
```

Full instructions, including for Docker upgrades with the old bind mounts:
[docs/upgrading.md](docs/upgrading.md).

## Initial configuration

1. **Open the dashboard** at `http://<server-ip>:62011`.
2. **Set your location** — search by city/country (geocoding needs internet
   access once), or enter coordinates manually.
3. **Set your timezone** (e.g. `America/New_York`, `Europe/Istanbul`).
4. **Choose a calculation method** that matches your local convention
   (Muslim World League is a common default).
5. **Add audio** — upload your athan recordings, or download from YouTube
   (see the disclaimer above). Assign a file to each prayer, or choose
   random selection.
6. **Discover your speaker** — use the speaker refresh button in Settings;
   your Chromecast/Google Home group appears in the dropdown once found.
   Test the connection from the interface.
7. **Save settings**, then use the manual "play" button once to confirm
   audio plays on your speaker before leaving it on automatic schedule.

Full reference: [docs/configuration.md](docs/configuration.md).

## Updating

**Docker:**

```bash
cd athan-system
git pull
docker compose up -d --build
```

Your `data/` directory is untouched by updates.

**Native install:**

```bash
cd athan-system
sudo bash scripts/update.sh            # update to the latest release tag
sudo bash scripts/update.sh v1.3.2     # or pin a specific tag
```

The updater backs up your data directory first and verifies the service is
healthy afterwards; it tells you how to roll back if anything fails.

## Backup and restore

Everything persistent lives in **one directory**:

| Install | Data directory |
|---|---|
| Docker Compose | `./data` (next to `docker-compose.yml`) |
| Native systemd | `/var/lib/athan-system` |

**Back up** (stop the app first for a fully consistent copy):

```bash
tar -czf athan-backup-$(date +%F).tar.gz -C /path/to/parent data
# native example:
sudo tar -czf athan-backup-$(date +%F).tar.gz -C /var/lib athan-system
```

**Restore** to a fresh install of the same version: stop the app, replace
the contents of the data directory with the backup, start the app.

## Troubleshooting

Quick answers for the most common issues:

- **Speaker not found** — the server and speakers must be on the same LAN;
  Docker must use host networking (the shipped compose file does).
- **Silent playback** — check the volume setting and that the cast device is
  not playing something else.
- **Port already in use** — set a different `PORT` (Docker: edit
  `docker-compose.yml`; native: edit the service unit's environment).
- **Prayer times look wrong** — check timezone and calculation method first.

Detailed guides: [docs/troubleshooting.md](docs/troubleshooting.md) and
[docs/faq.md](docs/faq.md).

## Documentation

| Document | Contents |
|---|---|
| [docs/installation.md](docs/installation.md) | Installation overview and choosing a method |
| [docs/docker.md](docs/docker.md) | Docker Compose deployment in detail |
| [docs/bare-metal.md](docs/bare-metal.md) | Native Linux / systemd installation in detail |
| [docs/configuration.md](docs/configuration.md) | Settings file, environment variables, audio |
| [docs/upgrading.md](docs/upgrading.md) | Updating and migrating from older versions |
| [docs/troubleshooting.md](docs/troubleshooting.md) | Diagnosing common problems |
| [docs/architecture.md](docs/architecture.md) | How the application works internally |
| [docs/faq.md](docs/faq.md) | Frequently asked questions |
| [CHANGELOG.md](CHANGELOG.md) | Release history |

## Contributing

Contributions are welcome — please read [CONTRIBUTING.md](.github/CONTRIBUTING.md)
and the [Code of Conduct](.github/CODE_OF_CONDUCT.md) first.

## Security

The application has **no authentication** and is designed for a trusted
home network. With Docker host networking it listens directly on the host.
Do not expose port 62011 to the internet. Report vulnerabilities privately
per [SECURITY.md](SECURITY.md).

## License

This project is licensed under the **MIT License** — see [LICENSE](LICENSE).

## Acknowledgments

- **AI assistance**: this project was developed with the help of AI
  technology.
- **The Islamic community**, for inspiration and feedback.
- **Open source libraries**: Flask, pychromecast, APScheduler, yt-dlp,
  hijridate, psutil and pytz.

---

<div align="center">
  <b>May this project help you and your family maintain the beautiful practice
  of daily prayers.</b>
</div>

<div align="center">
  <b>Athan System — Connecting Technology with Faith</b>
</div>
