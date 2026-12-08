# Задачи backend (ведёт api-dev)

Источник правды — `docs/api-contract.md`; устройство системы — `docs/ARCHITECTURE.md`. Каждый эндпоинт покрывается тестами pytest на успешный сценарий, на права (403/404 по ролям) и на валидацию. Отмечайте `- [x]` только после того, как тесты прошли. Тесты, где важны блокировки, `ON CONFLICT`, триггеры и Redis, идут на реальных PostgreSQL и Redis (сервисы compose), не на SQLite.

## Порядок работ (раунд 1 обсуждения)
1. **B0–B3** — каркас, common, auth, scopes и ранги, задачи и state machine (критерии ТЗ §14: отделы, «руководитель управляет всеми отделами», создать/назначить/закрыть задачу, история).
2. **B4** — документы с матрицей доступа (критерий «сотрудники видят только разрешённые документы», версии, скачивание).
3. **B6** — уведомления, WS, Beat (критерий «дедлайны и уведомления»).
4. **B5** — календарь.
5. **B7** — отчёты и экспорт: сначала метрики и XLSX/CSV, **PDF последним** (тяжёлые системные зависимости), но в MVP он обязателен (ТЗ §14).
6. **B8–B9** — аудит, поиск, сводная матрица доступа.
Блок `inherited` в `GET /documents/{id}/access/` делается последним в B4 (до этого `[]`).

## B0. Каркас
- [x] `backend/` с `config/settings/{base,dev,prod,test}.py` на django-environ. Секретов в коде нет, `python manage.py check --deploy` с prod-настройками проходит без critical-предупреждений.
- [x] `requirements.txt` / `requirements-dev.txt` с зафиксированными версиями (включая `redis` — прямой клиент для GETDEL). `pyproject.toml`: ruff (lint + format), pytest (`DJANGO_SETTINGS_MODULE=config.settings.test`).
- [x] `backend/Dockerfile` (python:3.12-slim, libmagic, библиотеки для WeasyPrint — pango, harfbuzz, шрифт DejaVu; non-root user). Одна сборка образа обслуживает `gunicorn`, `uvicorn`, `celery worker` и `celery beat`.
- [x] `config/celery.py` (`task_acks_late`, `worker_prefetch_multiplier=1`, `visibility_timeout=3600`), `config/asgi.py` (ProtocolTypeRouter: http и websocket с `AllowedHostsOriginValidator(TicketAuthMiddleware(...))`), `config/routing.py` (один путь `/ws/notifications/`).
- [x] Redis: db0 — broker, db1 — cache и тикеты, db2 — channel layer. Всё задаётся через env.
- [x] Настройки прокси: `REST_FRAMEWORK["NUM_PROXIES"]=1`, `SECURE_PROXY_SSL_HEADER`, `CSRF_TRUSTED_ORIGINS` из env (dev: `http://localhost:5173`), `AUTH_COOKIE_SECURE` из env, `ATOMIC_REQUESTS=False`, `CONN_MAX_AGE=60`, `CONN_HEALTH_CHECKS=True`. Функция `client_ip(request)` — одна для throttle и аудита. Тест: throttle по IP различает двух клиентов за прокси.
- [x] drf-spectacular: `/api/schema/`, `/api/docs/` (в prod доступно только `is_staff`).
- [x] `GET /api/v1/health/` проверяет БД и Redis (200 или 503).

