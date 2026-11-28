export function isSafePaystackCheckoutUrl(url: string): boolean {
  try {
    const parsed = new URL(url)
    const host = parsed.hostname.toLowerCase()
    return (
      parsed.protocol === 'https:' &&
      (host === 'checkout.paystack.com' ||
        host === 'paystack.com' ||
        host.endsWith('.paystack.com'))
    )
  } catch {
    return false
  }
}
