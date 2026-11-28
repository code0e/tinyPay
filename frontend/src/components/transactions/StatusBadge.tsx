import type { TransactionStatus } from '../../types'

const STYLES: Record<TransactionStatus, string> = {
  PENDING: 'border-amber-200/80 bg-amber-50 text-amber-900',
  SUCCESS: 'border-emerald-200/80 bg-emerald-50 text-emerald-900',
  FAILED: 'border-red-200/80 bg-red-50 text-red-800',
  CANCELLED: 'border-line bg-paper text-muted',
}

export function StatusBadge({ status }: { status: TransactionStatus }) {
  return (
    <span
      className={`inline-flex rounded-full border px-2.5 py-0.5 text-xs font-medium tracking-wide ${STYLES[status]}`}
    >
      {status}
    </span>
  )
}
