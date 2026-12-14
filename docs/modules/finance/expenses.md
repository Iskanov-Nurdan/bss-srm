# Расходы (Expenses)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `finance (Transaction direction=out; согласование через ServiceRequest типа expense)`

## 1. Назначение

Расходы с согласованием и документами.

## 2. Бизнес-проблема

Расходы без основания.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view, create | только своё |
| `department_head` | view, create, approve | свой отдел |
| `accountant` | view, create, update, export | своя компания |
| `chief_accountant` | view, create, update, approve, export | вся организация |
| `director` | view, approve, export | вся организация |
| `owner` | view, export | вся организация |

## 4. Функциональные требования

- заявка на расход
- лимиты
- чек во вложении
- оплата
- проводка

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- своих таблиц нет: finance (Transaction direction=out; согласование через ServiceRequest типа expense)

## 7. Связи с другими модулями

- workflow
- budgeting
- documents

## 8. Пользовательские сценарии

- Сотрудник просит оплатить расход, начальник и главбух согласуют

## 9. Статусы и переходы

draft>approval>approved>paid; approval>rejected

```mermaid
stateDiagram-v2
  draft --> approval
  approval --> approved
  approved --> paid
  approval --> rejected
```

## 10. API endpoints

Своих эндпоинтов нет: используются эндпоинты связанных модулей.

## 11. Permissions

Права наследуются от модуля-владельца данных; для экрана — `finance.expenses.view`.

## 12. Уведомления

Новые типы (planned): `expense_approval`, `expense_paid`

## 13. Бизнес-правила

- проводка только после согласования
- согласующий не инициатор

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 budget_exceeded (при жёстком лимите)

## 15. Критерии приёмки

- [ ] у каждой расходной проводки есть основание
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- изменить сумму после согласования нельзя
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403

## Открытые вопросы

- `OPEN QUESTION`: Пороги согласования расходов?
