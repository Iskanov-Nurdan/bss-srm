# Оргструктура (Organization Structure)

**Статус:** Partially Implemented · **Фаза:** Phase 1 · **Приоритет:** P0

**Код:** `apps/organizations`

## 1. Назначение

Единая структура: организация, юрлица, филиалы, отделы.

## 2. Бизнес-проблема

Компании и филиалы заведены, но сотрудника к ним привязать нельзя ни через API, ни через UI.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `director` | view, create, update, archive | вся организация |
| `owner` | view | вся организация |
| `super_admin` | view, create, update, archive | вся организация |
| `employee` | view | вся организация |

Это целевое распределение. Фактические права сегодня определяются 6 ролями и кодом (см. `docs/security/ACCESS_CONTROL.md`).

## 4. Функциональные требования

- (есть) настройки организации, праздники, отделы, начальник отдела, компании, филиалы
- (нет) привязка сотрудника к компании и филиалу, иерархия отделов, оргсхема, отделы внутри филиала

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- существующие модели: `Organization`, `Holiday`, `Department`, `Company`, `Branch`

## 7. Связи с другими модулями

- hr (должности
- трудоустройство)
- accounts (области ролей)
- timekeeping (точки отметки)

## 8. Пользовательские сценарии

- Директор создаёт филиал и переводит в него сотрудников
- Начальник отдела видит оргсхему отдела

## 9. Статусы и переходы

компания, филиал, отдел: активен > неактивен (удаления нет)

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/organization/` | см. `docs/api-contract.md` | есть |
| PATCH | `/api/v1/organization/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/organization/holidays/` | см. `docs/api-contract.md` | есть |
| PUT | `/api/v1/organization/holidays/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/departments/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/departments/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/departments/{pk}/` | см. `docs/api-contract.md` | есть |
| PATCH | `/api/v1/departments/{pk}/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/companies/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/companies/` | см. `docs/api-contract.md` | есть |
| PATCH | `/api/v1/companies/{pk}/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/branches/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/branches/` | см. `docs/api-contract.md` | есть |
| PATCH | `/api/v1/branches/{pk}/` | см. `docs/api-contract.md` | есть |

## 11. Permissions

Существующие коды: `org.manage`, `departments.manage`, `companies.manage`

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- Organization одна
- филиал принадлежит компании
- деактивация филиала с активными сотрудниками запрещена (409)

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- department_head_cleared (warning) — начальник перестал соответствовать отделу

## 15. Критерии приёмки

- [ ] сотрудника можно привязать к филиалу, счётчик филиала это отражает
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- филиал чужой компании в профиле отклоняется
- деактивация занятого филиала даёт 409
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403

## Открытые вопросы

- `OPEN QUESTION`: Нужна ли вложенность отделов и подразделения внутри филиала?
