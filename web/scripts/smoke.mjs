/**
 * Headless render smoke test — no browser needed.
 *
 *   node scripts/smoke.mjs
 *
 * Bundles the real app, renders it inside jsdom against the real
 * public/data/deals.json, and checks that cards, price and filters render.
 */
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { JSDOM } from 'jsdom'
import { build } from 'esbuild'

const here = path.dirname(fileURLToPath(import.meta.url))
const root = path.resolve(here, '..')
const dataDir = path.join(root, 'public', 'data')

const result = await build({
  entryPoints: [path.join(root, 'src', 'main.jsx')],
  bundle: true,
  write: false,
  format: 'iife',
  jsx: 'automatic',
  loader: { '.css': 'empty' },
  define: { 'process.env.NODE_ENV': '"production"', 'import.meta.env.BASE_URL': '"/"' },
  logLevel: 'silent',
})
const code = result.outputFiles[0].text

const dom = new JSDOM('<!doctype html><html><body><div id="root"></div></body></html>', {
  url: 'http://localhost/',
  runScripts: 'outside-only',
  pretendToBeVisual: true,
})

dom.window.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} })
dom.window.fetch = async (url) => {
  const name = String(url).split('?')[0].replace(/^.*\/data\//, '')
  const file = path.join(dataDir, name)
  if (!fs.existsSync(file)) return { ok: false, status: 404, json: async () => ({}) }
  const body = fs.readFileSync(file, 'utf8')
  return { ok: true, status: 200, json: async () => JSON.parse(body) }
}

dom.window.eval(code)
await new Promise((r) => setTimeout(r, 400))

const doc = dom.window.document
// App.jsx 의 PAGE_SIZE(한 번에 그리는 카드 수)와 같은 값이어야 합니다.
const PAGE_SIZE = fs
  .readFileSync(path.join(root, 'src', 'App.jsx'), 'utf8')
  .match(/const PAGE_SIZE = (\d+)/)?.[1]
const PAGE_SIZE_NUM = Number(PAGE_SIZE)
const cards = doc.querySelectorAll('main a.card')
const deals = JSON.parse(fs.readFileSync(path.join(dataDir, 'deals.json'), 'utf8')).deals
const priceText = [...doc.querySelectorAll('main a.card')].filter((c) => /원|₩|\$/.test(c.textContent)).length
const badges = doc.querySelectorAll('main a.card span').length

const checks = [
  ['카드 렌더', cards.length > 0, `${cards.length}개 (전체 ${deals.length}개 중)`],
  ['가격 표시', priceText > cards.length * 0.5, `${priceText}/${cards.length} 카드`],
  ['배지/메타 렌더', badges > cards.length * 2, `${badges}개 span`],
  ['외부 링크', [...cards].every((c) => c.getAttribute('target') === '_blank' && c.href.startsWith('http')), '모두 새 탭 http 링크'],
  ['빈 상태 없음', !doc.body.textContent.includes('조건에 맞는 딜이 없어요'), '정상'],
]

// ── 레이아웃(6열·넓은 폭)·무한 스크롤 ─────────────────────────────────
const grid = doc.querySelector('main .grid')
const gridClass = grid ? grid.className : ''
checks.push([
  '카드 그리드 PC 6열',
  ['sm:grid-cols-3', 'md:grid-cols-4', 'lg:grid-cols-5', 'xl:grid-cols-6'].every((c) => gridClass.includes(c)),
  gridClass || '그리드 없음',
])
const mainClass = doc.querySelector('main')?.className || ''
checks.push([
  '본문 폭 1440px',
  mainClass.includes('max-w-[1440px]'),
  mainClass.split(' ').filter((c) => c.startsWith('max-w')).join(',') || '없음',
])
checks.push([
  'PAGE_SIZE 36',
  PAGE_SIZE_NUM === 36,
  `${PAGE_SIZE_NUM}개씩`,
])
checks.push([
  '첫 화면은 PAGE_SIZE 만큼만',
  cards.length === Math.min(PAGE_SIZE_NUM, deals.length),
  `${cards.length}개 카드 (PAGE_SIZE ${PAGE_SIZE_NUM})`,
])
const moreButton = [...doc.querySelectorAll('main button')].find((b) => b.textContent.includes('더 보기'))
checks.push([
  '무한 스크롤 센티널 + 보조 더 보기',
  Boolean(moreButton) && doc.body.textContent.includes('스크롤하면 다음 딜을 자동으로 불러옵니다'),
  moreButton ? moreButton.textContent.trim() : '없음',
])
if (moreButton) {
  moreButton.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }))
  await new Promise((r) => setTimeout(r, 250))
}
checks.push([
  '더 보기(대체 경로) 눌러도 다음 묶음 로드',
  doc.querySelectorAll('main a.card').length === Math.min(PAGE_SIZE_NUM * 2, deals.length),
  `${doc.querySelectorAll('main a.card').length}개`,
])
// ── 종료된 딜 표시·숨기기 ──────────────────────────────────────────────
// deals.json 에 실제로 들어 있는 종료/품절 구 표시를 먼저 세어 둡니다.
const endedInData = deals.filter((d) => d.is_ended)
const hideChip = [...doc.querySelectorAll('button')].find((b) => b.textContent.includes('종료된 딜 숨기기'))
checks.push(['종료 숨기기 토글 있음', Boolean(hideChip), hideChip ? hideChip.textContent.trim() : '없음'])
checks.push([
  '토글 옆 종료 개수 일치',
  Boolean(hideChip) && hideChip.textContent.replace(/[^\d]/g, '') === String(endedInData.length),
  `${hideChip ? hideChip.textContent.replace(/[^\d]/g, '') : '-'} vs 데이터 ${endedInData.length}개`,
])

