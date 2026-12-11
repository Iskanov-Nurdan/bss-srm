# Движения (Stock Movements)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `resources`

## 1. Назначение

Приход, расход, перемещение.

## 2. Бизнес-проблема

Расхождения нельзя объяснить.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `operator` | view, create | свой филиал |
| `chief_accountant` | view, export | вся организация |

## 4. Функциональные требования

- типы движений
- основание

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `StockMovement` — Движение (`resources_stockmovement`)
- связанные: `Item`, `PurchaseOrder`, `Warehouse`

## 7. Связи с другими модулями

- warehouse
- purchase orders

## 8. Пользовательские сценарии

- Кладовщик выдаёт канцтовары отделу

## 9. Статусы и переходы

проведено (неизменяемо)

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/stock-movements/` | список · `resources.stock_movements.view` | planned |
| POST | `/api/v1/stock-movements/` | создать · `resources.stock_movements.create` | planned |
| GET | `/api/v1/stock-movements/{id}/` | карточка · `resources.stock_movements.view` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `resources.stock_movements.view`, `resources.stock_movements.create`, `resources.stock_movements.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- движения неизменяемы
- блокировка остатка при расходе
- исправление обратным движением

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 insufficient_stock

## 15. Критерии приёмки

- [ ] остаток не уходит в минус
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- параллельный расход последнего
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
