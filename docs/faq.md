# Frequently Asked Questions

## Is any athan audio included?

**No.** No audio files ship with the project — every release tree has an empty audio
directory. You supply the audio yourself, in one of two ways:

1. **Upload your own files** through the web UI (mp3, wav, m4a, aac, ogg). The audio
   directory is capped at 500 MB total; note that web uploads above 16 MB are currently
   rejected by the server's global request-size limit despite the endpoint's larger
   50 MB per-file check (see [troubleshooting.md](troubleshooting.md#upload-rejected)).
2. **Download from YouTube** with the built-in yt-dlp feature.

> **Disclaimer for the YouTube feature:** downloading audio from YouTube may violate
> YouTube's Terms of Service and/or copyright law in your jurisdiction. You are solely
> responsible for what you download and how you use it. The software is provided as-is,
> with no warranty of any kind. Prefer obtaining athan recordings you have the right to
> use.

Each prayer can be mapped to a specific file or to `"random"`, which picks a random file
from the audio library at playback time.

## Does it need internet access after setup?

**Mostly not.** The prayer-time math is fully local — self-contained astronomical
formulas, no prayer-time API is contacted, and the dashboard and casting work on a LAN
with no internet. Internet is needed only for:

- the coordinate lookup feature (geocoding, with a web-API fallback), and
- the YouTube download feature.

## Why does Docker use host networking?

Chromecast/Google Home discovery relies on mDNS/SSDP multicast, which does not work
through Docker's NAT'd bridge network — with bridge mode the app finds zero speakers.
Host networking puts the container on the host's network stack so discovery works. This
was introduced in v1.2.

The trade-off: the app is then bound on **all host interfaces without authentication**.
Do not expose it to the internet; restrict access with firewall rules as described in
[../SECURITY.md](../SECURITY.md) and [docker.md](docker.md).

## Can I change the port?

Yes — from v1.1 onward the port comes from the `PORT` environment variable (default
`62011`; the original v1.0 had 8080 hardcoded). In Docker, edit `PORT` in the
`environment:` block of `docker-compose.yml` and recreate the container. Note two things:

- With host networking there is no `ports:` mapping — `PORT` is the port bound directly on
  the host.
- The cast device fetches audio from `http://<server-ip>:<PORT>/audio/<file>`, so
  update firewall rules to match.

## Is there authentication?

**No.** The web interface and REST API are unauthenticated by design, intended for a
trusted home/local network. Anyone who can reach the port can read settings and control
playback. See [../SECURITY.md](../SECURITY.md) for the security policy and for how to put
the app behind an authenticating reverse proxy or firewall it.

## Which calculation method should I choose?

The app supports six authorities, which differ only in the sun-depression angles used for
Fajr and Isha:

| Method | Fajr / Isha | Commonly used by |
| ------ | ----------- | ---------------- |
| ISNA | 15° / 15° | Many North American mosques and organizations |
| Muslim World League | 18° / 17° | Islam Online, MWL-affiliated bodies, parts of Europe |
| Egyptian | 19.5° / 17.5° | Egyptian General Authority of Survey, Africa |
| Karachi | 18° / 18° | University of Islamic Sciences, South Asia, Bangladesh, India |
| Tehran | 17.7° / 14° | Institute of Geophysics, University of Tehran, Iran |
| Jafari | 16° / 14° | Ja'afari (Shia) jurisprudence convention |

Local convention varies — the "right" answer is whichever method your local mosque or
community follows. Sunrise/sunset, the Dhuhr approximation and the Maghrib convention are
the same in all methods. If you are unsure, ask your local mosque or compare a few days
against a trusted local timetable.

## Does it support Windows?

Plainly: **v1.1+ is Docker/Linux-focused.** The original v1.0 release shipped a separate
`windows/` package, but it is an older snapshot (an earlier controller without health
monitoring or connection caching), and no later release ships Windows support files. You
can in principle run `athan_controller.py` on Windows with Python and Docker Desktop, but
it is not a tested or supported configuration — the supported path is Docker on Linux.

## Can I run multiple locations?

**One settings file per instance.** A single instance serves one location, one timezone
and one cast group. To cover a second location (home + mosque, two houses, a second
country), run a second instance — for example a second container with its own settings
file and its own `PORT` — each with its own speaker group. See
[docker.md](docker.md) for how the version-suffixed mount names let instances stay
separate.

## Is there Hijri date support?

Yes, since v1.3. The dashboard shows a dual Gregorian/Hijri date card, converted with the
`hijridate` Python package. (The Hijri calendar conversion follows the library's default
calendar; the app does not let you select a specific calendar convention.)

## How accurate are the prayer times?

Good for daily use, but they are **approximations** in two places, stated honestly:

- **Dhuhr uses a solar-noon baseline** (12:00 corrected for longitude and the equation
  of time) with no safety margin added, so Dhuhr can be a minute or so off your local
  timetable.
- **Maghrib = sunset + 3 minutes.** Some communities use a different offset (or a different
  Isha/Maghrib relationship); this is a fixed convention here.

Everything else — Fajr/Isha by per-method sun angles, sunrise/sunset at −0.8333°, Shafi
Asr — follows standard astronomical formulas computed locally for your coordinates and
timezone. **Verify against your local mosque's timetable**, especially if you follow a
specific convention, and adjust the calculation method accordingly.

## Where do I report problems or suggest features?

Open an issue following [../CONTRIBUTING.md](../.github/CONTRIBUTING.md). Security vulnerabilities
must **not** be reported publicly — use private vulnerability reporting as described in
[../SECURITY.md](../SECURITY.md). Redact personal data (coordinates, device names, logs)
from anything you post.

## More documentation

- [installation.md](installation.md) — setup (Docker and bare-metal)
- [configuration.md](configuration.md) — settings file and environment variables
- [docker.md](docker.md) — the shipped Dockerfile and compose file explained
- [upgrading.md](upgrading.md) — migration notes per version
- [architecture.md](architecture.md) — internals and API reference
- [troubleshooting.md](troubleshooting.md) — diagnosis guide
- [../README.md](../README.md) — project overview