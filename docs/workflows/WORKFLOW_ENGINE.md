# Workflow Engine

Статус: planned (ADR-007). Таблицы: `WorkflowDefinition`, `WorkflowInstance`, `WorkflowStep`, `WorkflowAssignee`, `Delegation`.

## Ответственность

Движок: маршрут, согласующие, решения, сроки, эскалация, история. Домен: объект, его статусы, действия после решения.

## Описание процесса

Хранится в репозитории, загружается миграцией, версионируется; запущенный экземпляр идёт по своей версии.

```json
{
  "code": "expense_approval",
  "version": 1,
  "object_type": "service_request",
  "trigger": "request.submitted",
  "steps": [
    {"key": "head", "approvers": {"rule": "department_manager"}, "mode": "any", "due_hours": 24,
     "escalate_to": {"rule": "role", "role": "director"}},
    {"key": "accounting", "approvers": {"rule": "role", "role": "chief_accountant", "scope": "company"}, "mode": "any", "due_hours": 48},
    {"key": "director", "when": {"field": "amount", "gte": "LIMIT_DIRECTOR"}, "approvers": {"rule": "role", "role": "director"}}
  ],
  "on_approved": "requests.approve",
  "on_rejected": "requests.reject"
}
```

Условия — только декларативные сравнения полей контекста (`eq`, `gte`, `in`); исполняемых выражений нет.

## Правила согласующих

`department_manager`, `role` (с областью), `user_field` (например владелец объекта), `explicit`. Инициатор всегда исключается; пустой список → следующий уровень (head → deputy → director, как `department_managers_for_notify`), иначе экземпляр `failed` и алерт администратору — процесс не «проходит сам».

## Жизненный цикл

```mermaid
stateDiagram-v2
  [*] --> running
  running --> approved: все шаги одобрены
  running --> rejected: отказ
  running --> cancelled: инициатор отозвал
  running --> failed: некому согласовать
```

## Интерфейс для домена

```python
workflow.start(code, obj, initiator, context)            # внутри транзакции домена
workflow.decide(step, user, decision, comment)           # select_for_update на instance
workflow.cancel(instance, user, reason)
workflow.register_handler("requests.approve", fn)        # выполняется в той же транзакции, что и последнее решение
```

Изменение объекта после отправки отменяет экземпляр и требует отправить заново.

## Сроки и эскалация

Beat каждые 5 минут: напоминание за 25% до срока (`approval_overdue` после), эскалация один раз (`escalated_at`). Замещение (`Delegation`) подставляет замещающего с пометкой `delegated_from`.

## История и уведомления

Каждое решение — строка `WorkflowAssignee` + `AuditLog`; уведомления `approval_requested`, `approval_decided`, `approval_overdue`, `approval_escalated` через `notify()` с `dedup_key`.
