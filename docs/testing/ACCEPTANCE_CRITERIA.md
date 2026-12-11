# Критерии приёмки

## Платформа (Phase 1)

- Все пользователи имеют Person; права до и после миграции RBAC совпадают.
- Портальный токен получает отказ на каждом внутреннем маршруте (автотест перебором).
- Сотрудник привязывается к компании и филиалу; изоляция филиалов покрыта тестами.
- CI блокирует слияние при падении любой проверки.
- Ошибки приложения видны в трекере; о недоступности приходит оповещение.
- Восстановление из бэкапа выполнено на текущей версии и задокументировано.

## Общие для любого модуля

См. `docs/handoff/DEFINITION_OF_DONE.md` и `docs/modules/COMMON.md`.

## По модулям

### Core Platform — ядро

- **Единый справочник лиц** (`modules/platform/identity.md`): после миграции у каждого User есть Person, данные не потеряны.
- **Роли и области** (`modules/platform/access-control.md`): матрица доступа существующих тестов даёт те же результаты после миграции.

### Management — руководство

- **Главный дашборд** (`modules/management/dashboard.md`): у каждой роли нет пустых и запрещённых виджетов; цифры совпадают с отчётами.
- **Оргструктура** (`modules/management/organization-structure.md`): сотрудника можно привязать к филиалу, счётчик филиала это отражает.
- **Задачи** (`modules/management/tasks.md`): существующие тесты state machine и матрицы доступа остаются зелёными после любых расширений.
- **Проекты** (`modules/management/projects.md`): проект с 200 задачами открывается без N+1.
- **Внутренние заявки** (`modules/management/internal-requests.md`): новый тип заявки создаётся без изменения кода.
- **Согласования** (`modules/management/approvals.md`): решение и изменение объекта атомарны.
- **Календарь** (`modules/management/calendar.md`): слои других доменов не раскрывают записи вне прав.
- **Документы** (`modules/management/documents.md`): ни один домен не хранит файлы мимо documents (кроме аватаров).
- **База знаний** (`modules/management/knowledge-base.md`): поиск по заголовку и тексту на русском.
- **Совещания** (`modules/management/meetings.md`): из решения создаётся задача со ссылкой на встречу.
- **Объявления** (`modules/management/announcements.md`): отчёт показывает не подтвердивших.

### Education — образование

- **Студенты** (`modules/education/students.md`): повторная регистрация того же человека невозможна.
- **Родители и представители** (`modules/education/guardians.md`): отзыв связи немедленно закрывает доступ в портале.
- **Преподаватели** (`modules/education/teachers.md`): нагрузка считается из проведённых занятий.
- **Курсы** (`modules/education/courses.md`): цена зачисления зафиксирована в Enrollment.price.
- **Программы** (`modules/education/programs.md`): прогресс студента по программе виден.
- **Группы** (`modules/education/groups.md`): преподаватель видит только свои группы.
- **Зачисления** (`modules/education/enrollments.md`): Idempotency-Key обязателен на создании.
- **Аудитории** (`modules/education/classrooms.md`): двойное бронирование невозможно при параллельных запросах.
- **Расписание занятий** (`modules/education/schedules.md`): перегенерация не трогает проведённые занятия.
- **Занятия** (`modules/education/lessons.md`): отмена уведомляет студентов и представителей.
- **Посещаемость** (`modules/education/attendance.md`): отметка 20 студентов одним запросом.
- **Контрольные точки** (`modules/education/assessments.md`): до публикации студент не видит баллы.
- **Оценки** (`modules/education/grades.md`): любое изменение восстанавливается по GradeHistory.
- **Экзамены** (`modules/education/exams.md`): ведомость экспортируется в PDF.
- **Задания** (`modules/education/assignments.md`): сдача после дедлайна помечается.
- **Учебные материалы** (`modules/education/learning-materials.md`): отчисленный теряет доступ.
- **Оплаты студентов** (`modules/education/student-payments.md`): баланс = сумма счетов − сумма распределений.
- **Скидки** (`modules/education/discounts.md`): порог согласования настраивается.
- **Возвраты** (`modules/education/refunds.md`): выплата создаёт проводку расхода.
- **Сертификаты** (`modules/education/certificates.md`): номер уникален.
- **Портал студента** (`modules/education/student-portal.md`): тест обходит все внутренние маршруты портальным токеном и получает отказ.
- **Портал родителя** (`modules/education/parent-portal.md`): отзыв связи закрывает доступ сразу, без ожидания кэша.
- **Кабинет преподавателя** (`modules/education/teacher-workspace.md`): работает на 320 px.
- **Аналитика обучения** (`modules/education/education-analytics.md`): определения показателей описаны в KpiDefinition.

