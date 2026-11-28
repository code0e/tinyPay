from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass

from django.db import IntegrityError, transaction
from django.utils import timezone

from payments.exceptions import (
    InvalidWebhookSignature,
    MalformedWebhookError,
    PaystackNotConfiguredError,
    TransactionNotFound,
)
from payments.models import (
    Transaction,
    WebhookEvent,
    WebhookProcessStatus,
)
from payments.services.paystack import (
    snapshot_from_charge_data,
    verify_webhook_signature,
)
from payments.services.transactions import apply_provider_snapshot

logger = logging.getLogger("payments.webhooks")

SUPPORTED_EVENTS = frozenset({"charge.success"})


@dataclass(frozen=True)
class WebhookResult:
    http_status: int
    message: str


def _event_id(event_type: str, payload: dict, raw_body: bytes) -> str:
    data = payload.get("data")
    if isinstance(data, dict) and data.get("id") is not None:
        return str(data["id"])
    digest = hashlib.sha256(raw_body).hexdigest()
    return f"{event_type}:{digest}"


def _mark_event(
    event: WebhookEvent,
    status: str,
    *,
    reason: str = "",
    txn: Transaction | None = None,
) -> None:
    event.process_status = status
    event.failure_reason = reason[:120]
    event.processed_at = timezone.now()
    if txn is not None:
        event.transaction = txn
    event.save(
        update_fields=[
            "process_status",
            "failure_reason",
            "processed_at",
            "transaction",
        ]
    )


def process_paystack_webhook(raw_body: bytes, signature: str | None) -> WebhookResult:
    verify_webhook_signature(raw_body, signature)

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise MalformedWebhookError() from exc

    if not isinstance(payload, dict):
        raise MalformedWebhookError()

    event_type = payload.get("event")
    if not isinstance(event_type, str) or not event_type:
        logger.warning("Paystack webhook missing event type")
        return WebhookResult(200, "ignored")

    event_id = _event_id(event_type, payload, raw_body)

    try:
        with transaction.atomic():
            event, created = WebhookEvent.objects.select_for_update().get_or_create(
                provider="paystack",
                event_type=event_type,
                event_id=event_id,
                defaults={"process_status": WebhookProcessStatus.RECEIVED},
            )
            if not created and event.process_status in {
                WebhookProcessStatus.PROCESSED,
                WebhookProcessStatus.IGNORED,
            }:
                return WebhookResult(200, "duplicate")
            return _handle_event(event, event_type, payload)
    except IntegrityError:
        return WebhookResult(200, "duplicate")


def _handle_event(event: WebhookEvent, event_type: str, payload: dict) -> WebhookResult:
    if event_type not in SUPPORTED_EVENTS:
        _mark_event(event, WebhookProcessStatus.IGNORED, reason="unsupported event")
        return WebhookResult(200, "ignored")

    data = payload.get("data")
    if not isinstance(data, dict):
        _mark_event(event, WebhookProcessStatus.IGNORED, reason="invalid event structure")
        return WebhookResult(200, "ignored")

    try:
        snapshot = snapshot_from_charge_data(data)
    except MalformedWebhookError:
        _mark_event(event, WebhookProcessStatus.IGNORED, reason="missing payment fields")
        logger.warning("Paystack charge.success webhook missing required fields")
        return WebhookResult(200, "ignored")

    if snapshot.payment_status != "success":
        _mark_event(event, WebhookProcessStatus.IGNORED, reason="charge not successful")
        logger.warning("charge.success webhook did not contain a successful charge")
        return WebhookResult(200, "ignored")

    try:
        txn, _message = apply_provider_snapshot(snapshot.reference, snapshot)
    except TransactionNotFound:
        _mark_event(event, WebhookProcessStatus.IGNORED, reason="unknown transaction")
        logger.warning("Webhook for unknown tinyPay reference")
        return WebhookResult(200, "ignored")

    _mark_event(event, WebhookProcessStatus.PROCESSED, txn=txn)
    return WebhookResult(200, "processed")
