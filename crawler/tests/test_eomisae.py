"""어미새 소스 테스트 — run with:  python crawler/tests/test_eomisae.py

패션정보(/os) 목록이 들어왔을 때 제목·썸네일·날짜를 제대로 뽑는지, 카드에서
"..." 로 잘린 제목을 JSON-LD 의 전체 제목으로 되돌리는지, 아직 전체 공개 전인
글(미달 조건)과 광고 줄을 거르는지를 네트워크 없이 확인합니다.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hotdeal_crawler.sources.eomisae import EomisaeSource  # noqa: E402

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
    <p><span class="cate">국내, </span><span>26.12.11</span></p>
    <h3><a class="pjax" href="/os/215576020">키뮤어 카라 니트 1만, 노이즈 빈티지 레더벨트 1...</a></h3>
  </div>
</div>
<div class="rt_area is_tmb">
  <div class="tmb_wrp"><img class="tmb" src="http://eomisae.co.kr/images/123.png"/></div>
  <div class="card_content">
    <p><span class="cate">해외, </span><span>26.12.11</span></p>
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
</body></html>
"""


def main() -> int:
    src = EomisaeSource()
    deals = src.parse_list(LIST_HTML, "https://eomisae.co.kr/os")
    by_id = {d.native_id: d for d in deals}
    one = by_id.get("215576020")

    checks = [
        ("/os 목록이 list_urls 에 들어 있음", "https://eomisae.co.kr/os" in src.list_urls, str(src.list_urls)),
        ("잘린 제목을 JSON-LD 전체 제목으로", one is not None and one.title.endswith("트래블 데님 1.3만"), one.title if one else ""),
        ("글번호 파싱", one is not None, str(sorted(by_id))),
        ("작성일(KST) 파싱", one is not None and one.posted_at == datetime(2026, 12, 11), str(one.posted_at) if one else ""),
        ("썸네일 절대 주소", one is not None and (one.thumbnail or "").startswith("https://img.eomisae.co.kr/"), one.thumbnail if one else ""),
        ("전체 공개 전 글 제외", "215577595" not in by_id, str(sorted(by_id))),
        ("광고 줄 제외", "213865174" not in by_id, str(sorted(by_id))),
    ]

    failed = 0
    for label, ok, detail in checks:
        failed += 0 if ok else 1
        print(f"{'✅' if ok else '❌'} {label}: {detail}")
    print(f"\n{len(checks) - failed}/{len(checks)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
