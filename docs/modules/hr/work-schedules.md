# Графики работы (Work Schedules)

**Статус:** Existing · **Фаза:** — · **Приоритет:** —

**Код:** `apps/timekeeping, frontend/src/features/workforce/SchedulesPage.tsx`

## 1. Назначение

Шаблоны недельных и сменных графиков и их назначение.

## 2. Бизнес-проблема

Реализовано в фазе 1.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view | только своё |
| `department_head` | view, create, update, archive | свой отдел |
| `deputy_director` | view, create, update, archive | свой отдел |
| `director` | view, create, update, archive | вся организация |

Это целевое распределение. Фактические права сегодня определяются 6 ролями и кодом (см. `docs/security/ACCESS_CONTROL.md`).

## 4. Функциональные требования

- (есть) weekly и cycle, ночные смены, перерыв, допуск опоздания, назначение без пересечений
- (нет) массовое назначение, предупреждение о нормах часов

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- существующие модели: `WorkSchedule`, `ScheduleAssignment`, `Shift`, `Checkpoint`, `AttendanceMark`, `TimesheetDay`, `TimesheetPeriod`, `OvertimeRequest`, `ShiftSwap`, `AbsenceRequest`, `VacationBalance`

## 7. Связи с другими модулями

- shifts
- timesheets

## 8. Пользовательские сценарии

- Начальник назначает отделу график 5/2

## 9. Статусы и переходы

график активен > неактивен

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/schedules/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/schedules/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/schedules/{pk}/` | см. `docs/api-contract.md` | есть |
| PATCH | `/api/v1/schedules/{pk}/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/schedule-assignments/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/schedule-assignments/` | см. `docs/api-contract.md` | есть |
| PATCH | `/api/v1/schedule-assignments/{pk}/` | см. `docs/api-contract.md` | есть |

## 11. Permissions

Существующие коды: `schedules.manage`

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- периоды назначений одного сотрудника не пересекаются

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 assignment_overlap

## 15. Критерии приёмки

- [ ] генерация смен учитывает праздники для weekly
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- цикл 2/2 с anchor в прошлом
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
