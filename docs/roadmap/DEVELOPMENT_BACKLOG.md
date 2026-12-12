# Бэклог разработки

Статусы: Todo · In Development · Done. Сложность S/M/L/XL — **предварительная относительная** оценка (`ASSUMPTION`), не часы и не сроки. Модульные оценки выведены из числа сущностей и действий и подлежат пересмотру при взятии в работу.

## Phase 0 — стабилизация (до расширения)

| ID | Название | Описание | P | Зависимости | Профиль | Сложность | Критерий завершения | Статус |
|---|---|---|---|---|---|---|---|---|
| FIX-01 | Влить отсутствия | закончить UI, прогнать проверки, коммит и PR | P0 | — | Full-stack | M | все тесты зелёные, UI QA, ветка влита | Done (не влито в main) |
| FIX-02 | Компания и филиал сотрудника | TD-01: API, UI, проверка соответствия | P0 | FIX-01 | Full-stack | S | значение сохраняется и фильтрует | Done |
| FIX-03 | 500 на невалидных фильтрах | TD-02 | P1 | — | Backend | S | 400 с `details`, тесты | Done |
| FIX-04 | Молчаливое обрезание списков | TD-03 | P1 | — | Full-stack | M | пагинация или признак `truncated` | Done |
| FIX-05 | Часовые пояса филиалов | TD-07, TD-09 | P1 | — | Backend | M | тесты на два пояса | Done |
| FIX-06 | Киоск-доступ к QR | SEC-03 | P1 | — | Full-stack | M | токен выдаётся только киоску точки | Done |
| FIX-07 | Защита `/admin/` и входа | SEC-02, SEC-04 | P1 | — | DevOps | S | лимит/allowlist, тест | Done |
| FIX-08 | Restore-check и отчёт | TD-16 | P0 | — | DevOps | S | восстановление выполнено, `TEST_REPORT.md` обновлён | Done (на dev) |
| FIX-09 | Актуализировать CLAUDE.md и README | C1–C4 | P1 | — | Tech lead | S | совпадает с кодом, ссылка на `docs/handoff` | Done |

## Phase 1 — Foundation & Core: платформенные задачи

| ID | Название | Описание | P | Зависимости | Профиль | Сложность | Критерий завершения | Статус |
|---|---|---|---|---|---|---|---|---|
| CORE-06 | CI | pipeline из `testing/TEST_STRATEGY.md` | P0 | FIX-01 | DevOps | M | обязательные проверки на PR | In Development (ждёт первого запуска на GitHub) |
| CORE-01 | Person | app `directory`, миграция пользователей | P0 | CORE-06 | Backend | L | у каждого User есть Person, откат проверен | Done |
| CORE-02 | Изоляция портала | `account_type`, deny by default, тест маршрутов | P0 | CORE-06 | Backend | M | перебор маршрутов портальным токеном | Done |
| CORE-03 | RBAC v2 | назначения и области, без изменения поведения | P0 | CORE-01 | Backend | XL | T-09, T-10 | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| CORE-05 | Outbox событий | app `platform`, доставка, мониторинг | P0 | CORE-06 | Backend | M | повторы и идемпотентность в тестах | Todo |
| CORE-04 | Workflow engine | app `workflow`, «Мои согласования» | P0 | CORE-03, CORE-05 | Full-stack | XL | T-08, пилот на заявках | Todo |
| CORE-07 | MFA, приглашения, сброс пароля | SEC-05 | P1 | CORE-02 | Full-stack | M | обязательна для привилегированных | In Development (сброс и приглашения: backend готов, страницы /set-password нет; MFA не начата) |
| CORE-08 | Общие UI-компоненты и пространства | DataTable, Drawer, ⌘K, workspace-навигация | P1 | — | Frontend | L | используются первым новым модулем | Todo |
| CORE-09 | Мониторинг | трекинг ошибок, uptime, метрики | P0 | — | DevOps | M | тестовый алерт получен | Todo |
| CORE-10 | Границы модулей | import-linter, реестры уведомлений и аудита (TD-10) | P1 | CORE-06 | Backend | M | проверка в CI | Todo |
| CORE-11 | Документы для доменов | связь документ—объект, ClamAV | P1 | CORE-03 | Backend | L | SEC-08 закрыт до портала | Todo |
| CORE-12 | Типизированный OpenAPI | сериализаторы ответов, генерация `types.ts` | P2 | CORE-06 | Full-stack | L | `types.ts` генерируется | Todo |

