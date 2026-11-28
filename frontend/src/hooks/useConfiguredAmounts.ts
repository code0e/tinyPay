import { useEffect } from 'react'
import { fetchHealth } from '../features/health/healthSlice'
import { useAppDispatch, useAppSelector } from './useAppDispatch'

export function useConfiguredAmounts() {
  const dispatch = useAppDispatch()
  const { data, status, error } = useAppSelector((state) => state.health)

  useEffect(() => {
    void dispatch(fetchHealth())
  }, [dispatch])

  return {
    amountsKobo: data?.amounts_kobo ?? [],
    health: data,
    status,
    error,
    retry: () => {
      void dispatch(fetchHealth())
    },
  }
}
