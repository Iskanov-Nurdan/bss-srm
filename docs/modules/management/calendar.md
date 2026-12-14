# Календарь (Calendar)

**Статус:** Existing · **Фаза:** — · **Приоритет:** —

**Код:** `apps/calendar_events, frontend/src/features/calendar`

## 1. Назначение

Встречи, мероприятия, дедлайны задач, напоминания.

## 2. Бизнес-проблема

Решена в MVP; не видит смен, занятий и брони помещений.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view, create, update, archive | только своё |
| `department_head` | view, create, update, archive | свой отдел |
| `director` | view, create, update, archive | вся организация |
| `observer` | view | свой отдел |

Это целевое распределение. Фактические права сегодня определяются 6 ролями и кодом (см. `docs/security/ACCESS_CONTROL.md`).

## 4. Функциональные требования

- (есть) события с участниками и видимостью, дедлайны задач, напоминания
- (нет) повторения, слои смен/занятий/бронирований, ICS-экспорт, занятость участников

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- существующие модели: `CalendarEvent`, `EventParticipant`, `EventReminder`

## 7. Связи с другими модулями

- tasks
- facilities
- education
- comms

## 8. Пользовательские сценарии

- Секретарь назначает встречу отдела с напоминанием за 30 минут

## 9. Статусы и переходы

нет статусов; soft delete

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/calendar/events/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/calendar/events/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/calendar/events/{pk}/` | см. `docs/api-contract.md` | есть |
| PATCH | `/api/v1/calendar/events/{pk}/` | см. `docs/api-contract.md` | есть |
| DELETE | `/api/v1/calendar/events/{pk}/` | см. `docs/api-contract.md` | есть |

## 11. Permissions

Существующие коды: `calendar.create_events`, `calendar.org_events`

## 12. Уведомления

Существующие типы: `event_invited`, `event_reminder`

## 13. Бизнес-правила

- конец не раньше начала
- редактирует организатор или имеющий права

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] слои других доменов не раскрывают записи вне прав
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- событие participants не видно непричастному
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
