"""Normalization helpers: price parsing, mall detection, category tagging, time parsing."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Iterable, Optional

KST_OFFSET = timedelta(hours=9)
KST = timezone(KST_OFFSET)

# --------------------------------------------------------------------------- #
# price
# --------------------------------------------------------------------------- #
_PRICE_PATTERNS = [
    # 15,600원 / 129,000 원 / 15,600원/무료
    ("KRW", re.compile(r"(\d{1,3}(?:,\d{3})+|\d{4,7})\s*원")),
    # ￦10,290 / ₩10,290
    ("KRW", re.compile(r"[￦₩]\s*(\d{1,3}(?:,\d{3})+|\d{4,7})")),
    # 1.5만원 / 15만원 / 1.1만
    ("KRW_MAN", re.compile(r"(\d+(?:\.\d+)?)\s*만\s*원?")),
    # $113.67 / $1,234.00
    ("USD", re.compile(r"(?:US)?\$\s*(\d{1,3}(?:,\d{3})*(?:\.\d{1,2})?)")),
]

_PRICE_HINT = re.compile(r"(원|￦|₩|\$|만원)")


def _to_int(digits: str) -> Optional[int]:
    digits = digits.replace(",", "").strip()
    if not digits.isdigit():
        return None
    return int(digits)


def parse_price(*texts: Optional[str]) -> tuple[Optional[str], Optional[int], str]:
    """Return (price_text, price_num, currency).

    The first money-looking token found in the given texts wins.  A `price_text`
    is always the human readable fragment (e.g. "15,600원"), `price_num` is a KRW
    integer when the amount is in won, and `currency` is "KRW" or "USD".
    """
    for text in texts:
        if not text:
            continue
        text = str(text)
        for kind, pattern in _PRICE_PATTERNS:
            m = pattern.search(text)
            if not m:
                continue
            raw = m.group(0).strip()
            if kind == "KRW":
                num = _to_int(m.group(1))
                if num and num >= 100:
                    return raw, num, "KRW"
            elif kind == "KRW_MAN":
                try:
                    num = int(float(m.group(1)) * 10000)
                except ValueError:
                    continue
                if num >= 1000:
                    return raw, num, "KRW"
            elif kind == "USD":
                return raw, None, "USD"
    # A bare number without a currency hint is not treated as a price.
    return None, None, "KRW"


# --------------------------------------------------------------------------- #
# mall
# --------------------------------------------------------------------------- #
MALLS = [
    "쿠팡", "네이버", "G마켓", "옥션", "11번가", "롯데온", "SSG", "토스쇼핑",
    "카카오쇼핑", "알리익스프레스", "무신사", "오늘의집", "기타",
]

_MALL_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("쿠팡", ("쿠팡", "coupang", "로켓배송", "로켓프레시")),
    ("네이버", ("네이버", "naver", "스마트스토어", "네이버쇼핑", "npay")),
    ("G마켓", ("지마켓", "g마켓", "G마켓", "gmkt", "ebay")),
    ("옥션", ("옥션", "auction")),
    ("11번가", ("11번가", "11st")),
    ("롯데온", ("롯데온", "lotteon", "롯데마트", "롯데홈쇼핑")),
    ("SSG", ("ssg", "SSG", "쓱닷컴", "이마트")),
    ("토스쇼핑", ("토스쇼핑", "토스 ", "toss", "톡딜")),
    ("카카오쇼핑", ("카카오", "톡딜", "kakao", "선물하기")),
    ("알리익스프레스", ("알리", "aliexpress", "알리익스프레스")),
    ("무신사", ("무신사", "musinsa", "29cm")),
    ("오늘의집", ("오늘의집", "오늘의 집", "bucketplace")),
]


def detect_mall(title: Optional[str], *extra: Optional[str]) -> str:
    """Guess the shopping mall from the post title / source-provided shop name."""
    blob = " ".join(x for x in (title, *extra) if x)
    if not blob:
        return "기타"
    low = blob.lower()
    # A bracketed prefix such as "[지마켓]" is the strongest signal.
    m = re.match(r"\s*[\[\(【]([^\]\)】]{1,20})[\]\)】]", blob)
    if m:
        head = m.group(1)
        for mall, keys in _MALL_RULES:
            if any(k.lower() in head.lower() for k in keys):
                return mall
    for mall, keys in _MALL_RULES:
        if any(k.lower() in low for k in keys):
            return mall
    return "기타"


def canonical_mall(raw: Optional[str], title: Optional[str] = None) -> str:
    """Map a source-provided shop label ('알리', '지마켓', …) onto our fixed list."""
    if raw:
        mall = detect_mall(raw)
        if mall != "기타":
            return mall
    return detect_mall(title) if title else "기타"


# --------------------------------------------------------------------------- #
# category
# --------------------------------------------------------------------------- #
CATEGORIES = ["식품", "생활용품", "게임", "PC", "가전", "의류", "화장품", "기타"]

_CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("식품", (
        "식품", "food", "과자", "라면", "커피", "콜라", "사이다", "우유", "치즈", "고기", "삼겹살",
        "닭", "치킨", "너겟", "김치", "쌀", "과일", "감귤", "사과", "바나나", "견과", "생수", "음료",
        "맥주", "소주", "와인", "초콜릿", "빵", "떡", "반찬", "국밥", "만두", "오징어", "새우",
        "참치", "스팸", "단백질", "프로틴", "영양제", "비타민", "홍삼", "유산균", "오메가",
        "루테인", "마그네슘", "칼슘", "어묵", "꼬치", "쭈꾸미", "문어", "오징어", "쌍화차",
        "음료", "구론산", "차 ", "녹차", "홍차", "주스", "생과", "냉동", "만두", "떡볶이",
        "소시지", "햄", "베이컨", "계란", "달걀", "두부", "나물", "장아찌", "젓갈", "김",
        "미역", "다시마", "버섯", "양파", "마늘", "고구마", "감자", "옥수수", "토마토",
        "요거트", "붕어빵", "핫도그", "와플", "케이크", "초밥", "약과",
    )),
    ("생활용품", (
        "생활", "주방", "세제", "휴지", "화장지", "두루마리", "티슈", "키친타월", "행주",
        "샴푸", "치약", "칫솔", "비누", "수건", "타월", "섬유유연제", "락스", "표백",
        "청소기", "걸레", "매트", "이불", "베개", "침구", "커튼", "수납", "정리", "욕실",
        "행거", "옷걸이", "텀블러", "머그", "냄비", "프라이팬", "도마", "칼", "조리도구",
        "탈취", "방향제", "마스크", "기저귀", "물티슈", "건전지", "전구", "멀티탭", "우산",
        "모기", "제습", "가습", "필터", "샤워", "욕조", "변기", "휴대용", "지퍼백", "랩",
        "호일", "쓰레기봉투", "세탁", "다림", "빨래", "수세미", "설거지", "식기", "컵",
        "밴드", "수면", "청결제", "파스", "보호대", "쿠션", "방석", "커버",
    )),
    ("게임", (
        "게임", "game", "스팀", "steam", "플스", "플레이스테이션", "ps5", "ps4", "엑스박스",
        "xbox", "스위치", "닌텐도", "nintendo", "게임패드", "패드", "타이틀", "dlc",
        "에픽게임즈", "배틀넷", "롤 ", "lol", "패키지", "한정판", "피규어",
    )),
    ("PC", (
        "pc", "컴퓨터", "cpu", "gpu", "그래픽카드", "ssd", "hdd", "nvme", "램", "메모리",
        "메인보드", "파워", "케이스", "쿨러", "수랭", "공랭", "모니터", "키보드", "마우스",
        "헤드셋", "usb", "허브", "노트북", "맥북", "저장장치", "공유기", "nas", "도킹",
        "하드디스크", "멀티미디어", "사운드카드", "케이블", "모니터암",
    )),
    ("가전", (
        "가전", "tv", "냉장고", "세탁기", "건조기", "에어컨", "공기청정기", "정수기",
        "전자레인지", "오븐", "인덕션", "밥솥", "믹서", "블렌더", "에어프라이어", "토스터",
        "드라이기", "고데기", "면도기", "전기포트", "제습기", "가습기", "선풍기", "히터",
        "로봇청소기", "무선청소기", "스피커", "사운드바", "프로젝터", "빔프로젝터", "안마",
        "헤드폰", "이어폰", "블루투스", "충전기", "보조배터리", "스마트워치", "워치",
    )),
    ("의류", (
        "의류", "패션", "옷", "티셔츠", "셔츠", "맨투맨", "후드", "니트", "가디건", "자켓",
        "재킷", "코트", "패딩", "점퍼", "바지", "팬츠", "청바지", "데님", "스커트", "원피스",
        "신발", "스니커즈", "운동화", "부츠", "슬리퍼", "샌들", "가방", "백팩", "지갑",
        "모자", "양말", "벨트", "시계", "선글라스", "안경", "액세서리", "잡화",
        "속옷", "내복", "잠옷", "스타킹", "레깅스", "트레이닝", "점퍼", "다운", "코트",
        "파자마", "팬티", "브라",
    )),
    ("화장품", (
        "화장품", "뷰티", "스킨", "로션", "크림", "에센스", "세럼", "앰플", "토너", "클렌징",
        "폼클렌저", "마스크팩", "선크림", "자외선", "쿠션", "파운데이션", "립스틱", "틴트",
        "아이섀도", "향수", "헤어", "샴푸", "컨디셔너", "네일", "왁스", "미스트",
    )),
]

# categories some sources hand us directly
_RAW_CATEGORY_MAP = {
    "식품": "식품", "food": "식품", "생활/식품": "식품", "음식": "식품",
    "생활용품": "생활용품", "생활": "생활용품", "생활/주방": "생활용품",
    "게임": "게임", "게임/sw": "게임", "게임/SW": "게임", "게임sw": "게임",
    "pc": "PC", "pc/하드웨어": "PC", "컴퓨터": "PC", "하드웨어": "PC", "디지털": "PC",
    "가전": "가전", "가전/tv": "가전", "가전/TV": "가전", "디지털/가전": "가전",
    "의류": "의류", "패션": "의류", "패션/의류": "의류", "의류/잡화": "의류", "잡화": "의류",
    "화장품": "화장품", "뷰티": "화장품",
    "기타": "기타", "상품권/쿠폰": "기타", "포인트/래플": "기타",
    "노트북/모바일": "PC", "모바일": "PC",
}


def detect_category(title: Optional[str], raw_category: Optional[str] = None) -> str:
    if raw_category:
        key = raw_category.strip()
        mapped = _RAW_CATEGORY_MAP.get(key) or _RAW_CATEGORY_MAP.get(key.lower())
        if mapped and mapped != "기타":
            return mapped
    blob = (title or "").lower()
    if not blob:
        return "기타"
    scores: dict[str, int] = {}
    for cat, keys in _CATEGORY_RULES:
        score = 0
        for k in keys:
            if k in blob:
                score += 2 if len(k) >= 2 else 1
        if score:
            scores[cat] = score
    if not scores:
        return "기타"
    return max(scores.items(), key=lambda kv: kv[1])[0]


# --------------------------------------------------------------------------- #
# time
# --------------------------------------------------------------------------- #
_REL = re.compile(r"(\d+)\s*(초|분|시간|일)\s*전")


def _kst_naive(y: int, mo: int, d: int, h: int = 0, mi: int = 0, s: int = 0) -> datetime:
    return datetime(y, mo, d, h, mi, s)


def _now_kst_naive() -> datetime:
    """Current time in KST without tzinfo.

    Both GitHub Actions (UTC) and a local machine (KST) run this crawler, so the
    reference clock must not depend on the host timezone: a bare `HH:MM` or a
    relative `N분 전` is always written in KST by these boards.
    """
    return datetime.now(KST).replace(tzinfo=None)


def parse_when(text: Optional[str], ref: Optional[datetime] = None) -> Optional[datetime]:
    """Parse the many date shapes Korean communities use. Returns naive KST datetime."""
    if not text:
        return None
    text = str(text).strip()
    if not text:
        return None
    ref = ref or _now_kst_naive()
    if ref.tzinfo is not None:
        ref = ref.astimezone(KST).replace(tzinfo=None)

    # relative
    m = _REL.search(text)
    if m:
        n, unit = int(m.group(1)), m.group(2)
        delta = {
            "초": timedelta(seconds=n), "분": timedelta(minutes=n),
            "시간": timedelta(hours=n), "일": timedelta(days=n),
        }[unit]
        return ref - delta
    if "방금" in text:
        return ref

    # 어제 23:10 / 그제 08:05
    m = re.match(r"^(어제|그제|오늘)\s*(\d{1,2}):(\d{2})(?::(\d{2}))?", text)
    if m:
        back = {"오늘": 0, "어제": 1, "그제": 2}[m.group(1)]
        day = (ref - timedelta(days=back)).date()
        return datetime(day.year, day.month, day.day,
                        int(m.group(2)), int(m.group(3)), int(m.group(4) or 0))

    # ISO 8601 with Z / offset
    iso_match = re.match(
        r"(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?(Z|[+-]\d{2}:?\d{2})?$",
        text,
    )
    if iso_match:
        y, mo, d, h, mi = (int(iso_match.group(i)) for i in range(1, 6))
        s = int(iso_match.group(6) or 0)
        zone = iso_match.group(7)
        dt = _kst_naive(y, mo, d, h, mi, s)
        if zone == "Z":
            dt += timedelta(hours=9)
        elif zone:
            sign = 1 if zone[0] == "+" else -1
            zh, zm = int(zone[1:3]), int(zone[-2:])
            dt -= sign * timedelta(hours=zh, minutes=zm)
            dt += timedelta(hours=9)
        return dt

    # 2026-12-03 17:20:44 / 2026.12.04 / 2026/12/04
    m = re.search(r"(\d{4})[.\-/](\d{1,2})[.\-/](\d{1,2})(?:\s+(\d{1,2}):(\d{2})(?::(\d{2}))?)?", text)
    if m:
        return _kst_naive(int(m.group(1)), int(m.group(2)), int(m.group(3)),
                          int(m.group(4) or 0), int(m.group(5) or 0), int(m.group(6) or 0))

    # 17.12.02  (yy.mm.dd)
    m = re.search(r"\b(\d{2})\.(\d{1,2})\.(\d{1,2})\b", text)
    if m:
        return _kst_naive(2000 + int(m.group(1)), int(m.group(2)), int(m.group(3)))

    # 12-08 19:00 / 12/08 (mm-dd, current year)
    m = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})(?:\s+(\d{1,2}):(\d{2}))?", text)
    if m:
        return _kst_naive(ref.year, int(m.group(1)), int(m.group(2)),
                          int(m.group(3) or 0), int(m.group(4) or 0))

    # 20:32  (today)
    m = re.fullmatch(r"(\d{1,2}):(\d{2})(?::(\d{2}))?", text)
    if m:
        return _kst_naive(ref.year, ref.month, ref.day,
                          int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))

    # RFC 822 (RSS)
    try:
        dt = parsedate_to_datetime(text)
        if dt is not None:
            if dt.tzinfo is not None:
                dt = (dt - dt.utcoffset()) + KST_OFFSET
                return dt.replace(tzinfo=None)
            return dt
    except (TypeError, ValueError):
        pass
    return None


def first_text(texts: Iterable[Optional[str]]) -> Optional[str]:
    for t in texts:
        if t and str(t).strip():
            return str(t).strip()
    return None
