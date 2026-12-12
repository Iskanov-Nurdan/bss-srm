# API-контракт — Corporate Management CRM (MVP)

Это единственный источник правды для backend и frontend. Если что-то здесь неудобно или неверно, не меняйте молча: напишите возражение в `docs/discussion-api.md` или `docs/discussion-web.md`. Архитектура и причины решений — в `docs/ARCHITECTURE.md`.

## 0. Общие соглашения

### 0.1 Базовое
- Базовый URL: `/api/v1/` (фронт: `VITE_API_URL=/api/v1`). Все пути ниже указаны относительно него.
- Формат — JSON, UTF-8, имена полей в `snake_case`. Исключение — загрузка файлов (`multipart/form-data`).
- Идентификаторы — UUID-строки. Даты и время — ISO 8601 в UTC с `Z` (`"2026-12-07T09:00:00Z"`). Даты без времени — `"2026-12-07"`, они трактуются в часовом поясе организации.
- Пустые необязательные значения передаются как `null`, а не как отсутствующий ключ (в ответах ключ есть всегда).
- Аутентификация: заголовок `Authorization: Bearer <access>`, если в описании эндпоинта не сказано иное. «Auth: да» означает любой активный аутентифицированный пользователь. Требуемые разрешения указаны явно (`perm: tasks.manage`), а области видимости — по `ARCHITECTURE.md` §7.
- Объект вне области видимости пользователя → `404 not_found`. Объект видим, но действие запрещено → `403 permission_denied`.
- **Бинарные ответы** (download, предпросмотр через `?inline=true`, export) тоже требуют `Authorization: Bearer`. Поэтому фронт получает их через axios с `responseType: "blob"`: для предпросмотра делает `URL.createObjectURL` (`<iframe>`/`<img>`; blob создаётся только с MIME из серверного `Content-Type` и только из списка предпросмотра), для скачивания — `<a download>` с именем файла из `Content-Disposition` (RFC 5987, `filename*=UTF-8''...`). Ссылки вида `<a href="/api/v1/...download/">` работать не будут. Единственное исключение — аватары (5.13). **Ошибки бинарных эндпоинтов** всегда приходят JSON формата §0.2 с `Content-Type: application/json` (при `responseType: "blob"` фронт читает blob как текст и парсит).
- Изменения в раунде 1 обсуждения: удалённые эндпоинты оставлены в тексте с пометкой *«удалён»* и ссылкой на замену, нумерация разделов не менялась.
- OpenAPI: `GET /api/schema/`, Swagger UI: `/api/docs/` (не в `/api/v1/`).

### 0.2 Единый формат ошибок
```json
{
  "error": {
    "code": "validation_error",
    "message": "Проверьте введённые данные",
    "details": {
      "title": ["Обязательное поле."],
      "deadline": ["Дедлайн не может быть в прошлом."]
    }
  }
}
```
`details` — **плоский** объект `{путь: [сообщения]}`. Путь к вложенным и списочным полям записывается через точку с индексом элемента: `"grants.0.level"`, `"co_assignee_ids.1"`, `"tags.3"`. Ошибка элемента целиком — путь до элемента (`"grants.0"`). Ошибки, не связанные с полями, — `{"non_field_errors": [...]}`; если деталей нет — `{}`. Backend приводит вложенные ошибки DRF к этому виду в `EXCEPTION_HANDLER`; фронт передаёт путь как есть в RHF `setError` (RHF понимает точечные пути). `message` написан по-русски и годится для показа пользователю. `code` — машинный, по нему фронт выбирает поведение.

Исключения в `details` (не поля): `409 invalid_transition` → `{"action": [...], "allowed_transitions": [...]}`; `409 stale_data` → `{"updated_at": ["<текущее значение>"]}`; `429 throttled` → `{"retry_after": 42}`.

| HTTP | code | Когда |
|---|---|---|
| 400 | `validation_error` | ошибка валидации полей |
| 403 | `portal_forbidden` | внешняя учётка (`account_type=portal`) обратилась вне `/api/v1/portal/`, `auth/me`, `auth/change-password` |
| 400 | `idempotency_key_required` | нет обязательного `Idempotency-Key` |
| 401 | `not_authenticated` | нет токена |
| 401 | `token_invalid` | access истёк или невалиден (фронт делает refresh) |
| 401 | `invalid_credentials` | неверный email или пароль |
| 401 | `account_disabled` | аккаунт деактивирован |
| 401 | `refresh_invalid` | refresh-cookie отсутствует, истекла или в blacklist |
| 403 | `permission_denied` | нет прав на действие |
| 403 | `csrf_failed` | нет или не совпадает `X-CSRFToken` |
| 403 | `password_change_required` | нужно сменить временный пароль |
| 404 | `not_found` | объекта нет или он невидим |
| 405 | `method_not_allowed` | |
| 409 | `invalid_transition` | недопустимый переход статуса |
| 409 | `status_conflict` | `expected_status` не совпал с текущим |
| 409 | `stale_data` | `expected_updated_at` не совпал: объект изменил кто-то другой |
| 409 | `idempotency_conflict` | тот же ключ, другое тело |
| 409 | `request_in_progress` | параллельный запрос с этим ключом не завершился за 10 с |
| 409 | `conflict` | прочие конфликты (дубликат email, отдел с сотрудниками и т.п.) |
| 413 | `file_too_large` | файл больше лимита (отдаёт Django или nginx — формат одинаковый) |
| 415 | `unsupported_file_type` | расширение или MIME не разрешены, они не совпадают, или формат без предпросмотра запрошен с `inline=true` |
| 429 | `throttled` | превышен лимит запросов (в том числе больше 3 одновременных скачиваний); заголовок `Retry-After`, `details: {"retry_after": 42}` |
| 500 | `server_error` | `message: "Внутренняя ошибка сервера"`, без деталей |
| 502, 503, 504 | `service_unavailable` | backend недоступен или перезапускается (отдаёт nginx в формате §0.2) |

Если ответ не JSON (обрыв сети, неожиданный HTML), фронт оборачивает его в `ApiError {code: "network"}`.

### 0.3 Пагинация
Все списки, если не сказано «без пагинации», принимают `?page=1&page_size=25` (по умолчанию 25, максимум 100). Ответ:
```json
{ "count": 134, "next": "/api/v1/tasks/?page=3", "previous": "/api/v1/tasks/?page=1", "results": [ ... ] }
```
Если `page` больше последней страницы, ответ — `200` с пустым `results`, настоящим `count` и `next: null` (фронт может перейти на последнюю страницу). Невалидный `page` (не число, `< 1`) — `400 validation_error`.

### 0.4 Фильтры, поиск, сортировка
- Поиск: `?search=строка` (без учёта регистра, по полям, указанным у эндпоинта).
- Сортировка: `?ordering=field` или `?ordering=-field`, допустимые поля указаны у эндпоинта.
- Множественные значения передаются через запятую: `?status=new,assigned`.
- Диапазоны дат: `*_after` / `*_before` (включительно, принимают дату или datetime).
- Булевы значения: `true` / `false`.

### 0.5 Идемпотентность
Заголовок `Idempotency-Key: <uuid v4>` поддерживается там, где указано «Idempotency». Ключ уникален в паре с эндпоинтом (один UUID на двух разных эндпоинтах конфликта не даёт). Повтор с тем же телом возвращает сохранённый ответ и заголовок `Idempotent-Replayed: true`. **Сохраняются только успешные (2xx) ответы:** после `400`/`403`/`409`/`5xx` ключ не занят, и исправленную форму можно отправить с тем же ключом. Фронт генерирует новый ключ после успешной отправки (и при открытии формы заново). Ключ живёт 24 часа. Подробнее — ARCHITECTURE §14.

### 0.6 Rate limits
`POST /auth/login/`: 5/мин на IP и 10 **неудачных** попыток в час на пару email+IP и 50 в час на email в целом. `POST /auth/refresh/`: 30/мин на IP. `GET /users/{id}/avatar/` без авторизации: 120/мин на IP. Скачивание файлов: не больше 3 одновременных на пользователя. Остальные эндпоинты: 600/мин на пользователя. При превышении — `429 throttled`. IP — реальный адрес клиента (`X-Forwarded-For` от nginx, ARCHITECTURE §13).

### 0.7 Перечисления
| Имя | Значения |
|---|---|
| `RoleCode` | `super_admin`, `director`, `deputy_director`, `department_head`, `employee`, `observer` |
| `TaskStatus` | `new`, `assigned`, `in_progress`, `on_review`, `done`, `paused`, `rejected`, `cancelled` |
| `TaskPriority` | `low`, `medium`, `high`, `critical` |
| `TaskAction` | `start`, `submit`, `complete`, `approve`, `return`, `pause`, `resume`, `reject`, `cancel`, `reopen` |
| `TaskHistoryEvent` | `created`, `updated`, `assigned`, `status_changed`, `deadline_changed`, `member_added`, `member_removed`, `attachment_added`, `attachment_removed`, `document_linked`, `document_unlinked`, `comment_deleted`, `overdue` |
| `MemberRole` | `co_assignee`, `watcher` |
| `Confidentiality` | `internal`, `department`, `confidential` |
| `AccessLevel` | `view`, `download`, `edit`, `manage` |
| `EventType` | `meeting`, `event`, `other` |
| `EventVisibility` | `participants`, `department`, `organization` |
| `NotificationType` | `task_assigned`, `task_unassigned`, `request_received`, `task_deadline_changed`, `task_comment`, `task_deadline_soon`, `task_overdue`, `task_review_requested`, `task_returned`, `task_status_changed`, `document_uploaded`, `event_invited`, `event_reminder` |
| `ExportFormat` | `xlsx`, `pdf`, `csv` |
| `DeadlineBucket` | `overdue`, `today`, `week`, `later`, `none` (по поясу организации; `week` — до конца текущей недели, без сегодня) |
| `PermissionCode` | `org.manage`, `users.view`, `users.manage`, `roles.manage`, `departments.manage`, `tasks.create`, `tasks.manage`, `documents.upload`, `documents.manage_categories`, `calendar.create_events`, `calendar.org_events`, `reports.view`, `reports.export`, `audit.view`, `dashboard.org` |
| `TaskChange` (WS) | `created`, `updated`, `assigned`, `status_changed`, `deleted`, `comment`, `attachment`, `members`, `documents` |
| `AuditObjectType` | `user`, `role`, `department`, `organization`, `task`, `document`, `category`, `report`, `auth` |
| `AuditAction` | `auth.login`, `auth.login_failed`, `auth.logout`, `auth.password_changed`, `auth.password_reset_by_admin`, `user.created`, `user.updated`, `user.role_changed`, `user.scope_changed`, `user.deactivated`, `user.activated`, `role.permissions_changed`, `department.created`, `department.updated`, `org.updated`, `holidays.updated`, `task.created`, `task.updated`, `task.assigned`, `task.status_changed`, `task.deleted`, `task.attachment_downloaded`, `document.created`, `document.version_uploaded`, `document.updated`, `document.confidentiality_changed`, `document.viewed`, `document.downloaded`, `document.access_changed`, `document.archived`, `document.unarchived`, `document.deleted`, `category.created`, `category.updated`, `category.access_changed`, `report.exported` |

Справочники фильтров аудита фронт берёт из `AuditAction` и `AuditObjectType` (отдельного эндпоинта нет; при добавлении значения меняется контракт).

### 0.8 Общие объекты (на них ссылаются ответы)
**UserShort**
```json
{ "id": "3f1c...", "full_name": "Иванов Иван", "email": "ivanov@corp.kg", "avatar_url": "/api/v1/users/3f1c.../avatar/?v=1733561000", "position": "Бухгалтер", "department": {"id": "a1...", "name": "Бухгалтерия", "code": "accounting"}, "is_active": true }
```
`avatar_url` равен `null`, если аватара нет, и **везде** (UserShort, UserDetail, Me) содержит `?v=<unix ts обновления>`, поэтому после смены аватара все места получают новый URL. `department` может быть `null`.

**TransitionOption** (элемент `allowed_transitions`)
```json
{ "action": "return", "to_status": "in_progress", "requires_reason": true, "accepts_quality_score": false }
```
`to_status` — куда перейдёт задача (для `resume` — `status_before_pause`). `requires_reason=true` → фронт открывает модалку с обязательной причиной. `accepts_quality_score=true` только у `approve`.

**DepartmentShort**: `{ "id": "uuid", "name": "IT", "code": "it" }`

**FileMeta**: `{ "original_filename": "act.pdf", "mime_type": "application/pdf", "size": 182344, "sha256": "ab12..." }`

---

## 1. Auth

### 1.1 `POST /auth/login/` — вход
Auth: нет. CSRF: не требуется. Throttle: login.
```json
// request
{ "email": "director@corp.kg", "password": "S3cure-pass!" }
// 200
{
  "access": "eyJhbGciOi...",
  "access_expires_at": "2026-12-07T09:15:00Z",
  "user": { /* Me, см. 1.4 */ }
}
```
Заголовки ответа: `Set-Cookie: crm_refresh=...; HttpOnly; Secure; SameSite=Strict; Path=/api/v1/auth/; Max-Age=604800` и `Set-Cookie: csrftoken=...; SameSite=Strict; Path=/`. Флаг `Secure` ставится, если `AUTH_COOKIE_SECURE=true` (prod); в dev на `http://localhost` его нет.
Ошибки: `400 validation_error`, `401 invalid_credentials` (одинаковый ответ и время для неверного пароля и несуществующего email), `401 account_disabled` (только если пароль верный), `429 throttled`.

### 1.2 `POST /auth/refresh/` — обновить access
Auth: cookie `crm_refresh`. Заголовок `X-CSRFToken: <значение cookie csrftoken>`. Тело пустое `{}`.
```json
// 200
{ "access": "eyJ...", "access_expires_at": "2026-12-07T09:30:00Z" }
```
Refresh-cookie ротируется (в ответе новый `Set-Cookie`). **Grace-окно 20 с:** повторное предъявление только что ротированного refresh (вторая вкладка, параллельный запрос) возвращает `200` с тем же новым refresh в cookie и свежим access, а не `401`. Фронт сериализует refresh между вкладками (Web Locks `navigator.locks.request("crm-refresh")`, новый access рассылается через `BroadcastChannel("crm-auth")`) и при `refresh_invalid` делает одну повторную попытку, прежде чем разлогинить. Ошибки: `401 refresh_invalid`, `401 account_disabled`, `403 csrf_failed`, `429 throttled`.

### 1.3 `POST /auth/logout/` — выход
Auth: cookie `crm_refresh` + `X-CSRFToken`. Bearer — необязателен. Тело `{}`. Ответ `204`. Refresh попадает в blacklist, cookie очищается. Если cookie уже невалидна, ответ тоже `204`. Ошибки: `403 csrf_failed`.

### 1.4 `GET /auth/me/` — текущий пользователь
Auth: да (разрешён и при `must_change_password`).
```json
// 200 — Me
{
  "id": "3f1c...", "email": "director@corp.kg",
  "first_name": "Айбек", "last_name": "Садыков", "middle_name": null, "full_name": "Садыков Айбек",
  "avatar_url": null, "position": "Директор",
  "department": null,
  "role": { "code": "director", "name": "Директор" },
  "permissions": ["org.manage", "users.view", "users.manage", "departments.manage", "tasks.create", "tasks.manage", "documents.upload", "documents.manage_categories", "calendar.create_events", "calendar.org_events", "reports.view", "reports.export", "audit.view", "dashboard.org"],
  "role_rank": 80,
  "scoped_permissions": [],
  "managed_department_ids": ["a1...", "b2...", "c3..."],
  "supervised_department_ids": [],
  "visible_department_ids": ["a1...", "b2...", "c3..."],
  "email_notifications": true,
  "must_change_password": false,
  "organization": { "id": "o1...", "name": "ОсОО Пример", "timezone": "Asia/Bishkek", "working_days": [1,2,3,4,5], "workday_start": "09:00", "workday_end": "18:00" }
}
```
`scoped_permissions` — права из дополнительных ролей, выданных только на филиал или компанию (§5.8a). Они действуют лишь в модулях с областью по филиалам: справочник лиц, обучение, продажи, финансы. Пункты и кнопки этих модулей показываются, если право есть в `permissions` или в `scoped_permissions`; остальные модули смотрят только на `permissions`.

Фронт по `permissions` и `managed_department_ids` показывает или скрывает пункты меню и кнопки. Селекты «Отдел» в фильтрах dashboard, отчётов и задач предлагают только `visible_department_ids`. `role_rank` нужен, чтобы не показывать действия над пользователями равного и старшего ранга (ARCHITECTURE §7.2). Это только UX: права всегда проверяет backend. При изменении прав приходит WS `me.changed` (§14) — фронт перезапрашивает `/auth/me/`.

**Пока `must_change_password=true`** разрешены только: `POST /auth/refresh/`, `POST /auth/logout/`, `GET`/`PATCH /auth/me/`, `POST /auth/change-password/`, `POST /auth/ws-ticket/`, `GET /organization/`, `GET /health/`, `GET /users/{id}/avatar/`. Остальные — `403 password_change_required`. Фронт показывает экран смены пароля и другие запросы не отправляет.

### 1.5 `PATCH /auth/me/` — изменить свои настройки
Auth: да. Можно менять только `first_name`, `last_name`, `middle_name`, `phone`, `email_notifications`.
```json
// request
{ "email_notifications": false, "phone": "+996555000111" }
// 200 — Me
```
Ошибки: `400 validation_error`. Попытка изменить другие поля игнорируется молча (read-only поля).

### 1.6 `POST /auth/change-password/`
Auth: да.
```json
// request
{ "current_password": "old", "new_password": "N3w-strong-pass" }
// 204
```
Сбрасывает `must_change_password`. Все refresh-токены пользователя, кроме текущей cookie, попадают в blacklist. Ошибки: `400 validation_error` (`current_password: ["Неверный пароль."]`, `new_password: [сообщения валидаторов]`).

### 1.7 `POST /auth/ws-ticket/` — тикет для WebSocket
Auth: да. Тело `{}`.
```json
// 201
{ "ticket": "kq3...Zp", "expires_in": 60 }
```
Тикет одноразовый (одно подключение), живёт 60 с. Подключение: `wss://<host>/ws/notifications/?ticket=<ticket>` — это единственный WS-канал (§14).

---

## 2. Организация и настройки

### 2.1 `GET /organization/`
Auth: да.
```json
// 200
{
  "id": "o1...", "name": "ОсОО Пример", "timezone": "Asia/Bishkek", "working_days": [1,2,3,4,5], "workday_start": "09:00", "workday_end": "18:00",
  "file_max_size_mb": 50, "avatar_max_size_mb": 5, "preview_max_size_mb": 20,
  "allowed_extensions": ["pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "odt", "ods", "txt", "csv", "rtf", "png", "jpg", "jpeg", "gif", "webp"],
  "previewable_mime_types": ["application/pdf", "image/png", "image/jpeg", "image/gif", "image/webp"]
}
```
`file_max_size_mb`, `avatar_max_size_mb`, `preview_max_size_mb`, `allowed_extensions` и `previewable_mime_types` берутся из конфигурации и доступны только для чтения. Фронт проверяет размер и расширение файла до отправки (`accept` у input) и не предлагает предпросмотр файлов больше `preview_max_size_mb`.

### 2.2 `PATCH /organization/`
Auth: perm `org.manage`.
```json
// request
{ "name": "ОсОО Пример", "timezone": "Asia/Bishkek", "working_days": [1,2,3,4,5,6], "workday_start": "09:00", "workday_end": "18:00" }
// 200 — как 2.1
```
Ошибки: `400` (неизвестный timezone, `workday_end <= workday_start`, дни не из диапазона 1..7), `403`.

### 2.3 `GET /organization/holidays/`
Auth: да. Без пагинации. Фильтр `?year=2026`.
```json
// 200
[ { "id": "h1...", "date": "2026-12-31", "name": "Новый год" } ]
```

### 2.4 `PUT /organization/holidays/` — заменить праздники года
Auth: perm `org.manage`.
```json
// request
{ "year": 2027, "holidays": [ { "date": "2027-01-01", "name": "Новый год" }, { "date": "2027-01-07", "name": "Рождество" } ] }
// 200 — список праздников этого года, как в 2.3
```
Все даты должны относиться к `year`, дубли дат — `400` (`details: {"holidays.1.date": [...]}`). Аудит `holidays.updated` (diff: добавленные и удалённые даты). Запускает пересчёт `remind_at`. Ошибки: `400`, `403`.

### 2.5 *(удалён: `DELETE /organization/holidays/{id}/` заменён на 2.4)*

---

## 3. Роли и разрешения

### 3.1 `GET /roles/` — роли и каталог разрешений
Auth: perm `users.view`. Без пагинации. Ответ содержит и роли, и каталог разрешений — этого достаточно, чтобы построить матрицу «роль × разрешение» в режиме просмотра.
```json
// 200
{
  "roles": [ { "code": "department_head", "name": "Начальник отдела", "description": "Управление своим отделом", "rank": 40, "permissions": ["users.view", "tasks.create", "tasks.manage", "documents.upload", "calendar.create_events", "reports.view", "reports.export", "dashboard.org"] } ],
  "permissions": [ { "codename": "tasks.manage", "name": "Управление задачами", "description": "Назначение и смена статусов задач в управляемых отделах" } ]
}
```

