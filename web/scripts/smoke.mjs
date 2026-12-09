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

let failed = 0
for (const [name, ok, detail] of checks) {
  if (!ok) failed += 1
  console.log(`${ok ? '✅' : '❌'} ${name} — ${detail}`)
}
process.exit(failed ? 1 : 0)
