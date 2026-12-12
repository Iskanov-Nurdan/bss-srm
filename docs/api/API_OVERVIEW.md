# Обзор API

## Состояние

| | Операций | Где описано |
|---|---|---|
| Реализовано | 136 (103 пути), из них часть — отсутствия в незакоммиченной ветке | `docs/api-contract.md` (формат), код, `OPENAPI.yaml` (`x-status: implemented`) |
| Запланировано | около 590 | `OPENAPI.yaml` (`x-status: planned`), `docs/modules/` §10 |
| WebSocket | 1 канал `/ws/notifications/` | `docs/api-contract.md` §14 |

Запланированные эндпоинты — **черновик для согласования**: CRUD выведен из модели данных, действия — из спецификаций. Это не обязательство реализовать каждый; лишние CRUD-операции удаляются при детальном проектировании модуля. Схемы ответов реализованных операций в `OPENAPI.yaml` неполные (в коде `extend_schema(responses=dict)`) — долг: типизировать сериализаторы и генерировать `types.ts` из схемы.

## Пространства

| Префикс | Кто | Аутентификация |
|---|---|---|
| `/api/v1/` | персонал | Bearer JWT |
| `/api/v1/portal/` | студенты, представители | Bearer JWT, account_type=portal (planned) |
| `/api/v1/public/` | аноним | нет, throttle (planned) |
| `/api/v1/integrations/` | внешние системы | подпись webhook (planned) |
| `/api/docs/`, `/api/schema/` | разработчики; в проде только staff | сессия |

## Существующие группы

auth (6), organization и справочники, roles, users, departments, tasks, documents и categories, calendar, notifications, dashboard, reports, audit, search, health, companies, branches, checkpoints, schedules, shifts, attendance, timesheet, overtime, shift-swaps, absences.

## Процесс изменения контракта

1. Предложение в `docs/discussion-api.md`/`discussion-web.md` или задаче.
2. Architect вносит раздел в `docs/api-contract.md` и обновляет `OPENAPI.yaml`.
3. Backend и frontend реализуют по контракту; расхождение — дефект.