// 기본값은 '숨기지 않음'(흐리게 보기) — 카드가 그대로 있어야 합니다.
checks.push(['기본값은 숨기지 않음', cards.length > 0, `${cards.length}개 카드`])

// "품절" 로 검색하면 종료 표시된 카드만 남습니다 → 배지·흐림·취소선 확인.
const search = doc.querySelector('input[type="search"], input[placeholder*="검색"]')
if (search) {
  const setValue = Object.getOwnPropertyDescriptor(dom.window.HTMLInputElement.prototype, 'value').set
  setValue.call(search, '품절')
  search.dispatchEvent(new dom.window.Event('input', { bubbles: true }))
  await new Promise((r) => setTimeout(r, 200))
}
const endedCards = [...doc.querySelectorAll('main a.card')]
const expectedEnded = endedInData.filter((d) => (d.title || '').includes('품절')).length
checks.push([
  '품절 검색 → 종료 카드만',
  endedCards.length === Math.min(expectedEnded, PAGE_SIZE_NUM),
  `${endedCards.length}개 카드 (기대 ${Math.min(expectedEnded, PAGE_SIZE_NUM)}개)`,
])
const endedBadge = (card) => [...card.querySelectorAll('span')]
  .map((s) => s.textContent.trim())
  .find((t) => ['종료', '품절', '마감'].includes(t))
checks.push([
  '종료 배지 렌더',
  endedCards.length > 0 && endedCards.every((c) => endedBadge(c)),
  endedCards.length ? `배지 ${endedBadge(endedCards[0])}` : '카드 없음',
])
checks.push([
  '종료 카드 흐림 처리',
  endedCards.length > 0 && endedCards.every((c) => c.className.includes('opacity-60')),
  endedCards.length ? endedCards[0].className.split(' ').filter((x) => x.startsWith('opacity')).join(',') : '카드 없음',
])

// 토글을 켜면 목록에서 사라지고, 끄면 다시 보입니다.
if (hideChip) {
  hideChip.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }))
  await new Promise((r) => setTimeout(r, 200))
}
const afterHide = doc.querySelectorAll('main a.card').length
checks.push(['토글 켜면 종료 딜 숨김', afterHide === 0, `${afterHide}개 남음`])
const hideChip2 = [...doc.querySelectorAll('button')].find((b) => b.textContent.includes('종료된 딜 숨기기'))
if (hideChip2) {
  hideChip2.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }))
  await new Promise((r) => setTimeout(r, 200))
}
checks.push([
  '토글 끄면 다시 보임',
  doc.querySelectorAll('main a.card').length === endedCards.length,
  `${doc.querySelectorAll('main a.card').length}개`,
])

