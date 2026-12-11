import { formatPrice, timeAgo } from '../lib/format'

const SOURCE_COLOR = {
  ppomppu: 'from-rose-500/90 to-red-600/90',
  ruliweb: 'from-blue-500/90 to-indigo-600/90',
  clien: 'from-emerald-500/90 to-teal-600/90',
  quasarzone: 'from-violet-500/90 to-purple-600/90',
  fmkorea: 'from-pink-500/90 to-rose-600/90',
  arca: 'from-amber-500/90 to-orange-600/90',
  dogdrip: 'from-slate-600/90 to-slate-800/90',
  eomisae: 'from-cyan-500/90 to-sky-600/90',
  coolenjoy: 'from-red-500/90 to-orange-600/90',
  mamibebe: 'from-fuchsia-500/90 to-pink-600/90',
  dcinside: 'from-sky-500/90 to-indigo-600/90',
  moyoplan: 'from-lime-500/90 to-green-600/90',
}

const SOURCE_BADGE = {
  ppomppu: 'bg-rose-50 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300',
  ruliweb: 'bg-blue-50 text-blue-700 dark:bg-blue-500/15 dark:text-blue-300',
  clien: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300',
  quasarzone: 'bg-violet-50 text-violet-700 dark:bg-violet-500/15 dark:text-violet-300',
  fmkorea: 'bg-pink-50 text-pink-700 dark:bg-pink-500/15 dark:text-pink-300',
  arca: 'bg-amber-50 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300',
  dogdrip: 'bg-slate-100 text-slate-700 dark:bg-white/10 dark:text-slate-300',
  eomisae: 'bg-cyan-50 text-cyan-700 dark:bg-cyan-500/15 dark:text-cyan-300',
  coolenjoy: 'bg-red-50 text-red-700 dark:bg-red-500/15 dark:text-red-300',
  mamibebe: 'bg-fuchsia-50 text-fuchsia-700 dark:bg-fuchsia-500/15 dark:text-fuchsia-300',
  dcinside: 'bg-sky-50 text-sky-700 dark:bg-sky-500/15 dark:text-sky-300',
  moyoplan: 'bg-lime-50 text-lime-700 dark:bg-lime-500/15 dark:text-lime-300',
}

// 디시인사이드 이미지 호스트 중 dcimg6·dcimg8 은 Referer 가 dcinside 도메인이
// 아니면 403 을 돌려줍니다.  브라우저는 우리 사이트 주소를 Referer 로 보낼 수
// 밖에 없어서 referrerPolicy 를 바꿔도 해결되지 않고, 같은 이미지 번호를 그대로
// 내려 주는 dcimg7 주소로만 바꿔 부릅니다(2026-12 확인: 저장된 썸네일 8개 모두
// dcimg7 에서 로드).  ppomppu 등 다른 사이트는 Referer 없는 요청이 필요하므로
// referrerPolicy="no-referrer" 를 그대로 둡니다.
const DCIMG_RE = /^https?:\/\/dcimg(?:6|8)\.dcinside\.co\.kr\//
const DCIMG_OK = 'https://dcimg7.dcinside.co.kr/'

export function imageSrc(url) {
  if (!url) return url
  return url.replace(DCIMG_RE, DCIMG_OK)
}

function CardImage({ deal, className = '' }) {
  const src = imageSrc(deal.thumbnail)
  return (
    <img
      src={src}
      alt=""
      loading="lazy"
      decoding="async"
      referrerPolicy="no-referrer"
      onError={(e) => {
        const img = e.currentTarget
        // 바꿔 부른 주소가 실패하면 원래 주소로 한 번만 더 시도합니다.
        if (img.dataset.fallback !== '1' && deal.thumbnail && img.src !== deal.thumbnail) {
          img.dataset.fallback = '1'
          img.src = deal.thumbnail
          return
        }
        img.remove()
      }}
      className={className}
    />
  )
}

export function Thumb({ deal, className = '' }) {
  if (!deal.thumbnail) return null
  return (
    <CardImage
      deal={deal}
      className={`h-full w-full object-cover transition duration-500 group-hover:scale-[1.035] ${className}`}
    />
  )
}

const SOURCE_SOFT = {
  ppomppu: 'from-rose-50 to-rose-100/70 dark:from-rose-500/10 dark:to-rose-500/5',
  ruliweb: 'from-blue-50 to-blue-100/70 dark:from-blue-500/10 dark:to-blue-500/5',
  clien: 'from-emerald-50 to-emerald-100/70 dark:from-emerald-500/10 dark:to-emerald-500/5',
  quasarzone: 'from-violet-50 to-violet-100/70 dark:from-violet-500/10 dark:to-violet-500/5',
  fmkorea: 'from-pink-50 to-pink-100/70 dark:from-pink-500/10 dark:to-pink-500/5',
  arca: 'from-amber-50 to-amber-100/70 dark:from-amber-500/10 dark:to-amber-500/5',
  dogdrip: 'from-slate-50 to-slate-100/80 dark:from-white/[.04] dark:to-white/[.02]',
  eomisae: 'from-cyan-50 to-cyan-100/70 dark:from-cyan-500/10 dark:to-cyan-500/5',
  coolenjoy: 'from-red-50 to-red-100/70 dark:from-red-500/10 dark:to-red-500/5',
  mamibebe: 'from-fuchsia-50 to-pink-100/70 dark:from-fuchsia-500/10 dark:to-fuchsia-500/5',
  dcinside: 'from-sky-50 to-indigo-100/70 dark:from-sky-500/10 dark:to-sky-500/5',
  moyoplan: 'from-lime-50 to-green-100/70 dark:from-lime-500/10 dark:to-lime-500/5',
}

