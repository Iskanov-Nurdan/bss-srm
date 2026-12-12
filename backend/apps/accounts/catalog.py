"""Каталог ролей и разрешений (ARCHITECTURE §5.2, §7.2). Источник для data-миграции и тестов."""

SUPER_ADMIN = "super_admin"
DIRECTOR = "director"
DEPUTY = "deputy_director"
HEAD = "department_head"
EMPLOYEE = "employee"
OBSERVER = "observer"
EDUCATION_MANAGER = "education_manager"
OPERATOR = "operator"
SALES_MANAGER = "sales_manager"

ROLES = [
    (SUPER_ADMIN, "Супер-администратор", "Техническая роль: управление системой", 100),
    (DIRECTOR, "Директор", "Вся организация", 80),
    (DEPUTY, "Заместитель директора", "Свои отделы (область видимости)", 60),
    (HEAD, "Начальник отдела", "Управление своим отделом", 40),
    (EMPLOYEE, "Сотрудник", "Свои задачи и доступные документы", 20),
    (OBSERVER, "Наблюдатель", "Чтение в своей области видимости", 10),
    (EDUCATION_MANAGER, "Менеджер по обучению", "Студенты, группы и зачисления своего филиала", 30),
    (OPERATOR, "Оператор", "Приём студентов и зачисления своего филиала", 15),
    (SALES_MANAGER, "Менеджер по продажам", "Лиды, клиенты и сделки своего филиала; контрагенты", 25),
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
    ("checkpoints.display", "Показ QR у входа", "Экран с QR-кодом для отметки"),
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
    # Контрагенты и продажи (docs/modules/legal/counterparties.md, docs/modules/crm)
    ("legal.counterparties.view", "Просмотр контрагентов", "Единый справочник контрагентов"),
    ("legal.counterparties.create", "Создание контрагентов", "Новый контрагент с проверкой ИНН"),
    ("legal.counterparties.update", "Изменение контрагентов", "Реквизиты и признаки контрагента"),
    ("legal.counterparties.archive", "Архивация и слияние контрагентов", "Архив и слияние дублей"),
    ("crm.sales_pipeline.view", "Просмотр воронок", "Воронки и этапы продаж"),
    ("crm.sales_pipeline.create", "Создание воронок", "Новая воронка с этапами"),
    ("crm.sales_pipeline.update", "Изменение воронок", "Название, этапы, вероятности"),
    ("crm.sales_pipeline.archive", "Архивация воронок", "Убрать воронку из работы"),
    ("crm.leads.view", "Просмотр лидов", "Лиды своего филиала"),
    ("crm.leads.create", "Создание лидов", "Приём обращений"),
    ("crm.leads.update", "Изменение лидов", "Квалификация, назначение, конверсия"),
    ("crm.leads.archive", "Архивация лидов", "Убрать лид из списков"),
    ("crm.leads.export", "Экспорт лидов", "Выгрузка лидов"),
    ("crm.contacts.view", "Просмотр контактов клиентов", "Контактные лица клиентов"),
    ("crm.contacts.create", "Создание контактов клиентов", "Добавить контактное лицо"),
    ("crm.contacts.update", "Изменение контактов клиентов", "Роль и основной контакт"),
    ("crm.contacts.archive", "Архивация контактов клиентов", "Убрать контактное лицо"),
    ("crm.customers.view", "Просмотр клиентов", "Карточки клиентов своего филиала"),
    ("crm.customers.create", "Создание клиентов", "Новый клиент на базе контрагента"),
    ("crm.customers.update", "Изменение клиентов", "Сегмент, ответственный, статус"),
    ("crm.customers.archive", "Архивация клиентов", "Убрать клиента из списков"),
    ("crm.customers.export", "Экспорт клиентов", "Выгрузка клиентов"),
    ("crm.deals.view", "Просмотр сделок", "Сделки своего филиала"),
    ("crm.deals.create", "Создание сделок", "Новая сделка в воронке"),
    ("crm.deals.update", "Изменение сделок", "Данные, перенос по этапам, выигрыш, проигрыш"),
    ("crm.deals.archive", "Архивация сделок", "Убрать сделку из списков"),
    ("crm.deals.export", "Экспорт сделок", "Выгрузка сделок"),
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
    "checkpoints.display": [SUPER_ADMIN, DIRECTOR, DEPUTY, HEAD],
    "schedules.manage": [SUPER_ADMIN, DIRECTOR, DEPUTY, HEAD],
    "timesheet.view": [DIRECTOR, DEPUTY, HEAD, OBSERVER],
    "timesheet.manage": [DIRECTOR, DEPUTY, HEAD],
    "overtime.approve": [DIRECTOR, DEPUTY, HEAD],
    "absences.approve": [DIRECTOR, DEPUTY, HEAD],
    "platform.identity.view": [SUPER_ADMIN, DIRECTOR, DEPUTY, EDUCATION_MANAGER, OPERATOR],
    "platform.identity.create": [DIRECTOR, EDUCATION_MANAGER, OPERATOR],
    "platform.identity.update": [DIRECTOR, EDUCATION_MANAGER],
    "platform.identity.archive": [DIRECTOR],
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
    "legal.counterparties.view": [DIRECTOR, DEPUTY, SALES_MANAGER, OPERATOR],
    "legal.counterparties.create": [DIRECTOR, SALES_MANAGER],
    "legal.counterparties.update": [DIRECTOR, SALES_MANAGER],
    "legal.counterparties.archive": [DIRECTOR],
    "crm.sales_pipeline.view": [DIRECTOR, DEPUTY, SALES_MANAGER],
    "crm.sales_pipeline.create": [DIRECTOR],
    "crm.sales_pipeline.update": [DIRECTOR, SALES_MANAGER],
    "crm.sales_pipeline.archive": [DIRECTOR],
    "crm.leads.view": [DIRECTOR, DEPUTY, SALES_MANAGER, OPERATOR, EDUCATION_MANAGER],
    "crm.leads.create": [SALES_MANAGER, OPERATOR],
    "crm.leads.update": [SALES_MANAGER, OPERATOR],
    "crm.leads.archive": [SALES_MANAGER],
    "crm.leads.export": [DIRECTOR, SALES_MANAGER],
    "crm.contacts.view": [DIRECTOR, SALES_MANAGER, OPERATOR],
    "crm.contacts.create": [SALES_MANAGER, OPERATOR],
    "crm.contacts.update": [SALES_MANAGER, OPERATOR],
    "crm.contacts.archive": [SALES_MANAGER],
    "crm.customers.view": [DIRECTOR, DEPUTY, SALES_MANAGER],
    "crm.customers.create": [SALES_MANAGER],
    "crm.customers.update": [SALES_MANAGER],
    "crm.customers.archive": [DIRECTOR],
    "crm.customers.export": [DIRECTOR, SALES_MANAGER],
    "crm.deals.view": [DIRECTOR, DEPUTY, SALES_MANAGER, OPERATOR],
    "crm.deals.create": [SALES_MANAGER],
    "crm.deals.update": [SALES_MANAGER],
    "crm.deals.archive": [DIRECTOR],
    "crm.deals.export": [DIRECTOR, SALES_MANAGER],
}
# Менеджер по продажам заводит людей, студентов и зачисления (передача выигранной сделки в обучение).
DEFAULT_MATRIX["platform.identity.view"].append(SALES_MANAGER)
DEFAULT_MATRIX["platform.identity.create"].append(SALES_MANAGER)
DEFAULT_MATRIX["education.students.create"].append(SALES_MANAGER)
DEFAULT_MATRIX["education.courses.view"].append(SALES_MANAGER)
DEFAULT_MATRIX["education.enrollments.manage"].append(SALES_MANAGER)
