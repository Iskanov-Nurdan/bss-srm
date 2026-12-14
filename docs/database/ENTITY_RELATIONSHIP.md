# Концептуальная и логическая модель

Физический уровень — `DATABASE_SCHEMA.md`; полные диаграммы — `ERD.md`.

## Концептуальная модель

```mermaid
erDiagram
  Organization ||--o{ Company : ""
  Company ||--o{ Branch : ""
  Organization ||--o{ Department : ""
  Person ||--o| User : "входит как"
  Person ||--o{ Employment : "работает"
  Department ||--o{ Employment : ""
  Branch ||--o{ Employment : ""
  Person ||--o| Student : "учится"
  Person ||--o| Guardian : "представляет"
  Guardian }o--o{ Student : "GuardianLink"
  Student ||--o{ Enrollment : ""
  Course ||--o{ Group : ""
  Group ||--o{ Enrollment : ""
  Group ||--o{ Lesson : ""
  Lesson ||--o{ LessonAttendance : ""
  Enrollment ||--o{ LessonAttendance : ""
  Enrollment ||--o{ Invoice : "начисления"
  Counterparty ||--o{ Invoice : "плательщик"
  Payment }o--o{ Invoice : "PaymentAllocation"
  Payment ||--o{ Transaction : "проводка"
  Counterparty ||--o{ Contract : ""
  Contract ||--o{ ContractVersion : ""
  ContractVersion }o--|| Document : "файл"
  Project ||--o{ Task : ""
  ServiceRequest ||--o| WorkflowInstance : "согласование"
  User ||--o{ AuditLog : "действует"
```

## Логические правила

| Правило | Как обеспечивается |
|---|---|
| Человек один на все роли | FK на Person, unique для Student/Guardian/Teacher/Candidate |
| Нельзя повторно зачислить в ту же группу | partial unique (student, group) по живым статусам |
| Платёж не проводится дважды | unique (account, external_ref) + Idempotency-Key + статус под блокировкой |
| Оценка одна на точку контроля | unique (assessment, enrollment) |
| Аудитория не занята дважды | exclusion constraint по интервалу |
| Актив у одного держателя | partial unique по незакрытой выдаче |
| Остаток склада не отрицателен | CHECK + движения под блокировкой |
| Договор общий для доменов | одна таблица `legal.Contract`, домены ссылаются |

## Кардинальности ролей Person

Person 1—0..1 User, Student, Guardian, Teacher, Candidate; 1—0..n Employment (история). Customer всегда через Counterparty: так организация-клиент и физлицо-клиент обрабатываются одинаково.

## Где «Employee»

Отдельной таблицы `Employee` нет намеренно: сотрудник = Person с действующей `Employment`; существующий `EmployeeProfile` сохраняется на переходный период.
