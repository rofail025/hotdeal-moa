"""어미새 (eomisae.co.kr) 쇼핑정보(인기정보) 게시판.

The board list is rendered by JavaScript, but the board publishes a full RSS
feed (`/fs/rss`) with title, link, categories, author and date, which is a much
steadier source.  The site refuses non-Korean data-centre IPs, so the fetch goes
through the reader proxy by default.
"""
from __future__ import annotations

from bs4 import BeautifulSoup

from ..base import BaseSource, clean, native_from
from ..models import Deal, now_kst
from ..normalize import parse_when


class EomisaeSource(BaseSource):
    key = "eomisae"
    label = "어미새"
    list_urls = ("https://eomisae.co.kr/fs/rss",)
    use_jina = True
    referer = "https://eomisae.co.kr/"
    native_patterns = (r"/fs/(\d+)",)

    SKIP_CATEGORIES = {"인기정보", "쇼핑정보", "공지"}

    def parse(self, html: str, url: str) -> list[Deal]:
        soup = BeautifulSoup(html, "xml") if "<rss" in html[:400] else BeautifulSoup(html, "lxml")
        deals: list[Deal] = []
        for item in soup.find_all("item"):
            title_el = item.find("title")
            link_el = item.find("link")
            title = clean(title_el.get_text() if title_el else "")
            link = (link_el.get_text().strip() if link_el else "")
            if not title or not link:
                continue
            categories = [clean(c.get_text()) for c in item.find_all("category")]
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
