# Схема БД (физическая модель)

Часть A сгенерирована интроспекцией Django из рабочего дерева ветки `feat/absences` (2026-12-11) и описывает **то, что есть**.
Часть B — **целевая, не создана**. Имена и типы части B — проектное предложение (`ASSUMPTION`), уточняются в задаче реализации.

Общее для всех: PK UUID, время в UTC, FK по умолчанию `ON DELETE PROTECT`, перечисления закрепляются CHECK.

## A. Существующие таблицы

### `common_idempotencykey` — common.IdempotencyKey

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| user_id | uuid/FK |  | FK → `accounts_user` CASCADE; индекс |
| key | varchar(64) |  |  |
| endpoint | varchar(200) |  |  |
| request_hash | varchar(64) |  |  |
| response_status | smallint | да |  |
| response_body | jsonb | да |  |
| created_at | timestamptz |  | индекс |

Ограничения: `UniqueConstraint uniq_idempotency_user_endpoint_key (user, endpoint, key)`

### `accounts_permission` — accounts.Permission

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| codename | varchar(64) |  | UNIQUE |
| name | varchar(150) |  |  |
| description | varchar(255) |  |  |

### `accounts_role` — accounts.Role

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| code | varchar(32) |  | UNIQUE |
| name | varchar(100) |  |  |
| description | varchar(255) |  |  |
| rank | smallint |  |  |

### `accounts_user` — accounts.User

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| password | varchar(128) |  |  |
| last_login | timestamptz | да |  |
| is_superuser | boolean |  |  |
| id | uuid |  | PK |
| email | varchar(254) |  | UNIQUE |
| first_name | varchar(100) |  |  |
| last_name | varchar(100) |  |  |
| middle_name | varchar(100) |  |  |
| role_id | uuid/FK |  | FK → `accounts_role` PROTECT; индекс |
| is_active | boolean |  |  |
| is_staff | boolean |  |  |
| email_notifications | boolean |  |  |
| must_change_password | boolean |  |  |
| deactivated_at | timestamptz | да |  |
| deactivated_by_id | uuid/FK | да | FK → `accounts_user` SET_NULL; индекс |
| date_joined | timestamptz |  |  |

Ограничения: `UniqueConstraint uniq_user_email_lower`

### `accounts_userdepartmentscope` — accounts.UserDepartmentScope

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| user_id | uuid/FK |  | FK → `accounts_user` CASCADE; индекс |
| department_id | uuid/FK |  | FK → `organizations_department` PROTECT; индекс |
| granted_by_id | uuid/FK | да | FK → `accounts_user` SET_NULL; индекс |
| created_at | timestamptz |  |  |

Ограничения: `UniqueConstraint uniq_user_department_scope (user, department)`

### `organizations_organization` — organizations.Organization

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| created_at | timestamptz |  | индекс |
| updated_at | timestamptz |  |  |
| singleton | boolean |  | UNIQUE |
| name | varchar(255) |  |  |
| timezone | varchar(64) |  |  |
| working_days | array |  |  |
| workday_start | time |  |  |
| workday_end | time |  |  |

Ограничения: `CheckConstraint organization_singleton`

### `organizations_holiday` — organizations.Holiday

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| organization_id | uuid/FK |  | FK → `organizations_organization` CASCADE; индекс |
| date | date |  |  |
| name | varchar(150) |  |  |

Ограничения: `UniqueConstraint uniq_holiday_org_date (organization, date)`

### `organizations_department` — organizations.Department

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| created_at | timestamptz |  | индекс |
| updated_at | timestamptz |  |  |
| organization_id | uuid/FK |  | FK → `organizations_organization` PROTECT; индекс |
| name | varchar(150) |  |  |
| code | varchar(50) |  | UNIQUE; индекс |
| head_id | uuid/FK | да | FK → `accounts_user` SET_NULL; индекс |
| is_active | boolean |  |  |

### `organizations_company` — organizations.Company

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| created_at | timestamptz |  | индекс |
| updated_at | timestamptz |  |  |
| organization_id | uuid/FK |  | FK → `organizations_organization` PROTECT; индекс |
| name | varchar(255) |  |  |
| legal_name | varchar(255) |  |  |
| inn | varchar(14) |  |  |
| is_active | boolean |  |  |

Ограничения: `UniqueConstraint uniq_company_inn_not_blank (inn)`

### `organizations_branch` — organizations.Branch

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| created_at | timestamptz |  | индекс |
| updated_at | timestamptz |  |  |
| company_id | uuid/FK |  | FK → `organizations_company` PROTECT; индекс |
| name | varchar(150) |  |  |
| address | varchar(255) |  |  |
| timezone | varchar(64) | да |  |
| is_active | boolean |  |  |

### `employees_employeeprofile` — employees.EmployeeProfile

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| user_id | uuid/FK |  | PK; FK → `accounts_user` CASCADE; индекс |
| department_id | uuid/FK | да | FK → `organizations_department` PROTECT; индекс |
| company_id | uuid/FK | да | FK → `organizations_company` PROTECT; индекс |
| branch_id | uuid/FK | да | FK → `organizations_branch` PROTECT; индекс |
| position | varchar(150) |  |  |
| manager_id | uuid/FK | да | FK → `accounts_user` SET_NULL; индекс |
| phone | varchar(32) |  |  |
| hire_date | date | да |  |
| avatar_key | varchar(255) | да |  |
| avatar_updated_at | timestamptz | да |  |

### `tasks_task` — tasks.Task (soft delete)

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| created_at | timestamptz |  | индекс |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  |  |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid/FK | да | FK → `accounts_user` PROTECT; индекс |
| number | bigint |  | UNIQUE |
| title | varchar(255) |  |  |
| description | text |  |  |
| department_id | uuid/FK |  | FK → `organizations_department` PROTECT; индекс |
| source_department_id | uuid/FK | да | FK → `organizations_department` PROTECT; индекс |
| is_request | boolean |  |  |
| creator_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |
| assignee_id | uuid/FK | да | FK → `accounts_user` PROTECT; индекс |
| reviewer_id | uuid/FK | да | FK → `accounts_user` PROTECT; индекс |
| requires_review | boolean |  |  |
| priority | varchar(10) |  | значения: low, medium, high, critical |
| status | varchar(20) |  | значения: new, assigned, in_progress, on_review, done, paused, rejected, cancelled |
| status_before_pause | varchar(20) | да | значения: new, assigned, in_progress, on_review, done, paused, rejected, cancelled |
| deadline | timestamptz | да |  |
| remind_at | timestamptz | да |  |
| complexity | smallint | да |  |
| quality_score | smallint | да |  |
| first_assigned_at | timestamptz | да |  |
| started_at | timestamptz | да |  |
| submitted_at | timestamptz | да |  |
| completed_at | timestamptz | да |  |
| first_overdue_at | timestamptz | да |  |

Ограничения: `CheckConstraint task_complexity_1_5`; `CheckConstraint task_quality_1_5`; `CheckConstraint task_assignee_deadline_required`

Индексы: `tasks_task_departm_648ffa_idx (department)`; `tasks_task_assigne_a1ddb3_idx (assignee)`; `tasks_task_status_4a0a95_idx (status)`; `tasks_task_deadlin_736196_idx (deadline)`; `task_dept_status_idx (department, status)`; `task_assignee_status_idx (assignee, status)`; `task_remind_at_partial_idx (remind_at)`

### `tasks_taskmember` — tasks.TaskMember

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| task_id | uuid/FK |  | FK → `tasks_task` CASCADE; индекс |
| user_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |
| role | varchar(20) |  | значения: co_assignee, watcher |
| added_by_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |
| created_at | timestamptz |  |  |

Ограничения: `UniqueConstraint uniq_task_member (task, user, role)`

Индексы: `tasks_taskm_user_id_96808c_idx (user, role)`

### `tasks_taskcomment` — tasks.TaskComment (soft delete)

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| created_at | timestamptz |  | индекс |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  |  |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid/FK | да | FK → `accounts_user` PROTECT; индекс |
| task_id | uuid/FK |  | FK → `tasks_task` CASCADE; индекс |
| author_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |
| body | text |  |  |
| edited_at | timestamptz | да |  |

Индексы: `tasks_taskc_task_id_3f97e8_idx (task, created_at)`

### `tasks_taskhistory` — tasks.TaskHistory (неизменяемая)

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| task_id | uuid/FK |  | FK → `tasks_task` CASCADE; индекс |
| actor_id | uuid/FK | да | FK → `accounts_user` PROTECT; индекс |
| event | varchar(30) |  | значения: created, updated, assigned, status_changed, deadline_changed, member_added, member_removed, attachment_added, attachment_removed, document_linked, document_unlinked, comment_deleted, overdue |
| field | varchar(50) | да |  |
| old_value | jsonb | да |  |
| new_value | jsonb | да |  |
| reason | text |  |  |
| new_status | varchar(20) | да |  |
| context | jsonb | да |  |
| occurred_at | timestamptz |  | индекс |
| created_at | timestamptz |  | индекс |

Индексы: `th_task_created_idx (task, created_at)`; `th_event_occurred_idx (event, occurred_at)`; `th_actor_created_idx (actor, created_at)`; `th_done_partial_idx (occurred_at)`

### `tasks_taskattachment` — tasks.TaskAttachment (soft delete)

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| created_at | timestamptz |  | индекс |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  |  |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid/FK | да | FK → `accounts_user` PROTECT; индекс |
| task_id | uuid/FK |  | FK → `tasks_task` CASCADE; индекс |
| uploaded_by_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |
| storage_key | varchar(255) |  |  |
| original_filename | varchar(255) |  |  |
| mime_type | varchar(127) |  |  |
| size | bigint |  |  |
| sha256 | varchar(64) |  |  |

### `tasks_taskreminder` — tasks.TaskReminder

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| task_id | uuid/FK |  | FK → `tasks_task` CASCADE; индекс |
| kind | varchar(20) |  | значения: deadline_soon, overdue |
| deadline_snapshot | timestamptz |  |  |
| sent_at | timestamptz |  |  |

Ограничения: `UniqueConstraint uniq_task_reminder (task, kind, deadline_snapshot)`

### `documents_documentcategory` — documents.DocumentCategory

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| created_at | timestamptz |  | индекс |
| updated_at | timestamptz |  |  |
| department_id | uuid/FK | да | FK → `organizations_department` PROTECT; индекс |
| name | varchar(150) |  |  |
| code | varchar(64) |  | UNIQUE; индекс |
| default_confidentiality | varchar(20) |  | значения: internal, department, confidential |
| is_active | boolean |  |  |
| sort_order | integer |  |  |

### `documents_categoryaccess` — documents.CategoryAccess

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| category_id | uuid/FK |  | FK → `documents_documentcategory` CASCADE; индекс |
| user_id | uuid/FK | да | FK → `accounts_user` CASCADE; индекс |
| department_id | uuid/FK | да | FK → `organizations_department` CASCADE; индекс |
| level | varchar(10) |  | значения: view, download, edit, manage |
| granted_by_id | uuid/FK | да | FK → `accounts_user` SET_NULL; индекс |
| created_at | timestamptz |  |  |

Ограничения: `CheckConstraint category_access_user_xor_department`; `UniqueConstraint uniq_category_access_user (category, user)`; `UniqueConstraint uniq_category_access_department (category, department)`

