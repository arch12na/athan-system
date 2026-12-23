#!/usr/bin/env bash
#
# Athan System - native updater (v1.3.2)
#
# Updates a system-wide install in place:
#   1. Resolve target version (arg tag, else latest 'v*' tag on origin,
#      else current checkout) and check it out in this repo.
#   2. Back up /var/lib/athan-system AND the current /opt/athan-system code
#      (tar.gz, timestamped) into /var/backups/athan-system/.
#   3. Stop the service, sync code, refresh the venv, start the service.
#   4. Health check; on ANY failure, automatically restore the code backup
#      and restart.
#
# Usage:  sudo bash scripts/update.sh            # latest tag (or checkout)
#         sudo bash scripts/update.sh v1.3.2     # specific tag
#
# Run from the athan-system git checkout. Data is only ever read for backup.
#
set -euo pipefail

readonly PREFIX="[athan-update]"

readonly SERVICE_NAME="athan-system"
readonly INSTALL_DIR="/opt/athan-system"
readonly DATA_DIR="/var/lib/athan-system"
readonly BACKUP_DIR="/var/backups/athan-system"
readonly DEFAULT_PORT="62011"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly SCRIPT_DIR
readonly REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
readonly REPO_ROOT

# Filled in by do_backups(); used by rollback().
BACKUP_CODE=""
BACKUP_DATA=""

# ---------------------------------------------------------------- helpers ---

log() { printf '%s %s\n' "$PREFIX" "$*"; }
err() { printf '%s ERROR: %s\n' "$PREFIX" "$*" >&2; }
die() { err "$*"; exit 1; }

check_root() {
    if [[ "$(id -u)" -ne 0 ]]; then
        die "The updater must run as root. Try: sudo bash scripts/update.sh"
    fi
}

# The updater needs the git history to resolve/fetch tags; requiring a
# checkout (rather than cloning to a temp dir) keeps this simple.
check_git_checkout() {
    if ! command -v git >/dev/null 2>&1; then
        die "git is not installed. Install it (sudo apt-get install -y git) or use the Docker deployment."
    fi
    if ! git -C "$REPO_ROOT" rev-parse --git-dir >/dev/null 2>&1; then
        die "${REPO_ROOT} is not a git checkout. Run this updater from the athan-system git repository."
    fi
    if [[ -n "$(git -C "$REPO_ROOT" status --porcelain)" ]]; then
        die "Working tree has uncommitted changes. Commit or stash them before updating."
    fi
}

# Resolve target tag: explicit argument, else newest v* tag on origin,
# else the current checkout (described or raw SHA).
resolve_tag() {
    local requested="${1:-}"
    if [[ -n "$requested" ]]; then
        printf '%s' "$requested"
        return 0
    fi
    local latest
    latest="$(git -C "$REPO_ROOT" ls-remote --tags --sort=-v:refname origin 'v*' 2>/dev/null \
        | awk '{print $2}' | sed 's|^refs/tags/||' | head -n 1 || true)"
    if [[ -n "$latest" ]]; then
        printf '%s' "$latest"
        return 0
    fi
    log "WARNING: could not list remote tags; falling back to the current checkout."
    git -C "$REPO_ROOT" describe --tags --always HEAD
}

checkout_tag() {
    local tag="$1"
    log "Fetching tags from origin..."
    git -C "$REPO_ROOT" fetch --tags origin || log "WARNING: git fetch failed; trying with local refs."
    log "Checking out ${tag}..."
    git -C "$REPO_ROOT" checkout --quiet "$tag" \
        || die "Could not check out '${tag}'. Does this tag exist? (git tag -l)"
}

# ------------------------------------------------------------- backup/rollback ---

# Timestamped tar.gz backups of data and code. The venv is excluded from the
# code backup (it is rebuilt by pip from requirements.txt on rollback).
do_backups() {
    local ts
    ts="$(date +%Y%m%d-%H%M%S)"
    mkdir -p "$BACKUP_DIR"

    BACKUP_DATA="${BACKUP_DIR}/athan-system-data-${ts}.tar.gz"
    BACKUP_CODE="${BACKUP_DIR}/athan-system-code-${ts}.tar.gz"

    log "Backing up data:   ${DATA_DIR} -> ${BACKUP_DATA}"
    tar -czf "$BACKUP_DATA" -C "$(dirname "$DATA_DIR")" "$(basename "$DATA_DIR")"

    log "Backing up code:   ${INSTALL_DIR} -> ${BACKUP_CODE}"
    tar -czf "$BACKUP_CODE" -C "$(dirname "$INSTALL_DIR")" \
        --exclude='athan-system/.venv' \
        "$(basename "$INSTALL_DIR")"

    log "Backups complete."
}