### 3.2 *(удалён: `GET /permissions/` — каталог входит в ответ 3.1)*

### 3.3 `PUT /roles/{code}/permissions/` — заменить набор разрешений роли
Auth: perm `roles.manage`.
```json
// request
{ "permissions": ["users.view", "tasks.create"] }
// 200 — объект роли как в 3.1 (элемент roles)
```
Ошибки: `400` (неизвестный codename; у `super_admin` нельзя убрать `roles.manage`), `403`, `404`. Действие пишется в аудит `role.permissions_changed`, у всех пользователей сбрасывается кэш прав и уходит WS `me.changed`.

---

## 4. Отделы

**Department**
```json
{
  "id": "a1...", "name": "Бухгалтерия", "code": "accounting", "is_active": true,
  "head": { /* UserShort */ },
  "employees_count": 12, "active_tasks_count": 10, "overdue_tasks_count": 2,
  "created_at": "2026-12-01T00:00:00Z"
}
```

### 4.1 `GET /departments/`
Auth: да. Без пагинации (отделов мало). Фильтр `?is_active=true` (по умолчанию возвращаются все). Счётчики задач показываются только для отделов из `visible_department_ids`, для остальных — `null`.
```json
// 200
[ { /* Department */ } ]
```

### 4.2 `POST /departments/`
Auth: perm `departments.manage`.
```json
// request
{ "name": "HR", "code": "hr", "head_id": "uuid|null" }
// 201 — Department
```
Ошибки: `400`, `403`, `409 conflict` (code занят).

### 4.3 `GET /departments/{id}/`
Auth: да. Ответ — Department плюс поле `members: [UserShort]` (активные сотрудники отдела, отсортированные по ФИО).

### 4.4 `PATCH /departments/{id}/`
Auth: perm `departments.manage`.
```json
// request (любые поля)
{ "name": "IT-отдел", "head_id": "uuid", "is_active": true }
// 200 — Department
```
`head_id` (здесь и в 4.2) должен указывать на активного пользователя с ролью `department_head`, у которого `department` — этот отдел; иначе `400` (`details.head_id`). Роль автоматически не меняется: её назначают через `PUT /users/{id}/access/`. `head` — адресат поручений и уведомлений; права менеджера отдела даёт роль `department_head` + отдел сотрудника (ARCHITECTURE §7.3). Если head деактивируют, переводят в другой отдел или меняют ему роль, `head` снимается автоматически, а ответ того эндпоинта содержит `"warnings": ["department_head_cleared"]`. Деактивировать отдел с активными сотрудниками нельзя — `409 conflict`. Ошибки: `400`, `403`, `404`, `409`.

---

## 5. Пользователи и сотрудники

Страница «Сотрудники» работает с ресурсом `/users/`: пользователь и его профиль отдаются одним объектом.

**UserDetail**
```json
{
  "id": "3f1c...", "email": "ivanov@corp.kg",
  "first_name": "Иван", "last_name": "Иванов", "middle_name": "Петрович", "full_name": "Иванов Иван Петрович",
  "avatar_url": "/api/v1/users/3f1c.../avatar/",
  "position": "Бухгалтер",
  "department": { "id": "a1...", "name": "Бухгалтерия", "code": "accounting" },
  "manager": { /* UserShort | null */ },
  "role": { "code": "employee", "name": "Сотрудник", "rank": 20 },
  "supervised_departments": [ /* DepartmentShort */ ],
  "is_active": true,
  "phone": "+996555000111",
  "hire_date": "2024-03-01",
  "email_notifications": true,
  "last_login": "2026-12-07T08:00:00Z",
  "date_joined": "2026-12-01T10:00:00Z",
  "deactivated_at": null,
  "can_edit": false,
  "can_manage_access": false
}
```
`phone` и `hire_date` возвращаются как `null`, если у запрашивающего нет права их видеть (ARCHITECTURE §7.3). `can_edit` учитывает ранги: `true` только если у запрашивающего есть `users.manage`, ранг цели строго ниже его ранга (super_admin может действовать над super_admin) и цель в его области (ARCHITECTURE §7.2). `can_manage_access` — `roles.manage` и те же ранги.

**Правило рангов для 5.4, 5.5, 5.7, 5.12, 5.14 (действия над другим пользователем):** нарушение → `403 permission_denied`. Над director может действовать только super_admin; над super_admin — только super_admin.

### 5.1 `GET /users/`
Auth: perm `users.view`. Ответ — пагинированный список UserShort, дополненный полями `role` и `manager`.
Фильтры: `department` (uuid, через запятую), `role` (RoleCode), `is_active` (по умолчанию `true`; `all` — все), `manager` (uuid), `company`, `branch` (uuid, через запятую). Поиск `search` — по ФИО, email, должности. Сортировка `ordering`: `last_name` (по умолчанию), `department`, `date_joined`.
```json
// 200
{ "count": 50, "next": null, "previous": null, "results": [ { "id": "...", "full_name": "Иванов Иван", "email": "...", "avatar_url": null, "position": "Бухгалтер", "department": {...}, "is_active": true, "role": {"code": "employee", "name": "Сотрудник"}, "manager": null } ] }
```
Для выпадающих списков в формах используйте 5.1a, а не этот эндпоинт.

### 5.1a `GET /users/lookup/` — пикер пользователей
Auth: да (`users.view` **не** нужен). Только активные пользователи. Параметры: `search` (ФИО или email, от 2 символов), `department` (uuid, через запятую), `ids` (uuid через запятую — подгрузить уже выбранных), `limit` (по умолчанию 20, максимум 50). Нужен хотя бы один из `search`, `department`, `ids`, иначе `400`. Без пагинации, сортировка по ФИО.
```json
// 200
[ { /* UserShort */ } ]
```
Используется в формах задачи (исполнитель — с `department=<отдел задачи>`), assign-диалоге, наблюдателях, участниках событий, грантах документов и в фильтрах «Исполнитель»/«Пользователь». Фронт делает async-select с debounce 300 мс.

### 5.2 `POST /users/`
Auth: perm `users.manage`.
```json
// request
{
  "email": "new@corp.kg", "first_name": "Нурлан", "last_name": "Асанов", "middle_name": null,
  "position": "Юрист", "department_id": "c3...", "manager_id": null,
  "company_id": null, "branch_id": null,
  "role": "employee", "supervised_department_ids": [],
  "phone": null, "hire_date": "2026-12-01",
  "password": "Temp-pass-123"
}
// 201 — UserDetail
```
`must_change_password=true`. Без `roles.manage` можно создать только пользователя с ролью `employee` или `observer` и пустым `supervised_department_ids`; роли `department_head` и выше и любые `supervised_department_ids` требуют `roles.manage` (и роль строго ниже ранга актора, кроме super_admin), иначе `403`. Если у актора нет организационной области, `department_id` должен быть из его `managed_department_ids`. Ошибки: `400`, `403`, `409 conflict` (email занят).

### 5.3 `GET /users/{id}/`
Auth: perm `users.view` (себя может смотреть любой). Ответ — UserDetail.

### 5.4 `PATCH /users/{id}/`
Auth: perm `users.manage` + правило рангов. Поля: `first_name`, `last_name`, `middle_name`, `email`, `position`, `department_id`, `company_id`, `branch_id`, `manager_id`, `phone`, `hire_date`. Филиал принадлежит компании: при одном `branch_id` компания берётся из филиала; несовпадающая пара — `400` (`details.branch_id`). `UserDetail` содержит `company` и `branch` (`{id, name}` или `null`). Роль и область видимости здесь **не** меняются — для этого 5.8. Смена `department_id` у начальника отдела снимает `Department.head` (в ответе `warnings`) и сбрасывает кэш прав пользователя. Ответ `200` UserDetail (+ `warnings`, если есть). Ошибки: `400`, `403`, `404`, `409`.

### 5.5 `POST /users/{id}/set-active/` — блокировка и активация
Auth: perm `users.manage` + правило рангов.
```json
// request
{ "is_active": false, "reason": "Увольнение" }
// 200 — UserDetail + "open_tasks_count": 3 (только при деактивации) + "warnings": [] 
```
При `is_active=false`: все токены пользователя попадают в blacklist, в WS уходит `session.revoked` и соединения закрываются, `Department.head` снимается, если это он. Открытые задачи **не** переназначаются автоматически, `open_tasks_count` — подсказка для UI. `reason` необязателен, пишется в аудит. Нельзя деактивировать себя и последнего активного super_admin — `409 conflict`. Повтор с тем же значением — `200` без изменений. Аудит `user.deactivated` / `user.activated`. Ошибки: `400`, `403`, `404`, `409`.

### 5.6 *(удалён: `POST /users/{id}/activate/` — см. 5.5 с `is_active: true`)*

### 5.7 `POST /users/{id}/reset-password/` — администратор задаёт временный пароль
Auth: perm `users.manage` + правило рангов.
```json
// request
{ "new_password": "Temp-pass-456" }
// 204
```
Ставит `must_change_password=true` и отправляет все refresh-токены пользователя в blacklist. Ошибки: `400`, `403`, `404`.

### 5.8 `PUT /users/{id}/access/` — роль и область видимости
Auth: perm `roles.manage`.
```json
// request
{ "role": "deputy_director", "supervised_department_ids": ["a1...", "b2..."] }
// 200 — UserDetail
```
Auth дополнительно: правило рангов для цели; назначаемая роль — строго ниже ранга актора (super_admin может назначить любую). Пишет аудит `user.role_changed` и `user.scope_changed` со старыми и новыми значениями (`target_user` = этот пользователь), сбрасывает кэш прав, отправляет пользователю WS `me.changed`. Если пользователь был `Department.head`, а новая роль не `department_head`, head снимается (`warnings`). Нельзя снять роль `super_admin` у последнего активного super_admin — `409 conflict`. Ошибки: `400`, `403`, `404`, `409`.

### 5.7a Приглашение и сброс пароля по почте (CORE-07)
- `POST /users/` без `password` — приглашение: человек получает ссылку и задаёт пароль сам. С `password` поведение прежнее (`must_change_password=true`).
- `POST /users/{id}/invite/` — perm `users.manage` + ранги. Повторное письмо, `204`. `409 already_accepted`, если пароль уже установлен. В `UserDetail` есть `invite_pending`.
- `POST /auth/password-reset/` — без входа, `{email}` → всегда `202`, даже если адреса нет. Не больше 3 писем на адрес в час.
- `POST /auth/password-reset/confirm/` — без входа, `{uid, token, new_password}` → `204`, все сессии завершаются. `400 link_invalid` — ссылка использована или устарела.

Ссылка: `{FRONTEND_URL}/set-password#uid=…&token=…`. Сброс действует 1 час, приглашение 3 дня; вход, смена email или деактивация делают ссылку недействительной.

### 5.8a Дополнительные роли с областью (ADR-004)
Основная роль пользователя остаётся в `User.role` (5.8). Дополнительная роль действует только в своей области: `organization`, `company`, `branch` или `department`.

- `GET /users/{id}/assignments/` — список; доступен самому пользователю и `roles.manage`. Ответ: `[{ id, role: {code, name}, scope_type, scope_id, valid_from, valid_to, created_at }]`.
- `POST /users/{id}/assignments/` — perm `roles.manage` (сейчас только `super_admin`) + правило рангов. Тело: `{ "role": "department_head", "scope_type": "department", "scope_id": "…", "valid_from": null, "valid_to": null }`; для `organization` `scope_id` не указывается. `201` — назначение. Ошибки: `400` (роль, область неактивна или не найдена, `valid_to` раньше `valid_from`, внешняя учётка), `403`, `404`, `409` (такое назначение уже есть).
- `DELETE /users/{id}/assignments/{assignment_id}/` — `204`; `404`, если назначения нет.

Действие в существующих модулях: область `organization` и `department` расширяет `managed`/`visible` отделы по роли (начальник, заместитель, наблюдатель) и добавляет разрешения роли. `branch` и `company` в существующих модулях **не действуют**: они читаются новыми модулями: доступ к эндпоинту проверяет `HasScopedPerm`, филиал записи — `AccessContext.has_perm_in(...)` и `branches_for(...)`. Такие права приходят в `me.scoped_permissions`. Ранг пользователя дополнительная роль не повышает. Аудит: `user.assignment_added`, `user.assignment_removed`; сбрасывается кэш прав, пользователю уходит WS `me.changed`. Просроченные и ещё не начавшиеся назначения игнорируются (кэш прав живёт до 5 минут).

### 5.9 *(удалён: `GET /users/{id}/access-history/` — используйте `GET /audit/?target_user=<id>`, §12.1)*
История прав пользователя: `GET /audit/?target_user=<id>&action=user.role_changed,user.scope_changed,user.deactivated,user.activated,auth.password_reset_by_admin,document.access_changed,category.access_changed`. Доступна с `audit.view`, либо с `users.manage` (с правилом рангов) или `roles.manage` без `audit.view` (§12.1).

### 5.10 `GET /users/{id}/stats/` — статистика и отчёт по сотруднику
Auth: сам пользователь, менеджер его отдела, `users.manage`, или `reports.view` при сотруднике в области видимости отчётов. Иначе `403`. Параметры: `date_from`, `date_to` (по умолчанию текущий месяц, правила как в §11). Заменяет удалённый `GET /reports/employees/{id}/`: одна и та же функция для карточки сотрудника и для отчёта.
```json
// 200
{
  "user": { /* UserShort */ },
  "period": { "date_from": "2026-12-01", "date_to": "2026-12-31" },
  "active_now": 5, "on_review_now": 1, "overdue_now": 1,
  "completed_count": 12, "completed_weighted": 27, "became_overdue": 2,
  "on_time_rate": 0.83, "avg_quality": 4.2, "avg_completion_hours": 31.5,
  "by_priority_completed": { "low": 2, "medium": 6, "high": 3, "critical": 1 },
  "trend": [ { "date": "2026-12-01", "completed": 1, "became_overdue": 0 } ]
}
```
`on_time_rate`, `avg_quality`, `avg_completion_hours` равны `null`, если данных нет. Определения — ARCHITECTURE §10. `trend` — по дням (по неделям, если период больше 92 дней).

### 5.11 `GET /users/{id}/activity/` — история работы
Auth: как 5.10. Пагинированный список последних действий пользователя по задачам (TaskHistory, где он `actor`), только по задачам, видимым запрашивающему. Формат `old_value`/`new_value` — как в 6.13.
```json
// 200
{ "count": 40, "next": "...", "previous": null, "results": [
  { "id": "th1...", "event": "status_changed", "task": { "id": "t1...", "number": 42, "title": "Сверка актов" }, "old_value": "in_progress", "new_value": "on_review", "reason": "", "created_at": "2026-12-06T12:00:00Z" }
] }
```

### 5.12 `POST /users/{id}/avatar/` — загрузить аватар
Auth: сам пользователь или `users.manage` + правило рангов. `multipart/form-data`, поле `file` (png, jpeg или webp, до `avatar_max_size_mb`). Сервер всегда перекодирует в WebP 512×512 (исходные байты не хранятся, EXIF отбрасывается). Ответ `200`: `{ "avatar_url": "/api/v1/users/{id}/avatar/?v=1733561000" }`. Ошибки: `403`, `404`, `413`, `415`.

### 5.13 `GET /users/{id}/avatar/`
Auth: **нет** — исключение, чтобы `<img src>` работал без Bearer. Аватар не конфиденциален, а UUID пользователя не угадать. Throttle 120/мин на IP. Ответ — `image/webp`, `X-Content-Type-Options: nosniff`, `Cache-Control: private, max-age=86400` (URL версионирован через `?v=`). Если аватара нет — `404`.

### 5.14 `DELETE /users/{id}/avatar/`
Auth: сам пользователь или `users.manage` + правило рангов. `204`.

---

## 5b. Справочник лиц (Person)

Один человек — одна запись. Учётная запись, сотрудник, студент и представитель ссылаются на неё. Записи с контактами; доступ к лицу не раскрывает его роли в других модулях.

**Person**: `{ id, last_name, first_name, middle_name, full_name, birth_date, contacts: [{kind, value, is_primary}], merged_into_id, created_at }`. `kind`: `phone | email | telegram | whatsapp | address`. Контакты сравниваются в нормализованном виде (телефон — цифры в формате `996…`, email — нижний регистр).

| Метод | URL | Право | Назначение |
|---|---|---|---|
| GET | `/persons/` | `platform.identity.view` | список; `search` — по ФИО, контакту или телефону в любом написании; `ordering`: `last_name`, `created_at` |
| POST | `/persons/` | `platform.identity.create` | создать; тело — поля Person без `id` + `force` |
| GET | `/persons/lookup/` | `platform.identity.view` | возможные дубли: `phone`, `email`, `telegram` или `last_name`+`first_name`+`birth_date` |
| GET | `/persons/{id}/` | `platform.identity.view` | карточка (объединённая отдаёт `merged_into_id`) |
| PATCH | `/persons/{id}/` | `platform.identity.update` | изменить; `contacts` заменяет список целиком |
| DELETE | `/persons/{id}/` | `platform.identity.archive` | в архив; `409`, если у лица есть учётка или связи |
| POST | `/persons/{id}/merge/` | `platform.identity.update` | `{ "target_id": "…" }`: перенести ссылки и контакты на целевое лицо |

`POST /persons/` без `force` отвечает `409 possible_duplicate` (`details.person_ids`), если совпал контакт либо ФИО вместе с датой рождения; повтор с `force: true` создаёт лицо. Слияние возвращает `409`, если у обоих лиц есть учётная запись одного типа. Аудит: `person.created`, `person.updated`, `person.archived`, `person.merged`. Модули регистрируют свои ссылки на Person в `directory.references`, и слияние переносит их все. Права по умолчанию: `director` — все; `super_admin`, `deputy_director` — просмотр; остальные роли появятся вместе со своими модулями.

---

## 5c. Обучение: студенты, курсы, группы, зачисления

Видимость по филиалам (OQ-02): роль видит записи только тех филиалов, где у неё есть право; чужая запись — `404`, видимая без права на действие — `403`. `director` и `super_admin` — вся организация; `education_manager` и `operator` — филиал из профиля (дополнительные назначения расширяют область). Деньги — KGS, `Decimal` строкой.

| Метод | URL | Право | Назначение |
|---|---|---|---|
| GET | `/students/` | `education.students.view` | список; `search` (ФИО, телефон), `status`, `branch`, `group`, `ordering` (`name`, `created_at`) |
| POST | `/students/` | `education.students.create` | `{branch_id, person_id}` или `{branch_id, person: {...}, force}`; `409 possible_duplicate`, `409 person_already_student` |
| GET/PATCH/DELETE | `/students/{id}/` | view / update / archive | карточка с историей статусов и зачислениями; `PATCH`: `branch_id`, `source`, `note`; архив — `409`, если есть действующие зачисления |
| POST | `/students/{id}/transition/` | `education.students.update` | `{status, reason}`; `409 invalid_transition` (`details.allowed`) |
| GET/POST | `/courses/` | `education.courses.view` / `.manage` | каталог; `409` на дубль названия |
| GET/PATCH/DELETE | `/courses/{id}/` | view / manage | архив — `409`, если есть группы в наборе или в обучении |
| GET/POST | `/groups/` | `education.groups.view` / `.manage` | `taken`, `free`; фильтры `status`, `branch`, `course` |
| GET/PATCH/DELETE | `/groups/{id}/` | view / manage | `capacity` не меньше числа студентов |
| POST | `/groups/{id}/transition/` | `education.groups.manage` | `{status}`: `planned→active\|cancelled`, `active→finished\|cancelled`; `finished` закрывает зачисления; отмена со студентами — `409` |
| GET | `/groups/{id}/students/` | `education.enrollments.view` | зачисления группы |
| GET/POST | `/enrollments/` | `education.enrollments.view` / `.create` | `{student_id, group_id, start_date?, price?, note?}`; цена по умолчанию — из курса, другая цена требует `.manage` |
| POST | `/enrollments/{id}/close/` | `education.enrollments.manage` | `{status: completed\|dropped}` |

Статусы студента: `applicant→active`, `active→paused\|graduated\|expelled`, `paused→active`, `graduated\|expelled→archived`. `graduated` и `expelled` закрывают действующие зачисления (`completed` / `dropped`). Зачисление абитуриента делает его `active`. Ошибки зачисления: `409 group_full`, `group_closed`, `student_not_enrollable`, `already_enrolled`; студент и группа из разных филиалов — `400`. Места в группе считаются под блокировкой группы. Аудит: `student.*`, `course.*`, `group.*`, `enrollment.*`. Роли `education_manager` (ранг 30) и `operator` (ранг 15) добавлены в каталог.

### 5c.1 Преподаватели, представители, аудитории, расписание, занятия, посещаемость, оценки

