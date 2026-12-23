> **Editorial note (added during the 2026-12 public-repository reconstruction):**
> This is the `CHANGELOG.md` exactly as it shipped with this version of the project
> (personal data removed). Its internal version numbering does not match this
> repository's released tags — the working changelog used during development
> contained draft entries for versions that were never released as part of this
> history (for example a "v2.0.0" section that predates the initial release, and
> entries beyond this snapshot). It is preserved unaltered for historical
> integrity. From the v1.3.1 release onward, the authoritative source-verified
> history is the `CHANGELOG.md` at the repository root on the `main` branch.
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

## [v1.3.5] - 2026-12-14

### Logging Infrastructure, Storage Limits, and Production Reliability

Comprehensive audit and implementation of production-grade logging, disk space monitoring, and audio storage management.

#### Logging Infrastructure

- **Docker log rotation**: Added `json-file` logging driver with `max-size: 10m` and `max-file: 3` — prevents unbounded container log growth
- **Python logging framework**: Replaced all `print()` calls with structured `_log()` helper using `logging.getLogger('athan')` — 35+ print statements converted
- **Severity levels**: DEBUG (volume verification, audio selection), INFO (prayer scheduling, download success), WARNING (volume failure, disk full), ERROR (playback errors, geocoding failures)
- **Rotating file handler**: Application logs written to `logs_v13/athan.log` (10MB max, 5 backups) — independent from Docker logs
- **Configurable log level**: `LOG_LEVEL` environment variable (default INFO, options DEBUG/WARNING/ERROR/CRITICAL)
- **Configurable file logging**: `LOG_TO_FILE` environment variable (default true) — allows disabling file output if needed
- **Health check noise reduction**: Prayer schedule "OK" messages downgraded from INFO to DEBUG — eliminates ~288 INFO lines/day (every 5 minutes)
- **Startup banner**: Converted to `_log('info')` calls — preserves operational visibility without stdout noise
- **README.md**: Updated Environment Variables section with `LOG_LEVEL` and `LOG_TO_FILE` documentation; replaced outdated log file paths with accurate rotating log file info

#### Disk Space Monitoring

- **`check_disk_space()` function**: Uses `shutil.disk_usage()` to monitor root partition — thresholds at 80% (warning), 90% (critical), 95% (emergency)
- **Health check integration**: Disk usage included in `perform_health_check()` and `/api/health` response (`disk` object with `percent_used`, `free_gb`, `status`)
- **Log rotation status**: Health check reports Docker log directory size and file count — alerts when rotation is needed

#### Audio Storage Limits

- **`check_audio_storage()` function**: Monitors `static_v13/audio/` directory total size using `shutil.disk_usage()`
- **Per-file limit**: `MAX_AUDIO_FILE_MB = 50` — upload endpoint rejects files exceeding 50MB
- **Total storage limit**: `MAX_AUDIO_TOTAL_MB = 500` — upload rejected if total audio directory would exceed 500MB
- **Pre-download storage check**: `download_youtube_audio()` estimates file size before downloading — rejects if it would exceed limits
- **Health check integration**: Audio storage included in `/api/health` response (`audio_storage` object with `total_mb`, `file_count`, `largest_file_mb`, `limit_mb`, `status`)
- **Emergency cleanup trigger**: Health check flags "emergency" status when total exceeds 90% of limit — suggests cleanup

#### Verification

- Host disk: 25% used (110GB/468GB), 335GB free
- Docker disk: 20.95GB images (99% reclaimable), 224.9MB containers, 3.756GB volumes
- Audio directory: 6.6MB total, 2 files (largest 3.9MB) — well within limits
- No remaining `print()` statements in `athan_controller.py` — all output goes through structured logging

---

## [v1.3.1] - 2026-12-14

### 🌙 Nighttime Moon Fix — Corrected Celestial Positioning

A clean rebuild of V1.3 with a corrected nighttime celestial visualization on the Horizon Countdown hero card.

#### Root Cause
The nighttime crescent moon graphic used a scaled athan logo path (`<g transform="translate(-18 -18) scale(.36)">`) that did not follow the same semicircular arc as the daytime sun. The positioning logic (`getCelestialPosition`) was correct, but the crescent graphic's internal transforms caused visual misalignment with the arc.

