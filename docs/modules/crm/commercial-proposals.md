# Коммерческие предложения (Commercial Proposals)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `crm`

## 1. Назначение

КП из шаблона с согласованием скидок.

## 2. Бизнес-проблема

КП делают вручную.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `sales_manager` | view, create, update | свой филиал |
| `director` | view, approve | вся организация |
| `owner` | view | вся организация |

## 4. Функциональные требования

- версии
- PDF
- срок
- статусы

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Proposal` — Коммерческое предложение (`crm_proposal`)
- связанные: `Deal`, `Document`

## 7. Связи с другими модулями

- deals
- documents
- workflow

## 8. Пользовательские сценарии

- Менеджер отправляет КП клиенту

## 9. Статусы и переходы

draft>approval>sent>accepted|declined|expired

```mermaid
stateDiagram-v2
  draft --> approval
  approval --> sent
  sent --> accepted
  sent --> declined
  sent --> expired
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/proposals/` | список · `crm.commercial_proposals.view` | planned |
| POST | `/api/v1/proposals/` | создать · `crm.commercial_proposals.create` | planned |
| GET | `/api/v1/proposals/{id}/` | карточка · `crm.commercial_proposals.view` | planned |
| PATCH | `/api/v1/proposals/{id}/` | изменить · `crm.commercial_proposals.update` | planned |
| DELETE | `/api/v1/proposals/{id}/` | в архив (soft delete) · `crm.commercial_proposals.archive` | planned |
| POST | `/api/v1/proposals/{id}/send/` | отправить · `crm.commercial_proposals.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `crm.commercial_proposals.view`, `crm.commercial_proposals.create`, `crm.commercial_proposals.update`, `crm.commercial_proposals.approve`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `proposal_expiring`

## 13. Бизнес-правила

- отправленное КП не редактируется

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] PDF соответствует сохранённым суммам
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- изменение после отправки даёт 409
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
