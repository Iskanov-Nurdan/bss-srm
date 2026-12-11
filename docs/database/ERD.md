# ERD

Mermaid-диаграммы по доменам. `[E]` в имени комментария — существующая таблица. Поля — в `DATABASE_SCHEMA.md`.

## Часть A — существующие связи

### common

```mermaid
erDiagram
  User ||--o{ IdempotencyKey : "user"
```

### accounts

```mermaid
erDiagram
  Department ||--o{ UserDepartmentScope : "department"
  Role ||--o{ User : "role"
  User ||--o{ User : "deactivated_by"
  User ||--o{ UserDepartmentScope : "user"
```

### organizations

```mermaid
erDiagram
  Company ||--o{ Branch : "company"
  Organization ||--o{ Company : "organization"
  Organization ||--o{ Department : "organization"
  Organization ||--o{ Holiday : "organization"
  User ||--o{ Department : "head"
```

### employees

```mermaid
erDiagram
  Branch ||--o{ EmployeeProfile : "branch"
  Company ||--o{ EmployeeProfile : "company"
  Department ||--o{ EmployeeProfile : "department"
  User ||--o{ EmployeeProfile : "manager"
  User ||--o{ EmployeeProfile : "user"
```

### tasks

```mermaid
erDiagram
  Department ||--o{ Task : "department"
  Department ||--o{ Task : "source_department"
  Task ||--o{ TaskAttachment : "task"
  Task ||--o{ TaskComment : "task"
  Task ||--o{ TaskHistory : "task"
  Task ||--o{ TaskMember : "task"
  Task ||--o{ TaskReminder : "task"
  User ||--o{ Task : "assignee"
  User ||--o{ Task : "creator"
  User ||--o{ Task : "reviewer"
  User ||--o{ TaskAttachment : "uploaded_by"
  User ||--o{ TaskComment : "author"
  User ||--o{ TaskHistory : "actor"
  User ||--o{ TaskMember : "added_by"
  User ||--o{ TaskMember : "user"
```

### documents

```mermaid
erDiagram
  Department ||--o{ CategoryAccess : "department"
  Department ||--o{ Document : "department"
  Department ||--o{ DocumentCategory : "department"
  Document ||--o{ DocumentAccess : "document"
  Document ||--o{ DocumentTaskLink : "document"
  Document ||--o{ DocumentVersion : "document"
  DocumentCategory ||--o{ CategoryAccess : "category"
  DocumentCategory ||--o{ Document : "category"
  DocumentVersion ||--o{ Document : "current_version"
  Task ||--o{ DocumentTaskLink : "task"
  User ||--o{ CategoryAccess : "user"
  User ||--o{ Document : "archived_by"
  User ||--o{ Document : "owner"
  User ||--o{ DocumentAccess : "user"
  User ||--o{ DocumentTaskLink : "linked_by"
  User ||--o{ DocumentVersion : "uploaded_by"
```

### calendar_events

```mermaid
erDiagram
  CalendarEvent ||--o{ EventParticipant : "event"
  CalendarEvent ||--o{ EventReminder : "event"
  Department ||--o{ CalendarEvent : "department"
  User ||--o{ CalendarEvent : "organizer"
  User ||--o{ EventParticipant : "user"
  User ||--o{ EventReminder : "user"
```

### notifications

```mermaid
erDiagram
  User ||--o{ Notification : "recipient"
```

### audit

```mermaid
erDiagram
  User ||--o{ AuditLog : "actor"
  User ||--o{ AuditLog : "target_user"
```

### timekeeping

```mermaid
erDiagram
  Branch ||--o{ Checkpoint : "branch"
  Branch ||--o{ ScheduleAssignment : "branch"
  Branch ||--o{ Shift : "branch"
  Checkpoint ||--o{ AttendanceMark : "checkpoint"
  Shift ||--o{ AttendanceMark : "shift"
  Shift ||--o{ ShiftSwap : "requester_shift"
  Shift ||--o{ ShiftSwap : "target_shift"
  Shift ||--o{ TimesheetDay : "shift"
  User ||--o{ AbsenceRequest : "user"
  User ||--o{ AttendanceMark : "user"
  User ||--o{ OvertimeRequest : "user"
  User ||--o{ ScheduleAssignment : "user"
  User ||--o{ Shift : "user"
  User ||--o{ ShiftSwap : "manager"
  User ||--o{ ShiftSwap : "requester"
  User ||--o{ ShiftSwap : "target_user"
  User ||--o{ TimesheetDay : "user"
  User ||--o{ TimesheetPeriod : "closed_by"
  User ||--o{ VacationBalance : "user"
  WorkSchedule ||--o{ ScheduleAssignment : "schedule"
  WorkSchedule ||--o{ Shift : "schedule"
```

