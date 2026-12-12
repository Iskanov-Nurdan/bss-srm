# HR-04 / HR-06 / HR-05: штатное расписание, увольнение, приём (WIP)

Ветка `feat/hr-staffing`. Состояние: точка остановки, **wip**.

## Сделано (код написан, тестами не покрыт)
- Модели: `Position`, `EmployeeProfile.position_ref`, шаблоны и запуски чек-листов (миграция `employees/0003`).
- Роль `hr_manager` (без ролей и зарплат) и права `hr.positions|onboarding|offboarding.*`, миграция `accounts/0060` (зависит от 0041 и 0051: в ядре два листа; после слияния `feat/finance-refunds` перевесить на 0031).
- Сервисы `employees/services.py`: должности, назначение, шаблоны, запуск и закрытие чек-листов, отзыв доступа через `accounts.services.set_active`, передача задач через `tasks.services.assign_task`, beat-задача `employees.process_due_offboarding` (каждые 30 мин).
- API: `employees/hr_views.py`, `hr_urls.py` (подключено в `config/urls.py`), права через `HasScopedPerm`.

## Не сделано
- Тесты HR (ни одного): права по ролям, 404/403, `blocking_items_open`, `assets_not_returned`, идемпотентность отзыва, beat.
- Data-миграция строк `EmployeeProfile.position` в `Position`.
- Раздел §21 в `docs/api-contract.md`.
- Не проверено вручную: пути `employees/access.py` для начальника отдела.
- Согласования через `apps/workflow` не подключены. Employment-модели в ядре нет.
- Выплаты и итоговый расчёт при увольнении не автоматизированы: остаётся ручной пункт чек-листа (открытый вопрос).
- Зелёно только: `ruff`, `makemigrations --check`, `pytest apps/employees apps/legal apps/accounts` (101 passed). Полный pytest не запускался.
