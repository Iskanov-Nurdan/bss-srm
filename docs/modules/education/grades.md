# Оценки (Grades)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `education`

## 1. Назначение

Оценки с полной историей изменений.

## 2. Бизнес-проблема

Изменение оценки нельзя проследить.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `teacher` | view, create, update | свои группы |
| `education_manager` | view, update, export | свой филиал |
| `curator` | view | свои группы |
| `student` | view | только своё |
| `guardian` | view | только своё |

## 4. Функциональные требования

- ввод по группе
- история
- итог по весам

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Grade` — Оценка (изменения пишутся в GradeHistory) (`education_grade`)
- связанные: `Assessment`, `Enrollment`

## 7. Связи с другими модулями

- assessments
- certificates
- audit

## 8. Пользовательские сценарии

- Преподаватель исправляет балл с причиной

## 9. Статусы и переходы

черновик (assessment не опубликован) > опубликована

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/grades/` | список · `education.grades.view` | planned |
| POST | `/api/v1/grades/` | создать · `education.grades.create` | planned |
| GET | `/api/v1/grades/{id}/` | карточка · `education.grades.view` | planned |
| PATCH | `/api/v1/grades/{id}/` | изменить · `education.grades.update` | planned |
| PUT | `/api/v1/assessments/{id}/grades/` | ввод по группе · `education.grades.update` | planned |
| GET | `/api/v1/grades/{id}/history/` | история · `education.grades.view` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.grades.view`, `education.grades.create`, `education.grades.update`, `education.grades.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `grade_published`, `grade_changed`

## 13. Бизнес-правила

- ставит только преподаватель группы или менеджер
- опубликованную меняют с причиной и аудитом
- optimistic lock

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 version_conflict

## 15. Критерии приёмки

- [ ] любое изменение восстанавливается по GradeHistory
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- изменение чужой оценки отклоняется
- студент не пишет в свои оценки
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
