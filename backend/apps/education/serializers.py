from decimal import Decimal

from rest_framework import serializers

from apps.directory.serializers import PersonWriteSerializer

from .models import (
    AssessmentKind,
    AttendanceStatus,
    GroupStatus,
    GuardianRelation,
    RoomKind,
    StudentStatus,
    TeacherKind,
)


class StudentCreateSerializer(serializers.Serializer):
    branch_id = serializers.UUIDField()
    person_id = serializers.UUIDField(required=False)
    person = PersonWriteSerializer(required=False)
    source = serializers.CharField(max_length=150, required=False, allow_blank=True)
    note = serializers.CharField(required=False, allow_blank=True)
    force = serializers.BooleanField(required=False, default=False)


class StudentPatchSerializer(serializers.Serializer):
    branch_id = serializers.UUIDField(required=False)
    source = serializers.CharField(max_length=150, required=False, allow_blank=True)
    note = serializers.CharField(required=False, allow_blank=True)


class StudentTransitionSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=StudentStatus.values)
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class CourseSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True)
    duration_hours = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    base_price = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, min_value=0)
    is_active = serializers.BooleanField(required=False)
    min_attendance_percent = serializers.IntegerField(
        required=False, allow_null=True, min_value=0, max_value=100
    )


class GroupCreateSerializer(serializers.Serializer):
    course_id = serializers.UUIDField()
    branch_id = serializers.UUIDField()
    name = serializers.CharField(max_length=150)
    capacity = serializers.IntegerField(required=False, min_value=1)
    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)
    curator_id = serializers.UUIDField(required=False, allow_null=True)
    program_id = serializers.UUIDField(required=False, allow_null=True)


class GroupPatchSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, required=False)
    capacity = serializers.IntegerField(required=False, min_value=1)
    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)
    curator_id = serializers.UUIDField(required=False, allow_null=True)
    program_id = serializers.UUIDField(required=False, allow_null=True)


class GroupTransitionSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=GroupStatus.values)


class EnrollmentCreateSerializer(serializers.Serializer):
    student_id = serializers.UUIDField()
    group_id = serializers.UUIDField()
    start_date = serializers.DateField(required=False)
    price = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, min_value=0)
    note = serializers.CharField(max_length=500, required=False, allow_blank=True)


class EnrollmentCloseSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["completed", "dropped"])


# ------------------------------------------------------------------ преподаватели, представители, аудитории
class _PersonRef(serializers.Serializer):
    person_id = serializers.UUIDField(required=False)
    person = PersonWriteSerializer(required=False)
    force = serializers.BooleanField(required=False, default=False)


class TeacherCreateSerializer(_PersonRef):
    kind = serializers.ChoiceField(choices=TeacherKind.values, required=False)
    qualification = serializers.CharField(max_length=255, required=False, allow_blank=True)
    employee_id = serializers.UUIDField(required=False, allow_null=True)


class TeacherPatchSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=TeacherKind.values, required=False)
    qualification = serializers.CharField(max_length=255, required=False, allow_blank=True)
    employee_id = serializers.UUIDField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)


class GuardianCreateSerializer(_PersonRef):
    pass


class _LinkFields(serializers.Serializer):
    relation = serializers.ChoiceField(choices=GuardianRelation.values, required=False)
    is_primary = serializers.BooleanField(required=False)
    can_pay = serializers.BooleanField(required=False)
    can_view_grades = serializers.BooleanField(required=False)
    consent_document_id = serializers.UUIDField(required=False, allow_null=True)


class GuardianLinkCreateSerializer(_LinkFields):
    guardian_id = serializers.UUIDField()
    student_id = serializers.UUIDField()


class GuardianLinkPatchSerializer(_LinkFields):
    pass


class RoomCreateSerializer(serializers.Serializer):
    branch_id = serializers.UUIDField()
    name = serializers.CharField(max_length=100)
    kind = serializers.ChoiceField(choices=RoomKind.values, required=False)
    capacity = serializers.IntegerField(min_value=1, required=False)
    equipment = serializers.JSONField(required=False, allow_null=True)


class RoomPatchSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100, required=False)
    kind = serializers.ChoiceField(choices=RoomKind.values, required=False)
    capacity = serializers.IntegerField(min_value=1, required=False)
    equipment = serializers.JSONField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)


# ------------------------------------------------------------------ расписание и занятия
class ScheduleCreateSerializer(serializers.Serializer):
    group_id = serializers.UUIDField()
    weekday = serializers.IntegerField(min_value=0, max_value=6)
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    room_id = serializers.UUIDField(required=False, allow_null=True)
    teacher_id = serializers.UUIDField()
    valid_from = serializers.DateField(required=False)
    valid_to = serializers.DateField(required=False, allow_null=True)


class SchedulePatchSerializer(serializers.Serializer):
    weekday = serializers.IntegerField(min_value=0, max_value=6, required=False)
    start_time = serializers.TimeField(required=False)
    end_time = serializers.TimeField(required=False)
    room_id = serializers.UUIDField(required=False, allow_null=True)
    teacher_id = serializers.UUIDField(required=False)
    valid_from = serializers.DateField(required=False)
    valid_to = serializers.DateField(required=False, allow_null=True)


class GenerateLessonsSerializer(serializers.Serializer):
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)


class LessonCreateSerializer(serializers.Serializer):
    group_id = serializers.UUIDField()
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    teacher_id = serializers.UUIDField()
    room_id = serializers.UUIDField(required=False, allow_null=True)
    topic = serializers.CharField(max_length=255, required=False, allow_blank=True)


class LessonPatchSerializer(serializers.Serializer):
    topic = serializers.CharField(max_length=255, required=False, allow_blank=True)
    room_id = serializers.UUIDField(required=False, allow_null=True)
    teacher_id = serializers.UUIDField(required=False)


