# Взаимодействия (Interactions)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `crm`

## 1. Назначение

Единая лента касаний с клиентом.

## 2. Бизнес-проблема

История у конкретного менеджера.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `sales_manager` | view, create | свой филиал |
| `operator` | view, create | свой филиал |
| `director` | view | вся организация |
| `owner` | view | вся организация |

## 4. Функциональные требования

- звонки, сообщения, письма, встречи, заметки

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Interaction` — Взаимодействие (`crm_interaction`)
- связанные: `Customer`, `Deal`, `Lead`

## 7. Связи с другими модулями

- calls
- messages
- calendar

## 8. Пользовательские сценарии

- Менеджер фиксирует итог встречи

## 9. Статусы и переходы

нет

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/interactions/` | список · `crm.interactions.view` | planned |
| POST | `/api/v1/interactions/` | создать · `crm.interactions.create` | planned |
| GET | `/api/v1/interactions/{id}/` | карточка · `crm.interactions.view` | planned |
| PATCH | `/api/v1/interactions/{id}/` | изменить · `crm.interactions.update` | planned |
| DELETE | `/api/v1/interactions/{id}/` | в архив (soft delete) · `crm.interactions.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `crm.interactions.view`, `crm.interactions.create`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- записи не удаляются физически

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] хронология по клиенту
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- чужой филиал не виден
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
