"""어미새 (eomisae.co.kr) 쇼핑정보 계열 게시판.

The board list is rendered by JavaScript and the site refuses non-Korean
data-centre IPs (it answers a "해외 IP 인증" page), so the RSS feeds are the only
steadier source and the fetch goes through the reader proxy.

Board feeds that matter for deals:

* ``/fs/rss`` — 쇼핑정보(인기정보).  Only posts that were promoted to the
  popular list appear here, so in a quiet evening this feed can sit for hours
  on the same newest post.
* ``/rt/rss`` — 기타정보.  This is where most of the day-to-day deal posts go
  and it is normally the freshest one.
* ``/rss`` — the site-wide newest 20 posts.  ``/os`` (패션정보) and ``/al``
  (전체글) have their feed locked ("피드 기능이 잠겨 있습니다"), so this
  aggregate feed is the only way those boards' posts reach the crawler.
  It also carries 구매인증(/fi2) and 커뮤니티 posts, which are dropped below.
"""
from __future__ import annotations

from urllib.parse import urlparse

from bs4 import BeautifulSoup

from ..base import BaseSource, clean, native_from
from ..models import Deal, now_kst
from ..normalize import parse_when


class EomisaeSource(BaseSource):
    key = "eomisae"
    label = "어미새"
    list_urls = (
        "https://eomisae.co.kr/rt/rss",   # 기타정보 — 하루 대부분의 딜 글이 올라오는 곳
        "https://eomisae.co.kr/fs/rss",   # 쇼핑정보(인기정보)
        "https://eomisae.co.kr/rss",      # 사이트 전체 최신글 (패션정보 보완)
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

    def _deal_board(self, link: str) -> bool:
        parts = [p for p in urlparse(link).path.split("/") if p]
        return len(parts) >= 2 and parts[0] in self.DEAL_BOARDS

    def parse(self, html: str, url: str) -> list[Deal]:
        soup = BeautifulSoup(html, "xml") if "<rss" in html[:400] else BeautifulSoup(html, "lxml")
        deals: list[Deal] = []
        for item in soup.find_all("item"):
            title_el = item.find("title")
            link_el = item.find("link")
            title = clean(title_el.get_text() if title_el else "")
            link = (link_el.get_text().strip() if link_el else "")
            if not title or not link or not self._deal_board(link):
                continue
            if title.startswith(self.SKIP_TITLE_PREFIX):
                continue
            categories = [clean(c.get_text()) for c in item.find_all("category")]
            if any(c in self.SKIP_ITEM_CATEGORIES for c in categories):
                continue
            raw_cate = next((c for c in categories if c not in self.SKIP_CATEGORIES), None)
            pub = item.find("pubDate")
            posted = parse_when(pub.get_text() if pub else None)
            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=native_from(link, self.native_patterns),
                    title=title,
                    url=link,
                    posted_at=posted or now_kst().replace(tzinfo=None),
                    raw_category=raw_cate,
                    mall="",
                    category="",
                )
            )
        return deals
