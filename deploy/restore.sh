#!/bin/bash
# Восстановление из копии. Выполняется внутри контейнера backup.
# Приватный ключ age хранится ВНЕ сервера - его нужно смонтировать на время восстановления:
#   docker compose -f docker-compose.prod.yml run --rm -v "$PWD/age-key.txt:/age-key.txt:ro" backup \
#       /scripts/restore.sh --identity /age-key.txt --backup latest --source local --yes
#
# Опции:
#   --list                     показать доступные копии и выйти
#   --source local|remote      откуда брать (local = /backups, remote = внешнее S3 BACKUP_S3_*); по умолчанию local
#   --kind daily|weekly        по умолчанию daily
#   --backup <TS|latest>       метка копии (20261208T020000Z), по умолчанию latest
#   --identity <file>          приватный ключ age (если копия зашифрована)
#   --target-db <name>         БД для восстановления (по умолчанию POSTGRES_DB, живая - требует --yes)
#   --target-bucket <name>     bucket для файлов (по умолчанию S3_BUCKET, живой - требует --yes)
#   --db-only | --files-only
#   --yes                      подтверждение записи в живые БД/bucket
# Перед восстановлением в живую БД остановите backend/asgi/worker/beat.
set -euo pipefail
# shellcheck source=backup_lib.sh
. "$(dirname "$0")/backup_lib.sh"

SOURCE=local KIND=daily BACKUP=latest IDENTITY="" TARGET_DB="$POSTGRES_DB" TARGET_BUCKET="$S3_BUCKET"
DO_DB=1 DO_FILES=1 YES=0 LIST=0
while [ $# -gt 0 ]; do
  case "$1" in
    --list) LIST=1 ;;
    --source) SOURCE="$2"; shift ;;
    --kind) KIND="$2"; shift ;;
    --backup) BACKUP="$2"; shift ;;
    --identity) IDENTITY="$2"; shift ;;
    --target-db) TARGET_DB="$2"; shift ;;
    --target-bucket) TARGET_BUCKET="$2"; shift ;;
    --db-only) DO_FILES=0 ;;
    --files-only) DO_DB=0 ;;
    --yes) YES=1 ;;
    *) die "unknown option $1" ;;
  esac; shift
done
setup_rclone

list_backups() {
  if [ "$SOURCE" = remote ]; then
    [ -n "$REMOTE_ROOT" ] || die "BACKUP_S3_BUCKET is not set"
    rclone lsf --dirs-only "$REMOTE_ROOT/$KIND" | tr -d / | sort
  else ls -1 "$BACKUP_DIR/$KIND" 2>/dev/null | sort; fi
}
if [ "$LIST" = 1 ]; then list_backups; exit 0; fi

[ "$BACKUP" = latest ] && BACKUP="$(list_backups | tail -n 1)"
[ -n "$BACKUP" ] || die "no backups found ($SOURCE/$KIND)"
log "restoring $SOURCE/$KIND/$BACKUP -> db=$TARGET_DB bucket=$TARGET_BUCKET"

if { [ "$DO_DB" = 1 ] && [ "$TARGET_DB" = "$POSTGRES_DB" ]; } || { [ "$DO_FILES" = 1 ] && [ "$TARGET_BUCKET" = "$S3_BUCKET" ]; }; then
  [ "$YES" = 1 ] || die "target is the LIVE database/bucket - re-run with --yes (and stop backend/asgi/worker/beat first)"
fi

WORK="$BACKUP_DIR/.restore-$$"; mkdir -p "$WORK"; trap 'rm -rf "$WORK"' EXIT
if [ "$SOURCE" = remote ]; then
  rclone copy "$REMOTE_ROOT/$KIND/$BACKUP" "$WORK/src" --quiet
else
  cp -a "$BACKUP_DIR/$KIND/$BACKUP" "$WORK/src"
fi
( cd "$WORK/src" && sha256sum -c SHA256SUMS ) || die "checksum mismatch"

fetch() { # fetch <name> -> путь к расшифрованному файлу
  local n="$1" out="$WORK/$1"
  if [ -f "$WORK/src/$n.age" ]; then
    [ -n "$IDENTITY" ] || die "backup is encrypted: pass --identity <age key file>"
    [ -r "$IDENTITY" ] || die "age identity file not readable: $IDENTITY"
    age -d -i "$IDENTITY" -o "$out" "$WORK/src/$n.age" || die "decryption of $n.age failed (wrong --identity key?)"
  else cp "$WORK/src/$n" "$out"; fi
  echo "$out"
}

if [ "$DO_DB" = 1 ]; then
  DUMP="$(fetch db.dump)" || exit 1
  psql -X -At -d postgres -c "SELECT 1 FROM pg_database WHERE datname='$TARGET_DB'" | grep -q 1 || createdb --maintenance-db=postgres "$TARGET_DB"
  log "pg_restore -> $TARGET_DB"
  # --clean --if-exists: перезаписывает существующие объекты; ошибки не глушим
  pg_restore --clean --if-exists --no-owner --no-privileges --exit-on-error -d "$TARGET_DB" "$DUMP"
  for t in "${CHECK_TABLES[@]}"; do log "  $t: $(pg_count "$TARGET_DB" "$t")"; done
fi

if [ "$DO_FILES" = 1 ]; then
  TAR="$(fetch files.tar)" || exit 1
  mkdir -p "$WORK/x" && tar -C "$WORK/x" -xf "$TAR"
  rclone mkdir "SRC:${TARGET_BUCKET}"
  rclone copy "$WORK/x/files" "SRC:${TARGET_BUCKET}" --transfers 8 --quiet
  log "objects in $TARGET_BUCKET: $(rclone lsf -R --files-only "SRC:${TARGET_BUCKET}" | wc -l)"
fi
log "restore OK"
