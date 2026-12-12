# Сообщения (Messages)

**Статус:** Planned · **Фаза:** Phase 6 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `crm (Interaction kind=message; WhatsApp, Telegram)`

## 1. Назначение

Переписка с клиентами из мессенджеров.

## 2. Бизнес-проблема

Переписка в личных телефонах.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `sales_manager` | view, create | свой филиал |
| `operator` | view, create | свой филиал |

## 4. Функциональные требования

- приём и отправка
- шаблоны
- привязка по номеру

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- своих таблиц нет: crm (Interaction kind=message; WhatsApp, Telegram)

## 7. Связи с другими модулями

- interactions
- integrations

## 8. Пользовательские сценарии

- Менеджер отвечает из карточки

## 9. Статусы и переходы

queued>sent>delivered|failed

```mermaid
stateDiagram-v2
  queued --> sent
  sent --> delivered
  sent --> failed
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| POST | `/api/v1/interactions/send/` | отправить · `crm.messages.create` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `crm.messages.view`, `crm.messages.create`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `message_received`

## 13. Бизнес-правила

- только официальные API провайдеров
- согласие клиента

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] неудачная отправка видна
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- повтор webhook не дублирует
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403

## Открытые вопросы

- `OPEN QUESTION`: Какие каналы нужны и есть ли бизнес-аккаунты?
