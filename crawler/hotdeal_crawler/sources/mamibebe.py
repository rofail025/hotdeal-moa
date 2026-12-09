"""맘이베베 (cafe.naver.com/skybluezw4rh) ★✰ 핫딜방 ✰★ 게시판.

네이버 카페는 목록 페이지가 자바스크립트로 그려지고, 데이터센터 IP 에서는
HTML 목록이 비어 오는 경우가 있습니다.  대신 카페 웹이 스스로 쓰는 글 목록
JSON API(`ArticleListV2dot1.json`)를 그대로 부릅니다.  응답의 `articleList[]`
한 칸이 글 하나이고, 제목·작성시각(ms)·대표 썸네일·댓글 수가 모두 들어 있습니다.

응답 예:
    {"message": {"status": "200", "error": {"code": "", "msg": ""},
      "result": {"hasNext": true, "articleList": [
        {"articleId": 15064227,
         "subject": "쿠팡) 양반 들기름김 식탁, 4g, 16개 2990원",
         "writeDateTimestamp": 1796834652603,
         "commentCount": 2,
         "representImage": "https://cafeptthumb-phinf.pstatic.net/....PNG?type=f100_100"}]}}}
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Optional

from ..base import BaseSource, clean
from ..models import KST, Deal

CAFE_ID = "29434212"
MENU_ID = "2"
CAFE_SLUG = "skybluezw4rh"          # https://cafe.naver.com/skybluezw4rh/<articleId>
PAGE_SIZE = 50
PAGES = 2                            # 최대 100개 후보 → crawl 이 limit 만큼 잘라 씀


def api_url(page: int = 1, per_page: int = PAGE_SIZE) -> str:
    return (
        "https://apis.naver.com/cafe-web/cafe2/ArticleListV2dot1.json"
        f"?search.clubid={CAFE_ID}&search.menuid={MENU_ID}"
        f"&search.page={page}&search.perPage={per_page}"
    )


def article_url(article_id: object) -> str:
    return f"https://cafe.naver.com/{CAFE_SLUG}/{article_id}"


_THUMB_SIZE = re.compile(r"([?&]type=)f\d+_\d+")


def upgrade_thumb(url: Optional[str]) -> Optional[str]:
    """API 는 100x100 썸네일을 주는데, 카드가 16:10 으로 크게 보여 줍니다.

    같은 주소에서 `type=f400_400` 로 받으면 400x400 이 오므로 한 단계 키웁니다.
    """
    if not url:
        return None
    url = url.strip()
    if not url:
        return None
    if url.startswith("//"):
        url = "https:" + url
    if _THUMB_SIZE.search(url):
        return _THUMB_SIZE.sub(r"\1f400_400", url)
    return url


def posted_at(ts: Optional[int]) -> Optional[datetime]:
    """ms 유닉스 타임스탬프 → KST 기준 naive datetime (다른 소스와 같은 표기)."""
    if not ts:
        return None
    try:
        return datetime.fromtimestamp(int(ts) / 1000, KST).replace(tzinfo=None)
    except (ValueError, OSError, OverflowError):
        return None


class MamiBebeSource(BaseSource):
    key = "mamibebe"
    label = "맘이베베"
    list_urls = tuple(api_url(page) for page in range(1, PAGES + 1))
    # 리더 프록시는 JSON 을 HTML 로 감싸 돌려주므로 폴백을 쓰지 않습니다.
    use_jina = False
    referer = f"https://cafe.naver.com/{CAFE_SLUG}"
    headers = {"Accept": "application/json, text/plain, */*"}
    native_patterns = (r"/(\d{5,})(?:[/?#]|$)",)

    def parse(self, text: str, url: str) -> list[Deal]:
        body = (text or "").lstrip()
        if not body.startswith("{"):
            # 카페가 차단 페이지나 빈 응답을 준 경우 — 파서 문제와 구분해 남깁니다.
            raise ValueError(f"JSON 이 아닌 응답 ({body[:80]!r})")
        data = json.loads(body)
        message = data.get("message") or {}
        error = message.get("error") or {}
        if error.get("code"):
            raise ValueError(f"API 오류 {error.get('code')}: {error.get('msg')}")

        articles = ((message.get("result") or {}).get("articleList")) or []
        deals: list[Deal] = []
        for art in articles:
            if not isinstance(art, dict) or art.get("blindArticle"):
                continue
            title = clean(art.get("subject"))
            article_id = art.get("articleId")
            if not title or article_id in (None, ""):
                continue
            comment_count = art.get("commentCount")
            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=str(article_id),
                    title=title,
                    url=article_url(article_id),
                    thumbnail=upgrade_thumb(art.get("representImage")),
                    posted_at=posted_at(art.get("writeDateTimestamp")),
                    mall="",        # 정규화 단계에서 제목의 "쿠팡)" 같은 접두사로 채움
                    category="",    # 정규화 단계에서 제목 키워드로 채움
                    comments=int(comment_count) if isinstance(comment_count, int) else None,
                )
            )
        return deals
