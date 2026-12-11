"""디시인사이드 소스 파서·중복 접기 테스트 — run with:  python crawler/tests/test_dcinside.py

네트워크 없이 저장된 목록 마크업 모양으로 파서를 확인합니다.  글번호·말머리·
제목·작성시각(KST)·댓글 수 파싱, 공지/설문/AD 줄 제외, 갤러리마다 제목만 바꿔
올라온 같은 딜을 하나로 접는지, 그리고 가격·할인 정보가 없는 홍보/질문 잡글을
걸러 내는지를 봅니다.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hotdeal_crawler.models import Deal  # noqa: E402
from hotdeal_crawler.sources.dcinside import (  # noqa: E402
    DcinsideSource,
    _collapse_duplicates,
    is_non_deal_post,
    image_from_view,
)


def row(no: str, title: str, dtype: str = "icon_txt", subject: str = "일반",
        date: str = "2026-12-11 19:39:40", reply: int | None = None) -> str:
    reply_html = (
        f'<a class="reply_numbox" href="/mgallery/board/view/?id=hotdeal1&amp;no={no}">'
        f'<span class="reply_num">[{reply}]</span></a>' if reply is not None else ""
    )
    return f"""
<tr class="ub-content us-post" data-no="{no}" data-type="{dtype}">
  <td class="gall_num">{no}</td>
  <td class="gall_subject">{subject}</td>
  <td class="gall_tit ub-word">
    <a href="/mgallery/board/view/?id=hotdeal1&amp;no={no}&amp;page=1">{title}</a>
    {reply_html}
  </td>
  <td class="gall_writer ub-writer" data-nick="h1003"></td>
  <td class="gall_date" title="{date}">19:39</td>
  <td class="gall_count">11</td>
  <td class="gall_recommend">0</td>
</tr>"""


LIST_HTML = """
<html><body><table>
<tbody>
<tr class="ub-content us-post" data-no="90001" data-type="icon_notice">
  <td class="gall_num">-</td>
  <td class="gall_subject">공지</td>
  <td class="gall_tit ub-word"><a href="/mgallery/board/view/?id=hotdeal1&amp;no=90001">
    갤러리 규칙 안내</a></td>
  <td class="gall_writer ub-writer" data-nick="운영자"><div class="addbox"><span class="nickname">운영자</span></div></td>
  <td class="gall_date" title="2026-12-01 10:00:00">10:00</td>
  <td class="gall_count">999</td>
  <td class="gall_recommend">7</td>
</tr>
<tr class="ub-content us-post" data-no="90002" data-type="icon_txt">
  <td class="gall_num">-</td>
  <td class="gall_subject">AD</td>
  <td class="gall_tit ub-word"><a href="/mgallery/board/view/?id=hotdeal1&amp;no=90002">
    보험상담은 디시공식설계사에게</a></td>
  <td class="gall_writer ub-writer" data-nick="운영자"></td>
  <td class="gall_date" title="2026-12-02 10:00:00">10:00</td>
  <td class="gall_count">10</td>
  <td class="gall_recommend">0</td>
</tr>
""" + row("11573", "[네이버] 기본 무지 긴팔 티셔츠 9,000원 배송비 3,000원", "icon_pic", reply=3) \
    + row("11574", "설문·퀴즈 경품이랑 핫딜 한 목록으로 모아둔 사이트 있음") \
    + row("11575", "토스쇼핑 특가 & 실시간 랭킹") \
    + row("11576", "이거 어디서 사? 추천좀") \
    + row("11577", "[에픽게임즈] 스컬 앤 본즈 디럭스 에디션 (0원/무료)") \
    + row("11578", "[쿠폰적용] [오늘의집] 끌레도르 바 12+12개 (25,188원/무배)") \
    + row("11579", "블랙 및 네이비 Rei 노스페이스 하이드레날라이트 패딩 무관세") \
    + """
</tbody></table></body></html>
"""

VIEW_HTML = """
<html><head><meta property="og:image" content="https://dcimg2.dcinside.co.kr/viewimage.php?id=banner&amp;no=aa"/></head>
<body><div class="writing_view_box">
  <img src="https://dcimg7.dcinside.co.kr/viewimage.php?id=post&amp;no=bb"/>
  <a class="og-wrap" href="https://example.com"><img class="og-img" src="https://example.com/og.png"/></a>
</div></body></html>
"""

VIEW_HTML_TEXT_ONLY = """
<html><head><meta property="og:image" content="https://dcimg2.dcinside.co.kr/viewimage.php?id=banner&amp;no=aa"/></head>
<body><div class="writing_view_box">
  <a class="og-wrap" href="https://example.com"><img class="og-img" src="https://example.com/og.png"/></a>
