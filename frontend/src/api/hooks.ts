import { useState, useEffect, useRef, useCallback } from 'react'
import { api } from './client'

interface UseApiState<T> {
  data: T | null
  loading: boolean
  error: string | null
}

export function useApi<T = any>(
  fetcher: () => Promise<{ data: T }>,
  deps: any[] = []
): UseApiState<T> & { refetch: () => void } {
  const [state, setState] = useState<UseApiState<T>>({
    data: null,
    loading: true,
    error: null,
  })
  const [refreshKey, setRefreshKey] = useState(0)
  const mountedRef = useRef(true)

  useEffect(() => {
    mountedRef.current = true
    setState((s) => ({ ...s, loading: true }))

    fetcher()
      .then((res) => {
        if (mountedRef.current) {
          setState({ data: res.data, loading: false, error: null })
        }
      })
      .catch((err: any) => {
        if (mountedRef.current) {
          setState({
            data: null,
            loading: false,
            error: err?.message || '请求失败',
          })
        }
      })

    return () => {
      mountedRef.current = false
    }
  }, [...deps, refreshKey])

  const refetch = useCallback(() => setRefreshKey((k) => k + 1), [])

  return { ...state, refetch }
}
