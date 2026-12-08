# Задачи frontend (ведёт web-dev)

Источник правды — `docs/api-contract.md`. Типы в `src/api/types.ts` строго по контракту (включая перечисления `AuditAction`, `AuditObjectType`, `DeadlineBucket`, `TaskChange`, `PermissionCode`). Видимость кнопок определяется по `me.permissions`, `me.role_rank`, `allowed_transitions`, `permissions.*` и `my_access` — это только UX, права проверяет backend. Каждая страница обрабатывает состояния loading, empty и error и адаптивна (desktop и mobile ≤ 390 px).

## F0. Каркас
- [x] Vite + React 18 + TS (strict), Tailwind CSS 4, shadcn/ui, React Router, TanStack Query, Zustand, axios, RHF + Zod, Recharts, FullCalendar, date-fns-tz, sonner. ESLint + Prettier.
- [x] Скрипты `dev`, `build`, `preview`, `lint`, `typecheck` (`tsc --noEmit`), `test` (Vitest).
- [x] `vite.config.ts`: прокси `/api` → `VITE_PROXY_TARGET` (по умолчанию `http://localhost:8000`, `xfwd: true`), `/ws` → `ws://localhost:8001` (ws: true). `VITE_API_URL` по умолчанию `/api/v1`.
- [x] `frontend/Dockerfile` multi-stage (`node:22-alpine` собирает → `nginx:alpine` отдаёт dist с SPA-fallback). Dev-режим в compose — `npm run dev -- --host` с `CHOKIDAR_USEPOLLING=true`.
- [x] Светлая и тёмная темы (переключатель, сохраняется в localStorage, по умолчанию — системная), Sidebar (сворачивается; на мобильных — drawer; бейджи «Мои задачи» и «Просрочено» через `GET /tasks/?...&page_size=1` → `count`), компактный Topbar (глобальный поиск, колокольчик уведомлений, меню профиля).
- [x] i18n: все строки UI в `src/i18n/ru.ts` и хелпер `t()`; в компонентах нет захардкоженных строк.
- [x] Даты: все отображаются в `me.organization.timezone` (хелперы `formatDateTime`, `toOrgTz`, `fromOrgTzToUtc`), тесты хелперов.

## F1. API-слой и авторизация
- [x] axios-инстанс: `baseURL=VITE_API_URL`, `withCredentials`, Bearer из zustand (access хранится только в памяти), `X-CSRFToken` из cookie для `/auth/refresh/` и `/auth/logout/`.
- [x] Interceptor: на `401 token_invalid` — single-flight refresh, затем повтор запроса. **Между вкладками** refresh сериализуется через Web Locks (`navigator.locks.request("crm-refresh")`), новый access рассылается через `BroadcastChannel("crm-auth")`. На `refresh_invalid` — одна повторная попытка внутри блокировки, затем logout и редирект на `/login`; на `account_disabled` — сразу logout. Тесты (Vitest + msw): 3 параллельных запроса с 401 приводят к одному refresh; `refresh_invalid` → повтор → успех не разлогинивает.
- [x] Нормализация ошибок (`ApiError {status, code, message, details}`), в том числе не-JSON ответов (`code: "network"`) и `service_unavailable`. `details` с точечными путями (`grants.0.level`) проставляются в поля RHF (`setError`), `message` — тостом. `409 stale_data` → диалог «Данные изменились, обновить?».
- [x] Хелпер `Idempotency-Key`: ключ генерируется при открытии формы, переиспользуется при повторе после сетевой ошибки или 5xx, **обновляется после успешной отправки** (после `400` можно отправлять с тем же ключом — сервер хранит только 2xx).
- [x] Бинарные ответы (download, `inline=true`, export) скачиваются как blob, имя файла берётся из `Content-Disposition` (RFC 5987). Ошибки при `responseType: "blob"` — blob читается как текст и парсится как JSON §0.2.
- [x] Bootstrap при загрузке: `/auth/refresh/` → `/auth/me/`. Пока идёт — сплэш. Guards: `RequireAuth`, `RequirePermission(perm)`. При `must_change_password` — принудительный экран смены пароля; другие запросы, кроме белого списка контракта §1.4, не отправляются.
- [x] Страница `/login` (RHF + Zod, сообщение для 401 и для 429 с `retry_after`). Logout.
- [x] WS-клиент (`src/lib/ws.ts`): **одно соединение** `/ws/notifications/` на вкладку; получает ws-ticket (60 с) перед каждым подключением; ping раз в 25 с; переподключение с backoff 1 → 30 с и джиттером; коды 4401 (новый тикет), 4403 (не переподключаться), 4408 (переподключиться), 4409 (logout), 4411 (перезапросить `/auth/me/`, переподключиться). После любого переподключения — полная инвалидация `["tasks"]`, `["task"]`, `["notifications"]`, `["dashboard"]`. События `task.changed`, `dashboard.invalidate`, `me.changed`, `notification.*` инвалидируют query-ключи по таблице контракта §14.3 (с дебаунсом).