</div></body></html>
"""


def deal(gid: str, no: str, title: str, price: int | None) -> Deal:
    return Deal(
        source="dcinside",
        source_label="디시인사이드",
        native_id=f"{gid}-{no}",
        title=title,
        url=f"https://gall.dcinside.com/mgallery/board/view/?id={gid}&no={no}",
        price_num=price,
        mall="",
        category="",
    )


def main() -> int:
    src = DcinsideSource()
    parsed = src.parse(LIST_HTML, "https://gall.dcinside.com/mgallery/board/lists/?id=hotdeal1&page=1")
    ids = {d.native_id for d in parsed}
    by_id = {d.native_id: d for d in parsed}
    one = by_id.get("hotdeal1-11573")

    same = [
        deal("hotdeal1", "1", "무료배송 12개 구성 [토스] 믈레코비타 3.5% 우유, 1L, 12개 (15,696원/무료)", 15696),
        deal("discountproduct", "2", "할인 상품 [토스] 믈레코비타 3.5% 우유, 1L, 12개 (15,696원/무료)", 15696),
        deal("discountcoupon", "3", "다양한 구성 [토스] 믈레코비타 3.5% 우유, 1L, 12개 (15,696원/무료)", 15696),
    ]
    different = [
        deal("hotdeal1", "4", "[쿠팡] 리솔라 멸균우유, 1L, 6개 (6,800원) (무료)", 6800),
        deal("hotdeal1", "5", "[쿠팡] 리솔라 멸균우유, 1L, 12개 (12,400원) (무료)", 12400),
        deal("hotdeal1", "6", "[우체국 쇼핑] 국내산 돼지고기 목살 1등급 2kg (23,540원) (2kg이상무배)", 23540),
    ]
    collapsed, dropped = _collapse_duplicates(same + different)

    junk_titles = [
        "설문·퀴즈 경품이랑 핫딜 한 목록으로 모아둔 사이트 있음",
        "토스쇼핑 특가 & 실시간 랭킹",
        "이거 어디서 사? 추천좀",
        "핫딜 사이트 오픈했어요 같이 봐요",
    ]
    kept_titles = [
        "[에픽게임즈] 스컬 앤 본즈 디럭스 에디션 (0원/무료)",
        "[쿠폰적용] [오늘의집] 끌레도르 바 12+12개 (25,188원/무배)",
        "쿠폰 쓰면 150불 폴로 고햄 다운 자켓(184.99)",
        "블랙 및 네이비 Rei 노스페이스 패딩 무관세",
        "[KFC] 치킨올데이 핫크리스피치킨 외 (1+1) (무료)",
        "네이버페이)스타벅스 제조음료 20%할인쿠폰 받으세요",
    ]

    checks = [
        ("공지·AD 줄은 빠짐", "hotdeal1-90001" not in ids and "hotdeal1-90002" not in ids, str(sorted(ids))),
        ("글번호에 갤러리 id 포함", one is not None, one.native_id if one else "없음"),
        ("말머리 파싱", one is not None and one.raw_category == "일반", one.raw_category if one else ""),
        ("제목에서 댓글수 분리", one is not None and "[3]" not in one.title and "티셔츠" in one.title, one.title if one else ""),
        ("댓글 수 파싱", one is not None and one.comments == 3, str(one.comments) if one else ""),
        ("작성시각(KST) 파싱", one is not None and one.posted_at == datetime(2026, 12, 11, 19, 39, 40), str(one.posted_at) if one else ""),
        ("사진 글 표시", one is not None and one.native_id in src._image_ids, str(sorted(src._image_ids))),
        ("홍보·질문 잡글 제외",
         not ({"hotdeal1-11574", "hotdeal1-11575", "hotdeal1-11576"} & ids),
         f"걸러낸 {src._junk}개"),
        ("실제 핫딜은 유지",
         {"hotdeal1-11577", "hotdeal1-11578", "hotdeal1-11579"} <= ids,
         str(sorted(ids))),
        ("is_non_deal_post — 홍보글", all(is_non_deal_post(t, None) for t in junk_titles), str(junk_titles)),
        ("is_non_deal_post — 핫딜", not any(is_non_deal_post(t, None) for t in kept_titles), str(kept_titles)),
        ("is_non_deal_post — 가격 있으면 유지", not is_non_deal_post("추천좀 9,900원 특가", 9900), "9900"),
        ("같은 딜은 하나만 남김", len(collapsed) == 1 + 3 and dropped == 2, f"{len(collapsed)}개, 접음 {dropped}"),
        ("가격이 다른 다른 딜은 그대로", len({d.native_id for d in collapsed}) == 4, str([d.native_id for d in collapsed])),
        ("본문 이미지 추출(og 이미지 제외)", image_from_view(VIEW_HTML) == "https://dcimg7.dcinside.co.kr/viewimage.php?id=post&no=bb", str(image_from_view(VIEW_HTML))),
        ("사진 없는 글은 썸네일 없음", image_from_view(VIEW_HTML_TEXT_ONLY) is None, str(image_from_view(VIEW_HTML_TEXT_ONLY))),
    ]

    failed = 0
    for label, ok, detail in checks:
        failed += 0 if ok else 1
        print(f"{'✅' if ok else '❌'} {label}: {detail}")
    print(f"\n{len(checks) - failed}/{len(checks)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
