"""Каталог ролей и разрешений (ARCHITECTURE §5.2, §7.2). Источник для data-миграции и тестов."""

SUPER_ADMIN = "super_admin"
DIRECTOR = "director"
DEPUTY = "deputy_director"
HEAD = "department_head"
EMPLOYEE = "employee"
OBSERVER = "observer"
EDUCATION_MANAGER = "education_manager"
OPERATOR = "operator"
ACCOUNTANT = "accountant"
CHIEF_ACCOUNTANT = "chief_accountant"

ROLES = [
    (SUPER_ADMIN, "Супер-администратор", "Техническая роль: управление системой", 100),
    (DIRECTOR, "Директор", "Вся организация", 80),
    (DEPUTY, "Заместитель директора", "Свои отделы (область видимости)", 60),
    (HEAD, "Начальник отдела", "Управление своим отделом", 40),
    (EMPLOYEE, "Сотрудник", "Свои задачи и доступные документы", 20),
    (OBSERVER, "Наблюдатель", "Чтение в своей области видимости", 10),
    (EDUCATION_MANAGER, "Менеджер по обучению", "Студенты, группы и зачисления своего филиала", 30),
    (OPERATOR, "Оператор", "Приём студентов и зачисления своего филиала", 15),
    (ACCOUNTANT, "Бухгалтер", "Учёт и платежи своей компании или филиала", 35),
    (CHIEF_ACCOUNTANT, "Главный бухгалтер", "Финансы организации: счета, операции, проведение", 50),
]
ROLE_RANK = {code: rank for code, _, _, rank in ROLES}
ROLE_NAME = {code: name for code, name, _, _ in ROLES}

ALL_ROLES = [r[0] for r in ROLES]

PERMISSIONS = [
    ("org.manage", "Настройки организации", "Настройки организации и праздники"),
    ("users.view", "Просмотр сотрудников", "Список сотрудников"),
    ("users.manage", "Управление пользователями", "Создание, редактирование, деактивация"),
    ("roles.manage", "Управление ролями", "Роль, область видимости, матрица разрешений"),
    ("departments.manage", "Управление отделами", "Создание и редактирование отделов"),
    ("tasks.create", "Создание задач", "Создание задач и поручений"),
    ("tasks.manage", "Управление задачами", "Назначение и смена статусов задач в управляемых отделах"),
    ("documents.upload", "Загрузка документов", "Загрузка документов и версий"),
    ("documents.manage_categories", "Управление категориями документов", "Категории и права на них"),
    ("calendar.create_events", "Создание событий", "Создание событий календаря"),
    ("calendar.org_events", "События организации", "События с видимостью для всей организации"),
    ("reports.view", "Просмотр отчётов", "Отчёты по области видимости"),
    ("reports.export", "Экспорт отчётов", "Экспорт XLSX/PDF/CSV"),
    ("audit.view", "Просмотр аудита", "Журнал действий"),
    ("dashboard.org", "Dashboard организации", "Dashboard по организации или отделу"),
    # Рабочее время (WORKFORCE §3.4)
    ("companies.manage", "Управление компаниями и филиалами", "Юрлица и филиалы"),
    ("checkpoints.manage", "Управление точками отметки", "Точки отметки и их QR-секреты"),
    ("schedules.manage", "Управление графиками и сменами", "Графики, назначения, смены в своих отделах"),
    ("timesheet.view", "Просмотр табеля", "Табель по области видимости"),
    ("timesheet.manage", "Управление табелем", "Корректировки, ручные отметки, закрытие месяца"),
    ("overtime.approve", "Согласование сверхурочных", "Решения по сверхурочным и обменам сменами"),
    ("absences.approve", "Согласование отсутствий", "Отпуска, больничные, отгулы и остатки отпуска"),
    # Справочник лиц (docs/modules/platform/identity.md)
    ("platform.identity.view", "Просмотр справочника лиц", "Поиск и карточки физических лиц"),
    ("platform.identity.create", "Создание лиц", "Новое физическое лицо с контактами"),
    ("platform.identity.update", "Изменение лиц", "ФИО, дата рождения, контакты; слияние дублей"),
    ("platform.identity.archive", "Архивация лиц", "Убрать лицо из справочника"),
    # Согласования (docs/modules/management/approvals.md)
    ("management.approvals.view", "Просмотр согласований", "Мои согласования и карточки по своей области"),
    (
        "management.approvals.approve",
        "Решения по согласованиям",
        "Согласовать, отклонить, вернуть на доработку",
    ),
    ("management.approvals.update", "Управление согласованиями", "Отмена чужих согласований в своей области"),
    # Обучение (docs/modules/education)
    ("education.students.view", "Просмотр студентов", "Карточки студентов своего филиала"),
    ("education.students.create", "Регистрация студентов", "Новый студент, поиск дублей"),
    ("education.students.update", "Изменение студентов", "Данные и смена статуса"),
    ("education.students.archive", "Архивация студентов", "Убрать студента из списков"),
    ("education.courses.view", "Просмотр курсов", "Каталог курсов"),
    ("education.courses.manage", "Управление курсами", "Создание и изменение курсов"),
    ("education.groups.view", "Просмотр групп", "Группы своего филиала"),
    ("education.groups.manage", "Управление группами", "Создание и изменение групп"),
    ("education.enrollments.view", "Просмотр зачислений", "Зачисления своего филиала"),
    ("education.enrollments.manage", "Управление зачислениями", "Зачисление, завершение, отчисление"),
    # Финансы (docs/modules/finance)
    ("finance.accounts.view", "Просмотр счетов и касс", "Счета, кассы и остатки в своей области"),
    ("finance.accounts.create", "Создание счетов и касс", "Открыть расчётный счёт или кассу"),
    ("finance.accounts.update", "Изменение счетов и касс", "Название, номер, активность"),
    ("finance.accounts.archive", "Закрытие счетов и касс", "Убрать счёт без операций"),
    ("finance.transactions.view", "Просмотр операций", "Реестр движения денег и статьи"),
    ("finance.transactions.create", "Создание операций", "Черновики операций и статей"),
    ("finance.transactions.update", "Изменение черновиков", "Правка черновиков и статей"),
    (
        "finance.transactions.approve",
        "Проведение и сторно операций",
        "Провести, сторнировать, перевод между счетами",
    ),
    ("finance.invoices.view", "Просмотр счетов на оплату", "Счета и их PDF"),
    ("finance.invoices.create", "Создание счетов на оплату", "Черновики счетов"),
    ("finance.invoices.update", "Изменение счетов на оплату", "Правка черновиков, выставление"),
    ("finance.invoices.archive", "Архивация счетов", "Убрать черновик из списков"),
    ("finance.invoices.approve", "Аннулирование счетов", "Аннулировать выставленный счёт"),
    ("finance.payments.view", "Просмотр платежей", "Платежи и распределения"),
    ("finance.payments.create", "Приём платежей", "Зарегистрировать платёж"),
    ("finance.payments.update", "Изменение платежей", "Правка и отмена непроведённых, распределение"),
    ("finance.payments.approve", "Проведение платежей", "Провести платёж, сторно"),
    ("education.refunds.view", "Просмотр возвратов", "Заявления на возврат оплаты"),
    ("education.refunds.create", "Заявление на возврат", "Создание и отправка заявления на согласование"),
    ("education.refunds.update", "Выплата возвратов", "Выплата согласованного возврата"),
    ("education.refunds.approve", "Согласование возвратов", "Решение по возврату (через согласования)"),
    ("education.refunds.export", "Экспорт возвратов", "Выгрузка возвратов"),
    ("education.discounts.view", "Просмотр скидок", "Скидки по зачислениям"),
    ("education.discounts.create", "Заявка на скидку", "Создание скидки"),
    ("education.discounts.approve", "Согласование скидок", "Утверждение скидок сверх порога"),
    ("education.student_payments.view", "Баланс студента", "Начислено, оплачено, долг"),
    ("education.student_payments.create", "График оплат студента", "Начисления по зачислению"),
]
PERMISSION_CODES = [p[0] for p in PERMISSIONS]

