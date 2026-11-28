from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from payments.models import PaymentMethod, TransactionStatus
from payments.services.references import generate_reference, normalize_reference
from payments.services.transactions import create_transaction
from payments.tests import valid_payload

ALLOWED = [2000, 3000, 5000, 9000, 10000]


def _rest_framework_with_rates(**rates):
    from django.conf import settings

    config = {**settings.REST_FRAMEWORK}
    config["DEFAULT_THROTTLE_RATES"] = {
        **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
        **rates,
    }
    return config


@override_settings(TINYPAY_AMOUNTS_KOBO=ALLOWED, TINYPAY_CURRENCY="NGN")
class ReferenceSecurityTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.create_url = reverse("transaction-create")

    def test_malformed_reference_returns_same_404_as_unknown(self):
        missing = self.client.get(
            reverse(
                "transaction-detail",
                kwargs={"reference": "TNY_" + "ab" * 16},
            )
        )
        malformed = self.client.get("/api/payments/transactions/not-a-valid-ref/")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(malformed.status_code, 404)
        self.assertEqual(missing.data["detail"], malformed.data["detail"])
        self.assertEqual(malformed.data["detail"], "Transaction not found.")

    def test_retrieve_is_case_insensitive_for_hex(self):
        created = self.client.post(self.create_url, valid_payload(), format="json")
        reference = created.data["reference"]
        mixed = reference[:4] + reference[4:].swapcase()
        response = self.client.get(
            reverse("transaction-detail", kwargs={"reference": mixed})
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["reference"], reference)

    def test_normalize_reference_rejects_garbage(self):
        self.assertIsNone(normalize_reference(""))
        self.assertIsNone(normalize_reference("TNY_short"))
        self.assertIsNone(normalize_reference("PAY_ab" * 8))
        ref = generate_reference()
        self.assertEqual(normalize_reference(ref.upper()), ref)

    def test_generate_reference_is_unpredictable_length(self):
        refs = {generate_reference() for _ in range(25)}
        self.assertEqual(len(refs), 25)
        for ref in refs:
            self.assertEqual(normalize_reference(ref), ref)


@override_settings(
    TINYPAY_AMOUNTS_KOBO=ALLOWED,
    TINYPAY_CURRENCY="NGN",
    TINYPAY_THROTTLE_ENABLED=True,
    REST_FRAMEWORK=_rest_framework_with_rates(transaction_create="2/min"),
)
class RateLimitTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.client.defaults["REMOTE_ADDR"] = "127.0.0.1"
        self.create_url = reverse("transaction-create")

    def test_transaction_create_is_rate_limited(self):
        first = self.client.post(self.create_url, valid_payload(email="one@email.com"), format="json")
        second = self.client.post(self.create_url, valid_payload(email="two@email.com"), format="json")
        third = self.client.post(self.create_url, valid_payload(email="three@email.com"), format="json")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertEqual(third.status_code, 429)
        self.assertEqual(TransactionStatus.PENDING, first.data["status"])

    def test_forwarded_for_header_does_not_reset_limit(self):
        self.client.post(self.create_url, valid_payload(email="one@email.com"), format="json")
        self.client.post(self.create_url, valid_payload(email="two@email.com"), format="json")
        spoofed = self.client.post(
            self.create_url,
            valid_payload(email="three@email.com"),
            format="json",
            HTTP_X_FORWARDED_FOR="203.0.113.9",
        )
        self.assertEqual(spoofed.status_code, 429)


@override_settings(
    TINYPAY_AMOUNTS_KOBO=ALLOWED,
    TINYPAY_CURRENCY="NGN",
    TINYPAY_THROTTLE_ENABLED=True,
    REST_FRAMEWORK=_rest_framework_with_rates(transaction_create="1/min"),
    PAYSTACK_SECRET_KEY="sk_test_this_must_never_leak",
)
class WebhookNotRateLimitedTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def test_webhook_is_not_blocked_by_create_rate_limit(self):
        create_url = reverse("transaction-create")
        self.client.post(create_url, valid_payload(), format="json")
        self.assertEqual(
            self.client.post(create_url, valid_payload(email="other@email.com"), format="json").status_code,
            429,
        )
        response = self.client.post(
            reverse("paystack-webhook"),
            data=b"{}",
            content_type="application/json",
            HTTP_X_PAYSTACK_SIGNATURE="0" * 128,
        )
        self.assertEqual(response.status_code, 400)
        self.assertNotEqual(response.status_code, 429)


@override_settings(
    TINYPAY_AMOUNTS_KOBO=ALLOWED,
    TINYPAY_CURRENCY="NGN",
    PAYSTACK_SECRET_KEY="sk_test_this_must_never_leak",
)
class WebhookSignatureHardeningTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.url = reverse("paystack-webhook")
        self.txn = create_transaction(
            name="Adaeze Okonkwo",
            email="adaeze@email.com",
            amount_kobo=5000,
            payment_method=PaymentMethod.CARD,
        )

    def test_short_signature_returns_400_not_500(self):
        response = self.client.post(
            self.url,
            data=b'{"event":"charge.success"}',
            content_type="application/json",
            HTTP_X_PAYSTACK_SIGNATURE="short",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["detail"], "Invalid signature.")
        self.txn.refresh_from_db()
        self.assertEqual(self.txn.status, TransactionStatus.PENDING)

    def test_initialize_rejects_client_body(self):
        created = self.client.post(reverse("transaction-create"), valid_payload(), format="json")
        response = self.client.post(
            reverse(
                "transaction-initialize",
                kwargs={"reference": created.data["reference"]},
            ),
            {"amount_kobo": 2000, "status": "SUCCESS"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("does not accept payment fields", response.data["detail"])
