"""HTTP layer for the crawler.

Most Korean deal communities answer a plain HTTP request.  Some of them refuse
requests that come from outside Korea or from a data-centre IP, and a few sit
behind a JavaScript bot check.  For those, the fetcher can fall back to the
public Jina Reader proxy (https://r.jina.ai), which fetches the page from its own
network and returns the HTML.  A per-request proxy (PROXY_URL) can be supplied
when a Korean IP is available.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Optional

from curl_cffi import requests as cffi_requests

DEFAULT_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

BASE_HEADERS = {
    "User-Agent": DEFAULT_UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
    "Cache-Control": "no-cache",
    "Upgrade-Insecure-Requests": "1",
}

BLOCK_MARKERS = (
    "just a moment",
    "cf-browser-verification",
    "attention required",
    "access denied",
    "보안 확인이 필요합니다",
    "자동화된 요청",
    "에펨코리아 보안 시스템",
)


@dataclass
class FetchResult:
    url: str
    text: str = ""
    status: int = 0
    method: str = "none"      # direct | jina | none
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return bool(self.text) and self.error is None


def _looks_blocked(status: int, text: str) -> bool:
    if status in (403, 429, 430, 451, 503):
        return True
    if status == 200 and len(text) < 800:
        return True
    low = text[:8000].lower()
    return any(marker in low for marker in BLOCK_MARKERS)


class Fetcher:
    def __init__(
        self,
        timeout: int = 25,
        use_jina: bool = True,
        proxy: Optional[str] = None,
        jina_api_key: Optional[str] = None,
        delay: float = 0.0,
    ) -> None:
        self.timeout = timeout
        self.use_jina = use_jina and os.getenv("DISABLE_JINA", "").lower() not in ("1", "true", "yes")
        self.proxy = proxy or os.getenv("PROXY_URL") or None
        self.jina_api_key = jina_api_key or os.getenv("JINA_API_KEY") or None
        self.delay = delay
        self._session = cffi_requests.Session(impersonate="chrome")
        self._jina_last = 0.0

    # ------------------------------------------------------------------ #
    def get(
        self,
        url: str,
        headers: Optional[dict] = None,
        referer: Optional[str] = None,
        allow_jina: bool = True,
        force_jina: bool = False,
    ) -> FetchResult:
        hdrs = dict(BASE_HEADERS)
        if referer:
            hdrs["Referer"] = referer
        if headers:
            hdrs.update(headers)

        if not force_jina:
            res = self._direct(url, hdrs)
            if res.ok and not _looks_blocked(res.status, res.text):
                if self.delay:
                    time.sleep(self.delay)
                return res
            direct_error = res.error or f"HTTP {res.status}"
        else:
            direct_error = "jina only"

        if self.use_jina and allow_jina:
            jres = self._jina(url)
            if jres.ok:
                if self.delay:
                    time.sleep(self.delay)
                return jres
            return FetchResult(url=url, status=jres.status,
                               error=f"{direct_error} / jina: {jres.error}")
        return FetchResult(url=url, status=0, error=direct_error)

    # ------------------------------------------------------------------ #
    def _direct(self, url: str, headers: dict) -> FetchResult:
        kwargs = {"headers": headers, "timeout": self.timeout, "allow_redirects": True}
        if self.proxy:
            kwargs["proxy"] = self.proxy
        last_err = None
        for attempt in range(2):
            try:
                r = self._session.get(url, **kwargs)
                text = r.content.decode(r.encoding or "utf-8", errors="replace") \
                    if r.encoding else r.content.decode("utf-8", errors="replace")
                return FetchResult(url=str(r.url), text=text, status=r.status_code, method="direct")
            except Exception as exc:  # noqa: BLE001 - network errors of many shapes
                last_err = f"{type(exc).__name__}: {str(exc)[:120]}"
                if attempt == 0:
                    time.sleep(1.2)
        return FetchResult(url=url, status=0, error=last_err or "request failed")

    # ------------------------------------------------------------------ #
    def _jina(self, url: str) -> FetchResult:
        # free tier allows ~20 requests/minute per IP
        gap = 3.2 - (time.time() - self._jina_last)
        if gap > 0:
            time.sleep(gap)
        self._jina_last = time.time()
        headers = {
            "x-respond-with": "html",
            "x-timeout": "30",
            "Accept": "text/html,*/*",
            "User-Agent": DEFAULT_UA,
        }
        if self.jina_api_key:
            headers["Authorization"] = f"Bearer {self.jina_api_key}"
        try:
            r = cffi_requests.get(
                f"https://r.jina.ai/{url}",
                headers=headers,
                timeout=self.timeout + 40,
                impersonate="chrome",
            )
            text = r.text
            if r.status_code != 200:
                return FetchResult(url=url, status=r.status_code,
                                   error=f"HTTP {r.status_code} {text[:120]}")
            if '"code":422' in text or "Target URL returned error" in text[:600]:
                return FetchResult(url=url, status=200, error="jina could not render page")
            # 리더 프록시가 사이트의 봇 차단 페이지를 그대로 받아 오는 경우가 있습니다.
            # 이걸 성공으로 넘기면 게시글이 0개인 것처럼 보여 원인을 놓칩니다.
            if any(marker in text[:8000].lower() for marker in BLOCK_MARKERS):
                return FetchResult(url=url, status=200, error="jina hit a bot check")
            head = text[:2000].lower()
            if "<html" not in head and "<!doctype" not in head and "<?xml" not in head \
                    and "<rss" not in head:
                return FetchResult(url=url, status=200, error="jina returned no html")
            return FetchResult(url=url, text=text, status=200, method="jina")
        except Exception as exc:  # noqa: BLE001
            return FetchResult(url=url, status=0, error=f"{type(exc).__name__}: {str(exc)[:120]}")
