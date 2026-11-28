import type { ReactNode } from 'react'

type EmptyStateProps = {
  title: string
  body: string
  action?: ReactNode
}

export function EmptyState({ title, body, action }: EmptyStateProps) {
  return (
    <div className="rounded-2xl border border-line bg-card px-6 py-12 text-center">
      <h2 className="font-serif text-2xl font-normal tracking-tight text-ink">{title}</h2>
      <p className="mx-auto mt-3 max-w-sm text-sm leading-6 text-muted">{body}</p>
      {action ? <div className="mt-6">{action}</div> : null}
    </div>
  )
}
