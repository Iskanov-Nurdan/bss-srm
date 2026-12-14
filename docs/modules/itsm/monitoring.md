# Мониторинг (Monitoring)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `itsm`

## 1. Назначение

Доступность сервисов и внутренний healthcheck.

## 2. Бизнес-проблема

Сейчас есть только /health и healthcheck контейнеров, без оповещений.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `it_admin` | view, create, update, archive | вся организация |
| `developer` | view | вся организация |

## 4. Функциональные требования

- http/tcp/tls проверки
- heartbeat
- оповещение
- инцидент из алерта

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `MonitorCheck` — Проверка доступности (`itsm_monitorcheck`)
- связанные: `InfraResource`

## 7. Связи с другими модулями

- incidents
- notifications

## 8. Пользовательские сценарии

- Сервис недоступен 3 проверки подряд — алерт

## 9. Статусы и переходы

up, down, unknown

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/monitor-checks/` | список · `itsm.monitoring.view` | planned |
| POST | `/api/v1/monitor-checks/` | создать · `itsm.monitoring.create` | planned |
| GET | `/api/v1/monitor-checks/{id}/` | карточка · `itsm.monitoring.view` | planned |
| PATCH | `/api/v1/monitor-checks/{id}/` | изменить · `itsm.monitoring.update` | planned |
| DELETE | `/api/v1/monitor-checks/{id}/` | в архив (soft delete) · `itsm.monitoring.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `itsm.monitoring.view`, `itsm.monitoring.create`, `itsm.monitoring.update`, `itsm.monitoring.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `monitor_down`, `monitor_up`

## 13. Бизнес-правила

- метрики хоста — внешний инструмент (см. INTEGRATION_ARCHITECTURE), здесь только проверки
- мониторинг самой платформы обязан быть внешним

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] алерт не повторяется до восстановления
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- запрет проверок приватных диапазонов без allowlist
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
