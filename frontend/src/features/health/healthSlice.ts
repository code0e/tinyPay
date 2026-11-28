import { createAsyncThunk, createSlice } from '@reduxjs/toolkit'
import axios from 'axios'
import { getHealth } from '../../services/api'
import type { ApiHealth } from '../../types'

type HealthState = {
  data: ApiHealth | null
  status: 'idle' | 'loading' | 'succeeded' | 'failed'
  error: string | null
}

const initialState: HealthState = {
  data: null,
  status: 'idle',
  error: null,
}

export const fetchHealth = createAsyncThunk('health/fetch', async (_, { rejectWithValue }) => {
  try {
    return await getHealth()
  } catch (error) {
    if (axios.isAxiosError(error) && !error.response) {
      return rejectWithValue('Unable to reach the tinyPay API.')
    }
    throw error
  }
})

const healthSlice = createSlice({
  name: 'health',
  initialState,
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(fetchHealth.pending, (state) => {
        state.status = 'loading'
        state.error = null
      })
      .addCase(fetchHealth.fulfilled, (state, action) => {
        state.status = 'succeeded'
        state.data = action.payload
      })
      .addCase(fetchHealth.rejected, (state, action) => {
        state.status = 'failed'
        state.error =
          (typeof action.payload === 'string' && action.payload) ||
          action.error.message ||
          'Unable to reach the tinyPay API.'
      })
  },
})

export default healthSlice.reducer
