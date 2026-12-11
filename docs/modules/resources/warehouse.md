# Склады (Warehouse)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `resources`

## 1. Назначение

Склады и номенклатура.

## 2. Бизнес-проблема

Расходники не учитываются.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `operator` | view, create, update | свой филиал |
| `chief_accountant` | view, export | вся организация |
| `director` | view, export | вся организация |
| `owner` | view, export | вся организация |

## 4. Функциональные требования

- склады
- номенклатура
- минимальный остаток

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Warehouse` — Склад (`resources_warehouse`)
- `Item` — Номенклатура (`resources_item`)

## 7. Связи с другими модулями

- stock-movements
- procurement

## 8. Пользовательские сценарии

- Кладовщик заводит позицию

## 9. Статусы и переходы

активен > неактивен

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/warehouses/` | список · `resources.warehouse.view` | planned |
| POST | `/api/v1/warehouses/` | создать · `resources.warehouse.create` | planned |
| GET | `/api/v1/warehouses/{id}/` | карточка · `resources.warehouse.view` | planned |
| PATCH | `/api/v1/warehouses/{id}/` | изменить · `resources.warehouse.update` | planned |
| DELETE | `/api/v1/warehouses/{id}/` | в архив (soft delete) · `resources.warehouse.archive` | planned |
| GET | `/api/v1/items/` | список · `resources.warehouse.view` | planned |
| POST | `/api/v1/items/` | создать · `resources.warehouse.create` | planned |
| GET | `/api/v1/items/{id}/` | карточка · `resources.warehouse.view` | planned |
| PATCH | `/api/v1/items/{id}/` | изменить · `resources.warehouse.update` | planned |
| DELETE | `/api/v1/items/{id}/` | в архив (soft delete) · `resources.warehouse.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `resources.warehouse.view`, `resources.warehouse.create`, `resources.warehouse.update`, `resources.warehouse.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `stock_below_min`

## 13. Бизнес-правила

- остаток меняется только движениями

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] остатки по складам
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- прямое редактирование остатка невозможно
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
