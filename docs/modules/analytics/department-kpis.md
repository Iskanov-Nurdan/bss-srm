# KPI отделов (Department KPIs)

**Статус:** Planned · **Фаза:** Phase 5 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `analytics (KpiTarget и KpiSnapshot)`

## 1. Назначение

Цели и факт по отделам.

## 2. Бизнес-проблема

У отделов нет измеримых целей.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `department_head` | view | свой отдел |
| `deputy_director` | view, update | свой отдел |
| `director` | view, create, update, export | вся организация |
| `owner` | view, export | вся организация |

## 4. Функциональные требования

- цели на период
- ежедневный снимок
- светофор

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- своих таблиц нет: analytics (KpiTarget и KpiSnapshot)

## 7. Связи с другими модулями

- analytics/executive

## 8. Пользовательские сценарии

- Директор задаёт цель «задачи в срок 90%»

## 9. Статусы и переходы

нет

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/analytics/kpis/` | значения · `analytics.department_kpis.view` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `analytics.department_kpis.view`, `analytics.department_kpis.create`, `analytics.department_kpis.update`, `analytics.department_kpis.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- снимки неизменяемы

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] история значений сохраняется
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- пересчёт не переписывает прошлые периоды
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
