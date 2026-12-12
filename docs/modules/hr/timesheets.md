# Табель (Timesheets)

**Статус:** Existing · **Фаза:** — · **Приоритет:** —

**Код:** `apps/timekeeping (calc.py, services.py), TimesheetPage.tsx`

## 1. Назначение

Учёт рабочего времени и закрытие месяца.

## 2. Бизнес-проблема

Реализовано; расчёт дня использует пояс организации, а смены — пояс филиала.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view | только своё |
| `department_head` | view, update, export | свой отдел |
| `director` | view, update, approve, export | вся организация |
| `observer` | view | свой отдел |
| `accountant` | view, export | вся организация |
| `chief_accountant` | view, approve, export | вся организация |

Это целевое распределение. Фактические права сегодня определяются 6 ролями и кодом (см. `docs/security/ACCESS_CONTROL.md`).

## 4. Функциональные требования

- (есть) расчёт дня, корректировки с причиной, ручные отметки, закрытие и открытие месяца, экспорт Excel
- (нет) формы бухгалтерии, подтверждение сотрудником

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- существующие модели: `WorkSchedule`, `ScheduleAssignment`, `Shift`, `Checkpoint`, `AttendanceMark`, `TimesheetDay`, `TimesheetPeriod`, `OvertimeRequest`, `ShiftSwap`, `AbsenceRequest`, `VacationBalance`

## 7. Связи с другими модулями

- shifts
- absences
- overtime
- payroll

## 8. Пользовательские сценарии

- Директор закрывает месяц, бухгалтерия берёт данные в расчёт

## 9. Статусы и переходы

период open>closed>open; день: scheduled, present, late, absent, day_off, holiday, incomplete, sick, vacation, excused, unpaid, trip

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/timesheet/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/timesheet/export/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/timesheet/recompute/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/timesheet/periods/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/timesheet/periods/{month}/close/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/timesheet/periods/{month}/reopen/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/timesheet/{user_id}/{day}/` | см. `docs/api-contract.md` | есть |
| PATCH | `/api/v1/timesheet/{user_id}/{day}/` | см. `docs/api-contract.md` | есть |

## 11. Permissions

Существующие коды: `timesheet.view`, `timesheet.manage`

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- корректированный вручную день не пересчитывается
- в закрытом месяце изменения запрещены

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 period_closed

## 15. Критерии приёмки

- [ ] часы табеля совпадают с расчётным листом
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- ночная смена на границе месяца
- филиал в другом поясе
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
