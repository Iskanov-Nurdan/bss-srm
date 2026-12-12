# Списания (Write-offs)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `resources`

## 1. Назначение

Списание с комиссией и согласованием.

## 2. Бизнес-проблема

Имущество исчезает без акта.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `operator` | view, create | свой филиал |
| `chief_accountant` | view, approve | вся организация |
| `director` | view, approve | вся организация |
| `owner` | view | вся организация |

## 4. Функциональные требования

- акт
- согласование
- движения

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `WriteOff` — Акт списания (`resources_writeoff`)
- связанные: `Document`

## 7. Связи с другими модулями

- assets
- movements
- workflow

## 8. Пользовательские сценарии

- Директор утверждает списание сломанной мебели

## 9. Статусы и переходы

draft>approval>approved>executed; approval>rejected

```mermaid
stateDiagram-v2
  draft --> approval
  approval --> approved
  approved --> executed
  approval --> rejected
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/write-offs/` | список · `resources.write_offs.view` | planned |
| POST | `/api/v1/write-offs/` | создать · `resources.write_offs.create` | planned |
| GET | `/api/v1/write-offs/{id}/` | карточка · `resources.write_offs.view` | planned |
| PATCH | `/api/v1/write-offs/{id}/` | изменить · `resources.write_offs.update` | planned |
| DELETE | `/api/v1/write-offs/{id}/` | в архив (soft delete) · `resources.write_offs.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `resources.write_offs.view`, `resources.write_offs.create`, `resources.write_offs.approve`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `writeoff_approval`

## 13. Бизнес-правила

- движения создаются только при executed

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] акт в PDF
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- инициатор не утверждает свой акт
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
