"""Обучение: студент, курс, группа, зачисление (docs/modules/education)."""

import uuid

from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeBoundary, RangeOperators
from django.db import models
from django.db.models import Func

from apps.common.models import ImmutableModel, SoftDeleteManager, SoftDeleteModel, TimeStampedModel


class TsTzRange(Func):
    function = "TSTZRANGE"
    output_field = DateTimeRangeField()


class _Base(TimeStampedModel, SoftDeleteModel):
    objects = SoftDeleteManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True
        base_manager_name = "all_objects"


class StudentStatus(models.TextChoices):
    APPLICANT = "applicant", "Абитуриент"
    ACTIVE = "active", "Учится"
    PAUSED = "paused", "Пауза"
    GRADUATED = "graduated", "Выпускник"
    EXPELLED = "expelled", "Отчислен"
    ARCHIVED = "archived", "Архив"


class Student(_Base):
    """Обучающийся. Одно лицо - один студент; ФИО и контакты хранит Person."""

    person = models.OneToOneField("directory.Person", on_delete=models.PROTECT, related_name="student")
    branch = models.ForeignKey("organizations.Branch", on_delete=models.PROTECT, related_name="students")
    status = models.CharField(max_length=12, choices=StudentStatus.choices, default=StudentStatus.APPLICANT)
    source = models.CharField(max_length=150, blank=True, default="")
    note = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta(_Base.Meta):
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["branch", "status"], name="student_branch_status_idx")]

    def __str__(self):
        return str(self.person)


class StudentStatusHistory(TimeStampedModel):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="history")
    from_status = models.CharField(max_length=12, blank=True, default="")
    to_status = models.CharField(max_length=12)
    reason = models.CharField(max_length=500, blank=True, default="")
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["created_at"]


class Course(_Base):
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    duration_hours = models.PositiveIntegerField(null=True, blank=True)
    base_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)  # KGS
    is_active = models.BooleanField(default=True)

    class Meta(_Base.Meta):
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(condition=models.Q(base_price__gte=0), name="course_price_not_negative"),
            models.UniqueConstraint(
                fields=["name"], condition=models.Q(is_deleted=False), name="uniq_course_name_alive"
            ),
        ]

    def __str__(self):
        return self.name


class GroupStatus(models.TextChoices):
    PLANNED = "planned", "Набор"
    ACTIVE = "active", "Идёт обучение"
    FINISHED = "finished", "Завершена"
    CANCELLED = "cancelled", "Отменена"


class Group(_Base):
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name="groups")
    branch = models.ForeignKey("organizations.Branch", on_delete=models.PROTECT, related_name="groups")
    name = models.CharField(max_length=150)
    capacity = models.PositiveIntegerField(default=15)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=GroupStatus.choices, default=GroupStatus.PLANNED)
    curator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="curated_groups",
    )

    class Meta(_Base.Meta):
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(condition=models.Q(capacity__gte=1), name="group_capacity_positive"),
            models.CheckConstraint(
                condition=models.Q(end_date__isnull=True)
                | models.Q(start_date__isnull=True)
                | models.Q(end_date__gte=models.F("start_date")),
                name="group_dates_ordered",
            ),
            models.UniqueConstraint(
                fields=["branch", "name"], condition=models.Q(is_deleted=False), name="uniq_group_name_branch"
            ),
        ]
        indexes = [models.Index(fields=["branch", "status"], name="group_branch_status_idx")]

    def __str__(self):
        return self.name


class EnrollmentStatus(models.TextChoices):
    ACTIVE = "active", "Учится"
    COMPLETED = "completed", "Завершил"
    DROPPED = "dropped", "Отчислен"


