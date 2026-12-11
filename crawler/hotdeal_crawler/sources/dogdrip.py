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
    # 개드립은 목록 페이지 안에 "인기" 배지가 붙은 글이 있고, 아래쪽에
    # "핫딜 인기글" 위젯(게시판이 직접 고른 8개)이 함께 렌더링됩니다.  별도
    # 인기글 URL(?sort_index=popular)은 Cloudflare 챌린지에 막혀서, 이미 받아
    # 오는 목록 페이지에서 두 표시를 읽습니다.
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

            # 목록 안에서 "인기" 배지가 붙은 글 (게시판이 직접 고른 인기글)
            promo = li.select_one("span.badge")
            is_promo = bool(promo and clean(promo.get_text()) == "인기")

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
                    is_popular=is_promo,
                )
            )

        deals.extend(self._parse_popular_widget(s, url))
        return deals

    # ------------------------------------------------------------------ #
    def _parse_popular_widget(self, soup, url: str) -> list[Deal]:
        """목록 아래 "핫딜 인기글" 위젯의 링크(보통 8개)를 인기글로 추가합니다.

        위젯에는 작성시각·썸네일이 없어서 그 값은 비워 두고, 같은 글이 목록에도
        있으면 base 의 중복 병합이 그쪽 정보를 채워 넣습니다.
        """
        widget = None
        for h2 in soup.select("h2"):
            if "인기글" in clean(h2.get_text(" ")):
                widget = h2.find_parent("div") or h2.parent
                break
        if widget is None:
            return []

        deals: list[Deal] = []
        seen: set[str] = set()
        for a in widget.select("ul li a[data-document-srl]"):
            srl = (a.get("data-document-srl") or "").strip()
            title = clean(a.get("title") or a.get_text(" "))
            if not srl or not title or srl in seen:
                continue
            seen.add(srl)
            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=srl,
                    title=title,
                    url=f"https://www.dogdrip.net/hotdeal/{srl}",
                    posted_at=None,
                    mall="",
                    category="",
                    is_popular=True,
                )
            )
        return deals


