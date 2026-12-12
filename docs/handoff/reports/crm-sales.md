# Отчёт: контрагенты и продажи (backend)

Ветка `feat/crm-sales` (от `feat/bsc-one-foundation`), worktree `../crm-wt-ec`. Без push и слияний.

## Сделано
- **LEG-05 контрагенты** — `apps/legal`: `Counterparty` (таблица `directory_counterparty`, как в схеме БД), CRUD, поиск по названию и ИНН, уникальный ИНН среди неархивных (`409 inn_exists`), слияние с переносом ссылок через реестр `apps.legal.references`, аудит `counterparty.*`.
- **CRM-05 воронки** — `Pipeline`, `PipelineStage`: этапы, вероятности, ровно один выигрыш и один проигрыш, замена списка этапов через `PATCH`, `409 stage_in_use`, статистика и доля выигрышей в карточке.
- **CRM-01 лиды** — дубли по телефону (`409 possible_duplicate`, `force`), статусы, назначение, архив, конверсия одной транзакцией (Person + Counterparty + Customer + Deal), `409 already_converted`.
- **CRM-02 контакты клиентов** — контакт это `directory.Person`, основной контакт один на клиента, поиск дублей лиц.
- **CRM-03 клиенты** — клиент на контрагенте (один на контрагента), статусы, сегмент, ответственный, история сделок в карточке.
- **CRM-04 сделки** — номер `D-000001`, перенос по этапам с оптимистической блокировкой (`version`, `409 version_conflict`), `win` (идемпотентный) и `lose`. Выигрыш на обучение создаёт студента только через `apps.education.services.create_student`, повтор не создаёт второго; с `group_id` ещё и зачисление через `education.services.enroll`.
- Роль `sales_manager` (ранг 25), 29 новых разрешений (`legal.counterparties.*`, `crm.*`), миграция `accounts/0050` (зависит от `0012`).
- Ссылки на Person зарегистрированы: `Counterparty.person`, `Lead.person`, `CustomerContact.person`, `Deal.student_person`.
- Контракт: `docs/api-contract.md` §17.
- Тесты: 61 новый (`apps/legal/tests`, `apps/crm/tests`): успех, роли, чужой филиал (404), нет права (403), валидация, повтор, число запросов на списках.

## Не сделано
- `POST /public/leads/` (форма сайта): нужны решения владельца — подпись или ключ, привязка к филиалу, антиспам. Анонимный эндпоинт без этого не открывал.
- Уведомления `lead_assigned`, `deal_won`, `deal_stale`: типы живут в `apps/notifications` (вне моей зоны).
- Экспорт (`crm.*.export`): права заведены, эндпоинтов нет.
- Конверсия по этапам воронки в динамике: истории переходов сделки нет, есть лишь срез «сколько сделок на этапе» и доля выигрышей.
- Кроме `sales_manager`, роли `lawyer`, `accountant`, `chief_accountant`, `owner` из спецификаций не заводились.
- Связь с движком согласований CORE-04 (по заданию не нужна). Frontend не трогал.

## Известные красные тесты (4 из 615)
Жёсткие счётчики каталога в чужих тестах, которые я не менял (зона `apps/accounts`, `apps/audit`):
- `accounts/tests/test_auth.py::test_login_success_sets_cookies`: `== 36` прав у director, теперь 53;
- `accounts/tests/test_users.py::test_catalog_matches_db`: `len(PERMISSIONS) == 37`, теперь 64;
- `accounts/tests/test_users.py::test_roles_endpoints`: 8 ролей и 37 разрешений, теперь 9 и 64;
- `audit/tests/test_audit_search_common.py::test_every_audit_action_is_written_somewhere`: `len(OBJECT_TYPES) == 24`, теперь 30.
Нужна правка этих чисел при слиянии; параллельные ветки снова затронут те же строки.

## Не проверено
- Миграции на копии БД с данными (проверены только на чистой БД через тесты и `makemigrations --check`); `0050` необратима (`noop` назад), модели `legal` и `crm` откатываются штатно.
- Гонки при параллельном `win` и выдаче номера сделки (номер берётся по максимуму с повтором до 5 раз при конфликте; нагрузочных тестов нет).
- Регистр кириллицы в `icontains` на PostgreSQL alpine (локаль C): поиск без учёта регистра для кириллицы может не работать, тесты используют точный регистр.
- Frontend, E2E, UI QA, ревью другим агентом, `CURRENT_STATE.md` и `MODULE_STATUS.md` не обновлялись.

## Отклонения и решения
- `Customer.branch_id` добавлен (в схеме БД его нет), иначе «свой филиал» не выразить.
- `Deal.student_person_id` и `Deal.student_id` добавлены (кто учится и созданный студент).
- `sales_manager` получил `platform.identity.view|create`, `education.students.create`, `education.courses.view`, `education.enrollments.manage`, чтобы выигрыш сделки работал от его имени.
- Лид закрывается статусами `converted` и `disqualified`; из `new` можно сразу в `qualified`.
- Проверка тестов: `ruff check`, `ruff format --check`, `makemigrations --check` зелёные; `pytest`: 611 прошли, 4 красных из списка выше.
