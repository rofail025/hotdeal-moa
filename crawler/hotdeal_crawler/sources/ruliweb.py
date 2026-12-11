"""루리웹 (bbs.ruliweb.com) 유저 핫딜/예판 게시판.

목록의 `구분` 칸(`td.divsn`)이 말머리입니다 — 음식, 상품권, 게임S/W, PC/하드웨어,
취미용품 … .  같은 글이 위 "BEST" 블록과 아래 일반 목록에 두 번 나오는데 앞의 것은
구분이 BEST 라서, 나중 복사본에서 말머리를 채워 넣습니다(base._fill_missing).
"""
from __future__ import annotations

from ..base import BaseSource, abs_url, clean, native_from, soup_of
from ..models import Deal
from ..normalize import parse_when


class RuliwebSource(BaseSource):
    key = "ruliweb"
    label = "루리웹"
    list_urls = ("https://bbs.ruliweb.com/market/board/1020",)
    # 게시판이 직접 운영하는 "베스트" 탭 (목록 상단 BEST 블록과 같은 글).
    popular_urls = ("https://bbs.ruliweb.com/market/board/1020?view_best=1",)
    use_jina = True          # the site drops packets from outside Korea
    native_patterns = (r"/read/(\d+)",)

    def parse(self, html: str, url: str) -> list[Deal]:
        s = soup_of(html)
        deals: list[Deal] = []
        for row in s.select("table.board_list_table tr.table_body"):
            classes = " ".join(row.get("class") or [])
            if "notice" in classes or "daewon_ad" in classes:
                continue
            subject = row.select_one("td.subject a.subject_link")
            if not subject:
                continue
            title = clean(subject.get_text(" "))
            href = abs_url(url, subject.get("href")).rstrip("?")
            if not title or "통합 공지" in title or "이용 규칙" in title:
                continue
            time_cell = row.select_one("td.time")
            posted = parse_when(clean(time_cell.get_text()) if time_cell else None)
            divsn = row.select_one("td.divsn")
            raw_cate = clean(divsn.get_text(" ")) if divsn else ""
            if raw_cate in ("공지", "AD", "BEST", ""):
                raw_cate = None
            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=native_from(href, self.native_patterns),
                    title=title,
                    url=href,
                    thumbnail=None,
                    posted_at=posted,
                    raw_category=raw_cate,
                    mall="",
                    category="",
                )
            )
        return deals
