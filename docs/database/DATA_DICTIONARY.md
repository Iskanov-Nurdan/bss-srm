# Словарь данных

## Служебные поля (есть у всех целевых таблиц)

| Поле | Значение |
|---|---|
| id | UUID v4, первичный ключ |
| created_at / updated_at | UTC, ставит БД/ORM |
| created_by_id | автор записи |
| is_deleted, deleted_at, deleted_by_id | логическое удаление |
| lock_version | защита от потерянного обновления |

## Общие имена полей

| Поле | Значение |
|---|---|
| code | машинный код, уникальный в пределах справочника |
| number | человекочитаемый номер |
| title | название |
| name | наименование |
| status | состояние жизненного цикла |
| is_active | признак действующей записи |
| kind | вид записи |
| amount | сумма в валюте записи |
| currency | код валюты ISO 4217, по умолчанию KGS |
| person | физическое лицо |
| user | учётная запись |
| owner | ответственный владелец |
| department | отдел |
| company | юрлицо |
| branch | филиал |
| valid_from | начало действия |
| valid_to | конец действия |
| due_at | крайний срок |
| due_on | крайняя дата |
| starts_on | дата начала |
| ends_on | дата окончания |
| starts_at | начало |
| ends_at | окончание |
| description | описание |
| comment | комментарий |
| reason | основание или причина |
| requester | инициатор |
| assignee | исполнитель |
| approved_by | кто утвердил |
| document | файл в модуле documents |
| total | итоговая сумма |
| external_ref | идентификатор во внешней системе (защита от дублей) |
| external_id | идентификатор во внешней системе |
| version | номер версии |
| order | порядок сортировки |
| occurred_at | момент события |
| counterparty | контрагент |
| student | обучающийся |
| group | учебная группа |
| teacher | преподаватель |
| enrollment | зачисление |
| employment | запись трудоустройства |
| invoice | счёт на оплату |
| payment | платёж |
| contract | договор |
| task | связанная задача |
| quantity | количество |
| item | номенклатура |
| warehouse | склад |
| asset | единица имущества |
| score | балл |
| expires_on | дата истечения |
| expires_at | момент истечения |
| month | первое число месяца |
| period | отчётный период |
| lesson | занятие |
| course | учебный курс |

## Перечисления (целевые)