## B1. common
- [x] Абстрактные модели `UUIDModel`, `TimeStampedModel`, `SoftDeleteModel` (менеджеры `objects` / `all_objects`, `soft_delete(user)`), тесты.
- [x] `EXCEPTION_HANDLER`: формат `{"error": {code, message, details}}`, коды из контракта §0.2 (включая `stale_data`), **плоские точечные пути** в `details` для вложенных и списочных ошибок (`grants.0.level`, `co_assignee_ids.1`). Тест: 400 (плоский и вложенный), 401, 403, 404, 405, 409, 429, 500 (в prod без трейсбэка).
- [x] Пагинация `page`/`page_size` (25/100); `page` за последней страницей → `200` с пустым `results`. Сортировка `ordering`, поиск `search` через django-filter.
- [x] `IdempotencyKey` (`unique(user, endpoint, key)`) по ARCHITECTURE §14: строка ключа вставляется в той же транзакции, что и действие; сохраняются только 2xx; параллельный дубль ждёт на индексе и получает replay; `lock_timeout` 10 с → `409 request_in_progress`. Тесты: replay с `Idempotent-Replayed: true`; `409 idempotency_conflict`; после `400` тот же ключ с исправленным телом проходит; один ключ на двух эндпоинтах не конфликтует; два параллельных запроса создают один объект.
- [x] Валидатор файлов `common/files.py`: таблица `ALLOWED_TYPES` (расширение → magic-MIME → канонический MIME), без `zip`/`7z`; проверка OOXML/ODF-структуры и лимитов zip; `MAX_IMAGE_PIXELS`; SVG и HTML запрещены; размер и sha256 за один проход. Тесты: exe → pdf даёт 415; docx, который magic видит как `application/zip`, проходит; zip-bomb в docx даёт 415; `PREVIEWABLE_MIME` — одна константа.
- [x] Storage-сервис: `put(key, file)`, `open_stream(key)`, `delete(key)`. Запись в S3 до `atomic`, удаление объекта в `except` (ARCHITECTURE §12). Потоковая отдача: права и аудит до стрима, `connection.close()` перед стримом, чанки 64 КБ, заголовки из §12, `Content-Disposition` по RFC 5987, лимит 3 одновременных скачивания на пользователя (Redis) → 429. Ошибки бинарных эндпоинтов — JSON.
- [x] Throttles: login по IP (5/мин) и по email (10 **неудачных**/час, сброс при успехе), refresh (30/мин), аватар для анонимов (120/мин), user 600/мин.

