# Зачисления (Enrollments)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `education`

## 1. Назначение

Связь студента с группой: договор, цена, срок.

## 2. Бизнес-проблема

Нет основания для начислений.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `education_manager` | view, create, update, approve, export | свой филиал |
| `operator` | view, create | свой филиал |
| `accountant` | view | вся организация |
| `curator` | view | свои группы |
| `student` | view | только своё |
| `guardian` | view | только своё |

## 4. Функциональные требования

- зачисление
- договор
- цена
- перевод между группами
- пауза
- отчисление
- начисления

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Enrollment` — Зачисление студента в группу (`education_enrollment`)
- связанные: `Contract`, `Group`, `Student`

## 7. Связи с другими модулями

- contracts
- finance/invoices
- workflow

## 8. Пользовательские сценарии

- Оператор зачисляет, система создаёт договор и счёт

## 9. Статусы и переходы

pending>active>paused>active; active>completed|dropped|transferred

```mermaid
stateDiagram-v2
  pending --> active
  active --> paused
  paused --> active
  active --> completed
  active --> dropped
  active --> transferred
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/enrollments/` | список · `education.enrollments.view` | planned |
| POST | `/api/v1/enrollments/` | создать · `education.enrollments.create` | planned |
| GET | `/api/v1/enrollments/{id}/` | карточка · `education.enrollments.view` | planned |
| PATCH | `/api/v1/enrollments/{id}/` | изменить · `education.enrollments.update` | planned |
| DELETE | `/api/v1/enrollments/{id}/` | в архив (soft delete) · `education.enrollments.archive` | planned |
| POST | `/api/v1/enrollments/{id}/activate/` | активировать · `education.enrollments.approve` | planned |
| POST | `/api/v1/enrollments/{id}/transfer/` | перевод · `education.enrollments.update` | planned |
| POST | `/api/v1/enrollments/{id}/drop/` | отчисление · `education.enrollments.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.enrollments.view`, `education.enrollments.create`, `education.enrollments.update`, `education.enrollments.approve`, `education.enrollments.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `student_enrolled`, `enrollment_dropped`

## 13. Бизнес-правила

- одно живое зачисление на пару студент—группа
- активация после договора (и оплаты, если так настроено)

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 already_enrolled, group_full, contract_required

## 15. Критерии приёмки

- [ ] Idempotency-Key обязателен на создании
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- двойной POST создаёт одно зачисление и один счёт
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
