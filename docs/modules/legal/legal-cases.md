# Судебные дела (Legal Cases)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `legal`

## 1. Назначение

Ведение дел и заседаний.

## 2. Бизнес-проблема

Нет истории дела.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `lawyer` | view, create, update, archive | вся организация |
| `director` | view | вся организация |
| `owner` | view | вся организация |

## 4. Функциональные требования

- события
- заседания в календаре
- документы

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `LegalCase` — Судебное дело (`legal_legalcase`)
- связанные: `Claim`

## 7. Связи с другими модулями

- claims
- calendar
- documents

## 8. Пользовательские сценарии

- Юрист добавляет заседание

## 9. Статусы и переходы

preparation>hearing>appeal>won|lost|settled>closed

```mermaid
stateDiagram-v2
  preparation --> hearing
  hearing --> appeal
  appeal --> won
  appeal --> lost
  appeal --> settled
  won --> closed
  lost --> closed
  settled --> closed
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/legal-cases/` | список · `legal.legal_cases.view` | planned |
| POST | `/api/v1/legal-cases/` | создать · `legal.legal_cases.create` | planned |
| GET | `/api/v1/legal-cases/{id}/` | карточка · `legal.legal_cases.view` | planned |
| PATCH | `/api/v1/legal-cases/{id}/` | изменить · `legal.legal_cases.update` | planned |
| DELETE | `/api/v1/legal-cases/{id}/` | в архив (soft delete) · `legal.legal_cases.archive` | planned |
| POST | `/api/v1/legal-cases/{id}/events/` | событие · `legal.legal_cases.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `legal.legal_cases.view`, `legal.legal_cases.create`, `legal.legal_cases.update`, `legal.legal_cases.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `hearing_soon`

## 13. Бизнес-правила

- все материалы confidential

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] хронология дела полная
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- сотрудник вне юротдела получает 404
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