Роли `teacher` (ранг 12) и `curator` (ранг 12) добавлены в каталог. **Преподаватель и куратор видят только свои группы**: преподавателя — группы, где у него есть занятия или правила расписания; куратора — группы с `curator_id`, равным ему (`PATCH /groups/{id}/ {curator_id}`). Чужая группа и всё, что к ней относится (студенты, зачисления, занятия, оценки), — `404`. Решение принимается по филиалу и праву, а не по основной роли: в филиале, где нет назначения с правом `education.scope.all_groups` (оно у director, deputy_director, education_manager, operator), видны только свои группы; дополнительные назначения с областью учитываются (преподаватель в А + менеджер в Б не открывают все группы А). Менеджер — тот, у кого есть `education.groups.manage` в филиале записи. Права из назначений с областью филиала считаются действующими для доступа к эндпоинтам (`education/permissions.py`). Новые типы уведомлений: `lesson_cancelled`, `lesson_rescheduled`, `lesson_substituted` (получатели с учётной записью сотрудника: преподаватель и куратор; студенты и представители получат их вместе с порталом).

| Метод | URL | Право | Назначение |
|---|---|---|---|
| GET/POST | `/teachers/` | `education.teachers.view` / `.create` | `{person_id \| person+force, kind: staff\|contractor, qualification?, employee_id?}`; список с нагрузкой `held_lessons`, `held_hours` (из проведённых занятий; период `period_from`/`period_to`); `free_from`+`free_to` — свободные на промежуток (подбор замены); `search`, `kind`, `is_active`. `409 person_already_teacher`, `409 employee_already_teacher`; внешний (`contractor`) — только учётка с ролью `teacher` (`400`) |
| GET/PATCH/DELETE | `/teachers/{id}/` | view / update / archive | преподаватель видит и правит (только `qualification`) лишь свой профиль; архив — `409`, если есть расписание или будущие занятия |
| GET/POST | `/guardians/` | `education.guardians.view` / `.create` | `{person_id \| person+force}`; `student` — фильтр; `409 person_already_guardian` |
| GET/DELETE | `/guardians/{id}/` | view / archive | карточка со связями; архив — `409`, пока есть действующие связи |
| GET/POST | `/guardian-links/` | view / create | `{guardian_id, student_id, relation: mother\|father\|guardian\|other, is_primary?, can_pay?, can_view_grades?, consent_document_id?}`; первая связь студента — основная, назначение другой основной переносит флаг; `409 link_exists` |
| GET/PATCH/DELETE | `/guardian-links/{id}/` | view / update / archive | `DELETE` отзывает связь (`revoked_at`): доступ закрывается сразу |
| GET/POST | `/rooms/` | `education.classrooms.view` / `.create` | `{branch_id, name, kind, capacity, equipment}`; фильтры `branch`, `kind`, `is_active`, `capacity_min`, `free_from`+`free_to` (свободные аудитории) |
| GET/PATCH/DELETE | `/rooms/{id}/` | view / update / archive | архив — `409`, если аудитория в расписании или будущих занятиях |
| GET/POST | `/lesson-schedules/` | `education.schedules.view` / `.create` | `{group_id, weekday 0-6, start_time, end_time, teacher_id, room_id?, valid_from?, valid_to?}`; `409 teacher_busy \| room_busy \| group_busy` (пересечение с другим правилом по дню, времени и сроку) |
| GET/PATCH/DELETE | `/lesson-schedules/{id}/` | view / update / archive | изменение правила не переписывает уже созданные занятия |
| POST | `/groups/{id}/lessons/generate/` | `education.schedules.create` | `{date_from?, date_to?}` → `{created, skipped_holidays, conflicts: [{date, schedule_id, code}], date_from, date_to}`; праздники организации пропускаются; повтор идемпотентен, занятия любого статуса не пересоздаются; занятые даты попадают в `conflicts`, остальные создаются |
| GET/POST | `/lessons/` | `education.lessons.view` / `.create` | `{group_id, teacher_id, starts_at, ends_at, room_id?, topic?}`; фильтры `group`, `teacher`, `room`, `branch`, `status`, `date_from`, `date_to` |
| GET/PATCH/DELETE | `/lessons/{id}/` | view / update / archive | `PATCH`: `topic` (преподаватель занятия или менеджер), `room_id`, `teacher_id` — только менеджер; смена преподавателя — замена (`substitute_for` хранит исходного); архив — только запланированное занятие без отметок |
| POST | `/lessons/{id}/hold/` | `education.lessons.update` | `{topic?}`: провести; тема обязательна; будущее занятие — `409 invalid_state` |
| POST | `/lessons/{id}/cancel/` | `education.lessons.update` | `{reason}` |
| POST | `/lessons/{id}/reschedule/` | `education.lessons.update` | `{starts_at, ends_at, room_id?, teacher_id?, reason?}`: старое → `rescheduled`, возвращается новое занятие (`rescheduled_from_id`) |
| GET/PUT | `/lessons/{id}/attendance/` | `education.attendance.view` / `.update` | `PUT {records: [{enrollment_id, status: present\|late\|absent\|excused, note?}]}` — до 200 студентов одним запросом; `GET` — ведомость всех зачисленных на дату занятия |
| GET/POST | `/lesson-attendance/` | `education.attendance.view` / `.create` | список (`lesson`, `group`, `student`, `status`); `POST {lesson_id, enrollment_id, status, note?}` |
| GET/PATCH | `/lesson-attendance/{id}/` | view / update | |
| GET | `/groups/{id}/attendance-summary/` | `education.attendance.view` | по студентам: `present`, `late`, `absent`, `excused`, `percent` = (present+late) / (present+late+absent) |
| GET/POST | `/assessments/` | `education.assessments.view` / `.create` | контрольные точки, см. §5c.2 |
| GET/PATCH/DELETE | `/assessments/{id}/` | `education.assessments.view` / `.update` / `.archive` | `DELETE` — только без оценок и пересдач |
| POST | `/assessments/{id}/publish/` | `education.assessments.update` | публикация результатов, только из `grading` |
| GET/PUT | `/assessments/{id}/grades/` | view / update | `PUT {grades: [{enrollment_id, score?, mark?, comment?, lock_version?, reason?}]}` — всё или ничего |
| GET/POST | `/grades/` | view / create | `POST {assessment_id, enrollment_id, score?, mark?}`; `409 grade_exists` |
| GET/PATCH | `/grades/{id}/` | view / update | `PATCH {score?, mark?, comment?, lock_version, reason?}` |
| GET | `/grades/{id}/history/` | `education.grades.view` | неизменяемая история `[{old_score, new_score, old_mark, new_mark, reason, changed_by_id, created_at}]` |

Правила. Пересечения по времени преподавателя, аудитории и группы дают `409 teacher_busy` / `room_busy` / `group_busy`; от гонок защищают ограничения исключения PostgreSQL (`btree_gist`) на занятия в статусах `planned`/`held`. Проведённым занятие можно отметить только после начала; преподаватель правит своё занятие и посещаемость в течение 48 часов после окончания, позже — менеджер (`403`). Посещаемость отмечается по зачислениям, действовавшим на дату занятия (иначе `400`), отменённое и будущее занятие — `409 invalid_state`. Существующую оценку меняют только с актуальным `lock_version` (`409 version_conflict`, `details.lock_version`); в опубликованной контрольной точке любое изменение и новая оценка требуют `reason`; каждое изменение пишет `GradeHistory` (триггер PostgreSQL запрещает правку и удаление) и аудит. Аудит: `teacher.*`, `guardian.*`, `guardian_link.*`, `room.*`, `lesson_schedule.*`, `lesson.*`, `lesson_attendance.*`, `assessment.*`, `grade.*`.

### 5c.2 Контрольные точки, экзамены, программы, задания, материалы (EDU-12, 14, 05, 15, 16)

Видимость — по правилам §5c.1: чужой филиал или чужая группа — `404`; видимый объект без права на действие — `403`. Писать в группе (контрольные точки, допуск, задания, сдачи, материалы группы) может тот, у кого есть право в филиале группы и группа доступна целиком (менеджер) или ведётся им (преподаватель). Списки постраничные. Поля курса и группы из §5c дополнены: `course.min_attendance_percent` (0–100 или `null`), `group.program_id` (активная программа, в состав которой входит курс группы; иначе `400`).

**Контрольные точки и итог**

`Assessment`: `{id, group:{id,name}, kind, title, max_score, weight, held_at, status, published_at, retake_of_id, is_exam}`. `status`: `planned→held→grading→published`. `weight` — процент итога (0–100), сумма по группе без пересдач не больше 100 (`409 weight_sum_exceeded`, `details.used`, `details.limit`). После публикации `max_score`, `weight`, `kind` не меняются; у пересдачи не меняются `weight`, `kind` (`409 invalid_state`). Экзамен (`is_exam`) — `kind` `exam` или `final` без `retake_of_id`.

| Метод | URL | Право | Назначение |
|---|---|---|---|
| GET/POST | `/assessments/` | `education.assessments.view` / `.create` | фильтры `group`, `status`; `POST {group_id, title, kind?, max_score?, weight?, held_at?}` |
| POST | `/assessments/{id}/transition/` | `education.assessments.update` | `{status: held\|grading}`; иной переход — `409 invalid_state`, `details.allowed` |
| GET | `/assessments/{id}/admission/` | `education.exams.view` | `{assessment, min_attendance_percent, students:[{enrollment_id, student:{id,full_name}, attendance_percent, computed_admitted, computed_reason, override:{admitted,reason,decided_by_id}\|null, admitted}]}`; не экзамен — `409 not_an_exam` |
| PUT | `/assessments/{id}/admission/` | `education.exams.update` и менеджер филиала | `{overrides:[{enrollment_id, admitted, reason}]}` (1–200), всё или ничего |
| POST | `/assessments/{id}/retake/` | `education.assessments.create` | `{title?, held_at?}` → `201 Assessment`; только к экзамену в `grading`/`published` |
| GET | `/groups/{id}/final-grades/` | `education.grades.view` | `{group_id, weights_total, published_weights, weights_complete, students:[{enrollment_id, student, items:[{assessment_id, title, weight, max_score, score, percent}], final_percent}]}` |

Посещаемость = (present+late) / (present+late+absent), `excused` не учитывается; при заданном минимуме и отсутствии отметок студент не допущен. Оценка недопущенному — `409 not_admitted`; по пересдаче без оценки за исходную работу — `409 not_eligible` (`details.enrollment_ids`). Итог считает только сервер по опубликованным точкам: пропущенная оценка — 0, пересдача с баллом заменяет исходную, результат нормируется на сумму опубликованных весов (`final_percent` = `null`, если она 0).

**Программы** (не привязаны к филиалу; запись — только право на уровне организации)

`Program`: `{id, name, description, duration_hours, completion_rules, is_active, courses:[{course:{id,name}, position, is_required}], open_groups}`.

| Метод | URL | Право | Назначение |
|---|---|---|---|
| GET/POST | `/programs/` | `education.programs.view` / `.create` | фильтры `is_active`, `search`; `POST {name, description?, duration_hours?, completion_rules?, courses?:[{course_id, is_required?}]}` (до 50, порядок задаёт `position`); дубль названия — `409` |
| GET/PATCH/DELETE | `/programs/{id}/` | view / update / archive | `courses` в `PATCH` заменяет состав целиком; архив — `409` при группах `planned`/`active` |
| GET | `/programs/{id}/progress/?student=` | `education.programs.view` | `{program_id, student, items:[{course, position, is_required, state: completed\|in_progress\|not_started, enrollment_id}], required_total, required_completed, completed, checked_at}`; невидимый студент — `404` |

**Задания и сдачи** (это не задачи §6; сдачу вносит преподаватель, портала пока нет)

`Assignment`: `{id, group_id, lesson_id, title, description, due_at, max_score, created_at, files:[File]}`. `File`: `{id, filename, mime_type, size, created_at, download_url}`. `Submission`: `{id, assignment_id, enrollment_id, student, status: submitted\|returned\|accepted, attempt, text, submitted_at, is_late, score, feedback, reviewed_at, files:[File + attempt]}`.

| Метод | URL | Право | Назначение |
|---|---|---|---|
| GET/POST | `/assignments/` | `education.assignments.view` / `.create` | фильтры `group`, `lesson`; `POST {group_id, lesson_id?, title, description?, due_at?, max_score?}` |
| GET/PATCH/DELETE | `/assignments/{id}/` | view / update / archive | `max_score` не меняется после выставления баллов (`409 invalid_state`); архив при сдачах — `409 has_submissions` |
| POST | `/assignments/{id}/files/` | `.update` | multipart `file` → `201 File` |
| DELETE | `/assignments/{id}/files/{file_id}/` | `.update` | `204` |
| GET | `/assignments/{id}/files/{file_id}/download/` | `.view` | файл; аудит |
| POST | `/assignments/{id}/submit/` | `.update` | multipart `enrollment_id`, `text?`, `files[]` (до 10) → `201 Submission`; повтор только после возврата (`409 invalid_state`); зачисление должно быть активным |
| GET | `/submissions/` | `.view` | фильтры `assignment`, `enrollment`, `status` |
| GET | `/submissions/{id}/` | `.view` | |
| POST | `/submissions/{id}/review/` | `.update` | `{action: return\|accept, feedback?, score?}`; для `return` нужен `feedback`; только из `submitted` |
| GET | `/submissions/{id}/files/{file_id}/download/` | `.view` | файл; аудит |

**Учебные материалы**

`Material`: `{id, group_id, course_id, title, description, kind: file\|link, url, file:{filename,mime_type,size,download_url}\|null, is_visible, available_from, status: available\|hidden, created_at}`. Задаётся ровно одно из `group_id`, `course_id`. Материалы курса видны всем с правом просмотра, пишет их только держатель `education.courses.manage` на уровне организации. Пока материал `hidden`, `url` ссылки отдаётся `null`, а скачивание файла — `403` тем, кто не вправе менять материал.

| Метод | URL | Право | Назначение |
|---|---|---|---|
| GET/POST | `/learning-materials/` | `education.learning_materials.view` / `.create` | фильтры `group`, `course`; `POST` multipart/JSON `{group_id\|course_id, title, description?, kind, url?, file?, is_visible?, available_from?}`; `url` только `http(s)://` |
| GET/PATCH/DELETE | `/learning-materials/{id}/` | view / update / archive | `PATCH {title?, description?, url?, is_visible?, available_from?}` |
| GET | `/learning-materials/{id}/download/` | `.view` | файл; аудит; для ссылки `404` |

Аудит: `assessment.*`, `exam_admission.decided`, `program.*`, `assignment.*`, `submission.*`, `learning_material.*`.

---

## 6. Задачи

**TaskListItem** (для списков и Kanban)
```json
{
  "id": "t1...", "number": 42, "title": "Сверка актов за ноябрь",
  "status": "in_progress", "priority": "high",
  "department": { "id": "a1...", "name": "Бухгалтерия", "code": "accounting" },
  "assignee": { /* UserShort | null */ },
  "creator": { /* UserShort */ },
  "deadline": "2026-12-10T12:00:00Z",
  "is_overdue": false,
  "deadline_bucket": "week",
  "is_request": false,
  "comments_count": 3, "attachments_count": 1, "co_assignees_count": 1,
  "complexity": 3,
  "completed_at": null,
  "created_at": "2026-12-01T09:00:00Z", "updated_at": "2026-12-06T09:00:00Z"
}
```
`is_request` — межотдельное поручение; хранимый флаг, вычисляется один раз при создании (ARCHITECTURE §5.4): `true`, только если у постановщика был отдел, он отличается от отдела задачи и постановщик не менеджер отдела задачи. Задачи director/super_admin поручениями не бывают. `deadline_bucket` — `DeadlineBucket`, считается в поясе организации (для закрытых задач — `none`). `is_overdue` и фильтр `overdue` используют одно выражение.

**TaskDetail** = TaskListItem плюс поля:
```json
{
  "description": "Сверить акты с контрагентами...",
  "source_department": { /* DepartmentShort | null */ },
  "reviewer": { /* UserShort | null */ },
  "requires_review": true,
  "co_assignees": [ /* UserShort */ ],
  "watchers": [ /* UserShort */ ],
  "quality_score": null,
  "started_at": "2026-12-02T10:00:00Z", "submitted_at": null, "completed_at": null,
  "first_overdue_at": null,
  "status_before_pause": null,
  "linked_documents": [ { "id": "d1...", "title": "Акт сверки", "category": {"id": "...", "name": "Акты"}, "confidentiality": "department" } ],
  "attachments": [ { /* Attachment, см. 6.14 */ } ],
  "allowed_transitions": [
    { "action": "submit", "to_status": "on_review", "requires_reason": false, "accepts_quality_score": false },
    { "action": "pause", "to_status": "paused", "requires_reason": true, "accepts_quality_score": false },
    { "action": "cancel", "to_status": "cancelled", "requires_reason": true, "accepts_quality_score": false }
  ],
  "permissions": { "can_edit": true, "can_edit_review_settings": true, "can_assign": true, "can_delete": true, "can_comment": true, "can_attach": true, "can_manage_watchers": true, "can_link_documents": true }
}
```
`linked_documents` содержит только документы, видимые текущему пользователю. `attachments` — все неудалённые вложения задачи (отдельного списка вложений нет). `allowed_transitions` — список TransitionOption (§0.8): переходы, доступные текущему пользователю прямо сейчас (`assign` в него не входит, вместо него — `permissions.can_assign`). Поле `allowed_actions` удалено. `can_edit_review_settings` = `false` для исполнителя задачи (он не меняет `requires_review` и `reviewer_id` своей задачи).

### 6.1 `GET /tasks/`
Auth: да. Список задач из `Task.objects.visible_to(user)`, пагинированный, TaskListItem.
Фильтры:
| Параметр | Пример | Описание |
|---|---|---|
| `department` | `uuid,uuid` | отдел-исполнитель |
| `status` | `new,assigned` | TaskStatus |
| `priority` | `high,critical` | TaskPriority |
| `assignee` | `uuid` или `me` | основной исполнитель |
| `creator` | `uuid` или `me` | постановщик |
| `participant` | `me` | я исполнитель, соисполнитель, наблюдатель, постановщик или проверяющий |
| `reviewer` | `uuid` или `me` | |
| `scope` | `my` / `department` | `my` — я assignee или co_assignee (страница «Мои задачи»); `department` — задачи моего отдела |
| `overdue` | `true` / `false` | по вычисляемому `is_overdue` |
| `deadline_bucket` | `overdue,today` | DeadlineBucket |
| `is_request` | `true` | только межотдельные поручения |
| `deadline_after`, `deadline_before` | `2026-12-31` | |
| `created_after`, `created_before` | `2026-12-01` | |
| `completed_after` | `2026-11-23T00:00:00Z` | `completed_at ≥` (для догрузки колонки `done` Kanban) |
| `search` | `акт` | по `title`, `description`; число или `T-42` ищет по `number` |
| `ordering` | `-created_at` | `created_at`, `deadline` (пустой дедлайн всегда в конце, в обе стороны), `priority` (critical → low), `status`, `number`, `updated_at`, `board` (= порядок колонки Kanban: priority critical → low, затем deadline по возрастанию, пустые в конце, затем `number`). По умолчанию `-created_at` |

**«Мои задачи»:** `GET /tasks/?scope=my&status=new,assigned,in_progress,on_review,paused&ordering=deadline` — при такой сортировке группы `deadline_bucket` идут подряд (просроченные → сегодня → неделя → позже → без срока), фронт рисует заголовки групп по полю `deadline_bucket` и догружает страницы (infinite scroll). Счётчики групп при необходимости — `?deadline_bucket=X&page_size=1` (читается `count`; запрос дешёвый, `count` без выборки полей).

**Бейджи сайдбара:** `GET /tasks/?scope=my&overdue=true&page_size=1` и т.п. — читается `count`. Отдельного эндпоинта нет.

Пример: `GET /api/v1/tasks/?department=a1...&status=in_progress&ordering=deadline`.

### 6.2 `GET /tasks/board/` — Kanban
Auth: да. Принимает те же фильтры, что 6.1, кроме `status`, `ordering` и пагинации. Дополнительно `statuses=new,assigned,in_progress,on_review,done` (по умолчанию эти пять; `paused`, `rejected`, `cancelled` можно добавить) и `limit` (сколько карточек на колонку, по умолчанию 50, максимум 200). В колонке `done` — только задачи с `completed_at` за последние 14 дней (`done_since` в ответе). В колонке карточки сортируются как `ordering=board`.

