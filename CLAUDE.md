# CLAUDE.md — Corporate Management CRM (MVP)

Внутренняя CRM для одной организации: около 50 сотрудников, 3 отдела (IT, Бухгалтерия, Юристы). Здесь задачи и их контроль, документы с разграничением доступа, календарь, уведомления, отчёты и аудит. Модульный монолит.

## Документы (читать перед работой)
- `docs/TZ.md` — техническое задание (исходник, не править).
- `docs/ARCHITECTURE.md` — архитектура, модели, права, state machine, решения. Профиль: **full**.
- `docs/api-contract.md` — **единственный источник правды по API** для backend и frontend.
- `docs/tasks/backend.md`, `docs/tasks/frontend.md`, `docs/tasks/infra.md` — чек-листы. Каждый агент отмечает только свой файл.
- `docs/discussion.md` — открытые вопросы и решения (ведёт architect). Возражения пишутся в `docs/discussion-api.md` (api-dev) и `docs/discussion-web.md` (web-dev).

## Стек
- **Backend:** Python 3.12, Django 5.2 LTS, DRF, simplejwt (blacklist), drf-spectacular, django-filter, django-environ, Channels 4 + channels-redis, redis-py, Celery 5 (+ Beat), django-storages (S3/MinIO), python-magic, openpyxl, WeasyPrint, Pillow. gunicorn обслуживает HTTP, uvicorn — единственный WS-канал `/ws/notifications/`.
- **API:** 79 REST-эндпоинтов + 1 WebSocket (сводка — `docs/api-contract.md` §15).
- **Инфраструктура:** PostgreSQL 16, Redis 7, MinIO, Nginx, Docker Compose, Mailpit (dev).
- **Frontend:** Node 22 LTS, React 18 + TypeScript + Vite, Tailwind CSS 4, shadcn/ui, React Router, TanStack Query, Zustand, axios, React Hook Form + Zod, Recharts, FullCalendar, date-fns-tz.
- **Тесты и линт:** pytest + pytest-django + factory_boy, ruff; Vitest + RTL + msw, ESLint, Prettier, tsc; Locust.

## Структура
```
backend/   config/ (settings/{base,dev,prod,test}, urls, asgi, celery, routing)
           apps/{common,accounts,organizations,employees,tasks,documents,calendar_events,notifications,reports,audit}
frontend/  src/{app,api,features,components,stores,lib,i18n}
deploy/    nginx/, backup/, deploy.sh
loadtest/  locustfile.py
docs/
docker-compose.yml, docker-compose.prod.yml, .env.example
```
App `projects` в MVP не создаётся (это «позже»).

## Команды
Окружение — Windows 11 + Docker Desktop. Команды ниже — для Git Bash или PowerShell, всё запускается в контейнерах.
```bash
cp .env.example .env                                   # один раз, затем заполнить
docker compose up -d --build                           # поднять всё (dev)
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py seed_demo # демо-данные (идемпотентно)
docker compose exec backend python manage.py createsuperuser
docker compose exec backend pytest                     # тесты backend
docker compose exec backend pytest --cov=apps
docker compose exec backend ruff check . && docker compose exec backend ruff format --check .
docker compose exec backend python manage.py makemigrations --check
docker compose logs -f backend asgi worker beat

cd frontend && npm ci
npm run dev          # http://localhost:5173 (прокси /api → :8000, /ws → :8001)
npm run lint && npm run typecheck && npm test && npm run build

docker compose -f docker-compose.prod.yml config       # проверка прод-конфигурации
```
Адреса в dev: фронт http://localhost:5173; API http://localhost:8000/api/v1/; Swagger http://localhost:8000/api/docs/; MinIO console http://localhost:9001; Mailpit http://localhost:8025.
В dev-`.env`: `CSRF_TRUSTED_ORIGINS=http://localhost:5173` (иначе refresh через прокси Vite даёт `403 csrf_failed`) и `AUTH_COOKIE_SECURE=false` (иначе Safari не сохраняет refresh-cookie на http).

## Соглашения
**Общие**
- Все документы и сообщения пользователю — на русском. Код, идентификаторы и коммиты — на английском (Conventional Commits: `feat:`, `fix:`, `docs:`, `test:`, `chore:`).
- Секреты только в `.env` (в git не попадает), всё конфигурируется через env.
- Контракт API менять только через architect (возражения — в `docs/discussion-*.md`).

**Backend**
- Бизнес-логика живёт в `apps/<app>/services.py`, views тонкие. Права — в `apps/<app>/permissions.py`. Видимость берётся **только** через `Model.objects.visible_to(user)` и функции `accounts/scopes.py`.
- Невидимый объект → 404, видимый объект без права на действие → 403. Ошибки всегда в формате `{"error": {code, message, details}}`.
- Смена статуса задачи — только через `tasks.services.transition()`; **все** мутации задачи — через `tasks/services.py` (atomic + `select_for_update` на Task). Каждое существенное изменение пишет TaskHistory и/или AuditLog.
- Права менеджера отдела — только `accounts.scopes.managed_department_ids()`; действия над пользователями — только через `can_act_on_user()` (ранги ролей). `Department.head` — адресат уведомлений, а не источник прав.
- Notification создаётся **внутри** бизнес-транзакции (`notify()`, вставка `ON CONFLICT DO NOTHING RETURNING`, без `bulk_create(ignore_conflicts)`); WS-события и email — только через `transaction.on_commit` и только для реально вставленных строк.
- Файлы: запись в S3 до `atomic`, удаление объекта в `except` (в Django нет `on_rollback`). Ошибки бинарных эндпоинтов — JSON.
- TaskHistory и AuditLog неизменяемы (триггер PostgreSQL + QuerySet + модель). Пароли в аудит не пишутся.
- Ошибки валидации — плоские точечные пути в `details` (`grants.0.level`).
- UUID PK, даты в UTC, soft delete через `SoftDeleteModel`. Пользователей не удаляем, а деактивируем.
- Raw SQL не используем, а если без него не обойтись — только параметризованный. В списках обязательны `select_related`/`prefetch_related` и тест на число запросов.
- Тесты лежат в `apps/<app>/tests/`. На каждый эндпоинт — успех, права по ролям, валидация.

**Frontend**
- Типы API берутся из `src/api/types.ts` (по контракту). Запросы — через TanStack Query (ключи `["tasks", filters]`, `["task", id]`, `["task", id, "comments"]` …).
- Access-токен хранится только в памяти (zustand без persist). Refresh лежит в HttpOnly cookie, приложение его не трогает.
- Кнопки и пункты меню показываются по `me.permissions`, `allowed_transitions`, `permissions.*` и `my_access`. Селекты отделов — только `me.visible_department_ids`; выбор людей — только `/users/lookup/`.
- Один WS на вкладку (`/ws/notifications/`); после переподключения — полная инвалидация query-кэша.
- `dangerouslySetInnerHTML` запрещён. Время отображается в поясе организации (`me.organization.timezone`).
- Строки UI — в `src/i18n/ru.ts`.

## Деплой
Раздел заполняет deployer (см. `docs/tasks/infra.md`, I5).
