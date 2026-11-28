import { createAsyncThunk, createSlice } from '@reduxjs/toolkit'
import { verifyTransactionPayment } from '../../services/api'
import type { PaymentVerifyResponse, SubmitStatus } from '../../types'
import { rememberTransactionReference } from '../../utilities/localTransactionHistory'
import { mapApiError, type MappedApiError } from '../../utilities/mapApiError'
import { isTinyPayReference } from '../../utilities/transactionReference'
import type { RootState } from '../../store'

type VerifyState = {
  status: SubmitStatus
  error: string | null
  result: PaymentVerifyResponse | null
  lastReference: string | null
}

const initialState: VerifyState = {
  status: 'idle',
  error: null,
  result: null,
  lastReference: null,
}

export const verifyPayment = createAsyncThunk<
  PaymentVerifyResponse,
  string,
  { state: RootState; rejectValue: MappedApiError }
>(
  'verify/run',
  async (reference, { rejectWithValue }) => {
    const trimmed = reference.trim()
    if (!isTinyPayReference(trimmed)) {
      return rejectWithValue({
        message: 'This payment reference is not valid.',
        fields: {},
      })
    }
    try {
      const verified = await verifyTransactionPayment(trimmed)
      rememberTransactionReference(verified.reference)
      return verified
    } catch (error) {
      return rejectWithValue(mapApiError(error))
    }
  },
  {
    condition: (reference, { getState }) => {
      const current = getState().verify
      if (current.status === 'loading') {
        return false
      }
      if (
        current.status === 'succeeded' &&
        current.lastReference === reference &&
        current.result?.status === 'SUCCESS'
      ) {
        return false
      }
      return true
    },
  },
)

const verifySlice = createSlice({
  name: 'verify',
  initialState,
  reducers: {
    resetVerify() {
      return initialState
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(verifyPayment.pending, (state, action) => {
        state.status = 'loading'
        state.error = null
        state.result = null
        state.lastReference = action.meta.arg
      })
      .addCase(verifyPayment.fulfilled, (state, action) => {
        state.status = 'succeeded'
        state.result = action.payload
        state.error = null
        state.lastReference = action.payload.reference
      })
      .addCase(verifyPayment.rejected, (state, action) => {
        if (action.meta.aborted || action.meta.condition) {
          return
        }
        state.status = 'failed'
        state.error = action.payload?.message ?? 'Unable to confirm this payment. Try again.'
      })
  },
})

export const { resetVerify } = verifySlice.actions
export default verifySlice.reducer
