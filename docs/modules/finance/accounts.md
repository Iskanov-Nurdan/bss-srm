# Счета и кассы (Accounts)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `finance`

## 1. Назначение

Расчётные счета, кассы, кошельки компаний.

## 2. Бизнес-проблема

Остатки не сходятся.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `chief_accountant` | view, create, update, archive | вся организация |
| `accountant` | view | своя компания |
| `director` | view | вся организация |
| `owner` | view | вся организация |

## 4. Функциональные требования

- счета по компаниям
- валюта
- остаток на дату

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `FinAccount` — Расчётный счёт или касса (`finance_finaccount`)
- связанные: `Company`

## 7. Связи с другими модулями

- transactions
- cash
- reconciliation

## 8. Пользовательские сценарии

- Главбух открывает кассу филиала

## 9. Статусы и переходы

активен > закрыт

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/fin-accounts/` | список · `finance.accounts.view` | planned |
| POST | `/api/v1/fin-accounts/` | создать · `finance.accounts.create` | planned |
| GET | `/api/v1/fin-accounts/{id}/` | карточка · `finance.accounts.view` | planned |
| PATCH | `/api/v1/fin-accounts/{id}/` | изменить · `finance.accounts.update` | planned |
| DELETE | `/api/v1/fin-accounts/{id}/` | в архив (soft delete) · `finance.accounts.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `finance.accounts.view`, `finance.accounts.create`, `finance.accounts.update`, `finance.accounts.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- счёт с операциями не удаляется

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] остаток вычисляется, а не вводится
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- операция в чужой компании отклоняется
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
