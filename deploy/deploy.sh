#!/bin/bash
# Деплой на VPS по ssh. Читает DEPLOY_HOST, DEPLOY_USER, DEPLOY_PATH из .env.deploy (в .gitignore).
#   deploy/deploy.sh              обновить код, пересобрать, поднять, проверить healthcheck
#   deploy/deploy.sh --backup     то же, но перед обновлением сделать бэкап (рекомендуется)
#   deploy/deploy.sh --rollback   вернуться на предыдущий коммит (только DEPLOY_METHOD=git)
#   deploy/deploy.sh --dry-run    только показать команды, ничего не выполнять
# На сервере заранее: docker + compose plugin, склонированный репозиторий в DEPLOY_PATH (для git) и заполненный .env.
set -euo pipefail
cd "$(dirname "$0")/.."

ENV_FILE="${ENV_FILE:-.env.deploy}"
[ -f "$ENV_FILE" ] || { echo "ERROR: $ENV_FILE not found (see .env.deploy.example)"; exit 1; }
set -a; . "$ENV_FILE"; set +a
: "${DEPLOY_HOST:?DEPLOY_HOST is required}" "${DEPLOY_USER:?DEPLOY_USER is required}" "${DEPLOY_PATH:?DEPLOY_PATH is required}"
DEPLOY_PORT="${DEPLOY_PORT:-22}"; DEPLOY_METHOD="${DEPLOY_METHOD:-git}"; DEPLOY_BRANCH="${DEPLOY_BRANCH:-main}"

DO_BACKUP=0; ROLLBACK=0; DRY=0
for a in "$@"; do case "$a" in
  --backup) DO_BACKUP=1;; --rollback) ROLLBACK=1;; --dry-run) DRY=1;;
  *) echo "unknown option $a"; exit 2;; esac; done

SSH_OPTS=(-p "$DEPLOY_PORT" -o BatchMode=yes -o ConnectTimeout=15 -o ServerAliveInterval=30)
[ -n "${DEPLOY_SSH_KEY:-}" ] && SSH_OPTS+=(-i "${DEPLOY_SSH_KEY/#\~/$HOME}")
TARGET="$DEPLOY_USER@$DEPLOY_HOST"

run_ssh() { # run_ssh <script> : выполняет скрипт на сервере через bash -s
  if [ "$DRY" = 1 ]; then echo "--- [dry-run] ssh ${SSH_OPTS[*]} $TARGET 'bash -s' <<<"; echo "$1"; return 0; fi
  ssh "${SSH_OPTS[@]}" "$TARGET" "bash -s" <<<"$1"
}

COMPOSE="docker compose -f docker-compose.prod.yml"

echo "==> Deploy to $TARGET:$DEPLOY_PATH (method=$DEPLOY_METHOD, rollback=$ROLLBACK, backup=$DO_BACKUP, dry=$DRY)"

# 0. предпроверки на сервере
run_ssh "set -e; cd '$DEPLOY_PATH'; test -f .env || { echo 'ERROR: $DEPLOY_PATH/.env missing on server'; exit 1; }; docker --version; docker compose version"

# 1. бэкап перед обновлением
if [ "$DO_BACKUP" = 1 ]; then
  echo "==> Pre-deploy backup"
  run_ssh "set -e; cd '$DEPLOY_PATH'; $COMPOSE exec -T backup /scripts/backup_db.sh"
fi

# 2. код
if [ "$ROLLBACK" = 1 ]; then
  [ "$DEPLOY_METHOD" = git ] || { echo "ERROR: rollback supports only git method"; exit 1; }
  echo "==> Rollback to previous commit"
  run_ssh "set -e; cd '$DEPLOY_PATH'; test -f .deploy_prev || { echo 'no .deploy_prev'; exit 1; }; git checkout --detach \$(cat .deploy_prev)"
elif [ "$DEPLOY_METHOD" = git ]; then
  echo "==> git pull"
  run_ssh "set -e; cd '$DEPLOY_PATH'; git rev-parse HEAD > .deploy_prev; git fetch --prune origin; git checkout '$DEPLOY_BRANCH'; git pull --ff-only origin '$DEPLOY_BRANCH'"
