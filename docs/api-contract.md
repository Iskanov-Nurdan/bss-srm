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
- **Бинарные ответы** (download, preview, export) тоже требуют `Authorization: Bearer`. Поэтому фронт получает их через axios с `responseType: "blob"`: для предпросмотра делает `URL.createObjectURL` (`<iframe>`/`<img>`), для скачивания — `<a download>` с именем файла из `Content-Disposition` (RFC 5987, `filename*=UTF-8''...`). Ссылки вида `<a href="/api/v1/...download/">` работать не будут. Единственное исключение — аватары (5.13).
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
`details` — объект `{поле: [сообщения]}`. Для ошибок, не связанных с полями, используется `{"non_field_errors": [...]}`; если деталей нет — `{}`. `message` написан по-русски и годится для показа пользователю. `code` — машинный, по нему фронт выбирает поведение.

| HTTP | code | Когда |
|---|---|---|
| 400 | `validation_error` | ошибка валидации полей |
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
| 409 | `idempotency_conflict` | тот же ключ, другое тело |
| 409 | `request_in_progress` | запрос с этим ключом ещё выполняется |
| 409 | `conflict` | прочие конфликты (дубликат email, отдел с сотрудниками и т.п.) |
| 413 | `file_too_large` | файл больше лимита |
| 415 | `unsupported_file_type` | расширение или MIME не разрешены, или они не совпадают |
| 429 | `throttled` | превышен лимит запросов; заголовок `Retry-After`, `details: {"retry_after": 42}` |
| 500 | `server_error` | `message: "Внутренняя ошибка сервера"`, без деталей |

### 0.3 Пагинация
Все списки, если не сказано «без пагинации», принимают `?page=1&page_size=25` (по умолчанию 25, максимум 100). Ответ:
```json
{ "count": 134, "next": "/api/v1/tasks/?page=3", "previous": "/api/v1/tasks/?page=1", "results": [ ... ] }
```
Если `page` больше последней страницы, ответ — `404 not_found`.

### 0.4 Фильтры, поиск, сортировка
- Поиск: `?search=строка` (без учёта регистра, по полям, указанным у эндпоинта).
- Сортировка: `?ordering=field` или `?ordering=-field`, допустимые поля указаны у эндпоинта.
- Множественные значения передаются через запятую: `?status=new,assigned`.
- Диапазоны дат: `*_after` / `*_before` (включительно, принимают дату или datetime).
- Булевы значения: `true` / `false`.

### 0.5 Идемпотентность
Заголовок `Idempotency-Key: <uuid v4>` поддерживается там, где указано «Idempotency». Повтор с тем же телом возвращает сохранённый ответ и заголовок `Idempotent-Replayed: true`. Ключ живёт 24 часа. Подробнее — ARCHITECTURE §14.

### 0.6 Rate limits
`POST /auth/login/`: 5/мин на IP и 10/час на email. `POST /auth/refresh/`: 30/мин на IP. Остальные эндпоинты: 600/мин на пользователя. При превышении — `429 throttled`.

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

### 0.8 Общие объекты (на них ссылаются ответы)
**UserShort**
```json
{ "id": "3f1c...", "full_name": "Иванов Иван", "email": "ivanov@corp.kg", "avatar_url": "/api/v1/users/3f1c.../avatar/", "position": "Бухгалтер", "department": {"id": "a1...", "name": "Бухгалтерия", "code": "accounting"}, "is_active": true }
```
`avatar_url` равен `null`, если аватара нет. `department` может быть `null`.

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
Заголовки ответа: `Set-Cookie: crm_refresh=...; HttpOnly; Secure; SameSite=Strict; Path=/api/v1/auth/; Max-Age=604800` и `Set-Cookie: csrftoken=...; SameSite=Strict; Path=/`.
Ошибки: `400 validation_error`, `401 invalid_credentials` (одинаковый ответ для неверного пароля и несуществующего email), `401 account_disabled`, `429 throttled`.

### 1.2 `POST /auth/refresh/` — обновить access
Auth: cookie `crm_refresh`. Заголовок `X-CSRFToken: <значение cookie csrftoken>`. Тело пустое `{}`.
```json
// 200
{ "access": "eyJ...", "access_expires_at": "2026-12-07T09:30:00Z" }
```
Refresh-cookie ротируется (в ответе новый `Set-Cookie`). Ошибки: `401 refresh_invalid`, `401 account_disabled`, `403 csrf_failed`, `429 throttled`.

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
  "permissions": ["org.manage", "users.view", "users.manage", "departments.manage", "tasks.create", "tasks.manage", "documents.upload", "documents.manage_categories", "calendar.create_events", "reports.view", "reports.export", "audit.view", "dashboard.org"],
  "managed_department_ids": ["a1...", "b2...", "c3..."],
  "supervised_department_ids": [],
  "email_notifications": true,
  "must_change_password": false,
  "organization": { "id": "o1...", "name": "ОсОО Пример", "timezone": "Asia/Bishkek", "working_days": [1,2,3,4,5], "workday_start": "09:00", "workday_end": "18:00" }
}
```
Фронт по `permissions` и `managed_department_ids` показывает или скрывает пункты меню и кнопки. Это только UX: права всегда проверяет backend.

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
{ "ticket": "kq3...Zp", "expires_in": 30 }
```
Тикет одноразовый. Подключение: `wss://<host>/ws/notifications/?ticket=<ticket>`.

---

## 2. Организация и настройки

