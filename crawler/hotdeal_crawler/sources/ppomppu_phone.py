"""뽐뿌 휴대폰뽐뿌 (ppomppu.co.kr, 게시판 id=ppomppu2).

휴대폰뽐뿌는 단말기 시세표·판매점 광고가 대부분이라, 그대로 모으면 알뜰폰
탭이 기기 값 글과 홍보 글로 가득 찹니다.  그래서 이 소스는 **요금제·유심·
eSIM·번호이동·알뜰폰 이야기가 들어간 글만** 골라 담습니다(기기 자체 딜은
빼고, 말머리가 `휴대폰`이어도 제목이 요금제 쪽이면 분류기가 알뜰폰으로
보냅니다).

목록 마크업은 뽐뿌게시판과 같은 게시판 프로그램이라 `ppomppu.py` 의 파서를
그대로 쓰고, 글 주소·썸네일 주소만 이 게시판(id=ppomppu2) 것으로 바꿉니다.
`id=phone` 은 휴대폰**포럼**(질문 게시판)이라 딜이 거의 없어 쓰지 않습니다.
"""
from __future__ import annotations

import re
from typing import Optional

from ..models import Deal
from .ppomppu import PpomppuSource

BOARD_ID = "ppomppu2"

PC_LIST = f"https://www.ppomppu.co.kr/zboard/zboard.php?id={BOARD_ID}"
MOBILE_LIST = f"https://m.ppomppu.co.kr/new/bbs_list.php?id={BOARD_ID}"
RSS = f"https://www.ppomppu.co.kr/rss.php?id={BOARD_ID}"
VIEW = "https://www.ppomppu.co.kr/zboard/view.php?id=" + BOARD_ID + "&no={no}"
THUMB = "https://cdn4.ppomppu.co.kr/zboard/data/_thumb/" + BOARD_ID + "/{last}/small_{no}.jpg"

# 알뜰폰 탭에 올릴 글인지 판단하는 낱말.  기기 이름(S25·아이폰 등)만 있는
# 시세표·판매점 글은 걸러집니다.
PLAN_RE = re.compile(
    r"알뜰폰|유심|usim|esim|이심|요금제|번호이동|mnp|평생|선불|개통|"
    r"무제한|데이터|0원요금|유모바일|세븐모바일|리브|프리티|모빙|티플러스|"
    r"이야기모바일|스마텔|이지모바일|슈가모바일|아이즈|헬로모바일|에이모바일",
    re.IGNORECASE,
)


def thumb_for(no: str) -> str:
    return THUMB.format(last=no[-1], no=no)


def view_url(no: str) -> str:
    return VIEW.format(no=no)


class PpomppuPhoneSource(PpomppuSource):
    key = "ppomppu_phone"
    label = "뽐뿌 휴대폰"
    list_urls = (PC_LIST, MOBILE_LIST, RSS)
    # 휴대폰뽐뿌에는 뽐뿌 사이트가 따로 고른 인기 피드가 없습니다.
    popular_urls = ()
    native_patterns = (r"[?&]no=(\d+)",)

    def parse(self, html: str, url: str) -> list[Deal]:
        """뽐뿌게시판 파서로 읽은 뒤 이 게시판 주소·이름으로 바꾸고 걸러 냅니다."""
        deals = super().parse(html, url)
        kept: list[Deal] = []
        for deal in deals:
            if not deal.title or not PLAN_RE.search(deal.title):
                continue
            no = deal.native_id
            deal.source = self.key
            deal.source_label = self.label
            deal.url = view_url(no)
            if not deal.thumbnail or "/_thumb/ppomppu/" in deal.thumbnail:
                deal.thumbnail = thumb_for(no)
            kept.append(deal)
        return kept
