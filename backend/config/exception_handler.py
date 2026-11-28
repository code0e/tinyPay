import logging

from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger("payments")


def tinypay_exception_handler(exc, context):
    """Return DRF errors as usual. Never send stack traces to clients."""
    response = drf_exception_handler(exc, context)
    if response is not None:
        return response

    logger.exception("Unhandled API error")
    return Response(
        {"detail": "Unable to complete this request. Try again."},
        status=500,
    )
