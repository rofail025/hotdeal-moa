"""Normalization unit tests — run with:  python crawler/tests/test_normalize.py

No test framework needed; exits non-zero on failure so it can run in CI.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hotdeal_crawler.normalize import (  # noqa: E402
    CATEGORIES, canonical_mall, detect_category, detect_mall, is_ad_title, is_non_deal_post,
    parse_price, parse_when,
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
check("생활/주방", detect_category("3겹 화장지 30롤 2팩"), "생활/주방")
check("디지털/PC", detect_category("오리코 4포트 USB 3.0 허브"), "디지털/PC")
check("게임 → 디지털/PC", detect_category("[스팀] Hollow Knight 할인"), "디지털/PC")
check("신발/잡화", detect_category("리복 클럽 C 85 스니커즈"), "신발/잡화")
check("원본 카테고리 우선", detect_category("사과 5kg", "가전/TV"), "가전제품")
check("원본이 기타면 제목으로", detect_category("3겹 화장지 30롤", "기타"), "생활/주방")
# 게시판 말머리(뽐뿌·루리웹·아카라이브 등)가 우리 카테고리로 옮겨지는지
check("뽐뿌 식품/건강", detect_category("오색칠콩&국산콩두유 40팩", "식품/건강"), "식품")
check("뽐뿌 컴퓨터", detect_category("RTX 3060 그래픽카드", "컴퓨터"), "디지털/PC")
check("뽐뿌 디지털", detect_category("갤럭시 버즈3", "디지털"), "디지털/PC")
check("뽐뿌 가전/가구", detect_category("스탠바이미2", "가전/가구"), "가전제품")
check("뽐뿌 의류/잡화 + 신발", detect_category("TSA 하드캐리어", "의류/잡화"), "신발/잡화")
check("뽐뿌 의류/잡화 + 옷", detect_category("기모 트레이닝 팬츠", "의류/잡화"), "의류")
check("루리웹 음식", detect_category("그냥 글", "음식"), "식품")
check("루리웹 게임S/W", detect_category("그냥 글", "게임S/W"), "디지털/PC")
check("아카라이브 SW/게임", detect_category("그냥 글", "SW/게임"), "디지털/PC")
check("아카라이브 전자제품", detect_category("그냥 글", "전자제품"), "가전제품")
check("개드립 전자", detect_category("그냥 글", "전자"), "가전제품")
check("개드립 생활용품", detect_category("그냥 글", "생활용품"), "생활/주방")
check("개드립 상품권", detect_category("그냥 글", "상품권/쿠폰"), "도서/티켓")
check("모르는 말머리는 제목으로", detect_category("포기김치 4kg", "취미용품"), "식품")
# --- 알뜰폰 ------------------------------------------------------------------
# 요금제·유심·번호이동 글은 알뜰폰, 기기 자체 딜은 디지털/PC 에 남아야 합니다.
check("알뜰폰 요금제", detect_category("[모요] 0원 요금제 11GB+ 무제한"), "알뜰폰")
check("알뜰폰 유심", detect_category("세븐모바일 유심 100원 특가"), "알뜰폰")
check("알뜰폰 eSIM", detect_category("해외 eSIM 30일 1만원"), "알뜰폰")
check("알뜰폰 브랜드", detect_category("KT M모바일 7GB+ 3,300원"), "알뜰폰")
check("알뜰폰 번호이동", detect_category("번호이동 3만원 페이백"), "알뜰폰")
check("알뜰폰 말머리", detect_category("그냥 글", "요금제"), "알뜰폰")
check("휴대폰 말머리 + 요금제 제목", detect_category("휴대폰 요금제 50% 할인", "휴대폰"), "알뜰폰")
check("자급제 폰은 디지털/PC", detect_category("갤럭시 S26 자급제 0원", "휴대폰"), "디지털/PC")
check("기기 시세표는 디지털/PC", detect_category("[KT] S25 기변 -7.5만", "휴대폰"), "디지털/PC")
check("넷플릭스 요금제는 알뜰폰 아님", detect_category("넷플릭스 요금제 인상 안내"), "기타")
check("알뜰폰은 저장 분류에 포함", "알뜰폰" in CATEGORIES, True)
# 제목 키워드 보강 — 예전에 `기타`로 빠지던 실제 게시글들
for title, want in [
    ("쿠팡) 에이원 스테이크 소스 3490원", "식품"),
    ("풀무원 국내산 콩 생나또 8개입", "식품"),
    ("맛꾼 메추리알 장조림 1kg", "식품"),
    ("크라운산도 딸기 161g 2개", "식품"),
    ("정관장 아이패스 에너지샷 2병", "식품"),
    ("밀키스 제로 250ml 30캔", "식품"),
    ("하루온 군인 해병 포켓용 핫팩 30개", "생활/주방"),
    ("[PSN] PS 2026 연말정산 PSN 아바타 (무료)", "디지털/PC"),
    ("(에픽 스토어) Strange Antiquities 무료", "디지털/PC"),
    ("[WearOS] SamWatch Simple Zeta 2024 일시 무료", "디지털/PC"),
    ("[iOS] YouPlay 평생 IAP 일시 무료", "디지털/PC"),
    ("[지마켓]Colorful RTX 3060 12GB", "디지털/PC"),
    ("갤럭시 버즈3 FE 발매 98,990원", "가전제품"),
    ("[끌올] 아마존 에어팟 프로 3 ($149.00)", "가전제품"),
    ("무탠다드 캐시미어 발마칸 블랙", "의류"),
    ("[G마켓] 금고형 TSA 하드캐리어", "신발/잡화"),
    ("하기스 네이처+맥스드라이 밴드/팬티 2박스", "유아동/반려"),
    ("쿠팡) 캐치티니핑 쥬얼스타폰 87710원", "유아동/반려"),
    ("다이소) 강아지 드레스 5,000", "유아동/반려"),
    ("네이버) 따봉베베 매직샌드 모래놀이 세트 유아", "유아동/반려"),
    ("구글기프트카드 5만원/10만원권", "도서/티켓"),
    ("다이소 날개형 독서대 3000원", "도서/티켓"),
    ("카카오페이) CGV 2D 8천원 쿠폰", "도서/티켓"),
    ("AHC 마스터즈 에어리치 선스틱 14g", "뷰티/미용"),
    ("비욘드 토탈 리커버리 크리미 바디워시", "뷰티/미용"),
    ("아로마티카 제스티 핸드 솝 300ml", "뷰티/미용"),
    ("포트메리온 보타닉가든 라자냐 접시", "생활/주방"),
    ("하겐다즈 파인트 3개 골라담기", "식품"),
    ("이마트 천안점) 인스탁스 미니 리플레이", "디지털/PC"),
    # 여행·숙박·공연 티켓은 도서/티켓
    ("제주항공 특가항공권 오사카 왕복 9.9만", "도서/티켓"),
    ("티웨이 김포-제주 편도 19,900원", "도서/티켓"),
    ("오사카 난바 호텔 1박 8만원", "도서/티켓"),
    ("에버랜드 자유이용권 입장권 3만", "도서/티켓"),
    ("뮤지컬 캣츠 R석 예매 오픈", "도서/티켓"),
    # 가전 누락 보강
    ("삼성전자 Bespoke 905L AI 4도어 940,380원", "가전제품"),
    ("LG 오브제컬렉션 양문형 냉장고", "가전제품"),
    ("비스포크 의류관리기 2벌", "가전제품"),
    # 식품 누락 보강
    ("[네이버] 술마켓 빅세일 전통주 최대 40% 할인", "식품"),
    ("카카오페이)스벅 블글라 1 +1 쿠폰 받으세요", "식품"),
    ("알부자집) 품절 대란 60구 11000원", "식품"),
    ("품절 롯데스위트몰 크리스마스 온팩 클리커 세트 17010원", "식품"),
    # 의류·신발 누락 보강
    ("아워레가시 워크샵 홀리데이 마켓", "의류"),
    ("프릭스 m65 코듀로이 7발", "의류"),
    ("버즈릭슨 덱 캡 15.3만", "신발/잡화"),
    ("노다 001 22만, CEP 미드컷 2.2만 등", "신발/잡화"),
    ("크림소다랩 볼캡 4760원", "신발/잡화"),
    # 쿠폰만 있는 글은 도서/티켓, 상품이 분명하면 상품 카테고리가 이김
    ("주말배송 10% 쿠폰", "도서/티켓"),
    ("E쿠폰 끝딜쿠폰", "도서/티켓"),
    ("홀리데이 선착쿠폰 + 랜덤쿠폰", "도서/티켓"),
    ("토스)삼다수 2L 18개 11,440원 50%할인쿠폰 적용시", "식품"),
    ("네이버DecoDeco 공식스토어 데코데코 빵쿵즈 41,310원 스토어쿠폰적용시", "식품"),
]:
    check(f"제목 키워드: {title[:18]}", detect_category(title), want)

# 게시판 말머리 `여행` 은 티켓 딜입니다
check("뽐뿌 여행 말머리", detect_category("그냥 글", "여행"), "도서/티켓")
check("뽐뿌 숙박 말머리", detect_category("그냥 글", "숙박"), "도서/티켓")
check("스타벅스 미니컵 세트는 생활/주방",
      detect_category("쿠팡) 스타벅스 홀리데이 카페모먼트 미니컵 세트 13,230원"), "생활/주방")

# --- 비핫딜(잡담·뉴스·광고) --------------------------------------------------
for title in [
    "아주 전 탈탈 털렸네요",
    "진짜 임x희 대단하네요",
    "롯데온도 털렸네요 ㅜ",
    "크라운제과 쓰레기네요",
    '네이버 "내년 서울 전역에 새벽당일배송"',
    "설문·퀴즈 경품이랑 핫딜 한 목록으로 모아둔 사이트 있음",
    "토스쇼핑 특가 & 실시간 랭킹",
    "이거 어디서 사? 추천좀",
    "list_ad_link",
]:
    check(f"잡글/광고 제외: {title[:18]}", is_non_deal_post(title, None), True)
for title, price in [
    ("[11번가] 느린마을막걸리,생연어,대추방울토마토,로메인상추,서울우유,하겐다즈,김가네 김밥", None),
    ("[롯데온] 남성 액티브 더미작스 3LAYER 고기능 방수 쉘 자켓 (100,...", None),
    ("사업자전용) 크린장갑 / 롤백 / 수저 등 (~12/15)", None),
    ("남성 액티브 자켓 100,250원", None),
    ("아무 말이나 쓴 글인데 가격은 있음", 9900),
]:
    check(f"딜은 유지: {title[:18]}", is_non_deal_post(title, price), False)
check("광고 제목 판별", is_ad_title("list_ad_link"), True)
check("일반 제목은 광고 아님", is_ad_title("리바이스 트러커 자켓 3만"), False)

# --- time ------------------------------------------------------------------
ref = datetime(2026, 12, 9, 21, 0, 0)
check("상대 시간", parse_when("22분 전", ref), datetime(2026, 12, 9, 20, 38))
check("날짜+시각", parse_when("2026-12-03 17:20:44"), datetime(2026, 12, 3, 17, 20, 44))
check("점 표기", parse_when("2026.12.04"), datetime(2026, 12, 4, 0, 0))
check("시각만", parse_when("20:32", ref), datetime(2026, 12, 9, 20, 32))
check("RSS 형식", parse_when("Wed, 09 Dec 2026 11:40:02 GMT"), datetime(2026, 12, 9, 20, 40, 2))
check("ISO Z", parse_when("2026-12-09T11:45:25.000Z"), datetime(2026, 12, 9, 20, 45, 25))
check("어제 시각", parse_when("어제 23:10", ref), datetime(2026, 12, 8, 23, 10))
check("뽐뿌 yy.mm.dd 시각", parse_when("26.12.10 01:58:13"), datetime(2026, 12, 10, 1, 58, 13))
check("뽐뿌 yy/mm/dd", parse_when("26/12/09"), datetime(2026, 12, 9, 0, 0))
check("어미새 목록 날짜", parse_when("26.12.10"), datetime(2026, 12, 10, 0, 0))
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
