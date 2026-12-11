# Увольнение (Offboarding)

**Статус:** Planned · **Фаза:** Phase 1 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `hr`

## 1. Назначение

Гарантированный отзыв доступов, возврат имущества и расчёт.

## 2. Бизнес-проблема

Деактивация учётки отзывает токены, но имущество, внешние доступы и расчёт не контролируются.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `hr_manager` | view, create, update | вся организация |
| `it_admin` | view, update | вся организация |
| `chief_accountant` | view, update | вся организация |
| `director` | view, approve | вся организация |
| `owner` | view | вся организация |

## 4. Функциональные требования

- чек-лист увольнения
- отзыв AccessGrant и LicenseSeat
- возврат Asset
- передача открытых задач
- расчёт

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `ChecklistRun` — Выполнение чек-листа по сотруднику (`hr_checklistrun`)
- связанные: `ChecklistTemplate`, `Employment`

## 7. Связи с другими модулями

- itsm
- resources
- finance
- tasks
- accounts

## 8. Пользовательские сценарии

- HR запускает увольнение, в день ухода учётка отключается автоматически

## 9. Статусы и переходы

active>done; active>cancelled

```mermaid
stateDiagram-v2
  active --> done
  active --> cancelled
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| * | `/api/v1/checklist-runs/` | общий ресурс, описан в `hr/onboarding` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `hr.offboarding.view`, `hr.offboarding.create`, `hr.offboarding.update`, `hr.offboarding.approve`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `offboarding_started`, `access_revocation_due`

## 13. Бизнес-правила

- учётка отключается не позже ends_on
- открытые задачи и согласования переназначаются

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 assets_not_returned при закрытии

## 15. Критерии приёмки

- [ ] после закрытия у человека нет активных доступов
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- уволенный не может обновить refresh-токен
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
