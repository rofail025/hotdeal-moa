// 화면 폭 한 곳에서 관리.
// 헤더·필터바·본문·푸터가 모두 같은 폭을 써야 좌우 정렬이 어긋나지 않습니다.
// 기존 max-w-6xl(1152px)은 넓은 모니터에서 6열이 답답해 1440px 로 넓혔습니다.
export const PAGE_WIDTH = 'mx-auto w-full max-w-[1440px]'

// 카드 그리드: 모바일 2열 → 640px 3열 → 768px 4열 → 1024px 5열 → 1280px 6열
export const GRID_COLS = 'grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6'
