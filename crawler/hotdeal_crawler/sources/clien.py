"""클리앙 (clien.net) 알뜰구매 게시판."""
from __future__ import annotations

from ..base import BaseSource, abs_url, clean, img_url, native_from, soup_of
from ..models import Deal
from ..normalize import parse_when


class ClienSource(BaseSource):
    key = "clien"
    label = "클리앙"
    list_urls = ("https://www.clien.net/service/board/jirum",)
    use_jina = False
    native_patterns = (r"/jirum/(\d+)",)

    def parse(self, html: str, url: str) -> list[Deal]:
        s = soup_of(html)
        deals: list[Deal] = []
        for row in s.select("div.list_item.symph_row"):
            classes = " ".join(row.get("class") or [])
            if "notice" in classes:
                continue
            a = row.select_one("span.list_subject a[href*='/service/board/jirum/']")
            if not a:
                continue
            title = clean(a.get_text(" "))
            href = abs_url(url, a.get("href"))
            if not title:
                continue
            thumb = row.select_one(".list_thumbnail img")
            time_el = row.select_one(".list_time .timestamp") or row.select_one(".list_time")
            posted = parse_when(clean(time_el.get_text()) if time_el else None)
            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=native_from(href, self.native_patterns),
                    title=title,
                    url=href,
                    thumbnail=img_url(url, thumb.get("src") if thumb else None),
                    posted_at=posted,
                    mall="",
                    category="",
                )
            )
        return deals