## B2. organizations / accounts / employees
- [x] Модели Organization (singleton, `get_solo()`), Holiday, Department, Role (`rank`), Permission, User (custom, логин по email, уникальность без учёта регистра), UserDepartmentScope, EmployeeProfile. Порядок миграций — ARCHITECTURE §5.2, проверка на чистой БД.
- [x] Data-миграция: 6 ролей с рангами, 15 разрешений (включая `calendar.org_events`) и матрица по умолчанию (§7.2). Принцип «создать, если нет», настроенная матрица не перезаписывается. Тест «каталог в коде == в БД».
- [x] Команда `seed_demo`: организация, 3 отдела (it, accounting, legal) с назначенными `head`, категории документов из §5.5 (включая `payroll` и судебные материалы как `confidential`), 1 super_admin, 1 director, 1 deputy, 3 начальника, ~12 сотрудников, 1 observer, демо-задачи во всех статусах, документы разной конфиденциальности, события. Гранты CategoryAccess: начальнику бухгалтерии — `manage` на `payroll`, начальнику юристов — `manage` на судебные материалы. Идемпотентна. Пароли из env `SEED_PASSWORD`.
- [x] `accounts/scopes.py`: `managed_department_ids` (единственное определение менеджера отдела — роль + `profile.department`), `visible_department_ids`, `is_department_manager`, `user_has_perm`, `can_act_on_user(actor, target)` (ранги + область). Кэш «контекста доступа» `acl:{gen}:{user_id}` с инвалидацией при смене роли, области, отдела, активности, `Department.head`, матрицы; фолбэк на БД при недоступном Redis. Unit-тесты на каждую роль.
- [x] **Ранги (ARCHITECTURE §7.2).** Тесты матрицы: director не может PATCH email, `reset-password`, `set-active`, аватар у super_admin и у другого director (403); director не может создать пользователя с ролью ≥ `department_head` и не может задать `supervised_department_ids`; `PUT access` назначает только роль строго ниже ранга актора (кроме super_admin); нельзя снять последнего super_admin; head с выданным `users.manage` не трогает сотрудника другого отдела.
- [x] Auth: login (access в JSON, refresh в HttpOnly cookie, `Secure` по env, csrftoken), собственная refresh-view из cookie (CSRF, ротация, blacklist, **grace-окно 20 с** через Redis `refresh_grace:{old_jti}`), logout, me GET/PATCH (`visible_department_ids`, `role_rank`), change-password, ws-ticket (60 с, хранит `user_id`). `must_change_password` → `403 password_change_required` на всём, кроме белого списка ARCHITECTURE §13. Неактивный → `401 account_disabled` только после верного пароля; для несуществующего email — фиктивная проверка хеша. Тесты: истёкший access; повтор старого refresh в пределах 20 с даёт тот же новый refresh; после 20 с — 401; отсутствие CSRF (403); CSRF с Origin `http://localhost:5173` в dev проходит; throttling (429).
- [x] Аудит `auth.login`, `auth.login_failed` (не пишется при 429; пароль не пишется), `auth.logout`, `auth.password_changed`.
- [x] `/organization/` GET (с `allowed_extensions`, `avatar_max_size_mb`, `preview_max_size_mb`, `previewable_mime_types`) / PATCH, `/organization/holidays/` GET и PUT (замена праздников года, аудит `holidays.updated`). При изменении ставится `recalculate_remind_at` (батчами по 500).
- [x] `GET /roles/` (роли + каталог разрешений), `PUT /roles/{code}/permissions/` (у super_admin нельзя убрать `roles.manage`; `INCR acl:gen`; WS `me.changed` всем).
- [x] `/departments/`: список со счётчиками только для видимых отделов, деталь с members, POST, PATCH. Валидация `head_id` (активный, свой отдел, роль `department_head`). 409 при деактивации отдела с сотрудниками. Автоснятие `head` при деактивации, переводе, смене роли — с `warnings: ["department_head_cleared"]`.
- [x] `/users/`: list, **lookup** (без `users.view`, только активные, ≤ 50, требует `search`/`department`/`ids`), POST, GET, PATCH, `set-active` (blacklist токенов, `session.revoked`, `open_tasks_count`, нельзя себя и последнего super_admin), reset-password, `PUT access` (`me.changed`), stats (5.10, включая `trend` и `by_priority_completed`, доступ с `reports.view`), activity, avatar POST (перекодировка в WebP 512×512, EXIF отброшен)/GET (без auth, throttle, nosniff, `?v=`)/DELETE. Чувствительные поля по §7.3. Тесты.

