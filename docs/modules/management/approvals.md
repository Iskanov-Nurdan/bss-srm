# Согласования (Approvals)

**Статус:** Planned · **Фаза:** Phase 1 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `workflow`

## 1. Назначение

Единый «Мои согласования» поверх всех доменов.

## 2. Бизнес-проблема

Сейчас согласования зашиты в трёх местах timekeeping (сверхурочные, обмены, отсутствия) и повторялись бы в каждом новом модуле.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view | только своё |
| `department_head` | view, approve | свой отдел |
| `deputy_director` | view, approve | свой отдел |
| `director` | view, create, update, approve, export | вся организация |
| `super_admin` | view, create, update | вся организация |
| `owner` | view, approve | вся организация |

## 4. Функциональные требования

- инбокс согласований
- решение approve/reject/return
- замещение
- сроки и эскалация
- история

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `WorkflowDefinition` — Версия описания процесса (`workflow_workflowdefinition`)
- `WorkflowInstance` — Запущенный процесс по объекту (`workflow_workflowinstance`)

## 7. Связи с другими модулями

- все домены; см. docs/workflows/

## 8. Пользовательские сценарии

- Директор видит все ждущие решения в одном списке
- Уходящий в отпуск назначает замещающего

## 9. Статусы и переходы

running>approved|rejected|cancelled|failed; шаг: waiting>pending>approved|rejected|skipped|expired

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/workflow-definitions/` | список · `management.approvals.view` | planned |
| POST | `/api/v1/workflow-definitions/` | создать · `management.approvals.create` | planned |
| GET | `/api/v1/workflow-definitions/{id}/` | карточка · `management.approvals.view` | planned |
| PATCH | `/api/v1/workflow-definitions/{id}/` | изменить · `management.approvals.update` | planned |
| GET | `/api/v1/workflow-instances/` | список · `management.approvals.view` | planned |
| POST | `/api/v1/workflow-instances/` | создать · `management.approvals.create` | planned |
| GET | `/api/v1/workflow-instances/{id}/` | карточка · `management.approvals.view` | planned |
| PATCH | `/api/v1/workflow-instances/{id}/` | изменить · `management.approvals.update` | planned |
| GET | `/api/v1/approvals/` | мои ожидающие · `management.approvals.view` | planned |
| POST | `/api/v1/approvals/{step_id}/decide/` | решение · `management.approvals.approve` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `management.approvals.view`, `management.approvals.create`, `management.approvals.update`, `management.approvals.approve`, `management.approvals.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `approval_requested`, `approval_decided`, `approval_overdue`, `approval_escalated`

## 13. Бизнес-правила

- инициатор не согласует свой объект
- решение необратимо
- кворум any/all

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 invalid_state — шаг уже решён
- 409 version_conflict — объект изменён после отправки

## 15. Критерии приёмки

- [ ] решение и изменение объекта атомарны
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- двойное нажатие «Согласовать» даёт одно решение
- замещающий вне периода получает 403
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
