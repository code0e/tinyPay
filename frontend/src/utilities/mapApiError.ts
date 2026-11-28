import axios from 'axios'
import type { CheckoutErrors } from '../types'

export type MappedApiError = {
  message: string
  fields: CheckoutErrors
}

const FIELD_MAP: Record<string, keyof CheckoutErrors> = {
  name: 'name',
  email: 'email',
  phone: 'phone',
  amount_kobo: 'amountKobo',
  payment_method: 'paymentMethod',
}

function firstMessage(value: unknown): string | null {
  if (typeof value === 'string' && value.trim()) {
    return value
  }
  if (Array.isArray(value) && typeof value[0] === 'string' && value[0].trim()) {
    return value[0]
  }
  return null
}

export function mapApiError(error: unknown): MappedApiError {
  if (!axios.isAxiosError(error)) {
    return {
      message: 'Something went wrong. Try again.',
      fields: {},
    }
  }

  if (!error.response) {
    return {
      message: 'Unable to reach tinyPay. Check your connection and try again.',
      fields: {},
    }
  }

  const status = error.response.status
  const data = error.response.data
  const fields: CheckoutErrors = {}

  if (data && typeof data === 'object' && !Array.isArray(data)) {
    const record = data as Record<string, unknown>
    for (const [key, value] of Object.entries(record)) {
      const field = FIELD_MAP[key]
      const message = firstMessage(value)
      if (field && message) {
        fields[field] = message
      }
    }

    const detail = firstMessage(record.detail)
    if (detail) {
      return { message: detail, fields }
    }
  }

  if (Object.keys(fields).length > 0) {
    return {
      message: 'Check the highlighted fields and try again.',
      fields,
    }
  }

  if (status === 400) {
    return { message: 'Some checkout details could not be accepted. Try again.', fields }
  }

  if (status === 409) {
    return { message: 'This checkout cannot be paid. Start again from the form.', fields }
  }

  if (status === 502) {
    return { message: 'Unable to start payment. Try again.', fields }
  }

  if (status === 503) {
    return { message: 'tinyPay could not start this checkout. Try again.', fields }
  }

  if (status >= 500) {
    return { message: 'tinyPay is unavailable right now. Try again shortly.', fields }
  }

  return { message: 'Could not create this checkout. Try again.', fields }
}