## F2. Dashboard (`/dashboard`)
- [x] Карточки статистики (сотрудники, активные, просроченные, на проверке, завершённые за период).
- [x] Активность отделов (bar chart, Recharts), загрузка сотрудников (таблица до 20 строк, сортировка по `load_points`, подсветка просрочек, ссылка «Все сотрудники» на `/reports?tab=employees`), лента последних событий со ссылками (общий компонент события с историей задачи).
- [x] Фильтры: период (пресеты «эта неделя / этот месяц / квартал» и произвольный диапазон) и отдел (только `me.visible_department_ids`). Фильтры хранятся в URL search params.
- [x] Кнопка «Быстрое создание задачи» открывает диалог создания (общий с F3).
- [x] Личный режим (`scope: personal`) для сотрудников без `dashboard.org`.
- [x] Обновление по WS `dashboard.invalidate` (debounce 5 с).

## F3. Задачи
- [x] `/tasks/all` — таблица (DataTable) с фильтрами: отдел (видимые), статус, приоритет, исполнитель (async-select через `/users/lookup/`), просроченные, поручения, дедлайн от и до, поиск (debounce 300 мс), сортировка и пагинация. Состояние хранится в URL.
- [x] `/tasks/my-tasks` — `scope=my`, `ordering=deadline`, открытые статусы; группы «Просрочено / Сегодня / На неделе / Позже / Без срока» по полю `deadline_bucket`, догрузка страниц (infinite scroll).
- [x] Задачи отдела — `/tasks/all?scope=department` (вкладка в «Задачах» и ссылка со страницы отдела).
- [x] `/tasks/kanban` — `GET /tasks/board/`, drag-and-drop между колонками. Допустимая колонка — та, у которой статус совпадает с `to_status` одного из `allowed_transitions` карточки (недопустимые подсвечиваются). `requires_reason` → модалка с причиной, `accepts_quality_score` → модалка оценки. Оптимистичное обновление с откатом при 409 и тостом. Подписи «показано N из count», кнопка «Показать ещё» — `GET /tasks/?status=X&ordering=board&page=N` (для `done` — `completed_after=done_since`).
- [x] Диалог создания задачи (отдельной страницы нет): RHF + Zod по правилам контракта §6.3. Исполнитель — async-select `/users/lookup/?department=<отдел>`, только если есть право назначать; иначе подсказка «Задача будет отправлена начальнику отдела» (в чужом отделе — «Поручение»). Соисполнители, наблюдатели, дедлайн (в поясе организации). Idempotency-Key.
- [x] `/tasks/task/:id` — деталь: поля, бейджи статуса и приоритета, индикатор дедлайна (просрочено — красный, < 24 ч — оранжевый), кнопки по `allowed_transitions` (модалки с `reason`, `quality_score` для approve), assign-диалог, редактирование полей с `expected_updated_at` (при смене дедлайна — обязательная причина; поля проверки скрыты при `can_edit_review_settings=false`), соисполнители и наблюдатели («Следить» / «Отписаться»), вкладки «Комментарии», «История», «Вложения», «Документы».
- [x] Комментарии: список, добавление, удаление своих, плейсхолдер удалённого (редактирования нет). Live-обновление по `task.changed` с `change=comment`.
- [x] История: таймлайн с человекочитаемыми событиями (смена статуса, исполнителя, дедлайна с причиной) — общий компонент с `recent_activity` и `/users/{id}/activity/`.
- [x] Вложения (из `TaskDetail.attachments`): dropzone с проверкой размера и расширения по `/organization/` до отправки, предупреждение «вложение увидят все участники задачи; конфиденциальное — загрузите как документ», прогресс загрузки, скачивание, предпросмотр по `can_preview`.
- [x] Привязка документа: пикер `GET /documents/?min_access=edit&not_linked_to_task=<id>&search=`.
- [x] Компоненты `StatusBadge`, `PriorityBadge`, `DeadlineIndicator`, `UserAvatar` и тесты на них.

