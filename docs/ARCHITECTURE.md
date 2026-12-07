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
                     state_machine.py, services.py, consumers.py (WS задачи)
    documents/       DocumentCategory, CategoryAccess, Document, DocumentVersion, DocumentAccess, DocumentTaskLink
    calendar_events/ CalendarEvent, EventParticipant, EventReminder
    notifications/   Notification, dispatch (in-app + WS + email), consumers.py (WS уведомлений)
    reports/         без моделей: dashboard, отчёты, экспорт, consumers.py (WS dashboard)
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

### 5.2 accounts
**Role**: `code` unique (`super_admin`, `director`, `deputy_director`, `department_head`, `employee`, `observer`), `name`, `description`, `permissions` M2M Permission (это таблица `role_permissions`). Роли системные: их создаёт data-миграция, создавать или удалять роли через API нельзя.

**Permission**: `codename` unique, `name`, `description`. Это функциональные разрешения, перечень в §7.2. Создаются data-миграцией.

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

Если `department.head` не задан, руководителем для уведомлений считается `manager`.

### 5.4 tasks
**Task** (SD)
| Поле | Тип | Примечание |
|---|---|---|
| number | bigint unique | из sequence, только для отображения |
| title | varchar(255) | |
| description | text | до 20 000 символов, plain text/markdown; на фронте рендерится без HTML |
| department | FK Department PROTECT | отдел-исполнитель |
| source_department | FK Department null | отдел постановщика на момент создания. Если отличается от `department`, это межотдельное поручение |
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
| started_at, submitted_at, completed_at | timestamptz null | последние значения; полная история — в TaskHistory |
| first_overdue_at | timestamptz null | ставится Celery, когда задача впервые просрочена |

Индексы: `department`, `assignee`, `status`, `deadline`, `created_at`, `(department, status)`, `(assignee, status)`, частичный индекс `remind_at WHERE status IN (assigned, in_progress, on_review) AND is_deleted = false`.
Ограничения: `CHECK complexity BETWEEN 1 AND 5`, `CHECK quality_score BETWEEN 1 AND 5`, `CHECK status <> 'assigned' OR (assignee IS NOT NULL AND deadline IS NOT NULL)`.

**Вычисляемое поле `is_overdue`** = `deadline < now() AND status IN (new, assigned, in_progress, on_review)`. Приостановленные задачи (`paused`) просроченными не считаются. Фильтр `?overdue=true` строится этим же выражением.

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
| created_at | timestamptz, индекс |

Индексы: `(task, created_at)`, `(event, created_at)`, `(actor, created_at)`. Отчёты считаются по этой таблице (§10).

**TaskAttachment** (SD): `task` FK, `uploaded_by` FK, `storage_key`, `original_filename` varchar(255), `mime_type`, `size` bigint, `sha256` char(64).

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
| tags | ArrayField(varchar(50)), не больше 10, GIN-индекс |
| confidentiality | enum `internal/department/confidential` |
| owner | FK User PROTECT |
| current_version | FK DocumentVersion null |
| is_archived | bool, `archived_at`, `archived_by` |
| linked_tasks | M2M Task through `DocumentTaskLink(document, task, linked_by, created_at)` |

Индексы: `department`, `category`, `created_at`, `(is_deleted, is_archived)`, GIN `tags`.

**DocumentVersion** (неизменяемая): `document` FK, `version` int, `storage_key`, `original_filename`, `mime_type`, `size`, `sha256`, `comment` varchar(500), `uploaded_by`, `created_at`; `unique(document, version)`.

**DocumentAccess** (права на конкретный документ): `document` FK, `user` FK, `level` enum `view/download/edit/manage`, `granted_by`, `created_at`; `unique(document, user)`.

