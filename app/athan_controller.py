#!/usr/bin/env python3

import json
import os
import threading
import socket
import math
import gc
import random
import shutil
import time
import psutil
import sys
from collections import OrderedDict
from datetime import datetime, timedelta
try:
    from flask import Flask, jsonify, request, render_template, send_from_directory
except ImportError:
    # Provide stubs for testing environment
    Flask = None
    jsonify = None
    request = None
    render_template = None
    send_from_directory = None
import urllib.request
import urllib.error

try:
    from werkzeug.utils import secure_filename
    from werkzeug.exceptions import RequestEntityTooLarge
except ImportError:
    # Provide stubs for testing
    def secure_filename(filename):
        return filename
    class RequestEntityTooLarge(Exception):
        pass
try:
    import pychromecast
except ImportError:
    # Provide minimal stub for testing
    class DummyChromecast:
        def __init__(self):
            self.name = "Dummy"
            self.status = True
        def set_volume(self, v):
            pass
        def play(self):
            pass
        def block_until_active(self, timeout=30):
            pass
        def disconnect(self):
            pass
    class pychromecast:
        @staticmethod
        def get_chromecasts(timeout=10):
            return ([DummyChromecast()], None)
try:
    import pytz
except ImportError:
    from datetime import timezone, tzinfo
    class DummyTZ(tzinfo):
        def utcoffset(self, dt):
            return timedelta(0)
        def dst(self, dt):
            return timedelta(0)
        def tzname(self, dt):
            return "UTC"
        def localize(self, dt):
            return dt.replace(tzinfo=self)
    class pytz:
        @staticmethod
        def timezone(name):
            return DummyTZ()
try:
    from apscheduler.schedulers.background import BackgroundScheduler
except ImportError:
    class BackgroundScheduler:
        def __init__(self, *args, **kwargs):
            self.jobs = []
        def start(self):
            pass
        def shutdown(self, wait=True):
            pass
        def add_job(self, func, trigger, *args, **kwargs):
            self.jobs.append((func, trigger, args, kwargs))
        def get_jobs(self):
            return []
        def remove_job(self, job_id):
            pass
        def get_job(self, job_id):
            return None
try:
    import yt_dlp
except ImportError:
    class yt_dlp:
        class YoutubeDL:
            def __init__(self, opts):
                self.opts = opts
            def __enter__(self):
                return self
            def __exit__(self, exc_type, exc, tb):
                pass
            def extract_info(self, url, download=False):
                return {"title": "dummy"}
            def download(self, urls):
                pass
try:
    from hijridate import Gregorian
except ImportError:
    Gregorian = None
import re
import ssl
import subprocess
import logging
from logging.handlers import RotatingFileHandler

# ===== CONFIG =====
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
# Unified persistent storage (since v1.3.2): settings, audio and logs live
# under a single data directory, so backing up one directory preserves
# everything. Override with ATHAN_DATA_DIR (for system installs this is
# typically /var/lib/athan-system; Docker mounts ./data at /app/data).
DATA_DIR = os.path.abspath(os.getenv('ATHAN_DATA_DIR', os.path.join(PROJECT_ROOT, 'data')))
SETTINGS_DIR = os.path.join(DATA_DIR, 'settings')
SETTINGS_FILE = os.path.join(SETTINGS_DIR, 'athan_settings.json')
AUDIO_DIR = os.path.join(DATA_DIR, 'audio')
LOGS_DIR = os.path.join(DATA_DIR, 'logs')
STATIC_DIR = os.path.join(BASE_DIR, 'static')
TEMPLATES_DIR = os.path.join(BASE_DIR, 'templates')
PORT = int(os.getenv('PORT', 62011))

# Logging configuration
LOG_LEVEL_NAME = os.getenv('LOG_LEVEL', 'INFO').upper()
LOG_TO_FILE = os.getenv('LOG_TO_FILE', 'true').lower() in ('true', '1', 'yes')

# Audio storage limits
MAX_AUDIO_TOTAL_MB = 500  # Maximum total audio directory size in MB
MAX_AUDIO_FILE_MB = 50    # Maximum single audio file size in MB

# File upload settings
ALLOWED_EXTENSIONS = {'mp3', 'wav', 'm4a', 'aac', 'ogg'}
# The upload endpoint enforces the per-file limit MAX_AUDIO_FILE_MB (50 MB).
# Flask's MAX_CONTENT_LENGTH must sit slightly above it to cover multipart
# request overhead; otherwise the framework rejects legitimate 50 MB uploads
# with an unhandled 413 before the endpoint check can run (v1.3.1 capped
# requests at 16 MB while advertising 50 MB files - fixed in v1.3.2).
MAX_FILE_SIZE = (MAX_AUDIO_FILE_MB + 2) * 1024 * 1024  # 52 MB: 50 MB file + overhead

# Connection management
CAST_CACHE = {}
CAST_CACHE_TIMEOUT = 300  # 5 minutes
LAST_CLEANUP = time.time()
CLEANUP_INTERVAL = 600  # 10 minutes
CAST_LOCK = threading.Lock()
SETTINGS_LOCK = threading.Lock()

# Health monitoring settings
MAX_MEMORY_MB = 500  # MB
MAX_OPEN_FILES = 900  # Less than the 1024 limit
MAX_UPTIME_HOURS = 0  # Disable automatic restart (0 = unlimited uptime)
HEALTH_CHECK_INTERVAL = 300  # 5 minutes
START_TIME = time.time()

# Create persistent directories on first startup; fail early with a clear,
# actionable message if the data directory is missing or unwritable.
for _required_dir in (DATA_DIR, SETTINGS_DIR, AUDIO_DIR, LOGS_DIR, STATIC_DIR, TEMPLATES_DIR):
    try:
        os.makedirs(_required_dir, exist_ok=True)
    except OSError as _exc:
        raise SystemExit(
            f"[athan-system] Cannot create required directory '{_required_dir}': {_exc}\n"
            f"           Check filesystem permissions, or set ATHAN_DATA_DIR to a "
            f"writable location (currently: {DATA_DIR})."
        )

# Log rotation: 10MB max, keep 5 backups
health_log_path = os.path.join(LOGS_DIR, 'health.log')
health_handler = RotatingFileHandler(
    health_log_path, maxBytes=10 * 1024 * 1024, backupCount=5
)
health_handler.setFormatter(logging.Formatter('[%(asctime)s] %(levelname)s: %(message)s'))

# ===== LOGGING INFRASTRUCTURE =====
# Root application logger
_app_logger = logging.getLogger('athan')
_app_logger.setLevel(getattr(logging, LOG_LEVEL_NAME, logging.INFO))
_app_logger.propagate = False  # Prevent double stdout output

# Operational log file handler (athan.log)
operational_log_path = os.path.join(LOGS_DIR, 'athan.log')
operational_handler = RotatingFileHandler(
    operational_log_path, maxBytes=10 * 1024 * 1024, backupCount=5
)
operational_handler.setFormatter(logging.Formatter('[%(asctime)s] %(levelname)s: %(message)s'))

# Stdout handler for container log capture
_stdout_handler = logging.StreamHandler(sys.stdout)
_stdout_handler.setFormatter(logging.Formatter('[%(asctime)s] %(levelname)s: %(message)s'))

if LOG_TO_FILE:
    _app_logger.addHandler(health_handler)
    _app_logger.addHandler(operational_handler)
_app_logger.addHandler(_stdout_handler)


def _log(level, message):
    """Log a message at the given level through the app logger."""
    try:
        getattr(_app_logger, level)(message)
    except Exception:
        pass

