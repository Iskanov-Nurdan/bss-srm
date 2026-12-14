# Текущая архитектура

Только то, что есть в коде. Исходный проектный документ MVP — `docs/ARCHITECTURE.md`, расширение — `docs/WORKFORCE.md`.

## Стек (по манифестам)

- **Backend:** Python 3.12, Django 5.2.20, DRF 3.18, simplejwt 5.5 (rotation + blacklist), drf-spectacular, Channels 4.3, Celery 5.7, django-storages/boto3, python-magic, openpyxl, WeasyPrint, Pillow, psycopg 3.
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS 4, React Router 7, TanStack Query 5, Zustand 5, axios, React Hook Form + Zod, Radix (dialog, dropdown), Recharts, FullCalendar 6, date-fns-tz, qrcode, sonner.
- **Инфраструктура:** PostgreSQL 16, Redis 7 (db0 брокер, db1 кэш/тикеты, db2 channels), MinIO, nginx, Docker Compose, certbot, контейнер бэкапов, Mailpit в dev.

## Контейнеры

```mermaid
flowchart LR
  B[Браузер / телефон] -->|HTTPS| N[nginx]
  N -->|/ статика SPA| S[(dist)]
  N -->|/api /admin| G[gunicorn: Django]
  N -->|/ws| U[uvicorn: Channels]
  G --> DB[(PostgreSQL)]
  G --> R[(Redis)]
  G --> M[(MinIO)]
  U --> R
  U --> DB
  BT[celery beat] --> R
  W[celery worker] --> R
  W --> DB
  W --> M
  W -->|SMTP| E[Почта]
  BK[backup cron] --> DB
  BK --> M
  BK --> X[(внешнее S3)]
```

## Backend-приложения

| App | Содержимое | Модели |
|---|---|---|
| common | базовые модели, ошибки, пагинация, идемпотентность, файлы, throttles | IdempotencyKey |
| accounts | auth, пользователи, роли, области, `scopes.py` | Permission, Role, User, UserDepartmentScope |
| organizations | организация, праздники, отделы, компании, филиалы | Organization, Holiday, Department, Company, Branch |
| employees | профиль, аватар, статистика | EmployeeProfile |
| tasks | задачи, state machine, история | 6 моделей |
| documents | файлы, версии, доступ | 6 моделей |
| calendar_events | события, напоминания | 3 модели |
| notifications | уведомления, WS | Notification |
| reports | dashboard, отчёты, экспорт, поиск | — |
| audit | неизменяемый журнал | AuditLog |
| timekeeping | графики, смены, отметки, табель, сверхурочные, обмены, отсутствия | 11 моделей |

## Принятые в коде соглашения (сохраняются)

- Views тонкие, мутации в `services.py` под `transaction.atomic` и `select_for_update`.
- Видимость — `Model.objects.visible_to(user)` и `accounts/scopes.py`; контекст прав кэшируется в Redis на 5 минут с генерацией для сброса.
- Невидимое → 404, видимое без права → 403, единый формат `{"error":{code,message,details}}`.
- UUID PK, UTC, soft delete, `ImmutableModel` + триггер PostgreSQL (AuditLog, TaskHistory, AttendanceMark).
- `notify()` внутри транзакции с `ON CONFLICT DO NOTHING`, доставка в `on_commit`.
- Idempotency-Key (UUID v4) хранится в БД 24 часа.
- Файл сначала в S3, при откате удаляется (`UploadGuard`), раз в неделю чистятся сироты.

## Аутентификация и авторизация

Access JWT 15 минут в памяти вкладки; refresh 7 дней в HttpOnly cookie (SameSite=Strict, путь `/api/v1/auth/`) с CSRF, ротацией и grace-окном 20 с. WebSocket — одноразовый тикет на 60 с. Роли: `super_admin`, `director`, `deputy_director`, `department_head`, `employee`, `observer`; 23 разрешения; ранги против эскалации. Область — отделы: `managed` и `visible`.

Middleware: стандартные Django + `RequestContextMiddleware` (IP и user-agent для аудита).

## Фоновые задачи (Beat)

Напоминания о дедлайнах и событиях, пометка просрочки (каждые 5 минут), пересчёт табеля (ежечасно), напоминание об отсутствии отметки, очистки уведомлений, ключей идемпотентности, токенов, файлов-сирот.

## Frontend

`src/app` (AppShell, BottomNav, FAB, guards, единый `NAV`), `src/api` (клиент с single-flight refresh и синхронизацией вкладок, `types.ts`), `src/features/<домен>`, `src/components`, `src/stores` (auth, ui), `src/i18n/ru.ts`. Темы light/dark/system, токены в `index.css`.

## Наблюдаемость

Логи в stdout с ротацией Docker, `/api/v1/health/` (БД и Redis), healthcheck всех сервисов. Метрик, трекинга ошибок и алертов **нет**.
