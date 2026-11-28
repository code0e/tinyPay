export type ApiHealth = {
  status: 'ok' | 'degraded'
  service: string
  database: 'connected' | 'unavailable'
  amounts_kobo: number[]
}

export type PaymentMethodId = 'card' | 'bank_transfer'

export type ApiPaymentMethod = 'CARD' | 'BANK_TRANSFER'

export type TransactionStatus = 'PENDING' | 'SUCCESS' | 'FAILED' | 'CANCELLED'

export type CheckoutStep = 'collect' | 'preparing' | 'ready'

export type SubmitStatus = 'idle' | 'loading' | 'succeeded' | 'failed'

export type CreateTransactionRequest = {
  name: string
  email: string
  phone?: string
  amount_kobo: number
  payment_method: ApiPaymentMethod
}

export type PaymentInitializeResponse = {
  reference: string
  authorization_url: string
  status: TransactionStatus
}

export type PaymentVerifyResponse = {
  reference: string
  amount_kobo: number
  currency: string
  status: TransactionStatus
  verified_at: string | null
  message: string
}

export type Transaction = {
  id: string
  reference: string
  customer_name: string
  customer_email: string
  customer_phone: string
  amount_kobo: number
  currency: string
  payment_method: ApiPaymentMethod
  status: TransactionStatus
  created_at: string
  verified_at: string | null
}

export type CustomerDetails = {
  name: string
  email: string
  phone: string
}

export type CheckoutField = 'amountKobo' | 'name' | 'email' | 'phone' | 'paymentMethod'

export type CheckoutErrors = Partial<Record<CheckoutField, string>>
