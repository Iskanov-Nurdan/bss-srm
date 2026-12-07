Профиль: full

# Архитектура — Corporate Management CRM (MVP)

Документ — источник правды по устройству системы. API описан отдельно в `docs/api-contract.md` (он главнее этого файла во всём, что касается формата запросов и ответов). Требования — `docs/TZ.md`.

## 1. Цели и границы MVP

**Цель:** одна внутренняя веб-платформа для одной организации (около 50 сотрудников, 3 отдела: IT, Бухгалтерия, Юристы). В ней распределяют задачи и контролируют их выполнение, хранят документы с разграничением доступа, ведут календарь и дедлайны, рассылают уведомления, строят отчёты и ведут журнал действий.

**Принцип:** директор видит всю организацию, начальник отдела управляет своим отделом, сотрудник работает со своими задачами и с документами, к которым у него есть доступ. Все права проверяются на backend, в том числе на уровне объекта.

### В MVP (раздел 15 ТЗ)
| Функция | Где |
|---|---|
| Авторизация, роли, RBAC, объектные права | `accounts`, во всех apps — `permissions.py` |
| Отделы и сотрудники | `organizations`, `employees`, `accounts` |
| Задачи: создание, распределение, state machine, соисполнители, наблюдатели, вложения | `tasks` |
| Kanban, список, «Мои задачи», задачи отдела, задачи в календаре | `tasks` + фронт |
| Комментарии и история изменений | `tasks` |
| Документы: загрузка, версии, доступ, архив, предпросмотр PDF и изображений, привязка к задаче | `documents` |
| Календарь: встречи, мероприятия, дедлайны задач, напоминания | `calendar_events` |
| Уведомления: внутренние, WebSocket, email | `notifications` |
| Базовая отчётность и экспорт XLSX/PDF/CSV, Dashboard | `reports` |
| Аудит, история изменения прав | `audit` |
| Внутренние поручения между отделами (§16.1 ТЗ) | `tasks` — это обычная задача в чужой отдел без исполнителя, см. §6.3 |
| Загрузка сотрудников (§16.2 ТЗ) | `reports` (dashboard workload) |

### Вне MVP (делаем позже, в MVP не реализуем)
- **Проекты и этапы** (app `projects`, страница `/projects`). В MVP app не создаётся, пункт меню скрыт. Позже добавим nullable `Task.project` без ломки схемы.
- Продвинутая аналитика, электронная подпись, интеграция с 1С, мобильное приложение.
- **Согласование документов** (§16.3 ТЗ) — workflow «отправить на согласование, принять или вернуть».
- Кыргызская локализация. В MVP всё по-русски, но строки UI вынесены в словарь (`src/i18n/ru.ts`), чтобы потом добавить `ky`.
- Повторяющиеся события календаря, @упоминания в комментариях, полнотекстовый поиск по содержимому файлов, антивирусная проверка (ClamAV), самостоятельный сброс пароля по email, настраиваемые пользователем каналы уведомлений (в MVP только флаг «получать email»), SSO.
- UI-редактор матрицы «роль → разрешения» вне Django admin: в MVP есть API, страница настроек показывает матрицу только для чтения (см. `docs/tasks/frontend.md`).

## 2. Стек

| Слой | Технологии |
|---|---|
| Backend | Python 3.12, Django 5.2 LTS, DRF, djangorestframework-simplejwt (с blacklist), drf-spectacular, django-filter, django-environ, django-storages[s3] (boto3), Channels 4 + channels-redis, Celery 5 + Redis, python-magic, openpyxl, WeasyPrint, Pillow |
| ASGI/WSGI | gunicorn (gthread) отдаёт HTTP API, uvicorn отдаёт ASGI (только `/ws/`) — это один и тот же образ backend |
| БД | PostgreSQL 16 |
| Кэш, брокер, channel layer | Redis 7 (db 0 — Celery broker, db 1 — cache и WS-тикеты, db 2 — channel layer) |
| Файлы | MinIO (S3 API), приватный bucket `crm-files`; наружу MinIO не открыт |
| Frontend | React 18 + TypeScript + Vite, Tailwind CSS 4, shadcn/ui, React Router 6, TanStack Query 5, Zustand, axios, React Hook Form + Zod, Recharts, FullCalendar 6, date-fns + date-fns-tz, sonner (тосты) |
| Тулчейн фронта | Node.js 22 LTS. Node 20 вышел из поддержки в апреле 2026, поэтому образ `node:22-alpine` |
| Почта | SMTP (django email backend). В dev — Mailpit |
| Инфраструктура | Docker Compose, Nginx (reverse proxy, HTTPS, раздача сборки фронта) |
| Тесты | pytest + pytest-django + factory_boy; Vitest + React Testing Library; Locust для нагрузки |
| Линт | ruff (lint + format); ESLint + Prettier, `tsc --noEmit` |

## 3. Структура репозитория

```
backend/
  config/            settings/{base,dev,prod,test}.py, urls.py, asgi.py, wsgi.py, celery.py, routing.py
  apps/
    common/          базовые модели (UUID, timestamps, soft delete), пагинация, обработчик ошибок,
                     idempotency, storage-утилиты, валидация файлов, throttles
    accounts/        User, Role, Permission, область видимости (supervised departments), auth/JWT, WS-тикеты,
                     scopes.py — центральные функции видимости
    organizations/   Organization, Department, Holiday, рабочий календарь (working_time.py)
    employees/       EmployeeProfile, аватары, статистика сотрудника
    tasks/           Task, TaskMember, TaskComment, TaskHistory, TaskAttachment, TaskReminder,
                     state_machine.py, services.py (все мутации задачи), events.py (WS-подсказки task.changed)
    documents/       DocumentCategory, CategoryAccess, Document, DocumentVersion, DocumentAccess, DocumentTaskLink
    calendar_events/ CalendarEvent, EventParticipant, EventReminder
    notifications/   Notification, dispatch (in-app + WS + email), consumers.py — единственный WS-consumer (§9)
    reports/         без моделей: dashboard, отчёты, экспорт
    audit/           AuditLog, сервис записи, middleware контекста запроса
  templates/reports/ HTML-шаблоны для PDF
  tests/             общие фикстуры; тесты лежат в apps/<app>/tests/
  requirements.txt, requirements-dev.txt, Dockerfile, manage.py, pyproject.toml (ruff, pytest)
frontend/
  src/
    app/             router, providers, layout (Sidebar, Topbar), guards
    api/             axios-клиент, interceptors, types.ts (строго по контракту), queries/<domain>.ts
    features/        auth, dashboard, tasks, departments, employees, documents, calendar,
                     reports, notifications, audit, settings, search
    components/ui/   shadcn/ui
    components/      общие компоненты (DataTable, StatusBadge, PriorityBadge, DeadlineIndicator, FileDropzone…)
    stores/          zustand: auth (access token, me), ui (тема, sidebar)
    lib/             ws-клиент, даты/таймзона, форматирование, permissions helpers
    i18n/ru.ts
  Dockerfile, nginx.conf (для образа), vite.config.ts
deploy/
  nginx/nginx.conf, nginx/conf.d/*.conf
  backup/ (скрипты backup/restore, Dockerfile cron-контейнера)
  deploy.sh
loadtest/locustfile.py
docs/
docker-compose.yml, docker-compose.prod.yml, .env.example
```

В ТЗ (§12) предлагалась папка `infrastructure/`. Мы используем принятую в команде структуру: `deploy/` и compose-файлы в корне. Состав сервисов тот же.

**Почему `calendar_events`, а не `calendar`:** пакет `calendar` совпадает по имени с модулем стандартной библиотеки Python. Из-за этого бывают проблемы с импортами и с app label. Префикс URL всё равно `/api/v1/calendar/`.

**Почему нет отдельного app `permissions`:** RBAC-каталог (Role, Permission) — небольшой и тесно связан с User, поэтому он лежит в `accounts`. Объектные проверки живут в `permissions.py` каждого app. Так нет путаницы с `rest_framework.permissions` и с одноимёнными модулями.

**`departments` объединён с `organizations`:** это две маленькие модели, и они всегда используются вместе.

## 4. Общие соглашения по данным

- **PK — UUID v4** (`id = UUIDField(primary_key=True, default=uuid4)`) у всех основных сущностей. В URL и API используются только UUID. У задачи есть ещё человекочитаемый номер `number` (целое, последовательность в PostgreSQL), во фронте он показывается как `T-123`. По номеру задачу нельзя открыть, поэтому перебор номеров ничего не даёт.
- Все `DateTimeField` — в UTC (`USE_TZ=True`, `TIME_ZONE="UTC"`). API отдаёт ISO 8601 с `Z`. Часовой пояс организации хранится в `Organization.timezone` (по умолчанию `Asia/Bishkek`). Фронт показывает время в поясе организации, а не браузера.
- **Базовые абстрактные модели (`common`):** `UUIDModel`, `TimeStampedModel` (`created_at` с индексом, `updated_at`), `SoftDeleteModel` (`is_deleted`, `deleted_at`, `deleted_by`; менеджер `objects` скрывает удалённые, `all_objects` показывает всё; метод `soft_delete(user)`).
- **Soft delete** у: Task, TaskComment, TaskAttachment, Document, CalendarEvent. Пользователи не удаляются, а только деактивируются (`is_active=False`). Отделы не удаляются (`is_active=False`). Версии документов неизменяемы и не удаляются. Физическое удаление файлов из MinIO в MVP не выполняется.
- Внешние ключи на пользователей и отделы — `on_delete=PROTECT`, чтобы история не терялась. Подчинённые записи (комментарии, история, участники) ссылаются на родителя через `CASCADE`, но родитель удаляется только логически, так что CASCADE на практике не срабатывает.
- Перечисления — `TextChoices` плюс `CheckConstraint` в БД.
- Строки — `CharField` с явным `max_length`. Email хранится в нижнем регистре, уникальность обеспечивается `UniqueConstraint(Lower("email"))`.

## 5. Модели данных

Ниже не повторяются `id` (UUID), `created_at` и `updated_at`, если они есть. «SD» означает SoftDeleteModel.

### 5.1 organizations
**Organization** (в MVP ровно одна запись, она создаётся миграцией/seed)
| Поле | Тип | Примечание |
|---|---|---|
| name | varchar(255) | |
| timezone | varchar(64) | IANA, default `Asia/Bishkek` |
| working_days | ArrayField(smallint) | ISO-дни недели, default `[1,2,3,4,5]` |
| workday_start / workday_end | time | default 09:00 / 18:00 |

