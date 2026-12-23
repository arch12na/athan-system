#!/bin/bash

# Athan System Installer
# Compatible with Ubuntu, Debian, CentOS, Fedora, Arch, and other Linux distributions

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[0;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Configuration
APP_NAME="athan-system"
APP_DIR="/opt/athan-system"
SERVICE_USER="athan"
SERVICE_NAME="athan-system"
GITHUB_REPO="https://github.com/yourusername/athan-system.git"  # Update with actual repo
PORT=8080
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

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
    echo "🕌 =========================================="
    echo "   Athan System Installer"
    echo "   Self-contained Islamic Prayer Times"
    echo "   with Google Home Integration"
    echo "==========================================${NC}"
    echo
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

# Function to check if running as root
check_root() {
    if [ "$EUID" -ne 0 ]; then
        print_error "This script must be run as root (use sudo)"
        exit 1
    fi
}

# Function to install system dependencies based on distribution
install_system_deps() {
    print_status "Installing system dependencies..."

    case $DISTRO in
        ubuntu|debian)
            apt update
            apt install -y python3 python3-pip python3-venv git ffmpeg curl wget
            ;;
        fedora)
            dnf update -y
            dnf install -y python3 python3-pip python3-venv git ffmpeg curl wget
            ;;
        centos|rhel)
            # Enable EPEL for additional packages
            if command -v dnf &> /dev/null; then
                dnf install -y epel-release
                dnf update -y
                dnf install -y python3 python3-pip git ffmpeg curl wget
            else
                yum install -y epel-release
                yum update -y
                yum install -y python3 python3-pip git ffmpeg curl wget
            fi
            ;;
        arch|manjaro)
            pacman -Sy --noconfirm python python-pip git ffmpeg curl wget
            ;;
        opensuse*)
            zypper refresh
            zypper install -y python3 python3-pip git ffmpeg curl wget
            ;;
        *)
            print_warning "Unknown distribution. Please ensure python3, pip, git, and ffmpeg are installed."
            ;;
    esac

    print_success "System dependencies installed"
}

# Function to create service user
create_service_user() {
    print_status "Creating service user: $SERVICE_USER"

    if id "$SERVICE_USER" &>/dev/null; then
        print_warning "User $SERVICE_USER already exists"
    else
        useradd --system --shell /bin/false --home-dir $APP_DIR --create-home $SERVICE_USER
        print_success "Created user: $SERVICE_USER"
    fi
}

