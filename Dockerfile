# Dockerfile for Athan System v1.3.1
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

# Copy application code
COPY . /app/

# Expose the Flask port
EXPOSE 62011

# Default command to run the app
CMD ["python", "athan_controller.py"]