**Holiday**: `organization` FK, `date` (date), `name`. Ограничение `unique(organization, date)`. Это нерабочие праздничные дни.

**Department**: `organization` FK PROTECT, `name` varchar(150), `code` slug unique (`it`, `accounting`, `legal`), `head` FK User null SET_NULL (начальник), `is_active` bool. Индексы: `organization`, `head`.

`Department.head` — это **адресат** входящих поручений и уведомлений, а не источник прав. Валидация (сервис, не только сериализатор): пользователь активен, `profile.department == department`, роль `department_head`. Иначе `400`. Когда head деактивируется, переводится в другой отдел или теряет роль `department_head`, `Department.head` автоматически снимается (в той же транзакции), а ответ соответствующего эндпоинта содержит `warnings: ["department_head_cleared"]`. Права менеджера отдела определяются только функцией `is_department_manager()` (§7.3).

**Organization — singleton:** `CHECK`/уникальный индекс по константе плюс `Organization.get_solo()`.

### 5.2 accounts
**Role**: `code` unique (`super_admin`, `director`, `deputy_director`, `department_head`, `employee`, `observer`), `name`, `description`, `rank` smallint (не редактируется через API: super_admin 100, director 80, deputy_director 60, department_head 40, employee 20, observer 10), `permissions` M2M Permission (это таблица `role_permissions`). Роли системные: их создаёт data-миграция, создавать или удалять роли через API нельзя. Ранги защищают от эскалации привилегий (§7.2).

**Permission**: `codename` unique, `name`, `description`. Это функциональные разрешения, перечень в §7.2. Создаются data-миграцией.

**Миграции и seed.** Порядок: `accounts.0001` (User без FK на отдел) → `organizations.0001` (Department.head → User) → `employees.0001` (EmployeeProfile) → `accounts.0002` (UserDepartmentScope). `AUTH_USER_MODEL` задан до первой миграции. Data-миграция ролей и разрешений работает по принципу «создать, если нет»: новые разрешения добавляются в каталог и в матрицу по умолчанию **только** для вновь созданного разрешения; уже настроенные через `PUT /roles/{code}/permissions/` связи не перезаписываются. Тест «каталог разрешений в коде == в БД». Все миграции проверяются на чистой PostgreSQL.

**User** (custom `AUTH_USER_MODEL = "accounts.User"`, логин по email, наследует `AbstractBaseUser` + `PermissionsMixin`)
| Поле | Тип | Примечание |
|---|---|---|
| email | varchar(254) | уникален без учёта регистра |
| first_name, last_name, middle_name | varchar(100) | middle_name можно не заполнять |
| role | FK Role PROTECT | у пользователя ровно одна роль |
| supervised_departments | M2M Department through `UserDepartmentScope` | область для deputy_director и observer |
| is_active | bool | деактивация вместо удаления |
| is_staff | bool | доступ в Django admin, только у super_admin |
| email_notifications | bool | default true |
| must_change_password | bool | default true для созданных администратором |
| deactivated_at, deactivated_by | datetime null, FK User null | |
| last_login, date_joined | | |

**UserDepartmentScope**: `user` FK, `department` FK, `granted_by` FK User, `created_at`; `unique(user, department)`.

**Одна роль на пользователя, а не M2M `user_roles` из ТЗ.** Так проще: роль определяет область видимости, а комбинации ролей породили бы неоднозначность («начальник отдела + наблюдатель за другим отделом»). Такой случай решается через `supervised_departments`: начальник отдела, у которого есть supervised-отделы, видит их только на чтение (§7.3). Таблицы `roles`, `permissions` и `role_permissions` из ТЗ сохранены.

### 5.3 employees
**EmployeeProfile** (1:1 с User, `user` — PK)
| Поле | Тип |
|---|---|
| department | FK Department null PROTECT, индекс |
| position | varchar(150) |
| manager | FK User null SET_NULL (непосредственный руководитель) |
| phone | varchar(32), необязательное |
| hire_date | date null |
| avatar_key | varchar(255) null (ключ в S3) |

Адресаты «руководителя отдела» для уведомлений вычисляются одной функцией `department_managers_for_notify(dept)` (§8.1), поле `manager` для этого не используется (оно справочное).

### 5.4 tasks
**Task** (SD)
| Поле | Тип | Примечание |
|---|---|---|
| number | bigint unique | только для отображения. Отдельная миграция `CREATE SEQUENCE task_number_seq`, поле `BigIntegerField(db_default=Func(Value('task_number_seq'), function='nextval'), editable=False)`; тест на чистой БД |
| title | varchar(255) | |
| description | text | до 20 000 символов, plain text/markdown; на фронте рендерится без HTML |
| department | FK Department PROTECT | отдел-исполнитель |
| source_department | FK Department null | отдел постановщика на момент создания (у director и super_admin без отдела — `null`) |
| is_request | bool | межотдельное поручение. Вычисляется **один раз при создании** и не меняется: `source_department IS NOT NULL AND source_department <> department AND постановщик не менеджер department`. Задачи директора и заместителя поручениями не считаются |
| creator | FK User PROTECT | постановщик |
| assignee | FK User null PROTECT | основной ответственный |
| reviewer | FK User null PROTECT | проверяющий. По умолчанию — постановщик, если он менеджер задачи, иначе начальник отдела |
| requires_review | bool | default true |
| priority | enum `low/medium/high/critical` | default `medium` |
| status | enum, см. §6 | default `new` |
| status_before_pause | enum null | куда вернуть задачу после `resume` |
| deadline | timestamptz null | обязателен для статуса `assigned` и дальше |
| remind_at | timestamptz null | вычисляется при каждом изменении `deadline` (§8.2) |
| complexity | smallint null 1..5 | сложность, учитывается в оценке производительности |
| quality_score | smallint null 1..5 | оценка качества, ставит проверяющий при `approve` |
| first_assigned_at | timestamptz null | момент первого перехода в `assigned` (в том числе при создании сразу в `assigned`); ставится один раз, база для `avg_completion_hours` |
| started_at, submitted_at, completed_at | timestamptz null | последние значения; полная история — в TaskHistory |
| first_overdue_at | timestamptz null | ставится, когда задача впервые просрочена (Beat или синхронно в `transition()`, §8.2) |

Индексы: `department`, `assignee`, `status`, `deadline`, `created_at`, `(department, status)`, `(assignee, status)`, частичный индекс `remind_at WHERE status IN (assigned, in_progress, on_review) AND is_deleted = false`.
Ограничения: `CHECK complexity BETWEEN 1 AND 5`, `CHECK quality_score BETWEEN 1 AND 5`, `CHECK status IN ('new','rejected','cancelled') OR (assignee IS NOT NULL AND deadline IS NOT NULL)` — исполнитель и дедлайн обязательны для `assigned`, `in_progress`, `on_review`, `paused`, `done`.

**Вычисляемое поле `is_overdue`** = `deadline < now() AND status IN (new, assigned, in_progress, on_review)`. Приостановленные задачи (`paused`) просроченными не считаются. Выражение задаётся **одной** функцией `overdue_q(now) -> Q` в `tasks/selectors.py`, и её используют аннотация списка, фильтр `?overdue`, dashboard, календарь и отчёты.

**Вычисляемое поле `deadline_bucket`** (для «Моих задач»): `overdue` / `today` / `week` / `later` / `none` — по дедлайну в поясе организации (`week` = до конца текущей ISO-недели, без сегодняшнего дня). Считается одной функцией-аннотацией (`Case/When`).

**TaskMember**: `task` FK CASCADE, `user` FK PROTECT, `role` enum `co_assignee/watcher`, `added_by` FK User; `unique(task, user, role)`; индекс `(user, role)`. Это таблица `task_assignees` из ТЗ (основной исполнитель хранится в `Task.assignee` ради индекса и простоты запросов).

**TaskComment** (SD): `task` FK, `author` FK PROTECT, `body` text (1..10 000), `edited_at` null. Индекс `(task, created_at)`.

**TaskHistory** (только добавление записей, изменение запрещено)
| Поле | Тип |
|---|---|
| task | FK CASCADE |
| actor | FK User null (null = система) |
| event | enum: `created`, `updated`, `assigned`, `status_changed`, `deadline_changed`, `member_added`, `member_removed`, `attachment_added`, `attachment_removed`, `document_linked`, `document_unlinked`, `comment_deleted`, `overdue` |
| field | varchar(50) null |
| old_value, new_value | JSONB null |
| reason | text, пустая строка по умолчанию (обязателен для смены дедлайна, return, pause, reject, cancel, reopen) |
| new_status | varchar(20) null | дублирует `new_value` для `status_changed` — для индексов отчётов |
| context | JSONB null | снимок для отчётов. Для `status_changed` в `done`: `{assignee_id, deadline, complexity, quality_score, on_time}`; для `overdue`: `{assignee_id, deadline}` |
| occurred_at | timestamptz, индекс | когда событие произошло по смыслу. Равно `created_at`, кроме `overdue`, где это `deadline` |
| created_at | timestamptz, индекс | когда записано |

Индексы: `(task, created_at)`, `(event, occurred_at)`, `(actor, created_at)`, частичный `(occurred_at) WHERE event = 'status_changed' AND new_status = 'done'`. Отчёты считаются по этой таблице (§10).

**Неизменяемость TaskHistory и AuditLog** обеспечивается на трёх уровнях: (1) триггер PostgreSQL `BEFORE UPDATE OR DELETE ... RAISE EXCEPTION` (миграция `RunSQL`), (2) кастомный QuerySet, у которого `update()`/`delete()` бросают исключение, (3) `save()` существующей записи и `delete()` бросают исключение. Тест на каждый уровень.

**TaskAttachment** (SD): `task` FK, `uploaded_by` FK, `storage_key`, `original_filename` varchar(255), `mime_type`, `size` bigint, `sha256` char(64).

Вложение **наследует доступ задачи**: его видит и скачивает каждый, кто видит задачу (включая наблюдателей). Поэтому вложения не предназначены для конфиденциальных данных: UI при загрузке показывает предупреждение «Вложение увидят все участники задачи. Для конфиденциальных файлов загрузите документ и привяжите его к задаче». Конфиденциальные файлы живут в `documents` с матрицей §7.4, а привязка документа доступа не даёт.

