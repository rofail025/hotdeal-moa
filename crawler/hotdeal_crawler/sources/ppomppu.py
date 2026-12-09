"""뽐뿌 (ppomppu.co.kr) 뽐뿌게시판.

The board list is the only place that carries both the post's 말머리
(`[식품/건강]`, `[디지털]`, …) and its thumbnail, so the list page is crawled
first:

* ``www.ppomppu.co.kr/zboard/zboard.php?id=ppomppu`` — PC 목록.  한 줄에 글번호,
  말머리, 제목, 썸네일(`a.baseList-thumb img`), 작성시각까지 다 들어 있습니다.
  다만 데이터센터 IP 에서는 403 이 나는 일이 있어 그때는 아래 둘로 넘어갑니다.
* ``m.ppomppu.co.kr/new/bbs_list.php?id=ppomppu`` — 모바일 목록.  같은 내용을
  더 가벼운 마크업으로 내려 줍니다.
* ``www.ppomppu.co.kr/rss.php?id=ppomppu`` — RSS.  어디서나 열리지만 썸네일과
  말머리가 없습니다.  이때 썸네일 주소는 글번호로 정해지므로
  (``.../_thumb/ppomppu/<글번호 끝자리>/small_<글번호>.jpg``) 그대로 만들어
  넣습니다.  사진이 없는 글은 이 주소가 404 이고, 화면에서는 카드가 기본
  그라데이션으로 대신 보여 줍니다.
"""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

from ..base import BaseSource, clean, img_url, soup_of
from ..models import Deal, now_kst
from ..normalize import parse_when

NO_RE = re.compile(r"[?&]no=(\d+)")

PC_LIST = "https://www.ppomppu.co.kr/zboard/zboard.php?id=ppomppu"
MOBILE_LIST = "https://m.ppomppu.co.kr/new/bbs_list.php?id=ppomppu"
RSS = "https://www.ppomppu.co.kr/rss.php?id=ppomppu"

VIEW = "https://www.ppomppu.co.kr/zboard/view.php?id=ppomppu&no={no}"
THUMB = "https://cdn4.ppomppu.co.kr/zboard/data/_thumb/ppomppu/{last}/small_{no}.jpg"


def thumb_for(no: str) -> str:
    """글번호 -> 썸네일 주소.  폴더 이름이 글번호 끝자리입니다."""
    return THUMB.format(last=no[-1], no=no)


def view_url(no: str) -> str:
    return VIEW.format(no=no)


def _category(text: str | None) -> str | None:
    """`[식품/건강]` 처럼 대괄호로 감싼 말머리만 꺼냅니다."""
    if not text:
        return None
    m = re.search(r"\[([^\[\]]{1,20})\]", text)
    return m.group(1).strip() if m else None


class PpomppuSource(BaseSource):
    key = "ppomppu"
    label = "뽐뿌"
    list_urls = (PC_LIST, MOBILE_LIST, RSS)
    # 리더 프록시는 뽐뿌도 403 이라 직접 요청만 씁니다.
    use_jina = False
    referer = "https://www.google.com/"
    headers = {
        "Accept": "text/html,application/xhtml+xml,application/rss+xml,"
                  "application/xml;q=0.9,*/*;q=0.8",
    }
    native_patterns = (r"[?&]no=(\d+)",)

    # ------------------------------------------------------------------ #
    def parse(self, html: str, url: str) -> list[Deal]:
        head = html[:600]
        if "<rss" in head or "<feed" in head:
            return self.parse_rss(html, url)
        if "baseList" in html:
            return self.parse_pc_list(html, url)
        if "list_b_01n" in html:
            return self.parse_mobile_list(html, url)
        return []

    # ------------------------------------------------------------------ #
    def parse_pc_list(self, html: str, url: str) -> list[Deal]:
        s = soup_of(html)
        deals: list[Deal] = []
        for row in s.select("tr.baseList"):
            thumb_a = row.select_one("a.baseList-thumb")
            title_a = row.select_one("a.baseList-title")
            if not title_a:
                continue
            href = title_a.get("href") or (thumb_a.get("href") if thumb_a else "")
            m = NO_RE.search(href or "")
            if not m:
                continue
            no = m.group(1)
            title = clean(title_a.get_text(" "))
            if not title:
                continue
            time_td = row.select_one("td[title]")
            posted = parse_when(time_td.get("title")) if time_td is not None else None
            if posted is None:
                time_el = row.select_one("time.baseList-time")
                posted = parse_when(clean(time_el.get_text())) if time_el else None
            badge = row.select_one("small.baseList-small")
            img = thumb_a.select_one("img") if thumb_a else None
            thumb = img_url(url, (img.get("src") or img.get("data-src")) if img else None)
            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=no,
                    title=title,
                    url=view_url(no),
                    thumbnail=thumb or thumb_for(no),
                    posted_at=posted or now_kst().replace(tzinfo=None),
                    raw_category=_category(clean(badge.get_text())) if badge else None,
                    mall="",
                    category="",
                )
            )
        return deals

    # ------------------------------------------------------------------ #
    def parse_mobile_list(self, html: str, url: str) -> list[Deal]:
        s = soup_of(html)
        deals: list[Deal] = []
        for a in s.select("a.list_b_01n"):
            href = a.get("href") or ""
            m = NO_RE.search(href)
            if not m:
                continue
            no = m.group(1)
            title_el = a.select_one("li.title .cont") or a.select_one("li.title")
            title = clean(title_el.get_text(" ")) if title_el else ""
            if not title:
                continue
            time_el = a.select_one("li.exp time")
            posted = parse_when(clean(time_el.get_text())) if time_el else None
            names = a.select_one("li.names")
            img = a.select_one(".thmb_N img, img")
            thumb = img_url(url, (img.get("src") or img.get("data-src")) if img else None)
            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=no,
                    title=title,
                    url=view_url(no),
                    thumbnail=thumb or thumb_for(no),
                    posted_at=posted or now_kst().replace(tzinfo=None),
                    raw_category=_category(clean(names.get_text(" "))) if names else None,
                    mall="",
                    category="",
                )
            )
        return deals

    # ------------------------------------------------------------------ #
    def parse_rss(self, html: str, url: str) -> list[Deal]:
        try:
            soup = BeautifulSoup(html, "xml")
        except Exception:  # noqa: BLE001
            soup = BeautifulSoup(html, "lxml")
        deals: list[Deal] = []
        for item in soup.find_all("item"):
            title = clean(item.title.get_text() if item.title else "")
            link = item.link.get_text().strip() if item.link else ""
            if not title or not link:
                continue
            m = NO_RE.search(link)
            if not m:
                continue
            no = m.group(1)
            pub = item.pubDate.get_text() if item.pubDate else ""
            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=no,
                    title=title,
                    url=view_url(no),
                    thumbnail=thumb_for(no),
                    posted_at=parse_when(pub) or now_kst().replace(tzinfo=None),
                    mall="",
                    category="",
                )
            )
        return deals
