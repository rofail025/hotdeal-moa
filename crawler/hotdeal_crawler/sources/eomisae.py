"""어미새 (eomisae.co.kr) 쇼핑정보 계열 게시판.

The board list is rendered by JavaScript and the site refuses non-Korean
data-centre IPs (it answers a "해외 IP 인증" page), so every page is fetched
through the reader proxy.

Sources, in the order the crawler reads them:

* ``/rt/rss`` — 기타정보.  This is where most of the day-to-day deal posts go
  and it is normally the freshest one.
* ``/fs/rss`` — 쇼핑정보(인기정보).  Only posts that were promoted to the
  popular list appear here, so in a quiet evening this feed can sit for hours
  on the same newest post.
* ``/rss`` — the site-wide newest 20 posts.  ``/os`` (패션정보) and ``/al``
  (전체글) have their feed locked ("피드 기능이 잠겨 있습니다"), so this
  aggregate feed is the only way those boards' posts reach the crawler.
  It also carries 구매인증(/fi2) and 커뮤니티 posts, which are dropped below.
* ``/os`` — 패션정보 게시판 목록.  RSS 가 잠겨 있어 사이트 전체 피드(`/rss`)에
  올라온 20개에만 기대고 있었으므로, 게시판 목록을 직접 읽어 최신 20개를
  보충합니다.  목록 카드에 썸네일(`img.tmb`)까지 있어 사진도 함께 들어옵니다.
* ``/rt`` and ``/fs`` board pages — the RSS carries no image, but the board
  list renders one thumbnail per card (``div.rt_area img.tmb``).  They are
  read last: a post that is already here from the feed only takes the picture
  (`base._fill_missing`), so the precise RSS publish time is kept.

A post whose picture is missing from both places still gets the thumbnail URL
the board itself would use — ``/files/thumbnails/<글번호 끝 3자리>/…/300x300.crop.jpg``
— so 카드에 사진이 뜹니다.  사진이 없는 글은 그 주소가 404 이고 화면은 기본
그라데이션으로 대신 보여 줍니다.
"""
from __future__ import annotations

import json
import re
from datetime import timedelta
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from ..base import BaseSource, clean, img_url, native_from, soup_of
from ..models import Deal, now_kst
from ..normalize import parse_when

THUMB = "https://img.eomisae.co.kr/files/thumbnails/{path}/300x300.crop.jpg"


def thumb_for(srl: str) -> str | None:
    """글번호 -> 썸네일 주소.  번호를 뒤에서 3자리씩 끊어 뒤집은 경로입니다.

    예: 215278521 -> files/thumbnails/521/278/215/300x300.crop.jpg
    """
    if not srl or not srl.isdigit():
        return None
    chunks = [srl[max(0, i - 3):i] for i in range(len(srl), 0, -3)]
    return THUMB.format(path="/".join(chunks))


def _jsonld_titles(html: str) -> dict[str, str]:
    """목록 페이지의 JSON-LD 에 들어 있는 글 전체 제목.

    게시판 카드는 제목을 글자 수로 잘라 "..." 를 붙여 내려 줍니다(`div.rt_area`
    의 카드, recent).  같은 페이지의 JSON-LD(`CollectionPage` → `ItemList`)에는
    잘리지 않은 `headline` 과 글 주소가 같이 있어, 카드 제목을 이걸로 덮어씁니다.
    """
    out: dict[str, str] = {}
    s = soup_of(html)
    for tag in s.find_all("script", type="application/ld+json"):
        raw = tag.string or tag.get_text() or ""
        try:
            data = json.loads(raw)
        except (ValueError, TypeError):
            continue
        nodes = data if isinstance(data, list) else [data]
        for node in nodes:
            if not isinstance(node, dict):
                continue
            items = ((node.get("mainEntity") or {}).get("itemListElement")) or []
            for item in items:
                obj = (item or {}).get("item") or {}
                url = obj.get("url")
                headline = clean(obj.get("headline"))
                if url and headline:
                    out[url] = headline
    return out