# ===== PRAYER TIME CALCULATIONS =====
class PrayerTimeCalculator:
    """Self-contained prayer time calculator using astronomical formulas"""

    def __init__(self, calculation_method='ISNA'):
        self.calculation_methods = {
            'ISNA': {'fajr_angle': 15, 'isha_angle': 15},
            'Muslim_World_League': {'fajr_angle': 18, 'isha_angle': 17},
            'Egyptian': {'fajr_angle': 19.5, 'isha_angle': 17.5},
            'Karachi': {'fajr_angle': 18, 'isha_angle': 18},
            'Tehran': {'fajr_angle': 17.7, 'isha_angle': 14},
            'Jafari': {'fajr_angle': 16, 'isha_angle': 14}
        }
        self.method = self.calculation_methods.get(calculation_method, self.calculation_methods['ISNA'])

    def julian_day(self, year, month, day):
        """Calculate Julian day number"""
        if month <= 2:
            year -= 1
            month += 12
        a = year // 100
        b = 2 - a + a // 4
        return int(365.25 * (year + 4716)) + int(30.6001 * (month + 1)) + day + b - 1524.5

    def sun_position(self, jd):
        """Calculate sun's position"""
        n = jd - 2451545.0
        L = (280.460 + 0.9856474 * n) % 360
        g = math.radians((357.528 + 0.9856003 * n) % 360)
        lambda_sun = math.radians(L + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g))

        # Sun's declination
        declination = math.asin(math.sin(lambda_sun) * math.sin(math.radians(23.439)))

        # Equation of time
        alpha = math.atan2(math.cos(math.radians(23.439)) * math.sin(lambda_sun), math.cos(lambda_sun))
        equation_time = 4 * (math.radians(L) - alpha) * 180 / math.pi

        return declination, equation_time

    def prayer_time_angle(self, angle, declination, latitude):
        """Calculate hour angle for given elevation angle"""
        lat_rad = math.radians(latitude)
        angle_rad = math.radians(angle)

        numerator = math.sin(angle_rad) - math.sin(declination) * math.sin(lat_rad)
        denominator = math.cos(declination) * math.cos(lat_rad)

        if abs(numerator / denominator) > 1:
            return None  # No sunrise/sunset (polar regions)

        return math.acos(numerator / denominator)

    def calculate_prayer_times(self, date, latitude, longitude, timezone_offset=0):
        """Calculate prayer times for given date and location"""
        year, month, day = date
        jd = self.julian_day(year, month, day)
        declination, equation_time = self.sun_position(jd)

        # Convert longitude to time zone
        time_zone = longitude / 15.0

        # Calculate prayer times
        times = {}

        # Sunrise and Sunset
        sunrise_angle = self.prayer_time_angle(-0.8333, declination, latitude)
        if sunrise_angle:
            sunrise_time = 12 - sunrise_angle * 180 / (15 * math.pi)
            sunset_time = 12 + sunrise_angle * 180 / (15 * math.pi)
        else:
            sunrise_time = sunset_time = 12  # Default for polar regions

        # Fajr
        fajr_angle = self.prayer_time_angle(-self.method['fajr_angle'], declination, latitude)
        if fajr_angle:
            times['fajr'] = 12 - fajr_angle * 180 / (15 * math.pi)
        else:
            times['fajr'] = sunrise_time - 1.5  # Fallback

        # Sunrise
        times['sunrise'] = sunrise_time

        # Dhuhr (Solar noon)
        times['dhuhr'] = 12

        # Sunset
        times['sunset'] = sunset_time

        # Maghrib
        times['maghrib'] = sunset_time + 3/60  # 3 minutes after sunset

        # Asr calculation using precise astronomical method
        lat_rad = math.radians(latitude)

        # Step 1: Calculate solar declination angle and equation of time (already done above)

        # Step 2: Calculate the sun's elevation angle at solar noon
        # Solar elevation at noon = 90° - |latitude - declination|
        solar_noon_elevation = math.pi/2 - abs(lat_rad - declination)

        # Step 3: Calculate Asr shadow factor
        # Standard Shafi method: shadow = object + shadow_at_noon
        # shadow_at_noon = cot(solar_noon_elevation)
        noon_shadow_cot = math.cos(solar_noon_elevation) / math.sin(solar_noon_elevation)

        # Asr occurs when total shadow = 1 * object_height + noon_shadow
        # This means: cot(asr_elevation) = 1 + cot(noon_elevation)
        asr_shadow_cot = 1.0 + noon_shadow_cot

        # Step 4: Calculate Asr solar elevation angle
        if asr_shadow_cot > 0:
            asr_elevation = math.atan(1.0 / asr_shadow_cot)

            # Convert to solar altitude (angle above horizon)
            asr_altitude_deg = math.degrees(asr_elevation)

            # Step 5: Calculate hour angle using spherical trigonometry
            # cos(hour_angle) = (sin(altitude) - sin(lat)*sin(dec)) / (cos(lat)*cos(dec))
            sin_asr_alt = math.sin(asr_elevation)
            sin_lat = math.sin(lat_rad)
            cos_lat = math.cos(lat_rad)
            sin_dec = math.sin(declination)
            cos_dec = math.cos(declination)

            denominator = cos_lat * cos_dec
            if abs(denominator) > 1e-10:  # Avoid division by zero
                cos_hour_angle = (sin_asr_alt - sin_lat * sin_dec) / denominator

                # Ensure cos_hour_angle is within valid range [-1, 1]
                cos_hour_angle = max(-1.0, min(1.0, cos_hour_angle))

                hour_angle_rad = math.acos(cos_hour_angle)
                hour_angle_deg = math.degrees(hour_angle_rad)

                # Asr is in the afternoon, so add the hour angle to solar noon
                times['asr'] = 12.0 + hour_angle_deg / 15.0
            else:
                times['asr'] = (times['dhuhr'] + times['maghrib']) / 2
        else:
            times['asr'] = (times['dhuhr'] + times['maghrib']) / 2

        # Isha
        isha_angle = self.prayer_time_angle(-self.method['isha_angle'], declination, latitude)
        if isha_angle:
            times['isha'] = 12 + isha_angle * 180 / (15 * math.pi)
        else:
            times['isha'] = times['maghrib'] + 1.5  # Fallback

        # Apply longitude and timezone corrections
        for prayer in times:
            times[prayer] = times[prayer] - time_zone + timezone_offset - equation_time / 60

            # Convert to 24-hour format and ensure valid range
            times[prayer] = times[prayer] % 24
            if times[prayer] < 0:
                times[prayer] += 24

        return times

    def format_time(self, decimal_time):
        """Convert decimal time to HH:MM format"""
        hours = int(decimal_time)
        minutes = int((decimal_time - hours) * 60)
        return f"{hours:02d}:{minutes:02d}"

# ===== SETTINGS =====
def load_settings():
    defaults = {
        "enabled_prayers": {
            "fajr": True,
            "dhuhr": True,
            "asr": True,
            "maghrib": True,
            "isha": True
        },
        "cast_name": "Athan Speaker Group",
        "athan_volume": 50,
        "timezone": "America/New_York",
        "location": {
            "latitude": 40.7128,
            "longitude": -74.0060,
            "city": "New York, NY"
        },
        "calculation_method": "ISNA",
        "athan_files": {
            "fajr": "athan_fajr.mp3",
            "dhuhr": "athan_dhuhr.mp3",
            "asr": "athan_asr.mp3",
            "maghrib": "athan_maghrib.mp3",
            "isha": "athan_isha.mp3"
        }
    }

    if os.path.exists(SETTINGS_FILE):
        with open(SETTINGS_FILE, 'r') as f:
            existing_settings = json.load(f)

        # Convert old prayer key format (Fajr -> fajr) if needed.
        # This must happen BEFORE the defaults merge below: otherwise the
        # lowercase defaults (fajr, dhuhr, ...) are merged into the dict
        # first and would overwrite the user's legacy values (e.g. a
        # legacy {"Fajr": false} would silently come back enabled).
        if isinstance(existing_settings.get('enabled_prayers'), dict):
            old_prayers = existing_settings['enabled_prayers'].copy()
            existing_settings['enabled_prayers'] = {}
            for prayer, enabled in old_prayers.items():
                prayer_key = prayer.lower()
                existing_settings['enabled_prayers'][prayer_key] = enabled

        # Merge existing settings with defaults
        for key, value in defaults.items():
            if key not in existing_settings:
                existing_settings[key] = value
            elif isinstance(value, dict) and isinstance(existing_settings[key], dict):
                # Merge nested dictionaries
                for nested_key, nested_value in value.items():
                    if nested_key not in existing_settings[key]:
                        existing_settings[key][nested_key] = nested_value

        return existing_settings

    return defaults

def save_settings(settings):
    """Save settings to disk atomically to prevent corruption."""
    tmp_file = SETTINGS_FILE + '.tmp'
    try:
        with open(tmp_file, 'w') as f:
            json.dump(settings, f, indent=2)
        try:
            os.replace(tmp_file, SETTINGS_FILE)
        except OSError:
            # os.replace can fail on bind mounts; fall back to direct write
            with open(SETTINGS_FILE, 'w') as f:
                json.dump(settings, f, indent=2)
    except Exception:
        # Clean up temp file on failure
        try:
            os.remove(tmp_file)
        except OSError:
            pass
        raise

settings = load_settings()