## Модульные задачи

### Phase 1 — модульные задачи

| ID | Название | Описание | P | Зависимости | Профиль | Сложность | Критерий завершения | Статус |
|---|---|---|---|---|---|---|---|---|
| PLT-01 | Единый справочник лиц | Один человек — одна запись Person; учётка, сотрудник, студент, представитель и клиент ссылаются на неё. | P0 | CORE-01, CORE-02 | Backend (платформа) | XL | критерии `docs/modules/platform/identity.md` §15 + DoD | Done (API; UI не сделан) |
| PLT-02 | Роли и области | Несколько ролей на пользователя, каждая со своей областью действия. | P0 | CORE-01, CORE-02 | Backend (платформа) | XL | критерии `docs/modules/platform/access-control.md` §15 + DoD | Todo |
| MGT-02 | Оргструктура | Единая структура: организация, юрлица, филиалы, отделы. | P0 | CORE-03 | Full-stack | S | критерии `docs/modules/management/organization-structure.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| MGT-05 | Согласования | Единый «Мои согласования» поверх всех доменов. | P0 | CORE-03 | Full-stack | XL | критерии `docs/modules/management/approvals.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| HR-01 | Сотрудники | Карточка сотрудника и учётная запись. | P0 | CORE-01, CORE-03 | Full-stack | S | критерии `docs/modules/hr/employees.md` §15 + DoD | Todo |
| HR-07 | Отпуска и отсутствия | Отпуск, больничный, отгул, без содержания, командировка с остатком отпуска. | P0 | CORE-01, CORE-03 | Full-stack | S | критерии `docs/modules/hr/leave-requests.md` §15 + DoD | Done (не влито в main) |
| MGT-01 | Главный дашборд | Первая страница: что требует внимания сегодня. | P1 | CORE-03 | Full-stack | S | критерии `docs/modules/management/dashboard.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| MGT-03 | Проекты | Группировать задачи в проекты с этапами и сроками. | P1 | CORE-03 | Full-stack | XL | критерии `docs/modules/management/projects.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| MGT-04 | Внутренние заявки | Любая внутренняя просьба (справка, пропуск, ремонт, канцтовары) по типизированной форме с SLA. | P1 | CORE-03 | Full-stack | XL | критерии `docs/modules/management/internal-requests.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| HR-04 | Должности | Штатное расписание. | P1 | CORE-01, CORE-03 | Full-stack | M | критерии `docs/modules/hr/positions.md` §15 + DoD | Todo |
| HR-06 | Увольнение | Гарантированный отзыв доступов, возврат имущества и расчёт. | P1 | CORE-01, CORE-03 | Full-stack | M | критерии `docs/modules/hr/offboarding.md` §15 + DoD | Todo |
| HR-10 | Личное дело | Договоры, приказы, копии удостоверений сотрудника. | P1 | CORE-01, CORE-03 | Full-stack | M | критерии `docs/modules/hr/employee-documents.md` §15 + DoD | Todo |
| MGT-06 | База знаний | Регламенты и инструкции с версиями. | P2 | CORE-03 | Full-stack | L | критерии `docs/modules/management/knowledge-base.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| MGT-07 | Совещания | Повестка, протокол и решения с контролем исполнения. | P2 | CORE-03 | Full-stack | L | критерии `docs/modules/management/meetings.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| MGT-08 | Объявления | Официальные сообщения с подтверждением прочтения. | P2 | CORE-03 | Full-stack | L | критерии `docs/modules/management/announcements.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| HR-05 | Приём и адаптация | Чек-лист приёма: учётка, доступы, техника, обучение, документы. | P2 | CORE-01, CORE-03 | Full-stack | L | критерии `docs/modules/hr/onboarding.md` §15 + DoD | Todo |

