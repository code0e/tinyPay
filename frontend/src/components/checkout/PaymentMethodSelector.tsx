import { Building2, CreditCard } from 'lucide-react'
import { PAYMENT_METHODS } from '../../constants/paymentMethods'
import type { PaymentMethodId } from '../../types'

type PaymentMethodSelectorProps = {
  selected: PaymentMethodId | null
  error?: string
  disabled?: boolean
  onSelect: (method: PaymentMethodId) => void
}

const icons = {
  card: CreditCard,
  bank_transfer: Building2,
}

export function PaymentMethodSelector({
  selected,
  error,
  disabled = false,
  onSelect,
}: PaymentMethodSelectorProps) {
  return (
    <fieldset disabled={disabled}>
      <legend className="text-sm font-semibold text-ink">Payment method</legend>
      <p className="mt-1 text-sm text-muted" id="method-hint">
        Choose card or bank transfer.
      </p>

      <div
        className="mt-4 grid gap-2"
        role="radiogroup"
        aria-labelledby="method-hint"
        aria-invalid={Boolean(error)}
        aria-describedby={error ? 'method-error' : undefined}
      >
        {PAYMENT_METHODS.map((method) => {
          const Icon = icons[method.id]
          const isSelected = selected === method.id
          return (
            <button
              key={method.id}
              type="button"
              role="radio"
              aria-checked={isSelected}
              onClick={() => onSelect(method.id)}
              className={`flex min-h-16 items-center gap-3 rounded-xl border px-3.5 py-3 text-left transition duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/40 ${
                isSelected
                  ? 'border-brand bg-brand/10 shadow-[0_0_0_1px_rgba(37,99,235,0.28)]'
                  : 'border-line bg-card hover:border-brand/35'
              }`}
            >
              <span
                className={`grid size-10 shrink-0 place-items-center rounded-lg ${
                  isSelected ? 'bg-brand text-white' : 'bg-paper text-brand'
                }`}
                aria-hidden="true"
              >
                <Icon className="size-5" />
              </span>
              <span>
                <span className="block text-sm font-semibold text-ink">{method.label}</span>
                <span className="mt-0.5 block text-sm text-muted">{method.description}</span>
              </span>
            </button>
          )
        })}
      </div>

      {error ? (
        <p id="method-error" className="mt-2 text-sm text-red-700" role="alert">
          {error}
        </p>
      ) : null}
    </fieldset>
  )
}