### 2.1 `GET /organization/`
Auth: да.
```json
// 200
{ "id": "o1...", "name": "ОсОО Пример", "timezone": "Asia/Bishkek", "working_days": [1,2,3,4,5], "workday_start": "09:00", "workday_end": "18:00", "file_max_size_mb": 50 }
```
`file_max_size_mb` берётся из env и доступен только для чтения. Фронт использует его для предварительной проверки размера файла.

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

### 2.4 `POST /organization/holidays/`
Auth: perm `org.manage`.
```json
// request
{ "date": "2027-01-01", "name": "Новый год" }
// 201
{ "id": "h2...", "date": "2027-01-01", "name": "Новый год" }
```
Ошибки: `400`, `403`, `409 conflict` (дата уже есть).

### 2.5 `DELETE /organization/holidays/{id}/`
Auth: perm `org.manage`. `204`. Ошибки: `403`, `404`.

---

## 3. Роли и разрешения

### 3.1 `GET /roles/`
Auth: perm `users.view`. Без пагинации.
```json
// 200
[ { "code": "department_head", "name": "Начальник отдела", "description": "Управление своим отделом", "permissions": ["users.view", "tasks.create", "tasks.manage", "documents.upload", "calendar.create_events", "reports.view", "reports.export", "dashboard.org"] } ]
```

### 3.2 `GET /permissions/`
Auth: perm `roles.manage`. Без пагинации.
```json
// 200
[ { "codename": "tasks.manage", "name": "Управление задачами", "description": "Назначение и смена статусов задач в управляемых отделах" } ]
```

### 3.3 `PUT /roles/{code}/permissions/` — заменить набор разрешений роли
Auth: perm `roles.manage`.
```json
// request
{ "permissions": ["users.view", "tasks.create"] }
// 200 — объект роли как в 3.1
```
Ошибки: `400` (неизвестный codename; у `super_admin` нельзя убрать `roles.manage`), `403`, `404`. Действие пишется в аудит `role.permissions_changed`.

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
`head_id` должен указывать на активного пользователя. Если у этого пользователя роль `employee`, она **не** меняется автоматически: роль назначается через `PUT /users/{id}/access/`. Деактивировать отдел с активными сотрудниками нельзя — `409 conflict`. Ошибки: `400`, `403`, `404`, `409`.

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
  "role": { "code": "employee", "name": "Сотрудник" },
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
`phone` и `hire_date` возвращаются как `null`, если у запрашивающего нет права их видеть (ARCHITECTURE §7.3).

### 5.1 `GET /users/`
Auth: perm `users.view`. Ответ — пагинированный список UserShort, дополненный полями `role` и `manager`.
Фильтры: `department` (uuid, через запятую), `role` (RoleCode), `is_active` (по умолчанию `true`; `all` — все), `manager` (uuid). Поиск `search` — по ФИО, email, должности. Сортировка `ordering`: `last_name` (по умолчанию), `department`, `date_joined`.
```json
// 200
{ "count": 50, "next": null, "previous": null, "results": [ { "id": "...", "full_name": "Иванов Иван", "email": "...", "avatar_url": null, "position": "Бухгалтер", "department": {...}, "is_active": true, "role": {"code": "employee", "name": "Сотрудник"}, "manager": null } ] }
```
Для выпадающих списков подходит `?page_size=100&is_active=true`.

### 5.2 `POST /users/`
Auth: perm `users.manage`.
```json
// request
{
  "email": "new@corp.kg", "first_name": "Нурлан", "last_name": "Асанов", "middle_name": null,
  "position": "Юрист", "department_id": "c3...", "manager_id": null,
  "role": "employee", "supervised_department_ids": [],
  "phone": null, "hire_date": "2026-12-01",
  "password": "Temp-pass-123"
}
// 201 — UserDetail
```
`must_change_password=true`. Назначение роли `super_admin` или изменение `supervised_department_ids` требует `roles.manage`, иначе `403`. Ошибки: `400`, `403`, `409 conflict` (email занят).

### 5.3 `GET /users/{id}/`
Auth: perm `users.view` (себя может смотреть любой). Ответ — UserDetail.

### 5.4 `PATCH /users/{id}/`
Auth: perm `users.manage`. Поля: `first_name`, `last_name`, `middle_name`, `email`, `position`, `department_id`, `manager_id`, `phone`, `hire_date`. Роль и область видимости здесь **не** меняются — для этого 5.8. Ответ `200` UserDetail. Ошибки: `400`, `403`, `404`, `409`.

### 5.5 `POST /users/{id}/deactivate/`
Auth: perm `users.manage`. Тело `{ "reason": "Увольнение" }` (необязательно). Ответ `200` UserDetail (`is_active=false`). Все токены пользователя попадают в blacklist, его WS-соединения закрываются. Его открытые задачи **не** переназначаются автоматически, ответ содержит `"open_tasks_count": 3` — подсказку для UI. Нельзя деактивировать себя: `409 conflict`. Ошибки: `403`, `404`, `409`.

### 5.6 `POST /users/{id}/activate/`
Auth: perm `users.manage`. Тело `{}`. Ответ `200` UserDetail. Ошибки: `403`, `404`.

### 5.7 `POST /users/{id}/reset-password/` — администратор задаёт временный пароль
Auth: perm `users.manage`.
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
Пишет аудит `user.role_changed` и `user.scope_changed` со старыми и новыми значениями и сбрасывает кэш прав. Нельзя снять роль `super_admin` у последнего активного super_admin — `409 conflict`. Ошибки: `400`, `403`, `404`, `409`.

