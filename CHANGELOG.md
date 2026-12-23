> **Editorial note (added during the 2026-12 public-repository reconstruction):**
> This is the `CHANGELOG.md` exactly as it shipped with this version of the project
> (personal data removed). Its internal version numbering does not match this
> repository's released tags — the working changelog used during development
> contained draft entries for versions that were never released as part of this
> history (for example a "v2.0.0" section that predates the initial release, and
> entries beyond this snapshot). It is preserved unaltered for historical
> integrity. From the v1.3.1 release onward, the authoritative source-verified
> history is the `CHANGELOG.md` at the repository root on the `main` branch.
# Changelog

All notable changes to the Athan System project will be documented in this file.

## [v1.2.0] - 2026-12-12

### 🎨 Midnight Gold Liquid Glass Design Language Redesign

A complete frontend redesign with a premium Midnight Gold, Platinum Silver, and Jet Black color palette, inspired by Apple's iOS 26 Liquid Glass design system, while preserving all existing backend functionality from v1.1.

#### Frontend Changes
- **Midnight Gold Palette**: `#080808` backgrounds, `#D4AF37` gold accents, `#C0C0C8` silver, `#777780` titanium, `#F5F5F7` text
- **Metallic Gradients**: Polished champagne-gold and brushed-silver gradients for buttons, toggles, and highlights
- **Smoked Glass Materials**: `backdrop-filter: blur(40px) saturate(160%)` with metallic silver borders and directional inset highlights
- **Metallic Toggle Switches**: Gold-enabled hardware-style toggles with platinum-silver thumbs; dark titanium disabled state
- **Ambient Animated Background**: GPU-accelerated `translate3d` drift animation (40s cycle, no flicker)
- **Minimalist Crescent & Star SVG Logo**: Geometric crescent with gold-to-silver gradient stroke
- **SVG Favicon**: Matching logo for browser tab
- **Design Token System**: CSS custom properties for colors, spacing, radii, transitions, typography
- **Glass Material Hierarchy**: `.glass` (cards) and `.glass-strong` (elevated surfaces)
- **iOS-Inspired Controls**: Spring-animated toggles, custom volume sliders, refined inputs, pill-shaped buttons
- **Responsive Dashboard Grid**: 1-column mobile → 2-column tablet → 12-column desktop with span layouts
- **Drop Zone**: Drag-and-drop file upload with visual feedback
- **Progress Indicators**: Animated progress bars for upload/download operations
- **Status Bar**: Animated connection indicator with pulse states
- **Accessibility**: `prefers-reduced-motion` support, keyboard navigation, focus-visible outlines, custom scrollbars
- **Typography**: SF Pro Display / system font stack with gradient text
- **Notification Toast**: Pill-shaped floating notifications with slide-in animation

#### Infrastructure Changes
- **Bridge Networking**: Docker bridge networking with `extra_hosts` for host gateway
- **Permanent Port**: Standardized on **62011** (all future versions use this port)
- **Container Name**: `athan-system-v12`
- **Separate Volumes**: Independent settings file (`athan_settings_v12.json`), logs (`logs_v12`), and audio (`static_v12/audio`)
- **Dockerfile**: Updated EXPOSE port to 62011

#### Backend Improvements
- **Chromecast Discovery Fix**: Added `cast_known_hosts` setting for Docker bridge networking mDNS limitations. Users can specify device IPs to bypass multicast discovery.
- **Test Connection Endpoint**: Returns HTTP 200 with `success: false` instead of HTTP 404 when no device is found — eliminates browser console errors
- **Bare except fix**: Changed bare `except:` to `except Exception:` for proper exception handling
- **DummyChromecast safety**: Added `hasattr` check for `socket_client` attribute
- **All v1.1 backend functionality preserved**: Prayer time calculator, Chromecast integration, YouTube download, audio management, health monitoring

---

## [v1.2.1] - 2026-12-12

### 🐛 Chromecast Discovery Fix — Restore Host Networking

Restored working Chromecast/Google Home device discovery by reverting to V1.1's proven casting backend and switching to host networking.