### `documents_document` — documents.Document (soft delete)

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| created_at | timestamptz |  | индекс |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  |  |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid/FK | да | FK → `accounts_user` PROTECT; индекс |
| title | varchar(255) |  | индекс |
| description | text |  |  |
| department_id | uuid/FK |  | FK → `organizations_department` PROTECT; индекс |
| category_id | uuid/FK |  | FK → `documents_documentcategory` PROTECT; индекс |
| tags | array |  |  |
| confidentiality | varchar(20) |  | значения: internal, department, confidential |
| owner_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |
| current_version_id | uuid/FK | да | FK → `documents_documentversion` PROTECT; индекс |
| is_archived | boolean |  |  |
| archived_at | timestamptz | да |  |
| archived_by_id | uuid/FK | да | FK → `accounts_user` PROTECT; индекс |

Индексы: `document_tags_gin (tags)`; `document_deleted_archived_idx (is_deleted, is_archived)`; `documents_d_departm_42fae4_idx (department)`; `documents_d_categor_fec314_idx (category)`

### `documents_documentversion` — documents.DocumentVersion

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| document_id | uuid/FK |  | FK → `documents_document` PROTECT; индекс |
| version | integer |  |  |
| storage_key | varchar(255) |  |  |
| original_filename | varchar(255) |  |  |
| mime_type | varchar(127) |  |  |
| size | bigint |  |  |
| sha256 | varchar(64) |  |  |
| comment | varchar(500) |  |  |
| uploaded_by_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |
| created_at | timestamptz |  |  |

Ограничения: `UniqueConstraint uniq_document_version (document, version)`

### `documents_documentaccess` — documents.DocumentAccess

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| document_id | uuid/FK |  | FK → `documents_document` CASCADE; индекс |
| user_id | uuid/FK |  | FK → `accounts_user` CASCADE; индекс |
| level | varchar(10) |  | значения: view, download, edit, manage |
| granted_by_id | uuid/FK | да | FK → `accounts_user` SET_NULL; индекс |
| created_at | timestamptz |  |  |

Ограничения: `UniqueConstraint uniq_document_access (document, user)`

### `documents_documenttasklink` — documents.DocumentTaskLink

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| document_id | uuid/FK |  | FK → `documents_document` CASCADE; индекс |
| task_id | uuid/FK |  | FK → `tasks_task` CASCADE; индекс |
| linked_by_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |
| created_at | timestamptz |  |  |

Ограничения: `UniqueConstraint uniq_document_task_link (document, task)`

### `calendar_events_calendarevent` — calendar_events.CalendarEvent (soft delete)

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| created_at | timestamptz |  | индекс |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  |  |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid/FK | да | FK → `accounts_user` PROTECT; индекс |
| title | varchar(255) |  |  |
| description | text |  |  |
| event_type | varchar(10) |  | значения: meeting, event, other |
| start_at | timestamptz |  | индекс |
| end_at | timestamptz |  | индекс |
| all_day | boolean |  |  |
| location | varchar(255) |  |  |
| organizer_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |
| department_id | uuid/FK | да | FK → `organizations_department` PROTECT; индекс |
| visibility | varchar(15) |  | значения: participants, department, organization |
| remind_minutes_before | integer | да |  |

Ограничения: `CheckConstraint event_end_after_start`

Индексы: `calendar_ev_departm_ae30bf_idx (department)`; `calendar_ev_organiz_aa2beb_idx (organizer)`

### `calendar_events_eventparticipant` — calendar_events.EventParticipant

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| event_id | uuid/FK |  | FK → `calendar_events_calendarevent` CASCADE; индекс |
| user_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |

Ограничения: `UniqueConstraint uniq_event_participant (event, user)`

### `calendar_events_eventreminder` — calendar_events.EventReminder

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| event_id | uuid/FK |  | FK → `calendar_events_calendarevent` CASCADE; индекс |
| user_id | uuid/FK |  | FK → `accounts_user` CASCADE; индекс |
| start_at_snapshot | timestamptz |  |  |
| created_at | timestamptz |  |  |

Ограничения: `UniqueConstraint uniq_event_reminder (event, user, start_at_snapshot)`

### `notifications_notification` — notifications.Notification

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| recipient_id | uuid/FK |  | FK → `accounts_user` CASCADE; индекс |
| type | varchar(40) |  | 24 значений |
| title | varchar(255) |  |  |
| body | text |  |  |
| payload | jsonb |  |  |
| is_read | boolean |  |  |
| read_at | timestamptz | да |  |
| dedup_key | varchar(200) | да |  |
| created_at | timestamptz |  | индекс |

Ограничения: `UniqueConstraint uniq_notification_dedup (recipient, dedup_key)`

Индексы: `notif_recipient_read_idx (recipient, is_read, created_at)`

### `audit_auditlog` — audit.AuditLog (неизменяемая)

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| actor_id | uuid/FK | да | FK → `accounts_user` PROTECT; индекс |
| actor_email | varchar(254) |  |  |
| action | varchar(64) |  | индекс |
| object_type | varchar(64) |  |  |
| object_id | varchar(64) | да |  |
| object_repr | varchar(255) |  |  |
| changes | jsonb |  |  |
| target_user_id | uuid/FK | да | FK → `accounts_user` PROTECT; индекс |
| is_confidential | boolean |  |  |
| ip | inet | да |  |
| user_agent | varchar(255) |  |  |
| created_at | timestamptz |  | индекс |

Индексы: `audit_actor_created_idx (actor, created_at)`; `audit_object_idx (object_type, object_id)`; `audit_action_created_idx (action, created_at)`; `audit_target_created_idx (target_user, created_at)`

### `timekeeping_workschedule` — timekeeping.WorkSchedule

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| created_at | timestamptz |  | индекс |
| updated_at | timestamptz |  |  |
| name | varchar(150) |  |  |
| kind | varchar(10) |  | значения: weekly, cycle |
| weekdays | array |  |  |
| cycle_pattern | array |  |  |
| start_time | time |  |  |
| end_time | time |  |  |
| break_minutes | smallint |  |  |
| grace_minutes | smallint |  |  |
| is_active | boolean |  |  |

Ограничения: `CheckConstraint schedule_kind_valid`; `CheckConstraint schedule_break_le_240`; `CheckConstraint schedule_grace_le_60`

### `timekeeping_scheduleassignment` — timekeeping.ScheduleAssignment

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| created_at | timestamptz |  | индекс |
| updated_at | timestamptz |  |  |
| user_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |
| schedule_id | uuid/FK |  | FK → `timekeeping_workschedule` PROTECT; индекс |
| branch_id | uuid/FK | да | FK → `organizations_branch` PROTECT; индекс |
| valid_from | date |  |  |
| valid_to | date | да |  |
| cycle_anchor | date |  |  |
| created_by_id | uuid/FK | да | FK → `accounts_user` SET_NULL; индекс |

Ограничения: `CheckConstraint sched_assign_period_valid`

Индексы: `sched_assign_user_from_idx (user, valid_from)`

### `timekeeping_shift` — timekeeping.Shift

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| created_at | timestamptz |  | индекс |
| updated_at | timestamptz |  |  |
| user_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |
| branch_id | uuid/FK | да | FK → `organizations_branch` PROTECT; индекс |
| date | date |  |  |
| start_at | timestamptz |  |  |
| end_at | timestamptz |  |  |
| break_minutes | smallint |  |  |
| grace_minutes | smallint |  |  |
| status | varchar(10) |  | значения: planned, cancelled |
| source | varchar(10) |  | значения: schedule, manual, swap |
| schedule_id | uuid/FK | да | FK → `timekeeping_workschedule` SET_NULL; индекс |
| note | varchar(255) |  |  |
| created_by_id | uuid/FK | да | FK → `accounts_user` SET_NULL; индекс |

Ограничения: `UniqueConstraint uniq_planned_shift_per_day (user, date)`; `CheckConstraint shift_end_after_start`; `CheckConstraint shift_status_valid`; `CheckConstraint shift_source_valid`

Индексы: `shift_date_status_idx (date, status)`; `shift_user_date_idx (user, date)`

### `timekeeping_checkpoint` — timekeeping.Checkpoint

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| created_at | timestamptz |  | индекс |
| updated_at | timestamptz |  |  |
| branch_id | uuid/FK |  | FK → `organizations_branch` PROTECT; индекс |
| name | varchar(150) |  |  |
| qr_secret | varchar(64) |  |  |
| latitude | numeric | да |  |
| longitude | numeric | да |  |
| radius_m | smallint |  |  |
| is_active | boolean |  |  |

### `timekeeping_attendancemark` — timekeeping.AttendanceMark (неизменяемая)

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| user_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |
| kind | varchar(3) |  | значения: in, out |
| at | timestamptz |  |  |
| method | varchar(10) |  | значения: qr, telegram, manual |
| checkpoint_id | uuid/FK | да | FK → `timekeeping_checkpoint` PROTECT; индекс |
| latitude | numeric | да |  |
| longitude | numeric | да |  |
| shift_id | uuid/FK | да | FK → `timekeeping_shift` SET_NULL; индекс |
| created_by_id | uuid/FK | да | FK → `accounts_user` PROTECT; индекс |
| note | varchar(255) |  |  |
| created_at | timestamptz |  |  |

Ограничения: `CheckConstraint mark_kind_valid`; `CheckConstraint mark_method_valid`

Индексы: `mark_user_at_idx (user, at)`

### `timekeeping_timesheetday` — timekeeping.TimesheetDay

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| user_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |
| date | date |  |  |
| shift_id | uuid/FK | да | FK → `timekeeping_shift` SET_NULL; индекс |
| status | varchar(12) |  | значения: scheduled, present, late, absent, day_off, holiday, incomplete, sick, vacation, excused, unpaid, trip |
| planned_minutes | integer |  |  |
| worked_minutes | integer |  |  |
| late_minutes | integer |  |  |
| early_leave_minutes | integer |  |  |
| overtime_minutes | integer |  |  |
| actual_overtime_minutes | integer |  |  |
| first_in | timestamptz | да |  |
| last_out | timestamptz | да |  |
| is_adjusted | boolean |  |  |
| adjusted_by_id | uuid/FK | да | FK → `accounts_user` PROTECT; индекс |
| adjusted_at | timestamptz | да |  |
| adjust_reason | varchar(255) |  |  |
| updated_at | timestamptz |  |  |

Ограничения: `UniqueConstraint uniq_timesheet_user_date (user, date)`; `CheckConstraint timesheet_status_valid`

Индексы: `timesheet_date_idx (date)`

### `timekeeping_timesheetperiod` — timekeeping.TimesheetPeriod

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| month | date |  | UNIQUE |
| status | varchar(6) |  | значения: open, closed |
| closed_by_id | uuid/FK | да | FK → `accounts_user` PROTECT; индекс |
| closed_at | timestamptz | да |  |

Ограничения: `CheckConstraint period_month_first_day`; `CheckConstraint period_status_valid`

### `timekeeping_overtimerequest` — timekeeping.OvertimeRequest

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| created_at | timestamptz |  | индекс |
| updated_at | timestamptz |  |  |
| user_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |
| date | date |  |  |
| minutes | smallint |  |  |
| reason | varchar(500) |  |  |
| status | varchar(10) |  | значения: pending, approved, rejected, cancelled |
| decided_by_id | uuid/FK | да | FK → `accounts_user` PROTECT; индекс |
| decided_at | timestamptz | да |  |
| decision_comment | varchar(500) |  |  |

Ограничения: `CheckConstraint overtime_minutes_range`; `CheckConstraint overtime_status_valid`

Индексы: `overtime_user_date_idx (user, date)`

