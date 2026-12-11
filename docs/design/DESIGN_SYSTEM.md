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
