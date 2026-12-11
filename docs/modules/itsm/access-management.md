# Управление доступами (Access Management)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `itsm`

## 1. Назначение

Заявки на доступы к внешним системам и их отзыв.

## 2. Бизнес-проблема

Доступы уволенных остаются.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view, create | только своё |
| `department_head` | view, approve | свой отдел |
| `it_admin` | view, update, export | вся организация |
| `hr_manager` | view | вся организация |

## 4. Функциональные требования

- заявка
- согласование
- выдача
- пересмотр
- отзыв

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `AccessGrant` — Доступ сотрудника к внешней системе (`itsm_accessgrant`)

## 7. Связи с другими модулями

- offboarding
- workflow

## 8. Пользовательские сценарии

- Раз в квартал начальник подтверждает доступы отдела

## 9. Статусы и переходы

requested>approved>granted>revoked; requested>rejected

```mermaid
stateDiagram-v2
  requested --> approved
  approved --> granted
  granted --> revoked
  requested --> rejected
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/access-grants/` | список · `itsm.access_management.view` | planned |
| POST | `/api/v1/access-grants/` | создать · `itsm.access_management.create` | planned |
| GET | `/api/v1/access-grants/{id}/` | карточка · `itsm.access_management.view` | planned |
| PATCH | `/api/v1/access-grants/{id}/` | изменить · `itsm.access_management.update` | planned |
| DELETE | `/api/v1/access-grants/{id}/` | в архив (soft delete) · `itsm.access_management.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `itsm.access_management.view`, `itsm.access_management.create`, `itsm.access_management.update`, `itsm.access_management.approve`, `itsm.access_management.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `access_requested`, `access_expiring`

## 13. Бизнес-правила

- это не права внутри BSC ONE (те — RBAC)

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] отчёт «кто имеет доступ к системе X»
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- offboarding не закрывается при granted
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