### HR & Staff — персонал

- **Сотрудники** (`modules/hr/employees.md`): один человек = одна Person при повторном найме.
- **Кандидаты** (`modules/hr/candidates.md`): дубль по телефону не создаётся без подтверждения.
- **Подбор** (`modules/hr/recruitment.md`): приём создаёт Employment в статусе onboarding.
- **Должности** (`modules/hr/positions.md`): существующие строки position сопоставлены без потерь.
- **Отделы** (`modules/hr/departments.md`): смена начальника не меняет права сама по себе.
- **Приём и адаптация** (`modules/hr/onboarding.md`): запуск автоматический по событию приёма.
- **Увольнение** (`modules/hr/offboarding.md`): после закрытия у человека нет активных доступов.
- **Графики работы** (`modules/hr/work-schedules.md`): генерация смен учитывает праздники для weekly.
- **Смены** (`modules/hr/shifts.md`): выдача QR ограничена отдельной киоск-ролью и филиалом.
- **Табель** (`modules/hr/timesheets.md`): часы табеля совпадают с расчётным листом.
- **Отпуска и отсутствия** (`modules/hr/leave-requests.md`): ветка влита, UI проходит QA на всех ширинах.
- **Сверхурочные** (`modules/hr/overtime.md`): сумма в табеле равна сумме одобренных.
- **Данные для зарплаты** (`modules/hr/payroll-data.md`): каждый просмотр чужой ставки пишется в аудит.
- **Оценка персонала** (`modules/hr/employee-performance.md`): балл воспроизводим из сохранённых входных данных.
- **Личное дело** (`modules/hr/employee-documents.md`): личное дело не появляется в общем поиске у посторонних.
- **Внутреннее обучение** (`modules/hr/internal-training.md`): отчёт по непрошедшим.

### Finance — финансы

- **Финансовый дашборд** (`modules/finance/financial-dashboard.md`): остаток = начальный + приходы − расходы.
- **Доходы** (`modules/finance/income.md`): сумма доходов совпадает с ledger.
- **Расходы** (`modules/finance/expenses.md`): у каждой расходной проводки есть основание.
- **Операции** (`modules/finance/transactions.md`): изменить проведённую операцию нельзя ни через API, ни через ORM.
- **Счета и кассы** (`modules/finance/accounts.md`): остаток вычисляется, а не вводится.
- **Счета на оплату** (`modules/finance/invoices.md`): ежемесячная генерация идемпотентна.
- **Платежи** (`modules/finance/payments.md`): двойное проведение невозможно на уровне БД.
- **Зарплата** (`modules/finance/payroll.md`): пересчёт черновика детерминирован.
- **Авансы** (`modules/finance/advances.md`): выплаченный аванс удержан ровно один раз.
- **Касса** (`modules/finance/cash-management.md`): ожидаемая сумма считается системой.
- **Бюджетирование** (`modules/finance/budgeting.md`): план-факт по статье и месяцу.
- **Дебиторская задолженность** (`modules/finance/accounts-receivable.md`): сумма aging равна общей дебиторке.
- **Сверка** (`modules/finance/reconciliation.md`): закрытая сверка неизменяема.
- **Налоговый календарь** (`modules/finance/tax-calendar.md`): просрочка видна главбуху.
- **Финансовые отчёты** (`modules/finance/financial-reports.md`): отчёт сходится с ledger.
- **Закрытие периода** (`modules/finance/period-closing.md`): после закрытия все мутации отклоняются.

### Legal — юридический отдел

- **Договоры** (`modules/legal/contracts.md`): по любому договору видно, кто и когда согласовал какую версию.
- **Шаблоны договоров** (`modules/legal/contract-templates.md`): старые договоры не меняются.
- **Обращения к юристам** (`modules/legal/legal-requests.md`): просроченные видны старшему юристу.
- **Юридическая экспертиза** (`modules/legal/legal-reviews.md`): без approved договор не уходит на подписание.
- **Контрагенты** (`modules/legal/counterparties.md`): дубль по ИНН невозможен.
- **Доверенности** (`modules/legal/powers-of-attorney.md`): просроченные помечаются автоматически.
- **Претензии** (`modules/legal/claims.md`): срок ответа контролируется.
- **Судебные дела** (`modules/legal/legal-cases.md`): хронология дела полная.
- **Версии документов** (`modules/legal/document-versions.md`): sha256 хранится для каждой версии.
- **Контроль сроков** (`modules/legal/expiration-monitoring.md`): одно напоминание на порог.
- **Юридический архив** (`modules/legal/legal-archive.md`): архив только на чтение.

### IT Workspace

