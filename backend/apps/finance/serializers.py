from rest_framework import serializers

from .models import AccountKind, Direction, PaymentMethod


class AccountCreateSerializer(serializers.Serializer):
    company_id = serializers.UUIDField()
    branch_id = serializers.UUIDField(required=False, allow_null=True)
    kind = serializers.ChoiceField(choices=AccountKind.values)
    name = serializers.CharField(max_length=150)
    number = serializers.CharField(max_length=64, required=False, allow_blank=True)
    opening_balance = serializers.CharField(required=False)


class AccountPatchSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, required=False)
    number = serializers.CharField(max_length=64, required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)
    opening_balance = serializers.CharField(required=False)


class CategoryCreateSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=32)
    title = serializers.CharField(max_length=150)
    direction = serializers.ChoiceField(choices=["income", "expense"])
    parent_id = serializers.UUIDField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)


class CategoryPatchSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=32, required=False)
    title = serializers.CharField(max_length=150, required=False)
    parent_id = serializers.UUIDField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)


class TransactionCreateSerializer(serializers.Serializer):
    account_id = serializers.UUIDField()
    direction = serializers.ChoiceField(choices=Direction.values)
    amount = serializers.CharField()
    occurred_on = serializers.DateField()
    category_id = serializers.UUIDField(required=False, allow_null=True)
    description = serializers.CharField(max_length=500, required=False, allow_blank=True)


class TransactionPatchSerializer(serializers.Serializer):
    direction = serializers.ChoiceField(choices=Direction.values, required=False)
    amount = serializers.CharField(required=False)
    occurred_on = serializers.DateField(required=False)
    category_id = serializers.UUIDField(required=False, allow_null=True)
    description = serializers.CharField(max_length=500, required=False, allow_blank=True)


class TransferSerializer(serializers.Serializer):
    from_account_id = serializers.UUIDField()
    to_account_id = serializers.UUIDField()
    amount = serializers.CharField()
    occurred_on = serializers.DateField()
    description = serializers.CharField(max_length=500, required=False, allow_blank=True)


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class LineSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    quantity = serializers.CharField(required=False)
    unit_price = serializers.CharField()
    discount = serializers.CharField(required=False)
    category_id = serializers.UUIDField(required=False, allow_null=True)


class InvoiceCreateSerializer(serializers.Serializer):
    company_id = serializers.UUIDField()
    branch_id = serializers.UUIDField(required=False, allow_null=True)
    direction = serializers.ChoiceField(choices=["outgoing", "incoming"], required=False)
    person_id = serializers.UUIDField(required=False, allow_null=True)
    party_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    student_id = serializers.UUIDField(required=False, allow_null=True)
    due_on = serializers.DateField()
    lines = LineSerializer(many=True)


class InvoicePatchSerializer(serializers.Serializer):
    person_id = serializers.UUIDField(required=False, allow_null=True)
    party_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    due_on = serializers.DateField(required=False)
    lines = LineSerializer(many=True, required=False)


class AllocationSerializer(serializers.Serializer):
    invoice_id = serializers.UUIDField()
    amount = serializers.CharField()


class PaymentCreateSerializer(serializers.Serializer):
    account_id = serializers.UUIDField()
    direction = serializers.ChoiceField(choices=["incoming", "outgoing"])
    method = serializers.ChoiceField(choices=PaymentMethod.values)
    amount = serializers.CharField()
    paid_at = serializers.DateTimeField(required=False)
    payer_id = serializers.UUIDField(required=False, allow_null=True)
    payer_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    external_ref = serializers.CharField(max_length=128, required=False, allow_blank=True)
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True)


class PaymentPatchSerializer(serializers.Serializer):
    method = serializers.ChoiceField(choices=PaymentMethod.values, required=False)
    amount = serializers.CharField(required=False)
    paid_at = serializers.DateTimeField(required=False)
    payer_id = serializers.UUIDField(required=False, allow_null=True)
    payer_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True)


class PaymentPostSerializer(serializers.Serializer):
    category_id = serializers.UUIDField(required=False, allow_null=True)
    allocations = AllocationSerializer(many=True, required=False)


class AllocateSerializer(serializers.Serializer):
    allocations = AllocationSerializer(many=True)


class ScheduleSerializer(serializers.Serializer):
    installments = serializers.IntegerField(min_value=1, max_value=12)
    first_due_on = serializers.DateField()


class RefundCreateSerializer(serializers.Serializer):
    enrollment_id = serializers.UUIDField()
    payment_id = serializers.UUIDField()
    reason = serializers.CharField(max_length=500)
    amount = serializers.CharField(required=False)


class RefundPaySerializer(serializers.Serializer):
    account_id = serializers.UUIDField()
    method = serializers.ChoiceField(choices=PaymentMethod.values)
    category_id = serializers.UUIDField(required=False, allow_null=True)


class DiscountCreateSerializer(serializers.Serializer):
    enrollment_id = serializers.UUIDField()
    kind = serializers.ChoiceField(choices=["percent", "amount"])
    value = serializers.CharField()
    reason = serializers.CharField(max_length=500)
    valid_from = serializers.DateField(required=False, allow_null=True)
    valid_to = serializers.DateField(required=False, allow_null=True)
