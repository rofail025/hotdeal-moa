/* 핫딜통 서비스 워커 — 웹 푸시 수신 + 알림 클릭 처리
 *
 * 발송 서버(hotdeal-data)가 보내는 payload 예:
 *   { "title": "🍎 맥북 에어 M2 119만원", "body": "쿠팡 · 디지털/PC", "url": "https://...", "icon": "/icon-192.png" }
 */
const ICON = '/icon-192.png'

self.addEventListener('install', () => {
  self.skipWaiting()
})

self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim())
})

self.addEventListener('push', (event) => {
  let payload = {}
  try {
    payload = event.data ? event.data.json() : {}
  } catch {
    try {
      payload = { body: event.data ? event.data.text() : '' }
    } catch {
      payload = {}
    }
  }

  const title = payload.title || '핫딜통'
  const body = payload.body || '새 핫딜이 올라왔어요.'
  const url = payload.url || '/'

  event.waitUntil(
    self.registration.showNotification(title, {
      body,
      icon: payload.icon || ICON,
      badge: ICON,
      tag: payload.tag || `hotdeal-${url}`,
      data: { url },
      renotify: false,
    }),
  )
})

self.addEventListener('notificationclick', (event) => {
  event.notification.close()

  let target
  try {
    target = new URL(event.notification.data?.url || '/', self.location.origin).href
  } catch {
    target = self.location.origin + '/'
  }

  event.waitUntil(
    (async () => {
      const windows = await self.clients.matchAll({ type: 'window', includeUncontrolled: true })
      const sameOrigin = windows.find((client) => {
        try {
          return new URL(client.url).origin === self.location.origin
        } catch {
          return false
        }
      })
      if (sameOrigin) {
        await sameOrigin.focus()
        if ('navigate' in sameOrigin) {
          try {
            await sameOrigin.navigate(target)
          } catch {
            /* 이동이 막히면 포커스만 */
          }
        }
        return
      }
      await self.clients.openWindow(target)
    })(),
  )
})

/* 브라우저가 구독을 새로 만들면(키 교체 등) 열려 있는 앱에 알려 준다. */
self.addEventListener('pushsubscriptionchange', (event) => {
  event.waitUntil(
    (async () => {
      const windows = await self.clients.matchAll({ type: 'window', includeUncontrolled: true })
      for (const client of windows) client.postMessage({ type: 'pushsubscriptionchange' })
    })(),
  )
})
