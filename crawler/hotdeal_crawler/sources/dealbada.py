"""딜바다 (dealbada.com) 국내핫딜 / 해외핫딜 게시판 (그누보드)."""
from __future__ import annotations

from ..base import BaseSource, abs_url, clean, img_url, native_from, soup_of
from ..models import Deal
from ..normalize import parse_when


class DealbadaSource(BaseSource):
    key = "dealbada"
    label = "딜바다"
    list_urls = (
        "https://www.dealbada.com/bbs/board.php?bo_table=deal_domestic",
        "https://www.dealbada.com/bbs/board.php?bo_table=deal_overseas",
    )
    use_jina = False
    native_patterns = (r"[?&]wr_id=(\d+)",)

    def parse(self, html: str, url: str) -> list[Deal]:
        s = soup_of(html)
        deals: list[Deal] = []
        for row in s.select("table.hoverTable tbody tr"):
            if "bo_notice" in " ".join(row.get("class") or []):
                continue
            subject_td = row.select_one("td.td_subject")
            if not subject_td:
                continue
            a = subject_td.find("a", href=True)
            if not a:
                continue
            title = clean(subject_td.get_text(" "))
            href = abs_url(url, a["href"])
            if not title:
                continue
            cate = row.select_one("td.td_cate")
            raw_cate = clean(cate.get_text()) if cate else None
            thumb = row.select_one("td.td_img img")
            date_cell = row.select_one("td.td_date")
            posted = parse_when(clean(date_cell.get_text()) if date_cell else None)
            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=native_from(href, self.native_patterns),
                    title=title,
                    url=href.replace("http://", "https://", 1),
                    thumbnail=img_url(url, thumb.get("src") if thumb else None),
                    posted_at=posted,
                    raw_category=raw_cate,
                    mall="",
                    category="",
                )
            )
        return deals