### Phase 2 — модульные задачи

| ID | Название | Описание | P | Зависимости | Профиль | Сложность | Критерий завершения | Статус |
|---|---|---|---|---|---|---|---|---|
| EDU-01 | Студенты | Карточка обучающегося от заявки до выпуска. | P0 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | L | критерии `docs/modules/education/students.md` §15 + DoD | Backend Done (UI не сделан) |
| EDU-02 | Родители и представители | Законные представители и их права по каждому студенту. | P0 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | L | критерии `docs/modules/education/guardians.md` §15 + DoD | Todo |
| EDU-03 | Преподаватели | Преподавательский профиль штатных и внешних. | P0 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | M | критерии `docs/modules/education/teachers.md` §15 + DoD | Todo |
| EDU-04 | Курсы | Каталог курсов и тарифы. | P0 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | L | критерии `docs/modules/education/courses.md` §15 + DoD | Backend Done (UI не сделан) |
| EDU-06 | Группы | Учебные группы с составом, преподавателем и расписанием. | P0 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | L | критерии `docs/modules/education/groups.md` §15 + DoD | Todo |
| EDU-07 | Зачисления | Связь студента с группой: договор, цена, срок. | P0 | CORE-01, CORE-02, CORE-03, EDU students/groups, legal/contracts (минимум) | Backend + Frontend | L | критерии `docs/modules/education/enrollments.md` §15 + DoD | Todo |
| EDU-09 | Расписание занятий | Регулярное расписание группы и генерация занятий. | P0 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | M | критерии `docs/modules/education/schedules.md` §15 + DoD | Todo |
| EDU-10 | Занятия | Конкретное занятие: тема, замена, отмена, перенос. | P0 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | L | критерии `docs/modules/education/lessons.md` §15 + DoD | Todo |
| EDU-11 | Посещаемость | Отметки присутствия по занятиям. Не путать с отметками сотрудников. | P0 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | M | критерии `docs/modules/education/attendance.md` §15 + DoD | Todo |
| EDU-13 | Оценки | Оценки с полной историей изменений. | P0 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | L | критерии `docs/modules/education/grades.md` §15 + DoD | Todo |
| EDU-17 | Оплаты студентов | График начислений и оплат по зачислению. | P0 | CORE-01, CORE-02, CORE-03, finance invoices/payments | Backend + Frontend | S | критерии `docs/modules/education/student-payments.md` §15 + DoD | Todo |
| EDU-19 | Возвраты | Возврат оплаты с расчётом и согласованием. | P0 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | M | критерии `docs/modules/education/refunds.md` §15 + DoD | Todo |
| FIN-04 | Операции | Единый неизменяемый реестр движения денег. | P0 | CORE-01, CORE-03, CORE-05 | Backend (финансовый) + Frontend | XL | критерии `docs/modules/finance/transactions.md` §15 + DoD | Todo |
| FIN-05 | Счета и кассы | Расчётные счета, кассы, кошельки компаний. | P0 | CORE-01, CORE-03, CORE-05 | Backend (финансовый) + Frontend | M | критерии `docs/modules/finance/accounts.md` §15 + DoD | Todo |
| FIN-06 | Счета на оплату | Начисления студентам и клиентам, входящие счета поставщиков. | P0 | CORE-01, CORE-03, CORE-05 | Backend (финансовый) + Frontend | L | критерии `docs/modules/finance/invoices.md` §15 + DoD | Todo |
| FIN-07 | Платежи | Приём и выплата денег с распределением по счетам. | P0 | CORE-01, CORE-03, CORE-05 | Backend (финансовый) + Frontend | L | критерии `docs/modules/finance/payments.md` §15 + DoD | Todo |
| LEG-05 | Контрагенты | Единый справочник для юристов, финансов, продаж и закупок. | P0 | CORE-03, CORE-04 | Full-stack | M | критерии `docs/modules/legal/counterparties.md` §15 + DoD | Todo |
| EDU-05 | Программы | Объединение курсов в программу обучения. | P1 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | M | критерии `docs/modules/education/programs.md` §15 + DoD | Todo |
| EDU-08 | Аудитории | Аудитории филиалов. Бронирование общее с operations/room-booking. | P1 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | M | критерии `docs/modules/education/classrooms.md` §15 + DoD | Todo |
| EDU-12 | Контрольные точки | Тесты и срезы с весами. | P1 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | M | критерии `docs/modules/education/assessments.md` §15 + DoD | Todo |
| EDU-14 | Экзамены | Экзамены как вид контрольной точки с допуском и пересдачей. | P1 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | S | критерии `docs/modules/education/exams.md` §15 + DoD | Todo |
| EDU-18 | Скидки | Скидки с основанием и согласованием. | P1 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | M | критерии `docs/modules/education/discounts.md` §15 + DoD | Todo |
| EDU-21 | Портал студента | Расписание, посещаемость, оценки, задания и платежи студента. | P1 | CORE-01, CORE-02, CORE-03, CORE-02, CORE-07 | Backend + Frontend | L | критерии `docs/modules/education/student-portal.md` §15 + DoD | Todo |
| EDU-22 | Портал родителя | Дети, их расписание, посещаемость, оценки и оплаты. | P1 | CORE-01, CORE-02, CORE-03, CORE-02, CORE-07 | Backend + Frontend | M | критерии `docs/modules/education/parent-portal.md` §15 + DoD | Todo |
| EDU-23 | Кабинет преподавателя | Всё на сегодня: занятия, отметки, проверка работ. | P1 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | S | критерии `docs/modules/education/teacher-workspace.md` §15 + DoD | Todo |
| CRM-01 | Лиды | Приём и квалификация обращений. | P1 | CORE-01, CORE-03 | Full-stack | L | критерии `docs/modules/crm/leads.md` §15 + DoD | Todo |
| CRM-02 | Контакты | Контактные лица клиентов поверх Person. | P1 | CORE-01, CORE-03 | Full-stack | M | критерии `docs/modules/crm/contacts.md` §15 + DoD | Todo |
| CRM-03 | Клиенты | Клиент с историей сделок, договоров, оплат. | P1 | CORE-01, CORE-03 | Full-stack | M | критерии `docs/modules/crm/customers.md` §15 + DoD | Todo |
| CRM-04 | Сделки | Сделки по этапам воронки. | P1 | CORE-01, CORE-03 | Full-stack | L | критерии `docs/modules/crm/deals.md` §15 + DoD | Todo |
| CRM-06 | Взаимодействия | Единая лента касаний с клиентом. | P1 | CORE-01, CORE-03 | Full-stack | M | критерии `docs/modules/crm/interactions.md` §15 + DoD | Todo |
| CRM-09 | Повторные касания | Следующее действие по лиду и сделке. | P1 | CORE-01, CORE-03 | Full-stack | M | критерии `docs/modules/crm/follow-ups.md` §15 + DoD | Todo |
| OPS-03 | Бронирование помещений | Бронь переговорных и аудиторий без накладок. | P1 | CORE-04 | Full-stack | M | критерии `docs/modules/operations/room-booking.md` §15 + DoD | Todo |
| EDU-15 | Задания | Домашние задания и их проверка. Отдельно от рабочих tasks. | P2 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | XL | критерии `docs/modules/education/assignments.md` §15 + DoD | Todo |
| EDU-16 | Учебные материалы | Материалы курса и группы. | P2 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | M | критерии `docs/modules/education/learning-materials.md` §15 + DoD | Todo |
| EDU-20 | Сертификаты | Выдача и проверка сертификатов. | P2 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | L | критерии `docs/modules/education/certificates.md` §15 + DoD | Todo |
| CRM-05 | Воронка | Настройка воронок и этапов. | P2 | CORE-01, CORE-03 | Full-stack | M | критерии `docs/modules/crm/sales-pipeline.md` §15 + DoD | Todo |

