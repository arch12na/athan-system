# Dockerfile for Athan System
# Base image
FROM python:3.11-slim

# Prevent creation of .pyc files and enable unbuffered output
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

# Install system dependencies (ffmpeg for yt-dlp, libraries for pychromecast)
RUN apt-get update && apt-get install -y \
    ffmpeg \
    libsm6 \
    libxext6 \
    && rm -rf /var/lib/apt/lists/*

# Set work directory
WORKDIR /app

# Copy requirements and install Python packages
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code (kept under /app/app so the default data
# directory resolves to /app/data, which docker-compose mounts)
COPY app/ /app/app/

# Persistent data (settings, audio, logs) lives in /app/data.
# It is created at runtime and should be bind-mounted, never baked in.
RUN mkdir -p /app/data

# Expose the Flask port
EXPOSE 62011

# Default command to run the app
CMD ["python", "app/athan_controller.py"]