"""알뜰폰 소스 테스트 — run with:  python crawler/tests/test_altteulpon.py

네트워크 없이 두 소스의 파싱만 확인합니다.

  · `moyoplan`      — 모요 테마 페이지의 Next.js 페이로드에서 요금제 이름·월 요금·
                      데이터·통신망·브랜드를 꺼내는지
  · `ppomppu_phone` — 뽐뿌 휴대폰뽐뿌 목록에서 요금제·유심 글이 남고, 기기 시세표
                      광고 글은 빠지며, 글 주소·썸네일이 ppomppu2 게시판 것으로
                      바뀌는지
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hotdeal_crawler.sources.moyoplan import (  # noqa: E402
    MoyoplanSource, data_label, first_fee,
)
from hotdeal_crawler.sources.ppomppu_phone import (  # noqa: E402
    PLAN_RE, PpomppuPhoneSource, thumb_for, view_url,
)

CASES = []


def check(label, got, want):
    CASES.append((label, got, want))


PLAN_HOT = {
    "viewer": {"wishlisted": False},
    "mobilePlan": {
        "id": 37916,
        "name": "쿠폰팩 유심 11GB",
        "mno": "LGU",
        "network": "LTE",
        "spec": {"data": {"basicDataGb": 11, "dailyDataGb": 2, "qosKbps": 3000,
                          "unlimited": False}, "voiceUnlimited": True},
        "fee": {"baseFee": 35730, "feePhases": {"perceived": [
            {"startMonth": 1, "endMonth": 7, "perceivedFee": 730},
            {"startMonth": 8, "endMonth": 24, "perceivedFee": 30730},
        ]}},
    },
    "operator": {"id": 5, "brandName": "LG헬로모바일"},
}
PLAN_FREE = {
    "viewer": {"wishlisted": True},
    "mobilePlan": {
        "id": 35498,
        "name": "[평생할인] 5G (15GB+/300분)",
        "mno": "LGU",
        "network": "5G",
        "spec": {"data": {"basicDataGb": 15, "dailyDataGb": 0, "qosKbps": 1000,
                          "unlimited": False}, "voiceUnlimited": True},
        "fee": {"baseFee": 16900, "feePhases": {"perceived": [
            {"startMonth": 1, "endMonth": 7, "perceivedFee": 0},
        ]}},
    },
    "operator": {"id": 12, "brandName": "U+유모바일"},
}


def _payload(items: list[dict]) -> str:
    """Next.js 가 내려 주는 것과 같은 모양의 HTML 조각을 만듭니다."""
    blob = json.dumps({"themeData": {"plans": items}}, ensure_ascii=False,
                      separators=(",", ":"))
    chunk = json.dumps(blob, ensure_ascii=False)      # JS 문자열 리터럴과 같은 이스케이프
    return (
        "<html><body><script>self.__next_f.push([1," + chunk + "])</script>"
        '<script>self.__next_f.push([1,"3:I[1,[],\\"x\\"]\\n"])</script></body></html>'
    )


def parse_moyo(items: list[dict]):
    source = MoyoplanSource()
    return source.parse(_payload(items), "https://moyoplan.com/plans/themes/hot-plans")


deals = parse_moyo([PLAN_HOT, PLAN_FREE, {"viewer": {}, "mobilePlan": {}}])
check("모요 요금제 2건", len(deals), 2)
check("모요 이름·브랜드·통신망", deals[0].title,
      "[LG헬로모바일] 쿠폰팩 유심 11GB (11GB+매일 2GB+3Mbps · LG U+망 LTE)")
check("모요 첫 달 요금(혜택 반영)", (deals[0].price_text, deals[0].price_num), ("월 730원", 730))
check("모요 0원 요금제", (deals[1].price_text, deals[1].price_num), ("월 0원", 0))
check("모요 카테고리 고정", (deals[0].raw_category, deals[0].category), ("알뜰폰", ""))
check("모요 글 주소", deals[0].url, "https://moyoplan.com/plans/37916")
check("모요 작성 시각 없음", deals[0].posted_at, None)
check("모요 데이터 표기", data_label(PLAN_HOT["mobilePlan"]), "11GB+매일 2GB+3Mbps")
check("모요 무제한 표기",
      data_label({"spec": {"data": {"unlimited": True}}}), "데이터 무제한")
check("모요 요금 없을 때 정가", first_fee({"fee": {"baseFee": 9900}}), 9900)

# 데이터가 0 이어도 요금제 목록에 남는지 (아주 작은 요금제)
tiny = parse_moyo([{"viewer": {"wishlisted": False}, "mobilePlan": {
    "id": 1, "name": "티니", "mno": "KT", "network": "LTE",
    "spec": {"data": {"basicDataGb": 0, "dailyDataGb": 0, "qosKbps": 400, "unlimited": False}},
    "fee": {"baseFee": 3300, "feePhases": {"perceived": [{"perceivedFee": 0}]}},
}, "operator": {"brandName": "KT엠모바일"}}])
check("모요 데이터 없음 표기", tiny[0].title,
      "[KT엠모바일] 티니 (데이터 없음+400Kbps · KT망 LTE)")

# --------------------------------------------------------------------------- #
PHONE_LIST = """
<html><body><table>
<tr class="baseList">
  <td class="baseList-space"></td>
  <td class="baseList-check"></td>
  <td class="baseList-category"><small class="baseList-small">[휴대폰]</small></td>
  <td class="baseList-thumb"><a class="baseList-thumb" href="/zboard/view.php?id=ppomppu2&no=60005">
     <img src="//cdn4.ppomppu.co.kr/zboard/data/_thumb/ppomppu2/5/small_60005.jpg"></a></td>
  <td class="baseList-title"><a class="baseList-title" href="/zboard/view.php?id=ppomppu2&no=60005">[폰스팟] [KT] S26 차비-20만 / S25 차비-30만</a></td>
  <td title="26.12.11 20:00:43">20:00</td>
