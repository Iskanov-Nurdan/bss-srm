# Документы (Documents)

**Статус:** Existing · **Фаза:** — · **Приоритет:** —

**Код:** `apps/documents, frontend/src/features/documents`

## 1. Назначение

Файлы с версиями, категориями и уровнями доступа. Единое хранилище для всех доменов.

## 2. Бизнес-проблема

Решена в MVP. Уровень internal виден всем аккаунтам, что станет утечкой после появления студентов и родителей.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view, create, update | только своё |
| `department_head` | view, create, update, archive | свой отдел |
| `director` | view, create, update, archive, export | вся организация |
| `observer` | view | свой отдел |

Это целевое распределение. Фактические права сегодня определяются 6 ролями и кодом (см. `docs/security/ACCESS_CONTROL.md`).

## 4. Функциональные требования

- (есть) загрузка, версии, архив, предпросмотр PDF и изображений, доступы view/download/edit/manage, конфиденциальность, привязка к задачам, аудит просмотров
- (нет) согласование, привязка к объектам других доменов, срок действия, полнотекстовый поиск по содержимому, антивирус, ЭП

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- существующие модели: `DocumentCategory`, `CategoryAccess`, `Document`, `DocumentVersion`, `DocumentAccess`, `DocumentTaskLink`

## 7. Связи с другими модулями

- все домены (договоры
- личные дела
- учебные материалы)
- workflow

## 8. Пользовательские сценарии

- Юрист загружает договор как confidential и выдаёт доступ директору

## 9. Статусы и переходы

активный > архив; soft delete

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/document-categories/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/document-categories/` | см. `docs/api-contract.md` | есть |
| PATCH | `/api/v1/document-categories/{pk}/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/document-categories/{pk}/access/` | см. `docs/api-contract.md` | есть |
| PUT | `/api/v1/document-categories/{pk}/access/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/documents/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/documents/upload/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/documents/{pk}/` | см. `docs/api-contract.md` | есть |
| PATCH | `/api/v1/documents/{pk}/` | см. `docs/api-contract.md` | есть |
| DELETE | `/api/v1/documents/{pk}/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/documents/{pk}/versions/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/documents/{pk}/download/` | см. `docs/api-contract.md` | есть |
| GET | `/api/v1/documents/{pk}/access/` | см. `docs/api-contract.md` | есть |
| PUT | `/api/v1/documents/{pk}/access/` | см. `docs/api-contract.md` | есть |
| POST | `/api/v1/documents/{pk}/archive/` | см. `docs/api-contract.md` | есть |

## 11. Permissions

Существующие коды: `documents.upload`, `documents.manage_categories`

## 12. Уведомления

Существующие типы: `document_uploaded`

## 13. Бизнес-правила

- версии неизменяемы
- confidential не даётся super_admin автоматически

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

- 415 unsupported_file_type
- 413 file_too_large

## 15. Критерии приёмки

- [ ] ни один домен не хранит файлы мимо documents (кроме аватаров)
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- портальный пользователь не получает internal-документ
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
