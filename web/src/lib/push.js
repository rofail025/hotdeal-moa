/**
 * 웹 푸시(키워드 알림) 공통 로직.
 *
 * - VAPID 공개키는 여기 상수로 들어갑니다. (비공개키는 GitHub Actions Secrets 에만)
 * - 구독 정보는 Supabase REST API 의 push_subscriptions 테이블에 저장합니다.
 *   테이블이 아직 없으면(관리자가 SQL 을 실행하기 전) 친절한 안내 문구로 바꿔 던집니다.
 */

export const VAPID_PUBLIC_KEY =
  'BEFF2H116N36dgSqOOx0lA_uGkZICb49zK3n3zgZbkdpEtiwaUcSRPBM8xPQ_s4enmFlv6Avd9ktQg6Pp3nvBkw'

const SUPABASE_URL = 'https://vokwgrpbkcqgzrasgrya.supabase.co'
const SUPABASE_KEY = 'sb_publishable_JKKlygj6AwY0x0ONOMIQGA_mGkb-jJe'
const TABLE_URL = `${SUPABASE_URL}/rest/v1/push_subscriptions`

/** 키워드 최대 개수 · 길이 */
export const MAX_KEYWORDS = 20
export const MAX_KEYWORD_LENGTH = 20

/** 앱이 아직 DB 를 준비하지 못했을 때 보여 줄 문구 */
export const TABLE_MISSING_MESSAGE =
  '알림 저장소가 아직 준비되지 않았어요. 사이트 관리자가 Supabase 에 테이블을 만들면 바로 쓸 수 있어요.'

export class PushError extends Error {
  constructor(message, kind = 'unknown') {
    super(message)
    this.name = 'PushError'
    this.kind = kind // 'unsupported' | 'permission' | 'backend' | 'network' | 'unknown'
  }
}

/** base64url 문자열을 Uint8Array 로 (applicationServerKey 용) */
export function urlBase64ToUint8Array(base64String) {
  const padded = (base64String + '='.repeat((4 - (base64String.length % 4)) % 4))
    .replace(/-/g, '+')
    .replace(/_/g, '/')
  const raw = atob(padded)
  const bytes = new Uint8Array(raw.length)
  for (let i = 0; i < raw.length; i += 1) bytes[i] = raw.charCodeAt(i)
  return bytes
}

function bytesEqual(a, b) {
  if (!a || !b || a.byteLength !== b.byteLength) return false
  const x = new Uint8Array(a)
  const y = new Uint8Array(b)
  for (let i = 0; i < x.length; i += 1) if (x[i] !== y[i]) return false
  return true
}

/** 이 브라우저에서 푸시를 쓸 수 있는지 */
export function pushSupported() {
  return (
    typeof window !== 'undefined' &&
    'serviceWorker' in navigator &&
    'PushManager' in window &&
    'Notification' in window
  )
}

/** 아이폰/아이패드 여부 */
export function isIOS() {
  if (typeof navigator === 'undefined') return false
  const ua = navigator.userAgent || ''
  // 아이패드OS 13+ 는 맥으로 보이므로 터치 지원까지 함께 본다.
  return /iPad|iPhone|iPod/.test(ua) || (/Macintosh/.test(ua) && (navigator.maxTouchPoints || 0) > 1)
}

/** 홈 화면에 추가한 앱(standalone)으로 열렸는지 */
export function isStandalone() {
  if (typeof window === 'undefined') return false
  return (
    window.matchMedia?.('(display-mode: standalone)').matches === true ||
    navigator.standalone === true
  )
}

/** 서비스 워커 등록 */
export async function registerServiceWorker() {
  if (!('serviceWorker' in navigator)) {
    throw new PushError('이 브라우저는 서비스 워커를 지원하지 않아요.', 'unsupported')
  }
  return navigator.serviceWorker.register('/sw.js', { scope: '/' })
}

/** 현재 구독 상태 읽기 (실패해도 예외를 던지지 않음) */
export async function getPushState() {
  const state = {
    supported: pushSupported(),
    permission: typeof Notification !== 'undefined' ? Notification.permission : 'unsupported',
    subscribed: false,
    subscription: null,
  }
  if (!state.supported) return state
  try {
    const reg = await navigator.serviceWorker.getRegistration('/')
    const sub = reg ? await reg.pushManager.getSubscription() : null
    state.subscription = sub || null
    state.subscribed = Boolean(sub)
  } catch {
    /* 상태를 못 읽어도 화면은 그대로 */
  }
  return state
}

/** 알림 권한 요청 + 구독 생성 */
async function subscribe() {
  if (typeof Notification === 'undefined') {
    throw new PushError('이 브라우저는 알림을 지원하지 않아요.', 'unsupported')
  }
  let permission = Notification.permission
  if (permission === 'default') permission = await Notification.requestPermission()
  if (permission !== 'granted') {
    throw new PushError(
      permission === 'denied'
        ? '브라우저에서 알림이 차단되어 있어요. 주소창 옆 자물쇠(사이트 설정)에서 알림을 허용으로 바꿔 주세요.'
        : '알림 권한을 허용해야 알림을 받을 수 있어요.',
      'permission',
    )
  }

  await registerServiceWorker()
  const reg = await navigator.serviceWorker.ready

  const key = urlBase64ToUint8Array(VAPID_PUBLIC_KEY)
  const existing = await reg.pushManager.getSubscription()

  if (existing) {
    // 예전 키로 만든 구독이면 새 키로 다시 만든다.
    if (bytesEqual(existing.options?.applicationServerKey, key)) return existing
    await existing.unsubscribe().catch(() => {})
  }

  return reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key })
}