### Phase 3 — модульные задачи

| ID | Название | Описание | P | Зависимости | Профиль | Сложность | Критерий завершения | Статус |
|---|---|---|---|---|---|---|---|---|
| FIN-03 | Расходы | Расходы с согласованием и документами. | P0 | CORE-01, CORE-03, CORE-05 | Backend (финансовый) + Frontend | S | критерии `docs/modules/finance/expenses.md` §15 + DoD | Todo |
| LEG-01 | Договоры | Единый реестр договоров всех доменов. | P0 | CORE-03, CORE-04 | Full-stack | L | критерии `docs/modules/legal/contracts.md` §15 + DoD | Todo |
| HR-08 | Данные для зарплаты | Ставки сотрудников с историей. Расчёт — в finance/payroll. | P1 | CORE-01, CORE-03 | Full-stack | M | критерии `docs/modules/hr/payroll-data.md` §15 + DoD | Todo |
| FIN-01 | Финансовый дашборд | Остатки, поступления, расходы, долги, план-факт. | P1 | CORE-01, CORE-03, CORE-05 | Backend (финансовый) + Frontend | S | критерии `docs/modules/finance/financial-dashboard.md` §15 + DoD | Todo |
| FIN-02 | Доходы | Учёт поступлений по статьям. | P1 | CORE-01, CORE-03, CORE-05 | Backend (финансовый) + Frontend | S | критерии `docs/modules/finance/income.md` §15 + DoD | Todo |
| FIN-08 | Зарплата | Начисления по табелю: ставка × отработанное + сверхурочные + премии − штрафы − авансы. KGS, без налогов (решение от 2026-12-10). | P1 | CORE-01, CORE-03, CORE-05, HR payroll-data, закрытый табель | Backend (финансовый) + Frontend | XL | критерии `docs/modules/finance/payroll.md` §15 + DoD | Todo |
| FIN-10 | Касса | Кассовые смены и сверка наличных. | P1 | CORE-01, CORE-03, CORE-05 | Backend (финансовый) + Frontend | M | критерии `docs/modules/finance/cash-management.md` §15 + DoD | Todo |
| FIN-12 | Дебиторская задолженность | Долги по возрасту и напоминания. | P1 | CORE-01, CORE-03, CORE-05 | Backend (финансовый) + Frontend | S | критерии `docs/modules/finance/accounts-receivable.md` §15 + DoD | Todo |
| FIN-15 | Финансовые отчёты | ДДС, доходы и расходы, дебиторка по компаниям и филиалам. | P1 | CORE-01, CORE-03, CORE-05 | Backend (финансовый) + Frontend | M | критерии `docs/modules/finance/financial-reports.md` §15 + DoD | Todo |
| FIN-16 | Закрытие периода | Запрет изменений после закрытия месяца. | P1 | CORE-01, CORE-03, CORE-05 | Backend (финансовый) + Frontend | L | критерии `docs/modules/finance/period-closing.md` §15 + DoD | Todo |
| LEG-02 | Шаблоны договоров | Шаблоны с переменными. | P1 | CORE-03, CORE-04 | Full-stack | M | критерии `docs/modules/legal/contract-templates.md` §15 + DoD | Todo |
| LEG-03 | Обращения к юристам | Очередь обращений с SLA. | P1 | CORE-03, CORE-04 | Full-stack | M | критерии `docs/modules/legal/legal-requests.md` §15 + DoD | Todo |
| LEG-04 | Юридическая экспертиза | Заключение по версии договора. | P1 | CORE-03, CORE-04 | Full-stack | M | критерии `docs/modules/legal/legal-reviews.md` §15 + DoD | Todo |
| LEG-09 | Контроль сроков | Заблаговременные напоминания об истечении. | P1 | CORE-03, CORE-04 | Full-stack | S | критерии `docs/modules/legal/expiration-monitoring.md` §15 + DoD | Todo |
| CRM-11 | Договоры продаж | Договор из выигранной сделки. | P1 | CORE-01, CORE-03 | Full-stack | S | критерии `docs/modules/crm/contracts.md` §15 + DoD | Todo |
| HR-02 | Кандидаты | База кандидатов с согласием на хранение данных. | P2 | CORE-01, CORE-03 | Full-stack | M | критерии `docs/modules/hr/candidates.md` §15 + DoD | Todo |
| HR-03 | Подбор | Воронка найма по вакансиям. | P2 | CORE-01, CORE-03 | Full-stack | XL | критерии `docs/modules/hr/recruitment.md` §15 + DoD | Todo |
| FIN-09 | Авансы | Авансы с удержанием в расчёте. | P2 | CORE-01, CORE-03, CORE-05 | Backend (финансовый) + Frontend | M | критерии `docs/modules/finance/advances.md` §15 + DoD | Todo |
| FIN-11 | Бюджетирование | Годовой бюджет по статьям и отделам, план-факт. | P2 | CORE-01, CORE-03, CORE-05 | Backend (финансовый) + Frontend | M | критерии `docs/modules/finance/budgeting.md` §15 + DoD | Todo |
| FIN-13 | Сверка | Сопоставление выписки с операциями. | P2 | CORE-01, CORE-03, CORE-05 | Backend (финансовый) + Frontend | L | критерии `docs/modules/finance/reconciliation.md` §15 + DoD | Todo |
| FIN-14 | Налоговый календарь | Сроки отчётности и платежей с напоминаниями. Расчёта налогов нет. | P2 | CORE-01, CORE-03, CORE-05 | Backend (финансовый) + Frontend | M | критерии `docs/modules/finance/tax-calendar.md` §15 + DoD | Todo |
| LEG-06 | Доверенности | Реестр доверенностей и сроков. | P2 | CORE-03, CORE-04 | Full-stack | M | критерии `docs/modules/legal/powers-of-attorney.md` §15 + DoD | Todo |
| LEG-07 | Претензии | Входящие и исходящие претензии. | P2 | CORE-03, CORE-04 | Full-stack | M | критерии `docs/modules/legal/claims.md` §15 + DoD | Todo |
| CRM-10 | Коммерческие предложения | КП из шаблона с согласованием скидок. | P2 | CORE-01, CORE-03 | Full-stack | M | критерии `docs/modules/crm/commercial-proposals.md` §15 + DoD | Todo |

