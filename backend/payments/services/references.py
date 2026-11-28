import re
import secrets

REFERENCE_PREFIX = "TNY_"
REFERENCE_RANDOM_BYTES = 16
REFERENCE_PATTERN = re.compile(r"^TNY_([0-9a-f]{32})$", re.IGNORECASE)


def generate_reference() -> str:
    """Create an unguessable server-side Paystack-ready reference.

    Format: TNY_ + 32 hex characters. Callers must persist with a unique
    constraint and retry on collision.
    """
    return f"{REFERENCE_PREFIX}{secrets.token_hex(REFERENCE_RANDOM_BYTES)}"


def normalize_reference(value: str | None) -> str | None:
    if not value or not isinstance(value, str):
        return None
    match = REFERENCE_PATTERN.fullmatch(value.strip())
    if not match:
        return None
    return f"{REFERENCE_PREFIX}{match.group(1).lower()}"
