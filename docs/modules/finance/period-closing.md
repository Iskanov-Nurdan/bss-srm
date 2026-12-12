# Закрытие периода (Financial Period Closing)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `finance`

## 1. Назначение

Запрет изменений после закрытия месяца.

## 2. Бизнес-проблема

Задние даты меняют отчётность.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `chief_accountant` | view, update, approve | вся организация |
| `director` | view, approve | вся организация |
| `accountant` | view | своя компания |
| `owner` | view | вся организация |

## 4. Функциональные требования

- чек-лист
- закрытие
- повторное открытие с причиной

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `FinancialPeriod` — Финансовый период компании (`finance_financialperiod`)
- связанные: `Company`

## 7. Связи с другими модулями

- transactions
- payroll
- timesheets

## 8. Пользовательские сценарии

- Главбух закрывает месяц

## 9. Статусы и переходы

open>closing>closed>open

```mermaid
stateDiagram-v2
  open --> closing
  closing --> closed
  closed --> open
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/financial-periods/` | список · `finance.period_closing.view` | planned |
| POST | `/api/v1/financial-periods/` | создать · `finance.period_closing.create` | planned |
| GET | `/api/v1/financial-periods/{id}/` | карточка · `finance.period_closing.view` | planned |
| PATCH | `/api/v1/financial-periods/{id}/` | изменить · `finance.period_closing.update` | planned |
| POST | `/api/v1/financial-periods/{id}/close/` | закрыть · `finance.period_closing.approve` | planned |
| POST | `/api/v1/financial-periods/{id}/reopen/` | открыть · `finance.period_closing.approve` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `finance.period_closing.view`, `finance.period_closing.update`, `finance.period_closing.approve`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `period_closed`

## 13. Бизнес-правила

- нельзя закрыть с черновиками и открытыми кассовыми сменами
- повторное открытие только директор и главбух

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 period_has_drafts

## 15. Критерии приёмки

- [ ] после закрытия все мутации отклоняются
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- проводка в закрытый период
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
