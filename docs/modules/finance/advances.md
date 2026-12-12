# Авансы (Advances)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `finance`

## 1. Назначение

Авансы с удержанием в расчёте.

## 2. Бизнес-проблема

Удержания забываются.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view, create | только своё |
| `chief_accountant` | view, approve | вся организация |
| `director` | view, approve | вся организация |
| `accountant` | view, update | своя компания |
| `owner` | view | вся организация |

## 4. Функциональные требования

- заявка
- согласование
- выплата
- удержание

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Advance` — Аванс сотруднику (`finance_advance`)
- связанные: `Employment`, `Payment`, `Payslip`

## 7. Связи с другими модулями

- payroll
- payments

## 8. Пользовательские сценарии

- Сотрудник просит аванс

## 9. Статусы и переходы

requested>approved>paid>withheld; requested>rejected|cancelled

```mermaid
stateDiagram-v2
  requested --> approved
  approved --> paid
  paid --> withheld
  requested --> rejected
  requested --> cancelled
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/advances/` | список · `finance.advances.view` | planned |
| POST | `/api/v1/advances/` | создать · `finance.advances.create` | planned |
| GET | `/api/v1/advances/{id}/` | карточка · `finance.advances.view` | planned |
| PATCH | `/api/v1/advances/{id}/` | изменить · `finance.advances.update` | planned |
| DELETE | `/api/v1/advances/{id}/` | в архив (soft delete) · `finance.advances.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `finance.advances.view`, `finance.advances.create`, `finance.advances.update`, `finance.advances.approve`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `advance_decided`

## 13. Бизнес-правила

- лимит от ставки (настраивается)

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 advance_limit

## 15. Критерии приёмки

- [ ] выплаченный аванс удержан ровно один раз
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- повторный расчёт не удваивает удержание
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
