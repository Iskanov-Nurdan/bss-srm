# Родители и представители (Guardians)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P0

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `education`

## 1. Назначение

Законные представители и их права по каждому студенту.

## 2. Бизнес-проблема

Нет данных, кому показывать успеваемость и с кого брать оплату.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `education_manager` | view, create, update, archive | свой филиал |
| `operator` | view, create, update | свой филиал |
| `curator` | view | свои группы |
| `guardian` | view, update | только своё |

## 4. Функциональные требования

- связь с несколькими детьми
- права (оплата, оценки)
- согласие на обработку данных
- приглашение в портал

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Guardian` — Законный представитель (`education_guardian`)
- `GuardianLink` — Связь представителя и студента (`education_guardianlink`)
- связанные: `Document`, `Person`, `Student`

## 7. Связи с другими модулями

- directory
- students
- portal

## 8. Пользовательские сценарии

- Оператор добавляет мать и отца, один получает право оплаты

## 9. Статусы и переходы

связь активна > отозвана

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/guardians/` | список · `education.guardians.view` | planned |
| POST | `/api/v1/guardians/` | создать · `education.guardians.create` | planned |
| GET | `/api/v1/guardians/{id}/` | карточка · `education.guardians.view` | planned |
| PATCH | `/api/v1/guardians/{id}/` | изменить · `education.guardians.update` | planned |
| DELETE | `/api/v1/guardians/{id}/` | в архив (soft delete) · `education.guardians.archive` | planned |
| GET | `/api/v1/guardian-links/` | список · `education.guardians.view` | planned |
| POST | `/api/v1/guardian-links/` | создать · `education.guardians.create` | planned |
| GET | `/api/v1/guardian-links/{id}/` | карточка · `education.guardians.view` | planned |
| PATCH | `/api/v1/guardian-links/{id}/` | изменить · `education.guardians.update` | planned |
| DELETE | `/api/v1/guardian-links/{id}/` | в архив (soft delete) · `education.guardians.archive` | planned |
| POST | `/api/v1/guardians/{id}/invite/` | приглашение в портал · `education.guardians.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.guardians.view`, `education.guardians.create`, `education.guardians.update`, `education.guardians.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `portal_invite`

## 13. Бизнес-правила

- несовершеннолетний не может быть активным без представителя (ASSUMPTION)

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] отзыв связи немедленно закрывает доступ в портале
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- родитель не видит чужого ребёнка по подмене id
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403

## Открытые вопросы

- `OPEN QUESTION`: Возрастная граница и перечень документов согласия?