class EomisaeSource(BaseSource):
    key = "eomisae"
    label = "어미새"
    list_urls = (
        "https://eomisae.co.kr/rt/rss",   # 기타정보 — 하루 대부분의 딜 글이 올라오는 곳
        "https://eomisae.co.kr/fs/rss",   # 쇼핑정보(인기정보)
        "https://eomisae.co.kr/rss",      # 사이트 전체 최신글 (패션정보 보완)
        "https://eomisae.co.kr/os",       # 패션정보 게시판 — RSS 가 잠겨 있어 목록으로
        "https://eomisae.co.kr/rt",       # 게시판 목록 — 썸네일 보충
        "https://eomisae.co.kr/fs",       # 게시판 목록 — 썸네일 보충
    )
    use_jina = True
    referer = "https://eomisae.co.kr/"
    native_patterns = (r"/(?:fs|rt|os|dr|ec)/(\d+)",)

    # 게시판 mid → 딜로 볼 게시판만 통과시킨다.
    DEAL_BOARDS = {"fs", "rt", "os", "dr", "ec"}
    # 인기정보/쇼핑정보/공지는 분류가 아니라 게시판 이름이라 카테고리 값으로는 쓰지 않는다.
    SKIP_CATEGORIES = {"인기정보", "쇼핑정보", "공지"}
    # 구매인증 후기(/fi2)는 딜이 아니므로 버린다.
    SKIP_ITEM_CATEGORIES = {"기타 결제인증", "결제인증"}
    SKIP_TITLE_PREFIX = ("[리뷰]",)
    # 아직 전체 공개로 전환되지 않은 글(제목이 가려져 "40분 뒤 전체 공개로
    # 전환 (미달 조건 : 레벨)" 처럼 나옴)과 목록에 끼어드는 광고 줄은 딜이
    # 아니므로 버립니다.
    SKIP_TITLE_PATTERNS = (
        re.compile(r"미달\s*조건"),
        re.compile(r"^list[_-]?ad", re.IGNORECASE),   # list_ad_link (광고 줄)
        re.compile(r"^ad[_-]?link", re.IGNORECASE),
    )

    def _skip_title(self, title: str) -> bool:
        if not title or title.startswith(self.SKIP_TITLE_PREFIX):
            return True
        return any(p.search(title) for p in self.SKIP_TITLE_PATTERNS)

    def _is_ad_card(self, card) -> bool:
        """목록 카드가 광고 줄인지.

        광고 글은 제목이 `list_ad_link` 로 오고, 카드/링크에 같은 이름의
        클래스가 붙거나 말머리 자리에 `광고` 라벨이 달립니다.  어느 하나만
        걸려도 딜이 아니므로 버립니다.
        """
        if card.select_one(".list_ad_link, a.list_ad_link"):
            return True
        classes = " ".join(card.get("class") or [])
        if "list_ad" in classes:
            return True
        label = card.select_one("p span")
        if label is not None and clean(label.get_text()) == "광고":
            return True
        return False

    def _deal_board(self, link: str) -> bool:
        parts = [p for p in urlparse(link).path.split("/") if p]
        return len(parts) >= 2 and parts[0] in self.DEAL_BOARDS

    # ------------------------------------------------------------------ #
    def crawl(self, fetcher, limit: int = 60):
        result = super().crawl(fetcher, limit=limit)
        # 목록 페이지까지 봤는데도 사진이 없는 글은, 게시판이 쓰는 썸네일 주소를
        # 글번호로 만들어 둡니다.  사진이 없는 글은 그 주소가 404 라서 화면에서는
        # 카드가 기본 그라데이션으로 대신 보입니다.
        filled = 0
        for deal in result.deals:
            if not deal.thumbnail:
                deal.thumbnail = thumb_for(deal.native_id)
                filled += 1
        if filled:
            print(f"    · {self.label}: 썸네일 주소 {filled}개 보충", flush=True)
        return result

    # ------------------------------------------------------------------ #
    def parse(self, html: str, url: str) -> list[Deal]:
        if "<rss" in html[:400] or "<feed" in html[:400]:
            return self.parse_rss(html, url)
        return self.parse_list(html, url)

    # ------------------------------------------------------------------ #
    def parse_rss(self, html: str, url: str) -> list[Deal]:
        try:
            soup = BeautifulSoup(html, "xml")
        except Exception:  # noqa: BLE001
            soup = BeautifulSoup(html, "lxml")
        deals: list[Deal] = []
        for item in soup.find_all("item"):
            title_el = item.find("title")
            link_el = item.find("link")
            title = clean(title_el.get_text() if title_el else "")
            link = (link_el.get_text().strip() if link_el else "")
            if not title or not link or not self._deal_board(link):
                continue
            if self._skip_title(title):
                continue
            categories = [clean(c.get_text()) for c in item.find_all("category")]
            if any(c in self.SKIP_ITEM_CATEGORIES for c in categories):
                continue
            raw_cate = next((c for c in categories if c not in self.SKIP_CATEGORIES), None)
            pub = item.find("pubDate")
            posted = parse_when(pub.get_text() if pub else None)
            srl = native_from(link, self.native_patterns)
            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=srl,
                    title=title,
                    url=link,
                    thumbnail=None,
                    posted_at=posted or now_kst().replace(tzinfo=None),
                    raw_category=raw_cate,
                    mall="",
                    category="",
                    # /fs 는 게시판이 직접 고른 인기정보 피드라 인기글로 표시합니다.
                    is_popular="/fs" in url,
                )
            )
        return deals

    # ------------------------------------------------------------------ #
    def parse_list(self, html: str, url: str) -> list[Deal]:
        s = soup_of(html)
        base = "https://eomisae.co.kr"
        full_titles = _jsonld_titles(html)
        # 날짜만 주는 게시판은 오늘 올라온 글을 '발견한 시각'으로 적어 둡니다.
        is_os = urlparse(url).path.rstrip("/") == "/os"
        now = now_kst().replace(tzinfo=None, microsecond=0)
        deals: list[Deal] = []
        for card in s.select("div.rt_area"):
            a = card.select_one("h3 a[href]") or card.select_one("a.pjax[href]")
            if not a:
                continue
            if self._is_ad_card(card):
                continue
            href = a.get("href") or ""
            if not self._deal_board(href):
                continue
            title = clean(a.get_text(" "))
            link = href if href.startswith("http") else base + href
            path = urlparse(link).path
            # 카드 제목은 "..." 로 잘려 있으므로 JSON-LD 의 전체 제목이 있으면 그것을 씁니다.
            title = full_titles.get(path) or title
            if not title or self._skip_title(title):
                continue
            srl = native_from(link, self.native_patterns)
            thumb = card.select_one("img.tmb")
            # 목록에는 날짜(26.12.10)만 있고 시각이 없습니다.  RSS 가 같은 글의
            # 정확한 작성시각을 주므로, 여기서는 날짜만 채워 두고 중복 병합에서
            # RSS 쪽이 먼저 잡히도록 list_urls 순서를 RSS → 목록으로 둡니다.
            date_el = card.select_one("div.card_content p span:last-of-type")
            posted = parse_when(clean(date_el.get_text())) if date_el else None
            # 패션정보(/os) 목록은 날짜만 줘서 오늘 올라온 글이 00:00 으로 잡히고,
            # 그 때문에 다른 사이트의 오늘 글들 밑으로 밀렸습니다.  오늘 글은
            # 처음 발견한 지금 시각으로 적되, 목록이 최신순이라 카드가 뒤로
            # 갈수록 1초씩 앞당겨 같은 날 글끼리의 순서를 지킵니다.
            if is_os and posted is not None and posted.date() == now.date():
                posted = now - timedelta(seconds=len(deals))
            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=srl,
                    title=title,
                    url=link,
                    thumbnail=img_url(url, thumb.get("src") if thumb else None) or thumb_for(srl),
                    posted_at=posted,
                    mall="",
                    category="",
                    is_popular="/fs" in url,
                )
            )
        return deals
