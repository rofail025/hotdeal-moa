"""어미새 소스 테스트 — run with:  python crawler/tests/test_eomisae.py

패션정보(/os) 목록이 들어왔을 때 제목·썸네일·날짜를 제대로 뽑는지, 카드에서
"..." 로 잘린 제목을 JSON-LD 의 전체 제목으로 되돌리는지, 아직 전체 공개 전인
글(미달 조건)과 광고 줄을 거르는지, 그리고 날짜만 주는 /os 글의 작성시각이
자정(00:00)에 머물지 않고 다시 긁어도 밀리지 않는지를 네트워크 없이 확인합니다.
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hotdeal_crawler.models import now_kst  # noqa: E402
from hotdeal_crawler.runner import merge_with_previous  # noqa: E402
from hotdeal_crawler.sources.eomisae import EomisaeSource  # noqa: E402

TODAY = now_kst().replace(tzinfo=None)
TODAY_STR = TODAY.strftime("%y.%m.%d")
YESTERDAY_STR = (TODAY - timedelta(days=1)).strftime("%y.%m.%d")

LIST_HTML = """
<html><head>
<script type="application/ld+json">
{"@type": "CollectionPage", "mainEntity": {"@type": "ItemList", "itemListElement": [
  {"@type": "ListItem", "item": {"@type": "Article",
    "headline": "키뮤어 카라 니트 1만, 노이즈 빈티지 레더벨트 1.3만, 트래블 데님 1.3만",
    "url": "/os/215576020"}},
  {"@type": "ListItem", "item": {"@type": "Article",
    "headline": "40분 뒤 전체 공개로 전환 (미달 조건 : 레벨)",
    "url": "/os/215577595"}}
]}}
</script>
</head><body>
<div class="rt_area is_tmb">
  <div class="tmb_wrp"><img class="tmb" src="//img.eomisae.co.kr/files/thumbnails/020/576/215/300x300.crop.jpg?t=1"/></div>
  <div class="card_content">
    <p><span class="cate">국내, </span><span>__DATE__</span></p>
    <h3><a class="pjax" href="/os/215576020">키뮤어 카라 니트 1만, 노이즈 빈티지 레더벨트 1...</a></h3>
  </div>
</div>
<div class="rt_area is_tmb">
  <div class="tmb_wrp"><img class="tmb" src="http://eomisae.co.kr/images/123.png"/></div>
  <div class="card_content">
    <p><span class="cate">해외, </span><span>__DATE__</span></p>
    <h3><a class="pjax" href="/os/215577595" onclick="alert('미달'); return false;">40분 뒤 전체 공개로 전환 (미달 조건 : 레벨)</a></h3>
  </div>
</div>
<div class="rt_area is_tmb">
  <div class="tmb_wrp"><img class="tmb" src="//img.eomisae.co.kr/files/thumbnails/174/865/213/300x300.crop.jpg?t=1"/></div>
  <div class="card_content">
    <p><span style="background-color:#7a83bd">광고</span><span>26.12.01</span></p>
    <h3><a class="pjax" href="/os/213865174">list_ad_link</a></h3>
  </div>
</div>
<div class="rt_area is_tmb">
  <div class="tmb_wrp"><img class="tmb" src="//img.eomisae.co.kr/files/thumbnails/001/570/215/300x300.crop.jpg?t=1"/></div>
  <div class="card_content">
    <p><span class="cate">국내, </span><span>__DATE__</span></p>
    <h3><a class="pjax" href="/os/215570001">오늘 두 번째로 올라온 패션 딜</a></h3>
  </div>
</div>
<div class="rt_area is_tmb">
  <div class="tmb_wrp"><img class="tmb" src="//img.eomisae.co.kr/files/thumbnails/020/576/215/300x300.crop.jpg?t=1"/></div>
  <div class="card_content">
    <p><span class="cate">국내, </span><span>__YESTERDAY__</span></p>
    <h3><a class="pjax" href="/os/215570000">어제 올라온 패션 딜</a></h3>
  </div>
</div>
<!-- 제목은 멀쩡하지만 카드에 광고 클래스가 붙은 줄 -->
<div class="rt_area is_tmb">
  <div class="tmb_wrp"><img class="tmb" src="//img.eomisae.co.kr/files/thumbnails/088/419/215/300x300.crop.jpg?t=1"/></div>
  <div class="card_content">
    <p><span class="cate">국내, </span><span>__DATE__</span></p>
    <h3><a class="pjax list_ad_link" href="/fs/215419088">이 주의 브랜드 세일 안내</a></h3>
  </div>
