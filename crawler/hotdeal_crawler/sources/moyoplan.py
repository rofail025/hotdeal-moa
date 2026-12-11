"""모요 (모두의요금제, moyoplan.com) 알뜰폰 요금제 목록.

모요는 여러 알뜰폰 브랜드의 요금제를 한 화면에 모아 비교하는 사이트이고,
`/plans/themes/...` 주소에 그 사이트가 직접 고른 요금제 묶음(테마)이 있습니다.
테마 페이지는 서버에서 그려 준 HTML 안에 요금제 데이터(이름·통신망·데이터·
월 요금·브랜드)를 Next.js 페이로드(`self.__next_f.push([1, "..."])`)로 통째로
담아 내려 주므로, 자바스크립트를 실행하지 않고도 읽을 수 있습니다.

* ``/plans/themes/hot-plans``        — 지금 핫한 요금제
* ``/plans/themes/one-month-free``   — 한 달 혜택가 0원인 요금제

요금제는 커뮤니티 글이 아니라 계속 팔리는 상품이라 작성 시각이 없습니다
(`posted_at=None`).  그래서 화면에서는 최신 글 목록의 뒤쪽에 놓이고, 다른
소스처럼 "방금 올라온 글"로 위에 끼어들지 않습니다.
"""
from __future__ import annotations

import json
import re
from typing import Iterator, Optional

from ..base import BaseSource, clean
from ..models import Deal

THEME_HOT = "https://moyoplan.com/plans/themes/hot-plans"
THEME_FREE = "https://moyoplan.com/plans/themes/one-month-free"
PLAN_URL = "https://moyoplan.com/plans/{plan_id}"

# 서버가 내려 주는 페이로드 한 조각: self.__next_f.push([1,"<이스케이프된 문자열>"])
_RSC_PUSH = re.compile(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)')
# 요금제 카드 하나.  이 지점부터 JSON 오브젝트 하나를 그대로 읽어 냅니다.
_ITEM_START = re.compile(r'\{"viewer":\{"wishlisted":')

_MNO_LABEL = {
    "SKT": "SKT망",
    "KT": "KT망",
    "LGU": "LG U+망",
    "LGU+": "LG U+망",
    "KTM": "KT망",
    "SKTM": "SKT망",
}


def _rsc_text(html: str) -> str:
    """Next.js 가 잘라서 보낸 페이로드 조각들을 이어 붙입니다."""
    parts: list[str] = []
    for match in _RSC_PUSH.finditer(html or ""):
        try:
            parts.append(json.loads(match.group(1)))
        except (ValueError, json.JSONDecodeError):
            continue
    return "".join(parts)


def iter_plan_items(html: str) -> Iterator[dict]:
    """HTML 안의 요금제 카드 오브젝트를 차례로 꺼냅니다."""
    text = _rsc_text(html)
    if not text:
        return
    decoder = json.JSONDecoder()
    for match in _ITEM_START.finditer(text):
        try:
            obj, _ = decoder.raw_decode(text, match.start())
        except ValueError:
            continue
        if isinstance(obj, dict) and obj.get("mobilePlan"):
            yield obj


def _num(value) -> Optional[float]:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number >= 0 else None


def _gb(value: float) -> str:
    return f"{value:g}GB"


def data_label(plan: dict) -> str:
    """`11GB+매일 2GB+3Mbps` 처럼 데이터 제공량을 짧게 적습니다."""
    spec = (plan.get("spec") or {}).get("data") or {}
    if spec.get("unlimited"):
        return "데이터 무제한"
    basic = _num(spec.get("basicDataGb")) or 0.0
    daily = _num(spec.get("dailyDataGb")) or 0.0
    qos = _num(spec.get("qosKbps")) or 0.0
    parts: list[str] = [_gb(basic)] if basic > 0 else ["데이터 없음"]
    if daily > 0:
        parts.append(f"매일 {_gb(daily)}")
    if qos > 0:
        parts.append(f"{qos / 1000:g}Mbps" if qos >= 1000 else f"{qos:g}Kbps")
    return "+".join(parts)


def first_fee(plan: dict) -> Optional[int]:
    """지금 적용되는(혜택 반영) 월 요금.  없으면 정가."""
    fee = plan.get("fee") or {}
    phases = (fee.get("feePhases") or {}).get("perceived") or []
    if phases:
        now = _num(phases[0].get("perceivedFee"))
        if now is not None:
            return int(now)
    base = _num(fee.get("baseFee"))
    return int(base) if base is not None else None


def base_fee(plan: dict) -> Optional[int]:
    fee = plan.get("fee") or {}
    base = _num(fee.get("baseFee"))
    return int(base) if base is not None else None


def _title(brand: str, plan: dict) -> str:
    name = clean(plan.get("name")) or "알뜰폰 요금제"
    network = clean(plan.get("network"))
    mno = _MNO_LABEL.get(clean(plan.get("mno")).upper(), clean(plan.get("mno")))
    tail = " ".join(x for x in (mno, network) if x)
    spec = data_label(plan)
    head = f"[{brand}] {name}" if brand else name
    return f"{head} ({spec} · {tail})" if tail else f"{head} ({spec})"


class MoyoplanSource(BaseSource):
    key = "moyoplan"
    label = "모요"
    list_urls = (THEME_HOT, THEME_FREE)
    referer = "https://moyoplan.com/plans"
    native_patterns = (r"/plans/(\d+)",)

    def parse(self, html: str, url: str) -> list[Deal]:
        deals: list[Deal] = []
        for item in iter_plan_items(html):
            plan = item.get("mobilePlan") or {}
            plan_id = plan.get("id")
            if not plan_id:
                continue
            brand = clean(((item.get("operator") or plan.get("operator") or {}).get("brandName")))
            price = first_fee(plan)
            title = _title(brand, plan)
            deals.append(
                Deal(
                    source=self.key,
                    source_label=self.label,
                    native_id=str(plan_id),
                    title=title,
                    url=PLAN_URL.format(plan_id=plan_id),
                    price_text=f"월 {price:,}원" if price is not None else None,
                    price_num=price,
                    thumbnail=None,
                    # 요금제는 상품이라 작성 시각이 없습니다.  화면에서는 최신 글 뒤에 놓입니다.
                    posted_at=None,
                    # 말머리 자리에 알뜰폰을 넣어 두면 제목에 브랜드 이름이 없어도
                    # 분류기가 알뜰폰 탭으로 보냅니다.
                    raw_category="알뜰폰",
                    mall="기타",
                    category="",
                )
            )
        return deals
