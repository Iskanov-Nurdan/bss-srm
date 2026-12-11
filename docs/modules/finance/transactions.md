# Операции (Transactions)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `finance`

## 1. Назначение

Единый неизменяемый реестр движения денег.

## 2. Бизнес-проблема

Нет источника правды по деньгам.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `accountant` | view, create, update | своя компания |
| `chief_accountant` | view, create, update, approve, export | вся организация |
| `director` | view, export | вся организация |
| `owner` | view, export | вся организация |

## 4. Функциональные требования

- черновик
- проведение
- сторно
- перевод между счетами
- статьи

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Transaction` — Проводка по счёту, после проведения неизменяема (`finance_transaction`)
- `FinCategory` — Статья доходов и расходов (`finance_fincategory`)
- связанные: `Company`, `Counterparty`, `FinAccount`, `Payment`

## 7. Связи с другими модулями

- accounts
- payments
- periods

## 8. Пользовательские сценарии

- Бухгалтер сторнирует ошибочную проводку

## 9. Статусы и переходы

draft>posted>reversed

```mermaid
stateDiagram-v2
  draft --> posted
  posted --> reversed
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/transactions/` | список · `finance.transactions.view` | planned |
| POST | `/api/v1/transactions/` | создать · `finance.transactions.create` | planned |
| GET | `/api/v1/transactions/{id}/` | карточка · `finance.transactions.view` | planned |
| PATCH | `/api/v1/transactions/{id}/` | изменить · `finance.transactions.update` | planned |
| GET | `/api/v1/fin-categories/` | список · `finance.transactions.view` | planned |
| POST | `/api/v1/fin-categories/` | создать · `finance.transactions.create` | planned |
| GET | `/api/v1/fin-categories/{id}/` | карточка · `finance.transactions.view` | planned |
| PATCH | `/api/v1/fin-categories/{id}/` | изменить · `finance.transactions.update` | planned |
| DELETE | `/api/v1/fin-categories/{id}/` | в архив (soft delete) · `finance.transactions.archive` | planned |
| POST | `/api/v1/transactions/{id}/post/` | провести · `finance.transactions.approve` | planned |
| POST | `/api/v1/transactions/{id}/reverse/` | сторно · `finance.transactions.approve` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `finance.transactions.view`, `finance.transactions.create`, `finance.transactions.update`, `finance.transactions.approve`, `finance.transactions.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- posted не редактируется и не удаляется (триггер БД)
- исправление только сторно
- в закрытом периоде запрещено

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 period_closed, already_reversed, immutable_record

## 15. Критерии приёмки

- [ ] изменить проведённую операцию нельзя ни через API, ни через ORM
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- прямой UPDATE отклоняется триггером
- двойное сторно
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
