# Официальные образы minio/minio (Docker Hub) и quay.io/minio/minio недоступны (проверено 2026-12-08),
# поэтому берём актуальный бинарник из образа Chainguard и кладём его в alpine:
# нужны sh/curl для healthcheck. Для воспроизводимости можно закрепить MINIO_IMAGE по digest.
ARG MINIO_IMAGE=cgr.dev/chainguard/minio:latest
FROM ${MINIO_IMAGE} AS src

FROM alpine:3.21
RUN apk add --no-cache curl ca-certificates \
    && addgroup -g 1000 minio && adduser -D -u 1000 -G minio minio \
    && mkdir -p /data && chown minio:minio /data
COPY --from=src /usr/bin/minio /usr/bin/minio
USER minio
EXPOSE 9000 9001
ENTRYPOINT ["/usr/bin/minio"]
CMD ["server", "/data", "--console-address", ":9001"]
