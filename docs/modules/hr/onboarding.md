# Приём и адаптация (Onboarding)

**Статус:** Planned · **Фаза:** Phase 1 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `hr`

## 1. Назначение

Чек-лист приёма: учётка, доступы, техника, обучение, документы.

## 2. Бизнес-проблема

Шаги приёма забываются.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `hr_manager` | view, create, update, archive | вся организация |
| `department_head` | view, update | свой отдел |
| `it_admin` | view, update | вся организация |
| `employee` | view | только своё |

## 4. Функциональные требования

- шаблоны по отделам
- запуск при приёме
- задачи ответственным
- блокирующие пункты

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `ChecklistTemplate` — Шаблон онбординга или офбординга (`hr_checklisttemplate`)
- `ChecklistRun` — Выполнение чек-листа по сотруднику (`hr_checklistrun`)
- связанные: `Department`, `Employment`

## 7. Связи с другими модулями

- tasks
- itsm (доступы)
- resources (выдача)
- workflow

## 8. Пользовательские сценарии

- При приёме IT получает задачу создать доступы

## 9. Статусы и переходы

active>done; active>cancelled

```mermaid
stateDiagram-v2
  active --> done
  active --> cancelled
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/checklist-templates/` | список · `hr.onboarding.view` | planned |
| POST | `/api/v1/checklist-templates/` | создать · `hr.onboarding.create` | planned |
| GET | `/api/v1/checklist-templates/{id}/` | карточка · `hr.onboarding.view` | planned |
| PATCH | `/api/v1/checklist-templates/{id}/` | изменить · `hr.onboarding.update` | planned |
| DELETE | `/api/v1/checklist-templates/{id}/` | в архив (soft delete) · `hr.onboarding.archive` | planned |
| GET | `/api/v1/checklist-runs/` | список · `hr.onboarding.view` | planned |
| POST | `/api/v1/checklist-runs/` | создать · `hr.onboarding.create` | planned |
| GET | `/api/v1/checklist-runs/{id}/` | карточка · `hr.onboarding.view` | planned |
| PATCH | `/api/v1/checklist-runs/{id}/` | изменить · `hr.onboarding.update` | planned |
| DELETE | `/api/v1/checklist-runs/{id}/` | в архив (soft delete) · `hr.onboarding.archive` | planned |
| POST | `/api/v1/checklist-runs/{id}/items/{item_id}/complete/` | закрыть пункт · `hr.onboarding.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `hr.onboarding.view`, `hr.onboarding.create`, `hr.onboarding.update`, `hr.onboarding.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `onboarding_started`, `checklist_item_overdue`

## 13. Бизнес-правила

- статус Employment active только после блокирующих пунктов

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] запуск автоматический по событию приёма
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- повторное событие не создаёт второй чек-лист
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