function Fallback({ label, gradient, soft }) {
  return (
    <div className={`absolute inset-0 grid place-items-center bg-gradient-to-br ${soft}`}>
      <div className="flex flex-col items-center gap-1.5">
        <span
          className={`grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br ${gradient} text-[13px] font-extrabold text-white shadow-sm`}
        >
          {label?.slice(0, 1)}
        </span>
        <span className="text-[10.5px] font-medium tracking-tight text-slate-500/80 dark:text-slate-400/80">{label}</span>
      </div>
    </div>
  )
}

// 끝난 딜에 붙는 말.  판매 중지가 품절 때문인지, 기간이 끝난 것인지 구분해 줍니다.
function endedLabel(deal) {
  return /품절|매진/.test(deal.title || '') ? '품절' : '종료'
}

export default function DealCard({ deal, index = 0 }) {
  // rel 에 noreferrer 를 쓰면 Referer 없이 요청이 가는데, 뽐뿌는 Referer 없는
  // 접근을 403 으로 막습니다(2026-12 확인).  새 탭 보안(noopener)은 그대로 두고
  // Referer 만 남겨 카드가 실제로 열리게 합니다.
  const price = formatPrice(deal.price_num, deal.price_text)
  const badge = SOURCE_BADGE[deal.source] || 'bg-slate-100 text-slate-700 dark:bg-white/10 dark:text-slate-300'
  const gradient = SOURCE_COLOR[deal.source] || 'from-slate-500/90 to-slate-700/90'
  const soft = SOURCE_SOFT[deal.source] || 'from-slate-50 to-slate-100 dark:from-white/[.04] dark:to-white/[.02]'
  const ended = Boolean(deal.is_ended)
  const priceClass = ended
    ? 'whitespace-nowrap text-[14px] font-extrabold tracking-[-.02em] text-slate-400 line-through sm:text-[15.5px] dark:text-slate-500'
    : 'whitespace-nowrap text-[14px] font-extrabold tracking-[-.02em] text-rose-600 sm:text-[15.5px] dark:text-rose-400'

  return (
    <a
      href={deal.url}
      target="_blank"
      rel="noopener nofollow"
      className={`card group flex flex-col overflow-hidden animate-fade-up ${ended ? 'opacity-60' : ''}`}
      style={{ animationDelay: `${Math.min(index, 12) * 18}ms` }}
      title={deal.title}
      aria-label={ended ? `${endedLabel(deal)}된 딜 · ${deal.title}` : deal.title}
    >
      <div className="relative aspect-[16/10] overflow-hidden bg-slate-100 dark:bg-white/[.04]">
        <Fallback label={deal.source_label} gradient={gradient} soft={soft} />
        {deal.thumbnail ? (
          <CardImage
            deal={deal}
            className={`absolute inset-0 h-full w-full object-cover transition duration-500 group-hover:scale-[1.035] ${
              ended ? 'grayscale' : ''
            }`}
          />
        ) : null}
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/25 via-transparent to-transparent opacity-70" />

        <span className={`absolute left-2 top-2 inline-flex items-center rounded-md bg-gradient-to-br ${gradient} px-1.5 py-1 text-[11px] font-bold leading-none text-white shadow-sm backdrop-blur`}>
          {deal.source_label}
        </span>
        {ended ? (
          <span className="absolute left-2 top-9 inline-flex items-center rounded-md bg-slate-700/85 px-1.5 py-1 text-[11px] font-bold leading-none text-white shadow-sm backdrop-blur">
            {endedLabel(deal)}
          </span>
        ) : null}
        {deal.mall && deal.mall !== '기타' ? (
          <span className="absolute right-2 top-2 inline-flex items-center rounded-md bg-white/90 px-1.5 py-1 text-[11px] font-semibold leading-none text-slate-700 shadow-sm backdrop-blur dark:bg-slate-900/80 dark:text-slate-200">
            {deal.mall}
          </span>
        ) : null}
      </div>

      <div className="flex flex-1 flex-col gap-2 p-3">
        <h3 className="line-clamp-2 text-[13.5px] font-semibold leading-[1.45] tracking-[-.01em] text-slate-900 group-hover:text-orange-600 dark:text-slate-100 dark:group-hover:text-orange-300">
          {deal.title}
        </h3>

        <div className="mt-auto flex flex-wrap items-end justify-between gap-x-2 gap-y-0.5 pt-0.5">
          <div className="min-w-0">
            {price ? (
              <div className={priceClass}>
                {price}
              </div>
            ) : (
              <div className="text-[12px] font-medium text-slate-400 dark:text-slate-500">가격 정보 없음</div>
            )}
          </div>
          <div className="flex shrink-0 items-center gap-1.5">
            {deal.is_popular ? (
              <span className="badge bg-orange-50 font-bold text-orange-600 dark:bg-orange-500/15 dark:text-orange-300">
                인기
              </span>
            ) : null}
            {deal.category && deal.category !== '기타' ? (
              <span className="badge bg-slate-100 text-slate-500 dark:bg-white/[.06] dark:text-slate-400">
                {deal.category}
              </span>
            ) : null}
            <span className="text-[11.5px] tabular-nums text-slate-400 dark:text-slate-500">{timeAgo(deal.posted_at)}</span>
          </div>
        </div>
      </div>
    </a>
  )
}
