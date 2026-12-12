from rest_framework import serializers

from apps.directory.serializers import PersonWriteSerializer

from .models import GroupStatus, StudentStatus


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


class GroupCreateSerializer(serializers.Serializer):
    course_id = serializers.UUIDField()
    branch_id = serializers.UUIDField()
    name = serializers.CharField(max_length=150)
    capacity = serializers.IntegerField(required=False, min_value=1)
    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)


class GroupPatchSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, required=False)
    capacity = serializers.IntegerField(required=False, min_value=1)
    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)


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
