import { Link } from 'react-router-dom'

type WordmarkProps = {
  compact?: boolean
}

export function Wordmark({ compact = false }: WordmarkProps) {
  return (
    <Link
      to="/"
      className="inline-flex items-center gap-2.5 rounded-lg outline-none focus-visible:ring-2 focus-visible:ring-brand/40"
      aria-label="tinyPay home"
    >
      <span
        className="grid size-8 place-items-center rounded-lg bg-brand font-serif text-lg leading-none text-white italic"
        aria-hidden="true"
      >
        t
      </span>
      <span
        className={`font-serif tracking-tight ${compact ? 'text-lg' : 'text-xl'} text-ink`}
      >
        tinyPay
      </span>
    </Link>
  )
}
