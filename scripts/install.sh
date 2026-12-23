#!/usr/bin/env bash
#
# Athan System - native Linux installer (v1.3.2)
#
# Installs the app system-wide on Debian/Ubuntu/Raspberry Pi OS:
#   /opt/athan-system        app code + Python venv (root-owned)
#   /var/lib/athan-system    persistent data (owned by athan-system user)
#   /etc/athan-system        environment file (never overwritten once present)
#   /etc/systemd/system/athan-system.service
#
# Usage:   sudo bash scripts/install.sh   (run from a repo checkout)
# Safe to re-run: upgrades code in place, keeps user config and data.
#
set -euo pipefail

readonly PREFIX="[athan-install]"

readonly SERVICE_NAME="athan-system"
readonly SERVICE_USER="athan-system"
readonly SERVICE_GROUP="athan-system"
readonly INSTALL_DIR="/opt/athan-system"
readonly DATA_DIR="/var/lib/athan-system"
readonly CONF_DIR="/etc/athan-system"
readonly ENV_FILE="${CONF_DIR}/athan-system.env"
readonly UNIT_DEST="/etc/systemd/system/${SERVICE_NAME}.service"
readonly DEFAULT_PORT="62011"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly SCRIPT_DIR
readonly UNIT_SRC="${SCRIPT_DIR}/athan-system.service"
readonly REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
readonly REPO_ROOT

# ---------------------------------------------------------------- helpers ---

log() { printf '%s %s\n' "$PREFIX" "$*"; }
err() { printf '%s ERROR: %s\n' "$PREFIX" "$*" >&2; }
die() { err "$*"; exit 1; }

# ------------------------------------------------------------- preflight ---

# Refuse to run unless we are root (everything we do touches system paths).
check_root() {
    if [[ "$(id -u)" -ne 0 ]]; then
        die "This installer must run as root. Try: sudo bash scripts/install.sh"
    fi
}

# Require a Debian-based system with apt (Ubuntu, Debian, Raspberry Pi OS).
check_os() {
    if ! command -v apt-get >/dev/null 2>&1; then
        die "apt-get not found. This installer supports Ubuntu/Debian/Raspberry Pi OS only. On other distros use the Docker deployment instead."
    fi
    if [[ -r /etc/os-release ]]; then
        # shellcheck disable=SC1091
        . /etc/os-release
        local id_like="${ID:-} ${ID_LIKE:-}"
        case " ${id_like} " in
            *debian*|*ubuntu*) : ;;
            *) die "Unsupported distribution (ID=${ID:-unknown}). This installer targets Ubuntu/Debian/Raspberry Pi OS. Use Docker on other distros." ;;
        esac
    else
        log "WARNING: /etc/os-release not readable; assuming Debian-based since apt-get exists."
    fi
}

# Require a supported CPU architecture (x86_64 or 32/64-bit ARM).
check_arch() {
    local arch
    arch="$(uname -m)"
    case "$arch" in
        x86_64|aarch64|armv7l|armv6l) : ;;
        *) die "Unsupported architecture: ${arch}. Supported: x86_64, aarch64, armv7l, armv6l." ;;
    esac
    log "Detected OS: Debian-based, architecture: ${arch}"
}

# Install OS prerequisites non-interactively. git is intentionally NOT
# installed: it is only needed later for updates from a checkout.
install_prerequisites() {
    log "Installing prerequisites (python3, python3-venv, ffmpeg, curl)..."
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -y
    apt-get install -y python3 python3-venv ffmpeg curl
}

