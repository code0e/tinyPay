import { createAsyncThunk, createSlice, type PayloadAction } from '@reduxjs/toolkit'
import { createTransaction, initializeTransactionPayment } from '../../services/api'
import type {
  CheckoutErrors,
  CheckoutStep,
  CustomerDetails,
  PaymentInitializeResponse,
  PaymentMethodId,
  SubmitStatus,
  Transaction,
} from '../../types'
import { rememberTransactionReference } from '../../utilities/localTransactionHistory'
import { mapApiError, type MappedApiError } from '../../utilities/mapApiError'
import { toApiPaymentMethod } from '../../utilities/paymentMethod'
import { isSafePaystackCheckoutUrl } from '../../utilities/paystackUrl'
import type { RootState } from '../../store'

type CheckoutState = {
  amountKobo: number | null
  customer: CustomerDetails
  paymentMethod: PaymentMethodId | null
  step: CheckoutStep
  submitStatus: SubmitStatus
  submitError: string | null
  fieldErrors: CheckoutErrors
  transaction: Transaction | null
  initializeStatus: SubmitStatus
  initializeError: string | null
}

const initialState: CheckoutState = {
  amountKobo: null,
  customer: {
    name: '',
    email: '',
    phone: '',
  },
  paymentMethod: null,
  step: 'collect',
  submitStatus: 'idle',
  submitError: null,
  fieldErrors: {},
  transaction: null,
  initializeStatus: 'idle',
  initializeError: null,
}

export const submitCheckout = createAsyncThunk<
  Transaction,
  void,
  { state: RootState; rejectValue: MappedApiError }
>(
  'checkout/submit',
  async (_arg, { getState, rejectWithValue }) => {
    const { amountKobo, customer, paymentMethod } = getState().checkout

    if (amountKobo === null || paymentMethod === null) {
      return rejectWithValue({
        message: 'Complete the checkout details before continuing.',
        fields: {},
      })
    }

    const phone = customer.phone.replace(/\s+/g, '')
    const payload = {
      name: customer.name.trim(),
      email: customer.email.trim(),
      amount_kobo: amountKobo,
      payment_method: toApiPaymentMethod(paymentMethod),
      ...(phone ? { phone } : {}),
    }

    try {
      const created = await createTransaction(payload)
      rememberTransactionReference(created.reference)
      return created
    } catch (error) {
      return rejectWithValue(mapApiError(error))
    }
  },
  {
    condition: (_arg, { getState }) => getState().checkout.submitStatus !== 'loading',
  },
)

export const initializePayment = createAsyncThunk<
  PaymentInitializeResponse,
  void,
  { state: RootState; rejectValue: MappedApiError }
>(
  'checkout/initializePayment',
  async (_arg, { getState, rejectWithValue }) => {
    const transaction = getState().checkout.transaction
    if (!transaction) {
      return rejectWithValue({
        message: 'Create a checkout before starting payment.',
        fields: {},
      })
    }

    try {
      const result = await initializeTransactionPayment(transaction.reference)
      if (!isSafePaystackCheckoutUrl(result.authorization_url)) {
        return rejectWithValue({
          message: 'Payment could not be started securely. Try again.',
          fields: {},
        })
      }
      if (result.reference !== transaction.reference) {
        return rejectWithValue({
          message: 'Payment could not be started securely. Try again.',
          fields: {},
        })
      }
      return result
    } catch (error) {
      return rejectWithValue(mapApiError(error))
    }
  },
  {
    condition: (_arg, { getState }) => {
      const { initializeStatus, transaction } = getState().checkout
      return initializeStatus !== 'loading' && transaction !== null
    },
  },
)

const checkoutSlice = createSlice({
  name: 'checkout',
  initialState,
  reducers: {
    setAmountKobo(state, action: PayloadAction<number | null>) {
      state.amountKobo = action.payload
      delete state.fieldErrors.amountKobo
    },
    setCustomerField(
      state,
      action: PayloadAction<{ field: keyof CustomerDetails; value: string }>,
    ) {
      state.customer[action.payload.field] = action.payload.value
      delete state.fieldErrors[action.payload.field]
    },
    setPaymentMethod(state, action: PayloadAction<PaymentMethodId>) {
      state.paymentMethod = action.payload
      delete state.fieldErrors.paymentMethod
    },
    clearSubmitError(state) {
      state.submitError = null
    },
    returnToForm(state) {
      state.step = 'collect'
      state.submitStatus = 'idle'
      state.submitError = null
      state.fieldErrors = {}
      state.transaction = null
      state.initializeStatus = 'idle'
      state.initializeError = null
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(submitCheckout.pending, (state) => {
        state.submitStatus = 'loading'
        state.submitError = null
        state.fieldErrors = {}
        state.step = 'preparing'
        state.transaction = null
      })
      .addCase(submitCheckout.fulfilled, (state, action) => {
        state.submitStatus = 'succeeded'
        state.transaction = action.payload
        state.step = 'ready'
        state.submitError = null
      })
      .addCase(submitCheckout.rejected, (state, action) => {
        if (action.meta.aborted || action.meta.condition) {
          return
        }
        state.submitStatus = 'failed'
        state.step = 'collect'
        state.transaction = null
        if (action.payload) {
          state.submitError = action.payload.message
          state.fieldErrors = action.payload.fields
        } else {
          state.submitError = 'Could not create this checkout. Try again.'
        }
      })
      .addCase(initializePayment.pending, (state) => {
        state.initializeStatus = 'loading'
        state.initializeError = null
      })
      .addCase(initializePayment.fulfilled, (state, action) => {
        state.initializeStatus = 'succeeded'
        state.initializeError = null
        if (state.transaction && action.payload.status) {
          state.transaction.status = action.payload.status
        }
      })
      .addCase(initializePayment.rejected, (state, action) => {
        if (action.meta.aborted || action.meta.condition) {
          return
        }
        state.initializeStatus = 'failed'
        state.initializeError = action.payload?.message ?? 'Unable to start payment. Try again.'
      })
  },
})

export const {
  setAmountKobo,
  setCustomerField,
  setPaymentMethod,
  clearSubmitError,
  returnToForm,
} = checkoutSlice.actions

export default checkoutSlice.reducer
