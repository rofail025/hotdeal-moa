import { useCallback, useEffect, useRef, useState } from 'react'

// 크롤러가 커밋한 최신 JSON을 GitHub Raw에서 직접 읽어옵니다.
// (Vercel 재배포를 기다리지 않아도 항상 최신 데이터가 보임)
const RAW_BASE = 'https://raw.githubusercontent.com/rofail025/hotdeal-moa/main/web/public/data'
// GitHub Raw가 막히거나 오프라인일 때 쓰는 마지막 배포본
const LOCAL_BASE = `${import.meta.env.BASE_URL}data`

const REFRESH_INTERVAL_MS = 5 * 60 * 1000 // 5분마다 백그라운드 갱신
const VISIBILITY_STALE_MS = 3 * 60 * 1000 // 탭으로 돌아왔을 때 이만큼 지났으면 갱신
const FETCH_TIMEOUT_MS = 12 * 1000

async function fetchJSON(url) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), FETCH_TIMEOUT_MS)
  try {
    const sep = url.includes('?') ? '&' : '?'
    const res = await fetch(`${url}${sep}t=${Date.now()}`, {
      cache: 'no-store',
      signal: controller.signal,
    })
    if (!res.ok) throw new Error(`${url} → HTTP ${res.status}`)
    return await res.json()
  } finally {
    clearTimeout(timer)
  }
}

async function fetchPair(base) {
  const [dealsData, statusData] = await Promise.all([
    fetchJSON(`${base}/deals.json`),
    fetchJSON(`${base}/status.json`).catch(() => null),
  ])
  if (!Array.isArray(dealsData?.deals)) throw new Error(`${base}/deals.json 형식이 올바르지 않습니다`)
  return { dealsData, statusData }
}

export function useDeals() {
  const [state, setState] = useState({
    deals: [],
    sources: [],
    updatedAt: null,
    loading: true,
    error: null,
    dataSource: null,
  })

  const loadedAtRef = useRef(0)
  const inFlightRef = useRef(false)
  const mountedRef = useRef(true)

  const load = useCallback(async ({ silent = false } = {}) => {
    if (inFlightRef.current) return
    inFlightRef.current = true
    if (!silent) setState((s) => ({ ...s, loading: true, error: null }))

    try {
      let payload
      let dataSource = 'github'
      try {
        payload = await fetchPair(RAW_BASE)
      } catch (rawErr) {
        dataSource = 'bundled'
        try {
          payload = await fetchPair(LOCAL_BASE)
        } catch (localErr) {
          throw new Error(`GitHub Raw 실패(${rawErr.message}) · 배포본 실패(${localErr.message})`)
        }
      }

      const { dealsData, statusData } = payload
      loadedAtRef.current = Date.now()
      if (!mountedRef.current) return
      setState({
        deals: Array.isArray(dealsData.deals) ? dealsData.deals : [],
        updatedAt: dealsData.updated_at || null,
        sources: statusData?.sources || dealsData.sources || [],
        sourcesTotal: statusData?.sources_total ?? (statusData?.sources?.length || 0),
        sourcesOk: statusData?.sources_ok ?? null,
        dataSource,
        loading: false,
        error: null,
      })
    } catch (err) {
      if (!mountedRef.current) return
      // 배경 갱신 실패는 화면에 이미 떠 있는 딜을 지우지 않습니다.
      setState((s) => {
        if (s.deals.length && silent) return { ...s, loading: false }
        return { ...s, deals: [], loading: false, error: err.message || '데이터를 불러오지 못했습니다' }
      })
    } finally {
      inFlightRef.current = false
    }
  }, [])

  useEffect(() => {
    mountedRef.current = true
    load()

    const refreshIfStale = () => {
      if (document.visibilityState !== 'visible') return
      if (Date.now() - loadedAtRef.current >= VISIBILITY_STALE_MS) load({ silent: true })
    }

    const timer = setInterval(() => {
      if (document.visibilityState === 'visible') load({ silent: true })
    }, REFRESH_INTERVAL_MS)

    document.addEventListener('visibilitychange', refreshIfStale)
    window.addEventListener('online', refreshIfStale)

    return () => {
      mountedRef.current = false
      clearInterval(timer)
      document.removeEventListener('visibilitychange', refreshIfStale)
      window.removeEventListener('online', refreshIfStale)
    }
  }, [load])

  return { ...state, reload: load }
}
