# Документация BSC ONE

**Начните с [`handoff/HANDOFF_MASTER.md`](handoff/HANDOFF_MASTER.md).** Текущее состояние отделено от планов: [`handoff/CURRENT_STATE.md`](handoff/CURRENT_STATE.md).

Этап: **аудит и проектирование**. Разработка BSC ONE не начата и ждёт подтверждения владельца.

| Раздел | Что внутри | Описывает |
|---|---|---|
| [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md) | что за продукт | цель |
| [audit/](audit/PROJECT_AUDIT.md) | аудит кода, долг, безопасность | **факт** |
| [architecture/](architecture/SYSTEM_ARCHITECTURE.md), [ADR](architecture/ADR/README.md) | целевая архитектура и решения | план |
| [modules/](modules/README.md) | спецификации модулей | факт и план, у каждого статус |
| [database/](database/ENTITY_RELATIONSHIP.md) | модель данных | часть A факт, часть B план |
| [api/](api/API_OVERVIEW.md) | соглашения и OpenAPI | `x-status` у операций |
| [security/](security/ROLES_AND_PERMISSIONS.md) | роли, матрица, требования | факт и план |
| [workflows/](workflows/WORKFLOW_ENGINE.md) | согласования и процессы | план |
| [design/](design/NAVIGATION_STRUCTURE.md) | UX и дизайн-система | факт и план |
| [testing/](testing/TEST_STRATEGY.md) | стратегия и критерии | план |
| [roadmap/](roadmap/PRODUCT_ROADMAP.md) | фазы, бэклог | план |
| [handoff/](handoff/HANDOFF_MASTER.md) | передача работы | — |

## Документы MVP (действуют, не заменены)

[TZ.md](TZ.md) (не править) · [ARCHITECTURE.md](ARCHITECTURE.md) · [api-contract.md](api-contract.md) (источник правды по реализованному API) · [WORKFORCE.md](WORKFORCE.md) · [TEST_REPORT.md](TEST_REPORT.md) (устарел) · `tasks/` · `discussion*.md`.

## Пометки

`ASSUMPTION` — предположение, не подтверждённое владельцем. `OPEN QUESTION` / `OQ-NN` — вопрос без ответа. «planned» — не реализовано.
