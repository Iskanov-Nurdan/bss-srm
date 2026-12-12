# Отпуска и отсутствия (Leave Requests)

**Статус:** In Development · **Фаза:** Phase 1 · **Приоритет:** P0

**Код:** `apps/timekeeping/absences.py, absence_views.py (не закоммичено, ветка feat/absences); UI пишется`

## 1. Назначение

Отпуск, больничный, отгул, без содержания, командировка с остатком отпуска.

## 2. Бизнес-проблема

Backend готов и протестирован, но не в git; страницы во время аудита дописывались.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view, create | только своё |
| `department_head` | view, create, approve | свой отдел |
| `deputy_director` | view, create, approve | свой отдел |
| `director` | view, create, approve, export | вся организация |

Это целевое распределение. Фактические права сегодня определяются 6 ролями и кодом (см. `docs/security/ACCESS_CONTROL.md`).

## 4. Функциональные требования

- (есть в рабочем дереве) заявка, решение, отмена, остатки (28 дней по умолчанию), запрет пересечений, пересчёт табеля
- (нет) перенос остатка, начисление пропорционально стажу, вложение больничного листа

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- существующие модели: `WorkSchedule`, `ScheduleAssignment`, `Shift`, `Checkpoint`, `AttendanceMark`, `TimesheetDay`, `TimesheetPeriod`, `OvertimeRequest`, `ShiftSwap`, `AbsenceRequest`, `VacationBalance`

## 7. Связи с другими модулями

- timesheets
- shifts
- workflow (миграция позже)
- payroll

## 8. Пользовательские сценарии

- Сотрудник подаёт отпуск, руководитель одобряет, табель получает статус vacation

## 9. Статусы и переходы

pending>approved|rejected; pending,approved>cancelled

```mermaid
stateDiagram-v2
  pending --> approved
  pending --> rejected
  pending --> cancelled
  approved --> cancelled
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/absences/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/absences/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/absences/balance/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/absences/balances/` | см. `docs/api-contract.md` | есть |
| PUT | `/api/v1/absences/balances/{user_id}/{year}/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/absences/{pk}/decide/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/absences/{pk}/cancel/` | см. `docs/api-contract.md` | есть |

## 11. Permissions

Существующие коды: `absences.approve`

## 12. Уведомления

Существующие типы: `absence_requested`, `absence_decided`, `absence_cancelled`

## 13. Бизнес-правила

- праздники не входят в дни отпуска
- свою заявку не согласуют

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 absence_overlap, invalid_state, period_closed

## 15. Критерии приёмки

- [ ] ветка влита, UI проходит QA на всех ширинах
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- два параллельных одобрения не уводят остаток в минус
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
