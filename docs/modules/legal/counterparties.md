# Контрагенты (Counterparties)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `directory`

## 1. Назначение

Единый справочник для юристов, финансов, продаж и закупок.

## 2. Бизнес-проблема

Одни и те же организации заводятся повторно.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `lawyer` | view, create, update, archive | вся организация |
| `accountant` | view, create, update | вся организация |
| `chief_accountant` | view, create, update, archive | вся организация |
| `sales_manager` | view, create, update | вся организация |
| `operator` | view | вся организация |

## 4. Функциональные требования

- ИНН
- реквизиты
- дубли
- слияние

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Counterparty` — Контрагент: организация или лицо (общий для Legal, CRM, Finance, закупок) (`directory_counterparty`)
- связанные: `Person`

## 7. Связи с другими модулями

- finance
- legal
- crm
- resources

## 8. Пользовательские сценарии

- Бухгалтер находит контрагента по ИНН

## 9. Статусы и переходы

активен > неактивен

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/counterparties/` | список · `legal.counterparties.view` | planned |
| POST | `/api/v1/counterparties/` | создать · `legal.counterparties.create` | planned |
| GET | `/api/v1/counterparties/{id}/` | карточка · `legal.counterparties.view` | planned |
| PATCH | `/api/v1/counterparties/{id}/` | изменить · `legal.counterparties.update` | planned |
| DELETE | `/api/v1/counterparties/{id}/` | в архив (soft delete) · `legal.counterparties.archive` | planned |
| POST | `/api/v1/counterparties/{id}/merge/` | слияние дублей · `legal.counterparties.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `legal.counterparties.view`, `legal.counterparties.create`, `legal.counterparties.update`, `legal.counterparties.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- ИНН уникален
- слияние переносит ссылки и пишет аудит

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 inn_exists

## 15. Критерии приёмки

- [ ] дубль по ИНН невозможен
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- слияние не теряет платежи
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