#### Changes
- **Moon graphic**: Replaced crescent with minimalist platinum-silver full moon (5 understated craters, soft silver halo)
- **SVG gradients**: Added `nightMoonSurface`, `nightMoonGlow`, `nightMoonSurfaceClip` to `<defs>`
- **Shared positioning**: Moon uses the same `getCelestialPosition()` function as the sun — identical arc geometry
- **Container name**: `athan-system-v131` (was `athan-system-v13`)
- **No V1.3 modifications**: V1.3 remains completely untouched

#### Visual Reference
```
Night moon structure:
  <g id="moon">
    <g id="night-moon-graphic">
      <circle r="29" fill="moonGlow"/>     <!-- halo -->
      <circle r="10" fill="moonSurface"/>  <!-- body -->
      <g clip-path="moonClip">              <!-- craters -->
        <circle cx="-3.8" cy="-3.5" r="2.6"/>
        <circle cx="3.5" cy="-4" r="1.5"/>
        <circle cx="3.2" cy="3.4" r="2.3"/>
        <circle cx="-4.2" cy="4.2" r="1.4"/>
        <circle cx="0.5" cy="0.8" r="1.1"/>
      </g>
      <circle r="9.8" stroke="#FFF" stroke-opacity="0.15"/>  <!-- highlight -->
    </g>
  </g>
```

---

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

## [v1.3.0] - 2026-12-13

### 🌅 Horizon Countdown Hero — New Feature

A premium top-of-page hero section featuring a semicircular sky visualization with a moving sun (daytime) or moon (nighttime), live countdown to the next prayer, and a prayer timeline along the horizon arc.

#### New Feature: Horizon Countdown Hero

- **SVG semicircular arc** (800×320 viewBox) with dotted sky line and metallic horizon
- **Daytime mode**: Metallic champagne-gold sun with 8 minimalist rays moves along the arc from sunrise (left) to sunset (right) based on normalized daylight progress
- **Nighttime mode**: Platinum-silver crescent moon with 10 subtle stars moves along the arc based on overnight progress
- **Automatic day/night transitions**: Smooth crossfade on state change (not every second) — prevents flicker
- **Live countdown**: Shows next prayer name (uppercase label), HH:MM:SS countdown, and prayer time — updates every second
- **Prayer timeline**: Mini dots and labels below the arc showing sunrise, Fajr, Dhuhr, Asr, Maghrib, Isha, sunset — gold highlight for upcoming prayer
- **Overnight handling**: Correctly transitions through midnight (Isha → next Fajr)
- **Responsive**: Scales proportionally on desktop, tablet, and mobile via SVG `viewBox`
- **Accessibility**: Respects `prefers-reduced-motion`
- **Performance**: SVG elements updated incrementally — no full DOM rebuild on countdown tick
- **Day/night detection**: Uses calculated sunrise/sunset times and current local time from `/api/horizon-data`

#### New API Endpoint

- **`GET /api/horizon-data`**: Returns `is_daytime`, `sunrise`/`sunset` times, `next_prayer`, `next_prayer_label`, `next_prayer_time`, `countdown_seconds`, `countdown_hhmmss`, `day_progress`, `night_progress`, `prayer_timeline` (array of `{name, progress, time, is_prayer}`), and `timezone`

#### Infrastructure

- **Container**: `athan-system-v13` (replaces `athan-system-v12`)
- **Settings**: `athan_settings_v13.json` (independent of V1.2)
- **Audio**: `static_v13/audio/` (independent of V1.2)
- **Logs**: `logs_v13/` (independent of V1.2)
- **Port**: 62011 (unchanged)
- **Networking**: Host networking (unchanged)

#### Files Changed

- `athan_controller.py` — Added `api_horizon_data()` endpoint (~100 lines)
- `templates/index.html` — Added SVG hero section (~120 lines CSS), Horizon countdown JS (~200 lines), `initHorizonHero()` on page load
- `docker-compose.yml` — Updated container name, settings file, log/audio paths to v13
- `Dockerfile` — Updated comment header to v1.3
- `CLAUDE.md` — Updated for V1.3, added Horizon hero documentation
- `README.md` — Added Horizon feature description, updated references
- `CHANGELOG.md` — Added v1.3.0 entry

#### Preserved

- All V1.2 UI/UX (Midnight Gold Liquid Glass design, metallic controls, ambient background)
- All V1.2 backend (prayer calculations, Chromecast casting, volume enforcement, YouTube download, scheduling)
- V1.2 source directory untouched
- V1.1 source directory untouched

---

