# Посещаемость (Attendance)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `education`

## 1. Назначение

Отметки присутствия по занятиям. Не путать с отметками сотрудников.

## 2. Бизнес-проблема

Родители не знают о пропусках.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `teacher` | view, create, update | свои группы |
| `curator` | view | свои группы |
| `education_manager` | view, create, update, export | свой филиал |
| `student` | view | только своё |
| `guardian` | view | только своё |

## 4. Функциональные требования

- массовая отметка с телефона
- опоздание
- уважительная причина
- процент

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `LessonAttendance` — Посещаемость (`education_lessonattendance`)
- связанные: `Enrollment`, `Lesson`

## 7. Связи с другими модулями

- lessons
- notifications
- analytics

## 8. Пользовательские сценарии

- Преподаватель отмечает группу одним экраном

## 9. Статусы и переходы

present, late, absent, excused

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/lesson-attendance/` | список · `education.attendance.view` | planned |
| POST | `/api/v1/lesson-attendance/` | создать · `education.attendance.create` | planned |
| GET | `/api/v1/lesson-attendance/{id}/` | карточка · `education.attendance.view` | planned |
| PATCH | `/api/v1/lesson-attendance/{id}/` | изменить · `education.attendance.update` | planned |
| PUT | `/api/v1/lessons/{id}/attendance/` | отметить всю группу · `education.attendance.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.attendance.view`, `education.attendance.create`, `education.attendance.update`, `education.attendance.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `student_absent`

## 13. Бизнес-правила

- только по зачислениям, активным на дату занятия

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] отметка 20 студентов одним запросом
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- преподаватель не меняет чужую посещаемость
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
