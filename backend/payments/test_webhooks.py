import hashlib
import hmac
import json

from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from payments.models import (
    PaymentMethod,
    Transaction,
    TransactionStatus,
    WebhookEvent,
    WebhookProcessStatus,
)
from payments.services.transactions import create_transaction

ALLOWED = [2000, 3000, 5000, 9000, 10000]
SECRET = "sk_test_this_must_never_leak"


def sign(body: bytes, secret: str = SECRET) -> str:
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha512).hexdigest()


def charge_success_payload(reference: str, **data_overrides):
    data = {
        "id": 4099260516,
        "status": "success",
        "reference": reference,
        "amount": 5000,
        "currency": "NGN",
        "metadata": {},
    }
    data.update(data_overrides)
    return {"event": "charge.success", "data": data}


@override_settings(
    TINYPAY_AMOUNTS_KOBO=ALLOWED,
    TINYPAY_CURRENCY="NGN",
    PAYSTACK_SECRET_KEY=SECRET,
)
class PaystackWebhookTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.url = reverse("paystack-webhook")
        self.txn = create_transaction(
            name="Adaeze Okonkwo",
            email="adaeze@email.com",
            amount_kobo=5000,
            payment_method=PaymentMethod.CARD,
        )

    def post_webhook(self, payload, signature=None, raw=None):
        body = raw if raw is not None else json.dumps(payload, separators=(",", ":")).encode()
        headers = {}
        if signature is not False:
            headers["HTTP_X_PAYSTACK_SIGNATURE"] = signature or sign(body)
        return self.client.post(
            self.url,
            data=body,
            content_type="application/json",
            **headers,
        )

    def test_valid_signature_charge_success(self):
        response = self.post_webhook(charge_success_payload(self.txn.reference))
        self.assertEqual(response.status_code, 200)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.SUCCESS)
        self.assertIsNotNone(self.txn.verified_at)
        event = WebhookEvent.objects.get()
        self.assertEqual(event.process_status, WebhookProcessStatus.PROCESSED)
        self.assertNotIn(SECRET, str(response.content))

    def test_invalid_signature(self):
        response = self.post_webhook(
            charge_success_payload(self.txn.reference),
            signature="0" * 128,
        )
        self.assertEqual(response.status_code, 400)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)
        self.assertEqual(WebhookEvent.objects.count(), 0)

    def test_missing_signature(self):
        response = self.post_webhook(charge_success_payload(self.txn.reference), signature=False)
        self.assertEqual(response.status_code, 400)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_missing_secret_key(self):
        with override_settings(PAYSTACK_SECRET_KEY=""):
            response = self.post_webhook(charge_success_payload(self.txn.reference))
        self.assertEqual(response.status_code, 503)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_malformed_payload(self):
        raw = b"{not-json"
        response = self.post_webhook(None, signature=sign(raw), raw=raw)
        self.assertEqual(response.status_code, 400)

    def test_unsupported_event(self):
        payload = {"event": "transfer.success", "data": {"id": 1, "reference": self.txn.reference}}
        response = self.post_webhook(payload)
        self.assertEqual(response.status_code, 200)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)
        self.assertEqual(WebhookEvent.objects.get().process_status, WebhookProcessStatus.IGNORED)

    def test_amount_mismatch(self):
        response = self.post_webhook(
            charge_success_payload(self.txn.reference, amount=2000)
        )
        self.assertEqual(response.status_code, 200)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_currency_mismatch(self):
        response = self.post_webhook(
            charge_success_payload(self.txn.reference, currency="USD")
        )
        self.assertEqual(response.status_code, 200)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_reference_mismatch_unknown_row(self):
        response = self.post_webhook(
            charge_success_payload("TNY_" + "ab" * 16)
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Transaction.objects.count(), 1)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_unknown_transaction_does_not_create_row(self):
        before = Transaction.objects.count()
        response = self.post_webhook(charge_success_payload("TNY_" + "ef" * 16))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Transaction.objects.count(), before)

    def test_duplicate_event_is_idempotent(self):
        payload = charge_success_payload(self.txn.reference)
        first = self.post_webhook(payload)
        second = self.post_webhook(payload)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.data["detail"], "duplicate")
        self.assertEqual(WebhookEvent.objects.count(), 1)
        self.assertEqual(Transaction.objects.filter(status=TransactionStatus.SUCCESS).count(), 1)

    def test_already_successful_transaction(self):
        self.txn.status = TransactionStatus.SUCCESS
        self.txn.save(update_fields=["status"])
        response = self.post_webhook(charge_success_payload(self.txn.reference))
        self.assertEqual(response.status_code, 200)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.SUCCESS)

    def test_failed_transaction_can_reconcile_to_success(self):
        self.txn.status = TransactionStatus.FAILED
        self.txn.save(update_fields=["status"])
        response = self.post_webhook(charge_success_payload(self.txn.reference))
        self.assertEqual(response.status_code, 200)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.SUCCESS)

    def test_cancelled_transaction_can_reconcile_to_success(self):
        self.txn.status = TransactionStatus.CANCELLED
        self.txn.save(update_fields=["status"])
        response = self.post_webhook(charge_success_payload(self.txn.reference))
        self.assertEqual(response.status_code, 200)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.SUCCESS)

    def test_missing_reference_is_ignored(self):
        payload = charge_success_payload(self.txn.reference)
        payload["data"].pop("reference")
        response = self.post_webhook(payload)
        self.assertEqual(response.status_code, 200)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_invalid_event_structure(self):
        response = self.post_webhook({"event": "charge.success", "data": "nope"})
        self.assertEqual(response.status_code, 200)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_get_not_allowed(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 405)

    def test_secret_not_exposed(self):
        response = self.post_webhook(
            charge_success_payload(self.txn.reference),
            signature="deadbeef",
        )
        self.assertNotIn(SECRET, str(response.content))
        self.assertNotIn("Bearer", str(response.content))

    def test_charge_success_without_success_status_does_not_confirm(self):
        response = self.post_webhook(
            charge_success_payload(self.txn.reference, status="failed")
        )
        self.assertEqual(response.status_code, 200)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)
