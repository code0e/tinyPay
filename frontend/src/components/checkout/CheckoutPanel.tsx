import { useEffect, useState } from 'react'
import {
  initializePayment,
  returnToForm,
  setAmountKobo,
  setCustomerField,
  setPaymentMethod,
  submitCheckout,
} from '../../features/checkout/checkoutSlice'
import { useAppDispatch, useAppSelector } from '../../hooks/useAppDispatch'
import { useConfiguredAmounts } from '../../hooks/useConfiguredAmounts'
import type { CheckoutErrors, CustomerDetails } from '../../types'
import { formatNairaFromKobo } from '../../utilities/formatCurrency'
import { paymentMethodLabel } from '../../utilities/paymentMethod'
import { hasCheckoutErrors, validateCheckout } from '../../utilities/validateCheckout'
import { HealthBanner } from '../status/HealthBanner'
import { PrimaryButton } from '../ui/PrimaryButton'
import { AmountSelector } from './AmountSelector'
import { CustomerDetailsForm } from './CustomerDetailsForm'
import { PaymentMethodSelector } from './PaymentMethodSelector'
import { PreparationState } from './PreparationState'

export function CheckoutPanel() {
  const dispatch = useAppDispatch()
  const checkout = useAppSelector((state) => state.checkout)
  const { amountsKobo, health, status, error, retry } = useConfiguredAmounts()
  const [errors, setErrors] = useState<CheckoutErrors>({})

  useEffect(() => {
    if (
      checkout.amountKobo !== null &&
      amountsKobo.length > 0 &&
      !amountsKobo.includes(checkout.amountKobo)
    ) {
      dispatch(setAmountKobo(null))
    }
  }, [amountsKobo, checkout.amountKobo, dispatch])

  const mergedErrors = { ...errors, ...checkout.fieldErrors }
  const submitting = checkout.submitStatus === 'loading'
  const showPrepared =
    submitting || (checkout.step === 'ready' && checkout.transaction !== null)

  function handleCustomerChange(field: keyof CustomerDetails, value: string) {
    dispatch(setCustomerField({ field, value }))
    if (errors[field]) {
      setErrors((current) => {
        const next = { ...current }
        delete next[field]
        return next
      })
    }
  }

  function handleContinue() {
    if (submitting) {
      return
    }

    const nextErrors = validateCheckout({
      amountKobo: checkout.amountKobo,
      allowedAmounts: amountsKobo,
      customer: checkout.customer,
      paymentMethod: checkout.paymentMethod,
    })

    setErrors(nextErrors)

    if (hasCheckoutErrors(nextErrors) || status !== 'succeeded' || amountsKobo.length === 0) {
      return
    }

    void dispatch(submitCheckout())
  }

  async function handlePay() {
    if (checkout.initializeStatus === 'loading' || !checkout.transaction) {
      return
    }
    const result = await dispatch(initializePayment())
    if (initializePayment.fulfilled.match(result)) {
      window.location.assign(result.payload.authorization_url)
    }
  }

  const formDisabled = submitting || status !== 'succeeded'
  const methodLabel = checkout.paymentMethod
    ? paymentMethodLabel(checkout.paymentMethod)
    : null

  return (
    <section className="rounded-2xl border border-line bg-card p-5 shadow-[0_1px_2px_rgba(17,17,17,0.04)] sm:p-7">
      <div className="mb-6">
        <HealthBanner status={status} error={error} health={health} onRetry={retry} />
      </div>

      {showPrepared ? (
        <PreparationState
          preparing={submitting}
          transaction={checkout.transaction}
          initializing={checkout.initializeStatus === 'loading'}
          initializeError={checkout.initializeError}
          onPay={() => {
            void handlePay()
          }}
          onEdit={() => dispatch(returnToForm())}
        />
      ) : (
        <form
          className="grid gap-7"
          onSubmit={(event) => {
            event.preventDefault()
            handleContinue()
          }}
          noValidate
          aria-busy={submitting}
        >
          {checkout.submitError ? (
            <p className="rounded-xl border border-red-200 bg-red-50 px-3 py-3 text-sm text-red-800" role="alert">
              {checkout.submitError}
            </p>
          ) : null}

          <AmountSelector
            amountsKobo={amountsKobo}
            selectedKobo={checkout.amountKobo}
            loading={status === 'loading' || status === 'idle'}
            error={mergedErrors.amountKobo}
            disabled={formDisabled}
            onSelect={(amountKobo) => {
              dispatch(setAmountKobo(amountKobo))
              if (errors.amountKobo) {
                setErrors((current) => {
                  const next = { ...current }
                  delete next.amountKobo
                  return next
                })
              }
            }}
          />

          <CustomerDetailsForm
            customer={checkout.customer}
            errors={mergedErrors}
            disabled={formDisabled}
            onChange={handleCustomerChange}
          />

          <PaymentMethodSelector
            selected={checkout.paymentMethod}
            error={mergedErrors.paymentMethod}
            disabled={formDisabled}
            onSelect={(method) => {
              dispatch(setPaymentMethod(method))
              if (errors.paymentMethod) {
                setErrors((current) => {
                  const next = { ...current }
                  delete next.paymentMethod
                  return next
                })
              }
            }}
          />

          {checkout.amountKobo !== null || methodLabel ? (
            <div className="rounded-xl border border-line bg-paper/70 px-4 py-4">
              <p className="text-xs font-medium tracking-[0.14em] text-muted uppercase">Summary</p>
              <p className="mt-2 font-serif text-2xl tracking-tight text-ink">
                {checkout.amountKobo !== null ? formatNairaFromKobo(checkout.amountKobo) : 'Select an amount'}
              </p>
              <p className="mt-1 text-sm text-muted">
                {methodLabel ? `Paying by ${methodLabel.toLowerCase()}.` : 'Choose a payment method.'}
              </p>
            </div>
          ) : null}

          <PrimaryButton
            type="submit"
            loading={submitting}
            disabled={submitting || status !== 'succeeded' || amountsKobo.length === 0}
          >
            {submitting ? 'Creating checkout…' : 'Continue to payment'}
          </PrimaryButton>

          <p className="text-center text-xs leading-5 text-muted">
            tinyPay confirms payments after Paystack reports a result. This page is not used as proof of payment.
          </p>
        </form>
      )}
    </section>
  )
}