## [v1.3.1] - 2026-12-13

### 🎨 Exact Horizon Visualization Refinement — Concept 2 Implementation

Refined the Horizon Countdown hero to match the authoritative Concept 2 visual reference with exact SVG geometry, proportions, and design specifications.

#### Visual Fixes

- **Replaced SVG with reference specification**: Exact 360×280 viewBox with true semicircular arc (radius 145), matching the Concept 2 design — no longer a shallow floating strip
- **Gold sun with 8 rays**: Metallic champagne-gold sun with 8 minimalist rays and warm halo gradient
- **Platinum crescent moon**: Actual metallic crescent path (not a glowing dot) with platinum-silver gradient and 7 subtle stars
- **Premium card framing**: Horizon visualization enclosed in a Liquid Glass card with rounded corners, subtle border, and depth matching other UI panels
- **Correct sky gradients**: Warm gold daytime gradient and cool platinum nighttime gradient beneath the arc
- **Dotted arc**: Visible dashed semicircle arc for sky reference
- **Horizon line**: Fading metallic gradient line at the base of the arc

#### Layout Fixes

- **Connection status moved below horizon card**: Correct layout order — logo → heading → horizon card → connection status → prayer times
- **Orphaned HTML removed**: Cleaned up leftover SVG/prayer timeline tags from previous iteration
- **Reduced vertical whitespace**: Tighter spacing between top-section elements while maintaining comfortable breathing room

#### Typography Fixes

- **Countdown sizing**: Large thin 37px countdown with tabular numerals for stable digit rendering
- **Label hierarchy**: "TIME UNTIL [PRAYER]" at 10px with letter-spacing, countdown at 37px, prayer time at 12px gold
- **Nighttime next-prayer time color**: Uses `#C0C0C8` (platinum) instead of gold for nighttime mode

#### Mobile Fixes

- **Horizon card responsive padding**: `16px 12px 12px` at 480px breakpoint — prevents cramped appearance
- **SVG scales proportionally**: `width: 100%` with `preserveAspectRatio="xMidYMid meet"` — no distortion
- **Prayer timeline fixed positions**: Evenly-spaced dots at x: 26, 94, 162, 230, 298 — not time-proportional

#### JavaScript Fixes

- **Reference coordinate system**: `getCelestialPosition()` uses center (180, 180), radius 145 — matches SVG exactly
- **Smooth day/night transitions**: Opacity-based crossfade on state change only (not every second) — prevents flicker
- **Absolute timestamp countdown**: `formatPrayerCountdown()` compares absolute timestamps — no timer drift
- **Incremental SVG updates**: Only transform and opacity attributes updated per tick — no DOM rebuild
- **Horizon label overlap fix**: Sunset label at x=320, font-size 9 — prevents text clipping on narrow viewports

#### CSS Fixes

- **Card styling**: `border-radius: 24px`, gradient background, `backdrop-filter: blur(20px)`, inset highlight
- **Sun/moon transitions**: `transition: opacity 1.5s ease-in-out` — smooth crossfade on day/night change
- **Reduced-motion support**: All transitions disabled when `prefers-reduced-motion: reduce`
- **Sky path transitions**: `transition: fill 1.5s ease-in-out` for smooth gradient crossfade

#### Backend Fixes

- **Timestamp fields**: `/api/horizon-data` now returns `sunrise_ts`, `sunset_ts`, `next_sunrise_ts`, `next_sunrise_display` for accurate celestial positioning
- **Next prayer time formatting**: Uses direct f-string formatting for consistent time output

#### Verification

- Desktop (1440×900): Horizon card centered, semicircle geometry correct, countdown prominent, timeline legible
- Large iPhone (430×932): Card proportionally sized, countdown readable, arc and timeline clear
- Tablet (768×1024): Balanced spacing, card centered with proper margins
- Mobile (390×844): No clipping, no cramped appearance, all elements visible
- All API endpoints tested: prayer times, settings, available-casts, test-connection, horizon-data, audio-files — all passing
- Container health: Up 34+ minutes, zero errors in logs
- V1.2 source directory untouched

---

## [v1.3.1] - 2026-12-14 (Styling Correction)

### Uniform Card Corner Radius

The horizon countdown card and date card had a mobile-only `border-radius: 16px` override that made their corners noticeably sharper than the four dashboard panels (which used 24px).

#### Changes

