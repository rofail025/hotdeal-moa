"""Normalization unit tests — run with:  python crawler/tests/test_normalize.py

No test framework needed; exits non-zero on failure so it can run in CI.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hotdeal_crawler.normalize import (  # noqa: E402
    canonical_mall, detect_category, detect_mall, parse_price, parse_when,
)

CASES = []


def check(label, got, want):
    CASES.append((label, got, want))


# --- price -----------------------------------------------------------------
check("콤마 가격", parse_price("[G마켓] 초코파이 1,170,870원/무료")[:2], ("1,170,870원", 1170870))
check("원 표기 없음 4자리+", parse_price("종근당 멀티비타민 7200원")[:2], ("7200원", 7200))
check("만원 표기", parse_price("1.5만원 특가")[:2], ("1.5만원", 15000))
check("원화 기호", parse_price("￦10,290")[:2], ("￦10,290", 10290))
check("달러는 원화 환산 안 함", parse_price("에어팟 프로 $149.00")[1:], (None, "USD"))
check("가격 없음", parse_price("그냥 게시글입니다")[:2], (None, None))

# --- mall ------------------------------------------------------------------
check("대괄호 쇼핑몰", detect_mall("[지마켓] 삼성 모니터"), "G마켓")
check("영문/표기 흔들림", detect_mall("[SSG] 구론산 30입"), "SSG")
check("알리 축약", canonical_mall("알리", "오리코 허브"), "알리익스프레스")
check("톡딜 → 카카오", canonical_mall("카카오", "톡딜 청소기"), "카카오쇼핑")
check("모르는 몰은 기타", canonical_mall("하림몰", "치킨너겟"), "기타")

# --- category --------------------------------------------------------------
check("식품", detect_category("포기김치 국내산 김장 김치 4kg"), "식품")
check("생활용품", detect_category("3겹 화장지 30롤 2팩"), "생활용품")
check("PC", detect_category("오리코 4포트 USB 3.0 허브"), "PC")
check("게임", detect_category("[스팀] Hollow Knight 할인"), "게임")
check("의류", detect_category("리복 클럽 C 85 스니커즈"), "의류")
check("원본 카테고리 우선", detect_category("사과 5kg", "가전/TV"), "가전")
check("원본이 기타면 제목으로", detect_category("3겹 화장지 30롤", "기타"), "생활용품")

# --- time ------------------------------------------------------------------
ref = datetime(2026, 12, 9, 21, 0, 0)
check("상대 시간", parse_when("22분 전", ref), datetime(2026, 12, 9, 20, 38))
check("날짜+시각", parse_when("2026-12-03 17:20:44"), datetime(2026, 12, 3, 17, 20, 44))
check("점 표기", parse_when("2026.12.04"), datetime(2026, 12, 4, 0, 0))
check("시각만", parse_when("20:32", ref), datetime(2026, 12, 9, 20, 32))
check("RSS 형식", parse_when("Wed, 09 Dec 2026 11:40:02 GMT"), datetime(2026, 12, 9, 20, 40, 2))
check("ISO Z", parse_when("2026-12-09T11:45:25.000Z"), datetime(2026, 12, 9, 20, 45, 25))
check("어제 시각", parse_when("어제 23:10", ref), datetime(2026, 12, 8, 23, 10))
check("월-일 시각", parse_when("12-08 19:05", ref), datetime(2026, 12, 8, 19, 5))
check("월/일 시각", parse_when("12/08 19:05", ref), datetime(2026, 12, 8, 19, 5))

# --- 시간대 독립 -------------------------------------------------------------
# CI(GitHub Actions)는 UTC, 로컬은 KST에서 돌기 때문에 ref 를 생략했을 때의
# 기준 시각이 호스트 시간대에 끌려가면 “4분 전” 글이 9시간 전으로,
# “00:34” 글이 하루 전으로 밀린다.
from datetime import timedelta, timezone  # noqa: E402

KST_TZ = timezone(timedelta(hours=9))
now_kst = datetime.now(KST_TZ).replace(tzinfo=None)

rel = parse_when("4 분 전")
want_rel = now_kst - timedelta(minutes=4)
CASES.append(("ref 생략 시 상대시간은 KST 기준",
              "ok" if rel and abs((rel - want_rel).total_seconds()) <= 90 else rel, "ok"))

clock_only = parse_when("00:34")
want_clock = now_kst.replace(hour=0, minute=34, second=0, microsecond=0)
CASES.append(("ref 생략 시 HH:MM 은 오늘(KST)", clock_only, want_clock))

failed = 0
for label, got, want in CASES:
    ok = got == want
    if not ok:
        failed += 1
    print(f"{'✅' if ok else '❌'} {label}: {got!r}" + ("" if ok else f"  (기대: {want!r})"))

print(f"\n{len(CASES) - failed}/{len(CASES)} 통과")
raise SystemExit(1 if failed else 0)
