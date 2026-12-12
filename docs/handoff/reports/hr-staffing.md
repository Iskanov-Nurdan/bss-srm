# HR-04 / HR-06 / HR-05: штатное расписание, увольнение, приём

Ветка `feat/hr-staffing`. Дата: 2026-12-12. Backend доведён и проверен тестами; frontend не делался.

## Сделано
- Должности и штатные единицы, назначение сотрудников, data-миграция строк `EmployeeProfile.position` в `Position`.
- Шаблоны и чек-листы приёма и увольнения.
- Согласование увольнения, запущенного HR, через `apps/workflow` (`offboarding_approval`, шаг директора).
- Отзыв доступа через `accounts.services.set_active`, передача задач через `tasks.services.assign_task`, beat `employees.process_due_offboarding` (каждые 30 мин).
- Роль `hr_manager` и права `hr.positions|onboarding|offboarding.*`.
- API: 21 эндпоинт, описан в `docs/api-contract.md` §21.
- В последней сессии: тесты недостающих эндпоинтов, постоянная сортировка списка должностей (после `annotate` она терялась), сортировка импортов.

## Миграции
- `accounts/0060_hr_manager_permissions` (зависит от `0031_refund_discount_permissions`). Пересечётся с миграцией accounts из `feat/education-assessment`: перевесить при слиянии.
- `employees/0003_hr_positions_checklists`, `0004_offboarding_approval`, `0005_positions_from_text` (`0005` зависит от `accounts/0060`: при переименовании `0060` поправить ссылку).

## Проверки (через `scripts/test-backend.sh`; в ветку влит `feat/bsc-one-foundation` @ e70133c)
| Команда | Результат |
|---|---|
| `pytest -q apps/employees apps/workflow apps/accounts` | 152 passed |
| `ruff check .` | All checks passed |
| `ruff format --check .` | 271 files already formatted |
| `python manage.py makemigrations --check --dry-run` | No changes detected (с предупреждением: БД с именем ветки для проверки истории миграций нет) |

Полный `pytest`, проверка OpenAPI-схемы и ручной прогон на поднятом стеке не выполнялись.

## Не сделано
- Frontend.
- Уведомления `offboarding_started`, `access_revocation_due`, `onboarding_started`, `checklist_item_overdue` (в модульных документах - planned). Уведомления о согласовании даёт движок.
- Правило `docs/modules/hr/offboarding.md` §13 выполнено частично: открытые задачи, где сотрудник - исполнитель, передаются; **согласования, где он согласующий, не переназначаются**. Другие роли в задачах не переносятся.
- Отзыв `AccessGrant` / `LicenseSeat` и учёт `Asset`: этих модулей нет, возврат имущества - ручной блокирующий пункт.
- `Employment` в ядре нет: приём не запускается автоматически, статус занятости не меняется.
- Права `hr.positions.approve` и `hr.positions.export` заведены, эндпоинтов нет.

## Вопросы владельцу
1. Учётка отключается в начале дня `ends_on` (последнего рабочего дня). Документы говорят «не позже ends_on» и «в день ухода». Нужно ли отключать в конце этого дня?
2. Расчёт при увольнении ведётся вне системы (ручной пункт). Нужна ли связь с финансами?
3. Начальник отдела и HR могут закрывать пункты и завершить **собственный** приём. Запретить?
4. Роли `it_admin` и `owner` из модульных документов не заведены, у `chief_accountant` нет прав на увольнения. Пункты IT назначаются вручную. Нужны ли эти роли и права?
