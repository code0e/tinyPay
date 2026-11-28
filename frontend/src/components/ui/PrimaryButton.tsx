import { LoaderCircle } from 'lucide-react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'

type PrimaryButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  loading?: boolean
  variant?: 'primary' | 'secondary'
  children: ReactNode
}

export function PrimaryButton({
  loading = false,
  variant = 'primary',
  children,
  className = '',
  disabled,
  type = 'button',
  ...props
}: PrimaryButtonProps) {
  const palette =
    variant === 'primary'
      ? 'bg-brand text-white shadow-[0_1px_0_rgba(30,58,138,0.18)] hover:bg-brand-dark disabled:bg-brand/45'
      : 'border border-line bg-card text-ink hover:bg-paper disabled:opacity-60'

  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={`inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-xl px-4 text-sm font-semibold tracking-tight transition duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/40 disabled:cursor-not-allowed ${palette} ${className}`}
      {...props}
    >
      {loading ? <LoaderCircle className="size-4 animate-spin" aria-hidden="true" /> : null}
      {children}
    </button>
  )
}
