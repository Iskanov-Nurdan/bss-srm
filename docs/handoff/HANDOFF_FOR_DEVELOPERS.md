# Handoff для разработчиков

## Установка и запуск

```bash
cp .env.example .env              # заполнить, не коммитить
docker compose up -d --build      # http://localhost:8088 (порт NGINX_HTTP_PORT)
docker compose exec backend python manage.py seed_demo   # только dev
docker compose exec backend python manage.py createsuperuser
docker compose --profile ui up -d frontend               # HMR: http://localhost:5173
```

Полные команды и особенности — `CLAUDE.md`.

## Переменные окружения

Эталон — `.env.example`. Группы: Django (`DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `FRONTEND_URL`, `AUTH_COOKIE_SECURE`, `SECURE_SSL_REDIRECT`), БД (`POSTGRES_*`), файлы (`S3_*`, `FILE_MAX_SIZE_MB`), почта (`EMAIL_*`), nginx и TLS (`SERVER_NAME`, `CERTBOT_EMAIL`, `NGINX_*_PORT`), бэкапы (`BACKUP_*`), Vite (`VITE_*`). Значения в документацию не писать.

## Тесты и проверки

```bash
docker compose exec backend pytest                # test-настройки обязательны, см. CLAUDE.md
docker compose exec backend ruff check . && docker compose exec backend ruff format --check .
docker compose exec backend python manage.py makemigrations --check
cd frontend && npm ci && npm run lint && npm run typecheck && npm test && npm run build
```

Не направляйте тесты в Redis dev-стека: фикстуры очищают базу.

## Миграции

`makemigrations <app>`, читаемые имена; data-миграции отдельно от схемных; на проде применяются при старте backend, откат кода миграции не откатывает.

## Структура

`backend/apps/<app>/`, `frontend/src/{app,api,features,components,stores,lib,i18n}`, `deploy/`, `docs/`.

## Соглашения

`CLAUDE.md`, раздел «Соглашения».

## Git

Ветка на задачу `feat/<id>-<кратко>`, Conventional Commits, PR в `main`, без прямых коммитов в `main`, без секретов. Перед PR — rebase и все проверки.

## Code review

Проверять: права и область, транзакции и гонки, миграции и данные, соответствие контракту, тесты отказов, UI на узком экране.

## Деплой

`deploy/deploy.sh --backup` (есть `--dry-run`, `--rollback`) — только по подтверждению владельца. Подробности — `CLAUDE.md`, «Деплой».
