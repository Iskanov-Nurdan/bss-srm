# Воронка (Sales Pipeline)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `crm`

## 1. Назначение

Настройка воронок и этапов.

## 2. Бизнес-проблема

Процесс продаж не формализован.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `sales_manager` | view, update | свой филиал |
| `director` | view, create, update, archive | вся организация |
| `owner` | view | вся организация |

## 4. Функциональные требования

- этапы
- вероятности
- конверсия

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Pipeline` — Воронка (`crm_pipeline`)

## 7. Связи с другими модулями

- deals
- analytics

## 8. Пользовательские сценарии

- Директор настраивает воронку набора

## 9. Статусы и переходы

активна > неактивна

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/pipelines/` | список · `crm.sales_pipeline.view` | planned |
| POST | `/api/v1/pipelines/` | создать · `crm.sales_pipeline.create` | planned |
| GET | `/api/v1/pipelines/{id}/` | карточка · `crm.sales_pipeline.view` | planned |
| PATCH | `/api/v1/pipelines/{id}/` | изменить · `crm.sales_pipeline.update` | planned |
| DELETE | `/api/v1/pipelines/{id}/` | в архив (soft delete) · `crm.sales_pipeline.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `crm.sales_pipeline.view`, `crm.sales_pipeline.create`, `crm.sales_pipeline.update`, `crm.sales_pipeline.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- этап с открытыми сделками не удаляется

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] конверсия по этапам
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- удаление занятого этапа даёт 409
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
