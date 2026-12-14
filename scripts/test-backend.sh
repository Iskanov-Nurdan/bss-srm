#!/usr/bin/env bash
# Изолированный запуск backend-проверок для git worktree.
# scripts/test-backend.sh <worktree> <команда...>, например:
#   scripts/test-backend.sh ../crm-wt-hr pytest -q apps/employees
# У каждого worktree своя тестовая БД и свой Redis, поэтому параллельные запуски не мешают друг другу.
set -euo pipefail
wt=$(cd "$1" && pwd); shift
name=$(basename "$wt" | tr -c 'a-z0-9\n' '_')
net=crm-ed-net
docker network inspect $net >/dev/null 2>&1 || docker network create $net >/dev/null
docker start crm-ed-pg >/dev/null 2>&1 || docker run -d --name crm-ed-pg --network $net \
  -e POSTGRES_USER=crm -e POSTGRES_PASSWORD=crm_dev -e POSTGRES_DB=crm postgres:16-alpine >/dev/null
docker start "crm-redis-$name" >/dev/null 2>&1 || docker run -d --name "crm-redis-$name" --network $net redis:7-alpine >/dev/null
until docker exec crm-ed-pg pg_isready -q -U crm; do sleep 1; done
exec docker run --rm --network $net -v "$wt/backend:/app" -w /app \
  -e DJANGO_SETTINGS_MODULE=config.settings.test \
  -e DATABASE_URL="postgres://crm:crm_dev@crm-ed-pg:5432/$name" \
  -e REDIS_URL="redis://crm-redis-$name:6379" crm-backend:dev "$@"
