# Задачи backend (ведёт api-dev)

Источник правды — `docs/api-contract.md`; устройство системы — `docs/ARCHITECTURE.md`. Каждый эндпоинт покрывается тестами pytest на успешный сценарий, на права (403/404 по ролям) и на валидацию. Отмечайте `- [x]` только после того, как тесты прошли.

## B0. Каркас
- [ ] `backend/` с `config/settings/{base,dev,prod,test}.py` на django-environ. Секретов в коде нет, `python manage.py check --deploy` с prod-настройками проходит без critical-предупреждений.
- [ ] `requirements.txt` / `requirements-dev.txt` с зафиксированными версиями. `pyproject.toml`: ruff (lint + format), pytest (`DJANGO_SETTINGS_MODULE=config.settings.test`).
- [ ] `backend/Dockerfile` (python:3.12-slim, есть libmagic и библиотеки для WeasyPrint — pango, harfbuzz, шрифт DejaVu; non-root user). Одна сборка образа обслуживает команды `gunicorn`, `uvicorn`, `celery worker` и `celery beat`.
- [ ] `config/celery.py`, `config/asgi.py` (ProtocolTypeRouter: http и websocket с `TicketAuthMiddleware`), `config/routing.py`.
- [ ] Redis: db0 — broker, db1 — cache, db2 — channel layer. Всё задаётся через env.
- [ ] drf-spectacular: `/api/schema/`, `/api/docs/` (в prod доступно только `is_staff`).
- [ ] `GET /api/v1/health/` проверяет БД и Redis (200 или 503).

## B1. common
- [ ] Абстрактные модели `UUIDModel`, `TimeStampedModel`, `SoftDeleteModel` (менеджеры `objects` / `all_objects`, `soft_delete(user)`), тесты.
- [ ] `EXCEPTION_HANDLER` приводит все ошибки к единому формату `{"error": {code, message, details}}`, коды из контракта §0.2. Тест: 400, 401, 403, 404, 405, 429 и 500 (в prod без трейсбэка).
- [ ] Пагинация `page`/`page_size` (25/100). Сортировка `ordering`, поиск `search` через django-filter.
- [ ] `IdempotencyKey` и миксин/декоратор: replay с заголовком `Idempotent-Replayed: true`, `409 idempotency_conflict`, `409 request_in_progress`, для multipart hash считается по полям и sha256 файла. Тесты.
- [ ] Валидатор файлов: размер (`FILE_MAX_SIZE_MB`), белый список расширений, MIME по содержимому (python-magic) совпадает с расширением, `Pillow.verify()` для изображений, SVG и HTML запрещены. Тесты: подмена расширения (exe → pdf) даёт 415.
- [ ] Storage-сервис: `put(key, file)`, `open_stream(key)`, `delete(key)` на S3Boto3Storage. Потоковая отдача `StreamingHttpResponse` с заголовками из ARCHITECTURE §12, `Content-Disposition` по RFC 5987 (кириллица в имени файла).
- [ ] Throttles: login по IP и по email, refresh, user 600/мин.

## B2. organizations / accounts / employees
- [ ] Модели Organization, Holiday, Department, Role, Permission, User (custom, логин по email, уникальность без учёта регистра), UserDepartmentScope, EmployeeProfile. Индексы и ограничения — из ARCHITECTURE §5.
- [ ] Data-миграция создаёт 6 ролей, 14 разрешений и матрицу по умолчанию (§7.2).
- [ ] Команда `seed_demo`: организация, 3 отдела (it, accounting, legal), категории документов из §5.5 (включая `payroll` и судебные материалы как `confidential`), 1 super_admin, 1 director, 1 deputy, 3 начальника, ~12 сотрудников, 1 observer, демо-задачи во всех статусах, документы разной конфиденциальности, события. Гранты CategoryAccess: начальнику бухгалтерии — `manage` на `payroll`, начальнику юристов — `manage` на судебные материалы. Команда идемпотентна (повторный запуск не плодит дубликаты). Пароли берутся из env `SEED_PASSWORD`.
- [ ] `accounts/scopes.py`: `managed_department_ids`, `visible_department_ids`, `user_has_perm` (кэш в Redis, инвалидация при смене роли или матрицы). Unit-тесты на каждую роль.
- [ ] Auth: login (access в JSON, refresh в HttpOnly cookie, csrftoken), refresh (CSRF, ротация, blacklist), logout, me GET/PATCH, change-password, ws-ticket. `must_change_password` → `403 password_change_required` на всём, кроме `/auth/*`. Неактивный пользователь → `401 account_disabled`. Тесты: истёкший access, повторное использование старого refresh после ротации (401), отсутствие CSRF (403), throttling (429).
- [ ] Аудит `auth.login`, `auth.login_failed`, `auth.logout`, `auth.password_changed`.
- [ ] `/organization/` GET/PATCH, `/organization/holidays/` GET/POST/DELETE. При изменении настроек или праздников ставится Celery-задача `recalculate_remind_at`.
- [ ] `/roles/`, `/permissions/`, `PUT /roles/{code}/permissions/` (защита: у super_admin нельзя убрать `roles.manage`).
- [ ] `/departments/` (список со счётчиками только для видимых отделов, деталь с members, POST, PATCH; 409 при деактивации отдела с сотрудниками).
- [ ] `/users/` — CRUD, фильтры и поиск из контракта, deactivate (blacklist токенов, `session.revoked` в WS, `open_tasks_count`), activate, reset-password, `PUT access` (запрет снять последнего super_admin), access-history, stats, activity, avatar POST/GET/DELETE (ресайз до 512×512). Чувствительные поля (`phone`, `hire_date`) скрыты по правилам §7.3. Тесты.

