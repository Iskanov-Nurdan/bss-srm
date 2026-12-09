# Задачи infra (ведёт deployer)

Окружение разработки: Windows 11 + Docker Desktop. Прод: один VPS с Docker Compose. Устройство — ARCHITECTURE §16.

## I1. Dev-окружение
- [ ] `docker-compose.yml`: `db` (postgres:16, volume, healthcheck `pg_isready`), `redis` (redis:7, healthcheck), `minio` (volume, console :9001) + `minio-init` (`mc mb --ignore-existing local/crm-files`, bucket приватный), `mailpit` (:8025), `backend` (runserver :8000), `asgi` (uvicorn --reload :8001), `worker`, `beat`, `frontend` (vite :5173). Зависимости через `depends_on: condition: service_healthy`.
- [ ] `.env.example` со всеми переменными (без секретов): `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` (dev: `http://localhost:5173`), `AUTH_COOKIE_SECURE` (dev: `false`, prod: `true`), `TRUSTED_PROXY_SUBNET`, `DATABASE_URL`, `REDIS_URL`, `CELERY_BROKER_URL`, `CHANNEL_REDIS_URL`, `AWS_S3_ENDPOINT_URL`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_STORAGE_BUCKET_NAME`, `FILE_MAX_SIZE_MB`, `EMAIL_*`, `DEFAULT_FROM_EMAIL`, `JWT_ACCESS_MINUTES`, `JWT_REFRESH_DAYS`, `ORG_TIMEZONE`, `SEED_PASSWORD`, `VITE_API_URL`, `VITE_PROXY_TARGET`, `BACKUP_*`. Проверить, что `.env` в `.gitignore`.
- [ ] Dev-compose: `AUTH_COOKIE_SECURE=false`, `CSRF_TRUSTED_ORIGINS=http://localhost:5173`; `asgi` — uvicorn с `--ws-ping-interval 20 --ws-ping-timeout 30`.
- [ ] `docker compose up -d --build` на чистой машине поднимает все сервисы healthy. `docker compose exec backend python manage.py migrate && ... seed_demo` работают. Фронт на http://localhost:5173 логинится демо-пользователем, WS подключается.

## I2. Прод
- [ ] `docker-compose.prod.yml`: `nginx` (наружу только 80/443), `backend` (gunicorn gthread `-w 4 --threads 8 --timeout 120 --forwarded-allow-ips=$TRUSTED_PROXY_SUBNET`; при старте `migrate` + `collectstatic`), `asgi` (uvicorn, 2 воркера, `--proxy-headers --forwarded-allow-ips=$TRUSTED_PROXY_SUBNET --ws-ping-interval 20 --ws-ping-timeout 30`), `worker` (concurrency 4), `beat` (ровно 1 реплика, `--schedule` в volume), `db` (`max_connections=100`), `redis` (appendonly yes), `minio` (без проброса портов), `backup`. Docker-сеть с фиксированной подсетью (= `TRUSTED_PROXY_SUBNET`). Везде `restart: unless-stopped`, healthcheck и лимиты памяти.
- [ ] `deploy/nginx/nginx.conf`: SPA-fallback для фронта; `/api/`, `/admin/`, `/static/` → backend; `/ws/` → asgi (`Upgrade`/`Connection`, `proxy_read_timeout 3600`); `proxy_set_header X-Forwarded-For $remote_addr` (**перезапись**, не `$proxy_add_x_forwarded_for`) и `X-Forwarded-Proto $scheme`; gzip; кэш статики с хэшами (1 год, immutable); `client_max_body_size` = `FILE_MAX_SIZE_MB + 5m`; `proxy_buffering off` для `/api/v1/documents/*/download/` и `/api/v1/tasks/*/attachments/*/download/`; `proxy_read_timeout 60s` для `/api/v1/reports/`; `limit_req` на `/api/v1/auth/login/` (10r/m, burst 5, `limit_req_status 429`); заголовки безопасности (HSTS, CSP `default-src 'self'; connect-src 'self' wss:; img-src 'self' blob: data:; frame-src 'self' blob:; object-src 'none'; frame-ancestors 'none'`, `X-Frame-Options DENY`, `Referrer-Policy`, `Permissions-Policy`); access-лог без query string для `/ws/` (тикет не попадает в лог).
- [ ] **JSON-ошибки nginx** (контракт §0.2): `error_page 413` → `{"error":{"code":"file_too_large","message":"Файл больше допустимого размера","details":{}}}`; `error_page 502 503 504` → `service_unavailable`; `error_page 429` → `throttled`. Все с `Content-Type: application/json` (`default_type` в named location). Проверка: `curl` с телом больше лимита получает JSON 413; при остановленном backend `/api/v1/health/` отдаёт JSON 502.
- [ ] HTTPS: certbot (webroot) + cron на продление, редирект 80 → 443. Заготовка для первого выпуска сертификата.
- [ ] `deploy/deploy.sh` (читает `.env.deploy`, ssh, `git pull`, `docker compose -f docker-compose.prod.yml up -d --build`, проверка `/api/v1/health/`, при ошибке выводит логи). Реальный деплой — только после явного подтверждения пользователя.
- [ ] Локальная проверка: `docker compose -f docker-compose.prod.yml config`, сборка, подъём, `curl` к `/`, `/api/v1/health/` и WS-handshake, затем `down`.