// ── PWA: manifest·아이콘이 빌드 결과에 포함되는지 ───────────────────────
const dist = path.join(root, 'dist')
const manifestPath = path.join(dist, 'manifest.webmanifest')
let manifest = null
try {
  manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf8'))
} catch {
  manifest = null
}
checks.push(['manifest.webmanifest 빌드 포함', Boolean(manifest), manifestPath])
checks.push([
  'manifest 이름·표시 방식',
  Boolean(manifest) && manifest.name === '핫딜통' && manifest.display === 'standalone',
  manifest ? `${manifest.name} / ${manifest.display}` : '-',
])
const iconFiles = (manifest?.icons || []).map((i) => path.join(dist, i.src.replace(/^\//, '')))
checks.push([
  'manifest 아이콘 파일 존재',
  iconFiles.length >= 2 && iconFiles.every((f) => fs.existsSync(f)),
  iconFiles.map((f) => path.basename(f)).join(', '),
])
checks.push([
  'apple-touch-icon 존재',
  fs.existsSync(path.join(dist, 'apple-touch-icon.png')),
  'dist/apple-touch-icon.png',
])
const distHtml = fs.existsSync(path.join(dist, 'index.html'))
  ? fs.readFileSync(path.join(dist, 'index.html'), 'utf8') : ''
checks.push([
  'index.html 홈화면 메타',
  distHtml.includes('rel="manifest"') && distHtml.includes('apple-mobile-web-app-capable'),
  distHtml.includes('manifest.webmanifest') ? '링크 있음' : '링크 없음',
])


// ── 키워드 알림(웹 푸시) UI ─────────────────────────────────────────────
const setInput = (el, value) => {
  const setter = Object.getOwnPropertyDescriptor(dom.window.HTMLInputElement.prototype, 'value').set
  setter.call(el, value)
  el.dispatchEvent(new dom.window.Event('input', { bubbles: true }))
}
const clickEl = (el) => el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }))
const wait = (ms) => new Promise((r) => setTimeout(r, ms))

const bell = [...doc.querySelectorAll('button')].find((b) =>
  (b.getAttribute('aria-label') || '').includes('키워드 알림'),
)
checks.push(['🔔 알림 버튼 있음', Boolean(bell), bell ? bell.getAttribute('aria-label') : '없음'])

let pushDialogReady = false
if (bell) {
  clickEl(bell)
  await wait(250)
}
const pushDialog = doc.querySelector('[role="dialog"][aria-labelledby="push-title"]')
pushDialogReady = Boolean(pushDialog)
checks.push(['알림 모달 열림', pushDialogReady, pushDialogReady ? '키워드 알림 모달' : '없음'])

const kwInput = pushDialog ? pushDialog.querySelector('input[aria-label="알림 키워드 입력"]') : null
checks.push(['키워드 입력칸 있음', Boolean(kwInput), kwInput ? kwInput.getAttribute('placeholder') : '없음'])

if (kwInput) {
  setInput(kwInput, '맥북')
  await wait(100)
  const addBtn = [...pushDialog.querySelectorAll('button')].find((b) => b.textContent.trim() === '추가')
  checks.push(['키워드 추가 버튼 있음', Boolean(addBtn), addBtn ? '추가' : '없음'])
  if (addBtn) {
    clickEl(addBtn)
    await wait(200)
  }
}
const chips = pushDialog ? [...pushDialog.querySelectorAll('ul[aria-label="추가한 키워드"] li')].map((li) => li.textContent.trim()) : []
checks.push(['키워드 칩 표시', chips.some((t) => t.includes('맥북')), chips.length ? chips.join(',') : '없음'])

// jsdom 에는 serviceWorker/PushManager 가 없으므로 "지원하지 않음" 안내가 떠야 하고,
// 알림 켜기 버튼은 비활성, 앱은 죽지 않아야 한다.
checks.push([
  '미지원 브라우저 안내',
  Boolean(pushDialog) && pushDialog.textContent.includes('웹 푸시를 쓸 수 없어요'),
  pushDialog ? '안내 문구 표시' : '모달 없음',
])
const enableBtn = pushDialog
  ? [...pushDialog.querySelectorAll('button')].find((b) => /푸시 알림 켜기|키워드 저장/.test(b.textContent))
  : null
checks.push([
  '알림 켜기 버튼 상태',
  Boolean(enableBtn) && enableBtn.disabled === true,
  enableBtn ? (enableBtn.disabled ? '비활성(정상)' : '활성') : '없음',
])
checks.push([
  '테스트 알림 버튼 있음',
  Boolean(pushDialog) && [...pushDialog.querySelectorAll('button')].some((b) => b.textContent.includes('테스트 알림')),
  '테스트 알림',
])