### Phase 4 — модульные задачи

| ID | Название | Описание | P | Зависимости | Профиль | Сложность | Критерий завершения | Статус |
|---|---|---|---|---|---|---|---|---|
| ITS-01 | IT-поддержка | Единая точка обращения в IT. | P1 | CORE-03 | Full-stack | S | критерии `docs/modules/itsm/helpdesk.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| ITS-02 | Обращения | Жизненный цикл обращения. | P1 | CORE-03 | Full-stack | L | критерии `docs/modules/itsm/tickets.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| ITS-04 | IT-активы | Компьютеры и периферия с держателями. | P1 | CORE-03 | Full-stack | S | критерии `docs/modules/itsm/it-assets.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| ITS-12 | Управление доступами | Заявки на доступы к внешним системам и их отзыв. | P1 | CORE-03 | Full-stack | M | критерии `docs/modules/itsm/access-management.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| ITS-14 | Мониторинг | Доступность сервисов и внутренний healthcheck. | P1 | CORE-03 | Full-stack | M | критерии `docs/modules/itsm/monitoring.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| RES-01 | Склады | Склады и номенклатура. | P1 | CORE-03, CORE-04 | Full-stack | L | критерии `docs/modules/resources/warehouse.md` §15 + DoD | Todo |
| RES-02 | Остатки | Текущие остатки и дефицит. | P1 | CORE-03, CORE-04 | Full-stack | S | критерии `docs/modules/resources/inventory.md` §15 + DoD | Todo |
| RES-03 | Оборудование и имущество | Единый реестр имущества, включая IT. | P1 | CORE-03, CORE-04 | Full-stack | M | критерии `docs/modules/resources/equipment.md` §15 + DoD | Todo |
| RES-04 | Выдача имущества | Кто и что держит, с актом. | P1 | CORE-03, CORE-04 | Full-stack | M | критерии `docs/modules/resources/asset-assignment.md` §15 + DoD | Todo |
| RES-05 | Возврат имущества | Приём имущества с состоянием. | P1 | CORE-03, CORE-04 | Full-stack | S | критерии `docs/modules/resources/asset-returns.md` §15 + DoD | Todo |
| RES-06 | Движения | Приход, расход, перемещение. | P1 | CORE-03, CORE-04 | Full-stack | M | критерии `docs/modules/resources/stock-movements.md` §15 + DoD | Todo |
| RES-08 | Закупки | Заявка, согласование, заказ, приёмка, оплата. | P1 | CORE-03, CORE-04 | Full-stack | XL | критерии `docs/modules/resources/procurement.md` §15 + DoD | Todo |
| HR-11 | Внутреннее обучение | Обязательное и добровольное обучение сотрудников. | P2 | CORE-01, CORE-03 | Full-stack | M | критерии `docs/modules/hr/internal-training.md` §15 + DoD | Todo |
| LEG-08 | Судебные дела | Ведение дел и заседаний. | P2 | CORE-03, CORE-04 | Full-stack | M | критерии `docs/modules/legal/legal-cases.md` §15 + DoD | Todo |
| LEG-10 | Юридический архив | Архив с режимом хранения. | P2 | CORE-03, CORE-04 | Full-stack | S | критерии `docs/modules/legal/legal-archive.md` §15 + DoD | Todo |
| ITS-03 | Инциденты | Аварии: severity, хронология, разбор. | P2 | CORE-03 | Full-stack | M | критерии `docs/modules/itsm/incidents.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| ITS-05 | Лицензии | Лицензии, места, сроки. | P2 | CORE-03 | Full-stack | L | критерии `docs/modules/itsm/software-licenses.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| ITS-06 | Инфраструктура | Реестр сервисов и ресурсов с владельцами. | P2 | CORE-03 | Full-stack | M | критерии `docs/modules/itsm/infrastructure.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| ITS-07 | Серверы | Серверы, окружения, провайдеры. | P2 | CORE-03 | Full-stack | S | критерии `docs/modules/itsm/servers.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| ITS-08 | Домены | Домены и TLS-сертификаты со сроками. | P2 | CORE-03 | Full-stack | M | критерии `docs/modules/itsm/domains.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| ITS-09 | Проекты разработки | Разработка поверх общих проектов и задач. | P2 | CORE-03 | Full-stack | S | критерии `docs/modules/itsm/development-projects.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| ITS-13 | Техдокументация | Инструкции и runbook в базе знаний. | P2 | CORE-03 | Full-stack | S | критерии `docs/modules/itsm/technical-documentation.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| OPS-01 | Командировки | Согласование, аванс, отчёт и табель. | P2 | CORE-04 | Full-stack | M | критерии `docs/modules/operations/business-trips.md` §15 + DoD | Todo |
| OPS-04 | Посетители | Регистрация гостей на ресепшене. | P2 | CORE-04 | Full-stack | L | критерии `docs/modules/operations/visitor-management.md` §15 + DoD | Todo |
| OPS-05 | Внутренние мероприятия | Корпоративные мероприятия с регистрацией участия. | P2 | CORE-04 | Full-stack | S | критерии `docs/modules/operations/internal-events.md` §15 + DoD | Todo |
| RES-07 | Списания | Списание с комиссией и согласованием. | P2 | CORE-03, CORE-04 | Full-stack | M | критерии `docs/modules/resources/write-offs.md` §15 + DoD | Todo |
| RES-09 | Инвентаризации | Пересчёт и акт расхождений. | P2 | CORE-03, CORE-04 | Full-stack | M | критерии `docs/modules/resources/inventory-audits.md` §15 + DoD | Todo |

