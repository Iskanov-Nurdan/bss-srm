# Внутреннее обучение (Internal Training)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `hr`

## 1. Назначение

Обязательное и добровольное обучение сотрудников.

## 2. Бизнес-проблема

Нет учёта инструктажей и сертификаций.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view | только своё |
| `hr_manager` | view, create, update, archive, export | вся организация |
| `department_head` | view, create, update | свой отдел |

## 4. Функциональные требования

- назначение
- отметка о прохождении
- срок действия
- переиспользование курсов Education

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `TrainingRecord` — Внутреннее обучение сотрудника (`hr_trainingrecord`)
- связанные: `Course`, `Document`, `Employment`

## 7. Связи с другими модулями

- education/courses
- onboarding

## 8. Пользовательские сценарии

- HR назначает инструктаж отделу

## 9. Статусы и переходы

assigned>in_progress>completed>expired

```mermaid
stateDiagram-v2
  assigned --> in_progress
  in_progress --> completed
  completed --> expired
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/training-records/` | список · `hr.internal_training.view` | planned |
| POST | `/api/v1/training-records/` | создать · `hr.internal_training.create` | planned |
| GET | `/api/v1/training-records/{id}/` | карточка · `hr.internal_training.view` | planned |
| PATCH | `/api/v1/training-records/{id}/` | изменить · `hr.internal_training.update` | planned |
| DELETE | `/api/v1/training-records/{id}/` | в архив (soft delete) · `hr.internal_training.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `hr.internal_training.view`, `hr.internal_training.create`, `hr.internal_training.update`, `hr.internal_training.archive`, `hr.internal_training.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `training_assigned`, `training_expiring`

## 13. Бизнес-правила

- просроченное обязательное обучение видно руководителю

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] отчёт по непрошедшим
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- сотрудник не отмечает прохождение сам
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
