FROM alpine:3.21
RUN apk add --no-cache bash postgresql16-client age rclone tar coreutils tzdata curl ca-certificates
COPY deploy/backup/entrypoint.sh /usr/local/bin/backup-entrypoint
COPY deploy/backup_lib.sh deploy/backup_db.sh deploy/restore.sh /scripts/
RUN chmod +x /usr/local/bin/backup-entrypoint /scripts/*.sh && mkdir -p /backups
ENTRYPOINT ["/usr/local/bin/backup-entrypoint"]