### 5.6 calendar_events
**CalendarEvent** (SD): `title`, `description`, `event_type` enum `meeting/event/other`, `start_at`, `end_at` (`CHECK end_at >= start_at`), `all_day` bool, `location` varchar(255), `organizer` FK User, `department` FK null, `visibility` enum `participants/department/organization`, `remind_minutes_before` int null (default 30). Индексы: `start_at`, `end_at`, `department`, `organizer`.
**EventParticipant**: `event` FK, `user` FK; `unique(event, user)`.
**EventReminder**: `event` FK, `user` FK, `start_at_snapshot`; `UniqueConstraint(event, user, start_at_snapshot)`.

### 5.7 notifications
**Notification**: `recipient` FK User, `type` enum (§8.1), `title` varchar(255), `body` text, `payload` JSONB (например `{"task_id": "...", "task_number": 42}`), `is_read`, `read_at`, `dedup_key` varchar(200) null, `created_at`. Индексы: `(recipient, is_read, created_at)`. `UniqueConstraint(recipient, dedup_key)`, если `dedup_key` не null.

### 5.8 audit
**AuditLog** (только добавление; `save()` для существующей записи и `delete()` бросают исключение; в admin — только чтение)
| Поле | Тип |
|---|---|
| actor | FK User null SET_NULL |
| actor_email | varchar(254) — снимок на момент действия |
| action | varchar(64), индекс (перечень в §11) |
| object_type | varchar(64) (`task`, `document`, `user`, …) |
| object_id | varchar(64) null |
| object_repr | varchar(255) |
| changes | JSONB (`{"field": [old, new]}` или контекст) |
| ip | inet null; user_agent varchar(255) |
| created_at | индекс |

Индексы: `(actor, created_at)`, `(object_type, object_id)`, `(action, created_at)`.

### 5.9 common
**IdempotencyKey**: `user` FK, `key` varchar(64), `endpoint` varchar(200), `request_hash` char(64), `response_status` smallint, `response_body` JSONB, `created_at`; `unique(user, key)`. TTL 24 ч, удаляются ежедневной задачей Beat.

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
- **Менеджер задачи** — пользователь с разрешением `tasks.manage`, у которого `task.department` входит в управляемые отделы (§7.3): super_admin, director, deputy_director со своей областью, department_head своего отдела.
- **Исполнитель** — `task.assignee`.
- **Проверяющий** — `task.reviewer`.
- **Постановщик** — `task.creator`.
- **Участник** — исполнитель, соисполнитель, наблюдатель, постановщик, проверяющий.

### 6.2 Переходы
| Действие (`action`) | Из | В | Кто может | Обязательно в запросе |
|---|---|---|---|---|
| (assign) `POST /assign/` | `new`, `assigned` | `assigned` | менеджер | `assignee_id`, `deadline` (если ещё не задан) |
| `start` | `assigned` | `in_progress` | исполнитель, менеджер | — |
| `submit` | `in_progress` | `on_review` | исполнитель, соисполнитель | `comment` — необязателен |
| `complete` | `in_progress` | `done` | исполнитель — только если `requires_review=false`; менеджер — всегда | — |
| `approve` | `on_review` | `done` | проверяющий или менеджер, но не исполнитель этой задачи (если только исполнитель не director/super_admin) | `quality_score` — необязателен |
| `return` | `on_review` | `in_progress` | проверяющий, менеджер | `reason` |
| `pause` | `assigned`, `in_progress` | `paused` | менеджер | `reason` |
| `resume` | `paused` | `status_before_pause` | менеджер | — |
| `reject` | `new`, `assigned` | `rejected` | менеджер | `reason` |
| `cancel` | `new`, `assigned`, `in_progress`, `on_review`, `paused` | `cancelled` | менеджер; постановщик — только из `new` | `reason` |
| `reopen` | `done`, `rejected` | `in_progress` (из `done`) / `new` (из `rejected`) | менеджер | `reason` |

`cancelled` — терминальный статус. Если менеджер назначает задачу на самого себя, `requires_review` по умолчанию `false`.