### `timekeeping_shiftswap` — timekeeping.ShiftSwap

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| created_at | timestamptz |  | индекс |
| updated_at | timestamptz |  |  |
| requester_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |
| requester_shift_id | uuid/FK |  | FK → `timekeeping_shift` PROTECT; индекс |
| target_user_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |
| target_shift_id | uuid/FK | да | FK → `timekeeping_shift` PROTECT; индекс |
| status | varchar(16) |  | значения: pending_peer, pending_manager, approved, rejected, cancelled |
| comment | varchar(500) |  |  |
| peer_decided_at | timestamptz | да |  |
| manager_id | uuid/FK | да | FK → `accounts_user` PROTECT; индекс |
| manager_decided_at | timestamptz | да |  |
| decision_comment | varchar(500) |  |  |

Ограничения: `CheckConstraint swap_status_valid`; `CheckConstraint swap_not_self`

### `timekeeping_absencerequest` — timekeeping.AbsenceRequest

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| created_at | timestamptz |  | индекс |
| updated_at | timestamptz |  |  |
| user_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |
| kind | varchar(10) |  | значения: vacation, sick, day_off, unpaid, trip |
| start_date | date |  |  |
| end_date | date |  |  |
| days | smallint |  |  |
| comment | varchar(500) |  |  |
| status | varchar(10) |  | значения: pending, approved, rejected, cancelled |
| created_by_id | uuid/FK | да | FK → `accounts_user` SET_NULL; индекс |
| decided_by_id | uuid/FK | да | FK → `accounts_user` PROTECT; индекс |
| decided_at | timestamptz | да |  |
| decision_comment | varchar(500) |  |  |

Ограничения: `CheckConstraint absence_range_valid`; `CheckConstraint absence_kind_valid`; `CheckConstraint absence_status_valid`

Индексы: `absence_user_start_idx (user, start_date)`; `absence_status_start_idx (status, start_date)`

### `timekeeping_vacationbalance` — timekeeping.VacationBalance

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK |
| user_id | uuid/FK |  | FK → `accounts_user` PROTECT; индекс |
| year | smallint |  |  |
| entitled_days | smallint |  |  |
| updated_by_id | uuid/FK | да | FK → `accounts_user` SET_NULL; индекс |
| updated_at | timestamptz |  |  |

Ограничения: `UniqueConstraint uniq_vacation_balance_user_year (user, year)`; `CheckConstraint vacation_entitled_range`

## B. Целевые таблицы (planned)

## directory — Единый справочник лиц и контрагентов

### `directory_person` — Person (soft delete)

Физическое лицо, одно на всю систему.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| last_name | varchar(100) |  |  |
| first_name | varchar(100) |  |  |
| middle_name | varchar(100) | да |  |
| birth_date | date | да |  |
| gender | varchar(20) | да | CHECK IN (male, female) |
| pin | varchar(14) | да |  |
| photo_key | varchar(255) | да |  |
| merged_into_id | uuid | да | FK → `directory_person` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(pin) WHERE pin IS NOT NULL`

Индексы: `(last_name,first_name)`; `(birth_date)`; по всем FK: merged_into_id

### `directory_contactpoint` — ContactPoint (soft delete)

Телефон, email, мессенджер лица.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| person_id | uuid |  | FK → `directory_person` ON DELETE PROTECT |
| kind | varchar(20) |  | CHECK IN (phone, email, telegram, whatsapp, address) |
| value | varchar(254) |  |  |
| value_normalized | varchar(254) |  |  |
| is_primary | boolean |  |  |
| verified_at | timestamptz | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(person,kind,value_normalized)`

Индексы: `(kind,value_normalized)`; по всем FK: person_id

### `directory_identitydocument` — IdentityDocument (soft delete)

Удостоверение личности (конфиденциально).

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| person_id | uuid |  | FK → `directory_person` ON DELETE PROTECT |
| kind | varchar(20) |  | CHECK IN (passport, id_card, birth_certificate, other) |
| number | varchar(64) |  |  |
| issued_at | date | да |  |
| expires_at | date | да |  |
| document_id | uuid | да | FK → `documents_document` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(kind,number)`

Индексы: по всем FK: person_id, document_id

### `directory_counterparty` — Counterparty (soft delete)

Контрагент: организация или лицо (общий для Legal, CRM, Finance, закупок).

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| kind | varchar(20) |  | CHECK IN (company, person) |
| person_id | uuid | да | FK → `directory_person` ON DELETE PROTECT |
| name | varchar(255) |  |  |
| legal_name | varchar(255) | да |  |
| inn | varchar(14) | да |  |
| address | varchar(255) | да |  |
| bank_details | jsonb | да |  |
| is_supplier | boolean |  |  |
| is_customer | boolean |  |  |
| is_active | boolean |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(inn) WHERE inn IS NOT NULL`

Constraints: `((kind='person') = (person_id IS NOT NULL))`

Индексы: `(name)`; по всем FK: person_id

## accounts — RBAC v2 (расширение существующего app)

### `accounts_roleassignment` — RoleAssignment (soft delete)

Назначение роли с областью действия (заменит User.role + UserDepartmentScope).

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| user_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| role_id | uuid |  | FK → `accounts_role` ON DELETE PROTECT |
| scope_type | varchar(20) |  | CHECK IN (organization, company, branch, department, group, own) |
| scope_id | uuid | да |  |
| valid_from | date |  |  |
| valid_to | date | да |  |
| granted_by_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| reason | varchar(255) | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(user,role,scope_type,scope_id)`

Constraints: `((scope_type IN ('organization','own')) = (scope_id IS NULL))`

Индексы: `(user)`; `(scope_type,scope_id)`; по всем FK: user_id, role_id, granted_by_id

### `accounts_mfadevice` — MfaDevice

Второй фактор (TOTP).

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| user_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| secret_encrypted | varchar(255) |  |  |
| confirmed_at | timestamptz | да |  |
| last_used_at | timestamptz | да |  |
| recovery_codes_hash | jsonb |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(user)`

Индексы: по всем FK: user_id

## platform — Платформенные службы

### `platform_outboxevent` — OutboxEvent (неизменяемая)

Доменное событие (transactional outbox).

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| event_type | varchar(100) |  |  |
| aggregate_type | varchar(64) |  |  |
| aggregate_id | uuid |  |  |
| payload | jsonb |  |  |
| occurred_at | timestamptz |  |  |
| dispatched_at | timestamptz | да |  |
| attempts | integer |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |

Индексы: `(dispatched_at,occurred_at)`; `(aggregate_type,aggregate_id)`

### `platform_numbersequence` — NumberSequence

Нумерация документов по компании и году.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| code | varchar(32) |  |  |
| company_id | uuid | да | FK → `organizations_company` ON DELETE PROTECT |
| year | integer |  |  |
| last_value | integer |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(code,company,year)`

Индексы: по всем FK: company_id

### `platform_integrationconnection` — IntegrationConnection (soft delete)

Настройка внешней интеграции (секреты зашифрованы).

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| code | varchar(50) |  |  |
| company_id | uuid | да | FK → `organizations_company` ON DELETE PROTECT |
| is_enabled | boolean |  |  |
| config | jsonb |  |  |
| secrets_encrypted | text | да |  |
| last_success_at | timestamptz | да |  |
| last_error | text | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(code,company)`

Индексы: по всем FK: company_id

### `platform_webhookevent` — WebhookEvent (неизменяемая)

Входящий webhook (идемпотентность приёма).

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| source | varchar(50) |  |  |
| external_id | varchar(128) |  |  |
| payload | jsonb |  |  |
| signature_valid | boolean |  |  |
| processed_at | timestamptz | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |

Unique: `(source,external_id)`



## workflow — Движок процессов и согласований

### `workflow_workflowdefinition` — WorkflowDefinition

Версия описания процесса.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| code | varchar(64) |  |  |
| version | integer |  |  |
| title | varchar(150) |  |  |
| object_type | varchar(64) |  |  |
| schema | jsonb |  |  |
| is_active | boolean |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(code,version)`



### `workflow_workflowinstance` — WorkflowInstance (optimistic lock)

Запущенный процесс по объекту.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| definition_id | uuid |  | FK → `workflow_workflowdefinition` ON DELETE PROTECT |
| object_type | varchar(64) |  |  |
| object_id | uuid |  |  |
| status | varchar(20) |  | CHECK IN (running, approved, rejected, cancelled, failed) |
| initiator_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| context | jsonb |  |  |
| finished_at | timestamptz | да |  |
| lock_version | integer |  | optimistic lock |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(definition,object_type,object_id) WHERE status='running'`

Индексы: `(object_type,object_id)`; по всем FK: definition_id, initiator_id

### `workflow_workflowstep` — WorkflowStep

Шаг процесса.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| instance_id | uuid |  | FK → `workflow_workflowinstance` ON DELETE CASCADE |
| key | varchar(64) |  |  |
| order | integer |  |  |
| mode | varchar(20) |  | CHECK IN (any, all) |
| status | varchar(20) |  | CHECK IN (waiting, pending, approved, rejected, skipped, expired) |
| due_at | timestamptz | да |  |
| escalated_at | timestamptz | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Индексы: `(instance,order)`; `(status,due_at)`; по всем FK: instance_id

### `workflow_workflowassignee` — WorkflowAssignee

Согласующий шага и его решение.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| step_id | uuid |  | FK → `workflow_workflowstep` ON DELETE CASCADE |
| user_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| delegated_from_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| decision | varchar(20) | да | CHECK IN (approve, reject, return) |
| comment | varchar(500) | да |  |
| decided_at | timestamptz | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(step,user)`

Индексы: `(user,decision)`; по всем FK: step_id, user_id, delegated_from_id

### `workflow_delegation` — Delegation (soft delete)

Замещение согласующего на период.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| delegator_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| delegate_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| valid_from | date |  |  |
| valid_to | date |  |  |
| reason | varchar(255) | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Constraints: `(valid_to>=valid_from)`

Индексы: `(delegator,valid_from)`; по всем FK: delegator_id, delegate_id

## projects — Проекты

### `projects_project` — Project (scope филиала, soft delete)

Проект.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| code | varchar(32) |  | UNIQUE |
| title | varchar(255) |  |  |
| description | text | да |  |
| department_id | uuid |  | FK → `organizations_department` ON DELETE PROTECT |
| owner_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| status | varchar(20) |  | CHECK IN (draft, active, paused, done, cancelled) |
| start_date | date | да |  |
| due_date | date | да |  |
| kind | varchar(20) |  | CHECK IN (internal, development, client) |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(status,department)`; по всем FK: department_id, owner_id

### `projects_projectmember` — ProjectMember

Участник проекта.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| project_id | uuid |  | FK → `projects_project` ON DELETE CASCADE |
| user_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| role | varchar(20) |  | CHECK IN (manager, member, viewer) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(project,user)`

Индексы: по всем FK: project_id, user_id

### `projects_milestone` — Milestone (soft delete)

Этап проекта.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| project_id | uuid |  | FK → `projects_project` ON DELETE PROTECT |
| title | varchar(255) |  |  |
| due_date | date | да |  |
| completed_at | timestamptz | да |  |
| order | integer |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(project,order)`; по всем FK: project_id

## knowledge — База знаний

### `knowledge_article` — Article (soft delete)

