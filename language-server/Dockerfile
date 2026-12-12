# btcCode Studio — Pyright language-server image (private)
# Provides pinned pyright-langserver + health/readiness HTTP only.
# Raw LSP stdio is never exposed publicly; FastAPI owns authenticated WebSockets.
# syntax=docker/dockerfile:1.7

ARG NODE_VERSION=22.14.0

FROM node:${NODE_VERSION}-bookworm-slim AS runtime
ENV NODE_ENV=production \
    PYRIGHT_VERSION=1.1.407 \
    LS_PORT=3001 \
    IDLE_SESSION_TTL_SECONDS=1800 \
    WORKSPACE_ROOT=/workspaces

WORKDIR /opt/language-server

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10002 ls \
    && useradd --system --uid 10002 --gid ls --home-dir /opt/language-server --shell /usr/sbin/nologin ls \
    && npm install -g pyright@${PYRIGHT_VERSION} \
    && mkdir -p /workspaces /tmp/ls \
    && chown -R ls:ls /opt/language-server /workspaces /tmp/ls

COPY --chown=ls:ls health-server.mjs ./health-server.mjs
COPY --chown=ls:ls package.json ./package.json

USER ls
EXPOSE 3001

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -fsS http://127.0.0.1:3001/health/live || exit 1

STOPSIGNAL SIGTERM
CMD ["node", "health-server.mjs"]
