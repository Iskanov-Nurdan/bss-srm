# Расписание занятий (Schedules)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `education`

## 1. Назначение

Регулярное расписание группы и генерация занятий.

## 2. Бизнес-проблема

Расписание ведётся в таблицах.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `education_manager` | view, create, update, archive | свой филиал |
| `teacher` | view | свои группы |
| `student` | view | только своё |
| `guardian` | view | только своё |

## 4. Функциональные требования

- правила по дням недели
- генерация занятий
- проверка конфликтов преподавателя и аудитории
- праздники

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `LessonSchedule` — Регулярное расписание группы (`education_lessonschedule`)
- связанные: `Group`, `Room`, `Teacher`

## 7. Связи с другими модулями

- lessons
- rooms
- calendar

## 8. Пользовательские сценарии

- Менеджер задаёт вт и чт 18:00, система генерирует занятия до конца курса

## 9. Статусы и переходы

правило действует valid_from..valid_to

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/lesson-schedules/` | список · `education.schedules.view` | planned |
| POST | `/api/v1/lesson-schedules/` | создать · `education.schedules.create` | planned |
| GET | `/api/v1/lesson-schedules/{id}/` | карточка · `education.schedules.view` | planned |
| PATCH | `/api/v1/lesson-schedules/{id}/` | изменить · `education.schedules.update` | planned |
| DELETE | `/api/v1/lesson-schedules/{id}/` | в архив (soft delete) · `education.schedules.archive` | planned |
| POST | `/api/v1/groups/{id}/lessons/generate/` | генерация · `education.schedules.create` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.schedules.view`, `education.schedules.create`, `education.schedules.update`, `education.schedules.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `schedule_changed`

## 13. Бизнес-правила

- это не timekeeping.WorkSchedule: рабочие смены преподавателя и занятия — разные сущности

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 teacher_busy, room_busy

## 15. Критерии приёмки

- [ ] перегенерация не трогает проведённые занятия
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- праздник пропускается
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