## F4. Отделы и сотрудники
- [x] `/departments` — карточки отделов (начальник, сотрудники, активные и просроченные задачи). Создание и редактирование при наличии `departments.manage` (начальник — только сотрудник этого отдела с ролью «Начальник отдела»; показ `warnings`).
- [x] `/departments/department/:id` — состав, ссылки на задачи отдела, документы отдела и отчёт.
- [x] `/employees` — таблица: поиск, фильтры (отдел, роль, активность), создание при `users.manage` (в списке ролей без `roles.manage` — только «Сотрудник» и «Наблюдатель»).
- [x] `/employees/employee/:id` — карточка (ФИО, аватар, должность, отдел, руководитель, email, статус, дата трудоустройства), текущие задачи (`/tasks/?assignee=id`), статистика (`/users/{id}/stats/`: количество отдельно от качества и своевременности, тренд), история работы (`/activity/`).
- [x] Редактирование профиля, блокировка и активация (`set-active`, подтверждение; после деактивации — предупреждение про `open_tasks_count`), сброс пароля — всё только при `can_edit` (учитывает ранги), вкладка «Доступ» (роль + `supervised_departments`, при `can_manage_access`), история прав (`GET /audit/?target_user=<id>`), загрузка аватара.

## F5. Документы
- [x] `/documents` — таблица или сетка: фильтры (отдел, категория, конфиденциальность, теги — свободный ввод, архив), поиск, загрузка документа (диалог: файл с проверкой расширения и размера, категория, конфиденциальность, теги, привязка к задаче).
- [x] `/documents/categories` — дерево «отдел → категории» со счётчиками. Управление категориями и их грантами при `documents.manage_categories`.
- [x] `/documents/document/:id` — метаданные, предпросмотр (`download?inline=true`): PDF — `<iframe>` по blob-URL, изображения — `<img>`; blob только с MIME из `previewable_mime_types`; файлы больше `preview_max_size_mb` — только «Скачать». Кнопка «Скачать» только при `can_download`, версии из `DocumentDetail.versions` (загрузка новой версии, скачивание конкретной версии), связанные задачи, вкладка «Доступ» (гранты + `inherited`, только `manage`; конфиденциальность — только при `can_change_confidentiality`), архив и разархивирование (`archive` с `{archived}`), удаление, история (`GET /audit/?object_type=document&object_id=`, при `can_view_history`). Значок «Конфиденциально».