### 6.3 Создание задачи
- Менеджер может создать задачу в управляемом отделе и сразу назначить её (если `assignee_id` и `deadline` переданы, задача создаётся в статусе `assigned`). Исполнитель должен быть активным сотрудником этого отдела. Соисполнители могут быть из любого отдела.
- **Межотдельное поручение:** любой сотрудник (кроме observer) с правом `tasks.create` может создать задачу в любом отделе **без исполнителя**. Задача создаётся в статусе `new`, начальник целевого отдела получает уведомление `request_received` и сам назначает ответственного. Постановщик автоматически становится наблюдателем.
- Сотрудник может создать задачу в своём отделе только на себя (личная задача, `requires_review=false`).

### 6.4 Реализация
- `tasks/state_machine.py` — декларативная таблица `TRANSITIONS = {action: (from_statuses, to_status, policy_fn, required_fields)}`. Единственная точка входа — `services.transition(task, action, actor, **data)`.
- Сервис работает в `transaction.atomic()` и берёт `select_for_update()` на задачу. Затем проверяет допустимость перехода и права, меняет статус и `*_at`, пишет TaskHistory(`status_changed`) и AuditLog. Уведомления и WS-события ставятся через `transaction.on_commit`.
- Запрос может передать `expected_status`. Если текущий статус другой, ответ — `409 status_conflict` (защита от гонки двух вкладок).
- Недопустимый переход — `409 invalid_transition`; переход, на который нет прав, — `403 permission_denied`.
- В ответе детали задачи всегда есть `allowed_actions` — список действий, доступных текущему пользователю прямо сейчас (из той же таблицы). Фронт рисует кнопки по нему.
- Если в PATCH меняется `deadline`, поле `deadline_change_reason` обязательно (иначе `400`). Пишется TaskHistory(`deadline_changed`), пересчитывается `remind_at`, исполнитель получает уведомление `task_deadline_changed`.
- Смена исполнителя пишет TaskHistory(`assigned`, old → new). Новый исполнитель получает `task_assigned`, прежний — `task_unassigned`.

## 7. Роли, права, видимость

### 7.1 Роли
| Роль (`code`) | Область видимости задач | Управление |
|---|---|---|
| `super_admin` | вся организация | пользователи, роли, отделы, настройки, категории; задачи — как менеджер; документы — всё, кроме `confidential` без явного гранта |
| `director` | вся организация | всё по бизнес-данным, включая конфиденциальные документы; отчёты, аудит |
| `deputy_director` | `supervised_departments` | менеджер задач в своих отделах; отчёты по своим отделам |
| `department_head` | свой отдел (`Department.head = user` или `profile.department`); плюс `supervised_departments` только на чтение | менеджер задач своего отдела; документы своего отдела уровня `internal` и `department` |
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
| `reports.view` | | ✓ | ✓ | ✓ | | |
| `reports.export` | | ✓ | ✓ | ✓ | | |
| `audit.view` | ✓ | ✓ | | | | |
| `dashboard.org` (dashboard по организации или отделу) | ✓ | ✓ | ✓ | ✓ | | ✓ |

Начальник отдела строит отчёты только по своему отделу (это фильтр по области видимости). Сотрудник видит свою статистику в профиле (`/users/{id}/stats/`) и личный dashboard.

Разрешение проверяется как «роль даёт codename» **и** «объект входит в область видимости». Матрицу super_admin меняет через `PUT /roles/{code}/permissions/` (пишется в аудит). Права кэшируются в Redis на 5 минут, ключ `perm:{user_id}:{role_version}`. При изменении роли или матрицы кэш сбрасывается.

