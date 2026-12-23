# 🕌 Athan System v1.3

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![Flask](https://img.shields.io/badge/flask-2.3+-green.svg)](https://flask.palletsprojects.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20Windows-lightgrey.svg)](https://github.com/yourusername/athan-system)

A modern, self-contained Islamic prayer time calculator with Google Home/Chromecast integration. Automatically plays the call to prayer (athan) at the correct times based on your location.

> ✨ **This project was created with the assistance of AI** to help developers and the Muslim community maintain their daily prayers with modern technology.

## 🌟 Features

### 🌅 Horizon Countdown Hero (v1.3 new)
- **Premium card-enclosed SVG visualization** (360×280 viewBox, true semicircular arc radius 145)
- **Metallic gold sun with 8 rays** (daytime) and **platinum crescent moon with stars** (nighttime)
- **Real-time countdown** to the next prayer with large thin HH:MM:SS display
- **Automatic day/night transitions** — smooth opacity crossfade on state change only
- **Prayer timeline** with evenly-spaced markers and gold highlight for upcoming prayer
- **Responsive** — scales beautifully on desktop, tablet, and mobile

### 🎵 Audio Management
- **Multiple Audio Files**: Upload and manage custom athan audio files
- **Per-Prayer Selection**: Different athan for each prayer time
- **YouTube Integration**: Download audio directly from YouTube
- **File Management**: Web-based audio file preview and deletion
- **Format Support**: MP3, WAV, M4A, AAC, OGG

### 🌍 Smart Location & Calculations
- **Automatic Location Lookup**: Enter city/country, get coordinates automatically
- **Multiple Calculation Methods**: ISNA, Muslim World League, Egyptian, Karachi, Tehran, Jafari
- **Timezone Intelligence**: Automatic DST handling and timezone detection
- **Daily Recalculation**: Prayer times update automatically every day

### 🎨 Modern Web Interface
- **Responsive Design**: Works perfectly on desktop and mobile
- **Dark Theme**: Beautiful, modern interface
- **Real-time Updates**: Live prayer time display
- **Progress Indicators**: Visual feedback for uploads and downloads
- **Mobile Optimized**: Touch-friendly controls

### 🔊 Google Home Integration
- **Device Discovery**: Automatic detection of Chromecast devices
- **Volume Control**: Adjust speaker volume remotely
- **Connection Testing**: Built-in connectivity verification
- **Multi-device Support**: Works with Google Home, Nest, and Chromecast

### 💻 Cross-Platform Support
- **Linux/Unix**: Full systemd service integration
- **Windows**: Complete Windows package with service support
- **Docker Ready**: Containerization support
- **Virtual Environment**: Isolated Python environment

## 🚀 Quick Start



### Manual Installation

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt

# Start the application
python athan_controller.py
```

## 📱 Usage

### Initial Setup

1. **Open Web Interface**: Navigate to `http://localhost:62011`
2. **Configure Location**:
   - Enter your city, state, and country, OR
   - Enter latitude/longitude coordinates manually
3. **Select Calculation Method**: Choose your preferred Islamic calculation method
4. **Setup Google Home**: Select your device from the dropdown
5. **Upload Audio Files**: Add your favorite athan recordings

### Adding Athan Audio

#### Method 1: Upload Files
- Click "📁 Choose Audio File"
- Select MP3, WAV, M4A, AAC, or OGG files
- Files are automatically available for selection

#### Method 2: YouTube Download
- Copy a YouTube video URL
- Enter a filename for the audio
- Click "📥 Download Audio"
- Audio is automatically converted to MP3

#### Method 3: Manual Copy
- Copy audio files to `static/audio/` directory
- Click "🔄 Refresh" in the web interface

### Prayer Configuration

- **Enable/Disable**: Toggle individual prayers on/off
- **Audio Assignment**: Select different athan for each prayer
- **Random Mode**: Let the system choose randomly
- **Test Playback**: Preview audio before saving

## 🔧 Configuration

### Environment Variables

```bash
# Optional customization
export PORT=62011          # Web server port
export ATHAN_TIMEZONE=UTC       # Default timezone
export ATHAN_CALC_METHOD=ISNA   # Default calculation method
```

### Settings File

The application stores settings in `athan_settings_v13.json`:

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
  "enabled_prayers": {
    "fajr": true,
    "dhuhr": true,
    "asr": true,
    "maghrib": true,
    "isha": true
  },
  "athan_files": {
    "fajr": "beautiful_fajr.mp3",
    "dhuhr": "random",
    "asr": "traditional_athan.mp3",
    "maghrib": "random",
    "isha": "peaceful_athan.mp3"
  }
}
```

## 🛠️ API Reference

### Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Web interface |
| `GET` | `/api/prayer-times` | Get today's prayer times |
| `POST` | `/api/settings` | Update configuration |
| `GET` | `/api/audio-files` | List available audio files |
| `POST` | `/api/upload-audio` | Upload audio file |
| `POST` | `/api/download-youtube` | Download from YouTube |
| `DELETE` | `/api/delete-audio` | Delete audio file |
| `POST` | `/api/play-athan` | Play athan manually |
| `GET` | `/api/test-connection` | Test Chromecast connection |
| `POST` | `/api/volume` | Set speaker volume |
| `GET` | `/api/horizon-data` | Get Horizon Countdown data |

### Example API Usage

```bash
# Get prayer times
curl http://localhost:62011/api/prayer-times

