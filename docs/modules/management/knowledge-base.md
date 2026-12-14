# База знаний (Knowledge Base)

**Статус:** Planned · **Фаза:** Phase 1 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `knowledge`

## 1. Назначение

Регламенты и инструкции с версиями.

## 2. Бизнес-проблема

Знания лежат в чатах и файлах без актуальной версии.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view | вся организация |
| `department_head` | view, create, update | свой отдел |
| `director` | view, create, update, archive | вся организация |
| `it_admin` | view, create, update, archive | свой отдел |
| `hr_manager` | view, create, update | свой отдел |
| `owner` | view | вся организация |

## 4. Функциональные требования

- markdown-статьи
- пространства
- версии и сравнение
- аудитория
- поиск
- подтверждение ознакомления

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Article` — Статья базы знаний (`knowledge_article`)
- связанные: `ArticleVersion`, `Department`

## 7. Связи с другими модулями

- comms
- documents
- itsm (техдокументация)

## 8. Пользовательские сценарии

- HR публикует регламент отпусков, сотрудники подтверждают ознакомление

## 9. Статусы и переходы

draft>published>archived>draft

```mermaid
stateDiagram-v2
  draft --> published
  published --> archived
  archived --> draft
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/articles/` | список · `management.knowledge_base.view` | planned |
| POST | `/api/v1/articles/` | создать · `management.knowledge_base.create` | planned |
| GET | `/api/v1/articles/{id}/` | карточка · `management.knowledge_base.view` | planned |
| PATCH | `/api/v1/articles/{id}/` | изменить · `management.knowledge_base.update` | planned |
| DELETE | `/api/v1/articles/{id}/` | в архив (soft delete) · `management.knowledge_base.archive` | planned |
| POST | `/api/v1/articles/{id}/publish/` | опубликовать версию · `management.knowledge_base.update` | planned |
| GET | `/api/v1/articles/{id}/versions/` | история · `management.knowledge_base.view` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `management.knowledge_base.view`, `management.knowledge_base.create`, `management.knowledge_base.update`, `management.knowledge_base.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `article_published`

## 13. Бизнес-правила

- markdown рендерится без сырого HTML
- портал видит только audience=portal

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] поиск по заголовку и тексту на русском
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- черновик не виден читателю
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
