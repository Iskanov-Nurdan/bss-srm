# Оценка персонала (Employee Performance)

**Статус:** Planned · **Фаза:** Phase 5 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `hr`

## 1. Назначение

Периодическая оценка и рейтинг на прозрачных метриках.

## 2. Бизнес-проблема

Есть только оценка качества задач.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view | только своё |
| `department_head` | view, update, approve | свой отдел |
| `hr_manager` | view, create, update, export | вся организация |
| `director` | view, approve, export | вся организация |
| `owner` | view, export | вся организация |

## 4. Функциональные требования

- цикл
- самооценка
- оценка руководителя
- калибровка
- метрики из задач и табеля

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `PerformanceCycle` — Цикл оценки персонала (`hr_performancecycle`)
- `PerformanceReview` — Оценка сотрудника в цикле (`hr_performancereview`)
- связанные: `Employment`

## 7. Связи с другими модулями

- tasks
- timesheets
- analytics

## 8. Пользовательские сценарии

- HR запускает полугодовой цикл

## 9. Статусы и переходы

self>manager>calibration>acknowledged

```mermaid
stateDiagram-v2
  self --> manager
  manager --> calibration
  calibration --> acknowledged
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/performance-cycles/` | список · `hr.employee_performance.view` | planned |
| POST | `/api/v1/performance-cycles/` | создать · `hr.employee_performance.create` | planned |
| GET | `/api/v1/performance-cycles/{id}/` | карточка · `hr.employee_performance.view` | planned |
| PATCH | `/api/v1/performance-cycles/{id}/` | изменить · `hr.employee_performance.update` | planned |
| DELETE | `/api/v1/performance-cycles/{id}/` | в архив (soft delete) · `hr.employee_performance.archive` | planned |
| GET | `/api/v1/performance-reviews/` | список · `hr.employee_performance.view` | planned |
| POST | `/api/v1/performance-reviews/` | создать · `hr.employee_performance.create` | planned |
| GET | `/api/v1/performance-reviews/{id}/` | карточка · `hr.employee_performance.view` | planned |
| PATCH | `/api/v1/performance-reviews/{id}/` | изменить · `hr.employee_performance.update` | planned |
| DELETE | `/api/v1/performance-reviews/{id}/` | в архив (soft delete) · `hr.employee_performance.archive` | planned |
| POST | `/api/v1/performance-reviews/{id}/submit/` | передать дальше · `hr.employee_performance.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `hr.employee_performance.view`, `hr.employee_performance.create`, `hr.employee_performance.update`, `hr.employee_performance.approve`, `hr.employee_performance.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `review_assigned`, `review_ready`

## 13. Бизнес-правила

- сотрудник не видит оценку до калибровки

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] балл воспроизводим из сохранённых входных данных
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- коллега не видит чужую оценку
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
