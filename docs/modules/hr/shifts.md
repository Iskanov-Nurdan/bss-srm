# Смены (Shifts)

**Статус:** Existing · **Фаза:** — · **Приоритет:** —

**Код:** `apps/timekeeping, ShiftsPage.tsx, SwapsPage.tsx, QrDisplayPage.tsx, CheckinPage.tsx`

## 1. Назначение

Плановые смены, отметки прихода по QR, обмен сменами.

## 2. Бизнес-проблема

Реализовано; QR можно получить удалённо тем, кто имеет checkpoints.display.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view | только своё |
| `department_head` | view, create, update, archive, approve | свой отдел |
| `director` | view, create, update, archive, approve | вся организация |

Это целевое распределение. Фактические права сегодня определяются 6 ролями и кодом (см. `docs/security/ACCESS_CONTROL.md`).

## 4. Функциональные требования

- (есть) генерация, импорт и экспорт Excel, ручные смены, отмена, QR с ротацией 30 с, отметки, обмен с двойным подтверждением, напоминание об отсутствии отметки
- (нет) проверка присутствия по геопозиции, Telegram, киоск-аккаунт

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- существующие модели: `WorkSchedule`, `ScheduleAssignment`, `Shift`, `Checkpoint`, `AttendanceMark`, `TimesheetDay`, `TimesheetPeriod`, `OvertimeRequest`, `ShiftSwap`, `AbsenceRequest`, `VacationBalance`

## 7. Связи с другими модулями

- timesheets
- absences
- notifications

## 8. Пользовательские сценарии

- Сотрудник сканирует QR, табель пересчитывается
- Двое меняются сменами, руководитель подтверждает

## 9. Статусы и переходы

смена planned>cancelled; обмен pending_peer>pending_manager>approved|rejected; >cancelled

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/checkpoints/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/checkpoints/` | см. `docs/api-contract.md` | есть |
| PATCH | `/api/v1/checkpoints/{pk}/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/checkpoints/{pk}/rotate-secret/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/checkpoints/{pk}/qr/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/shifts/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/shifts/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/shifts/generate/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/shifts/export/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/shifts/import/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/shifts/import/template/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/shifts/{pk}/` | см. `docs/api-contract.md` | есть |
| PATCH | `/api/v1/shifts/{pk}/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/shifts/{pk}/cancel/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/attendance/scan/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/attendance/today/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/attendance/manual/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/attendance/marks/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/shift-swaps/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/shift-swaps/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/shift-swaps/{pk}/respond/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/shift-swaps/{pk}/decide/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/shift-swaps/{pk}/cancel/` | см. `docs/api-contract.md` | есть |

## 11. Permissions

Существующие коды: `schedules.manage`, `checkpoints.manage`, `checkpoints.display`

## 12. Уведомления

Существующие типы: `shift_assigned`, `shift_changed`, `swap_requested`, `swap_peer_accepted`, `swap_decided`, `attendance_missing`

## 13. Бизнес-правила

- одна плановая смена на пользователя в сутки
- отметки неизменяемы

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 shift_exists, swap_pending, duplicate_mark, period_closed

## 15. Критерии приёмки

- [ ] выдача QR ограничена отдельной киоск-ролью и филиалом
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- пользователь без права не получает QR
- список из 100 людей за 62 дня не обрезается молча
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