Статья базы знаний.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| space | varchar(64) |  |  |
| title | varchar(255) |  |  |
| slug | varchar(128) |  | UNIQUE |
| department_id | uuid | да | FK → `organizations_department` ON DELETE PROTECT |
| audience | varchar(20) |  | CHECK IN (all_staff, department, roles, portal) |
| status | varchar(20) |  | CHECK IN (draft, published, archived) |
| current_version_id | uuid | да | FK → `knowledge_articleversion` ON DELETE PROTECT |
| owner_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(space,status)`; по всем FK: department_id, current_version_id, owner_id

### `knowledge_articleversion` — ArticleVersion (неизменяемая)

Версия статьи.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| article_id | uuid |  | FK → `knowledge_article` ON DELETE PROTECT |
| version | integer |  |  |
| body_markdown | text |  |  |
| change_note | varchar(255) | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |

Unique: `(article,version)`

Индексы: по всем FK: article_id

## comms — Объявления и встречи

### `comms_announcement` — Announcement (soft delete)

Объявление.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| title | varchar(255) |  |  |
| body | text |  |  |
| audience | jsonb |  |  |
| publish_at | timestamptz |  |  |
| expires_at | timestamptz | да |  |
| requires_ack | boolean |  |  |
| status | varchar(20) |  | CHECK IN (draft, published, archived) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(status,publish_at)`

### `comms_announcementreceipt` — AnnouncementReceipt

Прочтение и подтверждение.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| announcement_id | uuid |  | FK → `comms_announcement` ON DELETE CASCADE |
| user_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| read_at | timestamptz | да |  |
| acknowledged_at | timestamptz | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(announcement,user)`

Индексы: по всем FK: announcement_id, user_id

### `comms_meeting` — Meeting (soft delete)

Протокол встречи (время и участники берутся из CalendarEvent).

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| event_id | uuid |  | FK → `calendar_events_calendarevent` ON DELETE PROTECT; UNIQUE |
| agenda | text | да |  |
| minutes | text | да |  |
| status | varchar(20) |  | CHECK IN (planned, held, cancelled) |
| secretary_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: event_id, secretary_id

### `comms_meetingdecision` — MeetingDecision (soft delete)

Решение встречи, порождает задачу.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| meeting_id | uuid |  | FK → `comms_meeting` ON DELETE PROTECT |
| text | varchar(500) |  |  |
| responsible_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| due_date | date | да |  |
| task_id | uuid | да | FK → `tasks_task` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: meeting_id, responsible_id, task_id

## requests — Внутренние заявки

### `requests_requesttype` — RequestType (soft delete)

Тип заявки с формой и маршрутом.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| code | varchar(64) |  | UNIQUE |
| title | varchar(150) |  |  |
| department_id | uuid |  | FK → `organizations_department` ON DELETE PROTECT |
| form_schema | jsonb |  |  |
| workflow_code | varchar(64) | да |  |
| sla_hours | integer | да |  |
| is_active | boolean |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: department_id

### `requests_servicerequest` — ServiceRequest (scope филиала, soft delete)

Внутренняя заявка.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| number | varchar(32) |  | UNIQUE |
| type_id | uuid |  | FK → `requests_requesttype` ON DELETE PROTECT |
| requester_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| assignee_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| status | varchar(20) |  | CHECK IN (draft, submitted, approval, in_progress, done, rejected, cancelled) |
| data | jsonb |  |  |
| due_at | timestamptz | да |  |
| closed_at | timestamptz | да |  |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(type,status)`; `(requester)`; `(assignee,status)`; по всем FK: type_id, requester_id, assignee_id

## facilities — Помещения (общие для Education и Operations)

### `facilities_room` — Room (scope филиала, soft delete)

Помещение.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| name | varchar(100) |  |  |
| kind | varchar(20) |  | CHECK IN (classroom, meeting, lab, office, other) |
| capacity | integer |  |  |
| equipment | jsonb | да |  |
| is_active | boolean |  |  |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(branch,name)`



### `facilities_roombooking` — RoomBooking (soft delete)

Бронь помещения.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| room_id | uuid |  | FK → `facilities_room` ON DELETE PROTECT |
| starts_at | timestamptz |  |  |
| ends_at | timestamptz |  |  |
| purpose | varchar(20) |  | CHECK IN (lesson, meeting, event, other) |
| lesson_id | uuid | да | FK → `education_lesson` ON DELETE PROTECT |
| event_id | uuid | да | FK → `calendar_events_calendarevent` ON DELETE PROTECT |
| booked_by_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| status | varchar(20) |  | CHECK IN (active, cancelled) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Constraints: `(ends_at>starts_at)`; `EXCLUDE USING gist (room_id WITH =, tstzrange(starts_at,ends_at) WITH &&) WHERE status='active'`

Индексы: по всем FK: room_id, lesson_id, event_id, booked_by_id

### `facilities_visit` — Visit (scope филиала, soft delete)

Посещение гостя.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| visitor_id | uuid |  | FK → `directory_person` ON DELETE PROTECT |
| host_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| purpose | varchar(255) |  |  |
| expected_at | timestamptz |  |  |
| checked_in_at | timestamptz | да |  |
| checked_out_at | timestamptz | да |  |
| status | varchar(20) |  | CHECK IN (expected, inside, left, cancelled, no_show) |
| badge_no | varchar(32) | да |  |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(branch,expected_at)`; по всем FK: visitor_id, host_id

## education — Образовательный центр

### `education_student` — Student (scope филиала, soft delete)

Обучающийся.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| person_id | uuid |  | FK → `directory_person` ON DELETE PROTECT; UNIQUE |
| code | varchar(32) |  | UNIQUE |
| status | varchar(20) |  | CHECK IN (applicant, active, paused, graduated, expelled, archived) |
| source_deal_id | uuid | да | FK → `crm_deal` ON DELETE PROTECT |
| user_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(branch,status)`; по всем FK: person_id, source_deal_id, user_id

### `education_guardian` — Guardian (soft delete)

Законный представитель.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| person_id | uuid |  | FK → `directory_person` ON DELETE PROTECT; UNIQUE |
| user_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: person_id, user_id

### `education_guardianlink` — GuardianLink (soft delete)

Связь представителя и студента.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| guardian_id | uuid |  | FK → `education_guardian` ON DELETE PROTECT |
| student_id | uuid |  | FK → `education_student` ON DELETE PROTECT |
| relation | varchar(20) |  | CHECK IN (mother, father, guardian, other) |
| is_primary | boolean |  |  |
| can_pay | boolean |  |  |
| can_view_grades | boolean |  |  |
| consent_document_id | uuid | да | FK → `documents_document` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(guardian,student)`

Индексы: по всем FK: guardian_id, student_id, consent_document_id

### `education_teacher` — Teacher (soft delete)

Преподавательский профиль сотрудника или внешнего.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| person_id | uuid |  | FK → `directory_person` ON DELETE PROTECT; UNIQUE |
| employee_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| kind | varchar(20) |  | CHECK IN (staff, contractor) |
| qualification | varchar(255) | да |  |
| is_active | boolean |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: person_id, employee_id

### `education_program` — Program (scope филиала, soft delete)

Образовательная программа.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| code | varchar(32) |  | UNIQUE |
| title | varchar(255) |  |  |
| description | text | да |  |
| duration_months | integer | да |  |
| is_active | boolean |  |  |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |



### `education_course` — Course (soft delete)

Курс программы.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| program_id | uuid | да | FK → `education_program` ON DELETE PROTECT |
| code | varchar(32) |  | UNIQUE |
| title | varchar(255) |  |  |
| hours | integer |  |  |
| grading_scheme | jsonb |  |  |
| is_active | boolean |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: program_id

### `education_group` — Group (scope филиала, soft delete)

Учебная группа.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| code | varchar(32) |  | UNIQUE |
| course_id | uuid |  | FK → `education_course` ON DELETE PROTECT |
| teacher_id | uuid | да | FK → `education_teacher` ON DELETE PROTECT |
| curator_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| capacity | integer |  |  |
| starts_on | date |  |  |
| ends_on | date | да |  |
| status | varchar(20) |  | CHECK IN (planned, recruiting, active, finished, cancelled) |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(branch,status)`; `(teacher,status)`; по всем FK: course_id, teacher_id, curator_id

### `education_enrollment` — Enrollment (soft delete)

Зачисление студента в группу.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| student_id | uuid |  | FK → `education_student` ON DELETE PROTECT |
| group_id | uuid |  | FK → `education_group` ON DELETE PROTECT |
| status | varchar(20) |  | CHECK IN (pending, active, paused, completed, dropped, transferred) |
| enrolled_on | date |  |  |
| left_on | date | да |  |
| left_reason | varchar(255) | да |  |
| contract_id | uuid | да | FK → `legal_contract` ON DELETE PROTECT |
| price | numeric(14,2) |  |  |
| transferred_to_id | uuid | да | FK → `education_enrollment` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(student,group) WHERE status IN ('pending','active','paused')`

Индексы: `(group,status)`; по всем FK: student_id, group_id, contract_id, transferred_to_id

### `education_lessonschedule` — LessonSchedule (soft delete)

Регулярное расписание группы.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| group_id | uuid |  | FK → `education_group` ON DELETE PROTECT |
| weekday | integer |  |  |
| start_time | time |  |  |
| end_time | time |  |  |
| room_id | uuid | да | FK → `facilities_room` ON DELETE PROTECT |
| teacher_id | uuid | да | FK → `education_teacher` ON DELETE PROTECT |
| valid_from | date |  |  |
| valid_to | date | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Constraints: `(end_time>start_time)`

Индексы: по всем FK: group_id, room_id, teacher_id

### `education_lesson` — Lesson (soft delete)

Конкретное занятие.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| group_id | uuid |  | FK → `education_group` ON DELETE PROTECT |
| schedule_id | uuid | да | FK → `education_lessonschedule` ON DELETE PROTECT |
| starts_at | timestamptz |  |  |
| ends_at | timestamptz |  |  |
| room_id | uuid | да | FK → `facilities_room` ON DELETE PROTECT |
| teacher_id | uuid |  | FK → `education_teacher` ON DELETE PROTECT |
| substitute_for_id | uuid | да | FK → `education_teacher` ON DELETE PROTECT |
| topic | varchar(255) | да |  |
| status | varchar(20) |  | CHECK IN (planned, held, cancelled, rescheduled) |
| cancel_reason | varchar(255) | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(group,starts_at)`; `(teacher,starts_at)`; по всем FK: group_id, schedule_id, room_id, teacher_id, substitute_for_id

### `education_lessonattendance` — LessonAttendance

Посещаемость.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| lesson_id | uuid |  | FK → `education_lesson` ON DELETE PROTECT |
| enrollment_id | uuid |  | FK → `education_enrollment` ON DELETE PROTECT |
| status | varchar(20) |  | CHECK IN (present, late, absent, excused) |
| note | varchar(255) | да |  |
| marked_by_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| marked_at | timestamptz |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(lesson,enrollment)`

Индексы: по всем FK: lesson_id, enrollment_id, marked_by_id

### `education_assessment` — Assessment (soft delete)

Контрольная точка, тест или экзамен.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| group_id | uuid |  | FK → `education_group` ON DELETE PROTECT |
| kind | varchar(20) |  | CHECK IN (quiz, test, midterm, exam, final, practice) |
| title | varchar(255) |  |  |
| max_score | numeric(12,3) |  |  |
| weight | numeric(12,3) |  |  |
| held_at | timestamptz | да |  |
| status | varchar(20) |  | CHECK IN (planned, held, grading, published) |
| published_at | timestamptz | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: group_id

### `education_grade` — Grade (optimistic lock)