// 서비스 워커·VAPID 공개키가 빌드 결과에 들어갔는지
const swPath = path.join(dist, 'sw.js')
const swText = fs.existsSync(swPath) ? fs.readFileSync(swPath, 'utf8') : ''
checks.push([
  'dist/sw.js 포함',
  swText.includes('showNotification') && swText.includes('notificationclick'),
  fs.existsSync(swPath) ? `${swText.length} bytes` : '없음',
])
const assetFiles = fs.existsSync(path.join(dist, 'assets'))
  ? fs.readdirSync(path.join(dist, 'assets')).filter((f) => f.endsWith('.js'))
  : []
const bundleText = assetFiles.map((f) => fs.readFileSync(path.join(dist, 'assets', f), 'utf8')).join('\n')
checks.push([
  'VAPID 공개키 번들 포함',
  bundleText.includes('BEFF2H116N36dgSqOOx0lA_uGkZICb49zK3n3zgZbkdpEtiwaUcSRPBM8xPQ_s4enmFlv6Avd9ktQg6Pp3nvBkw'),
  assetFiles.join(', '),
])
checks.push([
  'Supabase 구독 엔드포인트 번들 포함',
  bundleText.includes('/rest/v1/push_subscriptions'),
  'rest/v1/push_subscriptions',
])

// ── SEO: robots·sitemap·OG 이미지·메타태그 ──────────────────────────────
const readDist = (name) => {
  const p = path.join(dist, name)
  return fs.existsSync(p) ? fs.readFileSync(p, 'utf8') : ''
}
const robots = readDist('robots.txt')
checks.push([
  'robots.txt 배포 포함',
  robots.includes('User-agent: *') && robots.includes('Allow: /'),
  robots ? `${robots.length} bytes` : '없음',
])
checks.push([
  'robots.txt 검색봇·사이트맵',
  ['Yeti', 'Googlebot', 'Bingbot', 'Daumoa'].every((b) => robots.includes(b)) &&
    robots.includes('Sitemap: https://hotdealtong.vercel.app/sitemap.xml'),
  robots.includes('sitemap.xml') ? 'Sitemap 명시됨' : 'Sitemap 없음',
])
const sitemap = readDist('sitemap.xml')
checks.push([
  'sitemap.xml 홈 URL',
  sitemap.includes('<urlset') && sitemap.includes('<loc>https://hotdealtong.vercel.app/</loc>'),
  sitemap ? `${sitemap.length} bytes` : '없음',
])
let ogSize = ''
let ogOk = false
try {
  const buf = fs.readFileSync(path.join(dist, 'og-image.png'))
  const isPng = buf.slice(0, 8).toString('hex') === '89504e470d0a1a0a'
  const w = buf.readUInt32BE(16)
  const h = buf.readUInt32BE(20)
  ogOk = isPng && w === 1200 && h === 630
  ogSize = `${w}x${h}`
} catch {
  ogOk = false
  ogSize = '없음'
}
checks.push(['og-image.png 1200x630', ogOk, ogSize])
checks.push([
  'index.html SEO 메타',
  distHtml.includes('rel="canonical" href="https://hotdealtong.vercel.app/"') &&
    distHtml.includes('property="og:image" content="https://hotdealtong.vercel.app/og-image.png"') &&
    distHtml.includes('og:locale" content="ko_KR"') &&
    distHtml.includes('name="twitter:card" content="summary_large_image"'),
  'canonical·og:image·og:locale·twitter:card',
])
checks.push([
  'index.html 구조화 데이터(WebSite)',
  /"@type":\s*"WebSite"/.test(distHtml) && distHtml.includes('"alternateName": "hotdealtong"'),
  'JSON-LD WebSite',
])
checks.push([
  'index.html 초기 h1 폴백',
  /<div id="root">[\s\S]*?<h1[^>]*>핫딜통<\/h1>[\s\S]*?<\/div>/.test(distHtml),
  distHtml.includes('<h1') ? 'h1 포함' : '없음',
])

let failed = 0
for (const [name, ok, detail] of checks) {
  if (!ok) failed += 1
  console.log(`${ok ? '✅' : '❌'} ${name} — ${detail}`)
}
process.exit(failed ? 1 : 0)
