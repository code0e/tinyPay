import hashlib
import logging

from django.conf import settings
from rest_framework.settings import api_settings
from rest_framework.throttling import SimpleRateThrottle

logger = logging.getLogger("payments.throttling")


class TinyPayScopedThrottle(SimpleRateThrottle):
    """Per-IP throttle that ignores client supplied forwarded headers.

    NUM_PROXIES must be 0 unless Django sits behind a trusted proxy. DRF
    otherwise treats X-Forwarded-For as the client identity.
    """

    def allow_request(self, request, view):
        if not getattr(settings, "TINYPAY_THROTTLE_ENABLED", True):
            return True
        return super().allow_request(request, view)

    def get_rate(self):
        return api_settings.DEFAULT_THROTTLE_RATES[self.scope]

    def get_cache_key(self, request, view):
        ident = self.get_ident(request)
        if ident is None:
            return None
        return self.cache_format % {"scope": self.scope, "ident": ident}

    def throttle_failure(self):
        ident = getattr(self, "ident", "") or ""
        digest = hashlib.sha256(ident.encode("utf-8")).hexdigest()[:12]
        logger.warning("Rate limit exceeded scope=%s client=%s", self.scope, digest)
        return super().throttle_failure()


class TransactionCreateThrottle(TinyPayScopedThrottle):
    scope = "transaction_create"


class PaymentInitializeThrottle(TinyPayScopedThrottle):
    scope = "payment_initialize"


class PaymentVerifyThrottle(TinyPayScopedThrottle):
    scope = "payment_verify"


class TransactionRetrieveThrottle(TinyPayScopedThrottle):
    scope = "transaction_retrieve"


class HealthThrottle(TinyPayScopedThrottle):
    scope = "health"