## F6. Календарь (`/calendar`)
- [x] FullCalendar: режимы день, неделя, месяц, список; русская локаль, первый день — понедельник, timezone организации (плагин или ручная конвертация).
- [x] Источник данных — `GET /calendar/events/?start&end` по видимому диапазону. Всё-дневные события — даты с эксклюзивным `end` (передаются в FullCalendar как есть). Дедлайны задач отличаются цветом по приоритету, просроченные выделены. Клик по дедлайну открывает задачу. Drag/resize — только у событий с `can_edit`.
- [x] Фильтры: отдел, сотрудник (`/users/lookup/`), типы (события и дедлайны).
- [x] Создание и редактирование события (диалог; клик или выделение диапазона в сетке), участники (`/users/lookup/`), видимость (`organization` — только при `calendar.org_events`), напоминание.

## F7. Уведомления (`/notifications` + колокольчик)
- [x] Колокольчик: счётчик непрочитанных (`unread_count` из `GET /notifications/?page_size=10` и из WS), выпадающий список последних 10, «Прочитать все» (`POST /notifications/read/ {all: true}`).
- [x] Страница: фильтр «Непрочитанные / Все», по типу; клик переходит к объекту (по `payload`) и отмечает уведомление прочитанным (`{ids: [id]}`).
- [x] Тост на `notification.created`. Синхронизация между вкладками по `notification.read`.

## F8. Отчёты (`/reports`)
- [x] Вкладки «Организация», «Отделы», «Сотрудники». Фильтры периода и отдела (видимые).
- [x] Графики: тренд «создано / завершено», распределение по статусам и приоритетам, таблица отделов (доля выполненных, просрочки, загрузка), таблица сотрудников с сортировкой (количество, взвешенное количество, своевременность, качество — отдельными колонками).
- [x] Отчёт по сотруднику — drawer или страница на `GET /users/{id}/stats/` + `/activity/`.
- [x] Кнопки экспорта XLSX, PDF и CSV (только при `reports.export`) с текущими фильтрами и `ordering`, индикатор загрузки, таймаут 60 с, повторный клик заблокирован до ответа.

## F9. Аудит (`/audit`) и настройки (`/settings`)
- [x] `/audit` (только `audit.view`): таблица с фильтрами (пользователь — `/users/lookup/`, действие и тип объекта — из перечислений контракта, период, IP, поиск), раскрытие `changes`, пометка `is_masked`.
- [x] `/settings` — вкладки: «Профиль» (`PATCH /auth/me/`, смена пароля, email-уведомления, тема), «Организация» (`org.manage`: название, часовой пояс, рабочие дни и часы, праздники года — `PUT /organization/holidays/`), «Роли» (матрица «роль × разрешение» из `GET /roles/`: просмотр для всех с `users.view`, редактирование только с `roles.manage` через `PUT /roles/{code}/permissions/`).
- [x] Пункт меню «Проекты» не показывается (вне MVP).

## F10. Глобальный поиск и качество
- [x] Глобальный поиск в Topbar (`Ctrl+K`): `/search/?q=`, группы «Задачи / Документы / Сотрудники» с `total` и ссылкой «Показать все», навигация клавиатурой.
- [x] Страницы 403 и 404. Маршрут без нужного разрешения показывает 403, а не пустую страницу.
- [x] `npm run lint`, `npm run typecheck`, `npm test`, `npm run build` проходят без ошибок.
- [x] Тесты (Vitest + RTL + msw): login-форма, interceptor refresh (включая повтор при `refresh_invalid`), кнопки по `allowed_transitions`, Kanban (drop в колонку без подходящего `to_status` не вызывает API), форма задачи (валидация `reason` при смене дедлайна, ошибки с точечными путями), скрытие «Скачать» при `my_access=view`, WS-клиент (коды 4401/4409/4411).
- [ ] Ручная проверка в Chrome, Firefox, Edge и Safari (или WebKit через Playwright; в dev cookie без `Secure`); скриншоты desktop и mobile. Выполнено частично: Chromium (Chrome), desktop 1366 и mobile 375, светлая и тёмная темы, на mock-API; Firefox, Edge, Safari не проверялись.
