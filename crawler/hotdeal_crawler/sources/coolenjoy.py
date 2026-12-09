"""쿨엔조이 (coolenjoy.net) 지름/할인정보 게시판.

The server does not answer requests from outside Korea at all (TCP timeout from
overseas, and also from data-centre ranges inside Korea), so this module reports
"blocked" unless the crawl runs from a domestic network.  The link scan below
matches the board's `board.php?bo_table=jirum&wr_id=…` article URLs.
"""
from __future__ import annotations

from ..base import AnchorScanSource


class CoolenjoySource(AnchorScanSource):
    key = "coolenjoy"
    label = "쿨엔조이"
    list_urls = ("https://www.coolenjoy.net/bbs/jirum",)
    use_jina = True
    url_patterns = (
        r"bo_table=jirum[^\"']*wr_id=(\d+)",
        r"wr_id=(\d+)",
    )