**TaskReminder** (защита напоминаний от повторной отправки): `task` FK, `kind` enum `deadline_soon/overdue`, `deadline_snapshot` timestamptz, `sent_at`; `UniqueConstraint(task, kind, deadline_snapshot)`.

### 5.5 documents
**DocumentCategory**: `department` FK null (null — общая категория), `name`, `code` slug unique, `default_confidentiality` enum, `is_active`, `sort_order`. Seed по ТЗ §3.4:
- IT: технические документы, ТЗ, инструкции, проектная документация;
- Бухгалтерия: финансовые отчёты, счета, акты, платёжные документы и **«Зарплатные документы»** (`payroll`, default `confidential`);
- Юристы: договоры, юридические заключения, претензии, **«Судебные материалы»** (default `confidential`).

**CategoryAccess** (функциональные права на категорию): `category` FK, `user` FK null, `department` FK null, `level` enum, `granted_by`, `created_at`. `CHECK` гарантирует, что заполнено ровно одно из `user`/`department`; `unique(category, user)` и `unique(category, department)` — частичные индексы.

**Document** (SD)
| Поле | Тип |
|---|---|
| title | varchar(255), индекс (btree), для поиска — `icontains` |
| description | text |
| department | FK Department PROTECT (отдел-владелец) |
| category | FK DocumentCategory PROTECT |
| tags | ArrayField(varchar(50)), не больше 10, GIN-индекс. Нормализуются при записи: `strip().lower()`, без дублей. Фильтр `tag` — `tags @> [...]`, поиск по тегам — `tags && [lower(q)]` |
| confidentiality | enum `internal/department/confidential` |
| owner | FK User PROTECT |
| current_version | FK DocumentVersion null, `on_delete=PROTECT`. Цикл Document ↔ DocumentVersion: в одной транзакции создаётся Document с `current_version=NULL`, затем версия, затем `UPDATE current_version` |
| is_archived | bool, `archived_at`, `archived_by` |
| linked_tasks | M2M Task through `DocumentTaskLink(document, task, linked_by, created_at)` |

Индексы: `department`, `category`, `created_at`, `(is_deleted, is_archived)`, GIN `tags`.

**DocumentVersion** (неизменяемая): `document` FK, `version` int, `storage_key`, `original_filename`, `mime_type`, `size`, `sha256`, `comment` varchar(500), `uploaded_by`, `created_at`; `unique(document, version)`. Номер новой версии считается под `select_for_update()` на строке Document (`max + 1`); при `IntegrityError` по уникальности — один повтор.

**Согласованность категории и отдела:** `category.department IS NULL OR category.department == document.department` — проверяется при загрузке и при смене `category_id` (иначе `400`).

**DocumentAccess** (права на конкретный документ): `document` FK, `user` FK, `level` enum `view/download/edit/manage`, `granted_by`, `created_at`; `unique(document, user)`.

### 5.6 calendar_events
**CalendarEvent** (SD): `title`, `description`, `event_type` enum `meeting/event/other`, `start_at`, `end_at` (`CHECK end_at >= start_at`), `all_day` bool, `location` varchar(255), `organizer` FK User, `department` FK null, `visibility` enum `participants/department/organization`, `remind_minutes_before` int null (default 30). Индексы: `start_at`, `end_at`, `department`, `organizer`.
**EventParticipant**: `event` FK, `user` FK; `unique(event, user)`.
**EventReminder**: `event` FK, `user` FK, `start_at_snapshot`; `UniqueConstraint(event, user, start_at_snapshot)`.

### 5.7 notifications
**Notification**: `recipient` FK User, `type` enum (§8.1), `title` varchar(255), `body` text, `payload` JSONB (например `{"task_id": "...", "task_number": 42}`), `is_read`, `read_at`, `dedup_key` varchar(200) null, `created_at`. Индексы: `(recipient, is_read, created_at)`. `UniqueConstraint(recipient, dedup_key)`, если `dedup_key` не null. Создаётся внутри бизнес-транзакции (§8.1).

### 5.8 audit
**AuditLog** (только добавление; защита на трёх уровнях — см. «Неизменяемость» в §5.4; в admin — только чтение)
| Поле | Тип |
|---|---|
| actor | FK User null SET_NULL |
| actor_email | varchar(254) — снимок на момент действия |
| action | varchar(64), индекс (перечень в §11) |
| object_type | varchar(64) (`task`, `document`, `user`, …) |
| object_id | varchar(64) null |
| object_repr | varchar(255) |
| changes | JSONB (`{"field": [old, new]}` или контекст). Секреты не пишутся никогда: пароли (`new_password`, `current_password`, тело login) заменяются на `"***"` |
| target_user | FK User null SET_NULL, индекс — субъект действия над пользователем или получатель гранта (для истории прав без поиска по JSON) |
| is_confidential | bool — объект на момент записи был `confidential`-документом (или грантом на него / категорию с `default_confidentiality=confidential`); нужен для маскирования (§11) |
| ip | inet null; user_agent varchar(255) |
| created_at | индекс |

Индексы: `(actor, created_at)`, `(object_type, object_id)`, `(action, created_at)`, `(target_user, created_at)`.

### 5.9 common
**IdempotencyKey**: `user` FK, `key` varchar(64), `endpoint` varchar(200) (шаблон маршрута, например `tasks-list`), `request_hash` char(64), `response_status` smallint, `response_body` JSONB, `created_at`; `unique(user, endpoint, key)`. Хранятся только успешные (2xx) ответы. TTL 24 ч, удаляются ежедневной задачей Beat. Алгоритм — §14.

### 5.10 ER-сводка
```
Organization 1─* Department 1─* EmployeeProfile 1─1 User *─1 Role *─* Permission
User *─* Department (supervised_departments)        Department.head ─> User
Task *─1 Department, *─1 User(creator/assignee/reviewer), 1─* TaskMember/TaskComment/TaskHistory/TaskAttachment/TaskReminder
Document *─1 DocumentCategory *─1 Department; Document 1─* DocumentVersion, 1─* DocumentAccess; Document *─* Task
CalendarEvent *─* User (participants); User 1─* Notification; AuditLog *─1 User
```

## 6. State machine задачи

Статусы: `new` (Новая), `assigned` (Назначена), `in_progress` (В работе), `on_review` (На проверке), `done` (Завершена), `paused` (Приостановлена), `rejected` (Отклонена), `cancelled` (Отменена).

**Значение «Отклонена»** (в ТЗ не раскрыто, решение по умолчанию): задачу не будут выполнять. Например, отдел отклонил входящее поручение или руководитель снял нерелевантную задачу ещё до начала работы. Возврат результата на доработку — это отдельное действие `return` (on_review → in_progress), статус «Отклонена» для этого не используется.

### 6.1 Роли относительно задачи
- **Менеджер задачи** — пользователь с разрешением `tasks.manage`, у которого `task.department` входит в `managed_department_ids` (§7.3): super_admin, director, deputy_director со своей областью, department_head своего отдела.
- **Правило исполнителя (ТЗ §3.2):** если актор — `task.assignee`, то для него действуют ограничения исполнителя **независимо от роли**: `complete` только при `requires_review=false`, `approve` своей задачи запрещён (исключение — director и super_admin), менять `requires_review` и `reviewer_id` своей задачи через PATCH нельзя (`403`). Так начальник отдела, которому директор поручил задачу с проверкой, не может закрыть её сам.
- **Исполнитель** — `task.assignee`.
- **Проверяющий** — `task.reviewer`.
- **Постановщик** — `task.creator`.
- **Участник** — исполнитель, соисполнитель, наблюдатель, постановщик, проверяющий.

### 6.2 Переходы
| Действие (`action`) | Из | В | Кто может | Обязательно в запросе |
|---|---|---|---|---|
| (assign) `POST /assign/` | `new`, `assigned`, `in_progress`, `paused` | `assigned` из `new`; в остальных статус **не меняется** | менеджер | `assignee_id`, `deadline` (если ещё не задан) |
| `start` | `assigned` | `in_progress` | исполнитель, менеджер | — |
| `submit` | `in_progress` | `on_review` | исполнитель, соисполнитель | `comment` — необязателен |
| `complete` | `in_progress` | `done` | только если `requires_review=false`: исполнитель или менеджер. При `requires_review=true` — никто (только `submit` → `approve`) | — |
| `approve` | `on_review` | `done` | проверяющий или менеджер, но не исполнитель этой задачи (если только исполнитель не director/super_admin) | `quality_score` — необязателен |
| `return` | `on_review` | `in_progress` | проверяющий, менеджер | `reason` |
| `pause` | `assigned`, `in_progress` | `paused` | менеджер | `reason` |
| `resume` | `paused` | `status_before_pause` | менеджер | — |
| `reject` | `new`, `assigned` | `rejected` | менеджер | `reason` |
| `cancel` | `new`, `assigned`, `in_progress`, `on_review`, `paused` | `cancelled` | менеджер; постановщик — только из `new` | `reason` |
| `reopen` | `done`, `rejected` | `in_progress` (из `done`) / `new` (из `rejected`) | менеджер | `reason` |

`cancelled` — терминальный статус. Если менеджер назначает задачу на самого себя, `requires_review` по умолчанию `false`.

**Смена исполнителя (`assign`)** разрешена в `new`, `assigned`, `in_progress`, `paused`. В `on_review` — `409 invalid_transition` (сначала `return`), в `done`/`rejected`/`cancelled` — тоже `409`. Статус не меняется (кроме `new → assigned`), `started_at` сохраняется. Пишется TaskHistory(`assigned`, old → new), новый исполнитель получает `task_assigned`, прежний — `task_unassigned`. Если новый исполнитель совпадает с `reviewer`, а `requires_review=true`, ответ `400` (проверяющий не может проверять сам себя).

**`allowed_transitions`.** Политика возвращает не только список действий, но и целевой статус: `[{action, to_status, requires_reason, accepts_quality_score}]`. Для `resume` `to_status = status_before_pause`, для `reopen` — `in_progress` или `new` в зависимости от текущего статуса. Фронт строит по этому списку кнопки, модалки и допустимые колонки Kanban, не дублируя state machine.

