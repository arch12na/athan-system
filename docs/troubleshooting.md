# Troubleshooting

This page covers issues grounded in how Athan System actually works: local Chromecast
discovery over the LAN, HTTP audio serving to the cast device, yt-dlp downloads, upload
limits, and the built-in health monitor. For general setup questions see
[installation.md](installation.md); for settings semantics see
[configuration.md](configuration.md).

Start by checking the logs:

- Docker: `docker compose logs -f`, plus `data/logs/athan.log` and `data/logs/health.log`
  on the host.
- Bare-metal: `/var/lib/athan-system/logs/athan.log` and `/var/lib/athan-system/logs/health.log`,
  plus `journalctl -u athan-system -n 100`.

Live status is also available at `GET /api/health`.

---

## No Chromecast devices found

The app discovers speakers by broadcasting mDNS/SSDP queries and filtering by the
device-group name in your settings (`cast_name`). Discovery failures are almost always
network-topology problems:

1. **Same LAN.** The server and the speaker must be on the same Layer-2 network. Guest
   networks, VLANs, Wi-Fi client isolation and mesh "guest" modes commonly block multicast.
2. **Host networking (Docker).** Chromecast discovery does not work through Docker's
   bridge network. The shipped compose file uses `network_mode: host` for this reason —
   if you customized the compose file, do not switch back to bridge. See
   [docker.md](docker.md#why-host-networking).
3. **Firewall.** Allow mDNS/SSDP (UDP 5353) and the app port (TCP 62011) on the server.
4. **Device group name must match exactly.** `cast_name` in settings must equal the name
   of the Google Home speaker group (not an individual device's name). Use the UI's
   available-casts list / connection test to see the group names the server actually
   discovers, and copy the name from there.
5. **Restart the speaker and the app** if the group was renamed recently — connections are
   cached for a few minutes.

## Audio plays silent or very low

Playback goes through a volume-enforcement step: before every cast the app sets the device
volume to the configured `athan_volume` (0–100), with up to 3 retries and verification.

1. Check `athan_volume` in the settings UI — a low value (e.g. 15) is enforced on the
   device every time, even if you raise the volume with the Google Home app afterwards.
   The app re-applies its value at each prayer, so configure it to what you actually want.
2. If enforcement failed, the app logs a warning and proceeds at the device's current
   volume — check `athan.log` for "Could not enforce volume".
3. Confirm the device itself is not muted or grouped incorrectly in the Google Home app.

## Cast device cannot reach the audio URL

The server does not push audio bytes to the speaker; it tells the speaker to fetch a file
over HTTP:

```
http://<server-ip>:62011/audio/<file>
```

If the speaker cannot reach that URL, playback stalls or fails silently. Check:

1. The server's LAN IP is correct and stable (DHCP reservations help).
2. Port 62011 is open **from the LAN** — a host firewall that blocks inbound connections
   from the speaker's subnet will break playback while the dashboard still works from your
   own machine.
3. You did not change `PORT` without updating firewall rules; the audio URL always uses
   the configured port.
4. The audio file exists in the data directory's `audio/` subfolder (`data/audio/` on the
   host in Docker, `/var/lib/athan-system/audio/` natively) — "random" per-prayer
   selection fails when the directory is empty.

## YouTube download fails (HTTP 403)

The download feature uses yt-dlp and already sends browser-like HTTP headers and prefers
m3u8/HLS formats specifically to work around YouTube 403 / "page needs reload" errors.
If it still fails:

1. **Update yt-dlp.** YouTube changes frequently; an old pinned yt-dlp version is the most
   common cause. Install a newer release:

   ```bash
   pip install -U yt-dlp
   ```

   (In Docker, rebuild the image after bumping the version in `requirements.txt`.)
2. Confirm `ffmpeg` is installed on the host/container — downloads and format merging
   require it.
3. The download is also rejected up front if the audio directory is at/over the 500 MB
   total limit — delete unused files or check `GET /api/health`.

> Reminder: downloading audio from YouTube may violate YouTube's Terms of Service and/or
> copyright law in your jurisdiction. Use of this feature is at your own risk; see
> [faq.md](faq.md#is-any-athan-audio-included).

## Upload rejected

Uploads are validated against hard limits (v1.3.2):

| Condition | Response |
| --------- | -------- |
| Request body larger than 52 MB (50 MB file + multipart overhead) | HTTP 413 (JSON error), before the endpoint runs |
| File larger than 50 MB after decoding | HTTP 400 "File too large" (the saved copy is removed) |
| Upload would push the audio directory over 500 MB total | HTTP 413 "Audio storage full" (the saved copy is removed) |
| Extension not in `mp3, wav, m4a, aac, ogg` | HTTP 400 "File type not allowed" |
| File with the same name already exists | HTTP 400 "already exists" |

> In v1.3.1 a Flask request-size limit of 16 MB silently capped web uploads far below the
> advertised 50 MB. v1.3.2 raises the request limit to 52 MB so a 50 MB file plus
> multipart overhead fits, and both limit responses are JSON.

Filenames are sanitized on upload. To fix a size rejection, delete old files from the
audio library in the UI, or re-encode the file smaller.

## The app restarts itself (health monitor)

A background health check runs every 5 minutes and can restart the application when a
resource limit is exceeded. Look for entries in `data/logs/health.log`
(`./data/logs/health.log` in Docker, `/var/lib/athan-system/logs/health.log` natively):

| Symptom in log | Cause | What to do |
| -------------- | ----- | ---------- |
| "Memory usage critical" | RSS over 500 MB | Unusual; restart is intentional. Report it with log excerpts (redacted) per [CONTRIBUTING.md](../.github/CONTRIBUTING.md). |
| "Open files critical" | More than 900 file descriptors | Same as above. |
| "Disk space warning/critical" | Root filesystem ≥90% used (warnings start at 80%) | Free disk space on the host. |
| "Audio storage exceeded" | Audio directory over 500 MB | Delete audio files you no longer need. |

Check current values at any time with `GET /api/health`, which reports memory, disk
(`total_gb`, `used_gb`, `free_gb`, `percent_used`) and audio storage
(`total_mb`, `file_count`, `max_total_mb`).

## Prayer times look wrong

Prayer times are computed **locally** by astronomical formulas. Before assuming a bug,
check the inputs:

1. **Calculation method.** Fajr/Isha angles differ between authorities (ISNA 15/15, MWL
   18/17, Egyptian 19.5/17.5, Karachi 18/18, Tehran 17.7/14, Jafari 16/14). Pick the
   method your local mosques follow — see
   [faq.md](faq.md#which-calculation-method-should-i-choose).
2. **Timezone.** The `timezone` setting drives both calculation and scheduling. A wrong
   IANA timezone shifts every prayer time.
3. **Coordinates.** Verify latitude/longitude (the UI's coordinate lookup can re-fill
   them).
4. **Known approximations.** Dhuhr starts from a **12:00 solar-noon baseline** (corrected
   for longitude/equation of time, with no safety margin) and Maghrib is **sunset + 3 minutes**. Small offsets of a minute or two
   against your local schedule are expected; verify against your local mosque.

If a prayer never casts even though the time looks right: confirm its `enabled_prayers`
flag is on, that the job appears in `athan.log` ("Scheduled ..."), and that audio files
exist for the selected prayers (including "random" selections).

## Native (systemd) service problems

| Symptom | What to check |
| ------- | ------------- |
| `systemctl status athan-system` shows the service failed | `journalctl -u athan-system -n 100` — the app prints a startup error (e.g. data directory not writable) |
| Service starts then restarts repeatedly | Check the data directory is owned by `athan-system` (`sudo chown -R athan-system:athan-system /var/lib/athan-system`) and `PORT` in `/etc/athan-system/athan-system.env` is not already used by another service (`sudo ss -tlnp | grep 62011`) |
| "Permission denied" in the log for settings, audio or logs | The `ATHAN_DATA_DIR` in the env file does not point at a directory writable by `athan-system` |
| Dashboard unreachable from other devices | The host firewall is not allowing inbound TCP on the configured port from your LAN; verify with `curl http://<server-ip>:62011/api/health` from another machine |
| Service works from `localhost` but Chromecast devices are not found | mDNS needs host-level network access — the native service runs on the host network; a VM/container without LAN access cannot discover cast devices |

The installer leaves the service enabled after a failed health check so the log stays
available for inspection. See [bare-metal.md](bare-metal.md) for the full native
installation and layout reference.

## Next steps

- [configuration.md](configuration.md) — settings reference
- [docker.md](docker.md) — networking and mount details
- [bare-metal.md](bare-metal.md) — native Linux installation in detail
- [architecture.md](architecture.md) — how playback and scheduling work internally
- [../SECURITY.md](../SECURITY.md) — reporting security issues privately