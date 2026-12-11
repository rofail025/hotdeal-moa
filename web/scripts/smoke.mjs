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
  endedCards.length === Math.min(expectedEnded, 24),
  `${endedCards.length}개 카드 (기대 ${Math.min(expectedEnded, 24)}개)`,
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


let failed = 0
for (const [name, ok, detail] of checks) {
  if (!ok) failed += 1
  console.log(`${ok ? '✅' : '❌'} ${name} — ${detail}`)
}
process.exit(failed ? 1 : 0)
