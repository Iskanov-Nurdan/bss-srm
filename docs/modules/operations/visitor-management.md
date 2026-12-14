# Посетители (Visitor Management)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `facilities`

## 1. Назначение

Регистрация гостей на ресепшене.

## 2. Бизнес-проблема

Нет журнала посетителей.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view, create | только своё |
| `operator` | view, create, update, export | свой филиал |
| `director` | view, export | вся организация |
| `owner` | view, export | вся организация |

## 4. Функциональные требования

- предварительная регистрация
- приход и уход
- бейдж

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Visit` — Посещение гостя (`facilities_visit`)
- связанные: `Person`

## 7. Связи с другими модулями

- persons
- notifications

## 8. Пользовательские сценарии

- Охрана отмечает приход, хозяин получает уведомление

## 9. Статусы и переходы

expected>inside>left; expected>cancelled|no_show

```mermaid
stateDiagram-v2
  expected --> inside
  inside --> left
  expected --> cancelled
  expected --> no_show
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/visits/` | список · `operations.visitor_management.view` | planned |
| POST | `/api/v1/visits/` | создать · `operations.visitor_management.create` | planned |
| GET | `/api/v1/visits/{id}/` | карточка · `operations.visitor_management.view` | planned |
| PATCH | `/api/v1/visits/{id}/` | изменить · `operations.visitor_management.update` | planned |
| DELETE | `/api/v1/visits/{id}/` | в архив (soft delete) · `operations.visitor_management.archive` | planned |
| POST | `/api/v1/visits/{id}/check-in/` | приход · `operations.visitor_management.update` | planned |
| POST | `/api/v1/visits/{id}/check-out/` | уход · `operations.visitor_management.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `operations.visitor_management.view`, `operations.visitor_management.create`, `operations.visitor_management.update`, `operations.visitor_management.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `visitor_arrived`

## 13. Бизнес-правила

- минимум персональных данных и срок хранения

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] список находящихся в здании
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- сотрудник видит только своих гостей
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
