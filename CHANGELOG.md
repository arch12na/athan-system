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