# Лицензии (Software Licenses)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `itsm`

## 1. Назначение

Лицензии, места, сроки.

## 2. Бизнес-проблема

Переплата и просрочка.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `it_admin` | view, create, update, archive, export | вся организация |
| `chief_accountant` | view | вся организация |
| `employee` | view | только своё |

## 4. Функциональные требования

- места
- выдача
- продление

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `SoftwareLicense` — Лицензия ПО (`itsm_softwarelicense`)
- `LicenseSeat` — Выданное место лицензии (`itsm_licenseseat`)
- связанные: `Asset`, `Counterparty`

## 7. Связи с другими модулями

- assets
- offboarding
- finance

## 8. Пользовательские сценарии

- Админ освобождает место уволенного

## 9. Статусы и переходы

место выдано > освобождено

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/software-licenses/` | список · `itsm.software_licenses.view` | planned |
| POST | `/api/v1/software-licenses/` | создать · `itsm.software_licenses.create` | planned |
| GET | `/api/v1/software-licenses/{id}/` | карточка · `itsm.software_licenses.view` | planned |
| PATCH | `/api/v1/software-licenses/{id}/` | изменить · `itsm.software_licenses.update` | planned |
| DELETE | `/api/v1/software-licenses/{id}/` | в архив (soft delete) · `itsm.software_licenses.archive` | planned |
| GET | `/api/v1/license-seats/` | список · `itsm.software_licenses.view` | planned |
| POST | `/api/v1/license-seats/` | создать · `itsm.software_licenses.create` | planned |
| GET | `/api/v1/license-seats/{id}/` | карточка · `itsm.software_licenses.view` | planned |
| PATCH | `/api/v1/license-seats/{id}/` | изменить · `itsm.software_licenses.update` | planned |
| DELETE | `/api/v1/license-seats/{id}/` | в архив (soft delete) · `itsm.software_licenses.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `itsm.software_licenses.view`, `itsm.software_licenses.create`, `itsm.software_licenses.update`, `itsm.software_licenses.archive`, `itsm.software_licenses.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `license_expiring`

## 13. Бизнес-правила

- выдано не больше seats
- ключ зашифрован и показывается по отдельному действию с аудитом

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 no_free_seats

## 15. Критерии приёмки

- [ ] ключ отсутствует в списковых ответах
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- параллельная выдача последнего места
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