# Update location
curl -X POST http://localhost:62011/api/settings \
  -H "Content-Type: application/json" \
  -d '{"location": {"latitude": 40.7128, "longitude": -74.0060}}'

# Play test athan
curl -X POST http://localhost:62011/api/play-athan \
  -H "Content-Type: application/json" \
  -d '{"prayer": "default"}'
```

## 🐳 Docker Support

```bash
# Build and run with Docker (uses host networking for Chromecast discovery)
docker compose up -d --build
```

**Note**: V1.3 uses `network_mode: host` for mDNS/SSDP Chromecast discovery. The app listens directly on port 62011 of the host.

## 🔍 Troubleshooting

### Common Issues

#### Google Home Not Found (Docker)
- **Host networking required**: V1.3 uses `network_mode: host` for mDNS/SSDP multicast
- Ensure Google Home/Chromecast devices are on the same network as the host
- Verify device name in Speaker Settings matches exactly (case-sensitive)
- Click "Refresh Devices" to re-trigger discovery
- Check application logs: `docker logs athan-system-v13` for discovery output

#### Audio Not Playing
- Verify Google Home volume is not muted
- Test connection in the web interface
- Check audio file format compatibility

#### YouTube Downloads Failing
- Install ffmpeg: `sudo apt install ffmpeg` (Linux) or download from https://ffmpeg.org (Windows)
- Ensure ffmpeg is in system PATH
- Check internet connection

#### Port Already in Use
- Change the port in `athan_controller.py`: `PORT = 62011`
- Or stop the conflicting service: `sudo systemctl stop athan-system`

### Debug Mode

```bash
# Enable debug logging
export FLASK_DEBUG=1
python athan_controller.py
```

### Log Files

- Linux: `/var/log/athan-system/`
- Windows: `logs/` directory
- Application logs: Check console output for real-time debugging

## 🤝 Contributing

We welcome contributions! Please follow these steps:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Development Setup

```bash
# Clone and setup development environment
git clone https://github.com/yourusername/athan-system.git
cd athan-system
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-dev.txt  # If available

# Run in development mode
export FLASK_DEBUG=1
python athan_controller.py
```

## 📋 Requirements

### System Requirements
- **Python**: 3.8 or newer
- **Operating System**: Linux, macOS, Windows 10+
- **Network**: WiFi connection for Google Home integration
- **Storage**: 50MB+ free space for audio files

### Python Dependencies
- Flask 2.3+
- pychromecast 13.0+
- pytz 2023.3+
- APScheduler 3.10+
- yt-dlp 2026.12+
- timezonefinder
- werkzeug

### Optional Dependencies
- **ffmpeg**: Required for YouTube audio conversion
- **systemd**: For Linux service integration

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- **AI Assistance**: This project was developed with the help of AI technology
- **Islamic Community**: For inspiration and feedback
- **Open Source Libraries**: Flask, pychromecast, and other amazing projects
- **Contributors**: Everyone who helps improve this project

## 📞 Support

- **Issues**: [GitHub Issues](https://github.com/yourusername/athan-system/issues)
- **Discussions**: [GitHub Discussions](https://github.com/yourusername/athan-system/discussions)
- **Wiki**: [Project Wiki](https://github.com/yourusername/athan-system/wiki)

## 🔮 Roadmap

### Upcoming Features
- [ ] **Mobile App**: Native Android/iOS apps
- [ ] **Cloud Sync**: Settings synchronization across devices
- [ ] **Qibla Direction**: Compass integration for prayer direction
- [ ] **Prayer Notifications**: Desktop and mobile notifications
- [ ] **Multiple Locations**: Support for travel and multiple time zones
- [ ] **Community Audio**: Shared athan library
- [ ] **Advanced Scheduling**: Custom prayer time adjustments
- [ ] **Smart Home Integration**: Alexa, Home Assistant support

### Version 3.0 Preview
- Microservices architecture
- Real-time collaboration features
- Advanced audio processing
- Machine learning for personalized experiences

---

## ⭐ Star History

If this project helps you maintain your prayers, please consider giving it a star! ⭐

---

**May this project help you and your family maintain the beautiful practice of daily prayers. Barakallahu feeki!** 🤲

---

<div align="center">
  <b>🕌 Athan System - Connecting Technology with Faith 🕌</b>
</div>