_ALL = ALL_ROLES
DEFAULT_MATRIX = {
    "org.manage": [SUPER_ADMIN, DIRECTOR],
    "users.view": _ALL,
    "users.manage": [SUPER_ADMIN, DIRECTOR],
    "roles.manage": [SUPER_ADMIN],
    "departments.manage": [SUPER_ADMIN, DIRECTOR],
    "tasks.create": [SUPER_ADMIN, DIRECTOR, DEPUTY, HEAD, EMPLOYEE],
    "tasks.manage": [SUPER_ADMIN, DIRECTOR, DEPUTY, HEAD],
    "documents.upload": [SUPER_ADMIN, DIRECTOR, DEPUTY, HEAD, EMPLOYEE],
    "documents.manage_categories": [SUPER_ADMIN, DIRECTOR],
    "calendar.create_events": [SUPER_ADMIN, DIRECTOR, DEPUTY, HEAD, EMPLOYEE],
    "calendar.org_events": [SUPER_ADMIN, DIRECTOR, DEPUTY],
    "reports.view": [DIRECTOR, DEPUTY, HEAD],
    "reports.export": [DIRECTOR, DEPUTY, HEAD],
    "audit.view": [SUPER_ADMIN, DIRECTOR],
    "dashboard.org": [SUPER_ADMIN, DIRECTOR, DEPUTY, HEAD, OBSERVER],
    "companies.manage": [SUPER_ADMIN, DIRECTOR],
    "checkpoints.manage": [SUPER_ADMIN, DIRECTOR],
    "schedules.manage": [SUPER_ADMIN, DIRECTOR, DEPUTY, HEAD],
    "timesheet.view": [DIRECTOR, DEPUTY, HEAD, OBSERVER],
    "timesheet.manage": [DIRECTOR, DEPUTY, HEAD],
    "overtime.approve": [DIRECTOR, DEPUTY, HEAD],
    "absences.approve": [DIRECTOR, DEPUTY, HEAD],
    "platform.identity.view": [SUPER_ADMIN, DIRECTOR, DEPUTY, EDUCATION_MANAGER, OPERATOR],
    "platform.identity.create": [DIRECTOR, EDUCATION_MANAGER, OPERATOR],
    "platform.identity.update": [DIRECTOR, EDUCATION_MANAGER],
    "platform.identity.archive": [DIRECTOR],
    "management.approvals.view": [SUPER_ADMIN, DIRECTOR, DEPUTY, HEAD, EMPLOYEE],
    "management.approvals.approve": [DIRECTOR, DEPUTY, HEAD],
    "management.approvals.update": [SUPER_ADMIN, DIRECTOR],
    "education.students.view": [DIRECTOR, DEPUTY, EDUCATION_MANAGER, OPERATOR],
    "education.students.create": [DIRECTOR, EDUCATION_MANAGER, OPERATOR],
    "education.students.update": [DIRECTOR, EDUCATION_MANAGER, OPERATOR],
    "education.students.archive": [DIRECTOR, EDUCATION_MANAGER],
    "education.courses.view": [DIRECTOR, DEPUTY, EDUCATION_MANAGER, OPERATOR],
    "education.courses.manage": [DIRECTOR, EDUCATION_MANAGER],
    "education.groups.view": [DIRECTOR, DEPUTY, EDUCATION_MANAGER, OPERATOR],
    "education.groups.manage": [DIRECTOR, EDUCATION_MANAGER],
    "education.enrollments.view": [DIRECTOR, DEPUTY, EDUCATION_MANAGER, OPERATOR],
    "education.enrollments.manage": [DIRECTOR, EDUCATION_MANAGER, OPERATOR],
    "finance.accounts.view": [DIRECTOR, ACCOUNTANT, CHIEF_ACCOUNTANT],
    "finance.accounts.create": [CHIEF_ACCOUNTANT],
    "finance.accounts.update": [CHIEF_ACCOUNTANT],
    "finance.accounts.archive": [CHIEF_ACCOUNTANT],
    "finance.transactions.view": [DIRECTOR, ACCOUNTANT, CHIEF_ACCOUNTANT],
    "finance.transactions.create": [ACCOUNTANT, CHIEF_ACCOUNTANT],
    "finance.transactions.update": [ACCOUNTANT, CHIEF_ACCOUNTANT],
    "finance.transactions.approve": [CHIEF_ACCOUNTANT],
    "finance.invoices.view": [DIRECTOR, ACCOUNTANT, CHIEF_ACCOUNTANT, OPERATOR],
    "finance.invoices.create": [ACCOUNTANT, CHIEF_ACCOUNTANT, OPERATOR],
    "finance.invoices.update": [ACCOUNTANT, CHIEF_ACCOUNTANT],
    "finance.invoices.archive": [CHIEF_ACCOUNTANT],
    "finance.invoices.approve": [CHIEF_ACCOUNTANT],
    "finance.payments.view": [DIRECTOR, ACCOUNTANT, CHIEF_ACCOUNTANT, OPERATOR],
    "finance.payments.create": [ACCOUNTANT, CHIEF_ACCOUNTANT, OPERATOR],
    "finance.payments.update": [ACCOUNTANT, CHIEF_ACCOUNTANT],
    "finance.payments.approve": [CHIEF_ACCOUNTANT],
    "education.student_payments.view": [ACCOUNTANT, CHIEF_ACCOUNTANT, EDUCATION_MANAGER],
    "education.student_payments.create": [ACCOUNTANT, CHIEF_ACCOUNTANT],
}
# Возвраты и скидки (EDU-19, EDU-18). Согласует движок: согласующим нужны management.approvals.*.
DEFAULT_MATRIX.update(
    {
        "education.refunds.view": [DIRECTOR, ACCOUNTANT, CHIEF_ACCOUNTANT, EDUCATION_MANAGER, OPERATOR],
        "education.refunds.create": [EDUCATION_MANAGER, OPERATOR],
        "education.refunds.update": [ACCOUNTANT, CHIEF_ACCOUNTANT],
        "education.refunds.approve": [DIRECTOR, CHIEF_ACCOUNTANT, EDUCATION_MANAGER],
        "education.refunds.export": [CHIEF_ACCOUNTANT],
        "education.discounts.view": [DIRECTOR, CHIEF_ACCOUNTANT, EDUCATION_MANAGER, OPERATOR],
        "education.discounts.create": [EDUCATION_MANAGER, OPERATOR],
        "education.discounts.approve": [DIRECTOR, CHIEF_ACCOUNTANT],
    }
)
DEFAULT_MATRIX["management.approvals.view"].append(CHIEF_ACCOUNTANT)
DEFAULT_MATRIX["management.approvals.approve"].append(CHIEF_ACCOUNTANT)