# Function to download and setup application
setup_application() {
    print_status "Setting up application in $APP_DIR"

    # Create application directory
    mkdir -p $APP_DIR

    # Check if we have local files (script run from source directory)
    if [ -f "$SCRIPT_DIR/athan_controller.py" ]; then
        print_success "Found local application files in: $SCRIPT_DIR"
        print_status "Installing from local directory (no GitHub access required)"

        # Copy all files from source directory, excluding hidden files and directories we don't want
        for item in "$SCRIPT_DIR"/*; do
            if [ -e "$item" ]; then
                item_name=$(basename "$item")
                # Skip certain files/directories
                case "$item_name" in
                    "venv"|"__pycache__"|"*.pyc"|".git"|"logs")
                        continue
                        ;;
                    ".gitignore"|".gitkeep")
                        continue
                        ;;
                esac

                if [ -d "$item" ]; then
                    cp -r "$item" "$APP_DIR/"
                else
                    cp "$item" "$APP_DIR/"
                fi
            fi
        done

        print_success "All application files copied successfully"

    elif command -v git &> /dev/null; then
        # Try to download from GitHub if git is available
        print_status "Local files not found, attempting to download from GitHub"
        print_warning "Note: This requires public repository access"

        if git clone $GITHUB_REPO "$APP_DIR/temp_clone" 2>/dev/null; then
            mv "$APP_DIR/temp_clone"/* "$APP_DIR/"
            mv "$APP_DIR/temp_clone"/.* "$APP_DIR/" 2>/dev/null || true
            rm -rf "$APP_DIR/temp_clone"
            print_success "Downloaded from GitHub repository"
        else
            print_error "Failed to download from GitHub"
            print_error "Please ensure you have the application files in the same directory as this script"
            exit 1
        fi
    else
        print_error "No local files found and git is not available"
        print_error "Please ensure athan_controller.py and other files are in the same directory as this script"
        exit 1
    fi

    # Ensure we're in the app directory
    cd $APP_DIR

    # Create necessary directories if they don't exist
    mkdir -p static/audio templates logs

    # Verify essential files exist
    if [ ! -f "athan_controller.py" ]; then
        print_error "athan_controller.py not found in $APP_DIR"
        print_error "Installation cannot continue without the main application file"
        exit 1
    fi

    if [ ! -f "templates/index.html" ]; then
        print_error "templates/index.html not found"
        print_error "Web interface template is required"
        exit 1
    fi

    # Set proper permissions
    chown -R $SERVICE_USER:$SERVICE_USER $APP_DIR
    chmod +x $APP_DIR/athan_controller.py

    print_success "Application files set up successfully"
}

# Function to create Python virtual environment and install dependencies
setup_python_env() {
    print_status "Setting up Python virtual environment"

    cd $APP_DIR

    # Create virtual environment
    python3 -m venv venv

    # Activate virtual environment and install dependencies
    source venv/bin/activate
    pip install --upgrade pip

    if [ -f requirements.txt ]; then
        pip install -r requirements.txt
    else
        # Install dependencies manually if requirements.txt doesn't exist
        pip install Flask==2.3.3 pychromecast==13.0.8 pytz==2023.3 APScheduler==3.10.4 yt-dlp==2025.9.5 psutil==5.9.8
    fi

    # Set proper permissions for virtual environment
    chown -R $SERVICE_USER:$SERVICE_USER $APP_DIR/venv

    print_success "Python environment configured"
}

# Function to create systemd service
create_systemd_service() {
    print_status "Creating systemd service"

    cat > /etc/systemd/system/${SERVICE_NAME}.service << EOF
[Unit]
Description=Athan System - Islamic Prayer Times with Google Home Integration
After=network.target
Wants=network-online.target

[Service]
Type=simple
User=$SERVICE_USER
Group=$SERVICE_USER
WorkingDirectory=$APP_DIR
Environment=PATH=$APP_DIR/venv/bin
ExecStart=$APP_DIR/venv/bin/python athan_controller.py
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal
SyslogIdentifier=athan-system

# Security settings
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=$APP_DIR
PrivateTmp=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes

[Install]
WantedBy=multi-user.target
EOF

    # Reload systemd and enable service
    systemctl daemon-reload
    systemctl enable $SERVICE_NAME

    print_success "Systemd service created and enabled"
}

# Function to configure firewall
configure_firewall() {
    print_status "Configuring firewall for port $PORT"

    # Try different firewall commands
    if command -v ufw &> /dev/null; then
        ufw allow $PORT/tcp
        print_success "UFW firewall configured"
    elif command -v firewall-cmd &> /dev/null; then
        firewall-cmd --permanent --add-port=$PORT/tcp
        firewall-cmd --reload
        print_success "FirewallD configured"
    elif command -v iptables &> /dev/null; then
        iptables -A INPUT -p tcp --dport $PORT -j ACCEPT
        # Try to save iptables rules
        if command -v iptables-save &> /dev/null; then
            iptables-save > /etc/iptables/rules.v4 2>/dev/null || true
        fi
        print_success "Iptables configured"
    else
        print_warning "No firewall management tool found. Please manually open port $PORT"
    fi
}

# Function to configure local domain - disabled
configure_local_domain() {
    print_status "Local domain configuration disabled - using IP access only"
}

# Function to start the service
start_service() {
    print_status "Starting $SERVICE_NAME service"

    systemctl start $SERVICE_NAME
    sleep 3

    if systemctl is-active --quiet $SERVICE_NAME; then
        print_success "Service started successfully"
        systemctl status $SERVICE_NAME --no-pager -l
    else
        print_error "Service failed to start"
        systemctl status $SERVICE_NAME --no-pager -l
        exit 1
    fi
}

# Function to get server IP
get_server_ip() {
    SERVER_IP=$(hostname -I | awk '{print $1}')
    if [ -z "$SERVER_IP" ]; then
        SERVER_IP="localhost"
    fi
}

# Function to display completion message
show_completion() {
    get_server_ip

    echo
    echo -e "${GREEN}🎉 =================================="
    echo "   Installation Complete!"
    echo "==================================${NC}"
    echo
    echo -e "${CYAN}📱 Access:${NC} $SERVER_IP:$PORT"
    echo -e "${CYAN}🔧 Service Status:${NC} sudo systemctl status $SERVICE_NAME"
    echo -e "${CYAN}📋 View Logs:${NC} sudo journalctl -u $SERVICE_NAME -f"
    echo -e "${CYAN}🛑 Stop Service:${NC} sudo systemctl stop $SERVICE_NAME"
    echo -e "${CYAN}▶️  Start Service:${NC} sudo systemctl start $SERVICE_NAME"
    echo -e "${CYAN}🔄 Restart Service:${NC} sudo systemctl restart $SERVICE_NAME"
    echo
    echo -e "${YELLOW}📁 Application Directory:${NC} $APP_DIR"
    echo -e "${YELLOW}🎵 Audio Files Directory:${NC} $APP_DIR/static/audio"
    echo -e "${YELLOW}👤 Service User:${NC} $SERVICE_USER"
    echo
    echo -e "${BLUE}🕌 Features Available:${NC}"
    echo "   • Self-contained prayer time calculations"
    echo "   • Google Home/Chromecast integration"
    echo "   • Custom athan audio file uploads"
    echo "   • YouTube audio downloads"
    echo "   • Multiple calculation methods"
    echo "   • Automatic scheduling"
    echo
    echo -e "${GREEN}The Athan System is now running in the background!${NC}"
    echo
}

# Function to handle cleanup on error
cleanup_on_error() {
    print_error "Installation failed. Cleaning up..."

    # Stop and disable service if it was created
    systemctl stop $SERVICE_NAME 2>/dev/null || true
    systemctl disable $SERVICE_NAME 2>/dev/null || true
    rm -f /etc/systemd/system/${SERVICE_NAME}.service
    systemctl daemon-reload

    # Remove application directory if it was created
    if [ -d "$APP_DIR" ]; then
        print_status "Removing application directory: $APP_DIR"
        rm -rf $APP_DIR
    fi

    # Remove service user if it was created
    if id "$SERVICE_USER" &>/dev/null; then
        print_status "Removing service user: $SERVICE_USER"
        userdel $SERVICE_USER 2>/dev/null || true
    fi

    print_error "Cleanup complete. Please check the error messages above."
    print_error "If running from local files, ensure all required files are present:"
    print_error "  - athan_controller.py"
    print_error "  - templates/index.html"
    print_error "  - requirements.txt"
    exit 1
}

# Main installation function
main() {
    # Set up error handling
    trap cleanup_on_error ERR

    print_header

    # Preliminary checks
    check_root
    detect_distro

    # Installation steps
    install_system_deps
    create_service_user
    setup_application
    setup_python_env
    create_systemd_service
    configure_firewall
    configure_local_domain
    start_service

    # Show completion message
    show_completion
}

# Parse command line arguments
case "${1:-install}" in
    install)
        main
        ;;
    uninstall)
        print_header
        print_status "Uninstalling Athan System..."

        systemctl stop $SERVICE_NAME 2>/dev/null || true
        systemctl disable $SERVICE_NAME 2>/dev/null || true
        rm -f /etc/systemd/system/${SERVICE_NAME}.service
        systemctl daemon-reload

        rm -rf $APP_DIR
        userdel $SERVICE_USER 2>/dev/null || true

        print_success "Athan System uninstalled"
        ;;
    status)
        systemctl status $SERVICE_NAME
        ;;
    logs)
        journalctl -u $SERVICE_NAME -f
        ;;
    restart)
        systemctl restart $SERVICE_NAME
        print_success "Service restarted"
        ;;
    *)
        echo "Usage: $0 {install|uninstall|status|logs|restart}"
        echo
        echo "Commands:"
        echo "  install    - Install and setup the Athan System"
        echo "  uninstall  - Remove the Athan System completely"
        echo "  status     - Show service status"
        echo "  logs       - Show live service logs"
        echo "  restart    - Restart the service"
        exit 1
        ;;
esac