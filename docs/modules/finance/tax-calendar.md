# Налоговый календарь (Tax Calendar)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `finance`

## 1. Назначение

Сроки отчётности и платежей с напоминаниями. Расчёта налогов нет.

## 2. Бизнес-проблема

Сроки пропускаются.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `accountant` | view, create, update | своя компания |
| `chief_accountant` | view, create, update, archive | вся организация |
| `director` | view | вся организация |
| `owner` | view | вся организация |

## 4. Функциональные требования

- повторяющиеся события
- ответственный
- задача
- напоминания

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `TaxEvent` — Событие налогового календаря (`finance_taxevent`)
- связанные: `Company`, `Task`

## 7. Связи с другими модулями

- tasks
- calendar

## 8. Пользовательские сценарии

- За 5 дней до срока бухгалтер получает задачу

## 9. Статусы и переходы

upcoming>done|overdue

```mermaid
stateDiagram-v2
  upcoming --> done
  upcoming --> overdue
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/tax-events/` | список · `finance.tax_calendar.view` | planned |
| POST | `/api/v1/tax-events/` | создать · `finance.tax_calendar.create` | planned |
| GET | `/api/v1/tax-events/{id}/` | карточка · `finance.tax_calendar.view` | planned |
| PATCH | `/api/v1/tax-events/{id}/` | изменить · `finance.tax_calendar.update` | planned |
| DELETE | `/api/v1/tax-events/{id}/` | в архив (soft delete) · `finance.tax_calendar.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `finance.tax_calendar.view`, `finance.tax_calendar.create`, `finance.tax_calendar.update`, `finance.tax_calendar.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `tax_due_soon`, `tax_overdue`

## 13. Бизнес-правила

- следующая дата создаётся после выполнения

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] просрочка видна главбуху
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- повторный запуск не дублирует задачу
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
