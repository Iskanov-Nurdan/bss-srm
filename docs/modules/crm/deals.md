# Сделки (Deals)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `crm`

## 1. Назначение

Сделки по этапам воронки.

## 2. Бизнес-проблема

Прогноз продаж невозможен.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `sales_manager` | view, create, update, export | свой филиал |
| `operator` | view | свой филиал |
| `director` | view, export | вся организация |
| `owner` | view, export | вся организация |

## 4. Функциональные требования

- сумма
- этап
- Kanban
- причина проигрыша
- передача в зачисление

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Deal` — Сделка (`crm_deal`)
- связанные: `Course`, `Customer`, `Pipeline`, `PipelineStage`

## 7. Связи с другими модулями

- pipeline
- proposals
- enrollments

## 8. Пользовательские сценарии

- Сделка выиграна — создаётся студент и зачисление

## 9. Статусы и переходы

этапы воронки; финальные won и lost

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/deals/` | список · `crm.deals.view` | planned |
| POST | `/api/v1/deals/` | создать · `crm.deals.create` | planned |
| GET | `/api/v1/deals/{id}/` | карточка · `crm.deals.view` | planned |
| PATCH | `/api/v1/deals/{id}/` | изменить · `crm.deals.update` | planned |
| DELETE | `/api/v1/deals/{id}/` | в архив (soft delete) · `crm.deals.archive` | planned |
| POST | `/api/v1/deals/{id}/move/` | этап · `crm.deals.update` | planned |
| POST | `/api/v1/deals/{id}/win/` | выиграть · `crm.deals.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `crm.deals.view`, `crm.deals.create`, `crm.deals.update`, `crm.deals.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `deal_won`, `deal_stale`

## 13. Бизнес-правила

- optimistic lock при перетаскивании

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 version_conflict

## 15. Критерии приёмки

- [ ] Deal.win идемпотентен
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- два менеджера двигают одну сделку
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
