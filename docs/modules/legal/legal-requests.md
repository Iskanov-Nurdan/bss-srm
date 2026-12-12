# Обращения к юристам (Legal Requests)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `legal`

## 1. Назначение

Очередь обращений с SLA.

## 2. Бизнес-проблема

Запросы идут устно.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view, create | только своё |
| `lawyer` | view, update, export | вся организация |
| `department_head` | view | свой отдел |
| `director` | view | вся организация |
| `owner` | view | вся организация |

## 4. Функциональные требования

- приём
- назначение
- переписка
- SLA

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `LegalRequest` — Обращение в юридический отдел (`legal_legalrequest`)
- связанные: `Contract`

## 7. Связи с другими модулями

- notifications
- contracts

## 8. Пользовательские сценарии

- Сотрудник просит проверить акт

## 9. Статусы и переходы

new>in_progress>waiting>in_progress>done; new>rejected

```mermaid
stateDiagram-v2
  new --> in_progress
  in_progress --> waiting
  waiting --> in_progress
  in_progress --> done
  new --> rejected
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/legal-requests/` | список · `legal.legal_requests.view` | planned |
| POST | `/api/v1/legal-requests/` | создать · `legal.legal_requests.create` | planned |
| GET | `/api/v1/legal-requests/{id}/` | карточка · `legal.legal_requests.view` | planned |
| PATCH | `/api/v1/legal-requests/{id}/` | изменить · `legal.legal_requests.update` | planned |
| DELETE | `/api/v1/legal-requests/{id}/` | в архив (soft delete) · `legal.legal_requests.archive` | planned |
| POST | `/api/v1/legal-requests/{id}/assign/` | назначить · `legal.legal_requests.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `legal.legal_requests.view`, `legal.legal_requests.create`, `legal.legal_requests.update`, `legal.legal_requests.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `legal_request_created`, `legal_request_done`

## 13. Бизнес-правила

- обращение видят автор, исполнитель и юристы

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] просроченные видны старшему юристу
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- коллега автора получает 404
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