Карточки колонок — TaskListItem **плюс** `allowed_transitions` (TransitionOption[]), чтобы подсветить допустимые колонки без запроса деталей. `count` — сколько всего задач в колонке **с теми же фильтрами и тем же окном 14 дней для `done`**, поэтому подпись «показано N из count» честная. **Догрузка колонки** («показать ещё»): `GET /tasks/?status=<колонка>&ordering=board&page=2&page_size=50` с теми же фильтрами (для `done` — плюс `completed_after=<done_since>`).
```json
// 200
{
  "columns": [
    { "status": "new", "count": 4, "results": [ /* TaskListItem */ ] },
    { "status": "assigned", "count": 7, "results": [ ] },
    { "status": "in_progress", "count": 12, "results": [ ] },
    { "status": "on_review", "count": 3, "results": [ ] },
    { "status": "done", "count": 20, "results": [ ] }
  ],
  "done_since": "2026-11-23T00:00:00Z"
}
```
`results` — не больше `limit`. Перетаскивание карточки = `POST /tasks/{id}/transition/` с тем `action`, у которого `to_status` равен статусу целевой колонки. Если таких несколько (`complete` и `approve` в `done` — у одного пользователя одновременно не бывает), берётся первый. Если `requires_reason` или `accepts_quality_score` — сначала модалка. Колонки без подходящего `to_status` подсвечиваются как недопустимые.

### 6.3 `POST /tasks/` — создать задачу
Auth: perm `tasks.create`. **Idempotency (обязательно).**
```json
// request
{
  "title": "Подготовить договор аренды",
  "description": "Шаблон в документах",
  "department_id": "c3...",
  "assignee_id": "u5...",
  "co_assignee_ids": ["u6..."],
  "watcher_ids": [],
  "reviewer_id": null,
  "requires_review": true,
  "priority": "high",
  "deadline": "2026-12-15T12:00:00Z",
  "complexity": 3,
  "document_ids": []
}
// 201 — TaskDetail
```
Правила (ARCHITECTURE §6.3):
- Обязательны `title` (1..255) и `department_id`.
- `assignee_id` и `deadline` передаются вместе: задача создаётся в статусе `assigned`. Если их нет — статус `new`.
- `assignee_id` может передать только менеджер `department_id` (исполнитель — активный сотрудник этого отдела) или сотрудник, назначающий самого себя в своём отделе (личная задача, `requires_review=false`). Иначе `403`.
- Без менеджерских прав и без исполнителя: в чужом отделе — **поручение** (`is_request=true`), в своём отделе — предложение начальнику (`is_request=false`). В обоих случаях создатель добавляется в наблюдатели.
- Задача без исполнителя, созданная не `Department.head` целевого отдела, порождает `request_received` его руководителям (ARCHITECTURE §6.3, §8.1) — в том числе если её создал директор.
- `reviewer_id` не может совпадать с `assignee_id`, если `requires_review=true` (`400`). По умолчанию вычисляется (ARCHITECTURE §5.4).
- `deadline` должен быть в будущем. `document_ids` — только видимые пользователю документы с уровнем ≥ `edit` (иначе `400`, `details: {"document_ids.0": [...]}`).

Ошибки: `400 validation_error`, `400 idempotency_key_required`, `403`, `409 idempotency_conflict` / `request_in_progress`.

### 6.4 `GET /tasks/{id}/`
Auth: видимость. Ответ `200` TaskDetail. Ошибки: `404`.

### 6.5 `PATCH /tasks/{id}/` — изменить поля
Auth: `permissions.can_edit` — менеджер задачи или постановщик, пока задача в статусе `new`. Изменяемые поля: `title`, `description`, `priority`, `deadline`, `complexity`, `requires_review`, `reviewer_id`, `department_id` (только менеджер обоих отделов и только в статусе `new`). `requires_review` и `reviewer_id` **не может менять исполнитель задачи**, даже если он менеджер (`403`, см. `permissions.can_edit_review_settings`). Статус и исполнитель здесь не меняются: для этого `/transition/` и `/assign/`.
```json
// request
{ "deadline": "2026-12-20T12:00:00Z", "deadline_change_reason": "Контрагент задерживает документы", "priority": "critical", "expected_updated_at": "2026-12-06T09:00:00Z" }
// 200 — TaskDetail
```
`expected_updated_at` необязателен, но фронт передаёт его из открытой формы. Если задачу уже изменил кто-то другой — `409 stale_data` (`details.updated_at` — текущее значение); фронт показывает «Задачу изменили, обновите данные». Если меняется `deadline` и у задачи уже был дедлайн, `deadline_change_reason` (1..1000) обязателен. Для задач в `done`, `cancelled`, `rejected` PATCH запрещён (`409 conflict`). Ошибки: `400`, `403`, `404`, `409`.

### 6.6 `DELETE /tasks/{id}/` — логическое удаление
Auth: менеджер задачи (`permissions.can_delete`). `204`. Задача пропадает из всех списков и отчётов. В БД и аудите (`task.deleted`) она остаётся. Ошибки: `403`, `404`.

### 6.7 `POST /tasks/{id}/assign/` — назначить исполнителя
Auth: менеджер задачи. Допустимые статусы: `new`, `assigned`, `in_progress`, `paused` (как в ARCHITECTURE §6.2). Из `new` задача переходит в `assigned`; в остальных статус **не меняется**, `started_at` сохраняется. В `on_review` смена исполнителя запрещена (сначала `return`).
```json
// request
{
  "assignee_id": "u5...",
  "deadline": "2026-12-15T12:00:00Z",
  "co_assignee_ids": ["u6...", "u7..."],
  "comment": "Срочно, по просьбе директора",
  "expected_status": "new"
}
// 200 — TaskDetail
```
- `deadline` обязателен, если у задачи его нет. Если дедлайн отличается от текущего, обязателен `deadline_change_reason`.
- `co_assignee_ids` (если передан) **заменяет** список соисполнителей. Основной исполнитель не может одновременно быть соисполнителем — `400`.
- Исполнитель — активный сотрудник отдела задачи. Если он совпадает с `reviewer`, а `requires_review=true` — `400`.
- Пишется TaskHistory(`assigned`), рассылаются уведомления `task_assigned` и `task_unassigned`.

Ошибки: `400`, `403`, `404`, `409 invalid_transition` (статус `on_review`, `done`, `cancelled`, `rejected`), `409 status_conflict`.

### 6.8 `POST /tasks/{id}/transition/` — сменить статус
Auth: по таблице ARCHITECTURE §6.2.
```json
// request
{ "action": "return", "reason": "Не приложен акт сверки с ОсОО «Альфа»", "expected_status": "on_review" }
// request (approve)
{ "action": "approve", "quality_score": 5, "comment": "Отлично" }
// 200 — TaskDetail
```
| Поле | Тип | Когда обязательно |
|---|---|---|
| `action` | TaskAction | всегда |
| `reason` | string 1..1000 | для `return`, `pause`, `reject`, `cancel`, `reopen` |
| `comment` | string ≤ 1000 | необязательно; сохраняется в TaskHistory.reason для действий без обязательного reason |
| `quality_score` | int 1..5 | необязательно, только для `approve` |
| `expected_status` | TaskStatus | необязательно; при несовпадении — `409 status_conflict` |

Правило исполнителя (ТЗ §3.2): исполнитель задачи, **какой бы ни была его роль**, может выполнить `complete` только при `requires_review=false`; при `requires_review=true` — только `submit`. `complete` при `requires_review=true` недоступен никому (менеджер сначала снимает флаг через PATCH, если он не исполнитель). `approve` своей задачи исполнителю запрещён (кроме director и super_admin).

Ошибки: `400` (нет `reason`), `403 permission_denied`, `404`, `409 invalid_transition` (`details: {"action": ["Из статуса «Завершена» действие недоступно."], "allowed_transitions": [ /* TransitionOption */ ]}`), `409 status_conflict`.

### 6.9 `GET /tasks/{id}/comments/`
Auth: видимость задачи. Пагинированный список, сортировка `created_at` по возрастанию (`?ordering=-created_at` — в обратном порядке).
```json
// 200
{ "count": 2, "next": null, "previous": null, "results": [
  { "id": "c1...", "author": { /* UserShort */ }, "body": "Акт приложил", "created_at": "2026-12-06T10:00:00Z", "is_deleted": false, "can_delete": true }
] }
```
Редактирования комментариев в MVP нет (поля `edited_at` и `can_edit` удалены): ошибку исправляют удалением и новым комментарием.
Удалённые комментарии остаются в списке как `{"is_deleted": true, "body": ""}`, чтобы не ломать нить обсуждения.

### 6.10 `POST /tasks/{id}/comments/`
Auth: `permissions.can_comment` — участник задачи или пользователь, у которого задача в `visible_department_ids` и роль не observer. Observer может комментировать только задачи, где он наблюдатель. Idempotency (желательно).
```json
// request
{ "body": "Акт приложил" }
// 201 — Comment
```
Ошибки: `400` (пустой body или больше 10 000 символов), `403`, `404`.

### 6.11 *(удалён: редактирование комментариев — вне MVP)*

### 6.12 `DELETE /tasks/{id}/comments/{comment_id}/`
Auth: автор или менеджер задачи. `204`, логическое удаление, пишется TaskHistory(`comment_deleted`).

### 6.13 `GET /tasks/{id}/history/`
Auth: видимость задачи. Пагинированный список, сортировка `-created_at`. Фильтр `event` (через запятую).
```json
// 200
{ "count": 5, "next": null, "previous": null, "results": [
  { "id": "h1...", "event": "deadline_changed", "actor": { /* UserShort | null — null = система */ }, "field": "deadline", "old_value": "2026-12-10T12:00:00Z", "new_value": "2026-12-20T12:00:00Z", "reason": "Контрагент задерживает документы", "occurred_at": "2026-12-06T09:00:00Z", "created_at": "2026-12-06T09:00:00Z" },
  { "id": "h2...", "event": "assigned", "actor": { }, "field": "assignee", "old_value": { "id": "u4...", "full_name": "Петров Пётр" }, "new_value": { "id": "u5...", "full_name": "Асанов Нурлан" }, "reason": "", "created_at": "..." },
  { "id": "h3...", "event": "status_changed", "actor": { }, "field": "status", "old_value": "in_progress", "new_value": "on_review", "reason": "", "created_at": "..." }
] }
```
Формат `old_value`/`new_value` (**единый** для 6.13, 5.11 и `recent_activity` в 11.1 — фронт рисует их одним компонентом): для статусов и приоритетов — строка-код; для пользователей — `{id, full_name}`; для дат — ISO-строка; для участников, вложений и документов — `{id, full_name}` или `{id, title}`. Для `overdue` `created_at` — время записи, а `occurred_at` (есть в каждом элементе) — момент дедлайна.

### 6.14 Attachment (объект; отдельного списка нет — вложения приходят в `TaskDetail.attachments`)
```json
{ "id": "at1...", "original_filename": "act.pdf", "mime_type": "application/pdf", "size": 182344, "can_preview": true, "uploaded_by": { /* UserShort */ }, "created_at": "2026-12-06T10:00:00Z", "can_delete": true }
```
`can_preview` считается тем же правилом, что у документов (`previewable_mime_types` из 2.1 и размер ≤ `preview_max_size_mb`). *(`GET /tasks/{id}/attachments/` удалён.)*

### 6.15 `POST /tasks/{id}/attachments/`
Auth: `permissions.can_attach` (участник задачи, кроме observer, или менеджер). `multipart/form-data`: поле `file`. Idempotency (желательно). `201` — Attachment. **Вложение видят и скачивают все, кто видит задачу** (включая наблюдателей): фронт показывает предупреждение и предлагает для конфиденциальных файлов загрузить документ и привязать его (6.20). Ошибки: `403`, `404`, `413 file_too_large`, `415 unsupported_file_type`, `409 conflict` (задача в `done`, `cancelled` или `rejected`).

### 6.16 `GET /tasks/{id}/attachments/{attachment_id}/download/`
Auth: видимость задачи. Ответ — поток файла, `Content-Disposition: attachment; filename*=UTF-8''act.pdf`. Параметр `?inline=true` отдаёт inline (предпросмотр) только для `can_preview`, иначе `415 unsupported_file_type`. Пишется аудит `task.attachment_downloaded`. Ошибки: `404`, `415`, `429` (больше 3 одновременных скачиваний).

### 6.17 `DELETE /tasks/{id}/attachments/{attachment_id}/`
Auth: тот, кто загрузил, или менеджер задачи. `204` (логическое удаление, TaskHistory `attachment_removed`).

### 6.18 `POST /tasks/{id}/watchers/` — добавить наблюдателей
Auth: `permissions.can_manage_watchers` — менеджер или постановщик. Пользователь может добавить **себя**, если задача ему видна.
```json
// request
{ "user_ids": ["u8...", "u9..."] }
// 200
{ "watchers": [ /* UserShort */ ] }
```
Наблюдатель получает доступ к задаче на чтение (и только к ней). Ошибки: `400` (неактивный пользователь), `403`, `404`.

### 6.19 `DELETE /tasks/{id}/watchers/{user_id}/`
Auth: менеджер, постановщик или сам наблюдатель (отписаться). `204`. Ошибки: `403`, `404`.

### 6.20 `POST /tasks/{id}/documents/` — привязать документ
Auth: `permissions.can_link_documents` (участник, кроме observer, или менеджер) **и** уровень ≥ `edit` на документ. Пикер документа на фронте использует `GET /documents/?min_access=edit&not_linked_to_task=<task_id>&search=...`.
```json
// request
{ "document_id": "d1..." }
// 200
{ "linked_documents": [ { "id": "d1...", "title": "Акт сверки", "category": {"id": "...", "name": "Акты"}, "confidentiality": "department" } ] }
```
Ошибки: `400` (уже привязан), `403`, `404`.

### 6.21 `DELETE /tasks/{id}/documents/{document_id}/` — отвязать
Auth: как 6.20. `204`.

---

## 7. Категории документов

**Category**
```json
{ "id": "k1...", "name": "Зарплатные документы", "code": "payroll", "department": { /* DepartmentShort | null */ }, "default_confidentiality": "confidential", "is_active": true, "sort_order": 50, "documents_count": 14 }
```
`documents_count` считает только документы, видимые текущему пользователю (через `Subquery` по `visible_to`, без N+1).

### 7.1 `GET /document-categories/`
Auth: да. Без пагинации. Фильтры: `department` (uuid или `none` для общих), `is_active` (по умолчанию `true`). Сортировка: `department`, `sort_order`, `name`.

### 7.2 `POST /document-categories/`
Auth: perm `documents.manage_categories`.
```json
// request
{ "name": "Доверенности", "code": "power_of_attorney", "department_id": "c3...", "default_confidentiality": "department", "sort_order": 60 }
// 201 — Category
```
Ошибки: `400`, `403`, `409 conflict` (code занят).

### 7.3 `PATCH /document-categories/{id}/`
Auth: perm `documents.manage_categories`. Поля: `name`, `default_confidentiality`, `is_active`, `sort_order`. `code` и `department_id` неизменяемы. `200` Category. Новое значение `default_confidentiality` действует только на новые документы.

### 7.4 `GET /document-categories/{id}/access/` — функциональные права на категорию
Auth: perm `documents.manage_categories` или `roles.manage`.
```json
// 200
{ "category_id": "k1...", "grants": [
  { "id": "g1...", "user": { /* UserShort */ }, "department": null, "level": "manage", "granted_by": { /* UserShort */ }, "created_at": "..." },
  { "id": "g2...", "user": null, "department": { /* DepartmentShort */ }, "level": "view", "granted_by": { }, "created_at": "..." }
] }
```

### 7.5 `PUT /document-categories/{id}/access/` — заменить гранты категории
Auth: как 7.4.
```json
// request
{ "grants": [ { "user_id": "u3...", "level": "manage" }, { "department_id": "a1...", "level": "view" } ] }
// 200 — как 7.4
```
В каждом элементе — ровно одно из `user_id`/`department_id`, иначе `400` (`details: {"grants.1": [...]}`). Аудит `category.access_changed` (diff, `target_user` для персональных грантов), затронутым пользователям сбрасывается кэш прав.

---

## 8. Документы

**DocumentListItem**
```json
{
  "id": "d1...", "title": "Договор аренды №5",
  "category": { "id": "k2...", "name": "Договоры", "code": "contracts" },
  "department": { /* DepartmentShort */ },
  "tags": ["аренда", "2026"],
  "confidentiality": "department",
  "owner": { /* UserShort */ },
  "current_version": { "id": "v3...", "version": 3, "original_filename": "dogovor.pdf", "mime_type": "application/pdf", "size": 230411, "created_at": "2026-12-05T10:00:00Z" },
  "is_archived": false,
  "my_access": "download",
  "created_at": "2026-11-01T10:00:00Z", "updated_at": "2026-12-05T10:00:00Z"
}
```
`my_access` — эффективный AccessLevel текущего пользователя (вычисляется SQL-аннотацией в том же запросе).

**DocumentDetail** = DocumentListItem плюс:
```json
{
  "description": "...",
  "archived_at": null, "archived_by": null,
  "linked_tasks": [ { "id": "t1...", "number": 42, "title": "...", "status": "in_progress" } ],
  "versions": [ { "id": "v3...", "version": 3, "original_filename": "dogovor_v3.pdf", "mime_type": "application/pdf", "size": 230411, "sha256": "...", "comment": "Правки юриста", "uploaded_by": { /* UserShort */ }, "created_at": "2026-12-05T10:00:00Z", "is_current": true, "can_preview": true } ],
  "can_preview": true,
  "permissions": { "can_download": true, "can_edit": false, "can_manage": false, "can_change_confidentiality": false, "can_view_history": false }
}
```
`linked_tasks` содержит только задачи, видимые пользователю. `versions` — все версии, сортировка `-version` (отдельного списка версий нет). `can_preview` (у документа — для текущей версии) = MIME из `previewable_mime_types` и размер ≤ `preview_max_size_mb`. `can_change_confidentiality` — может ли пользователь менять конфиденциальность (правила 8.11). `can_view_history` = уровень `manage` или `audit.view` — можно открыть историю (8.14).

### 8.1 `GET /documents/`
Auth: да. Только `Document.objects.visible_to(user)`. Пагинированный список DocumentListItem.
Фильтры: `department` (uuid, через запятую), `category` (uuid, через запятую), `confidentiality`, `tag` (через запятую — должны быть все; сравнение без учёта регистра, теги хранятся в нижнем регистре), `owner` (uuid или `me`), `archived` (`false` по умолчанию, `true` — только архивные, `all`), `task` (uuid — привязанные к задаче), `not_linked_to_task` (uuid — исключить уже привязанные к задаче), `min_access` (`view`/`download`/`edit`/`manage` — только документы, где `my_access` не ниже), `created_after`, `created_before`. Поиск `search` — по `title`, `description` и тегам (точное совпадение тега). Сортировка: `title`, `created_at`, `updated_at` (по умолчанию `-updated_at`). Справочника тегов в MVP нет: поле тегов — свободный ввод.

### 8.2 `POST /documents/upload/` — загрузить новый документ (создаёт версию 1)
Auth: perm `documents.upload`. `multipart/form-data`. Idempotency (желательно).
| Поле | Обязательно | Описание |
|---|---|---|
| `file` | да | файл |
| `title` | нет | по умолчанию — имя файла без расширения |
| `description` | нет | |
| `category_id` | да | активная категория. Если у категории `default_confidentiality=confidential`, загружать могут только director и обладатели CategoryAccess ≥ `edit` на неё |
| `department_id` | нет | по умолчанию — отдел категории, иначе отдел пользователя. Должен быть своим отделом или управляемым. Если у категории есть отдел, `department_id` обязан с ним совпадать (`400`) |
| `confidentiality` | нет | по умолчанию `category.default_confidentiality`. Значение `confidential` может ставить director, менеджер отдела документа или обладатель CategoryAccess ≥ `edit` на категорию. Значение ниже `default_confidentiality` — только director или CategoryAccess `manage` |
| `tags` | нет | можно повторять поле `tags`, или передать строку через запятую; до 10 тегов по ≤ 50 символов |
| `task_id` | нет | сразу привязать к задаче (права как в 6.20) |
| `comment` | нет | комментарий к версии, до 500 символов |

```json
// 201 — DocumentDetail
```
Ошибки: `400`, `403` (нельзя загрузить в чужой отдел или поставить confidential), `413 file_too_large`, `415 unsupported_file_type`, `409 idempotency_conflict`. Уведомление `document_uploaded`.

### 8.3 `GET /documents/{id}/`
Auth: уровень ≥ `view`. `200` DocumentDetail. Ошибки: `404`.

### 8.4 `PATCH /documents/{id}/`
Auth: уровень ≥ `edit`. Поля: `title`, `description`, `tags`, `category_id` (только категория того же отдела или общая; правила загрузки из 8.2 для новой категории), `expected_updated_at` (необязательно, `409 stale_data`). Конфиденциальность здесь **не** меняется — только через 8.11. Архивный документ изменить нельзя — `409 conflict`. `200` DocumentDetail. Аудит `document.updated`.

### 8.5 `DELETE /documents/{id}/` — логическое удаление
Auth: уровень `manage`. Тело (необязательно) `{ "reason": "Дубликат" }`. `204`. Файлы в хранилище остаются. Аудит `document.deleted`. Восстановление в MVP — через Django admin.

### 8.6 *(удалён: `GET /documents/{id}/versions/` — версии приходят в `DocumentDetail.versions`)*

