"""Source registry.

Importing this package imports every source module, and each module registers
itself with `@register`.  To add a community, create `sources/<name>.py` with a
`BaseSource` subclass and import it at the bottom of this file.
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
        "ppomppu", "ruliweb", "clien", "dealbada", "quasarzone",
        "fmkorea", "arca", "dogdrip", "eomisae", "coolenjoy",
        "mamibebe",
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


from . import (  # noqa: E402,F401  (import for side effect: registration)
    arca,
    clien,
    coolenjoy,
    dealbada,
    dogdrip,
    eomisae,
    fmkorea,
    mamibebe,
    ppomppu,
    quasarzone,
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
    for module_name in ("arca", "clien", "coolenjoy", "dealbada", "dogdrip", "eomisae",
                        "fmkorea", "mamibebe", "ppomppu", "quasarzone", "ruliweb"):
        module = importlib.import_module(f"{package}.{module_name}")
        for _, obj in inspect.getmembers(module, inspect.isclass):
            if issubclass(obj, BaseSource) and obj is not BaseSource and obj.key:
                register(obj)


_autoregister()

__all__ = ["register", "all_sources", "get_sources", "iter_keys"]