### 6.3 Создание задачи
- Менеджер может создать задачу в управляемом отделе и сразу назначить её (если `assignee_id` и `deadline` переданы, задача создаётся в статусе `assigned`). Исполнитель должен быть активным сотрудником этого отдела. Соисполнители могут быть из любого отдела.
- **Межотдельное поручение:** любой сотрудник (кроме observer) с правом `tasks.create` может создать задачу в любом отделе **без исполнителя**. Задача создаётся в статусе `new`, начальник целевого отдела получает уведомление `request_received` и сам назначает ответственного. Постановщик автоматически становится наблюдателем.
- Сотрудник может создать задачу в своём отделе на себя (личная задача, `requires_review=false`) или **без исполнителя** — тогда это предложение начальнику своего отдела: статус `new`, `is_request=false`, начальник получает `request_received`, постановщик становится наблюдателем. Назначить другого сотрудника может только менеджер (`403`).
- Director и super_admin не имеют отдела (`source_department = null`), поэтому их задачи никогда не считаются поручениями (`is_request=false`). Они менеджеры любого отдела, но если создают задачу без исполнителя, начальник целевого отдела тоже получает `request_received` («нужно назначить ответственного»).
- **Общее правило уведомления:** задача создана в статусе `new` без исполнителя и постановщик — не `Department.head` целевого отдела → `request_received` адресатам `department_managers_for_notify(department)` (§8.1).

### 6.4 Реализация
- `tasks/state_machine.py` — декларативная таблица `TRANSITIONS = {action: (from_statuses, to_status, policy_fn, required_fields)}`. Единственная точка входа для статусов — `services.transition(task, action, actor, **data)`.
- **Все мутации задачи** (transition, assign, PATCH, комментарии, вложения, наблюдатели, привязка документов, удаление) идут через функции `tasks/services.py`. Каждая работает в `transaction.atomic()` и первым делом берёт `select_for_update()` на строку Task. Старые значения для TaskHistory читаются только внутри блокировки. Затем проверяются допустимость и права, меняются поля, пишутся TaskHistory и AuditLog, создаются Notification (§8.1). WS-события и email ставятся через `transaction.on_commit`.
- Оптимистичная блокировка: `transition` и `assign` принимают `expected_status` (несовпадение → `409 status_conflict`), PATCH принимает `expected_updated_at` (несовпадение → `409 stale_data`, `details.updated_at` — текущее значение).
- Недопустимый переход — `409 invalid_transition`; переход, на который нет прав, — `403 permission_denied`.
- В деталях задачи и в карточках Kanban всегда есть `allowed_transitions` (§6.2) — переходы, доступные текущему пользователю прямо сейчас (из той же таблицы и той же политики). Политика не делает SQL-запросов: всё нужное (роль, `managed_department_ids`, участники) уже загружено.
- **Синхронная фиксация просрочки:** если `submit`, `complete` или `approve` выполняется после `deadline` и для текущего `deadline_snapshot` ещё нет TaskReminder(`overdue`), `transition()` в той же транзакции пишет TaskHistory(`overdue`, actor=null, `occurred_at=deadline`), ставит `first_overdue_at` (если пусто) и создаёт TaskReminder(`overdue`). Уведомление `task_overdue` в этом случае не отправляется (задача уже сдана). Beat-задача после этого её не трогает.
- Если в PATCH меняется `deadline`, поле `deadline_change_reason` обязательно (иначе `400`). Пишется TaskHistory(`deadline_changed`), пересчитывается `remind_at`, исполнитель получает уведомление `task_deadline_changed`.
- Смена исполнителя пишет TaskHistory(`assigned`, old → new). Новый исполнитель получает `task_assigned`, прежний — `task_unassigned`.

## 7. Роли, права, видимость

### 7.1 Роли
| Роль (`code`) | Область видимости задач | Управление |
|---|---|---|
| `super_admin` | вся организация | пользователи, роли, отделы, настройки, категории; задачи — как менеджер; документы — всё, кроме `confidential` без явного гранта |
| `director` | вся организация | всё по бизнес-данным, включая конфиденциальные документы; отчёты, аудит |
| `deputy_director` | `supervised_departments` | менеджер задач в своих отделах; отчёты по своим отделам |
| `department_head` | свой отдел (`profile.department`); плюс `supervised_departments` только на чтение | менеджер задач своего отдела; документы своего отдела уровня `internal` и `department` |
| `employee` | только задачи, в которых он участник | свои задачи, создание поручений |
| `observer` | `supervised_departments`, только чтение | ничего не меняет, но может комментировать задачи, в которых он наблюдатель |

Super Admin — это техническая роль. Конфиденциальные документы он по умолчанию **не** видит (иначе IT-администратор получил бы доступ к зарплатным документам). Он может выдать себе доступ, но каждая выдача пишется в аудит и видна директору.

### 7.2 Функциональные разрешения (Permission.codename) и матрица по умолчанию
| codename | super_admin | director | deputy | head | employee | observer |
|---|---|---|---|---|---|---|
| `org.manage` (настройки, праздники) | ✓ | ✓ | | | | |
| `users.view` (список сотрудников) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `users.manage` (создание, редактирование, деактивация) | ✓ | ✓ | | | | |
| `roles.manage` (роль, scope, матрица) | ✓ | | | | | |
| `departments.manage` | ✓ | ✓ | | | | |
| `tasks.create` | ✓ | ✓ | ✓ | ✓ | ✓ | |
| `tasks.manage` | ✓ | ✓ | ✓ | ✓ | | |
| `documents.upload` | ✓ | ✓ | ✓ | ✓ | ✓ | |
| `documents.manage_categories` | ✓ | ✓ | | | | |
| `calendar.create_events` | ✓ | ✓ | ✓ | ✓ | ✓ | |
| `calendar.org_events` (события с `visibility=organization`) | ✓ | ✓ | ✓ | | | |
| `reports.view` | | ✓ | ✓ | ✓ | | |
| `reports.export` | | ✓ | ✓ | ✓ | | |
| `audit.view` | ✓ | ✓ | | | | |
| `dashboard.org` (dashboard по организации или отделу) | ✓ | ✓ | ✓ | ✓ | | ✓ |

Начальник отдела строит отчёты только по своему отделу (это фильтр по области видимости). Сотрудник видит свою статистику в профиле (`/users/{id}/stats/`) и личный dashboard.

Всего 15 разрешений. Разрешение проверяется как «роль даёт codename» **и** «объект входит в область видимости». Матрицу super_admin меняет через `PUT /roles/{code}/permissions/` (пишется в аудит).

**Кэш прав.** В Redis на 5 минут кэшируется «контекст доступа» пользователя: набор codename, `managed_department_ids`, `visible_department_ids`, `supervised_department_ids`, ранг роли. Ключ `acl:{gen}:{user_id}`, где `gen` — глобальный счётчик в Redis (`INCR acl:gen` при изменении матрицы ролей). Персональная инвалидация — `DEL acl:*:{user_id}` (через сохранённый текущий `gen`) при: смене роли или `supervised_departments`, переводе в другой отдел, деактивации и активации, смене `Department.head`. Одновременно пользователю отправляется WS `me.changed` (§9). Если Redis недоступен, контекст читается из БД (2–3 запроса), а не `500`.

**Ранги и защита от эскалации привилегий.** Над пользователем (PATCH, смена активности, reset-password, загрузка и удаление аватара за другого) актор с `users.manage` может действовать, только если:
1. `rank(target.role) < rank(actor.role)` — строго ниже (над director может действовать только super_admin, над super_admin — только другой super_admin; равный ранг допускается только для super_admin);
2. актор имеет организационную область (director, super_admin) **или** отдел цели входит в его `managed_department_ids` (на случай, если матрица выдаст `users.manage` начальнику отдела).

Иначе `403 permission_denied`. Создание пользователя (`POST /users/`) с ролью ранга ≥ `department_head` и любое назначение `supervised_department_ids` требует `roles.manage`; без него разрешены только `employee` и `observer`. `PUT /users/{id}/access/` (`roles.manage`) может назначить только роль строго ниже ранга актора (super_admin — любую), действует над целью только по тому же правилу рангов и не может снять последнего активного super_admin. Себя деактивировать нельзя. Тесты матрицы: director не может изменить email, сбросить пароль, деактивировать super_admin или другого director; director не может создать director/deputy/head; head с выданным `users.manage` не может менять сотрудника другого отдела.

### 7.3 Область видимости (`accounts/scopes.py`)
Все списки и детали строятся **только** через эти функции. Этим выполняется требование ТЗ «нельзя получить конфиденциальный документ, изменив ID в URL»: объект вне области видимости даёт `404`.
- `managed_department_ids(user)` — отделы, где пользователь менеджер: все активные (super_admin/director), supervised (deputy), `{profile.department}` (роль `department_head` и отдел задан), пусто (employee/observer). Это **единственное** определение «менеджера отдела»; `Department.head` в нём не участвует. `is_department_manager(user, dept)` = `dept.id in managed_department_ids(user)`.
- `visible_department_ids(user)` = managed ∪ supervised (для head и observer) ∪ (все, если `dashboard.org` и роль director/super_admin). Отдаётся фронту в `Me.visible_department_ids` для селектов фильтров.
- `Task.objects.visible_to(user)` = не удалена и (`department ∈ visible_department_ids` или пользователь — creator/assignee/reviewer/TaskMember).
- `Document.objects.visible_to(user)` и `document_access_level(user, doc)` — §7.4.
- `CalendarEvent.objects.visible_to(user)` = organizer или участник, или `visibility=organization`, или (`visibility=department` и (`department` — отдел пользователя или входит в `visible_department_ids`)).
- `User.objects.visible_to(user)` — активные и неактивные сотрудники организации доступны всем, у кого есть `users.view` (это справочник). Чувствительные поля (`phone`, `hire_date`, история прав) видны только себе, менеджерам отдела сотрудника и тем, у кого есть `users.manage`.
- `GET /users/lookup/` (пикеры в формах) доступен любому аутентифицированному пользователю без `users.view`: только активные пользователи, только поля UserShort, поиск обязателен или ограничен `department`, не больше 20 результатов. Справочник «кто есть в организации» не считается секретом, а без него нельзя поставить задачу или пригласить на встречу.

Правило ответа: объект невидим → `404 not_found`. Объект видим, но действие запрещено → `403 permission_denied`.

### 7.4 Доступ к документам
Уровни: `view` (метаданные, версии, предпросмотр) < `download` (скачивание оригинала) < `edit` (новые версии, метаданные, теги, привязка к задачам) < `manage` (настройка доступа, архив, удаление).