### 7.3 Область видимости (`accounts/scopes.py`)
Все списки и детали строятся **только** через эти функции. Этим выполняется требование ТЗ «нельзя получить конфиденциальный документ, изменив ID в URL»: объект вне области видимости даёт `404`.
- `managed_department_ids(user)` — отделы, где пользователь менеджер: все (super_admin/director), supervised (deputy), свой (head), пусто (employee/observer).
- `visible_department_ids(user)` = managed ∪ supervised (для head и observer) ∪ (все, если `dashboard.org` и роль director/super_admin).
- `Task.objects.visible_to(user)` = не удалена и (`department ∈ visible_department_ids` или пользователь — creator/assignee/reviewer/TaskMember).
- `Document.objects.visible_to(user)` и `document_access_level(user, doc)` — §7.4.
- `CalendarEvent.objects.visible_to(user)` = organizer или участник, или `visibility=organization`, или (`visibility=department` и (`department` — отдел пользователя или входит в `visible_department_ids`)).
- `User.objects.visible_to(user)` — активные и неактивные сотрудники организации доступны всем, у кого есть `users.view` (это справочник). Чувствительные поля (`phone`, `hire_date`, история прав) видны только себе, менеджерам отдела сотрудника и тем, у кого есть `users.manage`.

Правило ответа: объект невидим → `404 not_found`. Объект видим, но действие запрещено → `403 permission_denied`.

### 7.4 Доступ к документам
Уровни: `view` (метаданные, версии, предпросмотр) < `download` (скачивание оригинала) < `edit` (новые версии, метаданные, теги, привязка к задачам) < `manage` (настройка доступа, архив, удаление).

`document_access_level(user, doc)` — максимум из следующих источников:
1. `doc.owner == user` → `manage`.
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

`Document.objects.visible_to(user)` реализуется одним SQL-запросом (`Q`-выражения и `Exists` по DocumentAccess/CategoryAccess), без перебора в Python. Это же правило используется в `/search/`, в рассылке уведомлений `document_uploaded` и в выдаче файлов.

### 7.5 История изменения прав
Каждое изменение роли, `supervised_departments`, `is_active`, DocumentAccess, CategoryAccess и матрицы ролей пишется в AuditLog (`user.role_changed`, `user.scope_changed`, `user.deactivated`, `user.activated`, `document.access_changed`, `category.access_changed`, `role.permissions_changed`) со старым и новым значением. `GET /users/{id}/access-history/` — выборка из AuditLog по пользователю.

## 8. Уведомления и фоновые задачи

### 8.1 Типы уведомлений
| type | Когда | Получатели | Email |
|---|---|---|---|
| `task_assigned` | назначен исполнитель или соисполнитель | исполнитель, соисполнители | ✓ |
| `task_unassigned` | исполнителя сняли | прежний исполнитель | |
| `request_received` | создано поручение в отдел без исполнителя | начальник отдела (если его нет — менеджеры отдела) | ✓ |
| `task_deadline_changed` | дедлайн изменён | исполнитель, соисполнители | ✓ |
| `task_comment` | новый комментарий | участники задачи, кроме автора | |
| `task_deadline_soon` | ~24 ч до дедлайна (§8.2) | исполнитель, соисполнители | ✓ |
| `task_overdue` | дедлайн прошёл | исполнитель, начальник отдела, проверяющий | ✓ |
| `task_review_requested` | `submit` | проверяющий | ✓ |
| `task_returned` | `return` | исполнитель | ✓ |
| `task_status_changed` | `approve`, `reject`, `cancel`, `pause`, `resume`, `reopen` | исполнитель, постановщик, наблюдатели (кроме автора действия) | |
| `document_uploaded` | новый документ или новая версия | пользователи с доступом ≥ `view`, кроме загрузившего; для `internal` — только сотрудники отдела документа и наблюдатели связанных задач (чтобы не рассылать всем 50 людям) | |
| `event_invited` | приглашение на событие | участники | ✓ |
| `event_reminder` | за `remind_minutes_before` до начала | участники и организатор | |

**Доставка:** `notifications.services.notify(recipients, type, title, body, payload, dedup_key=None)`. Функция вызывается внутри `transaction.on_commit`. Она массово создаёт Notification (`bulk_create(ignore_conflicts=True)`, защита через dedup_key), отправляет событие `notification.created` в WS-группу `user_<id>` и ставит Celery-задачу `send_email_notification`, если тип помечен «Email» и у получателя `email_notifications=true`. Email отправляется с 3 повторами и экспоненциальной задержкой. Ошибка отправки email не ломает основную операцию.

