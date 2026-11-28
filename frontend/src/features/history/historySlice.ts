import { createAsyncThunk, createSlice, type PayloadAction } from '@reduxjs/toolkit'
import axios from 'axios'
import { getTransaction } from '../../services/api'
import type { SubmitStatus, Transaction } from '../../types'
import {
  forgetTransactionReference,
  listLocalReferences,
  rememberTransactionReference,
} from '../../utilities/localTransactionHistory'
import { mapApiError, type MappedApiError } from '../../utilities/mapApiError'
import { normalizeTransactionReference } from '../../utilities/transactionReference'
import type { RootState } from '../../store'

export type HistoryItem = {
  reference: string
  transaction: Transaction | null
  unavailable: boolean
}

type HistoryState = {
  items: HistoryItem[]
  status: SubmitStatus
  error: string | null
  lookupStatus: SubmitStatus
  lookupError: string | null
}

const initialState: HistoryState = {
  items: [],
  status: 'idle',
  error: null,
  lookupStatus: 'idle',
  lookupError: null,
}

export const loadHistory = createAsyncThunk<HistoryItem[], void, { state: RootState }>(
  'history/load',
  async () => {
    const refs = listLocalReferences()
    return Promise.all(
      refs.map(async (reference) => {
        try {
          const transaction = await getTransaction(reference)
          return { reference, transaction, unavailable: false }
        } catch {
          return { reference, transaction: null, unavailable: true }
        }
      }),
    )
  },
  {
    condition: (_arg, { getState }) => getState().history.status !== 'loading',
  },
)

export const recoverTransaction = createAsyncThunk<
  Transaction,
  string,
  { rejectValue: MappedApiError }
>(
  'history/recover',
  async (rawReference, { rejectWithValue }) => {
    const reference = normalizeTransactionReference(rawReference)
    if (!reference) {
      return rejectWithValue({
        message: 'Enter a valid tinyPay reference.',
        fields: {},
      })
    }
    try {
      const transaction = await getTransaction(reference)
      rememberTransactionReference(transaction.reference)
      return transaction
    } catch (error) {
      if (axios.isAxiosError(error) && error.response?.status === 404) {
        return rejectWithValue({
          message: 'No checkout was found for that reference.',
          fields: {},
        })
      }
      return rejectWithValue(mapApiError(error))
    }
  },
)

const historySlice = createSlice({
  name: 'history',
  initialState,
  reducers: {
    clearLookupError(state) {
      state.lookupError = null
    },
    dropUnavailable(state, action: PayloadAction<string>) {
      forgetTransactionReference(action.payload)
      state.items = state.items.filter((item) => item.reference !== action.payload)
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(loadHistory.pending, (state) => {
        state.status = 'loading'
        state.error = null
      })
      .addCase(loadHistory.fulfilled, (state, action) => {
        state.status = 'succeeded'
        state.items = action.payload
      })
      .addCase(loadHistory.rejected, (state, action) => {
        if (action.meta.aborted || action.meta.condition) {
          return
        }
        state.status = 'failed'
        state.error = 'Unable to load checkout history.'
      })
      .addCase(recoverTransaction.pending, (state) => {
        state.lookupStatus = 'loading'
        state.lookupError = null
      })
      .addCase(recoverTransaction.fulfilled, (state, action) => {
        state.lookupStatus = 'succeeded'
        const next: HistoryItem = {
          reference: action.payload.reference,
          transaction: action.payload,
          unavailable: false,
        }
        state.items = [
          next,
          ...state.items.filter((item) => item.reference !== action.payload.reference),
        ]
      })
      .addCase(recoverTransaction.rejected, (state, action) => {
        if (action.meta.aborted || action.meta.condition) {
          return
        }
        state.lookupStatus = 'failed'
        state.lookupError = action.payload?.message ?? 'No checkout was found for that reference.'
      })
  },
})

export const { clearLookupError, dropUnavailable } = historySlice.actions
export default historySlice.reducer
