import logging

from django.db import IntegrityError, transaction
from django.utils import timezone

from payments.amounts import get_currency, is_allowed_amount
from payments.exceptions import (
    InvalidAmountError,
    InvalidPaymentMethodError,
    ReferenceAllocationError,
    TransactionNotFound,
    TransactionNotInitializable,
)
from payments.models import PaymentMethod, Transaction, TransactionStatus
from payments.services.paystack import (
    PaystackInitializeResult,
    PaystackVerifySnapshot,
    initialize_paystack_transaction,
    verify_paystack_transaction,
)
from payments.services.references import generate_reference, normalize_reference

logger = logging.getLogger("payments.transactions")

MAX_REFERENCE_ATTEMPTS = 5

ALLOWED_METHODS = {PaymentMethod.CARD, PaymentMethod.BANK_TRANSFER}


def create_transaction(
    *,
    name: str,
    email: str,
    phone: str = "",
    amount_kobo: int,
    payment_method: str,
) -> Transaction:
    """Persist a PENDING transaction. Never accepts client status or references."""
    if not is_allowed_amount(amount_kobo):
        raise InvalidAmountError(amount_kobo)

    if payment_method not in ALLOWED_METHODS:
        raise InvalidPaymentMethodError(payment_method)

    payload = {
        "customer_name": name.strip(),
        "customer_email": email.strip().lower(),
        "customer_phone": (phone or "").strip(),
        "amount_kobo": int(amount_kobo),
        "currency": get_currency(),
        "payment_method": payment_method,
        "status": TransactionStatus.PENDING,
        "provider": "paystack",
        "provider_reference": None,
        "metadata": {"source": "api"},
    }

    last_error: IntegrityError | None = None
    for _ in range(MAX_REFERENCE_ATTEMPTS):
        try:
            with transaction.atomic():
                return Transaction.objects.create(
                    reference=generate_reference(),
                    **payload,
                )
        except IntegrityError as exc:
            last_error = exc
            continue

    raise ReferenceAllocationError() from last_error


def get_transaction_by_reference(reference: str) -> Transaction:
    normalized = normalize_reference(reference)
    if normalized is None:
        logger.info("Rejected malformed transaction reference")
        raise TransactionNotFound()
    try:
        return Transaction.objects.get(reference=normalized)
    except Transaction.DoesNotExist as exc:
        raise TransactionNotFound() from exc


def initialize_payment(reference: str) -> tuple[Transaction, PaystackInitializeResult]:
    """Start Paystack checkout for an existing PENDING transaction.

    Amount, email, currency, and reference always come from the database.
    Status is never set to SUCCESS here.
    """
    txn = get_transaction_by_reference(reference)

    if txn.status == TransactionStatus.SUCCESS:
        raise TransactionNotInitializable("This transaction has already been paid.")
    if txn.status != TransactionStatus.PENDING:
        raise TransactionNotInitializable("This transaction cannot be paid.")
    if not is_allowed_amount(txn.amount_kobo):
        raise InvalidAmountError(txn.amount_kobo)
    if txn.currency != get_currency():
        raise TransactionNotInitializable("This transaction cannot be paid.")

    result = initialize_paystack_transaction(
        email=txn.customer_email,
        amount_kobo=txn.amount_kobo,
        currency=txn.currency,
        reference=txn.reference,
        payment_method=txn.payment_method,
        transaction_id=str(txn.id),
    )

    update_fields = ["provider_access_code", "updated_at"]
    txn.provider_access_code = result.access_code
    if not txn.initialized_at:
        txn.initialized_at = timezone.now()
        update_fields.append("initialized_at")
    txn.save(update_fields=update_fields)

    txn.refresh_from_db()
    if txn.status != TransactionStatus.PENDING:
        raise TransactionNotInitializable("This transaction cannot be paid.")

    return txn, result


STATUS_MESSAGES = {
    TransactionStatus.SUCCESS: "Payment confirmed.",
    TransactionStatus.FAILED: "Payment was not successful.",
    TransactionStatus.CANCELLED: "Payment was not completed.",
    TransactionStatus.PENDING: "Payment is still being processed.",
}