## B3. tasks
- [x] Модели Task (`number` из `task_number_seq` отдельной миграцией, `is_request`, `first_assigned_at`), TaskMember, TaskComment, TaskHistory (`new_status`, `context`, `occurred_at`), TaskAttachment, TaskReminder. Индексы и CHECK из §5.4 (исполнитель и дедлайн обязательны для `assigned`/`in_progress`/`on_review`/`paused`/`done`). Миграции на чистой БД.
- [x] Неизменяемость TaskHistory: триггер PostgreSQL `BEFORE UPDATE OR DELETE` (RunSQL), QuerySet без `update`/`delete`, `save()`/`delete()` бросают исключение. Тест на каждый уровень.
- [x] `Task.objects.visible_to(user)` одним запросом; `overdue_q(now)` и аннотация `deadline_bucket` — одна функция для списка, фильтра, dashboard, календаря и отчётов. Тест-матрица: 6 ролей × (своя / чужого отдела / участник / наблюдатель) → видна или 404.
- [x] `state_machine.py` и `services.transition()` (atomic, `select_for_update`, `expected_status` → 409, `invalid_transition` → 409, нет права → 403). Политика возвращает `allowed_transitions` (`to_status`, `requires_reason`, `accepts_quality_score`). Параметризованный тест на **каждую** пару (действие, роль относительно задачи), включая: **начальник отдела — исполнитель задачи с `requires_review=true` не может `complete` (ТЗ §3.2)**; `complete` при `requires_review=true` недоступен никому; запрет `approve` для исполнителя (кроме director/super_admin).
- [x] Синхронная фиксация просрочки при `submit`/`complete`/`approve` после дедлайна (TaskHistory `overdue` с `occurred_at=deadline` + TaskReminder, без уведомления). Снимок `context` в событии `done`. Тест: сдача через 2 минуты после дедлайна видна в `became_overdue` и `on_time_rate`.
- [x] **Все мутации задачи** через `tasks/services.py` с `select_for_update` на Task; старые значения TaskHistory — внутри блокировки.
- [x] `GET /tasks/` со всеми фильтрами из §6.1 (`scope=my`, `participant=me`, `overdue`, `deadline_bucket`, `is_request`, `completed_after`, `search` по номеру `T-42`), сортировки (`priority` critical → low, `deadline` nulls last, `board`). Счётчики через `Subquery`. Не больше 6 SQL-запросов на страницу.
- [x] `GET /tasks/board/` (колонки, `count` с окном 14 дней для `done`, `done_since`, `limit`, `allowed_transitions` в карточках без N+1).
- [x] `POST /tasks/` по правилам §6.3: обязательный Idempotency-Key, `is_request` вычисляется один раз (director/super_admin без отдела → `false`), поручение и задача без исполнителя в своём отделе (постановщик — наблюдатель, `request_received` по цепочке `department_managers_for_notify`), личная задача, `reviewer ≠ assignee` при `requires_review`, `document_ids`.
- [x] `PATCH /tasks/{id}/`: `expected_updated_at` → `409 stale_data`; обязательный `deadline_change_reason`; исполнитель не меняет `requires_review`/`reviewer_id` (403); TaskHistory по каждому изменённому полю; пересчёт `remind_at`; запрет для терминальных статусов.
- [x] `DELETE` (soft), `assign` (статусы `new`/`assigned`/`in_progress`/`paused`, в `on_review` → 409; статус и `started_at` сохраняются; замена co_assignees; TaskHistory `assigned`; `task_assigned` / `task_unassigned`).
- [x] Комментарии: list, create, delete (soft, плейсхолдер), права observer. Редактирования нет.
- [x] История `GET /history/` в формате контракта §6.13 (с `occurred_at`).
- [x] Вложения: upload (валидация, idempotency, S3 до транзакции), `attachments` в TaskDetail (`can_preview`), download / `inline=true` (415 для непросматриваемых, аудит), delete (soft).
- [x] Наблюдатели add/remove (сам себя — разрешено). Привязка и отвязка документов (`edit` на документ).
- [x] `tasks/events.py`: `task.changed {task_id, department_id, change}` в `dept_<id>` и `user_<id>` текущих участников через `on_commit`; сброс кэша dashboard и `dashboard.invalidate` в `dept_<id>`. Тест: удалённый наблюдатель (без видимости отдела) событие не получает.

