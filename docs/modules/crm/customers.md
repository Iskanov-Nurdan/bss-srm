# Клиенты (Customers)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `crm`

## 1. Назначение

Клиент с историей сделок, договоров, оплат.

## 2. Бизнес-проблема

Нет единой карточки.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `sales_manager` | view, create, update, export | свой филиал |
| `director` | view, export | вся организация |
| `accountant` | view | вся организация |
| `lawyer` | view | вся организация |
| `owner` | view, export | вся организация |

## 4. Функциональные требования

- карточка
- сегменты
- история

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Customer` — Клиент (`crm_customer`)
- связанные: `Counterparty`

## 7. Связи с другими модулями

- counterparties
- deals
- contracts
- finance

## 8. Пользовательские сценарии

- Менеджер смотрит историю перед звонком

## 9. Статусы и переходы

prospect>active>inactive

```mermaid
stateDiagram-v2
  prospect --> active
  active --> inactive
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/customers/` | список · `crm.customers.view` | planned |
| POST | `/api/v1/customers/` | создать · `crm.customers.create` | planned |
| GET | `/api/v1/customers/{id}/` | карточка · `crm.customers.view` | planned |
| PATCH | `/api/v1/customers/{id}/` | изменить · `crm.customers.update` | planned |
| DELETE | `/api/v1/customers/{id}/` | в архив (soft delete) · `crm.customers.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `crm.customers.view`, `crm.customers.create`, `crm.customers.update`, `crm.customers.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- реквизиты берутся из Counterparty

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] финансовые суммы видны только с правом finance
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- менеджер без finance не видит платежи
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
