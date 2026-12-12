# Мониторинг (CORE-09)

## 1. Внешний uptime

Монитор (UptimeRobot, Better Stack, cron + curl с другого хоста) опрашивает `GET https://<домен>/api/v1/health/` раз в 1–5 минут.

| Что проверять | Условие тревоги |
|---|---|
| HTTP-код | не `200` (при недоступных БД или Redis приходит `503`) |
| Ключевое слово | в теле нет `"outbox":"ok"` — события застряли или исчерпали повторы |
| Таймаут | ответ дольше 10 с |

Ответ: `{"status","db","redis","outbox","outbox_stuck"}`. Текстов ошибок и имён хостов в нём нет (SEC-10); причину смотреть в логах `docker compose -f docker-compose.prod.yml logs backend`. Монитор должен стоять **вне** сервера, иначе он не заметит падение самого VPS. Для бэкапов отдельно: `BACKUP_PING_URL` (healthchecks.io).

Застрявшее событие не даёт `503` специально: иначе docker healthcheck перезапускал бы backend, хотя причина в воркере или обработчике.

## 2. Трекер ошибок

Sentry-совместимый (Sentry, GlitchTip; своё развёртывание предпочтительно, т.к. данные компании не должны уходить к третьим лицам без решения владельца). Включается переменной `SENTRY_DSN` в `.env`; пусто — выключено. DSN — секрет, в git не хранится.

- Охватывает backend, asgi и worker/beat (Django + Celery).
- ПДн не отправляются: `send_default_pii=False`, тело запроса, cookie, заголовки, query и e-mail/IP пользователя вырезаются в `apps/common/monitoring.py` (`scrub_event`). Исключения из логики приложения содержат только идентификаторы, но тексты исключений сторонних библиотек могут включать фрагменты данных: перед включением на проде проверить первые события.
- `SENTRY_ENVIRONMENT`, `SENTRY_RELEASE` (например, git-коммит), `SENTRY_TRACES_SAMPLE_RATE` (по умолчанию 0, трассировка выключена).
- Проверка: `docker compose -f docker-compose.prod.yml exec backend python manage.py shell -c "import sentry_sdk; sentry_sdk.capture_message('test alert')"` — сообщение должно появиться в трекере (критерий DoD CORE-09 «тестовый алерт получен» проверяется вручную после выдачи DSN).

## 3. Очередь событий (outbox)

Застрявшим считается событие в статусе `dead` (исчерпаны `OUTBOX_MAX_ATTEMPTS`) или `pending` старше `OUTBOX_STUCK_AFTER_SECONDS`. Число отдаёт `/api/v1/health/` (`outbox_stuck`). Разбор: в `OutboxEvent.last_error` — подписчик и тип исключения (без текста); подробности в логах worker. После исправления причины вернуть в очередь: `services.retry_dead()` из `manage.py shell`.