### 5.9 `GET /users/{id}/access-history/` — история изменения прав
Auth: perm `users.manage` или `roles.manage`. Пагинированный ответ, сортировка `-created_at`.
```json
// 200
{ "count": 2, "next": null, "previous": null, "results": [
  { "id": "al1...", "action": "user.role_changed", "actor": { /* UserShort */ }, "changes": { "role": ["employee", "department_head"] }, "created_at": "2026-12-05T10:00:00Z" },
  { "id": "al2...", "action": "document.access_changed", "actor": { /* UserShort */ }, "changes": { "document_id": "d1...", "document_title": "Договор №5", "level": [null, "view"] }, "created_at": "2026-12-04T10:00:00Z" }
] }
```
Включает действия `user.role_changed`, `user.scope_changed`, `user.deactivated`, `user.activated`, `auth.password_reset_by_admin`, а также `document.access_changed` и `category.access_changed`, где этот пользователь — субъект гранта.

### 5.10 `GET /users/{id}/stats/` — статистика для карточки сотрудника
Auth: сам пользователь, менеджер его отдела или `users.manage`. Иначе `403`. Параметры: `date_from`, `date_to` (по умолчанию текущий месяц).
```json
// 200
{
  "period": { "date_from": "2026-12-01", "date_to": "2026-12-31" },
  "active_now": 5, "on_review_now": 1, "overdue_now": 1,
  "completed_count": 12, "completed_weighted": 27,
  "on_time_rate": 0.83, "avg_quality": 4.2, "avg_completion_hours": 31.5
}
```
`on_time_rate`, `avg_quality`, `avg_completion_hours` равны `null`, если данных нет.

### 5.11 `GET /users/{id}/activity/` — история работы
Auth: как 5.10. Пагинированный список последних действий пользователя по задачам (TaskHistory, где он `actor`), только по задачам, видимым запрашивающему.
```json
// 200
{ "count": 40, "next": "...", "previous": null, "results": [
  { "id": "th1...", "event": "status_changed", "task": { "id": "t1...", "number": 42, "title": "Сверка актов" }, "old_value": "in_progress", "new_value": "on_review", "reason": "", "created_at": "2026-12-06T12:00:00Z" }
] }
```

### 5.12 `POST /users/{id}/avatar/` — загрузить аватар
Auth: сам пользователь или `users.manage`. `multipart/form-data`, поле `file` (png, jpeg или webp, до 5 МБ; сервер ужимает до 512×512). Ответ `200`: `{ "avatar_url": "/api/v1/users/{id}/avatar/?v=1733561000" }`. Ошибки: `403`, `404`, `413`, `415`.

### 5.13 `GET /users/{id}/avatar/`
Auth: **нет** — исключение, чтобы `<img src>` работал без Bearer. Аватар не конфиденциален, а UUID пользователя не угадать. Ответ — бинарный файл изображения, `Cache-Control: private, max-age=3600`. Если аватара нет — `404`.

### 5.14 `DELETE /users/{id}/avatar/`
Auth: сам пользователь или `users.manage`. `204`.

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
  "is_request": false,
  "comments_count": 3, "attachments_count": 1, "co_assignees_count": 1,
  "complexity": 3,
  "created_at": "2026-12-01T09:00:00Z", "updated_at": "2026-12-06T09:00:00Z"
}
```
`is_request` = `source_department != department` (межотдельное поручение).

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
  "allowed_actions": ["submit", "pause", "cancel"],
  "permissions": { "can_edit": true, "can_assign": true, "can_delete": true, "can_comment": true, "can_attach": true, "can_manage_watchers": true, "can_link_documents": true }
}
```
`linked_documents` содержит только документы, видимые текущему пользователю. `allowed_actions` — действия transition, доступные текущему пользователю прямо сейчас (`assign` в этот список не входит, вместо него — `permissions.can_assign`).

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
| `is_request` | `true` | только межотдельные поручения |
| `deadline_after`, `deadline_before` | `2026-12-31` | |
| `created_after`, `created_before` | `2026-12-01` | |
| `search` | `акт` | по `title`, `description`; число или `T-42` ищет по `number` |
| `ordering` | `-created_at` | `created_at`, `deadline`, `priority` (critical → low), `status`, `number`, `updated_at`. По умолчанию `-created_at` |

Пример: `GET /api/v1/tasks/?department=a1...&status=in_progress&ordering=deadline`.

### 6.2 `GET /tasks/board/` — Kanban
Auth: да. Принимает те же фильтры, что 6.1, кроме `status`, `ordering` и пагинации. Дополнительно `statuses=new,assigned,in_progress,on_review,done` (по умолчанию эти пять; `paused`, `rejected`, `cancelled` можно добавить) и `limit` (сколько карточек на колонку, по умолчанию 50, максимум 200). В колонке `done` по умолчанию только задачи, завершённые за последние 14 дней. В колонке карточки сортируются: `priority` (critical сверху), затем `deadline` по возрастанию.
```json
// 200
{
  "columns": [
    { "status": "new", "count": 4, "results": [ /* TaskListItem */ ] },
    { "status": "assigned", "count": 7, "results": [ ] },
    { "status": "in_progress", "count": 12, "results": [ ] },
    { "status": "on_review", "count": 3, "results": [ ] },
    { "status": "done", "count": 20, "results": [ ] }
  ]
}
```
`count` — сколько всего задач в колонке, `results` — не больше `limit`. Перетаскивание карточки = `POST /tasks/{id}/transition/` с действием из `allowed_actions`. Карточку можно положить только в колонку, куда ведёт одно из `allowed_actions`.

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
- `assignee_id` может передать только менеджер `department_id` (исполнитель — активный сотрудник этого отдела) или сотрудник, назначающий самого себя в своём отделе. Иначе `403`.
- Пользователь не из отдела `department_id`, создающий задачу без менеджерских прав, создаёт поручение: `assignee_id` должен быть `null`, создатель добавляется в наблюдатели.
- `deadline` должен быть в будущем. `reviewer_id` по умолчанию вычисляется. `document_ids` — только видимые пользователю документы с уровнем ≥ `edit` (иначе `400`).

