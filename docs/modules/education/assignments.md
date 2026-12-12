# Задания (Assignments)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `education`

## 1. Назначение

Домашние задания и их проверка. Отдельно от рабочих tasks.

## 2. Бизнес-проблема

Задания идут через мессенджеры.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `teacher` | view, create, update, archive | свои группы |
| `student` | view, create, update | только своё |
| `guardian` | view | только своё |
| `curator` | view | свои группы |

## 4. Функциональные требования

- выдача
- сдача файлом или текстом
- возврат
- оценка

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Assignment` — Домашнее задание (`education_assignment`)
- `Submission` — Сдача задания (`education_submission`)
- связанные: `Document`, `Enrollment`, `Group`, `Lesson`

## 7. Связи с другими модулями

- documents
- grades

## 8. Пользовательские сценарии

- Студент сдаёт работу, преподаватель возвращает с замечаниями

## 9. Статусы и переходы

submitted>returned>submitted>accepted

```mermaid
stateDiagram-v2
  submitted --> returned
  returned --> submitted
  submitted --> accepted
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/assignments/` | список · `education.assignments.view` | planned |
| POST | `/api/v1/assignments/` | создать · `education.assignments.create` | planned |
| GET | `/api/v1/assignments/{id}/` | карточка · `education.assignments.view` | planned |
| PATCH | `/api/v1/assignments/{id}/` | изменить · `education.assignments.update` | planned |
| DELETE | `/api/v1/assignments/{id}/` | в архив (soft delete) · `education.assignments.archive` | planned |
| GET | `/api/v1/submissions/` | список · `education.assignments.view` | planned |
| POST | `/api/v1/submissions/` | создать · `education.assignments.create` | planned |
| GET | `/api/v1/submissions/{id}/` | карточка · `education.assignments.view` | planned |
| PATCH | `/api/v1/submissions/{id}/` | изменить · `education.assignments.update` | planned |
| DELETE | `/api/v1/submissions/{id}/` | в архив (soft delete) · `education.assignments.archive` | planned |
| POST | `/api/v1/assignments/{id}/submit/` | сдать · `education.assignments.create` | planned |
| POST | `/api/v1/submissions/{id}/review/` | проверить · `education.assignments.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.assignments.view`, `education.assignments.create`, `education.assignments.update`, `education.assignments.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `assignment_issued`, `submission_returned`

## 13. Бизнес-правила

- файлы студента проходят ту же проверку типов
- антивирус обязателен до запуска портала

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] сдача после дедлайна помечается
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- студент не видит работы других
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