# ===== FLASK APP =====
try:
    app = Flask(__name__, static_folder=STATIC_DIR, template_folder=TEMPLATES_DIR)
except Exception:
    # Dummy app to allow module import in tests
    class DummyApp:
        def __init__(self):
            self.config = {}
        def after_request(self, func):
            return func
        def errorhandler(self, code):
            def decorator(f):
                return f
            return decorator
        def route(self, *args, **kwargs):
            def decorator(f):
                return f
            return decorator
    app = DummyApp()

# Security headers to reduce browser warnings
@app.after_request
def add_security_headers(response):
    # Add security headers
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'

    # Content Security Policy for safer execution
    csp = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "connect-src 'self'; "
        "media-src 'self'; "
        "font-src 'self'"
    )
    response.headers['Content-Security-Policy'] = csp

    return response
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE


@app.errorhandler(413)
def request_entity_too_large(_error):
    """Return a JSON error when a request body exceeds MAX_CONTENT_LENGTH."""
    return jsonify({
        'success': False,
        'error': (
            f"Request too large. The maximum audio file size is "
            f"{MAX_AUDIO_FILE_MB} MB - please upload a smaller file."
        )
    }), 413


@app.route('/audio/<path:filename>')
def serve_audio(filename):
    """Serve user audio files from the persistent data directory.

    Audio lives under DATA_DIR/audio (not app/static) since v1.3.2 so personal
    audio survives updates and backs up with the rest of the application data.
    send_from_directory safely rejects path-traversal attempts.
    """
    return send_from_directory(AUDIO_DIR, filename)

