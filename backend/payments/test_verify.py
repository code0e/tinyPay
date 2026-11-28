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


def verify_payload(reference: str, **data_overrides):
    data = {
        "id": 4099260516,
        "status": "success",
        "reference": reference,
        "amount": 5000,
        "currency": "NGN",
        "metadata": {},
    }
    data.update(data_overrides)
    return {
        "status": True,
        "message": "Verification successful",
        "data": data,
    }


class FakeResponse:
    def __init__(self, body: str, status: int = 200):
        self._body = body.encode("utf-8")
        self.status = status

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


@override_settings(
    TINYPAY_AMOUNTS_KOBO=ALLOWED,
    TINYPAY_CURRENCY="NGN",
    PAYSTACK_SECRET_KEY=SECRET,
    PAYSTACK_BASE_URL="https://api.paystack.co",
)
class PaymentVerifyAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.txn = create_transaction(
            name="Adaeze Okonkwo",
            email="adaeze@email.com",
            amount_kobo=5000,
            payment_method=PaymentMethod.CARD,
        )

    def url(self, reference=None):
        return reverse(
            "transaction-verify",
            kwargs={"reference": reference or self.txn.reference},
        )

    def test_missing_secret_returns_503(self):
        with override_settings(PAYSTACK_SECRET_KEY=""):
            response = self.client.post(self.url(), {}, format="json")
        self.assertEqual(response.status_code, 503)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)
        self.assertNotIn(SECRET, str(response.data))

    def test_unknown_reference_returns_404(self):
        with patch("payments.services.paystack.request_paystack") as mocked:
            response = self.client.post(
                self.url("TNY_" + "ab" * 16),
                {},
                format="json",
            )
        mocked.assert_not_called()
        self.assertEqual(response.status_code, 404)

    def test_rejects_client_supplied_fields(self):
        with patch("payments.services.paystack.request_paystack") as mocked:
            response = self.client.post(
                self.url(),
                {"status": "SUCCESS", "amount_kobo": 10000},
                format="json",
            )
        mocked.assert_not_called()
        self.assertEqual(response.status_code, 400)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_successful_verification(self):
        with patch(
            "payments.services.paystack.request_paystack",
            return_value=verify_payload(self.txn.reference),
        ):
            response = self.client.post(self.url(), {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], TransactionStatus.SUCCESS)
        self.assertEqual(response.data["amount_kobo"], 5000)
        self.assertEqual(response.data["currency"], "NGN")
        self.assertEqual(response.data["reference"], self.txn.reference)
        self.assertIsNotNone(response.data["verified_at"])
        self.assertEqual(response.data["message"], "Payment confirmed.")
        self.assertNotIn("authorization", response.data)
        self.assertNotIn(SECRET, json.dumps(response.data))
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.SUCCESS)
        self.assertEqual(self.txn.provider_reference, "4099260516")

    def test_amount_mismatch_does_not_mark_success(self):
        with patch(
            "payments.services.paystack.request_paystack",
            return_value=verify_payload(self.txn.reference, amount=2000),
        ):
            response = self.client.post(self.url(), {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], TransactionStatus.PENDING)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)
        self.assertIsNone(self.txn.verified_at)

    def test_currency_mismatch_does_not_mark_success(self):
        with patch(
            "payments.services.paystack.request_paystack",
            return_value=verify_payload(self.txn.reference, currency="USD"),
        ):
            response = self.client.post(self.url(), {}, format="json")
        self.assertEqual(response.data["status"], TransactionStatus.PENDING)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_reference_mismatch_does_not_mark_success(self):
        payload = verify_payload(self.txn.reference)
        payload["data"]["reference"] = "TNY_" + "cd" * 16
        with patch(
            "payments.services.paystack.request_paystack",
            return_value=payload,
        ):
            response = self.client.post(self.url(), {}, format="json")
        self.assertEqual(response.data["status"], TransactionStatus.PENDING)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_paystack_api_status_false(self):
        with patch(
            "payments.services.paystack.request_paystack",
            return_value={"status": False, "message": "Invalid key", "data": None},
        ):
            response = self.client.post(self.url(), {}, format="json")
        self.assertEqual(response.status_code, 502)
        self.assertNotIn("Invalid key", str(response.data))
        self.assertNotIn(SECRET, str(response.content))
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_paystack_http_error(self):
        error = urllib.error.HTTPError(
            url="https://api.paystack.co/transaction/verify/x",
            code=500,
            msg="Server Error",
            hdrs=None,
            fp=None,
        )
        with patch("payments.services.paystack.urllib.request.urlopen", side_effect=error):
            response = self.client.post(self.url(), {}, format="json")
        self.assertEqual(response.status_code, 502)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_paystack_network_error(self):
        with patch(
            "payments.services.paystack.urllib.request.urlopen",
            side_effect=urllib.error.URLError("timed out"),
        ):
            response = self.client.post(self.url(), {}, format="json")
        self.assertEqual(response.status_code, 502)

    def test_malformed_json(self):
        with patch(
            "payments.services.paystack.urllib.request.urlopen",
            return_value=FakeResponse("{not-json"),
        ):
            response = self.client.post(self.url(), {}, format="json")
        self.assertEqual(response.status_code, 502)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_paystack_failed_maps_to_failed(self):
        with patch(
            "payments.services.paystack.request_paystack",
            return_value=verify_payload(self.txn.reference, status="failed"),
        ):
            response = self.client.post(self.url(), {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], TransactionStatus.FAILED)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.FAILED)

    def test_paystack_pending_stays_pending(self):
        with patch(
            "payments.services.paystack.request_paystack",
            return_value=verify_payload(self.txn.reference, status="pending"),
        ):
            response = self.client.post(self.url(), {}, format="json")
        self.assertEqual(response.data["status"], TransactionStatus.PENDING)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_paystack_ongoing_stays_pending(self):
        with patch(
            "payments.services.paystack.request_paystack",
            return_value=verify_payload(self.txn.reference, status="ongoing"),
        ):
            response = self.client.post(self.url(), {}, format="json")
        self.assertEqual(response.data["status"], TransactionStatus.PENDING)

    def test_paystack_abandoned_maps_to_cancelled(self):
        with patch(
            "payments.services.paystack.request_paystack",
            return_value=verify_payload(self.txn.reference, status="abandoned"),
        ):
            response = self.client.post(self.url(), {}, format="json")
        self.assertEqual(response.data["status"], TransactionStatus.CANCELLED)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.CANCELLED)

    def test_paystack_reversed_stays_pending(self):
        with patch(
            "payments.services.paystack.request_paystack",
            return_value=verify_payload(self.txn.reference, status="reversed"),
        ):
            response = self.client.post(self.url(), {}, format="json")
        self.assertEqual(response.data["status"], TransactionStatus.PENDING)
        self.assertIn("reversed", response.data["message"].lower())
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_already_success_is_idempotent_without_paystack(self):
        self.txn.status = TransactionStatus.SUCCESS
        self.txn.save(update_fields=["status"])
        with patch("payments.services.paystack.request_paystack") as mocked:
            response = self.client.post(self.url(), {}, format="json")
        mocked.assert_not_called()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], TransactionStatus.SUCCESS)

    def test_duplicate_verification_does_not_downgrade(self):
        with patch(
            "payments.services.paystack.request_paystack",
            return_value=verify_payload(self.txn.reference),
        ):
            first = self.client.post(self.url(), {}, format="json")
            second = self.client.post(self.url(), {}, format="json")
        self.assertEqual(first.data["status"], TransactionStatus.SUCCESS)
        self.assertEqual(second.data["status"], TransactionStatus.SUCCESS)
        self.assertEqual(Transaction.objects.filter(status=TransactionStatus.SUCCESS).count(), 1)

    def test_success_is_not_downgraded_by_later_failed_payload(self):
        self.txn.status = TransactionStatus.SUCCESS
        self.txn.save(update_fields=["status"])
        with patch(
            "payments.services.paystack.request_paystack",
            return_value=verify_payload(self.txn.reference, status="failed"),
        ):
            response = self.client.post(self.url(), {}, format="json")
        self.assertEqual(response.data["status"], TransactionStatus.SUCCESS)
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.SUCCESS)

    def test_secret_never_appears_in_success_or_error(self):
        with patch(
            "payments.services.paystack.request_paystack",
            return_value=verify_payload(self.txn.reference),
        ):
            ok = self.client.post(self.url(), {}, format="json")
        self.assertNotIn(SECRET, json.dumps(ok.data))
        pending = create_transaction(
            name="Chinedu Okafor",
            email="chinedu@email.com",
            amount_kobo=2000,
            payment_method=PaymentMethod.CARD,
        )
        with patch(
            "payments.services.paystack.request_paystack",
            side_effect=RuntimeError(f"leaked {SECRET}"),
        ):
            failed = self.client.post(self.url(pending.reference), {}, format="json")
        self.assertEqual(failed.status_code, 502)
        self.assertNotIn(SECRET, str(failed.content))
