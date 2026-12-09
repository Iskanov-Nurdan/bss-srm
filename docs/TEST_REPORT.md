# Отчёт о тестировании

Дата прогона: 2026-12-09. Окружение: Windows 11, Docker Desktop, dev-стек `crm-dev` (http://localhost:8088, профиль full), Chrome (системный) через playwright-core. Продовый код не менялся, коммитов нет.

## Итог: FAIL

Функциональные критерии ТЗ §14 выполняются, все автотесты зелёные. Итог FAIL из-за двух дефектов:

1. **BUG-1 [INFRA], критичный.** Скрипты бэкапа в поставляемом виде не работают (`createdb -d postgres`: у `createdb` нет такой опции). Дневной бэкап и `restore.sh` в новую БД падают, поэтому критерий §14 «Успешно проверено восстановление из резервной копии» в текущем состоянии репозитория не выполнен. С исправленной копией скриптов (в каталоге вне проекта) полный цикл бэкап → восстановление проходит.
2. **BUG-2 [FRONTEND]/[BACKEND], высокий.** Событие календаря нельзя создать с пустым полем «Место»: UI шлёт `location: null`, backend отвечает 400.

Остальные замечания (BUG-3, BUG-4 и наблюдения) не блокируют приёмку.

## Результаты команд

| Что | Команда | Результат |
|---|---|---|
| Backend pytest (PostgreSQL 16 + Redis 7 во временных контейнерах, образ `crm-backend:dev`, `config.settings.test`) | `pytest -p no:cacheprovider` | **424 passed** за 75,6 с (до моих тестов было 378; добавлено 46) |
| Backend ruff | `ruff check --no-cache .`, `ruff format --no-cache --check .` | All checks passed; 131 files already formatted |
| Frontend lint | `npm run lint` | без ошибок |
| Frontend сборка | `npm run build` (`tsc --noEmit && vite build`) | успешно |
| Frontend vitest | `npm test` | 11 файлов, **60 passed + 1 expected fail** (было 59; добавлено 2). Expected fail — тест на BUG-2 (`it.fails`) |
| E2E на живом стеке | `node frontend/e2e/run.mjs` | **16 из 17 сценариев пройдено**; единственный FAIL — BUG-2 |
| Бэкап и восстановление | см. раздел ниже | в поставляемом виде FAIL (BUG-1); с исправленной копией скриптов OK |

Временные контейнеры, сети и тома (`qa-*`) удалены. Данные, созданные E2E в dev-БД (задачи, документы, события с префиксом «E2E»), удалены через API (`frontend/e2e/cleanup.mjs`). Остались только побочные следы: записи аудита, история задач и уведомления демо-пользователей.

## Критерии приёмки ТЗ §14

| # | Критерий | Статус | Тесты |
|---|---|---|---|
| 1 | Три отдела созданы и доступны | PASS | `organizations/tests/test_seed.py`, `test_org_departments.py`; E2E: дашборд директора показывает IT, Бухгалтерию и Юристов |
| 2 | Руководитель управляет всеми отделами | PASS | `tests/test_access_matrix.py` (director: 200 на задачи и документы всех отделов), `test_reports.py`; E2E `login:director`, `reports:*` |
| 3 | Сотрудники видят только разрешённые задачи и документы | PASS | `test_tasks_api.py::test_visibility_matrix`, `::test_idor_on_all_task_subresources`, `test_documents.py::test_internal_and_department_visibility`; новые: `test_qa_acceptance.py::test_idor_*`; E2E `documents:idor-confidential-hidden-from-it-employee` |
| 4 | Создание, назначение, закрытие задач | PASS | `test_tasks_api.py`, `test_state_machine.py`; E2E `task:create-assign-start-review-return-complete` (создание в UI, взять в работу, на проверку, вернуть с причиной, снова на проверку, принять) и `kanban:drag-assigned-to-in_progress` |
| 5 | История изменений | PASS | `test_tasks_api.py::test_history_endpoint`, `test_ws_and_beat.py::test_task_history_immutable_three_levels`, `::test_audit_log_immutable_three_levels`; E2E: в истории задачи видна причина возврата |
| 6 | Дедлайны и уведомления | PASS | `test_ws_and_beat.py::test_deadline_reminders_*`, `::test_mark_overdue_*`, `test_notifications.py`; новые `test_qa_acceptance.py::test_notify_*` (получатели по всем 13 типам); E2E `task:comment-and-ws-notification` (счётчик колокольчика растёт по WebSocket без перезагрузки) |
| 7 | Документы: загрузка, скачивание, версии | PASS | `test_documents.py` (загрузка, версии, скачивание, лимиты, MIME); E2E `documents:upload-version-preview-download` (PDF v1+v2, предпросмотр, скачанный файл v2 совпадает), `documents:image-preview` |
| 8 | Календарь | PASS с замечанием | `test_calendar.py`; E2E `calendar:create-event-and-view` PASS. Событие без «Места» не создаётся: BUG-2 |
| 9 | Отчёты по отделам и сотрудникам | PASS | `test_reports.py` (метрики посчитаны вручную, права, неактивные); E2E `reports:view-and-export-xlsx-pdf-csv` |
| 10 | Экспорт XLSX и PDF | PASS | `test_reports.py::test_exports`, `::test_export_100_rows_under_10s`; E2E скачаны XLSX (5600 Б, сигнатура `PK`), PDF (16105 Б, `%PDF-`), CSV (791 Б) |
| 11 | Журнал действий | PASS | `test_audit_search_common.py`; E2E `audit:director-sees-log-and-employee-cannot` (сотрудник и наблюдатель получают 403) |
| 12 | Проверено восстановление из резервной копии | **FAIL** | Ручная проверка, BUG-1. С исправленной копией скриптов: восстановление в отдельную БД и bucket, счётчики совпали с живой БД |
| 13 | Пройдены тесты разграничения доступа | PASS | `test_access_matrix.py` (10 ролей), `test_qa_acceptance.py` (IDOR, эскалация привилегий, переходы), E2E IDOR |

Особое требование ТЗ §10 («обычный сотрудник не получает конфиденциальный документ изменением ID в URL») проверено на уровне API и UI: для зарплатного документа бухгалтерии и судебного документа юристов роли IT, соседний отдел, наблюдатель, заместитель и super_admin получают 404 на `GET /documents/{id}/`, `download`, `download?inline=true`, `download?version=<uuid>`, `access/`, `PATCH`, `DELETE`, `archive`, `POST versions/`. Ответ на скрытый документ совпадает с ответом на несуществующий UUID (код и текст), оракула существования нет. В UI прямая ссылка на скрытый документ показывает «не найден или недоступен», а в списке нет конфиденциальных документов.

## Эндпоинты контракта (79 REST + WebSocket)

Сопоставление выполнено по обращениям к путям в тестах и отдельно проверено по именам тестов. Колонка «Новые» — тесты, добавленные в этом прогоне (`backend/tests/test_qa_acceptance.py`).

| Группа | Эндпоинты | Статус | Тесты |
|---|---|---|---|
| Auth (1–7) | login, refresh, logout, me GET/PATCH, change-password, ws-ticket | PASS | `accounts/tests/test_auth.py`; новые: логин неактивного, самоповышение через `PATCH /auth/me/`; E2E: вход под 4 ролями, неверный пароль |
| Организация (8–11) | organization GET/PATCH, holidays GET/PUT | PASS | `organizations/tests/test_org_departments.py`, `test_auth.py` |
| Роли (12–13) | roles GET, PUT permissions | PASS | `accounts/tests/test_users.py`; новые: `test_non_admin_roles_cannot_manage_users_or_roles` |
| Отделы (14–17) | list, create, detail, patch | PASS | `test_org_departments.py` |
| Пользователи (18–30) | list, lookup, create, detail, patch, set-active, reset-password, access, stats, activity, avatar x3 | PASS | `test_users.py` (ранги, set-active, reset-password, аватар, throttle); новые: `test_director_cannot_touch_super_admin_in_any_way`, `test_director_cannot_assign_roles_or_create_privileged_users`, `test_self_escalation_denied`, `test_super_admin_cannot_deactivate_self_or_last_sa`, `test_avatar_upload_forbidden_for_foreign_user_png` |
| Задачи (31–49) | list, board, create, detail, patch, delete, assign, transition, comments x3, history, attachments x3, watchers x2, documents x2 | PASS | `test_tasks_api.py`, `test_state_machine.py`; новые: `test_assignee_cannot_complete_when_review_required`, `test_return_for_rework_requires_reason_and_restarts_work`, `test_deadline_change_requires_reason_and_is_recorded`, `test_done_task_is_frozen`, `test_stranger_and_observer_cannot_transition`, `test_task_create_idempotency_replay_header_conflict_and_isolation`, `test_task_attachment_idor_other_department` |
| Категории документов (50–54) | list, create, patch, access GET/PUT | PASS | `test_documents.py::test_categories_crud_and_counts`, `::test_category_access_get_put` |
| Документы (55–64) | list, upload, detail, patch, delete, versions, download, access GET/PUT, archive | PASS | `test_documents.py`; новые: `test_idor_payroll_all_endpoints_and_versions` (8 ролей), `test_idor_court_documents` (7 ролей), `test_idor_hidden_and_nonexistent_are_indistinguishable`, `test_idor_version_of_other_document_not_downloadable`, `test_idor_payroll_not_leaked_through_task_link_notifications_or_audit`, `test_unauthenticated_cannot_reach_documents_and_files` |
| Календарь (65–69) | list, create, detail, patch, delete | PASS, замечание BUG-2 | `test_calendar.py`; E2E |
| Уведомления (70–71) | list, read | PASS | `test_notifications.py`; новые: `test_notifications_are_private_to_recipient` |
| Dashboard и отчёты (72–76) | dashboard, overview, departments, employees, export | PASS | `test_reports.py` |
| Аудит и прочее (77–79) | audit, search, health | PASS | `test_audit_search_common.py`; smoke через nginx |
| WebSocket `/ws/notifications/` | подключение, события, изоляция отделов, `me.changed`, таймаут | PASS | `test_ws_and_beat.py`; E2E: уведомление пришло по WS |

### Пункт B6 (получатели уведомлений по типам)

Раньше был без тестов. Теперь каждый тип проверен на получателях, исключении автора, неактивных и изоляции отделов (файл `test_qa_acceptance.py`):

| Тип | Тест |
|---|---|
| `task_assigned` (исполнитель и соисполнители) | `test_notify_task_assigned_and_co_assignees` |
| `task_unassigned` | `test_notify_assign_reassign_unassigned` |
| `request_received` (начальник; нет сам себе; директор; фолбэк при неактивном head на заместителя) | `test_notify_request_received_recipients` |
| `task_deadline_changed` (исполнитель и соисполнители, не наблюдатели) | `test_notify_deadline_changed_recipients` |
| `task_comment` (участники без автора) | `test_notify_comment_participants_without_author` |
| `task_review_requested`, `task_returned`, `task_status_changed` | `test_notify_review_requested_and_returned_and_status_changed` |
| `task_deadline_soon`, `task_overdue` (включая неактивного исполнителя) | `test_notify_deadline_soon_and_overdue_recipients` |
| `document_uploaded` (internal и confidential, новая версия) | `test_notify_document_uploaded_audience_respects_access` |
| `event_invited`, `event_reminder` | `test_notify_event_invited_and_reminder` |

## E2E на живом стеке (http://localhost:8088)

Скрипты: `frontend/e2e/run.mjs` (сценарии), `lib.mjs`, `fixtures/make.mjs`, `cleanup.mjs`; зависимость `playwright-core` ставится в `frontend/e2e` (`npm i`). Запуск: `node run.mjs [фильтр]`. Результат последнего прогона — `frontend/e2e/last-run.json`. Скриншоты (desktop 1366 и mobile 375, 29 файлов) — `docs/screenshots/test/`.

| Сценарий | Результат |
|---|---|
| Вход директором, начальником IT, сотрудником IT, наблюдателем; состав меню по ролям | PASS |
| Неверный пароль; сотрудник по прямой ссылке на `/audit`, `/reports` | PASS |
| Задача: создание в UI, назначение, в работу, на проверку, возврат с причиной, снова на проверку, принять. Исполнителю не показана кнопка «Завершить» при требуемой проверке. История содержит причину | PASS |
| Комментарий; WS-уведомление исполнителю без перезагрузки | PASS |
| Kanban: перетаскивание карточки «Назначена» в «В работе» | PASS |
| Документ: загрузка, версия 2, предпросмотр PDF (встроенный просмотрщик Chrome), скачивание v2 | PASS |
| Документ-картинка: предпросмотр | PASS |
| Сотрудник IT не видит конфиденциальные документы (API и UI) | PASS |
| Календарь: создание события и показ в сетке | PASS |
| Календарь: событие без «Места» | **FAIL (BUG-2)** |
| Отчёты, экспорт XLSX/PDF/CSV; сотрудник получает 403 | PASS |
| Аудит: директор видит журнал, сотрудник и наблюдатель получают 403 | PASS |
| Наблюдатель: нет кнопки «Задача», `POST /tasks/` даёт 403 | PASS |
| Mobile 375: 8 ключевых страниц, горизонтального переполнения нет | PASS |

Консоль браузера: ошибок JS нет. Кроме них встречаются: 62 сообщения CSP (BUG-3), один HTTP 400 при создании события без места (BUG-2) и два ожидаемых HTTP 404 при IDOR-пробах сотрудником.

## Smoke через nginx (curl)

| Запрос | Результат |
|---|---|
| `GET /` | 200 `text/html` (SPA) |
| `GET /login` | 200 `text/html` |
| `GET /api/v1/health/` | 200 `application/json` |
| `GET /api/docs/` | 200 `text/html` |
| `POST /api/v1/auth/login/` с верными данными | 200, JSON с `access`, cookie `crm_refresh` (HttpOnly, SameSite=Strict, Path=/api/v1/auth/) |
| `POST /api/v1/auth/login/` с неверным паролем | 401 JSON `invalid_credentials` |
| `GET /api/v1/tasks/` без токена | 401 JSON `not_authenticated` |
| `POST /documents/upload/`, файл 60 МБ | 413, `Content-Type: application/json`, `{"error":{"code":"file_too_large",...}}` |
| 25 запросов логина подряд | первые принятые, остальные 429 JSON `{"error":{"code":"throttled",...}}` |
| `GET /ws/notifications/` без Upgrade | 404 `text/html` (обычный GET без заголовков WebSocket; сам WS проверен в E2E) |

Заголовки безопасности присутствуют: CSP, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Cross-Origin-Opener-Policy`. Все 10 контейнеров dev-стека `healthy`, кроме `backup` (у него нет healthcheck).

## Бэкап и восстановление

Проверка выполнена без вреда рабочим данным: бэкап снят с живой БД только на чтение (`pg_dump`, скрипт сам создаёт и удаляет временную БД `crm_restore_check_*`), результат лежал во временном томе; восстановление выполнялось в отдельные временные PostgreSQL и MinIO. Приватный ключ age создан одноразово и удалён.

1. Штатный запуск: `backup_db.sh` из образа `crm-backup:dev` (ключ age, `BACKUP_ENCRYPT=true`).

   ```
   [..] pg_dump crm
   [..] db.dump: 220K
   createdb: unrecognized option: d
   createdb: hint: Try "createdb --help" for more information.
   [..] ERROR: restore-check of fresh dump FAILED
   ```

   Причина: `deploy/backup_lib.sh:51` (`createdb -d postgres`), `:62` (`dropdb -d postgres`) и `deploy/restore.sh:76` (`createdb -d postgres`). В `createdb` версии 16.16 из образа опции `-d` нет, есть `--maintenance-db=`. Это BUG-1.
2. Копия скриптов в каталоге вне проекта с заменой на `--maintenance-db=postgres` (проект не менялся):
   - бэкап: restore-check `accounts_user restored=19 live=19`, `tasks_task 29/29`, `documents_document 10/10`; объекты MinIO 12 из 12; копия 284 КБ зашифрована age, `SHA256SUMS` и `MANIFEST` записаны;
   - `restore.sh --list` показывает копию;
   - восстановление в отдельную БД `crm_restored` и bucket `crm-files-restored` во временных PostgreSQL и MinIO: `accounts_user: 19`, `tasks_task: 29`, `documents_document: 10`, объектов 12, `restore OK`. Приложение (Django ORM) читает восстановленную БД: users 19, tasks 29, history 96, documents 10, versions 12;
   - неверный ключ age: код возврата 1 (но сообщение об ошибке вторичное, см. наблюдение 2);
   - цель = живая БД без `--yes`: отказ `target is the LIVE database/bucket`;
   - испорченный файл копии: `checksum mismatch`.
3. Внешнее S3 (`BACKUP_S3_*`) в dev не настроено: скрипт честно пишет «backup is NOT copied off-server». Выгрузку наружу и ротацию во внешнем S3 не проверял. Это зависит от реквизитов заказчика (docs/discussion.md, п. 4).
4. В dev-контейнере `crm-dev-backup-1` `BACKUP_AGE_RECIPIENT` пуст, поэтому ночной запуск (02:00 UTC) завершился бы ошибкой `BACKUP_AGE_RECIPIENT is empty`. В `/backups` копий нет, в логах контейнера следов ночного запуска нет (возможная причина: Docker Desktop не работал в это время; не выяснялось). Ручной запуск той же cron-команды пишет ошибку в логи корректно.

## Баги

### BUG-1 [INFRA] Скрипты бэкапа и восстановления неработоспособны (критичный)

- Файлы: `deploy/backup_lib.sh` (строки 51 и 62), `deploy/restore.sh` (строка 76).
- Шаги: `docker run --rm --network crm-dev_crm -v <том>:/backups -e POSTGRES_HOST=db -e POSTGRES_DB=crm -e POSTGRES_USER=crm -e POSTGRES_PASSWORD=crm_dev -e S3_ENDPOINT_URL=http://minio:9000 -e S3_ACCESS_KEY=... -e S3_SECRET_KEY=... -e BACKUP_ENCRYPT=true -e BACKUP_AGE_RECIPIENT=<age1...> crm-backup:dev /scripts/backup_db.sh`.
- Ожидание: бэкап создан, restore-check пройден (CLAUDE.md, раздел «Бэкапы»).
- Факт: `createdb: unrecognized option: d` и `ERROR: restore-check of fresh dump FAILED`, копия не создаётся. То же ломает `--verify-only` (воскресная проверка) и `restore.sh` с новой целевой БД (`--target-db crm_restored`).
- Исправление (для разработчика): `createdb --maintenance-db=postgres "$tmpdb"`, `dropdb --maintenance-db=postgres --if-exists "$tmpdb"`. Проверено на копии скриптов, см. раздел выше.
- Влияние: без исправления не выполняется критерий §14 «проверено восстановление» и нет ни одной копии на проде.

### BUG-2 [FRONTEND] (+ [BACKEND] позиция null) Событие календаря не создаётся с пустым «Местом» (высокий)

- Шаги: войти как `head.it@corp.kg`, `/calendar`, «Создать событие», ввести название, начало и окончание, поле «Место» оставить пустым, «Сохранить».
- Ожидание: событие создано (поле необязательное, в контракте для `location` обязательность не указана).
- Факт: тост «Проверьте введённые данные», под полем «Место» «Это поле не может быть пустым». Сетевой ответ: `400 {"error":{"code":"validation_error","details":{"location":["Это поле не может быть пустым."]}}}`.
- Причина: `frontend/src/features/calendar/EventDialog.tsx`, строка 112: `location: v.location.trim() || null`. Backend принимает `""` и отсутствие поля (201), но отклоняет `null` (проверено напрямую). Остальные null-поля (`department_id`, `remind_minutes_before`) backend принимает.
- Исправление: на фронте слать `""`; либо в сериализаторе backend разрешить `allow_null` для `location`.
- Тесты: E2E `calendar:create-event-without-location(BUG)` (FAIL), `frontend/src/test/calendar.event.test.tsx` (`it.fails`; после исправления снять `.fails`).

### BUG-3 [INFRA]/[FRONTEND] Inline-скрипт темы в `index.html` блокируется CSP (низкий)

- Шаги: открыть любую страницу SPA (http://localhost:8088/login) с консолью.
- Ожидание: консоль без ошибок, тема из `localStorage` применяется до отрисовки.
- Факт: на каждой загрузке `Executing inline script violates the following Content Security Policy directive 'default-src 'self''...`. Заголовок nginx: `Content-Security-Policy: default-src 'self'; ... style-src 'self' 'unsafe-inline'; ...` (без `script-src`). Скрипт в `<head>` (`localStorage.getItem("crm-theme")`) не выполняется. За прогон E2E 62 такие сообщения. Применяется ли тема позже средствами React, не проверял.
- Исправление: вынести скрипт в отдельный файл из `/` или добавить sha256-хеш в `script-src` (хеш указан в сообщении браузера).

### BUG-4 [BACKEND] Низкий: `Idempotency-Key` не проверяется на UUID

- Контракт §0.5: `Idempotency-Key: <uuid v4>`. Реализация (`apps/common/idempotency.py`, `KEY_RE = ^[A-Za-z0-9\-_]{8,64}$`) принимает любые строки 8–64 символов, например `not-a-uuid`. Безопасность не страдает, но расходится с контрактом. Отклоняются только символы вне набора (`bad key!` даёт 400).

### Наблюдения (не баги)

1. Dev-стек работает с `DJANGO_SETTINGS_MODULE=config.settings.dev` (`DEBUG=True`), поэтому неизвестный URL `/api/v1/nope/` отдаёт HTML-страницу Django со списком URL-ов. С `DEBUG=False` (проверено на `config.settings.test`) отдаётся JSON `{"error":{"code":"not_found",...}}`. На проде должно быть нормально, нужно лишь убедиться, что `DEBUG=False` в prod-настройках.
2. `restore.sh`: при ошибке расшифровки (`age -d` внутри `$(...)`) скрипт не останавливается на причине и падает позже на `pg_restore: could not open input file`. Код возврата ненулевой, но диагностика вводит в заблуждение.
3. Сотрудник IT видит `internal`-документы других отделов (демо: «Счета» бухгалтерии). Это соответствует решению (internal виден всем сотрудникам); категории конфиденциальных документов в справочнике видны, счётчик документов 0.
4. nginx ограничивает логин 10 запросами в минуту на IP (burst 5). Подряд идущие входы с одного адреса (например, автотесты) получают 429; в E2E входы разнесены и повторяются.

## Что добавлено

- `backend/tests/test_qa_acceptance.py` — 46 тестов: IDOR по документам (все маршруты, версии, 15 ролей), эскалация привилегий (директор против super_admin, выдача ролей, самоповышение, последний super_admin), переходы задач, получатели уведомлений по всем типам (B6), идемпотентность создания задачи (повтор, конфликт, изоляция по пользователю, формат ключа).
- `frontend/src/test/calendar.event.test.tsx` — 2 теста (один `it.fails` на BUG-2).
- `frontend/e2e/` — E2E-скрипты (`run.mjs`, `lib.mjs`, `fixtures/make.mjs`, `cleanup.mjs`, `explore.mjs`), `package.json`.
- `docs/screenshots/test/` — скриншоты desktop и mobile.

## Не проверено

- Выгрузка бэкапов во внешнее S3 и ротация там (нет реквизитов).
- Нагрузочные тесты Locust (`loadtest/`) не запускались: вне заданного объёма.
- Прод-конфигурация (`docker-compose.prod.yml`) и HTTPS не поднимались.
- Firefox, Edge и Safari не проверялись (только Chrome).
