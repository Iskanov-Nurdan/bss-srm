# Преподаватели (Teachers)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `education`

## 1. Назначение

Преподавательский профиль штатных и внешних.

## 2. Бизнес-проблема

Преподаватель не отличается от сотрудника.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `education_manager` | view, create, update, archive | свой филиал |
| `teacher` | view, update | только своё |
| `hr_manager` | view, update | вся организация |

## 4. Функциональные требования

- квалификация
- доступность
- нагрузка
- ставка за занятие через CompensationRecord

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Teacher` — Преподавательский профиль сотрудника или внешнего (`education_teacher`)
- связанные: `Person`

## 7. Связи с другими модулями

- hr
- groups
- schedules
- payroll

## 8. Пользовательские сценарии

- Менеджер подбирает свободного преподавателя на замену

## 9. Статусы и переходы

активен > неактивен

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/teachers/` | список · `education.teachers.view` | planned |
| POST | `/api/v1/teachers/` | создать · `education.teachers.create` | planned |
| GET | `/api/v1/teachers/{id}/` | карточка · `education.teachers.view` | planned |
| PATCH | `/api/v1/teachers/{id}/` | изменить · `education.teachers.update` | planned |
| DELETE | `/api/v1/teachers/{id}/` | в архив (soft delete) · `education.teachers.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.teachers.view`, `education.teachers.create`, `education.teachers.update`, `education.teachers.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- внешний преподаватель имеет учётку только с ролью teacher

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] нагрузка считается из проведённых занятий
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- преподаватель не видит группы коллег
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
