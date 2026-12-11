# Внутренние мероприятия (Internal Events)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `calendar_events (расширение CalendarEvent)`

## 1. Назначение

Корпоративные мероприятия с регистрацией участия.

## 2. Бизнес-проблема

Не дублировать календарь.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view | вся организация |
| `hr_manager` | view, create, update, archive | вся организация |
| `operator` | view, create, update | свой филиал |

## 4. Функциональные требования

- событие organization
- подтверждение участия
- помещение

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- своих таблиц нет: calendar_events (расширение CalendarEvent)

## 7. Связи с другими модулями

- calendar
- room-booking
- announcements

## 8. Пользовательские сценарии

- HR объявляет тренинг, сотрудники подтверждают

## 9. Статусы и переходы

как у события

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| POST | `/api/v1/calendar/events/{id}/rsvp/` | участие · `operations.internal_events.view` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `operations.internal_events.view`, `operations.internal_events.create`, `operations.internal_events.update`, `operations.internal_events.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `event_invited`

## 13. Бизнес-правила

- используется существующая видимость событий

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] список подтвердивших
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- непричастный не видит закрытое событие
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