Оценка (изменения пишутся в GradeHistory).

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| assessment_id | uuid |  | FK → `education_assessment` ON DELETE PROTECT |
| enrollment_id | uuid |  | FK → `education_enrollment` ON DELETE PROTECT |
| score | numeric(12,3) | да |  |
| mark | varchar(8) | да |  |
| comment | varchar(500) | да |  |
| graded_by_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| lock_version | integer |  | optimistic lock |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(assessment,enrollment)`

Индексы: по всем FK: assessment_id, enrollment_id, graded_by_id

### `education_gradehistory` — GradeHistory (неизменяемая)

История изменения оценки.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| grade_id | uuid |  | FK → `education_grade` ON DELETE PROTECT |
| old_score | numeric(12,3) | да |  |
| new_score | numeric(12,3) | да |  |
| reason | varchar(500) |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |

Индексы: по всем FK: grade_id

### `education_assignment` — Assignment (soft delete)

Домашнее задание.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| group_id | uuid |  | FK → `education_group` ON DELETE PROTECT |
| lesson_id | uuid | да | FK → `education_lesson` ON DELETE PROTECT |
| title | varchar(255) |  |  |
| description | text |  |  |
| due_at | timestamptz | да |  |
| max_score | numeric(12,3) | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: group_id, lesson_id

### `education_submission` — Submission (soft delete, optimistic lock)

Сдача задания.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| assignment_id | uuid |  | FK → `education_assignment` ON DELETE PROTECT |
| enrollment_id | uuid |  | FK → `education_enrollment` ON DELETE PROTECT |
| status | varchar(20) |  | CHECK IN (submitted, returned, accepted) |
| text | text | да |  |
| file_id | uuid | да | FK → `documents_document` ON DELETE PROTECT |
| submitted_at | timestamptz |  |  |
| score | numeric(12,3) | да |  |
| feedback | text | да |  |
| lock_version | integer |  | optimistic lock |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(assignment,enrollment)`

Индексы: по всем FK: assignment_id, enrollment_id, file_id

### `education_learningmaterial` — LearningMaterial (soft delete)

Учебный материал.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| course_id | uuid | да | FK → `education_course` ON DELETE PROTECT |
| group_id | uuid | да | FK → `education_group` ON DELETE PROTECT |
| title | varchar(255) |  |  |
| document_id | uuid | да | FK → `documents_document` ON DELETE PROTECT |
| url | varchar(500) | да |  |
| visible_from | timestamptz | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: course_id, group_id, document_id

### `education_certificate` — Certificate (soft delete)

Сертификат.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| number | varchar(32) |  | UNIQUE |
| enrollment_id | uuid |  | FK → `education_enrollment` ON DELETE PROTECT |
| issued_on | date |  |  |
| template | varchar(64) |  |  |
| verify_code | varchar(32) |  | UNIQUE |
| status | varchar(20) |  | CHECK IN (issued, revoked) |
| revoke_reason | varchar(255) | да |  |
| document_id | uuid | да | FK → `documents_document` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: enrollment_id, document_id

### `education_tuitionplan` — TuitionPlan (soft delete)

Тариф обучения курса.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| course_id | uuid |  | FK → `education_course` ON DELETE PROTECT |
| branch_id | uuid | да | FK → `organizations_branch` ON DELETE PROTECT |
| title | varchar(150) |  |  |
| amount | numeric(14,2) |  |  |
| billing | varchar(20) |  | CHECK IN (full, monthly, per_lesson) |
| valid_from | date |  |  |
| valid_to | date | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: course_id, branch_id

### `education_discount` — Discount (soft delete)

Скидка зачисления.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| enrollment_id | uuid |  | FK → `education_enrollment` ON DELETE PROTECT |
| kind | varchar(20) |  | CHECK IN (percent, amount) |
| value | numeric(12,3) |  |  |
| reason | varchar(255) |  |  |
| approved_by_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| status | varchar(20) |  | CHECK IN (requested, approved, rejected, cancelled) |
| valid_from | date |  |  |
| valid_to | date | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: enrollment_id, approved_by_id

## hr — Кадры

### `hr_position` — Position (soft delete)

Должность и штатная единица.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| title | varchar(150) |  |  |
| department_id | uuid |  | FK → `organizations_department` ON DELETE PROTECT |
| company_id | uuid |  | FK → `organizations_company` ON DELETE PROTECT |
| headcount | integer |  |  |
| is_active | boolean |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(company,department,title)`

Индексы: по всем FK: department_id, company_id

### `hr_employment` — Employment (soft delete)

Трудоустройство лица (история приёма, переводов, увольнения).

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| person_id | uuid |  | FK → `directory_person` ON DELETE PROTECT |
| user_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| position_id | uuid |  | FK → `hr_position` ON DELETE PROTECT |
| company_id | uuid |  | FK → `organizations_company` ON DELETE PROTECT |
| branch_id | uuid | да | FK → `organizations_branch` ON DELETE PROTECT |
| kind | varchar(20) |  | CHECK IN (full_time, part_time, contractor, intern) |
| starts_on | date |  |  |
| ends_on | date | да |  |
| status | varchar(20) |  | CHECK IN (onboarding, active, offboarding, terminated) |
| end_reason | varchar(255) | да |  |
| contract_id | uuid | да | FK → `legal_contract` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(person,status)`; `(company,status)`; по всем FK: person_id, user_id, position_id, company_id, branch_id, contract_id

### `hr_vacancy` — Vacancy (scope филиала, soft delete)

Вакансия.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| position_id | uuid |  | FK → `hr_position` ON DELETE PROTECT |
| openings | integer |  |  |
| status | varchar(20) |  | CHECK IN (draft, approval, open, on_hold, closed) |
| owner_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| opened_on | date | да |  |
| closed_on | date | да |  |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: position_id, owner_id

### `hr_candidate` — Candidate (soft delete)

Кандидат.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| person_id | uuid |  | FK → `directory_person` ON DELETE PROTECT; UNIQUE |
| source | varchar(100) | да |  |
| resume_id | uuid | да | FK → `documents_document` ON DELETE PROTECT |
| consent_until | date | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: person_id, resume_id

### `hr_application` — Application (soft delete)

Отклик кандидата на вакансию.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| vacancy_id | uuid |  | FK → `hr_vacancy` ON DELETE PROTECT |
| candidate_id | uuid |  | FK → `hr_candidate` ON DELETE PROTECT |
| stage | varchar(20) |  | CHECK IN (new, screening, interview, offer, hired, rejected, withdrawn) |
| rating | integer | да |  |
| rejected_reason | varchar(255) | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(vacancy,candidate)`

Индексы: по всем FK: vacancy_id, candidate_id

### `hr_checklisttemplate` — ChecklistTemplate (soft delete)

Шаблон онбординга или офбординга.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| kind | varchar(20) |  | CHECK IN (onboarding, offboarding) |
| title | varchar(150) |  |  |
| department_id | uuid | да | FK → `organizations_department` ON DELETE PROTECT |
| items | jsonb |  |  |
| is_active | boolean |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: department_id

### `hr_checklistrun` — ChecklistRun (soft delete)

Выполнение чек-листа по сотруднику.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| template_id | uuid |  | FK → `hr_checklisttemplate` ON DELETE PROTECT |
| employment_id | uuid |  | FK → `hr_employment` ON DELETE PROTECT |
| status | varchar(20) |  | CHECK IN (active, done, cancelled) |
| due_on | date | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: template_id, employment_id

### `hr_checklistitem` — ChecklistItem

Пункт выполнения.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| run_id | uuid |  | FK → `hr_checklistrun` ON DELETE CASCADE |
| title | varchar(255) |  |  |
| responsible_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| task_id | uuid | да | FK → `tasks_task` ON DELETE PROTECT |
| done_at | timestamptz | да |  |
| done_by_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| is_blocking | boolean |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Индексы: по всем FK: run_id, responsible_id, task_id, done_by_id

### `hr_performancecycle` — PerformanceCycle (soft delete)

Цикл оценки персонала.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| title | varchar(150) |  |  |
| starts_on | date |  |  |
| ends_on | date |  |  |
| status | varchar(20) |  | CHECK IN (draft, active, calibration, closed) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |



### `hr_performancereview` — PerformanceReview (soft delete, optimistic lock)

Оценка сотрудника в цикле.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| cycle_id | uuid |  | FK → `hr_performancecycle` ON DELETE PROTECT |
| employment_id | uuid |  | FK → `hr_employment` ON DELETE PROTECT |
| reviewer_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| self_assessment | jsonb | да |  |
| manager_assessment | jsonb | да |  |
| score | numeric(12,3) | да |  |
| status | varchar(20) |  | CHECK IN (self, manager, calibration, acknowledged) |
| lock_version | integer |  | optimistic lock |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(cycle,employment)`

Индексы: по всем FK: cycle_id, employment_id, reviewer_id

### `hr_trainingrecord` — TrainingRecord (soft delete)

Внутреннее обучение сотрудника.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| employment_id | uuid |  | FK → `hr_employment` ON DELETE PROTECT |
| title | varchar(255) |  |  |
| course_id | uuid | да | FK → `education_course` ON DELETE PROTECT |
| completed_on | date | да |  |
| expires_on | date | да |  |
| certificate_id | uuid | да | FK → `documents_document` ON DELETE PROTECT |
| status | varchar(20) |  | CHECK IN (assigned, in_progress, completed, expired) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: employment_id, course_id, certificate_id

### `hr_compensationrecord` — CompensationRecord (soft delete)

Ставка сотрудника, история (конфиденциально).

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| employment_id | uuid |  | FK → `hr_employment` ON DELETE PROTECT |
| kind | varchar(20) |  | CHECK IN (monthly, hourly, per_shift, per_lesson) |
| amount | numeric(14,2) |  |  |
| currency | varchar(3) |  |  |
| valid_from | date |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(employment,valid_from)`

Индексы: по всем FK: employment_id

## finance — Финансы

### `finance_finaccount` — FinAccount (scope филиала, soft delete)

Расчётный счёт или касса.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| company_id | uuid |  | FK → `organizations_company` ON DELETE PROTECT |
| kind | varchar(20) |  | CHECK IN (bank, cash, wallet) |
| name | varchar(150) |  |  |
| currency | varchar(3) |  |  |
| number | varchar(64) | да |  |
| opening_balance | numeric(14,2) |  |  |
| is_active | boolean |  |  |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: company_id

### `finance_fincategory` — FinCategory (soft delete)

Статья доходов и расходов.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| code | varchar(32) |  | UNIQUE |
| title | varchar(150) |  |  |
| direction | varchar(20) |  | CHECK IN (income, expense) |
| parent_id | uuid | да | FK → `finance_fincategory` ON DELETE PROTECT |
| is_active | boolean |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: parent_id

### `finance_financialperiod` — FinancialPeriod

Финансовый период компании.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| company_id | uuid |  | FK → `organizations_company` ON DELETE PROTECT |
| month | date |  |  |
| status | varchar(20) |  | CHECK IN (open, closing, closed) |
| closed_by_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| closed_at | timestamptz | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(company,month)`

Индексы: по всем FK: company_id, closed_by_id

### `finance_transaction` — Transaction (scope филиала)