## Часть B — целевые связи (planned)

### directory — Единый справочник лиц и контрагентов

```mermaid
erDiagram
  Person o|--o{ Person : "merged_into"
  Person ||--o{ ContactPoint : "person"
  Person ||--o{ IdentityDocument : "person"
  Document o|--o{ IdentityDocument : "document"
  Person o|--o{ Counterparty : "person"
```

### accounts — RBAC v2 (расширение существующего app)

```mermaid
erDiagram
  Role ||--o{ RoleAssignment : "role"
  User ||--o{ MfaDevice : "user"
```

### platform — Платформенные службы

```mermaid
erDiagram
  OutboxEvent
  Company o|--o{ NumberSequence : "company"
  Company o|--o{ IntegrationConnection : "company"
  WebhookEvent
```

### workflow — Движок процессов и согласований

```mermaid
erDiagram
  WorkflowDefinition
  WorkflowDefinition ||--o{ WorkflowInstance : "definition"
  WorkflowInstance ||--o{ WorkflowStep : "instance"
  WorkflowStep ||--o{ WorkflowAssignee : "step"
  User ||--o{ Delegation : "delegator"
  User ||--o{ Delegation : "delegate"
```

### projects — Проекты

```mermaid
erDiagram
  Department ||--o{ Project : "department"
  Project ||--o{ ProjectMember : "project"
  Project ||--o{ Milestone : "project"
```

### knowledge — База знаний

```mermaid
erDiagram
  Department o|--o{ Article : "department"
  ArticleVersion o|--o{ Article : "current_version"
  Article ||--o{ ArticleVersion : "article"
```

### comms — Объявления и встречи

```mermaid
erDiagram
  Announcement
  Announcement ||--o{ AnnouncementReceipt : "announcement"
  CalendarEvent ||--o{ Meeting : "event"
  Meeting ||--o{ MeetingDecision : "meeting"
  Task o|--o{ MeetingDecision : "task"
```

### requests — Внутренние заявки

```mermaid
erDiagram
  Department ||--o{ RequestType : "department"
  RequestType ||--o{ ServiceRequest : "type"
```

### facilities — Помещения (общие для Education и Operations)

```mermaid
erDiagram
  Room
  Room ||--o{ RoomBooking : "room"
  Lesson o|--o{ RoomBooking : "lesson"
  CalendarEvent o|--o{ RoomBooking : "event"
  Person ||--o{ Visit : "visitor"
```

### education — Образовательный центр

```mermaid
erDiagram
  Person ||--o{ Student : "person"
  Deal o|--o{ Student : "source_deal"
  Person ||--o{ Guardian : "person"
  Guardian ||--o{ GuardianLink : "guardian"
  Student ||--o{ GuardianLink : "student"
  Document o|--o{ GuardianLink : "consent_document"
  Person ||--o{ Teacher : "person"
  Program
  Program o|--o{ Course : "program"
  Course ||--o{ Group : "course"
  Teacher o|--o{ Group : "teacher"
  Student ||--o{ Enrollment : "student"
  Group ||--o{ Enrollment : "group"
  Contract o|--o{ Enrollment : "contract"
  Enrollment o|--o{ Enrollment : "transferred_to"
  Group ||--o{ LessonSchedule : "group"
  Room o|--o{ LessonSchedule : "room"
  Teacher o|--o{ LessonSchedule : "teacher"
  Group ||--o{ Lesson : "group"
  LessonSchedule o|--o{ Lesson : "schedule"
  Room o|--o{ Lesson : "room"
  Teacher ||--o{ Lesson : "teacher"
  Teacher o|--o{ Lesson : "substitute_for"
  Lesson ||--o{ LessonAttendance : "lesson"
  Enrollment ||--o{ LessonAttendance : "enrollment"
  Group ||--o{ Assessment : "group"
  Assessment ||--o{ Grade : "assessment"
  Enrollment ||--o{ Grade : "enrollment"
  Grade ||--o{ GradeHistory : "grade"
  Group ||--o{ Assignment : "group"
  Lesson o|--o{ Assignment : "lesson"
  Assignment ||--o{ Submission : "assignment"
  Enrollment ||--o{ Submission : "enrollment"
  Document o|--o{ Submission : "file"
  Course o|--o{ LearningMaterial : "course"
  Group o|--o{ LearningMaterial : "group"
  Document o|--o{ LearningMaterial : "document"
  Enrollment ||--o{ Certificate : "enrollment"
  Document o|--o{ Certificate : "document"
  Course ||--o{ TuitionPlan : "course"
  Branch o|--o{ TuitionPlan : "branch"
  Enrollment ||--o{ Discount : "enrollment"
```

