#!/bin/bash

# Athan System Uninstaller
# Completely removes the Athan System and undoes all changes made during installation

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[0;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Configuration (should match install.sh)
APP_NAME="athan-system"
APP_DIR="/opt/athan-system"
SERVICE_USER="athan"
SERVICE_NAME="athan-system"
PORT=8080

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_header() {
    echo -e "${PURPLE}"
    echo "🗑️  =========================================="
    echo "   Athan System Uninstaller"
    echo "   Removing all components and settings"
    echo "==========================================${NC}"
    echo
}

# Function to check if running as root
check_root() {
    if [ "$EUID" -ne 0 ]; then
        print_error "This script must be run as root (use sudo)"
        exit 1
    fi
}

# Function to detect Linux distribution
detect_distro() {
    if [ -f /etc/os-release ]; then
        . /etc/os-release
        DISTRO=$ID
        VERSION=$VERSION_ID
    elif [ -f /etc/debian_version ]; then
        DISTRO="debian"
    elif [ -f /etc/redhat-release ]; then
        DISTRO="rhel"
    else
        DISTRO="unknown"
    fi

    print_status "Detected distribution: $DISTRO"
}

# Function to stop and disable service
stop_and_disable_service() {
    print_status "Stopping and disabling $SERVICE_NAME service..."

    # Check if service exists
    if systemctl list-unit-files | grep -q "^${SERVICE_NAME}.service"; then
        # Stop the service
        if systemctl is-active --quiet $SERVICE_NAME; then
            print_status "Stopping $SERVICE_NAME service"
            systemctl stop $SERVICE_NAME
            print_success "Service stopped"
        else
            print_status "Service is already stopped"
        fi

        # Disable the service
        if systemctl is-enabled --quiet $SERVICE_NAME; then
            print_status "Disabling $SERVICE_NAME service"
            systemctl disable $SERVICE_NAME
            print_success "Service disabled"
        else
            print_status "Service is already disabled"
        fi

        # Remove service file
        if [ -f "/etc/systemd/system/${SERVICE_NAME}.service" ]; then
            print_status "Removing service file"
            rm -f "/etc/systemd/system/${SERVICE_NAME}.service"
            print_success "Service file removed"
        fi

        # Reload systemd
        systemctl daemon-reload
        systemctl reset-failed 2>/dev/null || true
        print_success "Systemd configuration reloaded"
    else
        print_status "Service $SERVICE_NAME not found (already removed or never installed)"
    fi
}

# Function to remove application directory
remove_application() {
    print_status "Removing application directory..."

    if [ -d "$APP_DIR" ]; then
        # Show directory size before removal
        DIR_SIZE=$(du -sh "$APP_DIR" 2>/dev/null | cut -f1 || echo "unknown")
        print_status "Application directory size: $DIR_SIZE"

        # Ask for confirmation if directory is large or contains user data
        if [ -d "$APP_DIR/static/audio" ] && [ "$(ls -A "$APP_DIR/static/audio" 2>/dev/null)" ]; then
            print_warning "Audio files found in $APP_DIR/static/audio"
            echo -n "These may be your custom athan files. Remove them? [y/N]: "
            read -r response
            case "$response" in
                [yY][eE][sS]|[yY])
                    print_status "User confirmed removal of audio files"
                    ;;
                *)
                    print_status "Preserving audio files, moving to /tmp/athan-audio-backup"
                    mkdir -p /tmp/athan-audio-backup
                    cp -r "$APP_DIR/static/audio"/* /tmp/athan-audio-backup/ 2>/dev/null || true
                    print_success "Audio files backed up to /tmp/athan-audio-backup"
                    ;;
            esac
        fi

        # Remove the directory
        rm -rf "$APP_DIR"
        print_success "Application directory removed: $APP_DIR"
    else
        print_status "Application directory not found (already removed): $APP_DIR"
    fi

    # Preserve source directory - do not remove user installation files
    SCRIPT_SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    if [ "$SCRIPT_SOURCE_DIR" != "$APP_DIR" ] && [ -f "$SCRIPT_SOURCE_DIR/athan_controller.py" ]; then
        print_status "Source directory preserved: $SCRIPT_SOURCE_DIR"
        print_status "User installation files are kept intact"
    fi
}

# Function to remove service user
remove_service_user() {
    print_status "Removing service user..."

    if id "$SERVICE_USER" &>/dev/null; then
        # Kill any processes running as the service user
        if pgrep -u "$SERVICE_USER" >/dev/null; then
            print_status "Killing processes running as $SERVICE_USER"
            pkill -u "$SERVICE_USER" 2>/dev/null || true
            sleep 2
        fi

        # Remove the user
        userdel "$SERVICE_USER" 2>/dev/null || true
        print_success "Service user removed: $SERVICE_USER"

        # Remove home directory if it exists and is different from APP_DIR
        if [ -d "/home/$SERVICE_USER" ] && [ "/home/$SERVICE_USER" != "$APP_DIR" ]; then
            rm -rf "/home/$SERVICE_USER"
            print_success "User home directory removed: /home/$SERVICE_USER"
        fi
    else
        print_status "Service user not found (already removed): $SERVICE_USER"
    fi
}

# Function to remove firewall rules
remove_firewall_rules() {
    print_status "Removing firewall rules for port $PORT..."

    # Try different firewall commands
    if command -v ufw &> /dev/null; then
        if ufw status | grep -q "$PORT"; then
            ufw delete allow $PORT/tcp 2>/dev/null || true
            print_success "UFW rule removed for port $PORT"
        else
            print_status "No UFW rule found for port $PORT"
        fi
    elif command -v firewall-cmd &> /dev/null; then
        if firewall-cmd --list-ports | grep -q "$PORT/tcp"; then
            firewall-cmd --permanent --remove-port=$PORT/tcp 2>/dev/null || true
            firewall-cmd --reload 2>/dev/null || true
            print_success "FirewallD rule removed for port $PORT"
        else
            print_status "No FirewallD rule found for port $PORT"
        fi
    elif command -v iptables &> /dev/null; then
        # Remove iptables rules (more complex, try common patterns)
        iptables -D INPUT -p tcp --dport $PORT -j ACCEPT 2>/dev/null || true

        # Try to save iptables rules
        if command -v iptables-save &> /dev/null; then
            iptables-save > /etc/iptables/rules.v4 2>/dev/null || true
        fi
        print_success "Attempted to remove iptables rules for port $PORT"
    else
        print_status "No firewall management tool found"
    fi
}

# Function to clean up logs
cleanup_logs() {
    print_status "Cleaning up system logs..."

    # Remove journal logs for the service
    journalctl --vacuum-time=1s --unit=$SERVICE_NAME 2>/dev/null || true

    # Remove any application-specific log files
    if [ -d "/var/log/$APP_NAME" ]; then
        rm -rf "/var/log/$APP_NAME"
        print_success "Removed log directory: /var/log/$APP_NAME"
    fi

    print_success "Log cleanup completed"
}

# Function to remove any cron jobs or timers
remove_scheduled_tasks() {
    print_status "Checking for scheduled tasks..."

    # Check for systemd timers
    if systemctl list-timers | grep -q "$SERVICE_NAME"; then
        systemctl stop "$SERVICE_NAME.timer" 2>/dev/null || true
        systemctl disable "$SERVICE_NAME.timer" 2>/dev/null || true
        rm -f "/etc/systemd/system/${SERVICE_NAME}.timer" 2>/dev/null || true
        print_success "Removed systemd timer"
    fi

    # Check for cron jobs
    if crontab -u root -l 2>/dev/null | grep -q "$APP_NAME\|$SERVICE_NAME\|athan"; then
        print_warning "Found potential cron jobs related to athan system"
        print_warning "Please manually review and remove if necessary:"
        print_warning "Run: sudo crontab -e"
    fi

    print_status "Scheduled tasks check completed"
}

# Function to remove Python packages (optional)
remove_python_packages() {
    print_status "Python packages cleanup..."

    # Note: We don't automatically remove system Python packages as they might be used by other applications
    # The virtual environment was already removed with the application directory

    print_status "Virtual environment was removed with application directory"
    print_warning "System Python packages (if any were installed) are left intact"
    print_warning "They may be used by other applications"
}

# Function to remove local domain configuration - disabled
remove_local_domain() {
    print_status "Local domain configuration was not used"
}

# Function to verify complete removal
verify_removal() {
    print_status "Verifying complete removal..."

    local issues_found=0

    # Check service
    if systemctl list-unit-files | grep -q "^${SERVICE_NAME}.service"; then
        print_error "Service file still exists"
        issues_found=$((issues_found + 1))
    fi

    # Check application directory
    if [ -d "$APP_DIR" ]; then
        print_error "Application directory still exists: $APP_DIR"
        issues_found=$((issues_found + 1))
    fi

    # Check user
    if id "$SERVICE_USER" &>/dev/null; then
        print_error "Service user still exists: $SERVICE_USER"
        issues_found=$((issues_found + 1))
    fi

    # Check if service is running
    if systemctl is-active --quiet $SERVICE_NAME 2>/dev/null; then
        print_error "Service is still running"
        issues_found=$((issues_found + 1))
    fi

    if [ $issues_found -eq 0 ]; then
        print_success "Verification passed - all components removed"
        return 0
    else
        print_error "Verification failed - $issues_found issues found"
        return 1
    fi
}

# Function to show removal summary
show_removal_summary() {
    echo
    echo -e "${GREEN}🗑️  =================================="
    echo "   Uninstallation Complete!"
    echo "==================================${NC}"
    echo
    echo -e "${CYAN}✅ Removed Components:${NC}"
    echo "   • Systemd service ($SERVICE_NAME)"
    echo "   • Application directory ($APP_DIR)"
    echo "   • Service user ($SERVICE_USER)"
    echo "   • Firewall rules (port $PORT)"
    echo "   • System logs and journal entries"
    echo
    echo -e "${YELLOW}ℹ️  What was preserved:${NC}"
    echo "   • System Python packages (may be used by other apps)"
    echo "   • Audio files (if you chose to preserve them)"
    echo "   • General system configuration"
    echo
    echo -e "${BLUE}📋 Manual cleanup (if needed):${NC}"
    echo "   • Check cron jobs: sudo crontab -e"
    echo "   • Review firewall rules: sudo ufw status"
    echo "   • Audio backup location: /tmp/athan-audio-backup"
    echo
    echo -e "${GREEN}The Athan System has been completely removed!${NC}"
    echo
}

# Function to handle confirmation
confirm_uninstall() {
    echo -e "${YELLOW}⚠️  WARNING: This will completely remove the Athan System${NC}"
    echo
    echo "This will remove:"
    echo "  • The athan-system service"
    echo "  • All application files in $APP_DIR"
    echo "  • The service user '$SERVICE_USER'"
    echo "  • Firewall rules for port $PORT"
    echo "  • System logs and configurations"
    echo
    echo -n "Are you sure you want to continue? [y/N]: "
    read -r response
    case "$response" in
        [yY][eE][sS]|[yY])
            echo
            print_status "Proceeding with uninstallation..."
            return 0
            ;;
        *)
            echo
            print_status "Uninstallation cancelled by user"
            exit 0
            ;;
    esac
}

# Main uninstallation function
main() {
    print_header

    # Preliminary checks
    check_root
    detect_distro

    # Confirm with user
    confirm_uninstall

    # Uninstallation steps
    stop_and_disable_service
    remove_application
    remove_service_user
    remove_firewall_rules
    cleanup_logs
    remove_scheduled_tasks
    remove_python_packages

    # Verify removal
    if verify_removal; then
        show_removal_summary
    else
        print_error "Some components may not have been completely removed"
        print_error "Please check the errors above and manually remove remaining components"
        exit 1
    fi
}

# Parse command line arguments
case "${1:-uninstall}" in
    uninstall)
        main
        ;;
    force)
        print_header
        print_warning "Force removal mode - skipping confirmation"
        check_root
        detect_distro

        stop_and_disable_service
        remove_application
        remove_service_user
        remove_firewall_rules
        cleanup_logs
        remove_scheduled_tasks
        remove_python_packages

        verify_removal
        show_removal_summary
        ;;
    verify)
        print_header
        print_status "Verification mode - checking if components are removed"
        if verify_removal; then
            print_success "All components are properly removed"
        else
            print_error "Some components are still present"
            exit 1
        fi
        ;;
    *)
        echo "Usage: $0 {uninstall|force|verify}"
        echo
        echo "Commands:"
        echo "  uninstall  - Remove the Athan System (with confirmation)"
        echo "  force      - Remove the Athan System (no confirmation)"
        echo "  verify     - Check if all components are removed"
        exit 1
        ;;
esac