class Enrollment(_Base):
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name="enrollments")
    group = models.ForeignKey(Group, on_delete=models.PROTECT, related_name="enrollments")
    status = models.CharField(
        max_length=10, choices=EnrollmentStatus.choices, default=EnrollmentStatus.ACTIVE
    )
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    price = models.DecimalField(max_digits=12, decimal_places=2)  # KGS, фиксируется при зачислении
    note = models.CharField(max_length=500, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta(_Base.Meta):
        ordering = ["-start_date", "-created_at"]
        constraints = [
            models.CheckConstraint(condition=models.Q(price__gte=0), name="enrollment_price_not_negative"),
            # один студент не может дважды учиться в одной группе одновременно
            models.UniqueConstraint(
                fields=["student", "group"],
                condition=models.Q(status="active", is_deleted=False),
                name="uniq_active_enrollment",
            ),
        ]
        indexes = [models.Index(fields=["group", "status"], name="enrollment_group_status_idx")]


# ================================================================== преподаватели, представители, аудитории
class TeacherKind(models.TextChoices):
    STAFF = "staff", "Штатный"
    CONTRACTOR = "contractor", "Внешний"


class Teacher(_Base):
    """Преподавательский профиль. ФИО и контакты - в Person; учётная запись (если есть) - employee."""

    person = models.OneToOneField("directory.Person", on_delete=models.PROTECT, related_name="teacher")
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="teacher_profiles",
    )
    kind = models.CharField(max_length=12, choices=TeacherKind.choices, default=TeacherKind.STAFF)
    qualification = models.CharField(max_length=255, blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta(_Base.Meta):
        ordering = ["person__last_name", "person__first_name", "id"]
        constraints = [
            # одна учётная запись - один профиль преподавателя
            models.UniqueConstraint(
                fields=["employee"],
                condition=models.Q(is_deleted=False, employee__isnull=False),
                name="uniq_teacher_employee_alive",
            )
        ]

    def __str__(self):
        return str(self.person)


class Guardian(_Base):
    """Законный представитель. Один человек - один представитель (связи с детьми в GuardianLink)."""

    person = models.OneToOneField("directory.Person", on_delete=models.PROTECT, related_name="guardian")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta(_Base.Meta):
        ordering = ["-created_at"]

    def __str__(self):
        return str(self.person)


class GuardianRelation(models.TextChoices):
    MOTHER = "mother", "Мать"
    FATHER = "father", "Отец"
    GUARDIAN = "guardian", "Опекун"
    OTHER = "other", "Другое"


class GuardianLink(_Base):
    guardian = models.ForeignKey(Guardian, on_delete=models.PROTECT, related_name="links")
    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name="guardian_links")
    relation = models.CharField(
        max_length=10, choices=GuardianRelation.choices, default=GuardianRelation.OTHER
    )
    is_primary = models.BooleanField(default=False)
    can_pay = models.BooleanField(default=False)
    can_view_grades = models.BooleanField(default=True)
    consent_document = models.ForeignKey(
        "documents.Document", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta(_Base.Meta):
        ordering = ["-is_primary", "created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["guardian", "student"],
                condition=models.Q(is_deleted=False),
                name="uniq_guardian_student",
            ),
            # не больше одного основного представителя у студента
            models.UniqueConstraint(
                fields=["student"],
                condition=models.Q(is_primary=True, is_deleted=False),
                name="uniq_primary_guardian_student",
            ),
        ]


class RoomKind(models.TextChoices):
    CLASSROOM = "classroom", "Аудитория"
    MEETING = "meeting", "Переговорная"
    LAB = "lab", "Лаборатория"
    OFFICE = "office", "Кабинет"
    OTHER = "other", "Другое"


class Room(_Base):
    branch = models.ForeignKey("organizations.Branch", on_delete=models.PROTECT, related_name="rooms")
    name = models.CharField(max_length=100)
    kind = models.CharField(max_length=10, choices=RoomKind.choices, default=RoomKind.CLASSROOM)
    capacity = models.PositiveIntegerField(default=10)
    equipment = models.JSONField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta(_Base.Meta):
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(condition=models.Q(capacity__gte=1), name="room_capacity_positive"),
            models.UniqueConstraint(
                fields=["branch", "name"], condition=models.Q(is_deleted=False), name="uniq_room_name_branch"
            ),
        ]

    def __str__(self):
        return self.name


# ================================================================== расписание и занятия
class LessonSchedule(_Base):
    """Регулярное правило группы: день недели, время, аудитория, преподаватель. Не рабочий график сотрудника."""

    group = models.ForeignKey(Group, on_delete=models.PROTECT, related_name="schedules")
    weekday = models.PositiveSmallIntegerField()  # 0 - понедельник
    start_time = models.TimeField()
    end_time = models.TimeField()
    room = models.ForeignKey(Room, null=True, blank=True, on_delete=models.PROTECT, related_name="schedules")
    teacher = models.ForeignKey(
        Teacher, null=True, blank=True, on_delete=models.PROTECT, related_name="schedules"
    )
    valid_from = models.DateField()
    valid_to = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta(_Base.Meta):
        ordering = ["weekday", "start_time"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_time__gt=models.F("start_time")), name="lsch_time_ordered"
            ),
            models.CheckConstraint(
                condition=models.Q(weekday__gte=0, weekday__lte=6), name="lsch_weekday_range"
            ),
            models.CheckConstraint(
                condition=models.Q(valid_to__isnull=True) | models.Q(valid_to__gte=models.F("valid_from")),
                name="lsch_valid_ordered",
            ),
        ]


class LessonStatus(models.TextChoices):
    PLANNED = "planned", "Запланировано"
    HELD = "held", "Проведено"
    CANCELLED = "cancelled", "Отменено"
    RESCHEDULED = "rescheduled", "Перенесено"


def _no_overlap(field):
    """Пересечения по времени запрещает сама БД (параллельные запросы); NULL в `field` не пересекается."""
    return ExclusionConstraint(
        name=f"lesson_{field}_no_overlap",
        expressions=[
            (TsTzRange("starts_at", "ends_at", RangeBoundary()), RangeOperators.OVERLAPS),
            (field, RangeOperators.EQUAL),
        ],
        condition=models.Q(status__in=["planned", "held"], is_deleted=False),
    )


