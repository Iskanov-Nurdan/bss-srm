# Операционные отчёты (Operational Reports)

**Статус:** Partially Implemented · **Фаза:** Phase 5 · **Приоритет:** P2

**Код:** `apps/reports, apps/timekeeping/excel.py`

## 1. Назначение

Отчёты по задачам и подразделениям с экспортом.

## 2. Бизнес-проблема

Есть 3 отчёта по задачам и экспорт табеля и смен.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `department_head` | view, export | свой отдел |
| `deputy_director` | view, export | свой отдел |
| `director` | view, export | вся организация |

Это целевое распределение. Фактические права сегодня определяются 6 ролями и кодом (см. `docs/security/ACCESS_CONTROL.md`).

## 4. Функциональные требования

- (есть) overview, departments, employees в XLSX/PDF/CSV
- (нет) отчёты по другим доменам, расписание рассылки, асинхронная генерация

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- существующие модели: `WorkSchedule`, `ScheduleAssignment`, `Shift`, `Checkpoint`, `AttendanceMark`, `TimesheetDay`, `TimesheetPeriod`, `OvertimeRequest`, `ShiftSwap`, `AbsenceRequest`, `VacationBalance`

## 7. Связи с другими модулями

- все домены

## 8. Пользовательские сценарии

- Начальник выгружает отчёт за месяц

## 9. Статусы и переходы

нет

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/reports/overview/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/reports/departments/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/reports/employees/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/reports/{report}/export/` | см. `docs/api-contract.md` | есть |

## 11. Permissions

Существующие коды: `reports.view`, `reports.export`

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- экспорт пишется в аудит

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] 100 строк быстрее 10 с (есть тест)
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- CSV-инъекции формул экранируются
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
