# Сотрудники (Employees)

**Статус:** Partially Implemented · **Фаза:** Phase 1 · **Приоритет:** P0

**Код:** `apps/accounts, apps/employees, frontend/src/features/employees`

## 1. Назначение

Карточка сотрудника и учётная запись.

## 2. Бизнес-проблема

Учётка и сотрудник — одна сущность; нет истории трудоустройства, а users.view есть у всех ролей.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view | только своё |
| `department_head` | view, update | свой отдел |
| `hr_manager` | view, create, update, archive, export | вся организация |
| `director` | view, create, update, archive, export | вся организация |
| `super_admin` | view, create, update, archive | вся организация |

Это целевое распределение. Фактические права сегодня определяются 6 ролями и кодом (см. `docs/security/ACCESS_CONTROL.md`).

## 4. Функциональные требования

- (есть) создание, редактирование, деактивация, сброс пароля, аватар, статистика, активность, роль и область
- (нет) Person, история приёма и переводов, компания и филиал в карточке, личное дело, импорт

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- существующие модели: `Permission`, `Role`, `User`, `UserDepartmentScope`, `EmployeeProfile`

## 7. Связи с другими модулями

- directory
- hr.Employment
- timekeeping
- documents

## 8. Пользовательские сценарии

- HR оформляет приём: Person, Employment, учётка, чек-лист онбординга

## 9. Статусы и переходы

активен > деактивирован; Employment: onboarding>active>offboarding>terminated

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/users/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/users/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/users/lookup/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/users/{pk}/` | см. `docs/api-contract.md` | есть |
| PATCH | `/api/v1/users/{pk}/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/users/{pk}/set-active/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/users/{pk}/reset-password/` | см. `docs/api-contract.md` | есть |
| PUT | `/api/v1/users/{pk}/access/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/users/{pk}/stats/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/users/{pk}/activity/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/users/{pk}/avatar/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/users/{pk}/avatar/` | см. `docs/api-contract.md` | есть |
| DELETE | `/api/v1/users/{pk}/avatar/` | см. `docs/api-contract.md` | есть |

## 11. Permissions

Существующие коды: `users.view`, `users.manage`, `roles.manage`

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- пользователей не удаляем
- действия над пользователями только через can_act_on_user()

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 — email занят
- 409 — нельзя деактивировать последнего super_admin

## 15. Критерии приёмки

- [ ] один человек = одна Person при повторном найме
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- начальник не редактирует пользователя другого отдела
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