## B4. documents
- [x] Модели DocumentCategory, CategoryAccess (CHECK «ровно одно из user/department»), Document (tags ArrayField + GIN, нормализация в нижний регистр), DocumentVersion (unique `(document, version)`, номер под `select_for_update` + повтор при IntegrityError), DocumentAccess, DocumentTaskLink. Цикл `current_version` — в одной транзакции.
- [x] `document_access_level()` и `Document.objects.visible_to()` строго по §7.4, включая условие для владельца (активен и в отделе документа или с грантом на категорию). `my_access` — SQL-аннотация; параметризованный тест, что аннотация совпадает с Python-функцией. **Обязательные тесты:** IT-сотрудник не видит и не скачивает документ из категории `payroll` (список, деталь, download и `inline` → 404, в поиске нет). Сотрудник бухгалтерии не видит `confidential` юридические документы. Super_admin не видит `confidential` без гранта. Director видит всё. Привязка к задаче доступа не даёт. Observer с `view` получает 403 на download. Владелец после перевода в другой отдел теряет `manage`.
- [x] **Правила конфиденциальности (§7.4):** загрузка в confidential-категорию только с CategoryAccess ≥ `edit` или director; согласованность категории и отдела (400); понижение ниже `default_confidentiality` и снятие `confidential` — только director или CategoryAccess `manage` (владелец — 403); гранты на confidential документ — только они же; `document.confidentiality_changed` в аудите. Тест на каждое правило.
- [x] Категории: list (`documents_count` по видимым через Subquery), POST, PATCH, access GET/PUT (сброс кэша прав, `target_user`).
- [x] `GET /documents/` (фильтры, включая `min_access` и `not_linked_to_task`; поиск по title, description и тегам; `archived`). `POST /documents/upload/` (правила категорий, idempotency, `document_uploaded`).
- [x] Деталь (с `versions` и `permissions.can_change_confidentiality`, `can_view_history`), PATCH (`expected_updated_at`; запрет на архивный документ; конфиденциальность здесь не меняется), DELETE (soft), POST версии, download / `inline=true` (≥ download / ≥ view, только `can_preview`, CSP sandbox). Аудит на каждое скачивание и просмотр.
- [x] Access GET/PUT (нельзя выдать уровень выше своего; правила confidential), `POST archive` с `{archived}`. `inherited` — последним.
- [x] Компенсация S3: тест с моком storage — ошибка в транзакции удаляет объект; Beat `cleanup_orphan_files`.

## B5. calendar_events
- [x] Модели CalendarEvent, EventParticipant, EventReminder. `visible_to`.
- [x] `GET /calendar/events/`: объединение событий и дедлайнов задач, обязательные `start`/`end` (не больше 92 дней), фильтры `kinds`, `department`, `user=me`, `overdue`. `can_edit` в каждом элементе. Всё-дневные события — даты `YYYY-MM-DD` с эксклюзивным `end`; тест на `Asia/Bishkek` (нет сдвига на день).
- [x] POST, GET, PATCH, DELETE с правилами `visibility` (`organization` — perm `calendar.org_events`), уведомление `event_invited`.

## B6. notifications, WebSocket и Celery
- [x] Модель Notification (unique `(recipient, dedup_key)`). `notify()` вызывается **внутри бизнес-транзакции**; вставка по одной строке (`ON CONFLICT DO NOTHING RETURNING id` или savepoint), без `bulk_create(ignore_conflicts)`; WS и email через `on_commit` только для реально вставленных. Получатели — только активные, без автора. Email через Celery (`max_retries=3`, экспоненциальная задержка) с учётом `email_notifications`. Тест: повтор с тем же `dedup_key` не шлёт ни WS, ни email.
- [x] `department_managers_for_notify(dept)` — цепочка фолбэков §8.1, тест на каждый шаг.
- [x] REST: list (фильтры `is_read`, `type`; поле `unread_count`), `POST /notifications/read/` (`ids` / `all` / `before`). WS `notification.read` для синхронизации вкладок.
- [x] `NotificationConsumer` (`/ws/notifications/`): группы `user_<id>` и `dept_<id>` по `visible_department_ids`; `unread_count` при подключении; ping/pong; таймаут простоя 90 с (4408); `me.changed` → close 4411; `session.revoked` → close 4409; `database_sync_to_async` + закрытие соединений БД. Тест: заместитель не получает `dashboard.invalidate` чужого отдела.
- [x] `TicketAuthMiddleware`: атомарный GETDEL через `redis-py`, проверка активности пользователя, 4401 при невалидном тикете. `AllowedHostsOriginValidator`. Тест: тикет нельзя использовать повторно; тикет деактивированного пользователя не работает.
- [x] `organizations/working_time.py`: `compute_remind_at(deadline, org)` с учётом выходных, праздников и рабочих часов. Unit-тесты: дедлайн в понедельник 10:00 → напоминание в пятницу; дедлайн после праздника; дедлайн меньше чем через 24 ч → `None`.
- [x] Beat: `send_deadline_reminders`, `mark_overdue` (`occurred_at=deadline`, `context`), `send_event_reminders`, `notifications.cleanup`, `cleanup_idempotency_keys`, `flush_expired_tokens`, `cleanup_orphan_files`, плюс Redis-lock. TaskReminder и Notification — в одной транзакции. **Тест идемпотентности:** два последовательных запуска (и запуск в двух потоках на реальном PostgreSQL) дают ровно одно уведомление. После смены дедлайна уведомление приходит снова.
- [ ] Получатели всех типов уведомлений — по таблице ARCHITECTURE §8.1 (тест на каждый тип, включая неактивного получателя). (реализовано; тестами покрыты не все типы — assigned, unassigned, request_received, deadline_changed, comment, deadline_soon, overdue, review_requested, returned, status_changed, document_uploaded, event_invited, event_reminder частично)

