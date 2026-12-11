# Инфраструктура (Infrastructure)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `itsm`

## 1. Назначение

Реестр сервисов и ресурсов с владельцами.

## 2. Бизнес-проблема

Знания у одного человека.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `it_admin` | view, create, update, archive | вся организация |
| `developer` | view | вся организация |
| `director` | view | вся организация |
| `owner` | view | вся организация |

## 4. Функциональные требования

- типы
- окружения
- критичность
- зависимости

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `InfraResource` — Сервер, сервис, сеть (`itsm_infraresource`)

## 7. Связи с другими модулями

- servers
- monitoring
- docs

## 8. Пользовательские сценарии

- Админ видит критичные ресурсы prod

## 9. Статусы и переходы

действует > выведен

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/infra-resources/` | список · `itsm.infrastructure.view` | planned |
| POST | `/api/v1/infra-resources/` | создать · `itsm.infrastructure.create` | planned |
| GET | `/api/v1/infra-resources/{id}/` | карточка · `itsm.infrastructure.view` | planned |
| PATCH | `/api/v1/infra-resources/{id}/` | изменить · `itsm.infrastructure.update` | planned |
| DELETE | `/api/v1/infra-resources/{id}/` | в архив (soft delete) · `itsm.infrastructure.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `itsm.infrastructure.view`, `itsm.infrastructure.create`, `itsm.infrastructure.update`, `itsm.infrastructure.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- секреты не хранятся: только ссылка на хранилище

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] в ответах API нет паролей и ключей
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- поле secrets_ref не принимает значения, похожие на секрет
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