Проводка по счёту, после проведения неизменяема.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| company_id | uuid |  | FK → `organizations_company` ON DELETE PROTECT |
| account_id | uuid |  | FK → `finance_finaccount` ON DELETE PROTECT |
| direction | varchar(20) |  | CHECK IN (in, out) |
| amount | numeric(14,2) |  |  |
| currency | varchar(3) |  |  |
| occurred_on | date |  |  |
| category_id | uuid |  | FK → `finance_fincategory` ON DELETE PROTECT |
| counterparty_id | uuid | да | FK → `directory_counterparty` ON DELETE PROTECT |
| payment_id | uuid | да | FK → `finance_payment` ON DELETE PROTECT |
| status | varchar(20) |  | CHECK IN (draft, posted, reversed) |
| reversal_of_id | uuid | да | FK → `finance_transaction` ON DELETE PROTECT |
| transfer_group | uuid | да |  |
| description | varchar(500) | да |  |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(reversal_of) WHERE reversal_of IS NOT NULL`

Constraints: `(amount>0)`

Индексы: `(company,occurred_on)`; `(account,occurred_on)`; по всем FK: company_id, account_id, category_id, counterparty_id, payment_id, reversal_of_id

### `finance_invoice` — Invoice (scope филиала, soft delete)

Счёт на оплату.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| number | varchar(32) |  | UNIQUE |
| company_id | uuid |  | FK → `organizations_company` ON DELETE PROTECT |
| counterparty_id | uuid |  | FK → `directory_counterparty` ON DELETE PROTECT |
| student_id | uuid | да | FK → `education_student` ON DELETE PROTECT |
| contract_id | uuid | да | FK → `legal_contract` ON DELETE PROTECT |
| direction | varchar(20) |  | CHECK IN (outgoing, incoming) |
| issued_on | date |  |  |
| due_on | date |  |  |
| total | numeric(14,2) |  |  |
| paid_total | numeric(14,2) |  |  |
| status | varchar(20) |  | CHECK IN (draft, issued, partially_paid, paid, overdue, void) |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(status,due_on)`; `(counterparty)`; `(student)`; по всем FK: company_id, counterparty_id, student_id, contract_id

### `finance_invoiceline` — InvoiceLine

Строка счёта.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| invoice_id | uuid |  | FK → `finance_invoice` ON DELETE CASCADE |
| title | varchar(255) |  |  |
| quantity | numeric(12,3) |  |  |
| unit_price | numeric(14,2) |  |  |
| discount | numeric(14,2) |  |  |
| amount | numeric(14,2) |  |  |
| category_id | uuid | да | FK → `finance_fincategory` ON DELETE PROTECT |
| enrollment_id | uuid | да | FK → `education_enrollment` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Индексы: по всем FK: invoice_id, category_id, enrollment_id

### `finance_payment` — Payment (scope филиала)

Платёж (идемпотентен по external_ref).

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| number | varchar(32) |  | UNIQUE |
| company_id | uuid |  | FK → `organizations_company` ON DELETE PROTECT |
| payer_id | uuid |  | FK → `directory_counterparty` ON DELETE PROTECT |
| account_id | uuid |  | FK → `finance_finaccount` ON DELETE PROTECT |
| direction | varchar(20) |  | CHECK IN (incoming, outgoing) |
| method | varchar(20) |  | CHECK IN (cash, card, bank, qr, other) |
| amount | numeric(14,2) |  |  |
| paid_at | timestamptz |  |  |
| external_ref | varchar(128) | да |  |
| status | varchar(20) |  | CHECK IN (pending, posted, cancelled, reversed) |
| posted_by_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(account,external_ref) WHERE external_ref IS NOT NULL`

Constraints: `(amount>0)`

Индексы: `(paid_at)`; `(payer)`; по всем FK: company_id, payer_id, account_id, posted_by_id

### `finance_paymentallocation` — PaymentAllocation

Распределение платежа по счетам.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| payment_id | uuid |  | FK → `finance_payment` ON DELETE CASCADE |
| invoice_id | uuid |  | FK → `finance_invoice` ON DELETE PROTECT |
| amount | numeric(14,2) |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(payment,invoice)`

Constraints: `(amount>0)`

Индексы: по всем FK: payment_id, invoice_id

### `finance_refund` — Refund (soft delete)

Возврат.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| number | varchar(32) |  | UNIQUE |
| payment_id | uuid |  | FK → `finance_payment` ON DELETE PROTECT |
| enrollment_id | uuid | да | FK → `education_enrollment` ON DELETE PROTECT |
| amount | numeric(14,2) |  |  |
| reason | varchar(500) |  |  |
| status | varchar(20) |  | CHECK IN (requested, approval, approved, paid, rejected) |
| payout_id | uuid | да | FK → `finance_payment` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Constraints: `(amount>0)`

Индексы: по всем FK: payment_id, enrollment_id, payout_id

### `finance_payrollrun` — PayrollRun (scope филиала)

Расчёт зарплаты за закрытый месяц.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| company_id | uuid |  | FK → `organizations_company` ON DELETE PROTECT |
| month | date |  |  |
| status | varchar(20) |  | CHECK IN (draft, approval, approved, paid, cancelled) |
| approved_by_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| total | numeric(14,2) |  |  |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(company,month) WHERE status<>'cancelled'`

Индексы: по всем FK: company_id, approved_by_id

### `finance_payslip` — Payslip

Расчётный лист.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| run_id | uuid |  | FK → `finance_payrollrun` ON DELETE PROTECT |
| employment_id | uuid |  | FK → `hr_employment` ON DELETE PROTECT |
| base | numeric(14,2) |  |  |
| overtime | numeric(14,2) |  |  |
| bonus | numeric(14,2) |  |  |
| penalty | numeric(14,2) |  |  |
| advance | numeric(14,2) |  |  |
| other | numeric(14,2) |  |  |
| net | numeric(14,2) |  |  |
| calculation | jsonb |  |  |
| paid_payment_id | uuid | да | FK → `finance_payment` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(run,employment)`

Индексы: по всем FK: run_id, employment_id, paid_payment_id

### `finance_penalty` — Penalty (soft delete)

Штраф или удержание.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| employment_id | uuid |  | FK → `hr_employment` ON DELETE PROTECT |
| date | date |  |  |
| amount | numeric(14,2) |  |  |
| reason | varchar(500) |  |  |
| source | varchar(20) |  | CHECK IN (manual, rule) |
| status | varchar(20) |  | CHECK IN (active, cancelled) |
| payslip_id | uuid | да | FK → `finance_payslip` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: employment_id, payslip_id

### `finance_appeal` — Appeal (soft delete)

Апелляция на штраф или день табеля.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| author_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| target_type | varchar(20) |  | CHECK IN (penalty, timesheet_day, payslip) |
| target_id | uuid |  |  |
| text | text |  |  |
| status | varchar(20) |  | CHECK IN (open, accepted, rejected) |
| decided_by_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| decision | varchar(500) | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(status)`; по всем FK: author_id, decided_by_id

### `finance_advance` — Advance (soft delete)

Аванс сотруднику.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| employment_id | uuid |  | FK → `hr_employment` ON DELETE PROTECT |
| amount | numeric(14,2) |  |  |
| requested_on | date |  |  |
| status | varchar(20) |  | CHECK IN (requested, approved, paid, withheld, rejected, cancelled) |
| payment_id | uuid | да | FK → `finance_payment` ON DELETE PROTECT |
| payslip_id | uuid | да | FK → `finance_payslip` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: employment_id, payment_id, payslip_id

### `finance_cashsession` — CashSession (scope филиала)

Кассовая смена.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| account_id | uuid |  | FK → `finance_finaccount` ON DELETE PROTECT |
| cashier_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| opened_at | timestamptz |  |  |
| closed_at | timestamptz | да |  |
| opening_amount | numeric(14,2) |  |  |
| expected_amount | numeric(14,2) | да |  |
| counted_amount | numeric(14,2) | да |  |
| difference_reason | varchar(500) | да |  |
| status | varchar(20) |  | CHECK IN (open, closed) |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(account) WHERE status='open'`

Индексы: по всем FK: account_id, cashier_id

### `finance_budget` — Budget (soft delete)

Бюджет периода.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| company_id | uuid |  | FK → `organizations_company` ON DELETE PROTECT |
| department_id | uuid | да | FK → `organizations_department` ON DELETE PROTECT |
| year | integer |  |  |
| status | varchar(20) |  | CHECK IN (draft, approval, approved, archived) |
| version | integer |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(company,department,year,version)`

Индексы: по всем FK: company_id, department_id

### `finance_budgetline` — BudgetLine

Строка бюджета.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| budget_id | uuid |  | FK → `finance_budget` ON DELETE CASCADE |
| category_id | uuid |  | FK → `finance_fincategory` ON DELETE PROTECT |
| month | date |  |  |
| amount | numeric(14,2) |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(budget,category,month)`

Индексы: по всем FK: budget_id, category_id

### `finance_bankstatement` — BankStatement (soft delete)

Выписка для сверки.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| account_id | uuid |  | FK → `finance_finaccount` ON DELETE PROTECT |
| period_from | date |  |  |
| period_to | date |  |  |
| file_id | uuid | да | FK → `documents_document` ON DELETE PROTECT |
| status | varchar(20) |  | CHECK IN (imported, reconciling, reconciled) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: account_id, file_id

### `finance_bankstatementline` — BankStatementLine

Строка выписки.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| statement_id | uuid |  | FK → `finance_bankstatement` ON DELETE CASCADE |
| occurred_on | date |  |  |
| amount | numeric(14,2) |  |  |
| external_ref | varchar(128) | да |  |
| description | varchar(500) | да |  |
| transaction_id | uuid | да | FK → `finance_transaction` ON DELETE PROTECT |
| match_status | varchar(20) |  | CHECK IN (unmatched, suggested, matched, ignored) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(statement,external_ref) WHERE external_ref IS NOT NULL`

Индексы: по всем FK: statement_id, transaction_id

### `finance_taxevent` — TaxEvent (soft delete)

Событие налогового календаря.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| company_id | uuid |  | FK → `organizations_company` ON DELETE PROTECT |
| title | varchar(255) |  |  |
| due_on | date |  |  |
| recurrence | varchar(20) |  | CHECK IN (none, monthly, quarterly, yearly) |
| responsible_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| task_id | uuid | да | FK → `tasks_task` ON DELETE PROTECT |
| status | varchar(20) |  | CHECK IN (upcoming, done, overdue) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: company_id, responsible_id, task_id

## legal — Юридический отдел

### `legal_contracttemplate` — ContractTemplate (soft delete)

Шаблон договора.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| code | varchar(32) |  | UNIQUE |
| title | varchar(255) |  |  |
| kind | varchar(20) |  | CHECK IN (employment, education, service, supply, lease, nda, other) |
| body_document_id | uuid |  | FK → `documents_document` ON DELETE PROTECT |
| variables | jsonb |  |  |
| is_active | boolean |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: body_document_id

### `legal_contract` — Contract (scope филиала, soft delete)

Договор (общий для HR, Education, CRM, закупок).

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| number | varchar(64) |  |  |
| company_id | uuid |  | FK → `organizations_company` ON DELETE PROTECT |
| counterparty_id | uuid |  | FK → `directory_counterparty` ON DELETE PROTECT |
| kind | varchar(20) |  | CHECK IN (employment, education, service, supply, lease, nda, other) |
| title | varchar(255) |  |  |
| template_id | uuid | да | FK → `legal_contracttemplate` ON DELETE PROTECT |
| status | varchar(20) |  | CHECK IN (draft, review, approval, signing, active, expired, terminated, archived) |
| signed_on | date | да |  |
| starts_on | date | да |  |
| ends_on | date | да |  |
| auto_renew | boolean |  |  |
| amount | numeric(14,2) | да |  |
| currency | varchar(3) | да |  |
| owner_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| confidentiality | varchar(20) |  | CHECK IN (internal, department, confidential) |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(company,number)`

Индексы: `(status,ends_on)`; `(counterparty)`; по всем FK: company_id, counterparty_id, template_id, owner_id

### `legal_contractversion` — ContractVersion (неизменяемая)

Версия текста договора.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| contract_id | uuid |  | FK → `legal_contract` ON DELETE PROTECT |
| version | integer |  |  |
| document_id | uuid |  | FK → `documents_document` ON DELETE PROTECT |
| change_note | varchar(500) | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |

Unique: `(contract,version)`

Индексы: по всем FK: contract_id, document_id

### `legal_legalrequest` — LegalRequest (soft delete)

