import { formatNairaFromKobo } from '../../utilities/formatCurrency'

type AmountSelectorProps = {
  amountsKobo: number[]
  selectedKobo: number | null
  loading: boolean
  error?: string
  disabled?: boolean
  onSelect: (amountKobo: number) => void
}

export function AmountSelector({
  amountsKobo,
  selectedKobo,
  loading,
  error,
  disabled = false,
  onSelect,
}: AmountSelectorProps) {
  return (
    <fieldset className="min-w-0" disabled={disabled || loading || amountsKobo.length === 0}>
      <legend className="text-sm font-semibold text-ink">Amount</legend>
      <p className="mt-1 text-sm text-muted" id="amount-hint">
        Choose one of the amounts configured by tinyPay.
      </p>

      {loading ? (
        <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-3" aria-hidden="true">
          {Array.from({ length: 5 }).map((_, index) => (
            <div key={index} className="h-16 animate-pulse rounded-xl bg-line/70" />
          ))}
        </div>
      ) : (
        <div
          className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-3"
          role="radiogroup"
          aria-labelledby="amount-hint"
          aria-invalid={Boolean(error)}
          aria-describedby={error ? 'amount-error' : undefined}
        >
          {amountsKobo.map((amountKobo) => {
            const selected = selectedKobo === amountKobo
            return (
              <button
                key={amountKobo}
                type="button"
                role="radio"
                aria-checked={selected}
                onClick={() => onSelect(amountKobo)}
                className={`min-h-16 rounded-xl border px-3 py-3 text-left transition duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/40 ${
                  selected
                    ? 'border-brand bg-brand/10 text-ink shadow-[0_0_0_1px_rgba(37,99,235,0.35)]'
                    : 'border-line bg-card text-ink hover:border-brand/35 hover:bg-paper'
                }`}
              >
                <span className="block font-serif text-xl tracking-tight">
                  {formatNairaFromKobo(amountKobo)}
                </span>
                {selected ? (
                  <span className="mt-1 block text-xs font-medium text-brand">Selected</span>
                ) : (
                  <span className="mt-1 block text-xs text-muted">Tap to select</span>
                )}
              </button>
            )
          })}
        </div>
      )}

      {error ? (
        <p id="amount-error" className="mt-2 text-sm text-red-700" role="alert">
          {error}
        </p>
      ) : null}
    </fieldset>
  )
}
