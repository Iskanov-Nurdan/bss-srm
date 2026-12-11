# Бюджетирование (Budgeting)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `finance`

## 1. Назначение

Годовой бюджет по статьям и отделам, план-факт.

## 2. Бизнес-проблема

Расходы не сравниваются с планом.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `department_head` | view, create, update | свой отдел |
| `chief_accountant` | view, create, update, export | вся организация |
| `director` | view, approve, export | вся организация |
| `owner` | view, export | вся организация |

## 4. Функциональные требования

- версии
- помесячные строки
- согласование
- план-факт

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Budget` — Бюджет периода (`finance_budget`)
- связанные: `Company`, `Department`

## 7. Связи с другими модулями

- expenses
- procurement

## 8. Пользовательские сценарии

- Начальник готовит бюджет отдела

## 9. Статусы и переходы

draft>approval>approved>archived

```mermaid
stateDiagram-v2
  draft --> approval
  approval --> approved
  approved --> archived
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/budgets/` | список · `finance.budgeting.view` | planned |
| POST | `/api/v1/budgets/` | создать · `finance.budgeting.create` | planned |
| GET | `/api/v1/budgets/{id}/` | карточка · `finance.budgeting.view` | planned |
| PATCH | `/api/v1/budgets/{id}/` | изменить · `finance.budgeting.update` | planned |
| DELETE | `/api/v1/budgets/{id}/` | в архив (soft delete) · `finance.budgeting.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `finance.budgeting.view`, `finance.budgeting.create`, `finance.budgeting.update`, `finance.budgeting.approve`, `finance.budgeting.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- утверждённый меняется только новой версией

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] план-факт по статье и месяцу
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- начальник не видит бюджет другого отдела
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
