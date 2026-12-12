"""Обучение: студент, курс, группа, зачисление (docs/modules/education)."""

from django.conf import settings
from django.db import models

from apps.common.models import SoftDeleteManager, SoftDeleteModel, TimeStampedModel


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
