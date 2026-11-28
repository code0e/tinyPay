from __future__ import annotations

import hashlib
import hmac
import json
import logging
import urllib.error
import urllib.request
from dataclasses import dataclass
from urllib.parse import quote, urlparse

from django.conf import settings

from payments.exceptions import (
    InvalidWebhookSignature,
    MalformedWebhookError,
    PaystackInitializeError,
    PaystackNotConfiguredError,
    PaystackRequestError,
    PaystackVerifyError,
)
from payments.models import PaymentMethod

logger = logging.getLogger("payments.paystack")

PAYSTACK_TIMEOUT_SECONDS = 15
ALLOWED_CHECKOUT_HOSTS = frozenset(
    {
        "checkout.paystack.com",
        "paystack.com",
        "www.paystack.com",
    }
)

CHANNEL_HINTS = {
    PaymentMethod.CARD: ["card"],
    PaymentMethod.BANK_TRANSFER: ["bank_transfer"],
}


@dataclass(frozen=True)
class PaystackInitializeResult:
    authorization_url: str
    access_code: str
    reference: str


@dataclass(frozen=True)
class PaystackVerifySnapshot:
    payment_status: str
    reference: str
    amount_kobo: int
    currency: str
    provider_id: str | None
    metadata: dict


def _secret_key() -> str:
    return (getattr(settings, "PAYSTACK_SECRET_KEY", "") or "").strip()


def _base_url() -> str:
    return getattr(settings, "PAYSTACK_BASE_URL", "https://api.paystack.co").rstrip("/")


def is_paystack_checkout_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    if parsed.scheme != "https" or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    return host in ALLOWED_CHECKOUT_HOSTS or host.endswith(".paystack.com")


def _paystack_base_is_trusted() -> bool:
    parsed = urlparse(_base_url())
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or host != "api.paystack.co":
        return bool(getattr(settings, "PAYSTACK_ALLOW_CUSTOM_BASE", False))
    return True


