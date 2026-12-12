import re

from rest_framework import serializers

from apps.directory.serializers import PersonWriteSerializer

from .models import CounterpartyKind


def validate_inn(value):
    if value and not re.fullmatch(r"\d{10,14}", value.strip()):
        raise serializers.ValidationError("ИНН - от 10 до 14 цифр.")
    return value


class CounterpartyCreateSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=CounterpartyKind.values)
    name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    legal_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    inn = serializers.CharField(max_length=14, required=False, allow_blank=True, allow_null=True)
    address = serializers.CharField(max_length=255, required=False, allow_blank=True)
    bank_details = serializers.DictField(required=False)
    is_supplier = serializers.BooleanField(required=False)
    is_customer = serializers.BooleanField(required=False)
    person_id = serializers.UUIDField(required=False)
    person = PersonWriteSerializer(required=False)
    force = serializers.BooleanField(required=False, default=False)

    def validate_inn(self, value):
        return validate_inn(value)


class CounterpartyPatchSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255, required=False)
    legal_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    inn = serializers.CharField(max_length=14, required=False, allow_blank=True, allow_null=True)
    address = serializers.CharField(max_length=255, required=False, allow_blank=True)
    bank_details = serializers.DictField(required=False)
    is_supplier = serializers.BooleanField(required=False)
    is_customer = serializers.BooleanField(required=False)
    is_active = serializers.BooleanField(required=False)

    def validate_inn(self, value):
        return validate_inn(value)


class CounterpartyMergeSerializer(serializers.Serializer):
    target_id = serializers.UUIDField()
    force = serializers.BooleanField(required=False, default=False)
