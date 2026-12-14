# CLAUDE.md — Corporate Management CRM (MVP)

Внутренняя CRM для одной организации: около 50 сотрудников, 3 отдела (IT, Бухгалтерия, Юристы). Здесь задачи и их контроль, документы с разграничением доступа, календарь, уведомления, отчёты и аудит. Модульный монолит.

## Документы (читать перед работой)
- `docs/handoff/HANDOFF_MASTER.md` — **начинать отсюда**: развитие в BSC ONE, текущее состояние, следующие шаги.
- `docs/TZ.md` — техническое задание (исходник, не править).
- `docs/ARCHITECTURE.md` — архитектура, модели, права, state machine, решения. Профиль: **full**.
- `docs/api-contract.md` — **единственный источник правды по API** для backend и frontend.
- `docs/tasks/backend.md`, `docs/tasks/frontend.md`, `docs/tasks/infra.md` — чек-листы. Каждый агент отмечает только свой файл.
- `docs/discussion.md` — открытые вопросы и решения (ведёт architect). Возражения пишутся в `docs/discussion-api.md` (api-dev) и `docs/discussion-web.md` (web-dev).

## Стек
- **Backend:** Python 3.12, Django 5.2 LTS, DRF, simplejwt (blacklist), drf-spectacular, django-filter, django-environ, Channels 4 + channels-redis, redis-py, Celery 5 (+ Beat), django-storages (S3/MinIO), python-magic, openpyxl, WeasyPrint, Pillow. gunicorn обслуживает HTTP, uvicorn — единственный WS-канал `/ws/notifications/`.
- **API:** REST + 1 WebSocket (сводка — `docs/api-contract.md` §15; рабочее время — §16).
- **Инфраструктура:** PostgreSQL 16, Redis 7, MinIO, Nginx, Docker Compose, Mailpit (dev).
- **Frontend:** Node 22 LTS, React 18 + TypeScript + Vite, Tailwind CSS 4, shadcn/ui, React Router, TanStack Query, Zustand, axios, React Hook Form + Zod, Recharts, FullCalendar, date-fns-tz.
- **Тесты и линт:** pytest + pytest-django + factory_boy, ruff; Vitest + RTL + msw, ESLint, Prettier, tsc; Locust.

