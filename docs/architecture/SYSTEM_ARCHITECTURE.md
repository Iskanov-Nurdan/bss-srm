# Целевая архитектура BSC ONE

Статус: проект, ждёт согласования владельца. Решения с обоснованием — [`ADR/`](ADR/README.md).

## 1. Принципы

1. **Модульный монолит** на существующем стеке (ADR-001). Один деплой, одна БД, жёсткие границы модулей.
2. **Расширять, не переписывать.** Миграции expand → backfill → switch → contract.
3. **Deny by default.** Нет разрешения и области — нет доступа.
4. **API-first.** Контракт согласуется до кода.
5. **Одна сущность — один владелец.** Человек, контрагент, документ, договор, задача, платёж не дублируются.
6. **Деньги, оценки, аудит, история — неизменяемы**; исправление отдельной записью.

## 2. Слои

| Слой | Решение |
|---|---|
| Client | одна React SPA: staff-оболочка (существующий AppShell) и отдельная портальная оболочка с отдельным бандлом маршрутов; PWA для отметок и преподавателей |
| API | REST `/api/v1/` (внутренний), `/api/v1/portal/` (студенты, родители), `/api/v1/public/` (проверка сертификата, лид-форма), `/api/v1/integrations/` (webhooks); WebSocket `/ws/notifications/` |
| Authentication | существующий JWT+cookie; TOTP; приглашения портала; сервисные токены с одним правом для CI и интеграций |
| Authorization | разрешения + назначения ролей с областью + доступ на уровне записи (`security/ACCESS_CONTROL.md`) |
| Core Platform | common, accounts, directory, organizations, audit, notifications, documents, workflow, platform (outbox, нумерация, интеграции), search |
| Business Modules | tasks, projects, knowledge, comms, requests, calendar_events, facilities, hr, timekeeping, education, finance, legal, itsm, crm, operations, resources, analytics |
| Database | PostgreSQL 16, одна схема, префиксы по app (`DATABASE_ARCHITECTURE.md`) |
| Files | MinIO, приватный bucket; всё через `documents` |
| Background | Celery + Beat; очереди `default`, `notifications`, `reports`, `integrations` |
| Notifications | один сервис `notify()`; каналы in-app, WS, email, позже Telegram; настройки по типам |
| Integration | адаптеры в app `platform` + `<домен>/adapters/` (`INTEGRATION_ARCHITECTURE.md`) |
| Monitoring | структурные логи, трекинг ошибок, метрики, внешний uptime |
| Backup | существующий контейнер + контроль успеха и квартальная учебная проверка восстановления; цели RPO 24 ч, RTO 4 ч (`ASSUMPTION`, OQ-10) |

## 3. Правила зависимостей

```
business modules → core platform → common
```

- Core не импортирует бизнес-модули.
- Бизнес-модуль вызывает другой только через его `services.py` (команды) и `selectors.py` (чтение). Чужие модели можно использовать в FK, но не изменять напрямую.
- Реакции на чужие изменения — через доменные события (ADR-006).
- `analytics` читает только селекторы и события.
- Проверяется в CI инструментом import-linter.

Структура app (существующее соглашение, дополненное):

```
apps/<app>/ models.py services.py selectors.py permissions.py access.py
            serializers.py views.py urls.py events.py tasks.py tests/
```

## 4. Мультикомпания и филиалы

Одна `Organization`, внутри юрлица (`Company`) и филиалы (`Branch`) (ADR-002). Операционные записи несут `branch_id`, финансовые — `company_id`. Область доступа задаётся назначением роли. Это **не** multi-tenant SaaS.

## 5. Общие механизмы

| Механизм | Решение |
|---|---|
| RBAC и области | ADR-004 |
| Доступ к записи | `Model.objects.visible_to(user)` в каждом app |
| Audit Trail | существующий `AuditLog`; чтение конфиденциального тоже логируется |
| Soft delete, версии | ADR-011 |
| Workflow | ADR-007, `workflows/` |
| События | ADR-006 |
| Нумерация документов | `platform.NumberSequence` под блокировкой строки |
| Идемпотентность | существующий `Idempotency-Key`, обязателен для денег и зачислений |
| Конкурентность | `select_for_update` для денег и остатков, `lock_version` для редактируемых карточек, exclusion constraint для броней |

## 6. Нефункциональные цели (`ASSUMPTION`, подтвердить OQ-10)

100 пользователей персонала, до 2000 портальных аккаунтов (OQ-03), до 100 одновременных. p95 API ≤ 500 мс, отчёты ≤ 10 с или асинхронно. Доступность 99,5% в рабочее время. Один VPS 4 vCPU / 8–16 ГБ с вынесенными бэкапами; следующий шаг масштабирования — отдельный сервер БД, затем второй узел приложения (приложение уже без локального состояния).
