# Дашборд руководителя (Executive Dashboard)

**Статус:** Planned · **Фаза:** Phase 5 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `analytics`

## 1. Назначение

Ключевые показатели организации на одном экране.

## 2. Бизнес-проблема

Нет сводной картины.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `owner` | view, export | вся организация |
| `director` | view, create, update, export | вся организация |
| `deputy_director` | view | свой отдел |

## 4. Функциональные требования

- финансы, набор, персонал, задачи
- план-факт
- тренды

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `KpiDefinition` — Определение показателя (`analytics_kpidefinition`)
- `KpiTarget` — Плановое значение (`analytics_kpitarget`)
- связанные: `Branch`, `Department`

## 7. Связи с другими модулями

- все домены через их read-сервисы

## 8. Пользовательские сценарии

- Собственник смотрит неделю по филиалам

## 9. Статусы и переходы

нет

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/kpi-definitions/` | список · `analytics.executive_dashboard.view` | planned |
| POST | `/api/v1/kpi-definitions/` | создать · `analytics.executive_dashboard.create` | planned |
| GET | `/api/v1/kpi-definitions/{id}/` | карточка · `analytics.executive_dashboard.view` | planned |
| PATCH | `/api/v1/kpi-definitions/{id}/` | изменить · `analytics.executive_dashboard.update` | planned |
| DELETE | `/api/v1/kpi-definitions/{id}/` | в архив (soft delete) · `analytics.executive_dashboard.archive` | planned |
| GET | `/api/v1/kpi-targets/` | список · `analytics.executive_dashboard.view` | planned |
| POST | `/api/v1/kpi-targets/` | создать · `analytics.executive_dashboard.create` | planned |
| GET | `/api/v1/kpi-targets/{id}/` | карточка · `analytics.executive_dashboard.view` | planned |
| PATCH | `/api/v1/kpi-targets/{id}/` | изменить · `analytics.executive_dashboard.update` | planned |
| DELETE | `/api/v1/kpi-targets/{id}/` | в архив (soft delete) · `analytics.executive_dashboard.archive` | planned |
| GET | `/api/v1/analytics/executive/` | сводка · `analytics.executive_dashboard.view` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `analytics.executive_dashboard.view`, `analytics.executive_dashboard.create`, `analytics.executive_dashboard.update`, `analytics.executive_dashboard.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- аналитика не читает таблицы доменов напрямую, только их селекторы или события

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] цифры сходятся с доменными отчётами
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- заместитель видит только свои отделы
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
