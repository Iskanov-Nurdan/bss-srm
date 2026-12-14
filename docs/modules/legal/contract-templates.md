# Шаблоны договоров (Contract Templates)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `legal`

## 1. Назначение

Шаблоны с переменными.

## 2. Бизнес-проблема

Договоры копируют из старых.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `lawyer` | view, create, update, archive | вся организация |
| `education_manager` | view | вся организация |
| `hr_manager` | view | вся организация |
| `sales_manager` | view | вся организация |

## 4. Функциональные требования

- переменные
- предпросмотр
- генерация DOCX/PDF

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `ContractTemplate` — Шаблон договора (`legal_contracttemplate`)
- связанные: `Document`

## 7. Связи с другими модулями

- documents
- contracts

## 8. Пользовательские сценарии

- Юрист обновляет шаблон договора обучения

## 9. Статусы и переходы

активен > неактивен

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/contract-templates/` | список · `legal.contract_templates.view` | planned |
| POST | `/api/v1/contract-templates/` | создать · `legal.contract_templates.create` | planned |
| GET | `/api/v1/contract-templates/{id}/` | карточка · `legal.contract_templates.view` | planned |
| PATCH | `/api/v1/contract-templates/{id}/` | изменить · `legal.contract_templates.update` | planned |
| DELETE | `/api/v1/contract-templates/{id}/` | в архив (soft delete) · `legal.contract_templates.archive` | planned |
| POST | `/api/v1/contract-templates/{id}/render/` | сгенерировать · `legal.contract_templates.view` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `legal.contract_templates.view`, `legal.contract_templates.create`, `legal.contract_templates.update`, `legal.contract_templates.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- переменные подставляются без исполнения кода шаблона

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] старые договоры не меняются
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- инъекция в переменную не исполняется
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