### hr — Кадры

```mermaid
erDiagram
  Department ||--o{ Position : "department"
  Company ||--o{ Position : "company"
  Person ||--o{ Employment : "person"
  Position ||--o{ Employment : "position"
  Company ||--o{ Employment : "company"
  Branch o|--o{ Employment : "branch"
  Contract o|--o{ Employment : "contract"
  Position ||--o{ Vacancy : "position"
  Person ||--o{ Candidate : "person"
  Document o|--o{ Candidate : "resume"
  Vacancy ||--o{ Application : "vacancy"
  Candidate ||--o{ Application : "candidate"
  Department o|--o{ ChecklistTemplate : "department"
  ChecklistTemplate ||--o{ ChecklistRun : "template"
  Employment ||--o{ ChecklistRun : "employment"
  ChecklistRun ||--o{ ChecklistItem : "run"
  Task o|--o{ ChecklistItem : "task"
  PerformanceCycle
  PerformanceCycle ||--o{ PerformanceReview : "cycle"
  Employment ||--o{ PerformanceReview : "employment"
  Employment ||--o{ TrainingRecord : "employment"
  Course o|--o{ TrainingRecord : "course"
  Document o|--o{ TrainingRecord : "certificate"
  Employment ||--o{ CompensationRecord : "employment"
```

### finance — Финансы

```mermaid
erDiagram
  Company ||--o{ FinAccount : "company"
  FinCategory o|--o{ FinCategory : "parent"
  Company ||--o{ FinancialPeriod : "company"
  Company ||--o{ Transaction : "company"
  FinAccount ||--o{ Transaction : "account"
  FinCategory ||--o{ Transaction : "category"
  Counterparty o|--o{ Transaction : "counterparty"
  Payment o|--o{ Transaction : "payment"
  Transaction o|--o{ Transaction : "reversal_of"
  Company ||--o{ Invoice : "company"
  Counterparty ||--o{ Invoice : "counterparty"
  Student o|--o{ Invoice : "student"
  Contract o|--o{ Invoice : "contract"
  Invoice ||--o{ InvoiceLine : "invoice"
  FinCategory o|--o{ InvoiceLine : "category"
  Enrollment o|--o{ InvoiceLine : "enrollment"
  Company ||--o{ Payment : "company"
  Counterparty ||--o{ Payment : "payer"
  FinAccount ||--o{ Payment : "account"
  Payment ||--o{ PaymentAllocation : "payment"
  Invoice ||--o{ PaymentAllocation : "invoice"
  Payment ||--o{ Refund : "payment"
  Enrollment o|--o{ Refund : "enrollment"
  Payment o|--o{ Refund : "payout"
  Company ||--o{ PayrollRun : "company"
  PayrollRun ||--o{ Payslip : "run"
  Employment ||--o{ Payslip : "employment"
  Payment o|--o{ Payslip : "paid_payment"
  Employment ||--o{ Penalty : "employment"
  Payslip o|--o{ Penalty : "payslip"
  User ||--o{ Appeal : "author"
  User o|--o{ Appeal : "decided_by"
  Employment ||--o{ Advance : "employment"
  Payment o|--o{ Advance : "payment"
  Payslip o|--o{ Advance : "payslip"
  FinAccount ||--o{ CashSession : "account"
  Company ||--o{ Budget : "company"
  Department o|--o{ Budget : "department"
  Budget ||--o{ BudgetLine : "budget"
  FinCategory ||--o{ BudgetLine : "category"
  FinAccount ||--o{ BankStatement : "account"
  Document o|--o{ BankStatement : "file"
  BankStatement ||--o{ BankStatementLine : "statement"
  Transaction o|--o{ BankStatementLine : "transaction"
  Company ||--o{ TaxEvent : "company"
  Task o|--o{ TaxEvent : "task"
```

### legal — Юридический отдел

```mermaid
erDiagram
  Document ||--o{ ContractTemplate : "body_document"
  Company ||--o{ Contract : "company"
  Counterparty ||--o{ Contract : "counterparty"
  ContractTemplate o|--o{ Contract : "template"
  Contract ||--o{ ContractVersion : "contract"
  Document ||--o{ ContractVersion : "document"
  Contract o|--o{ LegalRequest : "contract"
  ContractVersion ||--o{ LegalReview : "contract_version"
  Company ||--o{ PowerOfAttorney : "company"
  Person ||--o{ PowerOfAttorney : "grantee"
  Document o|--o{ PowerOfAttorney : "document"
  Counterparty ||--o{ Claim : "counterparty"
  Contract o|--o{ Claim : "contract"
  Claim o|--o{ LegalCase : "claim"
  LegalCase ||--o{ CaseEvent : "case"
  Document o|--o{ CaseEvent : "document"
```

