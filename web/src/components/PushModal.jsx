import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  MAX_KEYWORDS,
  MAX_KEYWORD_LENGTH,
  PushError,
  enablePush,
  fetchKeywords,
  getPushState,
  isIOS,
  isStandalone,
  normalizeKeywords,
  removeSubscription,
  saveSubscription,
  showTestNotification,
} from '../lib/push'
import { loadJSON, saveJSON } from '../lib/format'

const SUGGESTIONS = ['맥북', '삼다수', '치킨', '에어팟', '모니터', '텀블러', '닭가슴살', '로봇청소기']

function BellIcon({ className = 'h-4 w-4' }) {
  return (
    <svg viewBox="0 0 24 24" className={className} fill="none" aria-hidden="true">
      <path
        d="M18 15.5V11a6 6 0 1 0-12 0v4.5L4.6 18h14.8L18 15.5Z"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinejoin="round"
      />
      <path d="M10 20a2.2 2.2 0 0 0 4 0" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
    </svg>
  )
}

export default function PushModal({ open, onClose, onStatusChange }) {
  const closeRef = useRef(null)
  const inputRef = useRef(null)

  const [keywords, setKeywords] = useState(() => normalizeKeywords(loadJSON('hotdeal.pushKeywords', [])))
  const [draft, setDraft] = useState('')
  const [supported, setSupported] = useState(true)
  const [permission, setPermission] = useState('default')
  const [subscription, setSubscription] = useState(null)
  const [checking, setChecking] = useState(true)
  const [busy, setBusy] = useState('')
  const [notice, setNotice] = useState(null) // { type: 'ok' | 'error' | 'info', text }

  const subscribed = Boolean(subscription)
  const apple = useMemo(() => isIOS(), [])
  const standalone = useMemo(() => isStandalone(), [])

  const refresh = useCallback(async () => {
    const state = await getPushState()
    setSupported(state.supported)
    setPermission(state.permission)
    setSubscription(state.subscription)
    setChecking(false)
    onStatusChange?.(state.subscribed)

    // 서버에 저장된 키워드가 있으면 그 값을 보여 준다(다른 기기에서 저장한 경우).
    if (state.subscribed) {
      const saved = await fetchKeywords(state.subscription)
      if (Array.isArray(saved)) setKeywords(normalizeKeywords(saved))
    }
    return state
  }, [onStatusChange])

  useEffect(() => {
    if (!open) return
    closeRef.current?.focus()
    setNotice(null)
    setChecking(true)
    refresh()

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
  }, [open, onClose, refresh])

  useEffect(() => {
    saveJSON('hotdeal.pushKeywords', keywords)
  }, [keywords])

  const addKeyword = (word) => {
    const next = normalizeKeywords([...keywords, String(word || '').slice(0, MAX_KEYWORD_LENGTH)])
    if (next.length === keywords.length && word) {
      if (keywords.length >= MAX_KEYWORDS) setNotice({ type: 'info', text: `키워드는 최대 ${MAX_KEYWORDS}개까지 넣을 수 있어요.` })
      else setNotice({ type: 'info', text: '이미 넣은 키워드예요.' })
      return
    }
    setKeywords(next)
    setNotice(null)
  }

  const removeKeyword = (word) => {
    setKeywords((prev) => prev.filter((k) => k !== word))
    setNotice(null)
  }

  const submitDraft = () => {
    const word = draft.trim()
    if (!word) return
    addKeyword(word)
    setDraft('')
    inputRef.current?.focus()
  }

  const handleEnable = async () => {
    if (busy) return
    setBusy('enable')
    setNotice(null)
    try {
      const sub = await enablePush(keywords)
      setSubscription(sub)
      setPermission('granted')
      onStatusChange?.(true)
      setNotice({ type: 'ok', text: '알림을 켰어요. 새 딜이 올라오면 알려 드릴게요.' })
    } catch (err) {
      const e = err instanceof PushError ? err : new PushError('알림을 켜지 못했어요. 잠시 뒤 다시 시도해 주세요.')
      setNotice({ type: 'error', text: e.message })
      await refresh()
    } finally {
      setBusy('')
    }
  }

  const handleSave = async () => {
    if (busy || !subscription) return
    setBusy('save')
    setNotice(null)
    try {
      await saveSubscription(subscription, keywords)
      setNotice({ type: 'ok', text: '키워드를 저장했어요.' })
    } catch (err) {
      const e = err instanceof PushError ? err : new PushError('키워드를 저장하지 못했어요.')
      setNotice({ type: 'error', text: e.message })
    } finally {
      setBusy('')
    }
  }

  const handleDisable = async () => {
    if (busy) return
    setBusy('disable')
    setNotice(null)
    try {
      await removeSubscription(subscription)
      setSubscription(null)
      onStatusChange?.(false)
      setNotice({ type: 'info', text: '알림을 껐어요. 키워드는 이 기기에 남아 있어요.' })
    } catch (err) {
      const e = err instanceof PushError ? err : new PushError('알림을 끄지 못했어요.')
      setNotice({ type: 'error', text: e.message })
      await refresh()
    } finally {
      setBusy('')
    }
  }

  const handleTest = async () => {
    if (busy) return
    setBusy('test')
    setNotice(null)
    try {
      await showTestNotification(keywords)
      setNotice({ type: 'ok', text: '테스트 알림을 보냈어요. 화면 위쪽(또는 알림 센터)을 확인해 보세요.' })
    } catch (err) {
      const e = err instanceof PushError ? err : new PushError('테스트 알림을 띄우지 못했어요.')
      setNotice({ type: 'error', text: e.message })
    } finally {
      setBusy('')
    }
  }

  if (!open) return null

  const statusText = checking
    ? '확인 중…'
    : !supported
      ? '이 브라우저는 지원하지 않아요'
      : subscribed
        ? '알림 켜짐'
        : permission === 'denied'
          ? '알림 차단됨'
          : '알림 꺼짐'

  const statusTone = !supported || permission === 'denied'
    ? 'bg-rose-50 text-rose-600 dark:bg-rose-500/10 dark:text-rose-300'
    : subscribed
      ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300'
      : 'bg-slate-100 text-slate-600 dark:bg-white/10 dark:text-slate-300'

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/50 p-0 backdrop-blur-sm sm:items-center sm:p-4"
      onClick={onClose}
      role="presentation"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="push-title"
        className="flex max-h-[92vh] w-full max-w-lg flex-col overflow-hidden rounded-t-2xl bg-white shadow-pop dark:bg-[#12151b] sm:rounded-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3.5 dark:border-white/10">
          <h2 id="push-title" className="flex items-center gap-2 text-[15px] font-extrabold tracking-tight text-slate-900 dark:text-white">
            <span className="text-orange-500 dark:text-orange-400">
              <BellIcon className="h-4.5 w-4.5" />
            </span>
            키워드 알림
            <span className={`badge ${statusTone}`}>{statusText}</span>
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
          <p className="text-[12.5px] leading-relaxed text-slate-500 dark:text-slate-400">
            원하는 키워드를 넣어 두면, 새 딜의 <strong className="font-semibold text-slate-700 dark:text-slate-200">제목·쇼핑몰·카테고리</strong>에
            그 단어가 들어 있을 때 알림을 보내 드려요. 대소문자는 구분하지 않아요.
          </p>

          {apple && !standalone ? (
            <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2.5 text-[12px] leading-relaxed text-amber-800 dark:border-amber-400/30 dark:bg-amber-400/10 dark:text-amber-200">
              아이폰에서는 먼저 <strong>공유 → 홈 화면에 추가</strong>로 설치한 앱에서 열어야 알림을 켤 수 있어요.
              (iOS 16.4 이상 Safari)
            </div>
          ) : null}

          {/* 키워드 입력 */}
          <div className="mt-4">
            <div className="flex items-center justify-between">
              <h3 className="text-[12px] font-bold uppercase tracking-wide text-orange-600 dark:text-orange-400">내 키워드</h3>
              <span className="text-[11.5px] text-slate-400 dark:text-slate-500">
                {keywords.length}/{MAX_KEYWORDS}
              </span>
            </div>

            <div className="mt-2 flex gap-1.5">
              <input
                ref={inputRef}
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault()
                    submitDraft()
                  }
                }}
                maxLength={MAX_KEYWORD_LENGTH}
                placeholder="예: 맥북, 삼다수, 치킨"
                aria-label="알림 키워드 입력"
                className="h-10 min-w-0 flex-1 rounded-xl border border-slate-200 bg-white px-3 text-[13.5px] text-slate-900 placeholder:text-slate-400
                  focus:border-orange-400 focus:outline-none focus:ring-4 focus:ring-orange-500/10
                  dark:border-white/10 dark:bg-white/[.05] dark:text-white dark:placeholder:text-slate-500 dark:focus:border-orange-400/60"
              />
              <button
                onClick={submitDraft}
                disabled={!draft.trim() || keywords.length >= MAX_KEYWORDS}
                className="h-10 shrink-0 rounded-xl bg-slate-900 px-3.5 text-[13px] font-semibold text-white transition disabled:opacity-40
                  dark:bg-white dark:text-slate-900"
              >
                추가
              </button>
            </div>

            {keywords.length ? (
              <ul className="mt-2.5 flex flex-wrap gap-1.5" aria-label="추가한 키워드">
                {keywords.map((word) => (
                  <li key={word}>
                    <span className="chip chip-on pr-1.5">
                      {word}
                      <button
                        onClick={() => removeKeyword(word)}
                        aria-label={`${word} 삭제`}
                        className="grid h-4.5 w-4.5 place-items-center rounded-full text-orange-500/80 hover:bg-orange-500/15 hover:text-orange-700 dark:text-orange-300/80 dark:hover:text-orange-100"
                      >
                        ×
                      </button>
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="mt-2.5">
                <p className="text-[11.5px] text-slate-400 dark:text-slate-500">자주 찾는 키워드로 시작해 보세요.</p>
                <ul className="mt-1.5 flex flex-wrap gap-1.5">
                  {SUGGESTIONS.map((word) => (
                    <li key={word}>
                      <button
                        onClick={() => addKeyword(word)}
                        className="chip"
                        aria-label={`${word} 키워드 추가`}
                      >
                        + {word}
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {notice ? (
            <p
              role="status"
              className={`mt-3 rounded-xl px-3 py-2.5 text-[12px] leading-relaxed ${
                notice.type === 'error'
                  ? 'border border-rose-200 bg-rose-50 text-rose-700 dark:border-rose-400/30 dark:bg-rose-500/10 dark:text-rose-200'
                  : notice.type === 'ok'
                    ? 'border border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-400/30 dark:bg-emerald-500/10 dark:text-emerald-200'
                    : 'border border-slate-200 bg-slate-50 text-slate-600 dark:border-white/10 dark:bg-white/[.04] dark:text-slate-300'
              }`}
            >
              {notice.text}
            </p>
          ) : null}

          {!supported && !checking ? (
            <p className="mt-3 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-[12px] leading-relaxed text-slate-600 dark:border-white/10 dark:bg-white/[.04] dark:text-slate-300">
              지금 쓰는 브라우저에서는 웹 푸시를 쓸 수 없어요. 크롬·엣지·사파리(iOS 16.4 이상, 홈 화면에 추가)에서 열어 주세요.
            </p>
          ) : null}

          <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50/70 px-3 py-2.5 dark:border-white/10 dark:bg-white/[.03]">
            <p className="text-[11.5px] leading-relaxed text-slate-500 dark:text-slate-400">
              기기별 알림 주소와 키워드만 저장해요. 이름·전화번호 같은 개인정보는 받지 않고, 알림을 끄면 바로 지워져요.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 px-4 py-3 dark:border-white/10">
          {subscribed ? (
            <button
              onClick={handleSave}
              disabled={busy === 'save'}
              className="h-10 flex-1 rounded-xl bg-orange-500 px-4 text-[13.5px] font-bold text-white transition hover:bg-orange-600 disabled:opacity-60"
            >
              {busy === 'save' ? '저장 중…' : '키워드 저장'}
            </button>
          ) : (
            <button
              onClick={handleEnable}
              disabled={busy === 'enable' || !supported}
              className="h-10 flex-1 rounded-xl bg-orange-500 px-4 text-[13.5px] font-bold text-white transition hover:bg-orange-600 disabled:opacity-60"
            >
              {busy === 'enable' ? '켜는 중…' : '푸시 알림 켜기'}
            </button>
          )}

          <button
            onClick={handleTest}
            disabled={busy === 'test' || !supported}
            className="h-10 shrink-0 rounded-xl border border-slate-200 bg-white px-3 text-[12.5px] font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-50
              dark:border-white/10 dark:bg-white/[.05] dark:text-slate-200 dark:hover:bg-white/10"
          >
            테스트 알림
          </button>

          {subscribed ? (
            <button
              onClick={handleDisable}
              disabled={busy === 'disable'}
              className="h-10 shrink-0 rounded-xl px-2.5 text-[12.5px] font-semibold text-slate-500 transition hover:text-rose-600 disabled:opacity-50 dark:text-slate-400 dark:hover:text-rose-300"
            >
              알림 끄기
            </button>
          ) : null}
        </div>
      </div>
    </div>
  )
}
