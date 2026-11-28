import type { PaymentMethodId } from '../types'

export type PaymentMethodOption = {
  id: PaymentMethodId
  label: string
  description: string
}

export const PAYMENT_METHODS: PaymentMethodOption[] = [
  {
    id: 'card',
    label: 'Card',
    description: 'Pay with a Nigerian debit or credit card.',
  },
  {
    id: 'bank_transfer',
    label: 'Bank transfer',
    description: 'Pay from your bank account with a transfer.',
  },
]
