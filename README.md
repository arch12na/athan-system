# 🕌 Athan System

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![Flask](https://img.shields.io/badge/flask-2.3+-green.svg)](https://flask.palletsprojects.com/)
[![Docker](https://img.shields.io/badge/docker-ready-blue.svg)](docs/docker.md)

A modern, self-contained Islamic prayer time calculator with Google Home/Chromecast integration. Automatically plays the call to prayer (athan) on your speakers at the correct times, based on your location.

> ✨ **This project was created with the assistance of AI** to help developers and the Muslim community maintain their daily prayers with modern technology.

## 📸 Screenshots

| Dashboard | Settings |
|---|---|
| ![Dashboard — Horizon countdown hero, Hijri date and today's prayer times](docs/screenshots/dashboard.png) | ![Settings — location, calculation method, audio and speaker configuration](docs/screenshots/settings.png) |

| Mobile |
|---|
| ![Mobile dashboard](docs/screenshots/mobile.png) |

## 🌟 Features

### 🌅 Horizon Countdown Hero
- **Premium card-enclosed SVG visualization** (360×280 viewBox, true semicircular arc)
- **Metallic gold sun with rays** (daytime) and **platinum full moon** (nighttime)
- **Real-time countdown** to the next prayer with a large HH:MM:SS display
- **Automatic day/night transitions** with a smooth opacity crossfade
- **Prayer timeline** with evenly-spaced markers and a gold highlight for the upcoming prayer
- **Gregorian + Hijri date card** (via `hijridate`)
- **Responsive** — scales on desktop, tablet, and mobile

### 🎵 Audio Management
- **Multiple audio files**: upload and manage your own athan recordings
- **Per-prayer selection**: a different athan for each prayer, or random mode
- **YouTube integration**: download audio directly from YouTube (yt-dlp + ffmpeg)
- **File management**: web-based preview and deletion, with size limits (500 MB total audio; web uploads above 16 MB are rejected by the server's request-size limit)
- **Format support**: MP3, WAV, M4A, AAC, OGG

> ⚠️ **No audio is bundled with this project.** Downloading audio from YouTube may violate YouTube's Terms of Service and/or copyright law in your jurisdiction. You are responsible for the audio you add; the preferred option is recordings you own or have the right to use.

### 🌍 Location & Calculations
- **Automatic location lookup**: enter a city/country and get coordinates
- **Six calculation methods**: ISNA, Muslim World League, Egyptian, Karachi, Tehran, Jafari
- **Timezone handling** with DST support
- **Daily recalculation** of prayer times

### 🎨 Modern Web Interface
- **Midnight Gold dark theme** with a responsive, mobile-optimized layout
- **Live prayer time display** and progress indicators for uploads/downloads

### 🔊 Google Home Integration
- **Device discovery** of Chromecast/Google Home speaker groups by name
- **Volume control** with enforcement and retry before every playback
- **Connection testing** built into the web interface

### 💻 Deployment
- **Docker**: first-class `docker-compose` deployment (v1.1+)
- **Bare metal**: a single Python file plus `requirements.txt`
- **Health monitoring** with automatic self-restart (memory, disk, audio storage)

> ℹ️ **Accuracy note**: prayer times are computed locally with self-contained astronomical formulas. Dhuhr starts from a 12:00 solar-noon baseline corrected for longitude and the equation of time (no safety margin is added), and Maghrib is fixed at sunset + 3 minutes — these are approximations. Please verify against your local mosque's timetable.

## 🚀 Quick Start

### Docker (recommended)

```bash
git clone https://github.com/arch12na/athan-system.git
cd athan-system
docker compose up -d --build
```

Then open `http://localhost:62011`.

> The compose file uses **host networking** so Chromecast devices can be discovered via mDNS/SSDP. The app has **no authentication** — run it only on a trusted network. See [docs/docker.md](docs/docker.md) and [SECURITY.md](SECURITY.md).

### Bare metal

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python athan_controller.py
```

Requires Python 3.8+ and (for YouTube downloads) `ffmpeg` on your PATH.

## 📱 Usage

### Initial Setup

1. **Open the web interface**: `http://localhost:62011`
2. **Configure your location**: city/state/country with automatic lookup, or manual coordinates
3. **Select a calculation method** that matches your local convention
4. **Choose your speaker**: pick your Google Home/Chromecast group from the dropdown
5. **Add athan audio** (see below) and assign it per prayer

### Adding Athan Audio

- **Upload**: choose MP3, WAV, M4A, AAC, or OGG files in the web interface
- **YouTube download**: paste a video URL and a filename; audio is converted to MP3 (see the disclaimer above)
- **Manual copy**: place files in the audio directory (`static/audio/` on bare metal; the Docker volume mount in compose) and refresh the interface

## 🔧 Configuration

### Environment Variables

| Variable | Default | Description |
|---|---|---|
| `PORT` | `62011` | Web server port (v1.1+; v1.0.0 hardcodes 8080) |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` (v1.3.1+) |
| `LOG_TO_FILE` | `true` | Also write `logs/athan.log` (v1.3.1+) |

See [.env.example](.env.example) for a copy-ready file.

### Settings File

Settings live in `athan_settings.json` next to the controller (in Docker, the compose file bind-mounts `athan_settings_v13.json` onto that path):

```json
{
  "location": {
    "latitude": 40.7128,
    "longitude": -74.0060,
    "city": "New York",
    "state": "NY",
    "country": "USA"
  },
  "timezone": "America/New_York",
  "calculation_method": "ISNA",
  "cast_name": "Athan Speaker Group",
  "athan_volume": 50,
  "enabled_prayers": {
    "fajr": true,
    "dhuhr": true,
    "asr": true,
    "maghrib": true,
    "isha": true
  },
  "athan_files": {
    "fajr": "athan_fajr.mp3",
    "dhuhr": "random",
    "asr": "athan_asr.mp3",
    "maghrib": "random",
    "isha": "athan_isha.mp3"
  }
}
```

Full reference: [docs/configuration.md](docs/configuration.md).

## 🔍 API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Web interface |
| `GET` | `/api/settings` | Read current configuration |
| `POST` | `/api/settings` | Update configuration |
| `GET` | `/api/prayer-times` | Today's prayer times |
| `GET` | `/api/horizon-data` | Horizon countdown + Hijri date data |
| `GET` | `/api/available-casts` | List Chromecast device groups |
| `GET` | `/api/test-connection` | Test the Chromecast connection |
| `POST` | `/api/play-athan` | Play an athan manually |
| `POST` | `/api/volume` | Set speaker volume |
| `GET` | `/api/audio-files` | List audio files |
| `POST` | `/api/upload-audio` | Upload an audio file |
| `POST` | `/api/download-youtube` | Download audio from YouTube |
| `DELETE` | `/api/delete-audio` | Delete an audio file |
| `GET` | `/api/lookup-coordinates` | Geocode a city |
| `GET` | `/api/health` | Health status (memory, disk, audio storage) |

```bash
curl http://localhost:62011/api/prayer-times
```

## 🐳 Docker

```bash
docker compose up -d --build
docker logs athan-system-v131   # application logs
```

Details, mount layout, and the host-networking rationale: [docs/docker.md](docs/docker.md).

## 🩺 Troubleshooting

Common issues (device not found, silent playback, YouTube 403s, port conflicts) are covered in [docs/troubleshooting.md](docs/troubleshooting.md).

## 📋 Requirements

- **Python** 3.8+ (Docker image uses 3.11)
- **ffmpeg** on the host or in the image (required for YouTube downloads; included in the Dockerfile)
- Dependencies (see `requirements.txt`): Flask, pychromecast, pytz, APScheduler, yt-dlp, psutil, hijridate (v1.3+)
- **Network**: the server and your Chromecast/Google Home devices must be on the same LAN

## 🔐 Security

The application has **no authentication** and is designed for a trusted home network. With Docker host networking it listens directly on the host. Do not expose port 62011 to the internet. Report vulnerabilities privately per [SECURITY.md](SECURITY.md).

## 📜 Version History

Releases are tagged `v1.0.0` through `v1.3.1`. See [CHANGELOG.md](CHANGELOG.md) for the full history and [docs/upgrading.md](docs/upgrading.md) for migration notes.

## 🤝 Contributing

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md).

## 📄 License

License to be confirmed by the maintainer. (Historical project documents reference the MIT License; no `LICENSE` file ships with any version yet.)

## 🙏 Acknowledgments

- **AI Assistance**: this project was developed with the help of AI technology
- **Islamic Community**: for inspiration and feedback
- **Open Source Libraries**: Flask, pychromecast, APScheduler, yt-dlp, hijridate, and other amazing projects

## 📞 Support

- **Issues**: [GitHub Issues](https://github.com/arch12na/athan-system/issues)

---

**May this project help you and your family maintain the beautiful practice of daily prayers. Barakallahu feeki!** 🤲

<div align="center">
  <b>🕌 Athan System — Connecting Technology with Faith 🕌</b>
</div>