## I3. Резервное копирование (ТЗ §12, критерий приёмки §14)
- [ ] Контейнер `backup` (cron): ежедневно в 02:00 — `pg_dump -Fc` и `mc mirror` bucket'а → шифрование `age` → выгрузка через `rclone` во внешнее S3. Ротация: 14 ежедневных и 8 еженедельных копий.
- [ ] `deploy/backup/restore.sh` — восстановление БД и файлов из выбранной копии (в отдельный compose-проект или на чистый сервер).
- [ ] Еженедельный `restore-check`: восстановление во временную БД, проверка количества строк в `accounts_user`, `tasks_task`, `documents_document` и выборочно наличия объектов в MinIO, результат в лог. Код возврата ≠ 0 при ошибке.
- [x] Восстановление из копии реально проверено локально (2026-12-09, PASS), процедура описана в `CLAUDE.md` (раздел «Деплой»).

## I4. Нагрузка и мониторинг
- [ ] `loadtest/locustfile.py`: 50 пользователей, сценарии «логин → dashboard → список задач с фильтрами → деталь → комментарий → список документов → скачивание». Критерий: p95 < 500 мс для обычных запросов, 0% ошибок. Результат записывается в `docs/TEST_REPORT.md` (ведёт tester).
- [ ] Логи контейнеров с ротацией (`json-file`, `max-size 10m`, `max-file 5`). Healthcheck-скрипт или uptime-проверка `/api/v1/health/` (описать в CLAUDE.md).

## I5. Документация
- [ ] Раздел «Деплой» в `CLAUDE.md`: первичная установка на VPS, переменные, сертификаты, обновление, бэкапы и восстановление, откат.

## Исправление BUG-1 (docs/TEST_REPORT.md)
- [x] `createdb -d postgres` / `dropdb -d postgres` заменены на `--maintenance-db=postgres` (`deploy/backup_lib.sh:51`, `:62`, `deploy/restore.sh:76`). Других вхождений в `deploy/` нет (`psql -d postgres` корректен).
- [x] `restore.sh`: ошибка расшифровки (`age -d`) и нечитаемый ключ теперь дают немедленный `die` с понятным сообщением; `fetch` вызывается с `|| exit 1`.
- [x] Реальная проверка backup -> restore-check -> restore во временную БД/bucket на локальном стеке выполнена 2026-12-09 (с подтверждения заказчика): шифрование age, restore-check 19/29/10 = живой БД, 12 объектов MinIO, отказы при неверном/отсутствующем ключе и при записи в живую БД без --yes. RESULT: PASS.
