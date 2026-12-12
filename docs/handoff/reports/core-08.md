# CORE-08: общие UI-компоненты и пространства

Ветка `feat/core-ui` (от `feat/bsc-one-foundation` d4734f6), код — коммит 36c5d90. Без push.

## Сделано
- `components/DataTable.tsx`: серверная сортировка, выбор строк и массовые действия, loading/empty/error, пагинация, карточки на < 768px (или прокрутка внутри контейнера).
- `components/ui/drawer.tsx`: боковая панель, режим формы, safe-area.
- `components/CommandPalette.tsx` (⌘K): разделы NAV по `me.permissions` и `/search/`, клавиши ↑↓ Home End Enter Esc. Заменила `GlobalSearch`.
- Рабочие пространства `my/work/staff/analytics` в `nav.tsx` и сайдбаре (переключатель скрыт при одном доступном пространстве). Нереализованные направления не добавлены.
- Образцы: `EmployeesPage` (DataTable + ordering), `DepartmentFormDialog` (Drawer).
- Раздел в `docs/design/DESIGN_SYSTEM.md`.

## Проверено
- lint, typecheck, build — зелёные; `npm test` — 101/101 (22 новых теста; однократные таймауты при параллельной нагрузке прошли при повторе).
- UI QA на 9 ширинах, роли dir и emp: 151 состояние, 357 открытых popup'ов, 0 дефектов.

## Не проверено / пропущено
- В прогоне QA состояния `workspace-switcher` и `department-drawer` (и `bottomnav-more`, `employee-create-dialog` для emp) пропущены из-за таймаутов (37 пропусков), поэтому переключатель пространств и Drawer в QA НЕ подтверждены. Требуется повтор. Условие «0 дефектов» не считается выполненным до этого.
- Для QA нужен временный Vite с подменой Origin (CSRF доверяет только :5173); в репозиторий не добавлен.
- `report.json` и скриншоты не коммитились.

## Вопросы
- Кнопки меню/дроуэра с `scoped_permissions` (`useCanAnywhere`) из foundation пока не учтены: влить foundation и проверить конфликты в nav.tsx/routes.tsx.
