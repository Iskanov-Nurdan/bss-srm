# Дизайн-система BSC ONE

**Решение: сохраняем существующую.** Она последовательна (токены, две темы, адаптивная оболочка). Новую не создаём.

## Токены (`frontend/src/index.css`)

Цвета в oklch: `background`, `foreground`, `card`, `muted`, `border`, `input`, `primary` (синий, hue 245), `primary-soft`, `destructive`, `warning`, `success`, `info`, `sidebar*`, `ring`, `surface-soft`. Радиусы: control 14 px, card 24 px, panel 28 px, dialog 32 px. Тени `soft`, `lift`, `pop`. Шрифты: Onest, JetBrains Mono. Иконки lucide 18 px. Только токены — никаких «сырых» цветов в компонентах.

## Компоненты

Есть: Button, Dialog, Dropdown, Form-поля, Tabs, Pagination, PageLoader и состояния (`misc`), Badges, UserPicker, UserAvatar, FileDropzone, PeriodFilter, PreviewDialog, HistoryEntry.

Добавить до массовой разработки модулей (задача CORE-08):

| Компонент | Зачем |
|---|---|
| DataTable | сортировка, фильтры, пагинация, мобильный вид карточками — сейчас каждая страница своя |
| FilterBar | общие фильтры с сохранением в URL |
| Drawer | быстрый просмотр и редактирование без ухода из списка |
| StatusBadge (реестр) | единые цвета статусов всех доменов |
| ApprovalPanel, Timeline | согласования и история в любой карточке |
| MoneyInput, PersonPicker | деньги и поиск Person с предупреждением о дубле |
| CommandPalette | команды и поиск (⌘K) |

## Состояния

Каждый список и карточка обязан иметь loading (скелетон), empty (объяснение + действие, если есть право), error (сообщение из API + «Повторить»), forbidden и not found.

## Общие компоненты CORE-08 (реализовано)

| Компонент | Файл | Использование |
|---|---|---|
| `DataTable<T>` | `components/DataTable.tsx` | `columns` (`id`, `header`, `cell`, `sortable`, `primary`, `hideOnCard`), `rows`, `getRowId`, `label`, `loading`/`error`/`onRetry`, `emptyTitle`, `sort`+`onSortChange` (серверный `ordering`; клик: asc → desc → сброс), `toolbar` (фильтры), `selected`+`onSelectedChange`+`bulkActions`, `pagination`, `mobile="cards"\|"scroll"`. На < 768px — карточки (`primary`-колонка — заголовок, остальные — пары «подпись: значение», сортировка — через select), либо таблица с прокруткой внутри контейнера. Образец: `features/employees/EmployeesPage.tsx`. |
| `Drawer` | `components/ui/drawer.tsx` | Боковая панель справа (≥ 768px — 448/672px, меньше — весь экран, safe-area). Просмотр: `children` + `footer`. Форма: `onSubmit` (+`submitLabel`, `submitting`) оборачивает содержимое в `<form>` с «Отмена/Сохранить». Образец: `features/departments/DepartmentFormDialog.tsx`. |
| `CommandPalette` | `components/CommandPalette.tsx` | ⌘K / Ctrl+K (открытие — `useUiStore.searchOpen`, подключена в `AppShell`). Секция «Разделы» — пункты `NAV`, доступные по `me.permissions`; под ней результаты `/api/v1/search/`. Клавиши: ↑ ↓ Home End Enter Esc. Заменила `GlobalSearch`. |
| Рабочие пространства | `app/nav.tsx`, `AppShell.tsx` | У группы `NAV` есть `workspace` (`my`/`work`/`staff`/`analytics`), пункт может переопределить его. Сайдбар показывает пункты выбранного пространства, переключатель — над поиском разделов (скрыт, если доступно одно пространство; поиск по разделам идёт по всем). Пространство «липкое»: меняется при переходе в раздел другого пространства или вручную. Мобильный `BottomNav` и «Ещё» по-прежнему используют плоский `visibleNav`. |

Новый раздел: добавить пункт в `NAV` (с `perm`/`anyPerm`, группа определяет пространство) — он автоматически попадёт в сайдбар, «Ещё» и ⌘K. Пространства из таблицы выше, у которых ещё нет реализованных разделов (Образование, Продажи, Финансы, Юристы, IT, Хозяйство), в `WORKSPACES` не добавлены; добавляются вместе с первым модулем.
