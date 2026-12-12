# Данные для зарплаты (Payroll Data)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `hr`

## 1. Назначение

Ставки сотрудников с историей. Расчёт — в finance/payroll.

## 2. Бизнес-проблема

Ставки нигде не хранятся.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `hr_manager` | view, create, update | вся организация |
| `chief_accountant` | view, create, update, export | вся организация |
| `director` | view, approve | вся организация |
| `employee` | view | только своё |
| `owner` | view | вся организация |

## 4. Функциональные требования

- ставка по периодам
- тип начисления
- история
- доступ как к конфиденциальным данным

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `CompensationRecord` — Ставка сотрудника, история (конфиденциально) (`hr_compensationrecord`)
- связанные: `Employment`

## 7. Связи с другими модулями

- finance/payroll
- hr/employees

## 8. Пользовательские сценарии

- HR вносит новую ставку с даты, директор подтверждает

## 9. Статусы и переходы

запись действует с valid_from до следующей

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/compensation-records/` | список · `hr.payroll_data.view` | planned |
| POST | `/api/v1/compensation-records/` | создать · `hr.payroll_data.create` | planned |
| GET | `/api/v1/compensation-records/{id}/` | карточка · `hr.payroll_data.view` | planned |
| PATCH | `/api/v1/compensation-records/{id}/` | изменить · `hr.payroll_data.update` | planned |
| DELETE | `/api/v1/compensation-records/{id}/` | в архив (soft delete) · `hr.payroll_data.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `hr.payroll_data.view`, `hr.payroll_data.create`, `hr.payroll_data.update`, `hr.payroll_data.approve`, `hr.payroll_data.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- задним числом в закрытый период нельзя
- super_admin и начальник отдела не видят суммы

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 period_closed

## 15. Критерии приёмки

- [ ] каждый просмотр чужой ставки пишется в аудит
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- начальник отдела получает 404
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
