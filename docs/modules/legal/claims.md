# Претензии (Claims)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `legal`

## 1. Назначение

Входящие и исходящие претензии.

## 2. Бизнес-проблема

Сроки ответа пропускаются.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `lawyer` | view, create, update, export | вся организация |
| `director` | view, approve | вся организация |
| `chief_accountant` | view | вся организация |
| `owner` | view | вся организация |

## 4. Функциональные требования

- регистрация
- срок ответа
- связь с договором и долгом

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Claim` — Претензия (`legal_claim`)
- связанные: `Contract`, `Counterparty`

## 7. Связи с другими модулями

- contracts
- receivables
- cases

## 8. Пользовательские сценарии

- Юрист оформляет претензию по долгу

## 9. Статусы и переходы

draft>sent|received>answered>settled|escalated>closed

```mermaid
stateDiagram-v2
  draft --> sent
  draft --> received
  sent --> answered
  received --> answered
  answered --> settled
  answered --> escalated
  settled --> closed
  escalated --> closed
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/claims/` | список · `legal.claims.view` | planned |
| POST | `/api/v1/claims/` | создать · `legal.claims.create` | planned |
| GET | `/api/v1/claims/{id}/` | карточка · `legal.claims.view` | planned |
| PATCH | `/api/v1/claims/{id}/` | изменить · `legal.claims.update` | planned |
| DELETE | `/api/v1/claims/{id}/` | в архив (soft delete) · `legal.claims.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `legal.claims.view`, `legal.claims.create`, `legal.claims.update`, `legal.claims.approve`, `legal.claims.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `claim_deadline`

## 13. Бизнес-правила

- escalated создаёт дело

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] срок ответа контролируется
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- просрочка даёт уведомление один раз
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
