# btcCode Studio — FastAPI backend (production)
# syntax=docker/dockerfile:1.7

ARG PYTHON_VERSION=3.11.11

FROM python:${PYTHON_VERSION}-slim-bookworm AS deps
WORKDIR /build
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        libffi-dev \
        curl \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --upgrade pip \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

# Node is used only to install the pinned Pyright language-server binary used by the FastAPI LSP gateway.
FROM node:22.14.0-bookworm-slim AS pyright
RUN npm install -g pyright@1.1.407 \
    && pyright --version \
    && test -x /usr/local/bin/pyright-langserver

# Immutable shared analysis env for Pyright (Enhanced baked packages + stubs).
# Kept separate from FastAPI /opt/venv — never used for user code execution.
FROM python:${PYTHON_VERSION}-slim-bookworm AS analysis-runtime
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        gfortran \
        libopenblas-dev \
        libgomp1 \
    && rm -rf /var/lib/apt/lists/*
COPY enhanced-python-executor/requirements-runtime.txt /tmp/requirements-runtime.txt
COPY language-server/requirements-analysis-stubs.txt /tmp/requirements-analysis-stubs.txt
RUN python -m venv /opt/analysis-runtime \
    && /opt/analysis-runtime/bin/pip install --upgrade pip \
    && /opt/analysis-runtime/bin/pip install --no-cache-dir \
         -r /tmp/requirements-runtime.txt \
         -r /tmp/requirements-analysis-stubs.txt \
    && /opt/analysis-runtime/bin/pip check \
    && /opt/analysis-runtime/bin/python -c "import numpy, pandas, scipy, sklearn, matplotlib, seaborn, sympy, Bio, PIL, requests; assert numpy.__version__.startswith('1.24'); assert pandas.__version__.startswith('2.0'); assert sklearn.__version__.startswith('1.3')" \
    && find /opt/analysis-runtime -type d -name '__pycache__' -prune -exec rm -rf {} +

FROM python:${PYTHON_VERSION}-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:/usr/local/lib/node_modules/.bin:/usr/local/bin:${PATH}" \
    APP_HOME=/app \
    RUNNING_IN_DOCKER=1 \
    UVICORN_WORKERS=1 \
    UVICORN_TIMEOUT_KEEP_ALIVE=5 \
    UVICORN_GRACEFUL_TIMEOUT=30 \
    DB_CONNECT_RETRIES=30 \
    DB_CONNECT_RETRY_DELAY_SECONDS=2 \
    ANALYSIS_SITE_PACKAGES=/opt/analysis-runtime/lib/python3.11/site-packages

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        curl \
        ca-certificates \
        libffi8 \
        libgomp1 \
        libopenblas0 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --home-dir /app --shell /usr/sbin/nologin app

# Minimal Node runtime + globally installed pyright package from the pyright stage.
# npm's /usr/local/bin wrappers use __dirname-relative ./dist/... which breaks when
# the scripts are copied into /usr/local/bin; wrap them to load the package entrypoints.
COPY --from=pyright /usr/local/bin/node /usr/local/bin/node
COPY --from=pyright /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN printf '%s\n' \
      '#!/usr/bin/env node' \
      "require('/usr/local/lib/node_modules/pyright/index.js');" \
      > /usr/local/bin/pyright \
    && printf '%s\n' \
      '#!/usr/bin/env node' \
      "require('/usr/local/lib/node_modules/pyright/langserver.index.js');" \
      > /usr/local/bin/pyright-langserver \
    && chmod +x /usr/local/bin/pyright /usr/local/bin/pyright-langserver \
    && pyright --version \
    && test -f /usr/local/lib/node_modules/pyright/dist/pyright-langserver.js

COPY --from=deps /opt/venv /opt/venv
COPY --from=analysis-runtime /opt/analysis-runtime /opt/analysis-runtime

WORKDIR /app
COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY language-server/requirements.txt ./language-server/requirements.txt
COPY language-server/requirements-analysis-stubs.txt ./language-server/requirements-analysis-stubs.txt
COPY language-server/pyrightconfig.base.json ./language-server/pyrightconfig.base.json
COPY scripts/docker/entrypoint-backend.sh /entrypoint.sh
COPY scripts/docker/migrate.sh /app/scripts/docker/migrate.sh
COPY scripts/seed_package_catalogue.py /app/scripts/seed_package_catalogue.py
COPY scripts/refresh_analysis_workspaces.py /app/scripts/refresh_analysis_workspaces.py

RUN chmod +x /entrypoint.sh /app/scripts/docker/migrate.sh \
    && mkdir -p /app/data/lsp-workspaces /tmp/app \
    && chown -R app:app /app /tmp/app \
    && chmod -R a+rX /opt/analysis-runtime

USER app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/api/v1/health/live || exit 1

STOPSIGNAL SIGTERM

ENTRYPOINT ["/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
