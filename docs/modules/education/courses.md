# Курсы (Courses)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `education`

## 1. Назначение

Каталог курсов и тарифы.

## 2. Бизнес-проблема

Нет единого прайса.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `education_manager` | view, create, update, archive | вся организация |
| `chief_accountant` | view, update, approve | вся организация |
| `operator` | view | вся организация |
| `teacher` | view | вся организация |
| `sales_manager` | view | вся организация |

## 4. Функциональные требования

- курс
- часы
- схема оценивания
- тарифы по периодам и филиалам

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Course` — Курс программы (`education_course`)
- `TuitionPlan` — Тариф обучения курса (`education_tuitionplan`)
- связанные: `Branch`, `Program`

## 7. Связи с другими модулями

- programs
- groups
- finance
- crm

## 8. Пользовательские сценарии

- Менеджер заводит курс и тариф с новой даты

## 9. Статусы и переходы

активен > неактивен

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/courses/` | список · `education.courses.view` | planned |
| POST | `/api/v1/courses/` | создать · `education.courses.create` | planned |
| GET | `/api/v1/courses/{id}/` | карточка · `education.courses.view` | planned |
| PATCH | `/api/v1/courses/{id}/` | изменить · `education.courses.update` | planned |
| DELETE | `/api/v1/courses/{id}/` | в архив (soft delete) · `education.courses.archive` | planned |
| GET | `/api/v1/tuition-plans/` | список · `education.courses.view` | planned |
| POST | `/api/v1/tuition-plans/` | создать · `education.courses.create` | planned |
| GET | `/api/v1/tuition-plans/{id}/` | карточка · `education.courses.view` | planned |
| PATCH | `/api/v1/tuition-plans/{id}/` | изменить · `education.courses.update` | planned |
| DELETE | `/api/v1/tuition-plans/{id}/` | в архив (soft delete) · `education.courses.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.courses.view`, `education.courses.create`, `education.courses.update`, `education.courses.archive`, `education.courses.approve`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- изменение тарифа не меняет цену действующих зачислений

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] цена зачисления зафиксирована в Enrollment.price
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- тариф с пересечением периодов отклоняется
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
