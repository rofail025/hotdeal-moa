"""키워드 웹 푸시 발송 로직 테스트 — run with:  python crawler/tests/test_notify_push.py

네트워크 없이 확인합니다:
  · 설정이 없으면 조용히 끝나는지(크롤러를 깨뜨리지 않는지)
  · 최근 글·안 끝난 글만 고르는지, 이미 보낸 딜은 빼는지
  · 키워드가 제목·쇼핑몰·카테고리에 부분 일치(대소문자 무시)하는지
  · 구독한 뒤에 올라온 글만 보내는지, 만료(410) 구독을 지우는지
  · 발송 기록을 남기고 오래된 기록을 정리하는지
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import notify_push as np  # noqa: E402

KST = timezone(timedelta(hours=9))
NOW = datetime.now(KST)

ENV_KEYS = ("SUPABASE_URL", "SUPABASE_SECRET_KEY", "VAPID_PUBLIC_KEY", "VAPID_PRIVATE_KEY", "VAPID_SUBJECT")


def iso(minutes_ago: float = 0) -> str:
    return (NOW - timedelta(minutes=minutes_ago)).isoformat(timespec="seconds")


def make_deal(deal_id: str, title: str, minutes_ago: float = 5, **kwargs) -> dict:
    deal = {
        "id": deal_id,
        "title": title,
        "url": f"https://example.test/{deal_id}",
        "mall": "쿠팡",
        "category": "디지털/PC",
        "price_text": "1,190,000원",
        "posted_at": iso(minutes_ago),
        "is_ended": False,
    }
    deal.update(kwargs)
    return deal


def make_sub(endpoint: str, keywords: list[str], created_minutes_ago: float = 120) -> dict:
    return {
        "id": endpoint.rsplit("/", 1)[-1],
        "endpoint": endpoint,
        "p256dh": "p256dh-key",
        "auth": "auth-key",
        "keywords": keywords,
        "created_at": iso(created_minutes_ago),
    }


class FakeSupabase:
    """Supabase 대신 쓰는 가짜 클라이언트. seed_* 에 넣어 둔 값을 돌려준다."""

    seed_sent: list[dict] = []
    seed_subscriptions: list[dict] = []
    last: "FakeSupabase | None" = None

    def __init__(self, url: str, key: str, session=None):
        self.url = url
        self.key = key
        self.sent_rows = list(FakeSupabase.seed_sent)
        self.subscriptions = list(FakeSupabase.seed_subscriptions)
        self.upserts: list[tuple[str, list[dict]]] = []
        self.deletes: list[tuple[str, dict]] = []
        FakeSupabase.last = self

    def select(self, table: str, select: str = "*", params=None):
        if table == "push_sent_deals":
            return list(self.sent_rows)
        if table == "push_subscriptions":
            return list(self.subscriptions)
        raise AssertionError(f"예상하지 못한 테이블: {table}")

    def upsert(self, table: str, rows: list[dict], on_conflict=None):
        self.upserts.append((table, rows))

    def delete(self, table: str, params: dict):
        self.deletes.append((table, params))


class env:
    """환경변수를 잠깐 바꾼다."""

    def __init__(self, values: dict[str, str] | None):
        self.values = values or {}

    def __enter__(self):
        self.saved = {key: os.environ.get(key) for key in ENV_KEYS}
        for key in ENV_KEYS:
            os.environ.pop(key, None)
        for key, value in self.values.items():
            os.environ[key] = value
        return self

    def __exit__(self, *exc):
        for key, value in self.saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        return False


def write_deals(deals: list[dict]) -> Path:
    path = Path(tempfile.mkdtemp(prefix="notify-test-")) / "deals.json"
    path.write_text(json.dumps({"count": len(deals), "deals": deals}, ensure_ascii=False), encoding="utf-8")
    return path


def main() -> int:
    checks: list[tuple[str, bool, str]] = []
    original_supabase = np.Supabase
    original_send = np.send_web_push
    np.Supabase = FakeSupabase

    try:
        # 1) 설정이 없으면 조용히 종료하고 아무것도 건드리지 않는다.
        FakeSupabase.last = None
        with env({}):
            code = np.main(["--deals", str(write_deals([]))])
        checks.append(("설정 없으면 조용히 종료", code == 0 and FakeSupabase.last is None, f"exit={code}"))

        # 2) 최근 글만, 끝난 글 빼고, 이미 보낸 딜 빼기
        deals = [
            make_deal("ppomppu-1", "[쿠팡] 맥북 에어 M2 119만원", 5),
            make_deal("ppomppu-2", "[쿠팡] 이미 끝난 딜", 5, is_ended=True),
            make_deal("ppomppu-3", "[쿠팡] 3시간 전 글", 180),
            make_deal("ppomppu-4", "[쿠팡] 이미 보낸 글", 3),
        ]
        picked = [d["id"] for d in np.pick_new_deals(deals, {"ppomppu-4"}, NOW, 60)]
        checks.append(("최근·미발송·안 끝난 글만 고름", picked == ["ppomppu-1"], str(picked)))

        # 3) 키워드 매칭
        macbook = make_deal("ppomppu-5", "맥북 에어 M2 119만원", 5)
        samsung = make_deal("ppomppu-6", "삼성 오디세이 모니터", 5, mall="G마켓")
        checks.append(("제목 부분 일치", np.match_keyword(["맥북"], macbook) == "맥북", "맥북"))
        checks.append(("대소문자 무시", np.match_keyword(["m2"], macbook) == "m2", "m2"))
        checks.append(("쇼핑몰로도 일치", np.match_keyword(["G마켓"], samsung) == "G마켓", "G마켓"))
        checks.append(("카테고리로도 일치", np.match_keyword(["디지털"], samsung) == "디지털", "디지털"))
        checks.append(("안 맞으면 None", np.match_keyword(["치킨"], macbook) is None, "치킨"))
        checks.append(("빈 키워드 무시", np.match_keyword(["", "  "], macbook) is None, "빈 값"))

        # 4) 알림 내용
        payload = np.make_payload(macbook)
        checks.append(("알림 제목 = 딜 제목", payload["title"] == macbook["title"], payload["title"]))
        checks.append(("본문에 쇼핑몰·카테고리·가격", all(x in payload["body"] for x in ("쿠팡", "디지털/PC", "1,190,000원")), payload["body"]))
        long_payload = np.make_payload(make_deal("x-1", "아" * 200))
        checks.append(("긴 제목 자르기", len(long_payload["title"]) <= np.TITLE_LIMIT, str(len(long_payload["title"]))))
        checks.append(("알림 클릭 url = 딜 원문", payload["url"] == macbook["url"], payload["url"]))

        # 5) 실제 흐름 — 구독 2개(맥북 / 엔진오일), 딜 3개 + 이미 보낸 딜 1개
        deals = [
            make_deal("ppomppu-10", "[쿠팡] 맥북 에어 M2 특가", 4),
            make_deal("ppomppu-11", "[쿠팡] 엔진오일 4L 2만원", 3),
            make_deal("ppomppu-12", "[쿠팡] 상관없는 딜", 2),
            make_deal("ppomppu-13", "[쿠팡] 맥북 이미 보낸 글", 4),
        ]
        FakeSupabase.seed_sent = [{"deal_id": "ppomppu-13"}]
        FakeSupabase.seed_subscriptions = [
            make_sub("https://push.test/ok", ["맥북"]),
            make_sub("https://push.test/expired", ["엔진오일"]),
        ]
        sent: list[tuple[str, str]] = []

        def stable_send(sub, payload, private_key, subject):  # noqa: ANN001
            sent.append((sub["endpoint"], payload["title"]))
            return "gone" if "expired" in sub["endpoint"] else "ok"

        np.send_web_push = stable_send
        with env({
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_SECRET_KEY": "sb_secret_test",
            "VAPID_PUBLIC_KEY": "public-key",
            "VAPID_PRIVATE_KEY": "private-key",
        }):
            FakeSupabase.last = None
            code = np.main(["--deals", str(write_deals(deals))])
        client = FakeSupabase.last
        assert client is not None

        sent_endpoints = [endpoint for endpoint, _ in sent]
        sent_titles = [title for _, title in sent]
        checks.append(("정상 종료", code == 0, f"exit={code}"))
        checks.append(("키워드 맞는 기기에만 발송", sorted(sent_endpoints) == ["https://push.test/expired", "https://push.test/ok"], str(sent_endpoints)))
        checks.append((
            "키워드에 맞는 딜만 발송",
            len(sent_titles) == 2
            and any("맥북" in title for title in sent_titles)
            and any("엔진오일" in title for title in sent_titles)
            and not any("상관없는" in title for title in sent_titles),
            str(sent_titles),
        ))

        sent_rows = [row for table, rows in client.upserts if table == "push_sent_deals" for row in rows]
        sent_ids = sorted(row["deal_id"] for row in sent_rows)
        checks.append(("발송한 딜만 기록", sent_ids == ["ppomppu-10", "ppomppu-11"], str(sent_ids)))
        checks.append(("이미 보낸 딜은 다시 안 보냄", "ppomppu-13" not in sent_ids, str(sent_ids)))

        deleted_subs = [params["endpoint"] for table, params in client.deletes if table == "push_subscriptions"]
        checks.append(("만료(410) 구독 삭제", deleted_subs == ["eq.https://push.test/expired"], str(deleted_subs)))

        cleanup_deletes = [params for table, params in client.deletes if table == "push_sent_deals"]
        checks.append((
            "오래된 기록 정리",
            bool(cleanup_deletes) and any(str(params.get("sent_at", "")).startswith("lt.") for params in cleanup_deletes),
            str(cleanup_deletes),
        ))

        # 6) 구독한 뒤에 올라온 글만 보낸다 (켜자마자 지난 글이 쏟아지지 않게)
        FakeSupabase.seed_sent = []
        FakeSupabase.seed_subscriptions = [make_sub("https://push.test/new", ["맥북"], created_minutes_ago=1)]
        late_sent: list[str] = []

        def tracking_send(sub, payload, private_key, subject):  # noqa: ANN001
            late_sent.append(sub["endpoint"])
            return "ok"

        np.send_web_push = tracking_send
        with env({
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_SECRET_KEY": "sb_secret_test",
            "VAPID_PUBLIC_KEY": "public-key",
            "VAPID_PRIVATE_KEY": "private-key",
        }):
            np.main(["--deals", str(write_deals([make_deal("ppomppu-20", "[쿠팡] 맥북 에어 M2 특가", 30)]))])
        checks.append(("구독 전에 올라온 글은 안 보냄", late_sent == [], str(late_sent)))

        # 7) 테이블이 없으면(DB 준비 전) 0 이 아닌 코드로 알린다 — 워크플로에서는 continue-on-error
        class BrokenSupabase(FakeSupabase):
            def select(self, table, select="*", params=None):
                raise RuntimeError("Could not find the table 'public.push_sent_deals'")

        np.Supabase = BrokenSupabase
        with env({
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_SECRET_KEY": "sb_secret_test",
            "VAPID_PUBLIC_KEY": "public-key",
            "VAPID_PRIVATE_KEY": "private-key",
        }):
            broken_code = np.main(["--deals", str(write_deals([]))])
        checks.append(("테이블 없음 → 실패 코드", broken_code == 1, f"exit={broken_code}"))

        # 8) 설정이 비어 있으면(값이 공백) 역시 조용히 종료
        with env({"SUPABASE_URL": "   ", "SUPABASE_SECRET_KEY": "", "VAPID_PUBLIC_KEY": "", "VAPID_PRIVATE_KEY": ""}):
            blank_code = np.main(["--deals", str(write_deals([]))])
        checks.append(("빈 설정도 조용히 종료", blank_code == 0, f"exit={blank_code}"))
    finally:
        np.Supabase = original_supabase
        np.send_web_push = original_send

    failed = 0
    for label, ok, detail in checks:
        failed += 0 if ok else 1
        print(f"{'✅' if ok else '❌'} {label}: {detail}")
    print(f"\n{len(checks) - failed}/{len(checks)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
