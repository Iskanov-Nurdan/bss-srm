from rest_framework import serializers

from apps.directory.serializers import PersonWriteSerializer

from .models import CustomerStatus, LeadStatus, PipelineKind


class StageSerializer(serializers.Serializer):
    id = serializers.UUIDField(required=False)
    title = serializers.CharField(max_length=100)
    probability = serializers.IntegerField(required=False, min_value=0, max_value=100)
    is_won = serializers.BooleanField(required=False)
    is_lost = serializers.BooleanField(required=False)


class PipelineCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=150)
    kind = serializers.ChoiceField(choices=PipelineKind.values, required=False)
    branch_id = serializers.UUIDField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)
    stages = StageSerializer(many=True)


class PipelinePatchSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=150, required=False)
    is_active = serializers.BooleanField(required=False)
    stages = StageSerializer(many=True, required=False)


class LeadCreateSerializer(serializers.Serializer):
    branch_id = serializers.UUIDField()
    person_id = serializers.UUIDField(required=False)
    raw_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    raw_phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    raw_email = serializers.CharField(max_length=254, required=False, allow_blank=True)
    source = serializers.CharField(max_length=100)
    interest = serializers.CharField(max_length=255, required=False, allow_blank=True)
    owner_id = serializers.UUIDField(required=False)
    force = serializers.BooleanField(required=False, default=False)


class LeadPatchSerializer(serializers.Serializer):
    raw_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    raw_phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    raw_email = serializers.CharField(max_length=254, required=False, allow_blank=True)
    source = serializers.CharField(max_length=100, required=False)
    interest = serializers.CharField(max_length=255, required=False, allow_blank=True)
    owner_id = serializers.UUIDField(required=False)
    status = serializers.ChoiceField(choices=LeadStatus.values, required=False)
    disqualify_reason = serializers.CharField(max_length=255, required=False, allow_blank=True)
    force = serializers.BooleanField(required=False, default=False)


class LeadConvertSerializer(serializers.Serializer):
    pipeline_id = serializers.UUIDField(required=False, allow_null=True)
    person_id = serializers.UUIDField(required=False)
    counterparty_id = serializers.UUIDField(required=False)
    course_id = serializers.UUIDField(required=False, allow_null=True)
    title = serializers.CharField(max_length=255, required=False)
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, required=False, min_value=0)
    force = serializers.BooleanField(required=False, default=False)


class CustomerCreateSerializer(serializers.Serializer):
    counterparty_id = serializers.UUIDField()
    branch_id = serializers.UUIDField()
    owner_id = serializers.UUIDField(required=False)
    segment = serializers.CharField(max_length=64, required=False, allow_blank=True)
    since = serializers.DateField(required=False, allow_null=True)
    status = serializers.ChoiceField(choices=CustomerStatus.values, required=False)


class CustomerPatchSerializer(serializers.Serializer):
    owner_id = serializers.UUIDField(required=False, allow_null=True)
    segment = serializers.CharField(max_length=64, required=False, allow_blank=True)
    since = serializers.DateField(required=False, allow_null=True)
    status = serializers.ChoiceField(choices=CustomerStatus.values, required=False)


class ContactCreateSerializer(serializers.Serializer):
    customer_id = serializers.UUIDField()
    person_id = serializers.UUIDField(required=False)
    person = PersonWriteSerializer(required=False)
    role = serializers.CharField(max_length=100, required=False, allow_blank=True)
    is_primary = serializers.BooleanField(required=False, default=False)
    force = serializers.BooleanField(required=False, default=False)


class ContactPatchSerializer(serializers.Serializer):
    role = serializers.CharField(max_length=100, required=False, allow_blank=True)
    is_primary = serializers.BooleanField(required=False)


class DealCreateSerializer(serializers.Serializer):
    customer_id = serializers.UUIDField()
    pipeline_id = serializers.UUIDField(required=False, allow_null=True)
    title = serializers.CharField(max_length=255)
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, required=False, min_value=0)
    currency = serializers.ChoiceField(choices=["KGS"], required=False)
    owner_id = serializers.UUIDField(required=False)
    expected_close = serializers.DateField(required=False, allow_null=True)
    course_id = serializers.UUIDField(required=False, allow_null=True)
    student_person_id = serializers.UUIDField(required=False, allow_null=True)
    branch_id = serializers.UUIDField(required=False)


class DealPatchSerializer(serializers.Serializer):
    version = serializers.IntegerField(min_value=1)
    title = serializers.CharField(max_length=255, required=False)
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, required=False, min_value=0)
    currency = serializers.ChoiceField(choices=["KGS"], required=False)
    owner_id = serializers.UUIDField(required=False)
    expected_close = serializers.DateField(required=False, allow_null=True)
    course_id = serializers.UUIDField(required=False, allow_null=True)
    student_person_id = serializers.UUIDField(required=False, allow_null=True)


class DealMoveSerializer(serializers.Serializer):
    stage_id = serializers.UUIDField()
    version = serializers.IntegerField(min_value=1)


class DealWinSerializer(serializers.Serializer):
    version = serializers.IntegerField(min_value=1, required=False)
    group_id = serializers.UUIDField(required=False)


class DealLoseSerializer(serializers.Serializer):
    version = serializers.IntegerField(min_value=1, required=False)
    reason = serializers.CharField(max_length=255)
