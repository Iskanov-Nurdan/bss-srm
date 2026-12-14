# Выдача имущества (Asset Assignment)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `resources`

## 1. Назначение

Кто и что держит, с актом.

## 2. Бизнес-проблема

Нет материальной ответственности.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `operator` | view, create | свой филиал |
| `it_admin` | view, create | вся организация |
| `employee` | view | только своё |
| `department_head` | view | свой отдел |

## 4. Функциональные требования

- выдача
- подтверждение получения
- акт PDF

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `AssetAssignment` — Выдача и возврат (`resources_assetassignment`)
- связанные: `Asset`, `Document`

## 7. Связи с другими модулями

- assets
- offboarding
- documents

## 8. Пользовательские сценарии

- Сотрудник подтверждает получение ноутбука

## 9. Статусы и переходы

выдан > возвращён

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/asset-assignments/` | список · `resources.asset_assignment.view` | planned |
| POST | `/api/v1/asset-assignments/` | создать · `resources.asset_assignment.create` | planned |
| GET | `/api/v1/asset-assignments/{id}/` | карточка · `resources.asset_assignment.view` | planned |
| PATCH | `/api/v1/asset-assignments/{id}/` | изменить · `resources.asset_assignment.update` | planned |
| POST | `/api/v1/asset-assignments/{id}/acknowledge/` | подтвердить получение · `resources.asset_assignment.view` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `resources.asset_assignment.view`, `resources.asset_assignment.create`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `asset_assigned`

## 13. Бизнес-правила

- один актив — один держатель (partial unique)

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 asset_unavailable

## 15. Критерии приёмки

- [ ] история держателей полная
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- параллельная выдача одного актива
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
