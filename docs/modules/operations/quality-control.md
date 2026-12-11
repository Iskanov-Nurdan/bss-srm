# Контроль качества (Quality Control)

**Статус:** Planned · **Фаза:** Phase 5 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `operations`

## 1. Назначение

Проверки занятий и процессов с действиями по итогам.

## 2. Бизнес-проблема

Качество оценивается неформально.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `education_manager` | view, create, update | свой филиал |
| `director` | view, create, update, export | вся организация |
| `teacher` | view | только своё |
| `curator` | view, create | свои группы |
| `owner` | view, export | вся организация |

## 4. Функциональные требования

- чек-листы
- оценка
- замечания
- задачи

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `QualityCheck` — Проверка качества (`operations_qualitycheck`)

## 7. Связи с другими модулями

- lessons
- tasks
- analytics

## 8. Пользовательские сценарии

- Менеджер посещает занятие и заполняет лист

## 9. Статусы и переходы

planned>done>actions>closed

```mermaid
stateDiagram-v2
  planned --> done
  done --> actions
  actions --> closed
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/quality-checks/` | список · `operations.quality_control.view` | planned |
| POST | `/api/v1/quality-checks/` | создать · `operations.quality_control.create` | planned |
| GET | `/api/v1/quality-checks/{id}/` | карточка · `operations.quality_control.view` | planned |
| PATCH | `/api/v1/quality-checks/{id}/` | изменить · `operations.quality_control.update` | planned |
| DELETE | `/api/v1/quality-checks/{id}/` | в архив (soft delete) · `operations.quality_control.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `operations.quality_control.view`, `operations.quality_control.create`, `operations.quality_control.update`, `operations.quality_control.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `quality_findings`

## 13. Бизнес-правила

- проверяемый видит результат после done

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] действия оформляются задачами
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- проверяемый не меняет оценку
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403

## Открытые вопросы

- `OPEN QUESTION`: Какие объекты и критерии проверяются?