### 8.7 `POST /documents/{id}/versions/` — загрузить новую версию
Auth: ≥ `edit`, документ не в архиве. `multipart/form-data`: `file` (обязательно), `comment`. Idempotency (желательно). `201` — объект версии (как элемент `DocumentDetail.versions`). Новая версия становится `current_version`. Аудит `document.version_uploaded`, уведомление `document_uploaded`. Ошибки: `403`, `404`, `409 conflict` (документ в архиве), `413`, `415`.

### 8.8 `GET /documents/{id}/download/` — скачивание и предпросмотр
Параметры: `?version=<uuid>` (по умолчанию текущая версия), `?inline=true` (предпросмотр).
- Без `inline`: уровень ≥ `download`. Ответ — поток файла, заголовки `Content-Type`, `Content-Length`, `Content-Disposition: attachment; filename*=UTF-8''...`, `Cache-Control: private, no-store`, `X-Content-Type-Options: nosniff`. Аудит `document.downloaded`.
- С `inline=true`: уровень ≥ `view`, только для `can_preview` версии (иначе `415 unsupported_file_type`). `Content-Disposition: inline`, `Content-Security-Policy: sandbox`. Аудит `document.viewed`.

Ошибки (JSON): `403 permission_denied` (скачивание при уровне `view`), `404`, `415`, `429` (больше 3 одновременных скачиваний).

### 8.9 *(удалён: `GET /documents/{id}/preview/` — см. 8.8 с `inline=true`)*

### 8.10 `GET /documents/{id}/access/`
Auth: уровень `manage`.
```json
// 200
{
  "document_id": "d1...",
  "confidentiality": "confidential",
  "grants": [ { "id": "da1...", "user": { /* UserShort */ }, "level": "view", "granted_by": { /* UserShort */ }, "created_at": "..." } ],
  "inherited": [
    { "source": "owner", "user": { /* UserShort */ }, "level": "manage" },
    { "source": "category", "user": null, "department": { /* DepartmentShort */ }, "level": "view" },
    { "source": "role", "description": "Директор", "level": "manage" }
  ]
}
```
`inherited` — справочная информация для UI («кто ещё видит документ»), менять эти права здесь нельзя. Реализуется последним в блоке документов; до этого backend отдаёт `"inherited": []` (поле есть всегда).

### 8.11 `PUT /documents/{id}/access/` — заменить персональные гранты и/или конфиденциальность
Auth: уровень `manage`.
```json
// request
{ "confidentiality": "confidential", "grants": [ { "user_id": "u3...", "level": "view" }, { "user_id": "u4...", "level": "download" } ] }
// 200 — как 8.10
```
Оба поля необязательны, но нужно передать хотя бы одно. Выдать грант можно только активному пользователю, и нельзя выдать уровень выше собственного — `400` (`details: {"grants.0.level": [...]}`).

**Правила конфиденциальности** («сильный доступ» = director или CategoryAccess `manage` на категорию документа; ARCHITECTURE §7.4):
- повысить до `confidential` — director, менеджер отдела документа, CategoryAccess ≥ `edit`;
- понизить ниже `category.default_confidentiality` или снять `confidential` — только «сильный доступ»; владельцу и обладателю персонального `manage` — `403`;
- менять персональные гранты у `confidential` документа — только «сильный доступ».

Аудит: `document.access_changed` (diff по каждому пользователю, `target_user`), смена конфиденциальности — отдельное действие `document.confidentiality_changed`.

### 8.12 `POST /documents/{id}/archive/` — архивировать или вернуть из архива
Auth: `manage`.
```json
// request
{ "archived": true }
// 200 — DocumentDetail
```
Архивный документ доступен на чтение и скачивание по прежним правам, но не изменяется. Аудит `document.archived` / `document.unarchived`. Ошибки: `409 conflict`, если документ уже в запрошенном состоянии.

### 8.13 *(удалён: `POST /documents/{id}/unarchive/` — см. 8.12 с `archived: false`)*

### 8.14 *(удалён: `GET /documents/{id}/history/` — используйте `GET /audit/?object_type=document&object_id=<id>`, §12.1)*
История документа доступна с уровнем `manage` на документ (или `audit.view`); видимость документа проверяется первой, невидимый — `404`. Пользователи с уровнем `view`/`edit` видят историю версий в `DocumentDetail.versions`.

---

## 9. Календарь

**CalendarItem** — элемент ленты (событие или дедлайн задачи)
```json
{
  "id": "ev1...",
  "kind": "event",
  "title": "Планёрка IT",
  "start": "2026-12-08T03:00:00Z",
  "end": "2026-12-08T04:00:00Z",
  "all_day": false,
  "event_type": "meeting",
  "department": { /* DepartmentShort | null */ },
  "is_overdue": false,
  "task": null,
  "color_key": "meeting",
  "can_edit": true
}
```
Для `kind = "task_deadline"`: `id` = id задачи, `start` = `end` = `deadline`, `event_type` = `null`, `task` = `{ "id", "number", "status", "priority", "assignee": UserShort }`, `color_key` = значение priority, `can_edit` = `false` (дедлайн переносится через задачу с причиной). Для событий `can_edit` — организатор или менеджер отдела события (как 9.4); по нему фронт включает drag/resize (`editable`) у конкретного события. Ключ `color_key` фронт отображает в цвет.

**Всё-дневные события (`all_day=true`):** `start` и `end` — даты `"YYYY-MM-DD"` (без времени), `end` **эксклюзивный** (как в FullCalendar): однодневное событие 8 декабря — `start: "2026-12-08"`, `end: "2026-12-09"`. В БД хранится полночь по поясу организации. Тот же формат принимают 9.2 и 9.4 в `start_at`/`end_at` при `all_day=true` и возвращает EventDetail.

### 9.1 `GET /calendar/events/` — лента календаря
Auth: да. Без пагинации. Обязательные параметры `start` и `end` (ISO datetime, интервал не больше 92 дней, иначе `400`).
Фильтры: `kinds=event,task_deadline` (по умолчанию оба), `department` (uuid, через запятую), `user` (uuid — события, где он участник или организатор, и дедлайны задач, где он исполнитель или соисполнитель; `me` — свои), `event_type`, `overdue=true` (только просроченные дедлайны). Задачи берутся только из `Task.objects.visible_to(user)` и только со статусами `new`, `assigned`, `in_progress`, `on_review`, `paused`. События — только из `CalendarEvent.objects.visible_to(user)`.
```json
// 200
[ { /* CalendarItem */ } ]
```
Подходит для FullCalendar (`events` как функция от `start`/`end`): режимы день, неделя, месяц и список.

### 9.2 `POST /calendar/events/`
Auth: perm `calendar.create_events`. Idempotency (желательно).
```json
// request
{
  "title": "Планёрка IT", "description": "", "event_type": "meeting",
  "start_at": "2026-12-08T03:00:00Z", "end_at": "2026-12-08T04:00:00Z", "all_day": false,
  "location": "Переговорная 1", "department_id": "a1...",
  "visibility": "department",
  "participant_ids": ["u1...", "u2..."],
  "remind_minutes_before": 30
}
// 201 — EventDetail
```
**EventDetail**
```json
{ "id": "ev1...", "title": "Планёрка IT", "description": "", "event_type": "meeting", "start_at": "...", "end_at": "...", "all_day": false, "location": "Переговорная 1", "department": { }, "visibility": "department", "organizer": { /* UserShort */ }, "participants": [ /* UserShort */ ], "remind_minutes_before": 30, "can_edit": true, "created_at": "..." }
```
Правила: `end_at >= start_at` (для `all_day` — `end_at > start_at`, эксклюзивно). `visibility=department` требует `department_id`; это должен быть свой отдел или управляемый, иначе `403`. `visibility=organization` требует разрешения `calendar.org_events` (по умолчанию director, deputy_director, super_admin), иначе `403`. Для `all_day=true` `start_at`/`end_at` — даты `YYYY-MM-DD` (см. выше). Участники выбираются через `GET /users/lookup/` и получают `event_invited`. Ошибки: `400`, `403`.

### 9.3 `GET /calendar/events/{id}/`
Auth: видимость события. `200` EventDetail. Ошибки: `404`.

### 9.4 `PATCH /calendar/events/{id}/`
Auth: организатор или менеджер `department` события. Поля — как в 9.2 (`participant_ids` заменяет список). Если меняется `start_at`, напоминания пересчитываются. `200` EventDetail. Ошибки: `400`, `403`, `404`.

### 9.5 `DELETE /calendar/events/{id}/`
Auth: как 9.4. `204` (логическое удаление). В MVP участников об отмене события не уведомляем, событие просто пропадает из их календаря.

---

## 10. Уведомления

**Notification**
```json
{ "id": "n1...", "type": "task_review_requested", "title": "Задача T-42 отправлена на проверку", "body": "Асанов Нурлан передал результат по задаче «Сверка актов»", "payload": { "task_id": "t1...", "task_number": 42 }, "is_read": false, "read_at": null, "created_at": "2026-12-06T12:00:00Z" }
```
Содержимое `payload` по типам: `task_*` и `request_received` → `{task_id, task_number}`; `task_comment` → плюс `comment_id`; `document_uploaded` → `{document_id, version}`; `event_*` → `{event_id, start_at}`. По `payload` фронт строит ссылку: `/tasks/task/:id`, `/documents/document/:id` или `/calendar?date=`.

### 10.1 `GET /notifications/`
Auth: да, только свои уведомления. Пагинированный список, сортировка `-created_at`. Фильтры: `is_read` (`true`/`false`), `type` (через запятую). Ответ дополнительно содержит `unread_count` — общее число непрочитанных (без учёта фильтров):
```json
{ "count": 40, "next": "...", "previous": null, "unread_count": 7, "results": [ /* Notification */ ] }
```
Колокольчик: `GET /notifications/?page_size=10` при открытии и при старте; дальше счётчик ведётся по WS (`unread_count` при подключении, `notification.created`, `notification.read`).

### 10.2 *(удалён: `GET /notifications/unread-count/` — см. `unread_count` в 10.1 и WS)*

### 10.3 `POST /notifications/read/` — отметить прочитанными
Auth: да.
```json
// request — один из вариантов
{ "ids": ["n1...", "n2..."] }
{ "all": true }
{ "all": true, "before": "2026-12-07T10:00:00Z" }
// 200
{ "updated": 2, "unread_count": 5 }
```
Чужие и несуществующие id молча пропускаются (не `404`). Повторный вызов — `200` с `updated: 0`. Другим вкладкам пользователя уходит WS `notification.read`. Ошибки: `400` (нет ни `ids`, ни `all`, или `ids` больше 100).

### 10.4 *(удалён: `POST /notifications/read-all/` — см. 10.3 с `all: true`)*

---

## 11. Dashboard и отчёты

Общие параметры отчётов: `date_from`, `date_to` (даты `YYYY-MM-DD` в поясе организации, включительно; по умолчанию — первый и последний день текущего месяца; период не больше 366 дней), `department` (uuid, через запятую; только в пределах области видимости, иначе `403`). Определения метрик — ARCHITECTURE §10.

### 11.1 `GET /dashboard/`
Auth: да. Состав ответа зависит от прав:
- с `dashboard.org` — по `visible_department_ids` (фильтры `department`, `date_from`, `date_to`);
- без `dashboard.org` — личный dashboard (`scope: "personal"`): `totals` по своим задачам, `departments` = `[]`, `workload` = только сам пользователь.
```json
// 200
{
  "scope": "organization",
  "period": { "date_from": "2026-12-01", "date_to": "2026-12-31" },
  "totals": { "employees": 50, "active_tasks": 34, "overdue_tasks": 5, "on_review_tasks": 4, "completed_tasks": 82, "created_tasks": 95 },
  "departments": [
    { "department": { "id": "a1...", "name": "IT", "code": "it" }, "active_tasks": 15, "overdue_tasks": 2, "completed_tasks": 30, "employees": 18 }
  ],
  "workload": [
    { "user": { /* UserShort */ }, "active_tasks": 6, "overdue_tasks": 1, "critical_tasks": 1, "high_tasks": 2, "load_points": 14, "nearest_deadline": "2026-12-08T12:00:00Z" }
  ],
  "recent_activity": [
    { "id": "h9...", "event": "status_changed", "actor": { /* UserShort | null */ }, "task": { "id": "t1...", "number": 42, "title": "Сверка актов" }, "document": null, "old_value": "in_progress", "new_value": "on_review", "created_at": "2026-12-06T12:00:00Z" },
    { "id": "dv3...", "event": "document_uploaded", "actor": { }, "task": null, "document": { "id": "d1...", "title": "Договор №5" }, "old_value": null, "new_value": null, "created_at": "..." }
  ]
}
```
`active_tasks`, `overdue_tasks`, `on_review_tasks` — состояние на текущий момент. `completed_tasks`, `created_tasks` — за период. В режиме `organization` `totals`, `departments` и `workload` считаются **по отделам** из `visible_department_ids` (с учётом фильтра `department`), а не по всем видимым задачам: задачи других отделов, где пользователь просто участник, сюда не входят. `workload` — только активные сотрудники, отсортирован по `load_points` по убыванию, до 20 строк (параметр `workload_limit`, максимум 100); полная таблица с сортировками — `/reports/employees/`. `recent_activity` — последние 20 событий: TaskHistory (`created`, `assigned`, `status_changed`, `deadline_changed`) по видимым задачам и загрузки документов по видимым документам; формат `old_value`/`new_value` — как в 6.13. Значение `event` — `TaskHistoryEvent` или `document_uploaded`. Обновление в реальном времени — WS `dashboard.invalidate` (§14).

### 11.2 `GET /reports/overview/`
Auth: perm `reports.view`.
```json
// 200
{
  "period": { "date_from": "2026-12-01", "date_to": "2026-12-31" },
  "departments": [ /* DepartmentShort — по каким отделам построено */ ],
  "totals": { "created": 95, "completed": 82, "open_now": 34, "overdue_now": 5, "became_overdue": 9, "avg_completion_hours": 30.2, "on_time_rate": 0.87 },
  "by_status": { "new": 3, "assigned": 6, "in_progress": 18, "on_review": 4, "paused": 2, "done": 82, "rejected": 1, "cancelled": 2 },
  "by_priority": { "low": 10, "medium": 50, "high": 25, "critical": 10 },
  "trend": [ { "date": "2026-12-01", "created": 4, "completed": 3 } ]
}
```
`by_status` и `by_priority` считаются по задачам, созданным в периоде, со статусом на текущий момент. В `trend` по одной точке на каждый день периода (если период больше 92 дней — по неделям, `date` = понедельник недели).

### 11.3 `GET /reports/departments/`
Auth: perm `reports.view`. Без пагинации.
```json
// 200
{ "period": { }, "results": [
  { "department": { /* DepartmentShort */ }, "employees": 12, "created": 30, "completed": 25, "completion_rate": 0.83, "became_overdue": 3, "overdue_now": 1, "active_now": 10, "load_per_employee": 0.83, "avg_completion_hours": 28.4 }
] }
```
`completion_rate` = `completed / created` за период, `null`, если `created = 0`. `load_per_employee` = `active_now / employees`.

### 11.4 `GET /reports/employees/`
Auth: perm `reports.view`. Без пагинации (≤ 100 строк). Дополнительные фильтры: `user` (uuid, через запятую), `search` (ФИО). Сортировка `ordering`: `full_name`, `completed_count`, `completed_weighted`, `on_time_rate`, `avg_quality`, `overdue_now` (по умолчанию `full_name`).
```json
// 200
{ "period": { }, "results": [
  { "user": { /* UserShort */ }, "completed_count": 12, "completed_weighted": 27, "on_review_now": 1, "active_now": 5, "overdue_now": 1, "became_overdue": 2, "avg_completion_hours": 31.5, "on_time_rate": 0.83, "avg_quality": 4.2 }
] }
```

Строки — только активные сотрудники и сотрудники, у которых есть события в периоде (уволенный в середине месяца попадает в отчёт за этот месяц). Завершённая задача засчитывается тому, кто был исполнителем в момент завершения (ARCHITECTURE §10).

### 11.5 *(удалён: `GET /reports/employees/{id}/` — используйте `GET /users/{id}/stats/` (5.10) и `GET /users/{id}/activity/` (5.11))*

### 11.6 `GET /reports/{report}/export/` — экспорт
Auth: perm `reports.export`. `report` ∈ `overview`, `departments`, `employees`. Параметры — как у соответствующего отчёта, плюс обязательный `format` ∈ `xlsx`, `pdf`, `csv`.
Ответ — файл:
| format | Content-Type | Имя |
|---|---|---|
| xlsx | `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` | `report-employees-2026-12-01_2026-12-31.xlsx` |
| pdf | `application/pdf` | `…pdf` |
| csv | `text/csv; charset=utf-8` (с BOM, разделитель `;`) | `…csv` |

Шапка файла: название отчёта, период, отделы, дата формирования (в поясе организации), кто сформировал. Строки и их порядок — те же, что в таблице на экране (те же фильтры, `search` и `ordering`). Целевое время ответа — до 10 с; nginx держит соединение до 60 с. Фронт ставит таймаут запроса 60 с и блокирует повторный клик до ответа. Аудит `report.exported`. Ошибки (JSON): `400` (неизвестный `format` или `report`), `403`.

---

## 12. Аудит

### 12.1 `GET /audit/`
Пагинированный список, сортировка `-created_at` (или `created_at`).
Фильтры: `actor` (uuid), `target_user` (uuid — действия над пользователем и гранты ему), `action` (AuditAction через запятую; префикс с `*` — `document.*`), `object_type` (AuditObjectType), `object_id`, `created_after`, `created_before`, `ip`. Поиск `search` — по `object_repr` и `actor_email`.

**Auth:**
- perm `audit.view` — весь журнал с любыми фильтрами;
- без `audit.view` — только два «среза»: (а) `object_type=document&object_id=<id>` при уровне `manage` на документ (история документа; невидимый документ — `404`); (б) `target_user=<id>` при `users.manage` (с правилом рангов, §5) или `roles.manage` (история прав). Любой другой запрос — `403`.

```json
// 200
{ "count": 1203, "next": "...", "previous": null, "results": [
  { "id": "al1...", "actor": { /* UserShort | null */ }, "actor_email": "director@corp.kg", "action": "document.downloaded", "object_type": "document", "object_id": "d1...", "object_repr": "Договор аренды №5", "target_user": null, "is_masked": false, "changes": { "version": 3 }, "ip": "10.0.0.5", "user_agent": "Mozilla/5.0 ...", "created_at": "2026-12-06T12:00:00Z" }
] }
```
**Маскирование:** записи о конфиденциальных документах (и грантах на них) для пользователя без доступа к документу отдаются с `"object_repr": "Конфиденциальный документ"`, `"changes": {}`, `"is_masked": true` (director видит всё). Так super_admin с `audit.view` видит факт действия, но не название и содержание. Пароли в `changes` не попадают никогда.

Записи неизменяемы: PUT, PATCH и DELETE не существуют (`405`).

---

## 13. Прочее

### 13.1 `GET /search/` — глобальный поиск
Auth: да. Параметры: `q` (не короче 2 символов, иначе `400`), `limit` (на группу, по умолчанию 5, максимум 20). Ищет с учётом видимости.
```json
// 200
{
  "tasks": { "total": 12, "items": [ { "id": "t1...", "number": 42, "title": "Сверка актов", "status": "in_progress", "department": { } } ] },
  "documents": { "total": 3, "items": [ { "id": "d1...", "title": "Акт сверки", "category": { "id": "...", "name": "Акты" } } ] },
  "users": { "total": 1, "items": [ { /* UserShort */ } ] }
}
```
Группа `users` возвращается только при наличии `users.view` (иначе `null`). `total` — сколько всего найдено в группе; ссылка «Показать все» ведёт на `/tasks/all?search=`, `/documents?search=`, `/employees?search=`. Поиск задач работает как `search` в 6.1 (в том числе `T-42` и число — по `number`).

### 13.2 `GET /health/`
Auth: нет. `200` → `{ "status": "ok", "db": "ok", "redis": "ok", "outbox": "ok", "outbox_stuck": 0 }`. Если недоступны БД или Redis — `503` с `"status": "degraded"` и `"db"`/`"redis": "error"`; текст ошибки наружу не отдаётся (только в логах). `outbox` — состояние очереди событий: `"ok"`, `"stuck"` (есть застрявшие или исчерпавшие повторы события, `outbox_stuck` — их число; статус остаётся `200`) или `"error"` (счётчик не получен). Используется в healthcheck, nginx и внешнем uptime-мониторе.

---

## 14. WebSocket

Один канал на вкладку — `/ws/notifications/`. Пути `/ws/tasks/{task_id}/` и `/ws/dashboard/` из ТЗ §7 заменены событиями `task.changed` и `dashboard.invalidate` в этом канале (причины — ARCHITECTURE §9).