def request_paystack(path: str, payload: dict | None = None, *, method: str = "POST") -> dict:
    """Call Paystack. Never log the secret or customer payment details."""
    secret = _secret_key()
    if not secret:
        raise PaystackNotConfiguredError()
    if not _paystack_base_is_trusted():
        logger.warning("Paystack base URL is not trusted")
        raise PaystackNotConfiguredError()

    url = f"{_base_url()}{path}"
    body = json.dumps(payload).encode("utf-8") if payload is not None and method != "GET" else None
    request = urllib.request.Request(
        url,
        data=body,
        method=method,
        headers={
            "Authorization": f"Bearer {secret}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=PAYSTACK_TIMEOUT_SECONDS) as response:
            raw = response.read().decode("utf-8")
            status_code = response.status
    except urllib.error.HTTPError as exc:
        logger.warning("Paystack HTTP error code=%s", exc.code)
        raise PaystackRequestError() from exc
    except urllib.error.URLError as exc:
        logger.warning("Paystack network error")
        raise PaystackRequestError() from exc
    except TimeoutError as exc:
        logger.warning("Paystack timeout")
        raise PaystackRequestError() from exc

    if status_code >= 400:
        logger.warning("Paystack unexpected status code=%s", status_code)
        raise PaystackRequestError()

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        logger.warning("Paystack returned non-JSON")
        raise PaystackRequestError() from exc

    if not isinstance(parsed, dict):
        raise PaystackRequestError()
    return parsed


def initialize_paystack_transaction(
    *,
    email: str,
    amount_kobo: int,
    currency: str,
    reference: str,
    payment_method: str,
    transaction_id: str,
) -> PaystackInitializeResult:
    payload: dict = {
        "email": email,
        "amount": int(amount_kobo),
        "currency": currency,
        "reference": reference,
        "metadata": {
            "tinypay_transaction_id": transaction_id,
        },
    }
    channels = CHANNEL_HINTS.get(payment_method)
    if channels:
        payload["channels"] = channels

    callback_url = (getattr(settings, "PAYSTACK_CALLBACK_URL", "") or "").strip()
    if callback_url:
        payload["callback_url"] = callback_url

    logger.info("Initializing Paystack checkout for reference=%s", reference)
    try:
        parsed = request_paystack("/transaction/initialize", payload)
    except PaystackRequestError as exc:
        raise PaystackInitializeError() from exc

    if parsed.get("status") is not True:
        logger.warning("Paystack initialize rejected for reference=%s", reference)
        raise PaystackInitializeError()

    data = parsed.get("data")
    if not isinstance(data, dict):
        raise PaystackInitializeError()

    authorization_url = data.get("authorization_url")
    access_code = data.get("access_code")
    returned_reference = data.get("reference")

    if not isinstance(authorization_url, str) or not authorization_url:
        raise PaystackInitializeError()
    if not is_paystack_checkout_url(authorization_url):
        logger.warning("Paystack returned an untrusted authorization URL")
        raise PaystackInitializeError()
    if not isinstance(access_code, str) or not access_code:
        raise PaystackInitializeError()
    if returned_reference != reference:
        logger.warning("Paystack reference mismatch for reference=%s", reference)
        raise PaystackInitializeError()

    return PaystackInitializeResult(
        authorization_url=authorization_url,
        access_code=access_code,
        reference=returned_reference,
    )


def verify_paystack_transaction(reference: str) -> PaystackVerifySnapshot:
    path = f"/transaction/verify/{quote(reference, safe='')}"
    logger.info("Verifying Paystack transaction for reference=%s", reference)
    try:
        parsed = request_paystack(path, method="GET")
    except PaystackRequestError as exc:
        raise PaystackVerifyError() from exc

    if parsed.get("status") is not True:
        logger.warning("Paystack verify API status was not true for reference=%s", reference)
        raise PaystackVerifyError()

    data = parsed.get("data")
    if not isinstance(data, dict):
        raise PaystackVerifyError()

    payment_status = data.get("status")
    returned_reference = data.get("reference")
    amount = data.get("amount")
    currency = data.get("currency")
    provider_id = data.get("id")
    metadata = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}

    try:
        amount_kobo = int(amount)
    except (TypeError, ValueError) as exc:
        raise PaystackVerifyError() from exc

    if not isinstance(payment_status, str) or not payment_status:
        raise PaystackVerifyError()
    if not isinstance(returned_reference, str) or not returned_reference:
        raise PaystackVerifyError()
    if not isinstance(currency, str) or not currency:
        raise PaystackVerifyError()

    return PaystackVerifySnapshot(
        payment_status=payment_status.lower(),
        reference=returned_reference,
        amount_kobo=amount_kobo,
        currency=currency.upper(),
        provider_id=str(provider_id) if provider_id is not None else None,
        metadata=metadata,
    )


def verify_webhook_signature(raw_body: bytes, signature: str | None) -> None:
    """Validate x-paystack-signature as HMAC-SHA512 of the raw body."""
    secret = _secret_key()
    if not secret:
        raise PaystackNotConfiguredError()
    if not signature or not isinstance(signature, str):
        logger.warning("Paystack webhook missing signature")
        raise InvalidWebhookSignature()
    provided = signature.strip().lower()
    expected = hmac.new(
        secret.encode("utf-8"),
        raw_body,
        hashlib.sha512,
    ).hexdigest()
    try:
        matched = hmac.compare_digest(expected, provided)
    except (TypeError, ValueError):
        logger.warning("Paystack webhook signature rejected")
        raise InvalidWebhookSignature()
    if not matched:
        logger.warning("Paystack webhook signature rejected")
        raise InvalidWebhookSignature()


def snapshot_from_charge_data(data: dict) -> PaystackVerifySnapshot:
    payment_status = data.get("status")
    reference = data.get("reference")
    amount = data.get("amount")
    currency = data.get("currency")
    provider_id = data.get("id")
    metadata = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
    try:
        amount_kobo = int(amount)
    except (TypeError, ValueError) as exc:
        raise MalformedWebhookError() from exc
    if not isinstance(payment_status, str) or not payment_status:
        raise MalformedWebhookError()
    if not isinstance(reference, str) or not reference:
        raise MalformedWebhookError()
    if not isinstance(currency, str) or not currency:
        raise MalformedWebhookError()
    return PaystackVerifySnapshot(
        payment_status=payment_status.lower(),
        reference=reference,
        amount_kobo=amount_kobo,
        currency=currency.upper(),
        provider_id=str(provider_id) if provider_id is not None else None,
        metadata=metadata,
    )
