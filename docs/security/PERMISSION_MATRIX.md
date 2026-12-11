# Матрица разрешений

## Часть A. Фактическая матрица (код, `apps/accounts/catalog.py`)

| Разрешение | super_admin | director | deputy_director | department_head | employee | observer |
|---|---|---|---|---|---|---|
| `org.manage` | ✓ | ✓ |  |  |  |  |
| `users.view` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `users.manage` | ✓ | ✓ |  |  |  |  |
| `roles.manage` | ✓ |  |  |  |  |  |
| `departments.manage` | ✓ | ✓ |  |  |  |  |
| `tasks.create` | ✓ | ✓ | ✓ | ✓ | ✓ |  |
| `tasks.manage` | ✓ | ✓ | ✓ | ✓ |  |  |
| `documents.upload` | ✓ | ✓ | ✓ | ✓ | ✓ |  |
| `documents.manage_categories` | ✓ | ✓ |  |  |  |  |
| `calendar.create_events` | ✓ | ✓ | ✓ | ✓ | ✓ |  |
| `calendar.org_events` | ✓ | ✓ | ✓ |  |  |  |
| `reports.view` |  | ✓ | ✓ | ✓ |  |  |
| `reports.export` |  | ✓ | ✓ | ✓ |  |  |
| `audit.view` | ✓ | ✓ |  |  |  |  |
| `dashboard.org` | ✓ | ✓ | ✓ | ✓ |  | ✓ |
| `companies.manage` | ✓ | ✓ |  |  |  |  |
| `checkpoints.manage` | ✓ | ✓ |  |  |  |  |
| `checkpoints.display` | ✓ | ✓ | ✓ | ✓ |  |  |
| `schedules.manage` | ✓ | ✓ | ✓ | ✓ |  |  |
| `timesheet.view` |  | ✓ | ✓ | ✓ |  | ✓ |
| `timesheet.manage` |  | ✓ | ✓ | ✓ |  |  |
| `overtime.approve` |  | ✓ | ✓ | ✓ |  |  |
| `absences.approve` |  | ✓ | ✓ | ✓ |  |  |

Это матрица по умолчанию; super_admin может менять её через `PUT /api/v1/roles/{code}/permissions/`. Фактические значения конкретной БД могут отличаться.


## Часть B. Целевая матрица (planned)

Действия: V view · C create · U update · D archive · A approve · E export. Строчная буква — область: o организация, c компания, b филиал, d отдел, g группы, s своё.
Пустая ячейка — доступа нет (deny by default). Роли без единого права в домене в его таблицу не выводятся. OWN наследует чтение и экспорт DIR.

Обозначения ролей: SA=super_admin, OWN=owner, DIR=director, DEP=deputy_director, HEAD=department_head, HR=hr_manager, CHAC=chief_accountant, ACC=accountant, LAW=lawyer, ITA=it_admin, DEV=developer, SAL=sales_manager, EDU=education_manager, TCH=teacher, CUR=curator, OPR=operator, EMP=employee, OBS=observer, STU=student, GRD=guardian.

### Core Platform — ядро

| Разрешения (префикс) | SA | OWN | DIR | HEAD | HR | SAL | EDU | OPR |
|---|---|---|---|---|---|---|---|---|
| `platform.identity` | Vo | VEo | VUEo |  | VCUo | VCUb | VCUb | VCUb |
| `platform.access_control` | VCUDo | Vo | VCUDo | Vd |  |  |  |  |

### Management — руководство

| Разрешения (префикс) | SA | OWN | DIR | DEP | HEAD | HR | ITA | DEV | OPR | EMP | OBS | STU | GRD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `management.dashboard` |  | Vo | Vo | Vd | Vd |  |  |  |  | Vs |  |  |  |
| `management.organization_structure` | VCUDo | Vo | VCUDo |  |  |  |  |  |  | Vo |  |  |  |
| `management.tasks` |  |  | VCUDAEo | VCUDAd | VCUDAd |  |  |  |  | VCUs | Vd |  |  |
| `management.projects` |  |  |  | VCUDd | VCUDd |  | VCUd | VUs |  | Vs |  |  |  |
| `management.internal_requests` |  | VEo | VUAEo | VUAd | VCUAd |  |  |  | VUd | VCs |  |  |  |
| `management.approvals` | VCUo | VAo | VCUAEo | VAd | VAd |  |  |  |  | Vs |  |  |  |
| `management.calendar` |  |  | VCUDo |  | VCUDd |  |  |  |  | VCUDs | Vd |  |  |
| `management.documents` |  |  | VCUDEo |  | VCUDd |  |  |  |  | VCUs | Vd |  |  |
| `management.knowledge_base` |  | Vo | VCUDo |  | VCUd | VCUd | VCUDd |  |  | Vo |  |  |  |
| `management.meetings` |  | Vo | VCUDo | VCUd | VCUd |  |  |  | VCUd | Vs |  |  |  |
| `management.announcements` |  | VEo | VCUDEo |  | VCUd | VCUDo |  |  |  | Vs |  | Vs | Vs |

