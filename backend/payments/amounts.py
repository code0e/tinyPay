from django.conf import settings


def get_allowed_amounts() -> list[int]:
    """Return configured checkout amounts in kobo.

    The single source of truth is TINYPAY_AMOUNTS_KOBO in settings/env.
    """
    return [int(amount) for amount in settings.TINYPAY_AMOUNTS_KOBO]


def get_currency() -> str:
    return getattr(settings, "TINYPAY_CURRENCY", "NGN")


def is_allowed_amount(amount_kobo: int) -> bool:
    return int(amount_kobo) in get_allowed_amounts()
