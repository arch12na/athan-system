#!/bin/bash

# Athan System Start Script
# Run the application directly from this directory without installation

set -e

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[0;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}🕌 Starting Athan System${NC}"
echo "========================="
echo

# Check if Python 3 is installed
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}❌ Python 3 is required but not installed.${NC}"
    echo "Please install Python 3 and try again."
    exit 1
fi

# Check if virtual environment exists, create if not
if [ ! -d "venv" ]; then
    echo -e "${BLUE}Creating virtual environment...${NC}"
    python3 -m venv venv
    echo -e "${GREEN}✅ Virtual environment created${NC}"
fi

# Activate virtual environment
echo -e "${BLUE}Activating virtual environment...${NC}"
source venv/bin/activate

# Check if required Python modules are available in venv
echo -e "${BLUE}Checking dependencies in virtual environment...${NC}"
missing_deps=()

for module in flask pychromecast pytz apscheduler yt_dlp psutil; do
    if ! python -c "import $module" 2>/dev/null; then
        missing_deps+=($module)
    fi
done

if [ ${#missing_deps[@]} -ne 0 ]; then
    echo -e "${YELLOW}Installing dependencies in virtual environment...${NC}"
    if [ -f "requirements.txt" ]; then
        pip install -r requirements.txt
    else
        pip install Flask==2.3.3 pychromecast==13.0.8 pytz==2023.3 APScheduler==3.10.4 yt-dlp==2025.9.5 psutil==5.9.8
    fi
    echo -e "${GREEN}✅ Dependencies installed in virtual environment${NC}"
fi

# Create necessary directories
mkdir -p static/audio templates logs

# Get local IP address
LOCAL_IP=$(hostname -I | awk '{print $1}' 2>/dev/null || echo "localhost")

echo
echo -e "${GREEN}✅ Ready to start!${NC}"
echo
echo -e "${BLUE}🚀 Starting Athan System...${NC}"
echo -e "${GREEN}📱 Web Interface: $LOCAL_IP:8080${NC}"
echo -e "${YELLOW}🛑 Press Ctrl+C to stop${NC}"
echo

# Ensure ffmpeg is in PATH for yt-dlp
export PATH="/usr/bin:/usr/local/bin:$PATH"

# Start the application using virtual environment
python athan_controller.py