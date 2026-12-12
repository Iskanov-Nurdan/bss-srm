# Отчёт: CORE-04 — движок согласований (backend)

Ветка `feat/core-workflow` (worktree `../crm-wt-fa`). Основа: `feat/core-events` (CORE-05/09) + merge `feat/bsc-one-foundation` (конфликтов не было). Push/merge/деплой не выполнялись.

## Сделано

App `apps/workflow` (label `workflow`), вертикальный срез по `WORKFLOW_ENGINE.md`/ADR-007:
- **Определения**: JSON в `apps/workflow/specs/*.json`, версионируются (`unique(code, version)`), валидируются (`definitions.validate_spec`), загружаются идемпотентно по `post_migrate`; опубликованную версию с другим содержимым загрузить нельзя (нужно поднять `version`). Экземпляр идёт по версии, с которой начался.
- **Модели**: `WorkflowDefinition`, `WorkflowInstance` (partial unique: один running на объект+процесс), `WorkflowStep` (снимок шага, `due_at`, `remind_sent_at`, `overdue_notified_at`, `escalated_at`), `WorkflowAssignee` (решение, комментарий, `is_escalation`), `WorkflowEvent` — неизменяемая история (модель + QuerySet + триггер PostgreSQL, миграция 0002).
- **Условия** (`conditions.py`): только декларативные `eq/ne/gt/gte/lt/lte/in`, `all/any/not`; пороги `LIMIT_*` берутся из `settings.WORKFLOW_LIMITS` (значения владельцем не названы, OQ-09 — по умолчанию не заданы, условие падает явно, экземпляр `failed`).
- **Согласующие** (`approvers.py`): правила `department_manager` (цепочка head → head-ы отдела → замы → директора, пустой уровень сменяется следующим), `role`, `user_field`, `explicit`. Инициатор исключается всегда; в согласующие попадают только те, у кого `management.approvals.approve` действует в области экземпляра (`has_perm_in`).
- **Сервисы** (`services.py`): `start()` (только внутри транзакции), `decide()`, `cancel()`, `check_deadlines()`. Мутации под `select_for_update` на экземпляре. Режимы шага `any`/`all`. Итог: `approved/rejected/returned/cancelled/failed`; обработчик `register_handler()` в той же транзакции + событие outbox `workflow.instance.<status>` (из CORE-05).
- **Сроки и эскалация**: beat `workflow.check_deadlines` каждые 5 мин: напоминание за 25% срока, `approval_overdue` после срока, однократная эскалация (`escalate_to` добавляет согласующих, решение любого закрывает шаг); `escalated_at` исключает повтор.
- **Уведомления** через `notify()` внутри транзакции с `dedup_key`: `approval_requested`, `approval_decided`, `approval_overdue`, `approval_escalated`. Аудит `workflow.*`.
- **API** (контракт §17): `GET /approvals/?tab=pending|decided`, `GET /approvals/{step_id}/`, `POST /approvals/{step_id}/decide/` (`approve|reject|return`, комментарий обязателен для reject/return, `Idempotency-Key` воспроизводит ответ).
- **Правила**: инициатор → 403; чужое/невидимое → 404; видимое без права или без назначения → 403; повторное решение и закрытый шаг → 409 `invalid_state`. Видимость карточки: инициатор, согласующий, руководитель области (`has_perm_in(view)` + область видимости); сотрудник видит только своё.
- **Права**: `management.approvals.view` (все штатные, кроме observer), `.approve` (director, deputy, head), `.update` (super_admin, director) — `catalog.py` + миграция `accounts/0020_workflow_permissions.py` (зависит от `0011_seed_identity_permissions`, как просили).

## Выбор пилота

Определение `document_approval` v1 (head → director при `is_confidential`) лежит в репозитории, **модуль документов не менялся**. Причина: минимальный риск — нулевой диф в `documents`, отсутствия не тронуты, а определение при этом реально исполняется и проверено тестом (`test_pilot_document_approval_definition`). Подключить документы позже = вызвать `workflow.start()` при «на согласование» и подписаться на `workflow.instance.approved` (outbox); ни обработчиков, ни шагов домена в пилоте нет.

## Проверено

Изолированно (`crm_fa`, свой Redis, `docker run`):
- `ruff check`, `ruff format --check`, `makemigrations --check` — чисто.
- Тесты `apps/workflow`: 40 (ветвление условий, `any`/`all`, фолбэк уровня, `failed` при отсутствии согласующих, эскалация по сроку + однократность + решение эскалированного, напоминание без повтора, повтор решения 409, self-approval 403, чужая область 404, область назначения роли, откат транзакции `start`, откат решения при падении обработчика, отзыв, неизменяемость истории включая триггер, идемпотентный replay, портальная учётка, число запросов списка не растёт).
- Полный `pytest`: **592 passed, 1 skipped** (skip — тест Sentry без SDK в образе). ruff и `makemigrations --check` чисто.

## Изменения вне app (для слияния)

- `config/settings/base.py`: `INSTALLED_APPS` + beat `workflow-deadlines`. `config/urls.py`: одна строка `include("apps.workflow.urls")`.
- `apps/audit/actions.py`: `workflow.*` и тип `workflow` (нужно для `audit.log`).
- `apps/notifications/models.py` + миграция `0004_approval_notification_types` (4 типа; `EMAIL_TYPES` — requested/decided/escalated).
- `apps/accounts/catalog.py`, миграция `0020`. **Тесты accounts/audit с жёсткими счётчиками**: `test_auth.py` (26→29 прав директора), `test_users.py` (27→30 ×2), `test_audit_search_common.py` (типов аудита 20→21). При слиянии с вашими новыми разрешениями эти числа конфликтуют: пересчитайте суммарно.
- Миграция `notifications/0004` и `accounts/0020` могут пересечься по номерам с вашими: поправьте зависимости при слиянии.

## Не сделано / допущения

- Делегирование (`Delegation`) — не требовалось. Замещение отсутствует: без него работает эскалация.
- Сроки в календарных часах, не рабочих (`ASSUMPTION`; рабочее время подключается через `organizations.working_time` отдельно).
- Нет REST для запуска/отзыва и CRUD определений (запуск — сервис домена; в `approvals.md` эти эндпоинты были «planned»). Отзыв реализован сервисом `cancel()` и протестирован.
- Приказ «изменение объекта после отправки отменяет экземпляр» — зона домена (вызвать `cancel()`), в движок не вшито.
- Роли `lawyer`, `chief_accountant` и т.п. в каталоге нет, поэтому процессы из `APPROVAL_MATRIX` с ними не заведены.
- Frontend не делался; E2E и UI QA не применимы.
- Не проверено: конкурентные решения двух согласующих в параллельных транзакциях (опирается на `select_for_update`, отдельного многопоточного теста нет).

## Вопросы

1. Нужен ли employee-инициатору отзыв через API (`POST /approvals/{id}/cancel/`)? Сейчас только сервис.
2. Роль «главбух/юрист» — отдельные роли каталога или назначения `RoleAssignment` с областью? От этого зависит правило `role` в договорных процессах.
3. Пороги `L1/L2` (OQ-09) нужны владельцем, чтобы завести `expense_approval`.
