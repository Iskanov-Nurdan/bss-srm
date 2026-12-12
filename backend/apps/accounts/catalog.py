"""Каталог ролей и разрешений (ARCHITECTURE §5.2, §7.2). Источник для data-миграции и тестов."""

SUPER_ADMIN = "super_admin"
DIRECTOR = "director"
DEPUTY = "deputy_director"
HEAD = "department_head"
EMPLOYEE = "employee"
OBSERVER = "observer"
EDUCATION_MANAGER = "education_manager"
OPERATOR = "operator"
HR_MANAGER = "hr_manager"

ROLES = [
    (SUPER_ADMIN, "Супер-администратор", "Техническая роль: управление системой", 100),
    (DIRECTOR, "Директор", "Вся организация", 80),
    (DEPUTY, "Заместитель директора", "Свои отделы (область видимости)", 60),
    (HEAD, "Начальник отдела", "Управление своим отделом", 40),
    (EMPLOYEE, "Сотрудник", "Свои задачи и доступные документы", 20),
    (OBSERVER, "Наблюдатель", "Чтение в своей области видимости", 10),
    (EDUCATION_MANAGER, "Менеджер по обучению", "Студенты, группы и зачисления своего филиала", 30),
    (OPERATOR, "Оператор", "Приём студентов и зачисления своего филиала", 15),
    (HR_MANAGER, "HR-менеджер", "Штатное расписание, приём и увольнение; без ролей и зарплат", 35),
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
    # Кадры (docs/modules/hr)
    ("hr.positions.view", "Просмотр должностей", "Штатное расписание"),
    ("hr.positions.create", "Создание должностей", "Новая должность и штатные единицы"),
    ("hr.positions.update", "Изменение должностей", "Единицы, назначение сотрудников на должность"),
    ("hr.positions.archive", "Архивация должностей", "Убрать должность из расписания"),
    ("hr.positions.approve", "Утверждение штатного расписания", "Решения по изменению штата"),
    ("hr.positions.export", "Экспорт штатного расписания", "Выгрузка расписания"),
    ("hr.onboarding.view", "Просмотр чек-листов приёма", "Шаблоны и чек-листы адаптации"),
    ("hr.onboarding.create", "Запуск приёма", "Шаблоны и запуск чек-листа приёма"),
    ("hr.onboarding.update", "Выполнение чек-листа приёма", "Закрытие пунктов и завершение приёма"),
    ("hr.onboarding.archive", "Архивация чек-листов приёма", "Убрать шаблон или чек-лист"),
    ("hr.offboarding.view", "Просмотр увольнений", "Чек-листы увольнения"),
    ("hr.offboarding.create", "Запуск увольнения", "Начать процедуру увольнения"),
    ("hr.offboarding.update", "Ведение увольнения", "Пункты, отзыв доступов, передача задач, закрытие"),
    ("hr.offboarding.approve", "Утверждение увольнения", "Решения директора по увольнению"),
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
    "hr.positions.view": [DIRECTOR, DEPUTY, HEAD, HR_MANAGER],
    "hr.positions.create": [DIRECTOR, HR_MANAGER],
    "hr.positions.update": [DIRECTOR, HR_MANAGER],
    "hr.positions.archive": [DIRECTOR, HR_MANAGER],
    "hr.positions.approve": [DIRECTOR],
    "hr.positions.export": [DIRECTOR, HR_MANAGER],
    "hr.onboarding.view": [DIRECTOR, HEAD, EMPLOYEE, HR_MANAGER],
    "hr.onboarding.create": [DIRECTOR, HR_MANAGER],
    "hr.onboarding.update": [DIRECTOR, HEAD, HR_MANAGER],
    "hr.onboarding.archive": [DIRECTOR, HR_MANAGER],
    "hr.offboarding.view": [DIRECTOR, HR_MANAGER],
    "hr.offboarding.create": [DIRECTOR, HR_MANAGER],
    "hr.offboarding.update": [DIRECTOR, HR_MANAGER],
    "hr.offboarding.approve": [DIRECTOR],
}
# HR-менеджер видит справочник лиц и сотрудников, но не роли и не зарплаты.
DEFAULT_MATRIX["platform.identity.view"].append(HR_MANAGER)
