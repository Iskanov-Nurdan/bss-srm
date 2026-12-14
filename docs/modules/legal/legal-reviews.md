# Юридическая экспертиза (Legal Reviews)

**Статус:** Planned · **Фаза:** Phase 3 · **Приоритет:** P1

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `legal`

## 1. Назначение

Заключение по версии договора.

## 2. Бизнес-проблема

Замечания теряются в переписке.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `lawyer` | view, create, update, approve | вся организация |
| `director` | view | вся организация |
| `sales_manager` | view | только своё |
| `owner` | view | вся организация |

## 4. Функциональные требования

- вердикт
- замечания
- повторный круг

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `LegalReview` — Юридическая экспертиза (`legal_legalreview`)
- связанные: `ContractVersion`

## 7. Связи с другими модулями

- contracts
- workflow

## 8. Пользовательские сценарии

- Юрист возвращает договор с замечаниями

## 9. Статусы и переходы

ожидает > approved|changes_required|rejected

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/legal-reviews/` | список · `legal.legal_reviews.view` | planned |
| POST | `/api/v1/legal-reviews/` | создать · `legal.legal_reviews.create` | planned |
| GET | `/api/v1/legal-reviews/{id}/` | карточка · `legal.legal_reviews.view` | planned |
| PATCH | `/api/v1/legal-reviews/{id}/` | изменить · `legal.legal_reviews.update` | planned |
| DELETE | `/api/v1/legal-reviews/{id}/` | в архив (soft delete) · `legal.legal_reviews.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `legal.legal_reviews.view`, `legal.legal_reviews.create`, `legal.legal_reviews.update`, `legal.legal_reviews.approve`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `review_result`

## 13. Бизнес-правила

- вердикт неизменяем после отправки

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] без approved договор не уходит на подписание
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- рецензент не может быть автором версии
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
