# Аудитории (Classrooms)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `facilities`

## 1. Назначение

Аудитории филиалов. Бронирование общее с operations/room-booking.

## 2. Бизнес-проблема

Накладки по кабинетам.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `education_manager` | view, create, update, archive | свой филиал |
| `operator` | view, create, update | свой филиал |
| `teacher` | view | свой филиал |

## 4. Функциональные требования

- вместимость
- оснащение
- занятость

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Room` — Помещение (`facilities_room`)

## 7. Связи с другими модулями

- schedules
- room-booking

## 8. Пользовательские сценарии

- Менеджер выбирает свободную аудиторию на 20 мест

## 9. Статусы и переходы

активна > неактивна

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/rooms/` | список · `education.classrooms.view` | planned |
| POST | `/api/v1/rooms/` | создать · `education.classrooms.create` | planned |
| GET | `/api/v1/rooms/{id}/` | карточка · `education.classrooms.view` | planned |
| PATCH | `/api/v1/rooms/{id}/` | изменить · `education.classrooms.update` | planned |
| DELETE | `/api/v1/rooms/{id}/` | в архив (soft delete) · `education.classrooms.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.classrooms.view`, `education.classrooms.create`, `education.classrooms.update`, `education.classrooms.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- пересечение броней запрещено ограничением БД

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 room_busy

## 15. Критерии приёмки

- [ ] двойное бронирование невозможно при параллельных запросах
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- параллельная бронь одного слота
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
