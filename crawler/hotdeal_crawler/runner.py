"""Crawl orchestration: run every source, normalize, merge, write JSON."""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from .base import SourceResult
from .fetch import Fetcher
from .models import Deal, iso, now_kst
from .normalize import canonical_mall, detect_category, parse_price
from .sources import all_sources, get_sources, thumbnail_for

MERGED_FILE = "deals.json"
STATUS_FILE = "status.json"


def normalize_deal(deal: Deal) -> Deal:
    price_text, price_num, currency = parse_price(deal.price_text, deal.title)
    if not deal.price_text:
        deal.price_text = price_text
    if deal.price_num is None:
        deal.price_num = price_num
    if not deal.currency or deal.currency == "KRW":
        deal.currency = currency
    if not deal.mall:
        deal.mall = canonical_mall(None, deal.title)
    else:
        deal.mall = canonical_mall(deal.mall, deal.title)
    if not deal.category:
        deal.category = detect_category(deal.title, deal.raw_category)
    if deal.title:
        deal.title = deal.title.strip()
    return deal


def crawl_sources(
    keys: Optional[list[str]] = None,
    limit: int = 40,
    use_jina: bool = True,
    workers: int = 5,
    verbose: bool = True,
) -> list[SourceResult]:
    classes = get_sources(keys)
    results: list[SourceResult] = []

    def run(cls) -> SourceResult:
        source = cls()
        fetcher = Fetcher(use_jina=use_jina)
        if verbose:
            print(f"  · {source.label} ({source.key}) …", flush=True)
        res = source.crawl(fetcher, limit=limit)
        res.deals = [normalize_deal(d) for d in res.deals]
        return res

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futures = {pool.submit(run, cls): cls for cls in classes}
        for future in as_completed(futures):
            cls = futures[future]
            try:
                res = future.result()
            except Exception as exc:  # noqa: BLE001
                res = SourceResult(name=cls.key, label=cls.label, status="error",
                                   error=f"{type(exc).__name__}: {exc}")
            results.append(res)
            if verbose:
                flag = {"ok": "OK ", "empty": "0  ", "error": "ERR", "blocked": "BLK"}[res.status]
                extra = f" — {res.error[:80]}" if res.error and res.status != "ok" else ""
                print(f"    [{flag}] {res.label:6s} {res.count:3d}개 ({res.method or '-'}){extra}",
                      flush=True)

    order = {cls.key: i for i, cls in enumerate(all_sources())}
    results.sort(key=lambda r: order.get(r.name, 99))
    return results


def _load_previous(path: Path) -> list[dict]:
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    return data.get("deals", []) if isinstance(data, dict) else []


def merge_with_previous(deals: list[Deal], previous: list[dict], keep_hours: int = 30,
                        cap: int = 600, allowed_sources: Optional[set[str]] = None) -> list[Deal]:
    """Keep recent posts that fell off the front page, so the list stays full.

    ``allowed_sources`` limits the carry-over to sources that are still
    registered, so a community removed from the crawler disappears from the
    site on the next run instead of lingering for the 30 hour window.
    """
    cutoff = now_kst() - timedelta(hours=keep_hours)
    have = {d.url for d in deals} | {d.id for d in deals}
    extra: list[Deal] = []
    for raw in previous:
        url = raw.get("url")
        if not url or url in have or raw.get("id") in have:
            continue
        if allowed_sources is not None and raw.get("source") not in allowed_sources:
            continue
        posted_raw = raw.get("posted_at") or raw.get("crawled_at")
        try:
            posted = datetime.fromisoformat(posted_raw) if posted_raw else None
        except ValueError:
            posted = None
        if posted is not None and posted.tzinfo is None:
            posted = posted.replace(tzinfo=now_kst().tzinfo)
        if posted is not None and posted < cutoff:
            continue
        try:
            deal = Deal(
                source=raw["source"],
                source_label=raw.get("source_label", raw["source"]),
                native_id=raw.get("id", url).split("-", 1)[-1],
                title=raw.get("title", ""),
                url=url,
                price_text=raw.get("price_text"),
                price_num=raw.get("price_num"),
                currency=raw.get("currency", "KRW"),
                mall=raw.get("mall", "기타"),
                category=raw.get("category", "기타"),
                thumbnail=raw.get("thumbnail"),
                posted_at=posted.replace(tzinfo=None) if posted else None,
                crawled_at=now_kst(),
                raw_category=raw.get("raw_category"),
            )
        except KeyError:
            continue
        extra.append(deal)

    merged = deals + extra[: max(0, cap - len(deals))]
    merged.sort(key=lambda d: (d.posted_at is not None, d.posted_at or datetime.min), reverse=True)
    return merged[:cap]


def write_outputs(
    results: list[SourceResult],
    out_dir: Path,
    merge: bool = True,
    cap: int = 600,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    deals: list[Deal] = []
    for res in results:
        deals.extend(res.deals)

    if merge:
        previous = _load_previous(out_dir / MERGED_FILE)
        deals = merge_with_previous(deals, previous, cap=cap,
                                    allowed_sources={cls.key for cls in all_sources()})

    # 이월된 딜을 포함해 전부 지금의 분류기로 다시 분류합니다.  그래야 예전에
    # "기타"로 저장됐던 글이, 키워드 사전을 늘린 뒤 다음 크롤링에서 바로 제
    # 카테고리로 바뀝니다.
    for deal in deals:
        deal.category = ""
        normalize_deal(deal)
        if not deal.thumbnail:
            deal.thumbnail = thumbnail_for(deal.source, deal.native_id)

    total = len(deals)
    payload = {
        "updated_at": iso(now_kst()),
        "count": total,
        "sources": [{"name": r.name, "label": r.label, "count": r.count, "status": r.status}
                    for r in results],
        "deals": [d.to_dict() for d in deals],
    }
    (out_dir / MERGED_FILE).write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )

    ok = sum(1 for r in results if r.status == "ok")
    status = {
        "updated_at": iso(now_kst()),
        "total": total,
        "sources_total": len(results),
        "sources_ok": ok,
        "sources_failed": len(results) - ok,
        "sources": [r.to_status() for r in results],
    }
    (out_dir / STATUS_FILE).write_text(
        json.dumps(status, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return payload