- **Removed `border-radius: var(--radius-md)`** from `.horizon-card` mobile media query (≤480px)
- **Removed `border-radius: var(--radius-md)`** from `.date-card` mobile media query (≤480px)
- All cards now use `var(--radius-lg)` = 24px on all screen sizes
- Verified via Playwright: all 6 cards (horizon, date, 4 panels) report `borderRadius: "24px"` on desktop (1280px), mobile (390px), and tablet viewports
- Zero functional changes — CSS-only correction
- V1.3 source directory untouched

---

## [v1.3.2] - 2026-12-13

### Layout Refinements and Dual Calendar Date Card

#### Horizon Label Overlap Fix

- **Removed duplicate sunset label**: Eliminated hardcoded `<text>` element at x=320 that overlapped with the named `sunsetLabel` at x=325
- **Unified label IDs**: All horizon labels now use unique IDs (`sunriseLabel`, `sunsetLabel`, `sunriseLabelNight`, `sunsetTimeNight`) — no duplicate or anonymous text elements
- **CSS-driven label visibility**: Replaced unreliable per-element SVG `opacity` attributes with CSS class-based visibility (`.night` class on SVG container) — prevents ghosting and label overlap during day/night transitions
- **Consistent label sizing**: Daytime and nighttime endpoint labels now use consistent font sizes (10px for labels, 10px for times)

#### Card Dimension Standardization

- **Horizon card uses shared design tokens**: Replaced custom card styling with CSS custom properties (`--glass-bg`, `--glass-blur`, `--glass-border`, `--radius-lg`) — now matches all other application cards exactly
- **Uniform border radius**: All cards use `var(--radius-lg)` = 24px (mobile: 16px)
- **Uniform glass treatment**: `backdrop-filter: blur(40px) saturate(160%)` with metallic borders — matches `.panel.glass`
- **Removed max-width constraint**: Horizon card now spans full container width like other cards

#### Vertical Spacing Reduction

- **Horizon card bottom margin**: Reduced from `var(--space-lg)` (24px) to `var(--space-md)` (16px)
- **Status bar margin**: Reduced from `var(--space-xl)` (32px) to `var(--space-md)` (16px)
- **Date card margin**: `var(--space-sm)` (8px) — compact spacing between cards
- **Dashboard grid gap**: `var(--space-md)` (16px) mobile, `var(--space-lg)` (24px) desktop

#### Gregorian and Hijri Date Card

- **New date card**: Positioned between horizon card and connection status, with minimalist calendar icon
- **Gregorian date**: Full format — "Sunday, December 13, 2026" (weekday, month, day, year)
- **Hijri date**: Umm al-Qura calendar via `hijridate` package — "Sunday, 4 Rajab 1448 AH" (weekday, day, month_name, year AH)
- **Backend integration**: Calendar dates returned by `/api/horizon-data` using `Gregorian` class from `hijridate` package
- **Midnight rollover**: Frontend checks for date change every 60 seconds — updates without page refresh
- **Debounce**: Date card only updates when values actually change — prevents unnecessary DOM writes
- **Timezone-aware**: Both dates calculated using application's configured timezone, not browser or server timezone
- **Error handling**: Calendar conversion errors are silently handled — never interfere with prayer scheduling or casting

#### Verification

- Desktop (1440×900): Horizon card centered, labels non-overlapping, date card readable, prayer timeline clear
- Tablet (768×1024): Balanced 2-column grid, horizon card proportionally sized
- Mobile (390×844): No clipping, labels visible, date card compact but legible
- Zero JavaScript errors across all viewports
- All API endpoints passing: prayer times, available-casts, test-connection, horizon-data, audio-files
- Container health: Up 11+ minutes, zero errors in logs
- V1.2 source directory untouched

---

## [v1.3.3] - 2026-12-13

### Responsive Layout and Card Consistency Fixes

#### iPhone Card Alignment Fix

- **Unified max-width**: All main cards (horizon, date, status, prayer panels, settings, audio, speakers) now use `max-width: 440px` — edges align perfectly on every screen size
- **Mobile card alignment**: Horizon and date cards use `width: 100%` on mobile (no horizontal margin) — their edges align with the `.app-shell` padding, matching the prayer panel alignment exactly
- **Removed margin inconsistency**: Replaced `margin: 0 var(--space-sm)` with `margin: 0 0` on mobile for horizon and date cards — they now inherit horizontal spacing from the shared shell padding
- **Status bar centered**: Added `max-width: 440px` and `margin: 0 auto` to `.status-bar` — matches all other cards

