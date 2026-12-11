# Закупки (Procurement)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `resources`

## 1. Назначение

Заявка, согласование, заказ, приёмка, оплата.

## 2. Бизнес-проблема

Закупки без бюджета и контроля.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view, create | только своё |
| `department_head` | view, create, approve | свой отдел |
| `operator` | view, create, update | свой филиал |
| `chief_accountant` | view, approve | вся организация |
| `director` | view, approve, export | вся организация |
| `owner` | view, export | вся организация |

## 4. Функциональные требования

- заявка
- сравнение с бюджетом
- маршрут по сумме
- заказ
- частичная приёмка
- счёт

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `PurchaseRequest` — Заявка на закупку (`resources_purchaserequest`)
- `PurchaseOrder` — Заказ поставщику (`resources_purchaseorder`)
- связанные: `BudgetLine`, `Contract`, `Counterparty`, `Department`, `Invoice`

## 7. Связи с другими модулями

- budgeting
- counterparties
- finance
- warehouse
- workflow

## 8. Пользовательские сценарии

- Заявка на 10 компьютеров проходит три согласования и приходуется на склад

## 9. Статусы и переходы

заявка draft>approval>approved>ordering>received>closed; approval>rejected; >cancelled

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/purchase-requests/` | список · `resources.procurement.view` | planned |
| POST | `/api/v1/purchase-requests/` | создать · `resources.procurement.create` | planned |
| GET | `/api/v1/purchase-requests/{id}/` | карточка · `resources.procurement.view` | planned |
| PATCH | `/api/v1/purchase-requests/{id}/` | изменить · `resources.procurement.update` | planned |
| DELETE | `/api/v1/purchase-requests/{id}/` | в архив (soft delete) · `resources.procurement.archive` | planned |
| GET | `/api/v1/purchase-orders/` | список · `resources.procurement.view` | planned |
| POST | `/api/v1/purchase-orders/` | создать · `resources.procurement.create` | planned |
| GET | `/api/v1/purchase-orders/{id}/` | карточка · `resources.procurement.view` | planned |
| PATCH | `/api/v1/purchase-orders/{id}/` | изменить · `resources.procurement.update` | planned |
| DELETE | `/api/v1/purchase-orders/{id}/` | в архив (soft delete) · `resources.procurement.archive` | planned |
| POST | `/api/v1/purchase-requests/{id}/submit/` | на согласование · `resources.procurement.create` | planned |
| POST | `/api/v1/purchase-orders/{id}/receive/` | приёмка · `resources.procurement.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `resources.procurement.view`, `resources.procurement.create`, `resources.procurement.update`, `resources.procurement.approve`, `resources.procurement.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `purchase_approval`, `purchase_received`

## 13. Бизнес-правила

- заказ только по approved
- приёмка не больше заказанного
- согласующий не инициатор

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 over_receipt, budget_exceeded

## 15. Критерии приёмки

- [ ] приёмка создаёт движения и активы
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- повторная приёмка не дублирует приход
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403

## Открытые вопросы

- `OPEN QUESTION`: Пороги сумм и состав согласующих?
