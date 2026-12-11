# Кандидаты (Candidates)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `hr`

## 1. Назначение

База кандидатов с согласием на хранение данных.

## 2. Бизнес-проблема

Резюме хранятся в почте.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `hr_manager` | view, create, update, archive, export | вся организация |
| `department_head` | view | свой отдел |
| `director` | view | вся организация |
| `owner` | view | вся организация |

## 4. Функциональные требования

- карточка на основе Person
- резюме в documents
- поиск дублей по телефону и email
- срок согласия

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Candidate` — Кандидат (`hr_candidate`)
- связанные: `Document`, `Person`

## 7. Связи с другими модулями

- directory
- recruitment
- documents

## 8. Пользовательские сценарии

- HR добавляет кандидата, система предлагает существующую Person

## 9. Статусы и переходы

нет собственных статусов (статус у отклика)

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/candidates/` | список · `hr.candidates.view` | planned |
| POST | `/api/v1/candidates/` | создать · `hr.candidates.create` | planned |
| GET | `/api/v1/candidates/{id}/` | карточка · `hr.candidates.view` | planned |
| PATCH | `/api/v1/candidates/{id}/` | изменить · `hr.candidates.update` | planned |
| DELETE | `/api/v1/candidates/{id}/` | в архив (soft delete) · `hr.candidates.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `hr.candidates.view`, `hr.candidates.create`, `hr.candidates.update`, `hr.candidates.archive`, `hr.candidates.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `candidate_consent_expiring`

## 13. Бизнес-правила

- по истечении согласия персональные данные обезличиваются

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] дубль по телефону не создаётся без подтверждения
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- начальник видит только кандидатов своих вакансий
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