### Education — образование

| Разрешения (префикс) | OWN | DIR | HR | CHAC | ACC | SAL | EDU | TCH | CUR | OPR | STU | GRD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `education.students` |  |  |  |  | Vo |  | VCUDEb | Vg | VUg | VCUb | Vs | Vs |
| `education.guardians` |  |  |  |  |  |  | VCUDb |  | Vg | VCUb |  | VUs |
| `education.teachers` |  |  | VUo |  |  |  | VCUDb | VUs |  |  |  |  |
| `education.courses` |  |  |  | VUAo |  | Vo | VCUDo | Vo |  | Vo |  |  |
| `education.programs` |  |  |  |  |  |  | VCUDo | Vo |  |  |  |  |
| `education.groups` |  |  |  |  |  |  | VCUDEb | Vg | VUg |  | Vs | Vs |
| `education.enrollments` |  |  |  |  | Vo |  | VCUAEb |  | Vg | VCb | Vs | Vs |
| `education.classrooms` |  |  |  |  |  |  | VCUDb | Vb |  | VCUb |  |  |
| `education.schedules` |  |  |  |  |  |  | VCUDb | Vg |  |  | Vs | Vs |
| `education.lessons` |  |  |  |  |  |  | VCUDb | VUg | Vg |  | Vs | Vs |
| `education.attendance` |  |  |  |  |  |  | VCUEb | VCUg | Vg |  | Vs | Vs |
| `education.assessments` |  |  |  |  |  |  | VCUDb | VCUg |  |  | Vs | Vs |
| `education.grades` |  |  |  |  |  |  | VUEb | VCUg | Vg |  | Vs | Vs |
| `education.exams` |  |  |  |  |  |  | VCUDb | VUg |  |  | Vs | Vs |
| `education.assignments` |  |  |  |  |  |  |  | VCUDg | Vg |  | VCUs | Vs |
| `education.learning_materials` |  |  |  |  |  |  | VCUDb | VCUDg |  |  | Vs |  |
| `education.student_payments` |  |  |  | VCUAEo | VCUEo |  | Vb |  |  |  | Vs | Vs |
| `education.discounts` | Vo | VAo |  | VAo |  |  | VCb |  |  | VCb |  |  |
| `education.refunds` | Vo | VAo |  | VAEo | VUo |  | VCAb |  |  | VCb |  | Vs |
| `education.certificates` |  |  |  |  |  |  | VCUAb |  |  |  | Vs | Vs |
| `education.student_portal` |  |  |  |  |  |  |  |  |  |  | Vs |  |
| `education.parent_portal` |  |  |  |  |  |  |  |  |  |  |  | Vs |
| `education.teacher_workspace` |  |  |  |  |  |  |  | Vs |  |  |  |  |
| `education.education_analytics` | VEo | VEo |  |  |  |  | VEb |  |  |  |  |  |

### HR & Staff — персонал

| Разрешения (префикс) | SA | OWN | DIR | DEP | HEAD | HR | CHAC | ACC | ITA | EMP | OBS |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `hr.employees` | VCUDo |  | VCUDEo |  | VUd | VCUDEo |  |  |  | Vs |  |
| `hr.candidates` |  | Vo | Vo |  | Vd | VCUDEo |  |  |  |  |  |
| `hr.recruitment` |  | Vo | VAo |  | VCUAd | VCUDEo |  |  |  |  |  |
| `hr.positions` |  | Vo | VCUDAo |  | Vd | VCUDEo |  |  |  |  |  |
| `hr.departments` | VCUDo |  | VCUDo |  |  |  |  |  |  | Vo |  |
| `hr.onboarding` |  |  |  |  | VUd | VCUDo |  |  | VUo | Vs |  |
| `hr.offboarding` |  | Vo | VAo |  |  | VCUo | VUo |  | VUo |  |  |
| `hr.work_schedules` |  |  | VCUDo | VCUDd | VCUDd |  |  |  |  | Vs |  |
| `hr.shifts` |  |  | VCUDAo |  | VCUDAd |  |  |  |  | Vs |  |
| `hr.timesheets` |  |  | VUAEo |  | VUEd |  | VAEo | VEo |  | Vs | Vd |
| `hr.leave_requests` |  |  | VCAEo | VCAd | VCAd |  |  |  |  | VCs |  |
| `hr.overtime` |  |  | VAEo |  | VAd |  |  |  |  | VCs |  |
| `hr.payroll_data` |  | Vo | VAo |  |  | VCUo | VCUEo |  |  | Vs |  |
| `hr.employee_performance` |  | VEo | VAEo |  | VUAd | VCUEo |  |  |  | Vs |  |
| `hr.employee_documents` |  | Vo | Vo |  |  | VCUDo |  |  |  | Vs |  |
| `hr.internal_training` |  |  |  |  | VCUd | VCUDEo |  |  |  | Vs |  |

