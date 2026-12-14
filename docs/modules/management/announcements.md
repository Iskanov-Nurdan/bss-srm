# Объявления (Announcements)

**Статус:** Planned · **Фаза:** Phase 1 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `comms`

## 1. Назначение

Официальные сообщения с подтверждением прочтения.

## 2. Бизнес-проблема

Нельзя доказать, что сотрудник ознакомлен.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `employee` | view | только своё |
| `department_head` | view, create, update | свой отдел |
| `hr_manager` | view, create, update, archive | вся организация |
| `director` | view, create, update, archive, export | вся организация |
| `student` | view | только своё |
| `guardian` | view | только своё |
| `owner` | view, export | вся организация |

## 4. Функциональные требования

- аудитория по ролям, отделам, филиалам, группам
- отложенная публикация
- подтверждение
- отчёт о прочтении

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Announcement` — Объявление (`comms_announcement`)

## 7. Связи с другими модулями

- notifications
- knowledge
- education

## 8. Пользовательские сценарии

- Директор объявляет о праздничном графике всем филиалам

## 9. Статусы и переходы

draft>published>archived

```mermaid
stateDiagram-v2
  draft --> published
  published --> archived
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/announcements/` | список · `management.announcements.view` | planned |
| POST | `/api/v1/announcements/` | создать · `management.announcements.create` | planned |
| GET | `/api/v1/announcements/{id}/` | карточка · `management.announcements.view` | planned |
| PATCH | `/api/v1/announcements/{id}/` | изменить · `management.announcements.update` | planned |
| DELETE | `/api/v1/announcements/{id}/` | в архив (soft delete) · `management.announcements.archive` | planned |
| POST | `/api/v1/announcements/{id}/ack/` | подтвердить · `management.announcements.view` | planned |
| GET | `/api/v1/announcements/{id}/receipts/` | кто прочитал · `management.announcements.update` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `management.announcements.view`, `management.announcements.create`, `management.announcements.update`, `management.announcements.archive`, `management.announcements.export`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `announcement_published`, `announcement_ack_overdue`

## 13. Бизнес-правила

- аудитория вычисляется на момент публикации

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] отчёт показывает не подтвердивших
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- объявление другого филиала не видно
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
