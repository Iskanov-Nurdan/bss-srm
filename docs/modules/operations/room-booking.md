# Бронирование помещений (Room Booking)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `facilities`

## 1. Назначение

Бронь переговорных и аудиторий без накладок.

## 2. Бизнес-проблема

Конфликты за помещения.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view, create, update | только своё |
| `teacher` | view, create | только своё |
| `operator` | view, create, update, archive | свой филиал |
| `education_manager` | view, create, update | свой филиал |

## 4. Функциональные требования

- календарь занятости
- бронь
- отмена

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `RoomBooking` — Бронь помещения (`facilities_roombooking`)
- связанные: `CalendarEvent`, `Lesson`, `Room`

## 7. Связи с другими модулями

- classrooms
- calendar
- lessons

## 8. Пользовательские сценарии

- Сотрудник бронирует переговорную на час

## 9. Статусы и переходы

active>cancelled

```mermaid
stateDiagram-v2
  active --> cancelled
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/room-bookings/` | список · `operations.room_booking.view` | planned |
| POST | `/api/v1/room-bookings/` | создать · `operations.room_booking.create` | planned |
| GET | `/api/v1/room-bookings/{id}/` | карточка · `operations.room_booking.view` | planned |
| PATCH | `/api/v1/room-bookings/{id}/` | изменить · `operations.room_booking.update` | planned |
| DELETE | `/api/v1/room-bookings/{id}/` | в архив (soft delete) · `operations.room_booking.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `operations.room_booking.view`, `operations.room_booking.create`, `operations.room_booking.update`, `operations.room_booking.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `booking_cancelled`

## 13. Бизнес-правила

- exclusion constraint по времени
- занятие имеет приоритет только через явную отмену брони

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 room_busy

## 15. Критерии приёмки

- [ ] пересечения невозможны
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- параллельное бронирование
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
