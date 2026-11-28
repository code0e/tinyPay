import uuid

from django.db import models


class PaymentMethod(models.TextChoices):
    CARD = "CARD", "Card"
    BANK_TRANSFER = "BANK_TRANSFER", "Bank transfer"


class TransactionStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    SUCCESS = "SUCCESS", "Success"
    FAILED = "FAILED", "Failed"
    CANCELLED = "CANCELLED", "Cancelled"


class Transaction(models.Model):
    """A checkout attempt. Status is owned by the backend, never by clients.

    SUCCESS is reserved for a later phase after verified provider evidence.
    Do not store card numbers, CVV, PINs, or bank credentials.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference = models.CharField(max_length=64, unique=True, editable=False)
    customer_name = models.CharField(max_length=120)
    customer_email = models.EmailField()
    customer_phone = models.CharField(max_length=20, blank=True, default="")
    amount_kobo = models.PositiveIntegerField()
    currency = models.CharField(max_length=3, default="NGN", editable=False)
    payment_method = models.CharField(max_length=20, choices=PaymentMethod.choices)
    status = models.CharField(
        max_length=20,
        choices=TransactionStatus.choices,
        default=TransactionStatus.PENDING,
        editable=False,
    )
    provider = models.CharField(max_length=32, default="paystack", editable=False)
    provider_reference = models.CharField(max_length=100, null=True, blank=True, unique=True)
    provider_access_code = models.CharField(max_length=100, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)
    initialized_at = models.DateTimeField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["-created_at"]),
            models.Index(fields=["status", "-created_at"]),
            models.Index(fields=["customer_email"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount_kobo__gt=0),
                name="payments_txn_amount_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(currency="NGN"),
                name="payments_txn_currency_ngn",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    payment_method__in=[
                        PaymentMethod.CARD,
                        PaymentMethod.BANK_TRANSFER,
                    ]
                ),
                name="payments_txn_method_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=[
                        TransactionStatus.PENDING,
                        TransactionStatus.SUCCESS,
                        TransactionStatus.FAILED,
                        TransactionStatus.CANCELLED,
                    ]
                ),
                name="payments_txn_status_valid",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.provider_reference:
            self.provider_reference = None
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.reference} ({self.status})"


class WebhookProcessStatus(models.TextChoices):
    RECEIVED = "RECEIVED", "Received"
    PROCESSED = "PROCESSED", "Processed"
    IGNORED = "IGNORED", "Ignored"
    FAILED = "FAILED", "Failed"


class WebhookEvent(models.Model):
    """Deduplicated provider webhook. Stores no card data or raw payloads."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    provider = models.CharField(max_length=32, default="paystack")
    event_id = models.CharField(max_length=128)
    event_type = models.CharField(max_length=80)
    process_status = models.CharField(
        max_length=20,
        choices=WebhookProcessStatus.choices,
        default=WebhookProcessStatus.RECEIVED,
    )
    failure_reason = models.CharField(max_length=120, blank=True, default="")
    transaction = models.ForeignKey(
        Transaction,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="webhook_events",
    )
    received_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "event_type", "event_id"],
                name="payments_webhook_event_unique",
            ),
        ]
        indexes = [
            models.Index(fields=["-received_at"]),
            models.Index(fields=["process_status"]),
        ]

    def __str__(self) -> str:
        return f"{self.provider}:{self.event_type}:{self.event_id}"