## Структура
```
backend/   config/ (settings/{base,dev,prod,test}, urls, asgi, celery, routing)
           apps/{common,accounts,directory,organizations,employees,tasks,documents,calendar_events,timekeeping,
                 notifications,reports,audit}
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
# В изолированном контейнере (crm-backend:dev) обязательно: DJANGO_SETTINGS_MODULE=config.settings.test
# (образ задаёт prod-настройки и перекрывает pyproject), PostgreSQL + Redis. MinIO тестам не нужен
# (InMemoryStorage); без test-настроек запросы получают 301 из-за SECURE_SSL_REDIRECT.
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
- Людей в доменном коде искать только через `User.staff`: `User.objects` — для аутентификации (есть сторожевой тест). Внешние (`account_type=portal`) учётки закрыты на всём API, кроме `/api/v1/portal/`.
- Новое физическое лицо — это `directory.Person`; ФИО не заводить заново в доменных моделях.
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
- Выпадающие списки — только `Select` из `@/components/ui/form` (Pill Select, `components/ui/select.tsx`): API нативного `<select>` (`<option>`, `value`/`onChange(e.target.value)`, RHF `register`), визуально — капсула + меню Radix. Не использовать нативный `<select>` и не создавать свои dropdown-селекты. `Input` — та же капсула (`pillControl`). В тестах выбор — `pickOption()` (`src/test/utils.tsx`), в e2e — `pickOption()` (`e2e/lib.mjs`).

## Адаптивность (обязательно для каждой страницы)
Правило заказчика (2026-12-09): адаптивность — обязательная часть разработки каждой страницы, а не уменьшенная копия десктопа.
- Брейкпоинты: мобильный < 768px — нижняя панель `BottomNav` + FAB; планшет 768–1024px — компактный сайдбар (иконки); десктоп ≥ 1024px — полный сайдбар.
- Навигация одна на всё приложение и подключается только через общий layout `frontend/src/app/AppShell.tsx`. Не создавать нижние панели/меню на отдельных страницах; пункты берутся из общего `NAV`.
- Основное действие страницы (FAB на мобильном) регистрируется через общий хук `usePageAction` — только реальное действие, доступное роли; нет действия — нет кнопки.
- Учитывать высоту нижней панели, Safe Area (`env(safe-area-inset-bottom)`) и расположение FAB; контент не перекрывается.
- Каждую новую/изменённую страницу проверять на 320, 375, 768, 1024, 1440px: без горизонтальной прокрутки, touch-цели ≥ 44px.
- Полосы прокрутки в приложении визуально скрыты глобально (index.css), прокрутка при этом работает.

## UI Quality Assurance (обязательно, постоянно)
Правило заказчика (2026-12-09): визуальная целостность проверяется и исправляется САМОСТОЯТЕЛЬНО при каждом изменении — новой странице, правке страницы, новом компоненте, CSS, адаптивной вёрстке, формах и фильтрах. Не ждать замечаний заказчика.
- Что проверять: Select/Dropdown и их стрелки, Date Picker, Input/Textarea, Checkbox/Radio, кнопки и иконки, модальные окна, таблицы, карточки, навигацию, выпадающие меню, Tooltip/Popover, панели фильтров — в закрытом И открытом состоянии.
- Выравнивание: стрелки Select строго по центру по вертикали; иконки не смещены относительно текста; текст не пересекается со стрелками/иконками; согласованная высота элементов одной группы; одинаковые логичные отступы; dropdown правильно позиционирован относительно поля и не обрезается контейнером/экраном; нет горизонтального смещения.
- Ширины: 320, 375, 390, 430, 768, 1024, 1280, 1440, 1920px. На мобильных особенно — открытые Dropdown/Select не выходят за экран, не обрезают текст, не теряют стрелки/иконки.
- Инструмент: Playwright — `frontend/e2e/ui-qa.mjs` (открыть страницу → ширина → все интерактивные элементы → открыть выпадающие → проверить стрелки/иконки/границы/переполнение → скриншоты `docs/screenshots/ui-qa/` → исправить → повторить).
- Исправлять первопричину (общий компонент/токен), а не маскировать случайными отступами.
- Готово, только когда: нет смещённых стрелок/иконок, пересекающегося или обрезанного текста, некорректных отступов, сломанной адаптивности; все Dropdown/Select работают; все интерактивные элементы доступны и функциональны.

## Деплой
Файлы: `docker-compose.yml` (dev/проверка полного стека), `docker-compose.prod.yml`, `deploy/nginx/` (Dockerfile, `nginx.conf`, шаблоны, snippets), `deploy/minio/`, `deploy/backup/`, `deploy/deploy.sh`, `deploy/backup_db.sh`, `deploy/restore.sh`, `.env.example`, `.env.deploy.example`. Реальный деплой выполняется только после явного подтверждения пользователя.

**Локальный стек (dev).** `docker compose up -d --build` -> http://localhost:8088 (порт `NGINX_HTTP_PORT`; 8080 занят другим проектом). Проект compose называется `crm-dev`. Наружу открыт только nginx; backend :8000, asgi :8001, MinIO console :9001, Mailpit :8025 слушают только 127.0.0.1. Затем `docker compose exec backend python manage.py seed_demo` (миграции выполняются при старте backend). Остановка: `docker compose down` (с `-v` удалит данные). Фронт с HMR: `docker compose --profile ui up -d frontend` -> http://localhost:5173.

**Первичная установка на VPS** (Ubuntu 22.04+, Docker + compose plugin, открыты 80/443):
1. `git clone <repo> /opt/crm && cd /opt/crm && cp .env.example .env`, заполнить `.env` (секреты: `openssl rand -hex 32`). Обязательные: `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `FRONTEND_URL`, `SERVER_NAME`, `POSTGRES_PASSWORD`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, SMTP (`EMAIL_*`), `BACKUP_AGE_RECIPIENT`, `BACKUP_S3_*`. Пока нет сертификата: `SECURE_SSL_REDIRECT=false`.
2. `docker compose -f docker-compose.prod.yml up -d --build` (backend сам делает `migrate` и `collectstatic`; bucket создаёт `minio-init`).
3. Сертификат (DNS домена уже указывает на VPS; nginx работает в HTTP-режиме и отдаёт ACME-challenge):
   `docker compose -f docker-compose.prod.yml run --rm certbot certonly --webroot -w /var/www/certbot -d $SERVER_NAME --email $CERTBOT_EMAIL --agree-tos --no-eff-email`
   затем `SECURE_SSL_REDIRECT=true` в `.env` и `docker compose -f docker-compose.prod.yml up -d` (пересоздать backend) и `docker compose -f docker-compose.prod.yml restart nginx` - nginx при старте видит сертификат и включает HTTPS и редирект 80 -> 443. Продление: контейнер `certbot` проверяет дважды в сутки, nginx делает reload раз в 6 часов.
