# Должности (Positions)

**Статус:** Planned · **Фаза:** Phase 1 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `hr`

## 1. Назначение

Штатное расписание.

## 2. Бизнес-проблема

Должность — свободная строка в профиле.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `hr_manager` | view, create, update, archive, export | вся организация |
| `director` | view, create, update, archive, approve | вся организация |
| `department_head` | view | свой отдел |
| `owner` | view | вся организация |

## 4. Функциональные требования

- должности по компаниям и отделам
- штатные единицы
- занятость позиции
- миграция строки position

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Position` — Должность и штатная единица (`hr_position`)
- связанные: `Company`, `Department`

## 7. Связи с другими модулями

- organization
- employments
- recruitment

## 8. Пользовательские сценарии

- HR видит незанятые единицы отдела

## 9. Статусы и переходы

активна > неактивна

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/positions/` | список · `hr.positions.view` | planned |
| POST | `/api/v1/positions/` | создать · `hr.positions.create` | planned |
| GET | `/api/v1/positions/{id}/` | карточка · `hr.positions.view` | planned |
| PATCH | `/api/v1/positions/{id}/` | изменить · `hr.positions.update` | planned |
| DELETE | `/api/v1/positions/{id}/` | в архив (soft delete) · `hr.positions.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `hr.positions.view`, `hr.positions.create`, `hr.positions.update`, `hr.positions.archive`, `hr.positions.approve`, `hr.positions.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- активных Employment не больше headcount (предупреждение, не запрет)

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] существующие строки position сопоставлены без потерь
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- должность с сотрудниками не деактивируется
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