# Validate the detected python3 is 3.10-3.12 inclusive.
# Lower bound: yt-dlp (a pinned requirement) needs Python >= 3.10; the
# requirements.txt markers install the newest compatible release per version.
# Upper bound: psutil 5.9.8 (a pinned requirement) has no wheels for
# Python > 3.12, so newer interpreters cannot install the dependency set.
check_python_version() {
    if ! command -v python3 >/dev/null 2>&1; then
        die "python3 not found after installing prerequisites. This should not happen on Debian-based systems."
    fi
    local version major minor
    version="$(python3 -V 2>&1 | awk '{print $2}')"   # e.g. 3.11.2
    major="${version%%.*}"
    minor="${version#*.}"
    minor="${minor%%.*}"
    if [[ "$major" != "3" ]] || [[ -z "$minor" ]]; then
        die "Could not parse python3 version (got '${version}'). Python 3.10-3.12 is required."
    fi
    if (( minor < 10 || minor > 12 )); then
        die "Python ${version} is outside the supported range 3.10-3.12 (pinned dependencies need Python 3.10+; psutil==5.9.8 has no wheels for newer Pythons). Install python3.11 or python3.12 (e.g. from deadsnakes on Ubuntu) and re-run, or use the Docker deployment instead."
    fi
    log "Python ${version} is supported."
}

# ------------------------------------------------------------ system setup ---

# Create the unprivileged system account used by the service (no login, no home).
ensure_service_user() {
    if id -u "$SERVICE_USER" >/dev/null 2>&1; then
        log "Service user '${SERVICE_USER}' already exists."
        return 0
    fi
    log "Creating system user '${SERVICE_USER}'..."
    useradd --system --no-create-home --shell /usr/sbin/nologin "$SERVICE_USER"
}

# Create the directory skeleton. Never removes anything.
ensure_directories() {
    mkdir -p "$INSTALL_DIR" "$DATA_DIR" "$CONF_DIR"
}

# Sync app code into /opt/athan-system. Code stays root-owned so the service
# cannot modify itself. The /opt tree holds code + .venv only: data/, docs,
# tests, .git and other non-runtime paths are excluded and, with rsync
# --delete, protected from deletion on the destination side too.
sync_code() {
    [[ -f "${REPO_ROOT}/app/athan_controller.py" ]] || \
        die "app/athan_controller.py not found under ${REPO_ROOT}. Run this script from the athan-system repo checkout."
    [[ -f "${REPO_ROOT}/requirements.txt" ]] || \
        die "requirements.txt not found under ${REPO_ROOT}."
    log "Syncing code from ${REPO_ROOT} to ${INSTALL_DIR}..."
    if command -v rsync >/dev/null 2>&1; then
        rsync -a --delete \
            --exclude='.venv/' \
            --exclude='data/' \
            --exclude='.git/' \
            --exclude='.github/' \
            --exclude='docs/' \
            --exclude='tests/' \
            --exclude='scripts/' \
            --exclude='__pycache__/' \
            --exclude='*.pyc' \
            "${REPO_ROOT}/" "${INSTALL_DIR}/"
    else
        # cp fallback: replace code paths explicitly, leaving .venv intact.
        rm -rf "${INSTALL_DIR}/app" "${INSTALL_DIR}/requirements.txt"
        cp -a "${REPO_ROOT}/app" "${INSTALL_DIR}/app"
        cp -a "${REPO_ROOT}/requirements.txt" "${INSTALL_DIR}/requirements.txt"
        find "${INSTALL_DIR}/app" -type d -name '__pycache__' -exec rm -rf {} + 2>/dev/null || true
    fi
}

# Create/refresh the venv and install pinned requirements inside it.
# Always uses the venv's own pip: never sudo pip, never --break-system-packages.
setup_venv() {
    local venv="${INSTALL_DIR}/.venv"
    if [[ ! -x "${venv}/bin/python" ]]; then
        log "Creating virtualenv at ${venv}..."
        python3 -m venv "$venv"
    else
        log "Reusing existing virtualenv at ${venv}."
    fi
    log "Installing Python requirements (this may take a few minutes)..."
    "${venv}/bin/pip" install -r "${INSTALL_DIR}/requirements.txt"
}