Ошибки: `400 validation_error`, `400 idempotency_key_required`, `403`, `409 idempotency_conflict` / `request_in_progress`.

### 6.4 `GET /tasks/{id}/`
Auth: видимость. Ответ `200` TaskDetail. Ошибки: `404`.

### 6.5 `PATCH /tasks/{id}/` — изменить поля
Auth: `permissions.can_edit` — менеджер задачи или постановщик, пока задача в статусе `new`. Изменяемые поля: `title`, `description`, `priority`, `deadline`, `complexity`, `requires_review`, `reviewer_id`, `department_id` (только менеджер обоих отделов и только в статусе `new`). Статус и исполнитель здесь не меняются: для этого `/transition/` и `/assign/`.
```json
// request
{ "deadline": "2026-12-20T12:00:00Z", "deadline_change_reason": "Контрагент задерживает документы", "priority": "critical" }
// 200 — TaskDetail
```
Если меняется `deadline` и у задачи уже был дедлайн, `deadline_change_reason` (1..1000) обязателен. Для задач в `done`, `cancelled`, `rejected` PATCH запрещён (`409 conflict`). Ошибки: `400`, `403`, `404`, `409`.

### 6.6 `DELETE /tasks/{id}/` — логическое удаление
Auth: менеджер задачи (`permissions.can_delete`). `204`. Задача пропадает из всех списков и отчётов. В БД и аудите (`task.deleted`) она остаётся. Ошибки: `403`, `404`.

### 6.7 `POST /tasks/{id}/assign/` — назначить исполнителя
Auth: менеджер задачи. Статус задачи — `new` или `assigned` (для `in_progress`, `on_review`, `paused` тоже можно сменить исполнителя, статус при этом не меняется).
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
- Если задача была в `new`, она переходит в `assigned`. Пишется TaskHistory(`assigned`), рассылаются уведомления `task_assigned` и `task_unassigned`.

Ошибки: `400`, `403`, `404`, `409 invalid_transition` (статус `done`, `cancelled`, `rejected`), `409 status_conflict`.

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

Ошибки: `400` (нет `reason`), `403 permission_denied`, `404`, `409 invalid_transition` (`details: {"action": ["Из статуса «Завершена» действие недоступно."], "allowed_actions": [...]}`), `409 status_conflict`.

### 6.9 `GET /tasks/{id}/comments/`
Auth: видимость задачи. Пагинированный список, сортировка `created_at` по возрастанию (`?ordering=-created_at` — в обратном порядке).
```json
// 200
{ "count": 2, "next": null, "previous": null, "results": [
  { "id": "c1...", "author": { /* UserShort */ }, "body": "Акт приложил", "created_at": "2026-12-06T10:00:00Z", "edited_at": null, "is_deleted": false, "can_edit": true, "can_delete": true }
] }
```
Удалённые комментарии остаются в списке как `{"is_deleted": true, "body": ""}`, чтобы не ломать нить обсуждения.

### 6.10 `POST /tasks/{id}/comments/`
Auth: `permissions.can_comment` — участник задачи или пользователь, у которого задача в `visible_department_ids` и роль не observer. Observer может комментировать только задачи, где он наблюдатель. Idempotency (желательно).
```json
// request
{ "body": "Акт приложил" }
// 201 — Comment
```
Ошибки: `400` (пустой body или больше 10 000 символов), `403`, `404`.

### 6.11 `PATCH /tasks/{id}/comments/{comment_id}/`
Auth: только автор. `{ "body": "..." }` → `200` Comment (с заполненным `edited_at`). Ошибки: `400`, `403`, `404`.

### 6.12 `DELETE /tasks/{id}/comments/{comment_id}/`
Auth: автор или менеджер задачи. `204`, логическое удаление, пишется TaskHistory(`comment_deleted`).

### 6.13 `GET /tasks/{id}/history/`
Auth: видимость задачи. Пагинированный список, сортировка `-created_at`. Фильтр `event` (через запятую).
```json
// 200
{ "count": 5, "next": null, "previous": null, "results": [
  { "id": "h1...", "event": "deadline_changed", "actor": { /* UserShort | null — null = система */ }, "field": "deadline", "old_value": "2026-12-10T12:00:00Z", "new_value": "2026-12-20T12:00:00Z", "reason": "Контрагент задерживает документы", "created_at": "2026-12-06T09:00:00Z" },
  { "id": "h2...", "event": "assigned", "actor": { }, "field": "assignee", "old_value": { "id": "u4...", "full_name": "Петров Пётр" }, "new_value": { "id": "u5...", "full_name": "Асанов Нурлан" }, "reason": "", "created_at": "..." },
  { "id": "h3...", "event": "status_changed", "actor": { }, "field": "status", "old_value": "in_progress", "new_value": "on_review", "reason": "", "created_at": "..." }
] }
```
Формат `old_value`/`new_value`: для статусов и приоритетов — строка-код; для пользователей — `{id, full_name}`; для дат — ISO-строка; для участников, вложений и документов — `{id, full_name}` или `{id, title}`.