### 14.1 Подключение
1. `POST /api/v1/auth/ws-ticket/` → `{ticket, expires_in: 60}`.
2. `new WebSocket("wss://<host>/ws/notifications/?ticket=<ticket>")` (в dev — `ws://localhost:5173/ws/notifications/...` через прокси Vite). Один тикет — одно подключение; на каждое переподключение — новый тикет.
3. Коды закрытия от сервера:

| Код | Причина | Действие фронта |
|---|---|---|
| `4401` | тикет невалиден, истёк или пользователь неактивен | получить новый тикет и переподключиться (если `ws-ticket` ответил 401 — обычный сценарий refresh/logout) |
| `4403` | Origin не разрешён | не переподключаться, ошибка в консоль |
| `4408` | от клиента ничего не приходило 90 с | переподключиться |
| `4409` | сессия отозвана (`session.revoked`) | разлогинить |
| `4411` | права пользователя изменились (после `me.changed`) | перезапросить `/auth/me/`, новый тикет, переподключиться |

4. Клиент шлёт `{"type": "ping"}` каждые 25 с, сервер отвечает `{"type": "pong", "ts": "..."}`. Сервер закрывает соединение (`4408`), только если от клиента ничего не было 90 с (фоновые вкладки браузер троттлит). Других сообщений от клиента сервер не принимает: неизвестный тип игнорируется.
5. Переподключение — экспоненциальная задержка 1 → 30 с с джиттером. **После любого переподключения** фронт полностью инвалидирует `["tasks"]`, `["task"]`, `["notifications"]`, `["dashboard"]`: пропущенные за время обрыва события сервер не реплеит.

### 14.2 Конверт сообщения (сервер → клиент)
```json
{ "type": "notification.created", "ts": "2026-12-06T12:00:00Z", "data": { } }
```

### 14.3 События
| type | data | Кто получает | Действие фронта |
|---|---|---|---|
| `unread_count` | `{ "count": 7 }` | сам пользователь, сразу после подключения | установить счётчик колокольчика |
| `notification.created` | Notification (как в §10) | получатель | тост, `unread_count += 1`, инвалидировать `["notifications"]` |
| `notification.read` | `{ "ids": ["n1..."] }` или `{ "all": true }`, плюс `"unread_count"` | все вкладки пользователя | синхронизация между вкладками |
| `task.changed` | `{ "task_id", "department_id", "change": TaskChange }` | текущие участники задачи **и** пользователи, у которых отдел задачи в `visible_department_ids` | инвалидировать `["tasks"]` (списки, «Мои задачи», Kanban, бейджи); если открыта эта задача — `["task", id]` и по `change`: `comment` → `["task", id, "comments"]`, иначе ещё `["task", id, "history"]`; `deleted` при открытой задаче — показать «Задача удалена» и уйти на список. Инвалидацию дебаунсить (300 мс) |
| `dashboard.invalidate` | `{ "department_ids": ["a1..."] }` | только пользователи, у которых эти отделы в `visible_department_ids` | если открыт dashboard или отчёт и отдел пересекается с фильтром — перезапросить (не чаще раза в 5 с) |
| `me.changed` | `{}` | пользователь, у которого изменились роль, область, отдел или матрица его роли | перезапросить `/auth/me/` (после этого сервер закрывает соединение `4411`) |
| `session.revoked` | `{}` | деактивированный пользователь | разлогинить (после этого сервер закрывает соединение `4409`) |

`TaskChange`: `created`, `updated` (поля, дедлайн), `assigned`, `status_changed`, `deleted`, `comment` (создан или удалён), `attachment` (добавлено или удалено), `members` (соисполнители, наблюдатели), `documents` (привязка).

Права в WS не дублируются: события содержат только id. Данные фронт всегда получает через REST, где работает видимость. Получатели `task.changed` вычисляются в момент отправки, поэтому удалённый наблюдатель событий по задаче больше не получает (если отдел задачи не входит в его видимость).

### 14.4 *(удалён: канал `/ws/tasks/{task_id}/` — события задачи приходят как `task.changed`, 14.3)*

### 14.5 *(удалён: канал `/ws/dashboard/` — см. `dashboard.invalidate`, 14.3)*

---

## 15. Сводка эндпоинтов

Итого **79** REST-эндпоинтов (было 91; удалены 16, добавлены 4 — см. `docs/discussion.md`, раунд 1) и 1 WebSocket-канал.

| # | Метод | Путь | Auth / perm | § |
|---|---|---|---|---|
| 1 | POST | /auth/login/ | нет | 1.1 |
| 2 | POST | /auth/refresh/ | cookie + CSRF | 1.2 |
| 3 | POST | /auth/logout/ | cookie + CSRF | 1.3 |
| 4 | GET | /auth/me/ | да | 1.4 |
| 5 | PATCH | /auth/me/ | да | 1.5 |
| 6 | POST | /auth/change-password/ | да | 1.6 |
| 7 | POST | /auth/ws-ticket/ | да | 1.7 |
| 8 | GET | /organization/ | да | 2.1 |
| 9 | PATCH | /organization/ | org.manage | 2.2 |
| 10 | GET | /organization/holidays/ | да | 2.3 |
| 11 | PUT | /organization/holidays/ | org.manage | 2.4 |
| 12 | GET | /roles/ | users.view | 3.1 |
| 13 | PUT | /roles/{code}/permissions/ | roles.manage | 3.3 |
| 14 | GET | /departments/ | да | 4.1 |
| 15 | POST | /departments/ | departments.manage | 4.2 |
| 16 | GET | /departments/{id}/ | да | 4.3 |
| 17 | PATCH | /departments/{id}/ | departments.manage | 4.4 |
| 18 | GET | /users/ | users.view | 5.1 |
| 19 | GET | /users/lookup/ | да | 5.1a |
| 20 | POST | /users/ | users.manage (+ roles.manage для ролей ≥ head) | 5.2 |
| 21 | GET | /users/{id}/ | users.view / сам | 5.3 |
| 22 | PATCH | /users/{id}/ | users.manage + ранг | 5.4 |
| 23 | POST | /users/{id}/set-active/ | users.manage + ранг | 5.5 |
| 24 | POST | /users/{id}/reset-password/ | users.manage + ранг | 5.7 |
| 25 | PUT | /users/{id}/access/ | roles.manage + ранг | 5.8 |
| 26 | GET | /users/{id}/stats/ | сам / менеджер / users.manage / reports.view | 5.10 |
| 27 | GET | /users/{id}/activity/ | как 26 | 5.11 |
| 28 | POST | /users/{id}/avatar/ | сам / users.manage + ранг | 5.12 |
| 29 | GET | /users/{id}/avatar/ | нет (throttle) | 5.13 |
| 30 | DELETE | /users/{id}/avatar/ | сам / users.manage + ранг | 5.14 |
| 31 | GET | /tasks/ | да (видимость) | 6.1 |
| 32 | GET | /tasks/board/ | да (видимость) | 6.2 |
| 33 | POST | /tasks/ | tasks.create | 6.3 |
| 34 | GET | /tasks/{id}/ | видимость | 6.4 |
| 35 | PATCH | /tasks/{id}/ | can_edit | 6.5 |
| 36 | DELETE | /tasks/{id}/ | менеджер | 6.6 |
| 37 | POST | /tasks/{id}/assign/ | менеджер | 6.7 |
| 38 | POST | /tasks/{id}/transition/ | по state machine | 6.8 |
| 39 | GET | /tasks/{id}/comments/ | видимость | 6.9 |
| 40 | POST | /tasks/{id}/comments/ | can_comment | 6.10 |
| 41 | DELETE | /tasks/{id}/comments/{cid}/ | автор / менеджер | 6.12 |
| 42 | GET | /tasks/{id}/history/ | видимость | 6.13 |
| 43 | POST | /tasks/{id}/attachments/ | can_attach | 6.15 |
| 44 | GET | /tasks/{id}/attachments/{aid}/download/ | видимость | 6.16 |
| 45 | DELETE | /tasks/{id}/attachments/{aid}/ | загрузивший / менеджер | 6.17 |
| 46 | POST | /tasks/{id}/watchers/ | can_manage_watchers / сам | 6.18 |
| 47 | DELETE | /tasks/{id}/watchers/{uid}/ | менеджер / постановщик / сам | 6.19 |
| 48 | POST | /tasks/{id}/documents/ | can_link_documents + edit на документ | 6.20 |
| 49 | DELETE | /tasks/{id}/documents/{did}/ | как 48 | 6.21 |
| 50 | GET | /document-categories/ | да | 7.1 |
| 51 | POST | /document-categories/ | documents.manage_categories | 7.2 |
| 52 | PATCH | /document-categories/{id}/ | documents.manage_categories | 7.3 |
| 53 | GET | /document-categories/{id}/access/ | manage_categories / roles.manage | 7.4 |
| 54 | PUT | /document-categories/{id}/access/ | manage_categories / roles.manage | 7.5 |
| 55 | GET | /documents/ | да (видимость) | 8.1 |
| 56 | POST | /documents/upload/ | documents.upload | 8.2 |
| 57 | GET | /documents/{id}/ | view | 8.3 |
| 58 | PATCH | /documents/{id}/ | edit | 8.4 |
| 59 | DELETE | /documents/{id}/ | manage | 8.5 |
| 60 | POST | /documents/{id}/versions/ | edit | 8.7 |
| 61 | GET | /documents/{id}/download/ | download (`inline=true` — view) | 8.8 |
| 62 | GET | /documents/{id}/access/ | manage | 8.10 |
| 63 | PUT | /documents/{id}/access/ | manage (+ правила confidential) | 8.11 |
| 64 | POST | /documents/{id}/archive/ | manage | 8.12 |
| 65 | GET | /calendar/events/ | да (видимость) | 9.1 |
| 66 | POST | /calendar/events/ | calendar.create_events | 9.2 |
| 67 | GET | /calendar/events/{id}/ | видимость | 9.3 |
| 68 | PATCH | /calendar/events/{id}/ | организатор / менеджер | 9.4 |
| 69 | DELETE | /calendar/events/{id}/ | организатор / менеджер | 9.5 |
| 70 | GET | /notifications/ | да | 10.1 |
| 71 | POST | /notifications/read/ | да | 10.3 |
| 72 | GET | /dashboard/ | да | 11.1 |
| 73 | GET | /reports/overview/ | reports.view | 11.2 |
| 74 | GET | /reports/departments/ | reports.view | 11.3 |
| 75 | GET | /reports/employees/ | reports.view | 11.4 |
| 76 | GET | /reports/{report}/export/ | reports.export | 11.6 |
| 77 | GET | /audit/ | audit.view / срезы (12.1) | 12.1 |
| 78 | GET | /search/ | да | 13.1 |
| 79 | GET | /health/ | нет | 13.2 |

WebSocket: `/ws/notifications/` (§14).

**Удалены в раунде 1 (16):** `GET /permissions/` → 3.1; `DELETE /organization/holidays/{id}/` и `POST /organization/holidays/` → `PUT` 2.4; `POST /users/{id}/deactivate/` и `/activate/` → `set-active` 5.5; `GET /users/{id}/access-history/` → `/audit/?target_user=`; `GET /reports/employees/{id}/` → 5.10; `PATCH /tasks/{id}/comments/{cid}/` → вне MVP; `GET /tasks/{id}/attachments/` → `TaskDetail.attachments`; `GET /documents/{id}/versions/` → `DocumentDetail.versions`; `GET /documents/{id}/preview/` → 8.8 `inline=true`; `POST /documents/{id}/unarchive/` → 8.12; `GET /documents/{id}/history/` → `/audit/?object_type=document&object_id=`; `GET /notifications/unread-count/` → 10.1; `POST /notifications/{id}/read/` и `/read-all/` → 10.3.
**Добавлены (4):** `GET /users/lookup/` (5.1a), `PUT /organization/holidays/` (2.4), `POST /users/{id}/set-active/` (5.5), `POST /notifications/read/` (10.3).

## 16. Рабочее время (фаза 1, WORKFORCE.md §2–§3)

**Ограничение размера списков.** Списки этого раздела не пагинируются и ограничены: смены 3000, отметки 1000, назначения и табель 500, остатки отпусков 500, обмены/сверхурочные/отсутствия 300. При обрезании ответ содержит заголовок `X-Truncated: <лимит>` (у `GET /timesheet/` ещё и `"truncated": true`), фронт показывает предупреждение. Экспорт смен (больше 5000) и табеля не обрезается, а отвечает `400`.

Общие правила (§0) действуют без изменений: UUID, UTC ISO 8601 с `Z`, ошибки `{"error": {code, message, details}}`, невидимое → 404, видимое без права → 403. Даты (`date`) — `ГГГГ-ММ-ДД` в поясе организации, месяц — `ГГГГ-ММ`. Списки этого раздела **не пагинируются** (ограничены периодом и лимитом в ответе). Новые коды ошибок: `409 period_closed` (месяц табеля закрыт), `409 shift_exists`, `409 assignment_overlap`, `409 swap_pending`, `409 duplicate_mark`, `409 shift_cancelled`, `409 invalid_state`.

Новые `PermissionCode`: `companies.manage`, `checkpoints.manage`, `schedules.manage`, `timesheet.view`, `timesheet.manage`, `overtime.approve` (матрица — WORKFORCE §3.4). Новые `NotificationType`: `shift_assigned`, `shift_changed`, `swap_requested`, `swap_peer_accepted`, `swap_decided`, `overtime_requested`, `overtime_decided`, `attendance_missing`. Новые `AuditObjectType`: `company`, `branch`, `checkpoint`, `schedule`, `shift`, `attendance`, `timesheet`, `overtime`, `swap`.

### 16.1 Компании и филиалы
```ts
Company { id; name; legal_name: string; inn: string /* "" или 14 цифр */; is_active; branches_count: number; created_at }
Branch  { id; name; address: string; timezone: string|null; is_active; company: {id, name}; employees_count: number|null; created_at }
BranchShort { id; name }
```
| Метод | Путь | Права | Тело / параметры → ответ |
|---|---|---|---|
| GET | /companies/ | любой | `?is_active` → `Company[]` |
| POST | /companies/ | `companies.manage` | `{name, legal_name?, inn?, is_active?}` → 201 `Company`; ИНН уникален → 400 `inn` |
| PATCH | /companies/{id}/ | `companies.manage` | частично → `Company` |
| GET | /branches/ | любой | `?is_active&company` → `Branch[]` |
| POST | /branches/ | `companies.manage` | `{company_id, name, address?, timezone?}` → 201 `Branch`; неизвестный пояс → 400 `timezone` |
| PATCH | /branches/{id}/ | `companies.manage` | частично → `Branch` |

`UserDetail`/профиль получат `company` и `branch` в фазе 2 (Персонал); в фазе 1 они заполняются через seed и admin.

### 16.2 Точки отметки и QR
```ts
Checkpoint { id; name; branch: BranchShort; latitude: number|null; longitude: number|null; radius_m: number; is_active; created_at }
Kiosk { id; name; last_seen_at: string|null; created_at }
KioskQr { checkpoint: { id; name }; path: string /* "/checkin?c=<id>&t=<token>" */; expires_in: number /*сек*/; server_time }
```
| Метод | Путь | Права | Ответ |
|---|---|---|---|
| GET | /checkpoints/ | `checkpoints.manage` | `?is_active&branch` → `Checkpoint[]` |
| POST | /checkpoints/ | `checkpoints.manage` | `{branch_id, name, latitude?, longitude?, radius_m? (20–5000)}` → 201 |
| PATCH | /checkpoints/{id}/ | `checkpoints.manage` | → `Checkpoint` |
| POST | /checkpoints/{id}/rotate-secret/ | `checkpoints.manage` | → `Checkpoint` (все ранее показанные QR перестают работать) |
| GET | /checkpoints/{id}/kiosks/ | `checkpoints.manage` | действующие экраны точки → `Kiosk[]` |
| POST | /checkpoints/{id}/kiosks/ | `checkpoints.manage` | `{name}` → 201 `Kiosk & { key }`. `key` отдаётся один раз, хранится только хеш. Не больше 10 экранов на точку, иначе 409 |
| DELETE | /checkpoints/{id}/kiosks/{kiosk_id}/ | `checkpoints.manage` | отключить экран → 204 |
| GET | /kiosk/qr/ | заголовок `Authorization: Kiosk <key>` | → `KioskQr`. Единственный способ получить QR: учётные записи сюда не подходят (401 `kiosk_invalid`). Экран запрашивает заново каждые 25 с; токен действует ~60 с. Точка отключена → 400 |

### 16.3 Графики работы
```ts
WorkSchedule { id; name; kind: "weekly"|"cycle"; weekdays: number[] /*ISO 1–7*/; cycle_pattern: boolean[]; start_time: "HH:MM"; end_time: "HH:MM"; overnight: boolean; break_minutes; grace_minutes; is_active; assignments_count: number|null; created_at }
ScheduleAssignment { id; user: UserShort; schedule: {id, name}; branch: BranchShort|null; valid_from: date; valid_to: date|null; cycle_anchor: date }
```
| Метод | Путь | Права | |
|---|---|---|---|
| GET | /schedules/ | любой | `?is_active` |
| POST | /schedules/ | `schedules.manage` | `{name, kind, weekdays? , cycle_pattern?, start_time, end_time, break_minutes? (0–240, def 60), grace_minutes? (0–60, def 5)}`; weekly без дней / cycle пустой или > 28 → 400 |
| GET / PATCH | /schedules/{id}/ | любой / `schedules.manage` | |
| GET | /schedule-assignments/ | любой (видит своё + область `schedules.manage`) | `?user&department&branch&schedule&current=true` |
| POST | /schedule-assignments/ | `schedules.manage` над пользователем | `{user_id, schedule_id, branch_id?, valid_from, valid_to?, cycle_anchor?}` → 201; пересечение периодов → 409 `assignment_overlap` |
| PATCH | /schedule-assignments/{id}/ | `schedules.manage` | `{valid_to}` — завершить. `valid_to < valid_from` → назначение удаляется, ответ 204 |

### 16.4 Смены
```ts
Shift { id; user: UserShort; branch: BranchShort|null; date; start_at; end_at; break_minutes; grace_minutes; status: "planned"|"cancelled"; source: "schedule"|"manual"|"swap"; schedule: {id,name}|null; note; can_edit: boolean }
ShiftBrief { id; date; start_at; end_at; status }
```
| Метод | Путь | Права | |
|---|---|---|---|
| GET | /shifts/ | любой | **обязательно** `start`, `end` (≤ 62 дня); `user` (uuid, csv, `me`), `department`, `branch`, `include_cancelled`. Видны свои, коллег своего отдела (командный график, нужен для обмена) и область `schedules.manage` / `timesheet.view` |
| POST | /shifts/ | `schedules.manage` над пользователем | `{user_id, date, start_at, end_at, branch_id?, break_minutes?, grace_minutes?, note?}`; длительность ≤ 24 ч; плановая смена в этот день уже есть → 409 `shift_exists`. Уведомление `shift_assigned` |
| GET / PATCH | /shifts/{id}/ | видимость / `schedules.manage` | PATCH без `user_id` |
| POST | /shifts/{id}/cancel/ | `schedules.manage` | `{reason?}`; есть открытый обмен → 409 `swap_pending` |
| POST | /shifts/generate/ | `schedules.manage` | `{start, end (≤ 62 дня), user_ids?, department_id?}` → `{created, skipped}`. Существующие смены (в т.ч. отменённые) не трогает; weekly-графики пропускают праздники |

### 16.5 Отметки
```ts
AttendanceMark { id; kind: "in"|"out"; at; method: "qr"|"telegram"|"manual"; checkpoint: {id,name}|null; created_by: UserShort|null; note }
TodayStatus { date /*рабочие сутки*/; shift: Shift|null; marks: AttendanceMark[]; next_kind: "in"|"out"; day: TimesheetDayCell|null }
```
| Метод | Путь | Права | |
|---|---|---|---|
| POST | /attendance/scan/ | любой; throttle 10/мин | `{checkpoint_id, token}` → 201 `{mark, today: TodayStatus}`. Тип отметки определяет сервер. Устаревший токен → 400 `details.token`; повтор < 60 с → 409 `duplicate_mark`; закрытый месяц → 409 `period_closed` |
| GET | /attendance/today/ | любой | → `TodayStatus` (для «Мой график» и страницы `/checkin`) |
| POST | /attendance/manual/ | `timesheet.manage` над пользователем, **не над собой** | `{user_id, kind, at, note}` → 201; будущее время → 400 |
| GET | /attendance/marks/ | своё + область `timesheet.view` | `start`, `end` (≤ 31 день), `user`, `department`, `branch` → `(AttendanceMark & {user})[]` |

Отметки неизменяемы. Ошибочную отметку исправляют корректировкой дня (§16.6).

