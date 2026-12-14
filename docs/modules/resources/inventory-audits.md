# Инвентаризации (Inventory Audits)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `resources`

## 1. Назначение

Пересчёт и акт расхождений.

## 2. Бизнес-проблема

Фактические остатки не сверяются.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `operator` | view, create, update | свой филиал |
| `chief_accountant` | view, approve | вся организация |
| `director` | view, approve | вся организация |
| `owner` | view | вся организация |

## 4. Функциональные требования

- план
- ввод факта с телефона
- расхождения
- корректировки

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `InventoryAudit` — Инвентаризация (`resources_inventoryaudit`)
- связанные: `Warehouse`

## 7. Связи с другими модулями

- stock
- assets

## 8. Пользовательские сценарии

- Раз в полгода комиссия пересчитывает склад

## 9. Статусы и переходы

planned>counting>review>approved; >cancelled

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/inventory-audits/` | список · `resources.inventory_audits.view` | planned |
| POST | `/api/v1/inventory-audits/` | создать · `resources.inventory_audits.create` | planned |
| GET | `/api/v1/inventory-audits/{id}/` | карточка · `resources.inventory_audits.view` | planned |
| PATCH | `/api/v1/inventory-audits/{id}/` | изменить · `resources.inventory_audits.update` | planned |
| DELETE | `/api/v1/inventory-audits/{id}/` | в архив (soft delete) · `resources.inventory_audits.archive` | planned |
| POST | `/api/v1/inventory-audits/{id}/approve/` | утвердить · `resources.inventory_audits.approve` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `resources.inventory_audits.view`, `resources.inventory_audits.create`, `resources.inventory_audits.update`, `resources.inventory_audits.approve`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- корректирующие движения только после утверждения

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] расхождения объяснены
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- движения во время пересчёта учитываются на дату фиксации
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
