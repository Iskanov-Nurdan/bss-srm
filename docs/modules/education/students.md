# Студенты (Students)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `education`

## 1. Назначение

Карточка обучающегося от заявки до выпуска.

## 2. Бизнес-проблема

Студенты не ведутся в системе.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `education_manager` | view, create, update, archive, export | свой филиал |
| `curator` | view, update | свои группы |
| `teacher` | view | свои группы |
| `operator` | view, create, update | свой филиал |
| `accountant` | view | вся организация |
| `student` | view | только своё |
| `guardian` | view | только своё |

## 4. Функциональные требования

- карточка на основе Person
- поиск дублей
- статусы
- история
- группы, платежи, посещаемость на одной странице
- импорт из Excel

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Student` — Обучающийся (`education_student`)
- связанные: `Deal`, `Person`

## 7. Связи с другими модулями

- directory
- crm
- finance
- enrollments

## 8. Пользовательские сценарии

- Оператор регистрирует студента из выигранной сделки
- Куратор открывает карточку и видит долг и пропуски

## 9. Статусы и переходы

applicant>active>paused>active; active>graduated|expelled; graduated,expelled>archived

```mermaid
stateDiagram-v2
  applicant --> active
  active --> paused
  paused --> active
  active --> graduated
  active --> expelled
  graduated --> archived
  expelled --> archived
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/students/` | список · `education.students.view` | planned |
| POST | `/api/v1/students/` | создать · `education.students.create` | planned |
| GET | `/api/v1/students/{id}/` | карточка · `education.students.view` | planned |
| PATCH | `/api/v1/students/{id}/` | изменить · `education.students.update` | planned |
| DELETE | `/api/v1/students/{id}/` | в архив (soft delete) · `education.students.archive` | planned |
| POST | `/api/v1/students/{id}/transition/` | смена статуса · `education.students.update` | planned |
| POST | `/api/v1/students/import/` | импорт с предпросмотром · `education.students.create` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.students.view`, `education.students.create`, `education.students.update`, `education.students.archive`, `education.students.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `student_status_changed`

## 13. Бизнес-правила

- одна Person — один Student
- перед созданием обязателен поиск по телефону, ФИО и дате рождения

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 person_already_student
- 409 possible_duplicate (с кандидатами)

## 15. Критерии приёмки

- [ ] повторная регистрация того же человека невозможна
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- повторная регистрация
- менеджер филиала A не видит студентов филиала B
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
