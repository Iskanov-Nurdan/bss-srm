#!/bin/bash
# Контейнер backup: crond по расписанию.
#   BACKUP_CRON           (по умолчанию "0 2 * * *")  - ежедневный бэкап
#   BACKUP_CHECK_CRON     (по умолчанию "30 3 * * 0") - еженедельный restore-check
# Любая другая команда (docker compose run backup /scripts/restore.sh ...) выполняется как есть.
set -euo pipefail
if [ "$#" -gt 0 ]; then exec "$@"; fi

export TZ="${BACKUP_TZ:-UTC}"
# переменные окружения для cron-задач (crond их не наследует)
while IFS='=' read -r k v; do printf 'export %s=%q\n' "$k" "$v"; done \
  < <(env | grep -E '^(POSTGRES_|S3_|BACKUP_|PG|RCLONE_|TZ=)') > /etc/backup.env
chmod 600 /etc/backup.env

cat > /etc/crontabs/root <<CRON
${BACKUP_CRON:-0 2 * * *} . /etc/backup.env; /scripts/backup_db.sh > /proc/1/fd/1 2>&1
${BACKUP_CHECK_CRON:-30 3 * * 0} . /etc/backup.env; /scripts/backup_db.sh --verify-only > /proc/1/fd/1 2>&1
CRON
echo "backup: cron installed:"; cat /etc/crontabs/root
exec crond -f -l 8