### 8.2 Напоминания и просрочки (Celery Beat)
| Задача Beat | Расписание | Что делает |
|---|---|---|
| `tasks.send_deadline_reminders` | каждые 5 мин | задачи с `status ∈ (assigned, in_progress, on_review)`, `remind_at <= now < deadline` |
| `tasks.mark_overdue` | каждые 5 мин | задачи с `deadline <= now`, открытые (не `paused`) |
| `calendar_events.send_event_reminders` | каждые 5 мин | события с `start_at - remind_minutes_before <= now < start_at` |
| `notifications.cleanup` | ежедневно 03:00 | удаляет прочитанные уведомления старше 180 дней |
| `common.cleanup_idempotency_keys` | ежедневно 03:10 | удаляет ключи старше 24 ч |

**Расчёт `remind_at` с учётом рабочего времени** (`organizations/working_time.py`). Время переводится в пояс организации, `candidate = deadline − 24 ч`. Если `candidate` приходится на нерабочий день (не входит в `working_days` или есть в `Holiday`), он переносится на `workday_start` ближайшего предыдущего рабочего дня. Если `candidate` позже `workday_end` — на `workday_end` того же дня, если раньше `workday_start` — на `workday_end` предыдущего рабочего дня. Если `remind_at` уже в прошлом в момент установки дедлайна (дедлайн меньше чем через 24 ч), напоминание не шлём: исполнитель и так получает `task_assigned` или `task_deadline_changed` со сроком. `remind_at` пересчитывается при изменении дедлайна, а также при изменении праздников или настроек организации (Celery-задача `recalculate_remind_at`).

**Идемпотентность.** Каждая задача Beat в одной транзакции делает: `INSERT INTO task_reminder (task, kind, deadline_snapshot) ... ON CONFLICT DO NOTHING RETURNING id` (через `bulk_create(ignore_conflicts=True)` с последующей проверкой созданных строк или через `get_or_create`). Уведомление отправляется **только** если вставка прошла. Поэтому повторный запуск, параллельные воркеры или ретрай не дублируют напоминания. При смене дедлайна меняется `deadline_snapshot`, и напоминание для нового срока отправится снова. В Notification дополнительно ставится `dedup_key = "deadline_soon:{task_id}:{deadline_iso}"`. Для событий аналогично работает `EventReminder(event, user, start_at_snapshot)`. Дополнительно задачи Beat защищены Redis-lock (`cache.add(lock_key, ttl=240)`), чтобы два запуска не работали одновременно. Это оптимизация, корректность обеспечивают уникальные ограничения.

`mark_overdue` при первой просрочке ставит `first_overdue_at`, пишет TaskHistory(`overdue`, actor=null) и рассылает `task_overdue` (TaskReminder kind=`overdue`). Если дедлайн продлили и задача снова просрочилась, это новый `deadline_snapshot`, и уведомление уходит снова.

## 9. WebSocket (Django Channels)

