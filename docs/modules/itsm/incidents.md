# Инциденты (Incidents)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `itsm`

## 1. Назначение

Аварии: severity, хронология, разбор.

## 2. Бизнес-проблема

Разборы не проводятся.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `it_admin` | view, create, update | вся организация |
| `developer` | view, update | вся организация |
| `director` | view | вся организация |
| `owner` | view | вся организация |

## 4. Функциональные требования

- объявление
- командир
- статусные обновления
- postmortem
- задачи по итогам

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Incident` — Инцидент (`itsm_incident`)

## 7. Связи с другими модулями

- monitoring
- tasks
- announcements

## 8. Пользовательские сценарии

- Падает сервер, открывается sev1

## 9. Статусы и переходы

open>mitigated>resolved>postmortem>closed

```mermaid
stateDiagram-v2
  open --> mitigated
  mitigated --> resolved
  resolved --> postmortem
  postmortem --> closed
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/incidents/` | список · `itsm.incidents.view` | planned |
| POST | `/api/v1/incidents/` | создать · `itsm.incidents.create` | planned |
| GET | `/api/v1/incidents/{id}/` | карточка · `itsm.incidents.view` | planned |
| PATCH | `/api/v1/incidents/{id}/` | изменить · `itsm.incidents.update` | planned |
| DELETE | `/api/v1/incidents/{id}/` | в архив (soft delete) · `itsm.incidents.archive` | planned |
| POST | `/api/v1/incidents/{id}/transition/` | статус · `itsm.incidents.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `itsm.incidents.view`, `itsm.incidents.create`, `itsm.incidents.update`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `incident_opened`, `incident_resolved`

## 13. Бизнес-правила

- sev1 и sev2 требуют postmortem

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 postmortem_required

## 15. Критерии приёмки

- [ ] хронология неизменяема
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- закрытие sev1 без разбора отклоняется
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
