import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import Header from './components/Header'
import FilterBar, { SORTS } from './components/FilterBar'
import DealCard from './components/DealCard'
import QnAModal from './components/QnAModal'
import PushModal from './components/PushModal'
import { GridSkeleton } from './components/Skeleton'
import { useDeals } from './lib/useDeals'
import { getPushState } from './lib/push'
import { GRID_COLS, PAGE_WIDTH } from './lib/layout'
import { clockLabel, loadJSON, saveJSON } from './lib/format'

// 사이트의 카테고리 탭 순서. `인기`는 저장된 분류가 아니라 각 게시판의
// 인기글/베스트 피드에서 온 글(deal.is_popular)을 모아 보는 탭입니다.
const CATEGORIES = [
  '인기', '식품', '디지털/PC', '가전제품', '의류', '신발/잡화',
  '뷰티/미용', '생활/주방', '도서/티켓', '유아동/반려', '알뜰폰', '기타',
]
const MALL_ORDER = [
  '쿠팡', '네이버', 'G마켓', '옥션', '11번가', '롯데온', 'SSG',
  '토스쇼핑', '카카오쇼핑', '알리익스프레스', '무신사', '오늘의집', '기타',
]
// 36은 2·3·4·6열 모두에서 마지막 줄이 딱 맞는 수(12의 배수)입니다.
// PC 6열 기준으로 6줄(36개)을 채우고, 스크롤하면 이만큼씩 더 붙입니다.
const PAGE_SIZE = 36
const MAX_KEYWORDS = 30

// 검색어 해석.
//   쉼표(,)나 | 로 나눈 묶음은 OR — 그중 하나만 맞으면 됩니다.
//   한 묶음 안의 공백이나 + 로 이은 단어는 AND — 전부 들어 있어야 합니다.
//   예) `삼성+모니터` → 삼성 AND 모니터
//       `삼성, LG`   → 삼성 OR LG
//       `삼성 모니터, LG` → (삼성 AND 모니터) OR LG
function parseSearchGroups(query) {
  const text = String(query || '').trim().toLowerCase()
  if (!text) return []
  return text
    .split(/[,|]/)
    .map((group) => group.split(/[\s+]+/).filter(Boolean))
    .filter((group) => group.length > 0)
}

function matchesCategory(deal, category) {
  return category === '인기' ? Boolean(deal.is_popular) : deal.category === category
}

function priceRange(key, min, max) {
  const toNum = (v) => {
    const n = Number(String(v || '').replace(/[^\d]/g, ''))
    return Number.isFinite(n) && n > 0 ? n : null
  }
  switch (key) {
    case 'under1':
      return [0, 10000]
    case '1to3':
      return [10000, 30000]
    case '3to10':
      return [30000, 100000]
    case 'over10':
      return [100000, Infinity]
    case 'custom':
      return [toNum(min) ?? 0, toNum(max) ?? Infinity]
    default:
      return null
  }
}