## B3. tasks
- [ ] Модели Task (sequence для `number`), TaskMember, TaskComment, TaskHistory (append-only), TaskAttachment, TaskReminder. Индексы и CHECK-ограничения из §5.4. Миграции применяются на чистой БД.
- [ ] `Task.objects.visible_to(user)` одним запросом. Тест-матрица: 6 ролей × (своя / чужого отдела / участник / наблюдатель) → видна или 404.
- [ ] `state_machine.py`: таблица переходов §6.2 и `services.transition()` (atomic, `select_for_update`, `expected_status` → 409, `invalid_transition` → 409, нет права → 403). Параметризованный тест на **каждую** пару (действие, роль относительно задачи), включая запрет `approve` для исполнителя и `complete` при `requires_review=true`.
- [ ] `allowed_actions` и `permissions` в TaskDetail вычисляются той же функцией политики.
- [ ] `GET /tasks/` со всеми фильтрами из §6.1 (`scope=my`, `participant=me`, `overdue`, `is_request`, `search` по номеру `T-42`), сортировка priority в порядке critical → low. Не больше 6 SQL-запросов на страницу (`django_assert_max_num_queries`).
- [ ] `GET /tasks/board/` (колонки, `count`, `limit`, `done` за последние 14 дней).
- [ ] `POST /tasks/` по правилам §6.3: обязательный Idempotency-Key, межотдельное поручение (`request_received` начальнику, постановщик — наблюдатель), личная задача сотрудника, `document_ids`.
- [ ] `PATCH /tasks/{id}/`: обязательный `deadline_change_reason`, TaskHistory по каждому изменённому полю, пересчёт `remind_at`, запрет для терминальных статусов.
- [ ] `DELETE` (soft), `assign` (замена co_assignees, TaskHistory `assigned`, уведомления `task_assigned` / `task_unassigned`).
- [ ] Комментарии CRUD (soft delete, в списке плейсхолдер), права observer.
- [ ] История `GET /history/` в формате old/new из контракта §6.13.
- [ ] Вложения: upload (валидация, idempotency), list, download/inline (аудит), delete (soft).
- [ ] Наблюдатели add/remove (сам себя — разрешено). Привязка и отвязка документов (`edit` на документ).
- [ ] Отправка WS-событий в `task_<id>` и `user_<id>` (`task.changed`) через `on_commit`. Сброс кэша dashboard и `dashboard.invalidate`.
- [ ] `TaskConsumer` (`/ws/tasks/<id>/`): проверка видимости (4404), ping/pong, таймаут 30 с (4408).

## B4. documents
- [ ] Модели DocumentCategory, CategoryAccess (CHECK «ровно одно из user/department»), Document (tags ArrayField + GIN), DocumentVersion (unique `(document, version)`), DocumentAccess, DocumentTaskLink.
- [ ] `document_access_level()` и `Document.objects.visible_to()` строго по §7.4. **Обязательные тесты:** IT-сотрудник не видит и не скачивает документ из категории `payroll` (список, деталь, download и preview → 404, в поиске документа нет). Сотрудник бухгалтерии не видит `confidential` юридические документы. Super_admin не видит `confidential` без гранта. Director видит всё. Привязка к задаче доступа не даёт. Observer с `view` получает 403 на download.
- [ ] Категории: list (`documents_count` по видимым), POST, PATCH, access GET/PUT.
- [ ] `GET /documents/` (фильтры, поиск по title, description и тегам, `archived`). `POST /documents/upload/` (правила `confidential`, idempotency, `document_uploaded`).
- [ ] Деталь, PATCH (запрет на архивный документ), DELETE (soft), версии list/create, download (≥ download), preview (≥ view, только pdf и изображения, CSP sandbox). Аудит на каждое скачивание и просмотр.
- [ ] Access GET/PUT (`inherited` для UI, нельзя выдать уровень выше своего), archive и unarchive, history (из AuditLog).
- [ ] Компенсация: если транзакция БД упала после записи в S3, объект удаляется (тест с моком storage).