### 6.14 `GET /tasks/{id}/attachments/`
Auth: видимость задачи. Без пагинации.
```json
// 200
[ { "id": "at1...", "original_filename": "act.pdf", "mime_type": "application/pdf", "size": 182344, "uploaded_by": { /* UserShort */ }, "created_at": "2026-12-06T10:00:00Z", "can_delete": true } ]
```

### 6.15 `POST /tasks/{id}/attachments/`
Auth: `permissions.can_attach` (участник задачи, кроме observer, или менеджер). `multipart/form-data`: поле `file`. Idempotency (желательно). `201` — Attachment. Ошибки: `403`, `404`, `413 file_too_large`, `415 unsupported_file_type`, `409 conflict` (задача в `done`, `cancelled` или `rejected`).

### 6.16 `GET /tasks/{id}/attachments/{attachment_id}/download/`
Auth: видимость задачи. Ответ — поток файла, `Content-Disposition: attachment; filename*=UTF-8''act.pdf`. Параметр `?inline=true` отдаёт inline для pdf и изображений (предпросмотр). Пишется аудит `task.attachment_downloaded`. Ошибки: `404`.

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
Auth: `permissions.can_link_documents` (участник, кроме observer, или менеджер) **и** уровень ≥ `edit` на документ.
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
`documents_count` считает только документы, видимые текущему пользователю.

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
В каждом элементе — ровно одно из `user_id`/`department_id`, иначе `400`. Аудит `category.access_changed` (diff).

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
`my_access` — эффективный AccessLevel текущего пользователя.

**DocumentDetail** = DocumentListItem плюс:
```json
{
  "description": "...",
  "archived_at": null, "archived_by": null,
  "linked_tasks": [ { "id": "t1...", "number": 42, "title": "...", "status": "in_progress" } ],
  "can_preview": true,
  "permissions": { "can_download": true, "can_edit": false, "can_manage": false }
}
```
`linked_tasks` содержит только задачи, видимые пользователю. `can_preview` = `true`, если MIME — `application/pdf`, `image/png`, `image/jpeg`, `image/gif` или `image/webp`.

### 8.1 `GET /documents/`
Auth: да. Только `Document.objects.visible_to(user)`. Пагинированный список DocumentListItem.
Фильтры: `department` (uuid, через запятую), `category` (uuid, через запятую), `confidentiality`, `tag` (через запятую — должны быть все), `owner` (uuid или `me`), `archived` (`false` по умолчанию, `true` — только архивные, `all`), `task` (uuid — привязанные к задаче), `created_after`, `created_before`. Поиск `search` — по `title`, `description` и тегам. Сортировка: `title`, `created_at`, `updated_at` (по умолчанию `-updated_at`).

### 8.2 `POST /documents/upload/` — загрузить новый документ (создаёт версию 1)
Auth: perm `documents.upload`. `multipart/form-data`. Idempotency (желательно).
| Поле | Обязательно | Описание |
|---|---|---|
| `file` | да | файл |
| `title` | нет | по умолчанию — имя файла без расширения |
| `description` | нет | |
| `category_id` | да | активная категория |
| `department_id` | нет | по умолчанию — отдел категории, иначе отдел пользователя. Должен быть своим отделом или управляемым |
| `confidentiality` | нет | по умолчанию `category.default_confidentiality`. Значение `confidential` может ставить только менеджер отдела, director или владелец гранта `manage` на категорию |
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
Auth: уровень ≥ `edit`. Поля: `title`, `description`, `tags`, `category_id` (только в пределах того же отдела). Менять `confidentiality` можно только с уровнем `manage` (и правилами 8.2 для `confidential`). Архивный документ изменить нельзя — `409 conflict`. `200` DocumentDetail. Аудит `document.updated`.

### 8.5 `DELETE /documents/{id}/` — логическое удаление
Auth: уровень `manage`. Тело (необязательно) `{ "reason": "Дубликат" }`. `204`. Файлы в хранилище остаются. Аудит `document.deleted`. Восстановление в MVP — через Django admin.

### 8.6 `GET /documents/{id}/versions/`
Auth: ≥ `view`. Без пагинации, сортировка `-version`.
```json
// 200
[ { "id": "v3...", "version": 3, "original_filename": "dogovor_v3.pdf", "mime_type": "application/pdf", "size": 230411, "sha256": "...", "comment": "Правки юриста", "uploaded_by": { /* UserShort */ }, "created_at": "2026-12-05T10:00:00Z", "is_current": true } ]
```

### 8.7 `POST /documents/{id}/versions/` — загрузить новую версию
Auth: ≥ `edit`, документ не в архиве. `multipart/form-data`: `file` (обязательно), `comment`. Idempotency (желательно). `201` — объект версии (как в 8.6). Новая версия становится `current_version`. Аудит `document.version_uploaded`, уведомление `document_uploaded`. Ошибки: `403`, `404`, `409 conflict` (документ в архиве), `413`, `415`.

### 8.8 `GET /documents/{id}/download/`
Auth: уровень ≥ `download`. Параметр `?version=<uuid>` (по умолчанию текущая версия). Ответ — поток файла, заголовки `Content-Type`, `Content-Length`, `Content-Disposition: attachment; filename*=UTF-8''...`, `Cache-Control: private, no-store`, `X-Content-Type-Options: nosniff`. Аудит `document.downloaded`. Ошибки: `403 permission_denied` (есть только `view`), `404`.

