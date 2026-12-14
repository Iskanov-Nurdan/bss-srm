from rest_framework import serializers

from .models import AssigneeKind, ChecklistKind, ItemAction


class PositionCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=150)
    company_id = serializers.UUIDField(required=False, allow_null=True)
    department_id = serializers.UUIDField(required=False, allow_null=True)
    headcount = serializers.IntegerField(min_value=1, max_value=1000, required=False, default=1)
    note = serializers.CharField(max_length=500, required=False, allow_blank=True)


class PositionPatchSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=150, required=False)
    headcount = serializers.IntegerField(min_value=1, max_value=1000, required=False)
    note = serializers.CharField(max_length=500, required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)


class PositionAssignSerializer(serializers.Serializer):
    user_id = serializers.UUIDField()


class TemplateItemSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    assignee_kind = serializers.ChoiceField(choices=AssigneeKind.values, required=False)
    is_blocking = serializers.BooleanField(required=False)
    action = serializers.ChoiceField(
        choices=[c for c in ItemAction.values if c], required=False, allow_blank=True
    )
    due_offset_days = serializers.IntegerField(min_value=0, max_value=365, required=False)


class TemplateCreateSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=ChecklistKind.values)
    title = serializers.CharField(max_length=150)
    department_id = serializers.UUIDField(required=False, allow_null=True)
    items = TemplateItemSerializer(many=True)


class TemplatePatchSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=150, required=False)
    department_id = serializers.UUIDField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)
    items = TemplateItemSerializer(many=True, required=False)


class RunCreateSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=ChecklistKind.values)
    user_id = serializers.UUIDField()
    template_id = serializers.UUIDField(required=False, allow_null=True)
    starts_on = serializers.DateField(required=False)
    ends_on = serializers.DateField(required=False, allow_null=True)
    handover_to_id = serializers.UUIDField(required=False, allow_null=True)
    note = serializers.CharField(max_length=500, required=False, allow_blank=True)


class RunPatchSerializer(serializers.Serializer):
    ends_on = serializers.DateField(required=False, allow_null=True)
    handover_to_id = serializers.UUIDField(required=False, allow_null=True)
    note = serializers.CharField(max_length=500, required=False, allow_blank=True)


class ItemCompleteSerializer(serializers.Serializer):
    note = serializers.CharField(max_length=500, required=False, allow_blank=True)