# Restore the code backup, refresh the venv against the restored requirements
# and restart the service. Prints what happened and exits non-zero.
rollback() {
    local reason="$1"
    err "Update failed (${reason}). Rolling back to previous code..."
    systemctl stop "$SERVICE_NAME" 2>/dev/null || true

    log "Restoring code backup: ${BACKUP_CODE}"
    rm -rf "${INSTALL_DIR}/app" "${INSTALL_DIR}/requirements.txt"
    tar -xzf "$BACKUP_CODE" -C "$(dirname "$INSTALL_DIR")"

    if [[ -x "${INSTALL_DIR}/.venv/bin/pip" ]]; then
        log "Refreshing venv against restored requirements.txt..."
        "${INSTALL_DIR}/.venv/bin/pip" install -q -r "${INSTALL_DIR}/requirements.txt" || \
            err "pip refresh after rollback failed; dependencies may be inconsistent."
    fi

    log "Restarting service with restored code..."
    systemctl start "$SERVICE_NAME" || err "Service failed to start after rollback."
    err "Rollback finished. Data was NOT modified. Investigate before retrying."
    exit 1
}

# ------------------------------------------------------------ update steps ---

sync_code() {
    [[ -f "${REPO_ROOT}/app/athan_controller.py" ]] || \
        die "app/athan_controller.py not found under ${REPO_ROOT}."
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
        rm -rf "${INSTALL_DIR}/app" "${INSTALL_DIR}/requirements.txt"
        cp -a "${REPO_ROOT}/app" "${INSTALL_DIR}/app"
        cp -a "${REPO_ROOT}/requirements.txt" "${INSTALL_DIR}/requirements.txt"
        find "${INSTALL_DIR}/app" -type d -name '__pycache__' -exec rm -rf {} + 2>/dev/null || true
    fi
}

refresh_venv() {
    local venv="${INSTALL_DIR}/.venv"
    if [[ ! -x "${venv}/bin/python" ]]; then
        log "Recreating missing virtualenv at ${venv}..."
        python3 -m venv "$venv"
    fi
    log "Refreshing Python requirements..."
    "${venv}/bin/pip" install -r "${INSTALL_DIR}/requirements.txt"
}

detect_port() {
    local port="$DEFAULT_PORT"
    local env_file="/etc/athan-system/athan-system.env"
    if [[ -f "$env_file" ]]; then
        local configured
        configured="$(sed -n 's/^PORT=//p' "$env_file" | tail -n 1)"
        if [[ -n "$configured" ]]; then
            port="$configured"
        fi
    fi
    printf '%s' "$port"
}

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

# --------------------------------------------------------------- main flow ---

main() {
    check_root
    check_git_checkout

    local tag
    tag="$(resolve_tag "${1:-}")"
    log "Target version: ${tag}"
    checkout_tag "$tag"

    # The install must already exist; otherwise direct the user to install.sh.
    if [[ ! -d "$INSTALL_DIR" ]]; then
        die "No existing installation found at ${INSTALL_DIR}. Run scripts/install.sh first."
    fi
    # Verify the new checkout is complete BEFORE stopping the service, so a
    # broken checkout can never leave the service down.
    [[ -f "${REPO_ROOT}/app/athan_controller.py" ]] || \
        die "app/athan_controller.py not found under ${REPO_ROOT} after checkout of ${tag}."
    [[ -f "${REPO_ROOT}/requirements.txt" ]] || \
        die "requirements.txt not found under ${REPO_ROOT} after checkout of ${tag}."

    do_backups

    log "Stopping ${SERVICE_NAME}..."
    systemctl stop "$SERVICE_NAME" || err "Service was not running or failed to stop; continuing."

    if ! sync_code; then
        rollback "code sync failed"
    fi
    if ! refresh_venv; then
        rollback "venv/dependency refresh failed"
    fi

    log "Starting ${SERVICE_NAME}..."
    if ! systemctl start "$SERVICE_NAME"; then
        rollback "service failed to start"
    fi

    if ! health_check; then
        err "Service did not become healthy within 30 seconds. Recent log:"
        journalctl -u "$SERVICE_NAME" -n 50 --no-pager || true
        rollback "health check failed"
    fi

    log "Update to ${tag} complete and healthy."
    echo
    echo "  To roll back manually, run:"
    echo "    sudo systemctl stop ${SERVICE_NAME}"
    echo "    sudo rm -rf ${INSTALL_DIR}/app ${INSTALL_DIR}/requirements.txt"
    echo "    sudo tar -xzf ${BACKUP_CODE} -C /opt"
    echo "    sudo ${INSTALL_DIR}/.venv/bin/pip install -r ${INSTALL_DIR}/requirements.txt"
    echo "    sudo systemctl start ${SERVICE_NAME}"
    echo
    echo "  Backups kept in ${BACKUP_DIR}:"
    echo "    data : ${BACKUP_DATA}"
    echo "    code : ${BACKUP_CODE}"
    echo "  (The venv is rebuilt from requirements.txt, not backed up.)"
    echo
}

main "$@"