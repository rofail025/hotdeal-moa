import { useCallback, useEffect, useState } from 'react'

const DATA_URL = `${import.meta.env.BASE_URL}data/deals.json`
const STATUS_URL = `${import.meta.env.BASE_URL}data/status.json`

async function fetchJSON(url) {
  const res = await fetch(`${url}?t=${Date.now()}`, { cache: 'no-store' })
  if (!res.ok) throw new Error(`${url} → HTTP ${res.status}`)
  return res.json()
}

export function useDeals() {
  const [state, setState] = useState({ deals: [], sources: [], loading: true, error: null })

  const load = useCallback(async () => {
    setState((s) => ({ ...s, loading: true, error: null }))
    try {
      const [dealsData, statusData] = await Promise.all([
        fetchJSON(DATA_URL),
        fetchJSON(STATUS_URL).catch(() => null),
      ])
      setState({
        deals: Array.isArray(dealsData.deals) ? dealsData.deals : [],
        updatedAt: dealsData.updated_at || null,
        sources: statusData?.sources || dealsData.sources || [],
        sourcesTotal: statusData?.sources_total ?? (statusData?.sources?.length || 0),
        sourcesOk: statusData?.sources_ok ?? null,
        loading: false,
        error: null,
      })
    } catch (err) {
      setState((s) => ({ ...s, deals: [], loading: false, error: err.message || '데이터를 불러오지 못했습니다' }))
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  return { ...state, reload: load }
}
