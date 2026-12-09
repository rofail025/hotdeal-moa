"""퀘이사존 (quasarzone.com) 핫딜 게시판.

The board sits behind a Cloudflare JavaScript challenge.  A normal HTTP request
(and the reader proxy) gets "접속 전에 보안 확인이 필요합니다", so this module only
works when the crawl runs through a browser or a domestic IP.  The parser below
matches the current v2 list markup and is kept ready for that case.
"""
from __future__ import annotations

import re

from ..base import BaseSource, SourceBlocked, abs_url, clean, img_url, native_from, soup_of
from ..models import Deal
from ..normalize import parse_when


class QuasarzoneSource(BaseSource):
    key = "quasarzone"
    label = "퀘이사존"
    list_urls = ("https://quasarzone.com/bbs/qb_saleinfo",)
    use_jina = True
    native_patterns = (r"/views/(\d+)",)

    def parse(self, html: str, url: str) -> list[Deal]:
        head = html[:6000]
        if "보안 확인" in head or "cf-challenge" in head or "Just a moment" in head:
            raise SourceBlocked("Cloudflare 봇 차단(JS 챌린지) — 일반 HTTP 요청으로는 접근 불가")
        s = soup_of(html)
        deals: list[Deal] = []
        rows = s.select("div.v2-list-row") or s.select("div.market-info-list")
        for row in rows:
            a = row.select_one("a.subject-link") or row.select_one(".tit a[href]")
            if not a:
                continue
            title = clean(a.get_text(" "))
            href = abs_url(url, a.get("href"))
            if not title:
                continue
            badge = row.select_one(".v2-badge")
            price = row.select_one(".v2-list-row__price") or row.select_one(".market-info-list-price")
            shop_img = row.select_one("img.v2-shop-logo")
            thumb_el = row.select_one(".v2-list-row__thumb")
            thumb = None
            if thumb_el is not None:
                style = thumb_el.get("style") or ""
                m = re.search(r"url\(['\"]?(.*?)['\"]?\)", style)
                if m:
                    thumb = img_url(url, m.group(1))
                if not thumb and thumb_el.find("img"):
                    thumb = img_url(url, thumb_el.find("img").get("src"))
            if not thumb and row.get("data-preview"):
                thumb = img_url(url, row.get("data-preview"))
            meta = clean(row.select_one(".v2-list-row__meta-group").get_text(" ")) \
                if row.select_one(".v2-list-row__meta-group") else clean(row.get_text(" "))[:200]
            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=native_from(href, self.native_patterns) if href
                    else (row.get("data-qc-id") or ""),
                    title=title,
                    url=href,
                    thumbnail=thumb,
                    posted_at=parse_when(meta),
                    price_text=clean(price.get_text()) if price else None,
                    raw_category=clean(badge.get_text()) if badge else None,
                    mall=clean(shop_img.get("alt")) if shop_img else "",
                    category="",
                )
            )
        return deals
