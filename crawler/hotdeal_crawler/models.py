"""Deal data model shared by every source module."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone, timedelta
from typing import Optional

KST = timezone(timedelta(hours=9))


def now_kst() -> datetime:
    return datetime.now(KST)


def iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=KST)
    return dt.astimezone(KST).isoformat(timespec="seconds")


@dataclass
class Deal:
    """One deal post, normalized across every community."""

    source: str                      # source key, e.g. "ppomppu"
    source_label: str                # display name, e.g. "뽐뿌"
    native_id: str                   # id inside that community
    title: str
    url: str
    price_text: Optional[str] = None
    price_num: Optional[int] = None  # KRW integer, None when unknown / foreign currency
    currency: str = "KRW"
    mall: str = "기타"
    category: str = "기타"
    thumbnail: Optional[str] = None
    posted_at: Optional[datetime] = None
    crawled_at: datetime = field(default_factory=now_kst)
    raw_category: Optional[str] = None
    comments: Optional[int] = None   # 댓글 수 (알려 주는 소스만, 예: 맘이베베)

    @property
    def id(self) -> str:
        return f"{self.source}-{self.native_id}"

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("native_id", None)
        d["id"] = self.id
        d["posted_at"] = iso(self.posted_at)
        d["crawled_at"] = iso(self.crawled_at)
        # 게시판이 알려 준 말머리는 다음 크롤링에서 이월 딜을 다시 분류할 때
        # 쓰이므로 JSON에도 남깁니다.
        return d
