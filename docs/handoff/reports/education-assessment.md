# Отчёт: education, оценивание и учебные материалы (EDU-12, 14, 05, 15, 16)

Ветка `feat/education-assessment`. Полный pytest: 806 passed; ruff, format, makemigrations --check чистые.

## Сделано
- **EDU-12** контрольные точки с весами (сумма по группе <= 100%, пересдачи не считаются), статусы planned->held->grading->published (публикация только из grading), итоговая оценка только на сервере: `GET /groups/{id}/final-grades/`. Права `education.assessments.*`.
- **EDU-14** экзамены: ведомость допуска `GET/PUT /assessments/{id}/admission/` (минимум посещаемости курса `min_attendance_percent`, решение менеджера с причиной), балл недопущенному - 409 `not_admitted`; пересдача `POST /assessments/{id}/retake/` заменяет исходную оценку в итоге.
- **EDU-05** программы `/programs/` (состав курсов, `Group.program_id`, архив с проверкой открытых групп, `GET /programs/{id}/progress/?student=`).
- **EDU-15** задания `/assignments/` (+файлы), сдачи `/assignments/{id}/submit/` (multipart, вносит преподаватель), проверка `/submissions/{id}/review/` (return/accept), повторная сдача после возврата.
- **EDU-16** материалы `/learning-materials/` (файл или ссылка http/https, видимость + `available_from`, скачивание с аудитом). Материалы курса пишет только держатель `education.courses.manage` на уровне организации.
- Файлы идут через `apps.common.files.validate_upload` и `storage.UploadGuard`, второго механизма нет.
- Миграции: `education/0003,0004`, `accounts/0042`. Новые права `education.{assessments,exams,programs,assignments,learning_materials}.*`.

## Не сделано
- Портал студента, ClamAV (по заданию), уведомления студентам и опекунам (портала нет), PDF-ведомость, уведомление `exam_scheduled`.
- Допуск к экзамену по задолженности: открытый вопрос, финансы не трогал.
- Раздел контракта `docs/api-contract.md` для новых эндпоинтов НЕ написан (нужен §5c.2); сводка эндпоинтов выше.
- Не проверено: скачивание из реального MinIO (тесты на InMemoryStorage); нагрузка и число запросов в новых списках не мерили.

## Допущения
- Вес - процент итога; пропущенная оценка = 0; итог нормируется на сумму весов опубликованных точек.
- Посещаемость считается как (present+late)/(present+late+absent), excused не учитывается.