# ===== UTILITIES =====
def get_server_ip():
    """Return the LAN IP of this server for Chromecast to fetch media."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        # Validate the IP is not a loopback or link-local address
        if ip != '127.0.0.1' and not ip.startswith('169.254.'):
            return ip
    except Exception:
        pass
    finally:
        s.close()

    # Fallback: resolve hostname
    try:
        ip = socket.gethostbyname(socket.gethostname())
        if ip != '127.0.0.1' and not ip.startswith('169.254.'):
            return ip
    except Exception:
        pass

    # Last resort: return 127.0.0.1 — works only if Chromecast is on the same host
    return '127.0.0.1'

def cleanup_old_connections():
    """Clean up old cached connections and force garbage collection"""
    global CAST_CACHE, LAST_CLEANUP

    current_time = time.time()
    with CAST_LOCK:
        if current_time - LAST_CLEANUP < CLEANUP_INTERVAL:
            return

        _log('info', "Cleaning up old connections...")

        # Clean up old cached connections
        expired_keys = []
        for key, (cast, timestamp) in CAST_CACHE.items():
            if current_time - timestamp > CAST_CACHE_TIMEOUT:
                expired_keys.append(key)
                try:
                    if hasattr(cast, 'disconnect'):
                        cast.disconnect()
                except Exception:
                    pass

        for key in expired_keys:
            del CAST_CACHE[key]

        # Force garbage collection
        gc.collect()
        LAST_CLEANUP = current_time
        _log('debug', f"Cleaned up {len(expired_keys)} old connections")

def get_cast():
    """Discover and return the named Chromecast device with connection management."""
    cleanup_old_connections()

    with SETTINGS_LOCK:
        cast_name = settings['cast_name']

    current_time = time.time()

    # Check cache first
    with CAST_LOCK:
        if cast_name in CAST_CACHE:
            cached_cast, timestamp = CAST_CACHE[cast_name]
            if current_time - timestamp < CAST_CACHE_TIMEOUT:
                try:
                    # Verify the connection is still good
                    if hasattr(cached_cast, 'status') and cached_cast.status:
                        return cached_cast
                except Exception:
                    # Connection is bad, remove from cache
                    del CAST_CACHE[cast_name]

    try:
        _log('debug', f"Discovering Chromecast device: {cast_name}")
        # Set a shorter timeout for discovery
        chromecasts, browser = pychromecast.get_chromecasts(timeout=10)

        cast = next((c for c in chromecasts if c.name == cast_name), None)
        if cast:
            # Set shorter timeouts
            cast.socket_client.timeout = 10
            cast.wait(timeout=15)

            # Cache the connection
            with CAST_LOCK:
                CAST_CACHE[cast_name] = (cast, current_time)

            # Clean up browser to prevent socket leaks
            if browser:
                browser.stop_discovery()

            return cast
        else:
            _log('warning', f"Cast device '{cast_name}' not found")
            # Clean up browser
            if browser:
                browser.stop_discovery()
            return None

    except Exception as e:
        _log('error', f"Error finding cast: {e}")
        return None

# ===== HEALTH MONITORING =====
def log_health_message(message, level="INFO"):
    """Log health monitoring messages with rotation.

    Writes to both health.log file and the app logger (stdout + operational log).
    The handlers apply their own timestamp/level prefixes, so the raw message is
    passed through unchanged (v1.3.1 pre-formatted it here, producing doubled
    prefixes in health.log, athan.log and stdout - fixed in v1.3.2).
    """
    # Write to rotating health log file directly (always, regardless of LOG_TO_FILE)
    try:
        level_map = {
            "INFO": logging.INFO,
            "WARNING": logging.WARNING,
            "ERROR": logging.ERROR,
            "CRITICAL": logging.CRITICAL,
        }
        health_handler.log(level_map.get(level, logging.INFO), message)
    except Exception:
        pass

    # Route through app logger for stdout and operational log
    _log(level.lower(), message)

def check_memory_usage():
    """Check current memory usage"""
    try:
        process = psutil.Process()
        memory_mb = process.memory_info().rss / 1024 / 1024

        if memory_mb > MAX_MEMORY_MB:
            log_health_message(f"Memory usage critical: {memory_mb:.1f}MB (limit: {MAX_MEMORY_MB}MB)", "WARNING")
            return False
        else:
            _log('debug', f"Memory usage OK: {memory_mb:.1f}MB")
            return True
    except Exception as e:
        log_health_message(f"Error checking memory: {e}", "ERROR")
        return True  # Don't restart on check error

def check_open_files():
    """Check number of open file descriptors"""
    try:
        process = psutil.Process()
        open_files = process.num_fds()

        if open_files > MAX_OPEN_FILES:
            log_health_message(f"Open files critical: {open_files} (limit: {MAX_OPEN_FILES})", "WARNING")
            return False
        else:
            _log('debug', f"Open files OK: {open_files}")
            return True
    except Exception as e:
        log_health_message(f"Error checking open files: {e}", "ERROR")
        return True  # Don't restart on check error

def check_uptime():
    """Check application uptime"""
    try:
        uptime_hours = (time.time() - START_TIME) / 3600

        if MAX_UPTIME_HOURS > 0 and uptime_hours > MAX_UPTIME_HOURS:
            log_health_message(f"Uptime exceeded: {uptime_hours:.1f}h (limit: {MAX_UPTIME_HOURS}h)", "WARNING")
            return False
        else:
            if MAX_UPTIME_HOURS > 0:
                _log('debug', f"Uptime OK: {uptime_hours:.1f}h")
            else:
                _log('debug', f"Uptime: {uptime_hours:.1f}h (unlimited)")
            return True
    except Exception as e:
        log_health_message(f"Error checking uptime: {e}", "ERROR")
        return True

def check_disk_space():
    """Check available disk space on the root filesystem.

    Returns True if disk usage is below 80%, False if above 90%.
    Logs warnings at 80%, 90%, and 95% thresholds.
    """
    try:
        usage = shutil.disk_usage('/')
        total_gb = usage.total / (1024 ** 3)
        used_gb = usage.used / (1024 ** 3)
        free_gb = usage.free / (1024 ** 3)
        percent_used = (usage.used / usage.total) * 100 if usage.total > 0 else 0

        if percent_used >= 95:
            log_health_message(
                f"Disk space critical: {percent_used:.1f}% used ({used_gb:.1f}GB / {total_gb:.1f}GB, {free_gb:.2f}GB free)",
                "CRITICAL"
            )
            return False
        elif percent_used >= 90:
            log_health_message(
                f"Disk space warning: {percent_used:.1f}% used ({used_gb:.1f}GB / {total_gb:.1f}GB, {free_gb:.2f}GB free)",
                "WARNING"
            )
            return False
        elif percent_used >= 80:
            log_health_message(
                f"Disk space caution: {percent_used:.1f}% used ({used_gb:.1f}GB / {total_gb:.1f}GB, {free_gb:.2f}GB free)",
                "WARNING"
            )
            return True
        else:
            _log('debug', f"Disk space OK: {percent_used:.1f}% used ({used_gb:.1f}GB / {total_gb:.1f}GB, {free_gb:.2f}GB free)")
            return True
    except Exception as e:
        log_health_message(f"Error checking disk space: {e}", "ERROR")
        return True  # Don't restart on check error

def check_audio_storage():
    """Check audio directory storage usage.

    Returns True if within limits, False if exceeded.
    """
    try:
        if not os.path.exists(AUDIO_DIR):
            return True

        total_bytes = 0
        file_count = 0
        for root, dirs, files in os.walk(AUDIO_DIR):
            for f in files:
                fp = os.path.join(root, f)
                try:
                    total_bytes += os.path.getsize(fp)
                    file_count += 1
                except OSError:
                    pass

        total_mb = total_bytes / (1024 * 1024)
        max_bytes = MAX_AUDIO_TOTAL_MB * 1024 * 1024

        if total_bytes > max_bytes:
            log_health_message(
                f"Audio storage exceeded: {total_mb:.1f}MB / {MAX_AUDIO_TOTAL_MB}MB ({file_count} files)",
                "WARNING"
            )
            return False

        _log('debug', f"Audio storage OK: {total_mb:.1f}MB ({file_count} files)")
        return True
    except Exception as e:
        _log('error', f"Error checking audio storage: {e}")
        return True  # Don't restart on check error

def restart_application():
    """Restart the application gracefully"""
    log_health_message("Initiating application restart...", "INFO")

    try:
        # Stop the scheduler
        if scheduler.running:
            scheduler.shutdown(wait=False)

        # Clean up connections
        cleanup_old_connections()

        # Force garbage collection
        gc.collect()

        # Exit with code that systemd will restart
        log_health_message("Exiting for restart...", "INFO")
        sys.exit(1)

    except Exception as e:
        log_health_message(f"Error during restart: {e}", "ERROR")
        sys.exit(1)

def perform_health_check():
    """Perform comprehensive health check"""
    log_health_message("Performing health check...")

    checks = [
        ("Memory usage", check_memory_usage),
        ("Open files", check_open_files),
        ("Uptime", check_uptime),
        ("Disk space", check_disk_space),
        ("Audio storage", check_audio_storage),
    ]

    failed_checks = []

    for check_name, check_func in checks:
        try:
            if not check_func():
                failed_checks.append(check_name)
        except Exception as e:
            log_health_message(f"Health check error in {check_name}: {e}", "ERROR")

    if failed_checks:
        log_health_message(f"Health check failed: {', '.join(failed_checks)}", "WARNING")
        restart_application()
    else:
        log_health_message("Health check passed")

def get_available_casts():
    """Get list of available Chromecast devices"""
    try:
        chromecasts, browser = pychromecast.get_chromecasts(timeout=10)
        cast_names = [cast.name for cast in chromecasts]

        # Clean up browser to prevent socket leaks
        if browser:
            browser.stop_discovery()

        return cast_names
    except Exception as e:
        _log('error', f"Error getting available casts: {e}")
        return []

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def is_valid_youtube_url(url):
    """Check if URL is a valid YouTube URL"""
    youtube_regex = re.compile(
        r'(https?://)?(www\.)?(youtube|youtu|youtube-nocookie)\.(com|be)/'
        r'(watch\?v=|embed/|v/|.+\?v=)?([^&=%\?]{11})'
    )
    return youtube_regex.match(url) is not None

def download_youtube_audio(url, filename):
    """Download audio from YouTube video"""
    try:
        # Ensure filename has .mp3 extension
        if not filename.lower().endswith('.mp3'):
            filename += '.mp3'

        # Secure the filename
        safe_filename = secure_filename(filename)
        base_name = safe_filename.replace('.mp3', '')
        output_path = os.path.join(AUDIO_DIR, safe_filename)

        # Check if file already exists
        if os.path.exists(output_path):
            return False, f"File '{safe_filename}' already exists"

        # Check total audio storage before downloading
        current_total_bytes = 0
        try:
            if os.path.exists(AUDIO_DIR):
                for f in os.listdir(AUDIO_DIR):
                    fp = os.path.join(AUDIO_DIR, f)
                    if os.path.isfile(fp):
                        current_total_bytes += os.path.getsize(fp)
        except OSError:
            pass

        max_bytes = MAX_AUDIO_TOTAL_MB * 1024 * 1024
        if current_total_bytes > max_bytes:
            current_mb = current_total_bytes / (1024 * 1024)
            return False, f"Audio storage full: {current_mb:.1f}MB / {MAX_AUDIO_TOTAL_MB}MB"

        _log('info', f"Starting YouTube download: {url} -> {safe_filename}")

        # Configure yt-dlp options
        ydl_opts = {
            'format': 'bestaudio/m4a/best',
            'outtmpl': os.path.join(AUDIO_DIR, f'{base_name}.%(ext)s'),
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
            'quiet': True,
            'no_warnings': True,
            # Browser-like headers to avoid YouTube 403 Forbidden errors
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-us,en;q=0.5',
                'Sec-Fetch-Mode': 'navigate',
            },
            # Prefer m3u8 HLS URLs which are more reliable for audio-only streams
            'extractor_args': {'youtube': {'m3u8_hls_format': 'format_id'}},
        }

        # Try to find ffmpeg location using multiple methods
        ffmpeg_path = None

        # Method 1: Try common locations
        ffmpeg_locations = ['/usr/bin/ffmpeg', '/usr/local/bin/ffmpeg', '/opt/homebrew/bin/ffmpeg']
        for location in ffmpeg_locations:
            if os.path.exists(location):
                ffmpeg_path = os.path.dirname(location)
                break

        # Method 2: Try using 'which' command
        if not ffmpeg_path:
            try:
                result = subprocess.run(['which', 'ffmpeg'], capture_output=True, text=True)
                if result.returncode == 0 and result.stdout.strip():
                    ffmpeg_path = os.path.dirname(result.stdout.strip())
            except:
                pass

        # Method 3: Try using PATH environment variable
        if not ffmpeg_path:
            ffmpeg_exe = shutil.which('ffmpeg')
            if ffmpeg_exe:
                ffmpeg_path = os.path.dirname(ffmpeg_exe)

        if ffmpeg_path:
            ydl_opts['ffmpeg_location'] = ffmpeg_path
            _log('debug', f"Found ffmpeg at: {ffmpeg_path}")
        else:
            _log('warning', "ffmpeg not found, trying fallback methods")
            # Set explicit paths as fallback
            ydl_opts['ffmpeg_location'] = '/usr/bin'

        # Download and convert the audio
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            # First, extract info to verify the video exists
            info = ydl.extract_info(url, download=False)
            video_title = info.get('title', 'Unknown')
            _log('info', f"Found video: {video_title}")

            # Now download
            ydl.download([url])

        # Check if the file was created with the expected name
        if os.path.exists(output_path):
            _log('info', f"Successfully downloaded: {safe_filename}")
            return True, f"Successfully downloaded '{safe_filename}'"

        # If exact filename not found, look for any mp3 files with the base name
        found_files = []
        for file in os.listdir(AUDIO_DIR):
            if file.startswith(base_name) and file.endswith('.mp3'):
                found_files.append(file)

        if found_files:
            # Rename the first found file to our desired name
            found_file = found_files[0]
            old_path = os.path.join(AUDIO_DIR, found_file)
            os.rename(old_path, output_path)
            _log('info', f"Renamed {found_file} to {safe_filename}")
            return True, f"Successfully downloaded and renamed to '{safe_filename}'"

        return False, f"Download completed but output file not found: {safe_filename}"

    except yt_dlp.utils.DownloadError as e:
        error_msg = str(e)
        _log('error', f"yt-dlp download error: {error_msg}")
        if "Video unavailable" in error_msg:
            return False, "Video is unavailable or private"
        elif "not available" in error_msg.lower():
            return False, "Video is not available in your region"
        else:
            return False, f"Download error: {error_msg}"
    except Exception as e:
        _log('error', f"Error downloading YouTube audio: {e}")
        import traceback
        traceback.print_exc()
        return False, f"Download failed: {str(e)}"

# ===== ATHAN PLAYBACK =====
def _enforce_volume(cast, target_volume_0_to_1, max_retries=3):
    """Set and verify Chromecast volume before playback.

    Returns True if volume was successfully applied, False otherwise.
    """
    for attempt in range(1, max_retries + 1):
        try:
            # Ensure the cast object is alive
            if hasattr(cast, 'status') and cast.status is None:
                _log('debug', f"  Volume: device status is None, skipping")
                return False

            cast.set_volume(target_volume_0_to_1)

            # Small delay to let the device apply the volume change
            time.sleep(0.15)

            # Verify volume was applied (cast.status.volume may not exist for all devices)
            if hasattr(cast, 'status') and cast.status and hasattr(cast.status, 'volume'):
                actual = cast.status.volume.get('volume', 0) if isinstance(cast.status.volume, dict) else cast.status.volume
                if isinstance(actual, (int, float)):
                    diff = abs(actual - target_volume_0_to_1)
                    _log('debug', f"  Volume set to {target_volume_0_to_1:.2f}, verified {actual:.2f} (diff {diff:.3f})")
                    if diff < 0.05:
                        return True
                else:
                    _log('debug', f"  Volume set to {target_volume_0_to_1:.2f}, verified (type {type(actual).__name__})")
                    return True
            else:
                # No status available — trust the set_volume call
                _log('debug', f"  Volume set to {target_volume_0_to_1:.2f} (no status to verify)")
                return True

        except Exception as e:
            _log('warning', f"  Volume set attempt {attempt}/{max_retries} failed: {e}")
            if attempt < max_retries:
                time.sleep(0.2)
                # Try refreshing the connection
                try:
                    if hasattr(cast, 'status') and cast.status is None:
                        cast.wait(timeout=5)
                except Exception:
                    pass

    _log('warning', f"  Volume enforcement failed after {max_retries} attempts")
    return False


def play_athan(prayer_name=None):
    """Play athan for specific prayer or default, enforcing configured volume first."""
    cast = get_cast()
    if not cast:
        with SETTINGS_LOCK:
            cast_name = settings['cast_name']
        _log('error', f"Cast '{cast_name}' not found.")
        return False

    # Read the latest volume from settings (never use cached values)
    with SETTINGS_LOCK:
        target_vol_pct = settings.get('athan_volume', 50)
        enabled_prayers = settings.get('enabled_prayers', {}).copy()
        athan_files = settings.get('athan_files', {}).copy()
        cast_name = settings['cast_name']
    target_vol = max(0.0, min(1.0, target_vol_pct / 100.0))
    _log('info', f"Enforcing Athan volume: {target_vol_pct}% ({target_vol:.2f})")

    try:
        # Enforce volume BEFORE any media operation
        volume_ok = _enforce_volume(cast, target_vol)
        if not volume_ok:
            _log('warning', f"Could not enforce volume to {target_vol:.2f}, proceeding with current volume")

        mc = cast.media_controller
        server_ip = get_server_ip()

        # Determine which audio file to play
        if prayer_name and prayer_name.lower() in athan_files:
            audio_file = athan_files[prayer_name.lower()]

            # Handle random selection
            if audio_file == 'random':
                available_files = get_available_audio_files()
                if available_files:
                    audio_file = random.choice(available_files)
                    _log('debug', f"Random selection: {audio_file}")
                else:
                    return False  # No files available
        elif prayer_name == 'default' or not prayer_name:
            # For test/default athan, play a random available file
            available_files = get_available_audio_files()
            if available_files:
                audio_file = random.choice(available_files)
                _log('debug', f"Test athan - random selection: {audio_file}")
            else:
                _log('error', "No audio files available for test athan")
                return False
        else:
            # Fallback for unknown prayer names
            available_files = get_available_audio_files()
            if available_files:
                audio_file = random.choice(available_files)
                _log('debug', f"Fallback - random selection: {audio_file}")
            else:
                return False

        media_url = f"http://{server_ip}:{PORT}/audio/{audio_file}"
        _log('info', f"Casting {prayer_name or 'Default'} Athan from URL: {media_url}")

        # Set timeouts for media operations
        mc.play_media(media_url, 'audio/mp3')

        # Use shorter timeout for blocking
        try:
            mc.block_until_active(timeout=30)
        except:
            _log('warning', "Timeout waiting for media to become active")

        mc.play()
        _log('info', f"{prayer_name or 'Default'} Athan casted successfully.")

        # Don't keep reference to media controller
        mc = None
        return True

    except Exception as e:
        _log('error', f"Error playing athan: {e}")
        # Clear any cached connection on error
        with CAST_LOCK:
            if cast_name in CAST_CACHE:
                del CAST_CACHE[cast_name]
        return False

# ===== SCHEDULING =====
calculator = PrayerTimeCalculator(settings.get('calculation_method', 'ISNA'))
scheduler = BackgroundScheduler(timezone=pytz.timezone(settings['timezone']))

def schedule_today_prayers():
    """Schedule all prayers for today"""
    # Remove existing prayer jobs
    for job in scheduler.get_jobs():
        if job.id.startswith('prayer_'):
            scheduler.remove_job(job.id)

    tz = pytz.timezone(settings['timezone'])
    now = datetime.now(tz)
    date_tuple = (now.year, now.month, now.day)

    # Calculate timezone offset in hours
    offset = now.utcoffset().total_seconds() / 3600 if now.utcoffset() else 0

    # Calculate prayer times
    times = calculator.calculate_prayer_times(
        date_tuple,
        settings['location']['latitude'],
        settings['location']['longitude'],
        offset
    )

    # Schedule enabled prayers
    for prayer_name, decimal_time in times.items():
        if prayer_name in ['sunrise', 'sunset']:  # Skip sunrise and sunset
            continue

        prayer_key = prayer_name.lower()
        if not settings['enabled_prayers'].get(prayer_key, False):
            continue

        # Convert decimal hours to a datetime with full precision (v1.3.1
        # truncated to whole minutes, firing prayers up to 59s early; fixed
        # in v1.3.2 by keeping the fractional part as a timedelta).
        hours = int(decimal_time)
        fractional_minutes = (decimal_time - hours) * 60

        run_time = tz.localize(
            datetime(now.year, now.month, now.day, hours)
        ) + timedelta(minutes=fractional_minutes)

        # Only schedule if time hasn't passed today
        if run_time > now:
            job_id = f"prayer_{prayer_key}"
            scheduler.add_job(
                lambda pn=prayer_key: play_athan(pn),
                'date',
                run_date=run_time,
                id=job_id
            )
            _log('info', f"Scheduled {prayer_name.title()} at {run_time.strftime('%H:%M:%S')}")

def get_today_prayer_times():
    """Get formatted prayer times for today in chronological order"""
    tz = pytz.timezone(settings['timezone'])
    now = datetime.now(tz)
    date_tuple = (now.year, now.month, now.day)

    offset = now.utcoffset().total_seconds() / 3600 if now.utcoffset() else 0

    times = calculator.calculate_prayer_times(
        date_tuple,
        settings['location']['latitude'],
        settings['location']['longitude'],
        offset
    )

    # Always return prayers in chronological order
    prayer_order = ['fajr', 'dhuhr', 'asr', 'maghrib', 'isha']

    # Use OrderedDict to maintain order
    formatted_times = OrderedDict()

    for prayer in prayer_order:
        if prayer in times:
            formatted_times[prayer] = calculator.format_time(times[prayer])
        else:
            # Fallback time if calculation fails
            formatted_times[prayer] = "00:00"

    return formatted_times

# ===== ROUTES =====
@app.route('/')
def index():
    """Main dashboard"""
    prayer_times = get_today_prayer_times()
    available_casts = get_available_casts()
    return render_template('index.html',
                         settings=settings,
                         prayer_times=prayer_times,
                         available_casts=available_casts,
                         timezones=sorted(pytz.common_timezones),
                         calculation_methods=list(calculator.calculation_methods.keys()))

@app.route('/api/settings', methods=['GET', 'POST'])
def handle_settings():
    """Get or update settings"""
    if request.method == 'GET':
        return jsonify(settings)

    try:
        data = request.json

        # Update settings
        if 'cast_name' in data:
            settings['cast_name'] = data['cast_name']
        if 'athan_volume' in data:
            vol = data['athan_volume']
            try:
                vol = max(0, min(100, int(vol)))
            except (TypeError, ValueError):
                vol = settings.get('athan_volume', 50)
            settings['athan_volume'] = vol
        if 'timezone' in data:
            settings['timezone'] = data['timezone']
        if 'location' in data:
            settings['location'].update(data['location'])
        if 'enabled_prayers' in data:
            settings['enabled_prayers'].update(data['enabled_prayers'])
        if 'calculation_method' in data:
            settings['calculation_method'] = data['calculation_method']
            global calculator
            calculator = PrayerTimeCalculator(data['calculation_method'])
        if 'athan_files' in data:
            settings['athan_files'].update(data['athan_files'])

        save_settings(settings)

        # Reschedule prayers
        schedule_today_prayers()

        return jsonify({"success": True, "message": "Settings updated successfully"})

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400

@app.route('/api/prayer-times')
def api_prayer_times():
    """Get current prayer times"""
    return jsonify(get_today_prayer_times())

@app.route('/api/horizon-data')
def api_horizon_data():
    """Get data for the Horizon Countdown hero section"""
    tz = pytz.timezone(settings['timezone'])
    now = datetime.now(tz)
    date_tuple = (now.year, now.month, now.day)

    offset = now.utcoffset().total_seconds() / 3600 if now.utcoffset() else 0

    times = calculator.calculate_prayer_times(
        date_tuple,
        settings['location']['latitude'],
        settings['location']['longitude'],
        offset
    )

    # Convert decimal times to datetime objects for comparison
    def decimal_to_dt(decimal_time):
        h = int(decimal_time)
        m = int((decimal_time - h) * 60)
        return datetime(now.year, now.month, now.day, h, m)

    prayer_order = ['fajr', 'dhuhr', 'asr', 'maghrib', 'isha']
    prayer_labels = {'fajr': 'FAJR', 'dhuhr': 'DHUHR', 'asr': 'ASR', 'maghrib': 'MAGHRIB', 'isha': 'ISHA'}
    prayer_icons = {'fajr': '🌙', 'dhuhr': '☀️', 'asr': '🌤️', 'maghrib': '🌅', 'isha': '🌙'}

    prayer_times_dt = {}
    for p in prayer_order:
        if p in times:
            prayer_times_dt[p] = decimal_to_dt(times[p])

    # Sunrise and sunset
    sunrise_dt = decimal_to_dt(times.get('sunrise', 6))
    sunset_dt = decimal_to_dt(times.get('sunset', 18))

    # Determine day/night state
    now_dt = now.replace(tzinfo=None)
    is_daytime = sunrise_dt <= now_dt <= sunset_dt

    # Find next prayer
    next_prayer = None
    next_prayer_time = None
    for p in prayer_order:
        if p in prayer_times_dt:
            if prayer_times_dt[p] > now_dt:
                next_prayer = p
                next_prayer_time = prayer_times_dt[p]
                break

    # If no next prayer today, next is Fajr tomorrow
    if next_prayer is None:
        next_prayer = 'fajr'
        fajr_tomorrow = prayer_times_dt.get('fajr')
        if fajr_tomorrow:
            next_prayer_time = fajr_tomorrow + timedelta(days=1)
        else:
            next_prayer_time = now_dt + timedelta(hours=1)

    # Countdown
    countdown_seconds = int((next_prayer_time - now_dt).total_seconds())
    if countdown_seconds < 0:
        countdown_seconds = 0

    # Daylight progression (0-1)
    now_decimal = now.hour + now.minute / 60 + now.second / 3600
    sunrise_decimal = times.get('sunrise', 6)
    sunset_decimal = times.get('sunset', 18)
    day_duration = sunset_decimal - sunrise_decimal

    if is_daytime and day_duration > 0:
        day_progress = (now_decimal - sunrise_decimal) / day_duration
        day_progress = max(0, min(1, day_progress))
    else:
        day_progress = 0

    # Night progression (0-1): sunset → next sunrise
    if not is_daytime:
        night_duration = sunrise_decimal + 24 - sunset_decimal if sunrise_decimal < sunset_decimal else 0
        if night_duration > 0:
            # When before sunrise, treat now as "next day" for progress
            adjusted_now = now_decimal + 24 if now_decimal < sunrise_decimal else now_decimal
            night_progress = (adjusted_now - sunset_decimal) / night_duration
            night_progress = max(0, min(1, night_progress))
        else:
            night_progress = 0
    else:
        night_progress = 0

    # Prayer timeline positions (0-1 along the arc)
    prayer_timeline = []
    all_key_prayers = []
    if 'sunrise' in times:
        all_key_prayers.append(('sunrise', times['sunrise']))
    for p in prayer_order:
        if p in times:
            all_key_prayers.append((p, times[p]))
    if 'sunset' in times:
        all_key_prayers.append(('sunset', times['sunset']))

    min_time = min(t for _, t in all_key_prayers)
    max_time = max(t for _, t in all_key_prayers)
    time_range = max_time - min_time if max_time != min_time else 1

    for name, decimal_t in all_key_prayers:
        progress = (decimal_t - min_time) / time_range
        prayer_timeline.append({
            'name': name,
            'progress': round(progress, 4),
            'time': calculator.format_time(decimal_t),
            'is_prayer': name in prayer_order
        })

    # Convert sunrise/sunset to JavaScript timestamps for celestial positioning
    sunrise_ts = int(sunrise_dt.replace(tzinfo=pytz.timezone(settings['timezone'])).timestamp() * 1000)
    sunset_ts = int(sunset_dt.replace(tzinfo=pytz.timezone(settings['timezone'])).timestamp() * 1000)

    # Next sunrise for nighttime moon positioning
    next_sunrise_dt = decimal_to_dt(times.get('sunrise', 6))
    if next_sunrise_dt <= now_dt:
        next_sunrise_dt += timedelta(days=1)
    next_sunrise_ts = int(next_sunrise_dt.replace(tzinfo=pytz.timezone(settings['timezone'])).timestamp() * 1000)
    next_sunrise_formatted = f"{next_sunrise_dt.hour:02d}:{next_sunrise_dt.minute:02d}"
    tomorrow_label = " · Tomorrow" if next_sunrise_dt.day != now_dt.day else ""

    # Calendar dates (Gregorian + Hijri)
    gregorian_date = ""
    hijri_date = ""
    try:
        tz = pytz.timezone(settings['timezone'])
        today = datetime.now(tz).date()
        weekday = today.strftime("%A")
        gregorian_date = f"{weekday}, {today.strftime('%B')} {today.day}, {today.year}"
        if Gregorian is not None:
            hijri = Gregorian(today.year, today.month, today.day).to_hijri()
            hijri_month = hijri.month_name('en')
            hijri_date = f"{weekday}, {hijri.day} {hijri_month} {hijri.year} AH"
    except Exception:
        pass

    return jsonify({
        'is_daytime': is_daytime,
        'sunrise': calculator.format_time(times.get('sunrise', 6)),
        'sunset': calculator.format_time(times.get('sunset', 18)),
        'sunrise_ts': sunrise_ts,
        'sunset_ts': sunset_ts,
        'next_sunrise_ts': next_sunrise_ts,
        'next_sunrise_display': next_sunrise_formatted + tomorrow_label,
        'next_prayer': next_prayer,
        'next_prayer_label': prayer_labels.get(next_prayer, 'NEXT PRAYER'),
        'next_prayer_time': f"{next_prayer_time.hour:02d}:{next_prayer_time.minute:02d}" if next_prayer_time else '',
        'countdown_seconds': countdown_seconds,
        'countdown_hhmmss': f"{countdown_seconds // 3600:02d}:{(countdown_seconds % 3600) // 60:02d}:{countdown_seconds % 60:02d}",
        'day_progress': round(day_progress, 4) if is_daytime else 0,
        'night_progress': round(night_progress, 4) if not is_daytime else 0,
        'timezone': settings['timezone'],
        'gregorian_date': gregorian_date,
        'hijri_date': hijri_date
    })

@app.route('/api/play-athan', methods=['POST'])
def api_play_athan():
    """Play athan manually"""
    data = request.json or {}
    prayer_name = data.get('prayer', 'default')

    def play_async():
        success = play_athan(prayer_name)
        _log('info', f"Athan playback {'successful' if success else 'failed'}")

    threading.Thread(target=play_async, daemon=True).start()
    return jsonify({"success": True, "message": f"Playing {prayer_name} athan"})

@app.route('/api/test-connection')
def test_connection():
    """Test Chromecast connection"""
    cast = get_cast()
    if cast:
        return jsonify({
            "success": True,
            "cast_name": cast.name,
            "status": "connected"
        })
    return jsonify({"success": False, "error": "Cast device not found"}), 200

@app.route('/api/available-casts')
def api_available_casts():
    """Get available Chromecast devices"""
    return jsonify({"casts": get_available_casts()})

def get_timezone_for_coordinates(latitude, longitude):
    """Get timezone for given coordinates using timezonefinder"""
    try:
        # Import timezonefinder for timezone detection
        from timezonefinder import TimezoneFinder
        tf = TimezoneFinder()
        timezone = tf.timezone_at(lat=latitude, lng=longitude)
        return timezone
    except ImportError:
        _log('warning', "timezonefinder not available, trying alternative methods")
        # Fallback: use a simple web API for timezone lookup
        try:
            # Use a free timezone API
            url = f"http://worldtimeapi.org/api/timezone"
            with urllib.request.urlopen(url, timeout=5) as response:
                zones = json.loads(response.read().decode('utf-8'))

            # Try to find closest timezone based on coordinates
            # This is a simplified approach for common locations
            if -125 <= longitude <= -66 and 25 <= latitude <= 49:  # Continental US
                if longitude > -84:  # Eastern US
                    return "America/New_York"
                elif longitude > -101:  # Central US
                    return "America/Chicago"
                elif longitude > -115:  # Mountain US
                    return "America/Denver"
                else:  # Pacific US
                    return "America/Los_Angeles"
            elif 49 <= latitude <= 83 and -141 <= longitude <= -52:  # Canada
                if longitude > -90:  # Eastern Canada
                    return "America/Toronto"
                elif longitude > -115:  # Central Canada
                    return "America/Winnipeg"
                else:  # Western Canada
                    return "America/Vancouver"
            elif -10 <= latitude <= 61 and -25 <= longitude <= 45:  # Europe
                if longitude < 5:  # Western Europe
                    return "Europe/London"
                elif longitude < 15:  # Central Europe
                    return "Europe/Berlin"
                else:  # Eastern Europe
                    return "Europe/Istanbul"
            elif 10 <= latitude <= 40 and 25 <= longitude <= 75:  # Middle East/South Asia
                if longitude < 40:  # Middle East
                    return "Asia/Riyadh"
                elif longitude < 55:  # Central Asia
                    return "Asia/Dubai"
                else:  # South Asia
                    return "Asia/Karachi"
            elif -35 <= latitude <= -10 and 110 <= longitude <= 155:  # Australia
                if longitude < 130:  # Western Australia
                    return "Australia/Perth"
                elif longitude < 145:  # Central Australia
                    return "Australia/Adelaide"
                else:  # Eastern Australia
                    return "Australia/Sydney"

            return None  # Can't determine timezone
        except Exception as e:
            _log('error', f"Timezone lookup error: {e}")
            return None
    except Exception as e:
        _log('error', f"Timezone detection error: {e}")
        return None

def get_available_audio_files():
    """Get list of available audio files from the audio data directory"""
    audio_files = []

    if os.path.exists(AUDIO_DIR):
        for file in os.listdir(AUDIO_DIR):
            if file.lower().endswith(('.mp3', '.wav', '.m4a', '.aac', '.ogg')):
                audio_files.append(file)

    # Sort files alphabetically
    audio_files.sort()
    return audio_files

@app.route('/api/audio-files')
def api_audio_files():
    """Get available audio files from the audio data directory"""
    return jsonify({"audio_files": get_available_audio_files()})

@app.route('/api/upload-audio', methods=['POST'])
def upload_audio():
    """Upload audio file to the audio data directory"""
    try:
        # Check if file is present in request
        if 'audio_file' not in request.files:
            return jsonify({"success": False, "error": "No file uploaded"}), 400

        file = request.files['audio_file']

        # Check if file was selected
        if file.filename == '':
            return jsonify({"success": False, "error": "No file selected"}), 400

        # Check if file type is allowed
        if not allowed_file(file.filename):
            return jsonify({
                "success": False,
                "error": f"File type not allowed. Supported: {', '.join(ALLOWED_EXTENSIONS)}"
            }), 400

        # Secure the filename
        filename = secure_filename(file.filename)

        # Check if file already exists
        file_path = os.path.join(AUDIO_DIR, filename)
        if os.path.exists(file_path):
            return jsonify({
                "success": False,
                "error": f"File '{filename}' already exists"
            }), 400

        # Declared-size pre-check. NOTE: multipart parts sent by browsers
        # carry no per-part Content-Length header, so this is None for real
        # uploads and cannot be relied on - the authoritative per-file limit
        # is enforced on the actual saved size below (v1.3.1 relied solely on
        # this check plus a 16 MB framework cap, making the advertised 50 MB
        # limit unusable - fixed in v1.3.2).
        file_size_mb = file.content_length / (1024 * 1024) if file.content_length else 0
        if file_size_mb > MAX_AUDIO_FILE_MB:
            return jsonify({
                "success": False,
                "error": f"File too large: {file_size_mb:.1f}MB (max {MAX_AUDIO_FILE_MB}MB)"
            }), 400

        # Save the file
        file.save(file_path)

        # Enforce the per-file limit on the actual saved size
        actual_size_mb = os.path.getsize(file_path) / (1024 * 1024)
        if actual_size_mb > MAX_AUDIO_FILE_MB:
            try:
                os.remove(file_path)
            except OSError:
                pass
            _log('warning', f"Rejected oversized upload: {filename} ({actual_size_mb:.1f}MB)")
            return jsonify({
                "success": False,
                "error": f"File too large: {actual_size_mb:.1f}MB (max {MAX_AUDIO_FILE_MB}MB)"
            }), 400

        # Check total audio storage limit (sums real sizes on disk, including
        # the file just saved)
        current_total_mb = 0
        try:
            for f in os.listdir(AUDIO_DIR):
                fp = os.path.join(AUDIO_DIR, f)
                if os.path.isfile(fp):
                    current_total_mb += os.path.getsize(fp) / (1024 * 1024)
        except OSError:
            pass

        if current_total_mb > MAX_AUDIO_TOTAL_MB:
            try:
                os.remove(file_path)
            except OSError:
                pass
            return jsonify({
                "success": False,
                "error": f"Audio storage full: {current_total_mb:.1f}MB / {MAX_AUDIO_TOTAL_MB}MB"
            }), 413

        _log('info', f"Audio file uploaded: {filename} ({actual_size_mb:.1f}MB)")

        return jsonify({
            "success": True,
            "message": f"File '{filename}' uploaded successfully",
            "filename": filename
        })

    except RequestEntityTooLarge:
        # Raised by the framework while parsing the multipart body when the
        # request exceeds MAX_CONTENT_LENGTH. Return the same clear message
        # the endpoint's own size check uses (v1.3.1 surfaced this as an
        # opaque 500 - fixed in v1.3.2).
        _log('warning', "Rejected oversized upload request")
        return jsonify({
            "success": False,
            "error": f"File too large (max {MAX_AUDIO_FILE_MB}MB per file)"
        }), 413

    except Exception as e:
        _log('error', f"Error uploading file: {e}")
        return jsonify({
            "success": False,
            "error": f"Upload failed: {str(e)}"
        }), 500

@app.route('/api/lookup-coordinates', methods=['POST'])
def lookup_coordinates():
    """Lookup coordinates for a city/state"""
    try:
        data = request.json
        location = data.get('location', '').strip()

        if not location:
            return jsonify({"success": False, "error": "Location is required"}), 400

        # Use OpenStreetMap Nominatim API (free geocoding service)
        import urllib.parse
        import urllib.request
        import json

        # URL encode the location
        encoded_location = urllib.parse.quote_plus(location)
        url = f"https://nominatim.openstreetmap.org/search?q={encoded_location}&format=json&limit=1&addressdetails=1"

        # Set headers to identify our application
        headers = {
            'User-Agent': 'Athan-System/1.0 (Prayer times application)'
        }

        # Make the request
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as response:
            result = json.loads(response.read().decode('utf-8'))

        if result and len(result) > 0:
            location_data = result[0]
            latitude = float(location_data['lat'])
            longitude = float(location_data['lon'])
            formatted_address = location_data.get('display_name', location)

            # Get timezone for the coordinates
            timezone = get_timezone_for_coordinates(latitude, longitude)

            _log('info', f"Geocoding success: {location} -> {latitude}, {longitude}, timezone: {timezone}")
            response_data = {
                "success": True,
                "latitude": latitude,
                "longitude": longitude,
                "formatted_address": formatted_address
            }

            if timezone:
                response_data["timezone"] = timezone

            return jsonify(response_data)
        else:
            return jsonify({
                "success": False,
                "error": "Location not found. Try a different city/state combination."
            }), 404

    except urllib.error.URLError as e:
        _log('error', f"Geocoding network error: {e}")
        return jsonify({
            "success": False,
            "error": "Unable to connect to geocoding service. Please check your internet connection."
        }), 500
    except Exception as e:
        _log('error', f"Geocoding error: {e}")
        return jsonify({
            "success": False,
            "error": "An error occurred while looking up the location. Please try again."
        }), 500

@app.route('/api/download-youtube', methods=['POST'])
def download_youtube():
    """Download audio from YouTube video"""
    try:
        data = request.json
        url = data.get('url', '').strip()
        filename = data.get('filename', '').strip()

        # Validate inputs
        if not url:
            return jsonify({"success": False, "error": "YouTube URL is required"}), 400

        if not filename:
            return jsonify({"success": False, "error": "Filename is required"}), 400

        # Validate YouTube URL
        if not is_valid_youtube_url(url):
            return jsonify({"success": False, "error": "Invalid YouTube URL"}), 400

        # Validate filename
        if len(filename) > 100:
            return jsonify({"success": False, "error": "Filename too long (max 100 characters)"}), 400

        # Check for invalid characters
        invalid_chars = '<>:"/\\|?*'
        if any(char in filename for char in invalid_chars):
            return jsonify({"success": False, "error": "Filename contains invalid characters"}), 400

        # Download the audio
        success, message = download_youtube_audio(url, filename)

        if success:
            _log('info', f"YouTube audio downloaded successfully: {filename}")
            return jsonify({"success": True, "message": message, "filename": filename})
        else:
            return jsonify({"success": False, "error": message}), 400

    except Exception as e:
        _log('error', f"Error in YouTube download endpoint: {e}")
        return jsonify({"success": False, "error": f"Download failed: {str(e)}"}), 500

@app.route('/favicon.ico')
def favicon():
    """Serve favicon"""
    return send_from_directory(STATIC_DIR, 'athansystem.png', mimetype='image/png')

@app.route('/api/volume', methods=['POST'])
def set_volume():
    """Set Chromecast volume"""
    data = request.json or {}
    vol = data.get('volume')

    if vol is None or not (0 <= vol <= 1):
        return jsonify({"success": False, "error": "Volume must be between 0 and 1"}), 400

    cast = get_cast()
    if not cast:
        return jsonify({"success": False, "error": "Cast not found"}), 404

    try:
        cast.set_volume(float(vol))
        return jsonify({"success": True, "volume": vol})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/delete-audio', methods=['DELETE'])
def delete_audio():
    """Delete audio file from the audio data directory"""
    try:
        data = request.json
        filename = data.get('filename', '').strip()

        # Validate filename
        if not filename:
            return jsonify({"success": False, "error": "Filename is required"}), 400

        # Secure the filename to prevent directory traversal
        filename = secure_filename(filename)

        if not filename:
            return jsonify({"success": False, "error": "Invalid filename"}), 400

        # Check if file exists and is in the correct directory
        file_path = os.path.join(AUDIO_DIR, filename)

        if not os.path.exists(file_path):
            return jsonify({"success": False, "error": f"File '{filename}' not found"}), 404

        # Ensure the file is actually in the audio directory (security check)
        if not os.path.abspath(file_path).startswith(os.path.abspath(AUDIO_DIR)):
            return jsonify({"success": False, "error": "Invalid file path"}), 400

        # Check if file is currently being used in settings
        currently_used = []
        for prayer, audio_file in settings.get('athan_files', {}).items():
            if audio_file == filename:
                currently_used.append(prayer)

        # Delete the file
        os.remove(file_path)

        # If file was in use, update settings to remove references
        if currently_used:
            for prayer in currently_used:
                settings['athan_files'][prayer] = ''
            save_settings(settings)

            _log('info', f"Audio file deleted: {filename} (was used for: {', '.join(currently_used)})")
            return jsonify({
                "success": True,
                "message": f"File '{filename}' deleted successfully. Removed from {', '.join(currently_used)} prayer(s).",
                "was_in_use": True,
                "prayers_affected": currently_used
            })
        else:
            _log('info', f"Audio file deleted: {filename}")
            return jsonify({
                "success": True,
                "message": f"File '{filename}' deleted successfully",
                "was_in_use": False
            })

    except Exception as e:
        _log('error', f"Error deleting audio file: {e}")
        return jsonify({
            "success": False,
            "error": f"Delete failed: {str(e)}"
        }), 500

@app.route('/api/health')
def api_health():
    """Get application health status"""
    try:
        process = psutil.Process()
        memory_mb = process.memory_info().rss / 1024 / 1024
        open_files = process.num_fds()
        uptime_hours = (time.time() - START_TIME) / 3600

        # Disk space info
        disk_info = {}
        try:
            usage = shutil.disk_usage('/')
            disk_info = {
                "total_gb": round(usage.total / (1024 ** 3), 1),
                "used_gb": round(usage.used / (1024 ** 3), 1),
                "free_gb": round(usage.free / (1024 ** 3), 1),
                "percent_used": round((usage.used / usage.total) * 100, 1) if usage.total > 0 else 0,
            }
        except Exception:
            pass

        # Audio storage info
        audio_info = {}
        try:
            total_bytes = 0
            file_count = 0
            if os.path.exists(AUDIO_DIR):
                for root, dirs, files in os.walk(AUDIO_DIR):
                    for f in files:
                        try:
                            total_bytes += os.path.getsize(os.path.join(root, f))
                            file_count += 1
                        except OSError:
                            pass
            audio_info = {
                "total_mb": round(total_bytes / (1024 * 1024), 1),
                "file_count": file_count,
                "max_total_mb": MAX_AUDIO_TOTAL_MB,
            }
        except Exception:
            pass

        health_status = {
            "status": "healthy",
            "uptime_hours": round(uptime_hours, 2),
            "memory_mb": round(memory_mb, 1),
            "open_files": open_files,
            "cache_connections": len(CAST_CACHE),
            "disk": disk_info,
            "audio_storage": audio_info,
            "limits": {
                "memory_mb": MAX_MEMORY_MB,
                "open_files": MAX_OPEN_FILES,
                "uptime_hours": MAX_UPTIME_HOURS,
                "audio_total_mb": MAX_AUDIO_TOTAL_MB,
                "audio_file_mb": MAX_AUDIO_FILE_MB,
            },
            "checks": {
                "memory": memory_mb < MAX_MEMORY_MB,
                "open_files": open_files < MAX_OPEN_FILES,
                "uptime": MAX_UPTIME_HOURS == 0 or uptime_hours < MAX_UPTIME_HOURS,
                "disk": disk_info.get("percent_used", 0) < 90,
                "audio_storage": audio_info.get("total_mb", 0) < MAX_AUDIO_TOTAL_MB,
            }
        }

        # Overall health
        if not all(health_status["checks"].values()):
            health_status["status"] = "unhealthy"

        return jsonify(health_status)

    except Exception as e:
        return jsonify({
            "status": "error",
            "error": str(e)
        }), 500

# ===== INITIALIZATION =====
# Daily reschedule at 00:01
scheduler.add_job(schedule_today_prayers, 'cron', hour=0, minute=1, id='reschedule')

# Cleanup connections every 10 minutes
scheduler.add_job(cleanup_old_connections, 'interval', minutes=10, id='cleanup')

# Force garbage collection every hour
scheduler.add_job(lambda: gc.collect(), 'interval', hours=1, id='gc')

# Health monitoring every 5 minutes
scheduler.add_job(perform_health_check, 'interval', minutes=5, id='health_check')

# Initial scheduling
schedule_today_prayers()

# Log startup
log_health_message("Athan System starting up with integrated health monitoring")
log_health_message(f"Health check interval: {HEALTH_CHECK_INTERVAL/60} minutes")
log_health_message(f"Memory limit: {MAX_MEMORY_MB}MB")
log_health_message(f"Open files limit: {MAX_OPEN_FILES}")
log_health_message(f"Max uptime: {MAX_UPTIME_HOURS} hours")

scheduler.start()

def start_server():
    """Start the Flask server with simple IP access"""
    server_ip = get_server_ip()

    # Always use HTTP only mode - no HTTPS or custom domains
    _log('info', "=" * 50)
    _log('info', f"Starting Athan System on port {PORT}")
    _log('info', "=" * 50)
    _log('info', f"Access: {server_ip}:{PORT}")
    _log('info', "=" * 50)

    app.run(host='0.0.0.0', port=PORT, debug=False)

if __name__ == '__main__':
    start_server()