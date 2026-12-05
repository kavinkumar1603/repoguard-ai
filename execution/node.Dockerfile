FROM node:22-slim

# Create non-root user for isolated execution
RUN groupadd --gid 10001 repoguard \
    && useradd --uid 10001 --gid 10001 --create-home --shell /bin/bash repoguard

WORKDIR /workspace

USER 10001:10001
ENV NODE_ENV=test \
    CI=true \
    HOME=/tmp