### Finance — финансы

| Разрешения (префикс) | OWN | DIR | HEAD | CHAC | ACC | EDU | OPR | EMP | STU | GRD |
|---|---|---|---|---|---|---|---|---|---|---|
| `finance.financial_dashboard` | VEo | VEo |  | VEo | Vc |  |  |  |  |  |
| `finance.income` | VEo | VEo |  | VCUAEo | VCUEc |  |  |  |  |  |
| `finance.expenses` | VEo | VAEo | VCAd | VCUAEo | VCUEc |  |  | VCs |  |  |
| `finance.transactions` | VEo | VEo |  | VCUAEo | VCUc |  |  |  |  |  |
| `finance.accounts` | Vo | Vo |  | VCUDo | Vc |  |  |  |  |  |
| `finance.invoices` |  |  |  | VCUDAEo | VCUEc |  | VCb |  | Vs | Vs |
| `finance.payments` |  |  |  | VCUAEo | VCUc |  | VCb |  | Vs | Vs |
| `finance.payroll` | Vo | VAo |  | VCUAEo | VCUc |  |  | Vs |  |  |
| `finance.advances` | Vo | VAo |  | VAo | VUc |  |  | VCs |  |  |
| `finance.cash_management` |  |  |  | VAEo | VEc |  | VCUb |  |  |  |
| `finance.budgeting` | VEo | VAEo | VCUd | VCUEo |  |  |  |  |  |  |
| `finance.accounts_receivable` | VEo | VEo |  | VEo | VEc | Vb |  |  |  |  |
| `finance.reconciliation` |  |  |  | VCUAo | VCUc |  |  |  |  |  |
| `finance.tax_calendar` | Vo | Vo |  | VCUDo | VCUc |  |  |  |  |  |
| `finance.financial_reports` | VEo | VEo |  | VEo | VEc |  |  |  |  |  |
| `finance.period_closing` | Vo | VAo |  | VUAo | Vc |  |  |  |  |  |

### Legal — юридический отдел

| Разрешения (префикс) | OWN | DIR | HEAD | HR | CHAC | ACC | LAW | SAL | EDU | OPR | EMP |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `legal.contracts` | VEo | VAEo |  | VCUo | Vo |  | VCUDEo | VCs | VCb |  |  |
| `legal.contract_templates` |  |  |  | Vo |  |  | VCUDo | Vo | Vo |  |  |
| `legal.legal_requests` | Vo | Vo | Vd |  |  |  | VUEo |  |  |  | VCs |
| `legal.legal_reviews` | Vo | Vo |  |  |  |  | VCUAo | Vs |  |  |  |
| `legal.counterparties` |  |  |  |  | VCUDo | VCUo | VCUDo | VCUo |  | Vo |  |
| `legal.powers_of_attorney` | Vo | VAo |  |  |  |  | VCUDEo |  |  |  | Vs |
| `legal.claims` | Vo | VAo |  |  | Vo |  | VCUEo |  |  |  |  |
| `legal.legal_cases` | Vo | Vo |  |  |  |  | VCUDo |  |  |  |  |
| `legal.document_versions` |  |  |  |  |  |  | VCo |  |  |  | Vs |
| `legal.expiration_monitoring` | Vo | Vo |  |  |  |  | VEo |  |  |  |  |
| `legal.legal_archive` | Vo | Vo |  |  |  |  | VEo |  |  |  |  |

### IT Workspace

