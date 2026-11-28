import { configureStore } from '@reduxjs/toolkit'
import checkoutReducer from '../features/checkout/checkoutSlice'
import historyReducer from '../features/history/historySlice'
import healthReducer from '../features/health/healthSlice'
import verifyReducer from '../features/payments/verifySlice'

export const store = configureStore({
  reducer: {
    health: healthReducer,
    checkout: checkoutReducer,
    verify: verifyReducer,
    history: historyReducer,
  },
})

export type RootState = ReturnType<typeof store.getState>
export type AppDispatch = typeof store.dispatch
