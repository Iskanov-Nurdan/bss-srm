# Скидки (Discounts)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `education`

## 1. Назначение

Скидки с основанием и согласованием.

## 2. Бизнес-проблема

Скидки не контролируются.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `education_manager` | view, create | свой филиал |
| `chief_accountant` | view, approve | вся организация |
| `director` | view, approve | вся организация |
| `operator` | view, create | свой филиал |
| `owner` | view | вся организация |

## 4. Функциональные требования

- процент или сумма
- период
- согласование сверх порога

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Discount` — Скидка зачисления (`education_discount`)
- связанные: `Enrollment`

## 7. Связи с другими модулями

- enrollments
- finance
- workflow

## 8. Пользовательские сценарии

- Менеджер просит 20%, директор согласует

## 9. Статусы и переходы

requested>approved|rejected; approved>cancelled

```mermaid
stateDiagram-v2
  requested --> approved
  requested --> rejected
  approved --> cancelled
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/discounts/` | список · `education.discounts.view` | planned |
| POST | `/api/v1/discounts/` | создать · `education.discounts.create` | planned |
| GET | `/api/v1/discounts/{id}/` | карточка · `education.discounts.view` | planned |
| PATCH | `/api/v1/discounts/{id}/` | изменить · `education.discounts.update` | planned |
| DELETE | `/api/v1/discounts/{id}/` | в архив (soft delete) · `education.discounts.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.discounts.view`, `education.discounts.create`, `education.discounts.approve`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `discount_decided`

## 13. Бизнес-правила

- применяется только approved
- не уменьшает уже оплаченные счета

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 discount_exceeds_amount

## 15. Критерии приёмки

- [ ] порог согласования настраивается
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- самосогласование запрещено
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403

## Открытые вопросы

- `OPEN QUESTION`: Пороги скидок и кто согласует?