| Таблица.поле | Значения |
|---|---|
| Person.gender | male, female |
| ContactPoint.kind | phone, email, telegram, whatsapp, address |
| IdentityDocument.kind | passport, id_card, birth_certificate, other |
| Counterparty.kind | company, person |
| RoleAssignment.scope_type | organization, company, branch, department, group, own |
| WorkflowInstance.status | running, approved, rejected, cancelled, failed |
| WorkflowStep.mode | any, all |
| WorkflowStep.status | waiting, pending, approved, rejected, skipped, expired |
| WorkflowAssignee.decision | approve, reject, return |
| Project.status | draft, active, paused, done, cancelled |
| Project.kind | internal, development, client |
| ProjectMember.role | manager, member, viewer |
| Article.audience | all_staff, department, roles, portal |
| Article.status | draft, published, archived |
| Announcement.status | draft, published, archived |
| Meeting.status | planned, held, cancelled |
| ServiceRequest.status | draft, submitted, approval, in_progress, done, rejected, cancelled |
| Room.kind | classroom, meeting, lab, office, other |
| RoomBooking.purpose | lesson, meeting, event, other |
| RoomBooking.status | active, cancelled |
| Visit.status | expected, inside, left, cancelled, no_show |
| Student.status | applicant, active, paused, graduated, expelled, archived |
| GuardianLink.relation | mother, father, guardian, other |
| Teacher.kind | staff, contractor |
| Group.status | planned, recruiting, active, finished, cancelled |
| Enrollment.status | pending, active, paused, completed, dropped, transferred |
| Lesson.status | planned, held, cancelled, rescheduled |
| LessonAttendance.status | present, late, absent, excused |
| Assessment.kind | quiz, test, midterm, exam, final, practice |
| Assessment.status | planned, held, grading, published |
| Submission.status | submitted, returned, accepted |
| Certificate.status | issued, revoked |
| TuitionPlan.billing | full, monthly, per_lesson |
| Discount.kind | percent, amount |
| Discount.status | requested, approved, rejected, cancelled |
| Employment.kind | full_time, part_time, contractor, intern |
| Employment.status | onboarding, active, offboarding, terminated |
| Vacancy.status | draft, approval, open, on_hold, closed |
| Application.stage | new, screening, interview, offer, hired, rejected, withdrawn |
| ChecklistTemplate.kind | onboarding, offboarding |
| ChecklistRun.status | active, done, cancelled |
| PerformanceCycle.status | draft, active, calibration, closed |
| PerformanceReview.status | self, manager, calibration, acknowledged |
| TrainingRecord.status | assigned, in_progress, completed, expired |
| CompensationRecord.kind | monthly, hourly, per_shift, per_lesson |
| FinAccount.kind | bank, cash, wallet |
| FinCategory.direction | income, expense |
| FinancialPeriod.status | open, closing, closed |
| Transaction.direction | in, out |
| Transaction.status | draft, posted, reversed |
| Invoice.direction | outgoing, incoming |
| Invoice.status | draft, issued, partially_paid, paid, overdue, void |
| Payment.direction | incoming, outgoing |
| Payment.method | cash, card, bank, qr, other |
| Payment.status | pending, posted, cancelled, reversed |
| Refund.status | requested, approval, approved, paid, rejected |
| PayrollRun.status | draft, approval, approved, paid, cancelled |
| Penalty.source | manual, rule |
| Penalty.status | active, cancelled |
| Appeal.target_type | penalty, timesheet_day, payslip |
| Appeal.status | open, accepted, rejected |
| Advance.status | requested, approved, paid, withheld, rejected, cancelled |
| CashSession.status | open, closed |
| Budget.status | draft, approval, approved, archived |
| BankStatement.status | imported, reconciling, reconciled |
| BankStatementLine.match_status | unmatched, suggested, matched, ignored |
| TaxEvent.recurrence | none, monthly, quarterly, yearly |
| TaxEvent.status | upcoming, done, overdue |
| ContractTemplate.kind | employment, education, service, supply, lease, nda, other |
| Contract.kind | employment, education, service, supply, lease, nda, other |
| Contract.status | draft, review, approval, signing, active, expired, terminated, archived |
| Contract.confidentiality | internal, department, confidential |
| LegalRequest.kind | consultation, review, draft, claim, other |
| LegalRequest.status | new, in_progress, waiting, done, rejected |
| LegalReview.verdict | approved, changes_required, rejected |
| PowerOfAttorney.status | active, revoked, expired |
| Claim.direction | incoming, outgoing |
| Claim.status | draft, sent, received, answered, settled, escalated, closed |
| LegalCase.our_role | plaintiff, defendant, third_party |
| LegalCase.status | preparation, hearing, appeal, won, lost, settled, closed |
| Ticket.category | hardware, software, access, network, other |
| Ticket.priority | low, medium, high, critical |
| Ticket.status | new, triaged, in_progress, waiting_user, resolved, closed, cancelled |
| Incident.severity | sev1, sev2, sev3, sev4 |
| Incident.status | open, mitigated, resolved, postmortem, closed |
| InfraResource.kind | server, vm, database, network, service, storage |
| InfraResource.environment | prod, stage, dev |
| InfraResource.criticality | low, medium, high, critical |
| Deployment.environment | prod, stage, dev |
| Deployment.status | started, succeeded, failed, rolled_back |
| AccessGrant.status | requested, approved, granted, revoked, rejected |
| MonitorCheck.kind | http, tcp, tls, heartbeat |
| MonitorCheck.last_status | up, down, unknown |
| Lead.status | new, contacted, qualified, converted, disqualified |
| Customer.status | prospect, active, inactive |
| Pipeline.kind | education, b2b |
| Interaction.kind | call, message, email, meeting, note |
| Interaction.direction | inbound, outbound, internal |
| Proposal.status | draft, approval, sent, accepted, declined, expired |
| BusinessTrip.status | draft, approval, approved, in_progress, reporting, closed, rejected, cancelled |
| QualityCheck.subject_type | lesson, service, process, facility |
| QualityCheck.status | planned, done, actions, closed |
| Item.kind | consumable, asset |
| StockMovement.kind | receipt, issue, transfer, write_off, adjustment |
| Asset.category | it, furniture, training, vehicle, other |
| Asset.status | in_stock, assigned, repair, written_off, lost |
| WriteOff.status | draft, approval, approved, executed, rejected |
| PurchaseRequest.status | draft, approval, approved, ordering, received, closed, rejected, cancelled |
| PurchaseOrder.status | draft, sent, partially_received, received, cancelled |
| InventoryAudit.status | planned, counting, review, approved, cancelled |
| KpiDefinition.unit | count, percent, money, hours, score |
| KpiDefinition.direction | up, down |

