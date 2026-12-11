#!/usr/bin/env python3
"""기존 deals.json 을 새 카테고리 체계(인기 탭 + 저장 분류 11개)로 한 번에 정리합니다.

    python crawler/migrate_categories.py                    # data/deals.json
    python crawler/migrate_categories.py --file 경로.json

새 크롤링은 runner 가 매번 지금의 분류기로 다시 분류하지만, 이미 사이트에
쌓여 있는 글(이월분)에 구버전 카테고리(게임·PC·가전·생활용품·화장품 …)가
남아 있지 않도록 지금 저장된 파일도 같은 규칙으로 다시 매깁니다.
`is_popular` 필드가 없는 예전 글에는 false 를 넣어 둡니다.

카테고리를 다시 매기면서 딜이 아닌 글도 함께 걷어냅니다 — 어미새 목록 광고
줄(`list_ad_link`)과, 뽐뿌·디시의 가격도 할인 표지도 없는 잡담·뉴스 글입니다
(runner.write_outputs 와 같은 규칙).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from hotdeal_crawler.normalize import (  # noqa: E402
    CATEGORIES, detect_category, is_ad_title, is_non_deal_post,
)

NOISE_SOURCES = {"ppomppu", "ppomppu_phone", "dcinside"}


def main() -> int:
    parser = argparse.ArgumentParser(description="deals.json 카테고리 일괄 재매핑")
    parser.add_argument("--file", default=str(ROOT.parent / "data" / "deals.json"))
    args = parser.parse_args()

    path = Path(args.file)
    if not path.exists():
        print(f"파일이 없습니다: {path}")
        return 1
    payload = json.loads(path.read_text(encoding="utf-8"))
    deals = payload.get("deals")
    if not isinstance(deals, list):
        print(f"deals 배열을 찾지 못했습니다: {path}")
        return 1

    before = Counter(str(d.get("category") or "기타") for d in deals)
    changed = 0
    dropped_ads = 0
    dropped_junk = 0
    kept: list[dict] = []
    for deal in deals:
        title = deal.get("title")
        if deal.get("source") == "eomisae" and is_ad_title(title):
            dropped_ads += 1
            continue
        if deal.get("source") in NOISE_SOURCES and is_non_deal_post(title, deal.get("price_num")):
            dropped_junk += 1
            continue
        new_category = detect_category(title, deal.get("raw_category"))
        if deal.get("category") != new_category:
            changed += 1
        deal["category"] = new_category
        deal.setdefault("is_popular", False)
        kept.append(deal)
    deals = kept

    payload["count"] = len(deals)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )

    after = Counter(d["category"] for d in deals)
    print(f"대상 {path} · 글 {len(deals)}개 · 카테고리 변경 {changed}개")
    if dropped_ads:
        print(f"광고 글 {dropped_ads}개 제거 (list_ad_link)")
    if dropped_junk:
        print(f"잡담·뉴스 글 {dropped_junk}개 제거")
    print("\n이전:")
    for name, n in before.most_common():
        print(f"  {name:10s} {n:4d}")
    print("\n이후 (새 체계):")
    for name in CATEGORIES:
        print(f"  {name:10s} {after.get(name, 0):4d}")
    extra = {k: v for k, v in after.items() if k not in CATEGORIES}
    if extra:
        print(f"\n⚠ 새 목록에 없는 값: {extra}")
        return 1
    print(f"\n인기 표시 글: {sum(1 for d in deals if d.get('is_popular'))}개")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