- Отдельный процесс `asgi` (uvicorn `config.asgi:application`), nginx проксирует на него `/ws/`. Channel layer — `channels_redis` (Redis db 2).
- **Аутентификация.** Перед подключением фронт вызывает `POST /api/v1/auth/ws-ticket/` и получает одноразовый тикет (случайный, 32 байта, хранится в Redis 30 с), затем подключается по `wss://host/ws/...?ticket=<t>`. Middleware `TicketAuthMiddleware` удаляет тикет из Redis (`GETDEL`) и кладёт пользователя в `scope`. Без валидного тикета соединение закрывается с кодом `4401`. Почему не JWT в query: access-токен попадал бы в логи nginx и жил бы 15 минут, а тикет одноразовый и живёт 30 секунд.
- **Каналы.** `/ws/notifications/` (группа `user_<id>`), `/ws/tasks/<uuid>/` (группа `task_<id>`; при подключении проверяется `Task.objects.visible_to(user)`, иначе закрытие с кодом `4404`), `/ws/dashboard/` (только для `dashboard.org`; группа `dashboard`). Формат сообщений — в `api-contract.md` §14.
- **Принцип: WS несёт события и подсказки, а не данные с правами.** Сообщения содержат id и минимальные поля. Фронт по событию инвалидирует нужные TanStack Query-ключи и перезапрашивает REST. Поэтому правила видимости реализованы в одном месте (REST). Исключение — `notification.created`: уведомление адресное и отправляется целиком.
- Все изменения идут через REST. От клиента сервер принимает только `{"type":"ping"}` и отвечает `pong`. Через 30 секунд без ping соединение закрывается сервером. Фронт переподключается с экспоненциальной задержкой (1 → 30 с) и при переподключении получает новый тикет.
- При деактивации пользователя в группу `user_<id>` отправляется `session.revoked`, и consumer закрывает соединение.

## 10. Отчёты и dashboard

- Строятся по **событиям**, а не только по текущему статусу. «Завершено за период» — задачи, у которых есть TaskHistory(`status_changed`, new_value=`done`) в периоде и которые не переоткрыты на конец периода. «Просрочено за период» — TaskHistory(`overdue`) в периоде. «Создано» — `created` в периоде. «Среднее время выполнения» — среднее от (`done` − первое `assigned`) по задачам, завершённым в периоде, в часах. «Вовремя» — доля завершённых, у которых момент `done` ≤ `deadline` на тот момент.
- **Оценка производительности отделена от количества** (ТЗ §3.3). Для сотрудника считаются отдельно: `completed_count`, `completed_weighted` (сумма `complexity`, пустое значение считается как 1), `on_time_rate`, `avg_quality` (среднее `quality_score`, пустые не учитываются), `avg_completion_hours`. Сводный «рейтинг» в MVP не вычисляется: такая формула — управленческое решение заказчика (см. discussion).
- **Загруженность** (`workload`): по каждому сотруднику — число открытых задач, из них `critical`/`high`, просроченные, ближайший дедлайн, `load_points` = сумма `complexity` открытых задач.
- Область видимости в отчётах: director/super_admin — все отделы, deputy — свои, head — свой отдел. Фильтры: `date_from`, `date_to` (даты в поясе организации, интервал включительный), `department`. По умолчанию — текущий месяц.
- Экспорт выполняется синхронно (данных мало, это до 50 строк по сотрудникам). XLSX — openpyxl, CSV — UTF-8 с BOM и разделителем `;` (чтобы Excel открывал кириллицу), PDF — WeasyPrint из HTML-шаблона со шрифтом DejaVu Sans. Каждый экспорт пишется в аудит (`report.exported`).
- Агрегаты dashboard кэшируются в Redis на 60 с по ключу (пользовательская область видимости, период, отдел). При событиях задач кэш сбрасывается, а в `/ws/dashboard/` отправляется `dashboard.invalidate`.

## 11. Аудит

`audit.services.log(action, obj=None, actor=None, changes=None, request=None)`. Middleware кладёт ip и user-agent в contextvar. Аудит пишется в той же транзакции, что и действие.

Журналируемые действия (минимальный набор):
- `auth.login`, `auth.login_failed`, `auth.logout`, `auth.password_changed`, `auth.password_reset_by_admin`;
- `user.created`, `user.updated`, `user.role_changed`, `user.scope_changed`, `user.deactivated`, `user.activated`;
- `role.permissions_changed`, `department.created`, `department.updated`, `org.updated`, `holiday.created`, `holiday.deleted`;
- `task.created`, `task.updated`, `task.assigned`, `task.status_changed`, `task.deleted`, `task.attachment_downloaded`;
- `document.created`, `document.version_uploaded`, `document.updated`, `document.viewed` (preview), `document.downloaded`, `document.access_changed`, `document.archived`, `document.unarchived`, `document.deleted`, `category.created`, `category.updated`, `category.access_changed`;
- `report.exported`, `audit.exported` (вне MVP).