</tr>
<tr class="baseList">
  <td class="baseList-category"><small class="baseList-small">[휴대폰]</small></td>
  <td class="baseList-thumb"><a class="baseList-thumb" href="/zboard/view.php?id=ppomppu2&no=60004"></a></td>
  <td class="baseList-title"><a class="baseList-title" href="/zboard/view.php?id=ppomppu2&no=60004">세븐모바일 0원 요금제 유심 무료배송 (월 0원)</a></td>
  <td title="26.12.11 19:30:11">19:30</td>
</tr>
<tr class="baseList">
  <td class="baseList-title"><a class="baseList-title" href="/zboard/view.php?id=ppomppu2&no=60003">[타요폰] 12/11 10년연속 뽐뿌1위 온라인 최저가 시세표</a></td>
  <td title="26.12.11 18:00:00">18:00</td>
</tr>
</table></body></html>
"""

phone = PpomppuPhoneSource().parse(PHONE_LIST, "https://www.ppomppu.co.kr/zboard/zboard.php?id=ppomppu2")
check("휴대폰뽐뿌 요금제 글만", [d.title for d in phone],
      ["세븐모바일 0원 요금제 유심 무료배송 (월 0원)"])
check("휴대폰뽐뿌 소스 이름", (phone[0].source, phone[0].source_label), ("ppomppu_phone", "뽐뿌 휴대폰"))
check("휴대폰뽐뿌 글 주소", phone[0].url,
      "https://www.ppomppu.co.kr/zboard/view.php?id=ppomppu2&no=60004")
check("휴대폰뽐뿌 썸네일", phone[0].thumbnail,
      "https://cdn4.ppomppu.co.kr/zboard/data/_thumb/ppomppu2/4/small_60004.jpg")
check("휴대폰뽐뿌 기기 광고 제외", bool(PLAN_RE.search("[폰스팟] [KT] S26 차비-20만")), False)
check("휴대폰뽐뿌 주소 도우미", view_url("60004"),
      "https://www.ppomppu.co.kr/zboard/view.php?id=ppomppu2&no=60004")
check("휴대폰뽐뿌 썸네일 도우미", thumb_for("60004"),
      "https://cdn4.ppomppu.co.kr/zboard/data/_thumb/ppomppu2/4/small_60004.jpg")

# --------------------------------------------------------------------------- #
failed = 0
for label, got, want in CASES:
    ok = got == want
    if not ok:
        failed += 1
    print(f"{'✅' if ok else '❌'} {label} — {got!r}" + ("" if ok else f" (기대 {want!r})"))

print(f"\n{len(CASES) - failed}/{len(CASES)} 통과")
raise SystemExit(1 if failed else 0)
