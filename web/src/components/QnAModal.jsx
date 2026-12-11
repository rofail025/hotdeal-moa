import { useEffect, useRef } from 'react'

const FORM_URL = 'https://forms.gle/MFGymSNKmT838a4u8'

const FAQ = [
  {
    q: '업데이트 주기',
    a: '5분마다 자동으로 새 글을 모읍니다. 화면도 5분마다 새 데이터를 다시 받아오고, 탭으로 돌아오면 바로 갱신합니다.',
  },
  {
    q: '수집 출처',
    a: '뽐뿌, 루리웹, 클리앙, 아카라이브, 개드립, 어미새, 맘이베베, 디시인사이드 — 8개 커뮤니티의 핫딜 게시판과, 모요(모두의요금제)의 알뜰폰 요금제 목록을 모읍니다.',
  },
  {
    q: '검색 팁',
    a: '공백이나 + 로 이은 단어는 모두 포함(AND), 쉼표(,)나 | 로 나눈 묶음은 하나만 포함(OR)입니다. 예) 삼성+모니터 → 삼성과 모니터가 모두 들어간 글 / 삼성, LG → 삼성 또는 LG가 들어간 글',
  },
  {
    q: '카테고리 분류 기준',
    a: '게시판이 직접 붙인 말머리(예: [식품/건강], [게임S/W])를 우선 쓰고, 말머리가 없거나 넓게 묶인 글은 제목 키워드로 분류합니다. 알뜰폰 탭에는 요금제·유심·eSIM·번호이동 글만 들어가고, 단말기 자체 딜(자급제 폰 등)은 디지털/PC에 남습니다. 인기 탭은 각 게시판이 스스로 고른 인기글·베스트 피드에서 온 글만 따로 모은 것입니다.',
  },
]

export default function QnAModal({ open, onClose }) {
  const closeRef = useRef(null)

  useEffect(() => {
    if (!open) return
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
              잘못 분류된 글, 추가하고 싶은 커뮤니티, 오류 제보나 건의는 아래 구글폼으로 남겨 주세요.
              보내주신 의견은 사이트 개선에 반영하겠습니다.
            </p>
            <p className="mt-1.5 text-[12px] leading-relaxed text-slate-500 dark:text-slate-400">
              로그인이나 이메일 입력 없이 익명으로 보낼 수 있어요.
            </p>
            <a
              href={FORM_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-3 inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-2 text-[12.5px] font-semibold text-white transition hover:bg-slate-800 dark:bg-white dark:text-slate-900 dark:hover:bg-slate-100"
            >
              <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="none" aria-hidden="true">
                <path d="M14 4h6v6" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
                <path d="M20 4 11 13" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                <path d="M18 14.5V19a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 4 19V8a1.5 1.5 0 0 1 1.5-1.5H10" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
              </svg>
              문의 · 건의하기 (구글폼)
            </a>
          </div>
        </div>
      </div>
    </div>
  )
}
