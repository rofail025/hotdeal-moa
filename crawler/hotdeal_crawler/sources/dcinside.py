"""디시인사이드 (dcinside.com) 핫딜 갤러리 묶음.

디시인사이드에는 핫딜 글이 올라오는 마이너 갤러리가 여러 개 있고, 성격이 서로
다릅니다.  실제 핫딜/특가 게시물이 꾸준히 올라오는 곳만 골라 **한 출처
(`key="dcinside"`)** 로 묶습니다.

* ``hotdeal1`` — 핫딜 마이너 갤러리.  하루 종일 실제 딜 글이 올라오는 본진이라
  두 페이지까지 읽습니다.
* ``discountproduct`` (할인상품) · ``discountcoupon`` (할인쿠폰) ·
  ``hifihotdeal`` (음향핫딜) — 같은 '핫갤러' 계정이 위 딜을 갤러리마다
  제목만 살짝 바꿔 함께 올리는 곳입니다.  올라오는 글 자체는 꾸준한 딜
  글이지만 본진과 겹치므로, 아래 `_collapse_duplicates()` 로 같은 딜을
  하나만 남깁니다.

다음 갤러리는 확인해 보고 **넣지 않았습니다**: 알리익스프레스(aliex) · 테무
(temu) · 해외직구(jikgu) · 알리 핫딜정보(aliehotdil) 는 배송·통관·잡담이
대부분이거나 사실상 멈춘 갤러리이고, 뽐뿌(ppomppu) · 딜러(deal) 갤러리는
글이 거의 없습니다.

목록 페이지(`tr.ub-content.us-post`)가 글번호·말머리(`td.gall_subject`)·
제목·작성시각(KST)·조회/추천 수를 모두 주므로 목록만 읽습니다.  공지/설문/AD
줄은 글번호 자리에 숫자가 없어서 걸러집니다.  댓글 수는 제목 옆
`span.reply_num`("[3]") 에 있습니다.

썸네일은 목록에 없고 본문에만 있습니다.  5분마다 도는 크롤러라 글마다 본문을
받으면 사이트에 부담이 크므로, 사진 긴 글 중 **새 글 몇 개만**(`MAX_THUMBNAILS`)
본문을 열어 첫 이미지를 채웁니다.  나머지 카드는 기본 그라데이션으로 보입니다.

개념글 탭(`exception_mode=recommend`)은 갤러리에 따라 비어 있기도 하는데,
글이 있으면 `is_popular=True` 로 사이트의 `인기` 탭에 함께 올립니다.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

from ..base import BaseSource, clean, img_url, soup_of
from ..models import Deal, now_kst
from ..normalize import parse_price, parse_when

BASE = "https://gall.dcinside.com"
LIST = BASE + "/mgallery/board/lists/?id={gid}&page={page}"
POPULAR = BASE + "/mgallery/board/lists/?id={gid}&exception_mode=recommend"
VIEW = BASE + "/mgallery/board/view/?id={gid}&no={no}"

# 사진 글이어도 본문을 이만큼만 열어 썸네일을 채웁니다(크롤링 부담 제한).
MAX_THUMBNAILS = 8
VIEW_DELAY = 0.15

# 공지/설문/광고 줄의 말머리
SKIP_SUBJECTS = {"공지", "설문", "AD", "이벤트", "운영자"}

# 핫딜이 아닌 홍보·질문 잡글.  갤러리에 끼어드는 "우리 사이트에 모아 봄",
# "토스쇼핑 실시간 랭킹" 같은 홍보 글과 "이거 어디서 사?", "추천 좀" 같은
# 질문 글입니다.  가격(원·$·%)이나 할인 표기(쿠폰/무료/특가/1+1/적립 …)가
# 있으면 핫딜로 보고 살립니다.
_PROMO_STRONG = re.compile(
    r"(?:"
    r"모아\s*(?:둔|봄|놓)"
    r"|한\s*화면에\s*모아"
    r"|한\s*목록으로\s*모아"
    r"|보여\s*주는\s*사이트"
    r"|사이트\s*(?:있음|소개|오픈)"
    r"|실시간\s*랭킹"
    r"|랭킹\s*모음"
    r")"
)
_PROMO_WEAK = re.compile(
    r"(?:질문|추천\s*(?:좀|해\s*주|부탁)|어디서\s*사|어떤\s*게\s*좋|의견\s*(?:구|주)|투표)"
)
_DEAL_HINT = re.compile(
    r"(?:\d[\d,]*\s*원|[￦₩$]|\d+\s*%|할인|쿠폰|무료|특가|세일|최저가"
    r"|1\s*\+\s*1|증정|적립|포인트|배송|무배|덤|공구)"
)


def is_non_deal_post(title: str, price_num: int | None) -> bool:
    """가격·할인 정보가 전혀 없는 홍보/질문 잡글인지."""
    if not title or price_num:
        return False
    if _PROMO_STRONG.search(title):
        return True
    if _DEAL_HINT.search(title):
        return False
    return bool(_PROMO_WEAK.search(title))


_NOISE = re.compile(r"[^0-9A-Za-z가-힣]+")


@dataclass(frozen=True)
class Gallery:
    gid: str
    name: str
    pages: int = 1


# 순서가 곧 우선순위입니다.  같은 딜이 여러 갤러리에 있으면 앞쪽(본진) 것을 남깁니다.
GALLERIES = (
    Gallery("hotdeal1", "핫딜", pages=2),
    Gallery("discountproduct", "할인상품"),
    Gallery("discountcoupon", "할인쿠폰"),
    Gallery("hifihotdeal", "음향핫딜"),
)


def gallery_of(url: str) -> str:
    qs = parse_qs(urlparse(url).query)
    return (qs.get("id") or [""])[0]


def view_url(gid: str, no: str) -> str:
    return VIEW.format(gid=gid, no=no)


# --------------------------------------------------------------------------- #
# 본문(상세) 페이지에서 글쓴이가 올린 첫 이미지
# --------------------------------------------------------------------------- #
def image_from_view(html: str) -> str | None:
    """본문 이미지 주소.  링크 미리보기(og-img)와 갤러리 배너는 건너뜁니다."""
    s = soup_of(html)
    box = s.select_one(".writing_view_box")
    if not box:
        return None
    for img in box.find_all("img"):
        if "og-img" in (img.get("class") or []):
            continue
        src = img.get("src") or img.get("data-src")
        if not src or "dcimg" not in src:
            continue
        return img_url(BASE, src)
    return None


# --------------------------------------------------------------------------- #
# 중복 접기 — 같은 딜이 갤러리마다 제목만 바꿔 올라오는 것을 하나로
# --------------------------------------------------------------------------- #
_STOP_TOKENS = {
    "무료", "무배", "배송", "배송비", "할인", "특가", "세일", "쿠폰", "최저가",
    "초특가", "핫딜", "정보", "공유", "판매", "구매", "원", "개", "종", "외",
    "다양", "구성", "기본", "무료배송",
}


def _tokens(title: str) -> set[str]:
    """비교용 낱말 묶음.  가격·괄호 표기는 빼고 굵직한 낱말만 남깁니다.

    `[KFC]` 같은 브랜드/말머리 괄호는 내용을 살립니다.  갤러리마다 제목 앞에
    붙이는 "할인 상품", "다양한 색상" 따위만 달라지기 때문입니다.
    """
    text = re.sub(r"[\[\]()]", " ", title or "")
    text = re.sub(r"\d[\d,]*\s*원", " ", text)
    out: set[str] = set()
    for raw in _NOISE.sub(" ", text).split():
        token = raw.lower()
        if len(token) < 2 or token in _STOP_TOKENS:
            continue
        out.add(token)
    return out


def _price_of(deal: Deal) -> int | None:
    """제목에서 뽑은 가격.  접수 단계에서는 아직 정규화 전이라 여기서 뽑습니다."""
    if deal.price_num:
        return deal.price_num
    _, num, _ = parse_price(deal.title)
    return num


def _similar(a: Deal, b: Deal) -> bool:
    """같은 딜로 봐도 되는지.  낱말이 크게 겹치고 가격이 어긋나지 않아야 합니다."""
    pa, pb = _price_of(a), _price_of(b)
    if pa and pb and pa != pb:
        return False
    ta, tb = _tokens(a.title), _tokens(b.title)
    if len(ta) < 3 or len(tb) < 3:
        return False
    shared = len(ta & tb)
    if shared < 3:
        return False
    # 같은 딜을 갤러리마다 "다양한 색상 ", "가벼운 착용감 " 같은 말만 붙여
    # 다시 올리기 때문에 낱말이 조금 달라도 같은 딜로 봅니다.  가격이 다르면
    # 위에서 이미 갈라지므로, 이 정도면 다른 상품을 붙잡지 않습니다.
    return shared / len(ta | tb) >= 0.55


def _collapse_duplicates(deals: list[Deal]) -> tuple[list[Deal], int]:
    """앞쪽(본진) 글을 남기고, 다른 갤러리의 같은 딜을 접습니다."""
    kept: list[Deal] = []
    dropped = 0
    for deal in deals:
        dup = next((k for k in kept if _similar(k, deal)), None)
        if dup is None:
            kept.append(deal)
            continue
        dropped += 1
        # 남는 쪽이 비어 있는 값(썸네일 등)은 접히는 쪽에서 가져옵니다.
        for name in ("thumbnail", "raw_category", "comments"):
            if not getattr(dup, name, None) and getattr(deal, name, None):
                setattr(dup, name, getattr(deal, name))
        if deal.is_popular:
            dup.is_popular = True
    return kept, dropped


class DcinsideSource(BaseSource):
    key = "dcinside"
    label = "디시인사이드"
    list_urls = tuple(
        LIST.format(gid=g.gid, page=page)
        for g in GALLERIES
        for page in range(1, g.pages + 1)
    )
    popular_urls = tuple(POPULAR.format(gid=g.gid) for g in GALLERIES)
    # 디시인사이드는 해외 IP 에서도 목록이 열리지만, 막힐 때를 대비해 리더
    # 프록시 폴백을 남겨 둡니다.
    use_jina = True
    referer = BASE + "/"
    native_patterns = (r"[?&]no=(\d+)",)

    def __init__(self) -> None:
        self._image_ids: set[str] = set()
        self._junk = 0

    # ------------------------------------------------------------------ #
    def parse(self, html: str, url: str) -> list[Deal]:
        gid = gallery_of(url)
        if not gid:
            return []
        s = soup_of(html)
        deals: list[Deal] = []
        for row in s.select("tr.ub-content.us-post"):
            num_td = row.select_one("td.gall_num")
            no = clean(num_td.get_text()) if num_td else ""
            # 공지·설문·AD 줄은 글번호 자리에 "-" 가 옵니다.
            if not no.isdigit():
                continue
            d_type = (row.get("data-type") or "").lower()
            if "notice" in d_type or "ad" in d_type:
                continue
            subject_td = row.select_one("td.gall_subject")
            subject = clean(subject_td.get_text()) if subject_td else ""
            if subject in SKIP_SUBJECTS:
                continue

            tit_td = row.select_one("td.gall_tit")
            if not tit_td:
                continue
            a = next(
                (x for x in tit_td.find_all("a", href=True)
                 if "reply_numbox" not in (x.get("class") or [])),
                None,
            )
            if a is None:
                continue
            title = clean(a.get_text(" "))
            title = re.sub(r"\s+", " ", title).strip()
            if not title:
                continue
            # 가격도 할인 표기도 없는 홍보·질문 잡글은 딜이 아니므로 버립니다.
            _, price_num, _ = parse_price(title)
            if is_non_deal_post(title, price_num):
                self._junk += 1
                continue

            comments = None
            reply = tit_td.select_one("span.reply_num")
            if reply is not None:
                m = re.search(r"\d+", reply.get_text())
                if m:
                    comments = int(m.group(0))

            date_td = row.select_one("td.gall_date")
            posted = None
            if date_td is not None:
                posted = parse_when(date_td.get("title") or clean(date_td.get_text()))

            native_id = f"{gid}-{no}"
            if "pic" in d_type:
                self._image_ids.add(native_id)

            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=native_id,
                    title=title,
                    url=view_url(gid, no),
                    posted_at=posted or now_kst().replace(tzinfo=None),
                    raw_category=subject or None,   # 말머리(일반/정보 등)
                    mall="",
                    category="",
                    comments=comments,
                )
            )
        return deals

    # ------------------------------------------------------------------ #
    def crawl(self, fetcher, limit: int = 60):
        # 중복을 접으면 개수가 줄어드니 넉넉히 받아 둡니다.
        result = super().crawl(fetcher, limit=max(limit * 2, 80))

        deals, dropped = _collapse_duplicates(result.deals)
        if self._junk:
            print(f"    · {self.label}: 홍보·질문 잡글 {self._junk}개 걸음", flush=True)
        if dropped:
            print(f"    · {self.label}: 다른 갤러리에 겹친 딜 {dropped}개 접음", flush=True)
        if len(deals) > limit:
            popular = [d for d in deals if d.is_popular][:limit]
            normal = [d for d in deals if not d.is_popular][: max(0, limit - len(popular))]
            deals = normal + popular
        deals.sort(key=lambda d: (d.posted_at is not None, d.posted_at or now_kst()),
                   reverse=True)

        self._fill_thumbnails(fetcher, deals)

        result.deals = deals
        result.count = len(deals)
        if result.count:
            result.status = "ok"
        return result

    # ------------------------------------------------------------------ #
    def _fill_thumbnails(self, fetcher, deals: list[Deal]) -> None:
        """사진 글 몇 개만 본문을 열어 대표 이미지를 채웁니다."""
        targets = [d for d in deals[:40]
                   if d.native_id in self._image_ids and not d.thumbnail]
        for i, deal in enumerate(targets[:MAX_THUMBNAILS]):
            gid, _, no = deal.native_id.rpartition("-")
            res = fetcher.get(view_url(gid, no), headers=self.headers,
                              referer=deal.url)
            if res.ok:
                deal.thumbnail = image_from_view(res.text)
            if i + 1 < min(len(targets), MAX_THUMBNAILS):
                time.sleep(VIEW_DELAY)
