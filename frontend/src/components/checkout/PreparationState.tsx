import { ArrowLeft, Clock3, LoaderCircle } from 'lucide-react'
import type { Transaction } from '../../types'
import { formatNairaFromKobo } from '../../utilities/formatCurrency'
import { paymentMethodLabel } from '../../utilities/paymentMethod'
import { PrimaryButton } from '../ui/PrimaryButton'

type PreparationStateProps = {
  preparing: boolean
  transaction: Transaction | null
  initializing: boolean
  initializeError: string | null
  onPay: () => void
  onEdit: () => void
}

export function PreparationState({
  preparing,
  transaction,
  initializing,
  initializeError,
  onPay,
  onEdit,
}: PreparationStateProps) {
  if (preparing || !transaction) {
    return (
      <div className="flex min-h-64 flex-col items-center justify-center py-10 text-center" role="status">
        <LoaderCircle className="size-8 animate-spin text-brand" aria-hidden="true" />
        <h2 className="mt-4 font-serif text-2xl tracking-tight">Creating your checkout</h2>
        <p className="mt-2 max-w-sm text-sm leading-6 text-muted">
          Saving this payment with tinyPay. No charge is being made.
        </p>
      </div>
    )
  }

  return (
    <div className="grid gap-5">
      <div className="rounded-xl border border-line bg-paper px-4 py-4">
        <p className="inline-flex items-center gap-2 text-sm font-medium text-ink">
          <Clock3 className="size-4 text-brand" aria-hidden="true" />
          Checkout recorded as {transaction.status}
        </p>
        <p className="mt-2 text-sm leading-6 text-muted">
          Payment has not been completed. Continue to Paystack when you are ready. tinyPay will not
          mark this as paid until verification succeeds.
        </p>
      </div>

      <p className="font-serif text-3xl tracking-tight">{formatNairaFromKobo(transaction.amount_kobo)}</p>

      <dl className="grid gap-3 text-sm">
        <div className="flex items-start justify-between gap-4">
          <dt className="text-muted">Reference</dt>
          <dd className="text-right font-mono text-xs font-medium break-all sm:text-sm">
            {transaction.reference}
          </dd>
        </div>
        <div className="flex items-start justify-between gap-4">
          <dt className="text-muted">Customer</dt>
          <dd className="text-right font-medium">{transaction.customer_name}</dd>
        </div>
        <div className="flex items-start justify-between gap-4">
          <dt className="text-muted">Email</dt>
          <dd className="text-right font-medium break-all">{transaction.customer_email}</dd>
        </div>
        {transaction.customer_phone ? (
          <div className="flex items-start justify-between gap-4">
            <dt className="text-muted">Phone</dt>
            <dd className="font-medium">{transaction.customer_phone}</dd>
          </div>
        ) : null}
        <div className="flex items-start justify-between gap-4">
          <dt className="text-muted">Method</dt>
          <dd className="font-medium">{paymentMethodLabel(transaction.payment_method)}</dd>
        </div>
        <div className="flex items-start justify-between gap-4">
          <dt className="text-muted">Status</dt>
          <dd className="font-medium">{transaction.status}</dd>
        </div>
      </dl>

      {initializeError ? (
        <p className="rounded-xl border border-red-200 bg-red-50 px-3 py-3 text-sm text-red-800" role="alert">
          {initializeError}
        </p>
      ) : null}

      <div className="grid gap-2">
        <PrimaryButton onClick={onPay} loading={initializing}>
          {initializing ? 'Starting payment…' : 'Proceed to payment'}
        </PrimaryButton>
        <PrimaryButton variant="secondary" onClick={onEdit} disabled={initializing}>
          <ArrowLeft className="size-4" aria-hidden="true" />
          Edit details
        </PrimaryButton>
      </div>
    </div>
  )
}