## B7. reports и dashboard
- [x] `reports/metrics.py`: определения из ARCHITECTURE §10 (created, completed без переоткрытых по снимку `context`, засчитывается исполнителю на момент `done`, became_overdue по `occurred_at`, avg_completion_hours от `first_assigned_at`, on_time_rate, completed_weighted, avg_quality, workload / load_points с `coalesce(complexity, 1)`). Тесты на фикстурах с известной историей (ожидаемые числа посчитаны вручную), включая смену исполнителя и переоткрытие.
- [x] `GET /dashboard/` (organization или personal; агрегаты по отделам, кэш по набору `visible_department_ids`; `recent_activity` без общего кэша; формат событий как 6.13). Тест: два заместителя с разными областями не видят чужой кэш.
- [x] `/reports/overview/`, `/reports/departments/`, `/reports/employees/`. Область видимости: head — только свой отдел (403 на чужой `department`).
- [x] Экспорт `xlsx` (openpyxl), `csv` (BOM, `;`), затем `pdf` (WeasyPrint + DejaVu, кириллица). Те же фильтры и `ordering`, что у таблицы. В шапке период, отделы, автор и дата. Аудит `report.exported`. Тест: файл открывается (openpyxl.load_workbook), PDF начинается с `%PDF`; экспорт 100 строк укладывается в 10 с.

## B8. audit и поиск
- [x] Модель AuditLog (`target_user`, `is_confidential`; триггер + QuerySet + `save`/`delete` — тесты), сервис `log()` с маскированием паролей, middleware ip / user-agent (`client_ip`). Все значения `AuditAction` из контракта пишутся (тест-чек-лист).
- [x] `GET /audit/`: фильтры (включая `target_user`, `action=document.*`); срезы без `audit.view` (история документа при `manage`, история прав при `users.manage` с рангами / `roles.manage`); видимость документа проверяется до `audit.view` (404); маскирование confidential (`is_masked`) одним запросом на страницу. 405 на изменение. Django admin только для чтения. Тест: super_admin с `audit.view` не видит название payroll-документа.
- [x] `GET /search/` (группы `{total, items}`; tasks, documents, users с учётом видимости; конфиденциальный документ не находится).

## B9. Качество
- [x] `tests/test_access_matrix.py`: сводная матрица «роль × эндпоинт × чужой объект» для ключевых ресурсов (tasks, documents, users, reports, audit), включая ранги. Это критерий приёмки ТЗ §14.
- [x] Тест на число запросов для списков: tasks, board, documents, users, users/lookup, calendar, notifications, departments, audit.
- [x] `ruff check` и `ruff format --check` чистые. `python manage.py makemigrations --check` не находит изменений.
- [x] Покрытие `apps/` ≥ 80% (`pytest --cov`).
