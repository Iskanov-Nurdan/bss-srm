# Выкаты (Deployment Tracking)

**Статус:** Planned · **Фаза:** Phase 6 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `itsm`

## 1. Назначение

Журнал выкатов и откатов.

## 2. Бизнес-проблема

Неизвестно, что сейчас в prod.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `it_admin` | view, create | вся организация |
| `developer` | view | вся организация |
| `director` | view | вся организация |
| `owner` | view | вся организация |

## 4. Функциональные требования

- запись из CI или deploy.sh
- версия
- результат

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Deployment` — Факт выката (`itsm_deployment`)
- связанные: `InfraResource`, `Repository`

## 7. Связи с другими модулями

- github
- incidents

## 8. Пользовательские сценарии

- Инцидент показывает последние выкаты

## 9. Статусы и переходы

started>succeeded|failed>rolled_back

```mermaid
stateDiagram-v2
  started --> succeeded
  started --> failed
  succeeded --> rolled_back
  failed --> rolled_back
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/deployments/` | список · `itsm.deployment_tracking.view` | planned |
| POST | `/api/v1/deployments/` | создать · `itsm.deployment_tracking.create` | planned |
| GET | `/api/v1/deployments/{id}/` | карточка · `itsm.deployment_tracking.view` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `itsm.deployment_tracking.view`, `itsm.deployment_tracking.create`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- записи неизменяемы

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] приём по сервисному токену с одним правом
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- сервисный токен не читает другие данные
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