#### Root Cause
V1.2's `get_cast()` was modified to add a `known_hosts` IP-based fallback for Docker bridge networking. Bridge networking blocks mDNS/SSDP multicast (ports 5353/5355) that pychromecast's `get_chromecasts()` relies on for device discovery. Without known_hosts IPs configured, discovery silently returned zero devices.

#### Changes
- **Restored V1.1 `get_cast()`**: Removed unnecessary `known_hosts` conditional logic; restored direct `pychromecast.get_chromecasts(timeout=10)` call matching V1.1
- **Switched to host networking**: `network_mode: host` in docker-compose.yml replaces bridge networking — mDNS/SSDP multicast works natively
- **Removed `cast_known_hosts`**: Removed from settings defaults, frontend UI, and JavaScript — no longer needed with host networking
- **Removed Known Hosts UI field**: Speaker Settings panel no longer shows the IP configuration textarea
- **Docker Compose**: Removed `ports` mapping and `extra_hosts` (incompatible with host networking)
- **YouTube download fix**: Updated yt-dlp from 2025.09.05 to 2026.12.6 — fixes `"The page needs to be reloaded"` error caused by YouTube page structure changes
- **Audio volume path**: Fixed `static_v12/audio/` mount — audio files now properly persisted on host
- **Documentation**: Updated CLAUDE.md and README.md to establish host networking as required

---

## [v1.2.2] - 2026-12-13

### 🔊 Enforce Configured Volume Before Every Cast

Athan audio was playing at the speaker's current volume (e.g. from prior music playback) instead of the configured Athan volume. The fix ensures the device volume is explicitly set and verified before every playback.

#### Root Cause
`play_athan()` called `mc.play_media()` and `mc.play()` without ever calling `cast.set_volume()` first. The volume slider only set the Chromecast volume at the moment the user moved it — it was not persisted to settings and not enforced at playback time. External volume changes via Google Home, Spotify, or YouTube Music could override any previously set volume.

#### Changes
- **Added `athan_volume` setting** (default 50, range 0–100) persisted in `athan_settings_v12.json` and returned by the `/api/settings` API
- **New `_enforce_volume()` helper**: Sets Chromecast volume with configurable retries (default 3), verifies the applied value, and logs the result
- **`play_athan()` now enforces volume before casting**: Reads the latest `athan_volume` from settings (never cached), calls `_enforce_volume()` to set and verify, then proceeds to media playback — only after volume is confirmed
- **Volume slider persists to settings**: The `change` event on the volume slider now saves `athan_volume` to the server, not just the live Chromecast
- **Volume loads from settings on page init**: The slider is pre-filled from `settings.athan_volume` via Jinja2 template, and `loadVolumeSetting()` restores the saved value client-side
- **`/api/settings` POST handler** accepts `athan_volume`, clamps to 0–100, persists to disk and in-memory settings

---

## [v1.2.3] - 2026-12-13

### 🏭 Production Audit — Stability, Security, and Reliability Fixes

Comprehensive quality assurance audit identifying and fixing bugs, resource management issues, security concerns, and reliability problems.

#### Backend Fixes

- **Log rotation**: Added `RotatingFileHandler` (10MB max, 5 backups) for `health.log` — previously no rotation caused unbounded log growth (42KB after a few days)
- **Thread-safe CAST_CACHE**: Added `threading.Lock` (`CAST_LOCK`) protecting all `CAST_CACHE` reads/writes in `get_cast()`, `cleanup_old_connections()`, and error paths in `play_athan()`
- **Thread-safe settings access**: Added `threading.Lock` (`SETTINGS_LOCK`) protecting `settings` dict reads in `get_cast()` and `play_athan()`, and writes in `save_settings()`
- **Atomic settings persistence**: `save_settings()` now writes to a `.tmp` file first, then uses `os.replace()` for atomic swap — falls back to direct write if bind mount prevents rename
- **Dead code removal**: Removed `create_self_signed_cert()` (100+ lines of unused OpenSSL code that was never called — `start_server()` always uses HTTP)
- **Improved `get_server_ip()`**: Added hostname resolution fallback (`socket.gethostbyname(socket.gethostname())`) before falling back to `127.0.0.1` — prevents Chromecast from receiving an unreachable media URL
- **Sanitized test-connection endpoint**: `/api/test-connection` no longer returns raw `cast.status` (which could leak device IP, model info) — returns `{"status": "connected"}` instead
- **Moved inline imports to module level**: `random`, `shutil`, `OrderedDict` moved to top-level imports — previously imported inside functions on every call

