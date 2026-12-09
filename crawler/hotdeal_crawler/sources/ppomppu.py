"""뽐뿌 (ppomppu.co.kr).

The list page (zboard.php) is closed to data-centre IPs, but the site publishes
an RSS feed that carries the 15 newest posts of the 뽐뿌게시판 with title, link,
body excerpt and publish time, which is all this crawler needs.
"""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

from ..base import BaseSource, clean
from ..models import Deal, now_kst
from ..normalize import parse_when


class PpomppuSource(BaseSource):
    key = "ppomppu"
    label = "뽐뿌"
    list_urls = ("https://www.ppomppu.co.kr/rss.php?id=ppomppu",)
    use_jina = False
    referer = "https://www.google.com/"
    headers = {"Accept": "application/rss+xml,application/xml;q=0.9,*/*;q=0.8"}

    def parse(self, html: str, url: str) -> list[Deal]:
        soup = BeautifulSoup(html, "xml") if "<rss" in html[:400] else BeautifulSoup(html, "lxml")
        deals: list[Deal] = []
        for item in soup.find_all("item"):
            title = clean(item.title.get_text() if item.title else "")
            link = (item.link.get_text().strip() if item.link else "")
            if not title or not link:
                continue
            m = re.search(r"[?&]no=(\d+)", link)
            native = m.group(1) if m else link
            desc = clean(item.description.get_text() if item.description else "")
            pub = item.pubDate.get_text() if item.pubDate else ""
            posted = parse_when(pub)
            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=native,
                    title=title,
                    url=link.replace("http://", "https://", 1),
                    thumbnail=None,
                    posted_at=posted or now_kst().replace(tzinfo=None),
                    mall="",
                    category="",
                    price_text=None,
                )
            )
        return deals
