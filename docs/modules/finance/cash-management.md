# Касса (Cash Management)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `finance`

## 1. Назначение

Кассовые смены и сверка наличных.

## 2. Бизнес-проблема

Недостачи не фиксируются.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `operator` | view, create, update | свой филиал |
| `accountant` | view, export | своя компания |
| `chief_accountant` | view, approve, export | вся организация |

## 4. Функциональные требования

- открытие и закрытие смены
- пересчёт
- расхождение с причиной

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `CashSession` — Кассовая смена (`finance_cashsession`)
- связанные: `FinAccount`

## 7. Связи с другими модулями

- payments
- accounts

## 8. Пользовательские сценарии

- Кассир закрывает смену и вводит фактическую сумму

## 9. Статусы и переходы

open>closed

```mermaid
stateDiagram-v2
  open --> closed
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/cash-sessions/` | список · `finance.cash_management.view` | planned |
| POST | `/api/v1/cash-sessions/` | создать · `finance.cash_management.create` | planned |
| GET | `/api/v1/cash-sessions/{id}/` | карточка · `finance.cash_management.view` | planned |
| PATCH | `/api/v1/cash-sessions/{id}/` | изменить · `finance.cash_management.update` | planned |
| POST | `/api/v1/cash-sessions/{id}/close/` | закрыть · `finance.cash_management.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `finance.cash_management.view`, `finance.cash_management.create`, `finance.cash_management.update`, `finance.cash_management.approve`, `finance.cash_management.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `cash_difference`

## 13. Бизнес-правила

- одна открытая смена на кассу
- наличный платёж только в открытую смену

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 cash_session_closed

## 15. Критерии приёмки

- [ ] ожидаемая сумма считается системой
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- две параллельные смены невозможны
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
