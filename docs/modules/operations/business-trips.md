# Командировки (Business Trips)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `operations`

## 1. Назначение

Согласование, аванс, отчёт и табель.

## 2. Бизнес-проблема

Есть только тип отсутствия «командировка» без бюджета и отчёта.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view, create, update | только своё |
| `department_head` | view, approve | свой отдел |
| `director` | view, approve, export | вся организация |
| `accountant` | view, update | вся организация |
| `owner` | view, export | вся организация |

## 4. Функциональные требования

- заявка
- бюджет
- аванс
- отметка в табеле
- авансовый отчёт

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `BusinessTrip` — Командировка (`operations_businesstrip`)
- связанные: `AbsenceRequest`, `Advance`

## 7. Связи с другими модулями

- absences
- advances
- workflow

## 8. Пользовательские сценарии

- Сотрудник оформляет поездку, после одобрения создаётся отсутствие trip

## 9. Статусы и переходы

draft>approval>approved>in_progress>reporting>closed; approval>rejected; >cancelled

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/business-trips/` | список · `operations.business_trips.view` | planned |
| POST | `/api/v1/business-trips/` | создать · `operations.business_trips.create` | planned |
| GET | `/api/v1/business-trips/{id}/` | карточка · `operations.business_trips.view` | planned |
| PATCH | `/api/v1/business-trips/{id}/` | изменить · `operations.business_trips.update` | planned |
| DELETE | `/api/v1/business-trips/{id}/` | в архив (soft delete) · `operations.business_trips.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `operations.business_trips.view`, `operations.business_trips.create`, `operations.business_trips.update`, `operations.business_trips.approve`, `operations.business_trips.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `trip_decided`, `trip_report_due`

## 13. Бизнес-правила

- табель меняется только через AbsenceRequest

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] одобрение создаёт ровно одну заявку отсутствия
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- пересечение с отпуском даёт 409
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