class LessonHoldSerializer(serializers.Serializer):
    topic = serializers.CharField(max_length=255, required=False, allow_blank=True)


class LessonCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255)


class LessonRescheduleSerializer(serializers.Serializer):
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    room_id = serializers.UUIDField(required=False, allow_null=True)
    teacher_id = serializers.UUIDField(required=False)
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True)


class AttendanceRecordSerializer(serializers.Serializer):
    enrollment_id = serializers.UUIDField()
    status = serializers.ChoiceField(choices=AttendanceStatus.values)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True)


class AttendanceBulkSerializer(serializers.Serializer):
    records = AttendanceRecordSerializer(many=True, allow_empty=False, max_length=200)


class AttendanceCreateSerializer(AttendanceRecordSerializer):
    lesson_id = serializers.UUIDField()


class AttendancePatchSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=AttendanceStatus.values, required=False)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True)


# ------------------------------------------------------------------ контрольные точки и оценки
class AssessmentCreateSerializer(serializers.Serializer):
    group_id = serializers.UUIDField()
    title = serializers.CharField(max_length=255)
    kind = serializers.ChoiceField(choices=AssessmentKind.values, required=False)
    max_score = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=Decimal("0.001"), required=False
    )
    weight = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=0, max_value=100, required=False
    )
    held_at = serializers.DateTimeField(required=False, allow_null=True)


class AssessmentPatchSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255, required=False)
    kind = serializers.ChoiceField(choices=AssessmentKind.values, required=False)
    max_score = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=Decimal("0.001"), required=False
    )
    weight = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=0, max_value=100, required=False
    )
    held_at = serializers.DateTimeField(required=False, allow_null=True)


class GradeItemSerializer(serializers.Serializer):
    enrollment_id = serializers.UUIDField()
    score = serializers.DecimalField(max_digits=12, decimal_places=3, required=False, allow_null=True)
    mark = serializers.CharField(max_length=8, required=False, allow_blank=True)
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True)
    lock_version = serializers.IntegerField(min_value=1, required=False)
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True)


class GradesBulkSerializer(serializers.Serializer):
    grades = GradeItemSerializer(many=True, allow_empty=False, max_length=200)


class GradeCreateSerializer(GradeItemSerializer):
    assessment_id = serializers.UUIDField()


class GradePatchSerializer(serializers.Serializer):
    score = serializers.DecimalField(max_digits=12, decimal_places=3, required=False, allow_null=True)
    mark = serializers.CharField(max_length=8, required=False, allow_blank=True)
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True)
    lock_version = serializers.IntegerField(min_value=1)
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True)


class AssessmentTransitionSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["held", "grading"])


class AdmissionItemSerializer(serializers.Serializer):
    enrollment_id = serializers.UUIDField()
    admitted = serializers.BooleanField()
    reason = serializers.CharField(max_length=500)


class AdmissionDecisionSerializer(serializers.Serializer):
    overrides = AdmissionItemSerializer(many=True, allow_empty=False, max_length=200)


class RetakeSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255, required=False)
    held_at = serializers.DateTimeField(required=False, allow_null=True)


class ProgramCourseSerializer(serializers.Serializer):
    course_id = serializers.UUIDField()
    is_required = serializers.BooleanField(required=False, default=True)

    def validate(self, attrs):
        # при PATCH вложенный сериализатор тоже partial: обязательность проверяем сами
        if "course_id" not in attrs:
            raise serializers.ValidationError({"course_id": ["Обязательное поле."]})
        return attrs


class ProgramCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True)
    duration_hours = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    completion_rules = serializers.CharField(required=False, allow_blank=True)
    courses = ProgramCourseSerializer(many=True, required=False, max_length=50)


class ProgramPatchSerializer(ProgramCreateSerializer):
    name = serializers.CharField(max_length=200, required=False)
    is_active = serializers.BooleanField(required=False)


class AssignmentCreateSerializer(serializers.Serializer):
    group_id = serializers.UUIDField()
    lesson_id = serializers.UUIDField(required=False, allow_null=True)
    title = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, allow_blank=True)
    due_at = serializers.DateTimeField(required=False, allow_null=True)
    max_score = serializers.DecimalField(
        max_digits=12, decimal_places=3, min_value=0, required=False, allow_null=True
    )


class AssignmentPatchSerializer(AssignmentCreateSerializer):
    group_id = None
    title = serializers.CharField(max_length=255, required=False)


class SubmitSerializer(serializers.Serializer):
    enrollment_id = serializers.UUIDField()
    text = serializers.CharField(required=False, allow_blank=True, max_length=20000)


class ReviewSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["return", "accept"])
    feedback = serializers.CharField(required=False, allow_blank=True, max_length=5000)
    score = serializers.DecimalField(max_digits=12, decimal_places=3, required=False, allow_null=True)


class MaterialCreateSerializer(serializers.Serializer):
    group_id = serializers.UUIDField(required=False, allow_null=True)
    course_id = serializers.UUIDField(required=False, allow_null=True)
    title = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, allow_blank=True)
    kind = serializers.ChoiceField(choices=["file", "link"])
    url = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    is_visible = serializers.BooleanField(required=False)
    available_from = serializers.DateTimeField(required=False, allow_null=True)

    def validate(self, attrs):
        if bool(attrs.get("group_id")) == bool(attrs.get("course_id")):
            raise serializers.ValidationError({"group_id": "Укажите либо группу, либо курс."})
        return attrs


class MaterialPatchSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    url = serializers.CharField(max_length=1000, required=False)
    is_visible = serializers.BooleanField(required=False)
    available_from = serializers.DateTimeField(required=False, allow_null=True)
