# Контрольные точки (Assessments)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `education`

## 1. Назначение

Тесты и срезы с весами.

## 2. Бизнес-проблема

Итог курса считается вручную.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `teacher` | view, create, update | свои группы |
| `education_manager` | view, create, update, archive | свой филиал |
| `student` | view | только своё |
| `guardian` | view | только своё |

## 4. Функциональные требования

- виды
- максимальный балл
- вес
- публикация результатов

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Assessment` — Контрольная точка, тест или экзамен (`education_assessment`)
- связанные: `Group`

## 7. Связи с другими модулями

- grades
- exams

## 8. Пользовательские сценарии

- Преподаватель заводит срез и публикует результаты

## 9. Статусы и переходы

planned>held>grading>published

```mermaid
stateDiagram-v2
  planned --> held
  held --> grading
  grading --> published
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/assessments/` | список · `education.assessments.view` | planned |
| POST | `/api/v1/assessments/` | создать · `education.assessments.create` | planned |
| GET | `/api/v1/assessments/{id}/` | карточка · `education.assessments.view` | planned |
| PATCH | `/api/v1/assessments/{id}/` | изменить · `education.assessments.update` | planned |
| DELETE | `/api/v1/assessments/{id}/` | в архив (soft delete) · `education.assessments.archive` | planned |
| POST | `/api/v1/assessments/{id}/publish/` | опубликовать · `education.assessments.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.assessments.view`, `education.assessments.create`, `education.assessments.update`, `education.assessments.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `results_published`

## 13. Бизнес-правила

- сумма весов курса не больше 100%

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] до публикации студент не видит баллы
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- изменение после публикации требует причины
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
