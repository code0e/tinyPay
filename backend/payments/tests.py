from unittest.mock import patch

from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from payments.amounts import get_allowed_amounts
from payments.exceptions import InvalidAmountError, ReferenceAllocationError
from payments.models import PaymentMethod, Transaction, TransactionStatus
from payments.services.references import generate_reference
from payments.services.transactions import create_transaction, get_transaction_by_reference

ALLOWED = [2000, 3000, 5000, 9000, 10000]


def valid_payload(**overrides):
    data = {
        "name": "Adaeze Okonkwo",
        "email": "adaeze@email.com",
        "phone": "08031234567",
        "amount_kobo": 5000,
        "payment_method": "CARD",
    }
    data.update(overrides)
    return data


@override_settings(TINYPAY_AMOUNTS_KOBO=ALLOWED, TINYPAY_CURRENCY="NGN")
class TransactionAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.create_url = reverse("transaction-create")

    def test_create_transaction_returns_pending_record(self):
        response = self.client.post(self.create_url, valid_payload(), format="json")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], TransactionStatus.PENDING)
        self.assertEqual(response.data["amount_kobo"], 5000)
        self.assertEqual(response.data["currency"], "NGN")
        self.assertEqual(response.data["payment_method"], PaymentMethod.CARD)
        self.assertTrue(response.data["reference"].startswith("TNY_"))
        self.assertIn("id", response.data)
        self.assertIn("created_at", response.data)
        self.assertNotIn("provider_reference", response.data)
        self.assertNotIn("metadata", response.data)
        self.assertEqual(Transaction.objects.count(), 1)
        txn = Transaction.objects.get()
        self.assertEqual(txn.status, TransactionStatus.PENDING)
        self.assertIsNone(txn.provider_reference)

    def test_create_accepts_each_configured_amount(self):
        for amount in get_allowed_amounts():
            with self.subTest(amount=amount):
                response = self.client.post(
                    self.create_url,
                    valid_payload(amount_kobo=amount, email=f"user{amount}@email.com"),
                    format="json",
                )
                self.assertEqual(response.status_code, 201)
                self.assertEqual(response.data["amount_kobo"], amount)

    def test_rejects_amount_not_in_configuration(self):
        response = self.client.post(
            self.create_url,
            valid_payload(amount_kobo=2500),
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("amount_kobo", response.data)
        self.assertEqual(Transaction.objects.count(), 0)

    def test_rejects_invalid_payment_method(self):
        response = self.client.post(
            self.create_url,
            valid_payload(payment_method="crypto"),
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("payment_method", response.data)

    def test_accepts_bank_transfer_and_lowercase_aliases(self):
        response = self.client.post(
            self.create_url,
            valid_payload(payment_method="bank_transfer"),
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["payment_method"], PaymentMethod.BANK_TRANSFER)

    def test_rejects_invalid_email(self):
        response = self.client.post(
            self.create_url,
            valid_payload(email="not-an-email"),
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)

    def test_rejects_missing_required_fields(self):
        response = self.client.post(self.create_url, {}, format="json")
        self.assertEqual(response.status_code, 400)
        for field in ("name", "email", "amount_kobo", "payment_method"):
            self.assertIn(field, response.data)

    def test_phone_is_optional(self):
        payload = valid_payload()
        payload.pop("phone")
        response = self.client.post(self.create_url, payload, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["customer_phone"], "")

    def test_rejects_invalid_phone_when_provided(self):
        response = self.client.post(
            self.create_url,
            valid_payload(phone="12345"),
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("phone", response.data)

    def test_rejects_protected_client_fields(self):
        response = self.client.post(
            self.create_url,
            valid_payload(
                status="SUCCESS",
                reference="TNY_client_supplied",
                provider_reference="psk_123",
            ),
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("status", response.data)
        self.assertIn("reference", response.data)
        self.assertIn("provider_reference", response.data)
        self.assertEqual(Transaction.objects.count(), 0)

    def test_retrieve_transaction_by_reference(self):
        created = self.client.post(self.create_url, valid_payload(), format="json")
        reference = created.data["reference"]
        response = self.client.get(reverse("transaction-detail", kwargs={"reference": reference}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["reference"], reference)
        self.assertEqual(response.data["status"], TransactionStatus.PENDING)

    def test_unknown_reference_returns_404(self):
        response = self.client.get(
            reverse("transaction-detail", kwargs={"reference": "TNY_does_not_exist"})
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["detail"], "Transaction not found.")

    def test_detail_endpoint_does_not_accept_writes(self):
        created = self.client.post(self.create_url, valid_payload(), format="json")
        url = reverse(
            "transaction-detail",
            kwargs={"reference": created.data["reference"]},
        )
        self.assertEqual(self.client.patch(url, {"status": "SUCCESS"}, format="json").status_code, 405)
        self.assertEqual(self.client.put(url, {"status": "SUCCESS"}, format="json").status_code, 405)
        self.assertEqual(self.client.post(url, {"status": "SUCCESS"}, format="json").status_code, 405)
        txn = Transaction.objects.get()
        self.assertEqual(txn.status, TransactionStatus.PENDING)

    def test_created_transactions_are_never_success(self):
        for method in (PaymentMethod.CARD, PaymentMethod.BANK_TRANSFER):
            response = self.client.post(
                self.create_url,
                valid_payload(payment_method=method, email=f"{method.lower()}@email.com"),
                format="json",
            )
            self.assertEqual(response.status_code, 201)
            self.assertEqual(response.data["status"], TransactionStatus.PENDING)
        self.assertFalse(Transaction.objects.exclude(status=TransactionStatus.PENDING).exists())


@override_settings(TINYPAY_AMOUNTS_KOBO=ALLOWED, TINYPAY_CURRENCY="NGN")
class TransactionServiceTests(TestCase):
    def test_references_are_unique_across_creates(self):
        refs = {
            create_transaction(
                name="Adaeze Okonkwo",
                email=f"user{i}@email.com",
                amount_kobo=2000,
                payment_method=PaymentMethod.CARD,
            ).reference
            for i in range(20)
        }
        self.assertEqual(len(refs), 20)
        self.assertTrue(all(ref.startswith("TNY_") for ref in refs))

    def test_reference_collision_is_retried(self):
        first = create_transaction(
            name="Adaeze Okonkwo",
            email="one@email.com",
            amount_kobo=2000,
            payment_method=PaymentMethod.CARD,
        )
        replacement = generate_reference()
        with patch(
            "payments.services.transactions.generate_reference",
            side_effect=[first.reference, replacement],
        ):
            second = create_transaction(
                name="Adaeze Okonkwo",
                email="two@email.com",
                amount_kobo=3000,
                payment_method=PaymentMethod.BANK_TRANSFER,
            )
        self.assertEqual(second.reference, replacement)
        self.assertNotEqual(first.reference, second.reference)

    def test_reference_allocation_gives_up_after_collisions(self):
        first = create_transaction(
            name="Adaeze Okonkwo",
            email="one@email.com",
            amount_kobo=2000,
            payment_method=PaymentMethod.CARD,
        )
        with patch(
            "payments.services.transactions.generate_reference",
            return_value=first.reference,
        ):
            with self.assertRaises(ReferenceAllocationError):
                create_transaction(
                    name="Adaeze Okonkwo",
                    email="two@email.com",
                    amount_kobo=2000,
                    payment_method=PaymentMethod.CARD,
                )

    def test_service_rejects_unconfigured_amount(self):
        with self.assertRaises(InvalidAmountError):
            create_transaction(
                name="Adaeze Okonkwo",
                email="adaeze@email.com",
                amount_kobo=1,
                payment_method=PaymentMethod.CARD,
            )

    def test_retrieve_unknown_reference_raises(self):
        from payments.exceptions import TransactionNotFound

        with self.assertRaises(TransactionNotFound):
            get_transaction_by_reference("TNY_missing")

    def test_generate_reference_format(self):
        ref = generate_reference()
        self.assertRegex(ref, r"^TNY_[0-9a-f]{32}$")

    def test_integrity_error_on_duplicate_provider_reference_is_blocked(self):
        first = create_transaction(
            name="Adaeze Okonkwo",
            email="one@email.com",
            amount_kobo=2000,
            payment_method=PaymentMethod.CARD,
        )
        first.provider_reference = "psk_duplicate"
        first.save()
        second = create_transaction(
            name="Adaeze Okonkwo",
            email="two@email.com",
            amount_kobo=2000,
            payment_method=PaymentMethod.CARD,
        )
        second.provider_reference = "psk_duplicate"
        with self.assertRaises(IntegrityError):
            second.save()