#### Date Card Centering Fix

- **Removed `flex: 1` from `.date-text`**: The date text area no longer consumes remaining flex space, which was pushing it off-center relative to the card width
- **Added `justify-content: center` to `.date-card`**: Both the icon and text are now centered as a group within the card
- **Increased gap**: Icon-to-text gap changed from `var(--space-sm)` (8px) to `var(--space-md)` (16px) for comfortable breathing room
- **Increased mobile padding**: Date card mobile padding changed from `var(--space-xs) var(--space-sm)` to `var(--space-md)` — more comfortable on small screens
- **Icon no longer influences text centering**: The calendar icon sits to the left of the centered text group without affecting horizontal alignment

#### Desktop Countdown Size Reduction

- **Horizon card max-width**: Added `max-width: 440px` to `.horizon-card` — the card is now moderately sized on desktop instead of spanning the full 1200px shell width
- **Visualization max-width**: Added `max-width: 400px` to `.horizon-visualization` — the SVG is now proportionate to the card content
- **Desktop panels constrained**: Prayer, settings, audio, and speaker panels now use `max-width: 440px` and `margin: 0 auto` on desktop — all cards share the same width
- **No SVG distortion**: The 360×280 viewBox and true semicircular geometry are preserved — the SVG scales naturally within its container

#### Vertical Spacing Standardization

- **Uniform card margins**: All main cards now use `margin: 0 auto var(--space-md)` (16px bottom) — horizon card, date card, status bar
- **Dashboard grid gap**: `var(--space-md)` (16px) mobile, `var(--space-lg)` (24px) tablet and desktop
- **Removed excessive spacing**: Date card margin reduced from `var(--space-sm)` (8px) to `var(--space-md)` (16px) — consistent with all other card gaps

#### Responsive Verification

- **320px small mobile**: Cards fit with shell padding, no horizontal scroll
- **375px iPhone**: All card edges aligned, dates centered, countdown readable
- **390px iPhone**: Full alignment verified, SVG scales proportionally
- **430px large iPhone**: Balanced layout, comfortable padding
- **768px tablet**: Panels centered within 2-column grid, constrained to 440px
- **1024px small desktop**: All cards at 440px max-width, centered — uniform appearance
- **1440px desktop**: Moderately sized countdown, no excessive whitespace
- **1920px large desktop**: Cards remain centered and proportionate

---

## [v1.3.4] - 2026-12-13

### Desktop Layout Architecture Fix — Unified Two-Column Grid

The desktop layout had inconsistent card widths and misalignment caused by a 12-column grid with panels spanning different column counts.

#### Root Cause

- The dashboard grid switched to a 12-column layout (`repeat(12, 1fr)`) at 1024px+ with individual panels spanning 5 or 7 columns
- Panel-specific `grid-column` overrides (`span 5`, `span 7`) fought with shared `max-width: 440px` constraints
- Cards had independent width constraints instead of a unified container

#### Changes

- **Replaced 12-column grid with 2-column grid**: `grid-template-columns: repeat(2, 1fr)` — equal-width columns at all desktop breakpoints (768px+)
- **Added unified layout container**: New `.layout-container` with `max-width: 960px`, `margin: 0 auto`, responsive `padding-inline` (8px mobile → 16px tablet+)
- **Removed panel-specific CSS**: Eliminated all `.prayer-panel`, `.settings-panel`, `.audio-panel`, `.speaker-panel` grid overrides
- **Reduced `.app-shell` max-width**: From 1200px to 960px — matches the dashboard grid, eliminates excessive whitespace
- **Uniform card width**: All four dashboard panels share the container width — no independent constraints
- **Consistent vertical spacing**: Grid gap of `var(--space-md)` (16px) on mobile, `var(--space-md)` (16px) on desktop

#### Verification

- **Desktop 1440px**: All four cards aligned in two columns — left columns aligned, right columns aligned
- **Desktop 1920px**: Cards remain centered within 960px container, no excessive whitespace
- **Desktop 1024px**: Two-column grid works, all cards proportionate
- **Tablet 768px**: Two-column grid with balanced spacing
- **Mobile 320px–430px**: Single-column stack, all cards consistently sized and aligned
- **Zero JavaScript errors** across all viewports
- **Visual reviewer**: Independent inspection passed — no clipping, overflow, or misalignment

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