#### Security

- **CSP headers**: Content-Security-Policy already in place (`default-src 'self'; script-src 'self' 'unsafe-inline'`)
- **File upload validation**: Extension whitelist, `secure_filename()`, 16MB max size, content-type check
- **Path traversal protection**: `secure_filename()` + `os.path.abspath()` prefix check on `/api/delete-audio`
- **No credential exposure**: No passwords, API keys, or secrets in code or config

#### Performance & Reliability

- **Log rotation**: Prevents unbounded disk growth (10MB per file, 5 backups)
- **Thread safety**: Locks prevent race conditions between scheduler thread and play_athan thread
- **Atomic settings writes**: Prevents config corruption on crash during save
- **No unnecessary polling**: Prayer times calculated on-demand; no polling loops
- **Connection caching**: 5-minute cache with 10-minute cleanup interval prevents discovery storms

#### Verification

- All API endpoints tested: prayer times, settings, casts, test-connection, audio files, health
- Settings persistence verified: save → disk → load cycle confirmed
- YouTube download verified: functional with updated yt-dlp
- Zero console errors in browser
- Device discovery: 4 devices found (the home Chromecast devices)
- Container health: all checks passing (memory 64MB, 20 open files, healthy status)
- V1.1 source directory untouched

---

## [v2.0.0] - 2024-09-19

### 🎉 Major Version Release
Complete rewrite and modernization of the Athan System with extensive new features and cross-platform support.

### ✨ New Features

#### 🎵 Audio Management System
- **Custom Audio Files**: Upload and manage multiple athan audio files (MP3, WAV, M4A, AAC, OGG)
- **Per-Prayer Selection**: Assign different athan audio files for each prayer (Fajr, Dhuhr, Asr, Maghrib, Isha)
- **Random Selection**: Option to randomly select from available audio files
- **Audio File Management**: Web-based interface to preview and delete audio files
- **YouTube Integration**: Download and convert audio directly from YouTube videos

#### 🌍 Enhanced Location & Prayer Calculations
- **City Lookup**: Automatic coordinate lookup by city, state, and country
- **Multiple Calculation Methods**: Support for ISNA, Muslim World League, Egyptian, Karachi, Tehran, Jafari methods
- **Improved Prayer Calculator**: More accurate calculations with better timezone handling
- **Geographic Validation**: Coordinate validation and address formatting

#### 🎨 Modern Web Interface
- **Responsive Design**: Mobile-friendly interface with modern dark theme
- **Real-time Updates**: Live prayer time display with automatic refresh
- **Enhanced UX**: Improved forms, notifications, and visual feedback
- **File Upload**: Drag-and-drop file upload with progress indicators
- **Device Discovery**: Automatic Google Home/Chromecast device detection

#### 🔧 System Enhancements
- **Virtual Environment Support**: Isolated Python environment for better dependency management
- **Cross-Platform Compatibility**: Full Windows support with batch files and PowerShell scripts
- **Service Integration**: Windows service support for auto-startup
- **Better Logging**: Comprehensive logging and error handling
- **SSL/HTTPS Support**: Self-signed certificate generation for secure connections

#### 📱 Connectivity & Network
- **Improved Device Connection**: Better Chromecast discovery and connection handling
- **Network IP Detection**: Automatic local IP detection for multi-device access
- **Connection Testing**: Built-in connectivity testing tools
- **Favicon Support**: Custom favicon for better web experience

### 🔄 Major Changes

