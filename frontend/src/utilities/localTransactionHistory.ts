import { isTinyPayReference, normalizeTransactionReference } from './transactionReference'

const STORAGE_KEY = 'tinypay.transactionReferences'
const MAX_REFERENCES = 50

function readRaw(): unknown {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) {
      return []
    }
    return JSON.parse(raw)
  } catch {
    return []
  }
}

export function listLocalReferences(): string[] {
  const parsed = readRaw()
  if (!Array.isArray(parsed)) {
    return []
  }
  const seen = new Set<string>()
  const refs: string[] = []
  for (const item of parsed) {
    if (typeof item !== 'string') {
      continue
    }
    const normalized = normalizeTransactionReference(item)
    if (!normalized || seen.has(normalized)) {
      continue
    }
    seen.add(normalized)
    refs.push(normalized)
  }
  return refs.slice(0, MAX_REFERENCES)
}

export function rememberTransactionReference(reference: string): void {
  const normalized = normalizeTransactionReference(reference)
  if (!normalized || !isTinyPayReference(normalized)) {
    return
  }
  const existing = listLocalReferences().filter((item) => item !== normalized)
  const next = [normalized, ...existing].slice(0, MAX_REFERENCES)
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
  } catch {
    // Ignore quota / private-mode failures; history is a convenience only.
  }
}

export function forgetTransactionReference(reference: string): void {
  const normalized = normalizeTransactionReference(reference)
  if (!normalized) {
    return
  }
  const next = listLocalReferences().filter((item) => item !== normalized)
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
  } catch {
    // Ignore storage failures.
  }
}
