# Счета на оплату (Invoices)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `finance`

## 1. Назначение

Начисления студентам и клиентам, входящие счета поставщиков.

## 2. Бизнес-проблема

Дебиторка не ведётся.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `accountant` | view, create, update, export | своя компания |
| `chief_accountant` | view, create, update, archive, approve, export | вся организация |
| `operator` | view, create | свой филиал |
| `student` | view | только своё |
| `guardian` | view | только своё |

## 4. Функциональные требования

- строки
- скидки
- выставление
- аннулирование
- PDF
- просрочка

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Invoice` — Счёт на оплату (`finance_invoice`)
- связанные: `Company`, `Contract`, `Counterparty`, `Student`

## 7. Связи с другими модулями

- enrollments
- contracts
- payments

## 8. Пользовательские сценарии

- Система ежемесячно выставляет счета по зачислениям

## 9. Статусы и переходы

draft>issued>partially_paid>paid; issued,partially_paid>overdue; draft,issued>void

```mermaid
stateDiagram-v2
  draft --> issued
  issued --> partially_paid
  partially_paid --> paid
  issued --> overdue
  partially_paid --> overdue
  draft --> void
  issued --> void
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/invoices/` | список · `finance.invoices.view` | planned |
| POST | `/api/v1/invoices/` | создать · `finance.invoices.create` | planned |
| GET | `/api/v1/invoices/{id}/` | карточка · `finance.invoices.view` | planned |
| PATCH | `/api/v1/invoices/{id}/` | изменить · `finance.invoices.update` | planned |
| DELETE | `/api/v1/invoices/{id}/` | в архив (soft delete) · `finance.invoices.archive` | planned |
| POST | `/api/v1/invoices/{id}/issue/` | выставить · `finance.invoices.update` | planned |
| POST | `/api/v1/invoices/{id}/void/` | аннулировать · `finance.invoices.approve` | planned |
| GET | `/api/v1/invoices/{id}/pdf/` | PDF · `finance.invoices.view` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `finance.invoices.view`, `finance.invoices.create`, `finance.invoices.update`, `finance.invoices.archive`, `finance.invoices.approve`, `finance.invoices.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `invoice_issued`, `invoice_overdue`

## 13. Бизнес-правила

- выставленный счёт не редактируется
- нумерация по компании и году без повторов

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 invoice_has_payments

## 15. Критерии приёмки

- [ ] ежемесячная генерация идемпотентна
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- повторный запуск генерации не дублирует счета
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