export default function App() {
  const { deals, sources: statusSources, sourcesOk, sourcesTotal, updatedAt, loading, error, reload } = useDeals()

  const [theme, setTheme] = useState(() => {
    const saved = loadJSON('hotdeal.theme', null)
    if (saved === 'dark' || saved === 'light') return saved
    return typeof window !== 'undefined' && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  })
  const [query, setQuery] = useState('')
  const [selectedSources, setSelectedSources] = useState([])
  const [selectedMalls, setSelectedMalls] = useState([])
  const [selectedCategories, setSelectedCategories] = useState([])
  const [priceKey, setPriceKey] = useState('all')
  const [customMin, setCustomMin] = useState('')
  const [customMax, setCustomMax] = useState('')
  const [excluded, setExcluded] = useState(() => loadJSON('hotdeal.excluded', []))
  const [hideEnded, setHideEnded] = useState(() => loadJSON('hotdeal.hideEnded', false) === true)
  const [sort, setSort] = useState('new')
  const [visible, setVisible] = useState(PAGE_SIZE)
  const [qnaOpen, setQnaOpen] = useState(false)
  const [pushOpen, setPushOpen] = useState(false)
  const [pushOn, setPushOn] = useState(false)

  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
    saveJSON('hotdeal.theme', theme)
    document
      .querySelector('meta[name="theme-color"]')
      ?.setAttribute('content', theme === 'dark' ? '#0c0e12' : '#f6f7f9')
  }, [theme])

  useEffect(() => {
    saveJSON('hotdeal.excluded', excluded.slice(0, MAX_KEYWORDS))
  }, [excluded])

  useEffect(() => {
    saveJSON('hotdeal.hideEnded', hideEnded)
  }, [hideEnded])

  // 알림 켜짐 표시(벨 옆 점) — 브라우저가 지원하지 않으면 조용히 꺼둔다.
  useEffect(() => {
    let alive = true
    getPushState()
      .then((state) => {
        if (alive) setPushOn(state.subscribed)
      })
      .catch(() => {})
    return () => {
      alive = false
    }
  }, [])

  useEffect(() => {
    setVisible(PAGE_SIZE)
  }, [query, selectedSources, selectedMalls, selectedCategories, priceKey, customMin, customMax, excluded.length, hideEnded, sort])

  // 사이트 칩 숫자 = 화면에 실제로 쌓여 있는 글 수(deals 기준).
  // status.json의 count는 '이번 크롤링 1회 수집 개수'라서 누적 개수와 다르다.
  // status.json에서는 라벨·수집 상태만 가져다 쓴다.
  const sourceList = useMemo(() => {
    const counts = new Map()
    const labels = new Map()
    for (const d of deals) {
      if (!d.source) continue
      counts.set(d.source, (counts.get(d.source) || 0) + 1)
      if (d.source_label && !labels.has(d.source)) labels.set(d.source, d.source_label)
    }

    const merged = new Map()
    for (const s of statusSources || []) {
      merged.set(s.name, {
        name: s.name,
        label: s.label || labels.get(s.name) || s.name,
        count: counts.get(s.name) || 0,
        status: s.status,
        error: s.error || null,
      })
    }
    // status.json에 없는 사이트라도 실제 글이 있으면 목록에서 빠뜨리지 않는다.
    for (const [name, count] of counts) {
      if (merged.has(name)) continue
      merged.set(name, { name, label: labels.get(name) || name, count, status: 'ok', error: null })
    }
    return [...merged.values()]
  }, [statusSources, deals])

  const mallList = useMemo(() => {
    const counts = new Map()
    for (const d of deals) counts.set(d.mall, (counts.get(d.mall) || 0) + 1)
    const present = MALL_ORDER.filter((m) => counts.has(m))
    return present.length ? present : MALL_ORDER
  }, [deals])

  const range = priceRange(priceKey, customMin, customMax)

  // 카테고리 칩에 함께 보여 줄 개수.  인기 탭은 인기 피드에서 온 글 수입니다.
  const categoryCounts = useMemo(() => {
    const counts = new Map(CATEGORIES.map((c) => [c, 0]))
    for (const d of deals) {
      const category = CATEGORIES.includes(d.category) ? d.category : '기타'
      counts.set(category, (counts.get(category) || 0) + 1)
      if (d.is_popular) counts.set('인기', (counts.get('인기') || 0) + 1)
    }
    return counts
  }, [deals])

  const searchGroups = useMemo(() => parseSearchGroups(query), [query])

  // 끝난(종료·품절) 딜 수 — 칩 옆 숫자로 보여 줍니다.
  const endedCount = useMemo(() => deals.filter((d) => d.is_ended).length, [deals])

  const filtered = useMemo(() => {
    const keywords = excluded.map((k) => k.trim().toLowerCase()).filter(Boolean)
    const list = deals.filter((d) => {
      // 종료/품절 딜은 기본으로 흐리게 보이고, 토글을 켜면 목록에서 빠집니다.
      if (hideEnded && d.is_ended) return false
      if (selectedSources.length && !selectedSources.includes(d.source)) return false
      if (selectedMalls.length && !selectedMalls.includes(d.mall)) return false
      if (selectedCategories.length && !selectedCategories.some((c) => matchesCategory(d, c))) return false
      if (range) {
        if (d.price_num == null) return false
        if (d.price_num < range[0] || d.price_num > range[1]) return false
      }
      if (searchGroups.length) {
        const haystack = `${d.title} ${d.mall} ${d.source_label} ${d.category}${d.is_popular ? ' 인기' : ''}`.toLowerCase()
        const hit = searchGroups.some((group) => group.every((term) => haystack.includes(term)))
        if (!hit) return false
      }
      if (keywords.length) {
        const title = d.title.toLowerCase()
        if (keywords.some((k) => title.includes(k))) return false
      }
      return true
    })

    const time = (d) => (d.posted_at ? new Date(d.posted_at).getTime() : 0)
    if (sort === 'priceAsc') {
      list.sort((a, b) => (a.price_num ?? Infinity) - (b.price_num ?? Infinity))
    } else if (sort === 'priceDesc') {
      list.sort((a, b) => (b.price_num ?? -1) - (a.price_num ?? -1))
    } else {
      list.sort((a, b) => time(b) - time(a))
    }
    return list
  }, [deals, searchGroups, excluded, selectedSources, selectedMalls, selectedCategories, range, sort, hideEnded])

  const activeCount =
    selectedSources.length + selectedMalls.length + selectedCategories.length +
    (priceKey !== 'all' ? 1 : 0) + (excluded.length ? 1 : 0) + (hideEnded ? 1 : 0)

  const resetFilters = () => {
    setSelectedSources([])
    setSelectedMalls([])
    setSelectedCategories([])
    setPriceKey('all')
    setCustomMin('')
    setCustomMax('')
    setExcluded([])
    setHideEnded(false)
    setQuery('')
  }

  const addExcluded = (words) => {
    setExcluded((prev) => {
      const next = [...prev]
      for (const w of words) {
        const word = w.slice(0, 20)
        if (word && !next.includes(word) && next.length < MAX_KEYWORDS) next.push(word)
      }
      return next
    })
  }

  const shown = filtered.slice(0, visible)
  const hasMore = visible < filtered.length
  const sentinelRef = useRef(null)

  const loadMore = useCallback(() => {
    setVisible((v) => (v >= filtered.length ? v : Math.min(v + PAGE_SIZE, filtered.length)))
  }, [filtered.length])

  // ── 무한 스크롤 ────────────────────────────────────────────────
  // 목록 끝 센티널이 화면 아래 400px 안으로 들어오면 '더 보기' 클릭 없이
  // PAGE_SIZE개씩 이어서 붙입니다.  필터·검색어가 바뀌면 visible 이
  // PAGE_SIZE 로 돌아가고(위 effect) 관찰도 새로 붙습니다.
  // IntersectionObserver 가 없는 환경(구형 브라우저·테스트 런타임)에서는
  // 같은 자리의 보조 버튼을 누르면 그대로 더 불러옵니다.
  useEffect(() => {
    const el = sentinelRef.current
    if (!el || !hasMore || typeof IntersectionObserver === 'undefined') return undefined
    const io = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) loadMore()
      },
      { rootMargin: '400px 0px' },
    )
    io.observe(el)
    return () => io.disconnect()
  }, [hasMore, loadMore, visible])

  return (
    <div className="min-h-screen">
      <Header
        query={query}
        onQuery={setQuery}
        theme={theme}
        onToggleTheme={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
        stats={{ count: deals.length, updatedAt, sourcesOk, sourcesTotal }}
        onOpenQnA={() => setQnaOpen(true)}
        onOpenPush={() => setPushOpen(true)}
        pushOn={pushOn}
      />

      <QnAModal open={qnaOpen} onClose={() => setQnaOpen(false)} />
      <PushModal open={pushOpen} onClose={() => setPushOpen(false)} onStatusChange={setPushOn} />

      <FilterBar
        sources={sourceList}
        malls={mallList}
        categories={CATEGORIES}
        categoryCounts={categoryCounts}
        selectedSources={selectedSources}
        setSelectedSources={setSelectedSources}
        selectedMalls={selectedMalls}
        setSelectedMalls={setSelectedMalls}
        selectedCategories={selectedCategories}
        setSelectedCategories={setSelectedCategories}
        priceKey={priceKey}
        setPriceKey={(k) => {
          setPriceKey(k)
          if (k !== 'custom') {
            setCustomMin('')
            setCustomMax('')
          }
        }}
        customMin={customMin}
        setCustomMin={setCustomMin}
        customMax={customMax}
        setCustomMax={setCustomMax}
        excluded={excluded}
        onAddExcluded={addExcluded}
        onRemoveExcluded={(w) => setExcluded((prev) => prev.filter((x) => x !== w))}
        onClearExcluded={() => setExcluded([])}
        hideEnded={hideEnded}
        onToggleHideEnded={() => setHideEnded((v) => !v)}
        endedCount={endedCount}
        onReset={resetFilters}
        activeCount={activeCount}
      />

      <main className={`${PAGE_WIDTH} px-4 pb-16 pt-4`}>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="text-[13px] text-slate-500 dark:text-slate-400">
            {loading ? (
              <span>딜을 불러오는 중…</span>
            ) : (
              <>
                <strong className="font-bold text-slate-900 dark:text-white">{filtered.length.toLocaleString()}</strong>
                <span>개</span>
                {filtered.length !== deals.length ? (
                  <span className="text-slate-400 dark:text-slate-500"> / 전체 {deals.length.toLocaleString()}개</span>
                ) : null}
              </>
            )}
          </div>

          <div className="flex items-center gap-1 rounded-xl border border-slate-200 bg-white p-0.5 dark:border-white/10 dark:bg-white/[.04]">
            {SORTS.map((s) => (
              <button
                key={s.key}
                onClick={() => setSort(s.key)}
                className={`rounded-[9px] px-2.5 py-1.5 text-[12px] font-semibold transition ${
                  sort === s.key
                    ? 'bg-slate-900 text-white dark:bg-white dark:text-slate-900'
                    : 'text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-white'
                }`}
              >
                {s.label}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <GridSkeleton count={12} />
        ) : error ? (
          <div className="card flex flex-col items-center gap-3 px-6 py-16 text-center">
            <div className="text-3xl">😵</div>
            <p className="text-[14px] font-semibold text-slate-800 dark:text-slate-100">딜 데이터를 불러오지 못했어요</p>
            <p className="max-w-md text-[12.5px] leading-relaxed text-slate-500 dark:text-slate-400">
              {error}
              <br />
              크롤러가 아직 한 번도 돌지 않았거나, <code className="rounded bg-slate-100 px-1 dark:bg-white/10">public/data/deals.json</code> 경로가 없을 수 있어요.
            </p>
            <button
              onClick={reload}
              className="rounded-xl bg-slate-900 px-4 py-2 text-[13px] font-semibold text-white dark:bg-white dark:text-slate-900"
            >
              다시 시도
            </button>
          </div>
        ) : shown.length === 0 ? (
          <div className="card flex flex-col items-center gap-3 px-6 py-16 text-center">
            <div className="text-3xl">🔍</div>
            <p className="text-[14px] font-semibold text-slate-800 dark:text-slate-100">조건에 맞는 딜이 없어요</p>
            <p className="text-[12.5px] text-slate-500 dark:text-slate-400">검색어나 필터를 조금 넓혀 보세요.</p>
            <button
              onClick={resetFilters}
              className="rounded-xl border border-slate-200 px-4 py-2 text-[13px] font-semibold text-slate-700 hover:bg-slate-50 dark:border-white/10 dark:text-slate-200 dark:hover:bg-white/5"
            >
              필터 초기화
            </button>
          </div>
        ) : (
          <>
            <div className={GRID_COLS}>
              {shown.map((deal, i) => (
                <DealCard key={deal.id} deal={deal} index={i} />
              ))}
            </div>

            {hasMore ? (
              <div ref={sentinelRef} className="mt-6 flex flex-col items-center gap-2">
                <button
                  onClick={loadMore}
                  className="rounded-xl border border-slate-200 bg-white px-5 py-2.5 text-[13px] font-semibold text-slate-700 shadow-sm transition hover:-translate-y-0.5 hover:shadow-pop dark:border-white/10 dark:bg-white/[.05] dark:text-slate-200"
                >
                  더 보기 ({filtered.length - visible}개 남음)
                </button>
                <p className="text-[11.5px] text-slate-400 dark:text-slate-500" aria-live="polite">
                  스크롤하면 다음 딜을 자동으로 불러옵니다
                </p>
              </div>
            ) : (
              <p className="mt-8 text-center text-[11.5px] text-slate-400 dark:text-slate-500">
                여기까지가 모아둔 딜 {filtered.length.toLocaleString()}개예요 · 5분마다 새로 모읍니다
              </p>
            )}
          </>
        )}

        <footer className="mt-14 border-t border-slate-200 pt-6 dark:border-white/10">
          <div className="flex flex-wrap items-start justify-between gap-6">
            <div>
              <p className="text-[12.5px] font-bold text-slate-700 dark:text-slate-200">핫딜통</p>
              <p className="mt-1 max-w-md text-[11.5px] leading-relaxed text-slate-400 dark:text-slate-500">
                각 커뮤니티의 핫딜을 제목·가격·쇼핑몰만 모아 보여줍니다. 카드를 누르면 원문 게시글로 이동하며,
                내용과 가격의 최종 확인은 원문에서 해주세요. 모든 게시물의 권리는 원 작성자에게 있습니다.
              </p>
              <p className="mt-1 text-[11px] text-slate-400 dark:text-slate-600">
                마지막 수집 {clockLabel(updatedAt) || '-'}
              </p>
              <button
                onClick={() => setQnaOpen(true)}
                className="mt-2 text-[11.5px] font-semibold text-orange-600 underline-offset-2 hover:underline dark:text-orange-400"
              >
                Q&amp;A · 문의
              </button>
            </div>
            <ul className="grid grid-cols-2 gap-x-6 gap-y-1 text-[11.5px] sm:grid-cols-3">
              {sourceList.map((s) => {
                const failed = Boolean(s.status && s.status !== 'ok')
                return (
                  <li
                    key={s.name}
                    className="flex items-center gap-1.5 text-slate-500 dark:text-slate-400"
                    title={failed ? `${s.label} ${s.count}개 보관 중 · 최근 수집 실패` : `${s.label} ${s.count}개`}
                  >
                    <span
                      className={`h-1.5 w-1.5 rounded-full ${
                        failed ? (s.count ? 'bg-amber-400' : 'bg-slate-300 dark:bg-slate-600') : 'bg-emerald-500'
                      }`}
                    />
                    {s.label}
                    <span className="text-slate-400 dark:text-slate-600">
                      {s.count}
                      {failed ? ' ·중단' : ''}
                    </span>
                  </li>
                )
              })}
            </ul>
          </div>
        </footer>
      </main>
    </div>
  )
}
