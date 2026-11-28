from django.urls import path

from payments.views import (
    PaymentInitializeView,
    PaymentVerifyView,
    PaystackWebhookView,
    TransactionCreateView,
    TransactionDetailView,
)

urlpatterns = [
    path(
        "webhooks/paystack/",
        PaystackWebhookView.as_view(),
        name="paystack-webhook",
    ),
    path(
        "transactions/",
        TransactionCreateView.as_view(),
        name="transaction-create",
    ),
    path(
        "transactions/<str:reference>/initialize/",
        PaymentInitializeView.as_view(),
        name="transaction-initialize",
    ),
    path(
        "transactions/<str:reference>/verify/",
        PaymentVerifyView.as_view(),
        name="transaction-verify",
    ),
    path(
        "transactions/<str:reference>/",
        TransactionDetailView.as_view(),
        name="transaction-detail",
    ),
]
