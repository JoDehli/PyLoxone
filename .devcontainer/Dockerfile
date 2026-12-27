# Dev container image for PyLoxone.
#
# Contains everything needed to build, lint and test the integration, so
# `./scripts/test` and `ruff` work as soon as the container starts:
#   - Python 3.14 (same as CI, see .github/workflows/ci.yaml)
#   - the system libraries Home Assistant needs (ffmpeg, turbojpeg, libpcap)
#   - a test virtualenv at /opt/venv-test with requirements.txt and
#     requirements-dev.txt (pytest-homeassistant-custom-component, ruff, ...)
#   - poppler-utils (pdftotext) to read the Loxone reference PDFs in docs/
#   - a second virtualenv at /opt/venv-ha-latest with the newest Home
#     Assistant (HA_LATEST_VERSION) for scripts/test-ha-latest: the test
#     harness above pins an older Home Assistant
#
# The newest Home Assistant for `hass` (requirements-ha.txt) is still installed
# by scripts/setup in postCreateCommand: it is large and changes often, and it
# must stay out of the test virtualenv (see requirements-dev.txt).
#
# Build and run the tests without VS Code:
#   scripts/devcontainer-test            # builds the image, runs pytest -q
#   scripts/devcontainer-test tests/test_setup.py -x
#   scripts/devcontainer-test --ha-latest  # the suite against the newest Home Assistant

FROM mcr.microsoft.com/devcontainers/python:3.14

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ffmpeg \
        libturbojpeg0 \
        libpcap-dev \
        poppler-utils \
    && rm -rf /var/lib/apt/lists/*

# Test virtualenv, outside the workspace so the bind mount cannot hide it.
# Only the requirement files are copied, so this layer is rebuilt only when
# they change.
ENV LOXONE_TEST_VENV=/opt/venv-test
COPY requirements.txt requirements-dev.txt /tmp/requirements/
RUN python3 -m venv "$LOXONE_TEST_VENV" \
    && "$LOXONE_TEST_VENV/bin/pip" install --no-cache-dir --upgrade pip \
    && "$LOXONE_TEST_VENV/bin/pip" install --no-cache-dir \
        -r /tmp/requirements/requirements.txt \
        -r /tmp/requirements/requirements-dev.txt \
    && chown -R vscode:vscode "$LOXONE_TEST_VENV" \
    && rm -rf /tmp/requirements

# ruff and pre-commit on the PATH for the editor and git hooks.
ENV PATH="$PATH:$LOXONE_TEST_VENV/bin"

# Newest Home Assistant, without the test harness (it pins an older one).
# Bump HA_LATEST_VERSION with each Home Assistant release.
ARG HA_LATEST_VERSION=2026.12.3
ENV LOXONE_HA_LATEST_VENV=/opt/venv-ha-latest
COPY requirements.txt /tmp/requirements/
RUN python3 -m venv "$LOXONE_HA_LATEST_VENV" \
    && "$LOXONE_HA_LATEST_VENV/bin/pip" install --no-cache-dir --upgrade pip \
    && "$LOXONE_HA_LATEST_VENV/bin/pip" install --no-cache-dir \
        -r /tmp/requirements/requirements.txt \
        "homeassistant==${HA_LATEST_VERSION}" pytest pytest-asyncio \
    && chown -R vscode:vscode "$LOXONE_HA_LATEST_VENV" \
    && rm -rf /tmp/requirements
