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

# 제목 키워드 사전.  앞쪽에 있는 카테고리가 같은 점수에서 이깁니다(예: "칼국수"는
# 식품의 "칼국수"와 생활용품의 "칼"이 둘 다 걸리지만 식품이 먼저라 식품).
# 한 글자 키워드는 1점, 두 글자 이상은 2점이라 긴 낱말이 이기도록 되어 있습니다.
_CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("식품", (
        "식품", "food", "과자", "라면", "국수", "커피", "콜라", "사이다", "우유", "치즈", "고기",
        "삼겹살", "목살", "앞다리", "등심", "안심", "한우", "육우", "닭", "치킨", "너겟", "김치",
        "쌀", "잡곡", "현미", "과일", "감귤", "사과", "바나나", "견과", "생수", "샘물", "음료",
        "맥주", "소주", "와인", "초콜릿", "빵", "떡", "반찬", "국밥", "만두", "오징어", "새우",
        "참치", "스팸", "단백질", "프로틴", "영양제", "비타민", "홍삼", "유산균", "오메가",
        "루테인", "마그네슘", "칼슘", "어묵", "꼬치", "쭈꾸미", "문어", "쌍화차", "구론산",
        "녹차", "홍차", "보리차", "티백", "주스", "생과", "냉동", "떡볶이", "소시지", "햄",
        "베이컨", "계란", "달걀", "두부", "나물", "장아찌", "젓갈", "김", "미역", "다시마",
        "버섯", "양파", "마늘", "고구마", "감자", "옥수수", "토마토", "요거트", "붕어빵",
        "핫도그", "와플", "케이크", "초밥", "약과",
        # 뽐뿌·어미새·맘베베에 자주 올라오는 실제 품목
        "스테이크", "소스", "나또", "메추리알", "장조림", "크라운산도", "초코파이", "밀키스",
        "펩시", "제로슈거", "에너지샷", "정관장", "설탕", "된장", "간장", "고추장", "와사비",
        "그래놀라", "켈로그", "밀크티", "햇반", "즉석밥", "구구콘", "월드콘", "투게더",
        "아이스크림", "빙과", "샐러드", "가리비", "홍합", "조개", "족발", "카스", "캡슐",
        "얼라이브", "구미", "츄러스", "슈크림", "비비고", "풀무원", "청정원", "해찬들", "오뚜기",
        "농심", "빙그레", "오리온", "해태", "삼립", "매일", "서울우유", "남양", "동원", "사조",
        "하림", "종가", "홍초", "파워에이드", "게토레이", "이온음료", "탄산수", "스파클",
        "아이시스", "삼다수", "백산수", "농협", "천하장사", "맛꾼", "엑설런트", "롯데리아",
        "맥도날드", "버거", "피자", "김밥", "도시락", "샌드위치", "시리얼", "오트밀", "꿀",
        "잼", "버터", "마가린", "올리브유", "참기름", "들기름", "식용유", "소금", "후추",
        "고춧가루", "김가루", "전복", "굴", "낙지", "갈치", "고등어", "연어", "광어", "우럭",
        "장어", "닭가슴살", "닭날개", "후라이드", "방어", "슬라이스", "소고기", "돼지고기", "양고기", "훈제오리", "오리고기", "오리 로스", "훈제", "동태", "명란",
        "무료 시식", "시식", "체험딜", "커피머신 캡슐", "원두", "카누", "스테비아", "두유",
        "비엔나", "아이솔레이트", "베네틴", "그릴비엔나", "참깨", "누룽지", "죽", "스프",
        "젤리", "초코", "깍두기", "김장", "쥐포", "육포", "푸룬", "말린", "건과", "견과류",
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
        # 실제 게시글에서 자주 나오는 살림 품목
        "핫팩", "손난로", "베이킹소다", "국자", "테팔", "화로대", "캠핑", "텐트", "수납장",
        "선반", "정리함", "건조대", "샤워기", "수전", "세면", "러그", "카페트", "가위",
        "집게", "밀폐", "용기", "바구니", "그릇", "배터리", "양산", "장갑", "행거", "면도",
        "센소다인", "가글", "구강", "생리대", "제균", "소독", "마사지", "족욕", "온열",
        "찜질", "전기요", "장판", "빨래건조", "빨래판", "세탁망", "먼지", "끈끈이", "벌레",
        "해충", "방충", "제초", "주차", "우비", "장우산", "양초", "촛불", "비데", "좌욕",
        "문풍지", "바람막이", "틈새", "방풍", "단열", "미끄럼", "현관", "신발", "세탁조",
        "욕실화", "슬리퍼", "깔창", "신발장", "옷장", "서랍", "바스켓", "트레이", "쟁반",
    )),
    ("게임", (
        "게임", "game", "스팀", "steam", "플스", "플레이스테이션", "ps5", "ps4", "엑스박스",
        "xbox", "스위치", "닌텐도", "nintendo", "게임패드", "타이틀", "dlc", "fighters",
        "킹 오브 파이터", "킹오브파이터즈", "playstation",
        "에픽게임즈", "배틀넷", "롤 ", "lol", "패키지", "한정판", "피규어",
        # 무료 게임·게임 타이틀 게시글
        "psn", "플레이스테이션 플러스", "ps 플러스", "게임패스", "에픽", "epic", "무료게임",
        "무료 게임", "아바타", "킹오브파이터", "좀보이드", "스타듀밸리", "테일즈", "ns2",
        "젤다", "마리오", "포켓몬", "소닉", "메가맨", "파이널판타지", "바이오하자드", "몬스터헌터",
        "다크소울", "엘든링", "사이버펑크", "위쳐", "배틀필드", "콜오브듀티", "콜옵", "배그",
        "배틀그라운드", "마인크래프트", "로블록스", "피파", "eafc", "디아블로", "오버워치",
        "하스스톤", "리그오브레전드", "발로란트", "컨트롤러", "조이콘", "프로콘", "아미보",
        "게임타이틀", "shooter", "firestone", "hollow knight", "바이오쇼크",
    )),
    ("PC", (
        "pc", "컴퓨터", "cpu", "gpu", "그래픽카드", "ssd", "hdd", "nvme", "메모리",
        "메인보드", "파워", "케이스", "쿨러", "수랭", "공랭", "모니터", "키보드", "마우스",
        "헤드셋", "usb", "허브", "노트북", "맥북", "그램", "ddr", "저장장치", "공유기", "nas", "도킹",
        "하드디스크", "멀티미디어", "사운드카드", "케이블", "모니터암",
        # 조립 PC 부품 / 모바일 기기
        "rtx", "gtx", "라데온", "라이젠", "인텔", "amd", "ddr4", "ddr5", "b650", "z790",
        "x670", "itx", "미니pc", "조립pc", "m.2", "파워서플라이", "외장하드", "웹캠",
        "캡처보드", "로지텍", "g304", "알뜰폰", "요금제", "유심", "esim", "스마트폰",
        "휴대폰", "맥미니", "아이맥", "아이패드", "ipad", "완본체", "반본체", "본체",
        # 앱·소프트웨어 딜 (WearOS/iOS/안드로이드/Mac 앱 일시무료 등)
        "wearos", "워치페이스", "watch face", "[ios]", "[android]", "[macos]", "[windows]",
        "[pc]", "[mac]", "앱", "소프트웨어", "유틸리티", "플레이스토어", "구글플레이",
        "라이선스", "오피스", "한컴", "백신", "vpn",
    )),
    ("가전", (
        "가전", "tv", "냉장고", "세탁기", "건조기", "에어컨", "공기청정기", "정수기",
        "전자레인지", "오븐", "인덕션", "밥솥", "믹서", "블렌더", "에어프라이어", "토스터",
        "드라이기", "고데기", "면도기", "전기포트", "제습기", "가습기", "선풍기", "히터",
        "로봇청소기", "무선청소기", "스피커", "사운드바", "프로젝터", "빔프로젝터", "안마",
        "헤드폰", "이어폰", "블루투스", "충전기", "보조배터리", "스마트워치", "워치",
        # 이어폰·영상기기 등
        "에어팟", "사운드링크", "애플tv", "애플티비", "appletv", "스마트글래스",
        "ai 글래스", "스마트 글래스", "갤럭시 버즈", "버즈3", "버즈 프로", "버즈2", 
        "픽셀 워치", "갤럭시 워치",
        "커피머신", "에스프레소", "와플메이커", "제빙기", "김치냉장고", "냉풍기", "온풍기",
        "전기장판", "전동칫솔", "음파칫솔", "빔", "홈시어터", "사운드", "스마트홈", "로봇",
    )),
    ("의류", (
        "의류", "패션", "옷", "티셔츠", "셔츠", "맨투맨", "후드", "니트", "가디건", "자켓",
        "재킷", "코트", "패딩", "점퍼", "바지", "팬츠", "청바지", "데님", "스커트", "원피스",
        "신발", "스니커즈", "운동화", "부츠", "슬리퍼", "샌들", "가방", "백팩", "지갑",
        "모자", "양말", "벨트", "시계", "선글라스", "안경", "액세서리", "잡화",
        "속옷", "내복", "잠옷", "스타킹", "레깅스", "트레이닝", "파자마", "팬티", "브라",
        # 브랜드·소재·아이템
        "캐시미어", "발마칸", "스웨터", "sweater", "집업", "플리스", "푸퍼", "캐리어", "스웻셔츠",
        "숄더백", "크로스백", "토트백", "뉴발", "뉴발란스", "컨버스", "반스", "리복",
        "아디다스", "나이키", "푸마", "데상트", "노스페이스", "파타고니아", "유니클로",
        "무신사", "안경테", "반지", "목걸이", "귀걸이", "팔찌", "머플러", "목도리",
        "비니", "후드티", "슬랙스", "조거", "트렌치", "블레이저", "조끼", "수영복",
        "래시가드", "등산화", "골프", "골프화", "구두", "로퍼", "힐", "워커", "샌달",
    )),
    ("화장품", (
        "화장품", "뷰티", "스킨", "로션", "크림", "에센스", "세럼", "앰플", "토너", "클렌징",
        "폼클렌저", "마스크팩", "선크림", "자외선", "쿠션", "파운데이션", "립스틱", "틴트",
        "아이섀도", "향수", "헤어", "샴푸", "컨디셔너", "네일", "왁스", "미스트",
        "선스틱", "립밤", "립글로스", "마스카라", "아이브로우", "트리트먼트", "두피",
        "탈모", "바디워시", "핸드크림", "여드름", "아크네", "레티놀", "히알루론",
        "나이아신아마이드", "코스메틱", "미용",
    )),
]

