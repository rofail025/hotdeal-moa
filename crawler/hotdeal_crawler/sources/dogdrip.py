"""개드립 (dogdrip.net) 핫딜 게시판.

The list writes the posting time as a relative string ("4 분 전", "9 시간 전")
or a date for older posts, inside a clock icon next to the title.  Only that
element is read for the time, because the row text also carries the comment and
upvote counters, which the date parser would happily read as a time.
"""
from __future__ import annotations

from ..base import BaseSource, abs_url, clean, img_url, native_from, soup_of
from ..models import Deal, now_kst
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
        seen: set[str] = set()
        for li in s.select("ul.ed.list > li"):
            classes = " ".join(li.get("class") or [])
            if "notice" in classes:
                continue
            a = li.select_one("a.ed.title-link")
            if not a:
                continue
            title = clean(a.get_text(" "))
            if not title:
                continue
            # rows can appear twice ("인기" block and the normal list) with
            # different hrefs; the document serial is the stable id.
            srl = (a.get("data-document-srl") or "").strip()
            href = abs_url(url, a.get("href"))
            native_id = srl or native_from(href, self.native_patterns)
            if native_id in seen:
                continue
            seen.add(native_id)

            clock = li.select_one("i.fa-clock")
            time_text = ""
            if clock is not None:
                holder = clock.find_parent("span")
                time_text = clean(holder.get_text(" ") if holder else "")
            posted = parse_when(time_text) or parse_when(clean(li.get_text(" ")))

            badge = None
            for span in li.select("div.list-meta span.text-muted"):
                text = clean(span.get_text())
                if text.startswith("[") and text.endswith("]"):
                    badge = text.strip("[]").strip()
                    break
            raw_cate = badge or None

            thumb = li.select_one("img.ed.webzine-thumbnail")
            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=native_id,
                    title=title,
                    url=f"https://www.dogdrip.net/hotdeal/{native_id}",
                    thumbnail=img_url(url, (thumb.get("src") or thumb.get("data-list-thumbnail-original"))
                                      if thumb else None),
                    posted_at=posted or now_kst().replace(tzinfo=None),
                    raw_category=raw_cate,
                    mall="",
                    category="",
                )
            )
        return deals
