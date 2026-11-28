import type { TransactionStatus } from '../types'

export function statusExplanation(status: TransactionStatus): string {
  switch (status) {
    case 'SUCCESS':
      return 'tinyPay confirmed this payment using Paystack verification.'
    case 'FAILED':
      return 'The payment was unsuccessful. tinyPay did not confirm that money was received.'
    case 'CANCELLED':
      return 'The payment was cancelled. tinyPay did not confirm that money was received.'
    default:
      return 'This payment is awaiting confirmation. tinyPay will update it after verification or a Paystack webhook.'
  }
}
