const REFERENCE_PATTERN = /^TNY_([0-9a-f]{32})$/i

export function isTinyPayReference(value: string): boolean {
  return REFERENCE_PATTERN.test(value.trim())
}

export function normalizeTransactionReference(value: string): string | null {
  const match = value.trim().match(REFERENCE_PATTERN)
  if (!match) {
    return null
  }
  return `TNY_${match[1].toLowerCase()}`
}

export function compactTransactionReference(reference: string): string {
  const normalized = normalizeTransactionReference(reference) ?? reference.trim()
  if (!normalized.startsWith('TNY_') || normalized.length < 12) {
    return normalized
  }
  const hex = normalized.slice(4)
  return `TNY_${hex.slice(0, 4)}…${hex.slice(-4)}`
}
