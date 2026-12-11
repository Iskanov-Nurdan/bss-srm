# Единый справочник лиц (Identity Directory)

**Статус:** Planned · **Фаза:** Phase 1 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `directory`

## 1. Назначение

Один человек — одна запись Person; учётка, сотрудник, студент, представитель и клиент ссылаются на неё.

## 2. Бизнес-проблема

Сейчас персональные данные живут прямо в User, и другие роли человека негде хранить без дублей.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `hr_manager` | view, create, update | вся организация |
| `director` | view, update, export | вся организация |
| `operator` | view, create, update | свой филиал |
| `education_manager` | view, create, update | свой филиал |
| `sales_manager` | view, create, update | свой филиал |
| `super_admin` | view | вся организация |
| `owner` | view, export | вся организация |

## 4. Функциональные требования

- поиск дублей
- контакты
- удостоверения (отдельное право)
- слияние
- перенос ФИО из User поэтапно

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Person` — Физическое лицо, одно на всю систему (`directory_person`)
- `Employment` — Трудоустройство лица (история приёма, переводов, увольнения) (`hr_employment`)
- связанные: `Branch`, `Company`, `Contract`, `Position`

## 7. Связи с другими модулями

- accounts
- hr
- education
- crm
- legal

## 8. Пользовательские сценарии

- Оператор вводит телефон и получает уже существующего человека

## 9. Статусы и переходы

активна > объединена

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/persons/` | список · `platform.identity.view` | planned |
| POST | `/api/v1/persons/` | создать · `platform.identity.create` | planned |
| GET | `/api/v1/persons/{id}/` | карточка · `platform.identity.view` | planned |
| PATCH | `/api/v1/persons/{id}/` | изменить · `platform.identity.update` | planned |
| DELETE | `/api/v1/persons/{id}/` | в архив (soft delete) · `platform.identity.archive` | planned |
| GET | `/api/v1/employments/` | список · `platform.identity.view` | planned |
| POST | `/api/v1/employments/` | создать · `platform.identity.create` | planned |
| GET | `/api/v1/employments/{id}/` | карточка · `platform.identity.view` | planned |
| PATCH | `/api/v1/employments/{id}/` | изменить · `platform.identity.update` | planned |
| DELETE | `/api/v1/employments/{id}/` | в архив (soft delete) · `platform.identity.archive` | planned |
| GET | `/api/v1/persons/lookup/` | поиск дублей · `platform.identity.view` | planned |
| POST | `/api/v1/persons/{id}/merge/` | слияние · `platform.identity.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `platform.identity.view`, `platform.identity.create`, `platform.identity.update`, `platform.identity.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- доступ к Person не раскрывает роли человека в доменах, на которые нет права
- каждое слияние в аудит

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 possible_duplicate

## 15. Критерии приёмки

- [ ] после миграции у каждого User есть Person, данные не потеряны
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- слияние переносит все ссылки
- менеджер продаж не видит кадровые поля
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