### Phase 5 — модульные задачи

| ID | Название | Описание | P | Зависимости | Профиль | Сложность | Критерий завершения | Статус |
|---|---|---|---|---|---|---|---|---|
| ANL-01 | Дашборд руководителя | Ключевые показатели организации на одном экране. | P1 | CORE-05 | Backend + Frontend | L | критерии `docs/modules/analytics/executive-dashboard.md` §15 + DoD | Todo |
| HR-09 | Оценка персонала | Периодическая оценка и рейтинг на прозрачных метриках. | P2 | CORE-01, CORE-03 | Full-stack | L | критерии `docs/modules/hr/employee-performance.md` §15 + DoD | Todo |
| EDU-24 | Аналитика обучения | Набор, удержание, посещаемость, успеваемость, выручка по курсам. | P2 | CORE-01, CORE-02, CORE-03 | Backend + Frontend | S | критерии `docs/modules/education/education-analytics.md` §15 + DoD | Todo |
| CRM-12 | Аналитика продаж | Конверсия, источники, выручка, менеджеры. | P2 | CORE-01, CORE-03 | Full-stack | S | критерии `docs/modules/crm/sales-analytics.md` §15 + DoD | Todo |
| OPS-02 | Контроль качества | Проверки занятий и процессов с действиями по итогам. | P2 | CORE-04 | Full-stack | M | критерии `docs/modules/operations/quality-control.md` §15 + DoD | Todo |
| ANL-02 | Финансовая аналитика | Маржинальность курсов и филиалов, динамика. | P2 | CORE-05 | Backend + Frontend | S | критерии `docs/modules/analytics/financial-analytics.md` §15 + DoD | Todo |
| ANL-03 | HR-аналитика | Численность, текучесть, посещаемость, отсутствия. | P2 | CORE-05 | Backend + Frontend | S | критерии `docs/modules/analytics/hr-analytics.md` §15 + DoD | Todo |
| ANL-04 | KPI отделов | Цели и факт по отделам. | P2 | CORE-05 | Backend + Frontend | S | критерии `docs/modules/analytics/department-kpis.md` §15 + DoD | Todo |
| ANL-05 | Эффективность сотрудников | Метрики выполнения задач сотрудниками. Оценка персонала — hr/employee-performance. | P2 | CORE-05 | Backend + Frontend | S | критерии `docs/modules/analytics/employee-performance.md` §15 + DoD | Todo |
| ANL-06 | Операционные отчёты | Отчёты по задачам и подразделениям с экспортом. | P2 | CORE-05 | Backend + Frontend | S | критерии `docs/modules/analytics/operational-reports.md` §15 + DoD | Todo |
| ANL-07 | Отчёты аудита | Просмотр и выгрузка журнала действий. | P2 | CORE-05 | Backend + Frontend | S | критерии `docs/modules/analytics/audit-reports.md` §15 + DoD | Todo |

### Phase 6 — модульные задачи

| ID | Название | Описание | P | Зависимости | Профиль | Сложность | Критерий завершения | Статус |
|---|---|---|---|---|---|---|---|---|
| ITS-10 | Интеграция с GitHub | Связать коммиты и PR с задачами, получать выкаты. | P2 | CORE-03 | Full-stack | M | критерии `docs/modules/itsm/github-integration.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| ITS-11 | Выкаты | Журнал выкатов и откатов. | P2 | CORE-03 | Full-stack | M | критерии `docs/modules/itsm/deployment-tracking.md` §15 + DoD | In Development (дополнительные роли с областью сделаны; основная роль ещё в User.role) |
| CRM-07 | Звонки | Журнал звонков и записи. | P2 | CORE-01, CORE-03 | Full-stack | S | критерии `docs/modules/crm/calls.md` §15 + DoD | Todo |
| CRM-08 | Сообщения | Переписка с клиентами из мессенджеров. | P2 | CORE-01, CORE-03 | Full-stack | S | критерии `docs/modules/crm/messages.md` §15 + DoD | Todo |
