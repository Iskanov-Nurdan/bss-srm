# Договоры (Contracts)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `legal`

## 1. Назначение

Единый реестр договоров всех доменов.

## 2. Бизнес-проблема

Договоры лежат файлами без сроков.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `lawyer` | view, create, update, archive, export | вся организация |
| `director` | view, approve, export | вся организация |
| `chief_accountant` | view | вся организация |
| `hr_manager` | view, create, update | вся организация |
| `education_manager` | view, create | свой филиал |
| `sales_manager` | view, create | только своё |
| `owner` | view, export | вся организация |

## 4. Функциональные требования

- нумерация
- версии
- согласование
- подписание
- сроки
- продление
- расторжение

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Contract` — Договор (общий для HR, Education, CRM, закупок) (`legal_contract`)
- связанные: `Company`, `ContractTemplate`, `Counterparty`

## 7. Связи с другими модулями

- documents
- counterparties
- workflow
- finance

## 8. Пользовательские сценарии

- Менеджер создаёт договор по шаблону, юрист проверяет, директор подписывает

## 9. Статусы и переходы

draft>review>approval>signing>active>expired|terminated>archived; review,approval>draft

```mermaid
stateDiagram-v2
  draft --> review
  review --> approval
  approval --> signing
  signing --> active
  active --> expired
  active --> terminated
  expired --> archived
  terminated --> archived
  review --> draft
  approval --> draft
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/contracts/` | список · `legal.contracts.view` | planned |
| POST | `/api/v1/contracts/` | создать · `legal.contracts.create` | planned |
| GET | `/api/v1/contracts/{id}/` | карточка · `legal.contracts.view` | planned |
| PATCH | `/api/v1/contracts/{id}/` | изменить · `legal.contracts.update` | planned |
| DELETE | `/api/v1/contracts/{id}/` | в архив (soft delete) · `legal.contracts.archive` | planned |
| POST | `/api/v1/contracts/{id}/versions/` | новая версия · `legal.contracts.update` | planned |
| POST | `/api/v1/contracts/{id}/transition/` | статус · `legal.contracts.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `legal.contracts.view`, `legal.contracts.create`, `legal.contracts.update`, `legal.contracts.archive`, `legal.contracts.approve`, `legal.contracts.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `contract_review`, `contract_signed`, `contract_expiring`

## 13. Бизнес-правила

- после active текст не меняется, только допсоглашением
- confidential не виден super_admin

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 invalid_state

## 15. Критерии приёмки

- [ ] по любому договору видно, кто и когда согласовал какую версию
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- согласование относится к конкретной версии
- новая версия сбрасывает маршрут
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403

## Открытые вопросы

- `OPEN QUESTION`: Минимальный реестр договоров нужен уже в фазе 2 для зачислений — подтвердить
