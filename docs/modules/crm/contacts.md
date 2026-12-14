# Контакты (Contacts)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `crm`

## 1. Назначение

Контактные лица клиентов поверх Person.

## 2. Бизнес-проблема

Телефоны в личных книгах.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `sales_manager` | view, create, update, archive | вся организация |
| `operator` | view, create, update | свой филиал |

## 4. Функциональные требования

- роли контакта
- основной контакт

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `CustomerContact` — Контактное лицо клиента (`crm_customercontact`)
- связанные: `Customer`, `Person`

## 7. Связи с другими модулями

- directory
- customers

## 8. Пользовательские сценарии

- Менеджер добавляет бухгалтера клиента

## 9. Статусы и переходы

активен > удалён

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/customer-contacts/` | список · `crm.contacts.view` | planned |
| POST | `/api/v1/customer-contacts/` | создать · `crm.contacts.create` | planned |
| GET | `/api/v1/customer-contacts/{id}/` | карточка · `crm.contacts.view` | planned |
| PATCH | `/api/v1/customer-contacts/{id}/` | изменить · `crm.contacts.update` | planned |
| DELETE | `/api/v1/customer-contacts/{id}/` | в архив (soft delete) · `crm.contacts.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `crm.contacts.view`, `crm.contacts.create`, `crm.contacts.update`, `crm.contacts.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- контакт — это Person, не копия

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] изменение телефона видно везде
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- студент и контакт — одна Person
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