# 게시판이 직접 알려 주는 분류값(말머리)을 우리 카테고리로 옮기는 표.
# 키는 소문자로 비교합니다.  뽐뿌의 [식품/건강]·[컴퓨터]·[디지털]·[가전/가구]·
# [의류/잡화], 루리웹의 구분(음식/게임S/W/PC·하드웨어…), 아카라이브의 배지
# (SW/게임·전자제품·상품권/쿠폰), 개드립의 [전자] 등이 여기로 들어옵니다.
_RAW_CATEGORY_MAP = {
    # 식품
    "식품": "식품", "food": "식품", "생활/식품": "식품", "음식": "식품",
    "음식/식품": "식품", "식품/건강": "식품", "건강식품": "식품", "식음료": "식품",
    "먹거리": "식품", "먹방": "식품", "주류": "식품", "grocery": "식품",
    # 생활용품
    "생활용품": "생활용품", "생활": "생활용품", "생활/주방": "생활용품",
    "주방": "생활용품", "리빙": "생활용품", "살림": "생활용품", "생활/리빙": "생활용품",
    # 게임
    "게임": "게임", "게임/sw": "게임", "sw/게임": "게임", "게임sw": "게임",
    "게임s/w": "게임", "게임/타이틀": "게임", "ps": "게임", "ps4": "게임", "ps5": "게임",
    "플스": "게임", "플레이스테이션": "게임", "닌텐도": "게임", "스위치": "게임",
    "엑스박스": "게임", "스팀": "게임", "에픽": "게임", "에픽게임즈": "게임",
    # PC (디지털·소프트웨어 포함)
    "pc": "PC", "pc/하드웨어": "PC", "컴퓨터": "PC", "컴퓨터/하드웨어": "PC",
    "하드웨어": "PC", "디지털": "PC", "it": "PC", "소프트웨어": "PC", "sw": "PC",
    "앱": "PC", "앱/소프트웨어": "PC", "노트북": "PC", "노트북/모바일": "PC",
    "모바일": "PC", "휴대폰": "PC", "스마트폰": "PC",
    # 가전
    "가전": "가전", "가전/tv": "가전", "가전/가구": "가전", "디지털/가전": "가전",
    "전자": "가전", "전자제품": "가전", "생활가전": "가전", "가구": "가전",
    # 의류
    "의류": "의류", "패션": "의류", "패션/의류": "의류", "의류/잡화": "의류",
    "잡화": "의류", "신발": "의류", "가방": "의류", "액세서리": "의류", "시계": "의류",
    # 화장품
    "화장품": "화장품", "뷰티": "화장품", "코스메틱": "화장품", "미용": "화장품",
    # 기타 (명시적으로 기타인 값들)
    "기타": "기타", "상품권/쿠폰": "기타", "상품권": "기타", "쿠폰": "기타",
    "포인트/래플": "기타", "래플": "기타", "이벤트": "기타", "티켓": "기타",
    "공연/전시": "기타", "여행": "기타", "도서": "기타", "취미용품": "기타",
    "반려동물": "기타", "광고": "기타", "공지": "기타",
}