elif [ "$DEPLOY_METHOD" = rsync ]; then
  echo "==> rsync"
  RSYNC=(rsync -az --delete -e "ssh ${SSH_OPTS[*]}"
    --exclude '.git' --exclude '.env' --exclude '.env.*' --exclude 'node_modules' --exclude 'dist'
    --exclude '__pycache__' --exclude '.venv' --exclude '.ruff_cache' --exclude '.pytest_cache' --exclude 'staticfiles' --exclude '*.age' --exclude 'age-key*')
  if [ "$DRY" = 1 ]; then echo "[dry-run] ${RSYNC[*]} ./ $TARGET:$DEPLOY_PATH/"; else "${RSYNC[@]}" ./ "$TARGET:$DEPLOY_PATH/"; fi
else
  echo "ERROR: unknown DEPLOY_METHOD=$DEPLOY_METHOD"; exit 1
fi

# 3. сборка, подъём, ожидание healthcheck, логи при ошибке
echo "==> docker compose up -d --build"
REMOTE_UP=$(cat <<REMOTE
set -e
cd '$DEPLOY_PATH'
$COMPOSE config -q
$COMPOSE up -d --build --remove-orphans
echo "waiting for healthchecks (up to 300s)..."
fail=0
for i in \$(seq 1 60); do
  bad=""; pending=""
  for c in \$($COMPOSE ps -q); do
    name=\$(docker inspect -f '{{.Name}}' "\$c" | sed 's#^/##')
    state=\$(docker inspect -f '{{.State.Status}}' "\$c")
    health=\$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "\$c")
    exitc=\$(docker inspect -f '{{.State.ExitCode}}' "\$c")
    if [ "\$state" = exited ]; then [ "\$exitc" = 0 ] || bad="\$bad \$name(exit \$exitc)"
    elif [ "\$state" != running ] || [ "\$health" = unhealthy ]; then bad="\$bad \$name(\$state/\$health)"
    elif [ "\$health" = starting ]; then pending="\$pending \$name"; fi
  done
  if [ -n "\$bad" ]; then echo "UNHEALTHY:\$bad"; fail=1; break; fi
  [ -z "\$pending" ] && break
  sleep 5
done
[ -z "\${pending:-}" ] || { echo "TIMEOUT waiting for:\$pending"; fail=1; }
if [ "\$fail" = 0 ]; then
  # проверка через nginx на сервере: Host берём из .env (SERVER_NAME), протокол - по схеме редиректа
  host=\$(grep -E '^SERVER_NAME=' .env | cut -d= -f2- | tr -d '"' || true); host=\${host:-localhost}
  port=\$(grep -E '^NGINX_HTTP_PORT=' .env | cut -d= -f2- || true); port=\${port:-80}
  code=\$(curl -sk -o /dev/null -w '%{http_code}' -H "Host: \$host" -H 'X-Forwarded-Proto: https' "http://127.0.0.1:\$port/api/v1/health/" || true)
  if [ "\$code" = 301 ]; then code=\$(curl -sk -o /dev/null -w '%{http_code}' --resolve "\$host:443:127.0.0.1" "https://\$host/api/v1/health/" || true); fi
  echo "GET /api/v1/health/ via nginx -> \$code"
  [ "\$code" = 200 ] || fail=1
fi
if [ "\$fail" != 0 ]; then
  echo "=== DEPLOY FAILED: container status ==="; $COMPOSE ps -a
  echo "=== logs (last 80 lines per service) ==="; $COMPOSE logs --tail 80
  exit 1
fi
$COMPOSE ps
REMOTE
)
run_ssh "$REMOTE_UP" || { echo "==> DEPLOY FAILED (see logs above). To roll back: deploy/deploy.sh --rollback"; exit 1; }

# 4. внешняя проверка
if [ -n "${DEPLOY_PUBLIC_URL:-}" ] && [ "$DRY" = 0 ]; then
  code=$(curl -s -o /dev/null -w '%{http_code}' -m 20 "$DEPLOY_PUBLIC_URL/api/v1/health/" || true)
  echo "==> public check $DEPLOY_PUBLIC_URL/api/v1/health/ -> $code"
  [ "$code" = 200 ] || { echo "ERROR: public health check failed"; exit 1; }
fi
echo "==> Deploy OK"
