import { Link } from 'react-router-dom'
import type { HistoryItem } from '../../features/history/historySlice'
import { formatNairaFromKobo } from '../../utilities/formatCurrency'
import { formatDateTime } from '../../utilities/formatDate'
import { paymentMethodLabel } from '../../utilities/paymentMethod'
import { compactTransactionReference } from '../../utilities/transactionReference'
import { StatusBadge } from './StatusBadge'

type TransactionListItemProps = {
  item: HistoryItem
  onRemove?: (reference: string) => void
}

export function TransactionListItem({ item, onRemove }: TransactionListItemProps) {
  if (item.unavailable || !item.transaction) {
    return (
      <li className="rounded-2xl border border-line bg-card px-4 py-4">
        <p className="font-mono text-sm font-medium">
          {compactTransactionReference(item.reference)}
        </p>
        <p className="mt-1 text-sm text-muted">This checkout could not be loaded.</p>
        {onRemove ? (
          <button
            type="button"
            onClick={() => onRemove(item.reference)}
            className="mt-3 text-sm font-medium text-brand hover:text-brand-dark"
          >
            Remove from this device
          </button>
        ) : null}
      </li>
    )
  }

  const txn = item.transaction

  return (
    <li>
      <Link
        to={`/transactions/${txn.reference}`}
        className="block rounded-2xl border border-line bg-card px-4 py-4 transition duration-200 hover:border-brand/35 hover:shadow-[0_1px_2px_rgba(17,17,17,0.04)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/40"
      >
        <div className="flex items-start justify-between gap-3">
          <p className="font-serif text-2xl tracking-tight">{formatNairaFromKobo(txn.amount_kobo)}</p>
          <StatusBadge status={txn.status} />
        </div>
        <p className="mt-2 font-mono text-xs text-muted">{compactTransactionReference(txn.reference)}</p>
        <p className="mt-2 text-sm text-muted">
          {paymentMethodLabel(txn.payment_method)}
          <span className="mx-1.5 text-line" aria-hidden="true">
            ·
          </span>
          {formatDateTime(txn.created_at)}
        </p>
      </Link>
    </li>
  )
}
