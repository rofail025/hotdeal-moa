# 🔥 핫딜모아 (hotdeal-moa)

한국 커뮤니티 8곳의 핫딜을 5분마다 모아서, 커뮤니티 기능 없이 **제목·가격·쇼핑몰·썸네일만** 보여주는 사이트입니다.
카드를 누르면 원문 게시글로 이동합니다. (DB 없음 · 정적 JSON · Vercel 무료 배포)

```
hotdeal-site/
├── crawler/                     파이썬 크롤러 (사본 · 실제 수집·커밋은 rofail025/hotdeal-data 저장소가 담당)
│   ├── run.py                   실행 진입점
│   ├── requirements.txt
│   └── hotdeal_crawler/
│       ├── models.py            Deal 데이터 모델
│       ├── normalize.py         가격/쇼핑몰/카테고리/시간 정규화
│       ├── fetch.py             HTTP 계층 (직접 요청 → 리더 프록시 폴백)
│       ├── base.py              BaseSource 공통 인터페이스
│       ├── runner.py            전체 실행 · 병합 · JSON 출력
│       └── sources/
│           ├── __init__.py      레지스트리 (파일 추가하면 자동 등록)
│           ├── ppomppu.py       뽐뿌 (RSS)
│           ├── ruliweb.py       루리웹
│           ├── clien.py         클리앙
│           ├── arca.py          아카라이브
│           ├── dogdrip.py       개드립
│           ├── eomisae.py       어미새 (RSS: 인기정보 · 기타정보 · 전체)
│           ├── mamibebe.py      맘이베베 카페 핫딜방 (네이버 카페 JSON API)
│           ├── dcinside.py      디시인사이드 (핫딜·할인상품·할인쿠폰·음향핫딜 갤러리)
│           ├── quasarzone.py    퀘이사존 (미등록 · 보관)
│           ├── fmkorea.py       에펨코리아 (미등록 · 보관)
│           └── coolenjoy.py     쿨엔조이 (미등록 · 보관)
├── web/                         React + Vite + Tailwind 프론트엔드
│   ├── public/data/deals.json   ← Raw 를 못 읽을 때 쓰는 마지막 배포본
│   ├── public/data/status.json  ← 사이트별 수집 성공/실패 요약
│   ├── scripts/smoke.mjs        헤드리스 렌더 테스트
│   ├── public/sw.js             서비스 워커 (웹 푸시 수신·알림 클릭)
│   └── src/
│       ├── App.jsx  ·  components/ (Header, FilterBar, DealCard, PushModal, Skeleton)
│       └── lib/ (useDeals, format, push)
├── vercel.json                  저장소 루트에서 바로 배포되도록 설정
└── DEPLOY_GUIDE.md              비개발자용 배포 설명서
```

## 미리보기

| 데스크톱 | 모바일 | 다크 모드 |
|---|---|---|
| ![데스크톱](docs/preview-desktop.png) | ![모바일](docs/preview-mobile.png) | ![다크](docs/preview-dark.png) |

## 빠르게 실행하기

```bash
# 1) 크롤러 (파이썬 3.11+)
cd crawler
pip install -r requirements.txt
python run.py                 # web/public/data/ 아래에 deals.json, status.json 생성
python tests/test_normalize.py   # 가격·쇼핑몰·카테고리·시간 정규화 테스트 (29개 항목)

# 2) 프론트엔드 (Node 18+)
cd ../web
npm install
npm run dev                   # http://localhost:5173
npm run build                 # dist/ 정적 파일
node scripts/smoke.mjs        # 헤드리스 렌더 점검 (jsdom)
```

크롤러 옵션:

```bash
python run.py --sites clien,arca      # 특정 사이트만
python run.py --limit 60              # 사이트당 최대 수집 개수
python run.py --no-jina               # 리더 프록시 폴백 끄기 (해외 IP 차단 사이트는 실패)
python run.py --no-merge              # 기존 deals.json 과 합치지 않음
PROXY_URL=http://... python run.py    # 국내 프록시 사용 (차단 사이트용)
```

## 데이터 형식

실시간 데이터는 **`rofail025/hotdeal-data` 저장소의 `data/deals.json`** 이고, 사이트는 GitHub Raw 로 직접 읽습니다.
`web/public/data/deals.json` 은 Raw 가 막혔을 때만 쓰는 배포본입니다.

```json
{
  "updated_at": "2026-12-09T21:10:00+09:00",
  "count": 158,
  "sources": [{ "name": "clien", "label": "클리앙", "count": 31, "status": "ok" }],
  "deals": [
    {
      "id": "clien-19302023",
      "source": "clien",
      "source_label": "클리앙",
      "title": "[스팀] Hunting Simulator 2 95% 할인 1,050원",
      "url": "https://www.clien.net/service/board/jirum/19302023",
      "price_text": "1,050원",
      "price_num": 1050,
      "currency": "KRW",
      "mall": "기타",
      "category": "디지털/PC",
      "is_popular": false,
      "thumbnail": "https://edgio.clien.net/...jpg",
      "posted_at": "2026-12-08T20:17:48+09:00",
      "crawled_at": "2026-12-09T21:10:02+09:00"
    }
  ]
}
```

