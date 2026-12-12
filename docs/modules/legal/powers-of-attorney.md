# Доверенности (Powers of Attorney)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `legal`

## 1. Назначение

Реестр доверенностей и сроков.

## 2. Бизнес-проблема

Действуют просроченные доверенности.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `lawyer` | view, create, update, archive, export | вся организация |
| `director` | view, approve | вся организация |
| `employee` | view | только своё |
| `owner` | view | вся организация |

## 4. Функциональные требования

- выдача
- отзыв
- сроки

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `PowerOfAttorney` — Доверенность (`legal_powerofattorney`)
- связанные: `Company`, `Document`, `Person`

## 7. Связи с другими модулями

- persons
- documents

## 8. Пользовательские сценарии

- За 14 дней юрист получает напоминание

## 9. Статусы и переходы

active>revoked|expired

```mermaid
stateDiagram-v2
  active --> revoked
  active --> expired
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/powers-of-attorney/` | список · `legal.powers_of_attorney.view` | planned |
| POST | `/api/v1/powers-of-attorney/` | создать · `legal.powers_of_attorney.create` | planned |
| GET | `/api/v1/powers-of-attorney/{id}/` | карточка · `legal.powers_of_attorney.view` | planned |
| PATCH | `/api/v1/powers-of-attorney/{id}/` | изменить · `legal.powers_of_attorney.update` | planned |
| DELETE | `/api/v1/powers-of-attorney/{id}/` | в архив (soft delete) · `legal.powers_of_attorney.archive` | planned |
| POST | `/api/v1/powers-of-attorney/{id}/revoke/` | отозвать · `legal.powers_of_attorney.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `legal.powers_of_attorney.view`, `legal.powers_of_attorney.create`, `legal.powers_of_attorney.update`, `legal.powers_of_attorney.archive`, `legal.powers_of_attorney.approve`, `legal.powers_of_attorney.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `poa_expiring`

## 13. Бизнес-правила

- увольнение инициирует отзыв

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] просроченные помечаются автоматически
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- offboarding показывает активные доверенности
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
