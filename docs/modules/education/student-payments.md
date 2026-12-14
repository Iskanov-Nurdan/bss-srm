# Оплаты студентов (Student Payments)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `finance (канонический владелец — finance/payments и finance/invoices)`

## 1. Назначение

График начислений и оплат по зачислению.

## 2. Бизнес-проблема

Долги студентов считаются вручную.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `accountant` | view, create, update, export | вся организация |
| `chief_accountant` | view, create, update, approve, export | вся организация |
| `education_manager` | view | свой филиал |
| `student` | view | только своё |
| `guardian` | view | только своё |

## 4. Функциональные требования

- начисления по тарифу
- рассрочка
- приём в кассе и безналом
- квитанция
- долги

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- своих таблиц нет: finance (канонический владелец — finance/payments и finance/invoices)

## 7. Связи с другими модулями

- finance/invoices
- finance/payments
- enrollments

## 8. Пользовательские сценарии

- Родитель оплачивает месяц в кассе, получает квитанцию

## 9. Статусы и переходы

см. Invoice и Payment

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/students/{id}/balance/` | начислено, оплачено, долг · `education.student_payments.view` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.student_payments.view`, `education.student_payments.create`, `education.student_payments.update`, `education.student_payments.approve`, `education.student_payments.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `invoice_issued`, `payment_received`, `payment_overdue`

## 13. Бизнес-правила

- деньги живут только в finance
- Education хранит ссылки

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 duplicate_payment

## 15. Критерии приёмки

- [ ] баланс = сумма счетов − сумма распределений
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- повтор платежа с тем же Idempotency-Key и external_ref не проводит дважды
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
