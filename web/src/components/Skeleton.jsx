import { GRID_COLS } from '../lib/layout'

export function CardSkeleton() {
  return (
    <div className="card overflow-hidden">
      <div className="skeleton aspect-[16/10] rounded-none" />
      <div className="flex flex-col gap-2 p-3">
        <div className="skeleton h-3.5 w-[92%]" />
        <div className="skeleton h-3.5 w-[64%]" />
        <div className="mt-2 flex items-center justify-between">
          <div className="skeleton h-4 w-20" />
          <div className="skeleton h-3 w-12" />
        </div>
      </div>
    </div>
  )
}

export function GridSkeleton({ count = 18 }) {
  return (
    <div className={GRID_COLS}>
      {Array.from({ length: count }).map((_, i) => (
        <CardSkeleton key={i} />
      ))}
    </div>
  )
}
