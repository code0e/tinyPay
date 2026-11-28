from django.contrib import admin

from payments.models import Transaction, WebhookEvent


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "customer_email",
        "amount_kobo",
        "payment_method",
        "status",
        "created_at",
    )
    list_filter = ("status", "payment_method", "currency")
    search_fields = ("reference", "customer_email", "customer_name", "id")
    ordering = ("-created_at",)
    readonly_fields = (
        "id",
        "reference",
        "customer_name",
        "customer_email",
        "customer_phone",
        "amount_kobo",
        "currency",
        "payment_method",
        "status",
        "provider",
        "provider_reference",
        "provider_access_code",
        "metadata",
        "initialized_at",
        "verified_at",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(WebhookEvent)
class WebhookEventAdmin(admin.ModelAdmin):
    list_display = (
        "event_type",
        "event_id",
        "process_status",
        "received_at",
        "processed_at",
    )
    list_filter = ("process_status", "event_type", "provider")
    search_fields = ("event_id", "event_type")
    readonly_fields = (
        "id",
        "provider",
        "event_id",
        "event_type",
        "process_status",
        "failure_reason",
        "transaction",
        "received_at",
        "processed_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
