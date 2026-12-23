# Athan System — native installation scripts (v1.3.2)

Scripts for a system-wide (native) install on Ubuntu 22.04/24.04, Debian 11/12
and Raspberry Pi OS. All are idempotent-ish, safe to re-run, and must be
executed with root privileges.

## What each script does

| Script              | Purpose |
|---------------------|---------|
| `athan-system.service` | systemd unit template (installed to `/etc/systemd/system/`). Conservative hardening; mDNS/Chromecast discovery keeps working. |
| `install.sh`        | Full installer: checks OS/arch/Python (3.10–3.12), installs prerequisites (python3, python3-venv, ffmpeg, curl), creates the `athan-system` service user, syncs code to `/opt`, builds the venv, writes config **only if absent**, enables + starts the service, health-checks `/api/health`, prints the dashboard URL. |
| `update.sh`         | Updater: checks out a tag (argument, else newest `v*` tag on origin), backs up data **and** code to `/var/backups/athan-system/`, stops the service, syncs code, refreshes the venv, restarts, health-checks — and **auto-rolls back** the code on any failure. Prints manual rollback commands on success. |
| `uninstall.sh`      | Removes service, unit file and `/opt/athan-system`. **Preserves** data and config by default; `--purge-data` (plus typed `DELETE` confirmation or `--yes-i-know`) removes them too. `--remove-user` deletes the service account. |

## Invocation

Run from a checkout of the repository:

```bash
# Install (or re-run to upgrade in place)
sudo bash scripts/install.sh

# Update to the latest release tag (or a specific one)
sudo bash scripts/update.sh
sudo bash scripts/update.sh v1.3.2

# Uninstall (keeps data + config)
sudo bash scripts/uninstall.sh
```

## Target layout

| Path | Contents | Ownership |
|------|----------|-----------|
| `/opt/athan-system/` | App code (`app/`, `requirements.txt`) + `.venv/` | `root:root` (service cannot modify itself) |
| `/var/lib/athan-system/` | Persistent data: `settings/`, `audio/`, `logs/` (created by the app) | `athan-system:athan-system` |
| `/etc/athan-system/athan-system.env` | `ATHAN_DATA_DIR`, `PORT`, `LOG_LEVEL`, `LOG_TO_FILE` — never overwritten by re-runs | `root:athan-system`, mode 640 |
| `/etc/systemd/system/athan-system.service` | systemd unit | root |
| `/var/backups/athan-system/` | Timestamped data + code backups made by `update.sh` | root |

Service management:

```bash
systemctl status athan-system
sudo systemctl restart athan-system
journalctl -u athan-system -f
```

Dashboard: `http://<host-ip>:62011/` (port configurable in the env file).

## Notes

- **Python 3.10–3.12 is required**: the pinned `psutil==5.9.8` has no wheels
  for newer interpreters. On newer systems install `python3.11`/`python3.12`
  or use Docker.
- **Docker remains an equally supported alternative.** The repo's
  `Dockerfile` and `docker-compose.yml` deploy the same app with the same
  environment variables and are the recommended route on unsupported
  distros/Pythons or when you prefer container isolation.
- The app has no authentication; keep port 62011 on the trusted LAN only
  (see `SECURITY.md`).