`status.json` 은 사이트별 결과(`ok` / `empty` / `error` / `blocked`)와 이유를 남깁니다.

## 새 커뮤니티 추가하기

1. `crawler/hotdeal_crawler/sources/` 에 파일 하나를 만듭니다.

```python
from ..base import BaseSource, abs_url, clean, soup_of
from ..models import Deal

class MySiteSource(BaseSource):
    key = "mysite"
    label = "마이사이트"
    list_urls = ("https://example.com/hotdeal",)
    # 게시판이 자체 인기글/베스트 탭을 운영하면 그 주소를 넣습니다.
    # 여기서 모인 글은 is_popular=True 로 표시되어 사이트 `인기` 탭에 함께 나옵니다.
    popular_urls = ("https://example.com/hotdeal?best=1",)

    def parse(self, html, url):
        s = soup_of(html)
        return [Deal(source=self.key, source_label=self.label, native_id="1",
                     title=clean(a.get_tag()), url=abs_url(url, a["href"]))
                for a in s.select("li.deal a.title")]
```

2. `sources/__init__.py` 의 `_autoregister()` 목록에 모듈 이름을 추가합니다.
3. 사이트 표시 순서는 `sources/__init__.py` 의 `order` 리스트에서 정합니다.

## 수집 사이트 (2026-12 기준 실제 결과)

현재 활성 8곳 모두 수집에 성공합니다.

| 사이트 | 상태 | 이유 |
|---|---|---|
| 뽐뿌 | ✅ | 목록 페이지(PC·모바일)에서 썸네일·말머리 수집, 막히면 RSS 로 폴백 |
| 루리웹 | ✅ | 해외 IP 패킷 차단 → 리더 프록시(r.jina.ai) 경유 |
| 클리앙 | ✅ | 직접 요청 |
| 아카라이브 | ✅ | 직접 요청 (GitHub Actions 러너 IP에서 403 → 리더 프록시 폴백) |
| 개드립 | ✅ | Cloudflare → 리더 프록시 경유 |
| 어미새 | ✅ | 해외 IP 403 → 리더 프록시 + RSS (인기정보·기타정보·전체 최신글) + 목록에서 썸네일 |
| 맘이베베 | ✅ | 네이버 카페 글목록 JSON API(`ArticleListV2dot1.json`) 직접 요청 |
| 디시인사이드 | ✅ | 마이너 갤러리 목록(핫딜·할인상품·할인쿠폰·음향핫딜) 직접 요청 · 같은 딜 중복 접기 |

퀘이사존 · 에펨코리아 · 쿨엔조이는 해외/데이터센터 IP를 막아둔 사이트라
국내 IP나 실제 브라우저 없이는 수집이 불가능해, 활성 목록에서 빼 두었습니다.
파서는 `sources/quasarzone.py` · `sources/fmkorea.py` · `sources/coolenjoy.py` 에
그대로 남아 있고 `sources/__init__.py` 의 등록 목록에만 들어 있지 않습니다 —
국내 서버(프록시/VPS)에서 돌릴 때 그 파일들의 모듈 이름을 등록 목록에 다시 넣으면 살아납니다.
프록시는 `PROXY_URL` 환경변수로 넣으면 됩니다.

## 참고

- 각 게시물의 저작권은 원 작성자에게 있습니다. 이 사이트는 제목·가격·링크만 보여주고 본문/댓글을 복제하지 않습니다.
- 크롤링은 `hotdeal-data` 의 GitHub Actions 가 5분 주기로 돌립니다.

### 분류와 썸네일 규칙

- **카테고리**: `인기` + `식품` · `디지털/PC` · `가전제품` · `의류` · `신발/잡화` ·
  `뷰티/미용` · `생활/주방` · `도서/티켓` · `유아동/반려` · `기타` 의 11개 탭입니다.
  저장되는 분류는 10개 일반 카테고리이고, `인기` 는 각 게시판이 직접 고른 인기글·
  베스트 피드에서 온 글에 붙는 `is_popular` 표시로 모읍니다.
- **분류(`category`)**: 게시판이 주는 말머리(`raw_category`)를 1순위로 씁니다 —
  뽐뿌 `[식품/건강]`·`[컴퓨터]`·`[디지털]`·`[가전/가구]`·`[의류/잡화]`, 루리웹
  `구분`(음식·게임S/W·PC/하드웨어…), 아카라이브 배지(SW/게임·전자제품), 개드립
  `[전자]` 같은 값이 `normalize.py` 의 표로 옮겨집니다.  말머리가 없으면 제목
  키워드 사전으로 판단하고, 이월된 글도 매 크롤링마다 다시 분류합니다.
- **썸네일**: 뽐뿌·어미새는 글번호로 썸네일 주소가 정해져 있어 목록 페이지가
  막히거나 RSS 로만 받아도 사진이 붙습니다(뽐뿌 `zboard/data/_thumb/…/small_<번호>.jpg`,
  어미새 `files/thumbnails/<번호 뒤 3자리>/…/300x300.crop.jpg`).  사진이 없는
  글은 그 주소가 404 이고, 카드(`DealCard.jsx`)는 `referrerPolicy="no-referrer"`
  로 이미지를 읽으며 실패하면 기본 그라데이션으로 대신 보여 줍니다.
