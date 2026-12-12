# Зарплата (Payroll)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `finance`

## 1. Назначение

Начисления по табелю: ставка × отработанное + сверхурочные + премии − штрафы − авансы. KGS, без налогов (решение от 2026-12-10).

## 2. Бизнес-проблема

Зарплата считается в таблицах.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `accountant` | view, create, update | своя компания |
| `chief_accountant` | view, create, update, approve, export | вся организация |
| `director` | view, approve | вся организация |
| `employee` | view | только своё |
| `owner` | view | вся организация |

## 4. Функциональные требования

- расчёт по закрытому месяцу
- расчётные листы
- штрафы
- апелляции
- выплата

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `PayrollRun` — Расчёт зарплаты за закрытый месяц (`finance_payrollrun`)
- `Penalty` — Штраф или удержание (`finance_penalty`)
- `Appeal` — Апелляция на штраф или день табеля (`finance_appeal`)
- связанные: `Company`, `Employment`, `Payslip`

## 7. Связи с другими модулями

- timesheets
- hr/payroll-data
- advances
- payments

## 8. Пользовательские сценарии

- Бухгалтер считает месяц, директор утверждает, сотрудник видит лист

## 9. Статусы и переходы

draft>approval>approved>paid; draft,approval>cancelled

```mermaid
stateDiagram-v2
  draft --> approval
  approval --> approved
  approved --> paid
  draft --> cancelled
  approval --> cancelled
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/payroll-runs/` | список · `finance.payroll.view` | planned |
| POST | `/api/v1/payroll-runs/` | создать · `finance.payroll.create` | planned |
| GET | `/api/v1/payroll-runs/{id}/` | карточка · `finance.payroll.view` | planned |
| PATCH | `/api/v1/payroll-runs/{id}/` | изменить · `finance.payroll.update` | planned |
| GET | `/api/v1/penalties/` | список · `finance.payroll.view` | planned |
| POST | `/api/v1/penalties/` | создать · `finance.payroll.create` | planned |
| GET | `/api/v1/penalties/{id}/` | карточка · `finance.payroll.view` | planned |
| PATCH | `/api/v1/penalties/{id}/` | изменить · `finance.payroll.update` | planned |
| DELETE | `/api/v1/penalties/{id}/` | в архив (soft delete) · `finance.payroll.archive` | planned |
| GET | `/api/v1/appeals/` | список · `finance.payroll.view` | planned |
| POST | `/api/v1/appeals/` | создать · `finance.payroll.create` | planned |
| GET | `/api/v1/appeals/{id}/` | карточка · `finance.payroll.view` | planned |
| PATCH | `/api/v1/appeals/{id}/` | изменить · `finance.payroll.update` | planned |
| DELETE | `/api/v1/appeals/{id}/` | в архив (soft delete) · `finance.payroll.archive` | planned |
| POST | `/api/v1/payroll-runs/{id}/calculate/` | пересчитать черновик · `finance.payroll.update` | planned |
| POST | `/api/v1/payroll-runs/{id}/approve/` | утвердить · `finance.payroll.approve` | planned |
| GET | `/api/v1/payslips/mine/` | мои листы · `finance.payroll.view` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `finance.payroll.view`, `finance.payroll.create`, `finance.payroll.update`, `finance.payroll.approve`, `finance.payroll.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `payslip_ready`, `penalty_issued`, `appeal_decided`

## 13. Бизнес-правила

- только по закрытому табелю
- approved неизменяем
- расчёт хранит входные данные

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 timesheet_not_closed, run_exists

## 15. Критерии приёмки

- [ ] пересчёт черновика детерминирован
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- открытие табеля после утверждения запрещено или помечает расчёт
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403

## Открытые вопросы

- `OPEN QUESTION`: Нужны ли налоги и соцотчисления позже? Коэффициент сверхурочных 1.5?
