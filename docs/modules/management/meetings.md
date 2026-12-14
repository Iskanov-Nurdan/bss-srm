# Совещания (Meetings)

**Статус:** Planned · **Фаза:** Phase 1 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `comms`

## 1. Назначение

Повестка, протокол и решения с контролем исполнения.

## 2. Бизнес-проблема

Решения совещаний не превращаются в задачи и теряются.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view | только своё |
| `department_head` | view, create, update | свой отдел |
| `deputy_director` | view, create, update | свой отдел |
| `director` | view, create, update, archive | вся организация |
| `operator` | view, create, update | свой отдел |
| `owner` | view | вся организация |

## 4. Функциональные требования

- встреча = CalendarEvent + повестка и протокол
- решения с ответственным и сроком
- создание задачи из решения

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Meeting` — Протокол встречи (время и участники берутся из CalendarEvent) (`comms_meeting`)
- связанные: `CalendarEvent`

## 7. Связи с другими модулями

- calendar
- tasks
- facilities

## 8. Пользовательские сценарии

- Секретарь вносит решения, система создаёт задачи

## 9. Статусы и переходы

planned>held; planned>cancelled

```mermaid
stateDiagram-v2
  planned --> held
  planned --> cancelled
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/meetings/` | список · `management.meetings.view` | planned |
| POST | `/api/v1/meetings/` | создать · `management.meetings.create` | planned |
| GET | `/api/v1/meetings/{id}/` | карточка · `management.meetings.view` | planned |
| PATCH | `/api/v1/meetings/{id}/` | изменить · `management.meetings.update` | planned |
| DELETE | `/api/v1/meetings/{id}/` | в архив (soft delete) · `management.meetings.archive` | planned |
| POST | `/api/v1/meetings/{id}/decisions/` | добавить решение · `management.meetings.update` | planned |
| POST | `/api/v1/meetings/{id}/decisions/{did}/task/` | создать задачу · `management.meetings.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `management.meetings.view`, `management.meetings.create`, `management.meetings.update`, `management.meetings.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `meeting_minutes_published`

## 13. Бизнес-правила

- протокол после held правит только секретарь или организатор, изменения в аудит

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] из решения создаётся задача со ссылкой на встречу
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- участник без прав не видит протокол чужой закрытой встречи
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
