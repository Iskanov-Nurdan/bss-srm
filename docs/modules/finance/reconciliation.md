# Сверка (Reconciliation)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `finance`

## 1. Назначение

Сопоставление выписки с операциями.

## 2. Бизнес-проблема

Расхождения с банком находят поздно.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `accountant` | view, create, update | своя компания |
| `chief_accountant` | view, create, update, approve | вся организация |

## 4. Функциональные требования

- импорт CSV/XLSX
- автоподбор
- ручное сопоставление
- акт

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `BankStatement` — Выписка для сверки (`finance_bankstatement`)
- связанные: `Document`, `FinAccount`

## 7. Связи с другими модулями

- transactions
- accounts

## 8. Пользовательские сценарии

- Бухгалтер импортирует выписку и подтверждает пары

## 9. Статусы и переходы

imported>reconciling>reconciled

```mermaid
stateDiagram-v2
  imported --> reconciling
  reconciling --> reconciled
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/bank-statements/` | список · `finance.reconciliation.view` | planned |
| POST | `/api/v1/bank-statements/` | создать · `finance.reconciliation.create` | planned |
| GET | `/api/v1/bank-statements/{id}/` | карточка · `finance.reconciliation.view` | planned |
| PATCH | `/api/v1/bank-statements/{id}/` | изменить · `finance.reconciliation.update` | planned |
| DELETE | `/api/v1/bank-statements/{id}/` | в архив (soft delete) · `finance.reconciliation.archive` | planned |
| POST | `/api/v1/bank-statements/{id}/match/` | сопоставить · `finance.reconciliation.update` | planned |
| POST | `/api/v1/bank-statements/{id}/close/` | закрыть · `finance.reconciliation.approve` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `finance.reconciliation.view`, `finance.reconciliation.create`, `finance.reconciliation.update`, `finance.reconciliation.approve`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- повторный импорт той же строки игнорируется по external_ref

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] закрытая сверка неизменяема
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- двойной импорт файла
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
