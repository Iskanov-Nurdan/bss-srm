# Учебные материалы (Learning Materials)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `education`

## 1. Назначение

Материалы курса и группы.

## 2. Бизнес-проблема

Материалы теряются.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `teacher` | view, create, update, archive | свои группы |
| `education_manager` | view, create, update, archive | свой филиал |
| `student` | view | только своё |

## 4. Функциональные требования

- файл или ссылка
- открытие по дате

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `LearningMaterial` — Учебный материал (`education_learningmaterial`)
- связанные: `Course`, `Document`, `Group`

## 7. Связи с другими модулями

- documents
- courses

## 8. Пользовательские сценарии

- Преподаватель открывает материал после занятия

## 9. Статусы и переходы

скрыт > доступен

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/learning-materials/` | список · `education.learning_materials.view` | planned |
| POST | `/api/v1/learning-materials/` | создать · `education.learning_materials.create` | planned |
| GET | `/api/v1/learning-materials/{id}/` | карточка · `education.learning_materials.view` | planned |
| PATCH | `/api/v1/learning-materials/{id}/` | изменить · `education.learning_materials.update` | planned |
| DELETE | `/api/v1/learning-materials/{id}/` | в архив (soft delete) · `education.learning_materials.archive` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.learning_materials.view`, `education.learning_materials.create`, `education.learning_materials.update`, `education.learning_materials.archive`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Нет.

## 13. Бизнес-правила

- доступ только при активном зачислении

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] отчисленный теряет доступ
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- прямая ссылка без зачисления даёт 404
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
