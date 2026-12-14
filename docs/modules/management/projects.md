# Проекты (Projects)

**Статус:** Planned · **Фаза:** Phase 1 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `projects`

## 1. Назначение

Группировать задачи в проекты с этапами и сроками.

## 2. Бизнес-проблема

Задачи не связаны в инициативы, прогресс проекта не виден.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view | только своё |
| `developer` | view, update | только своё |
| `department_head` | view, create, update, archive | свой отдел |
| `deputy_director` | view, create, update, archive | свой отдел |
| `it_admin` | view, create, update | свой отдел |

## 4. Функциональные требования

- проект с владельцем и участниками
- этапы
- nullable Task.project
- прогресс по задачам
- доска и список проекта

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Project` — Проект (`projects_project`)
- `Milestone` — Этап проекта (`projects_milestone`)
- связанные: `Department`

## 7. Связи с другими модулями

- tasks
- documents
- itsm (репозитории)
- finance (бюджет проекта позже)

## 8. Пользовательские сценарии

- Начальник IT заводит проект, добавляет участников и этапы
- Участник видит задачи проекта на Kanban

## 9. Статусы и переходы

draft>active>paused>active>done; draft,active,paused>cancelled

```mermaid
stateDiagram-v2
  draft --> active
  active --> paused
  paused --> active
  active --> done
  draft --> cancelled
  active --> cancelled
  paused --> cancelled
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/projects/` | список · `management.projects.view` | planned |
| POST | `/api/v1/projects/` | создать · `management.projects.create` | planned |
| GET | `/api/v1/projects/{id}/` | карточка · `management.projects.view` | planned |
| PATCH | `/api/v1/projects/{id}/` | изменить · `management.projects.update` | planned |
| DELETE | `/api/v1/projects/{id}/` | в архив (soft delete) · `management.projects.archive` | planned |
| GET | `/api/v1/milestones/` | список · `management.projects.view` | planned |
| POST | `/api/v1/milestones/` | создать · `management.projects.create` | planned |
| GET | `/api/v1/milestones/{id}/` | карточка · `management.projects.view` | planned |
| PATCH | `/api/v1/milestones/{id}/` | изменить · `management.projects.update` | planned |
| DELETE | `/api/v1/milestones/{id}/` | в архив (soft delete) · `management.projects.archive` | planned |
| POST | `/api/v1/projects/{id}/transition/` | смена статуса · `management.projects.update` | planned |
| PUT | `/api/v1/projects/{id}/members/` | состав · `management.projects.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `management.projects.view`, `management.projects.create`, `management.projects.update`, `management.projects.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `project_member_added`, `milestone_overdue`

## 13. Бизнес-правила

- членство в проекте даёт чтение проекта, но не задач вне visible_to()
- расширение видимости задач участникам требует отдельного решения

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 project_closed — изменения в done/cancelled

## 15. Критерии приёмки

- [ ] проект с 200 задачами открывается без N+1
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- посторонний получает 404 на чужой проект
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403

## Открытые вопросы

- `OPEN QUESTION`: Даёт ли участие в проекте доступ к задачам проекта из других отделов?
