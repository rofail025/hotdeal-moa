#!/usr/bin/env python3
"""키워드 웹 푸시 발송 스크립트.

크롤러(``python crawler/run.py``)가 ``data/deals.json`` 을 갱신한 **뒤에** 한 번 더
실행하면, 사용자가 사이트에서 등록한 키워드에 맞는 새 딜을 각 기기로 보내 줍니다.

    python crawler/notify_push.py              # 실제 발송
    python crawler/notify_push.py --dry-run    # 누구에게 무엇을 보낼지 미리보기

필요한 환경변수 (하나라도 없으면 **조용히 종료**하고 크롤러 실행을 방해하지 않음):

    SUPABASE_URL          https://<project-ref>.supabase.co
    SUPABASE_SECRET_KEY   sb_secret_...   (service_role — RLS 우회, 절대 공개 금지)
    VAPID_PUBLIC_KEY      공개키 (프론트엔드 코드에 들어 있는 값과 같아야 함)
    VAPID_PRIVATE_KEY     개인키 (GitHub Actions Secrets 에만)
    VAPID_SUBJECT         선택 · 기본값 mailto:rofail025@gmail.com
    PUSH_WINDOW_MINUTES   선택 · "최근 몇 분 안에 올라온 글"인지 (기본 60)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DEALS = ROOT / "data" / "deals.json"

KST = timezone(timedelta(hours=9))

DEFAULT_WINDOW_MINUTES = 60      # 이 시간 안에 올라온 딜만 알린다
MAX_PER_RUN = 5                  # 구독 1개당 한 번에 보내는 알림 수 상한
SENT_RETENTION_DAYS = 7          # 발송 기록 보관 기간
SUBSCRIBER_GRACE_SECONDS = 60    # 구독 직전에 올라온 글도 받을 수 있게 주는 여유
TITLE_LIMIT = 80
PAGE_SIZE = 1000                 # PostgREST 응답 최대 행 수

REQUIRED_ENV = ("SUPABASE_URL", "SUPABASE_SECRET_KEY", "VAPID_PUBLIC_KEY", "VAPID_PRIVATE_KEY")


def log(message: str) -> None:
    print(message, flush=True)


# ──────────────────────────────────────────────────────────────
#  설정
# ──────────────────────────────────────────────────────────────
def load_config() -> Optional[dict[str, str]]:
    """환경변수를 읽는다. 하나라도 비어 있으면 None (→ 조용히 종료)."""
    values = {name: (os.environ.get(name) or "").strip() for name in REQUIRED_ENV}
    missing = [name for name in REQUIRED_ENV if not values[name]]
    if missing:
        log(f"· 푸시 알림 건너뜀 — 설정이 없습니다: {', '.join(missing)}")
        return None
    values["SUPABASE_URL"] = values["SUPABASE_URL"].rstrip("/")
    values["VAPID_SUBJECT"] = (os.environ.get("VAPID_SUBJECT") or "").strip() or "mailto:rofail025@gmail.com"
    try:
        values["PUSH_WINDOW_MINUTES"] = str(int(os.environ.get("PUSH_WINDOW_MINUTES") or DEFAULT_WINDOW_MINUTES))
    except ValueError:
        values["PUSH_WINDOW_MINUTES"] = str(DEFAULT_WINDOW_MINUTES)
    return values


# ──────────────────────────────────────────────────────────────
#  Supabase REST (PostgREST) 최소 클라이언트
# ──────────────────────────────────────────────────────────────
class Supabase:
    """service_role 키로만 쓰는 아주 작은 REST 클라이언트."""

    def __init__(self, url: str, key: str, session: Any = None):
        self.base = f"{url}/rest/v1"
        self.key = key
        if session is None:
            import requests  # pywebpush 가 함께 설치한다

            session = requests.Session()
        self.session = session

    def _headers(self, extra: Optional[dict[str, str]] = None) -> dict[str, str]:
        headers = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
        }
        if extra:
            headers.update(extra)
        return headers

    def select(self, table: str, select: str = "*", params: Optional[dict[str, str]] = None) -> list[dict]:
        """테이블 전체를 PAGE_SIZE 단위로 끝까지 읽는다."""
        rows: list[dict] = []
        offset = 0
        while True:
            query = {"select": select, "limit": str(PAGE_SIZE), "offset": str(offset)}
            if params:
                query.update(params)
            res = self.session.get(
                f"{self.base}/{table}",
                headers=self._headers(),
                params=query,
                timeout=30,
            )
            res.raise_for_status()
            page = res.json()
            if not isinstance(page, list):
                raise ValueError(f"{table} 응답이 목록이 아닙니다: {page!r}")
            rows.extend(page)
            if len(page) < PAGE_SIZE:
                return rows
            offset += PAGE_SIZE

    def upsert(self, table: str, rows: list[dict], on_conflict: Optional[str] = None) -> None:
        if not rows:
            return
        params = {"on_conflict": on_conflict} if on_conflict else None
        res = self.session.post(
            f"{self.base}/{table}",
            headers=self._headers({"Prefer": "resolution=merge-duplicates,return=minimal"}),
            params=params,
            data=json.dumps(rows, ensure_ascii=False).encode("utf-8"),
            timeout=30,
        )
        res.raise_for_status()

    def delete(self, table: str, params: dict[str, str]) -> None:
        res = self.session.delete(
            f"{self.base}/{table}",
            headers=self._headers({"Prefer": "return=minimal"}),
            params=params,
            timeout=30,
        )
        res.raise_for_status()


# ──────────────────────────────────────────────────────────────
#  딜 고르기 · 키워드 맞추기
# ──────────────────────────────────────────────────────────────
def parse_time(value: Any) -> Optional[datetime]:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=KST)
    return parsed


def load_deals(path: Path) -> list[dict]:
    if not path.exists():
        log(f"· deals.json 이 없습니다: {path}")
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        log(f"· deals.json 을 읽지 못했습니다: {exc}")
        return []
    deals = payload.get("deals") if isinstance(payload, dict) else None
    return deals if isinstance(deals, list) else []


def pick_new_deals(
    deals: list[dict],
    sent_ids: set[str],
    now: datetime,
    window_minutes: int,
) -> list[dict]:
    """아직 안 보낸, 최근 window_minutes 안에 올라왔고 끝나지 않은 딜."""
    cutoff = now - timedelta(minutes=window_minutes)
    picked: list[dict] = []
    for deal in deals:
        deal_id = str(deal.get("id") or "")
        if not deal_id or deal_id in sent_ids:
            continue
        if deal.get("is_ended"):
            continue
        posted = parse_time(deal.get("posted_at")) or parse_time(deal.get("crawled_at"))
        if posted is None or posted < cutoff:
            continue
        picked.append(deal)
    # 오래된 것부터 차례대로 알린다.
    picked.sort(key=lambda d: parse_time(d.get("posted_at")) or now)
    return picked


def match_keyword(keywords: list[str], deal: dict) -> Optional[str]:
    """딜의 제목·쇼핑몰·카테고리에 키워드가 들어 있는지 (대소문자 무시, 부분 일치)."""
    haystack = " ".join(
        str(deal.get(field) or "") for field in ("title", "mall", "category")
    ).lower()
    if not haystack.strip():
        return None
    for keyword in keywords or []:
        word = str(keyword or "").strip().lower()
        if word and word in haystack:
            return keyword
    return None


def make_payload(deal: dict) -> dict:
    title = str(deal.get("title") or "새 핫딜").strip()
    if len(title) > TITLE_LIMIT:
        title = title[: TITLE_LIMIT - 1].rstrip() + "…"
    bits = [str(deal.get(field) or "").strip() for field in ("mall", "category", "price_text")]
    body = " · ".join(bit for bit in bits if bit) or "핫딜통에서 새 딜을 확인해 보세요."
    return {
        "title": title,
        "body": body,
        "url": str(deal.get("url") or "/"),
        "icon": "/icon-192.png",
        "tag": str(deal.get("id") or deal.get("url") or title),
    }


# ──────────────────────────────────────────────────────────────
#  발송
# ──────────────────────────────────────────────────────────────
def send_web_push(subscription: dict, payload: dict, private_key: str, subject: str) -> str:
    """한 기기로 발송. 'ok' | 'gone'(만료) | 'error' 를 돌려준다."""
    from pywebpush import WebPushException, webpush

    info = {
        "endpoint": subscription.get("endpoint"),
        "keys": {"p256dh": subscription.get("p256dh"), "auth": subscription.get("auth")},
    }
    try:
        webpush(
            subscription_info=info,
            data=json.dumps(payload, ensure_ascii=False),
            vapid_private_key=private_key,
            vapid_claims={"sub": subject},
            timeout=20,
        )
        return "ok"
    except WebPushException as exc:
        status = getattr(getattr(exc, "response", None), "status_code", None)
        if status in (404, 410):
            return "gone"
        log(f"    ! 발송 실패 ({status or 'no response'}): {exc}")
        return "error"
    except Exception as exc:  # noqa: BLE001 — 한 기기 실패로 전체를 멈추지 않는다
        log(f"    ! 발송 예외: {type(exc).__name__}: {exc}")
        return "error"


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="핫딜 키워드 웹 푸시 발송")
    parser.add_argument("--deals", default=str(DEFAULT_DEALS), help="deals.json 경로")
    parser.add_argument("--dry-run", action="store_true", help="발송하지 않고 미리보기만")
    parser.add_argument("--window-minutes", type=int, default=None, help="최근 몇 분 글까지 볼지")
    parser.add_argument("--limit", type=int, default=MAX_PER_RUN, help="구독 1개당 발송 상한")
    args = parser.parse_args(argv)

    config = load_config()
    if config is None:
        return 0  # 설정이 없으면 크롤러를 방해하지 않고 조용히 끝난다.

    window = args.window_minutes or int(config["PUSH_WINDOW_MINUTES"])
    now = datetime.now(KST)
    deals_path = Path(args.deals)

    log(f"· 키워드 푸시: 최근 {window}분 딜 확인 ({deals_path})")

    try:
        client = Supabase(config["SUPABASE_URL"], config["SUPABASE_SECRET_KEY"])
    except Exception as exc:  # noqa: BLE001
        log(f"· Supabase 연결 준비 실패: {exc}")
        return 1

    try:
        sent_rows = client.select("push_sent_deals", select="deal_id")
        subscriptions = client.select(
            "push_subscriptions",
            select="id,endpoint,p256dh,auth,keywords,created_at",
        )
    except Exception as exc:  # noqa: BLE001
        log(f"· 테이블을 읽지 못했습니다(아직 SQL 을 실행하지 않았을 수 있어요): {exc}")
        return 1

    sent_ids = {str(row.get("deal_id")) for row in sent_rows if row.get("deal_id")}
    deals = load_deals(deals_path)
    candidates = pick_new_deals(deals, sent_ids, now, window)

    log(f"· 구독 {len(subscriptions)}개 · 새 딜 {len(candidates)}개 · 이미 보낸 딜 {len(sent_ids)}개")

    if not candidates or not subscriptions:
        cleanup(client, now)
        log("· 보낼 알림이 없습니다.")
        return 0

    private_key = config["VAPID_PRIVATE_KEY"]
    subject = config["VAPID_SUBJECT"]

    handled: list[str] = []
    expired_endpoints: list[str] = []
    sent_count = 0
    skipped_by_cap = 0
    per_sub_sent: dict[str, int] = {}
    cap = max(1, args.limit)

    for deal in candidates:
        payload = make_payload(deal)
        matched_any = False

        for sub in subscriptions:
            sub_key = str(sub.get("id") or sub.get("endpoint") or "")
            if per_sub_sent.get(sub_key, 0) >= cap:
                skipped_by_cap += 1
                continue
            word = match_keyword(sub.get("keywords") or [], deal)
            if not word:
                continue

            # 구독 전에 올라온 글은 보내지 않는다(켜자마자 지난 글이 쏟아지지 않도록).
            created = parse_time(sub.get("created_at"))
            posted = parse_time(deal.get("posted_at")) or now
            if created is not None and posted < created - timedelta(seconds=SUBSCRIBER_GRACE_SECONDS):
                continue

            matched_any = True
            per_sub_sent[sub_key] = per_sub_sent.get(sub_key, 0) + 1

            if args.dry_run:
                log(f"  [dry] '{word}' → {sub.get('endpoint', '')[:48]}… : {payload['title']}")
                continue

            result = send_web_push(sub, payload, private_key, subject)
            if result == "ok":
                sent_count += 1
            elif result == "gone":
                expired_endpoints.append(str(sub.get("endpoint") or ""))

        if matched_any and not args.dry_run:
            handled.append(str(deal.get("id")))
        elif matched_any and args.dry_run:
            log(f"  [dry] 딜 매칭: {deal.get('title')}")

    if args.dry_run:
        log(f"· 미리보기 끝 — 발송 {sent_count}건(실제 발송 없음), 상한 초과 {skipped_by_cap}건")
        return 0

    if handled:
        try:
            client.upsert("push_sent_deals", [{"deal_id": deal_id} for deal_id in handled])
        except Exception as exc:  # noqa: BLE001
            log(f"· 발송 기록 저장 실패(다음 실행에서 중복될 수 있음): {exc}")

    for endpoint in dict.fromkeys(expired_endpoints):
        try:
            client.delete("push_subscriptions", {"endpoint": f"eq.{endpoint}"})
        except Exception as exc:  # noqa: BLE001
            log(f"· 만료 구독 삭제 실패: {exc}")

    cleanup(client, now)

    log(
        f"· 발송 {sent_count}건 · 만료 구독 정리 {len(set(expired_endpoints))}개 "
        f"· 기록 {len(handled)}건 · 상한 초과 {skipped_by_cap}건"
    )
    return 0


def cleanup(client: Supabase, now: datetime) -> None:
    """7일 넘은 발송 기록을 지운다."""
    cutoff = (now - timedelta(days=SENT_RETENTION_DAYS)).isoformat(timespec="seconds")
    try:
        client.delete("push_sent_deals", {"sent_at": f"lt.{cutoff}"})
    except Exception as exc:  # noqa: BLE001
        log(f"· 오래된 발송 기록 정리 실패: {exc}")


if __name__ == "__main__":
    sys.exit(main())
