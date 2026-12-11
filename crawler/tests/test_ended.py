"""종료/품절 감지 테스트 — run with:  python crawler/tests/test_ended.py

제목·말머리에 붙는 [종료]·[품절]·판매종료 같은 표기를 is_ended 로 잡는지,
`무료`·`종료예정`·`마감임박`·`18일 종료` 같은 오탐 후보를 건드리지 않는지,
그리고 크롤러가 이월한 글의 표시를 유지하는지를 네트워크 없이 확인합니다.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hotdeal_crawler.models import Deal  # noqa: E402
from hotdeal_crawler.normalize import detect_ended  # noqa: E402
from hotdeal_crawler.runner import merge_with_previous, normalize_deal  # noqa: E402

ENDED_TITLES = [
    "[종료] [쿠팡] 삼성전자 갤럭시 버즈3 프로 (179,000원/무료)",
    "[품절] 나이키 에어포스 1 '07 (129,000원)",
    "(마감) 컬쳐랜드 5만원권 5% 할인",
    "판매종료 안내 - 에어팟 프로 2세대",
    "에어팟 프로 2세대 판매 종료",
    "스위치 타이틀 특가 종료됨",
    "이 상품은 품절되었습니다",
    "[매진] 산리오 한정판 피규어",
    "재고 소진된 상품 재입고 없음",
    "SOLD OUT - 콘서트 티켓",
]

KEPT_TITLES = [
    "무료 배포 - 에픽게임즈 스컬 앤 본즈",
    "할인종료예정) 무신사 겨울 세일 최대 70%",
    "마감임박) 코스트코 트러플 하몽 크래커 6,430원",
    "품절임박 - 한정판 스니커즈 89,000원",
    "종료예정 공지 - 연말 특가",
    "[에픽게임즈] 18일 종료 - 스컬 앤 본즈 디럭스 에디션 (0원/무료)",
    "선착순 마감 쿠폰 - 네이버페이 5천원",
    "종료 전 마지막 할인 9,900원",
]


def deal(title: str, is_ended: bool = False) -> Deal:
    d = Deal(
        source="ppomppu",
        source_label="뽐뿌",
        native_id="1",
        title=title,
        url="https://www.ppomppu.co.kr/zboard/view.php?id=ppomppu&no=1",
        mall="",
        category="",
        is_ended=is_ended,
    )
    return d


def main() -> int:
    checks = []

    for title in ENDED_TITLES:
        checks.append((f"종료로 잡음 — {title[:40]}", detect_ended(title), "true"))
    for title in KEPT_TITLES:
        checks.append((f"진행 중으로 둠 — {title[:40]}", not detect_ended(title), "false"))

    checks.append(("말머리만으로도 잡음", detect_ended("일반 상품", "[종료]"), "true"))
    checks.append(("빈 제목은 false", not detect_ended(None, ""), "false"))

    # 정규화 단계에서 제목을 보고 is_ended 를 세팅
    d = normalize_deal(deal("[품절] [쿠팡] 리솔라 멸균우유 1L 6개 (6,800원/무료)"))
    checks.append(("normalize_deal 이 is_ended 세팅", d.is_ended, str(d.is_ended)))
    d2 = normalize_deal(deal("무료 배포 - 에픽게임즈"))
    checks.append(("무료 글은 is_ended 아님", not d2.is_ended, str(d2.is_ended)))

    # 이월(merge)된 글의 종료 표시 유지 — 제목에 표기가 없어도 원본 상태를 살립니다.
    previous = [{
        "id": "ppomppu-9",
        "source": "ppomppu",
        "source_label": "뽐뿌",
        "title": "이월된 예전 딜",
        "url": "https://www.ppomppu.co.kr/zboard/view.php?id=ppomppu&no=9",
        "posted_at": "2026-12-10T12:00:00+09:00",
        "crawled_at": "2026-12-10T12:00:00+09:00",
        "is_ended": True,
    }]
    merged = merge_with_previous([], previous)
    carried = merged[0] if merged else None
    checks.append(("이월된 글의 is_ended 유지", bool(carried and carried.is_ended),
                   str(carried.is_ended) if carried else "없음"))
    checks.append(("이월된 글 posted_at 유지",
                   bool(carried and carried.posted_at == datetime(2026, 12, 10, 12, 0)),
                   str(carried.posted_at) if carried else "없음"))

    failed = 0
    for label, ok, detail in checks:
        failed += 0 if ok else 1
        print(f"{'✅' if ok else '❌'} {label}: {detail}")
    print(f"\n{len(checks) - failed}/{len(checks)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
