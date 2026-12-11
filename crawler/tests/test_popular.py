"""자체 인기글 피드 수집 로직 테스트 — run with:  python crawler/tests/test_popular.py

네트워크 없이 BaseSource.crawl() 의 인기 피드 처리(플래그 표시 + 중복 병합)를
확인합니다.  실제 사이트 마크업은 각 소스의 parse/parse_popular 가 담당하고,
여기서는 "인기 피드에서 온 글은 is_popular 로 표시되고, 같은 글이 일반 목록에도
있으면 하나로 합쳐지며 인기 표시가 유지되는지"를 봅니다.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hotdeal_crawler.base import BaseSource  # noqa: E402
from hotdeal_crawler.fetch import FetchResult  # noqa: E402
from hotdeal_crawler.models import Deal  # noqa: E402

# url -> [(글번호, 제목, 작성시각)]
PAGES = {
    "https://example.test/list": [
        ("1", "일반 목록 첫 글", datetime(2026, 12, 11, 20, 0)),
        ("2", "일반 목록과 인기 피드에 함께 있는 글", datetime(2026, 12, 11, 19, 30)),
    ],
    "https://example.test/popular": [
        ("2", "일반 목록과 인기 피드에 함께 있는 글", datetime(2026, 12, 11, 19, 30)),
        ("3", "인기 피드에만 있는 글", datetime(2026, 12, 11, 18, 0)),
    ],
}


class FakeSource(BaseSource):
    key = "fake"
    label = "가짜"
    list_urls = ("https://example.test/list",)
    popular_urls = ("https://example.test/popular",)
    use_jina = False

    def parse(self, html: str, url: str) -> list[Deal]:
        return [
            Deal(
                source=self.key,
                source_label=self.label,
                native_id=no,
                title=title,
                url=f"https://example.test/view/{no}",
                posted_at=posted,
                mall="",
                category="",
            )
            for no, title, posted in PAGES.get(url, [])
        ]


class FakeFetcher:
    def get(self, url, **_kwargs):
        if url in PAGES:
            return FetchResult(url=url, text=url, status=200, method="direct")
        return FetchResult(url=url, status=404, error="HTTP 404")


def main() -> int:
    res = FakeSource().crawl(FakeFetcher(), limit=40)
    by_id = {d.native_id: d for d in res.deals}
    checks = [
        ("인기 피드 글이 빠짐없이 모임", res.count == 3, f"{res.count}개"),
        ("일반 글은 인기 아님", by_id.get("1") is not None and not by_id["1"].is_popular, "1"),
        ("양쪽에 있는 글은 인기로 표시", by_id.get("2") is not None and by_id["2"].is_popular, "2"),
        ("인기 피드에만 있는 글도 포함", by_id.get("3") is not None and by_id["3"].is_popular, "3"),
        ("중복은 한 번만", len([d for d in res.deals if d.native_id == "2"]) == 1, "2"),
        ("오류 없음", res.status == "ok" and not res.error, res.error or "ok"),
    ]

    failed = 0
    for label, ok, detail in checks:
        failed += 0 if ok else 1
        print(f"{'✅' if ok else '❌'} {label}: {detail}")
    print(f"\n{len(checks) - failed}/{len(checks)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
