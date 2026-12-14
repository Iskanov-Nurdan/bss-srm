# Сертификаты (Certificates)

**Статус:** Planned · **Фаза:** Phase 2 · **Приоритет:** P2

> Модуль **не реализован**. Всё ниже — проектное предложение; пункты без решения владельца считаются `ASSUMPTION`.

**Целевой app:** `education`

## 1. Назначение

Выдача и проверка сертификатов.

## 2. Бизнес-проблема

Подлинность не проверить.

## 3. Пользовательские роли

| Роль | Действия | Область |
|---|---|---|
| `education_manager` | view, create, update, approve | свой филиал |
| `student` | view | только своё |
| `guardian` | view | только своё |

## 4. Функциональные требования

- нумерация
- PDF по шаблону
- проверка по коду
- отзыв

## 5. Нефункциональные требования

Общие — [`../COMMON.md`](../COMMON.md).

## 6. Сущности

- `Certificate` — Сертификат (`education_certificate`)
- связанные: `Document`, `Enrollment`

## 7. Связи с другими модулями

- grades
- documents

## 8. Пользовательские сценарии

- Работодатель проверяет сертификат по коду

## 9. Статусы и переходы

issued>revoked

```mermaid
stateDiagram-v2
  issued --> revoked
```

## 10. API endpoints

| Метод | URL | Назначение / право | Состояние |
|---|---|---|---|
| GET | `/api/v1/certificates/` | список · `education.certificates.view` | planned |
| POST | `/api/v1/certificates/` | создать · `education.certificates.create` | planned |
| GET | `/api/v1/certificates/{id}/` | карточка · `education.certificates.view` | planned |
| PATCH | `/api/v1/certificates/{id}/` | изменить · `education.certificates.update` | planned |
| DELETE | `/api/v1/certificates/{id}/` | в архив (soft delete) · `education.certificates.archive` | planned |
| GET | `/api/v1/public/certificates/{verify_code}/` | проверка · без JWT (подпись/throttle) | planned |
| POST | `/api/v1/certificates/{id}/revoke/` | отзыв · `education.certificates.approve` | planned |

Схемы запросов и ответов — `docs/api/OPENAPI.yaml`, правила — `docs/api/API_CONVENTIONS.md`.

## 11. Permissions

Новые коды: `education.certificates.view`, `education.certificates.create`, `education.certificates.update`, `education.certificates.approve`. Матрица — `docs/security/PERMISSION_MATRIX.md`.

## 12. Уведомления

Новые типы (planned): `certificate_issued`

## 13. Бизнес-правила

- публичная проверка отдаёт только ФИО, курс, дату и статус
- throttle

## 14. Ошибки и исключительные ситуации

Общие коды (400/401/403/404/409/429) — `../COMMON.md`.

## 15. Критерии приёмки

- [ ] номер уникален
- [ ] выполнены общие критерии из `docs/handoff/DEFINITION_OF_DONE.md`

## 16. Тестовые сценарии

- перебор кодов ограничен
- права по каждой роли из §3: разрешённое проходит, чужая область даёт 404, нет права — 403
