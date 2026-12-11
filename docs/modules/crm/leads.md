# Лиды (Leads)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `crm`

## 1. Назначение

Приём и квалификация обращений.

## 2. Бизнес-проблема

Заявки теряются.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `sales_manager` | view, create, update, archive, export | свой филиал |
| `operator` | view, create, update | свой филиал |
| `director` | view, export | вся организация |
| `education_manager` | view | свой филиал |
| `owner` | view, export | вся организация |

## 4. Функциональные требования

- ручной ввод и приём из форм
- дубли по телефону
- назначение
- конверсия

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Lead` — Лид (`crm_lead`)
- связанные: `Deal`, `Person`

## 7. Связи с другими модулями

- directory
- deals

## 8. Пользовательские сценарии

- Оператор принимает звонок и создаёт лид

## 9. Статусы и переходы

new>contacted>qualified>converted; любой>disqualified

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/leads/` | список · `crm.leads.view` | planned |
| POST | `/api/v1/leads/` | создать · `crm.leads.create` | planned |
| GET | `/api/v1/leads/{id}/` | карточка · `crm.leads.view` | planned |
| PATCH | `/api/v1/leads/{id}/` | изменить · `crm.leads.update` | planned |
| DELETE | `/api/v1/leads/{id}/` | в архив (soft delete) · `crm.leads.archive` | planned |
| POST | `/api/v1/leads/{id}/convert/` | в сделку · `crm.leads.update` | planned |
| POST | `/api/v1/public/leads/` | форма сайта · без JWT (подпись/throttle) | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `crm.leads.view`, `crm.leads.create`, `crm.leads.update`, `crm.leads.archive`, `crm.leads.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `lead_assigned`

## 13. Бизнес-правила

- конверсия создаёт Person, Customer и Deal одной транзакцией
- публичная форма с throttle и антиспамом

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 409 already_converted

## 15. Критерии приёмки

- [ ] двойная конверсия невозможна
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- повторная отправка формы не плодит лидов
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403

## Открытые вопросы

- `OPEN QUESTION`: Откуда приходят лиды сейчас?
