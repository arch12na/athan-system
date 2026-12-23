#!/usr/bin/env bash
#
# Athan System - native uninstaller (v1.3.2)
#
# Removes the service, its unit file and the /opt/athan-system tree.
# By DEFAULT it PRESERVES:
#   /var/lib/athan-system   (all persistent data: settings, audio, logs)
#   /etc/athan-system       (environment configuration)
#
# Options:
#   --remove-user    also delete the 'athan-system' service account
#   --purge-data     also delete the data and config directories above
#                    (requires an interactive "type DELETE" confirmation,
#                    or --yes-i-know for non-interactive use)
#   --yes-i-know     skip the typed confirmation (must be combined with
#                    --purge-data; refuses interactive prompts otherwise)
#   -h, --help       show this help
#
# Usage: sudo bash scripts/uninstall.sh [--remove-user] [--purge-data ...]
#
set -euo pipefail

readonly PREFIX="[athan-uninstall]"

readonly SERVICE_NAME="athan-system"
readonly SERVICE_USER="athan-system"
readonly SERVICE_GROUP="athan-system"
readonly INSTALL_DIR="/opt/athan-system"
readonly DATA_DIR="/var/lib/athan-system"
readonly CONF_DIR="/etc/athan-system"
readonly UNIT_FILE="/etc/systemd/system/${SERVICE_NAME}.service"

# ---------------------------------------------------------------- helpers ---

log() { printf '%s %s\n' "$PREFIX" "$*"; }
err() { printf '%s ERROR: %s\n' "$PREFIX" "$*" >&2; }
die() { err "$*"; exit 1; }

usage() {
    cat <<'EOF'
Usage: sudo bash scripts/uninstall.sh [options]

Options:
  --remove-user    also delete the 'athan-system' service account
  --purge-data     also delete /var/lib/athan-system and /etc/athan-system
                   (interactive: requires typing DELETE; or use --yes-i-know)
  --yes-i-know     skip the typed confirmation (only with --purge-data)
  -h, --help       show this help
EOF
}

check_root() {
    if [[ "$(id -u)" -ne 0 ]]; then
        die "The uninstaller must run as root. Try: sudo bash scripts/uninstall.sh"
    fi
}

# ------------------------------------------------------------ main flow ---

main() {
    local remove_user=0 purge_data=0 yes_i_know=0
    while [[ $# -gt 0 ]]; do
        case "$1" in
            --remove-user)  remove_user=1 ;;
            --purge-data)   purge_data=1 ;;
            --yes-i-know)   yes_i_know=1 ;;
            -h|--help)      usage; exit 0 ;;
            *)              die "Unknown option: $1 (see --help)" ;;
        esac
        shift
    done

    check_root

    # --- stop and disable the service -------------------------------------
    if systemctl list-unit-files "${SERVICE_NAME}.service" >/dev/null 2>&1; then
        log "Stopping and disabling ${SERVICE_NAME}..."
        systemctl disable --now "$SERVICE_NAME" 2>/dev/null || true
    else
        log "Service ${SERVICE_NAME} is not registered with systemd; skipping stop/disable."
    fi

    # --- remove the unit file ----------------------------------------------
    if [[ -f "$UNIT_FILE" ]]; then
        log "Removing unit file ${UNIT_FILE}..."
        rm -f "$UNIT_FILE"
        systemctl daemon-reload
    fi

    # --- remove the app tree (code + venv only) -----------------------------
    if [[ -d "$INSTALL_DIR" ]]; then
        log "Removing ${INSTALL_DIR}..."
        rm -rf "$INSTALL_DIR"
    fi

    # --- optionally remove the service account ------------------------------
    if (( remove_user )); then
        if id -u "$SERVICE_USER" >/dev/null 2>&1; then
            log "Removing service user '${SERVICE_USER}'..."
            userdel "$SERVICE_USER" || err "Could not remove user ${SERVICE_USER}; remove manually with: userdel ${SERVICE_USER}"
        fi
        if getent group "$SERVICE_GROUP" >/dev/null 2>&1; then
            log "Removing service group '${SERVICE_GROUP}'..."
            groupdel "$SERVICE_GROUP" || err "Could not remove group ${SERVICE_GROUP}; remove manually with: groupdel ${SERVICE_GROUP}"
        fi
    fi

    # --- data and config -----------------------------------------------------
    if (( purge_data )); then
        if [[ ! -t 0 ]] && (( ! yes_i_know )); then
            die "Refusing to purge data without a terminal. Re-run interactively, or pass --yes-i-know if you are certain."
        fi
        if (( yes_i_know )); then
            log "--yes-i-know given; skipping typed confirmation."
        else
            local reply
            read -r -p "This will PERMANENTLY DELETE ${DATA_DIR} and ${CONF_DIR}. type DELETE to continue: " reply
            if [[ "$reply" != "DELETE" ]]; then
                die "Confirmation failed (expected 'DELETE'). Data preserved."
            fi
        fi
        log "Purging data directory ${DATA_DIR}..."
        rm -rf "$DATA_DIR"
        log "Purging config directory ${CONF_DIR}..."
        rm -rf "$CONF_DIR"
    else
        log "Uninstall complete. The following were PRESERVED:"
        echo
        echo "  Data:    ${DATA_DIR}   (settings/, audio/, logs/)"
        echo "  Config:  ${CONF_DIR}   (athan-system.env)"
        echo
        echo "  Remove them manually if you really want a full purge,"
        echo "  or re-run with --purge-data."
    fi

    log "Done."
}

main "$@"