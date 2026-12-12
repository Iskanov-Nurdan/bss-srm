from rest_framework import serializers

from .models import ContactKind


class ContactSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=ContactKind.values)
    value = serializers.CharField(max_length=254)
    is_primary = serializers.BooleanField(required=False, default=False)


class PersonWriteSerializer(serializers.Serializer):
    last_name = serializers.CharField(max_length=100)
    first_name = serializers.CharField(max_length=100)
    middle_name = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)
    birth_date = serializers.DateField(required=False, allow_null=True)
    contacts = ContactSerializer(many=True, required=False)
    force = serializers.BooleanField(required=False, default=False, write_only=True)


class PersonPatchSerializer(PersonWriteSerializer):
    last_name = serializers.CharField(max_length=100, required=False)
    first_name = serializers.CharField(max_length=100, required=False)


class MergeSerializer(serializers.Serializer):
    target_id = serializers.UUIDField()
