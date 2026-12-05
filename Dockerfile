# Base image (slim variant); the Python version is selectable for CI matrices
ARG PYTHON_VERSION=3.12
FROM python:${PYTHON_VERSION}-slim
LABEL python_version=${PYTHON_VERSION}

# Install required system dependencies for GUI, audio, and testing
RUN apt-get update && apt-get install -y \
    xvfb \                      
    libgl1 \           
    libglib2.0-0 \              
    alsa-utils \                
    pulseaudio \                
    libasound2-dev \            
    python3-tk \
    chromium \
    && apt-get clean

# Install Python tools and test dependencies
RUN pip install --no-cache-dir setuptools wheel
RUN pip install pytest imgcompare

# Set working directory
WORKDIR /app

# Install Python dependencies
COPY requirements*.txt ./
RUN pip install -r requirements-test.txt && echo "installed test requirements"

# Copy source code and install it as editable
COPY source /app/source
RUN pip install -e /app/source

# Copy test files
COPY test ./test
COPY pytest.ini ./pytest.ini

# Sphinx extensions that the tests import (the docs build itself stays out of the image)
COPY docs/source/_ext/api_anchors.py ./docs/source/_ext/

# Give full write permissions to /app (fixes PytestCacheWarning)
RUN chmod -R 777 /app


# Run tests:
# - xvfb-run sets up a virtual display (needed for GUI tests)
# - "-p no:cacheprovider" disables pytest's cache plugin to avoid permission warnings
CMD ["xvfb-run", "--server-args=-screen 0 1920x1080x24", "pytest", "test/", "-v", "-p", "no:cacheprovider"]
