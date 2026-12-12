# btcCode Studio — React frontend (multi-stage)
# syntax=docker/dockerfile:1.7

ARG NODE_VERSION=22.14.0

FROM node:${NODE_VERSION}-bookworm-slim AS build
WORKDIR /build
COPY package.json package-lock.json ./
RUN npm ci
COPY index.html ./
COPY public ./public
COPY scripts ./scripts
COPY src ./src
COPY vite.config.js ./
# Same-origin API via reverse proxy — never bake localhost:8000 into the bundle.
ENV VITE_API_BASE_URL=/api/v1
RUN npm run build

FROM nginx:1.27.4-alpine AS runtime
RUN apk add --no-cache curl \
    && rm -f /etc/nginx/conf.d/default.conf \
    && mkdir -p /tmp/client_temp /tmp/proxy_temp /tmp/fastcgi_temp /tmp/uwsgi_temp /tmp/scgi_temp \
    && chown -R nginx:nginx /tmp /usr/share/nginx/html /var/cache/nginx
COPY docker/nginx-main.conf /etc/nginx/nginx.conf
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /build/dist /usr/share/nginx/html
USER nginx
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8080/healthz || exit 1
STOPSIGNAL SIGQUIT
# Bypass stock entrypoint scripts that require root write access
ENTRYPOINT []
CMD ["nginx", "-g", "daemon off;"]
