# Обращения (IT Tickets)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `itsm`

## 1. Назначение

Жизненный цикл обращения.

## 2. Бизнес-проблема

Нет истории и ответственных.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view, create | только своё |
| `it_admin` | view, create, update, archive, export | вся организация |
| `department_head` | view | свой отдел |
| `developer` | view, update | только своё |

## 4. Функциональные требования

- приоритет
- назначение
- комментарии (в том числе внутренние)
- эскалация
- оценка

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Ticket` — IT-обращение (`itsm_ticket`)
- связанные: `Asset`

## 7. Связи с другими модулями

- assets
- incidents
- notifications

## 8. Пользовательские сценарии

- Админ берёт обращение и решает

## 9. Статусы и переходы

new>triaged>in_progress>waiting_user>in_progress>resolved>closed; resolved>in_progress; new>cancelled

```mermaid
stateDiagram-v2
  new --> triaged
  triaged --> in_progress
  in_progress --> waiting_user
  waiting_user --> in_progress
  in_progress --> resolved
  resolved --> closed
  resolved --> in_progress
  new --> cancelled
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/tickets/` | список · `itsm.tickets.view` | planned |
| POST | `/api/v1/tickets/` | создать · `itsm.tickets.create` | planned |
| GET | `/api/v1/tickets/{id}/` | карточка · `itsm.tickets.view` | planned |
| PATCH | `/api/v1/tickets/{id}/` | изменить · `itsm.tickets.update` | planned |
| DELETE | `/api/v1/tickets/{id}/` | в архив (soft delete) · `itsm.tickets.archive` | planned |
| POST | `/api/v1/tickets/{id}/transition/` | статус · `itsm.tickets.update` | planned |
| POST | `/api/v1/tickets/{id}/comments/` | комментарий · `itsm.tickets.view` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `itsm.tickets.view`, `itsm.tickets.create`, `itsm.tickets.update`, `itsm.tickets.archive`, `itsm.tickets.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `ticket_assigned`, `ticket_replied`, `ticket_resolved`, `ticket_sla_breached`

## 13. Бизнес-правила

- внутренние комментарии не видны автору
- авто-закрытие через 5 дней после resolved

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] SLA считается по рабочим часам
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- автор не получает internal-комментарии через API
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
