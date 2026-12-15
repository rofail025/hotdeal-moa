import { useEffect, useRef } from 'react'
import { timeAgo } from '../lib/format'
import { PAGE_WIDTH } from '../lib/layout'

function SearchIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" className="h-4 w-4" aria-hidden="true">
      <circle cx="11" cy="11" r="7" stroke="currentColor" strokeWidth="1.8" />
      <path d="m16.5 16.5 4 4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  )
}

export default function Header({ query, onQuery, theme, onToggleTheme, stats, onOpenQnA, onOpenPush, pushOn }) {
  const inputRef = useRef(null)

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === '/' && document.activeElement?.tagName !== 'INPUT') {
        e.preventDefault()
        inputRef.current?.focus()
      }
      if (e.key === 'Escape' && document.activeElement === inputRef.current) {
        onQuery('')
        inputRef.current?.blur()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onQuery])

  const dark = theme === 'dark'

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-[#f6f7f9]/85 backdrop-blur-xl dark:border-white/10 dark:bg-[#0c0e12]/85">
      <div className={`${PAGE_WIDTH} flex flex-col gap-2.5 px-4 py-3`}>
        <div className="flex items-center gap-3">
          <a href="./" className="flex shrink-0 items-center gap-2">
            <img src="/logo.png" alt="핫딜통" className="h-9 w-9 shrink-0 object-contain" />
            <span className="flex flex-col leading-none">
              <span className="text-[17px] font-extrabold tracking-[-.03em] text-slate-900 dark:text-white">
                핫딜통
              </span>
              <span className="mt-0.5 hidden text-[11px] font-medium text-slate-400 sm:block dark:text-slate-500">
                여기저기 갈 필요 없이 핫딜을 한 번에!
              </span>
            </span>
          </a>

          <div className="relative ml-auto w-full min-w-0 max-w-md">
            <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 dark:text-slate-500">
              <SearchIcon />
            </span>
            <input
              ref={inputRef}
              value={query}
              onChange={(e) => onQuery(e.target.value)}
              placeholder="상품·쇼핑몰 검색  ( / )"
              className="h-10 w-full rounded-xl border border-slate-200 bg-white pl-9 pr-9 text-[13.5px] text-slate-900 placeholder:text-slate-400
                focus:border-orange-400 focus:outline-none focus:ring-4 focus:ring-orange-500/10
                dark:border-white/10 dark:bg-white/[.05] dark:text-white dark:placeholder:text-slate-500 dark:focus:border-orange-400/60"
              aria-label="핫딜 검색"
            />
            {query ? (
              <button
                onClick={() => onQuery('')}
                className="absolute right-2.5 top-1/2 grid h-5 w-5 -translate-y-1/2 place-items-center rounded-full bg-slate-200 text-slate-500 hover:bg-slate-300 dark:bg-white/10 dark:text-slate-300"
                aria-label="검색어 지우기"
              >
                ×
              </button>
            ) : null}
          </div>

          <button
            onClick={onOpenPush}
            className="relative inline-flex h-10 shrink-0 items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-2.5 text-[12.5px] font-semibold text-slate-600 transition hover:text-slate-900
              dark:border-white/10 dark:bg-white/[.05] dark:text-slate-300 dark:hover:text-white"
            aria-label={pushOn ? '키워드 알림 설정 (켜짐)' : '키워드 알림 설정'}
            title={pushOn ? '키워드 알림 · 켜짐' : '키워드 알림'}
          >
            <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" aria-hidden="true">
              <path
                d="M18 15.5V11a6 6 0 1 0-12 0v4.5L4.6 18h14.8L18 15.5Z"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinejoin="round"
              />
              <path d="M10 20a2.2 2.2 0 0 0 4 0" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
            </svg>
            <span className="hidden sm:inline">알림</span>
            {pushOn ? (
              <span className="absolute right-1 top-1 h-1.5 w-1.5 rounded-full bg-orange-500" aria-hidden="true" />
            ) : null}
          </button>

          <button
            onClick={onOpenQnA}
            className="inline-flex h-10 shrink-0 items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-2.5 text-[12.5px] font-semibold text-slate-600 transition hover:text-slate-900
              dark:border-white/10 dark:bg-white/[.05] dark:text-slate-300 dark:hover:text-white"
            aria-label="Q&A 및 문의 열기"
            title="Q&A · 문의"
          >
            <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" aria-hidden="true">
              <path
                d="M20 12.2c0 3.6-3.6 6.5-8 6.5-1 0-2-.15-2.9-.42L5 20l.8-2.7C4.05 16.1 3 14.25 3 12.2 3 8.6 6.6 5.7 11 5.7s9 2.9 9 6.5Z"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinejoin="round"
              />
            </svg>
            <span className="hidden sm:inline">Q&amp;A · 문의</span>
            <span className="sm:hidden">문의</span>
          </button>

          <button
            onClick={onToggleTheme}
            className="grid h-10 w-10 shrink-0 place-items-center rounded-xl border border-slate-200 bg-white text-slate-500 transition hover:text-slate-900
              dark:border-white/10 dark:bg-white/[.05] dark:text-slate-300 dark:hover:text-white"
            aria-label={dark ? '라이트 모드로' : '다크 모드로'}
            title={dark ? '라이트 모드' : '다크 모드'}
          >
            {dark ? (
              <svg viewBox="0 0 24 24" className="h-4.5 w-4.5" fill="none" aria-hidden="true">
                <circle cx="12" cy="12" r="4.2" stroke="currentColor" strokeWidth="1.7" />
                <path
                  d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.4 1.4M17 17l1.4 1.4M18.4 5.6 17 7M7 17l-1.4 1.4"
                  stroke="currentColor"
                  strokeWidth="1.7"
                  strokeLinecap="round"
                />
              </svg>
            ) : (
              <svg viewBox="0 0 24 24" className="h-4.5 w-4.5" fill="none" aria-hidden="true">
                <path
                  d="M20 14.5A8.2 8.2 0 0 1 9.5 4a8.4 8.4 0 1 0 10.5 10.5Z"
                  stroke="currentColor"
                  strokeWidth="1.7"
                  strokeLinejoin="round"
                />
              </svg>
            )}
          </button>
        </div>

        <p className="break-keep text-[10.5px] leading-snug text-slate-400 dark:text-slate-500">
          <span className="font-semibold text-slate-500 dark:text-slate-400">검색</span> ·{' '}
          <code className="rounded bg-slate-200/60 px-1 py-0.5 font-mono text-[10px] text-slate-600 dark:bg-white/10 dark:text-slate-300">
            삼성+모니터
          </code>{' '}
          모두 포함 ·{' '}
          <code className="rounded bg-slate-200/60 px-1 py-0.5 font-mono text-[10px] text-slate-600 dark:bg-white/10 dark:text-slate-300">
            삼성, LG
          </code>{' '}
          하나만 포함
        </p>

        <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[11.5px] text-slate-500 dark:text-slate-400">
          <span className="inline-flex items-center gap-1.5">
            <span className="relative flex h-1.5 w-1.5">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-70" />
              <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-emerald-500" />
            </span>
            {stats?.sourcesOk != null ? `${stats.sourcesOk}/${stats.sourcesTotal}곳 수집` : '수집 정보'}
          </span>
          <span className="text-slate-300 dark:text-slate-600">·</span>
          <span>{stats?.count ?? 0}개 딜</span>
          <span className="text-slate-300 dark:text-slate-600">·</span>
          <span>업데이트 {timeAgo(stats?.updatedAt) || '-'}</span>
        </div>
      </div>
    </header>
  )
}