### 8.9 `GET /documents/{id}/preview/`
Auth: уровень ≥ `view`. `?version=<uuid>`. Только для MIME из `can_preview`. Ответ — поток с `Content-Disposition: inline`, `Content-Security-Policy: sandbox`. Аудит `document.viewed`. Ошибки: `404`, `415 unsupported_file_type` (формат без предпросмотра).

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
`inherited` — справочная информация для UI («кто ещё видит документ»), менять эти права здесь нельзя.

### 8.11 `PUT /documents/{id}/access/` — заменить персональные гранты и/или конфиденциальность
Auth: уровень `manage`.
```json
// request
{ "confidentiality": "confidential", "grants": [ { "user_id": "u3...", "level": "view" }, { "user_id": "u4...", "level": "download" } ] }
// 200 — как 8.10
```
Оба поля необязательны, но нужно передать хотя бы одно. Выдать грант можно только активному пользователю, и нельзя выдать уровень выше собственного — `400`. Аудит `document.access_changed` (diff по каждому пользователю).

### 8.12 `POST /documents/{id}/archive/`
Auth: `manage`. Тело `{}`. `200` DocumentDetail (`is_archived=true`). Архивный документ доступен на чтение и скачивание по прежним правам, но не изменяется. Аудит `document.archived`. Ошибки: `409 conflict`, если документ уже в архиве.

### 8.13 `POST /documents/{id}/unarchive/`
Auth: `manage`. `200` DocumentDetail. Ошибки: `409 conflict`, если документ не в архиве.

### 8.14 `GET /documents/{id}/history/` — история изменений документа
Auth: уровень `manage` (или `audit.view`). Пагинированный список: выборка из AuditLog по `object_type=document` и этому id, сортировка `-created_at`.
```json
// 200
{ "count": 3, "next": null, "previous": null, "results": [
  { "id": "al5...", "action": "document.version_uploaded", "actor": { /* UserShort */ }, "changes": { "version": 3, "comment": "Правки юриста" }, "created_at": "..." },
  { "id": "al6...", "action": "document.downloaded", "actor": { }, "changes": { "version": 2 }, "created_at": "..." }
] }
```
Пользователи с уровнем `view`/`edit` историю изменений видят через версии (8.6). Полный журнал (кто скачивал) доступен только `manage`.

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
  "color_key": "meeting"
}
```
Для `kind = "task_deadline"`: `id` = id задачи, `start` = `end` = `deadline`, `event_type` = `null`, `task` = `{ "id", "number", "status", "priority", "assignee": UserShort }`, `color_key` = значение priority. Ключ `color_key` фронт отображает в цвет.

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
Правила: `end_at >= start_at`. `visibility=department` требует `department_id`; это должен быть свой отдел или управляемый, иначе `403`. `visibility=organization` доступна только director, deputy_director и super_admin. Для `all_day=true` время в `start_at`/`end_at` — полночь по поясу организации. Участники получают `event_invited`. Ошибки: `400`, `403`.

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
Auth: да, только свои уведомления. Пагинированный список, сортировка `-created_at`. Фильтры: `is_read` (`true`/`false`), `type` (через запятую).

### 10.2 `GET /notifications/unread-count/`
Auth: да. `200` → `{ "count": 7 }`.

### 10.3 `POST /notifications/{id}/read/`
Auth: владелец уведомления. Тело `{}`. `200` Notification. Повторный вызов тоже даёт `200`. Чужое уведомление — `404`.

### 10.4 `POST /notifications/read-all/`
Auth: да. Тело `{}` или `{ "before": "2026-12-07T10:00:00Z" }` (отметить прочитанными только уведомления, созданные до этого момента). `200` → `{ "updated": 7 }`.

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
`active_tasks`, `overdue_tasks`, `on_review_tasks` — состояние на текущий момент. `completed_tasks`, `created_tasks` — за период. `workload` отсортирован по `load_points` по убыванию, до 20 строк (параметр `workload_limit`, максимум 100). `recent_activity` — последние 20 событий: TaskHistory (`created`, `assigned`, `status_changed`, `deadline_changed`) по видимым задачам и загрузки документов по видимым документам. Значение `event` — `TaskHistoryEvent` или `document_uploaded`.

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

### 11.5 `GET /reports/employees/{id}/` — отчёт по сотруднику
Auth: perm `reports.view` и сотрудник в области видимости. Ответ — строка из 11.4 плюс:
```json
{
  "trend": [ { "date": "2026-12-01", "completed": 1, "became_overdue": 0 } ],
  "by_priority_completed": { "low": 2, "medium": 6, "high": 3, "critical": 1 },
  "recent_activity": [ /* как items из 5.11, до 50 записей */ ]
}
```

### 11.6 `GET /reports/{report}/export/` — экспорт
Auth: perm `reports.export`. `report` ∈ `overview`, `departments`, `employees`. Параметры — как у соответствующего отчёта, плюс обязательный `format` ∈ `xlsx`, `pdf`, `csv`.
Ответ — файл:
| format | Content-Type | Имя |
|---|---|---|
| xlsx | `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` | `report-employees-2026-12-01_2026-12-31.xlsx` |
| pdf | `application/pdf` | `…pdf` |
| csv | `text/csv; charset=utf-8` (с BOM, разделитель `;`) | `…csv` |

Шапка файла: название отчёта, период, отделы, дата формирования (в поясе организации), кто сформировал. Аудит `report.exported`. Ошибки: `400` (неизвестный `format` или `report`), `403`.

---

## 12. Аудит

### 12.1 `GET /audit/`
Auth: perm `audit.view`. Пагинированный список, сортировка `-created_at` (или `created_at`).
Фильтры: `actor` (uuid), `action` (через запятую; префикс с `*` — `document.*`), `object_type`, `object_id`, `created_after`, `created_before`, `ip`. Поиск `search` — по `object_repr` и `actor_email`.
```json
// 200
{ "count": 1203, "next": "...", "previous": null, "results": [
  { "id": "al1...", "actor": { /* UserShort | null */ }, "actor_email": "director@corp.kg", "action": "document.downloaded", "object_type": "document", "object_id": "d1...", "object_repr": "Договор аренды №5", "changes": { "version": 3 }, "ip": "10.0.0.5", "user_agent": "Mozilla/5.0 ...", "created_at": "2026-12-06T12:00:00Z" }
] }
```
Записи неизменяемы: PUT, PATCH и DELETE не существуют (`405`).

---

## 13. Прочее

### 13.1 `GET /search/` — глобальный поиск
Auth: да. Параметры: `q` (не короче 2 символов, иначе `400`), `limit` (на группу, по умолчанию 5, максимум 20). Ищет с учётом видимости.
```json
// 200
{
  "tasks": [ { "id": "t1...", "number": 42, "title": "Сверка актов", "status": "in_progress", "department": { } } ],
  "documents": [ { "id": "d1...", "title": "Акт сверки", "category": { "id": "...", "name": "Акты" } } ],
  "users": [ { /* UserShort */ } ]
}
```
Группа `users` возвращается только при наличии `users.view`.

### 13.2 `GET /health/`
Auth: нет. `200` → `{ "status": "ok", "db": "ok", "redis": "ok" }`. Если что-то недоступно — `503` с `"status": "degraded"` и `"error"` по сломанному компоненту. Используется в healthcheck и nginx.

---

## 14. WebSocket

### 14.1 Подключение
1. `POST /api/v1/auth/ws-ticket/` → `{ticket}`.
2. `new WebSocket("wss://<host>/ws/<канал>/?ticket=<ticket>")` (в dev — `ws://localhost:5173/ws/...` через прокси Vite).
3. Коды закрытия от сервера: `4401` — тикет невалиден или истёк (получить новый и переподключиться); `4403` — нет прав на канал; `4404` — объект не найден или невидим (не переподключаться); `4408` — нет ping дольше 30 с; `4409` — сессия отозвана (`session.revoked`; разлогинить пользователя).
4. Клиент шлёт `{"type": "ping"}` каждые 20 с, сервер отвечает `{"type": "pong", "ts": "..."}`. Других сообщений от клиента сервер не принимает: неизвестный тип игнорируется.

