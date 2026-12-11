# Занятия (Lessons)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `education`

## 1. Назначение

Конкретное занятие: тема, замена, отмена, перенос.

## 2. Бизнес-проблема

Нет факта проведения для оплаты преподавателя.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `education_manager` | view, create, update, archive | свой филиал |
| `teacher` | view, update | свои группы |
| `curator` | view | свои группы |
| `student` | view | только своё |
| `guardian` | view | только своё |

## 4. Функциональные требования

- проведение
- замена преподавателя
- перенос
- отмена с причиной

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Lesson` — Конкретное занятие (`education_lesson`)
- связанные: `Group`, `LessonSchedule`, `Room`, `Teacher`

## 7. Связи с другими модулями

- attendance
- materials
- payroll

## 8. Пользовательские сценарии

- Преподаватель закрывает занятие с темой и посещаемостью

## 9. Статусы и переходы

planned>held; planned>cancelled|rescheduled

```mermaid
stateDiagram-v2
  planned --> held
  planned --> cancelled
  planned --> rescheduled
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/lessons/` | список · `education.lessons.view` | planned |
| POST | `/api/v1/lessons/` | создать · `education.lessons.create` | planned |
| GET | `/api/v1/lessons/{id}/` | карточка · `education.lessons.view` | planned |
| PATCH | `/api/v1/lessons/{id}/` | изменить · `education.lessons.update` | planned |
| DELETE | `/api/v1/lessons/{id}/` | в архив (soft delete) · `education.lessons.archive` | planned |
| POST | `/api/v1/lessons/{id}/hold/` | провести · `education.lessons.update` | planned |
| POST | `/api/v1/lessons/{id}/reschedule/` | перенести · `education.lessons.update` | planned |
| POST | `/api/v1/lessons/{id}/cancel/` | отменить · `education.lessons.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.lessons.view`, `education.lessons.create`, `education.lessons.update`, `education.lessons.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `lesson_cancelled`, `lesson_rescheduled`

## 13. Бизнес-правила

- held нельзя поставить в будущем
- преподаватель правит занятие в течение 48 ч, позже — менеджер (ASSUMPTION)

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 invalid_state

## 15. Критерии приёмки

- [ ] отмена уведомляет студентов и представителей
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- чужой преподаватель получает 404
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
