# Подбор (Recruitment)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `hr`

## 1. Назначение

Воронка найма по вакансиям.

## 2. Бизнес-проблема

Статус кандидата никому не виден.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `hr_manager` | view, create, update, archive, export | вся организация |
| `department_head` | view, create, update, approve | свой отдел |
| `director` | view, approve | вся организация |
| `owner` | view | вся организация |

## 4. Функциональные требования

- заявка на вакансию с согласованием
- этапы
- интервью в календаре
- оффер
- перевод в сотрудника

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Vacancy` — Вакансия (`hr_vacancy`)
- `Application` — Отклик кандидата на вакансию (`hr_application`)
- связанные: `Candidate`, `Position`

## 7. Связи с другими модулями

- workflow
- calendar
- onboarding

## 8. Пользовательские сценарии

- Начальник открывает вакансию, директор согласует, HR ведёт кандидатов

## 9. Статусы и переходы

вакансия: draft>approval>open>on_hold>open>closed; отклик: new>screening>interview>offer>hired; любой>rejected|withdrawn

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/vacancies/` | список · `hr.recruitment.view` | planned |
| POST | `/api/v1/vacancies/` | создать · `hr.recruitment.create` | planned |
| GET | `/api/v1/vacancies/{id}/` | карточка · `hr.recruitment.view` | planned |
| PATCH | `/api/v1/vacancies/{id}/` | изменить · `hr.recruitment.update` | planned |
| DELETE | `/api/v1/vacancies/{id}/` | в архив (soft delete) · `hr.recruitment.archive` | planned |
| GET | `/api/v1/applications/` | список · `hr.recruitment.view` | planned |
| POST | `/api/v1/applications/` | создать · `hr.recruitment.create` | planned |
| GET | `/api/v1/applications/{id}/` | карточка · `hr.recruitment.view` | planned |
| PATCH | `/api/v1/applications/{id}/` | изменить · `hr.recruitment.update` | planned |
| DELETE | `/api/v1/applications/{id}/` | в архив (soft delete) · `hr.recruitment.archive` | planned |
| POST | `/api/v1/applications/{id}/move/` | сменить этап · `hr.recruitment.update` | planned |
| POST | `/api/v1/applications/{id}/hire/` | оформить приём · `hr.recruitment.approve` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `hr.recruitment.view`, `hr.recruitment.create`, `hr.recruitment.update`, `hr.recruitment.archive`, `hr.recruitment.approve`, `hr.recruitment.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `vacancy_approval`, `interview_scheduled`

## 13. Бизнес-правила

- hire не превышает openings

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 vacancy_closed

## 15. Критерии приёмки

- [ ] приём создаёт Employment в статусе onboarding
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- повторный hire не создаёт второго сотрудника
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