| Разрешения (префикс) | OWN | DIR | HEAD | HR | CHAC | ITA | DEV | EMP |
|---|---|---|---|---|---|---|---|---|
| `itsm.helpdesk` |  |  |  |  |  | VUo | Vd | VCs |
| `itsm.tickets` |  |  | Vd |  |  | VCUDEo | VUs | VCs |
| `itsm.incidents` | Vo | Vo |  |  |  | VCUo | VUo |  |
| `itsm.it_assets` |  |  |  |  | VEo | VCUDEo |  | Vs |
| `itsm.software_licenses` |  |  |  |  | Vo | VCUDEo |  | Vs |
| `itsm.infrastructure` | Vo | Vo |  |  |  | VCUDo | Vo |  |
| `itsm.servers` |  |  |  |  |  | VCUDo | Vo |  |
| `itsm.domains` | Vo | Vo |  |  |  | VCUDo |  |  |
| `itsm.development_projects` |  |  | VCUd |  |  | VCUo | VUs |  |
| `itsm.github_integration` |  |  |  |  |  | VCUDo | Vo |  |
| `itsm.deployment_tracking` | Vo | Vo |  |  |  | VCo | Vo |  |
| `itsm.access_management` |  |  | VAd | Vo |  | VUEo |  | VCs |
| `itsm.technical_documentation` |  |  |  |  |  | VCUDo | VCUd |  |
| `itsm.monitoring` |  |  |  |  |  | VCUDo | Vo |  |

### CRM & Sales

| Разрешения (префикс) | OWN | DIR | ACC | LAW | SAL | EDU | OPR |
|---|---|---|---|---|---|---|---|
| `crm.leads` | VEo | VEo |  |  | VCUDEb | Vb | VCUb |
| `crm.contacts` |  |  |  |  | VCUDo |  | VCUb |
| `crm.customers` | VEo | VEo | Vo | Vo | VCUEb |  |  |
| `crm.deals` | VEo | VEo |  |  | VCUEb |  | Vb |
| `crm.sales_pipeline` | Vo | VCUDo |  |  | VUb |  |  |
| `crm.interactions` | Vo | Vo |  |  | VCb |  | VCb |
| `crm.calls` | Vo | Vo |  |  | VCb |  | VCb |
| `crm.messages` |  |  |  |  | VCb |  | VCb |
| `crm.follow_ups` |  |  |  |  | VCUb |  | VCUb |
| `crm.commercial_proposals` | Vo | VAo |  |  | VCUb |  |  |
| `crm.contracts` |  |  |  | VUo | VCs |  |  |
| `crm.sales_analytics` | VEo | VEo |  |  | Vb |  |  |

### Operations

| Разрешения (префикс) | OWN | DIR | HEAD | HR | ACC | EDU | TCH | CUR | OPR | EMP |
|---|---|---|---|---|---|---|---|---|---|---|
| `operations.business_trips` | VEo | VAEo | VAd |  | VUo |  |  |  |  | VCUs |
| `operations.quality_control` | VEo | VCUEo |  |  |  | VCUb | Vs | VCg |  |  |
| `operations.room_booking` |  |  |  |  |  | VCUb | VCs |  | VCUDb | VCUs |
| `operations.visitor_management` | VEo | VEo |  |  |  |  |  |  | VCUEb | VCs |
| `operations.internal_events` |  |  |  | VCUDo |  |  |  |  | VCUb | Vo |

### Resources — имущество и закупки

| Разрешения (префикс) | OWN | DIR | HEAD | CHAC | ITA | OPR | EMP |
|---|---|---|---|---|---|---|---|
| `resources.warehouse` | VEo | VEo |  | VEo |  | VCUb |  |
| `resources.inventory` | VEo | VEo |  |  |  | Vb | Vo |
| `resources.equipment` |  |  |  | VEo | VCUEo | VCUDEb | Vs |
| `resources.asset_assignment` |  |  | Vd |  | VCo | VCb | Vs |
| `resources.asset_returns` |  |  |  |  | VUo | VUb | Vs |
| `resources.stock_movements` |  |  |  | VEo |  | VCb |  |
| `resources.write_offs` | Vo | VAo |  | VAo |  | VCb |  |
| `resources.procurement` | VEo | VAEo | VCAd | VAo |  | VCUb | VCs |
| `resources.inventory_audits` | Vo | VAo |  | VAo |  | VCUb |  |

### Analytics

| Разрешения (префикс) | SA | OWN | DIR | DEP | HEAD | HR | CHAC | EMP |
|---|---|---|---|---|---|---|---|---|
| `analytics.executive_dashboard` |  | VEo | VCUEo | Vd |  |  |  |  |
| `analytics.financial_analytics` |  | VEo | VEo |  |  |  | VEo |  |
| `analytics.hr_analytics` |  | VEo | VEo |  | Vd | VEo |  |  |
| `analytics.department_kpis` |  | VEo | VCUEo | VUd | Vd |  |  |  |
| `analytics.employee_performance` |  |  | VEo |  | Vd |  |  | Vs |
| `analytics.operational_reports` |  |  | VEo | VEd | VEd |  |  |  |
| `analytics.audit_reports` | Vo | VEo | VEo |  |  |  |  |  |
