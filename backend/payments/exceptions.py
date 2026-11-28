class PaymentsError(Exception):
    """Base error for the payments domain."""


class InvalidAmountError(PaymentsError):
    def __init__(self, amount_kobo: int):
        self.amount_kobo = amount_kobo
        super().__init__("Amount is not an allowed tinyPay amount.")


class InvalidPaymentMethodError(PaymentsError):
    def __init__(self, payment_method: str):
        self.payment_method = payment_method
        super().__init__("Payment method is not supported.")


class ReferenceAllocationError(PaymentsError):
    def __init__(self):
        super().__init__("Unable to allocate a unique transaction reference.")


class TransactionNotFound(PaymentsError):
    def __init__(self):
        super().__init__("Transaction not found.")


class TransactionNotInitializable(PaymentsError):
    def __init__(self, reason: str = "This transaction cannot be paid."):
        super().__init__(reason)


class PaystackNotConfiguredError(PaymentsError):
    def __init__(self):
        super().__init__("Payment is temporarily unavailable.")


class PaystackRequestError(PaymentsError):
    def __init__(self, message: str = "Unable to reach the payment provider. Try again."):
        super().__init__(message)


class PaystackInitializeError(PaystackRequestError):
    def __init__(self):
        super().__init__("Unable to start payment. Try again.")


class PaystackVerifyError(PaystackRequestError):
    def __init__(self):
        super().__init__("Unable to confirm this payment. Try again.")


class InvalidWebhookSignature(PaymentsError):
    def __init__(self):
        super().__init__("Invalid webhook signature.")


class MalformedWebhookError(PaymentsError):
    def __init__(self):
        super().__init__("Malformed webhook payload.")
