import json
import urllib.error
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from payments.models import PaymentMethod, Transaction, TransactionStatus
from payments.services.transactions import create_transaction

ALLOWED = [2000, 3000, 5000, 9000, 10000]
SECRET = "sk_test_this_must_never_leak"
CHECKOUT_URL = "https://checkout.paystack.com/abc123xyz"


def paystack_payload(reference: str, **overrides):
    data = {
        "status": True,
        "message": "Authorization URL created",
        "data": {
            "authorization_url": CHECKOUT_URL,
            "access_code": "abc123xyz",
            "reference": reference,
        },
    }
    data.update(overrides)
    return data


@override_settings(
    TINYPAY_AMOUNTS_KOBO=ALLOWED,
    TINYPAY_CURRENCY="NGN",
    PAYSTACK_SECRET_KEY=SECRET,
    PAYSTACK_BASE_URL="https://api.paystack.co",
)
class PaymentInitializeAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.txn = create_transaction(
            name="Adaeze Okonkwo",
            email="adaeze@email.com",
            amount_kobo=5000,
            payment_method=PaymentMethod.CARD,
        )

    def initialize_url(self, reference=None):
        return reverse(
            "transaction-initialize",
            kwargs={"reference": reference or self.txn.reference},
        )

    def test_missing_paystack_secret_returns_503(self):
        with override_settings(PAYSTACK_SECRET_KEY=""):
            response = self.client.post(self.initialize_url(), {}, format="json")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.data["detail"], "Payment is temporarily unavailable.")
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)
        self.assertNotIn(SECRET, str(response.data))

    def test_nonexistent_transaction_returns_404(self):
        response = self.client.post(
            self.initialize_url("TNY_missingmissingmissingmissingmi"),
            {},
            format="json",
        )
        self.assertEqual(response.status_code, 404)

    def test_success_transaction_cannot_initialize(self):
        self.txn.status = TransactionStatus.SUCCESS
        self.txn.save(update_fields=["status"])
        with patch("payments.services.paystack.request_paystack") as mocked:
            response = self.client.post(self.initialize_url(), {}, format="json")
        mocked.assert_not_called()
        self.assertEqual(response.status_code, 409)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.SUCCESS)

    def test_cancelled_transaction_cannot_initialize(self):
        self.txn.status = TransactionStatus.CANCELLED
        self.txn.save(update_fields=["status"])
        response = self.client.post(self.initialize_url(), {}, format="json")
        self.assertEqual(response.status_code, 409)

    def test_rejects_client_supplied_payment_fields(self):
        with patch("payments.services.paystack.request_paystack") as mocked:
            response = self.client.post(
                self.initialize_url(),
                {
                    "amount_kobo": 10000,
                    "email": "attacker@email.com",
                    "status": "SUCCESS",
                    "reference": "TNY_forged",
                },
                format="json",
            )
        mocked.assert_not_called()
        self.assertEqual(response.status_code, 400)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.amount_kobo, 5000)
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_successful_initialization_returns_authorization_url(self):
        with patch(
            "payments.services.paystack.request_paystack",
            return_value=paystack_payload(self.txn.reference),
        ) as mocked:
            response = self.client.post(self.initialize_url(), {}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["authorization_url"], CHECKOUT_URL)
        self.assertEqual(response.data["reference"], self.txn.reference)
        self.assertEqual(response.data["status"], TransactionStatus.PENDING)
        self.assertNotIn("access_code", response.data)
        self.assertNotIn(SECRET, json.dumps(response.data))
        mocked.assert_called_once()
        sent = mocked.call_args.args[1]
        self.assertEqual(sent["email"], "adaeze@email.com")
        self.assertEqual(sent["amount"], 5000)
        self.assertEqual(sent["currency"], "NGN")
        self.assertEqual(sent["reference"], self.txn.reference)
        self.assertEqual(sent["channels"], ["card"])
        self.assertEqual(sent["metadata"]["tinypay_transaction_id"], str(self.txn.id))
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)
        self.assertEqual(self.txn.provider_access_code, "abc123xyz")
        self.assertIsNotNone(self.txn.initialized_at)

    def test_bank_transfer_sends_channel_hint(self):
        bank_txn = create_transaction(
            name="Chinedu Okafor",
            email="chinedu@email.com",
            amount_kobo=2000,
            payment_method=PaymentMethod.BANK_TRANSFER,
        )
        with patch(
            "payments.services.paystack.request_paystack",
            return_value=paystack_payload(bank_txn.reference),
        ) as mocked:
            response = self.client.post(self.initialize_url(bank_txn.reference), {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(mocked.call_args.args[1]["channels"], ["bank_transfer"])

    def test_missing_authorization_url_fails(self):
        payload = paystack_payload(self.txn.reference)
        payload["data"].pop("authorization_url")
        with patch("payments.services.paystack.request_paystack", return_value=payload):
            response = self.client.post(self.initialize_url(), {}, format="json")
        self.assertEqual(response.status_code, 502)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)
        self.assertEqual(self.txn.provider_access_code, "")

    def test_untrusted_authorization_url_fails(self):
        payload = paystack_payload(self.txn.reference)
        payload["data"]["authorization_url"] = "https://evil.example/phish"
        with patch("payments.services.paystack.request_paystack", return_value=payload):
            response = self.client.post(self.initialize_url(), {}, format="json")
        self.assertEqual(response.status_code, 502)

    def test_invalid_paystack_status_fails(self):
        with patch(
            "payments.services.paystack.request_paystack",
            return_value={"status": False, "message": "Invalid key", "data": None},
        ):
            response = self.client.post(self.initialize_url(), {}, format="json")
        self.assertEqual(response.status_code, 502)
        self.assertNotIn(SECRET, str(response.content))
        self.assertNotIn("Invalid key", str(response.data))

    def test_paystack_network_failure(self):
        with patch(
            "payments.services.paystack.urllib.request.urlopen",
            side_effect=urllib.error.URLError("timed out"),
        ):
            response = self.client.post(self.initialize_url(), {}, format="json")
        self.assertEqual(response.status_code, 502)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_paystack_http_failure(self):
        error = urllib.error.HTTPError(
            url="https://api.paystack.co/transaction/initialize",
            code=401,
            msg="Unauthorized",
            hdrs=None,
            fp=None,
        )
        with patch("payments.services.paystack.urllib.request.urlopen", side_effect=error):
            response = self.client.post(self.initialize_url(), {}, format="json")
        self.assertEqual(response.status_code, 502)
        self.assertNotIn(SECRET, str(response.content))

    def test_reference_mismatch_fails(self):
        payload = paystack_payload(self.txn.reference)
        payload["data"]["reference"] = "TNY_other_reference_from_paystack"
        with patch("payments.services.paystack.request_paystack", return_value=payload):
            response = self.client.post(self.initialize_url(), {}, format="json")
        self.assertEqual(response.status_code, 502)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_duplicate_initialization_keeps_pending(self):
        with patch(
            "payments.services.paystack.request_paystack",
            return_value=paystack_payload(self.txn.reference),
        ):
            first = self.client.post(self.initialize_url(), {}, format="json")
            second = self.client.post(self.initialize_url(), {}, format="json")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(Transaction.objects.filter(reference=self.txn.reference).count(), 1)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_secret_is_never_in_success_or_error_payload(self):
        with patch(
            "payments.services.paystack.request_paystack",
            return_value=paystack_payload(self.txn.reference),
        ):
            ok = self.client.post(self.initialize_url(), {}, format="json")
        self.assertNotIn(SECRET, json.dumps(ok.data))
        self.assertNotIn("Bearer", json.dumps(ok.data))
        with patch(
            "payments.services.paystack.request_paystack",
            side_effect=RuntimeError(f"leaked {SECRET}"),
        ):
            failed = self.client.post(self.initialize_url(), {}, format="json")
        self.assertEqual(failed.status_code, 502)
        self.assertNotIn(SECRET, str(failed.content))