- **IT-поддержка** (`modules/itsm/helpdesk.md`): время реакции измеряется.
- **Обращения** (`modules/itsm/tickets.md`): SLA считается по рабочим часам.
- **Инциденты** (`modules/itsm/incidents.md`): хронология неизменяема.
- **IT-активы** (`modules/itsm/it-assets.md`): у сотрудника виден список техники.
- **Лицензии** (`modules/itsm/software-licenses.md`): ключ отсутствует в списковых ответах.
- **Инфраструктура** (`modules/itsm/infrastructure.md`): в ответах API нет паролей и ключей.
- **Серверы** (`modules/itsm/servers.md`): фильтр по kind.
- **Домены** (`modules/itsm/domains.md`): срок TLS обновляется ежедневно.
- **Проекты разработки** (`modules/itsm/development-projects.md`): проект связан с репозиторием.
- **Интеграция с GitHub** (`modules/itsm/github-integration.md`): повтор доставки не дублирует запись.
- **Выкаты** (`modules/itsm/deployment-tracking.md`): приём по сервисному токену с одним правом.
- **Управление доступами** (`modules/itsm/access-management.md`): отчёт «кто имеет доступ к системе X».
- **Техдокументация** (`modules/itsm/technical-documentation.md`): статья привязывается к ресурсу.
- **Мониторинг** (`modules/itsm/monitoring.md`): алерт не повторяется до восстановления.

### CRM & Sales

- **Лиды** (`modules/crm/leads.md`): двойная конверсия невозможна.
- **Контакты** (`modules/crm/contacts.md`): изменение телефона видно везде.
- **Клиенты** (`modules/crm/customers.md`): финансовые суммы видны только с правом finance.
- **Сделки** (`modules/crm/deals.md`): Deal.win идемпотентен.
- **Воронка** (`modules/crm/sales-pipeline.md`): конверсия по этапам.
- **Взаимодействия** (`modules/crm/interactions.md`): хронология по клиенту.
- **Звонки** (`modules/crm/calls.md`): нет дублей по external_id.
- **Сообщения** (`modules/crm/messages.md`): неудачная отправка видна.
- **Повторные касания** (`modules/crm/follow-ups.md`): сделка без follow-up подсвечена.
- **Коммерческие предложения** (`modules/crm/commercial-proposals.md`): PDF соответствует сохранённым суммам.
- **Договоры продаж** (`modules/crm/contracts.md`): связь сделка—договор двусторонняя.
- **Аналитика продаж** (`modules/crm/sales-analytics.md`): определения метрик задокументированы.

### Operations

- **Командировки** (`modules/operations/business-trips.md`): одобрение создаёт ровно одну заявку отсутствия.
- **Контроль качества** (`modules/operations/quality-control.md`): действия оформляются задачами.
- **Бронирование помещений** (`modules/operations/room-booking.md`): пересечения невозможны.
- **Посетители** (`modules/operations/visitor-management.md`): список находящихся в здании.
- **Внутренние мероприятия** (`modules/operations/internal-events.md`): список подтвердивших.

### Resources — имущество и закупки

- **Склады** (`modules/resources/warehouse.md`): остатки по складам.
- **Остатки** (`modules/resources/inventory.md`): остаток равен сумме движений.
- **Оборудование и имущество** (`modules/resources/equipment.md`): inventory_no уникален.
- **Выдача имущества** (`modules/resources/asset-assignment.md`): история держателей полная.
- **Возврат имущества** (`modules/resources/asset-returns.md`): offboarding видит невозвращённое.
- **Движения** (`modules/resources/stock-movements.md`): остаток не уходит в минус.
- **Списания** (`modules/resources/write-offs.md`): акт в PDF.
- **Закупки** (`modules/resources/procurement.md`): приёмка создаёт движения и активы.
- **Инвентаризации** (`modules/resources/inventory-audits.md`): расхождения объяснены.

### Analytics

- **Дашборд руководителя** (`modules/analytics/executive-dashboard.md`): цифры сходятся с доменными отчётами.
- **Финансовая аналитика** (`modules/analytics/financial-analytics.md`): сходится с финансовыми отчётами.
- **HR-аналитика** (`modules/analytics/hr-analytics.md`): определения метрик описаны.
- **KPI отделов** (`modules/analytics/department-kpis.md`): история значений сохраняется.
- **Эффективность сотрудников** (`modules/analytics/employee-performance.md`): веса настраиваются и видны сотруднику.
- **Операционные отчёты** (`modules/analytics/operational-reports.md`): 100 строк быстрее 10 с (есть тест).
- **Отчёты аудита** (`modules/analytics/audit-reports.md`): экспорт сам попадает в аудит.
