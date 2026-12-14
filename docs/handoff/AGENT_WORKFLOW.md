# Работа нескольких AI-агентов

## Роли

| Агент | Делает | Пишет в |
|---|---|---|
| architect | спецификация, контракт, ADR, разрешение споров | `docs/` |
| api-dev | backend модуля | `backend/apps/<модуль>/`, `docs/discussion-api.md`, `docs/tasks/backend.md` |
| web-dev | frontend модуля | `frontend/src/features/<модуль>/`, `docs/discussion-web.md`, `docs/tasks/frontend.md` |
| tester | проверка против контракта и DoD | тесты, `docs/TEST_REPORT.md` |
| critic | ревью без правки кода | `docs/REVIEW.md` |
| deployer | инфраструктура | `deploy/`, compose, `docs/tasks/infra.md` |

## Порядок

architect (контракт) → api-dev и web-dev параллельно → tester → critic → исправления → документация.

## Конфликты файлов

Общие горячие файлы: `accounts/catalog.py`, `notifications/models.py`, `audit/actions.py`, нумерация миграций, `config/urls.py`, `settings/base.py`, `src/api/types.ts`, `src/app/{nav,routes}.tsx`, `src/i18n/ru.ts`, compose.

- Один модуль — один владелец одновременно; один писатель на горячий файл.
- Параллельные модули — в отдельных git worktree и ветках.
- Миграции общих apps создаются последними, после rebase.
- Перед началом — `git status`; чужие незакоммиченные изменения не трогать и не включать в свой коммит.
- Долгосрочно убрать горячие точки (CORE-10, разбиение `ru.ts` и `types.ts`).

## Передача задачи

В задании агенту: ID из бэклога, спецификация, раздел контракта, разрешённые пути, команды проверки, критерии готовности. В отчёте: что сделано, что проверено и с каким результатом, что пропущено, какие вопросы остались.
