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
from .normalize import (
    canonical_mall, detect_category, detect_ended, is_ad_title, is_non_deal_post,
    parse_price,
)
from .sources import all_sources, get_sources, thumbnail_for

# 잡담·뉴스·홍보 글이 섞이는 커뮤니티.  가격·할인 표지가 없는 잡글은 버립니다.
_NOISE_SOURCES = {"dcinside", "ppomppu", "ppomppu_phone"}

MERGED_FILE = "deals.json"
STATUS_FILE = "status.json"

# 보관 상한(최신순). 1,500개(약 0.9MB)에서 3,000개(약 1.8MB)로 늘렸습니다.
# (실제 수집·커밋은 rofail025/hotdeal-data 저장소가 합니다 — 이 파일은 사본)
DEFAULT_CAP = 3000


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
    # 끝난 딜 표시는 매번 지금 제목 기준으로 다시 판단합니다.  그래야 오탐을
    # 고친 뒤 다음 크롤링에서 바로 풀리고, 이월된 예전 글도 함께 정리됩니다.
    if detect_ended(deal.title, deal.raw_category):
        deal.is_ended = True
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


def _previous_times(previous: list[dict]) -> dict[str, datetime]:
    """이전 deals.json 의 글 id·url → posted_at."""
    out: dict[str, datetime] = {}
    tz = now_kst().tzinfo
    for raw in previous:
        raw_time = raw.get("posted_at")
        if not raw_time:
            continue
        try:
            dt = datetime.fromisoformat(raw_time)
        except ValueError:
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=tz)
        naive = dt.astimezone(tz).replace(tzinfo=None)
        for key in (raw.get("url"), raw.get("id")):
            if key:
                out.setdefault(key, naive)
    return out


def _lower_stale_list_times(merged: list[Deal]) -> int:
    """목록에서 밀려난 오늘짜 어미새 /os 글도 자정(00:00)에만 머무르지 않게 합니다.

    오늘 잡힌 /os 글 중 가장 이른 시각보다 1초씩 앞에 두어, 목록에 보이는 글들의
    아래(오늘인 것은 유지)에 차례대로 놓입니다.
    """
    today = now_kst().date()
    os_today = [d for d in merged
                if d.source == "eomisae" and "/os/" in d.url
                and d.posted_at is not None and d.posted_at.date() == today]
    known = [d.posted_at for d in os_today
             if (d.posted_at.hour, d.posted_at.minute, d.posted_at.second) != (0, 0, 0)]
    if not known:
        return 0
    floor = min(known)
    stale = [d for d in os_today
             if (d.posted_at.hour, d.posted_at.minute, d.posted_at.second) == (0, 0, 0)]
    for i, deal in enumerate(stale):
        deal.posted_at = floor - timedelta(seconds=i + 1)
    return len(stale)


def _preserve_list_times(deals: list[Deal], previous: list[dict]) -> int:
    """어미새 패션정보(/os) 처럼 목록이 날짜만 주는 글의 작성시각을 지켜 줍니다.

    그런 글은 다시 긁을 때마다 "지금"으로 시각이 밀려 생길 때마다 맨 위로
    올라옵니다.  한 번 정해 둔 시각이 있으면 그대로 쓰고, 예전에 자정(00:00)으로만
    저장된 글은 이번에 새로 잡은 시각으로 한 번만 올려 줍니다.
    """
    if not deals:
        return 0
    known = _previous_times(previous)
    kept = 0
    for deal in deals:
        if deal.source != "eomisae" or "/os/" not in deal.url or not deal.posted_at:
            continue
        old = known.get(deal.url) or known.get(deal.id)
        if old is None or old.date() != deal.posted_at.date():
            continue
        if (old.hour, old.minute, old.second) == (0, 0, 0):
            continue        # 날짜만 있던 예전 값 → 이번에 잡은 시각으로
        if old != deal.posted_at:
            deal.posted_at = old
            kept += 1
    return kept


def merge_with_previous(deals: list[Deal], previous: list[dict],
                        keep_hours: Optional[int] = None, cap: int = DEFAULT_CAP,
                        allowed_sources: Optional[set[str]] = None) -> list[Deal]:
    """Keep older posts that fell off the front page, so the list stays full.

    The carry-over is limited by ``cap`` alone (newest first); a post is not
    dropped just because it is old.  ``keep_hours`` is only an optional safety
    net: leave it ``None`` (the default) to keep everything within ``cap``.

    ``allowed_sources`` limits the carry-over to sources that are still
    registered, so a community removed from the crawler disappears from the
    site on the next run instead of lingering.
    """
    cutoff = now_kst() - timedelta(hours=keep_hours) if keep_hours else None
    _preserve_list_times(deals, previous)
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
        if cutoff is not None and posted is not None and posted < cutoff:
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
                # 인기 피드가 잠깐 막혀도 모아 둔 인기글이 사라지지 않도록
                # 이월된 글의 인기 표시는 유지합니다(최신순 상한으로 서서히 빠짐).
                is_popular=bool(raw.get("is_popular")),
                # 제목에 없는 종료 표기(원본 상태로 판단한 경우)를 위해 유지합니다.
                is_ended=bool(raw.get("is_ended")),
            )
        except KeyError:
            continue
        extra.append(deal)

    merged = deals + extra[: max(0, cap - len(deals))]
    _lower_stale_list_times(merged)
    merged.sort(key=lambda d: (d.posted_at is not None, d.posted_at or datetime.min), reverse=True)
    return merged[:cap]


def write_outputs(
    results: list[SourceResult],
    out_dir: Path,
    merge: bool = True,
    cap: int = DEFAULT_CAP,
    keep_hours: Optional[int] = None,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    deals: list[Deal] = []
    for res in results:
        deals.extend(res.deals)

    if merge:
        previous = _load_previous(out_dir / MERGED_FILE)
        deals = merge_with_previous(deals, previous, keep_hours=keep_hours, cap=cap,
                                    allowed_sources={cls.key for cls in all_sources()})

    # 이월된 딜을 포함해 전부 지금의 분류기로 다시 분류합니다.  그래야 예전에
    # "기타"로 저장됐던 글이, 키워드 사전을 늘린 뒤 다음 크롤링에서 바로 제
    # 카테고리로 바뀝니다.
    dropped_junk = 0
    dropped_ads = 0
    final: list[Deal] = []
    for deal in deals:
        deal.category = ""
        deal.is_ended = False        # 제목 기준으로 다시 판단
        normalize_deal(deal)
        # 예전에 그냥 쌓여 있던 잡글도 여기서 함께 정리합니다(크롤러 규칙을
        # 고쳐도 이월분은 다시 긁지 않으므로).
        if deal.source in _NOISE_SOURCES and is_non_deal_post(deal.title, deal.price_num):
            dropped_junk += 1
            continue
        # 어미새 목록에 끼어든 광고 줄(`list_ad_link`)도 이월분까지 걷어냅니다.
        if deal.source == "eomisae" and is_ad_title(deal.title):
            dropped_ads += 1
            continue
        if not deal.thumbnail:
            deal.thumbnail = thumbnail_for(deal.source, deal.native_id)
        final.append(deal)
    deals = final
    if dropped_junk:
        print(f"  · 잡담·뉴스·홍보 글 {dropped_junk}개 정리", flush=True)
    if dropped_ads:
        print(f"  · 어미새 광고 글 {dropped_ads}개 제거", flush=True)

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
