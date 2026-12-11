"""Source registry.

Importing this package imports every source module, and each module registers
itself with `@register`.  To add a community, create `sources/<name>.py` with a
`BaseSource` subclass and import it at the bottom of this file.

`quasarzone.py` · `fmkorea.py` · `coolenjoy.py` are kept in the package but are
NOT imported/registered: those three sites block foreign (GitHub Actions) IPs,
so they are parked until the crawl runs from a Korean server.  To switch one
back on, add its module name to the import list and to `_autoregister()` below.

알뜰폰 쪽은 `ppomppu_phone.py`(뽐뿌 휴대폰뽐뿌)와 `moyoplan.py`(모요 요금제)를
씁니다.  알뜰폰허브(mvnohub.kr)는 해외 IP를 막아 GitHub Actions 에서 열리지
않아 넣지 않았습니다.
"""
from __future__ import annotations

from typing import Iterator

from ..base import BaseSource

_REGISTRY: dict[str, type[BaseSource]] = {}


def register(cls: type[BaseSource]) -> type[BaseSource]:
    if not cls.key:
        raise ValueError(f"{cls.__name__} needs a key")
    _REGISTRY[cls.key] = cls
    return cls


def all_sources() -> list[type[BaseSource]]:
    # order = display order on the site
    order = [
        "ppomppu", "ppomppu_phone", "ruliweb", "clien", "arca", "dogdrip",
        "eomisae", "mamibebe", "dcinside", "moyoplan",
    ]
    return [_REGISTRY[k] for k in order if k in _REGISTRY] + [
        _REGISTRY[k] for k in sorted(_REGISTRY) if k not in order
    ]


def get_sources(keys: list[str] | None = None) -> list[type[BaseSource]]:
    sources = all_sources()
    if not keys:
        return sources
    wanted = {k.strip() for k in keys if k.strip()}
    return [s for s in sources if s.key in wanted]


def iter_keys() -> Iterator[str]:
    for key in _REGISTRY:
        yield key


def thumbnail_for(source: str, native_id: str) -> str | None:
    """글번호만으로 썸네일 주소를 만들 수 있는 게시판이면 그 주소를 돌려준다.

    목록 페이지가 막혀 RSS 로만 수집했거나, 예전 크롤링에서 썸네일 없이 저장된
    글을 이월해 올 때 씁니다(뽐뿌 · 어미새).  사진이 없는 글은 이 주소가 404 라서
    화면에서는 카드가 기본 그라데이션으로 대신 보입니다.
    """
    if not native_id:
        return None
    if source == "ppomppu":
        from .ppomppu import thumb_for

        return thumb_for(str(native_id))
    if source == "eomisae":
        from .eomisae import thumb_for

        return thumb_for(str(native_id))
    return None


from . import (  # noqa: E402,F401  (import for side effect: registration)
    arca,
    clien,
    dcinside,
    dogdrip,
    eomisae,
    mamibebe,
    moyoplan,
    ppomppu,
    ppomppu_phone,
    ruliweb,
)


def _autoregister() -> None:
    """Register every BaseSource subclass found in the imported modules.

    A new community only has to add `sources/<name>.py` and list it above;
    nothing else in the crawler needs to change.
    """
    import importlib
    import inspect

    package = __name__
    for module_name in ("arca", "clien", "dcinside", "dogdrip", "eomisae",
                        "mamibebe", "moyoplan", "ppomppu", "ppomppu_phone", "ruliweb"):
        module = importlib.import_module(f"{package}.{module_name}")
        for _, obj in inspect.getmembers(module, inspect.isclass):
            if issubclass(obj, BaseSource) and obj is not BaseSource and obj.key:
                register(obj)


_autoregister()

__all__ = ["register", "all_sources", "get_sources", "iter_keys", "thumbnail_for"]
