"""Shared source interface + small parsing helpers.

Adding a new community later means adding one file under `sources/` that
subclasses `BaseSource`, sets `key`/`label`/`list_urls`, implements `parse()`,
and is imported in `sources/__init__.py`.  Nothing else has to change.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import urljoin, urlparse, parse_qs

from bs4 import BeautifulSoup

from .fetch import Fetcher
from .models import Deal, now_kst


class SourceBlocked(Exception):
    """Raised by a source when the site itself refuses the crawl (bot check / IP block)."""


_FILL_FIELDS = ("thumbnail", "raw_category", "price_text", "price_num", "mall", "comments")


def _fill_missing(keep: Deal, other: Deal) -> None:
    """`keep` stays, but takes over what it lacks (썸네일·말머리 등) from a duplicate."""
    for name in _FILL_FIELDS:
        if not getattr(keep, name, None) and getattr(other, name, None):
            setattr(keep, name, getattr(other, name))


@dataclass
class SourceResult:
    name: str
    label: str
    status: str = "ok"          # ok | empty | error
    count: int = 0
    method: Optional[str] = None
    url: Optional[str] = None
    error: Optional[str] = None
    elapsed: float = 0.0
    deals: list[Deal] = field(default_factory=list)

    def to_status(self) -> dict:
        return {
            "name": self.name,
            "label": self.label,
            "status": self.status,
            "count": self.count,
            "method": self.method,
            "url": self.url,
            "error": self.error,
            "elapsed": round(self.elapsed, 2),
        }


def soup_of(html: str) -> BeautifulSoup:
    try:
        return BeautifulSoup(html, "lxml")
    except Exception:  # noqa: BLE001
        return BeautifulSoup(html, "html.parser")


def clean(text: Optional[str]) -> str:
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", str(text))
    text = text.replace("&nbsp;", " ").replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


def abs_url(base: str, href: Optional[str]) -> str:
    if not href:
        return ""
    href = href.strip()
    if href.startswith("//"):
        return "https:" + href
    if href.startswith("http"):
        return href
    return urljoin(base, href)


def img_url(base: str, src: Optional[str]) -> Optional[str]:
    if not src:
        return None
    src = src.strip()
    if not src or src.startswith("data:"):
        return None
    if src.startswith("//"):
        return "https:" + src
    if src.startswith("http"):
        return src
    if src.startswith("/"):
        return urljoin(base, src)
    return urljoin(base, src)


def native_from(url: str, patterns: tuple[str, ...] = ()) -> str:
    """Pick a stable post id out of a URL."""
    for pat in patterns:
        m = re.search(pat, url)
        if m:
            return m.group(1)
    qs = parse_qs(urlparse(url).query)
    for key in ("wr_id", "document_srl", "no", "id", "idx", "article_id"):
        if key in qs and qs[key]:
            return qs[key][0]
    m = re.search(r"/(\d{4,})(?:[/?#]|$)", url)
    if m:
        return m.group(1)
    return str(abs(hash(url)) % (10 ** 12))


class BaseSource:
    """Base class every community module implements."""

    key: str = ""
    label: str = ""
    list_urls: tuple[str, ...] = ()
    # 게시판이 직접 운영하는 인기글/베스트/화제 피드.  실제로 그런 탭이 있는
    # 사이트만 채웁니다(없는 사이트는 추천·댓글순으로 흉내 내지 않습니다).
    # 여기서 모인 글은 is_popular=True 로 표시되어 사이트의 `인기` 탭에 함께 나옵니다.
    popular_urls: tuple[str, ...] = ()
    use_jina: bool = True          # allow the reader-proxy fallback
    referer: Optional[str] = None
    headers: dict = {}
    native_patterns: tuple[str, ...] = ()

    # ------------------------------------------------------------------ #
    def fetch_pages(self, fetcher: Fetcher) -> tuple[list[str], Optional[str], Optional[str], list[str]]:
        pages: list[str] = []
        method: Optional[str] = None
        errors: list[str] = []
        for url in self.list_urls:
            res = fetcher.get(
                url,
                headers=self.headers,
                referer=self.referer,
                allow_jina=self.use_jina,
            )
            if not res.ok:
                errors.append(f"{url} → {res.error or ('HTTP %s' % res.status)}")
                continue
            method = res.method
            pages.append(res.text)
        return pages, method, (self.list_urls[0] if self.list_urls else None), errors

    def parse(self, html: str, url: str) -> list[Deal]:  # pragma: no cover - abstract
        raise NotImplementedError

    def parse_popular(self, html: str, url: str) -> list[Deal]:
        """인기 피드 파서.  기본값은 일반 목록과 같은 마크업이라는 뜻."""
        return self.parse(html, url)

    # ------------------------------------------------------------------ #
    def crawl(self, fetcher: Fetcher, limit: int = 60) -> SourceResult:
        started = time.time()
        result = SourceResult(name=self.key, label=self.label)
        pages, method, first_url, errors = self.fetch_pages(fetcher)
        result.method = method
        result.url = first_url

        deals: list[Deal] = []
        for html, url in zip(pages, self.list_urls):
            try:
                deals.extend(self.parse(html, url))
            except SourceBlocked as exc:
                result.status = "blocked"
                result.error = str(exc)
                result.elapsed = time.time() - started
                return result
            except Exception as exc:  # noqa: BLE001
                errors.append(f"parse {url} → {type(exc).__name__}: {exc}")

        # 자체 인기글/베스트 피드가 있는 게시판만 추가로 읽습니다.
        for url in self.popular_urls:
            res = fetcher.get(url, headers=self.headers, referer=self.referer,
                              allow_jina=self.use_jina)
            if not res.ok:
                errors.append(f"popular {url} → {res.error or ('HTTP %s' % res.status)}")
                continue
            try:
                pops = self.parse_popular(res.text, url)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"popular parse {url} → {type(exc).__name__}: {exc}")
                continue
            for deal in pops:
                deal.is_popular = True
            deals.extend(pops)

        # de-duplicate on url / id, keep the first (newest) copy but fill in what
        # that copy is missing from the later ones.  Boards list the same post
        # twice (a "인기" block and the normal list, a RSS feed and the board
        # page) and often only one of the two carries the thumbnail or 말머리.
        index: dict[str, Deal] = {}
        unique: list[Deal] = []
        for deal in deals:
            keys = [k for k in (deal.url, deal.id) if k]
            dup = next((index[k] for k in keys if k in index), None)
            if dup is not None:
                _fill_missing(dup, deal)
                if deal.is_popular:
                    dup.is_popular = True
                for k in keys:
                    index.setdefault(k, dup)
                continue
            for k in keys:
                index[k] = deal
            unique.append(deal)

        def newest(d: Deal):
            return (d.posted_at is not None, d.posted_at or now_kst())

        unique.sort(key=newest, reverse=True)
        if any(d.is_popular for d in unique):
            # 인기 피드는 일반 목록과 별개로 넉넉히 남깁니다.  그래야 인기글이
            # 일반 목록 상한(limit)에 밀려 사라지지 않습니다.
            popular = [d for d in unique if d.is_popular]
            normal = [d for d in unique if not d.is_popular]
            unique = sorted(normal[:limit] + popular[:limit], key=newest, reverse=True)
        else:
            unique = unique[:limit]

        result.deals = [d for d in unique if d.title]
        result.count = len(result.deals)
        result.elapsed = time.time() - started
        if errors:
            result.error = " | ".join(errors[:3])
        if result.count == 0:
            result.status = "error" if errors else "empty"
            if not result.error:
                result.error = "게시글을 찾지 못했습니다 (마크업 변경 의심)"
        else:
            result.status = "ok"
        return result

class AnchorScanSource(BaseSource):
    """Best-effort source for boards whose markup we cannot pin down yet.

    Finds every anchor that points at an article and turns it into a Deal.
    Subclasses set `url_patterns` (regexes whose first group is the post id).
    """

    url_pattern: str = r"/(\d{5,})(?:[/?#]|$)"

    @property
    def patterns(self) -> tuple[str, ...]:
        patterns = getattr(self, "url_patterns", None)
        if patterns:
            return tuple(patterns)
        return (self.url_pattern,)

    def parse(self, html: str, url: str) -> list[Deal]:
        s = soup_of(html)
        regexes = [re.compile(p) for p in self.patterns]
        deals: list[Deal] = []
        seen: set[str] = set()
        for a in s.find_all("a", href=True):
            href = a["href"]
            if not any(rx.search(href) for rx in regexes):
                continue
            title = clean(a.get_text(" "))
            if len(title) < 6:
                # title may live in a child element or a title attribute
                title = clean(a.get("title") or "")
            if len(title) < 6:
                continue
            full = abs_url(url, href)
            if full in seen:
                continue
            seen.add(full)
            row = a.find_parent(["tr", "li", "div"]) or a
            img = row.find("img")
            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=native_from(full, self.patterns),
                    title=title,
                    url=full,
                    thumbnail=img_url(url, (img.get("src") or img.get("data-src")) if img else None),
                    posted_at=None,
                    mall="",        # filled by the normalizer
                    category="",    # filled by the normalizer
                )
            )
        return deals