def _integrity_ok(txn: Transaction, snapshot: PaystackVerifySnapshot) -> bool:
    if snapshot.reference != txn.reference:
        logger.warning("Verification reference mismatch for reference=%s", txn.reference)
        return False
    if snapshot.amount_kobo != txn.amount_kobo:
        logger.warning("Verification amount mismatch for reference=%s", txn.reference)
        return False
    if snapshot.currency != txn.currency:
        logger.warning("Verification currency mismatch for reference=%s", txn.reference)
        return False
    expected_id = snapshot.metadata.get("tinypay_transaction_id")
    if expected_id and str(expected_id) != str(txn.id):
        logger.warning("Verification metadata mismatch for reference=%s", txn.reference)
        return False
    return True


def _apply_provider_status(txn: Transaction, snapshot: PaystackVerifySnapshot) -> str:
    """Map a verified Paystack payment status onto a PENDING/FAILED/CANCELLED row.

    SUCCESS is never downgraded. See README for the full mapping.
    """
    provider_status = snapshot.payment_status

    if provider_status == "success":
        if not _integrity_ok(txn, snapshot):
            return STATUS_MESSAGES[TransactionStatus.PENDING]
        txn.status = TransactionStatus.SUCCESS
        txn.verified_at = timezone.now()
        if snapshot.provider_id and not txn.provider_reference:
            txn.provider_reference = snapshot.provider_id
        metadata = dict(txn.metadata or {})
        metadata["verification"] = {"provider_status": provider_status}
        txn.metadata = metadata
        txn.save(
            update_fields=[
                "status",
                "verified_at",
                "provider_reference",
                "metadata",
                "updated_at",
            ]
        )
        return STATUS_MESSAGES[TransactionStatus.SUCCESS]

    if txn.status != TransactionStatus.PENDING:
        return STATUS_MESSAGES[txn.status]

    if provider_status == "failed":
        txn.status = TransactionStatus.FAILED
        txn.save(update_fields=["status", "updated_at"])
        return STATUS_MESSAGES[TransactionStatus.FAILED]

    if provider_status == "abandoned":
        txn.status = TransactionStatus.CANCELLED
        txn.save(update_fields=["status", "updated_at"])
        return STATUS_MESSAGES[TransactionStatus.CANCELLED]

    if provider_status == "reversed":
        logger.warning("Paystack reported reversed payment for reference=%s", txn.reference)
        return "This payment was reversed and is not confirmed."

    if provider_status in {"pending", "ongoing", "processing", "queued"}:
        return STATUS_MESSAGES[TransactionStatus.PENDING]

    logger.warning(
        "Unhandled Paystack payment status for reference=%s",
        txn.reference,
    )
    return STATUS_MESSAGES[TransactionStatus.PENDING]


def apply_provider_snapshot(
    reference: str,
    snapshot: PaystackVerifySnapshot,
) -> tuple[Transaction, str]:
    """Apply a verified Paystack snapshot using the shared status policy."""
    with transaction.atomic():
        try:
            txn = Transaction.objects.select_for_update().get(reference=reference)
        except Transaction.DoesNotExist as exc:
            raise TransactionNotFound() from exc
        if txn.status == TransactionStatus.SUCCESS:
            return txn, STATUS_MESSAGES[TransactionStatus.SUCCESS]
        message = _apply_provider_status(txn, snapshot)
        txn.refresh_from_db()
        return txn, message


def verify_payment(reference: str) -> tuple[Transaction, str]:
    """Confirm a transaction with Paystack and apply a safe status transition."""
    existing = get_transaction_by_reference(reference)
    if existing.status == TransactionStatus.SUCCESS:
        return existing, STATUS_MESSAGES[TransactionStatus.SUCCESS]

    snapshot = verify_paystack_transaction(existing.reference)
    return apply_provider_snapshot(existing.reference, snapshot)