_RAW_SPLIT = re.compile(r"[/>,·+|]+")


def map_raw_category(raw_category: str) -> Optional[str]:
    """게시판이 준 분류값 하나를 우리 카테고리로 옮긴다.  모르면 None."""
    key = str(raw_category).strip().strip("[](){}【】").strip().lower()
    if not key:
        return None
    if key in _RAW_CATEGORY_MAP:
        return _RAW_CATEGORY_MAP[key]
    # "가전/TV", "PC/하드웨어", "식품/건강" 처럼 여러 낱말이 붙은 값
    for part in _RAW_SPLIT.split(key):
        part = part.strip()
        if part and part in _RAW_CATEGORY_MAP:
            return _RAW_CATEGORY_MAP[part]
    # 표에 없는 값이면 제목과 같은 키워드 사전으로 한 번 더 본다
    for cat, keys in _CATEGORY_RULES:
        if any(k == key or (len(k) >= 2 and k in key) for k in keys):
            return cat
    return None


def detect_category(title: Optional[str], raw_category: Optional[str] = None) -> str:
    """분류 결정.  게시판이 알려 준 말머리를 1순위로 쓰고, 없으면 제목 키워드."""
    if raw_category:
        mapped = map_raw_category(raw_category)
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

    # 26.12.10 01:58:13 / 26/12/10 01:58  (yy.mm.dd[ hh:mm[:ss]]) — 뽐뿌 목록
    m = re.search(
        r"\b(\d{2})[./-](\d{1,2})[./-](\d{1,2})(?:\s+(\d{1,2}):(\d{2})(?::(\d{2}))?)?",
        text,
    )
    if m:
        return _kst_naive(2000 + int(m.group(1)), int(m.group(2)), int(m.group(3)),
                          int(m.group(4) or 0), int(m.group(5) or 0), int(m.group(6) or 0))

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
