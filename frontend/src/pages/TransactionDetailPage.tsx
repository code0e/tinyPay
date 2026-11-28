import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, LoaderCircle } from 'lucide-react'
import { CopyReferenceButton } from '../components/transactions/CopyReferenceButton'
import { StatusBadge } from '../components/transactions/StatusBadge'
import { PrimaryButton } from '../components/ui/PrimaryButton'
import { getTransaction, verifyTransactionPayment } from '../services/api'
import type { Transaction } from '../types'
import { formatNairaFromKobo } from '../utilities/formatCurrency'
import { formatDateTime } from '../utilities/formatDate'
import { rememberTransactionReference } from '../utilities/localTransactionHistory'
import { mapApiError } from '../utilities/mapApiError'
import { paymentMethodLabel } from '../utilities/paymentMethod'
import { statusExplanation } from '../utilities/statusCopy'
import { isTinyPayReference, normalizeTransactionReference } from '../utilities/transactionReference'
import { AppLayout } from '../layouts/AppLayout'

export function TransactionDetailPage() {
  const { reference: rawReference = '' } = useParams()
  const reference = normalizeTransactionReference(rawReference) ?? rawReference.trim()
  return <TransactionDetailBody key={reference} reference={reference} />
}

function TransactionDetailBody({ reference }: { reference: string }) {
  const valid = isTinyPayReference(reference)

  const [transaction, setTransaction] = useState<Transaction | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [loading, setLoading] = useState(valid)
  const [unknown, setUnknown] = useState(!valid)
  const [verifying, setVerifying] = useState(false)
  const [verifyError, setVerifyError] = useState<string | null>(null)

  useEffect(() => {
    if (!valid) {
      return
    }

    let cancelled = false

    void getTransaction(reference)
      .then((data) => {
        if (cancelled) {
          return
        }
        rememberTransactionReference(data.reference)
        setTransaction(data)
      })
      .catch((error) => {
        if (cancelled) {
          return
        }
        const mapped = mapApiError(error)
        if (mapped.message === 'Transaction not found.') {
          setUnknown(true)
          setTransaction(null)
        } else {
          setLoadError(mapped.message)
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false)
        }
      })

    return () => {
      cancelled = true
    }
  }, [reference, valid])

  async function checkStatus() {
    if (verifying || !transaction || transaction.status !== 'PENDING') {
      return
    }
    setVerifying(true)
    setVerifyError(null)
    try {
      await verifyTransactionPayment(transaction.reference)
      const refreshed = await getTransaction(transaction.reference)
      rememberTransactionReference(refreshed.reference)
      setTransaction(refreshed)
    } catch (error) {
      setVerifyError(mapApiError(error).message)
    } finally {
      setVerifying(false)
    }
  }

  return (
    <AppLayout>
      <section className="tp-enter mx-auto w-full max-w-md rounded-2xl border border-line bg-card p-5 shadow-[0_1px_2px_rgba(17,17,17,0.04)] sm:p-7">
        <Link
          to="/transactions"
          className="inline-flex items-center gap-2 text-sm font-medium text-muted transition hover:text-ink focus-visible:rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/40"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          Back to history
        </Link>

        {!valid || unknown ? (
          <div className="mt-8">
            <h1 className="font-serif text-3xl tracking-tight">Checkout not found</h1>
            <p className="mt-3 text-sm leading-6 text-muted">
              tinyPay could not load this reference. Check the link, or look it up from history.
            </p>
          </div>
        ) : null}

        {valid && loading ? (
          <p className="mt-12 flex items-center justify-center gap-2 text-sm text-muted" role="status">
            <LoaderCircle className="size-4 animate-spin" aria-hidden="true" />
            Loading checkout…
          </p>
        ) : null}

        {loadError ? (
          <div className="mt-8 rounded-xl border border-red-200 bg-red-50 px-4 py-4 text-sm text-red-800" role="alert">
            <p>{loadError}</p>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="mt-3 font-medium underline"
            >
              Try again
            </button>
          </div>
        ) : null}

        {transaction && !loading ? (
          <div className="mt-8">
            <div className="flex items-start justify-between gap-3">
              <p className="text-xs font-medium tracking-[0.16em] text-muted uppercase">Receipt</p>
              <StatusBadge status={transaction.status} />
            </div>
            <p className="mt-3 font-serif text-4xl tracking-tight">
              {formatNairaFromKobo(transaction.amount_kobo)}
            </p>
            <p className="mt-2 text-sm leading-6 text-muted">{statusExplanation(transaction.status)}</p>

            <dl className="mt-6 grid gap-3 border-t border-line pt-5 text-sm">
              <div className="flex items-start justify-between gap-4">
                <dt className="text-muted">Currency</dt>
                <dd className="font-medium">{transaction.currency}</dd>
              </div>
              <div className="flex items-start justify-between gap-4">
                <dt className="text-muted">Reference</dt>
                <dd className="text-right font-mono text-xs font-medium break-all sm:text-sm">
                  {transaction.reference}
                </dd>
              </div>
              <div className="flex items-start justify-between gap-4">
                <dt className="text-muted">Method</dt>
                <dd className="font-medium">{paymentMethodLabel(transaction.payment_method)}</dd>
              </div>
              <div className="flex items-start justify-between gap-4">
                <dt className="text-muted">Created</dt>
                <dd className="font-medium">{formatDateTime(transaction.created_at)}</dd>
              </div>
              <div className="flex items-start justify-between gap-4">
                <dt className="text-muted">Verified</dt>
                <dd className="font-medium">{formatDateTime(transaction.verified_at)}</dd>
              </div>
              <div className="flex items-start justify-between gap-4">
                <dt className="text-muted">Status</dt>
                <dd className="font-medium">{transaction.status}</dd>
              </div>
            </dl>

            <div className="mt-5">
              <CopyReferenceButton reference={transaction.reference} />
            </div>

            {verifyError ? (
              <p className="mt-4 text-sm text-red-700" role="alert">
                {verifyError}
              </p>
            ) : null}

            {transaction.status === 'PENDING' ? (
              <PrimaryButton
                className="mt-4"
                onClick={() => {
                  void checkStatus()
                }}
                loading={verifying}
              >
                {verifying ? 'Checking status…' : 'Check payment status'}
              </PrimaryButton>
            ) : null}
          </div>
        ) : null}
      </section>
    </AppLayout>
  )
}
