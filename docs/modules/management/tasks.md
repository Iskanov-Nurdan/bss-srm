# Задачи (Tasks)

**Статус:** Existing · **Фаза:** — · **Приоритет:** —

**Код:** `apps/tasks, frontend/src/features/tasks`

## 1. Назначение

Постановка, исполнение и контроль задач и межотдельных поручений.

## 2. Бизнес-проблема

Решена в MVP; расширяется связями с новыми доменами.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view, create, update | только своё |
| `department_head` | view, create, update, archive, approve | свой отдел |
| `deputy_director` | view, create, update, archive, approve | свой отдел |
| `director` | view, create, update, archive, approve, export | вся организация |
| `observer` | view | свой отдел |

Это целевое распределение. Фактические права сегодня определяются 6 ролями и кодом (см. `docs/security/ACCESS_CONTROL.md`).

## 4. Функциональные требования

- (есть) список, мои, Kanban, просроченные, state machine из 10 действий, соисполнители, наблюдатели, комментарии, вложения, связь с документами, неизменяемая история, напоминания
- (нет) проект у задачи, подзадачи и чек-листы, повторяющиеся задачи, @упоминания, массовые операции

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- существующие модели: `Task`, `TaskMember`, `TaskComment`, `TaskHistory`, `TaskAttachment`, `TaskReminder`

## 7. Связи с другими модулями

- projects
- documents
- calendar
- workflow (задачи из шагов процесса)
- comms (решения встреч)

## 8. Пользовательские сценарии

- Начальник назначает задачу, исполнитель сдаёт на проверку, проверяющий принимает с оценкой
- Сотрудник отправляет поручение в другой отдел

## 9. Статусы и переходы

new>assigned>in_progress>on_review>done; in_progress>done (без проверки); assigned,in_progress>paused>resume; new,assigned>rejected; любой незавершённый>cancelled; done,rejected>reopen

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/tasks/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/tasks/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/tasks/board/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/tasks/{pk}/` | см. `docs/api-contract.md` | есть |
| PATCH | `/api/v1/tasks/{pk}/` | см. `docs/api-contract.md` | есть |
| DELETE | `/api/v1/tasks/{pk}/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/tasks/{pk}/assign/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/tasks/{pk}/transition/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/tasks/{pk}/comments/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/tasks/{pk}/comments/` | см. `docs/api-contract.md` | есть |
| DELETE | `/api/v1/tasks/{pk}/comments/{comment_id}/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/tasks/{pk}/history/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/tasks/{pk}/attachments/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/tasks/{pk}/attachments/{attachment_id}/download/` | см. `docs/api-contract.md` | есть |
| DELETE | `/api/v1/tasks/{pk}/attachments/{attachment_id}/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/tasks/{pk}/watchers/` | см. `docs/api-contract.md` | есть |
| DELETE | `/api/v1/tasks/{pk}/watchers/{user_id}/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/tasks/{pk}/documents/` | см. `docs/api-contract.md` | есть |
| DELETE | `/api/v1/tasks/{pk}/documents/{document_id}/` | см. `docs/api-contract.md` | есть |

## 11. Permissions

Существующие коды: `tasks.create`, `tasks.manage`

## 12. Уведомления

Существующие типы: `task_assigned`, `task_unassigned`, `request_received`, `task_deadline_changed`, `task_comment`, `task_deadline_soon`, `task_overdue`, `task_review_requested`, `task_returned`, `task_status_changed`

## 13. Бизнес-правила

- смена статуса только через tasks.services.transition()
- мутации под select_for_update

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 при несовпадении expected_status
- 403 действие не разрешено роли

## 15. Критерии приёмки

- [ ] существующие тесты state machine и матрицы доступа остаются зелёными после любых расширений
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- добавление Task.project не меняет видимость задачи
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
