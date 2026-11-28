import type { ApiPaymentMethod, PaymentMethodId } from '../types'

export function toApiPaymentMethod(method: PaymentMethodId): ApiPaymentMethod {
  return method === 'card' ? 'CARD' : 'BANK_TRANSFER'
}

export function paymentMethodLabel(method: ApiPaymentMethod | PaymentMethodId): string {
  if (method === 'CARD' || method === 'card') {
    return 'Card'
  }
  return 'Bank transfer'
}