### 14.2 Конверт сообщения (сервер → клиент)
```json
{ "type": "notification.created", "ts": "2026-12-06T12:00:00Z", "data": { } }
```

### 14.3 `/ws/notifications/` — персональный канал (любой аутентифицированный)
| type | data | Действие фронта |
|---|---|---|
| `notification.created` | Notification (как в §10) | тост, `unread_count += 1`, инвалидировать `["notifications"]` |
| `notification.read` | `{ "ids": ["n1..."] }` или `{ "all": true }` | синхронизация между вкладками |
| `unread_count` | `{ "count": 7 }` | отправляется сразу после подключения |
| `task.changed` | `{ "task_id", "change": "assigned" \| "status_changed" \| "updated" \| "deleted" }` | для задач, где пользователь — участник: инвалидировать `["tasks"]` (списки, «Мои задачи», Kanban) |
| `session.revoked` | `{}` | разлогинить (после этого сервер закрывает соединение с кодом 4409) |

### 14.4 `/ws/tasks/{task_id}/` — канал открытой задачи
При подключении проверяется видимость задачи (иначе `4404`).
| type | data | Действие фронта |
|---|---|---|
| `task.updated` | `{ "task_id", "fields": ["deadline", "priority"] }` | инвалидировать `["task", id]` и `["task", id, "history"]` |
| `task.status_changed` | `{ "task_id", "from": "in_progress", "to": "on_review", "actor": UserShort }` | инвалидировать задачу и историю |
| `task.assigned` | `{ "task_id", "assignee": UserShort \| null }` | инвалидировать задачу |
| `comment.created` | `{ "task_id", "comment_id", "author": UserShort }` | инвалидировать `["task", id, "comments"]` |
| `comment.updated` / `comment.deleted` | `{ "task_id", "comment_id" }` | инвалидировать комментарии |
| `attachment.added` / `attachment.removed` | `{ "task_id", "attachment_id" }` | инвалидировать вложения |
| `task.deleted` | `{ "task_id" }` | показать «Задача удалена», уйти на список |

### 14.5 `/ws/dashboard/` — только для `dashboard.org` (иначе `4403`)
| type | data | Действие фронта |
|---|---|---|
| `dashboard.invalidate` | `{ "department_ids": ["a1..."] }` | если отдел пересекается с текущим фильтром — перезапросить `/dashboard/` (не чаще раза в 5 с, debounce) |

Права в WS не дублируются: события содержат только id. Данные фронт всегда получает через REST, где работает видимость.

---

## 15. Сводка эндпоинтов

