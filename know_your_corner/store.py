"""Reads and writes the app's data; the tools go through it."""

import json
import math
import re
import unicodedata
from functools import cache
from pathlib import Path
from typing import Any

from know_your_corner.schemas import Campus, Neighborhood

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _key(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return " ".join(plain.lower().split())


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w+", _key(text)))


@cache
def _load(file: str) -> dict[str, Any]:
    return json.loads((DATA_DIR / file).read_text(encoding="utf-8"))


@cache
def neighborhoods() -> tuple[Neighborhood, ...]:
    return tuple(Neighborhood.model_validate(r) for r in _load("neighborhoods.json")["neighborhoods"])


def sources() -> dict[str, dict[str, str]]:
    return _load("neighborhoods.json")["_meta"]["sources"]


def city_reference() -> dict[str, Any]:
    return _load("neighborhoods.json")["_meta"]["city_reference"]


def find_neighborhood(name: str) -> Neighborhood | None:
    wanted = _key(name)
    for n in neighborhoods():
        if wanted in {_key(n.name), *map(_key, n.aliases)}:
            return n
    return None


@cache
def campuses() -> tuple[Campus, ...]:
    return tuple(Campus.model_validate(c) for c in _load("campuses.json")["campuses"])


def find_campuses(query: str) -> list[Campus]:
    """Campuses where every word of the query appears in the name, institution or a school."""
    wanted = _words(query)
    if not wanted:
        return []
    return [
        c for c in campuses()
        if any(wanted <= _words(text) for text in (c.name, c.institution, *c.schools))
    ]


def metro() -> dict[str, Any]:
    return _load("metro.json")


def distance_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Straight-line metres between two (lat, lon) points; fine at city scale."""
    dy = (a[0] - b[0]) * 111_320
    dx = (a[1] - b[1]) * 111_320 * math.cos(math.radians(a[0]))
    return math.hypot(dx, dy)
