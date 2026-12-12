# Роли и области (Access Control)

**Статус:** Planned · **Фаза:** Phase 1 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `accounts`

## 1. Назначение

Несколько ролей на пользователя, каждая со своей областью действия.

## 2. Бизнес-проблема

Сейчас одна роль на пользователя и только отделы как область; 20 целевых ролей и портал так не выразить.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `super_admin` | view, create, update, archive | вся организация |
| `director` | view, create, update, archive | вся организация |
| `department_head` | view | свой отдел |
| `owner` | view | вся организация |

## 4. Функциональные требования

- назначения с областью и сроком
- эффективные права
- матрица
- замещения
- MFA для привилегированных

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `RoleAssignment` — Назначение роли с областью действия (заменит User.role + UserDepartmentScope) (`accounts_roleassignment`)
- `Delegation` — Замещение согласующего на период (`workflow_delegation`)
- связанные: `Role`

## 7. Связи с другими модулями

- все модули

## 8. Пользовательские сценарии

- Преподаватель одновременно куратор группы и сотрудник отдела

## 9. Статусы и переходы

назначение действует valid_from..valid_to

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/role-assignments/` | список · `platform.access_control.view` | planned |
| POST | `/api/v1/role-assignments/` | создать · `platform.access_control.create` | planned |
| GET | `/api/v1/role-assignments/{id}/` | карточка · `platform.access_control.view` | planned |
| PATCH | `/api/v1/role-assignments/{id}/` | изменить · `platform.access_control.update` | planned |
| DELETE | `/api/v1/role-assignments/{id}/` | в архив (soft delete) · `platform.access_control.archive` | planned |
| GET | `/api/v1/delegations/` | список · `platform.access_control.view` | planned |
| POST | `/api/v1/delegations/` | создать · `platform.access_control.create` | planned |
| GET | `/api/v1/delegations/{id}/` | карточка · `platform.access_control.view` | planned |
| PATCH | `/api/v1/delegations/{id}/` | изменить · `platform.access_control.update` | planned |
| DELETE | `/api/v1/delegations/{id}/` | в архив (soft delete) · `platform.access_control.archive` | planned |
| GET | `/api/v1/users/{id}/effective-permissions/` | итоговые права и откуда они · `platform.access_control.view` | planned |
| POST | `/api/v1/auth/mfa/setup/` | настройка TOTP · `platform.access_control.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `platform.access_control.view`, `platform.access_control.create`, `platform.access_control.update`, `platform.access_control.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- нельзя выдать право, которого нет у выдающего
- нельзя изменить свои роли
- deny by default

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 403 privilege_escalation

## 15. Критерии приёмки

- [ ] матрица доступа существующих тестов даёт те же результаты после миграции
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- эскалация привилегий
- истёкшее назначение не действует
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
