from drf_spectacular.utils import OpenApiExample, OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from payments.exceptions import (
    InvalidAmountError,
    InvalidPaymentMethodError,
    InvalidWebhookSignature,
    MalformedWebhookError,
    PaystackInitializeError,
    PaystackNotConfiguredError,
    PaystackVerifyError,
    ReferenceAllocationError,
    TransactionNotFound,
    TransactionNotInitializable,
)
from payments.serializers import (
    PaymentInitializeResponseSerializer,
    PaymentVerifyResponseSerializer,
    TransactionCreateSerializer,
    TransactionReadSerializer,
)
from payments.services.transactions import (
    create_transaction,
    get_transaction_by_reference,
    initialize_payment,
    verify_payment,
)
from payments.services.webhooks import process_paystack_webhook
from payments.throttling import (
    PaymentInitializeThrottle,
    PaymentVerifyThrottle,
    TransactionCreateThrottle,
    TransactionRetrieveThrottle,
)


class TransactionCreateView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [TransactionCreateThrottle]

    @extend_schema(
        summary="Create a payment transaction",
        description=(
            "Creates a PENDING tinyPay transaction. Amounts must match configured "
            "kobo values. The client cannot set status, reference, or provider fields. "
            "No payment is processed in this phase."
        ),
        request=TransactionCreateSerializer,
        responses={
            201: TransactionReadSerializer,
            400: OpenApiResponse(description="Validation error."),
            503: OpenApiResponse(description="Could not allocate a unique reference."),
        },
        examples=[
            OpenApiExample(
                "Create card checkout",
                value={
                    "name": "Adaeze Okonkwo",
                    "email": "adaeze@email.com",
                    "phone": "08031234567",
                    "amount_kobo": 5000,
                    "payment_method": "CARD",
                },
                request_only=True,
            ),
        ],
    )
    def post(self, request):
        serializer = TransactionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            txn = create_transaction(
                name=serializer.validated_data["name"],
                email=serializer.validated_data["email"],
                phone=serializer.validated_data.get("phone", ""),
                amount_kobo=serializer.validated_data["amount_kobo"],
                payment_method=serializer.validated_data["payment_method"],
            )
        except (InvalidAmountError, InvalidPaymentMethodError) as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except ReferenceAllocationError:
            return Response(
                {"detail": "Unable to create transaction. Try again."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(
            TransactionReadSerializer(txn).data,
            status=status.HTTP_201_CREATED,
        )


class TransactionDetailView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [TransactionRetrieveThrottle]

    @extend_schema(
        summary="Retrieve a transaction by reference",
        description=(
            "Returns safe transaction fields. Status cannot be changed through this endpoint."
        ),
        responses={
            200: TransactionReadSerializer,
            404: OpenApiResponse(description="Unknown transaction reference."),
        },
    )
    def get(self, request, reference: str):
        del request
        try:
            txn = get_transaction_by_reference(reference)
        except TransactionNotFound:
            return Response(
                {"detail": "Transaction not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(TransactionReadSerializer(txn).data)


class PaymentInitializeView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [PaymentInitializeThrottle]

    @extend_schema(
        summary="Initialize Paystack checkout",
        description=(
            "Starts Paystack test-mode checkout for an existing PENDING transaction. "
            "Amount, email, currency, and reference are taken from the database. "
            "The transaction remains PENDING until a later verification phase."
        ),
        request=None,
        responses={
            200: PaymentInitializeResponseSerializer,
            400: OpenApiResponse(description="Request body is not allowed, or amount is invalid."),
            404: OpenApiResponse(description="Unknown transaction reference."),
            409: OpenApiResponse(description="Transaction is not eligible for payment."),
            502: OpenApiResponse(description="Paystack could not start checkout."),
            503: OpenApiResponse(description="Paystack is not configured."),
        },
    )
    def post(self, request, reference: str):
        if request.data:
            return Response(
                {"detail": "This endpoint does not accept payment fields from the client."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            txn, result = initialize_payment(reference)
        except TransactionNotFound:
            return Response(
                {"detail": "Transaction not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except InvalidAmountError:
            return Response(
                {"detail": "This amount is no longer available."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except TransactionNotInitializable as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        except PaystackNotConfiguredError:
            return Response(
                {"detail": "Payment is temporarily unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except PaystackInitializeError:
            return Response(
                {"detail": "Unable to start payment. Try again."},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except Exception:
            return Response(
                {"detail": "Unable to start payment. Try again."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        return Response(
            PaymentInitializeResponseSerializer(
                {
                    "reference": txn.reference,
                    "authorization_url": result.authorization_url,
                    "status": txn.status,
                }
            ).data
        )


class PaymentVerifyView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [PaymentVerifyThrottle]

    @extend_schema(
        summary="Verify a Paystack payment",
        description=(
            "Confirms a tinyPay transaction with Paystack using the stored reference. "
            "The client cannot send amount, status, or payment outcome. SUCCESS is set "
            "only after amount, currency, and reference checks pass."
        ),
        request=None,
        responses={
            200: PaymentVerifyResponseSerializer,
            400: OpenApiResponse(description="Request body is not allowed."),
            404: OpenApiResponse(description="Unknown transaction reference."),
            502: OpenApiResponse(description="Paystack verification failed."),
            503: OpenApiResponse(description="Paystack is not configured."),
        },
    )
    def post(self, request, reference: str):
        if request.data:
            return Response(
                {"detail": "This endpoint does not accept payment fields from the client."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            txn, message = verify_payment(reference)
        except TransactionNotFound:
            return Response(
                {"detail": "Transaction not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except PaystackNotConfiguredError:
            return Response(
                {"detail": "Payment is temporarily unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except PaystackVerifyError:
            return Response(
                {"detail": "Unable to confirm this payment. Try again."},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except Exception:
            return Response(
                {"detail": "Unable to confirm this payment. Try again."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        return Response(
            PaymentVerifyResponseSerializer(
                {
                    "reference": txn.reference,
                    "amount_kobo": txn.amount_kobo,
                    "currency": txn.currency,
                    "status": txn.status,
                    "verified_at": txn.verified_at,
                    "message": message,
                }
            ).data
        )


class PaystackWebhookView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]
    parser_classes: list = []
    throttle_classes: list = []

    @extend_schema(
        summary="Paystack webhook",
        description=(
            "Receives Paystack events. The raw body is authenticated with HMAC-SHA512 "
            "using x-paystack-signature. Only charge.success can confirm a payment, and "
            "only after amount, currency, and reference checks."
        ),
        request=None,
        responses={
            200: OpenApiResponse(description="Event accepted, ignored, or already processed."),
            400: OpenApiResponse(description="Invalid signature or malformed payload."),
            503: OpenApiResponse(description="Paystack is not configured."),
        },
    )
    def post(self, request):
        signature = request.META.get("HTTP_X_PAYSTACK_SIGNATURE")
        try:
            result = process_paystack_webhook(request.body, signature)
        except PaystackNotConfiguredError:
            return Response(
                {"detail": "Payment is temporarily unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except InvalidWebhookSignature:
            return Response(
                {"detail": "Invalid signature."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except MalformedWebhookError:
            return Response(
                {"detail": "Malformed payload."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception:
            return Response(
                {"detail": "Unable to process webhook."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        return Response({"detail": result.message}, status=result.http_status)
