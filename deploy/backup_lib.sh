#!/bin/bash
# Общие функции backup_db.sh / restore.sh. Выполняется ВНУТРИ контейнера backup.
# shellcheck disable=SC2034

log()  { echo "[$(date -u +%FT%TZ)] $*"; }
die()  { log "ERROR: $*" >&2; exit 1; }

: "${POSTGRES_HOST:=db}"
: "${POSTGRES_PORT:=5432}"
: "${POSTGRES_DB:?POSTGRES_DB is required}"
: "${POSTGRES_USER:?POSTGRES_USER is required}"
: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}"
: "${S3_BUCKET:=crm-files}"
: "${BACKUP_DIR:=/backups}"
: "${BACKUP_ENCRYPT:=true}"
: "${BACKUP_KEEP_DAILY:=14}"
: "${BACKUP_KEEP_WEEKLY:=8}"
: "${BACKUP_S3_PREFIX:=crm-backups}"
export PGHOST="$POSTGRES_HOST" PGPORT="$POSTGRES_PORT" PGUSER="$POSTGRES_USER" PGPASSWORD="$POSTGRES_PASSWORD"

# Таблицы для проверки восстановления (ARCHITECTURE §16)
CHECK_TABLES=(accounts_user tasks_task documents_document)

# rclone-конфигурация целиком из env: SRC = MinIO проекта, DST = внешнее S3 для копий.
setup_rclone() {
  export RCLONE_CONFIG_SRC_TYPE=s3 RCLONE_CONFIG_SRC_PROVIDER=Minio
  export RCLONE_CONFIG_SRC_ENDPOINT="${S3_ENDPOINT_URL:-http://minio:9000}"
  export RCLONE_CONFIG_SRC_ACCESS_KEY_ID="${S3_ACCESS_KEY:-}" RCLONE_CONFIG_SRC_SECRET_ACCESS_KEY="${S3_SECRET_KEY:-}"
  export RCLONE_CONFIG_SRC_REGION="${S3_REGION:-us-east-1}"
  if [ -n "${BACKUP_S3_BUCKET:-}" ]; then
    export RCLONE_CONFIG_DST_TYPE=s3 RCLONE_CONFIG_DST_PROVIDER="${BACKUP_S3_PROVIDER:-Other}"
    export RCLONE_CONFIG_DST_ENDPOINT="${BACKUP_S3_ENDPOINT:-}"
    export RCLONE_CONFIG_DST_ACCESS_KEY_ID="${BACKUP_S3_ACCESS_KEY:-}" RCLONE_CONFIG_DST_SECRET_ACCESS_KEY="${BACKUP_S3_SECRET_KEY:-}"
    export RCLONE_CONFIG_DST_REGION="${BACKUP_S3_REGION:-}"
    export RCLONE_CONFIG_DST_NO_CHECK_BUCKET=true
    REMOTE_ROOT="DST:${BACKUP_S3_BUCKET}/${BACKUP_S3_PREFIX}"
  else
    REMOTE_ROOT=""
  fi
}

pg_count() { # pg_count <db> <table>
  psql -X -At -d "$1" -c "SELECT count(*) FROM $2" 2>/dev/null
}

# restore_check <dump_file> <expected_files_dir_or_empty>
# Восстанавливает дамп во временную БД, считает строки в ключевых таблицах. Код возврата != 0 при ошибке.
restore_check() {
  local dump="$1" tmpdb="crm_restore_check_$$" rc=0 t n live
  pg_restore --list "$dump" >/dev/null || { log "restore-check: pg_restore --list failed"; return 1; }
  createdb --maintenance-db=postgres "$tmpdb" || return 1
  if ! pg_restore --no-owner --no-privileges --exit-on-error -d "$tmpdb" "$dump" 2>/tmp/restore_check.err; then
    log "restore-check: pg_restore failed: $(tail -5 /tmp/restore_check.err)"; rc=1
  else
    for t in "${CHECK_TABLES[@]}"; do
      n="$(pg_count "$tmpdb" "$t")" || n=""
      live="$(pg_count "$POSTGRES_DB" "$t")" || live="?"
      if [ -z "$n" ]; then log "restore-check: table $t missing in restored DB"; rc=1
      else log "restore-check: $t restored=$n live=$live"; fi
    done
  fi
  dropdb --maintenance-db=postgres --if-exists "$tmpdb" || true
  return $rc
}

age_recipient_args() { # печатает -r <key> для каждого получателя (через запятую в BACKUP_AGE_RECIPIENT)
  local r
  IFS=',' read -ra _rcp <<<"${BACKUP_AGE_RECIPIENT:-}"
  for r in "${_rcp[@]}"; do [ -n "$r" ] && printf '%s\0' -r "$r"; done
}