## Сущности

| Сущность | Домен | Состояние | Смысл |
|---|---|---|---|
| IdempotencyKey | common | существует | Ключ идемпотентности запроса |
| Permission | accounts | существует | Функциональное разрешение |
| Role | accounts | существует | Системная роль с рангом |
| User | accounts | существует | Учётная запись; сейчас же и сотрудник |
| UserDepartmentScope | accounts | существует | Дополнительная область видимости по отделам |
| Organization | organizations | существует | Организация (singleton) |
| Holiday | organizations | существует | Праздничный день |
| Department | organizations | существует | Отдел |
| Company | organizations | существует | Юрлицо |
| Branch | organizations | существует | Филиал |
| EmployeeProfile | employees | существует | Кадровые поля пользователя |
| Task | tasks | существует | Задача |
| TaskMember | tasks | существует | Соисполнитель или наблюдатель |
| TaskComment | tasks | существует | Комментарий |
| TaskHistory | tasks | существует | Неизменяемая история задачи |
| TaskAttachment | tasks | существует | Вложение |
| TaskReminder | tasks | существует | Отметка об отправленном напоминании |
| DocumentCategory | documents | существует | Категория документов |
| CategoryAccess | documents | существует | Доступ к категории |
| Document | documents | существует | Документ |
| DocumentVersion | documents | существует | Версия файла |
| DocumentAccess | documents | существует | Персональный доступ |
| DocumentTaskLink | documents | существует | Связь документа с задачей |
| CalendarEvent | calendar_events | существует | Событие календаря |
| EventParticipant | calendar_events | существует | Участник |
| EventReminder | calendar_events | существует | Отправленное напоминание |
| Notification | notifications | существует | Уведомление |
| AuditLog | audit | существует | Неизменяемый журнал действий |
| WorkSchedule | timekeeping | существует | Шаблон графика |
| ScheduleAssignment | timekeeping | существует | Назначение графика |
| Shift | timekeeping | существует | Плановая смена |
| Checkpoint | timekeeping | существует | Точка отметки |
| AttendanceMark | timekeeping | существует | Неизменяемая отметка прихода/ухода |
| TimesheetDay | timekeeping | существует | Строка табеля |
| TimesheetPeriod | timekeeping | существует | Месяц табеля |
| OvertimeRequest | timekeeping | существует | Заявка на сверхурочные |
| ShiftSwap | timekeeping | существует | Обмен сменами |
| AbsenceRequest | timekeeping | существует | Заявка на отсутствие |
| VacationBalance | timekeeping | существует | Положенные дни отпуска |
| Person | directory | planned | Физическое лицо, одно на всю систему |
| ContactPoint | directory | planned | Телефон, email, мессенджер лица |
| IdentityDocument | directory | planned | Удостоверение личности (конфиденциально) |
| Counterparty | directory | planned | Контрагент: организация или лицо (общий для Legal, CRM, Finance, закупок) |
| RoleAssignment | accounts | planned | Назначение роли с областью действия (заменит User.role + UserDepartmentScope) |
| MfaDevice | accounts | planned | Второй фактор (TOTP) |
| OutboxEvent | platform | planned | Доменное событие (transactional outbox) |
| NumberSequence | platform | planned | Нумерация документов по компании и году |
| IntegrationConnection | platform | planned | Настройка внешней интеграции (секреты зашифрованы) |
| WebhookEvent | platform | planned | Входящий webhook (идемпотентность приёма) |
| WorkflowDefinition | workflow | planned | Версия описания процесса |
| WorkflowInstance | workflow | planned | Запущенный процесс по объекту |
| WorkflowStep | workflow | planned | Шаг процесса |
| WorkflowAssignee | workflow | planned | Согласующий шага и его решение |
| Delegation | workflow | planned | Замещение согласующего на период |
| Project | projects | planned | Проект |
| ProjectMember | projects | planned | Участник проекта |
| Milestone | projects | planned | Этап проекта |
| Article | knowledge | planned | Статья базы знаний |
| ArticleVersion | knowledge | planned | Версия статьи |
| Announcement | comms | planned | Объявление |
| AnnouncementReceipt | comms | planned | Прочтение и подтверждение |
| Meeting | comms | planned | Протокол встречи (время и участники берутся из CalendarEvent) |
| MeetingDecision | comms | planned | Решение встречи, порождает задачу |
| RequestType | requests | planned | Тип заявки с формой и маршрутом |
| ServiceRequest | requests | planned | Внутренняя заявка |
| Room | facilities | planned | Помещение |
| RoomBooking | facilities | planned | Бронь помещения |
| Visit | facilities | planned | Посещение гостя |
| Student | education | planned | Обучающийся |
| Guardian | education | planned | Законный представитель |
| GuardianLink | education | planned | Связь представителя и студента |
| Teacher | education | planned | Преподавательский профиль сотрудника или внешнего |
| Program | education | planned | Образовательная программа |
| Course | education | planned | Курс программы |
| Group | education | planned | Учебная группа |
| Enrollment | education | planned | Зачисление студента в группу |
| LessonSchedule | education | planned | Регулярное расписание группы |
| Lesson | education | planned | Конкретное занятие |
| LessonAttendance | education | planned | Посещаемость |
| Assessment | education | planned | Контрольная точка, тест или экзамен |
| Grade | education | planned | Оценка (изменения пишутся в GradeHistory) |
| GradeHistory | education | planned | История изменения оценки |
| Assignment | education | planned | Домашнее задание |
| Submission | education | planned | Сдача задания |
| LearningMaterial | education | planned | Учебный материал |
| Certificate | education | planned | Сертификат |
| TuitionPlan | education | planned | Тариф обучения курса |
| Discount | education | planned | Скидка зачисления |
| Position | hr | planned | Должность и штатная единица |
| Employment | hr | planned | Трудоустройство лица (история приёма, переводов, увольнения) |
| Vacancy | hr | planned | Вакансия |
| Candidate | hr | planned | Кандидат |
| Application | hr | planned | Отклик кандидата на вакансию |
| ChecklistTemplate | hr | planned | Шаблон онбординга или офбординга |
| ChecklistRun | hr | planned | Выполнение чек-листа по сотруднику |
| ChecklistItem | hr | planned | Пункт выполнения |
| PerformanceCycle | hr | planned | Цикл оценки персонала |
| PerformanceReview | hr | planned | Оценка сотрудника в цикле |
| TrainingRecord | hr | planned | Внутреннее обучение сотрудника |
| CompensationRecord | hr | planned | Ставка сотрудника, история (конфиденциально) |
| FinAccount | finance | planned | Расчётный счёт или касса |
| FinCategory | finance | planned | Статья доходов и расходов |
| FinancialPeriod | finance | planned | Финансовый период компании |
| Transaction | finance | planned | Проводка по счёту, после проведения неизменяема |
| Invoice | finance | planned | Счёт на оплату |
| InvoiceLine | finance | planned | Строка счёта |
| Payment | finance | planned | Платёж (идемпотентен по external_ref) |
| PaymentAllocation | finance | planned | Распределение платежа по счетам |
| Refund | finance | planned | Возврат |
| PayrollRun | finance | planned | Расчёт зарплаты за закрытый месяц |
| Payslip | finance | planned | Расчётный лист |
| Penalty | finance | planned | Штраф или удержание |
| Appeal | finance | planned | Апелляция на штраф или день табеля |
| Advance | finance | planned | Аванс сотруднику |
| CashSession | finance | planned | Кассовая смена |
| Budget | finance | planned | Бюджет периода |
| BudgetLine | finance | planned | Строка бюджета |
| BankStatement | finance | planned | Выписка для сверки |
| BankStatementLine | finance | planned | Строка выписки |
| TaxEvent | finance | planned | Событие налогового календаря |
| ContractTemplate | legal | planned | Шаблон договора |
| Contract | legal | planned | Договор (общий для HR, Education, CRM, закупок) |
| ContractVersion | legal | planned | Версия текста договора |
| LegalRequest | legal | planned | Обращение в юридический отдел |
| LegalReview | legal | planned | Юридическая экспертиза |
| PowerOfAttorney | legal | planned | Доверенность |
| Claim | legal | planned | Претензия |
| LegalCase | legal | planned | Судебное дело |
| CaseEvent | legal | planned | Событие дела |
| Ticket | itsm | planned | IT-обращение |
| TicketComment | itsm | planned | Комментарий обращения |
| Incident | itsm | planned | Инцидент |
| SoftwareLicense | itsm | planned | Лицензия ПО |
| LicenseSeat | itsm | planned | Выданное место лицензии |
| InfraResource | itsm | planned | Сервер, сервис, сеть |
| DomainName | itsm | planned | Домен и TLS |
| Repository | itsm | planned | Репозиторий GitHub |
| Deployment | itsm | planned | Факт выката |
| AccessGrant | itsm | planned | Доступ сотрудника к внешней системе |
| MonitorCheck | itsm | planned | Проверка доступности |
| Lead | crm | planned | Лид |
| Customer | crm | planned | Клиент |
| CustomerContact | crm | planned | Контактное лицо клиента |
| Pipeline | crm | planned | Воронка |
| PipelineStage | crm | planned | Этап воронки |
| Deal | crm | planned | Сделка |
| Interaction | crm | planned | Взаимодействие |
| FollowUp | crm | planned | Следующее действие |
| Proposal | crm | planned | Коммерческое предложение |
| BusinessTrip | operations | planned | Командировка |
| QualityCheck | operations | planned | Проверка качества |
| Warehouse | resources | planned | Склад |
| Item | resources | planned | Номенклатура |
| StockBalance | resources | planned | Остаток (обновляется только движениями) |
| StockMovement | resources | planned | Движение |
| Asset | resources | planned | Основное средство или оборудование |
| AssetAssignment | resources | planned | Выдача и возврат |
| WriteOff | resources | planned | Акт списания |
| PurchaseRequest | resources | planned | Заявка на закупку |
| PurchaseOrder | resources | planned | Заказ поставщику |
| PurchaseLine | resources | planned | Строка заявки или заказа |
| InventoryAudit | resources | planned | Инвентаризация |
| InventoryAuditLine | resources | planned | Строка инвентаризации |
| KpiDefinition | analytics | planned | Определение показателя |
| KpiTarget | analytics | planned | Плановое значение |
| KpiSnapshot | analytics | planned | Посчитанное значение |
| SavedReport | analytics | planned | Сохранённый отчёт |
