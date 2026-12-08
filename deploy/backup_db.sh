#!/bin/bash
# Резервная копия: pg_dump -Fc + выгрузка bucket MinIO -> шифрование age -> внешнее S3 (rclone) + ротация.
# Запускается внутри контейнера backup (cron 02:00) или вручную:
#   docker compose -f docker-compose.prod.yml exec backup /scripts/backup_db.sh
#   docker compose -f docker-compose.prod.yml exec backup /scripts/backup_db.sh --verify-only   # restore-check, без сохранения
# Параметры (env): POSTGRES_*, S3_*, BACKUP_ENCRYPT, BACKUP_AGE_RECIPIENT, BACKUP_S3_*, BACKUP_KEEP_DAILY/WEEKLY, BACKUP_PING_URL.
set -euo pipefail
# shellcheck source=backup_lib.sh
. "$(dirname "$0")/backup_lib.sh"

MODE="full"
[ "${1:-}" = "--verify-only" ] && MODE="verify"

setup_rclone
TS="$(date -u +%Y%m%dT%H%M%SZ)"
WORK="$BACKUP_DIR/.tmp-$TS"
mkdir -p "$WORK" "$BACKUP_DIR/daily" "$BACKUP_DIR/weekly"
trap 'rm -rf "$WORK"' EXIT

RCP_ARGS=()
if [ "$MODE" = "full" ]; then
  if [ "$BACKUP_ENCRYPT" = "true" ]; then
    [ -n "${BACKUP_AGE_RECIPIENT:-}" ] || die "BACKUP_AGE_RECIPIENT is empty (set age public key, or BACKUP_ENCRYPT=false for local tests only)"
    while IFS= read -r -d '' a; do RCP_ARGS+=("$a"); done < <(age_recipient_args)
  else
    log "WARNING: BACKUP_ENCRYPT=false - backup will be stored UNENCRYPTED"
  fi
fi

# 1. База
log "pg_dump $POSTGRES_DB"
pg_dump -Fc --no-owner -d "$POSTGRES_DB" -f "$WORK/db.dump"
log "db.dump: $(du -h "$WORK/db.dump" | cut -f1)"

# 2. Проверка восстановления (на открытом дампе, до шифрования: приватного ключа на сервере нет)
restore_check "$WORK/db.dump" || die "restore-check of fresh dump FAILED"

# 3. Файлы MinIO
log "mirror MinIO bucket $S3_BUCKET"
mkdir -p "$WORK/files"
rclone copy "SRC:${S3_BUCKET}" "$WORK/files" --transfers 8 --quiet
OBJ_SRC="$(rclone lsf -R --files-only "SRC:${S3_BUCKET}" | wc -l)"
OBJ_LOCAL="$(find "$WORK/files" -type f | wc -l)"
log "objects: bucket=$OBJ_SRC mirrored=$OBJ_LOCAL"
[ "$OBJ_SRC" = "$OBJ_LOCAL" ] || die "object count mismatch between bucket and mirror"
tar -C "$WORK" -cf "$WORK/files.tar" files
[ "$(tar -tf "$WORK/files.tar" | grep -vc '/$' || true)" = "$OBJ_SRC" ] || die "files.tar object count mismatch"
rm -rf "$WORK/files"

if [ "$MODE" = "verify" ]; then
  log "verify-only: OK (db restored to temp DB, $OBJ_SRC objects archived)"; exit 0
fi

# 4. Шифрование
DEST="$BACKUP_DIR/daily/$TS"
mkdir -p "$DEST"
for f in db.dump files.tar; do
  if [ "$BACKUP_ENCRYPT" = "true" ]; then
    age "${RCP_ARGS[@]}" -o "$DEST/$f.age" "$WORK/$f"
  else
    mv "$WORK/$f" "$DEST/$f"
  fi
done
( cd "$DEST" && sha256sum -- * > SHA256SUMS
  { echo "timestamp=$TS"; echo "db=$POSTGRES_DB"; echo "objects=$OBJ_SRC"; echo "encrypted=$BACKUP_ENCRYPT"; } > MANIFEST )
log "backup stored: $DEST ($(du -sh "$DEST" | cut -f1))"

# 5. Недельная копия (воскресенье)
KINDS=(daily)
if [ "$(date -u +%u)" = "7" ]; then
  mkdir -p "$BACKUP_DIR/weekly/$TS" && cp -a "$DEST/." "$BACKUP_DIR/weekly/$TS/"
  KINDS+=(weekly)
fi

# 6. Выгрузка во внешнее S3
if [ -n "$REMOTE_ROOT" ]; then
  for k in "${KINDS[@]}"; do
    log "upload -> $REMOTE_ROOT/$k/$TS"
    rclone copy "$BACKUP_DIR/$k/$TS" "$REMOTE_ROOT/$k/$TS" --quiet
    rclone check "$BACKUP_DIR/$k/$TS" "$REMOTE_ROOT/$k/$TS" --size-only --quiet || die "upload verification failed ($k)"
  done
else
  log "WARNING: BACKUP_S3_BUCKET is empty - backup is NOT copied off-server"
fi

# 7. Ротация (локально и во внешнем S3)
rotate_local() { # kind keep
  local d; for d in $(ls -1 "$BACKUP_DIR/$1" | sort -r | tail -n +"$(($2 + 1))"); do
    log "rotate local: $1/$d"; rm -rf "${BACKUP_DIR:?}/$1/$d"; done
}
rotate_remote() {
  local d; for d in $(rclone lsf --dirs-only "$REMOTE_ROOT/$1" 2>/dev/null | tr -d / | sort -r | tail -n +"$(($2 + 1))"); do
    log "rotate remote: $1/$d"; rclone purge "$REMOTE_ROOT/$1/$d" --quiet; done
}
rotate_local daily "$BACKUP_KEEP_DAILY"; rotate_local weekly "$BACKUP_KEEP_WEEKLY"
if [ -n "$REMOTE_ROOT" ]; then rotate_remote daily "$BACKUP_KEEP_DAILY"; rotate_remote weekly "$BACKUP_KEEP_WEEKLY"; fi

[ -n "${BACKUP_PING_URL:-}" ] && curl -fsS -m 10 "$BACKUP_PING_URL" >/dev/null || true
log "backup OK: $TS"
