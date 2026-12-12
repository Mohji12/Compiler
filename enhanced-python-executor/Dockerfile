# Enhanced Python execution runtime — baked approved packages only.
# No Docker socket. No app secrets. Internal compiler network only.
FROM python:3.11.11-slim-bookworm AS runtime-pkgs

ENV PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        gcc \
        g++ \
        gfortran \
        libopenblas-dev \
        liblapack-dev \
        libfreetype6-dev \
        libpng-dev \
        libjpeg62-turbo-dev \
        zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/runtime
COPY requirements-runtime.txt /tmp/requirements-runtime.txt
RUN /opt/runtime/bin/pip install --upgrade pip \
    && /opt/runtime/bin/pip install -r /tmp/requirements-runtime.txt \
    && /opt/runtime/bin/python -c "import numpy,pandas,scipy,matplotlib,sklearn,seaborn,sympy,Bio,PIL,requests; print('ok')" \
    && grep -E '^[a-zA-Z0-9._-]+==' /tmp/requirements-runtime.txt \
        | grep -E '^(numpy|pandas|scipy|matplotlib|scikit-learn|seaborn|sympy|biopython|pillow|requests)==' \
        > /opt/runtime/packages.txt

FROM python:3.11.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    RUNTIME_PYTHON=/opt/runtime/bin/python \
    WORK_ROOT=/tmp/workspaces \
    ENHANCED_PYTHON_VERSION=3.11.11 \
    PACKAGES_MANIFEST=/opt/runtime/packages.txt \
    USE_UNSHARE_NET=1 \
    WALL_TIME_LIMIT=15 \
    CPU_TIME_LIMIT=5 \
    MEMORY_LIMIT_BYTES=536870912 \
    MAX_PROCESSES=32 \
    MAX_OUTPUT_BYTES=65536

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libopenblas0 \
        libgomp1 \
        libfreetype6 \
        libpng16-16 \
        libjpeg62-turbo \
        util-linux \
        curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10005 exec \
    && useradd --uid 10005 --gid exec --home-dir /nonexistent --shell /usr/sbin/nologin exec

COPY --from=runtime-pkgs /opt/runtime /opt/runtime
COPY requirements-api.txt /tmp/requirements-api.txt
RUN python -m pip install --no-cache-dir -r /tmp/requirements-api.txt \
    && rm /tmp/requirements-api.txt \
    && chmod -R a-w /opt/runtime

WORKDIR /app
COPY app ./app

RUN mkdir -p /tmp/workspaces \
    && chown -R exec:exec /tmp/workspaces /app

USER exec
EXPOSE 8090

HEALTHCHECK --interval=20s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8090/health || exit 1

CMD ["uvicorn", "app.main:APP", "--host", "0.0.0.0", "--port", "8090", "--workers", "1"]
