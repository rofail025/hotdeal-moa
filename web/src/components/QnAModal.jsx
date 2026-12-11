import { useEffect, useRef, useState } from 'react'

const EMAIL = 'rofail025@gmail.com'

const FAQ = [
  {
    q: '업데이트 주기',
    a: '5분마다 자동으로 새 글을 모읍니다. 화면도 5분마다 새 데이터를 다시 받아오고, 탭으로 돌아오면 바로 갱신합니다.',
  },
  {
    q: '수집 출처',
    a: '뽐뿌, 루리웹, 클리앙, 아카라이브, 개드립, 어미새, 맘이베베 — 7개 커뮤니티의 핫딜 게시판을 모읍니다.',
  },
  {
    q: '검색 팁',
    a: '공백이나 + 로 이은 단어는 모두 포함(AND), 쉼표(,)나 | 로 나눈 묶음은 하나만 포함(OR)입니다. 예) 삼성+모니터 → 삼성과 모니터가 모두 들어간 글 / 삼성, LG → 삼성 또는 LG가 들어간 글',
  },
  {
    q: '카테고리 분류 기준',
    a: '게시판이 직접 붙인 말머리(예: [식품/건강], [게임S/W])를 우선 쓰고, 말머리가 없거나 넓게 묶인 글은 제목 키워드로 분류합니다. 인기 탭은 각 게시판이 스스로 고른 인기글·베스트 피드에서 온 글만 따로 모은 것입니다.',
  },
]

export default function QnAModal({ open, onClose }) {
  const [copied, setCopied] = useState(false)
  const closeRef = useRef(null)

  useEffect(() => {
    if (!open) return
    setCopied(false)
    closeRef.current?.focus()
    const onKey = (e) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      window.removeEventListener('keydown', onKey)
      document.body.style.overflow = prev
    }
  }, [open, onClose])

  if (!open) return null

  const copyEmail = async () => {
    let ok = false
    try {
      await navigator.clipboard.writeText(EMAIL)
      ok = true
    } catch {
      try {
        const ta = document.createElement('textarea')
        ta.value = EMAIL
        ta.style.position = 'fixed'
        ta.style.opacity = '0'
        document.body.appendChild(ta)
        ta.select()
        ok = document.execCommand('copy')
        ta.remove()
      } catch {
        ok = false
      }
    }
    if (ok) {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/50 p-0 backdrop-blur-sm sm:items-center sm:p-4"
      onClick={onClose}
      role="presentation"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="qna-title"
        className="flex max-h-[92vh] w-full max-w-lg flex-col overflow-hidden rounded-t-2xl bg-white shadow-pop dark:bg-[#12151b] sm:rounded-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3.5 dark:border-white/10">
          <h2 id="qna-title" className="text-[15px] font-extrabold tracking-tight text-slate-900 dark:text-white">
            Q&amp;A · 문의
          </h2>
          <button
            ref={closeRef}
            onClick={onClose}
            className="grid h-9 w-9 place-items-center rounded-xl text-slate-400 transition hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-white/10 dark:hover:text-white"
            aria-label="닫기"
          >
            <svg viewBox="0 0 24 24" className="h-4.5 w-4.5" fill="none" aria-hidden="true">
              <path d="m6 6 12 12M18 6 6 18" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
            </svg>
          </button>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto px-4 py-4">
          <h3 className="text-[12px] font-bold uppercase tracking-wide text-orange-600 dark:text-orange-400">
            자주 묻는 질문
          </h3>
          <dl className="mt-2.5 divide-y divide-slate-100 dark:divide-white/10">
            {FAQ.map((item) => (
              <div key={item.q} className="py-3 first:pt-0">
                <dt className="text-[13.5px] font-semibold text-slate-800 dark:text-slate-100">{item.q}</dt>
                <dd className="mt-1 text-[12.5px] leading-relaxed text-slate-500 dark:text-slate-400">{item.a}</dd>
              </div>
            ))}
          </dl>

          <h3 className="mt-5 text-[12px] font-bold uppercase tracking-wide text-orange-600 dark:text-orange-400">
            문의 · 건의
          </h3>
          <div className="mt-2.5 rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 dark:border-white/10 dark:bg-white/[.04]">
            <p className="text-[12.5px] leading-relaxed text-slate-600 dark:text-slate-300">
              잘못 분류된 글, 추가하고 싶은 커뮤니티, 오류 제보나 건의는 아래 메일로 보내 주세요.
              보내주신 의견은 사이트 개선에 반영하겠습니다.
            </p>
            <div className="mt-3 flex items-center gap-2">
              <span className="select-all break-all rounded-lg bg-white px-2.5 py-2 font-mono text-[12.5px] font-semibold text-slate-800 ring-1 ring-slate-200 dark:bg-white/[.06] dark:text-slate-100 dark:ring-white/10">
                {EMAIL}
              </span>
            </div>
            <div className="mt-2.5 flex flex-wrap gap-2">
              <button
                onClick={copyEmail}
                className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-2 text-[12.5px] font-semibold text-white transition hover:bg-slate-800 dark:bg-white dark:text-slate-900 dark:hover:bg-slate-100"
              >
                {copied ? (
                  <>
                    <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="none" aria-hidden="true">
                      <path d="m5 12.5 4.5 4.5L19 7" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
                    </svg>
                    복사됨
                  </>
                ) : (
                  <>
                    <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="none" aria-hidden="true">
                      <rect x="9" y="9" width="11" height="11" rx="2" stroke="currentColor" strokeWidth="1.8" />
                      <path d="M15 5.5V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                    </svg>
                    이메일 복사
                  </>
                )}
              </button>
              <a
                href={`mailto:${EMAIL}?subject=${encodeURIComponent('[핫딜통] 문의/건의')}`}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-[12.5px] font-semibold text-slate-700 transition hover:bg-slate-50 dark:border-white/10 dark:bg-white/[.05] dark:text-slate-200 dark:hover:bg-white/[.09]"
              >
                <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="none" aria-hidden="true">
                  <rect x="3" y="5" width="18" height="14" rx="2" stroke="currentColor" strokeWidth="1.8" />
                  <path d="m3.5 7 8.5 6 8.5-6" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
                메일 보내기
              </a>
            </div>
            <p aria-live="polite" className="mt-2 min-h-[1em] text-[11px] text-emerald-600 dark:text-emerald-400">
              {copied ? '클립보드에 복사했어요.' : ''}
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}
