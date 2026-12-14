# Сверхурочные (Overtime)

**Статус:** Existing · **Фаза:** — · **Приоритет:** —

**Код:** `apps/timekeeping, OvertimePage.tsx`

## 1. Назначение

Заявки на переработку с согласованием.

## 2. Бизнес-проблема

Реализовано.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view, create | только своё |
| `department_head` | view, approve | свой отдел |
| `director` | view, approve, export | вся организация |

Это целевое распределение. Фактические права сегодня определяются 6 ролями и кодом (см. `docs/security/ACCESS_CONTROL.md`).

## 4. Функциональные требования

- (есть) заявка 15–720 минут, решение, отмена, учёт в табеле
- (нет) лимиты на месяц, коэффициенты по типу дня

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- существующие модели: `WorkSchedule`, `ScheduleAssignment`, `Shift`, `Checkpoint`, `AttendanceMark`, `TimesheetDay`, `TimesheetPeriod`, `OvertimeRequest`, `ShiftSwap`, `AbsenceRequest`, `VacationBalance`

## 7. Связи с другими модулями

- timesheets
- payroll

## 8. Пользовательские сценарии

- Сотрудник просит 2 часа, руководитель одобряет

## 9. Статусы и переходы

pending>approved|rejected|cancelled

```mermaid
stateDiagram-v2
  pending --> approved
  pending --> rejected
  pending --> cancelled
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/overtime/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/overtime/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/overtime/{pk}/decide/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/overtime/{pk}/cancel/` | см. `docs/api-contract.md` | есть |

## 11. Permissions

Существующие коды: `overtime.approve`

## 12. Уведомления

Существующие типы: `overtime_requested`, `overtime_decided`

## 13. Бизнес-правила

- в табель идут только одобренные

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 invalid_state, period_closed

## 15. Критерии приёмки

- [ ] сумма в табеле равна сумме одобренных
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- самосогласование запрещено
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
