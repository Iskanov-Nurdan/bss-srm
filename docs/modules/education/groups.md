# Группы (Groups)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `education`

## 1. Назначение

Учебные группы с составом, преподавателем и расписанием.

## 2. Бизнес-проблема

Списки групп ведутся вручную.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `education_manager` | view, create, update, archive, export | свой филиал |
| `curator` | view, update | свои группы |
| `teacher` | view | свои группы |
| `student` | view | только своё |
| `guardian` | view | только своё |

## 4. Функциональные требования

- набор
- вместимость
- преподаватель и куратор
- журнал группы
- завершение

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Group` — Учебная группа (`education_group`)
- связанные: `Course`, `Teacher`

## 7. Связи с другими модулями

- courses
- enrollments
- schedules
- lessons

## 8. Пользовательские сценарии

- Менеджер открывает набор и переводит группу в active

## 9. Статусы и переходы

planned>recruiting>active>finished; planned,recruiting>cancelled

```mermaid
stateDiagram-v2
  planned --> recruiting
  recruiting --> active
  active --> finished
  planned --> cancelled
  recruiting --> cancelled
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/groups/` | список · `education.groups.view` | planned |
| POST | `/api/v1/groups/` | создать · `education.groups.create` | planned |
| GET | `/api/v1/groups/{id}/` | карточка · `education.groups.view` | planned |
| PATCH | `/api/v1/groups/{id}/` | изменить · `education.groups.update` | planned |
| DELETE | `/api/v1/groups/{id}/` | в архив (soft delete) · `education.groups.archive` | planned |
| POST | `/api/v1/groups/{id}/transition/` | статус · `education.groups.update` | planned |
| GET | `/api/v1/groups/{id}/journal/` | журнал · `education.groups.view` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.groups.view`, `education.groups.create`, `education.groups.update`, `education.groups.archive`, `education.groups.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `group_started`, `group_cancelled`

## 13. Бизнес-правила

- активных зачислений не больше capacity

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 group_full

## 15. Критерии приёмки

- [ ] преподаватель видит только свои группы
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- параллельное зачисление на последнее место
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
