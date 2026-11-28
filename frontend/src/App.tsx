import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { HomePage } from './pages/HomePage'
import { PaymentReturnPage } from './pages/PaymentReturnPage'
import { TransactionDetailPage } from './pages/TransactionDetailPage'
import { TransactionHistoryPage } from './pages/TransactionHistoryPage'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/payment/return" element={<PaymentReturnPage />} />
        <Route path="/transactions" element={<TransactionHistoryPage />} />
        <Route path="/transactions/:reference" element={<TransactionDetailPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  )
}
