import axios from 'axios'
import type {
  ApiHealth,
  CreateTransactionRequest,
  PaymentInitializeResponse,
  PaymentVerifyResponse,
  Transaction,
} from '../types'
import { isTinyPayReference } from '../utilities/transactionReference'

function requireTinyPayReference(reference: string): string {
  const trimmed = reference.trim()
  if (!isTinyPayReference(trimmed)) {
    const error = new Error('Transaction not found.')
    error.name = 'ClientValidationError'
    throw error
  }
  return trimmed
}

function resolveApiBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL
  if (typeof configured === 'string' && configured.trim()) {
    return configured.trim().replace(/\/$/, '')
  }
  return '/api'
}

export const API_BASE_URL = resolveApiBaseUrl()

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 8000,
})


export async function getHealth(): Promise<ApiHealth> {
  const response = await api.get<ApiHealth>('/health/')
  return response.data
}

export async function createTransaction(
  payload: CreateTransactionRequest,
): Promise<Transaction> {
  const response = await api.post<Transaction>('/payments/transactions/', payload)
  return response.data
}

export async function getTransaction(reference: string): Promise<Transaction> {
  const safeReference = requireTinyPayReference(reference)
  const response = await api.get<Transaction>(
    `/payments/transactions/${encodeURIComponent(safeReference)}/`,
  )
  return response.data
}

export async function initializeTransactionPayment(
  reference: string,
): Promise<PaymentInitializeResponse> {
  const safeReference = requireTinyPayReference(reference)
  const response = await api.post<PaymentInitializeResponse>(
    `/payments/transactions/${encodeURIComponent(safeReference)}/initialize/`,
    {},
    { timeout: 20000 },
  )
  return response.data
}

export async function verifyTransactionPayment(
  reference: string,
): Promise<PaymentVerifyResponse> {
  const safeReference = requireTinyPayReference(reference)
  const response = await api.post<PaymentVerifyResponse>(
    `/payments/transactions/${encodeURIComponent(safeReference)}/verify/`,
    {},
    { timeout: 20000 },
  )
  return response.data
}

export default api