| # | Метод | Путь | Auth / perm |
|---|---|---|---|
| 1 | POST | /auth/login/ | нет |
| 2 | POST | /auth/refresh/ | cookie + CSRF |
| 3 | POST | /auth/logout/ | cookie + CSRF |
| 4 | GET | /auth/me/ | да |
| 5 | PATCH | /auth/me/ | да |
| 6 | POST | /auth/change-password/ | да |
| 7 | POST | /auth/ws-ticket/ | да |
| 8 | GET | /organization/ | да |
| 9 | PATCH | /organization/ | org.manage |
| 10 | GET | /organization/holidays/ | да |
| 11 | POST | /organization/holidays/ | org.manage |
| 12 | DELETE | /organization/holidays/{id}/ | org.manage |
| 13 | GET | /roles/ | users.view |
| 14 | GET | /permissions/ | roles.manage |
| 15 | PUT | /roles/{code}/permissions/ | roles.manage |
| 16 | GET | /departments/ | да |
| 17 | POST | /departments/ | departments.manage |
| 18 | GET | /departments/{id}/ | да |
| 19 | PATCH | /departments/{id}/ | departments.manage |
| 20 | GET | /users/ | users.view |
| 21 | POST | /users/ | users.manage |
| 22 | GET | /users/{id}/ | users.view |
| 23 | PATCH | /users/{id}/ | users.manage |
| 24 | POST | /users/{id}/deactivate/ | users.manage |
| 25 | POST | /users/{id}/activate/ | users.manage |
| 26 | POST | /users/{id}/reset-password/ | users.manage |
| 27 | PUT | /users/{id}/access/ | roles.manage |
| 28 | GET | /users/{id}/access-history/ | users.manage / roles.manage |
| 29 | GET | /users/{id}/stats/ | сам / менеджер / users.manage |
| 30 | GET | /users/{id}/activity/ | сам / менеджер / users.manage |
| 31 | POST | /users/{id}/avatar/ | сам / users.manage |
| 32 | GET | /users/{id}/avatar/ | нет |
| 33 | DELETE | /users/{id}/avatar/ | сам / users.manage |
| 34 | GET | /tasks/ | да (видимость) |
| 35 | GET | /tasks/board/ | да (видимость) |
| 36 | POST | /tasks/ | tasks.create |
| 37 | GET | /tasks/{id}/ | видимость |
| 38 | PATCH | /tasks/{id}/ | can_edit |
| 39 | DELETE | /tasks/{id}/ | менеджер |
| 40 | POST | /tasks/{id}/assign/ | менеджер |
| 41 | POST | /tasks/{id}/transition/ | по state machine |
| 42 | GET | /tasks/{id}/comments/ | видимость |
| 43 | POST | /tasks/{id}/comments/ | can_comment |
| 44 | PATCH | /tasks/{id}/comments/{cid}/ | автор |
| 45 | DELETE | /tasks/{id}/comments/{cid}/ | автор / менеджер |
| 46 | GET | /tasks/{id}/history/ | видимость |
| 47 | GET | /tasks/{id}/attachments/ | видимость |
| 48 | POST | /tasks/{id}/attachments/ | can_attach |
| 49 | GET | /tasks/{id}/attachments/{aid}/download/ | видимость |
| 50 | DELETE | /tasks/{id}/attachments/{aid}/ | загрузивший / менеджер |
| 51 | POST | /tasks/{id}/watchers/ | can_manage_watchers / сам |
| 52 | DELETE | /tasks/{id}/watchers/{uid}/ | менеджер / постановщик / сам |
| 53 | POST | /tasks/{id}/documents/ | can_link_documents + edit на документ |
| 54 | DELETE | /tasks/{id}/documents/{did}/ | как 53 |
| 55 | GET | /document-categories/ | да |
| 56 | POST | /document-categories/ | documents.manage_categories |
| 57 | PATCH | /document-categories/{id}/ | documents.manage_categories |
| 58 | GET | /document-categories/{id}/access/ | manage_categories / roles.manage |
| 59 | PUT | /document-categories/{id}/access/ | manage_categories / roles.manage |
| 60 | GET | /documents/ | да (видимость) |
| 61 | POST | /documents/upload/ | documents.upload |
| 62 | GET | /documents/{id}/ | view |
| 63 | PATCH | /documents/{id}/ | edit |
| 64 | DELETE | /documents/{id}/ | manage |
| 65 | GET | /documents/{id}/versions/ | view |
| 66 | POST | /documents/{id}/versions/ | edit |
| 67 | GET | /documents/{id}/download/ | download |
| 68 | GET | /documents/{id}/preview/ | view |
| 69 | GET | /documents/{id}/access/ | manage |
| 70 | PUT | /documents/{id}/access/ | manage |
| 71 | POST | /documents/{id}/archive/ | manage |
| 72 | POST | /documents/{id}/unarchive/ | manage |
| 73 | GET | /documents/{id}/history/ | manage / audit.view |
| 74 | GET | /calendar/events/ | да (видимость) |
| 75 | POST | /calendar/events/ | calendar.create_events |
| 76 | GET | /calendar/events/{id}/ | видимость |
| 77 | PATCH | /calendar/events/{id}/ | организатор / менеджер |
| 78 | DELETE | /calendar/events/{id}/ | организатор / менеджер |
| 79 | GET | /notifications/ | да |
| 80 | GET | /notifications/unread-count/ | да |
| 81 | POST | /notifications/{id}/read/ | владелец |
| 82 | POST | /notifications/read-all/ | да |
| 83 | GET | /dashboard/ | да |
| 84 | GET | /reports/overview/ | reports.view |
| 85 | GET | /reports/departments/ | reports.view |
| 86 | GET | /reports/employees/ | reports.view |
| 87 | GET | /reports/employees/{id}/ | reports.view |
| 88 | GET | /reports/{report}/export/ | reports.export |
| 89 | GET | /audit/ | audit.view |
| 90 | GET | /search/ | да |
| 91 | GET | /health/ | нет |

WebSocket: `/ws/notifications/`, `/ws/tasks/{task_id}/`, `/ws/dashboard/`.