</div>
</body></html>
"""

RSS_HTML = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
  <item>
    <title>list_ad_link</title>
    <link>https://eomisae.co.kr/fs/213865174</link>
    <category>기타정보</category>
    <pubDate>Fri, 11 Dec 2026 10:00:00 +0900</pubDate>
  </item>
  <item>
    <title>노스페이스 눕시 1996 재킷 28만</title>
    <link>https://eomisae.co.kr/fs/215419090</link>
    <category>기타정보</category>
    <pubDate>Fri, 11 Dec 2026 11:00:00 +0900</pubDate>
  </item>
</channel></rss>
"""


def main() -> int:
    src = EomisaeSource()
    html = LIST_HTML.replace("__DATE__", TODAY_STR).replace("__YESTERDAY__", YESTERDAY_STR)
    deals = src.parse_list(html, "https://eomisae.co.kr/os")
    by_id = {d.native_id: d for d in deals}
    one = by_id.get("215576020")
    old = by_id.get("215570000")

    # 다시 긁을 때 시각이 밀리지 않는지: 같은 글을 다시 수집한 상황
    captured = one.posted_at if one else None
    later = src.parse_list(html, "https://eomisae.co.kr/os")
    later_one = {d.native_id: d for d in later}.get("215576020")
    previous = [{
        "id": "eomisae-215576020",
        "source": "eomisae",
        "source_label": "어미새",
        "title": one.title if one else "",
        "url": "https://eomisae.co.kr/os/215576020",
        "posted_at": (captured.isoformat() if captured else None),
    }]
    merged = merge_with_previous(later, previous)
    merged_one = next((d for d in merged if d.native_id == "215576020"), None)
    merged_time = merged_one.posted_at if merged_one else None

    # 예전에 자정으로만 저장된 글은 이번에 잡은 시각으로 한 번 올라갑니다.
    midnight_prev = [{**previous[0],
                      "posted_at": TODAY.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()}]
    upgraded = next((d for d in merge_with_previous(later, midnight_prev)
                     if d.native_id == "215576020"), None)

    rss_ids = [d.native_id for d in src.parse_rss(RSS_HTML, "https://eomisae.co.kr/rss")]

    checks = [
        ("/os 목록이 list_urls 에 들어 있음", "https://eomisae.co.kr/os" in src.list_urls, str(src.list_urls)),
        ("잘린 제목을 JSON-LD 전체 제목으로", one is not None and one.title.endswith("트래블 데님 1.3만"), one.title if one else ""),
        ("글번호 파싱", one is not None, str(sorted(by_id))),
        ("작성일(KST) 파싱", one is not None and one.posted_at.date() == TODAY.date(), str(one.posted_at) if one else ""),
        ("오늘 /os 글은 00:00 이 아닌 발견 시각", one is not None and one.posted_at.time() != time(0, 0), str(one.posted_at) if one else ""),
        ("어제 이전 글은 날짜 그대로", old is not None and old.posted_at.time() == time(0, 0)
         and old.posted_at.date() == (TODAY - timedelta(days=1)).date(), str(old.posted_at) if old else ""),
        ("썸네일 절대 주소", one is not None and (one.thumbnail or "").startswith("https://img.eomisae.co.kr/"), one.thumbnail if one else ""),
        ("전체 공개 전 글 제외", "215577595" not in by_id, str(sorted(by_id))),
        ("광고 줄 제외(제목 list_ad_link)", "213865174" not in by_id, str(sorted(by_id))),
        ("광고 줄 제외(카드 클래스 list_ad_link)", "215419088" not in by_id, str(sorted(by_id))),
        ("RSS 광고 줄 제외", rss_ids == ["215419090"], str(rss_ids)),
        ("다시 긁어도 작성시각 유지",
         bool(merged_time and captured and merged_time == captured),
         f"{merged_time} vs {captured}"),
        ("예전 자정 값은 한 번 올려 줌",
         bool(upgraded and (upgraded.posted_at.hour, upgraded.posted_at.minute) != (0, 0)),
         str(upgraded.posted_at) if upgraded else "없음"),
        ("같은 날 /os 글끼리 순서 유지",
         bool(len(deals) > 2 and deals[0].posted_at > deals[1].posted_at),
         str([d.posted_at.isoformat() for d in deals[:3]])),
    ]

    failed = 0
    for label, ok, detail in checks:
        failed += 0 if ok else 1
        print(f"{'✅' if ok else '❌'} {label}: {detail}")
    print(f"\n{len(checks) - failed}/{len(checks)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