Записи аудита неизменяемы. Хранятся бессрочно (при 50 пользователях это порядка 1 млн строк в год, проблем нет). Доступ к журналу — `audit.view`.

## 12. Файлы (MinIO / S3)

- `django-storages` S3Boto3Storage, приватный bucket `crm-files`, `AWS_S3_ENDPOINT_URL=http://minio:9000`, `AWS_DEFAULT_ACL=None`, `querystring_auth` не используется. MinIO доступен только во внутренней docker-сети.
- **Ключи:** `documents/<document_id>/<version_id>`, `tasks/<task_id>/attachments/<attachment_id>`, `avatars/<user_id>/<uuid>`. Исходное имя файла в ключ не попадает и хранится в БД.
- **Загрузка:** multipart в Django. Проверки:
  - размер ≤ `FILE_MAX_SIZE_MB` (env, default 50; для аватаров — 5 МБ); nginx `client_max_body_size` = лимит + 5 МБ;
  - расширение из белого списка: `pdf, doc, docx, xls, xlsx, ppt, pptx, odt, ods, txt, csv, rtf, png, jpg, jpeg, gif, webp, zip, 7z`;
  - MIME по содержимому (`python-magic`, первые 2 КБ) должен соответствовать расширению;
  - изображения дополнительно открываются через Pillow (`verify()`);
  - SVG и HTML запрещены (риск XSS).
  
  При ошибке ответ — `413 file_too_large` или `415 unsupported_file_type`. Считается sha256. Файл пишется в S3, затем метаданные пишутся в БД в одной транзакции. Если транзакция упала, объект в S3 удаляется (компенсация в `on_rollback` через try/except).
- **Отдача — только через backend (проксирование), presigned URL в MVP не используются.** `GET /documents/{id}/download/` проверяет `download`, `GET /documents/{id}/preview/` проверяет `view`. Ответ — `StreamingHttpResponse` из S3 чанками по 64 КБ, со своим `Content-Disposition` (`attachment` или `inline` для pdf/png/jpeg/gif/webp), `Content-Type` из БД, `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`, `Content-Security-Policy: sandbox` для inline. Каждое скачивание и просмотр пишется в аудит.
  - *Почему не presigned:* presigned-ссылку можно переслать, и до истечения TTL она работает без проверки прав. Кроме того, для presigned пришлось бы открывать MinIO наружу и согласовывать host в подписи. При 50 пользователях и лимите 50 МБ проксирование через gunicorn gthread-воркеры (4 воркера × 8 потоков) нагрузку выдерживает. Если понадобится, позже можно перейти на `X-Accel-Redirect` в nginx без изменения API.
- Для `confidential` документов предпросмотр доступен уровню `view`, оригинал — только `download` и выше. На фронте для `view`-only кнопка «Скачать» не показывается, а backend возвращает 403.
- Аватары: `GET /users/{id}/avatar/` доступен любому аутентифицированному пользователю, `Cache-Control: private, max-age=3600`.

## 13. Аутентификация и сессии

