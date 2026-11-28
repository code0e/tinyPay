import type { CheckoutErrors, CustomerDetails } from '../../types'

type CustomerDetailsFormProps = {
  customer: CustomerDetails
  errors: CheckoutErrors
  disabled?: boolean
  onChange: (field: keyof CustomerDetails, value: string) => void
}

const fieldClass =
  'mt-2 min-h-12 w-full rounded-xl border border-line bg-card px-3.5 text-base text-ink outline-none transition duration-200 placeholder:text-muted/70 focus:border-brand focus:ring-2 focus:ring-brand/20 disabled:bg-paper'

export function CustomerDetailsForm({
  customer,
  errors,
  disabled = false,
  onChange,
}: CustomerDetailsFormProps) {
  return (
    <div className="grid gap-5">
      <div>
        <label htmlFor="customer-name" className="text-sm font-semibold text-ink">
          Full name
        </label>
        <input
          id="customer-name"
          name="name"
          type="text"
          autoComplete="name"
          value={customer.name}
          disabled={disabled}
          onChange={(event) => onChange('name', event.target.value)}
          className={fieldClass}
          aria-invalid={Boolean(errors.name)}
          aria-describedby={errors.name ? 'name-error' : undefined}
          placeholder="Adaeze Okonkwo"
        />
        {errors.name ? (
          <p id="name-error" className="mt-1.5 text-sm text-red-700" role="alert">
            {errors.name}
          </p>
        ) : null}
      </div>

      <div>
        <label htmlFor="customer-email" className="text-sm font-semibold text-ink">
          Email
        </label>
        <input
          id="customer-email"
          name="email"
          type="email"
          inputMode="email"
          autoComplete="email"
          value={customer.email}
          disabled={disabled}
          onChange={(event) => onChange('email', event.target.value)}
          className={fieldClass}
          aria-invalid={Boolean(errors.email)}
          aria-describedby={errors.email ? 'email-error' : undefined}
          placeholder="adaeze@email.com"
        />
        {errors.email ? (
          <p id="email-error" className="mt-1.5 text-sm text-red-700" role="alert">
            {errors.email}
          </p>
        ) : null}
      </div>

      <div>
        <label htmlFor="customer-phone" className="text-sm font-semibold text-ink">
          Phone number <span className="font-normal text-muted">(optional)</span>
        </label>
        <input
          id="customer-phone"
          name="phone"
          type="tel"
          inputMode="tel"
          autoComplete="tel"
          value={customer.phone}
          disabled={disabled}
          onChange={(event) => onChange('phone', event.target.value)}
          className={fieldClass}
          aria-invalid={Boolean(errors.phone)}
          aria-describedby={errors.phone ? 'phone-error phone-hint' : 'phone-hint'}
          placeholder="0803 123 4567"
        />
        <p id="phone-hint" className="mt-1.5 text-xs text-muted">
          Use a Nigerian number if you include one.
        </p>
        {errors.phone ? (
          <p id="phone-error" className="mt-1 text-sm text-red-700" role="alert">
            {errors.phone}
          </p>
        ) : null}
      </div>
    </div>
  )
}