4. Суперпользователь: `docker compose -f docker-compose.prod.yml exec backend python manage.py createsuperuser`. `seed_demo` на проде не запускать.
5. Проверка: `curl https://$SERVER_NAME/api/v1/health/` -> `{"status":"ok",...}`.

**Обновление.** С рабочей машины: `cp .env.deploy.example .env.deploy` (DEPLOY_HOST/USER/PATH), затем `deploy/deploy.sh --backup` (бэкап, git pull, `up -d --build`, ожидание healthcheck всех сервисов, проверка `/api/v1/health/`, при ошибке - логи). `deploy/deploy.sh --dry-run` печатает команды. Вручную на сервере: `git pull && docker compose -f docker-compose.prod.yml up -d --build`.
**Откат.** `deploy/deploy.sh --rollback` (checkout на коммит, записанный перед обновлением в `.deploy_prev`, пересборка). Миграции назад автоматически не откатываются: если релиз содержал миграции, восстановите БД из бэкапа, сделанного `--backup`.

**Архитектура nginx.** Единственный публичный сервис. `/` - SPA (кэш ассетов 1 год, `index.html` no-cache), `/api/`, `/admin/` -> backend (gunicorn), `/ws/` -> asgi (uvicorn, Upgrade, таймаут 3600 с), `/static/` - volume с collectstatic. `X-Forwarded-For` перезаписывается (`$remote_addr`). `client_max_body_size` = `FILE_MAX_SIZE_MB + 5`. 413/429/502/503/504, сгенерированные самим nginx, отдаются JSON по контракту §0.2. Логин ограничен 10 запросов/мин на IP (burst 5). Access-лог `/ws/` без query string; uvicorn запущен с `--no-access-log` по той же причине. Медиа-каталога нет: все файлы идут через backend из MinIO.

**Бэкапы.** Контейнер `backup` (cron): 02:00 ежедневно `backup_db.sh` - `pg_dump -Fc`, проверка восстановления дампа во временную БД (счётчики `accounts_user`, `tasks_task`, `documents_document`), копия bucket MinIO, шифрование `age` (публичный ключ `BACKUP_AGE_RECIPIENT`), выгрузка в внешнее S3 (`BACKUP_S3_*`, rclone), ротация 14 daily + 8 weekly (воскресные копии). По воскресеньям 03:30 `backup_db.sh --verify-only` (restore-check, код возврата != 0 при ошибке). Приватный ключ age хранится ВНЕ сервера. Ключ: `age-keygen -o age-key.txt` (публичный ключ - в `.env`).
- Ручной бэкап: `docker compose -f docker-compose.prod.yml exec backup /scripts/backup_db.sh`
- Список копий: `docker compose -f docker-compose.prod.yml run --rm backup /scripts/restore.sh --list [--source remote]`
- Восстановление (остановите `backend asgi worker beat`): `docker compose -f docker-compose.prod.yml run --rm -v "$PWD/age-key.txt:/age-key.txt:ro" backup /scripts/restore.sh --identity /age-key.txt --source remote --backup latest --yes`. Для проверки без вреда: `--target-db crm_restored --target-bucket crm-files-restored` (`--yes` не нужен). Затем запустить сервисы.
- Копии на сервере лежат в volume `backups`; полноценной защитой считается только копия во внешнем S3.

**Мониторинг.** Логи контейнеров ротируются (json-file 10m x 5). Все сервисы с healthcheck: `docker compose -f docker-compose.prod.yml ps`. Для внешнего uptime-монитора (UptimeRobot, cron+curl) - `GET https://<домен>/api/v1/health/` (200, иначе 503). Для бэкапов можно задать `BACKUP_PING_URL` (healthchecks.io).

**Особенности.** Официальные образы MinIO недоступны (Docker Hub/quay), поэтому `deploy/minio/Dockerfile` берёт бинарник из `cgr.dev/chainguard/minio` и кладёт в alpine. CSP SPA дополнена `style-src 'self' 'unsafe-inline'` (библиотеки вставляют стили). Переменные `JWT_*`/`ORG_TIMEZONE` из infra.md backend не читает (значения заданы в коде).
