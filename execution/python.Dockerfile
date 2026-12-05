FROM python:3.13-slim

# Create non-root user for isolated execution
RUN groupadd --gid 10001 repoguard \
    && useradd --uid 10001 --gid 10001 --create-home --shell /bin/bash repoguard

WORKDIR /workspace

# Install baseline pytest so isolated Python suites can run even with --network=none
RUN pip install --no-cache-dir pytest

USER 10001:10001
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp
