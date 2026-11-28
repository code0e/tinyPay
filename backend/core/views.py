from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from payments.amounts import get_allowed_amounts
from payments.throttling import HealthThrottle


@extend_schema(
    summary="API health check",
    description="Reports API availability and whether PostgreSQL is reachable.",
    responses={
        200: {
            "type": "object",
            "properties": {
                "status": {"type": "string"},
                "service": {"type": "string"},
                "database": {"type": "string"},
                "amounts_kobo": {
                    "type": "array",
                    "items": {"type": "integer"},
                },
            },
        }
    },
)
@api_view(["GET"])
@permission_classes([AllowAny])
@throttle_classes([HealthThrottle])
def health(_request):
    database_status = "connected"
    try:
        connection.ensure_connection()
    except Exception:
        database_status = "unavailable"

    overall = "ok" if database_status == "connected" else "degraded"

    return Response(
        {
            "status": overall,
            "service": "tinyPay",
            "database": database_status,
            "amounts_kobo": get_allowed_amounts(),
        }
    )
