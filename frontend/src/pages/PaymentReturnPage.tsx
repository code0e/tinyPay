import { useEffect, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { CheckCircle2, CircleAlert, Clock3, LoaderCircle } from 'lucide-react'
import { PrimaryButton } from '../components/ui/PrimaryButton'
import { verifyPayment } from '../features/payments/verifySlice'
import { useAppDispatch, useAppSelector } from '../hooks/useAppDispatch'
import { AppLayout } from '../layouts/AppLayout'
import { formatNairaFromKobo } from '../utilities/formatCurrency'
import { isTinyPayReference } from '../utilities/transactionReference'

export function PaymentReturnPage() {
  const dispatch = useAppDispatch()
  const [params] = useSearchParams()
  const rawReference = (params.get('reference') ?? params.get('trxref') ?? '').trim()
  const { status, error, result } = useAppSelector((state) => state.verify)

  useEffect(() => {
    if (!isTinyPayReference(rawReference)) {
      return
    }
    void dispatch(verifyPayment(rawReference))
  }, [dispatch, rawReference])

  const missingReference = !rawReference
  const invalidReference = Boolean(rawReference) && !isTinyPayReference(rawReference)

  return (
    <AppLayout>
      <section className="tp-enter mx-auto w-full max-w-md rounded-2xl border border-line bg-card p-5 shadow-[0_1px_2px_rgba(17,17,17,0.04)] sm:p-7">
        {missingReference ? (
          <ResultBlock
            icon={CircleAlert}
            title="Payment reference missing"
            body="tinyPay could not tell which checkout to confirm. Return home and start again, or use the reference from your checkout screen."
            tone="warn"
          />
        ) : null}

        {invalidReference ? (
          <ResultBlock
            icon={CircleAlert}
            title="Payment reference is not valid"
            body="The return link did not contain a tinyPay reference. Payment is not confirmed from this URL."
            tone="warn"
          />
        ) : null}

        {!missingReference &&
        !invalidReference &&
        (status === 'loading' || (status === 'idle' && !result)) ? (
          <div className="flex min-h-56 flex-col items-center justify-center py-10 text-center" role="status">
            <LoaderCircle className="size-8 animate-spin text-brand" aria-hidden="true" />
            <h1 className="mt-4 font-serif text-2xl tracking-tight">Verifying payment</h1>
            <p className="mt-2 text-sm leading-6 text-muted">
              Checking this checkout with tinyPay. The return link is not proof of payment.
            </p>
          </div>
        ) : null}

        {!missingReference && !invalidReference && status === 'failed' ? (
          <ResultBlock
            icon={CircleAlert}
            title="Verification unavailable"
            body={error ?? 'tinyPay could not confirm this payment. Try again.'}
            tone="warn"
            action={
              <PrimaryButton
                onClick={() => {
                  void dispatch(verifyPayment(rawReference))
                }}
              >
                Try again
              </PrimaryButton>
            }
          />
        ) : null}

        {!missingReference && !invalidReference && status === 'succeeded' && result ? (
          <VerifiedResult result={result} onRetry={() => void dispatch(verifyPayment(rawReference))} />
        ) : null}

        <div className="mt-8 flex flex-col items-center gap-3 text-center text-sm">
          {rawReference && isTinyPayReference(rawReference) ? (
            <Link
              to={`/transactions/${rawReference}`}
              className="font-medium text-brand hover:text-brand-dark"
            >
              View transaction details
            </Link>
          ) : null}
          <Link to="/transactions" className="font-medium text-muted hover:text-ink">
            Go to history
          </Link>
          <Link to="/" className="font-medium text-muted hover:text-ink">
            Back to checkout
          </Link>
        </div>
      </section>
    </AppLayout>
  )
}

function VerifiedResult({
  result,
  onRetry,
}: {
  result: {
    reference: string
    amount_kobo: number
    currency: string
    status: string
    message: string
  }
  onRetry: () => void
}) {
  if (result.status === 'SUCCESS') {
    return (
      <ResultBlock
        icon={CheckCircle2}
        title="Payment confirmed"
        body={result.message}
        tone="ok"
        details={result}
      />
    )
  }

  if (result.status === 'FAILED') {
    return (
      <ResultBlock
        icon={CircleAlert}
        title="Payment unsuccessful"
        body={result.message}
        tone="warn"
        details={result}
      />
    )
  }

  if (result.status === 'CANCELLED') {
    return (
      <ResultBlock
        icon={CircleAlert}
        title="Payment cancelled"
        body={result.message}
        tone="neutral"
        details={result}
      />
    )
  }

  return (
    <ResultBlock
      icon={Clock3}
      title="Payment pending"
      body={result.message}
      tone="pending"
      details={result}
      action={
        <PrimaryButton onClick={onRetry}>Check again</PrimaryButton>
      }
    />
  )
}

function ResultBlock({
  icon: Icon,
  title,
  body,
  tone,
  details,
  action,
}: {
  icon: typeof CheckCircle2
  title: string
  body: string
  tone: 'ok' | 'warn' | 'neutral' | 'pending'
  details?: {
    reference: string
    amount_kobo: number
    currency: string
    status: string
  }
  action?: ReactNode
}) {
  const iconClass =
    tone === 'ok'
      ? 'text-emerald-700'
      : tone === 'warn'
        ? 'text-red-700'
        : tone === 'pending'
          ? 'text-amber-700'
          : 'text-muted'

  return (
    <div>
      <Icon className={`size-8 ${iconClass}`} aria-hidden="true" />
      <h1 className="mt-4 font-serif text-3xl tracking-tight">{title}</h1>
      <p className="mt-3 text-sm leading-6 text-muted">{body}</p>
      {details ? (
        <dl className="mt-6 grid gap-3 border-t border-line pt-5 text-sm">
          <div className="flex items-start justify-between gap-4">
            <dt className="text-muted">Amount</dt>
            <dd className="font-serif text-lg tracking-tight">
              {formatNairaFromKobo(details.amount_kobo)}
            </dd>
          </div>
          <div className="flex items-start justify-between gap-4">
            <dt className="text-muted">Currency</dt>
            <dd className="font-medium">{details.currency}</dd>
          </div>
          <div className="flex items-start justify-between gap-4">
            <dt className="text-muted">Reference</dt>
            <dd className="text-right font-mono text-xs font-medium break-all sm:text-sm">
              {details.reference}
            </dd>
          </div>
          <div className="flex items-start justify-between gap-4">
            <dt className="text-muted">Status</dt>
            <dd className="font-medium">{details.status}</dd>
          </div>
        </dl>
      ) : null}
      {action ? <div className="mt-5">{action}</div> : null}
    </div>
  )
}
