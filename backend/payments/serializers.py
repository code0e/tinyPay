import re

from rest_framework import serializers

from payments.amounts import is_allowed_amount
from payments.models import PaymentMethod, Transaction

NIGERIAN_PHONE_PATTERN = re.compile(
    r"^(?:(?:\+234|234)[789]\d{9}|0[789]\d{9})$"
)

CREATE_FIELDS = {"name", "email", "phone", "amount_kobo", "payment_method"}

METHOD_ALIASES = {
    "CARD": PaymentMethod.CARD,
    "card": PaymentMethod.CARD,
    "BANK_TRANSFER": PaymentMethod.BANK_TRANSFER,
    "bank_transfer": PaymentMethod.BANK_TRANSFER,
}


class TransactionCreateSerializer(serializers.Serializer):
    name = serializers.CharField(min_length=2, max_length=120)
    email = serializers.EmailField()
    phone = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=20,
        default="",
    )
    amount_kobo = serializers.IntegerField(min_value=1)
    payment_method = serializers.CharField(max_length=32)

    def to_internal_value(self, data):
        if not isinstance(data, dict):
            raise serializers.ValidationError(
                {"non_field_errors": ["Invalid payload."]}
            )
        extra = set(data.keys()) - CREATE_FIELDS
        if extra:
            raise serializers.ValidationError(
                {field: "This field cannot be set by the client." for field in sorted(extra)}
            )
        return super().to_internal_value(data)

    def validate_name(self, value: str) -> str:
        return value.strip()

    def validate_email(self, value: str) -> str:
        return value.strip().lower()

    def validate_phone(self, value: str) -> str:
        phone = re.sub(r"\s+", "", value or "")
        if phone and not NIGERIAN_PHONE_PATTERN.fullmatch(phone):
            raise serializers.ValidationError(
                "Enter a valid Nigerian phone number, or omit this field."
            )
        return phone

    def validate_amount_kobo(self, value: int) -> int:
        if not is_allowed_amount(value):
            raise serializers.ValidationError(
                "Amount is not an allowed tinyPay amount."
            )
        return value

    def validate_payment_method(self, value: str) -> str:
        normalized = METHOD_ALIASES.get(value)
        if normalized is None:
            raise serializers.ValidationError(
                "Choose CARD or BANK_TRANSFER."
            )
        return normalized


class TransactionReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transaction
        fields = (
            "id",
            "reference",
            "customer_name",
            "customer_email",
            "customer_phone",
            "amount_kobo",
            "currency",
            "payment_method",
            "status",
            "created_at",
            "verified_at",
        )
        read_only_fields = fields


class PaymentInitializeResponseSerializer(serializers.Serializer):
    reference = serializers.CharField(read_only=True)
    authorization_url = serializers.URLField(read_only=True)
    status = serializers.CharField(read_only=True)


class PaymentVerifyResponseSerializer(serializers.Serializer):
    reference = serializers.CharField(read_only=True)
    amount_kobo = serializers.IntegerField(read_only=True)
    currency = serializers.CharField(read_only=True)
    status = serializers.CharField(read_only=True)
    verified_at = serializers.DateTimeField(read_only=True, allow_null=True)
    message = serializers.CharField(read_only=True)