Обращение в юридический отдел.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| number | varchar(32) |  | UNIQUE |
| requester_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| assignee_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| kind | varchar(20) |  | CHECK IN (consultation, review, draft, claim, other) |
| subject | varchar(255) |  |  |
| description | text |  |  |
| contract_id | uuid | да | FK → `legal_contract` ON DELETE PROTECT |
| status | varchar(20) |  | CHECK IN (new, in_progress, waiting, done, rejected) |
| due_at | timestamptz | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: requester_id, assignee_id, contract_id

### `legal_legalreview` — LegalReview (soft delete)

Юридическая экспертиза.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| contract_version_id | uuid |  | FK → `legal_contractversion` ON DELETE PROTECT |
| reviewer_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| verdict | varchar(20) | да | CHECK IN (approved, changes_required, rejected) |
| remarks | text | да |  |
| decided_at | timestamptz | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: contract_version_id, reviewer_id

### `legal_powerofattorney` — PowerOfAttorney (soft delete)

Доверенность.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| number | varchar(64) |  |  |
| company_id | uuid |  | FK → `organizations_company` ON DELETE PROTECT |
| grantee_id | uuid |  | FK → `directory_person` ON DELETE PROTECT |
| powers | text |  |  |
| issued_on | date |  |  |
| valid_to | date |  |  |
| status | varchar(20) |  | CHECK IN (active, revoked, expired) |
| document_id | uuid | да | FK → `documents_document` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(company,number)`

Индексы: по всем FK: company_id, grantee_id, document_id

### `legal_claim` — Claim (soft delete)

Претензия.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| number | varchar(64) |  | UNIQUE |
| counterparty_id | uuid |  | FK → `directory_counterparty` ON DELETE PROTECT |
| direction | varchar(20) |  | CHECK IN (incoming, outgoing) |
| contract_id | uuid | да | FK → `legal_contract` ON DELETE PROTECT |
| amount | numeric(14,2) | да |  |
| status | varchar(20) |  | CHECK IN (draft, sent, received, answered, settled, escalated, closed) |
| response_due | date | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: counterparty_id, contract_id

### `legal_legalcase` — LegalCase (soft delete)

Судебное дело.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| number | varchar(64) |  | UNIQUE |
| claim_id | uuid | да | FK → `legal_claim` ON DELETE PROTECT |
| court | varchar(255) |  |  |
| our_role | varchar(20) |  | CHECK IN (plaintiff, defendant, third_party) |
| status | varchar(20) |  | CHECK IN (preparation, hearing, appeal, won, lost, settled, closed) |
| next_hearing_at | timestamptz | да |  |
| lawyer_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: claim_id, lawyer_id

### `legal_caseevent` — CaseEvent (soft delete)

Событие дела.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| case_id | uuid |  | FK → `legal_legalcase` ON DELETE PROTECT |
| occurred_at | timestamptz |  |  |
| title | varchar(255) |  |  |
| note | text | да |  |
| document_id | uuid | да | FK → `documents_document` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: case_id, document_id

## itsm — IT Workspace

### `itsm_ticket` — Ticket (scope филиала, soft delete)

IT-обращение.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| number | varchar(32) |  | UNIQUE |
| requester_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| assignee_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| category | varchar(20) |  | CHECK IN (hardware, software, access, network, other) |
| priority | varchar(20) |  | CHECK IN (low, medium, high, critical) |
| subject | varchar(255) |  |  |
| description | text |  |  |
| status | varchar(20) |  | CHECK IN (new, triaged, in_progress, waiting_user, resolved, closed, cancelled) |
| asset_id | uuid | да | FK → `resources_asset` ON DELETE PROTECT |
| response_due | timestamptz | да |  |
| resolve_due | timestamptz | да |  |
| resolved_at | timestamptz | да |  |
| rating | integer | да |  |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(status,priority)`; `(assignee,status)`; по всем FK: requester_id, assignee_id, asset_id

### `itsm_ticketcomment` — TicketComment (soft delete)

Комментарий обращения.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| ticket_id | uuid |  | FK → `itsm_ticket` ON DELETE PROTECT |
| author_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| body | text |  |  |
| is_internal | boolean |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: ticket_id, author_id

### `itsm_incident` — Incident (soft delete)

Инцидент.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| number | varchar(32) |  | UNIQUE |
| severity | varchar(20) |  | CHECK IN (sev1, sev2, sev3, sev4) |
| title | varchar(255) |  |  |
| started_at | timestamptz |  |  |
| mitigated_at | timestamptz | да |  |
| resolved_at | timestamptz | да |  |
| commander_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| status | varchar(20) |  | CHECK IN (open, mitigated, resolved, postmortem, closed) |
| root_cause | text | да |  |
| affected | jsonb | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: commander_id

### `itsm_softwarelicense` — SoftwareLicense (soft delete)

Лицензия ПО.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| product | varchar(150) |  |  |
| vendor_id | uuid | да | FK → `directory_counterparty` ON DELETE PROTECT |
| seats | integer |  |  |
| key_encrypted | text | да |  |
| starts_on | date | да |  |
| expires_on | date | да |  |
| cost | numeric(14,2) | да |  |
| owner_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(expires_on)`; по всем FK: vendor_id, owner_id

### `itsm_licenseseat` — LicenseSeat (soft delete)

Выданное место лицензии.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| license_id | uuid |  | FK → `itsm_softwarelicense` ON DELETE PROTECT |
| user_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| asset_id | uuid | да | FK → `resources_asset` ON DELETE PROTECT |
| assigned_on | date |  |  |
| released_on | date | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Constraints: `(user_id IS NOT NULL OR asset_id IS NOT NULL)`

Индексы: по всем FK: license_id, user_id, asset_id

### `itsm_infraresource` — InfraResource (soft delete)

Сервер, сервис, сеть.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| kind | varchar(20) |  | CHECK IN (server, vm, database, network, service, storage) |
| name | varchar(150) |  | UNIQUE |
| environment | varchar(20) |  | CHECK IN (prod, stage, dev) |
| provider | varchar(100) | да |  |
| address | varchar(255) | да |  |
| owner_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| criticality | varchar(20) |  | CHECK IN (low, medium, high, critical) |
| secrets_ref | varchar(255) | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: owner_id

### `itsm_domainname` — DomainName (soft delete)

Домен и TLS.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| name | varchar(255) |  | UNIQUE |
| registrar | varchar(100) | да |  |
| expires_on | date |  |  |
| tls_expires_on | date | да |  |
| auto_renew | boolean |  |  |
| owner_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(expires_on)`; по всем FK: owner_id

### `itsm_repository` — Repository (soft delete)

Репозиторий GitHub.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| external_id | varchar(64) |  | UNIQUE |
| full_name | varchar(255) |  |  |
| project_id | uuid | да | FK → `projects_project` ON DELETE PROTECT |
| default_branch | varchar(100) |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: project_id

### `itsm_deployment` — Deployment (неизменяемая)

Факт выката.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| repository_id | uuid | да | FK → `itsm_repository` ON DELETE PROTECT |
| service_id | uuid | да | FK → `itsm_infraresource` ON DELETE PROTECT |
| environment | varchar(20) |  | CHECK IN (prod, stage, dev) |
| version | varchar(100) |  |  |
| commit_sha | varchar(40) | да |  |
| status | varchar(20) |  | CHECK IN (started, succeeded, failed, rolled_back) |
| deployed_by_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| occurred_at | timestamptz |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |

Индексы: по всем FK: repository_id, service_id, deployed_by_id

### `itsm_accessgrant` — AccessGrant (soft delete)

Доступ сотрудника к внешней системе.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| user_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| system | varchar(100) |  |  |
| access_level | varchar(100) |  |  |
| status | varchar(20) |  | CHECK IN (requested, approved, granted, revoked, rejected) |
| granted_on | date | да |  |
| expires_on | date | да |  |
| revoked_on | date | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(user,status)`; по всем FK: user_id

### `itsm_monitorcheck` — MonitorCheck (soft delete)

Проверка доступности.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| resource_id | uuid |  | FK → `itsm_infraresource` ON DELETE PROTECT |
| kind | varchar(20) |  | CHECK IN (http, tcp, tls, heartbeat) |
| target | varchar(500) |  |  |
| interval_seconds | integer |  |  |
| last_status | varchar(20) |  | CHECK IN (up, down, unknown) |
| last_checked_at | timestamptz | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: resource_id

## crm — Клиенты и продажи

### `crm_lead` — Lead (scope филиала, soft delete)

Лид.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| person_id | uuid | да | FK → `directory_person` ON DELETE PROTECT |
| raw_name | varchar(255) | да |  |
| raw_phone | varchar(32) | да |  |
| raw_email | varchar(254) | да |  |
| source | varchar(100) |  |  |
| interest | varchar(255) | да |  |
| owner_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| status | varchar(20) |  | CHECK IN (new, contacted, qualified, converted, disqualified) |
| disqualify_reason | varchar(255) | да |  |
| converted_deal_id | uuid | да | FK → `crm_deal` ON DELETE PROTECT |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(status,owner)`; `(raw_phone)`; по всем FK: person_id, owner_id, converted_deal_id

### `crm_customer` — Customer (soft delete)

Клиент.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| counterparty_id | uuid |  | FK → `directory_counterparty` ON DELETE PROTECT; UNIQUE |
| owner_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| segment | varchar(64) | да |  |
| since | date | да |  |
| status | varchar(20) |  | CHECK IN (prospect, active, inactive) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: counterparty_id, owner_id

### `crm_customercontact` — CustomerContact (soft delete)

Контактное лицо клиента.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| customer_id | uuid |  | FK → `crm_customer` ON DELETE PROTECT |
| person_id | uuid |  | FK → `directory_person` ON DELETE PROTECT |
| role | varchar(100) | да |  |
| is_primary | boolean |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(customer,person)`

Индексы: по всем FK: customer_id, person_id

### `crm_pipeline` — Pipeline (scope филиала, soft delete)

Воронка.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| title | varchar(150) |  |  |
| kind | varchar(20) |  | CHECK IN (education, b2b) |
| is_active | boolean |  |  |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |



### `crm_pipelinestage` — PipelineStage (soft delete)

Этап воронки.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| pipeline_id | uuid |  | FK → `crm_pipeline` ON DELETE PROTECT |
| title | varchar(100) |  |  |
| order | integer |  |  |
| probability | integer |  |  |
| is_won | boolean |  |  |
| is_lost | boolean |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(pipeline,order)`

Индексы: по всем FK: pipeline_id

### `crm_deal` — Deal (scope филиала, soft delete, optimistic lock)

Сделка.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| number | varchar(32) |  | UNIQUE |
| pipeline_id | uuid |  | FK → `crm_pipeline` ON DELETE PROTECT |
| stage_id | uuid |  | FK → `crm_pipelinestage` ON DELETE PROTECT |
| customer_id | uuid |  | FK → `crm_customer` ON DELETE PROTECT |
| title | varchar(255) |  |  |
| amount | numeric(14,2) |  |  |
| currency | varchar(3) |  |  |
| owner_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| expected_close | date | да |  |
| closed_at | timestamptz | да |  |
| lost_reason | varchar(255) | да |  |
| course_id | uuid | да | FK → `education_course` ON DELETE PROTECT |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| lock_version | integer |  | optimistic lock |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(pipeline,stage)`; `(owner)`; по всем FK: pipeline_id, stage_id, customer_id, owner_id, course_id

### `crm_interaction` — Interaction (soft delete)

Взаимодействие.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| customer_id | uuid | да | FK → `crm_customer` ON DELETE PROTECT |
| lead_id | uuid | да | FK → `crm_lead` ON DELETE PROTECT |
| deal_id | uuid | да | FK → `crm_deal` ON DELETE PROTECT |
| kind | varchar(20) |  | CHECK IN (call, message, email, meeting, note) |
| direction | varchar(20) |  | CHECK IN (inbound, outbound, internal) |
| occurred_at | timestamptz |  |  |
| duration_seconds | integer | да |  |
| body | text | да |  |
| external_id | varchar(128) | да |  |
| recording_key | varchar(255) | да |  |
| author_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(customer,occurred_at)`; по всем FK: customer_id, lead_id, deal_id, author_id

