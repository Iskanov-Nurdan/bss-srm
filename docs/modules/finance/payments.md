# Платежи (Payments)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `finance`

## 1. Назначение

Приём и выплата денег с распределением по счетам.

## 2. Бизнес-проблема

Риск двойного проведения.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `operator` | view, create | свой филиал |
| `accountant` | view, create, update | своя компания |
| `chief_accountant` | view, create, update, approve, export | вся организация |
| `student` | view | только своё |
| `guardian` | view | только своё |

## 4. Функциональные требования

- приём
- распределение
- квитанция
- отмена и сторно
- импорт из банка

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Payment` — Платёж (идемпотентен по external_ref) (`finance_payment`)
- связанные: `Company`, `Counterparty`, `FinAccount`

## 7. Связи с другими модулями

- invoices
- transactions
- cash

## 8. Пользовательские сценарии

- Кассир принимает оплату, счёт закрывается

## 9. Статусы и переходы

pending>posted>reversed; pending>cancelled

```mermaid
stateDiagram-v2
  pending --> posted
  posted --> reversed
  pending --> cancelled
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/payments/` | список · `finance.payments.view` | planned |
| POST | `/api/v1/payments/` | создать · `finance.payments.create` | planned |
| GET | `/api/v1/payments/{id}/` | карточка · `finance.payments.view` | planned |
| PATCH | `/api/v1/payments/{id}/` | изменить · `finance.payments.update` | planned |
| POST | `/api/v1/payments/{id}/post/` | провести · `finance.payments.approve` | planned |
| POST | `/api/v1/payments/{id}/reverse/` | сторно · `finance.payments.approve` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `finance.payments.view`, `finance.payments.create`, `finance.payments.update`, `finance.payments.approve`, `finance.payments.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `payment_received`

## 13. Бизнес-правила

- Idempotency-Key обязателен
- уникальность external_ref по счёту
- распределения не превышают сумму платежа и остаток счёта
- блокировка счёта при распределении

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 duplicate_payment, over_allocation, period_closed

## 15. Критерии приёмки

- [ ] двойное проведение невозможно на уровне БД
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- параллельное проведение одного платежа
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