#### Backend (Python)
- **Code Size**: Expanded from 162 lines to 1,099 lines (580% increase)
- **Modular Architecture**: Organized code into logical sections and functions
- **Enhanced API**: RESTful API endpoints for all functionality
- **Better Error Handling**: Comprehensive error handling and user feedback
- **Security Improvements**: Input validation and secure file handling

#### Frontend (HTML/CSS/JS)
- **Interface Size**: Expanded from 115 lines to 1,480 lines (1,187% increase)
- **Modern Design**: Complete UI/UX redesign with professional appearance
- **Interactive Elements**: Advanced form controls, toggles, and progress bars
- **JavaScript Enhancement**: Client-side validation and dynamic updates

#### Dependencies
- **New Libraries**: Added `yt-dlp`, `timezonefinder`, `werkzeug` for enhanced functionality
- **Updated Libraries**: Latest versions of Flask, pychromecast, and other dependencies
- **Better Requirements**: Pinned versions for stable deployments

### 🛠️ Installation & Deployment

#### Linux/Unix Systems
- **Virtual Environment**: Automatic venv setup and management
- **System Service**: systemd service integration
- **Installation Scripts**: Automated installation and configuration
- **Uninstall Support**: Clean removal with data preservation options

#### Windows Systems
- **Windows Package**: Complete Windows-compatible version
- **Batch Scripts**: Easy installation and startup scripts
- **PowerShell Support**: Enhanced PowerShell scripts for better Windows integration
- **Service Installation**: Windows service registration and management
- **Desktop Shortcuts**: Automated desktop shortcut creation

### 📚 Documentation
- **Comprehensive README**: Detailed installation and usage instructions
- **Windows Guide**: Specific guide for Windows installation
- **API Documentation**: Detailed endpoint documentation
- **Troubleshooting**: Common issues and solutions

### 🔧 Configuration Improvements
- **Enhanced Settings**: More configuration options and validation
- **Settings Persistence**: Robust settings storage and backup
- **Import/Export**: Settings backup and restore functionality
- **Default Values**: Sensible defaults for new installations

### 🎯 Bug Fixes
- **Timezone Handling**: Fixed DST and timezone transition issues
- **Memory Management**: Better resource cleanup and management
- **Connection Stability**: Improved Chromecast connection reliability
- **File Handling**: Safer file operations and path management

### 🚀 Performance Improvements
- **Faster Startup**: Optimized initialization and loading
- **Better Scheduling**: More efficient prayer time scheduling
- **Resource Usage**: Reduced memory and CPU usage
- **Network Efficiency**: Optimized network operations

---

## [v1.0.0] - Initial Release

### Basic Features
- **Simple Prayer Scheduling**: Basic prayer time calculation and scheduling
- **Google Home Integration**: Basic Chromecast audio playback
- **Web Interface**: Simple HTML form for configuration
- **Location Setting**: Manual latitude/longitude entry
- **Prayer Toggle**: Enable/disable individual prayers
- **Volume Control**: Basic speaker volume adjustment

### Original Implementation
- **Single Audio File**: Fixed `athan_audio.mp3` file
- **Basic UI**: Simple form-based interface
- **Limited Configuration**: Basic settings only
- **Manual Setup**: Manual file placement and configuration

---

## Migration Notes

### From v1.x to v2.x
- **Breaking Changes**: Complete rewrite - not backward compatible
- **Settings Migration**: Settings format has changed significantly
- **Audio Files**: Move `athan_audio.mp3` to `static/audio/` directory
- **New Installation**: Fresh installation recommended

### Upgrade Benefits
- 📈 **1,000%+ code expansion** with professional features
- 🎵 **Multiple audio files** instead of single file
- 🌍 **Automatic location lookup** instead of manual coordinates
- 🎨 **Modern web interface** instead of basic forms
- 💻 **Cross-platform support** including full Windows compatibility
- 🔧 **Professional deployment** with service integration
- 📱 **Mobile-friendly** responsive design
- 🛡️ **Security improvements** with input validation
- 🎯 **Better reliability** with comprehensive error handling