`document_access_level(user, doc)` — максимум из следующих источников:
1. `doc.owner == user` → `manage`, **но только пока** владелец активен и (его `profile.department == doc.department` или у него есть CategoryAccess на `doc.category`). После перевода в другой отдел владелец теряет права владельца (остаются только гранты).
2. `DocumentAccess(doc, user)` → его `level`.
3. `CategoryAccess(doc.category, user)` или `CategoryAccess(doc.category, user.profile.department)` → его `level`.
4. Роль `director` → `manage` (любая конфиденциальность).
5. Для `confidentiality != confidential`:
   - `super_admin` → `manage`;
   - менеджер `doc.department` (head или deputy в своей области) → `manage`;
   - `confidentiality = department` и (пользователь из `doc.department` или отдел входит в supervised) → `download` (observer → `view`);
   - `confidentiality = internal` → любой активный пользователь получает `download` (observer — `view`).
6. Иначе — доступа нет, ответ `404`.

`confidential` открывается **только** по пп. 1–4. Привязка документа к задаче доступа **не** даёт: в деталях задачи связанные документы фильтруются через `visible_to`.

**Конфиденциальность и гранты — кто что может** («сильный доступ» = director **или** CategoryAccess `manage` на категорию документа):
- Загрузка в категорию с `default_confidentiality=confidential` — только director или CategoryAccess ≥ `edit` на категорию (иначе `403`).
- Поставить `confidential` (при загрузке или позже) — director, менеджер `doc.department`, CategoryAccess ≥ `edit` на категорию.
- **Понизить** `confidentiality` ниже `category.default_confidentiality` или снять `confidential` — только «сильный доступ». Владелец и обладатель персонального гранта `manage` этого сделать не могут (`403`).
- Выдавать персональные гранты на `confidential` документ — только «сильный доступ». Для остальных документов — уровень `manage`, но не выше собственного уровня.
- Смена категории (`category_id`) подчиняется тем же правилам, что загрузка в новую категорию, и требует совпадения отдела категории (§5.5).
- Повышение и понижение пишутся в аудит отдельным действием `document.confidentiality_changed` (`[old, new]`).

`Document.objects.visible_to(user)` реализуется одним SQL-запросом (`Q`-выражения и `Exists` по DocumentAccess/CategoryAccess), без перебора в Python. Это же правило используется в `/search/`, в рассылке уведомлений `document_uploaded` и в выдаче файлов. **`my_access` в списке** вычисляется аннотацией в том же запросе (`Case/When` по `Exists` на владельца, DocumentAccess, CategoryAccess и роль), без вызова `document_access_level()` на каждую строку. Python-функция `document_access_level()` и SQL-аннотация покрываются одним параметризованным тестом, чтобы не разошлись.

### 7.5 История изменения прав
Каждое изменение роли, `supervised_departments`, `is_active`, DocumentAccess, CategoryAccess и матрицы ролей пишется в AuditLog (`user.role_changed`, `user.scope_changed`, `user.deactivated`, `user.activated`, `document.access_changed`, `category.access_changed`, `role.permissions_changed`) со старым и новым значением. Для действий над пользователем и для грантов заполняется `AuditLog.target_user`. История прав пользователя — `GET /audit/?target_user=<id>` (отдельного эндпоинта нет, правила доступа — §11).

## 8. Уведомления и фоновые задачи

### 8.1 Типы уведомлений
| type | Когда | Получатели | Email |
|---|---|---|---|
| `task_assigned` | назначен исполнитель или соисполнитель | исполнитель, соисполнители | ✓ |
| `task_unassigned` | исполнителя сняли | прежний исполнитель | |
| `request_received` | создана задача без исполнителя (§6.3) | `department_managers_for_notify(department)` | ✓ |
| `task_deadline_changed` | дедлайн изменён | исполнитель, соисполнители | ✓ |
| `task_comment` | новый комментарий | участники задачи, кроме автора | |
| `task_deadline_soon` | ~24 ч до дедлайна (§8.2) | исполнитель, соисполнители | ✓ |
| `task_overdue` | дедлайн прошёл | исполнитель, начальник отдела, проверяющий | ✓ |
| `task_review_requested` | `submit` | проверяющий; если его нет или он неактивен — `department_managers_for_notify(department)` без исполнителя | ✓ |
| `task_returned` | `return` | исполнитель | ✓ |
| `task_status_changed` | `approve`, `reject`, `cancel`, `pause`, `resume`, `reopen` | исполнитель, постановщик, наблюдатели (кроме автора действия) | |
| `document_uploaded` | новый документ или новая версия | пользователи с доступом ≥ `view`, кроме загрузившего; для `internal` — только сотрудники отдела документа и наблюдатели связанных задач (чтобы не рассылать всем 50 людям) | |
| `event_invited` | приглашение на событие | участники | ✓ |
| `event_reminder` | за `remind_minutes_before` до начала | участники и организатор | |

**Получатели — только активные** (`is_active=true`), автор действия исключается. Неактивные исполнители и проверяющие не получают ни in-app, ни email, а в `workload` и отчётах «сейчас» (`active_now`, `overdue_now`) они не показываются как строки (их задачи учитываются в итогах отдела).

**`department_managers_for_notify(dept)`** — цепочка фолбэков, берётся первый непустой шаг: (1) `Department.head`, если активен; (2) активные пользователи с ролью `department_head` и `profile.department = dept`; (3) активные deputy_director, у которых `dept` в `supervised_departments`; (4) активные director. Для «начальника отдела» в `task_overdue` используется та же функция.

**Доставка:** `notifications.services.notify(recipients, type, title, body, payload, dedup_key=None)` вызывается **внутри бизнес-транзакции** (а не в `on_commit`), чтобы уведомление сохранялось атомарно вместе с действием. Вставка — по одной строке через `INSERT ... ON CONFLICT (recipient, dedup_key) DO NOTHING RETURNING id` (параметризованный SQL в `notifications/repository.py`) либо `create()` в savepoint с перехватом `IntegrityError`. `bulk_create(ignore_conflicts=True)` **не используется**: на PostgreSQL он не сообщает, какие строки реально вставлены. Для **реально вставленных** id функция регистрирует `transaction.on_commit`, который отправляет `notification.created` в WS-группу `user_<id>` и ставит Celery-задачу `send_email_notification` (если тип помечен «Email» и у получателя `email_notifications=true`). Для дубликатов сайд-эффектов нет. Email: `autoretry_for`, `max_retries=3`, экспоненциальная задержка. Ошибка отправки email не ломает основную операцию.

### 8.2 Напоминания и просрочки (Celery Beat)
| Задача Beat | Расписание | Что делает |
|---|---|---|
| `tasks.send_deadline_reminders` | каждые 5 мин | задачи с `status ∈ (assigned, in_progress, on_review)`, `remind_at <= now < deadline` |
| `tasks.mark_overdue` | каждые 5 мин | задачи с `deadline <= now`, открытые (не `paused`) |
| `calendar_events.send_event_reminders` | каждые 5 мин | события с `start_at - remind_minutes_before <= now < start_at` |
| `notifications.cleanup` | ежедневно 03:00 | удаляет прочитанные уведомления старше 180 дней |
| `common.cleanup_idempotency_keys` | ежедневно 03:10 | удаляет ключи старше 24 ч |
| `accounts.flush_expired_tokens` | ежедневно 03:20 | `flushexpiredtokens` simplejwt (чистит OutstandingToken/BlacklistedToken) |
| `common.cleanup_orphan_files` | еженедельно, вс 04:00 | удаляет объекты S3, на которые нет ссылок в БД и которые старше 24 ч (последствия упавших загрузок, §12) |

**Настройки Celery:** `task_acks_late=True`, `worker_prefetch_multiplier=1`, `broker_transport_options={"visibility_timeout": 3600}` (больше самой долгой задачи), у email — `max_retries=3`. Beat — ровно один экземпляр, файл расписания (`--schedule /data/celerybeat-schedule`) в volume. `recalculate_remind_at` обрабатывает открытые задачи батчами по 500 (`iterator()` + `bulk_update`). Тесты Redis-lock и параллельных воркеров — на реальных Redis и PostgreSQL (сервисы в CI/compose), не на SQLite.

**Расчёт `remind_at` с учётом рабочего времени** (`organizations/working_time.py`). Время переводится в пояс организации, `candidate = deadline − 24 ч`. Если `candidate` приходится на нерабочий день (не входит в `working_days` или есть в `Holiday`), он переносится на `workday_start` ближайшего предыдущего рабочего дня. Если `candidate` позже `workday_end` — на `workday_end` того же дня, если раньше `workday_start` — на `workday_end` предыдущего рабочего дня. Если `remind_at` уже в прошлом в момент установки дедлайна (дедлайн меньше чем через 24 ч), напоминание не шлём: исполнитель и так получает `task_assigned` или `task_deadline_changed` со сроком. `remind_at` пересчитывается при изменении дедлайна, а также при изменении праздников или настроек организации (Celery-задача `recalculate_remind_at`).

**Идемпотентность.** Каждая задача Beat обрабатывает задачи по одной, и для каждой в **одной транзакции** делает: `INSERT INTO task_reminder (task, kind, deadline_snapshot) ... ON CONFLICT DO NOTHING RETURNING id` (параметризованный SQL или `create()` в savepoint с перехватом `IntegrityError`; `bulk_create(ignore_conflicts=True)` не используется) и, если строка вставлена, в той же транзакции создаёт Notification через `notify()`. Уведомление создаётся **только** если вставка прошла, а падение между ними откатывает обе записи. Поэтому повторный запуск, параллельные воркеры или ретрай не дублируют напоминания. При смене дедлайна меняется `deadline_snapshot`, и напоминание для нового срока отправится снова. В Notification дополнительно ставится `dedup_key = "deadline_soon:{task_id}:{deadline_iso}"`. Для событий аналогично работает `EventReminder(event, user, start_at_snapshot)`. Дополнительно задачи Beat защищены Redis-lock (`cache.add(lock_key, ttl=240)`), чтобы два запуска не работали одновременно. Это оптимизация, корректность обеспечивают уникальные ограничения.

`mark_overdue` при первой просрочке ставит `first_overdue_at`, пишет TaskHistory(`overdue`, actor=null, `occurred_at = deadline`, `context = {assignee_id, deadline}`) и рассылает `task_overdue` (TaskReminder kind=`overdue`). Метрики «просрочено за период» считаются по `occurred_at`, поэтому лаг Beat (до 5 минут или простой Beat) не искажает отчёты; сдача задачи сразу после дедлайна фиксируется синхронно (§6.4). Если дедлайн продлили и задача снова просрочилась, это новый `deadline_snapshot`, и уведомление уходит снова.