## B5. calendar_events
- [ ] Модели CalendarEvent, EventParticipant, EventReminder. `visible_to`.
- [ ] `GET /calendar/events/`: объединение событий и дедлайнов задач, обязательные `start`/`end` (не больше 92 дней), фильтры `kinds`, `department`, `user=me`, `overdue`.
- [ ] POST, GET, PATCH, DELETE с правилами `visibility`, уведомление `event_invited`.

## B6. notifications и Celery
- [ ] Модель Notification (unique `(recipient, dedup_key)`). `notify()` через `on_commit`, WS `notification.created`, email через Celery-задачу с ретраями (3, экспоненциальная задержка) с учётом `email_notifications`.
- [ ] REST: list (фильтры `is_read`, `type`), unread-count, read, read-all (`before`). WS `notification.read` для синхронизации вкладок.
- [ ] `NotificationConsumer` (`/ws/notifications/`): `unread_count` при подключении, ping/pong, `session.revoked` → close 4409.
- [ ] `TicketAuthMiddleware`: GETDEL тикета в Redis, 4401 при невалидном тикете. Тест: тикет нельзя использовать повторно.
- [ ] `organizations/working_time.py`: `compute_remind_at(deadline, org)` с учётом выходных, праздников и рабочих часов. Unit-тесты: дедлайн в понедельник 10:00 → напоминание в пятницу; дедлайн после праздника; дедлайн меньше чем через 24 ч → `None`.
- [ ] Beat: `send_deadline_reminders`, `mark_overdue`, `send_event_reminders`, `notifications.cleanup`, `cleanup_idempotency_keys`, плюс Redis-lock. **Тест идемпотентности:** два последовательных запуска (и запуск в двух потоках) дают ровно одно уведомление. После смены дедлайна уведомление приходит снова.
- [ ] Получатели всех типов уведомлений — по таблице ARCHITECTURE §8.1 (тест на каждый тип).

## B7. reports и dashboard
- [ ] Сервис метрик по TaskHistory (определения из §10): created, completed (без переоткрытых), became_overdue, avg_completion_hours, on_time_rate, completed_weighted, avg_quality, workload / load_points. Тесты на фикстурах с известной историей (ожидаемые числа посчитаны вручную).
- [ ] `GET /dashboard/` (organization или personal, кэш 60 с, инвалидация), `recent_activity` с учётом видимости.
- [ ] `/reports/overview/`, `/reports/departments/`, `/reports/employees/`, `/reports/employees/{id}/`. Область видимости: head — только свой отдел (403 на чужой `department`).
- [ ] Экспорт `xlsx` (openpyxl), `csv` (BOM, `;`), `pdf` (WeasyPrint + DejaVu, кириллица отображается). В шапке период, отделы, автор и дата. Аудит `report.exported`. Тест: файл открывается (openpyxl.load_workbook), PDF начинается с `%PDF`.
- [ ] `ReportsDashboardConsumer` (`/ws/dashboard/`, 4403 без `dashboard.org`).

## B8. audit и поиск
- [ ] Модель AuditLog (append-only: тест, что update и delete бросают исключение), сервис `log()`, middleware ip / user-agent. Все действия из ARCHITECTURE §11 пишутся (тест-чек-лист).
- [ ] `GET /audit/` (фильтры, `action=document.*`), 405 на изменение. Django admin только для чтения.
- [ ] `GET /search/` (tasks, documents, users с учётом видимости; конфиденциальный документ не находится).

## B9. Качество
- [ ] `tests/test_access_matrix.py`: сводная матрица «роль × эндпоинт × чужой объект» для ключевых ресурсов (tasks, documents, users, reports, audit). Это критерий приёмки ТЗ §14.
- [ ] Все списки проверены на N+1 (`django_assert_max_num_queries`).
- [ ] `ruff check` и `ruff format --check` чистые. `python manage.py makemigrations --check` не находит изменений.
- [ ] Покрытие `apps/` ≥ 80% (`pytest --cov`).
