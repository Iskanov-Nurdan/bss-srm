# Оборудование и имущество (Equipment)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `resources`

## 1. Назначение

Единый реестр имущества, включая IT.

## 2. Бизнес-проблема

Имущество не инвентаризировано.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `operator` | view, create, update, archive, export | свой филиал |
| `it_admin` | view, create, update, export | вся организация |
| `chief_accountant` | view, export | вся организация |
| `employee` | view | только своё |

## 4. Функциональные требования

- инвентарный номер
- статус
- гарантия
- стоимость

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Asset` — Основное средство или оборудование (`resources_asset`)
- связанные: `Item`

## 7. Связи с другими модулями

- assignments
- audits
- itsm

## 8. Пользовательские сценарии

- Оператор регистрирует проектор

## 9. Статусы и переходы

in_stock>assigned>in_stock; >repair>in_stock; >written_off|lost

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/assets/` | список · `resources.equipment.view` | planned |
| POST | `/api/v1/assets/` | создать · `resources.equipment.create` | planned |
| GET | `/api/v1/assets/{id}/` | карточка · `resources.equipment.view` | planned |
| PATCH | `/api/v1/assets/{id}/` | изменить · `resources.equipment.update` | planned |
| DELETE | `/api/v1/assets/{id}/` | в архив (soft delete) · `resources.equipment.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `resources.equipment.view`, `resources.equipment.create`, `resources.equipment.update`, `resources.equipment.archive`, `resources.equipment.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `warranty_expiring`

## 13. Бизнес-правила

- списанный не выдаётся

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 asset_unavailable

## 15. Критерии приёмки

- [ ] inventory_no уникален
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- выдача списанного отклоняется
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
