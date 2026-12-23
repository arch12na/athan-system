# Bare-metal (native Linux) installation

This guide covers running Athan System directly on Linux — no Docker required — as a
systemd service with a dedicated, unprivileged service account.

For the Docker deployment see [docker.md](docker.md); the quick-start version of these
steps lives in the [README](../README.md#method-2-native-linux-install-no-docker).

## When to use native vs Docker

| | Native | Docker |
|---|---|---|
| Best for | A dedicated Ubuntu/Debian machine or Raspberry Pi you want to run the app 24/7 | Anywhere you already run containers, or non-Debian distros |
| Dependencies | Python 3.10–3.12 + ffmpeg from apt | Everything baked into the image |
| Updates | `scripts/update.sh` (with backup + auto-rollback) | `git pull` + `docker compose up -d --build` |
| Isolation | Runs as its own unprivileged user | Container filesystem isolation |

Both deployments use the same application code, the same environment variables and the
same data layout (`ATHAN_DATA_DIR` with `settings/`, `audio/`, `logs/` inside).

## Supported platforms

**Targeted and verified:** Ubuntu Server/Desktop 22.04 and 24.04 (x86_64 and aarch64),
Debian 12, and Raspberry Pi OS (Bookworm, 32- and 64-bit) — the installer
checks for a Debian-based distro with apt and Python 3.10–3.12, and the CI pipeline
exercises the full native install flow in a clean Ubuntu 22.04 container.

**Not supported natively:** Debian 11 and Raspberry Pi OS Bullseye — they ship
Python 3.9, which is below the supported range (and end-of-life upstream). Use the
Docker deployment on those systems instead.

**Expected to work, not tested:** other Debian derivatives with apt (Linux Mint, Kali,
etc.) and ARM boards running compatible Raspberry Pi OS images. The installer will refuse
unsupported distros explicitly rather than fail obscurely.

**Known constraint:** Python **3.10–3.12**. The pinned `psutil==5.9.8` dependency has no
wheels for Python 3.13+, and the pinned `yt-dlp` release needs Python 3.10+, so
interpreters outside that range are rejected by the installer with instructions —
either install `python3.11`/`python3.12` (e.g. via deadsnakes) or use Docker.

## Directory layout

| Path | Contents | Ownership |
|------|----------|-----------|
| `/opt/athan-system/` | Application code + `.venv/` | `root:root` — the service cannot modify its own code |
| `/var/lib/athan-system/` | Persistent data: `settings/`, `audio/`, `logs/` (created on first startup) | `athan-system:athan-system` |
| `/etc/athan-system/athan-system.env` | `ATHAN_DATA_DIR`, `PORT`, `LOG_LEVEL`, `LOG_TO_FILE` — written by the installer, never overwritten afterwards | `root:athan-system`, mode 640 |
| `/etc/systemd/system/athan-system.service` | systemd unit | root |
| `/var/backups/athan-system/` | Timestamped data + code backups created by `update.sh` | root |

Only the data directory needs to be writable by the service; everything else stays
root-owned. The application never runs as root.

## Automated installation

From a git checkout of the repository:

```bash
sudo apt update
sudo apt install -y git
git clone https://github.com/arch12na/athan-system.git
cd athan-system
sudo bash scripts/install.sh
```

What the installer does, in order:

1. Verifies root, a Debian-based distro (apt) and a supported CPU architecture.
2. Installs prerequisites non-interactively: `python3`, `python3-venv`, `ffmpeg`, `curl`.
3. Validates that `python3` is 3.10–3.12 (with actionable advice otherwise).
4. Creates the system account `athan-system` (no login shell, no home directory).
5. Syncs the application code to `/opt/athan-system` (excluding `.git`, docs, tests).
6. Creates/refreshes `/opt/athan-system/.venv` and installs the pinned requirements with
   the venv's own pip (never `sudo pip`, never `--break-system-packages`).
7. Writes `/etc/athan-system/athan-system.env` **only if it does not already exist** —
   your edits are never overwritten by a re-run.
8. Sets ownership of the data directory, installs the systemd unit, enables and starts
   the service, then health-checks `http://127.0.0.1:62011/api/health` for up to 30
   seconds. On failure it prints the last 50 journal lines and exits non-zero.
9. Prints the dashboard URL (`http://<host-ip>:<port>/`) and the service-management
   commands.

The installer is idempotent: re-running it upgrades the code in place and restarts the
service if it was already running. It does not touch firewalls, router settings or any
unrelated service, and it never plays audio.

## Manual installation

Prefer to run every step yourself? The full command-by-command version is in a collapsible
section of the [README](../README.md#method-2-native-linux-install-no-docker) and mirrors
the installer exactly. The short version:

```bash
sudo apt update
sudo apt install -y python3 python3-venv ffmpeg curl git

sudo useradd --system --no-create-home --shell /usr/sbin/nologin athan-system

sudo git clone https://github.com/arch12na/athan-system.git /opt/athan-system
sudo chown -R root:athan-system /opt/athan-system

sudo -u athan-system python3 -m venv /opt/athan-system/.venv
sudo -u athan-system /opt/athan-system/.venv/bin/pip install -r /opt/athan-system/requirements.txt

sudo mkdir -p /var/lib/athan-system
sudo chown -R athan-system:athan-system /var/lib/athan-system

sudo mkdir -p /etc/athan-system
# create /etc/athan-system/athan-system.env with ATHAN_DATA_DIR, PORT, LOG_LEVEL, LOG_TO_FILE

sudo cp /opt/athan-system/scripts/athan-system.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now athan-system

curl http://localhost:62011/api/health
```

## Configuration

Edit `/etc/athan-system/athan-system.env`, then `sudo systemctl restart athan-system`:

```ini
ATHAN_DATA_DIR=/var/lib/athan-system
PORT=62011
LOG_LEVEL=INFO
LOG_TO_FILE=true
```

All application settings (location, timezone, calculation method, speakers, audio
choices, volume, schedule) are managed from the web dashboard and stored in
`/var/lib/athan-system/settings/athan_settings.json` — see
[configuration.md](configuration.md).

## Service management

```bash
sudo systemctl status athan-system        # status + recent log lines
sudo systemctl start athan-system
sudo systemctl stop athan-system
sudo systemctl restart athan-system       # after editing the env file
sudo systemctl disable athan-system       # stop starting at boot
sudo systemctl enable athan-system        # start at boot again
journalctl -u athan-system -f             # live logs
journalctl -u athan-system -n 100         # last 100 lines
```

The unit restarts the app automatically if it crashes (`Restart=on-failure`, 5 s delay)
and starts at boot. Hardening is deliberately conservative: `ProtectSystem=full` keeps
the OS tree read-only while the data directory stays writable, but `PrivateNetwork` and
`RestrictAddressFamilies` are intentionally **not** set so Chromecast mDNS/SSDP
discovery keeps working on the LAN.

## Network and firewall

The app binds port **62011** (configurable via `PORT`) on all interfaces. Chromecast
discovery and audio playback require the **server and the speaker to be on the same LAN
segment** (mDNS is not routed across subnets without a reflector). If you run a firewall,
allow inbound TCP on the port from your LAN only:

```bash
# ufw example (adjust the subnet to your LAN)
sudo ufw allow from 192.168.1.0/24 to any port 62011 proto tcp
```

The installer does not modify firewall rules — port opening is your decision.

## Updating

```bash
cd /path/to/athan-system-checkout
git fetch --tags
sudo bash scripts/update.sh              # latest release tag
sudo bash scripts/update.sh v1.3.2       # or a specific tag
```

The updater backs up the data directory **and** the current code to
`/var/backups/athan-system/` before touching anything, requires a clean git working tree,
verifies the new checkout before stopping the service, and **automatically rolls back**
the code (and restarts) if the update or health check fails. On success it prints manual
rollback commands.

## Upgrading from v1.3.1 or older

If your existing install predates v1.3.2 (settings file next to the controller, audio in
`static/audio/`), migrate it into the new layout first:

```bash
# from the v1.3.2 checkout; --data-dir is the live data directory
sudo python3 scripts/migrate.py --source /path/to/old/install \
    --data-dir /var/lib/athan-system --dry-run
sudo python3 scripts/migrate.py --source /path/to/old/install \
    --data-dir /var/lib/athan-system
```

Full details and all flags: [upgrading.md](upgrading.md#migrating-from-v131-or-older).

## Uninstalling

```bash
sudo bash scripts/uninstall.sh               # keeps ALL data and config
sudo bash scripts/uninstall.sh --purge-data  # also deletes data + config (asks for confirmation)
sudo bash scripts/uninstall.sh --remove-user # also deletes the service account
```

By default the uninstaller stops and disables the service, removes the unit file and the
`/opt/athan-system` tree, and **preserves** `/var/lib/athan-system` (settings, audio,
logs) and `/etc/athan-system`. Purging data requires typing `DELETE` at the prompt (or
`--yes-i-know` for non-interactive use). No packages are removed automatically.

## Backup and restore

Everything you care about is in two directories:

```bash
# back up
sudo tar -czf athan-backup-$(date +%F).tar.gz \
    /var/lib/athan-system /etc/athan-system

# restore (stop the service first, keep the code install)
sudo systemctl stop athan-system
sudo rm -rf /var/lib/athan-system /etc/athan-system
sudo tar -xzf athan-backup-YYYY-MM-DD.tar.gz -C /
sudo chown -R athan-system:athan-system /var/lib/athan-system
sudo chown root:athan-system /etc/athan-system/athan-system.env
sudo chmod 640 /etc/athan-system/athan-system.env
sudo systemctl start athan-system
```

## Troubleshooting

See the native (systemd) section of [troubleshooting.md](troubleshooting.md#native-systemd-service-problems)
for a symptom table: failed service start, repeated restarts, permission errors,
unreachable dashboard and Chromecast discovery issues.