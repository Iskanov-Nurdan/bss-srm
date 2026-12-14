# Дебиторская задолженность (Accounts Receivable)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `finance (отчёт по Invoice и PaymentAllocation)`

## 1. Назначение

Долги по возрасту и напоминания.

## 2. Бизнес-проблема

Долги не взыскиваются вовремя.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `accountant` | view, export | своя компания |
| `chief_accountant` | view, export | вся организация |
| `director` | view, export | вся организация |
| `education_manager` | view | свой филиал |
| `owner` | view, export | вся организация |

## 4. Функциональные требования

- aging 0–30, 31–60, 60+
- напоминания
- передача юристам

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- своих таблиц нет: finance (отчёт по Invoice и PaymentAllocation)

## 7. Связи с другими модулями

- invoices
- legal/claims
- notifications

## 8. Пользовательские сценарии

- Бухгалтер выгружает должников старше 30 дней

## 9. Статусы и переходы

нет

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/finance/receivables/` | реестр долгов · `finance.accounts_receivable.view` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `finance.accounts_receivable.view`, `finance.accounts_receivable.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `payment_overdue`

## 13. Бизнес-правила

- аннулированные счета не учитываются

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] сумма aging равна общей дебиторке
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- переплата не уменьшает чужой долг
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