# Write the environment file ONLY if it does not already exist; user edits are
# never overwritten. Owned root:athan-system, mode 640.
write_env_file() {
    if [[ -f "$ENV_FILE" ]]; then
        log "Keeping existing config: ${ENV_FILE} (not modified)."
    else
        log "Writing default config to ${ENV_FILE}..."
        cat > "$ENV_FILE" <<EOF
# Athan System environment configuration.
# Written by scripts/install.sh. Edit freely; re-running the installer
# will NOT overwrite this file.
ATHAN_DATA_DIR=${DATA_DIR}
PORT=${DEFAULT_PORT}
LOG_LEVEL=INFO
LOG_TO_FILE=true
EOF
    fi
    chown "root:${SERVICE_GROUP}" "$ENV_FILE"
    chmod 640 "$ENV_FILE"
}

# Install the systemd unit and (re)start the service.
install_unit() {
    [[ -f "$UNIT_SRC" ]] || die "Unit template not found: ${UNIT_SRC}"
    log "Installing systemd unit to ${UNIT_DEST}..."
    install -m 0644 "$UNIT_SRC" "$UNIT_DEST"
    systemctl daemon-reload
    log "Enabling and starting ${SERVICE_NAME}..."
    systemctl enable --now "$SERVICE_NAME"
    # On re-runs (update in place): if the unit was already active, restart it
    # so newly synced code is picked up instead of running stale in memory.
    if systemctl is-active --quiet "$SERVICE_NAME"; then
        log "Service was already running; restarting to pick up new code..."
        systemctl restart "$SERVICE_NAME"
    fi
}

# Ownership of persistent data: the service user owns /var/lib/athan-system
# only. /opt code stays root-owned.
fix_data_ownership() {
    log "Setting ownership of ${DATA_DIR} to ${SERVICE_USER}:${SERVICE_GROUP}..."
    chown -R "${SERVICE_USER}:${SERVICE_GROUP}" "$DATA_DIR"
}

# Read PORT from the env file, falling back to the default.
detect_port() {
    local port="$DEFAULT_PORT"
    if [[ -f "$ENV_FILE" ]]; then
        local configured
        configured="$(sed -n 's/^PORT=//p' "$ENV_FILE" | tail -n 1)"
        if [[ -n "$configured" ]]; then
            port="$configured"
        fi
    fi
    printf '%s' "$port"
}

# Poll /api/health for up to ~30 seconds. Returns 0 as soon as it answers.
health_check() {
    local port
    port="$(detect_port)"
    local attempt
    log "Waiting for ${SERVICE_NAME} to become healthy on port ${port}..."
    for attempt in $(seq 1 30); do
        if curl -fsS "http://127.0.0.1:${port}/api/health" >/dev/null 2>&1; then
            return 0
        fi
        sleep 1
    done
    return 1
}

# Best-effort LAN IP for the success message; fall back to loopback.
detect_lan_ip() {
    local ip
    ip="$(hostname -I 2>/dev/null | awk '{print $1}')"
    if [[ -z "$ip" ]]; then
        ip="127.0.0.1"
    fi
    printf '%s' "$ip"
}

# --------------------------------------------------------------- main flow ---

main() {
    check_root
    check_os
    check_arch
    install_prerequisites
    check_python_version
    ensure_service_user
    ensure_directories
    sync_code
    setup_venv
    write_env_file
    fix_data_ownership
    install_unit

    if ! health_check; then
        err "${SERVICE_NAME} did not become healthy within 30 seconds. Recent service log:"
        journalctl -u "$SERVICE_NAME" -n 50 --no-pager || true
        die "Installation failed. The service is left enabled for inspection; check the log above, or run: sudo systemctl status ${SERVICE_NAME}"
    fi

    local port ip
    port="$(detect_port)"
    ip="$(detect_lan_ip)"
    log "Installation complete."
    echo
    echo "  Dashboard:  http://${ip}:${port}/"
    echo
    echo "  Service management:"
    echo "    status :  systemctl status ${SERVICE_NAME}"
    echo "    restart:  sudo systemctl restart ${SERVICE_NAME}"
    echo "    logs   :  journalctl -u ${SERVICE_NAME} -f"
    echo
    echo "  Config:     ${ENV_FILE}"
    echo "  Data:       ${DATA_DIR}"
    echo "  Code+venv:  ${INSTALL_DIR}"
    echo
}

main "$@"