## 9. WebSocket (Django Channels)

- Отдельный процесс `asgi` (uvicorn `config.asgi:application`), nginx проксирует на него `/ws/`. Channel layer — `channels_redis` (Redis db 2).
- **Аутентификация.** Перед подключением фронт вызывает `POST /api/v1/auth/ws-ticket/` и получает одноразовый тикет (случайный, 32 байта, хранится в Redis 60 с вместе с `user_id`), затем подключается по `wss://host/ws/notifications/?ticket=<t>`. Middleware `TicketAuthMiddleware` атомарно забирает тикет (`GETDEL` через прямой клиент `redis-py`: встроенный `django.core.cache` Redis-бэкенд `GETDEL` не умеет), проверяет, что пользователь всё ещё активен, и кладёт его в `scope`. Без валидного тикета соединение закрывается с кодом `4401`. Стек: `AllowedHostsOriginValidator(TicketAuthMiddleware(URLRouter(...)))` — защита от CSWSH. Почему не JWT в query: access-токен попадал бы в логи и жил бы 15 минут, а тикет одноразовый и короткий. Query string `/ws/` в access-лог nginx не пишется.
- **Один канал на вкладку: `/ws/notifications/`.** ТЗ §7 перечисляет `/ws/tasks/{task_id}/` и `/ws/dashboard/`. Мы закрываем те же сценарии (обновление уведомлений, комментариев, состояния задач и dashboard в реальном времени) **событиями в одном соединении**. Причины: одно соединение и один тикет на вкладку вместо двух-трёх; один consumer вместо трёх; права проверяются в одном месте; нет проблемы «устаревших прав» на канале задачи (получатели вычисляются в момент отправки). Отдельные пути можно добавить позже без изменения формата событий.
- **Группы.** При подключении consumer подписывает соединение на `user_<id>` и на `dept_<id>` для каждого отдела из `visible_department_ids(user)` (у employee таких групп нет). Работа с БД в consumer — через `database_sync_to_async`, соединения закрываются (`close_old_connections`).
- **Маршрутизация событий задачи** (`tasks/events.py`, вызывается через `on_commit`): `task.changed {task_id, department_id, change}` уходит в `dept_<task.department_id>` и в `user_<id>` всех **текущих** участников задачи (исполнитель, соисполнители, наблюдатели, постановщик, проверяющий; вычисляется в момент отправки, поэтому удалённый наблюдатель событий больше не получает). Дубли на клиенте безвредны: инвалидация идемпотентна и дебаунсится. `dashboard.invalidate {department_ids}` уходит только в `dept_<id>` затронутых отделов, поэтому заместитель или наблюдатель не узнаёт об активности чужих отделов.
- **Изменение прав.** При смене роли, области, отдела или `Department.head` пользователю отправляется `me.changed`, после чего сервер закрывает соединение кодом `4411`. Фронт перезапрашивает `/auth/me/`, получает новый тикет и переподключается — группы `dept_*` пересчитываются. При деактивации — `session.revoked` и закрытие `4409`.
- **Принцип: WS несёт события и подсказки, а не данные с правами.** Сообщения содержат id и минимальные поля. Фронт по событию инвалидирует нужные TanStack Query-ключи и перезапрашивает REST. Правила видимости реализованы в одном месте (REST). Исключение — `notification.created`: уведомление адресное и отправляется целиком.
- **Пропущенные события не реплеятся.** После любого переподключения фронт полностью инвалидирует `["tasks"]`, `["task"]`, `["notifications"]`, `["dashboard"]`; сервер сразу присылает `unread_count`.
- **Таймауты.** Все изменения идут через REST. От клиента сервер принимает только `{"type":"ping"}` и отвечает `pong`. Клиент шлёт ping раз в 25 с; сервер закрывает соединение кодом `4408`, если от клиента ничего не приходило **90 с** (фоновые вкладки браузер троттлит до одного таймера в минуту). Мёртвые TCP-соединения дополнительно отсекаются протокольными ping-фреймами uvicorn (`--ws-ping-interval 20 --ws-ping-timeout 30`). Фронт переподключается с экспоненциальной задержкой (1 → 30 с, с джиттером) и каждый раз получает новый тикет.

## 10. Отчёты и dashboard

- Строятся по **событиям**, а не только по текущему статусу. Период `[P_from, P_to]` — границы дат в поясе организации, переведённые в UTC. Удалённые задачи (`is_deleted`) исключаются везде.
- **Снимок для отчётов.** Событие `status_changed` с `new_status='done'` содержит `context = {assignee_id, deadline, complexity, quality_score, on_time}`, где `on_time = (deadline IS NULL OR occurred_at <= deadline)`. Отчёты читают снимок и не восстанавливают состояние задачи на дату.
- **Определения (каждое — одна функция в `reports/metrics.py`, покрытая фикстурами с посчитанными вручную числами):**
  - `created` — число событий `created` с `occurred_at ∈ P`.
  - `completed` — число задач, у которых есть событие `done` с `occurred_at ∈ P` и **после последнего такого события** нет перехода из `done` (`reopen`) с `occurred_at ≤ P_to`. Засчитывается сотруднику `context.assignee_id` того события (исполнитель на момент завершения), отделу — `task.department`.
  - `completed_weighted` — сумма `coalesce(context.complexity, 1)` по тем же событиям.
  - `on_time_rate` — доля `context.on_time = true` среди `completed`; `null`, если `completed = 0`.
  - `avg_quality` — среднее `context.quality_score` (пустые не учитываются); `null`, если нет оценок.
  - `avg_completion_hours` — среднее `(done.occurred_at − task.first_assigned_at)` в часах по `completed`. Время в `paused` **не** вычитается (календарное время, это записано в подсказке UI).
  - `became_overdue` — число событий `overdue` с `occurred_at ∈ P` (по `occurred_at = deadline`).
  - `active_now`, `overdue_now`, `on_review_now` — текущее состояние (`overdue_q(now)`), не зависят от периода.
- **Оценка производительности отделена от количества** (ТЗ §3.3): `completed_count`, `completed_weighted`, `on_time_rate`, `avg_quality`, `avg_completion_hours` выводятся отдельными колонками. Сводный «рейтинг» в MVP не вычисляется: такая формула — управленческое решение заказчика (см. discussion).
- **Загруженность** (`workload`): по каждому **активному** сотруднику — число открытых задач, из них `critical`/`high`, просроченные, ближайший дедлайн, `load_points` = сумма `coalesce(complexity, 1)` открытых задач.
- Область видимости в отчётах: director/super_admin — все отделы, deputy — свои, head — свой отдел. Фильтры: `date_from`, `date_to` (даты в поясе организации, интервал включительный), `department`. По умолчанию — текущий месяц.
- Экспорт выполняется синхронно (данных мало, это до 100 строк по сотрудникам). XLSX — openpyxl, CSV — UTF-8 с BOM и разделителем `;` (чтобы Excel открывал кириллицу), PDF — WeasyPrint из HTML-шаблона со шрифтом DejaVu Sans. Цель — не дольше 10 с; экспорт учитывает те же фильтры и `ordering`, что таблица на экране. Каждый экспорт пишется в аудит (`report.exported`). XLSX и PDF — критерий приёмки ТЗ §14, их не откладываем; PDF делаем последним в блоке отчётов (тяжёлые системные зависимости).
- **Кэш dashboard.** `totals`, `departments` и `workload` в организационном режиме считаются **по отделам** (`department ∈ visible_department_ids`), а не по `Task.visible_to` (задачи, где пользователь участник вне своих отделов, в организационный dashboard не входят — это записано в контракте). Они кэшируются в Redis на 60 с по ключу `dash:{sha1(sorted visible_department_ids)}:{period}:{department filter}` — пользователи с одинаковой областью делят кэш, с разной — нет. `recent_activity` и личный dashboard (`scope=personal`) общим кэшем **не** кэшируются (личный — ключ по `user_id`, 60 с). При событиях задач ключи затронутых отделов сбрасываются и в `dept_<id>` отправляется `dashboard.invalidate`.

## 11. Аудит

`audit.services.log(action, obj=None, actor=None, changes=None, request=None)`. Middleware кладёт ip и user-agent в contextvar. Аудит пишется в той же транзакции, что и действие.

Журналируемые действия (минимальный набор):
- `auth.login`, `auth.login_failed`, `auth.logout`, `auth.password_changed`, `auth.password_reset_by_admin`;
- `user.created`, `user.updated`, `user.role_changed`, `user.scope_changed`, `user.deactivated`, `user.activated`;
- `role.permissions_changed`, `department.created`, `department.updated`, `org.updated`, `holidays.updated`;
- `task.created`, `task.updated`, `task.assigned`, `task.status_changed`, `task.deleted`, `task.attachment_downloaded`;
- `document.created`, `document.version_uploaded`, `document.updated`, `document.confidentiality_changed`, `document.viewed` (preview), `document.downloaded`, `document.access_changed`, `document.archived`, `document.unarchived`, `document.deleted`, `category.created`, `category.updated`, `category.access_changed`;
- `report.exported`.

Полный перечень `action` и `object_type` — перечисления `AuditAction` и `AuditObjectType` в контракте §0.7 (фронт берёт справочники фильтров оттуда, отдельного эндпоинта нет). Тест «каждое значение перечисления где-то пишется».

**`auth.login_failed`** пишется только если запрос прошёл throttle (при `429` в БД ничего не пишется), в `changes` — email, пароль не пишется никогда.

Записи аудита неизменяемы. Хранятся бессрочно (при 50 пользователях это порядка 1 млн строк в год, проблем нет).

**Доступ к журналу (`GET /audit/`):**
- с `audit.view` — весь журнал;
- без `audit.view` — только «срезы»: `?object_type=document&object_id=<id>` (история документа) при уровне `manage` на этот документ; `?target_user=<id>` (история прав) при `users.manage` с соблюдением рангов (§7.2) или `roles.manage`. Иначе `403`; невидимый документ — `404` (видимость проверяется **до** `audit.view`).
- **Маскирование конфиденциального.** Для строк с `is_confidential=true` поля `object_repr` и `changes` заменяются на `"Конфиденциальный документ"` и `{}` для всех, у кого нет доступа к документу (`document_access_level` ≥ `view`; director видит всё). Так super_admin с `audit.view` видит факт действия, но не название зарплатного документа. Проверка доступа делается одним запросом на страницу (множество видимых id из страницы), не по строке.