class Lesson(_Base):
    group = models.ForeignKey(Group, on_delete=models.PROTECT, related_name="lessons")
    schedule = models.ForeignKey(
        LessonSchedule, null=True, blank=True, on_delete=models.PROTECT, related_name="lessons"
    )
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    room = models.ForeignKey(Room, null=True, blank=True, on_delete=models.PROTECT, related_name="lessons")
    teacher = models.ForeignKey(Teacher, on_delete=models.PROTECT, related_name="lessons")
    substitute_for = models.ForeignKey(
        Teacher, null=True, blank=True, on_delete=models.PROTECT, related_name="substituted_lessons"
    )
    topic = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(max_length=12, choices=LessonStatus.choices, default=LessonStatus.PLANNED)
    cancel_reason = models.CharField(max_length=255, blank=True, default="")
    rescheduled_from = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="rescheduled_to"
    )
    held_at = models.DateTimeField(null=True, blank=True)  # факт проведения (для оплаты преподавателя)
    held_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta(_Base.Meta):
        ordering = ["starts_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F("starts_at")), name="lesson_time_ordered"
            ),
            models.UniqueConstraint(
                fields=["schedule", "starts_at"],
                condition=models.Q(is_deleted=False, schedule__isnull=False),
                name="uniq_lesson_schedule_start",
            ),
            _no_overlap("teacher"),
            _no_overlap("room"),
            _no_overlap("group"),
        ]
        indexes = [
            models.Index(fields=["group", "starts_at"], name="lesson_group_start_idx"),
            models.Index(fields=["teacher", "starts_at"], name="lesson_teacher_start_idx"),
        ]


class AttendanceStatus(models.TextChoices):
    PRESENT = "present", "Присутствовал"
    LATE = "late", "Опоздал"
    ABSENT = "absent", "Отсутствовал"
    EXCUSED = "excused", "Уважительная причина"


class LessonAttendance(TimeStampedModel):
    """Посещаемость студента на занятии. Не путать с timekeeping.Attendance (отметки сотрудников)."""

    lesson = models.ForeignKey(Lesson, on_delete=models.PROTECT, related_name="attendance")
    enrollment = models.ForeignKey(Enrollment, on_delete=models.PROTECT, related_name="lesson_attendance")
    status = models.CharField(max_length=10, choices=AttendanceStatus.choices)
    note = models.CharField(max_length=255, blank=True, default="")
    marked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    marked_at = models.DateTimeField()

    class Meta:
        ordering = ["lesson_id", "enrollment_id"]
        constraints = [
            models.UniqueConstraint(fields=["lesson", "enrollment"], name="uniq_attendance_lesson_enrollment")
        ]


# ================================================================== контрольные точки и оценки
class AssessmentKind(models.TextChoices):
    QUIZ = "quiz", "Опрос"
    TEST = "test", "Тест"
    MIDTERM = "midterm", "Срез"
    EXAM = "exam", "Экзамен"
    FINAL = "final", "Итоговая"
    PRACTICE = "practice", "Практика"


class AssessmentStatus(models.TextChoices):
    PLANNED = "planned", "Запланирована"
    HELD = "held", "Проведена"
    GRADING = "grading", "Проверка"
    PUBLISHED = "published", "Результаты опубликованы"


class Assessment(_Base):
    """Минимальная контрольная точка для оценок (расширяется модулем EDU-12)."""

    group = models.ForeignKey(Group, on_delete=models.PROTECT, related_name="assessments")
    kind = models.CharField(max_length=10, choices=AssessmentKind.choices, default=AssessmentKind.TEST)
    title = models.CharField(max_length=255)
    max_score = models.DecimalField(max_digits=12, decimal_places=3, default=100)
    weight = models.DecimalField(max_digits=12, decimal_places=3, default=1)
    held_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=10, choices=AssessmentStatus.choices, default=AssessmentStatus.PLANNED
    )
    published_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta(_Base.Meta):
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=models.Q(max_score__gt=0), name="assessment_max_positive"),
            models.CheckConstraint(condition=models.Q(weight__gte=0), name="assessment_weight_not_negative"),
        ]


class Grade(TimeStampedModel):
    assessment = models.ForeignKey(Assessment, on_delete=models.PROTECT, related_name="grades")
    enrollment = models.ForeignKey(Enrollment, on_delete=models.PROTECT, related_name="grades")
    score = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    mark = models.CharField(max_length=8, blank=True, default="")
    comment = models.CharField(max_length=500, blank=True, default="")
    graded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    lock_version = models.PositiveIntegerField(default=1)  # оптимистичная блокировка

    class Meta:
        ordering = ["assessment_id", "enrollment_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["assessment", "enrollment"], name="uniq_grade_assessment_enrollment"
            )
        ]


class GradeHistory(ImmutableModel):
    """Неизменяемая история оценки: триггер PostgreSQL + QuerySet + модель."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    grade = models.ForeignKey(Grade, on_delete=models.PROTECT, related_name="history")
    old_score = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    new_score = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    old_mark = models.CharField(max_length=8, blank=True, default="")
    new_mark = models.CharField(max_length=8, blank=True, default="")
    reason = models.CharField(max_length=500, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at", "id"]
