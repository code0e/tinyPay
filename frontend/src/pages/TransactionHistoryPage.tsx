import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { LoaderCircle } from 'lucide-react'
import { TransactionListItem } from '../components/transactions/TransactionListItem'
import { EmptyState } from '../components/ui/EmptyState'
import { PrimaryButton } from '../components/ui/PrimaryButton'
import {
  dropUnavailable,
  loadHistory,
  recoverTransaction,
} from '../features/history/historySlice'
import { useAppDispatch, useAppSelector } from '../hooks/useAppDispatch'
import { AppLayout } from '../layouts/AppLayout'

export function TransactionHistoryPage() {
  const dispatch = useAppDispatch()
  const navigate = useNavigate()
  const { items, status, error, lookupStatus, lookupError } = useAppSelector((state) => state.history)
  const [lookupValue, setLookupValue] = useState('')

  useEffect(() => {
    void dispatch(loadHistory())
  }, [dispatch])

  const available = items.filter((item) => !item.unavailable)
  const missing = items.filter((item) => item.unavailable)
  const empty = status === 'succeeded' && items.length === 0

  async function handleRecover(event: FormEvent) {
    event.preventDefault()
    const result = await dispatch(recoverTransaction(lookupValue))
    if (recoverTransaction.fulfilled.match(result)) {
      setLookupValue('')
      navigate(`/transactions/${result.payload.reference}`)
    }
  }

  return (
    <AppLayout>
      <section className="tp-enter mx-auto w-full max-w-xl">
        <p className="text-xs font-medium tracking-[0.18em] text-muted uppercase">History</p>
        <h1 className="mt-3 font-serif text-4xl font-normal tracking-tight">Your checkouts</h1>
        <p className="mt-3 text-sm leading-6 text-muted">
          This device remembers checkout references only. Amounts and status always come from
          tinyPay, not from the browser.
        </p>

        <form
          className="mt-8 grid gap-3 rounded-2xl border border-line bg-card p-4 sm:p-5"
          onSubmit={(event) => void handleRecover(event)}
        >
          <label htmlFor="lookup-reference" className="text-sm font-semibold">
            Look up a reference
          </label>
          <input
            id="lookup-reference"
            name="reference"
            value={lookupValue}
            onChange={(event) => setLookupValue(event.target.value)}
            placeholder="TNY_…"
            autoComplete="off"
            spellCheck={false}
            className="min-h-12 rounded-xl border border-line bg-card px-3.5 text-sm outline-none transition duration-200 focus:border-brand focus:ring-2 focus:ring-brand/20"
          />
          {lookupError ? (
            <p className="text-sm text-red-700" role="alert">
              {lookupError}
            </p>
          ) : null}
          <PrimaryButton type="submit" loading={lookupStatus === 'loading'}>
            {lookupStatus === 'loading' ? 'Looking up…' : 'Find checkout'}
          </PrimaryButton>
        </form>

        {status === 'loading' || status === 'idle' ? (
          <p className="mt-8 flex items-center gap-2 text-sm text-muted" role="status">
            <LoaderCircle className="size-4 animate-spin" aria-hidden="true" />
            Loading checkouts…
          </p>
        ) : null}

        {status === 'failed' ? (
          <div className="mt-8 rounded-xl border border-red-200 bg-red-50 px-4 py-4 text-sm text-red-800" role="alert">
            <p>{error}</p>
            <button
              type="button"
              onClick={() => void dispatch(loadHistory())}
              className="mt-3 font-medium text-red-900 underline"
            >
              Try again
            </button>
          </div>
        ) : null}

        {empty ? (
          <div className="mt-8">
            <EmptyState
              title="No checkouts yet"
              body="Pay from the home page, or look up a reference above. This list stays on this device only."
              action={
                <Link
                  to="/"
                  className="inline-flex min-h-11 items-center justify-center rounded-xl bg-brand px-4 text-sm font-semibold text-white hover:bg-brand-dark"
                >
                  Go to checkout
                </Link>
              }
            />
          </div>
        ) : null}

        {status === 'succeeded' && missing.length > 0 ? (
          <p className="mt-6 text-sm text-amber-900" role="status">
            Some saved references could not be loaded. They are listed below.
          </p>
        ) : null}

        {status === 'succeeded' && items.length > 0 ? (
          <ul className="mt-6 grid gap-3">
            {available.map((item) => (
              <TransactionListItem key={item.reference} item={item} />
            ))}
            {missing.map((item) => (
              <TransactionListItem
                key={item.reference}
                item={item}
                onRemove={(reference) => dispatch(dropUnavailable(reference))}
              />
            ))}
          </ul>
        ) : null}
      </section>
    </AppLayout>
  )
}
