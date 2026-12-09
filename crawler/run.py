#!/usr/bin/env python3
"""Entry point.

    python crawler/run.py                      # crawl every source
    python crawler/run.py --sites clien,arca   # only some sources
    python crawler/run.py --limit 60 --no-jina # tuning

Writes web/public/data/deals.json and status.json (override with --out).
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from hotdeal_crawler.runner import crawl_sources, write_outputs  # noqa: E402
from hotdeal_crawler.sources import all_sources  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="핫딜모아 크롤러")
    parser.add_argument("--sites", default="", help="쉼표로 구분한 사이트 키 (기본: 전부)")
    parser.add_argument("--limit", type=int, default=40, help="사이트당 최대 수집 개수")
    parser.add_argument("--out", default=str(ROOT.parent / "web" / "public" / "data"),
                        help="JSON 출력 디렉터리")
    parser.add_argument("--no-jina", action="store_true", help="리더 프록시 폴백 끄기")
    parser.add_argument("--no-merge", action="store_true", help="기존 deals.json 과 합치지 않기")
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--list-sites", action="store_true", help="사이트 키 목록 출력")
    args = parser.parse_args()

    if args.list_sites:
        for cls in all_sources():
            print(f"{cls.key:12s} {cls.label}")
        return 0

    keys = [k for k in args.sites.split(",") if k.strip()]
    out_dir = Path(args.out)

    print(f"핫딜모아 크롤러 시작 · 대상 {len(keys) or len(all_sources())}곳 · 출력 {out_dir}")
    started = time.time()
    results = crawl_sources(keys=keys, limit=args.limit, use_jina=not args.no_jina,
                            workers=args.workers)
    payload = write_outputs(results, out_dir, merge=not args.no_merge)

    print("\n── 결과 ─────────────────────────────────────────")
    for res in results:
        mark = {"ok": "✅", "empty": "⚪", "error": "⛔", "blocked": "⛔"}[res.status]
        print(f"{mark} {res.label:6s} {res.count:3d}개  ({res.method or '차단'})"
              + (f"  {res.error[:100]}" if res.error else ""))
    ok = sum(1 for r in results if r.status == "ok")
    print(f"\n총 {payload['count']}개 딜 · 성공 {ok}/{len(results)}곳 · "
          f"{time.time() - started:.1f}초 · {out_dir / 'deals.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
