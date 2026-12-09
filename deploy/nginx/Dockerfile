# syntax=docker/dockerfile:1
# Контекст сборки - корень репозитория (см. docker-compose*.yml: build.context ".").
# Стадия 1: сборка SPA. Стадия 2: nginx с конфигом, шаблонами и собранным фронтом.
FROM node:22-alpine AS build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci --fetch-retries=8 --fetch-retry-mintimeout=5000 --maxsockets=4
COPY frontend/ ./
ARG VITE_API_URL=/api/v1
ENV VITE_API_URL=$VITE_API_URL
# демо-подсказка на странице входа: только dev-compose передаёт true
ARG VITE_DEMO_LOGINS=false
ARG VITE_DEMO_PASSWORD=
ENV VITE_DEMO_LOGINS=$VITE_DEMO_LOGINS VITE_DEMO_PASSWORD=$VITE_DEMO_PASSWORD
RUN npm run build

FROM nginx:1.27-alpine
COPY deploy/nginx/nginx.conf /etc/nginx/nginx.conf
COPY deploy/nginx/templates/ /etc/nginx/templates/
COPY deploy/nginx/snippets/ /etc/nginx/snippets/
# *.envsh entrypoint nginx подключает через source (и только с битом исполнения),
# поэтому export переменных доходит до envsubst (20-envsubst-on-templates.sh).
# chmod явно: на Windows бит исполнения из git не переносится.
COPY deploy/nginx/docker-entrypoint.d/ /docker-entrypoint.d/
RUN chmod 755 /docker-entrypoint.d/19-select-mode.envsh /docker-entrypoint.d/40-reload-loop.envsh \
    && mkdir -p /var/www/certbot /srv/static
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80 443
HEALTHCHECK --interval=15s --timeout=5s --retries=5 --start-period=10s \
  CMD wget -qO- http://127.0.0.1/nginx-health >/dev/null || exit 1