### itsm — IT Workspace

```mermaid
erDiagram
  Asset o|--o{ Ticket : "asset"
  Ticket ||--o{ TicketComment : "ticket"
  User ||--o{ Incident : "commander"
  Counterparty o|--o{ SoftwareLicense : "vendor"
  SoftwareLicense ||--o{ LicenseSeat : "license"
  Asset o|--o{ LicenseSeat : "asset"
  User ||--o{ InfraResource : "owner"
  User ||--o{ DomainName : "owner"
  Project o|--o{ Repository : "project"
  Repository o|--o{ Deployment : "repository"
  InfraResource o|--o{ Deployment : "service"
  User ||--o{ AccessGrant : "user"
  InfraResource ||--o{ MonitorCheck : "resource"
```

### crm — Клиенты и продажи

```mermaid
erDiagram
  Person o|--o{ Lead : "person"
  Deal o|--o{ Lead : "converted_deal"
  Counterparty ||--o{ Customer : "counterparty"
  Customer ||--o{ CustomerContact : "customer"
  Person ||--o{ CustomerContact : "person"
  Pipeline
  Pipeline ||--o{ PipelineStage : "pipeline"
  Pipeline ||--o{ Deal : "pipeline"
  PipelineStage ||--o{ Deal : "stage"
  Customer ||--o{ Deal : "customer"
  Course o|--o{ Deal : "course"
  Customer o|--o{ Interaction : "customer"
  Lead o|--o{ Interaction : "lead"
  Deal o|--o{ Interaction : "deal"
  Deal o|--o{ FollowUp : "deal"
  Lead o|--o{ FollowUp : "lead"
  Task ||--o{ FollowUp : "task"
  Deal ||--o{ Proposal : "deal"
  Document o|--o{ Proposal : "document"
```

### operations — Операционные процессы

```mermaid
erDiagram
  Advance o|--o{ BusinessTrip : "advance"
  AbsenceRequest o|--o{ BusinessTrip : "absence"
  User ||--o{ QualityCheck : "inspector"
```

### resources — Склад, имущество, закупки

```mermaid
erDiagram
  User ||--o{ Warehouse : "keeper"
  Item
  Warehouse ||--o{ StockBalance : "warehouse"
  Item ||--o{ StockBalance : "item"
  Item ||--o{ StockMovement : "item"
  Warehouse o|--o{ StockMovement : "from_warehouse"
  Warehouse o|--o{ StockMovement : "to_warehouse"
  PurchaseOrder o|--o{ StockMovement : "purchase_order"
  Item o|--o{ Asset : "item"
  Asset ||--o{ AssetAssignment : "asset"
  Document o|--o{ AssetAssignment : "issue_act"
  Document o|--o{ AssetAssignment : "return_act"
  Document o|--o{ WriteOff : "document"
  Department ||--o{ PurchaseRequest : "department"
  BudgetLine o|--o{ PurchaseRequest : "budget_line"
  PurchaseRequest o|--o{ PurchaseOrder : "request"
  Counterparty ||--o{ PurchaseOrder : "supplier"
  Contract o|--o{ PurchaseOrder : "contract"
  Invoice o|--o{ PurchaseOrder : "invoice"
  PurchaseRequest o|--o{ PurchaseLine : "request"
  PurchaseOrder o|--o{ PurchaseLine : "order"
  Item o|--o{ PurchaseLine : "item"
  Warehouse o|--o{ InventoryAudit : "warehouse"
  InventoryAudit ||--o{ InventoryAuditLine : "audit"
  Item o|--o{ InventoryAuditLine : "item"
  Asset o|--o{ InventoryAuditLine : "asset"
```

### analytics — Аналитика

```mermaid
erDiagram
  KpiDefinition
  KpiDefinition ||--o{ KpiTarget : "kpi"
  Department o|--o{ KpiTarget : "department"
  Branch o|--o{ KpiTarget : "branch"
  KpiDefinition ||--o{ KpiSnapshot : "kpi"
  Department o|--o{ KpiSnapshot : "department"
  Branch o|--o{ KpiSnapshot : "branch"
  User ||--o{ SavedReport : "owner"
```
