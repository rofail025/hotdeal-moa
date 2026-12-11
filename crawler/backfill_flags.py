#!/usr/bin/env python3
"""기존 deals.json 에 종료/품절 표시(is_ended)를 한 번에 채웁니다.

    python crawler/backfill_flags.py                    # data/deals.json
    python crawler/backfill_flags.py --file 경로.json

새 크롤링은 runner 가 매번 제목을 다시 보고 is_ended 를 채우지만, 이미 쌓여
있는 글은 다음 수집 전까지 표시가 없습니다.  또 예전에 디시인사이드에서
걸러지지 않고 들어온 홍보·질문 잡글도 함께 정리합니다.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from hotdeal_crawler.normalize import detect_ended  # noqa: E402
from hotdeal_crawler.sources.dcinside import is_non_deal_post  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="deals.json 종료 표시 일괄 반영")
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

    ended = 0
    dropped = 0
    kept = []
    for deal in deals:
        if deal.get("source") == "dcinside" and is_non_deal_post(
            deal.get("title", ""), deal.get("price_num")
        ):
            dropped += 1
            continue
        flag = detect_ended(deal.get("title"), deal.get("raw_category"))
        if flag != bool(deal.get("is_ended")):
            ended += 1
        deal["is_ended"] = flag
        kept.append(deal)

    payload["deals"] = kept
    payload["count"] = len(kept)
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                    encoding="utf-8")
    print(f"{len(deals)}개 → {len(kept)}개 · 종료 표시 {sum(1 for d in kept if d['is_ended'])}개 "
          f"(변경 {ended}개) · 디시 홍보글 {dropped}개 정리")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
