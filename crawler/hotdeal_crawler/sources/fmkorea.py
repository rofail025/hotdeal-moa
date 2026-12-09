"""에펨코리아 (fmkorea.com) 핫딜 게시판.

The site answers non-Korean / data-centre requests with its own security page
(HTTP 430 + CAPTCHA), so the crawl reports it as blocked from most servers.
The parser is a tolerant link scan so it starts returning posts as soon as the
crawl runs from an allowed IP.
"""
from __future__ import annotations

from ..base import AnchorScanSource, SourceBlocked


class FmkoreaSource(AnchorScanSource):
    key = "fmkorea"
    label = "에펨코리아"
    list_urls = ("https://www.fmkorea.com/hotdeal",)
    use_jina = True
    url_patterns = (
        r"/hotdeal/(\d{5,})",
        r"document_srl=(\d{5,})",
        r"/(\d{7,})(?:[/?#]|$)",
    )

    def parse(self, html, url):
        lowered = html[:6000].lower()
        if "보안 시스템" in lowered or "captcha" in lowered or "사람인지" in html[:6000]:
            raise SourceBlocked("에펨코리아 보안 시스템(HTTP 430, IP 기반 CAPTCHA) — 해외/데이터센터 IP 차단")
        return super().parse(html, url)
