import type { CheckoutErrors, CustomerDetails, PaymentMethodId } from '../types'

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const NIGERIAN_PHONE_PATTERN = /^(?:(?:\+234|234)[789]\d{9}|0[789]\d{9})$/
const NAME_PATTERN = /^[A-Za-z][A-Za-z\s'.-]{1,79}$/

type CheckoutInput = {
  amountKobo: number | null
  allowedAmounts: number[]
  customer: CustomerDetails
  paymentMethod: PaymentMethodId | null
}

export function validateCheckout({
  amountKobo,
  allowedAmounts,
  customer,
  paymentMethod,
}: CheckoutInput): CheckoutErrors {
  const errors: CheckoutErrors = {}
  const name = customer.name.trim()
  const email = customer.email.trim()
  const phone = customer.phone.replace(/\s+/g, '')

  if (amountKobo === null) {
    errors.amountKobo = 'Select an amount to continue.'
  } else if (!allowedAmounts.includes(amountKobo)) {
    errors.amountKobo = 'Select one of the available amounts.'
  }

  if (!name) {
    errors.name = 'Enter the customer name.'
  } else if (!NAME_PATTERN.test(name)) {
    errors.name = 'Use a full name with letters only.'
  }

  if (!email) {
    errors.email = 'Enter an email address.'
  } else if (!EMAIL_PATTERN.test(email)) {
    errors.email = 'Enter a valid email address.'
  }

  if (phone && !NIGERIAN_PHONE_PATTERN.test(phone)) {
    errors.phone = 'Enter a valid Nigerian phone number, or leave this blank.'
  }

  if (!paymentMethod) {
    errors.paymentMethod = 'Choose card or bank transfer.'
  }

  return errors
}

export function hasCheckoutErrors(errors: CheckoutErrors): boolean {
  return Object.keys(errors).length > 0
}
