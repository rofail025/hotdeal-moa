"""아카라이브 (arca.live) 핫딜 채널."""
from __future__ import annotations

import re

from ..base import BaseSource, abs_url, clean, img_url, native_from, soup_of
from ..models import Deal
from ..normalize import parse_when


class ArcaSource(BaseSource):
    key = "arca"
    label = "아카라이브"
    list_urls = ("https://arca.live/b/hotdeal",)
    # 채널이 직접 운영하는 "베스트" 정렬 (mode=best).
    popular_urls = ("https://arca.live/b/hotdeal?mode=best",)
    use_jina = True         # GitHub Actions 러너 IP 에서는 403 → 리더 프록시 폴백
    native_patterns = (r"/b/hotdeal/(\d+)",)

    def parse(self, html: str, url: str) -> list[Deal]:
        s = soup_of(html)
        deals: list[Deal] = []
        for row in s.select(".article-list .vrow"):
            classes = " ".join(row.get("class") or [])
            if "notice" in classes or "head" in classes:
                continue
            a = (row.select_one("a.title.hybrid-title") or row.select_one("a.title")
                 or row.select_one('a[href*="/b/hotdeal/"]'))
            if not a:
                continue
            title = clean(a.get_text(" "))
            href = abs_url(url, a.get("href"))
            if not title or "/b/" not in href:
                continue
            store = row.select_one(".deal-store")
            badge = row.select_one(".badges a.badge") or row.select_one(".badges .badge")
            price = row.select_one(".deal-price")
            time_el = row.select_one("time[datetime]") or row.select_one("time")
            posted = parse_when(time_el.get("datetime")) if time_el and time_el.get("datetime") else (
                parse_when(clean(time_el.get_text())) if time_el else None)
            thumb = row.select_one(".vrow-preview img")
            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=native_from(href, self.native_patterns),
                    title=title,
                    url=href,
                    thumbnail=img_url(url, thumb.get("src") if thumb else None),
                    posted_at=posted,
                    price_text=clean(price.get_text()) if price else None,
                    raw_category=clean(badge.get_text()) if badge else None,
                    mall=clean(store.get_text()) if store else "",
                    category="",
                )
            )
        return deals
