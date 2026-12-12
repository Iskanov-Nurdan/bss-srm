# Домены (Domains)

**Статус:** Planned · **Фаза:** Phase 4 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `itsm`

## 1. Назначение

Домены и TLS-сертификаты со сроками.

## 2. Бизнес-проблема

Домены протухают.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `it_admin` | view, create, update, archive | вся организация |
| `director` | view | вся организация |
| `owner` | view | вся организация |

## 4. Функциональные требования

- регистратор
- срок
- автопроверка TLS

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `DomainName` — Домен и TLS (`itsm_domainname`)

## 7. Связи с другими модулями

- expiration-monitoring

## 8. Пользовательские сценарии

- За 30 дней приходит напоминание

## 9. Статусы и переходы

действует > истёк

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/domains/` | список · `itsm.domains.view` | planned |
| POST | `/api/v1/domains/` | создать · `itsm.domains.create` | planned |
| GET | `/api/v1/domains/{id}/` | карточка · `itsm.domains.view` | planned |
| PATCH | `/api/v1/domains/{id}/` | изменить · `itsm.domains.update` | planned |
| DELETE | `/api/v1/domains/{id}/` | в архив (soft delete) · `itsm.domains.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `itsm.domains.view`, `itsm.domains.create`, `itsm.domains.update`, `itsm.domains.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `domain_expiring`, `tls_expiring`

## 13. Бизнес-правила

- проверка TLS только для заведённых доменов

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] срок TLS обновляется ежедневно
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- проверка не ходит во внутренние адреса (SSRF)
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