- `POST /auth/login/` (email + пароль). Ответ: `access` в JSON (время жизни 15 мин, фронт хранит его **только в памяти**, Zustand без persist). `refresh` ставится в cookie `crm_refresh`: HttpOnly, Secure (в prod), SameSite=Strict, Path=`/api/v1/auth/`, время жизни 7 дней. Также ставится cookie `csrftoken` (не HttpOnly).
- `POST /auth/refresh/` и `POST /auth/logout/` используют cookie, поэтому защищены CSRF: нужен заголовок `X-CSRFToken`, совпадающий с cookie `csrftoken` (Django `csrf_protect`). Refresh-токены ротируются (`ROTATE_REFRESH_TOKENS`, `BLACKLIST_AFTER_ROTATION`). Logout кладёт refresh в blacklist и очищает cookie.
- Остальные запросы — `Authorization: Bearer <access>`. Пользователь с `is_active=false` отклоняется на каждом запросе (`401 account_disabled`). При деактивации все его outstanding-токены попадают в blacklist.
- При перезагрузке страницы фронт вызывает `/auth/refresh/`: если cookie валидна, приходит новый access, затем `/auth/me/`. Axios-interceptor при `401 token_invalid` делает один общий refresh (single-flight) и повторяет запрос.
- **Rate limit:** login — 5/мин на IP и 10/час на email (DRF ScopedRateThrottle + собственный throttle по email), refresh — 30/мин на IP. Общий лимит для аутентифицированных — 600/мин на пользователя. В nginx дополнительно `limit_req` на `/api/v1/auth/` — 10 r/m на IP с burst 5. Неудачный вход пишется в аудит (`auth.login_failed`, email в `changes`).
- Пароль — Django PBKDF2, валидаторы: минимум 10 символов, не числовой, не распространённый, не похожий на атрибуты пользователя. Пароль новому пользователю задаёт администратор (временный, флаг `must_change_password`; при входе фронт ведёт на смену пароля, остальные эндпоинты кроме `/auth/*` отвечают `403 password_change_required`).

## 14. Идемпотентность POST

Заголовок `Idempotency-Key: <uuid>` принимают: `POST /tasks/`, `POST /tasks/{id}/comments/`, `POST /tasks/{id}/attachments/`, `POST /documents/upload/`, `POST /documents/{id}/versions/`, `POST /calendar/events/`. Для `POST /tasks/` заголовок обязателен (`400 idempotency_key_required`), для остальных — желателен. Фронт генерирует ключ один раз на открытие формы и переиспользует его при повторной отправке или ретрае.

Логика: `(user, key)` найден и `request_hash` совпадает — возвращается сохранённый ответ с тем же статусом и заголовком `Idempotent-Replayed: true`. Hash отличается — `409 idempotency_conflict`. Ключ найден, но ответа ещё нет (параллельный запрос) — `409 request_in_progress`. Для multipart hash считается по полям формы и sha256 файла.

## 15. Единые API-соглашения (кратко, детали в контракте)
- Префикс `/api/v1/`. JSON, `snake_case`. Единый формат ошибок `{"error": {"code", "message", "details"}}`, его даёт собственный `EXCEPTION_HANDLER`.
- Пагинация `?page=&page_size=` (по умолчанию 25, максимум 100). Сортировка `?ordering=`. Поиск `?search=`. Фильтры через django-filter.
- OpenAPI: `/api/schema/` и Swagger `/api/docs/` (в prod — только для `is_staff`).
- `GET /api/v1/health/` без авторизации проверяет БД и Redis.

## 16. Развёртывание

Сервисы `docker-compose.yml` (dev): `db` (postgres:16), `redis` (redis:7), `minio` + `minio-init` (создаёт bucket через `mc`), `mailpit`, `backend` (runserver :8000), `asgi` (uvicorn --reload :8001), `worker` (celery worker), `beat` (celery beat), `frontend` (vite dev :5173, проксирует `/api` → backend и `/ws` → asgi; `CHOKIDAR_USEPOLLING` для Windows).

Сервисы `docker-compose.prod.yml`: `nginx` (единственный открытый наружу: 80/443; отдаёт собранный фронт, проксирует `/api/`, `/admin/`, `/static/` → backend, `/ws/` → asgi с Upgrade-заголовками; HTTPS через Let's Encrypt/certbot; HSTS), `backend` (gunicorn gthread `-w 4 --threads 8`, при старте выполняет `migrate` и `collectstatic`), `asgi` (uvicorn, 2 воркера), `worker`, `beat` (один экземпляр), `db`, `redis` (AOF включён), `minio`, `backup`. Все сервисы с `restart: unless-stopped` и healthcheck. Секреты — только в `.env` на сервере.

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