## 12. Файлы (MinIO / S3)

- `django-storages` S3Boto3Storage, приватный bucket `crm-files`, `AWS_S3_ENDPOINT_URL=http://minio:9000`, `AWS_DEFAULT_ACL=None`, `querystring_auth` не используется. MinIO доступен только во внутренней docker-сети.
- **Ключи:** `documents/<document_id>/<version_id>`, `tasks/<task_id>/attachments/<attachment_id>`, `avatars/<user_id>/<uuid>`. Исходное имя файла в ключ не попадает и хранится в БД.
- **Загрузка:** multipart в Django. Проверки:
  - размер ≤ `FILE_MAX_SIZE_MB` (env, default 50; для аватаров — 5 МБ); nginx `client_max_body_size` = лимит + 5 МБ;
  - расширение из белого списка: `pdf, doc, docx, xls, xlsx, ppt, pptx, odt, ods, txt, csv, rtf, png, jpg, jpeg, gif, webp`. **`zip` и `7z` в MVP исключены**: архив может нести исполняемое содержимое и zip-bomb, а проверить его содержимое без антивируса мы не можем;
  - MIME по содержимому (`python-magic`) сверяется по **явной таблице** `ALLOWED_TYPES` в `common/files.py` «расширение → допустимые magic-MIME → MIME для ответа». Пример: `docx` → {`application/vnd.openxmlformats-officedocument.wordprocessingml.document`, `application/zip`, `application/octet-stream`}; `doc`/`xls`/`ppt` → {`application/msword`, `application/vnd.ms-excel`, `application/vnd.ms-powerpoint`, `application/vnd.ms-office`, `application/x-ole-storage`, `application/CDFV2`}; `txt`/`csv` → {`text/plain`, `text/csv`, `application/csv`}; `rtf` → {`text/rtf`, `application/rtf`, `text/plain`}. `Content-Type` ответа берётся из таблицы (канонический), а не из magic;
  - OOXML и ODF (`docx, xlsx, pptx, odt, ods`) дополнительно открываются `zipfile`: обязателен `[Content_Types].xml` (OOXML) или `mimetype` (ODF), не больше 2000 записей, суммарный распакованный размер не больше 200 МБ (защита от zip-bomb);
  - изображения: `Image.MAX_IMAGE_PIXELS = 40_000_000`, `verify()`, затем повторное открытие;
  - SVG и HTML запрещены (риск XSS).
  
  При ошибке ответ — `413 file_too_large` или `415 unsupported_file_type`. sha256 и проверка размера считаются **за один проход** при чтении загруженного файла (без повторного вычитывания для idempotency-хеша).
- **Порядок записи и компенсация.** В Django нет `on_rollback`, поэтому: (1) ключ объекта генерируется заранее (UUID версии или вложения); (2) файл записывается в S3 **до** `transaction.atomic()`; (3) весь блок «put → atomic(запись в БД)» обёрнут в `try/except`: при любом исключении объект удаляется (`storage.delete(key)`, ошибки удаления только логируются); (4) Beat-задача `cleanup_orphan_files` еженедельно удаляет объекты без записи в БД старше 24 ч (если процесс упал между put и except). Тест с моком storage на каждую ветку.
- **Отдача — только через backend (проксирование), presigned URL в MVP не используются.** `GET /documents/{id}/download/` проверяет `download`, а с `?inline=true` (предпросмотр) — `view`. Ответ — `StreamingHttpResponse` из S3 чанками по 64 КБ, со своим `Content-Disposition` (`attachment` или `inline` для pdf/png/jpeg/gif/webp), `Content-Type` из таблицы `ALLOWED_TYPES`, `Content-Length`, `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`, `Content-Security-Policy: sandbox` для inline. Каждое скачивание и просмотр пишется в аудит. Ошибки бинарных эндпоинтов всегда JSON формата контракта §0.2 с `Content-Type: application/json`.
  - **Чтобы стриминг не съедал API:** `ATOMIC_REQUESTS=False`; права, аудит и открытие объекта S3 выполняются до начала стрима, затем соединение с БД закрывается (`connection.close()`), и поток читает только S3. gunicorn `--timeout 120`. Не больше 3 одновременных скачиваний на пользователя (Redis-счётчик `INCR`/`DECR` с TTL 300 с) → иначе `429 throttled`. nginx для этих путей — `proxy_buffering off`.
  - *Почему не presigned:* presigned-ссылку можно переслать, и до истечения TTL она работает без проверки прав. Кроме того, для presigned пришлось бы открывать MinIO наружу и согласовывать host в подписи. При 50 пользователях и лимите 50 МБ проксирование выдерживает нагрузку с ограничениями выше. Первый запасной вариант — `X-Accel-Redirect` в nginx на internal location к MinIO: API не меняется, gunicorn-поток освобождается сразу.
- **Предпросмотр на фронте:** blob создаётся только с MIME из серверного `Content-Type` и только если он из списка предпросмотра (`application/pdf`, `image/png`, `image/jpeg`, `image/gif`, `image/webp`) — никаких `text/html`. Изображения — через `<img>`, PDF — через `<iframe>` по blob-URL (атрибут `sandbox` на iframe не ставим: встроенные PDF-просмотрщики Chrome и Firefox в sandbox-iframe не работают; CSP `sandbox` из ответа к blob не применяется, поэтому защита держится на белом списке MIME). Файлы больше `preview_max_size_mb` (20 МБ) не предпросматриваются — только «Скачать». CSP SPA: `img-src 'self' blob: data:`, `frame-src 'self' blob:`.
- Один и тот же список MIME предпросмотра (`PREVIEWABLE_MIME`) используется для `can_preview` документов **и** вложений задач.
- Для `confidential` документов предпросмотр доступен уровню `view`, оригинал — только `download` и выше. На фронте для `view`-only кнопка «Скачать» не показывается, а backend возвращает 403.
- Аватары: `GET /users/{id}/avatar/` отдаётся **без авторизации** (чтобы работал `<img src>`), поэтому: throttle для анонимов 120/мин на IP; при загрузке Pillow с `MAX_IMAGE_PIXELS`, исходные байты **не сохраняются** — изображение всегда перекодируется в WebP 512×512 (метаданные EXIF отбрасываются); ответ с `Content-Type: image/webp`, `X-Content-Type-Options: nosniff`. `avatar_url` везде содержит `?v=<unix ts обновления>`, поэтому ответ кэшируется `Cache-Control: private, max-age=86400`.

## 13. Аутентификация и сессии

- `POST /auth/login/` (email + пароль). Ответ: `access` в JSON (время жизни 15 мин, фронт хранит его **только в памяти**, Zustand без persist). `refresh` ставится в cookie `crm_refresh`: HttpOnly, SameSite=Strict, Path=`/api/v1/auth/`, время жизни 7 дней. Флаг `Secure` управляется env `AUTH_COOKIE_SECURE` (`true` в prod, `false` в dev: Safari/WebKit не сохраняет Secure-cookie на `http://localhost`). Также ставится cookie `csrftoken` (не HttpOnly, `CSRF_COOKIE_SECURE` от того же env).
- `POST /auth/refresh/` и `POST /auth/logout/` используют cookie, поэтому защищены CSRF: нужен заголовок `X-CSRFToken`, совпадающий с cookie `csrftoken` (Django `csrf_protect`). `CSRF_TRUSTED_ORIGINS` из env: в dev `http://localhost:5173` (прокси Vite меняет `Host`, и без этого origin-проверка Django даёт `403 csrf_failed`), в prod `https://<домен>`. Refresh из cookie обрабатывает собственная view (штатный `TokenRefreshView` читает refresh только из тела). Logout кладёт refresh в blacklist и очищает cookie.
- **Ротация refresh с grace-окном.** Refresh-токены ротируются (`ROTATE_REFRESH_TOKENS`, `BLACKLIST_AFTER_ROTATION`). При ротации в Redis сохраняется `refresh_grace:{old_jti}` → новый refresh на **20 секунд**. Если в течение окна приходит тот же старый refresh (вторая вкладка или параллельный запрос), сервер не отвечает `401`, а выдаёт **тот же** новый refresh в cookie и свежий access. После окна старый токен — `401 refresh_invalid`. Фронт дополнительно сериализует refresh между вкладками (Web Locks API `navigator.locks.request("crm-refresh")`, рассылка нового access через `BroadcastChannel`) и при `refresh_invalid` делает **одну** повторную попытку внутри блокировки (cookie могла обновиться другой вкладкой), и только потом разлогинивает.
- Остальные запросы — `Authorization: Bearer <access>`. Пользователь с `is_active=false` отклоняется на каждом запросе (`401 account_disabled`). При деактивации все его outstanding-токены попадают в blacklist.
- При перезагрузке страницы фронт вызывает `/auth/refresh/`: если cookie валидна, приходит новый access, затем `/auth/me/`. Axios-interceptor при `401 token_invalid` делает один общий refresh (single-flight) и повторяет запрос.
- **Против перебора:** `401 account_disabled` отдаётся только после успешной проверки пароля; для несуществующего email выполняется фиктивная проверка хеша (одинаковое время ответа).
- **Rate limit:** login — 5/мин на IP; по email — 10 **неудачных** попыток в час (успешный вход счётчик сбрасывает, поэтому чужой человек не может надолго заблокировать вход, не зная пароля). Refresh — 30/мин на IP. Общий лимит для аутентифицированных — 600/мин на пользователя, аватары для анонимов — 120/мин на IP. В nginx дополнительно `limit_req` на `/api/v1/auth/login/` — 10 r/m на IP с burst 5 (`limit_req_status 429`).
- **Реальный IP за прокси.** nginx **перезаписывает** `X-Forwarded-For $remote_addr` (не дописывает, чтобы клиент не подделал цепочку) и ставит `X-Forwarded-Proto $scheme`. Django: `REST_FRAMEWORK["NUM_PROXIES"] = 1` (throttle по IP), `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")`, тот же IP берёт `AuditLog.ip` (единая функция `client_ip(request)`). gunicorn и uvicorn запускаются с `--forwarded-allow-ips` = подсеть docker-сети. В dev прокси Vite настроен с `xfwd: true`.
- Пароль — Django PBKDF2, валидаторы: минимум 10 символов, не числовой, не распространённый, не похожий на атрибуты пользователя. Пароль новому пользователю задаёт администратор (временный, флаг `must_change_password`). Пока флаг стоит, разрешены только: `POST /auth/refresh/`, `POST /auth/logout/`, `GET` и `PATCH /auth/me/`, `POST /auth/change-password/`, `POST /auth/ws-ticket/`, `GET /organization/`, `GET /health/`, `GET /users/{id}/avatar/`. Все остальные отвечают `403 password_change_required`.

