import { CircleAlert, LoaderCircle, RefreshCw, ShieldCheck } from 'lucide-react'
import type { ApiHealth } from '../../types'

type HealthBannerProps = {
  status: 'idle' | 'loading' | 'succeeded' | 'failed'
  error: string | null
  health: ApiHealth | null
  onRetry: () => void
}

export function HealthBanner({ status, error, health, onRetry }: HealthBannerProps) {
  if (status === 'loading' || status === 'idle') {
    return (
      <p className="flex items-center gap-2 text-sm text-muted" role="status">
        <LoaderCircle className="size-4 animate-spin" aria-hidden="true" />
        Connecting to tinyPay…
      </p>
    )
  }

  if (status === 'failed') {
    return (
      <div
        className="flex flex-col gap-3 rounded-xl border border-red-200 bg-red-50 px-3 py-3 text-sm text-red-800 sm:flex-row sm:items-center sm:justify-between"
        role="alert"
      >
        <p className="flex items-start gap-2">
          <CircleAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          <span>
            {error ?? 'Unable to reach the tinyPay API.'} Amounts cannot load until the backend is
            available.
          </span>
        </p>
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border border-red-200 bg-white px-3 font-medium text-red-800"
        >
          <RefreshCw className="size-4" aria-hidden="true" />
          Retry
        </button>
      </div>
    )
  }

  if (health?.database === 'unavailable' || health?.status === 'degraded') {
    return (
      <p className="flex items-start gap-2 text-sm text-amber-900" role="status">
        <CircleAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        Service is reachable but not fully healthy. You can still prepare a checkout.
      </p>
    )
  }

  return (
    <p className="flex items-center gap-2 text-sm text-muted" role="status">
      <ShieldCheck className="size-4 text-brand" aria-hidden="true" />
      Connected. Amounts are loaded from the tinyPay API.
    </p>
  )
}
