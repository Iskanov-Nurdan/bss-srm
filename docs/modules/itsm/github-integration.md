# Интеграция с GitHub (GitHub Integration)

**Статус:** Planned · **Фаза:** Phase 6 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `itsm`

## 1. Назначение

Связать коммиты и PR с задачами, получать выкаты.

## 2. Бизнес-проблема

Связь кода и задач ручная.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `it_admin` | view, create, update, archive | вся организация |
| `developer` | view | вся организация |

## 4. Функциональные требования

- webhook с проверкой подписи
- разбор T-123
- статусы PR

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Repository` — Репозиторий GitHub (`itsm_repository`)
- связанные: `Project`

## 7. Связи с другими модулями

- platform.WebhookEvent
- tasks

## 8. Пользовательские сценарии

- Merge PR с T-123 добавляет запись в задачу

## 9. Статусы и переходы

подключён > отключён

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/repositories/` | список · `itsm.github_integration.view` | planned |
| POST | `/api/v1/repositories/` | создать · `itsm.github_integration.create` | planned |
| GET | `/api/v1/repositories/{id}/` | карточка · `itsm.github_integration.view` | planned |
| PATCH | `/api/v1/repositories/{id}/` | изменить · `itsm.github_integration.update` | planned |
| DELETE | `/api/v1/repositories/{id}/` | в архив (soft delete) · `itsm.github_integration.archive` | planned |
| POST | `/api/v1/integrations/github/webhook/` | приём (HMAC) · без JWT (подпись/throttle) | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `itsm.github_integration.view`, `itsm.github_integration.create`, `itsm.github_integration.update`, `itsm.github_integration.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- минимальные права GitHub App
- идемпотентность по delivery id
- статус задачи не меняется автоматически

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 401 bad_signature

## 15. Критерии приёмки

- [ ] повтор доставки не дублирует запись
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- поддельная подпись отклоняется
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