## 14. Идемпотентность POST

Заголовок `Idempotency-Key: <uuid>` принимают: `POST /tasks/`, `POST /tasks/{id}/comments/`, `POST /tasks/{id}/attachments/`, `POST /documents/upload/`, `POST /documents/{id}/versions/`, `POST /calendar/events/`. Для `POST /tasks/` заголовок обязателен (`400 idempotency_key_required`), для остальных — желателен. Фронт генерирует ключ один раз на открытие формы и переиспользует его при повторной отправке или ретрае.

Логика (ключ — `(user, endpoint, key)`):
1. Перед действием ищем сохранённый ключ. Найден и `request_hash` совпадает — возвращаем сохранённый ответ с тем же статусом и заголовком `Idempotent-Replayed: true`. Hash отличается — `409 idempotency_conflict`.
2. Не найден — в **той же** `transaction.atomic()`, что и действие, первой операцией вставляем строку IdempotencyKey (без ответа), выполняем действие и в конце записываем ответ в эту строку. Параллельный дубль блокируется на уникальном индексе до коммита первой транзакции, получает `IntegrityError` и отдаёт replay (шаг 1). Если блокировка дольше `lock_timeout` (10 с, `SET LOCAL lock_timeout`) — `409 request_in_progress`.
3. Если действие упало или вернуло не-2xx, транзакция откатывается вместе с ключом: «зависших» ключей нет, а исправленную форму можно отправить с тем же ключом. Сохраняются **только 2xx**.
4. Для multipart hash считается по полям формы и sha256 файла (sha256 считается за один проход, §12). S3-объект пишется до транзакции (§12): у проигравшего дубля он удаляется в `except`.

## 15. Единые API-соглашения (кратко, детали в контракте)
- Префикс `/api/v1/`. JSON, `snake_case`. Единый формат ошибок `{"error": {"code", "message", "details"}}`, его даёт собственный `EXCEPTION_HANDLER`. `details` — **плоский** объект с точечными путями (`"grants.0.level"`, `"co_assignee_ids.1"`), handler разворачивает вложенные ошибки DRF. Ошибки уровня прокси (413, 429, 502–504) nginx тоже отдаёт в этом формате.
- Пагинация `?page=&page_size=` (по умолчанию 25, максимум 100). `page` за последней страницей — `200` с пустым `results` (а не 404). Сортировка `?ordering=`. Поиск `?search=`. Фильтры через django-filter.
- **N+1:** счётчики (`comments_count`, `attachments_count`, `co_assignees_count`, `documents_count`) — через `Subquery` (а не несколько `Count` в одном запросе, иначе JOIN умножает строки); `UserShort` — `select_related("profile__department")`. Тест на число запросов обязателен для списков: tasks, board, documents, users, users/lookup, calendar, notifications, departments, audit.
- OpenAPI: `/api/schema/` и Swagger `/api/docs/` (в prod — только для `is_staff`).
- `GET /api/v1/health/` без авторизации проверяет БД и Redis.

## 16. Развёртывание

Сервисы `docker-compose.yml` (dev): `db` (postgres:16), `redis` (redis:7), `minio` + `minio-init` (создаёт bucket через `mc`), `mailpit`, `backend` (runserver :8000), `asgi` (uvicorn --reload :8001), `worker` (celery worker), `beat` (celery beat), `frontend` (vite dev :5173, проксирует `/api` → backend и `/ws` → asgi; `CHOKIDAR_USEPOLLING` для Windows).

Сервисы `docker-compose.prod.yml`: `nginx` (единственный открытый наружу: 80/443; отдаёт собранный фронт, проксирует `/api/`, `/admin/`, `/static/` → backend, `/ws/` → asgi с Upgrade-заголовками; HTTPS через Let's Encrypt/certbot; HSTS), `backend` (gunicorn gthread `-w 4 --threads 8 --timeout 120 --forwarded-allow-ips=<docker subnet>`, при старте выполняет `migrate` и `collectstatic`), `asgi` (uvicorn, 2 воркера, `--ws-ping-interval 20 --ws-ping-timeout 30 --proxy-headers --forwarded-allow-ips=<docker subnet>`), `worker` (concurrency 4), `beat` (один экземпляр, schedule в volume), `db`, `redis` (AOF включён), `minio`, `backup`. Все сервисы с `restart: unless-stopped` и healthcheck. Секреты — только в `.env` на сервере.

**Соединения с PostgreSQL:** gunicorn до 32 потоков + uvicorn 2 воркера (пул потоков `database_sync_to_async`) + celery 4 + beat — `max_connections=100` с запасом, `CONN_MAX_AGE=60`, `CONN_HEALTH_CHECKS=True`.

**nginx и JSON-ошибки:** `client_max_body_size = FILE_MAX_SIZE_MB + 5m`; `error_page 413` → JSON `{"error":{"code":"file_too_large",...}}`; `error_page 502 503 504` → JSON `service_unavailable`; `limit_req_status 429` + JSON `throttled`. Все с `Content-Type: application/json`. Таймаут для экспорта отчётов (`/api/v1/reports/`) — `proxy_read_timeout 60s`.

**Резервное копирование** (контейнер `backup` с cron):
- ежедневно в 02:00 — `pg_dump -Fc` и `mc mirror` bucket'а;
- шифрование `age` (публичный ключ в env, приватный хранится вне сервера);
- выгрузка на внешнее S3-хранилище (`rclone`), хранение: 14 ежедневных и 8 еженедельных копий;
- `deploy/backup/restore.sh` и еженедельный `restore-check` (восстановление в временную БД, проверка `SELECT count(*)` по ключевым таблицам, отчёт в лог).

## 17. Нефункциональные требования и как они обеспечиваются
| Требование | Как |
|---|---|
| 50 одновременных пользователей, p95 < 500 мс | индексы из §5; `select_related`/`prefetch_related` во всех списках (тест на число запросов `django_assert_max_num_queries`); кэш dashboard; gunicorn gthread. Проверка — Locust-сценарий на 50 пользователей (`loadtest/`), критерий p95 < 500 мс на списках и деталях |
| Доступность 99,5% | restart-политики, healthcheck, ежедневные бэкапы, проверенное восстановление. Отказоустойчивость одного VPS ограничена, это осознанно для MVP |
| Поиск и фильтры без задержек | индексы, `icontains` по title/description при объёме < 100 тыс. строк; `pg_trgm` — когда понадобится |
| Настраиваемый лимит файлов | `FILE_MAX_SIZE_MB` и nginx `client_max_body_size` |
| Браузеры Chrome, Firefox, Edge, Safari; мобильные | Vite build target `es2020`, адаптивная вёрстка (sidebar сворачивается в drawer, на мобильных — карточки вместо таблиц) |
| Русский язык, кыргызский позже | i18n-словарь на фронте; backend-сообщения на русском, а машинные `code` — для фронта |
| Часовой пояс организации | §4 |
| Безопасность (§10 ТЗ) | HTTPS + HSTS; PBKDF2; JWT 15 мин + ротация refresh; RBAC + `visible_to`; CSRF для cookie-эндпоинтов; проверка файлов; ORM без raw SQL (raw только параметризованный); React экранирует вывод, `dangerouslySetInnerHTML` запрещён; CSP в nginx (`default-src 'self'`); throttling; аудит; секреты в `.env` |
| Тесты разграничения доступа | обязательный набор `tests/test_access_matrix.py` в каждом app: для каждой роли проверяется список, деталь чужого объекта (404), действие без права (403) |

## 18. Ключевые решения и причины
1. **Модульный монолит Django**, один репозиторий и одна БД — так требует ТЗ §5, и это соразмерно 50 пользователям. Отдельный Node-сервис не нужен: realtime закрывает Channels.
2. **UUID PK везде** вместо int-PK плюс отдельного public UUID. Это проще и исключает утечку счётчиков. `Task.number` нужен только для отображения.
3. **Одна роль на пользователя + supervised_departments + функциональные гранты на категории и документы** вместо M2M ролей. Права предсказуемы, а ТЗ закрыто: «IT не видит зарплатные», «бухгалтерия не видит судебные».
4. **Видимость в одной точке** (`visible_to` + `404` для невидимого) — защита от IDOR.
5. **Отдача файлов через backend**, MinIO закрыт — см. §12.
6. **Access-токен в памяти, refresh в HttpOnly SameSite=Strict cookie + CSRF**. XSS не может украсть refresh, CSRF закрыт.
7. **WS-тикеты и WS как канал «подсказок»** — права не дублируются в consumers.
8. **Напоминания идемпотентны за счёт уникальных ограничений БД**, а не флагов, — это надёжно при ретраях и параллельных воркерах.
9. **Отчёты по TaskHistory** — так требует ТЗ («на реальных событиях»).
10. **Синхронный экспорт** — объёмы малы. Если объёмы вырастут, переход на Celery-задачу и скачивание по ссылке не меняет UI-сценарий.
11. **Projects и согласование документов — вне MVP** (ТЗ §15).
12. **Node 22 LTS вместо 20** — Node 20 вышел из поддержки (апрель 2026).
13. **Ранги ролей** поверх разрешений — `users.manage` не даёт власти над равными и старшими (защита от эскалации).
14. **Один WS-канал `/ws/notifications/`** вместо трёх из ТЗ §7 — те же сценарии событиями, группы `user_<id>` и `dept_<id>` (§9).
15. **Уведомления создаются в бизнес-транзакции**, сайд-эффекты — `on_commit` и только для реально вставленных строк.
16. **Refresh с grace-окном 20 с** — несколько вкладок не выбивают пользователя.
17. **Сокращение API до 79 эндпоинтов** (было 91): данные, нужные всегда вместе, отдаются в детали (вложения задачи, версии документа), история документа и история прав — срезы `/audit/`, отчёт по сотруднику — `/users/{id}/stats/`. Требования ТЗ §14 (включая экспорт XLSX и PDF) сохранены.