### `crm_followup` — FollowUp (soft delete)

Следующее действие.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| deal_id | uuid | да | FK → `crm_deal` ON DELETE PROTECT |
| lead_id | uuid | да | FK → `crm_lead` ON DELETE PROTECT |
| task_id | uuid |  | FK → `tasks_task` ON DELETE PROTECT; UNIQUE |
| due_at | timestamptz |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: deal_id, lead_id, task_id

### `crm_proposal` — Proposal (soft delete, optimistic lock)

Коммерческое предложение.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| number | varchar(32) |  | UNIQUE |
| deal_id | uuid |  | FK → `crm_deal` ON DELETE PROTECT |
| total | numeric(14,2) |  |  |
| valid_until | date |  |  |
| status | varchar(20) |  | CHECK IN (draft, approval, sent, accepted, declined, expired) |
| document_id | uuid | да | FK → `documents_document` ON DELETE PROTECT |
| lock_version | integer |  | optimistic lock |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: deal_id, document_id

## operations — Операционные процессы

### `operations_businesstrip` — BusinessTrip (scope филиала, soft delete)

Командировка.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| employee_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| destination | varchar(255) |  |  |
| purpose | varchar(500) |  |  |
| starts_on | date |  |  |
| ends_on | date |  |  |
| budget | numeric(14,2) | да |  |
| advance_id | uuid | да | FK → `finance_advance` ON DELETE PROTECT |
| status | varchar(20) |  | CHECK IN (draft, approval, approved, in_progress, reporting, closed, rejected, cancelled) |
| absence_id | uuid | да | FK → `timekeeping_absencerequest` ON DELETE PROTECT |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Constraints: `(ends_on>=starts_on)`

Индексы: по всем FK: employee_id, advance_id, absence_id

### `operations_qualitycheck` — QualityCheck (scope филиала, soft delete)

Проверка качества.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| subject_type | varchar(20) |  | CHECK IN (lesson, service, process, facility) |
| subject_id | uuid | да |  |
| inspector_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| scheduled_on | date |  |  |
| score | numeric(12,3) | да |  |
| findings | text | да |  |
| status | varchar(20) |  | CHECK IN (planned, done, actions, closed) |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: inspector_id

## resources — Склад, имущество, закупки

### `resources_warehouse` — Warehouse (scope филиала, soft delete)

Склад.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| name | varchar(150) |  |  |
| keeper_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| is_active | boolean |  |  |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: keeper_id

### `resources_item` — Item (soft delete)

Номенклатура.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| sku | varchar(64) |  | UNIQUE |
| title | varchar(255) |  |  |
| unit | varchar(16) |  |  |
| kind | varchar(20) |  | CHECK IN (consumable, asset) |
| min_stock | numeric(12,3) | да |  |
| is_active | boolean |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |



### `resources_stockbalance` — StockBalance

Остаток (обновляется только движениями).

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| warehouse_id | uuid |  | FK → `resources_warehouse` ON DELETE PROTECT |
| item_id | uuid |  | FK → `resources_item` ON DELETE PROTECT |
| quantity | numeric(12,3) |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(warehouse,item)`

Constraints: `(quantity>=0)`

Индексы: по всем FK: warehouse_id, item_id

### `resources_stockmovement` — StockMovement (неизменяемая)

Движение.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| item_id | uuid |  | FK → `resources_item` ON DELETE PROTECT |
| from_warehouse_id | uuid | да | FK → `resources_warehouse` ON DELETE PROTECT |
| to_warehouse_id | uuid | да | FK → `resources_warehouse` ON DELETE PROTECT |
| quantity | numeric(12,3) |  |  |
| kind | varchar(20) |  | CHECK IN (receipt, issue, transfer, write_off, adjustment) |
| reason | varchar(500) | да |  |
| purchase_order_id | uuid | да | FK → `resources_purchaseorder` ON DELETE PROTECT |
| occurred_at | timestamptz |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |

Constraints: `(quantity>0)`

Индексы: по всем FK: item_id, from_warehouse_id, to_warehouse_id, purchase_order_id

### `resources_asset` — Asset (scope филиала, soft delete)

Основное средство или оборудование.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| inventory_no | varchar(64) |  | UNIQUE |
| item_id | uuid | да | FK → `resources_item` ON DELETE PROTECT |
| title | varchar(255) |  |  |
| serial_no | varchar(128) | да |  |
| category | varchar(20) |  | CHECK IN (it, furniture, training, vehicle, other) |
| status | varchar(20) |  | CHECK IN (in_stock, assigned, repair, written_off, lost) |
| cost | numeric(14,2) | да |  |
| purchased_on | date | да |  |
| warranty_until | date | да |  |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(status,category)`; по всем FK: item_id

### `resources_assetassignment` — AssetAssignment

Выдача и возврат.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| asset_id | uuid |  | FK → `resources_asset` ON DELETE PROTECT |
| holder_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| issued_on | date |  |  |
| returned_on | date | да |  |
| issue_act_id | uuid | да | FK → `documents_document` ON DELETE PROTECT |
| return_act_id | uuid | да | FK → `documents_document` ON DELETE PROTECT |
| condition_note | varchar(500) | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Unique: `(asset) WHERE returned_on IS NULL`

Индексы: по всем FK: asset_id, holder_id, issue_act_id, return_act_id

### `resources_writeoff` — WriteOff (soft delete)

Акт списания.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| number | varchar(32) |  | UNIQUE |
| reason | varchar(500) |  |  |
| status | varchar(20) |  | CHECK IN (draft, approval, approved, executed, rejected) |
| lines | jsonb |  |  |
| document_id | uuid | да | FK → `documents_document` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: document_id

### `resources_purchaserequest` — PurchaseRequest (scope филиала, soft delete)

Заявка на закупку.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| number | varchar(32) |  | UNIQUE |
| requester_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| department_id | uuid |  | FK → `organizations_department` ON DELETE PROTECT |
| justification | text |  |  |
| estimated_total | numeric(14,2) |  |  |
| status | varchar(20) |  | CHECK IN (draft, approval, approved, ordering, received, closed, rejected, cancelled) |
| budget_line_id | uuid | да | FK → `finance_budgetline` ON DELETE PROTECT |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: `(status)`; по всем FK: requester_id, department_id, budget_line_id

### `resources_purchaseorder` — PurchaseOrder (soft delete)

Заказ поставщику.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| number | varchar(32) |  | UNIQUE |
| request_id | uuid | да | FK → `resources_purchaserequest` ON DELETE PROTECT |
| supplier_id | uuid |  | FK → `directory_counterparty` ON DELETE PROTECT |
| total | numeric(14,2) |  |  |
| status | varchar(20) |  | CHECK IN (draft, sent, partially_received, received, cancelled) |
| expected_on | date | да |  |
| contract_id | uuid | да | FK → `legal_contract` ON DELETE PROTECT |
| invoice_id | uuid | да | FK → `finance_invoice` ON DELETE PROTECT |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: request_id, supplier_id, contract_id, invoice_id

### `resources_purchaseline` — PurchaseLine

Строка заявки или заказа.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| request_id | uuid | да | FK → `resources_purchaserequest` ON DELETE PROTECT |
| order_id | uuid | да | FK → `resources_purchaseorder` ON DELETE PROTECT |
| item_id | uuid | да | FK → `resources_item` ON DELETE PROTECT |
| title | varchar(255) |  |  |
| quantity | numeric(12,3) |  |  |
| unit_price | numeric(14,2) | да |  |
| received_quantity | numeric(12,3) |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Индексы: по всем FK: request_id, order_id, item_id

### `resources_inventoryaudit` — InventoryAudit (scope филиала, soft delete)

Инвентаризация.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| warehouse_id | uuid | да | FK → `resources_warehouse` ON DELETE PROTECT |
| scheduled_on | date |  |  |
| status | varchar(20) |  | CHECK IN (planned, counting, review, approved, cancelled) |
| approved_by_id | uuid | да | FK → `accounts_user` ON DELETE PROTECT |
| branch_id | uuid | да | FK → `organizations_branch`; область доступа (scope) |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: warehouse_id, approved_by_id

### `resources_inventoryauditline` — InventoryAuditLine

Строка инвентаризации.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| audit_id | uuid |  | FK → `resources_inventoryaudit` ON DELETE CASCADE |
| item_id | uuid | да | FK → `resources_item` ON DELETE PROTECT |
| asset_id | uuid | да | FK → `resources_asset` ON DELETE PROTECT |
| expected | numeric(12,3) |  |  |
| counted | numeric(12,3) | да |  |
| note | varchar(255) | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |

Индексы: по всем FK: audit_id, item_id, asset_id

## analytics — Аналитика

### `analytics_kpidefinition` — KpiDefinition (soft delete)

Определение показателя.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| code | varchar(64) |  | UNIQUE |
| title | varchar(150) |  |  |
| domain | varchar(32) |  |  |
| unit | varchar(20) |  | CHECK IN (count, percent, money, hours, score) |
| direction | varchar(20) |  | CHECK IN (up, down) |
| query_key | varchar(100) |  |  |
| is_active | boolean |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |



### `analytics_kpitarget` — KpiTarget (soft delete)

Плановое значение.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| kpi_id | uuid |  | FK → `analytics_kpidefinition` ON DELETE PROTECT |
| department_id | uuid | да | FK → `organizations_department` ON DELETE PROTECT |
| branch_id | uuid | да | FK → `organizations_branch` ON DELETE PROTECT |
| period | date |  |  |
| target | numeric(12,3) |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Unique: `(kpi,department,branch,period)`

Индексы: по всем FK: kpi_id, department_id, branch_id

### `analytics_kpisnapshot` — KpiSnapshot (неизменяемая)

Посчитанное значение.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| kpi_id | uuid |  | FK → `analytics_kpidefinition` ON DELETE PROTECT |
| department_id | uuid | да | FK → `organizations_department` ON DELETE PROTECT |
| branch_id | uuid | да | FK → `organizations_branch` ON DELETE PROTECT |
| period | date |  |  |
| value | numeric(12,3) |  |  |
| computed_at | timestamptz |  |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |

Индексы: `(kpi,period)`; по всем FK: kpi_id, department_id, branch_id

### `analytics_savedreport` — SavedReport (soft delete)

Сохранённый отчёт.

| Колонка | Тип | NULL | Примечание |
|---|---|---|---|
| id | uuid |  | PK, default uuid4 |
| owner_id | uuid |  | FK → `accounts_user` ON DELETE PROTECT |
| title | varchar(150) |  |  |
| report_key | varchar(100) |  |  |
| filters | jsonb |  |  |
| schedule_cron | varchar(64) | да |  |
| recipients | jsonb | да |  |
| created_at | timestamptz |  | индекс |
| created_by_id | uuid | да | FK → `accounts_user` |
| updated_at | timestamptz |  |  |
| is_deleted | boolean |  | soft delete |
| deleted_at | timestamptz | да |  |
| deleted_by_id | uuid | да |  |

Индексы: по всем FK: owner_id