### 16.6 Табель
```ts
DayStatus = "scheduled"|"present"|"late"|"absent"|"day_off"|"holiday"|"incomplete"|"sick"|"vacation"|"excused"|"unpaid"|"trip"
TimesheetDayCell { date; status: DayStatus; planned_minutes; worked_minutes; late_minutes; early_leave_minutes; overtime_minutes /*одобренные*/; actual_overtime_minutes /*подсказка*/; first_in|null; last_out|null; is_adjusted; adjust_reason }
Timesheet { month: "YYYY-MM"; dates: date[]; holidays: date[]; period: {status: "open"|"closed"; closed_at|null; closed_by: UserShort|null}; can_close: boolean;
            rows: { user: UserShort; days: Record<date, TimesheetDayCell> /*нет ключа = пустой день*/; can_adjust: boolean;
                    totals: {planned_minutes, worked_minutes, late_minutes, overtime_minutes, days_present, days_late, days_absent} }[] }
TimesheetDayDetail { user; date; day: TimesheetDayCell|null; adjusted_by|null; adjusted_at|null; shift: Shift|null; marks: AttendanceMark[]; overtime: OvertimeRequest[]; period_closed; can_adjust }
```
| Метод | Путь | Права | |
|---|---|---|---|
| GET | /timesheet/ | своё + область `timesheet.view`/`timesheet.manage` | `?month&department&branch&user` → `Timesheet` (до 500 строк) |
| GET | /timesheet/{user_id}/{date}/ | видимость | → `TimesheetDayDetail` |
| PATCH | /timesheet/{user_id}/{date}/ | `timesheet.manage`, не над собой | `{status?, worked_minutes?, late_minutes?, early_leave_minutes?, reason}` (reason обязателен) или `{reset: true}` (вернуть авторасчёт) → `{date, day}` |
| POST | /timesheet/recompute/ | `timesheet.manage` | `{month, user_ids?}` → `{recomputed_days}` |
| GET | /timesheet/periods/ | любой | `?year` → `{month, status, closed_at, closed_by}[]` |
| POST | /timesheet/periods/{YYYY-MM}/close/ · /reopen/ | `timesheet.manage` **и** орг-роль (director) | Закрытие делает финальный пересчёт. В закрытом месяце все мутации смен, отметок, корректировок, сверхурочных и обменов → 409 `period_closed` |

### 16.7 Сверхурочные
```ts
OvertimeRequest { id; user: UserShort; date; minutes; reason; status: "pending"|"approved"|"rejected"|"cancelled"; decided_by|null; decided_at|null; decision_comment; created_at; can_decide; can_cancel }
```
| Метод | Путь | Права | |
|---|---|---|---|
| GET | /overtime/ | `scope=mine` (по умолчанию) — любой; `scope=approvals` — `overtime.approve` | `&status&user&department` |
| POST | /overtime/ | любой (для себя) | `{date, minutes (15–720), reason}` → 201; уведомляет руководителя |
| POST | /overtime/{id}/decide/ | `overtime.approve` над автором, не свою | `{approve, comment?}`; уже решено → 409 `invalid_state`. Одобренные минуты попадают в `overtime_minutes` дня |
| POST | /overtime/{id}/cancel/ | автор, пока `pending` | |

### 16.8 Обмен сменами
```ts
ShiftSwap { id; requester: UserShort; requester_shift: ShiftBrief; target_user: UserShort; target_shift: ShiftBrief|null /* null = отдать смену */;
            status: "pending_peer"|"pending_manager"|"approved"|"rejected"|"cancelled"; comment; manager: UserShort|null; decision_comment; created_at; can_respond; can_decide; can_cancel }
```
| Метод | Путь | Права | |
|---|---|---|---|
| GET | /shift-swaps/ | `scope=mine` — свои (как автор или адресат); `scope=approvals` — `overtime.approve` | `&status` |
| POST | /shift-swaps/ | любой | `{requester_shift_id, target_user_id, target_shift_id?, comment?}`; только будущие плановые смены своих владельцев → иначе 400; по смене уже есть открытая заявка → 409 `swap_pending` |
| POST | /shift-swaps/{id}/respond/ | адресат, статус `pending_peer` | `{accept}` → `pending_manager` или `rejected` |
| POST | /shift-swaps/{id}/decide/ | `overtime.approve` над **обоими** участниками, не участник | `{approve, comment?}`. При одобрении смены меняют владельцев атомарно, `source=swap`, табель пересчитывается |
| POST | /shift-swaps/{id}/cancel/ | автор, пока заявка открыта | |

### 16.9 Импорт и экспорт Excel
Бинарные ответы — `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`, `Content-Disposition: attachment`, `Cache-Control: private, no-store`; ошибки — JSON (§0.2).

| Метод | Путь | Права | |
|---|---|---|---|
| GET | /shifts/export/ | любой (видимость как у `GET /shifts/`) | `start, end` (обязательны, ≤ 62 дня), `department, branch, user`. Лист «Смены» (строка на смену: Email, Сотрудник, Отдел, Дата, Начало, Конец, Перерыв, Филиал, Примечание, Источник) — формат совместим с импортом; лист «Сетка» (сотрудники × дни). Аудит `shift.exported` |
| GET | /shifts/import/template/ | `schedules.manage` | Шаблон: лист «Смены» с заголовками и примером, лист «Как заполнять» |
| POST | /shifts/import/ | `schedules.manage` | multipart `file` (.xlsx, ≤ 5 МБ, ≤ 3000 строк), `dry_run` (по умолчанию `true`). → `ShiftImportResult` |
| GET | /timesheet/export/ | как `GET /timesheet/` | `month, department, branch`. Сетка сотрудники × дни (код статуса + часы), итоги, легенда. Аудит `timesheet.exported` |

```ts
ShiftImportResult { dry_run: boolean; applied: boolean; total; created; updated; unchanged;
                    errors: { row: number /* номер строки в Excel */; field: ""|"email"|"date"|"start"|"end"|"break"|"branch"|"note"; message: string }[] /* ≤ 200 */ }
```
- Колонки ищутся по заголовку (без учёта регистра): обязательные `Email, Дата, Начало, Конец`; `Перерыв` (мин, пусто = 0), `Филиал` (название; пусто = филиал сотрудника), `Примечание`. «Сотрудник» и «Отдел» игнорируются.
- Дата — ячейка-дата, `ДД.ММ.ГГГГ` или `ГГГГ-ММ-ДД`; время — `ЧЧ:ММ` или ячейка-время; конец ≤ начала — ночная смена. Время в поясе филиала, иначе организации.
- Есть плановая смена на (сотрудник, дата) — она изменяется (`updated`), иначе создаётся (`created`); совпадает полностью — `unchanged`.
- **Всё или ничего:** строки проходят через `services.create_shift/update_shift` (права на сотрудника, закрытый период, длина смены); при любой ошибке транзакция откатывается и `applied=false`. `dry_run=true` проходит тот же путь и всегда откатывается. Ошибки файла (нет файла, не .xlsx, битый, нет обязательных колонок, пустой, > лимитов) — 400 `validation_error` с `details.file`.
- При применении — одно уведомление `shift_assigned` на сотрудника («Ваш график обновлён», `payload.date`), а не на каждую смену; аудит `shift.imported` + `shift.created/updated` по строкам.

Новые AuditAction: `shift.imported`, `shift.exported`, `timesheet.exported`.

### 16.10 Заявки на отсутствие и остатки отпуска
```ts
AbsenceKind = "vacation" /*отпуск, списывает остаток*/|"sick"|"day_off" /*отгул*/|"unpaid" /*без содержания*/|"trip" /*командировка*/
AbsenceRequest { id; user: UserShort; kind: AbsenceKind; start_date; end_date; days; comment; status: "pending"|"approved"|"rejected"|"cancelled";
                 created_by: UserShort|null /*оформил руководитель*/; decided_by|null; decided_at|null; decision_comment; created_at; can_decide; can_cancel }
VacationBalance { year; entitled_days; is_default /*нет записи - 28 дней*/; used_days /*одобрено*/; pending_days; remaining_days /*entitled - used*/ }
```
| Метод | Путь | Права | |
|---|---|---|---|
| GET | /absences/ | `scope=mine` (по умолчанию) — любой; `scope=approvals` — `absences.approve` (сотрудники области, без себя) | `&status&kind&from&to` (пересечение с периодом) `&user&department&branch`, до 300 |
| POST | /absences/ | любой — за себя (`pending`, уведомление `absence_requested` руководителю); с `user_id` — `absences.approve` над сотрудником (сразу `approved`, аудит `absence.created`) | `{kind, start_date, end_date, comment?, user_id?}` → 201 |
| POST | /absences/{id}/decide/ | `absences.approve` над автором, не свою | `{approve, comment?}`; при отказе `comment` обязателен. Уже решено → 409 `invalid_state`. При одобрении проверки повторяются |
| POST | /absences/{id}/cancel/ | автор — `pending` или `approved` до даты начала; руководитель — `approved` (`comment` обязателен) | `{comment?}`; закрытая заявка → 409 `invalid_state` |
| GET | /absences/balance/ | своё; чужое — `absences.approve` | `?year&user` → `VacationBalance` |
| GET | /absences/balances/ | `absences.approve` | `?year&department&branch` → `(VacationBalance & {user})[]` по активным сотрудникам области |
| PUT | /absences/balances/{user_id}/{year}/ | `absences.approve` над сотрудником, не над собой | `{entitled_days: 0–366}` → `VacationBalance`; аудит `absence.balance_updated` |

- `days`: календарные дни периода; для `vacation` праздники (`/organization/holidays/`) не считаются. Отпуск относится к году даты начала.
- Проверки: `end_date ≥ start_date`, не больше 120 дней, начало не дальше года вперёд, месяцы периода открыты (иначе 409 `period_closed`), нет пересечения с другой открытой заявкой (409 `absence_overlap`), для отпуска `days ≤ remaining - pending` (иначе 400 `details.end_date`).
- Одобренная заявка задаёт статус дней табеля: vacation→`vacation`, sick→`sick`, day_off→`excused`, unpaid→`unpaid`, trip→`trip` (праздник внутри отпуска остаётся `holiday`). Ручные корректировки не перезаписываются. Отмена одобренной заявки пересчитывает дни.
- В дни одобренного отсутствия генерация смен по графику пропускает сотрудника, напоминание `attendance_missing` не отправляется.
- Уведомления: `absence_requested` (руководителям), `absence_decided`, `absence_cancelled` (`payload.absence_id`, `status`, `approver: true` — для руководителя). Разрешение `absences.approve` по умолчанию: director, deputy_director, department_head.

Новые AuditAction: `absence.created`, `absence.decided`, `absence.cancelled`, `absence.balance_updated`; AuditObjectType `absence`.

Итого раздел 16 добавляет **54** REST-эндпоинта (всего 133).

---

## 17. Согласования (CORE-04, движок `apps/workflow`)

Единый список «Мои согласования» поверх всех процессов. Идентификатор в путях — `step_id` (шаг экземпляра). Описания процессов лежат в репозитории (`backend/apps/workflow/specs/*.json`) и версионируются; API для их правки нет. Запуск и отзыв процесса — вызовы сервисов домена, а не эндпоинты.

```ts
ApprovalItem { id /*step_id*/; instance_id; code; title; object_type; object_id; department_id|null; step_key;
               step_status: "waiting"|"pending"|"approved"|"rejected"|"returned"|"skipped";
               instance_status: "running"|"approved"|"rejected"|"returned"|"cancelled"|"failed";
               initiator: UserShort; due_at|null; is_overdue; created_at; my_decision: "approved"|"rejected"|"returned"|null; my_decided_at|null }
ApprovalCard = ApprovalItem & { context: object; failure_reason|null; finished_at|null; permissions: { can_decide };
               steps: { id; key; status; mode: "any"|"all"; due_at|null; escalated_at|null; decided_at|null;
                        assignees: { user: UserShort; decision|null; comment|null; decided_at|null; is_escalation }[] }[];
               history: { id; event; step_id|null; actor: UserShort|null; data: object; created_at }[] }
```
| Метод | Путь | Права | |
|---|---|---|---|
| GET | /approvals/ | `management.approvals.view` | `?tab=pending` (по умолчанию: ждут моего решения, по сроку) \| `decided` (мои решения, новые первыми); пагинация → `ApprovalItem[]` |
| GET | /approvals/{step_id}/ | `management.approvals.view`; видят инициатор, согласующие и руководители области (`has_perm_in` + область видимости); остальным 404 | → `ApprovalCard` |
| POST | /approvals/{step_id}/decide/ | `management.approvals.approve` в области экземпляра; `Idempotency-Key` необязателен | `{decision: "approve"\|"reject"\|"return", comment?}`; для `reject`/`return` комментарий обязателен → `ApprovalCard` |

Ошибки `decide`: чужое/невидимое — 404; инициатор (`Нельзя согласовывать своё.`), не назначенный на шаг или без права в области — 403; повторное решение или закрытый шаг — 409 `invalid_state`; валидация — 400 (`details.comment`, `details.decision`). Тот же `Idempotency-Key` с тем же телом воспроизводит ответ (`Idempotent-Replayed: true`).

Правила: инициатор исключается из согласующих; `department_manager` при пустом уровне переходит к следующему (head → head-ы отдела → замы → директора); нет ни одного согласующего — экземпляр `failed`, уведомление директорам и администраторам. Режим шага `any` (хватает одного) или `all`. Срок шага — `due_hours` от активации: напоминание за 25% срока, после срока `approval_overdue` и однократная эскалация (`escalate_to` добавляет согласующих с `is_escalation`, решение любого из них закрывает шаг). `return` завершает экземпляр статусом `returned`: домен отправляет объект заново.

Права: `management.approvals.view` (все штатные роли, кроме observer), `management.approvals.approve` (director, deputy_director, department_head), `management.approvals.update` (super_admin, director: отзыв чужих экземпляров). Уведомления: `approval_requested`, `approval_decided`, `approval_overdue`, `approval_escalated` (`payload`: `instance_id`, `step_id`, `code`, `object_type`, `object_id`, `status`). Новые AuditAction: `workflow.started`, `workflow.decided`, `workflow.finished`, `workflow.cancelled`, `workflow.escalated`, `workflow.failed`; AuditObjectType `workflow`. События outbox: `workflow.instance.{approved,rejected,returned,cancelled,failed}`.

Итого раздел 17 добавляет **3** REST-эндпоинта.

---

## 18. Финансы (FIN-04..07, EDU-17; `apps/finance`)

Деньги — только строки с двумя знаками (`"1500.50"`), валюта KGS (`currency`). Лишние знаки, `0`, отрицательные суммы, `NaN` → 400 (`details.<поле>`). Область — по филиалу записи (`branch_id`); запись без филиала (уровень компании) видна только тем, у кого право действует на всю организацию. Невидимое → 404, видимое без права на действие → 403. Роли `accountant` (бухгалтер) и `chief_accountant` (главный бухгалтер) добавлены в каталог; область «вся организация/компания» выдаётся назначением роли (`RoleAssignment`), без него действует только филиал профиля.

```ts
FinAccount { id; company_id; branch_id|null; kind: "bank"|"cash"|"wallet"; name; currency: "KGS"; number|null; opening_balance; balance /*вычисляется*/; is_active; created_at }
FinCategory { id; code; title; direction: "income"|"expense"; parent_id|null; is_active }
Transaction { id; company_id; branch_id|null; account_id; direction: "in"|"out"; amount; currency; occurred_on; category_id|null; payment_id|null;
              status: "draft"|"posted"|"reversed"; reversal_of_id|null; transfer_group|null; description; posted_at|null; created_at }
Invoice { id; number|null /*после выставления*/; company_id; branch_id|null; direction: "outgoing"|"incoming"; person_id|null; person_name|null; party_name|null; student_id|null;
          issued_on|null; due_on; total; paid_total; balance_due; status: "draft"|"issued"|"partially_paid"|"paid"|"overdue"|"void"; created_at;
          /*в карточке*/ void_reason|null; lines: { id; title; quantity; unit_price; discount; amount; category_id|null; enrollment_id|null }[] }
Payment { id; number; company_id; branch_id|null; account_id; payer_id|null; payer_name|null; direction: "incoming"|"outgoing"; method: "cash"|"card"|"bank"|"qr"|"other";
          amount; allocated; unallocated; paid_at; external_ref|null; status: "pending"|"posted"|"cancelled"|"reversed"; posted_at|null; created_at;
          /*в карточке*/ comment|null; allocations: { invoice_id; amount; reversed_at|null }[] }
```
| Метод | Путь | Права | |
|---|---|---|---|
| GET/POST | /fin-accounts/ | `finance.accounts.view` / `.create` | `?company&branch&kind&is_active`; POST `{company_id, branch_id?, kind, name, number?, opening_balance?}` |
| GET/PATCH/DELETE | /fin-accounts/{id}/ | `.view` / `.update` / `.archive` | PATCH `{name?, number?, is_active?, opening_balance?}` (остаток на начало — пока нет операций); DELETE — 409 `account_has_operations`, если есть операции или платежи |
| GET/POST | /fin-categories/ | `finance.transactions.view` / `.create` | `?direction`; право в любой области |
| GET/PATCH/DELETE | /fin-categories/{id}/ | `.view` / `.update` / `.approve` | DELETE — 409 `category_in_use` |
| GET/POST | /transactions/ | `finance.transactions.view` / `.create` | `?account&status&direction&category&date_from&date_to&ordering`; POST — черновик `{account_id, direction, amount, occurred_on, category_id?, description?}` |
| GET/PATCH | /transactions/{id}/ | `.view` / `.update` | PATCH только черновика, иначе 409 `immutable_record` |
| POST | /transactions/{id}/post/ | `finance.transactions.approve` | повтор → 409 `invalid_state` |
| POST | /transactions/{id}/reverse/ | `finance.transactions.approve` | `{reason}` → `201` Transaction-сторно (обратное направление, `status=posted`), исходная → `reversed`; повтор → 409 `already_reversed`; операцию, созданную платежом, сторнируют через платёж (409 `payment_linked`); сторно перевода сторнирует обе ноги |
| POST | /transactions/transfer/ | `finance.transactions.approve` в обоих филиалах | `{from_account_id, to_account_id, amount, occurred_on, description?}` → `201` две проведённые проводки с общим `transfer_group` |
| GET/POST | /invoices/ | `finance.invoices.view` / `.create` | `?status&student&company&branch&due_from&due_to&search&ordering` (`search` — номер, контрагент, фамилия и имя лица); POST `{company_id, branch_id?, direction?, person_id? \| party_name? \| student_id?, due_on, lines: [{title, quantity?, unit_price, discount?, category_id?}]}` → черновик; `Idempotency-Key` необязателен |
| GET/PATCH/DELETE | /invoices/{id}/ | `.view` / `.update` / `.archive` | PATCH и DELETE — только черновик (иначе 409 `immutable_record` / `invalid_state`) |
| POST | /invoices/{id}/issue/ | `finance.invoices.update` | присваивает `INV-<год>-<000001>` (уникально по компании и году), срок не в прошлом |
| POST | /invoices/{id}/void/ | `finance.invoices.approve` | `{reason}`; есть платежи → 409 `invoice_has_payments` |
| GET | /invoices/{id}/pdf/ | `finance.invoices.view` | `application/pdf`; черновик → 404 |
| GET/POST | /payments/ | `finance.payments.view` / `.create` | `?status&account&payer&direction&date_from&date_to`; POST `{account_id, direction, method, amount, paid_at?, payer_id? \| payer_name, external_ref?, comment?}`; **`Idempotency-Key` обязателен**; повтор `(account, external_ref)` → 409 `duplicate_payment` |
| GET/PATCH | /payments/{id}/ | `.view` / `.update` | PATCH только `pending`, иначе 409 `immutable_record` |
| POST | /payments/{id}/post/ | `finance.payments.approve` | `{category_id?, allocations?: [{invoice_id, amount}]}`; создаёт одну проведённую проводку; повтор → 409 `invalid_state` |
| POST | /payments/{id}/cancel/ | `finance.payments.update` | только `pending` |
| POST | /payments/{id}/allocate/ | `finance.payments.update` | `{allocations: [{invoice_id, amount}]}` для проведённого платежа; сумма не больше остатка платежа и остатка счёта, иначе 409 `over_allocation` (всё или ничего); счёт той же компании и противоположного направления |
| POST | /payments/{id}/reverse/ | `finance.payments.approve` | `{reason}`; сторнирует проводку, снимает распределения, пересчитывает счета; повтор → 409 `already_reversed` |
| POST | /enrollments/{id}/charge-schedule/ | `education.student_payments.create` в филиале студента | `{installments: 1–12, first_due_on}` → `201` выставленные счета (цена зачисления делится поровну, остаток в последнем, сроки ежемесячно); повтор → 409 `schedule_exists` |
| GET | /students/{id}/balance/ | `education.student_payments.view` в филиале студента | `{student_id, currency, charged, paid, debt, overdue_debt, invoices[]}`; `debt = charged − paid`, `paid` — сумма действующих распределений |

