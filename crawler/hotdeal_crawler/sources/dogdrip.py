"""개드립 (dogdrip.net) 핫딜 게시판."""
from __future__ import annotations

import re

from ..base import BaseSource, abs_url, clean, img_url, native_from, soup_of
from ..models import Deal
from ..normalize import parse_when


class DogdripSource(BaseSource):
    key = "dogdrip"
    label = "개드립"
    list_urls = ("https://www.dogdrip.net/hotdeal",)
    use_jina = True
    native_patterns = (r"/hotdeal/(\d+)",)

    def parse(self, html: str, url: str) -> list[Deal]:
        s = soup_of(html)
        deals: list[Deal] = []
        for li in s.select("ul.ed.list > li"):
            a = li.select_one("a.ed.title-link")
            if not a:
                continue
            title = clean(a.get_text(" "))
            href = abs_url(url, a.get("href"))
            if not title:
                continue
            meta = clean(li.get_text(" "))
            posted = parse_when(meta)
            thumb = li.select_one("img.ed.webzine-thumbnail")
            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=native_from(href, self.native_patterns),
                    title=title,
                    url=href,
                    thumbnail=img_url(url, (thumb.get("src") or thumb.get("data-list-thumbnail-original"))
                                      if thumb else None),
                    posted_at=posted,
                    mall="",
                    category="",
                )
            )
        return deals
