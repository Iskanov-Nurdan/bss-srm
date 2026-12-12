# Программы (Programs)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `education`

## 1. Назначение

Объединение курсов в программу обучения.

## 2. Бизнес-проблема

Траектория обучения не описана.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `education_manager` | view, create, update, archive | вся организация |
| `teacher` | view | вся организация |

## 4. Функциональные требования

- программа, курсы, длительность, условия завершения

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Program` — Образовательная программа (`education_program`)

## 7. Связи с другими модулями

- courses
- certificates

## 8. Пользовательские сценарии

- Менеджер собирает программу из трёх курсов

## 9. Статусы и переходы

активна > неактивна

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/programs/` | список · `education.programs.view` | planned |
| POST | `/api/v1/programs/` | создать · `education.programs.create` | planned |
| GET | `/api/v1/programs/{id}/` | карточка · `education.programs.view` | planned |
| PATCH | `/api/v1/programs/{id}/` | изменить · `education.programs.update` | planned |
| DELETE | `/api/v1/programs/{id}/` | в архив (soft delete) · `education.programs.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.programs.view`, `education.programs.create`, `education.programs.update`, `education.programs.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- программа с активными группами не удаляется

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] прогресс студента по программе виден
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- деактивация не затрагивает идущие группы
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
