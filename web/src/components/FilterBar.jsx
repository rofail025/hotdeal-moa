import { useRef, useState } from 'react'
import { parseNumber } from '../lib/format'
import { PAGE_WIDTH } from '../lib/layout'

export const PRICE_RANGES = [
  { key: 'all', label: '전체' },
  { key: 'under1', label: '1만원 이하' },
  { key: '1to3', label: '1~3만원' },
  { key: '3to10', label: '3~10만원' },
  { key: 'over10', label: '10만원 이상' },
  { key: 'custom', label: '직접 입력' },
]

export const SORTS = [
  { key: 'new', label: '최신순' },
  { key: 'priceAsc', label: '낮은 가격순' },
  { key: 'priceDesc', label: '높은 가격순' },
]

function Row({ label, children, className = '' }) {
  return (
    <div className={`flex items-start gap-3 py-2 first:pt-0 last:pb-0 ${className}`}>
      <div className="w-[74px] shrink-0 whitespace-nowrap pt-1.5 text-[11px] font-semibold leading-tight tracking-tight text-slate-400 sm:text-[11.5px] dark:text-slate-500">
        {label}
      </div>
      <div className="no-scrollbar flex flex-1 flex-wrap gap-1.5">{children}</div>
    </div>
  )
}

export default function FilterBar({
  sources,
  malls,
  categories,
  categoryCounts,
  selectedSources,
  setSelectedSources,
  selectedMalls,
  setSelectedMalls,
  selectedCategories,
  setSelectedCategories,
  priceKey,
  setPriceKey,
  customMin,
  setCustomMin,
  customMax,
  setCustomMax,
  excluded,
  onAddExcluded,
  onRemoveExcluded,
  onClearExcluded,
  hideEnded,
  onToggleHideEnded,
  endedCount,
  onReset,
  activeCount,
}) {
  const [open, setOpen] = useState(false)
  const [draft, setDraft] = useState('')
  const inputRef = useRef(null)

  const toggle = (list, setList, value) => {
    setList(list.includes(value) ? list.filter((v) => v !== value) : [...list, value])
  }

  const addKeyword = () => {
    const words = draft
      .split(/[,\n]/)
      .map((w) => w.trim())
      .filter(Boolean)
    if (!words.length) return
    onAddExcluded(words)
    setDraft('')
    inputRef.current?.focus()
  }

  return (
    <section className={`${PAGE_WIDTH} mt-3 px-4`}>
      <div className="card overflow-hidden">
        <div className="flex items-center justify-between gap-2 border-b border-slate-100 px-3 py-2.5 md:hidden dark:border-white/5">
          <button
            onClick={() => setOpen((v) => !v)}
            className="inline-flex items-center gap-1.5 text-[13px] font-semibold text-slate-700 dark:text-slate-200"
            aria-expanded={open}
          >
            <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" aria-hidden="true">
              <path d="M4 6h16M7 12h10M10 18h4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
            </svg>
            필터
            {activeCount > 0 && (
              <span className="badge bg-orange-500 text-white">{activeCount}</span>
            )}
          </button>
          <div className="flex items-center gap-2">
            {activeCount > 0 && (
              <button onClick={onReset} className="text-[12px] font-medium text-slate-400 hover:text-slate-600 dark:hover:text-slate-200">
                초기화
              </button>
            )}
          </div>
        </div>

        <div className={`${open ? 'block' : 'hidden'} divide-y divide-slate-100 px-3 py-3 md:block md:divide-y-0 dark:divide-white/5`}>
          <Row label="커뮤니티">
            <button
              className={`chip ${selectedSources.length === 0 ? 'chip-on' : ''}`}
              onClick={() => setSelectedSources([])}
            >
              전체
            </button>
            {sources.map((s) => {
              // count는 App에서 실제 딜 개수로 내려온다. 수집이 실패한 사이트라도
              // 보관 중인 글이 있으면 흐리게 만들지 않는다(글이 0개일 때만 흐리게).
              const failed = Boolean(s.status && s.status !== 'ok')
              return (
                <button
                  key={s.name}
                  onClick={() => toggle(selectedSources, setSelectedSources, s.name)}
                  className={`chip ${selectedSources.includes(s.name) ? 'chip-on' : ''} ${
                    failed && !s.count ? 'opacity-45' : ''
                  }`}
                  title={failed ? `${s.label} ${s.count}개 · 최근 수집 실패` : `${s.label} ${s.count}개`}
                >
                  {s.label}
                  <span className="text-[11px] font-normal text-slate-400 dark:text-slate-500">{s.count}</span>
                </button>
              )
            })}
            {selectedSources.length > 0 && (
              <button onClick={() => setSelectedSources([])} className="chip text-slate-400">
                선택 해제
              </button>
            )}
          </Row>

          <Row label="쇼핑몰">
            <button
              className={`chip ${selectedMalls.length === 0 ? 'chip-on' : ''}`}
              onClick={() => setSelectedMalls([])}
            >
              전체
            </button>
            {malls.map((m) => (
              <button
                key={m}
                onClick={() => toggle(selectedMalls, setSelectedMalls, m)}
                className={`chip ${selectedMalls.includes(m) ? 'chip-on' : ''}`}
              >
                {m}
              </button>
            ))}
          </Row>

          <Row label="카테고리">
            <button
              className={`chip ${selectedCategories.length === 0 ? 'chip-on' : ''}`}
              onClick={() => setSelectedCategories([])}
            >
              전체
            </button>
            {categories.map((c) => (
              <button
                key={c}
                onClick={() => toggle(selectedCategories, setSelectedCategories, c)}
                className={`chip ${selectedCategories.includes(c) ? 'chip-on' : ''} ${
                  c === '인기' ? 'font-bold' : ''
                }`}
                title={c === '인기' ? '게시판 자체 인기글·베스트 피드에서 온 글' : `${c} ${categoryCounts?.get?.(c) ?? 0}개`}
              >
                {c === '인기' ? <span className="text-orange-500">🔥</span> : null}
                {c}
                <span className="text-[11px] font-normal text-slate-400 dark:text-slate-500">
                  {categoryCounts?.get?.(c) ?? 0}
                </span>
              </button>
            ))}
          </Row>

          <Row label="종료된 딜">
            <button
              onClick={onToggleHideEnded}
              className={`chip ${hideEnded ? 'chip-on' : ''}`}
              title="끝난(종료·품절) 딜을 목록에서 감춥니다. 설정은 이 브라우저에 저장됩니다."
              aria-pressed={hideEnded}
            >
              종료된 딜 숨기기
              <span className="text-[11px] font-normal text-slate-400 dark:text-slate-500">
                {endedCount ?? 0}
              </span>
            </button>
            <span className="self-center text-[11px] leading-tight text-slate-400 dark:text-slate-500">
              {hideEnded
                ? '끝난 딜을 감추고 있어요'
                : '기본은 흐리게 보여 줍니다'}
            </span>
          </Row>

          <Row label="가격대">
            {PRICE_RANGES.map((r) => (
              <button
                key={r.key}
                onClick={() => setPriceKey(r.key)}
                className={`chip ${priceKey === r.key ? 'chip-on' : ''}`}
              >
                {r.label}
              </button>
            ))}
            {priceKey === 'custom' && (
              <div className="flex w-full items-center gap-1.5 pt-1 sm:w-auto sm:pt-0">
                <input
                  inputMode="numeric"
                  value={customMin}
                  onChange={(e) => setCustomMin(e.target.value.replace(/[^\d]/g, ''))}
                  placeholder="최소"
                  className="h-8 w-[72px] rounded-lg border border-slate-200 bg-white px-2 text-[12.5px] focus:border-orange-400 focus:outline-none dark:border-white/10 dark:bg-white/5"
                />
                <span className="text-slate-300">~</span>
                <input
                  inputMode="numeric"
                  value={customMax}
                  onChange={(e) => setCustomMax(e.target.value.replace(/[^\d]/g, ''))}
                  placeholder="최대"
                  className="h-8 w-[72px] rounded-lg border border-slate-200 bg-white px-2 text-[12.5px] focus:border-orange-400 focus:outline-none dark:border-white/10 dark:bg-white/5"
                />
                <span className="text-[11.5px] text-slate-400">
                  {parseNumber(customMin) || parseNumber(customMax) ? '원' : '금액 입력'}
                </span>
              </div>
            )}
          </Row>

          <Row label="제외 키워드">
            <div className="flex w-full flex-col gap-1.5">
              <div className="flex gap-1.5">
                <input
                  ref={inputRef}
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault()
                      addKeyword()
                    }
                  }}
                  placeholder="빼고 싶은 단어 (예: 해외, 리퍼, 중고) — 최대 30개"
                  className="h-8 min-w-0 flex-1 rounded-lg border border-slate-200 bg-white px-2.5 text-[12.5px] focus:border-orange-400 focus:outline-none dark:border-white/10 dark:bg-white/5"
                  disabled={excluded.length >= 30}
                />
                <button
                  onClick={addKeyword}
                  disabled={excluded.length >= 30 || !draft.trim()}
                  className="h-8 shrink-0 rounded-lg bg-slate-900 px-3 text-[12.5px] font-semibold text-white disabled:opacity-35 dark:bg-white dark:text-slate-900"
                >
                  추가
                </button>
              </div>
              {excluded.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5">
                  {excluded.map((w) => (
                    <span
                      key={w}
                      className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-1 text-[12px] font-medium text-slate-600 dark:bg-white/10 dark:text-slate-300"
                    >
                      {w}
                      <button
                        onClick={() => onRemoveExcluded(w)}
                        className="text-slate-400 hover:text-rose-500"
                        aria-label={`${w} 제외 해제`}
                      >
                        ×
                      </button>
                    </span>
                  ))}
                  <span className="text-[11px] text-slate-400">{excluded.length}/30</span>
                  <button onClick={onClearExcluded} className="text-[11px] text-slate-400 underline hover:text-slate-600">
                    전체 삭제
                  </button>
                </div>
              )}
            </div>
          </Row>

          <div className="flex justify-end pt-2 md:hidden">
            <button onClick={onReset} className="text-[12px] font-medium text-slate-400 hover:text-slate-600">
              필터 초기화
            </button>
          </div>
        </div>
      </div>
    </section>
  )
}
