# Внутренние заявки (Internal Requests)

**Статус:** Planned · **Фаза:** Phase 1 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `requests`

## 1. Назначение

Любая внутренняя просьба (справка, пропуск, ремонт, канцтовары) по типизированной форме с SLA.

## 2. Бизнес-проблема

Сейчас есть только межотдельное поручение в виде задачи: без формы, согласования и SLA.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view, create | только своё |
| `department_head` | view, create, update, approve | свой отдел |
| `deputy_director` | view, update, approve | свой отдел |
| `director` | view, update, approve, export | вся организация |
| `operator` | view, update | свой отдел |
| `owner` | view, export | вся организация |

## 4. Функциональные требования

- конструктор типов (JSON-схема формы)
- маршрут согласования
- исполнение
- SLA и эскалация
- связь с задачей

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `RequestType` — Тип заявки с формой и маршрутом (`requests_requesttype`)
- `ServiceRequest` — Внутренняя заявка (`requests_servicerequest`)
- связанные: `Department`

## 7. Связи с другими модулями

- workflow
- tasks
- notifications
- itsm
- resources

## 8. Пользовательские сценарии

- Сотрудник подаёт заявку на справку с места работы, HR выполняет
- Заявка выше лимита уходит на согласование директору

## 9. Статусы и переходы

draft>submitted>approval>in_progress>done; approval>rejected; submitted,in_progress>cancelled

```mermaid
stateDiagram-v2
  draft --> submitted
  submitted --> approval
  approval --> in_progress
  in_progress --> done
  approval --> rejected
  submitted --> cancelled
  in_progress --> cancelled
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/request-types/` | список · `management.internal_requests.view` | planned |
| POST | `/api/v1/request-types/` | создать · `management.internal_requests.create` | planned |
| GET | `/api/v1/request-types/{id}/` | карточка · `management.internal_requests.view` | planned |
| PATCH | `/api/v1/request-types/{id}/` | изменить · `management.internal_requests.update` | planned |
| DELETE | `/api/v1/request-types/{id}/` | в архив (soft delete) · `management.internal_requests.archive` | planned |
| GET | `/api/v1/requests/` | список · `management.internal_requests.view` | planned |
| POST | `/api/v1/requests/` | создать · `management.internal_requests.create` | planned |
| GET | `/api/v1/requests/{id}/` | карточка · `management.internal_requests.view` | planned |
| PATCH | `/api/v1/requests/{id}/` | изменить · `management.internal_requests.update` | planned |
| DELETE | `/api/v1/requests/{id}/` | в архив (soft delete) · `management.internal_requests.archive` | planned |
| POST | `/api/v1/requests/{id}/submit/` | отправить · `management.internal_requests.create` | planned |
| POST | `/api/v1/requests/{id}/complete/` | выполнить · `management.internal_requests.update` | planned |
| POST | `/api/v1/requests/{id}/cancel/` | отменить свою · `management.internal_requests.create` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `management.internal_requests.view`, `management.internal_requests.create`, `management.internal_requests.update`, `management.internal_requests.approve`, `management.internal_requests.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `request_submitted`, `request_assigned`, `request_done`, `request_sla_breached`

## 13. Бизнес-правила

- форма фиксируется версией на момент подачи
- автор не согласует свою заявку

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 400 по data.<поле> при несоответствии схеме

## 15. Критерии приёмки

- [ ] новый тип заявки создаётся без изменения кода
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- правка типа не меняет поданные заявки
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
