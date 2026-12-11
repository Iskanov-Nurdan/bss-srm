# Возвраты (Refunds)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `finance`

## 1. Назначение

Возврат оплаты с расчётом и согласованием.

## 2. Бизнес-проблема

Возвраты проводятся без следа.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `operator` | view, create | свой филиал |
| `education_manager` | view, create, approve | свой филиал |
| `chief_accountant` | view, approve, export | вся организация |
| `accountant` | view, update | вся организация |
| `director` | view, approve | вся организация |
| `guardian` | view | только своё |
| `owner` | view | вся организация |

## 4. Функциональные требования

- заявление
- расчёт неотработанной части
- согласование
- выплата

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Refund` — Возврат (`finance_refund`)
- связанные: `Enrollment`, `Payment`

## 7. Связи с другими модулями

- payments
- enrollments
- workflow

## 8. Пользовательские сценарии

- Представитель подаёт заявление, бухгалтерия выплачивает

## 9. Статусы и переходы

requested>approval>approved>paid; approval>rejected

```mermaid
stateDiagram-v2
  requested --> approval
  approval --> approved
  approved --> paid
  approval --> rejected
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/refunds/` | список · `education.refunds.view` | planned |
| POST | `/api/v1/refunds/` | создать · `education.refunds.create` | planned |
| GET | `/api/v1/refunds/{id}/` | карточка · `education.refunds.view` | planned |
| PATCH | `/api/v1/refunds/{id}/` | изменить · `education.refunds.update` | planned |
| DELETE | `/api/v1/refunds/{id}/` | в архив (soft delete) · `education.refunds.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.refunds.view`, `education.refunds.create`, `education.refunds.update`, `education.refunds.approve`, `education.refunds.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `refund_requested`, `refund_decided`, `refund_paid`

## 13. Бизнес-правила

- сумма возвратов не больше суммы платежа
- согласует не тот, кто принял платёж

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 refund_exceeds_payment

## 15. Критерии приёмки

- [ ] выплата создаёт проводку расхода
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- два параллельных возврата не превышают платёж
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403

## Открытые вопросы

- `OPEN QUESTION`: Формула расчёта возврата?
