"""이월분 정리 테스트 — run with:  python crawler/tests/test_filters.py

크롤러 규칙을 고쳐도 이미 data/deals.json 에 쌓여 있는 글은 다시 긁지 않고
이월되기 때문에, runner.write_outputs 가 마지막에 한 번 더 걸러 줘야 합니다.
여기서는 저장 파일에 남아 있던

  · 어미새 목록 광고 줄(list_ad_link)
  · 뽐뿌·디시의 가격도 할인 표지도 없는 잡담·뉴스 글

이 다음 저장에서 사라지고, 진짜 딜(가격이 잘려 안 잡힌 글 포함)은 남는지
네트워크 없이 확인합니다.
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hotdeal_crawler.runner import write_outputs  # noqa: E402


def row(source: str, label: str, no: str, title: str, posted: str,
        price_num=None, raw_category=None) -> dict:
    return {
        "id": f"{source}-{no}",
        "source": source,
        "source_label": label,
        "title": title,
        "url": f"https://example.com/{source}/{no}",
        "price_text": "9,900원" if price_num else None,
        "price_num": price_num,
        "currency": "KRW",
        "mall": "기타",
        "category": "기타",
        "thumbnail": None,
        "posted_at": posted,
        "crawled_at": posted,
        "raw_category": raw_category,
        "is_popular": False,
        "is_ended": False,
    }


PREVIOUS = [
    row("eomisae", "어미새", "215373076", "list_ad_link", "2026-12-11T18:00:00+09:00"),
    row("eomisae", "어미새", "215400001", "노스페이스 눕시 1996 재킷 28만",
        "2026-12-11T17:00:00+09:00"),
    row("ppomppu", "뽐뿌", "900001", "아주 전 탈탈 털렸네요",
        "2026-12-11T16:00:00+09:00", raw_category="기타"),
    row("ppomppu", "뽐뿌", "900002", "진짜 임x희 대단하네요",
        "2026-12-11T15:00:00+09:00", raw_category="기타"),
    row("ppomppu", "뽐뿌", "900003", '네이버 "내년 서울 전역에 새벽당일배송"',
        "2026-12-11T14:00:00+09:00", raw_category="기타"),
    # 가격 표기가 잘려 price_num 이 없는 진짜 딜 — 상품 낱말이 있어 살아야 합니다.
    row("ppomppu", "뽐뿌", "900004",
        "[롯데온] 남성 액티브 더미작스 3LAYER 고기능 방수 쉘 자켓 (100,...",
        "2026-12-11T13:00:00+09:00", raw_category="의류/잡화"),
    row("dcinside", "디시인사이드", "hotdeal1-11573",
        "[네이버] 기본 무지 긴팔 티셔츠 9,000원 배송비 3,000원",
        "2026-12-11T12:00:00+09:00", price_num=9000),
]


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        (out / "deals.json").write_text(
            json.dumps({"updated_at": "2026-12-11T19:00:00+09:00",
                        "count": len(PREVIOUS), "sources": [], "deals": PREVIOUS},
                       ensure_ascii=False),
            encoding="utf-8",
        )
        payload = write_outputs([], out, merge=True)
        titles = [d["title"] for d in payload["deals"]]
        ids = [d["id"] for d in payload["deals"]]

    checks = [
        ("어미새 광고 글 제거", "eomisae-215373076" not in ids, str(ids)),
        ("어미새 실제 딜 유지", "eomisae-215400001" in ids, str(ids)),
        ("뽐뿌 잡담 글 제거", not any(t in titles for t in
                                 ["아주 전 탈탈 털렸네요", "진짜 임x희 대단하네요"]), str(titles)),
        ("뽐뿌 뉴스 글 제거", '네이버 "내년 서울 전역에 새벽당일배송"' not in titles, str(titles)),
        ("가격이 잘린 실제 딜은 유지",
         any("자켓 (100" in t for t in titles), str(titles)),
        ("디시 실제 딜 유지", "dcinside-hotdeal1-11573" in ids, str(ids)),
        ("남은 글이 모두 저장됨", payload["count"] == len(payload["deals"]) == 3,
         str(payload["count"])),
        ("딜이 아닌 글은 기타로 남지 않음",
         all(d["category"] != "기타" for d in payload["deals"]),
         str([(d["title"][:20], d["category"]) for d in payload["deals"]])),
    ]

    failed = 0
    for label, ok, detail in checks:
        failed += 0 if ok else 1
        print(f"{'✅' if ok else '❌'} {label}: {detail}")
    print(f"\n{len(checks) - failed}/{len(checks)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