Ошибки: 409 `immutable_record`, `already_reversed`, `invalid_state`, `duplicate_payment`, `over_allocation`, `invoice_has_payments`, `invoice_not_open`, `account_has_operations`, `account_inactive`, `schedule_exists`, `payment_linked`, `category_in_use`; `period_closed` не используется (закрытие периода — FIN-16). Проведённые операции и платежи неизменяемы на уровне БД (триггер разрешает только переход `posted → reversed`). Просроченные счета отмечает beat-задача `finance.mark_overdue` (ежедневно). События outbox: `finance.transaction.posted`, `finance.payment.posted`, `finance.payment.reversed`, `finance.invoice.issued`. Новые права: `finance.accounts.{view,create,update,archive}`, `finance.transactions.{view,create,update,approve}`, `finance.invoices.{view,create,update,archive,approve}`, `finance.payments.{view,create,update,approve}`, `education.student_payments.{view,create}`; AuditObjectType `finance`, действия `finance.*`.

Итого раздел 18 добавляет **35** REST-эндпоинтов (по методам).
## 19. Продажи и контрагенты

Контрагенты (`legal`) — единый справочник для всей организации: область задаёт право, не филиал. Продажи (`crm`) видны по филиалам (OQ-02): роль видит записи только тех филиалов, где у неё есть право; чужая запись — `404`, видимая без права на действие — `403`. Воронка без `branch_id` общая для организации (видна всем с правом просмотра, менять её может только роль с правом на всю организацию). Деньги — `Decimal` строкой, валюта `KGS`. Роль `sales_manager` (ранг 25) добавлена в каталог. Частичная реализация: публичная форма `POST /public/leads/`, уведомления `lead_assigned`, `deal_won`, `deal_stale`, экспорт и аналитика не реализованы.

### 19.1 Контрагенты

**Counterparty**: `{ id, kind (company|person), person_id, name, legal_name, inn, address, bank_details, is_supplier, is_customer, is_active, created_at }`. `inn` — 10–14 цифр, уникален среди неархивных (`null` и пустая строка не конфликтуют).

| Метод | URL | Право | Назначение |
|---|---|---|---|
| GET | `/counterparties/` | `legal.counterparties.view` | список; `search` (название, юр. название, начало ИНН), `inn`, `kind`, `is_supplier`, `is_customer`, `is_active`, `ordering` (`name`, `created_at`) |
| POST | `/counterparties/` | `.create` | `{kind, name?, inn?, ...}`; для `person` — `person_id` или `person: {...}` (+ `force`), имя по умолчанию — ФИО; `409 inn_exists` (`details.counterparty_id`), `409 counterparty_exists`, `409 possible_duplicate` |
| GET/PATCH | `/counterparties/{id}/` | `.view` / `.update` | карточка / изменение (`kind` и `person_id` не меняются) |
| DELETE | `/counterparties/{id}/` | `.archive` | в архив, ИНН освобождается; `409`, если есть связанные записи (клиент и т.п.) |
| POST | `/counterparties/{id}/merge/` | `.archive` | `{target_id}`: ссылки переносятся на целевого, пустые реквизиты и флаги дополняются, источник архивируется (`merged_into`); `409 kind_mismatch`, `409`, если у обоих есть запись одного типа (например клиент) |

Модули регистрируют свои ссылки на контрагента в `apps.legal.references.register_counterparty_reference` — слияние и архив учитывают их все. Один неархивный контрагент-физлицо на `Person` (`409 counterparty_exists`, в том числе при гонке). Слияние физлиц: сначала объединяются лица в справочнике, иначе `409 persons_differ`; значения источника, которые не вошли в целевую запись (название, юр. название, адрес, ИНН; банковские реквизиты — маскированно), пишутся в аудит `counterparty.merged` (`changes.lost`); если у источника есть записи (клиенты), невидимые пользователю, слияние — `403` без перечисления. Архивный клиент тоже блокирует архив контрагента. Аудит: `counterparty.created|updated|archived|merged`. Права по умолчанию: `director` — все; `sales_manager` — просмотр, создание, изменение; `deputy_director`, `operator` — просмотр.

### 19.2 Воронки

**Pipeline**: `{ id, title, kind (education|b2b), is_active, branch_id, stages: [{id, title, order, probability, is_won, is_lost}] }`; в карточке дополнительно `stages[].deals` и `stats: {deals, open, won, lost, win_rate}` (`win_rate` = won / (won + lost) или `null`).

| Метод | URL | Право | Назначение |
|---|---|---|---|
| GET | `/pipelines/` | `crm.sales_pipeline.view` | список; `kind`, `is_active`, `branch` |
| POST | `/pipelines/` | `.create` | `{title, kind?, branch_id?, stages: [{title, probability?, is_won?, is_lost?}]}` |
| GET/PATCH/DELETE | `/pipelines/{id}/` | view / `.update` / `.archive` | `PATCH`: `title`, `is_active`, `stages` (полный список; этапы с `id` обновляются, без `id` создаются, отсутствующие рабочие — удаляются) |

Этапы: ровно один `is_won` (вероятность 100) и один `is_lost` (0), хотя бы один рабочий; порядок — рабочие в заданном порядке, затем выигрыш и проигрыш. Тип этапа менять и финальные этапы удалять нельзя (`400`). `409 stage_in_use` — на этапе есть сделки; `409 pipeline_in_use` — в воронке есть сделки. Аудит: `pipeline.*`.

### 19.3 Лиды

**Lead**: `{ id, person_id, raw_name, raw_phone, raw_email, source, interest, owner: {id, full_name}, status, disqualify_reason, converted_deal_id, branch: {id, name}, created_at }`. Статусы: `new→contacted|qualified|disqualified`, `contacted→qualified|disqualified`, `qualified→disqualified`; `converted` ставится только конверсией, `converted` и `disqualified` закрыты (`409 lead_closed`).

| Метод | URL | Право | Назначение |
|---|---|---|---|
| GET | `/leads/` | `crm.leads.view` | список; `status`, `branch`, `owner`, `source`, `search` (имя, email, интерес; строка из цифр — телефон в любом написании), `ordering` (`created_at`, `name`) |
| POST | `/leads/` | `.create` | `{branch_id, source, raw_name?, raw_phone?, raw_email?, interest?, owner_id?, person_id?, force?}`; нужен хотя бы один контакт или имя; владелец по умолчанию — автор; `409 possible_duplicate` (`details.lead_ids`, `details.person_ids`) при том же телефоне у открытого лида |
| GET/PATCH/DELETE | `/leads/{id}/` | view / `.update` / `.archive` | `PATCH`: поля лида, `owner_id` (назначение), `status` (`disqualify_reason` обязателен при `disqualified`); `409 invalid_transition` (`details.allowed`) |
| POST | `/leads/{id}/convert/` | `crm.leads.update` + `crm.customers.create` + `crm.deals.create` | `{pipeline_id?, person_id?, counterparty_id?, course_id?, title?, amount?, force?}` → `{lead, deal, customer_id}`; одной транзакцией: Person (из `raw_name` «Фамилия Имя …», с поиском дублей: `409 possible_duplicate` → повторить с `person_id` или `force`), Counterparty (`person`), Customer, Deal на первом рабочем этапе; воронка по умолчанию — первая активная воронка филиала, иначе общая (`409 no_pipeline`); `409 already_converted`, `409 customer_other_branch` |

Аудит: `lead.created|updated|status_changed|converted|archived`.

### 19.4 Клиенты и контакты

**Customer**: `{ id, counterparty: {id, name, inn, kind}, owner, segment, since, status (prospect|active|inactive), branch, open_deals, created_at }`; в карточке добавляются реквизиты контрагента (`legal_name`, `address`, `bank_details`), `contacts`, `deals`. Отклонение от схемы БД: у клиента добавлено `branch_id` (область «свой филиал»).

| Метод | URL | Право | Назначение |
|---|---|---|---|
| GET | `/customers/` | `crm.customers.view` | список; `status`, `segment`, `branch`, `owner`, `search` (название, юр. название, начало ИНН), `ordering` (`name`, `created_at`) |
| POST | `/customers/` | `.create` | `{counterparty_id, branch_id, owner_id?, segment?, since?, status?}`; один клиент на контрагента: `409 customer_exists` |
| GET/PATCH/DELETE | `/customers/{id}/` | view / `.update` / `.archive` | статусы `prospect→active`, `active↔inactive` (`409 invalid_transition`); архив — `409 customer_in_use`, если есть открытые сделки |
| GET | `/customer-contacts/` | `crm.contacts.view` | список; `customer` |
| POST | `/customer-contacts/` | `.create` | `{customer_id, person_id \| person: {...}, role?, is_primary?, force?}`; контакт — это Person (`409 possible_duplicate`, `409 contact_exists`); первый контакт — основной; область по праву на контакты |
| GET/PATCH/DELETE | `/customer-contacts/{id}/` | view / `.update` / `.archive` | `PATCH`: `role`, `is_primary` (основной — один на клиента) |

Финансовые суммы в карточке клиента не отдаются (модуль финансов не подключён). Аудит: `customer.*`, `customer_contact.*`.

### 19.5 Сделки

**Deal**: `{ id, number (D-000001), title, pipeline: {id, title}, stage: {id, title, probability, is_won, is_lost}, customer: {id, name}, amount, currency, owner, expected_close, closed_at, lost_reason, course_id, student_person_id, student_id, branch_id, version, created_at }`.

| Метод | URL | Право | Назначение |
|---|---|---|---|
| GET | `/deals/` | `crm.deals.view` | список (+ `total_amount` по фильтру); `pipeline`, `stage`, `customer`, `owner`, `branch`, `state` (`open\|won\|lost`), `search` (название, номер, клиент), `ordering` (`created_at`, `amount`, `expected_close`) |
| POST | `/deals/` | `.create` | `{customer_id, title, pipeline_id?, amount?, currency?, owner_id?, expected_close?, course_id?, student_person_id?}`; филиал — клиента; сделка встаёт на первый рабочий этап; при `amount` 0 и курсе берётся цена курса |
| GET/PATCH/DELETE | `/deals/{id}/` | view / `.update` / `.archive` | `PATCH` требует `version`; закрытую сделку менять нельзя (`409 deal_closed`); выигранную архивировать нельзя |
| POST | `/deals/{id}/move/` | `.update` | `{stage_id, version}`; `409 version_conflict` (`details.version` — актуальная); в финальные этапы — `409 final_stage` |
| POST | `/deals/{id}/win/` | `.update` | `{version?, group_id?}`; идемпотентно (повтор возвращает ту же сделку без побочных эффектов) |
| POST | `/deals/{id}/lose/` | `.update` | `{reason, version?}` |

Выигрыш: если у сделки есть `course_id` и `student_person_id`, студент создаётся только вызовом `apps.education.services.create_student` (уже существующий студент этого лица подхватывается), а с `group_id` (группа того же курса) — ещё и зачисление `education.services.enroll` по цене курса (сумма сделки на цену зачисления не влияет, скидки — только через EDU-18); для `group_id` нужно право `education.enrollments.create` в филиале группы, иначе `403` до любых операций. Ошибки обучения (`group_full` и т.д.) откатывают всю операцию. Студент в архиве — `409 student_archived`; студент другого филиала — нейтральный `409 student_unavailable` (без идентификатора и названия филиала); параллельное создание — `409 student_exists`. Клиент становится `active`. Менеджеру по продажам для этого выданы `platform.identity.view|create`, `education.students.create`, `education.courses.view`, `education.enrollments.create` (без права отчислять). Аудит: `deal.created|updated|moved|won|lost|archived`.

---

## 20. Возвраты и скидки (EDU-19, EDU-18; `apps/finance`)

Область — филиал зачисления; невидимое → 404, видимое без права → 403. Согласование идёт через движок (§17, процессы `refund_approval`, `discount_approval`); решение принимают в `POST /approvals/{step_id}/decide/`. Согласующие: главный бухгалтер, при сумме/проценте от порога ещё директор. **Согласует не тот, кто оформил заявление или принял платёж** (иначе 403, решение откатывается). Запись `Idempotency-Key` обязательна в создании и выплате.

```ts
Refund { id; enrollment_id; payment_id; company_id; branch_id; reason; calculated_amount; amount; currency: "KGS";
         status: "requested"|"approval"|"approved"|"paid"|"rejected"; payout_payment_id|null; decided_at|null; paid_at|null; created_at }
Discount { id; enrollment_id; branch_id; kind: "percent"|"amount"; value; amount; percent; reason; valid_from|null; valid_to|null;
           status: "requested"|"approved"|"rejected"|"cancelled"; auto_approved; applied_amount; decided_at|null; created_at }
```
| Метод | Путь | Права | |
|---|---|---|---|
| GET/POST | /refunds/ | `education.refunds.view` / `.create` | `?status&enrollment&payment&branch`; POST `{enrollment_id, payment_id, reason, amount?}` → `201` со статусом `requested` и расчётом; сумма: `amount` или расчётная |
| GET | /refunds/{id}/ | `.view` | |
| POST | /refunds/{id}/submit/ | `.create` | запускает согласование → `approval`; нет согласующих → 409 `no_approvers` |
| POST | /refunds/{id}/pay/ | `education.refunds.update` | `{account_id, method, category_id?}`; создаёт и проводит исходящий платёж (проводка расхода); только `approved`, повтор → 409 `invalid_state` |
| GET/POST | /discounts/ | `education.discounts.view` / `.create` | `?status&enrollment&branch`; POST `{enrollment_id, kind, value, reason, valid_from?, valid_to?}` |
| GET | /discounts/{id}/ | `.view` | |
| POST | /discounts/{id}/cancel/ | `.create` | `requested` отзывается через движок; `approved` без применения → `cancelled`; применённая → 409 `discount_applied` |

Расчёт возврата (**ASSUMPTION**, формула владельцем не названа): `оплачено по зачислению − цена × доля отработанного периода`, минус удержание `FINANCE_REFUND_PENALTY_PERCENT` (по умолчанию 0), не больше остатка по платежу; доля отработанного — линейно по дням между `start_date` и `end_date` группы, дат конца нет — период считается отработанным. Ошибки: 409 `refund_exceeds_payment` (больше оплаченного по платежу с учётом других возвратов), `refund_exceeds_calculation`, `nothing_to_refund`, `discount_exceeds_amount`, `discount_applied`, `no_approvers`, `invalid_state`. Скидка: до `FINANCE_DISCOUNT_AUTO_PERCENT` (10 %) утверждается сразу, сверх — согласование, от `FINANCE_DISCOUNT_DIRECTOR_PERCENT` (30 %) ещё директор; возвраты от `FINANCE_REFUND_DIRECTOR_THRESHOLD` (50 000 сом) — ещё директор. Утверждённая скидка срезает неоплаченные счета графика по срокам, оплаченные не меняет; без графика входит в него при создании. `GET /students/{id}/balance/` дополнен `refunded`. Новые права: `education.refunds.{view,create,update,approve,export}`, `education.discounts.{view,create,approve}`; главный бухгалтер получил `management.approvals.{view,approve}`. Действия аудита `finance.refund_*`, `finance.discount_*`. Итого раздел 20 добавляет **7** эндпоинтов.

Пороги согласования считаются по сумме всех скидок и всех возвратов зачисления, а не по одной заявке. Платёж, по которому есть неотклонённый возврат, сторнировать нельзя: `409 payment_has_refund`. Сторно самой выплаты возвращает заявлению статус `approved`, его можно выплатить снова.

---

## 21. Кадры: штатное расписание, приём и увольнение (HR-04..06; `apps/employees`)

Невидимое → 404, видимое без права → 403; если права нет вовсе, 403 возвращается до поиска объекта. Даты «сегодня» считаются в поясе организации. `super_admin` (техническая роль) прав кадров не имеет.

**Области.** `director` и основная роль `hr_manager` — вся организация. Начальник отдела (в том числе по назначению) — должности и чек-листы приёма своего отдела. Сотрудник — только свой чек-лист приёма. Увольнения видят только директор и HR; своё увольнение нельзя вести, отменять и откладывать. Шаблоны читаются и правятся только в области всей организации.

```ts
Position { id; title; company_id|null; department_id|null; headcount; filled; note|null; is_active }
ChecklistTemplate { id; kind: "onboarding"|"offboarding"; title; department_id|null; is_active;
  items: { order; title; assignee_kind: "hr"|"manager"|"it"|"employee"; is_blocking;
           action: "revoke_access"|"handover_tasks"|"assets"|null; due_offset_days }[] }
ChecklistRun { id; kind; status: "active"|"done"|"cancelled"; user_id; user_name; starts_on; ends_on|null;
  handover_to_id|null; approval_status: "pending"|"approved"|null; approved_by_id|null;
  access_revoked_at|null; completed_at|null; note|null; progress: { done; total };
  items: { id; order; title; assignee_kind; assignee_id|null; is_blocking; action|null; due_on|null;
           done_at|null; done_by_id|null; note|null }[] }
```

| Метод | Путь | Права | |
|---|---|---|---|
| GET | `/positions/` | `hr.positions.view` | `?department_id&is_active=true\|false`; пагинация |
| POST | `/positions/` | `hr.positions.create` | `{title, company_id?, department_id?, headcount=1, note?}` → `201` |
| GET | `/positions/{id}/` | `hr.positions.view` | |
| PATCH | `/positions/{id}/` | `hr.positions.update` | `{title?, headcount?, note?, is_active?}`; новое название переносится в профили |
| DELETE | `/positions/{id}/` | `hr.positions.archive` | `204`, soft delete |
| POST | `/positions/{id}/assign/` | `hr.positions.update` | `{user_id}` → `Position & { warnings: ["over_headcount"]? }`; превышение штата — предупреждение; сотрудник другого отдела → 400 |
| POST | `/positions/{id}/unassign/` | `hr.positions.update` | `{user_id}` |
| GET | `/checklist-templates/` | `hr.onboarding.view` | `?kind`; пагинация; вне области организации список пуст |
| POST | `/checklist-templates/` | `hr.<kind>.create` | `{kind, title, department_id?, items[]}`; `action` только у увольнения → `201` |
| GET | `/checklist-templates/{id}/` | `hr.onboarding.view` | |
| PATCH | `/checklist-templates/{id}/` | `hr.<kind>.update` | `{title?, department_id?, is_active?, items?}`; запущенные чек-листы не меняются |
| DELETE | `/checklist-templates/{id}/` | приём — `hr.onboarding.archive`, увольнение — `hr.offboarding.approve` | `204` |
| GET | `/checklist-runs/` | `hr.<kind>.view` | `?kind&status&user_id`; пагинация |
| POST | `/checklist-runs/` | `hr.<kind>.create` | `{kind, user_id, template_id?, starts_on?, ends_on?, handover_to_id?, note?}` → `201`; `ends_on` обязателен для увольнения, не в прошлом и не раньше `starts_on`; без `template_id` берётся шаблон отдела, затем общий, затем встроенный набор |
| GET | `/checklist-runs/{id}/` | `hr.<kind>.view` | |
| PATCH | `/checklist-runs/{id}/` | `hr.<kind>.update` | `{note?, ends_on?, handover_to_id?}` (два последних — только увольнение) |
| DELETE | `/checklist-runs/{id}/` | приём — `hr.onboarding.archive`, увольнение — `hr.offboarding.approve` | `204`; только закрытый или отменённый |
| POST | `/checklist-runs/{id}/items/{item_id}/complete/` | `hr.<kind>.update` | `{note?}`; повтор ничего не меняет |
| POST | `/checklist-runs/{id}/complete/` | `hr.<kind>.update` | все блокирующие пункты закрыты; увольнение — передаёт задачи и отключает учётку |
| POST | `/checklist-runs/{id}/cancel/` | `hr.<kind>.update` | отзыв идущего согласования — инициатор или директор |
| POST | `/checklist-runs/{id}/revoke-access/` | `hr.offboarding.update` | досрочная передача задач и отключение учётки; идемпотентно |

**Согласование увольнения.** Если запускающий сам вправе действовать над учётной записью (ранги ролей), увольнение согласовано сразу. Иначе (HR) запускается процесс `offboarding_approval` (§17, шаг директора, 24 ч): `approval_status: "pending"`, отключение и закрытие дают `409 approval_required`. Отклонение, возврат или отзыв согласования отменяют чек-лист. HR не может начать увольнение директора и `super_admin` (403).

**Отключение по сроку.** Задача `employees.process_due_offboarding` (каждые 30 минут) отключает учётку согласованного увольнения, когда наступил `ends_on` (в этот же день). Чек-лист остаётся `active`; если задачи передать не удалось, пункт передачи остаётся открытым. Отключение отзывает refresh-токены.

Ошибки `409`: `position_exists`, `position_in_use`, `position_inactive`, `checklist_exists` (`details.run_id`), `self_offboarding`, `no_approvers`, `approval_required`, `blocking_items_open`, `assets_not_returned`, `handover_required`, `handover_failed`, `system_item` (пункты отзыва доступа и передачи задач закрывает система), `run_closed`, `run_active`, `run_locked` (дата ухода после отключения), `wrong_kind`, `access_already_revoked`.

Права: `hr.positions.{view,create,update,archive,approve,export}`, `hr.onboarding.{view,create,update,archive}`, `hr.offboarding.{view,create,update,approve}`. Действия аудита `position.*`, `checklist_template.*`, `checklist_run.*`. Итого раздел 21 добавляет **21** эндпоинт.