/** 구독 객체에서 저장에 필요한 값만 뽑기 */
function serialize(sub) {
  const json = sub.toJSON ? sub.toJSON() : {}
  const keys = json.keys || {}
  return { endpoint: sub.endpoint, p256dh: keys.p256dh || '', auth: keys.auth || '' }
}

async function readError(res) {
  let body = null
  try {
    body = await res.json()
  } catch {
    /* 본문이 JSON 이 아닐 수 있다 */
  }
  const code = body?.code || ''
  const message = body?.message || ''
  if (res.status === 404 || code === 'PGRST205' || code === '42P01') {
    return new PushError(TABLE_MISSING_MESSAGE, 'backend')
  }
  if (res.status === 401 || res.status === 403 || code === '42501') {
    return new PushError(
      `알림 저장소 권한이 없어요. (${message || res.status}) 사이트 관리자에게 알려 주세요.`,
      'backend',
    )
  }
  return new PushError(
    `알림 저장에 실패했어요. (${message || `HTTP ${res.status}`}) 잠시 뒤 다시 시도해 주세요.`,
    'backend',
  )
}

function headers() {
  return {
    apikey: SUPABASE_KEY,
    Authorization: `Bearer ${SUPABASE_KEY}`,
    'Content-Type': 'application/json',
  }
}

/**
 * 키워드 저장(등록·수정).
 * endpoint 가 unique 라 upsert(resolution=merge-duplicates) 한 번으로 등록과 수정을 같이 처리한다.
 */
export async function saveSubscription(sub, keywords) {
  const { endpoint, p256dh, auth } = serialize(sub)
  if (!endpoint || !p256dh || !auth) {
    throw new PushError('브라우저가 구독 정보를 주지 않았어요. 알림을 껐다가 다시 켜 주세요.', 'unknown')
  }

  let res
  try {
    res = await fetch(`${TABLE_URL}?on_conflict=endpoint`, {
      method: 'POST',
      headers: { ...headers(), Prefer: 'resolution=merge-duplicates,return=minimal' },
      body: JSON.stringify([{ endpoint, p256dh, auth, keywords }]),
    })
  } catch {
    throw new PushError('네트워크에 연결하지 못했어요. 연결을 확인하고 다시 시도해 주세요.', 'network')
  }
  if (!res.ok) throw await readError(res)
  return true
}

/** 알림 끄기 — 서버 행을 지우고 브라우저 구독도 해지 */
export async function removeSubscription(sub) {
  const endpoint = sub?.endpoint
  if (endpoint) {
    let res
    try {
      res = await fetch(`${TABLE_URL}?endpoint=eq.${encodeURIComponent(endpoint)}`, {
        method: 'DELETE',
        headers: { ...headers(), Prefer: 'return=minimal' },
      })
    } catch {
      throw new PushError('네트워크에 연결하지 못했어요. 연결을 확인하고 다시 시도해 주세요.', 'network')
    }
    if (!res.ok && res.status !== 404) throw await readError(res)
  }
  await sub?.unsubscribe?.().catch(() => {})
  return true
}

/** 알림 켜기: 권한 → 구독 → 키워드 저장 */
export async function enablePush(keywords) {
  const sub = await subscribe()
  await saveSubscription(sub, keywords)
  return sub
}

/** 테스트 알림 — 서버를 거치지 않고 이 기기에만 띄운다 */
export async function showTestNotification(keywords = []) {
  if (typeof Notification === 'undefined') {
    throw new PushError('이 브라우저는 알림을 지원하지 않아요.', 'unsupported')
  }
  if (Notification.permission !== 'granted') {
    throw new PushError('먼저 알림을 켜 주세요.', 'permission')
  }
  try {
    await registerServiceWorker()
    const reg = await navigator.serviceWorker.ready
    const sample = keywords.find((k) => k && k.trim()) || '맥북'
    await reg.showNotification('핫딜통 알림 테스트', {
      body: `이렇게 도착해요 · "${sample}" 같은 키워드의 새 딜을 알려 드릴게요.`,
      icon: '/icon-192.png',
      badge: '/icon-192.png',
      tag: 'hotdeal-test',
      data: { url: '/' },
    })
    return true
  } catch {
    throw new PushError('테스트 알림을 띄우지 못했어요. 알림 권한과 사이트 설정을 확인해 주세요.', 'unknown')
  }
}

/**
 * 내 구독 행의 키워드 읽기 (다른 기기에서 저장한 값 동기화용).
 *
 * 표 전체 SELECT 는 열려 있지 않다(다른 사람 구독 목록 노출 방지).
 * Supabase 의 push_keywords_for(endpoint) 함수로 내 endpoint 한 줄만 읽는다.
 * 테이블·함수가 없거나 실패하면 null — 화면은 로컬 값으로 계속 동작한다.
 */
export async function fetchKeywords(sub) {
  const endpoint = sub?.endpoint
  if (!endpoint) return null
  try {
    const res = await fetch(`${SUPABASE_URL}/rest/v1/rpc/push_keywords_for`, {
      method: 'POST',
      headers: headers(),
      body: JSON.stringify({ p_endpoint: endpoint }),
    })
    if (!res.ok) return null
    const value = await res.json()
    return Array.isArray(value) ? value : null
  } catch {
    return null
  }
}

/** 키워드 배열 정리 — 공백 제거, 중복 제거, 길이·개수 제한 */
export function normalizeKeywords(list) {
  const seen = new Set()
  const out = []
  for (const raw of list || []) {
    const word = String(raw || '').trim().slice(0, MAX_KEYWORD_LENGTH)
    if (!word) continue
    const key = word.toLowerCase()
    if (seen.has(key)) continue
    seen.add(key)
    out.push(word)
    if (out.length >= MAX_KEYWORDS) break
  }
  return out
}
